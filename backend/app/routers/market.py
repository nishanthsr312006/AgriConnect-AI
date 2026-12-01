from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db
from app.models import User
from app.services.market_intel import (
    ensure_models_trained,
    get_crop_forecast,
    get_crop_list,
    get_demand_trends,
    get_market_prices,
    recommend_best_market,
)
from ml.forecaster import train_all_from_db

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/crops")
def list_crops(db: Session = Depends(get_db)):
    return {"crops": get_crop_list(db)}


@router.get("/prices")
def market_prices(
    crop: str = Query(default="Tomato"),
    state: Optional[str] = None,
    days: int = Query(default=90, ge=7, le=190),
    db: Session = Depends(get_db),
):
    return get_market_prices(db, crop, state=state, days=days)


@router.get("/forecast")
def market_forecast(
    crop: str = Query(default="Tomato"),
    horizon_days: int = Query(default=30, ge=7, le=30),
    db: Session = Depends(get_db),
):
    return get_crop_forecast(db, crop, horizon_days=horizon_days)


@router.get("/recommend")
def market_recommend(
    crop: str = Query(default="Tomato"),
    district: str = Query(default="Kolar"),
    quantity_kg: float = Query(default=1000.0, gt=0),
    db: Session = Depends(get_db),
):
    return recommend_best_market(db, crop, district=district, quantity_kg=quantity_kg)


@router.get("/demand")
def demand_trends(db: Session = Depends(get_db)):
    return {"trends": get_demand_trends(db)}


@router.get("/models/metrics")
def model_metrics(db: Session = Depends(get_db)):
    return {"metrics": ensure_models_trained(db)}


@router.post("/models/retrain")
def retrain_models(
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    metrics = train_all_from_db(db)
    return {"status": "retrained", "metrics": metrics}
