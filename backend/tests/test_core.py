import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
for p in (str(BACKEND_ROOT), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import fastapi_app
from app.models import BuyerProfile, FarmerProfile, Listing, Mandi, PriceHistory, Product, User
from app.services.rewards import get_farmer_points
from app.services.wallet import compute_ledger_sum, get_or_create_wallet


@pytest.fixture()
def test_env(tmp_path, monkeypatch):
    db_file = tmp_path / "test_agri.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )

    @event.listens_for(test_engine, "connect")
    def _pragmas(conn, _rec):
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=10000")
        cur.close()

    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    # Patch SessionLocal used by write_transaction/tests
    import app.database as db_mod
    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestingSessionLocal)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db

    db = TestingSessionLocal()
    farmer = User(phone="9000000001", full_name="Test Farmer", role="farmer", language="en", is_verified=True)
    buyer1 = User(phone="9000000002", full_name="Buyer One", role="buyer", language="en", is_verified=True, password_hash=hash_password("pass123"))
    buyer2 = User(phone="9000000003", full_name="Buyer Two", role="buyer", language="en", is_verified=True, password_hash=hash_password("pass123"))
    buyer3 = User(phone="9000000004", full_name="Buyer Three", role="buyer", language="en", is_verified=True, password_hash=hash_password("pass123"))
    db.add_all([farmer, buyer1, buyer2, buyer3])
    db.flush()

    db.add(FarmerProfile(user_id=farmer.id, state="Karnataka", district="Kolar", village="Malur", primary_crops=["Tomato"], profile_completed=True))
    for b, bname in [(buyer1, "FreshCo"), (buyer2, "MandiCorp"), (buyer3, "AgroMart")]:
        db.add(BuyerProfile(user_id=b.id, business_name=bname, verification_status="verified"))
    w1 = get_or_create_wallet(db, buyer1.id)
    w2 = get_or_create_wallet(db, buyer2.id)
    w3 = get_or_create_wallet(db, buyer3.id)

    mandi = Mandi(name="Kolar Test APMC", state="Karnataka", district="Kolar", latitude=13.13, longitude=78.13, market_code="KA-TEST")
    db.add(mandi)
    db.flush()

    lst = Listing(
        farmer_id=farmer.id,
        crop_name="Tomato",
        category="Vegetables",
        variety="Natti",
        quality_grade="A",
        quantity_kg=500.0,
        min_price_paise=2000,
        expected_price_paise=2800,
        harvest_date=date.today(),
        mandi_id=mandi.id,
        state="Karnataka",
        district="Kolar",
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=48),
    )
    db.add(lst)
    db.add(
        Product(
            name="Test Sprayer",
            category="equipment",
            brand="AgroBrand",
            price_paise=100000,
            mrp_paise=120000,
            stock=10,
            max_points_discount_pct=20,
            is_active=True,
        )
    )
    for d_off in range(35, 0, -1):
        db.add(
            PriceHistory(
                crop_name="Tomato",
                mandi_id=mandi.id,
                state="Karnataka",
                district="Kolar",
                date=date.today() - timedelta(days=d_off),
                min_price_paise=2000,
                modal_price_paise=2400 + d_off * 5,
                max_price_paise=2800,
                arrivals_tonnes=15.0,
                is_synthetic=True,
                source="synthetic_agmarknet_model",
            )
        )
    db.commit()

    client = TestClient(fastapi_app)
    yield {
        "client": client,
        "SessionLocal": TestingSessionLocal,
        "farmer": farmer,
        "buyers": [buyer1, buyer2, buyer3],
        "listing": lst,
        "wallets": [w1, w2, w3],
    }
    db.close()
    fastapi_app.dependency_overrides.clear()


def test_concurrent_bidding_and_raise_rule(test_env):
    client = test_env["client"]
    listing = test_env["listing"]
    b1, b2, b3 = test_env["buyers"]

    t1 = create_access_token(b1)
    t2 = create_access_token(b2)
    t3 = create_access_token(b3)

    # Buyer cannot bid below min price
    r_low = client.post(
        f"/api/listings/{listing.id}/bids",
        json={"price_per_kg_paise": 1500},
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert r_low.status_code == 400

    # Concurrent bids from 3 buyers
    def submit_bid(tok, price):
        return client.post(
            f"/api/listings/{listing.id}/bids",
            json={"price_per_kg_paise": price, "delivery_terms": "Farm Gate Pickup"},
            headers={"Authorization": f"Bearer {tok}"},
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [
            pool.submit(submit_bid, t1, 2200),
            pool.submit(submit_bid, t2, 2400),
            pool.submit(submit_bid, t3, 2600),
        ]
        results = [f.result() for f in futs]

    assert all(r.status_code == 201 for r in results)

    # Buyer 1 cannot lower or equal their own 2200 bid
    r_same = submit_bid(t1, 2200)
    assert r_same.status_code == 400

    # Buyer 1 raises own bid to 2900
    r_raise = submit_bid(t1, 2900)
    assert r_raise.status_code == 201

    lst_resp = client.get(f"/api/listings/{listing.id}").json()
    assert lst_resp["current_highest_bid_paise"] == 2900
    assert lst_resp["highest_bidder_id"] == b1.id

    bids_resp = client.get(f"/api/listings/{listing.id}/bids").json()
    assert len(bids_resp) == 4


def test_accept_bid_auto_confirm_and_pending_payment(test_env):
    client = test_env["client"]
    farmer = test_env["farmer"]
    b1, b2, _ = test_env["buyers"]
    listing = test_env["listing"]
    SessionLocal = test_env["SessionLocal"]

    f_tok = create_access_token(farmer)
    b1_tok = create_access_token(b1)
    b2_tok = create_access_token(b2)

    # Top up buyer 1 wallet with ₹20,000 (2,000,000 paise)
    topup = client.post(
        "/api/wallet/topup",
        json={"amount_paise": 2000000, "idempotency_key": "test-topup-1", "simulate_outcome": "success"},
        headers={"Authorization": f"Bearer {b1_tok}"},
    )
    assert topup.status_code == 200

    # Place bids: buyer 1 bids 2500 paise/kg -> 500kg * 2500 = 1,250,000 paise
    bid1 = client.post(
        f"/api/listings/{listing.id}/bids",
        json={"price_per_kg_paise": 2500},
        headers={"Authorization": f"Bearer {b1_tok}"},
    ).json()

    # Farmer accepts bid 1 -> auto-confirmed via wallet
    acc = client.post(
        f"/api/listings/{listing.id}/bids/{bid1['id']}/accept",
        headers={"Authorization": f"Bearer {f_tok}"},
    )
    assert acc.status_code == 200
    tx = acc.json()
    assert tx["status"] == "confirmed"
    assert tx["total_amount_paise"] == 1250000

    # Double-accept is rejected
    acc2 = client.post(
        f"/api/listings/{listing.id}/bids/{bid1['id']}/accept",
        headers={"Authorization": f"Bearer {f_tok}"},
    )
    assert acc2.status_code == 400

    # Verify farmer reward points awarded (100 transaction + 50 quality bonus = 150)
    with SessionLocal() as db:
        pts = get_farmer_points(db, farmer.id)
        assert pts == 150
        w = get_or_create_wallet(db, b1.id)
        assert w.balance_paise == 750000
        assert compute_ledger_sum(db, w.id) == 750000

    # Now create a second listing and test pending_payment when buyer 2 has ₹0 wallet
    lst2 = client.post(
        "/api/listings",
        json={
            "crop_name": "Onion",
            "quantity_kg": 400,
            "min_price_paise": 3000,
            "expected_price_paise": 3500,
            "harvest_date": date.today().isoformat(),
        },
        headers={"Authorization": f"Bearer {f_tok}"},
    ).json()
    bid2 = client.post(
        f"/api/listings/{lst2['id']}/bids",
        json={"price_per_kg_paise": 3200},
        headers={"Authorization": f"Bearer {b2_tok}"},
    ).json()
    tx2 = client.post(
        f"/api/listings/{lst2['id']}/bids/{bid2['id']}/accept",
        headers={"Authorization": f"Bearer {f_tok}"},
    ).json()
    assert tx2["status"] == "pending_payment"


def test_wallet_ledger_invariants_and_idempotency(test_env):
    client = test_env["client"]
    b1 = test_env["buyers"][0]
    tok = create_access_token(b1)

    # Idempotent topup
    for _ in range(2):
        res = client.post(
            "/api/wallet/topup",
            json={"amount_paise": 500000, "idempotency_key": "idem-topup-abc", "simulate_outcome": "success"},
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert res.status_code == 200

    # Failed payment does not credit wallet
    fail = client.post(
        "/api/wallet/topup",
        json={"amount_paise": 300000, "idempotency_key": "idem-fail-1", "simulate_outcome": "failure"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert fail.status_code == 402

    # Partial refund
    ref = client.post(
        "/api/wallet/refund",
        json={"amount_paise": 150000, "idempotency_key": "idem-refund-1", "reason": "Test refund"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert ref.status_code == 200

    w = client.get("/api/wallet", headers={"Authorization": f"Bearer {tok}"}).json()
    assert w["balance_paise"] == 350000
    assert w["ledger_sum_paise"] == 350000
    assert w["invariant_ok"] is True


def test_agent_and_market_intel(test_env):
    client = test_env["client"]
    farmer = test_env["farmer"]
    f_tok = create_access_token(farmer)

    prices = client.get("/api/market/prices?crop=Tomato").json()
    assert prices["crop_name"] == "Tomato"
    assert prices["is_synthetic"] is True

    fc = client.get("/api/market/forecast?crop=Tomato").json()
    assert "forecast_14d_paise" in fc
    assert fc["trend"] in ("rising", "falling", "stable")

    chat = client.post(
        "/api/agent/chat",
        json={"message": "What is the forecast for Tomato?"},
        headers={"Authorization": f"Bearer {f_tok}"},
    ).json()
    assert "forecast_price" in chat["tool_calls"]
    assert "Tomato" in chat["reply"]
