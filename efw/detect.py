from __future__ import annotations

import csv
from dataclasses import dataclass

from efw.baseline import Baseline
from efw.config import Config
from efw.models import Fare


@dataclass(frozen=True)
class Suspicion:
    fare: Fare
    baseline: Baseline
    gap_eur: float
    gap_pct: float


def load_airports(path: str) -> dict[str, tuple[str, str]]:
    """IATA -> (country ISO-2, city name)."""
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["iata"].upper(): (r["country"].upper(), r["city"]) for r in csv.DictReader(fh)}


def is_europe(dest_iata: str, cfg: Config, airports: dict[str, tuple[str, str]]) -> bool:
    entry = airports.get(dest_iata.upper())
    return bool(entry) and entry[0] in cfg.europe_countries


def check(fare: Fare, baseline: Baseline, europe: bool, cfg: Config) -> Suspicion | None:
    if baseline.value <= 0:
        return None
    gap = baseline.value - fare.price
    pct = gap / baseline.value
    min_gap = cfg.min_gap_europe if europe else cfg.min_gap_world
    if pct >= cfg.pct_threshold and gap >= min_gap:
        return Suspicion(fare, baseline, round(gap, 2), pct)
    return None
