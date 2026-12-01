from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.config import BACKEND_DIR
from app.database import get_db, write_transaction
from app.models import Bid, Listing, Mandi, User
from app.schemas import ListingCreate, ListingOut
from app.services.rewards import REWARD_RULES, award_points
from app.socketio_mgr import emit_ticker, emit_to_role, emit_to_user

router = APIRouter(prefix="/api/listings", tags=["listings"])


def enrich_listing(db: Session, lst: Listing) -> ListingOut:
    farmer = db.get(User, lst.farmer_id)
    mandi = db.get(Mandi, lst.mandi_id) if lst.mandi_id else None
    bid_count = db.scalar(select(func.count(Bid.id)).where(Bid.listing_id == lst.id)) or 0
    return ListingOut(
        id=lst.id,
        farmer_id=lst.farmer_id,
        farmer_name=farmer.full_name if farmer else "Farmer",
        crop_name=lst.crop_name,
        category=lst.category,
        variety=lst.variety,
        quality_grade=lst.quality_grade,
        quantity_kg=lst.quantity_kg,
        min_price_paise=lst.min_price_paise,
        expected_price_paise=lst.expected_price_paise,
        current_highest_bid_paise=lst.current_highest_bid_paise,
        highest_bidder_id=lst.highest_bidder_id,
        harvest_date=lst.harvest_date,
        mandi_id=lst.mandi_id,
        mandi_name=mandi.name if mandi else None,
        state=lst.state,
        district=lst.district,
        image_url=lst.image_url,
        description=lst.description,
        status=lst.status,
        expires_at=lst.expires_at,
        created_at=lst.created_at,
        bid_count=int(bid_count),
    )


@router.get("", response_model=list[ListingOut])
def list_listings(
    crop: Optional[str] = None,
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    quality_grade: Optional[str] = None,
    min_qty: Optional[float] = None,
    max_price_paise: Optional[int] = None,
    status_filter: Optional[str] = Query(default="active", alias="status"),
    farmer_id: Optional[int] = None,
    search: Optional[str] = None,
    sort: str = "newest",
    limit: int = Query(default=60, le=200),
    db: Session = Depends(get_db),
):
    stmt = select(Listing)
    if status_filter and status_filter != "all":
        stmt = stmt.where(Listing.status == status_filter)
    if crop:
        stmt = stmt.where(Listing.crop_name.ilike(f"%{crop}%"))
    if category:
        stmt = stmt.where(Listing.category.ilike(category))
    if state:
        stmt = stmt.where(Listing.state.ilike(f"%{state}%"))
    if district:
        stmt = stmt.where(Listing.district.ilike(f"%{district}%"))
    if quality_grade:
        stmt = stmt.where(Listing.quality_grade == quality_grade)
    if min_qty is not None:
        stmt = stmt.where(Listing.quantity_kg >= min_qty)
    if max_price_paise is not None:
        stmt = stmt.where(Listing.min_price_paise <= max_price_paise)
    if farmer_id is not None:
        stmt = stmt.where(Listing.farmer_id == farmer_id)
    if search:
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            Listing.crop_name.ilike(q)
            | Listing.variety.ilike(q)
            | Listing.district.ilike(q)
            | Listing.state.ilike(q)
        )

    if sort == "highest_bid":
        stmt = stmt.order_by(desc(func.coalesce(Listing.current_highest_bid_paise, Listing.min_price_paise)))
    elif sort == "min_price":
        stmt = stmt.order_by(Listing.min_price_paise.asc())
    elif sort == "qty":
        stmt = stmt.order_by(Listing.quantity_kg.desc())
    else:
        stmt = stmt.order_by(Listing.created_at.desc())

    rows = db.scalars(stmt.limit(limit)).all()
    return [enrich_listing(db, r) for r in rows]


@router.get("/mandis/all")
def list_mandis(db: Session = Depends(get_db)):
    mandis = db.scalars(select(Mandi).order_by(Mandi.state, Mandi.name)).all()
    return [
        {
            "id": m.id,
            "name": m.name,
            "state": m.state,
            "district": m.district,
            "latitude": m.latitude,
            "longitude": m.longitude,
            "market_code": m.market_code,
        }
        for m in mandis
    ]


@router.post("/upload-image")
async def upload_listing_image(
    file: UploadFile = File(...),
    _user: User = Depends(require_role("farmer", "admin")),
):
    ext = Path(file.filename or "crop.jpg").suffix.lower() or ".jpg"
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".svg"}:
        raise HTTPException(status_code=400, detail="Unsupported image format")
    dest_dir = BACKEND_DIR / "uploads" / "listings"
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image exceeds 5 MB limit")
    (dest_dir / filename).write_bytes(content)
    return {"image_url": f"/uploads/listings/{filename}"}


@router.post("", response_model=ListingOut, status_code=status.HTTP_201_CREATED)
async def create_listing(
    payload: ListingCreate,
    user: User = Depends(require_role("farmer", "admin")),
    db: Session = Depends(get_db),
):
    from app.assets_gen import crop_image_url

    now = datetime.now(timezone.utc)
    with write_transaction(db):
        lst = Listing(
            farmer_id=user.id,
            crop_name=payload.crop_name.strip().title(),
            category=payload.category,
            variety=payload.variety.strip() or "Standard",
            quality_grade=payload.quality_grade,
            quantity_kg=payload.quantity_kg,
            min_price_paise=payload.min_price_paise,
            expected_price_paise=max(payload.min_price_paise, payload.expected_price_paise),
            harvest_date=payload.harvest_date,
            mandi_id=payload.mandi_id,
            state=payload.state.strip(),
            district=payload.district.strip(),
            image_url=payload.image_url or crop_image_url(payload.crop_name.strip().title()),
            description=payload.description.strip(),
            status="active",
            expires_at=now + timedelta(hours=payload.duration_hours),
        )
        db.add(lst)
        db.flush()

        new_balance = 0
        if user.role == "farmer":
            _, new_balance, _ = award_points(
                db,
                user.id,
                REWARD_RULES["listing_created"],
                "listing_created",
                f"Created crop listing: {lst.crop_name} ({lst.quantity_kg:.0f} kg)",
                f"listing-create-{lst.id}",
                reference_type="listing",
                reference_id=str(lst.id),
            )

    out = enrich_listing(db, lst)
    await emit_ticker("listing_created", out.model_dump(mode="json"))
    await emit_to_role("buyer", "listing_created", out.model_dump(mode="json"))
    if user.role == "farmer":
        await emit_to_user(user.id, "rewards_updated", {"points": new_balance})
    return out


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: int, db: Session = Depends(get_db)):
    lst = db.get(Listing, listing_id)
    if not lst:
        raise HTTPException(status_code=404, detail="Listing not found")
    return enrich_listing(db, lst)


@router.delete("/{listing_id}")
async def cancel_listing(
    listing_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    with write_transaction(db):
        lst = db.get(Listing, listing_id)
        if not lst:
            raise HTTPException(status_code=404, detail="Listing not found")
        if lst.farmer_id != user.id and user.role != "admin":
            raise HTTPException(status_code=403, detail="Not authorized")
        if lst.status != "active":
            raise HTTPException(status_code=400, detail="Only active listings can be cancelled")
        lst.status = "cancelled"

    await emit_ticker("listing_closed", {"listing_id": listing_id, "status": "cancelled"})
    return {"message": "Listing cancelled", "listing_id": listing_id}
