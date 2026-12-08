"""Weekly business/first/premium-economy sampling on Google Flights (SerpApi).

The free Travelpayouts data has no premium cabins, so a few live samples per week on the
busiest long-haul routes build the usual price (Google's typical range or own samples).
At most one sample per hourly run and two per Madrid day, so verification budget remains.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from urllib.parse import quote

from efw.baseline import compute_baseline
from efw.budget import Budget
from efw.config import Config
from efw.detect import Suspicion, check, is_europe
from efw.models import Fare

log = logging.getLogger("efw")
CABIN_ORDER = ("business",)  # spec 5.5: business sampling only
MAX_PER_DAY = 2


def _link(f: Fare) -> str:
    q = f"Flights from {f.origin} to {f.destination} on {f.depart} through {f.ret} {f.cabin.replace('_', ' ')}"
    return "https://www.google.com/travel/flights?q=" + quote(q)


def _next_target(store, cfg: Config) -> tuple[str, str, str] | None:
    candidates = []
    for ci, cabin in enumerate(CABIN_ORDER):
        for ri, (origin, dest) in enumerate(cfg.premium_routes):
            last = store.get_meta(f"premium_last:{origin}-{dest}:{cabin}") or ""
            candidates.append((last, ci, ri, origin, dest, cabin))
    if not candidates:
        return None
    _, _, _, origin, dest, cabin = min(candidates)
    return origin, dest, cabin


def sample_premium(deps, cfg: Config, now: datetime, budget: Budget) -> list[Suspicion]:
    store = deps.store
    day_key = f"premium_day:{budget.day.isoformat()}"
    if int(store.get_meta(day_key) or 0) >= MAX_PER_DAY or not budget.can_sample_premium():
        return []
    target = _next_target(store, cfg)
    if target is None:
        return []
    origin, dest, cabin = target
    weeks = 6 + budget.day.isocalendar()[1] % 5  # 6–10 weeks out, varies week to week
    depart = now.date() + timedelta(weeks=weeks)
    probe = Fare(origin, dest, "", depart, depart + timedelta(days=7), cabin, 0.0, "EUR", "", now)

    result = deps.search_google(probe)
    if result is None:
        return []
    budget.spend_premium()
    store.set_meta(day_key, str(int(store.get_meta(day_key) or 0) + 1))
    store.set_meta(f"premium_last:{origin}-{dest}:{cabin}", now.isoformat())

    price, rng = result
    range_key = f"premium_range:{origin}-{dest}:{cabin}"
    if rng:
        store.set_meta(range_key, json.dumps(rng))
    else:
        saved = store.get_meta(range_key)
        rng = tuple(json.loads(saved)) if saved else None
    if price is None:
        return []

    fare = Fare(origin, dest, "", depart, depart + timedelta(days=7), cabin, price, "EUR", "", now)
    fare = Fare(**{**fare.__dict__, "link": _link(fare)})
    store.add_fares([fare])
    base = compute_baseline(store, cfg, fare, now, google_range=rng)
    if base is None:
        return []
    s = check(fare, base, is_europe(dest, cfg, deps.airports), cfg)
    return [s] if s else []
