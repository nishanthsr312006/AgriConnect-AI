from datetime import datetime, timezone
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.database import get_db, write_transaction
from app.models import Order, Product, SponsorOffer, User
from app.schemas import OrderCreate
from app.services.notifications import create_notification_sync, push_notification
from app.services.rewards import award_points, get_farmer_points
from app.socketio_mgr import emit_to_user

router = APIRouter(prefix="/api/equipment", tags=["equipment"])

POINT_VALUE_PAISE = 100  # 1 point = ₹1.00 discount credit


@router.get("/products")
def list_products(
    category: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    stmt = select(Product).where(Product.is_active.is_(True))
    if category and category != "all":
        stmt = stmt.where(Product.category == category)
    if search:
        q = f"%{search.strip()}%"
        stmt = stmt.where(Product.name.ilike(q) | Product.brand.ilike(q) | Product.description.ilike(q))
    products = db.scalars(stmt.order_by(Product.id.asc())).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "category": p.category,
            "brand": p.brand,
            "description": p.description,
            "price_paise": p.price_paise,
            "mrp_paise": p.mrp_paise,
            "stock": p.stock,
            "specs": p.specs,
            "image_url": p.image_url,
            "max_points_discount_pct": p.max_points_discount_pct,
        }
        for p in products
    ]


@router.get("/offers")
def list_sponsor_offers(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    offers = db.scalars(
        select(SponsorOffer).where(SponsorOffer.is_active.is_(True)).order_by(SponsorOffer.id.asc())
    ).all()
    result = []
    for o in offers:
        vu = o.valid_until
        if vu.tzinfo is None:
            vu = vu.replace(tzinfo=timezone.utc)
        if vu >= now:
            result.append(
                {
                    "id": o.id,
                    "sponsor_name": o.sponsor_name,
                    "title": o.title,
                    "description": o.description,
                    "category": o.category,
                    "product_id": o.product_id,
                    "discount_pct": o.discount_pct,
                    "max_discount_paise": o.max_discount_paise,
                    "points_required": o.points_required,
                    "promo_code": o.promo_code,
                    "valid_until": vu.isoformat(),
                }
            )
    return result


@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: OrderCreate,
    user: User = Depends(require_role("farmer", "admin")),
    db: Session = Depends(get_db),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    if payload.payment_method == "sandbox" and payload.simulate_outcome == "failure":
        raise HTTPException(status_code=402, detail="Sandbox payment failed. Try COD or retry payment.")

    new_points_balance = get_farmer_points(db, user.id) if user.role == "farmer" else 0
    notif = None

    with write_transaction(db):
        order_items = []
        subtotal_paise = 0
        max_points_discount_paise = 0
        categories_in_cart: set[str] = set()

        for item in payload.items:
            prod = db.get(Product, item.product_id)
            if not prod or not prod.is_active:
                raise HTTPException(status_code=404, detail=f"Product {item.product_id} not available")
            if prod.stock < item.quantity:
                raise HTTPException(status_code=400, detail=f"Insufficient stock for {prod.name}")
            line_total = prod.price_paise * item.quantity
            subtotal_paise += line_total
            max_points_discount_paise += int(line_total * prod.max_points_discount_pct / 100)
            categories_in_cart.add(prod.category)
            prod.stock -= item.quantity
            order_items.append(
                {
                    "product_id": prod.id,
                    "name": prod.name,
                    "category": prod.category,
                    "qty": item.quantity,
                    "unit_price_paise": prod.price_paise,
                    "line_total_paise": line_total,
                }
            )

        # Sponsor offer promo code
        sponsor_discount_paise = 0
        if payload.promo_code:
            offer = db.scalar(
                select(SponsorOffer).where(
                    SponsorOffer.promo_code == payload.promo_code.strip().upper(),
                    SponsorOffer.is_active.is_(True),
                )
            )
            if not offer:
                raise HTTPException(status_code=400, detail="Invalid or expired sponsor promo code")
            if user.role == "farmer" and new_points_balance < offer.points_required:
                raise HTTPException(
                    status_code=400,
                    detail=f"Offer requires at least {offer.points_required} reward points",
                )
            if offer.category != "all" and offer.category not in categories_in_cart:
                raise HTTPException(
                    status_code=400,
                    detail=f"Promo code {offer.promo_code} applies to {offer.category} items",
                )
            raw_disc = int(subtotal_paise * offer.discount_pct / 100)
            sponsor_discount_paise = min(raw_disc, offer.max_discount_paise)

        # Points redemption (configurable cap per product, never exceeds available balance)
        points_used = 0
        points_discount_paise = 0
        if payload.points_to_redeem > 0 and user.role == "farmer":
            if payload.points_to_redeem > new_points_balance:
                raise HTTPException(status_code=400, detail="Not enough reward points")
            cap_points = max_points_discount_paise // POINT_VALUE_PAISE
            points_used = min(payload.points_to_redeem, cap_points)
            points_discount_paise = points_used * POINT_VALUE_PAISE

        total_paise = max(0, subtotal_paise - sponsor_discount_paise - points_discount_paise)
        pay_ref = (
            f"SBX-EQ-{uuid.uuid4().hex[:8].upper()}"
            if payload.payment_method == "sandbox"
            else f"COD-{uuid.uuid4().hex[:8].upper()}"
        )

        order = Order(
            farmer_id=user.id,
            items=order_items,
            subtotal_paise=subtotal_paise,
            points_used=points_used,
            points_discount_paise=points_discount_paise,
            sponsor_discount_paise=sponsor_discount_paise,
            total_paise=total_paise,
            payment_method=payload.payment_method,
            payment_status="paid" if payload.payment_method == "sandbox" else "pending",
            order_status="confirmed" if payload.payment_method == "sandbox" else "placed",
            shipping_address=payload.shipping_address.strip(),
            payment_ref=pay_ref,
        )
        db.add(order)
        db.flush()

        if points_used > 0 and user.role == "farmer":
            _, new_points_balance, _ = award_points(
                db,
                user.id,
                -points_used,
                "points_redeemed",
                f"Redeemed {points_used} pts on Order #{order.id}",
                f"order-redeem-{order.id}",
                reference_type="order",
                reference_id=str(order.id),
            )

        notif = create_notification_sync(
            db,
            user.id,
            f"Equipment Order #{order.id} Placed",
            f"Total: ₹{total_paise / 100:,.2f} ({payload.payment_method.upper()}). Saved ₹{(points_discount_paise + sponsor_discount_paise) / 100:,.2f}!",
            ntype="order",
            data={"order_id": order.id},
        )

    if user.role == "farmer":
        await emit_to_user(user.id, "rewards_updated", {"points": new_points_balance})
    if notif:
        await push_notification(notif)

    return {
        "id": order.id,
        "items": order.items,
        "subtotal_paise": order.subtotal_paise,
        "points_used": order.points_used,
        "points_discount_paise": order.points_discount_paise,
        "sponsor_discount_paise": order.sponsor_discount_paise,
        "total_paise": order.total_paise,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "order_status": order.order_status,
        "payment_ref": order.payment_ref,
        "shipping_address": order.shipping_address,
        "created_at": order.created_at.isoformat(),
        "remaining_points": new_points_balance,
    }


@router.get("/orders")
def list_my_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Order).order_by(desc(Order.created_at))
    if user.role != "admin":
        stmt = stmt.where(Order.farmer_id == user.id)
    orders = db.scalars(stmt.limit(100)).all()
    return [
        {
            "id": o.id,
            "farmer_id": o.farmer_id,
            "items": o.items,
            "subtotal_paise": o.subtotal_paise,
            "points_used": o.points_used,
            "points_discount_paise": o.points_discount_paise,
            "sponsor_discount_paise": o.sponsor_discount_paise,
            "total_paise": o.total_paise,
            "payment_method": o.payment_method,
            "payment_status": o.payment_status,
            "order_status": o.order_status,
            "payment_ref": o.payment_ref,
            "shipping_address": o.shipping_address,
            "created_at": o.created_at.isoformat(),
        }
        for o in orders
    ]
