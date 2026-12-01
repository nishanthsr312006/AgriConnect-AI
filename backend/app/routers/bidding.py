from datetime import datetime, timezone
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.database import get_db, is_sqlite, write_transaction
from app.models import Bid, BuyerProfile, Listing, Notification, Transaction, User
from app.schemas import BidCreate, BidOut, TransactionOut
from app.services.notifications import create_notification_sync, push_notification
from app.services.rewards import REWARD_RULES, award_points
from app.services.wallet import get_or_create_wallet, record_wallet_entry
from app.socketio_mgr import emit_ticker, emit_to_listing, emit_to_user

router = APIRouter(prefix="/api", tags=["bidding"])


def enrich_bid(db: Session, bid: Bid) -> BidOut:
    buyer = db.get(User, bid.buyer_id)
    bp = db.scalar(select(BuyerProfile).where(BuyerProfile.user_id == bid.buyer_id))
    return BidOut(
        id=bid.id,
        listing_id=bid.listing_id,
        buyer_id=bid.buyer_id,
        buyer_name=buyer.full_name if buyer else "Buyer",
        buyer_business=bp.business_name if bp else "",
        buyer_verified=(bp.verification_status == "verified") if bp else False,
        price_per_kg_paise=bid.price_per_kg_paise,
        quantity_kg=bid.quantity_kg,
        total_amount_paise=bid.total_amount_paise,
        delivery_terms=bid.delivery_terms,
        status=bid.status,
        is_demo=bid.is_demo,
        created_at=bid.created_at,
        updated_at=bid.updated_at,
    )


def enrich_transaction(db: Session, tx: Transaction) -> TransactionOut:
    farmer = db.get(User, tx.farmer_id)
    buyer = db.get(User, tx.buyer_id)
    return TransactionOut(
        id=tx.id,
        listing_id=tx.listing_id,
        bid_id=tx.bid_id,
        farmer_id=tx.farmer_id,
        buyer_id=tx.buyer_id,
        farmer_name=farmer.full_name if farmer else "Farmer",
        buyer_name=buyer.full_name if buyer else "Buyer",
        crop_name=tx.crop_name,
        quantity_kg=tx.quantity_kg,
        price_per_kg_paise=tx.price_per_kg_paise,
        total_amount_paise=tx.total_amount_paise,
        platform_fee_paise=tx.platform_fee_paise,
        net_farmer_paise=tx.net_farmer_paise,
        status=tx.status,
        payment_method=tx.payment_method,
        payment_ref=tx.payment_ref,
        created_at=tx.created_at,
    )


@router.get("/bidding/live-ticker")
def live_ticker(db: Session = Depends(get_db)):
    """Return the latest 20 bids across all listings for the ticker tape."""
    rows = db.scalars(
        select(Bid).order_by(desc(Bid.created_at)).limit(20)
    ).all()
    return [
        {
            "id": b.id,
            "listing_id": b.listing_id,
            "price_per_kg_paise": b.price_per_kg_paise,
            "created_at": b.created_at.isoformat() if b.created_at else None,
        }
        for b in rows
    ]


@router.get("/listings/{listing_id}/bids", response_model=list[BidOut])
def get_listing_bids(listing_id: int, db: Session = Depends(get_db)):
    lst = db.get(Listing, listing_id)
    if not lst:
        raise HTTPException(status_code=404, detail="Listing not found")
    bids = db.scalars(
        select(Bid)
        .where(Bid.listing_id == listing_id)
        .order_by(desc(Bid.price_per_kg_paise), desc(Bid.created_at))
    ).all()
    return [enrich_bid(db, b) for b in bids]


@router.get("/bids/my", response_model=list[BidOut])
def my_bids(user: User = Depends(require_role("buyer")), db: Session = Depends(get_db)):
    bids = db.scalars(
        select(Bid).where(Bid.buyer_id == user.id).order_by(desc(Bid.created_at)).limit(100)
    ).all()
    return [enrich_bid(db, b) for b in bids]


@router.post("/listings/{listing_id}/bids", response_model=BidOut, status_code=status.HTTP_201_CREATED)
async def place_bid(
    listing_id: int,
    payload: BidCreate,
    user: User = Depends(require_role("buyer")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    notifications_to_push: list[Notification] = []
    prev_highest_bidder_id: int | None = None
    prev_highest_price: int | None = None

    with write_transaction(db):
        bp = db.scalar(select(BuyerProfile).where(BuyerProfile.user_id == user.id))
        if not bp or bp.verification_status != "verified":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Buyer account must be verified by admin before placing bids",
            )

        stmt = select(Listing).where(Listing.id == listing_id)
        if not is_sqlite:
            stmt = stmt.with_for_update()
        lst = db.scalar(stmt)

        if not lst:
            raise HTTPException(status_code=404, detail="Listing not found")
        if lst.status != "active":
            raise HTTPException(status_code=400, detail="Listing is closed for bidding")

        exp = lst.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            raise HTTPException(status_code=400, detail="Listing bidding window has expired")

        if payload.price_per_kg_paise < lst.min_price_paise:
            raise HTTPException(
                status_code=400,
                detail=f"Bid must be at least minimum price ₹{lst.min_price_paise / 100:.2f}/kg",
            )

        # A buyer can only raise their own previous bid on this listing
        own_prev_bids = db.scalars(
            select(Bid).where(
                Bid.listing_id == listing_id,
                Bid.buyer_id == user.id,
                Bid.status.in_(["active", "outbid"]),
            )
        ).all()
        if own_prev_bids:
            own_max = max(b.price_per_kg_paise for b in own_prev_bids)
            if payload.price_per_kg_paise <= own_max:
                raise HTTPException(
                    status_code=400,
                    detail=f"You can only raise your own previous bid (current ₹{own_max / 100:.2f}/kg)",
                )
            for ob in own_prev_bids:
                if ob.status == "active":
                    ob.status = "outbid"

        qty = min(payload.quantity_kg or lst.quantity_kg, lst.quantity_kg)
        total_amount_paise = int(round(payload.price_per_kg_paise * qty))

        prev_highest_price = lst.current_highest_bid_paise
        prev_highest_bidder_id = lst.highest_bidder_id

        is_new_highest = prev_highest_price is None or payload.price_per_kg_paise > prev_highest_price
        if is_new_highest and prev_highest_bidder_id and prev_highest_bidder_id != user.id:
            # Mark prior highest bidder's active bid as outbid
            prior_bids = db.scalars(
                select(Bid).where(
                    Bid.listing_id == listing_id,
                    Bid.buyer_id == prev_highest_bidder_id,
                    Bid.status == "active",
                )
            ).all()
            for pb in prior_bids:
                pb.status = "outbid"

            outbid_notif = create_notification_sync(
                db,
                prev_highest_bidder_id,
                f"Outbid on {lst.crop_name}!",
                f"{bp.business_name} bid ₹{payload.price_per_kg_paise / 100:.2f}/kg on {lst.crop_name} (#{lst.id}).",
                ntype="outbid",
                data={"listing_id": lst.id, "new_price_paise": payload.price_per_kg_paise},
            )
            notifications_to_push.append(outbid_notif)

        bid = Bid(
            listing_id=lst.id,
            buyer_id=user.id,
            price_per_kg_paise=payload.price_per_kg_paise,
            quantity_kg=qty,
            total_amount_paise=total_amount_paise,
            delivery_terms=payload.delivery_terms.strip() or "Farm Gate Pickup",
            status="active" if is_new_highest else "outbid",
            is_demo=user.is_demo,
        )
        db.add(bid)
        db.flush()

        if is_new_highest:
            lst.current_highest_bid_paise = payload.price_per_kg_paise
            lst.highest_bidder_id = user.id

        farmer_notif = create_notification_sync(
            db,
            lst.farmer_id,
            f"New Bid on {lst.crop_name}",
            f"{bp.business_name} offered ₹{payload.price_per_kg_paise / 100:.2f}/kg ({qty:.0f} kg).",
            ntype="bid",
            data={"listing_id": lst.id, "bid_id": bid.id, "price_per_kg_paise": payload.price_per_kg_paise},
        )
        notifications_to_push.append(farmer_notif)

    out = enrich_bid(db, bid)
    event_payload = {
        "bid": out.model_dump(mode="json"),
        "listing_id": lst.id,
        "crop_name": lst.crop_name,
        "district": lst.district,
        "current_highest_bid_paise": lst.current_highest_bid_paise,
        "highest_bidder_id": lst.highest_bidder_id,
    }
    await emit_to_listing(lst.id, "bid_placed", event_payload)
    await emit_to_user(lst.farmer_id, "bid_placed", event_payload)
    await emit_ticker("bid_placed", event_payload)

    if prev_highest_bidder_id and prev_highest_bidder_id != user.id and (
        prev_highest_price is None or payload.price_per_kg_paise > prev_highest_price
    ):
        await emit_to_user(
            prev_highest_bidder_id,
            "outbid_alert",
            {
                "listing_id": lst.id,
                "crop_name": lst.crop_name,
                "new_price_paise": payload.price_per_kg_paise,
            },
        )

    for notif in notifications_to_push:
        await push_notification(notif)

    return out


@router.post("/listings/{listing_id}/bids/{bid_id}/accept", response_model=TransactionOut)
async def accept_bid(
    listing_id: int,
    bid_id: int,
    user: User = Depends(require_role("farmer", "admin")),
    db: Session = Depends(get_db),
):
    notifications_to_push: list[Notification] = []
    new_points_balance = 0
    buyer_wallet_balance = 0

    with write_transaction(db):
        stmt = select(Listing).where(Listing.id == listing_id)
        if not is_sqlite:
            stmt = stmt.with_for_update()
        lst = db.scalar(stmt)

        if not lst:
            raise HTTPException(status_code=404, detail="Listing not found")
        if lst.farmer_id != user.id and user.role != "admin":
            raise HTTPException(status_code=403, detail="Only the listing farmer can accept a bid")
        if lst.status != "active":
            raise HTTPException(status_code=400, detail="Listing is already closed")

        bid = db.get(Bid, bid_id)
        if not bid or bid.listing_id != listing_id:
            raise HTTPException(status_code=404, detail="Bid not found on this listing")
        if bid.status == "rejected":
            raise HTTPException(status_code=400, detail="Cannot accept a rejected bid")

        lst.status = "closed"
        lst.current_highest_bid_paise = bid.price_per_kg_paise
        lst.highest_bidder_id = bid.buyer_id
        bid.status = "accepted"

        other_bids = db.scalars(
            select(Bid).where(Bid.listing_id == listing_id, Bid.id != bid.id, Bid.status == "active")
        ).all()
        notified_losers: set[int] = set()
        for ob in other_bids:
            ob.status = "outbid"
            if ob.buyer_id != bid.buyer_id and ob.buyer_id not in notified_losers:
                notified_losers.add(ob.buyer_id)
                notifications_to_push.append(
                    create_notification_sync(
                        db,
                        ob.buyer_id,
                        f"Listing #{lst.id} Closed",
                        f"Farmer accepted another bid for {lst.crop_name}.",
                        ntype="info",
                        data={"listing_id": lst.id},
                    )
                )

        total_amount = int(round(bid.price_per_kg_paise * bid.quantity_kg))
        fee = int(round(total_amount * 0.015))
        net_farmer = total_amount - fee

        wallet = get_or_create_wallet(db, bid.buyer_id)
        if wallet.balance_paise >= total_amount:
            tx_status = "confirmed"
            payment_ref = f"WALLET-{uuid.uuid4().hex[:10].upper()}"
            tx = Transaction(
                listing_id=lst.id,
                bid_id=bid.id,
                farmer_id=lst.farmer_id,
                buyer_id=bid.buyer_id,
                crop_name=lst.crop_name,
                quantity_kg=bid.quantity_kg,
                price_per_kg_paise=bid.price_per_kg_paise,
                total_amount_paise=total_amount,
                platform_fee_paise=fee,
                net_farmer_paise=net_farmer,
                status=tx_status,
                payment_method="wallet",
                payment_ref=payment_ref,
            )
            db.add(tx)
            db.flush()
            record_wallet_entry(
                db,
                wallet,
                "debit",
                -total_amount,
                f"tx-debit-{tx.id}",
                f"Direct purchase: {lst.crop_name} ({bid.quantity_kg:.0f} kg @ ₹{bid.price_per_kg_paise / 100:.2f}/kg)",
                reference_type="transaction",
                reference_id=str(tx.id),
            )
            buyer_wallet_balance = wallet.balance_paise
            if buyer_wallet_balance < wallet.low_balance_threshold_paise:
                notifications_to_push.append(
                    create_notification_sync(
                        db,
                        bid.buyer_id,
                        "Low Wallet Balance Alert",
                        f"Wallet balance is ₹{buyer_wallet_balance / 100:,.2f}. Top up to keep auto-confirming bids.",
                        ntype="wallet_low",
                        data={"balance_paise": buyer_wallet_balance},
                    )
                )
        else:
            tx_status = "pending_payment"
            tx = Transaction(
                listing_id=lst.id,
                bid_id=bid.id,
                farmer_id=lst.farmer_id,
                buyer_id=bid.buyer_id,
                crop_name=lst.crop_name,
                quantity_kg=bid.quantity_kg,
                price_per_kg_paise=bid.price_per_kg_paise,
                total_amount_paise=total_amount,
                platform_fee_paise=fee,
                net_farmer_paise=net_farmer,
                status=tx_status,
                payment_method="wallet",
                payment_ref=None,
            )
            db.add(tx)
            db.flush()
            buyer_wallet_balance = wallet.balance_paise

        # Award farmer reward points
        _, new_points_balance, _ = award_points(
            db,
            lst.farmer_id,
            REWARD_RULES["transaction_completed"],
            "transaction_completed",
            f"Sold {bid.quantity_kg:.0f} kg {lst.crop_name} for ₹{total_amount / 100:,.2f}",
            f"tx-pts-{tx.id}",
            reference_type="transaction",
            reference_id=str(tx.id),
        )
        if lst.quality_grade in ("A+", "A"):
            _, new_points_balance, _ = award_points(
                db,
                lst.farmer_id,
                REWARD_RULES["accurate_info_bonus"],
                "accurate_info_bonus",
                f"Verified Grade {lst.quality_grade} listing quality bonus",
                f"tx-qual-{tx.id}",
                reference_type="transaction",
                reference_id=str(tx.id),
            )

        notifications_to_push.append(
            create_notification_sync(
                db,
                bid.buyer_id,
                f"Bid Accepted for {lst.crop_name}!",
                f"Status: {tx_status.replace('_', ' ').title()}. Total: ₹{total_amount / 100:,.2f}",
                ntype="bid_accepted",
                data={"listing_id": lst.id, "transaction_id": tx.id, "status": tx_status},
            )
        )
        notifications_to_push.append(
            create_notification_sync(
                db,
                lst.farmer_id,
                f"Deal Closed: {lst.crop_name}",
                f"Accepted ₹{bid.price_per_kg_paise / 100:.2f}/kg! Reward points updated to {new_points_balance} pts.",
                ntype="reward",
                data={"listing_id": lst.id, "transaction_id": tx.id, "points": new_points_balance},
            )
        )

    tx_out = enrich_transaction(db, tx)
    payload = {
        "transaction": tx_out.model_dump(mode="json"),
        "listing_id": lst.id,
        "bid_id": bid.id,
        "farmer_points": new_points_balance,
    }
    await emit_to_listing(lst.id, "bid_accepted", payload)
    await emit_to_user(lst.farmer_id, "bid_accepted", payload)
    await emit_to_user(bid.buyer_id, "bid_accepted", payload)
    await emit_ticker("bid_accepted", payload)
    await emit_to_user(lst.farmer_id, "rewards_updated", {"points": new_points_balance})
    await emit_to_user(bid.buyer_id, "wallet_updated", {"balance_paise": buyer_wallet_balance})

    for notif in notifications_to_push:
        await push_notification(notif)

    return tx_out


@router.post("/listings/{listing_id}/bids/{bid_id}/reject", response_model=BidOut)
async def reject_bid(
    listing_id: int,
    bid_id: int,
    user: User = Depends(require_role("farmer", "admin")),
    db: Session = Depends(get_db),
):
    notif = None
    with write_transaction(db):
        lst = db.get(Listing, listing_id)
        if not lst:
            raise HTTPException(status_code=404, detail="Listing not found")
        if lst.farmer_id != user.id and user.role != "admin":
            raise HTTPException(status_code=403, detail="Not authorized")

        bid = db.get(Bid, bid_id)
        if not bid or bid.listing_id != listing_id:
            raise HTTPException(status_code=404, detail="Bid not found")
        if bid.status == "accepted":
            raise HTTPException(status_code=400, detail="Cannot reject an accepted bid")

        bid.status = "rejected"
        # Recompute current highest from remaining non-rejected bids
        top_bid = db.scalar(
            select(Bid)
            .where(Bid.listing_id == listing_id, Bid.status != "rejected")
            .order_by(desc(Bid.price_per_kg_paise), desc(Bid.created_at))
        )
        if top_bid:
            top_bid.status = "active"
            lst.current_highest_bid_paise = top_bid.price_per_kg_paise
            lst.highest_bidder_id = top_bid.buyer_id
        else:
            lst.current_highest_bid_paise = None
            lst.highest_bidder_id = None

        notif = create_notification_sync(
            db,
            bid.buyer_id,
            f"Bid Rejected on {lst.crop_name}",
            f"Farmer rejected your offer of ₹{bid.price_per_kg_paise / 100:.2f}/kg. You may place a higher bid.",
            ntype="info",
            data={"listing_id": lst.id, "bid_id": bid.id},
        )

    out = enrich_bid(db, bid)
    await emit_to_listing(
        lst.id,
        "bid_rejected",
        {
            "listing_id": lst.id,
            "bid_id": bid.id,
            "current_highest_bid_paise": lst.current_highest_bid_paise,
        },
    )
    if notif:
        await push_notification(notif)
    return out


@router.get("/transactions", response_model=list[TransactionOut])
def list_transactions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Transaction).order_by(desc(Transaction.created_at))
    if user.role == "farmer":
        stmt = stmt.where(Transaction.farmer_id == user.id)
    elif user.role == "buyer":
        stmt = stmt.where(Transaction.buyer_id == user.id)
    rows = db.scalars(stmt.limit(100)).all()
    return [enrich_transaction(db, t) for t in rows]


@router.post("/transactions/{tx_id}/pay", response_model=TransactionOut)
async def pay_pending_transaction(
    tx_id: int,
    user: User = Depends(require_role("buyer")),
    db: Session = Depends(get_db),
):
    notif = None
    with write_transaction(db):
        tx = db.get(Transaction, tx_id)
        if not tx or tx.buyer_id != user.id:
            raise HTTPException(status_code=404, detail="Transaction not found")
        if tx.status != "pending_payment":
            raise HTTPException(status_code=400, detail="Transaction is already settled")

        wallet = get_or_create_wallet(db, user.id)
        if wallet.balance_paise < tx.total_amount_paise:
            raise HTTPException(status_code=400, detail="Insufficient wallet balance; please add funds")

        record_wallet_entry(
            db,
            wallet,
            "debit",
            -tx.total_amount_paise,
            f"tx-debit-{tx.id}",
            f"Settlement for {tx.crop_name} lot #{tx.listing_id}",
            reference_type="transaction",
            reference_id=str(tx.id),
        )
        tx.status = "confirmed"
        tx.payment_ref = f"WALLET-{uuid.uuid4().hex[:10].upper()}"
        notif = create_notification_sync(
            db,
            tx.farmer_id,
            f"Payment Confirmed for {tx.crop_name}",
            f"Buyer completed wallet payment of ₹{tx.total_amount_paise / 100:,.2f}.",
            ntype="payment",
            data={"transaction_id": tx.id},
        )

    out = enrich_transaction(db, tx)
    await emit_to_user(user.id, "wallet_updated", {"balance_paise": wallet.balance_paise})
    await emit_to_user(tx.farmer_id, "transaction_updated", out.model_dump(mode="json"))
    if notif:
        await push_notification(notif)
    return out
