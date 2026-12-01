from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional, TypedDict
import httpx
from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import FarmerProfile, User
from agent.tools import (
    tool_available_offers,
    tool_best_bid,
    tool_bids_for_listing,
    tool_draft_listing,
    tool_explain_rewards,
    tool_forecast_price,
    tool_get_market_prices,
    tool_my_listings,
    tool_platform_faq,
    tool_recommend_market,
)

logger = logging.getLogger("agriconnect.agent")
settings = get_settings()

CROPS_LIST = ["Tomato", "Onion", "Rice", "Wheat", "Potato", "Cotton", "Sugarcane", "Ragi", "Turmeric", "Chilli", "Maize", "Banana"]

LANG_NAMES = {
    "en": "English", "hi": "Hindi", "kn": "Kannada", "ta": "Tamil", "te": "Telugu",
    "mr": "Marathi", "bn": "Bengali", "gu": "Gujarati", "pa": "Punjabi", "ml": "Malayalam",
    "or": "Odia", "as": "Assamese", "ur": "Urdu", "ks": "Kashmiri", "sd": "Sindhi",
    "ne": "Nepali", "kok": "Konkani", "mai": "Maithili", "mni": "Manipuri", "sa": "Sanskrit",
    "sat": "Santali", "brx": "Bodo", "doi": "Dogri",
}


class AgentState(TypedDict):
    user_id: int
    role: str
    language: str
    district: str
    message: str
    context: dict[str, Any]
    intent: str
    tool_calls: list[str]
    tool_results: list[dict[str, Any]]
    proposed_action: Optional[dict[str, Any]]
    reply: str


def _detect_crop(msg: str) -> str:
    low = msg.lower()
    for c in CROPS_LIST:
        if c.lower() in low:
            return c
    # Common Hindi/Kannada/regional crop aliases
    aliases = {
        "tamatar": "Tomato", "ಟೊಮೆಟೊ": "Tomato", "pyaz": "Onion", "kanda": "Onion",
        "ಈರುಳ್ಳಿ": "Onion", "chawal": "Rice", "dhan": "Rice", "ಅಕ್ಕಿ": "Rice",
        "gehu": "Wheat", "aloo": "Potato", "kapas": "Cotton", "ganna": "Sugarcane",
        "mirch": "Chilli", "haldi": "Turmeric", "makka": "Maize", "kela": "Banana",
    }
    for k, v in aliases.items():
        if k in low:
            return v
    return "Tomato"


def build_agent_graph(db: Session):
    def classify_and_run_tools(state: AgentState) -> AgentState:
        msg = state["message"].strip()
        low = msg.lower()
        crop = _detect_crop(msg)
        calls: list[str] = []
        results: list[dict[str, Any]] = []
        proposed: Optional[dict[str, Any]] = None
        intent = "faq"

        listing_id = state["context"].get("listing_id")
        m_id = re.search(r"#?(\d{1,5})", msg)
        if not listing_id and m_id and ("listing" in low or "bid" in low):
            listing_id = int(m_id.group(1))

        if any(k in low for k in ["list ", "sell ", "create listing", "post crop"]) and re.search(r"\d+", low):
            intent = "draft_listing"
            calls.append("draft_listing")
            res = tool_draft_listing(db, state["user_id"], msg)
            results.append(res)
            proposed = {"type": "create_listing", "label": "Confirm & Publish Listing", "payload": res["draft"]}
        elif any(k in low for k in ["best bid", "recommend bid", "which bid", "accept bid", "compare bid"]):
            intent = "best_bid"
            calls.append("best_bid")
            res = tool_best_bid(db, state["user_id"], listing_id=listing_id)
            results.append(res)
            if res.get("recommended_bid_id"):
                proposed = {
                    "type": "review_bid",
                    "label": f"Review Bid #{res['recommended_bid_id']} (Farmer Confirms)",
                    "payload": {"listing_id": res["listing_id"], "bid_id": res["recommended_bid_id"]},
                }
        elif any(k in low for k in ["my listing", "my crops", "active lots"]):
            intent = "my_listings"
            calls.append("my_listings")
            results.append(tool_my_listings(db, state["user_id"]))
            if listing_id:
                calls.append("bids_for_listing")
                results.append(tool_bids_for_listing(db, listing_id))
        elif any(k in low for k in ["forecast", "predict", "wait", "trend", "future", "next week", "30 day"]):
            intent = "forecast"
            calls.extend(["get_market_prices", "forecast_price"])
            results.append(tool_get_market_prices(db, crop))
            results.append(tool_forecast_price(db, crop))
        elif any(k in low for k in ["best market", "which mandi", "mandi", "where to sell", "transport"]):
            intent = "recommend_market"
            calls.extend(["recommend_market", "get_market_prices"])
            results.append(tool_recommend_market(db, crop, district=state["district"]))
        elif any(k in low for k in ["price", "rate", "bhav", "ಮಾರುಕಟ್ಟೆ", "ಬೆಲೆ", "दाम"]):
            intent = "market_prices"
            calls.extend(["get_market_prices", "forecast_price"])
            results.append(tool_get_market_prices(db, crop))
            results.append(tool_forecast_price(db, crop))
        elif any(k in low for k in ["reward", "point", "loyalty", "discount", "redeem"]):
            intent = "rewards"
            calls.extend(["explain_rewards", "available_offers"])
            results.append(tool_explain_rewards(db, state["user_id"]))
            results.append(tool_available_offers(db))
        elif any(k in low for k in ["offer", "sponsor", "promo", "equipment", "seed", "fertilizer", "drip"]):
            intent = "offers"
            calls.append("available_offers")
            results.append(tool_available_offers(db))
        else:
            intent = "faq"
            calls.append("platform_faq")
            results.append(tool_platform_faq(msg))

        return {
            **state,
            "intent": intent,
            "tool_calls": calls,
            "tool_results": results,
            "proposed_action": proposed,
        }

    def synthesize_reply(state: AgentState) -> AgentState:
        lang_code = state["language"]
        lang_name = LANG_NAMES.get(lang_code, "English")
        tool_json = json.dumps(state["tool_results"], default=str)

        # Try configured LLM (Gemini or OpenAI) if API key is present
        llm_reply = _try_llm_response(state["message"], lang_name, tool_json)
        if llm_reply:
            return {**state, "reply": llm_reply}

        # Deterministic grounded rule-based fallback
        reply = _rule_based_reply(state)
        return {**state, "reply": reply}

    graph = StateGraph(AgentState)
    graph.add_node("tools", classify_and_run_tools)
    graph.add_node("synthesize", synthesize_reply)
    graph.set_entry_point("tools")
    graph.add_edge("tools", "synthesize")
    graph.add_edge("synthesize", END)
    return graph.compile()


def _try_llm_response(user_msg: str, lang_name: str, tool_json: str) -> Optional[str]:
    system_prompt = (
        f"You are AgriConnect AI assistant. Reply in {lang_name}, short and simple (max 4 sentences). "
        "STRICT RULES: Use ONLY numbers, prices, and dates present in the tool results below—never invent numbers. "
        "Always mention the data source and date when citing prices. "
        "Never accept or reject a bid yourself—only propose actions for explicit user confirmation."
    )
    prompt = f"{system_prompt}\n\nUser question: {user_msg}\n\nTool Results:\n{tool_json}"

    if settings.GEMINI_API_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
            resp = httpx.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=12.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                if text:
                    return text.strip()
        except Exception as exc:
            logger.warning("Gemini API fallback triggered: %s", exc)

    if settings.OPENAI_API_KEY:
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={
                    "model": settings.OPENAI_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"User: {user_msg}\nTool Results: {tool_json}"},
                    ],
                    "max_tokens": 240,
                },
                timeout=12.0,
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            logger.warning("OpenAI API fallback triggered: %s", exc)

    return None


def _rule_based_reply(state: AgentState) -> str:
    results = state["tool_results"]
    intent = state["intent"]
    if not results:
        return "Ask me about live mandi prices, 7/14/30-day forecasts, best market, your bids, rewards, or creating a crop listing."

    r0 = results[0]
    if intent == "draft_listing":
        d = r0["draft"]
        return (
            f"I prepared a draft listing for **{d['quantity_kg']:.0f} kg {d['crop_name']}** "
            f"(Grade {d['quality_grade']}) at min ₹{d['min_price_paise'] / 100:.2f}/kg in {d['district']}. "
            "Please review and click **Confirm & Publish Listing** below to post it."
        )

    if intent == "best_bid":
        if r0.get("error") or r0.get("message"):
            return r0.get("error") or r0.get("message")
        return (
            f"Best live bid for **{r0['crop_name']}** (Listing #{r0['listing_id']}): "
            f"**₹{r0['price_inr_kg']:.2f}/kg** (Total ₹{r0['total_inr']:,.2f}) from {r0['buyer_name']} "
            f"({r0['delivery_terms']}). Min price was ₹{r0['min_price_inr_kg']:.2f}/kg. "
            "Please confirm explicitly on your dashboard to accept or reject."
        )

    if intent == "my_listings":
        items = r0.get("listings", [])
        if not items:
            return "You do not have any crop listings yet. Say 'list 500 kg tomatoes at 30 rupees' to draft one!"
        summary = "; ".join(
            f"#{x['id']} {x['crop_name']} ({x['quantity_kg']:.0f}kg, top ₹{x['highest_bid_inr'] or x['min_price_inr']}/kg, {x['status']})"
            for x in items[:3]
        )
        return f"You have {r0['count']} listing(s). Recent: {summary}."

    if intent in ("forecast", "market_prices"):
        mp = next((x for x in results if x.get("tool") == "get_market_prices"), {})
        fc = next((x for x in results if x.get("tool") == "forecast_price"), {})
        top_m = (mp.get("top_mandis") or [{}])[0]
        src = fc.get("data_source") or mp.get("data_source") or "DB"
        dt = fc.get("as_of_date") or mp.get("as_of_date") or "today"
        if fc.get("error"):
            return fc["error"]
        return (
            f"**{fc.get('crop_name', 'Crop')}** current modal price: **₹{fc.get('current_modal_price_paise', 0) / 100:.2f}/kg** "
            f"(Top mandi: {top_m.get('mandi_name', 'Local APMC')} at ₹{top_m.get('modal_price_paise', 0) / 100:.2f}/kg). "
            f"XGBoost 14-day forecast: **₹{fc.get('forecast_14d_paise', 0) / 100:.2f}/kg** ({fc.get('change_14d_pct', 0):+.1f}%, trend: {fc.get('trend')}, MAPE {fc.get('mape_pct')}%). "
            f"Recommendation: **{fc.get('recommendation', '').replace('_', ' ').upper()}** — {fc.get('advice')} "
            f"(Source: {src}, as of {dt})."
        )

    if intent == "recommend_market":
        bm = r0.get("best_market")
        if not bm:
            return r0.get("error", "No market data found.")
        return (
            f"Best mandi for **{r0['crop_name']}** from {r0['origin_district']}: **{bm['mandi_name']}** ({bm['distance_km']} km away). "
            f"Modal price ₹{bm['modal_price_paise'] / 100:.2f}/kg minus ~₹{bm['transport_cost_paise_per_kg'] / 100:.2f}/kg transport = "
            f"**₹{bm['net_price_paise_per_kg'] / 100:.2f}/kg net**. "
            f"(Source: {r0.get('data_source')}, as of {r0.get('as_of_date')})."
        )

    if intent == "rewards":
        offers = results[1].get("offers", []) if len(results) > 1 else []
        offer_txt = f" Top offer: {offers[0]['promo_code']} ({offers[0]['discount_pct']}% off)." if offers else ""
        return (
            f"You have **{r0['points_balance']} loyalty points** (up to ₹{r0['value_inr']} discount credit in the Equipment Store; never cash or loans). "
            f"Earn +25 pts per listing and +100 pts per completed sale.{offer_txt}"
        )

    if intent == "offers":
        offers = r0.get("offers", [])
        if not offers:
            return "No active sponsor offers right now."
        lines = ", ".join(f"{o['promo_code']} ({o['discount_pct']}% off {o['category']} by {o['sponsor']})" for o in offers[:3])
        return f"Active farmer sponsor offers: {lines}."

    answers = r0.get("answers", [])
    if answers:
        clean = re.sub(r"\n+", " ", answers[0]).strip()
        return f"{clean[:340]} (Source: /docs/faq.md)"
    return "I can help with crop prices, forecasts, best mandis, live bids, rewards, and listing creation."


def run_agent_chat(
    db: Session,
    user: Optional[User],
    message: str,
    language: Optional[str] = None,
    context: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    uid = user.id if user else 0
    role = user.role if user else "guest"
    lang = language or (user.language if user else "en")
    district = "Kolar"
    if user and user.role == "farmer":
        fp = db.query(FarmerProfile).filter(FarmerProfile.user_id == user.id).first()
        if fp:
            district = fp.district

    compiled = build_agent_graph(db)
    out = compiled.invoke(
        {
            "user_id": uid,
            "role": role,
            "language": lang,
            "district": district,
            "message": message,
            "context": context or {},
            "intent": "",
            "tool_calls": [],
            "tool_results": [],
            "proposed_action": None,
            "reply": "",
        }
    )
    return {
        "reply": out["reply"],
        "intent": out["intent"],
        "language": lang,
        "tool_calls": out["tool_calls"],
        "tool_results": out["tool_results"],
        "proposed_action": out["proposed_action"],
    }
