from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median

from efw.config import Config
from efw.models import Fare

PREMIUM_MIN_SAMPLES = 3


def is_premium(fare: Fare) -> bool:
    return fare.cabin != "economy"


def length_bucket(fare: Fare) -> str:
    n = fare.nights
    if n is None:
        return "oneway"
    if n <= 5:
        return "short"
    if n <= 14:
        return "medium"
    return "long"


def group_key(fare: Fare) -> str:
    base = f"{fare.origin}-{fare.destination}-{fare.cabin}-{fare.trip_type}"
    if is_premium(fare):
        return base
    return f"{base}-{fare.depart:%Y-%m}-{length_bucket(fare)}"


@dataclass(frozen=True)
class Baseline:
    value: float
    n_obs: int
    n_days: int
    source: str  # "own" | "google"


def compute_baseline(store, cfg: Config, fare: Fare, now: datetime,
                     google_range: tuple[float, float] | None = None) -> Baseline | None:
    since = now - timedelta(days=cfg.baseline_days)
    month = None if is_premium(fare) else f"{fare.depart:%Y-%m}"
    rows = store.observations(fare.origin, fare.destination, fare.cabin, fare.trip_type, since,
                              depart_month=month)
    key = group_key(fare)
    rows = [(f, d) for f, d in rows if group_key(f) == key]
    prices = [f.price for f, _ in rows]
    days = {d for _, d in rows}

    if is_premium(fare):
        if google_range:
            lo, hi = google_range
            return Baseline((lo + hi) / 2, len(prices), len(days), "google")
        if len(prices) >= PREMIUM_MIN_SAMPLES:
            return Baseline(median(prices), len(prices), len(days), "own")
        return None

    if len(prices) < cfg.min_obs or len(days) < cfg.min_days:
        return None
    return Baseline(median(prices), len(prices), len(days), "own")
