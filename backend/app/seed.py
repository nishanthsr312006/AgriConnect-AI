from datetime import date, datetime, timedelta, timezone
import csv
import math
import random
from pathlib import Path
from sqlalchemy import select, func

from app.assets_gen import crop_image_url, product_image_url
from app.auth import hash_password
from app.config import REPO_ROOT
from app.database import Base, SessionLocal, engine
from app.models import (
    Bid,
    BuyerProfile,
    FarmerProfile,
    Listing,
    Mandi,
    Notification,
    Order,
    PriceHistory,
    Product,
    RewardLedger,
    SponsorOffer,
    Transaction,
    User,
)
from app.services.rewards import REWARD_RULES, award_points
from app.services.wallet import get_or_create_wallet, record_wallet_entry

MANDIS_DATA = [
    ("Kolar APMC", "Karnataka", "Kolar", 13.1362, 78.1291, "KA-KLR"),
    ("Yeshwanthpur APMC", "Karnataka", "Bengaluru Urban", 13.0285, 77.5409, "KA-BLR"),
    ("Bandipalya APMC", "Karnataka", "Mysuru", 12.2662, 76.6476, "KA-MYS"),
    ("Mandya APMC", "Karnataka", "Mandya", 12.5218, 76.8951, "KA-MDY"),
    ("Hassan APMC", "Karnataka", "Hassan", 13.0033, 76.1004, "KA-HSN"),
    ("Hubballi APMC", "Karnataka", "Dharwad", 15.3647, 75.1240, "KA-HBL"),
    ("Belagavi APMC", "Karnataka", "Belagavi", 15.8497, 74.4977, "KA-BGM"),
    ("Chikballapur APMC", "Karnataka", "Chikballapur", 13.4355, 77.7315, "KA-CBP"),
    ("Lasalgaon APMC", "Maharashtra", "Nashik", 20.1436, 74.2392, "MH-LSG"),
    ("Guntur Chilli Yard", "Andhra Pradesh", "Guntur", 16.3067, 80.4365, "AP-GNT"),
    ("Koyambedu Market", "Tamil Nadu", "Chennai", 13.0694, 80.1948, "TN-CHN"),
    ("Azadpur Mandi", "Delhi", "New Delhi", 28.7077, 77.1753, "DL-AZP"),
]

CROPS_META = {
    "Tomato": ("Vegetables", "Natti / Hybrid", 2600, 700, 0.28),
    "Onion": ("Vegetables", "Bellary Red", 3200, 800, 0.22),
    "Rice": ("Grains", "Sona Masoori", 4800, 500, 0.12),
    "Wheat": ("Grains", "Sharbati", 3100, 350, 0.10),
    "Potato": ("Vegetables", "Kufri Jyoti", 2400, 450, 0.16),
    "Cotton": ("Cash Crops", "DCH-32 Long Staple", 7200, 800, 0.14),
    "Sugarcane": ("Cash Crops", "CO-86032", 340, 45, 0.08),
    "Ragi": ("Millets", "GPU-28", 4100, 400, 0.11),
    "Turmeric": ("Spices", "Erode / Salem", 13500, 1800, 0.18),
    "Chilli": ("Spices", "Byadgi Dabbi", 18500, 2400, 0.20),
    "Maize": ("Grains", "Yellow Dent", 2250, 300, 0.13),
    "Banana": ("Fruits", "Yelakki", 4600, 900, 0.19),
}

FARMER_SEEDS = [
    ("9876543210", "Ramesh Gowda", "kn", "Karnataka", "Kolar", "Malur", 4.5, ["Tomato", "Onion", "Ragi"]),
    ("9876543211", "Lakshmi Devi", "kn", "Karnataka", "Mandya", "Maddur", 3.2, ["Rice", "Sugarcane", "Banana"]),
    ("9876543212", "Basavaraj Patil", "kn", "Karnataka", "Belagavi", "Gokak", 8.0, ["Sugarcane", "Maize", "Cotton"]),
    ("9876543213", "Suresh Reddy", "te", "Karnataka", "Chikballapur", "Sidlaghatta", 5.0, ["Tomato", "Potato", "Onion"]),
    ("9876543214", "Manjunath Naik", "kn", "Karnataka", "Hassan", "Arsikere", 6.5, ["Potato", "Ragi", "Banana"]),
    ("9876543215", "Kavitha Kulkarni", "kn", "Karnataka", "Dharwad", "Kalghatgi", 7.2, ["Chilli", "Cotton", "Onion"]),
    ("9876543216", "Shivanandappa", "kn", "Karnataka", "Mysuru", "Nanjangud", 4.0, ["Banana", "Turmeric", "Rice"]),
    ("9876543217", "Ningappa Biradar", "kn", "Karnataka", "Belagavi", "Athani", 9.5, ["Sugarcane", "Wheat", "Maize"]),
    ("9876543218", "Anitha Kumari", "kn", "Karnataka", "Bengaluru Rural", "Devanahalli", 2.8, ["Tomato", "Ragi", "Banana"]),
    ("9876543219", "Venkatesh Murthy", "kn", "Karnataka", "Kolar", "Mulbagal", 5.5, ["Tomato", "Onion", "Potato"]),
    ("9876543220", "Parvathamma", "kn", "Karnataka", "Mandya", "Pandavapura", 3.0, ["Rice", "Sugarcane"]),
    ("9876543221", "Mallikarjunappa", "kn", "Karnataka", "Dharwad", "Navalgund", 10.0, ["Cotton", "Chilli", "Wheat"]),
    ("9876543222", "Prakash Hegde", "kn", "Karnataka", "Hassan", "Belur", 4.2, ["Maize", "Turmeric", "Potato"]),
    ("9876543223", "Geetha Bai", "kn", "Karnataka", "Mysuru", "T. Narasipura", 3.5, ["Rice", "Turmeric", "Banana"]),
    ("9876543224", "Harishankar Yadav", "hi", "Karnataka", "Bengaluru Rural", "Hoskote", 3.8, ["Tomato", "Onion", "Maize"]),
    ("9876543225", "Rajesh Pawar", "mr", "Maharashtra", "Nashik", "Niphad", 6.0, ["Onion", "Tomato", "Wheat"]),
    ("9876543226", "Sunita Deshmukh", "mr", "Maharashtra", "Nashik", "Sinnar", 5.2, ["Onion", "Maize"]),
    ("9876543227", "Muthukumar S", "ta", "Tamil Nadu", "Chennai", "Tiruvallur", 4.4, ["Rice", "Banana", "Turmeric"]),
    ("9876543228", "Srinivas Rao", "te", "Andhra Pradesh", "Guntur", "Tenali", 7.5, ["Chilli", "Cotton", "Rice"]),
    ("9876543229", "Gurpreet Singh", "pa", "Delhi", "New Delhi", "Narela", 11.0, ["Wheat", "Rice", "Potato"]),
    ("9876543230", "Channabasavaiah", "kn", "Karnataka", "Chikballapur", "Gauribidanur", 4.8, ["Maize", "Ragi", "Tomato"]),
    ("9876543231", "Renuka Angadi", "kn", "Karnataka", "Belagavi", "Bailhongal", 6.2, ["Cotton", "Onion", "Sugarcane"]),
    ("9876543232", "Nagaraj Shetty", "kn", "Karnataka", "Kolar", "Bangarapet", 3.6, ["Tomato", "Potato"]),
    ("9876543233", "Padmavathi R", "kn", "Karnataka", "Mysuru", "Hunsur", 4.1, ["Ragi", "Maize", "Turmeric"]),
    ("9876543234", "Yogeshwarappa", "kn", "Karnataka", "Hassan", "Channarayapatna", 5.0, ["Potato", "Banana", "Ragi"]),
]

BUYER_SEEDS = [
    ("9880011223", "buyer@agriconnect.in", "Arjun Mehta", "Mehta Fresh Foods Pvt Ltd", "Wholesale Aggregator", "29AABCM1234F1Z5", "Karnataka", "Bengaluru Urban", "verified", False, 35000000),
    ("9880011224", "priya@deccanharvest.in", "Priya Nair", "Deccan Harvest Exports", "Exporter", "29AABCD5678G1Z2", "Karnataka", "Mysuru", "verified", False, 50000000),
    ("9880011225", "vikram@nammamandi.in", "Vikram Shetty", "Namma Mandi Retail Chain", "Retail Chain", "29AABCN9012H1Z8", "Karnataka", "Bengaluru Urban", "verified", False, 28000000),
    ("9880011226", "ananya@sahyadriagro.in", "Ananya Kulkarni", "Sahyadri Agro Processors", "Food Processor", "29AABCS3456J1Z1", "Karnataka", "Dharwad", "verified", False, 42000000),
    ("9880011227", "demobuyer1@agriconnect.in", "Kaveri Trade Bot", "Kaveri Direct Procurement", "Demo Aggregator", "29DEMO0001K1Z9", "Karnataka", "Bengaluru Urban", "verified", True, 60000000),
    ("9880011228", "demobuyer2@agriconnect.in", "Bharath Mandi Bot", "Bharath Agro Commodities", "Demo Wholesale", "29DEMO0002B1Z4", "Karnataka", "Kolar", "verified", True, 60000000),
    ("9880011229", "karthik@kisanmart.in", "Karthik Rao", "KisanMart Cold Chain", "Cold Storage Buyer", "29AABCK7788L1Z3", "Karnataka", "Hassan", "pending", False, 15000000),
    ("9880011230", "farhan@greenbasket.in", "Farhan Khan", "GreenBasket Distributors", "Regional Distributor", "27AABCG4455M1Z6", "Maharashtra", "Nashik", "pending", False, 10000000),
]

PRODUCTS_SEED = [
    ("Drip Irrigation Kit (1 Acre)", "equipment", "Deccan Drip Systems", "Complete inline drip kit with 16mm laterals, venturi injector, and screen filter.", 1450000, 1850000, 35, 25, {"Coverage": "1 Acre", "Emitter Spacing": "40 cm", "Warranty": "3 Years"}),
    ("Battery Knapsack Sprayer 16L", "equipment", "Sahyadri Farm Tech", "12V 12Ah lithium battery high-pressure agricultural sprayer with 4 nozzles.", 349900, 450000, 60, 25, {"Tank": "16 Liters", "Pressure": "80 PSI", "Battery": "6 hrs runtime"}),
    ("Solar Insect Light Trap", "equipment", "KrishiTech Solutions", "Automatic dusk-to-dawn solar pest monitoring and trap unit for vegetables.", 215000, 280000, 80, 30, {"Solar Panel": "5W Mono", "Coverage": "1.5 Acres", "IP Rating": "IP65"}),
    ("Digital Soil pH & Moisture Meter", "tools", "AgroSense India", "3-in-1 soil pH, moisture, and sunlight probe with instant LCD readout.", 89900, 129900, 140, 30, {"Depth": "20 cm probe", "Battery": "No battery needed", "Accuracy": "±0.2 pH"}),
    ("Forged Carbon Steel Sickle Set (3x)", "tools", "Mysuru Agro Tools", "Ergonomic anti-slip wooden grip harvesting sickles for paddy, ragi, and fodder.", 64900, 85000, 200, 25, {"Blade": "High-carbon steel", "Pack": "3 Pieces", "Weight": "240g each"}),
    ("Heavy Duty Tarpaulin Sheet 18x24 ft", "tools", "Nandi Agri Covers", "UV-stabilized 250 GSM waterproof grain drying & crop protection tarpaulin.", 185000, 240000, 95, 20, {"Size": "18 x 24 ft", "GSM": "250 GSM", "UV Treated": "Yes"}),
    ("Arka Rakshak F1 Tomato Seeds (10g)", "seeds", "Nandi Seeds & Bio", "Triple-disease resistant high-yield hybrid tomato seeds developed for Karnataka climate.", 52000, 65000, 300, 25, {"Pack Size": "10g (~3000 seeds)", "Maturity": "65-70 days", "Yield": "75-80 t/ha"}),
    ("Bhima Super Red Onion Seeds (500g)", "seeds", "Cauvery Seed Co.", "Uniform dark-red bulb variety with 4-5 months storage shelf life.", 125000, 155000, 180, 25, {"Pack Size": "500g", "Season": "Kharif & Late Kharif", "Storage": "Up to 5 months"}),
    ("Sona Masoori Certified Paddy (25kg)", "seeds", "Tungabhadra Seeds", "Foundation-grade BPT-5204 paddy seeds with 92%+ germination rate.", 165000, 195000, 120, 20, {"Weight": "25 kg", "Germination": "92%+", "Duration": "135-140 days"}),
    ("Nano Urea Liquid + Micronutrient Pack", "fertilizers", "Cauvery Crop Care", "2 x 500ml Nano Urea bottles + Zinc-Boron foliar booster for 2 acres.", 78000, 98000, 250, 25, {"Pack": "1L + 500g", "Application": "Foliar spray", "Coverage": "2 Acres"}),
    ("Neem-Coated Organic Vermicompost (50kg)", "fertilizers", "GreenEarth Organics", "Enriched microbial bio-compost boosting soil organic carbon and root vigor.", 55000, 72000, 400, 30, {"Weight": "50 kg", "NPK": "1.8 : 1.1 : 1.4", "Moisture": "< 20%"}),
    ("Water-Soluble NPK 19:19:19 (25kg)", "fertilizers", "KrishiTech Agro Inputs", "100% water-soluble balanced fertigation grade fertilizer for drip & foliar use.", 245000, 295000, 110, 20, {"Grade": "19-19-19 + TE", "Weight": "25 kg", "Solubility": "100%"}),
]

OFFERS_SEED = [
    ("KrishiTech Agro Inputs", "15% Off Drip & Sprayer Gear", "Sponsored subsidy for verified AgriConnect farmers on irrigation and spray equipment.", "equipment", 15, 150000, 100, "KRISHI15"),
    ("Nandi Seeds & Bio", "20% Off Hybrid Vegetable Seeds", "Monsoon sowing bonus on Arka Rakshak Tomato and Bhima Onion seeds.", "seeds", 20, 50000, 50, "NANDI20"),
    ("Cauvery Crop Care", "18% Off Foliar & Bio Fertilizers", "Save on Nano Urea and NPK 19:19:19 packs when redeeming 75+ reward points.", "fertilizers", 18, 60000, 75, "CAUVERY18"),
    ("Deccan Drip Systems", "Flat ₹1,000 Off Drip Kit", "Special farmer-direct sponsorship on 1-acre inline drip kit.", "equipment", 12, 100000, 120, "DRIP1000"),
    ("Sahyadri Farm Mechanization", "10% Off All Harvest Tools", "Extra loyalty discount on sickles, tarpaulins, and soil meters.", "tools", 10, 40000, 40, "TOOL10"),
]


def _try_load_raw_csv(db, mandis_by_name: dict[str, Mandi]) -> int:
    raw_dir = REPO_ROOT / "data" / "raw"
    csv_files = list(raw_dir.glob("*.csv"))
    if not csv_files:
        return 0

    inserted = 0
    default_mandi = next(iter(mandis_by_name.values()))
    for csv_path in csv_files:
        with csv_path.open("r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                crop = (row.get("Commodity") or row.get("crop_name") or "").strip().title()
                if not crop:
                    continue
                market_name = (row.get("Market") or row.get("mandi") or "").strip()
                mandi = mandis_by_name.get(market_name, default_mandi)
                dt_str = (row.get("Arrival_Date") or row.get("date") or "").strip()
                try:
                    dt = date.fromisoformat(dt_str)
                except ValueError:
                    continue
                # Agmarknet prices are typically Rs/quintal (100 kg) -> convert to paise/kg if > 500
                modal_raw = float(row.get("Modal_Price") or row.get("modal_price") or 0)
                if modal_raw <= 0:
                    continue
                min_raw = float(row.get("Min_Price") or row.get("min_price") or modal_raw * 0.9)
                max_raw = float(row.get("Max_Price") or row.get("max_price") or modal_raw * 1.1)
                factor = 1 if modal_raw > 500 else 100  # Rs/quintal == paise/kg!
                db.add(
                    PriceHistory(
                        crop_name=crop,
                        mandi_id=mandi.id,
                        state=row.get("State") or mandi.state,
                        district=row.get("District") or mandi.district,
                        date=dt,
                        min_price_paise=int(min_raw * factor),
                        modal_price_paise=int(modal_raw * factor),
                        max_price_paise=int(max_raw * factor),
                        arrivals_tonnes=float(row.get("Arrivals") or 12.0),
                        is_synthetic=False,
                        source=f"raw_csv:{csv_path.name}",
                    )
                )
                inserted += 1
    return inserted


def _generate_synthetic_price_history(db, mandis: list[Mandi]) -> int:
    rng = random.Random(42)
    today = date.today()
    days = 185
    records: list[PriceHistory] = []
    csv_rows: list[dict] = []

    for crop_idx, (crop_name, (_cat, _var, base_paise, amp_paise, vol)) in enumerate(CROPS_META.items()):
        # Use 6 mandis per crop (including major Karnataka mandis + 1-2 out-of-state)
        crop_mandis = mandis[:6] if crop_idx % 2 == 0 else [mandis[0], mandis[1], mandis[2], mandis[5], mandis[8], mandis[10]]
        for m_idx, mandi in enumerate(crop_mandis):
            mandi_premium = 1.0 + (m_idx - 2) * 0.025
            walk = 0.0
            for d_offset in range(days, -1, -1):
                dt = today - timedelta(days=d_offset)
                day_of_year = dt.timetuple().tm_yday
                seasonal = math.sin(2 * math.pi * (day_of_year + crop_idx * 25) / 180.0) * amp_paise
                trend = ((days - d_offset) / days - 0.5) * amp_paise * 0.35
                walk = 0.85 * walk + rng.gauss(0, base_paise * vol * 0.14)
                modal = max(int(base_paise * 0.45), int((base_paise + seasonal + trend + walk) * mandi_premium))
                spread = max(50, int(modal * rng.uniform(0.06, 0.13)))
                min_p = max(100, modal - spread)
                max_p = modal + spread
                arrivals = round(max(4.0, 28.0 + rng.gauss(0, 7.0) - seasonal / max(1, amp_paise) * 6.0), 1)

                records.append(
                    PriceHistory(
                        crop_name=crop_name,
                        mandi_id=mandi.id,
                        state=mandi.state,
                        district=mandi.district,
                        date=dt,
                        min_price_paise=min_p,
                        modal_price_paise=modal,
                        max_price_paise=max_p,
                        arrivals_tonnes=arrivals,
                        is_synthetic=True,
                        source="synthetic_agmarknet_model",
                    )
                )
                csv_rows.append(
                    {
                        "crop_name": crop_name,
                        "mandi_name": mandi.name,
                        "state": mandi.state,
                        "district": mandi.district,
                        "date": dt.isoformat(),
                        "min_price_inr_kg": round(min_p / 100.0, 2),
                        "modal_price_inr_kg": round(modal / 100.0, 2),
                        "max_price_inr_kg": round(max_p / 100.0, 2),
                        "arrivals_tonnes": arrivals,
                        "is_synthetic": True,
                    }
                )

    db.bulk_save_objects(records)

    out_csv = REPO_ROOT / "data" / "synthetic_mandi_prices.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(csv_rows)
    return len(records)


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing_users = db.scalar(select(func.count(User.id))) or 0
        if existing_users > 0:
            print("Database already seeded (users present). Skipping duplicate seed.")
            return

        rng = random.Random(2026)
        now = datetime.now(timezone.utc)

        # 1. Admin
        admin = User(
            phone="9999900000",
            email="admin@agriconnect.in",
            password_hash=hash_password("Admin@123"),
            full_name="AgriConnect Admin",
            role="admin",
            language="en",
            is_active=True,
            is_verified=True,
        )
        db.add(admin)
        db.flush()

        # 2. Mandis
        mandis: list[Mandi] = []
        mandis_by_name: dict[str, Mandi] = {}
        for name, state, district, lat, lng, code in MANDIS_DATA:
            m = Mandi(name=name, state=state, district=district, latitude=lat, longitude=lng, market_code=code)
            db.add(m)
            mandis.append(m)
            mandis_by_name[name] = m
        db.flush()

        # 3. 25 Farmers
        farmers: list[User] = []
        for idx, (phone, name, lang, state, district, village, acres, crops) in enumerate(FARMER_SEEDS):
            u = User(
                phone=phone,
                password_hash=hash_password("Farmer@123"),
                full_name=name,
                role="farmer",
                language=lang,
                is_active=True,
                is_verified=True,
            )
            db.add(u)
            db.flush()
            fp = FarmerProfile(
                user_id=u.id,
                state=state,
                district=district,
                village=village,
                pin_code=f"56{1000 + idx}",
                land_size_acres=acres,
                primary_crops=crops,
                kyc_status="verified" if idx < 18 else "basic",
                profile_completed=True,
            )
            db.add(fp)
            award_points(
                db, u.id, REWARD_RULES["registration"], "registration",
                "Welcome bonus for free farmer registration", f"seed-reg-{u.id}", "user", str(u.id),
            )
            award_points(
                db, u.id, REWARD_RULES["profile_complete"], "profile_complete",
                "Profile completion reward", f"seed-prof-{u.id}", "farmer_profile", str(u.id),
            )
            farmers.append(u)
        db.flush()

        # 4. 8 Buyers + Wallets
        buyers: list[User] = []
        verified_buyers: list[User] = []
        for phone, email, name, biz, btype, gst, state, district, vstatus, is_demo, init_paise in BUYER_SEEDS:
            u = User(
                phone=phone,
                email=email,
                password_hash=hash_password("Buyer@123"),
                full_name=name,
                role="buyer",
                language="en",
                is_active=True,
                is_verified=(vstatus == "verified"),
                is_demo=is_demo,
            )
            db.add(u)
            db.flush()
            bp = BuyerProfile(
                user_id=u.id,
                business_name=biz,
                business_type=btype,
                gst_number=gst,
                license_number=f"APMC-{u.id:04d}",
                state=state,
                district=district,
                verification_status=vstatus,
                verified_by=admin.id if vstatus == "verified" else None,
                verified_at=now if vstatus == "verified" else None,
            )
            db.add(bp)
            wallet = get_or_create_wallet(db, u.id)
            record_wallet_entry(
                db,
                wallet,
                "credit",
                init_paise,
                f"seed-wallet-{u.id}",
                "Initial prepaid trading wallet deposit",
                reference_type="seed_topup",
                reference_id=str(u.id),
            )
            buyers.append(u)
            if vstatus == "verified":
                verified_buyers.append(u)
        db.flush()

        # 5. Price history (raw CSVs if present, else 6 months synthetic)
        raw_count = _try_load_raw_csv(db, mandis_by_name)
        if raw_count == 0:
            _generate_synthetic_price_history(db, mandis)
        db.flush()

        # 6. 44 Realistic Listings (active + a few closed with transactions)
        crop_names = list(CROPS_META.keys())
        grades = ["A+", "A", "A", "B"]
        delivery_opts = ["Farm Gate Pickup", "Mandi Delivery Included", "Shared Transport 50/50"]

        listings: list[Listing] = []
        for i in range(44):
            farmer = farmers[i % len(farmers)]
            fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == farmer.id))
            crop_name = fp.primary_crops[i % len(fp.primary_crops)] if i < 36 else crop_names[i % len(crop_names)]
            cat, variety, base_paise, _, _ = CROPS_META[crop_name]
            grade = grades[i % len(grades)]
            grade_mult = {"A+": 1.12, "A": 1.0, "B": 0.9, "C": 0.8}[grade]
            min_p = int(base_paise * grade_mult * rng.uniform(0.92, 1.03))
            exp_p = int(min_p * rng.uniform(1.10, 1.22))
            qty = float(rng.choice([350, 500, 750, 1000, 1500, 2000, 3000, 5000]))
            mandi = next((m for m in mandis if m.district == fp.district), mandis[i % 8])
            is_closed = i >= 40  # 4 historical completed deals, 40 live active listings!

            lst = Listing(
                farmer_id=farmer.id,
                crop_name=crop_name,
                category=cat,
                variety=variety,
                quality_grade=grade,
                quantity_kg=qty,
                min_price_paise=min_p,
                expected_price_paise=exp_p,
                harvest_date=date.today() - timedelta(days=rng.randint(0, 4)),
                mandi_id=mandi.id,
                state=fp.state,
                district=fp.district,
                image_url=crop_image_url(crop_name),
                description=f"Freshly harvested Grade {grade} {variety} {crop_name} from {fp.village}, {fp.district}.",
                status="closed" if is_closed else "active",
                expires_at=now + timedelta(hours=rng.randint(18, 96)),
                created_at=now - timedelta(hours=rng.randint(2, 48)),
            )
            db.add(lst)
            db.flush()
            award_points(
                db, farmer.id, REWARD_RULES["listing_created"], "listing_created",
                f"Listed {qty:.0f} kg {crop_name}", f"seed-list-{lst.id}", "listing", str(lst.id),
            )
            listings.append(lst)

            # Seed realistic bids on the first 24 active listings and on the 4 closed listings
            if i < 24 or is_closed:
                num_bids = rng.randint(2, 4)
                chosen_buyers = rng.sample(verified_buyers, k=min(num_bids, len(verified_buyers)))
                prev_bid_obj = None
                curr_price = min_p
                for b_idx, buyer in enumerate(chosen_buyers):
                    curr_price += rng.randint(50, 220)
                    if prev_bid_obj:
                        prev_bid_obj.status = "outbid"
                    total_amt = int(round(curr_price * qty))
                    bid_obj = Bid(
                        listing_id=lst.id,
                        buyer_id=buyer.id,
                        price_per_kg_paise=curr_price,
                        quantity_kg=qty,
                        total_amount_paise=total_amt,
                        delivery_terms=delivery_opts[(i + b_idx) % len(delivery_opts)],
                        status="accepted" if (is_closed and b_idx == len(chosen_buyers) - 1) else "active",
                        is_demo=buyer.is_demo,
                        created_at=now - timedelta(minutes=(len(chosen_buyers) - b_idx) * 25),
                    )
                    db.add(bid_obj)
                    db.flush()
                    prev_bid_obj = bid_obj

                if prev_bid_obj:
                    lst.current_highest_bid_paise = prev_bid_obj.price_per_kg_paise
                    lst.highest_bidder_id = prev_bid_obj.buyer_id

                if is_closed and prev_bid_obj:
                    fee = int(round(prev_bid_obj.total_amount_paise * 0.015))
                    net = prev_bid_obj.total_amount_paise - fee
                    tx = Transaction(
                        listing_id=lst.id,
                        bid_id=prev_bid_obj.id,
                        farmer_id=farmer.id,
                        buyer_id=prev_bid_obj.buyer_id,
                        crop_name=lst.crop_name,
                        quantity_kg=lst.quantity_kg,
                        price_per_kg_paise=prev_bid_obj.price_per_kg_paise,
                        total_amount_paise=prev_bid_obj.total_amount_paise,
                        platform_fee_paise=fee,
                        net_farmer_paise=net,
                        status="confirmed",
                        payment_method="wallet",
                        payment_ref=f"SEED-TX-{lst.id}",
                    )
                    db.add(tx)
                    db.flush()
                    b_wallet = get_or_create_wallet(db, prev_bid_obj.buyer_id)
                    record_wallet_entry(
                        db, b_wallet, "debit", -prev_bid_obj.total_amount_paise,
                        f"seed-tx-debit-{tx.id}", f"Escrow payment for {lst.crop_name} lot #{lst.id}",
                        reference_type="transaction", reference_id=str(tx.id),
                    )
                    award_points(
                        db, farmer.id, REWARD_RULES["transaction_completed"], "transaction_completed",
                        f"Completed direct sale of {lst.crop_name}", f"seed-tx-pts-{tx.id}",
                        "transaction", str(tx.id),
                    )

        # 7. Equipment Products
        products: list[Product] = []
        for idx, (name, cat, brand, desc, price, mrp, stock, max_pct, specs) in enumerate(PRODUCTS_SEED):
            slug = f"prod_{idx + 1}_{cat}"
            p = Product(
                name=name,
                category=cat,
                brand=brand,
                description=desc,
                price_paise=price,
                mrp_paise=mrp,
                stock=stock,
                specs=specs,
                image_url=product_image_url(cat, slug, name),
                max_points_discount_pct=max_pct,
                is_active=True,
            )
            db.add(p)
            products.append(p)
        db.flush()

        # 8. Sponsor Offers
        for sponsor, title, desc, cat, disc_pct, max_disc, pts_req, code in OFFERS_SEED:
            db.add(
                SponsorOffer(
                    sponsor_name=sponsor,
                    title=title,
                    description=desc,
                    category=cat,
                    discount_pct=disc_pct,
                    max_discount_paise=max_disc,
                    points_required=pts_req,
                    promo_code=code,
                    valid_from=now - timedelta(days=5),
                    valid_until=now + timedelta(days=90),
                    is_active=True,
                )
            )

        # 9. Sample Equipment Order & Welcome Notifications for primary demo farmer
        primary_farmer = farmers[0]
        db.add(
            Order(
                farmer_id=primary_farmer.id,
                items=[{"product_id": products[3].id, "name": products[3].name, "qty": 1, "unit_price_paise": products[3].price_paise}],
                subtotal_paise=products[3].price_paise,
                points_used=50,
                points_discount_paise=5000,
                sponsor_discount_paise=0,
                total_paise=products[3].price_paise - 5000,
                payment_method="cod",
                payment_status="pending",
                order_status="shipped",
                shipping_address="Malur Village, Kolar District, Karnataka 561000",
                payment_ref="COD-SEED-1",
            )
        )
        award_points(
            db, primary_farmer.id, -50, "points_redeemed",
            "Redeemed 50 pts on Digital Soil pH & Moisture Meter", "seed-redeem-f1", "order", "1",
        )
        db.add(
            Notification(
                user_id=primary_farmer.id,
                title="Welcome to AgriConnect AI!",
                body="Your free farmer account is active. You earned 275+ loyalty points and have live bids waiting!",
                ntype="reward",
                data={"points": 250},
            )
        )
        db.add(
            Notification(
                user_id=buyers[0].id,
                title="Trading Terminal Ready",
                body="Your buyer account is verified and your prepaid wallet is active for instant bid settlement.",
                ntype="wallet",
                data={"balance_paise": 35000000},
            )
        )

        db.commit()
        print("Seeded AgriConnect AI database: 1 admin, 25 farmers, 8 buyers, 12 mandis, 44 listings, 6 months price history, 12 products, 5 sponsor offers.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
