import asyncio
import logging
import random
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select

from app.config import get_settings
from app.database import SessionLocal, write_transaction
from app.models import Bid, BuyerProfile, Listing, User
from app.routers.bidding import enrich_bid
from app.services.notifications import create_notification_sync, push_notification
from app.socketio_mgr import emit_ticker, emit_to_listing, emit_to_user

logger = logging.getLogger("agriconnect.simulator")
settings = get_settings()

_sim_task: Optional[asyncio.Task] = None
_sim_running: bool = False
_sim_bids_placed: int = 0


def is_simulator_running() -> bool:
    return _sim_running


def simulator_stats() -> dict:
    return {
        "demo_mode": settings.DEMO_MODE,
        "running": _sim_running,
        "interval_sec": settings.DEMO_BID_INTERVAL_SEC,
        "bids_placed": _sim_bids_placed,
    }


async def place_single_demo_bid(target_listing_id: Optional[int] = None) -> Optional[dict]:
    """Place one realistic bid from a verified Demo buyer through the real DB & Socket.IO pipeline."""
    global _sim_bids_placed
    db = SessionLocal()
    notifications = []
    bid_out = None
    lst_crop = ""
    lst_district = ""
    lst_farmer_id = 0
    lst_id = 0
    prev_highest_bidder_id = None
    prev_highest_price = None
    new_highest_price = 0

    try:
        with write_transaction(db):
            demo_buyers = db.scalars(
                select(User)
                .join(BuyerProfile, BuyerProfile.user_id == User.id)
                .where(
                    User.role == "buyer",
                    User.is_demo.is_(True),
                    User.is_active.is_(True),
                    BuyerProfile.verification_status == "verified",
                )
            ).all()
            if not demo_buyers:
                return None

            if target_listing_id:
                lst = db.get(Listing, target_listing_id)
                candidates = [lst] if lst and lst.status == "active" else []
            else:
                candidates = db.scalars(
                    select(Listing).where(Listing.status == "active").order_by(Listing.created_at.desc()).limit(20)
                ).all()

            if not candidates:
                return None

            lst = random.choice(candidates)
            buyer = random.choice(demo_buyers)
            bp = db.scalar(select(BuyerProfile).where(BuyerProfile.user_id == buyer.id))

            own_max = max(
                [b.price_per_kg_paise for b in db.scalars(select(Bid).where(Bid.listing_id == lst.id, Bid.buyer_id == buyer.id)).all()],
                default=0,
            )
            base_price = max(lst.min_price_paise, lst.current_highest_bid_paise or lst.min_price_paise, own_max)
            step = random.choice([50, 75, 100, 125, 150, 200])
            new_price = base_price + step
            # Cap runaway demo prices at 1.45x expected price
            if new_price > int(lst.expected_price_paise * 1.45):
                return None

            prev_highest_price = lst.current_highest_bid_paise
            prev_highest_bidder_id = lst.highest_bidder_id

            for ob in db.scalars(
                select(Bid).where(Bid.listing_id == lst.id, Bid.buyer_id == buyer.id, Bid.status == "active")
            ).all():
                ob.status = "outbid"

            if prev_highest_bidder_id and prev_highest_bidder_id != buyer.id:
                for pb in db.scalars(
                    select(Bid).where(Bid.listing_id == lst.id, Bid.buyer_id == prev_highest_bidder_id, Bid.status == "active")
                ).all():
                    pb.status = "outbid"
                notifications.append(
                    create_notification_sync(
                        db,
                        prev_highest_bidder_id,
                        f"Outbid on {lst.crop_name}!",
                        f"{bp.business_name} (Demo buyer) bid ₹{new_price / 100:.2f}/kg.",
                        ntype="outbid",
                        data={"listing_id": lst.id, "new_price_paise": new_price},
                    )
                )

            total_amt = int(round(new_price * lst.quantity_kg))
            bid = Bid(
                listing_id=lst.id,
                buyer_id=buyer.id,
                price_per_kg_paise=new_price,
                quantity_kg=lst.quantity_kg,
                total_amount_paise=total_amt,
                delivery_terms=random.choice(["Farm Gate Pickup", "Mandi Delivery Included"]),
                status="active",
                is_demo=True,
                created_at=datetime.now(timezone.utc),
            )
            db.add(bid)
            db.flush()

            lst.current_highest_bid_paise = new_price
            lst.highest_bidder_id = buyer.id

            notifications.append(
                create_notification_sync(
                    db,
                    lst.farmer_id,
                    f"New Demo Bid on {lst.crop_name}",
                    f"{bp.business_name} offered ₹{new_price / 100:.2f}/kg.",
                    ntype="bid",
                    data={"listing_id": lst.id, "bid_id": bid.id},
                )
            )

            bid_out = enrich_bid(db, bid)
            lst_crop = lst.crop_name
            lst_district = lst.district
            lst_farmer_id = lst.farmer_id
            lst_id = lst.id
            new_highest_price = new_price
            _sim_bids_placed += 1
    finally:
        db.close()

    if bid_out:
        payload = {
            "bid": bid_out.model_dump(mode="json"),
            "listing_id": lst_id,
            "crop_name": lst_crop,
            "district": lst_district,
            "current_highest_bid_paise": new_highest_price,
            "highest_bidder_id": bid_out.buyer_id,
        }
        await emit_to_listing(lst_id, "bid_placed", payload)
        await emit_to_user(lst_farmer_id, "bid_placed", payload)
        await emit_ticker("bid_placed", payload)

        if prev_highest_bidder_id and prev_highest_bidder_id != bid_out.buyer_id and (
            prev_highest_price is None or new_highest_price > prev_highest_price
        ):
            await emit_to_user(
                prev_highest_bidder_id,
                "outbid_alert",
                {"listing_id": lst_id, "crop_name": lst_crop, "new_price_paise": new_highest_price},
            )
        for n in notifications:
            await push_notification(n)
        return payload
    return None


async def _sim_loop():
    global _sim_running
    logger.info("Demo simulator loop started (interval=%ss)", settings.DEMO_BID_INTERVAL_SEC)
    while _sim_running:
        try:
            await asyncio.sleep(max(4, settings.DEMO_BID_INTERVAL_SEC))
            if not _sim_running:
                break
            await place_single_demo_bid()
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.warning("Simulator tick error: %s", exc)


def start_simulator():
    global _sim_task, _sim_running
    if _sim_running:
        return
    _sim_running = True
    _sim_task = asyncio.create_task(_sim_loop())


async def async_start_simulator():
    """Async-safe version of start_simulator – must be called from an async context."""
    global _sim_task, _sim_running
    if _sim_running:
        return
    _sim_running = True
    loop = asyncio.get_event_loop()
    _sim_task = loop.create_task(_sim_loop())


def stop_simulator():
    global _sim_task, _sim_running
    _sim_running = False
    if _sim_task and not _sim_task.done():
        _sim_task.cancel()
        _sim_task = None


async def run_guided_demo_burst(listing_id: Optional[int] = None) -> list[dict]:
    """Place 3 rapid sequential demo bids so judges can watch live bidding unfold immediately."""
    results = []
    for _ in range(3):
        res = await place_single_demo_bid(target_listing_id=listing_id)
        if res:
            results.append(res)
        await asyncio.sleep(0.35)
    return results
