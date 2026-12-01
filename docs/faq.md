# AgriConnect AI — Platform FAQ

## Farmer Registration & Fees
- **Is registration free for farmers?** Yes, registration and crop listing are 100% free for farmers. Farmers register with their mobile number and OTP, with zero subscription fees.
- **Do farmers need a wallet?** No. Farmers never need a prepaid wallet. For equipment orders, farmers can pay via Cash on Delivery (COD) or the Sandbox Payment gateway.

## Live Bidding Rules
- **How does live bidding work?** Farmers list crops with a minimum price and expected price. Verified buyers place live bids (stock-market style). A buyer can only raise their own previous bid on a listing.
- **Can the AI agent accept or reject a bid for me?** No. The AI agent can compare bids and recommend the best bid, but only the farmer can explicitly click Accept or Reject.
- **What happens when a farmer accepts a bid?** The listing closes immediately, a transaction is created (auto-confirmed if the buyer's wallet has sufficient balance, otherwise pending payment), and the farmer earns loyalty reward points.

## Buyer Accounts & Prepaid Wallet
- **Why must buyers be verified?** Admin verification ensures every bidder on the live mandi terminal is a genuine aggregator, processor, retailer, or exporter.
- **When does a buyer need wallet funds?** Funding the wallet is optional while browsing or placing bids, and required to auto-confirm deals when a farmer accepts a bid. All wallet money is tracked in integer paise in an append-only ledger.
- **Are refunds supported?** Yes, buyers can request wallet refunds or withdrawals back from available balance with full ledger receipts.

## Farmer Reward Points & Equipment Store
- **What are AgriConnect Reward Points?** Reward points are loyalty discount credits earned for registration (100 pts), profile completion (150 pts), creating listings (25 pts), completing sales (100 pts), and Grade A/A+ quality accuracy (50 pts).
- **Are reward points cash or loans?** No. Points are strictly loyalty credits redeemable for discounts on seeds, tools, fertilizers, and equipment in the Equipment Marketplace (up to each product's discount cap).

## Market Intelligence & Data Sources
- **Where do mandi prices and forecasts come from?** If real Agmarknet / data.gov.in CSV files are placed in `/data/raw`, the platform uses them; otherwise it uses a seasonal synthetic Agmarknet-style dataset clearly labeled as synthetic in the UI, API responses, and README.
- **How are price forecasts generated?** Per-crop XGBoost models trained on lag features (1, 3, 7, 14 days), rolling averages, and day-of-year seasonality predict 7, 14, and 30-day prices and report validation MAPE.

## Multilingual & Voice Support
- **Which languages are supported?** All 22 scheduled Indian languages (Assamese, Bengali, Bodo, Dogri, Gujarati, Hindi, Kannada, Kashmiri, Konkani, Maithili, Malayalam, Manipuri, Marathi, Nepali, Odia, Punjabi, Sanskrit, Santali, Sindhi, Tamil, Telugu, Urdu) plus English, including RTL layout for Urdu, Kashmiri, and Sindhi.
- **How does voice input work?** If Bhashini or Whisper API keys are configured, audio is transcribed on the server; otherwise the app seamlessly falls back to your browser's Web Speech API.
