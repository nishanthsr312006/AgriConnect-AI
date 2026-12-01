from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import RewardLedger, User

REWARD_RULES = {
    "registration": 100,
    "profile_complete": 150,
    "listing_created": 25,
    "transaction_completed": 100,
    "accurate_info_bonus": 50,
}


def get_farmer_points(db: Session, farmer_id: int) -> int:
    total = db.scalar(
        select(func.coalesce(func.sum(RewardLedger.points), 0)).where(RewardLedger.farmer_id == farmer_id)
    )
    return int(total or 0)


def award_points(
    db: Session,
    farmer_id: int,
    points: int,
    event_type: str,
    description: str,
    idempotency_key: str,
    reference_type: str = "system",
    reference_id: str | None = None,
) -> tuple[RewardLedger, int, bool]:
    """Append points to farmer reward ledger idempotently. Returns (entry, new_balance, created)."""
    existing = db.scalar(select(RewardLedger).where(RewardLedger.idempotency_key == idempotency_key))
    if existing:
        return existing, get_farmer_points(db, farmer_id), False

    user = db.get(User, farmer_id)
    if not user or user.role != "farmer":
        raise ValueError("Reward points apply to farmers only")

    if points < 0:
        current = get_farmer_points(db, farmer_id)
        if current + points < 0:
            raise ValueError("Insufficient reward points")

    entry = RewardLedger(
        farmer_id=farmer_id,
        points=points,
        event_type=event_type,
        reference_type=reference_type,
        reference_id=reference_id,
        description=description,
        idempotency_key=idempotency_key,
    )
    db.add(entry)
    db.flush()
    new_balance = get_farmer_points(db, farmer_id)
    return entry, new_balance, True
