"""Which fares count: ALC/VLC every international direct flight, MAD only 5+ hour flights."""
from __future__ import annotations

from efw.config import Config
from efw.models import Fare


def in_scope(fare: Fare, cfg: Config, airports: dict) -> bool:
    if fare.origin not in cfg.origins:
        return False
    entry = airports.get(fare.destination)
    if entry and entry[0] == cfg.domestic_country:
        return False
    min_dur = cfg.min_duration.get(fare.origin)
    if min_dur is None:
        return True
    if fare.duration_min is not None:
        return fare.duration_min >= min_dur
    return fare.destination in cfg.longhaul.get(fare.origin, set())
