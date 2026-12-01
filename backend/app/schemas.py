from datetime import date, datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


# --- Auth & Users ---
class OTPRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=20)
    language: str = "en"


class OTPVerifyRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=20)
    code: str = Field(..., min_length=4, max_length=8)
    full_name: Optional[str] = None
    language: str = "en"
    state: Optional[str] = "Karnataka"
    district: Optional[str] = "Bengaluru Rural"
    village: Optional[str] = ""
    land_size_acres: Optional[float] = 2.0
    primary_crops: Optional[list[str]] = None


class BuyerRegisterRequest(BaseModel):
    phone: str = Field(..., min_length=8, max_length=20)
    email: Optional[str] = None
    password: str = Field(..., min_length=6)
    full_name: str = Field(..., min_length=2)
    language: str = "en"
    business_name: str = Field(..., min_length=2)
    business_type: str = "Wholesale Aggregator"
    gst_number: str = ""
    license_number: str = ""
    state: str = "Karnataka"
    district: str = "Bengaluru Urban"


class PasswordLoginRequest(BaseModel):
    identifier: str  # phone or email
    password: str


class LanguageUpdateRequest(BaseModel):
    language: str = Field(..., min_length=2, max_length=10)


class FarmerProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    village: Optional[str] = None
    pin_code: Optional[str] = None
    land_size_acres: Optional[float] = None
    primary_crops: Optional[list[str]] = None
    language: Optional[str] = None


class FarmerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    state: str
    district: str
    village: str
    pin_code: str
    land_size_acres: float
    primary_crops: list[str]
    kyc_status: str
    profile_completed: bool


class BuyerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    business_name: str
    business_type: str
    gst_number: str
    license_number: str
    state: str
    district: str
    verification_status: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    phone: Optional[str]
    email: Optional[str]
    full_name: str
    role: str
    language: str
    is_active: bool
    is_verified: bool
    is_demo: bool
    created_at: datetime
    farmer_profile: Optional[FarmerProfileOut] = None
    buyer_profile: Optional[BuyerProfileOut] = None
    reward_points: int = 0
    wallet_balance_paise: int = 0


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    is_new_user: bool = False
    points_awarded: int = 0


# --- Listings & Bids ---
class ListingCreate(BaseModel):
    crop_name: str
    category: str = "Vegetables"
    variety: str = "Standard"
    quality_grade: Literal["A+", "A", "B", "C"] = "A"
    quantity_kg: float = Field(..., gt=0)
    min_price_paise: int = Field(..., gt=0)
    expected_price_paise: int = Field(..., gt=0)
    harvest_date: date
    mandi_id: Optional[int] = None
    state: str = "Karnataka"
    district: str = "Bengaluru Rural"
    image_url: Optional[str] = None
    description: str = ""
    duration_hours: int = Field(default=72, ge=1, le=720)


class ListingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    farmer_id: int
    farmer_name: str = ""
    crop_name: str
    category: str
    variety: str
    quality_grade: str
    quantity_kg: float
    min_price_paise: int
    expected_price_paise: int
    current_highest_bid_paise: Optional[int]
    highest_bidder_id: Optional[int]
    harvest_date: date
    mandi_id: Optional[int]
    mandi_name: Optional[str] = None
    state: str
    district: str
    image_url: Optional[str]
    description: str
    status: str
    expires_at: datetime
    created_at: datetime
    bid_count: int = 0


class BidCreate(BaseModel):
    price_per_kg_paise: int = Field(..., gt=0)
    quantity_kg: Optional[float] = Field(default=None, gt=0)
    delivery_terms: str = "Farm Gate Pickup"


class BidOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    listing_id: int
    buyer_id: int
    buyer_name: str = ""
    buyer_business: str = ""
    buyer_verified: bool = False
    price_per_kg_paise: int
    quantity_kg: float
    total_amount_paise: int
    delivery_terms: str
    status: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    listing_id: int
    bid_id: int
    farmer_id: int
    buyer_id: int
    farmer_name: str = ""
    buyer_name: str = ""
    crop_name: str
    quantity_kg: float
    price_per_kg_paise: int
    total_amount_paise: int
    platform_fee_paise: int
    net_farmer_paise: int
    status: str
    payment_method: str
    payment_ref: Optional[str]
    created_at: datetime


# --- Wallet ---
class WalletTopupInit(BaseModel):
    amount_paise: int = Field(..., ge=10000, le=50000000)  # min Rs 100
    idempotency_key: str = Field(..., min_length=6, max_length=120)
    simulate_outcome: Literal["success", "failure"] = "success"


class WalletRefundRequest(BaseModel):
    amount_paise: int = Field(..., ge=100)
    idempotency_key: str = Field(..., min_length=6, max_length=120)
    reason: str = "Wallet withdrawal refund"


class WalletLedgerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    entry_type: str
    signed_amount_paise: int
    balance_after_paise: int
    idempotency_key: str
    reference_type: str
    reference_id: Optional[str]
    description: str
    status: str
    created_at: datetime


# --- Equipment & Orders ---
class CartItemIn(BaseModel):
    product_id: int
    quantity: int = Field(..., ge=1, le=100)


class OrderCreate(BaseModel):
    items: list[CartItemIn]
    promo_code: Optional[str] = None
    points_to_redeem: int = Field(default=0, ge=0)
    payment_method: Literal["sandbox", "cod"] = "cod"
    simulate_outcome: Literal["success", "failure"] = "success"
    shipping_address: str = Field(..., min_length=5)


class SponsorOfferIn(BaseModel):
    sponsor_name: str
    title: str
    description: str = ""
    category: str = "all"
    product_id: Optional[int] = None
    discount_pct: int = Field(..., ge=1, le=90)
    max_discount_paise: int = Field(..., ge=100)
    points_required: int = Field(default=0, ge=0)
    promo_code: str
    valid_days: int = Field(default=60, ge=1, le=365)
    is_active: bool = True


# --- Agent ---
class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    language: Optional[str] = None
    context: dict[str, Any] = Field(default_factory=dict)
