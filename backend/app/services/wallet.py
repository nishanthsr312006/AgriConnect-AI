from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Wallet, WalletLedger


def get_or_create_wallet(db: Session, buyer_id: int) -> Wallet:
    wallet = db.scalar(select(Wallet).where(Wallet.buyer_id == buyer_id))
    if not wallet:
        wallet = Wallet(buyer_id=buyer_id, balance_paise=0)
        db.add(wallet)
        db.flush()
    return wallet


def compute_ledger_sum(db: Session, wallet_id: int) -> int:
    total = db.scalar(
        select(func.coalesce(func.sum(WalletLedger.signed_amount_paise), 0)).where(
            WalletLedger.wallet_id == wallet_id,
            WalletLedger.status == "completed",
        )
    )
    return int(total or 0)


def record_wallet_entry(
    db: Session,
    wallet: Wallet,
    entry_type: str,
    signed_amount_paise: int,
    idempotency_key: str,
    description: str,
    reference_type: str = "topup",
    reference_id: str | None = None,
    status: str = "completed",
) -> tuple[WalletLedger, bool]:
    """Append to wallet_ledger and update cached balance atomically. Enforces ledger invariant."""
    existing = db.scalar(select(WalletLedger).where(WalletLedger.idempotency_key == idempotency_key))
    if existing:
        return existing, False

    current_balance = compute_ledger_sum(db, wallet.id)
    if status == "completed":
        new_balance = current_balance + signed_amount_paise
        if new_balance < 0:
            raise ValueError("Insufficient wallet balance")
    else:
        new_balance = current_balance

    entry = WalletLedger(
        wallet_id=wallet.id,
        entry_type=entry_type,
        signed_amount_paise=signed_amount_paise if status == "completed" else 0,
        balance_after_paise=new_balance,
        idempotency_key=idempotency_key,
        reference_type=reference_type,
        reference_id=reference_id,
        description=description,
        status=status,
    )
    db.add(entry)
    wallet.balance_paise = new_balance
    db.flush()
    return entry, True
