import sys
from datetime import date, timedelta
from typing import Any, Optional
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT
from app.models import Bid, Listing, Mandi, PriceHistory

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.forecaster import DISTRICT_COORDS, forecast_crop, haversine_km, load_metrics, train_all_from_db


def get_crop_list(db: Session) -> list[str]:
    crops = db.scalars(select(PriceHistory.crop_name).distinct().order_by(PriceHistory.crop_name)).all()
    return list(crops)


def get_market_prices(
    db: Session,
    crop_name: str,
    state: Optional[str] = None,
    days: int = 30,
) -> dict[str, Any]:
    """Retrieve historical and latest mandi prices for a crop from the DB."""
    stmt = (
        select(PriceHistory, Mandi)
        .join(Mandi, Mandi.id == PriceHistory.mandi_id)
        .where(PriceHistory.crop_name.ilike(crop_name.strip()))
    )
    if state:
        stmt = stmt.where(Mandi.state.ilike(f"%{state.strip()}%"))

    cutoff = date.today() - timedelta(days=days)
    stmt = stmt.where(PriceHistory.date >= cutoff).order_by(PriceHistory.date.asc())
    rows = db.execute(stmt).all()

    if not rows:
        return {"crop_name": crop_name, "mandis": [], "history": [], "data_source": "none", "as_of_date": None}

    latest_by_mandi: dict[int, dict[str, Any]] = {}
    daily_agg: dict[str, list[int]] = {}
    source_label = rows[-1][0].source
    is_synthetic = rows[-1][0].is_synthetic
    latest_date = rows[-1][0].date

    for ph, m in rows:
        d_str = ph.date.isoformat()
        daily_agg.setdefault(d_str, []).append(ph.modal_price_paise)
        latest_by_mandi[m.id] = {
            "mandi_id": m.id,
            "mandi_name": m.name,
            "state": m.state,
            "district": m.district,
            "date": d_str,
            "min_price_paise": ph.min_price_paise,
            "modal_price_paise": ph.modal_price_paise,
            "max_price_paise": ph.max_price_paise,
            "arrivals_tonnes": ph.arrivals_tonnes,
        }

    history_series = [
        {
            "date": dt,
            "avg_modal_paise": int(round(sum(vals) / len(vals))),
            "min_paise": min(vals),
            "max_paise": max(vals),
        }
        for dt, vals in sorted(daily_agg.items())
    ]

    mandis_sorted = sorted(latest_by_mandi.values(), key=lambda x: x["modal_price_paise"], reverse=True)
    return {
        "crop_name": rows[-1][0].crop_name,
        "as_of_date": latest_date.isoformat(),
        "is_synthetic": is_synthetic,
        "data_source": "Synthetic Agmarknet-style Seasonal Dataset" if is_synthetic else source_label,
        "mandis": mandis_sorted,
        "history": history_series,
    }


def get_crop_forecast(db: Session, crop_name: str, horizon_days: int = 30) -> dict[str, Any]:
    rows = db.execute(
        select(
            PriceHistory.date,
            func.avg(PriceHistory.modal_price_paise).label("modal_price_paise"),
            func.avg(PriceHistory.arrivals_tonnes).label("arrivals_tonnes"),
            func.max(PriceHistory.source).label("source"),
            func.max(PriceHistory.is_synthetic).label("is_synthetic"),
        )
        .where(PriceHistory.crop_name.ilike(crop_name.strip()))
        .group_by(PriceHistory.date)
        .order_by(PriceHistory.date.asc())
    ).all()

    if not rows:
        return {"error": f"No historical market data found for {crop_name}"}

    history = [
        {
            "date": r.date,
            "modal_price_paise": float(r.modal_price_paise),
            "arrivals_tonnes": float(r.arrivals_tonnes),
        }
        for r in rows
    ]
    res = forecast_crop(rows[0].source and crop_name.strip().title(), history, horizon_days=horizon_days)
    is_synth = bool(rows[-1].is_synthetic)
    res["is_synthetic"] = is_synth
    res["data_source"] = "Synthetic Agmarknet-style Seasonal Model + XGBoost" if is_synth else f"{rows[-1].source} + XGBoost"
    return res


def recommend_best_market(
    db: Session,
    crop_name: str,
    district: str = "Kolar",
    quantity_kg: float = 1000.0,
) -> dict[str, Any]:
    """Compare mandis by modal price net of distance-based transport cost."""
    data = get_market_prices(db, crop_name, days=14)
    if not data["mandis"]:
        return {"error": f"No mandi quotes found for {crop_name}"}

    origin = DISTRICT_COORDS.get(district, DISTRICT_COORDS["Bengaluru Rural"])
    mandis_db = {m.id: m for m in db.scalars(select(Mandi)).all()}

    ranked = []
    for item in data["mandis"]:
        m = mandis_db.get(item["mandi_id"])
        dist_km = haversine_km(origin[0], origin[1], m.latitude, m.longitude) if m else 50.0
        # Transport cost model: ₹0.30/kg handling + ₹0.004/kg per km
        transport_paise_per_kg = int(round(30 + dist_km * 0.40))
        net_price_paise = item["modal_price_paise"] - transport_paise_per_kg
        ranked.append(
            {
                **item,
                "distance_km": dist_km,
                "transport_cost_paise_per_kg": transport_paise_per_kg,
                "net_price_paise_per_kg": net_price_paise,
                "estimated_net_total_paise": int(round(net_price_paise * quantity_kg)),
            }
        )

    ranked.sort(key=lambda x: x["net_price_paise_per_kg"], reverse=True)
    return {
        "crop_name": data["crop_name"],
        "origin_district": district,
        "quantity_kg": quantity_kg,
        "as_of_date": data["as_of_date"],
        "data_source": data["data_source"],
        "is_synthetic": data["is_synthetic"],
        "best_market": ranked[0],
        "ranked_markets": ranked,
    }


def get_demand_trends(db: Session) -> list[dict[str, Any]]:
    """Compute live platform demand index from active listings and bid activity."""
    rows = db.execute(
        select(
            Listing.crop_name,
            func.count(func.distinct(Listing.id)).label("listing_count"),
            func.count(Bid.id).label("bid_count"),
            func.avg(Listing.current_highest_bid_paise).label("avg_highest_bid"),
            func.avg(Listing.min_price_paise).label("avg_min_price"),
        )
        .outerjoin(Bid, Bid.listing_id == Listing.id)
        .group_by(Listing.crop_name)
    ).all()

    trends = []
    for r in rows:
        bids_per_listing = (r.bid_count / max(1, r.listing_count))
        premium_pct = 0.0
        if r.avg_highest_bid and r.avg_min_price:
            premium_pct = ((r.avg_highest_bid - r.avg_min_price) / r.avg_min_price) * 100
        demand_score = min(100, int(round(35 + bids_per_listing * 18 + max(0, premium_pct) * 1.5)))
        trends.append(
            {
                "crop_name": r.crop_name,
                "active_listings": int(r.listing_count),
                "total_bids": int(r.bid_count),
                "bids_per_listing": round(bids_per_listing, 2),
                "avg_premium_pct": round(premium_pct, 1),
                "demand_index": demand_score,
                "demand_label": "High" if demand_score >= 70 else ("Moderate" if demand_score >= 45 else "Steady"),
            }
        )
    trends.sort(key=lambda x: x["demand_index"], reverse=True)
    return trends


def ensure_models_trained(db: Session) -> dict[str, Any]:
    metrics = load_metrics()
    if not metrics:
        metrics = train_all_from_db(db)
    return metrics
