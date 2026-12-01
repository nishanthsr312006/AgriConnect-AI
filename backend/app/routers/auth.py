from datetime import datetime, timedelta, timezone
import logging
import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.config import get_settings
from app.database import get_db, write_transaction
from app.models import BuyerProfile, FarmerProfile, OtpCode, User, Wallet
from app.schemas import (
    AuthResponse,
    BuyerRegisterRequest,
    FarmerProfileUpdate,
    LanguageUpdateRequest,
    OTPRequest,
    OTPVerifyRequest,
    PasswordLoginRequest,
    UserOut,
)
from app.services.rewards import REWARD_RULES, award_points, get_farmer_points
from app.services.wallet import get_or_create_wallet

logger = logging.getLogger("agriconnect.auth")
settings = get_settings()
router = APIRouter(prefix="/api/auth", tags=["auth"])


def build_user_out(db: Session, user: User) -> UserOut:
    reward_points = get_farmer_points(db, user.id) if user.role == "farmer" else 0
    wallet_balance = 0
    if user.role == "buyer":
        wallet = db.scalar(select(Wallet).where(Wallet.buyer_id == user.id))
        wallet_balance = wallet.balance_paise if wallet else 0
    return UserOut(
        id=user.id,
        phone=user.phone,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        language=user.language,
        is_active=user.is_active,
        is_verified=user.is_verified,
        is_demo=user.is_demo,
        created_at=user.created_at,
        farmer_profile=user.farmer_profile,
        buyer_profile=user.buyer_profile,
        reward_points=reward_points,
        wallet_balance_paise=wallet_balance,
    )


@router.post("/otp/request")
def request_otp(payload: OTPRequest, db: Session = Depends(get_db)):
    phone = payload.phone.strip()
    code = f"{secrets.randbelow(900000) + 100000}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    with write_transaction(db):
        otp = OtpCode(phone=phone, code=code, expires_at=expires_at)
        db.add(otp)

    logger.info("DEV OTP for %s => %s", phone, code)
    resp = {"message": "OTP sent successfully", "phone": phone}
    if settings.DEV_SHOW_OTP:
        resp["dev_otp"] = code
    return resp


@router.post("/otp/verify", response_model=AuthResponse)
def verify_otp(payload: OTPVerifyRequest, db: Session = Depends(get_db)):
    phone = payload.phone.strip()
    now = datetime.now(timezone.utc)

    with write_transaction(db):
        otp = db.scalar(
            select(OtpCode)
            .where(OtpCode.phone == phone, OtpCode.code == payload.code.strip(), OtpCode.used.is_(False))
            .order_by(OtpCode.id.desc())
        )
        if not otp:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OTP code")

        exp = otp.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP expired")

        otp.used = True

        user = db.scalar(select(User).where(User.phone == phone))
        is_new = False
        points_awarded = 0

        if not user:
            is_new = True
            display_name = (payload.full_name or "").strip() or f"Farmer {phone[-4:]}"
            user = User(
                phone=phone,
                full_name=display_name,
                role="farmer",
                language=payload.language or "en",
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.flush()

            completed = bool((payload.full_name or "").strip() and (payload.village or "").strip())
            fp = FarmerProfile(
                user_id=user.id,
                state=payload.state or "Karnataka",
                district=payload.district or "Bengaluru Rural",
                village=payload.village or "",
                land_size_acres=payload.land_size_acres or 2.0,
                primary_crops=payload.primary_crops or ["Tomato", "Rice"],
                profile_completed=completed,
            )
            db.add(fp)
            db.flush()

            _, _, created = award_points(
                db,
                user.id,
                REWARD_RULES["registration"],
                "registration",
                "Welcome bonus for free farmer registration",
                f"reg-{user.id}",
                reference_type="user",
                reference_id=str(user.id),
            )
            if created:
                points_awarded += REWARD_RULES["registration"]

            if completed:
                _, _, pc_created = award_points(
                    db,
                    user.id,
                    REWARD_RULES["profile_complete"],
                    "profile_complete",
                    "Profile completion reward",
                    f"profile-{user.id}",
                    reference_type="farmer_profile",
                    reference_id=str(user.id),
                )
                if pc_created:
                    points_awarded += REWARD_RULES["profile_complete"]
        else:
            if not user.is_active:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    db.refresh(user)
    token = create_access_token(user)
    return AuthResponse(
        access_token=token,
        user=build_user_out(db, user),
        is_new_user=is_new,
        points_awarded=points_awarded,
    )


@router.post("/buyer/register", response_model=AuthResponse)
def register_buyer(payload: BuyerRegisterRequest, db: Session = Depends(get_db)):
    phone = payload.phone.strip()
    email = payload.email.strip().lower() if payload.email else None

    with write_transaction(db):
        existing = db.scalar(
            select(User).where(or_(User.phone == phone, User.email == email if email else False))
        )
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone or email already registered")

        user = User(
            phone=phone,
            email=email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name.strip(),
            role="buyer",
            language=payload.language or "en",
            is_active=True,
            is_verified=False,
        )
        db.add(user)
        db.flush()

        bp = BuyerProfile(
            user_id=user.id,
            business_name=payload.business_name.strip(),
            business_type=payload.business_type,
            gst_number=payload.gst_number.strip(),
            license_number=payload.license_number.strip(),
            state=payload.state,
            district=payload.district,
            verification_status="pending",
        )
        db.add(bp)
        get_or_create_wallet(db, user.id)

    db.refresh(user)
    token = create_access_token(user)
    return AuthResponse(access_token=token, user=build_user_out(db, user), is_new_user=True)


@router.post("/login", response_model=AuthResponse)
def password_login(payload: PasswordLoginRequest, db: Session = Depends(get_db)):
    ident = payload.identifier.strip()
    user = db.scalar(select(User).where(or_(User.phone == ident, User.email == ident.lower())))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    token = create_access_token(user)
    return AuthResponse(access_token=token, user=build_user_out(db, user))


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_user_out(db, user)


@router.patch("/me/language", response_model=UserOut)
def update_language(
    payload: LanguageUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    with write_transaction(db):
        db_user = db.get(User, user.id)
        db_user.language = payload.language
    db.refresh(db_user)
    return build_user_out(db, db_user)


@router.patch("/me/farmer-profile", response_model=UserOut)
def update_farmer_profile(
    payload: FarmerProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmers only")

    with write_transaction(db):
        db_user = db.get(User, user.id)
        if payload.full_name is not None:
            db_user.full_name = payload.full_name.strip()
        if payload.language is not None:
            db_user.language = payload.language

        fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == user.id))
        if not fp:
            fp = FarmerProfile(user_id=user.id)
            db.add(fp)
            db.flush()

        for field in ("state", "district", "village", "pin_code", "land_size_acres", "primary_crops"):
            val = getattr(payload, field)
            if val is not None:
                setattr(fp, field, val)

        if fp.village and fp.district and fp.primary_crops and not fp.profile_completed:
            fp.profile_completed = True
            award_points(
                db,
                user.id,
                REWARD_RULES["profile_complete"],
                "profile_complete",
                "Profile completion reward",
                f"profile-{user.id}",
                reference_type="farmer_profile",
                reference_id=str(user.id),
            )

    db.refresh(db_user)
    return build_user_out(db, db_user)
