from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


def _read_list(path: Path) -> list[str]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line.upper())
    return out


@dataclass(frozen=True)
class Config:
    origins: list[str]
    destinations: list[str]
    europe_countries: set[str]
    pct_threshold: float = 0.50
    min_gap_europe: float = 40
    min_gap_world: float = 150
    unverified_pct: float = 0.65
    baseline_days: int = 60
    min_obs: int = 10
    min_days: int = 5
    serp_daily: int = 8
    serp_premium_weekly: int = 10
    dedupe_hours: int = 48
    redrop_pct: float = 0.10
    max_pairs: int = 3
    db_path: str = "state/efw.sqlite"
    airports_path: str = "data/airports.csv"
    premium_routes: list[tuple[str, str]] = field(default_factory=list)
    min_duration: dict[str, int] = field(default_factory=dict)
    longhaul: dict[str, set[str]] = field(default_factory=dict)
    near_months: int = 3
    total_months: int = 11
    domestic_country: str = "ES"


def load_config(path: str = "config.toml") -> Config:
    p = Path(path)
    raw = tomllib.loads(p.read_text(encoding="utf-8"))
    base = p.parent
    files = raw.pop("files", {})
    dests = _read_list(base / files.get("destinations", "data/destinations.txt"))
    europe = set(_read_list(base / files.get("europe_countries", "data/europe_countries.txt")))
    th = raw.get("thresholds", {})
    serp = raw.get("serpapi", {})
    alerts = raw.get("alerts", {})
    premium = [tuple(r.split("-")) for r in raw.get("premium", {}).get("routes", [])]
    scope = raw.get("scope", {})
    min_duration, longhaul = {}, {}
    for origin, rule in scope.items():
        if isinstance(rule, dict):
            if "min_duration_min" in rule:
                min_duration[origin.upper()] = int(rule["min_duration_min"])
            if "longhaul_file" in rule:
                longhaul[origin.upper()] = set(_read_list(base / rule["longhaul_file"]))
    return Config(
        origins=[o.upper() for o in raw["origins"]],
        destinations=dests,
        europe_countries=europe,
        pct_threshold=th.get("pct", 0.50),
        min_gap_europe=th.get("min_gap_europe_eur", 40),
        min_gap_world=th.get("min_gap_world_eur", 150),
        unverified_pct=th.get("unverified_pct", 0.65),
        baseline_days=th.get("baseline_days", 60),
        min_obs=th.get("min_observations", 10),
        min_days=th.get("min_distinct_days", 5),
        serp_daily=serp.get("daily_budget", 8),
        serp_premium_weekly=serp.get("premium_weekly", 10),
        dedupe_hours=alerts.get("dedupe_hours", 48),
        redrop_pct=alerts.get("redrop_pct", 0.10),
        max_pairs=alerts.get("max_pairs", 3),
        db_path=raw.get("db_path", "state/efw.sqlite"),
        airports_path=str(base / files.get("airports", "data/airports.csv")),
        premium_routes=premium,
        min_duration=min_duration,
        longhaul=longhaul,
        near_months=scope.get("near_months", 3),
        total_months=scope.get("total_months", 11),
        domestic_country=str(scope.get("domestic_country", "ES")).upper(),
    )
