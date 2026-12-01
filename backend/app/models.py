from datetime import date, datetime, timezone
from typing import Any, Optional
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), unique=True, index=True, nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(120), unique=True, index=True, nullable=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # farmer | buyer | admin
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    farmer_profile: Mapped[Optional["FarmerProfile"]] = relationship(back_populates="user", uselist=False)
    buyer_profile: Mapped[Optional["BuyerProfile"]] = relationship(
        back_populates="user",
        foreign_keys="[BuyerProfile.user_id]",
        uselist=False,
    )
    wallet: Mapped[Optional["Wallet"]] = relationship(back_populates="buyer", uselist=False)


class OtpCode(Base):
    __tablename__ = "otp_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    phone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(10), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FarmerProfile(Base):
    __tablename__ = "farmer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    state: Mapped[str] = mapped_column(String(60), default="Karnataka", nullable=False)
    district: Mapped[str] = mapped_column(String(60), default="Bengaluru Rural", nullable=False)
    village: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    pin_code: Mapped[str] = mapped_column(String(12), default="", nullable=False)
    land_size_acres: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    primary_crops: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    kyc_status: Mapped[str] = mapped_column(String(20), default="basic", nullable=False)
    profile_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="farmer_profile")


class BuyerProfile(Base):
    __tablename__ = "buyer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    business_name: Mapped[str] = mapped_column(String(160), nullable=False)
    business_type: Mapped[str] = mapped_column(String(60), default="Aggregator", nullable=False)
    gst_number: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    license_number: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    state: Mapped[str] = mapped_column(String(60), default="Karnataka", nullable=False)
    district: Mapped[str] = mapped_column(String(60), default="Bengaluru Urban", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    verified_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="buyer_profile", foreign_keys=[user_id])


class Mandi(Base):
    __tablename__ = "mandis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    state: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    district: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    market_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)


class Listing(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    crop_name: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="Vegetables", nullable=False)
    variety: Mapped[str] = mapped_column(String(80), default="Standard", nullable=False)
    quality_grade: Mapped[str] = mapped_column(String(10), default="A", nullable=False)
    quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    min_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    current_highest_bid_paise: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    highest_bidder_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    harvest_date: Mapped[date] = mapped_column(Date, nullable=False)
    mandi_id: Mapped[Optional[int]] = mapped_column(ForeignKey("mandis.id"), nullable=True)
    state: Mapped[str] = mapped_column(String(60), default="Karnataka", nullable=False, index=True)
    district: Mapped[str] = mapped_column(String(60), default="Bengaluru Rural", nullable=False, index=True)
    image_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Bid(Base):
    __tablename__ = "bids"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True, nullable=False)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    price_per_kg_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    total_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_terms: Mapped[str] = mapped_column(String(120), default="Farm Gate Pickup", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id"), unique=True, nullable=False)
    bid_id: Mapped[int] = mapped_column(ForeignKey("bids.id"), unique=True, nullable=False)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    crop_name: Mapped[str] = mapped_column(String(60), nullable=False)
    quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    price_per_kg_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    total_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    platform_fee_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    net_farmer_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending_payment", index=True, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), default="wallet", nullable=False)
    payment_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    balance_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    low_balance_threshold_paise: Mapped[int] = mapped_column(Integer, default=500000, nullable=False)  # Rs 5000
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    buyer: Mapped["User"] = relationship(back_populates="wallet")


class WalletLedger(Base):
    __tablename__ = "wallet_ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id", ondelete="CASCADE"), index=True, nullable=False)
    entry_type: Mapped[str] = mapped_column(String(20), nullable=False)  # credit | debit | refund
    signed_amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    reference_type: Mapped[str] = mapped_column(String(40), default="topup", nullable=False)
    reference_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="completed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class RewardLedger(Base):
    __tablename__ = "reward_ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    reference_type: Mapped[str] = mapped_column(String(40), default="system", nullable=False)
    reference_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)  # tools | seeds | fertilizers | equipment
    brand: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    mrp_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    specs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    max_points_discount_pct: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SponsorOffer(Base):
    __tablename__ = "sponsor_offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sponsor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="all", nullable=False)
    product_id: Mapped[Optional[int]] = mapped_column(ForeignKey("products.id"), nullable=True)
    discount_pct: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    max_discount_paise: Mapped[int] = mapped_column(Integer, default=50000, nullable=False)
    points_required: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    promo_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    subtotal_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    points_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    points_discount_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sponsor_discount_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(20), default="cod", nullable=False)  # sandbox | cod
    payment_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    order_status: Mapped[str] = mapped_column(String(20), default="placed", nullable=False)
    shipping_address: Mapped[str] = mapped_column(Text, default="", nullable=False)
    payment_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    ntype: Mapped[str] = mapped_column(String(40), default="info", nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PriceHistory(Base):
    __tablename__ = "price_history"
    __table_args__ = (
        UniqueConstraint("crop_name", "mandi_id", "date", name="uq_price_history_crop_mandi_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    crop_name: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    mandi_id: Mapped[int] = mapped_column(ForeignKey("mandis.id", ondelete="CASCADE"), index=True, nullable=False)
    state: Mapped[str] = mapped_column(String(60), nullable=False)
    district: Mapped[str] = mapped_column(String(60), nullable=False)
    date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    min_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    modal_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    max_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    arrivals_tonnes: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str] = mapped_column(String(80), default="synthetic_agmarknet_model", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
