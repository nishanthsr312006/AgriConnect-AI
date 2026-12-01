# AgriConnect AI — API Reference

Base URL: `http://127.0.0.1:8000`
WebSocket (Socket.IO): `http://127.0.0.1:8000/socket.io`

## Authentication (`/api/auth`)
- `POST /api/auth/otp/request` — Request farmer OTP (`{ phone, language }`). Returns `dev_otp` when `DEV_SHOW_OTP=true`.
- `POST /api/auth/otp/verify` — Verify OTP & auto-register farmer free (+100 pts, +150 pts on profile complete). Returns JWT + `user`.
- `POST /api/auth/buyer/register` — Register business buyer account (`pending` admin verification) and initialize prepaid wallet.
- `POST /api/auth/login` — Password login (`{ identifier, password }`) for buyer, admin, or seeded accounts.
- `GET /api/auth/me` — Current authenticated user profile, points, and wallet balance.
- `PATCH /api/auth/me/language` — Update preferred language code (23 supported locales).
- `PATCH /api/auth/me/farmer-profile` — Update farmer location, land size, and crops.

## Marketplace & Listings (`/api/listings`)
- `GET /api/listings` — Search/filter active or historical crop lots (`crop`, `category`, `state`, `district`, `quality_grade`, `min_qty`, `max_price_paise`, `status`, `farmer_id`, `search`, `sort`).
- `GET /api/listings/mandis/all` — List all seeded APMCs/mandis with coordinates.
- `POST /api/listings/upload-image` — Upload crop photo (`multipart/form-data`).
- `POST /api/listings` — Farmer creates live auction listing (+25 pts) & broadcasts `listing_created` via Socket.IO.
- `GET /api/listings/{listing_id}` — Listing detail.
- `DELETE /api/listings/{listing_id}` — Cancel active listing.

## Live Bidding & Transactions (`/api`)
- `GET /api/listings/{listing_id}/bids` — Full bid history / live bid book for a listing.
- `GET /api/bids/my` — Buyer's own bids.
- `POST /api/listings/{listing_id}/bids` — Verified buyer places bid (exclusive transaction lock; buyer can only raise own bid; emits `bid_placed` & `outbid_alert`).
- `POST /api/listings/{listing_id}/bids/{bid_id}/accept` — Farmer accepts bid (closes listing, creates transaction auto-confirmed if wallet funded else `pending_payment`, awards reward points, broadcasts updates).
- `POST /api/listings/{listing_id}/bids/{bid_id}/reject` — Farmer rejects bid & updates next highest bid.
- `GET /api/transactions` — Role-scoped transactions.
- `POST /api/transactions/{tx_id}/pay` — Buyer settles `pending_payment` deal from wallet.

## Buyer Wallet (`/api/wallet`)
- `GET /api/wallet` — Balance in paise, ledger sum invariant verification, low-balance status, and append-only ledger.
- `POST /api/wallet/topup` — Sandbox gateway top-up (`simulate_outcome`: `success` | `failure`, `idempotency_key`).
- `POST /api/wallet/refund` — Refund/withdraw balance with idempotency key.
- `GET /api/wallet/receipts/{entry_id}` — Printable receipt data.

## Farmer Rewards & Equipment Store (`/api/rewards`, `/api/equipment`)
- `GET /api/rewards` — Points balance, tier progress, loyalty rules, and append-only points ledger.
- `GET /api/equipment/products` — Tools, seeds, fertilizers, and equipment catalog.
- `GET /api/equipment/offers` — Active company-sponsored promo offers.
- `POST /api/equipment/orders` — Checkout via `cod` or `sandbox` (enforces product discount cap & promo eligibility; no wallet required).
- `GET /api/equipment/orders` — Order tracking & purchase history.

## Market Intelligence & ML (`/api/market`)
- `GET /api/market/crops` — Available crops.
- `GET /api/market/prices?crop=&state=&days=` — Historical & mandi prices with `is_synthetic` and `data_source` attribution.
- `GET /api/market/forecast?crop=&horizon_days=30` — XGBoost 7/14/30-day forecast, trend, MAPE, and Sell Now vs Wait advice.
- `GET /api/market/recommend?crop=&district=&quantity_kg=` — Best market ranked by modal price net of distance transport cost.
- `GET /api/market/demand` — Demand index computed from live platform bid activity.
- `GET /api/market/models/metrics` — Per-crop validation MAPE.
- `POST /api/market/models/retrain` — Admin-triggered XGBoost retraining.

## AI Agent & Voice (`/api/agent`)
- `POST /api/agent/chat` — LangGraph tool-calling agent (grounded DB & ML tools + RAG over `/docs/faq.md`).
- `POST /api/agent/chat/stream` — SSE streaming response (`tool_call`, `token`, `done` events).
- `POST /api/agent/speech/stt` — Bhashini / Whisper STT adapter with `web_speech_fallback` status.

## Admin & Simulator (`/api/admin`)
- `GET /api/admin/stats` — Live platform KPIs + simulator status.
- `GET /api/admin/users` — All users & verification statuses.
- `POST /api/admin/buyers/{user_id}/verify?status=verified|rejected` — Approve/reject buyer.
- `GET /api/admin/listings`, `/bids`, `/transactions`, `/ledgers`, `/offers` — Moderation & audit views.
- `POST /api/admin/offers`, `DELETE /api/admin/offers/{id}` — Sponsor offer CRUD.
- `POST /api/admin/simulator/toggle?action=start|stop` — Control background demo buyer loop.
- `POST /api/admin/simulator/guided-demo` — Trigger 3 rapid real-API demo bids for live demos.

## Socket.IO Events
- Client emits: `join_listing`, `leave_listing`
- Server emits: `bid_placed`, `bid_accepted`, `bid_rejected`, `outbid_alert`, `listing_created`, `listing_closed`, `wallet_updated`, `rewards_updated`, `transaction_updated`, `notification`
