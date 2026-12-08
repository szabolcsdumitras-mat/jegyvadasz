"""Stage 1: cached direct-flight prices from the Travelpayouts (Aviasales) Data API.

The v3 prices_for_dates endpoint has no cabin-class parameter, so only economy is
collected here; premium cabins come from SerpApi sampling (efw/premium.py).
"""
from __future__ import annotations

import logging
import os
from datetime import date, datetime

from efw.http import request_json
from efw.models import Fare

log = logging.getLogger("efw")
URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
LINK_BASE = "https://www.aviasales.com"
DEFAULT_MONTHS = 11
PAGE_LIMIT = 1000
MAX_PAGES = 5


def _months(now: datetime, n: int) -> list[str]:
    y, m = now.year, now.month
    out = []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


FAR_EVERY_MIN = 50


def months_for_run(now: datetime, cfg, last_far: datetime | None) -> list[int]:
    """Near months every run; far months when the last successful far fetch is 50+ minutes old."""
    near = list(range(cfg.near_months))
    if last_far is None or (now - last_far).total_seconds() >= FAR_EVERY_MIN * 60:
        return near + list(range(cfg.near_months, cfg.total_months))
    return near


def _parse(row: dict, now: datetime) -> Fare | None:
    try:
        if row.get("transfers", 0) or row.get("return_transfers", 0):
            return None
        if float(row["price"]) <= 0:
            return None
        depart = date.fromisoformat(row["departure_at"][:10])
        ret = date.fromisoformat(row["return_at"][:10]) if row.get("return_at") else None
        if depart <= now.date():
            return None
        link = row.get("link") or ""
        dur = row.get("duration_to")
        if dur is None and ret is None:
            dur = row.get("duration")
        dur = int(dur) if isinstance(dur, (int, float)) and dur > 0 else None
        return Fare(
            origin=row.get("origin_airport") or row["origin"],
            destination=row.get("destination_airport") or row["destination"],
            airline=row.get("airline") or "",
            depart=depart, ret=ret, cabin="economy", price=float(row["price"]),
            currency="EUR", link=LINK_BASE + link if link.startswith("/") else link,
            seen_at=now, duration_min=dur,
        )
    except (KeyError, ValueError, TypeError) as e:
        log.warning("Hibás Travelpayouts-sor kihagyva: %s", e)
        return None


def fetch_direct_fares(origin: str, destination: str | None, cabin: str, now: datetime,
                       session=None, months: int = DEFAULT_MONTHS,
                       token: str | None = None,
                       month_indices: list[int] | None = None) -> list[Fare]:
    if cabin != "economy":
        return []
    token = token or os.environ.get("TRAVELPAYOUTS_TOKEN", "")
    fares: list[Fare] = []
    all_months = _months(now, max(months, max(month_indices) + 1 if month_indices else 0))
    chosen = [all_months[i] for i in month_indices] if month_indices is not None else all_months[:months]
    for month in chosen:
        for one_way in ("false", "true"):
            for page in range(1, MAX_PAGES + 1):
                params = {
                    "origin": origin, "departure_at": month, "one_way": one_way,
                    "direct": "true", "currency": "eur", "market": "es",
                    "sorting": "price", "unique": "false", "limit": PAGE_LIMIT, "page": page,
                    "token": token,
                }
                if destination:
                    params["destination"] = destination
                status, body = request_json(session, "get", URL, params=params)
                if not isinstance(body, dict) or not body.get("success"):
                    if status:
                        log.warning("Travelpayouts üres/hibás válasz (%s) %s %s", status, origin, month)
                    break
                if str(body.get("currency", "eur")).lower() != "eur":
                    log.warning("Nem EUR pénznem, kihagyva: %s", body.get("currency"))
                    break
                rows = body.get("data") or []
                for row in rows:
                    f = _parse(row, now) if isinstance(row, dict) else None
                    if f:
                        fares.append(f)
                if len(rows) < PAGE_LIMIT:
                    break
                if page == MAX_PAGES:
                    log.warning("Travelpayouts: %s %s több mint %d találat, a többi kimarad",
                                origin, month, PAGE_LIMIT * MAX_PAGES)
    return fares
