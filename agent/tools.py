from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT
from app.models import Bid, FarmerProfile, Listing, SponsorOffer, User
from app.services.market_intel import (
    get_crop_forecast,
    get_market_prices,
    recommend_best_market,
)
from app.services.rewards import REWARD_RULES, get_farmer_points

FAQ_PATH = REPO_ROOT / "docs" / "faq.md"


def tool_get_market_prices(db: Session, crop_name: str, state: Optional[str] = None) -> dict[str, Any]:
    data = get_market_prices(db, crop_name, state=state, days=14)
    return {
        "tool": "get_market_prices",
        "crop_name": data["crop_name"],
        "as_of_date": data["as_of_date"],
        "data_source": data["data_source"],
        "is_synthetic": data["is_synthetic"],
        "top_mandis": data["mandis"][:4],
    }


def tool_forecast_price(db: Session, crop_name: str) -> dict[str, Any]:
    res = get_crop_forecast(db, crop_name, horizon_days=30)
    return {"tool": "forecast_price", **res}


def tool_recommend_market(
    db: Session,
    crop_name: str,
    district: str = "Kolar",
    quantity_kg: float = 1000.0,
) -> dict[str, Any]:
    res = recommend_best_market(db, crop_name, district=district, quantity_kg=quantity_kg)
    return {
        "tool": "recommend_market",
        "crop_name": res.get("crop_name", crop_name),
        "origin_district": district,
        "as_of_date": res.get("as_of_date"),
        "data_source": res.get("data_source"),
        "best_market": res.get("best_market"),
        "alternatives": (res.get("ranked_markets") or [])[1:3],
    }


def tool_my_listings(db: Session, user_id: int) -> dict[str, Any]:
    rows = db.scalars(
        select(Listing).where(Listing.farmer_id == user_id).order_by(desc(Listing.id)).limit(10)
    ).all()
    return {
        "tool": "my_listings",
        "count": len(rows),
        "listings": [
            {
                "id": l.id,
                "crop_name": l.crop_name,
                "quantity_kg": l.quantity_kg,
                "min_price_inr": round(l.min_price_paise / 100, 2),
                "highest_bid_inr": round(l.current_highest_bid_paise / 100, 2) if l.current_highest_bid_paise else None,
                "status": l.status,
            }
            for l in rows
        ],
    }


def tool_bids_for_listing(db: Session, listing_id: int) -> dict[str, Any]:
    lst = db.get(Listing, listing_id)
    if not lst:
        return {"tool": "bids_for_listing", "error": f"Listing #{listing_id} not found"}
    bids = db.scalars(
        select(Bid).where(Bid.listing_id == listing_id).order_by(desc(Bid.price_per_kg_paise)).limit(10)
    ).all()
    items = []
    for b in bids:
        buyer = db.get(User, b.buyer_id)
        items.append(
            {
                "bid_id": b.id,
                "buyer_name": buyer.full_name if buyer else "Buyer",
                "price_inr_kg": round(b.price_per_kg_paise / 100, 2),
                "quantity_kg": b.quantity_kg,
                "total_inr": round(b.total_amount_paise / 100, 2),
                "delivery_terms": b.delivery_terms,
                "status": b.status,
            }
        )
    return {"tool": "bids_for_listing", "listing_id": listing_id, "crop_name": lst.crop_name, "bids": items}


def tool_best_bid(db: Session, user_id: int, listing_id: Optional[int] = None) -> dict[str, Any]:
    if listing_id is None:
        lst = db.scalar(
            select(Listing)
            .where(Listing.farmer_id == user_id, Listing.status == "active")
            .order_by(desc(Listing.current_highest_bid_paise))
        )
        if not lst:
            lst = db.scalar(select(Listing).where(Listing.status == "active").order_by(desc(Listing.current_highest_bid_paise)))
    else:
        lst = db.get(Listing, listing_id)

    if not lst:
        return {"tool": "best_bid", "error": "No active listing found."}

    top_bid = db.scalar(
        select(Bid)
        .where(Bid.listing_id == lst.id, Bid.status != "rejected")
        .order_by(desc(Bid.price_per_kg_paise), desc(Bid.created_at))
    )
    if not top_bid:
        return {
            "tool": "best_bid",
            "listing_id": lst.id,
            "crop_name": lst.crop_name,
            "message": "No active bids on this listing yet.",
        }

    buyer = db.get(User, top_bid.buyer_id)
    return {
        "tool": "best_bid",
        "listing_id": lst.id,
        "crop_name": lst.crop_name,
        "recommended_bid_id": top_bid.id,
        "buyer_name": buyer.full_name if buyer else "Verified Buyer",
        "price_inr_kg": round(top_bid.price_per_kg_paise / 100, 2),
        "total_inr": round(top_bid.total_amount_paise / 100, 2),
        "delivery_terms": top_bid.delivery_terms,
        "min_price_inr_kg": round(lst.min_price_paise / 100, 2),
        "requires_explicit_confirmation": True,
    }


def tool_explain_rewards(db: Session, user_id: int) -> dict[str, Any]:
    user = db.get(User, user_id)
    pts = get_farmer_points(db, user_id) if user and user.role == "farmer" else 0
    return {
        "tool": "explain_rewards",
        "points_balance": pts,
        "value_inr": pts,
        "rules": REWARD_RULES,
        "policy": "Loyalty credits for equipment store discounts only (not cash or loans).",
    }


def tool_available_offers(db: Session) -> dict[str, Any]:
    offers = db.scalars(select(SponsorOffer).where(SponsorOffer.is_active.is_(True)).limit(6)).all()
    return {
        "tool": "available_offers",
        "offers": [
            {
                "sponsor": o.sponsor_name,
                "title": o.title,
                "category": o.category,
                "discount_pct": o.discount_pct,
                "promo_code": o.promo_code,
                "points_required": o.points_required,
            }
            for o in offers
        ],
    }


def tool_draft_listing(db: Session, user_id: int, message: str) -> dict[str, Any]:
    known_crops = ["Tomato", "Onion", "Rice", "Wheat", "Potato", "Cotton", "Sugarcane", "Ragi", "Turmeric", "Chilli", "Maize", "Banana"]
    crop = next((c for c in known_crops if c.lower() in message.lower()), "Tomato")
    qty_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|kilo|quintal|ton)?", message.lower())
    price_m = re.search(r"(?:at|@|rs|₹|rupees?)\s*(\d+(?:\.\d+)?)", message.lower())

    qty = float(qty_m.group(1)) if qty_m else 500.0
    if "quintal" in message.lower():
        qty *= 100
    price_inr = float(price_m.group(1)) if price_m else 30.0

    fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == user_id))
    district = fp.district if fp else "Kolar"
    state = fp.state if fp else "Karnataka"

    return {
        "tool": "draft_listing",
        "draft": {
            "crop_name": crop,
            "quantity_kg": qty,
            "min_price_paise": int(round(price_inr * 100)),
            "expected_price_paise": int(round(price_inr * 115)),
            "quality_grade": "A",
            "state": state,
            "district": district,
        },
        "requires_explicit_confirmation": True,
    }


def tool_platform_faq(query: str) -> dict[str, Any]:
    if not FAQ_PATH.exists():
        return {"tool": "platform_faq", "excerpt": "AgriConnect AI connects farmers directly with verified buyers."}
    text = FAQ_PATH.read_text(encoding="utf-8")
    sections = [s.strip() for s in text.split("\n## ") if s.strip()]
    q_words = set(re.findall(r"\w+", query.lower()))
    scored = []
    for sec in sections:
        s_words = set(re.findall(r"\w+", sec.lower()))
        overlap = len(q_words & s_words)
        scored.append((overlap, sec))
    scored.sort(key=lambda x: x[0], reverse=True)
    top_sections = [s for _, s in scored[:2]]
    return {
        "tool": "platform_faq",
        "source": "/docs/faq.md",
        "answers": top_sections,
    }
