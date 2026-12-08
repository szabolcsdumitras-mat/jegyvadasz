"""Stage 2: live check of a suspicious fare on Google Flights via SerpApi (nonstop only)."""
from __future__ import annotations

import logging
import os
from dataclasses import replace

from efw.budget import Budget
from efw.config import Config
from efw.detect import Suspicion, check
from efw.http import request_json
from efw.models import Fare, VerifyResult, VerifyStatus

log = logging.getLogger("efw")
URL = "https://serpapi.com/search"
CLASS_CODE = {"economy": 1, "premium_economy": 2, "business": 3, "first": 4}

# search_google result: None = error (budget not spent);
# (price | None, (low, high) | None) = successful search (price None = no nonstop found)
SearchResult = tuple[float | None, tuple[float, float] | None] | None


def search_google(fare: Fare, session=None, api_key: str | None = None) -> SearchResult:
    params = {
        "engine": "google_flights",
        "departure_id": fare.origin, "arrival_id": fare.destination,
        "outbound_date": fare.depart.isoformat(),
        "type": 2 if fare.ret is None else 1,
        "travel_class": CLASS_CODE.get(fare.cabin, 1),
        "stops": 1, "currency": "EUR", "hl": "es", "gl": "es",
        "api_key": api_key or os.environ.get("SERPAPI_KEY", ""),
    }
    if fare.ret is not None:
        params["return_date"] = fare.ret.isoformat()
    status, body = request_json(session, "get", URL, params=params, timeout=60)
    if status != 200 or not isinstance(body, dict):
        return None
    insights = body.get("price_insights") or {}
    rng = insights.get("typical_price_range")
    rng = (float(rng[0]), float(rng[1])) if rng and len(rng) == 2 else None
    if body.get("error"):
        if "result" in str(body["error"]).lower():
            return (None, rng)
        log.warning("SerpApi hiba: %s", body["error"])
        return None
    options = (body.get("best_flights") or []) + (body.get("other_flights") or [])
    priced = [o for o in options if isinstance(o.get("price"), (int, float))]
    if not priced:
        return (None, rng)
    same_airline = [o for o in priced
                    if fare.airline and any(str(l.get("flight_number", "")).startswith(fare.airline + " ")
                                            for l in o.get("flights", []))]
    best = min(same_airline or priced, key=lambda o: o["price"])
    return float(best["price"]), rng


def verify(susp: Suspicion, budget: Budget, cfg: Config, europe: bool,
           search=search_google) -> VerifyResult:
    if not budget.can_verify():
        return VerifyResult(VerifyStatus.SKIPPED_BUDGET)
    try:
        result = search(susp.fare)
        price, rng = result if result is not None else (None, None)
        low, high = (float(rng[0]), float(rng[1])) if rng else (None, None)
        price = float(price) if price is not None else None
    except Exception:
        log.exception("Google Flights-ellenőrzés hiba")
        return VerifyResult(VerifyStatus.ERROR)
    if result is None:
        return VerifyResult(VerifyStatus.ERROR)
    budget.spend()
    if price is None:
        return VerifyResult(VerifyStatus.NO_RESULT, None, low, high)
    live = replace(susp.fare, price=price)
    status = VerifyStatus.CONFIRMED if check(live, susp.baseline, europe, cfg) else VerifyStatus.EXPIRED
    return VerifyResult(status, price, low, high)
