from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db, write_transaction
from app.models import (
    Bid,
    BuyerProfile,
    Listing,
    Order,
    RewardLedger,
    SponsorOffer,
    Transaction,
    User,
    WalletLedger,
)
from app.routers.auth import build_user_out
from app.routers.bidding import enrich_bid, enrich_transaction
from app.routers.listings import enrich_listing
from app.schemas import SponsorOfferIn
from app.services.notifications import create_notification_sync, push_notification
from app.services.simulator import (
    run_guided_demo_burst,
    simulator_stats,
    start_simulator,
    stop_simulator,
    async_start_simulator,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats")
def admin_stats(_admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    farmers = db.scalar(select(func.count(User.id)).where(User.role == "farmer")) or 0
    buyers = db.scalar(select(func.count(User.id)).where(User.role == "buyer")) or 0
    pending_buyers = db.scalar(
        select(func.count(BuyerProfile.id)).where(BuyerProfile.verification_status == "pending")
    ) or 0
    active_listings = db.scalar(select(func.count(Listing.id)).where(Listing.status == "active")) or 0
    total_bids = db.scalar(select(func.count(Bid.id))) or 0
    total_txs = db.scalar(select(func.count(Transaction.id))) or 0
    gmv_paise = db.scalar(select(func.coalesce(func.sum(Transaction.total_amount_paise), 0))) or 0
    total_orders = db.scalar(select(func.count(Order.id))) or 0

    return {
        "farmers": int(farmers),
        "buyers": int(buyers),
        "pending_buyers": int(pending_buyers),
        "active_listings": int(active_listings),
        "total_bids": int(total_bids),
        "total_transactions": int(total_txs),
        "gmv_paise": int(gmv_paise),
        "total_orders": int(total_orders),
        "simulator": simulator_stats(),
    }


@router.get("/users")
def list_users(
    role: Optional[str] = None,
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    stmt = select(User).order_by(desc(User.id))
    if role and role != "all":
        stmt = stmt.where(User.role == role)
    users = db.scalars(stmt.limit(200)).all()
    return [build_user_out(db, u).model_dump(mode="json") for u in users]


@router.post("/buyers/{user_id}/verify")
async def verify_buyer(
    user_id: int,
    status_val: str = Query(default="verified", alias="status"),
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    if status_val not in {"verified", "rejected", "pending"}:
        raise HTTPException(status_code=400, detail="Invalid verification status")

    notif = None
    with write_transaction(db):
        u = db.get(User, user_id)
        bp = db.scalar(select(BuyerProfile).where(BuyerProfile.user_id == user_id))
        if not u or not bp:
            raise HTTPException(status_code=404, detail="Buyer not found")
        bp.verification_status = status_val
        bp.verified_by = admin.id
        bp.verified_at = datetime.now(timezone.utc)
        u.is_verified = status_val == "verified"

        notif = create_notification_sync(
            db,
            u.id,
            f"Buyer Verification {status_val.title()}",
            "Your business account is now verified for live bidding."
            if status_val == "verified"
            else f"Your buyer verification status was updated to {status_val}.",
            ntype="verification",
        )

    if notif:
        await push_notification(notif)
    return {"user_id": user_id, "verification_status": status_val}


@router.patch("/users/{user_id}/active")
def toggle_user_active(
    user_id: int,
    is_active: bool,
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    with write_transaction(db):
        u = db.get(User, user_id)
        if not u:
            raise HTTPException(status_code=404, detail="User not found")
        u.is_active = is_active
    return {"user_id": user_id, "is_active": is_active}


@router.get("/listings")
def admin_listings(_admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Listing).order_by(desc(Listing.id)).limit(150)).all()
    return [enrich_listing(db, r).model_dump(mode="json") for r in rows]


@router.get("/bids")
def admin_bids(_admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Bid).order_by(desc(Bid.id)).limit(150)).all()
    return [enrich_bid(db, b).model_dump(mode="json") for b in rows]


@router.get("/transactions")
def admin_transactions(_admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Transaction).order_by(desc(Transaction.id)).limit(150)).all()
    return [enrich_transaction(db, t).model_dump(mode="json") for t in rows]


@router.get("/ledgers")
def admin_ledgers(_admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    wallet_entries = db.scalars(select(WalletLedger).order_by(desc(WalletLedger.id)).limit(100)).all()
    reward_entries = db.scalars(select(RewardLedger).order_by(desc(RewardLedger.id)).limit(100)).all()
    return {
        "wallet_ledger": [
            {
                "id": w.id,
                "wallet_id": w.wallet_id,
                "entry_type": w.entry_type,
                "signed_amount_paise": w.signed_amount_paise,
                "balance_after_paise": w.balance_after_paise,
                "description": w.description,
                "status": w.status,
                "created_at": w.created_at.isoformat(),
            }
            for w in wallet_entries
        ],
        "reward_ledger": [
            {
                "id": r.id,
                "farmer_id": r.farmer_id,
                "points": r.points,
                "event_type": r.event_type,
                "description": r.description,
                "created_at": r.created_at.isoformat(),
            }
            for r in reward_entries
        ],
    }


@router.get("/offers")
def admin_offers(_admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    offers = db.scalars(select(SponsorOffer).order_by(desc(SponsorOffer.id))).all()
    return [
        {
            "id": o.id,
            "sponsor_name": o.sponsor_name,
            "title": o.title,
            "description": o.description,
            "category": o.category,
            "discount_pct": o.discount_pct,
            "max_discount_paise": o.max_discount_paise,
            "points_required": o.points_required,
            "promo_code": o.promo_code,
            "valid_until": o.valid_until.isoformat(),
            "is_active": o.is_active,
        }
        for o in offers
    ]


@router.post("/offers")
def create_offer(
    payload: SponsorOfferIn,
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    with write_transaction(db):
        o = SponsorOffer(
            sponsor_name=payload.sponsor_name,
            title=payload.title,
            description=payload.description,
            category=payload.category,
            product_id=payload.product_id,
            discount_pct=payload.discount_pct,
            max_discount_paise=payload.max_discount_paise,
            points_required=payload.points_required,
            promo_code=payload.promo_code.strip().upper(),
            valid_from=now,
            valid_until=now + timedelta(days=payload.valid_days),
            is_active=payload.is_active,
        )
        db.add(o)
        db.flush()
    return {"id": o.id, "promo_code": o.promo_code}


@router.delete("/offers/{offer_id}")
def delete_offer(
    offer_id: int,
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    with write_transaction(db):
        o = db.get(SponsorOffer, offer_id)
        if not o:
            raise HTTPException(status_code=404, detail="Offer not found")
        o.is_active = False
    return {"id": offer_id, "is_active": False}


@router.post("/simulator/toggle")
async def toggle_simulator(
    action: str = Query(default="start"),
    _admin: User = Depends(require_role("admin")),
):
    if action == "start":
        await async_start_simulator()
    elif action == "stop":
        stop_simulator()
    return simulator_stats()


@router.post("/simulator/guided-demo")
async def guided_demo(
    listing_id: Optional[int] = None,
    _admin: User = Depends(require_role("admin")),
):
    events = await run_guided_demo_burst(listing_id=listing_id)
    return {
        "status": "completed",
        "bids_triggered": len(events),
        "events": events,
    }
