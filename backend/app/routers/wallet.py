import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db, write_transaction
from app.models import User, WalletLedger
from app.schemas import WalletLedgerOut, WalletRefundRequest, WalletTopupInit
from app.services.notifications import create_notification_sync, push_notification
from app.services.wallet import compute_ledger_sum, get_or_create_wallet, record_wallet_entry
from app.socketio_mgr import emit_to_user

router = APIRouter(prefix="/api/wallet", tags=["wallet"])


@router.get("")
def get_wallet(user: User = Depends(require_role("buyer")), db: Session = Depends(get_db)):
    wallet = get_or_create_wallet(db, user.id)
    db.commit()
    computed = compute_ledger_sum(db, wallet.id)
    entries = db.scalars(
        select(WalletLedger)
        .where(WalletLedger.wallet_id == wallet.id)
        .order_by(desc(WalletLedger.id))
        .limit(100)
    ).all()
    return {
        "wallet_id": wallet.id,
        "balance_paise": wallet.balance_paise,
        "ledger_sum_paise": computed,
        "invariant_ok": wallet.balance_paise == computed,
        "low_balance_threshold_paise": wallet.low_balance_threshold_paise,
        "is_low_balance": wallet.balance_paise < wallet.low_balance_threshold_paise,
        "ledger": [WalletLedgerOut.model_validate(e).model_dump(mode="json") for e in entries],
    }


@router.post("/topup")
async def topup_wallet(
    payload: WalletTopupInit,
    user: User = Depends(require_role("buyer")),
    db: Session = Depends(get_db),
):
    notif = None
    with write_transaction(db):
        wallet = get_or_create_wallet(db, user.id)
        if payload.simulate_outcome == "failure":
            entry, _ = record_wallet_entry(
                db,
                wallet,
                "credit",
                0,
                payload.idempotency_key,
                f"Sandbox gateway payment failed (₹{payload.amount_paise / 100:,.2f})",
                reference_type="sandbox_gateway",
                reference_id=f"FAIL-{uuid.uuid4().hex[:8].upper()}",
                status="failed",
            )
            raise HTTPException(status_code=402, detail="Sandbox payment declined by simulated bank")

        ref = f"SBX-{uuid.uuid4().hex[:10].upper()}"
        entry, created = record_wallet_entry(
            db,
            wallet,
            "credit",
            payload.amount_paise,
            payload.idempotency_key,
            f"Wallet top-up via Sandbox Gateway ({ref})",
            reference_type="sandbox_gateway",
            reference_id=ref,
            status="completed",
        )
        if created:
            notif = create_notification_sync(
                db,
                user.id,
                "Wallet Top-Up Successful",
                f"Added ₹{payload.amount_paise / 100:,.2f} to your trading wallet. New balance: ₹{wallet.balance_paise / 100:,.2f}.",
                ntype="wallet",
                data={"amount_paise": payload.amount_paise, "receipt_ref": ref},
            )

    await emit_to_user(user.id, "wallet_updated", {"balance_paise": wallet.balance_paise})
    if notif:
        await push_notification(notif)

    return {
        "status": "success",
        "receipt_ref": entry.reference_id,
        "amount_paise": payload.amount_paise,
        "balance_paise": wallet.balance_paise,
        "entry": WalletLedgerOut.model_validate(entry).model_dump(mode="json"),
    }


@router.post("/refund")
async def refund_wallet(
    payload: WalletRefundRequest,
    user: User = Depends(require_role("buyer")),
    db: Session = Depends(get_db),
):
    with write_transaction(db):
        wallet = get_or_create_wallet(db, user.id)
        if wallet.balance_paise < payload.amount_paise:
            raise HTTPException(status_code=400, detail="Insufficient balance to refund/withdraw")

        ref = f"REF-{uuid.uuid4().hex[:10].upper()}"
        entry, _ = record_wallet_entry(
            db,
            wallet,
            "refund",
            -payload.amount_paise,
            payload.idempotency_key,
            f"{payload.reason} ({ref})",
            reference_type="refund",
            reference_id=ref,
            status="completed",
        )

    await emit_to_user(user.id, "wallet_updated", {"balance_paise": wallet.balance_paise})
    return {
        "status": "refunded",
        "receipt_ref": entry.reference_id,
        "balance_paise": wallet.balance_paise,
        "entry": WalletLedgerOut.model_validate(entry).model_dump(mode="json"),
    }


@router.get("/receipts/{entry_id}")
def get_receipt(entry_id: int, user: User = Depends(require_role("buyer")), db: Session = Depends(get_db)):
    wallet = get_or_create_wallet(db, user.id)
    entry = db.get(WalletLedger, entry_id)
    if not entry or entry.wallet_id != wallet.id:
        raise HTTPException(status_code=404, detail="Receipt not found")
    return {
        "receipt_no": f"AC-RCP-{entry.id:06d}",
        "buyer_name": user.full_name,
        "buyer_phone": user.phone,
        "entry_type": entry.entry_type,
        "amount_paise": abs(entry.signed_amount_paise),
        "balance_after_paise": entry.balance_after_paise,
        "reference_id": entry.reference_id,
        "description": entry.description,
        "status": entry.status,
        "created_at": entry.created_at.isoformat(),
    }
