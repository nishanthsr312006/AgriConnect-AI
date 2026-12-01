export interface LanguageMeta {
  code: string;
  name: string;
  native: string;
  rtl: boolean;
  font: string;
}

export interface FarmerProfile {
  state: string;
  district: string;
  village: string;
  pin_code: string;
  land_size_acres: number;
  primary_crops: string[];
  kyc_status: string;
  profile_completed: boolean;
}

export interface BuyerProfile {
  business_name: string;
  business_type: string;
  gst_number: string;
  license_number: string;
  state: string;
  district: string;
  verification_status: string;
}

export interface User {
  id: number;
  phone: string | null;
  email: string | null;
  full_name: string;
  role: "farmer" | "buyer" | "admin";
  language: string;
  is_active: boolean;
  is_verified: boolean;
  is_demo: boolean;
  created_at: string;
  farmer_profile?: FarmerProfile | null;
  buyer_profile?: BuyerProfile | null;
  reward_points: number;
  wallet_balance_paise: number;
}

export interface Listing {
  id: number;
  farmer_id: number;
  farmer_name: string;
  crop_name: string;
  category: string;
  variety: string;
  quality_grade: "A+" | "A" | "B" | "C";
  quantity_kg: number;
  min_price_paise: number;
  expected_price_paise: number;
  current_highest_bid_paise: number | null;
  highest_bidder_id: number | null;
  harvest_date: string;
  mandi_id: number | null;
  mandi_name: string | null;
  state: string;
  district: string;
  image_url: string | null;
  description: string;
  status: "active" | "closed" | "cancelled" | "expired";
  expires_at: string;
  created_at: string;
  bid_count: number;
}

export interface Bid {
  id: number;
  listing_id: number;
  buyer_id: number;
  buyer_name: string;
  buyer_business: string;
  buyer_verified: boolean;
  price_per_kg_paise: number;
  quantity_kg: number;
  total_amount_paise: number;
  delivery_terms: string;
  status: "active" | "outbid" | "accepted" | "rejected" | "withdrawn";
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface Transaction {
  id: number;
  listing_id: number;
  bid_id: number;
  farmer_id: number;
  buyer_id: number;
  farmer_name: string;
  buyer_name: string;
  crop_name: string;
  quantity_kg: number;
  price_per_kg_paise: number;
  total_amount_paise: number;
  platform_fee_paise: number;
  net_farmer_paise: number;
  status: string;
  payment_method: string;
  payment_ref: string | null;
  created_at: string;
}

export interface WalletLedgerEntry {
  id: number;
  entry_type: string;
  signed_amount_paise: number;
  balance_after_paise: number;
  idempotency_key: string;
  reference_type: string;
  reference_id: string | null;
  description: string;
  status: string;
  created_at: string;
}

export interface Product {
  id: number;
  name: string;
  category: string;
  brand: string;
  description: string;
  price_paise: number;
  mrp_paise: number;
  stock: number;
  specs: Record<string, string>;
  image_url: string | null;
  max_points_discount_pct: number;
}

export interface SponsorOffer {
  id: number;
  sponsor_name: string;
  title: string;
  description: string;
  category: string;
  product_id: number | null;
  discount_pct: number;
  max_discount_paise: number;
  points_required: number;
  promo_code: string;
  valid_until: string;
  is_active?: boolean;
}

export interface NotificationItem {
  id: number;
  title: string;
  body: string;
  ntype: string;
  data: Record<string, unknown>;
  is_read: boolean;
  created_at: string;
}
