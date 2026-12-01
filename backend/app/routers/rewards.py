from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db
from app.models import RewardLedger, User
from app.services.rewards import REWARD_RULES, get_farmer_points

router = APIRouter(prefix="/api/rewards", tags=["rewards"])

MILESTONES = [
    {"tier": "Sprout", "min_points": 0, "perks": "Free crop listings & basic mandi alerts"},
    {"tier": "Harvest Pro", "min_points": 300, "perks": "Up to 25% equipment discount via points + priority AI insights"},
    {"tier": "Kisan Gold", "min_points": 750, "perks": "Unlock all sponsor subsidies + featured listing badge"},
    {"tier": "Mandi Champion", "min_points": 1500, "perks": "Maximum sponsor discount caps + priority buyer matching"},
]


@router.get("")
def get_my_rewards(user: User = Depends(require_role("farmer")), db: Session = Depends(get_db)):
    balance = get_farmer_points(db, user.id)
    entries = db.scalars(
        select(RewardLedger)
        .where(RewardLedger.farmer_id == user.id)
        .order_by(desc(RewardLedger.id))
        .limit(100)
    ).all()

    current_tier = MILESTONES[0]
    next_tier = None
    for m in MILESTONES:
        if balance >= m["min_points"]:
            current_tier = m
        elif next_tier is None:
            next_tier = m

    return {
        "points_balance": balance,
        "point_value_paise": 100,  # 1 loyalty point = ₹1.00 discount credit (never cash/loan)
        "note": "Reward points are loyalty discount credits for the equipment store only, never cash or loans.",
        "rules": REWARD_RULES,
        "current_tier": current_tier,
        "next_tier": next_tier,
        "milestones": MILESTONES,
        "ledger": [
            {
                "id": e.id,
                "points": e.points,
                "event_type": e.event_type,
                "description": e.description,
                "reference_type": e.reference_type,
                "reference_id": e.reference_id,
                "created_at": e.created_at.isoformat(),
            }
            for e in entries
        ],
    }
