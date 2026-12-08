from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from efw.config import Config
from efw.detect import Suspicion
from efw.models import Fare


def alert_key(fare: Fare) -> str:
    return f"{fare.origin}-{fare.destination}-{fare.cabin}-{fare.trip_type}"


def group_suspicions(items: list[Suspicion], cfg: Config) -> list[list[Suspicion]]:
    groups: dict[str, list[Suspicion]] = defaultdict(list)
    for s in items:
        groups[alert_key(s.fare)].append(s)
    out = [sorted(g, key=lambda s: s.gap_eur, reverse=True)[: cfg.max_pairs] for g in groups.values()]
    def priority(o: str) -> int:
        return cfg.origins.index(o) if o in cfg.origins else len(cfg.origins)
    return sorted(out, key=lambda g: (priority(g[0].fare.origin), -g[0].gap_eur))


def should_alert(store, key: str, best_price: float, now: datetime, cfg: Config) -> bool:
    last = store.last_alert(key)
    if last is None:
        return True
    at, price = last
    if now - at > timedelta(hours=cfg.dedupe_hours):
        return True
    return best_price <= price * (1 - cfg.redrop_pct) + 1e-9
