"""Shared HTTP helper: one retry on network errors, 429 and 5xx; never raises."""
from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger("efw")
RETRY_DELAY = 2.0


def request_json(session, method: str, url: str, **kw):
    """Return (status, json_or_None). status 0 = network error."""
    session = session or requests.Session()
    kw.setdefault("timeout", 20)
    status, body = 0, None
    for attempt in range(2):
        try:
            resp = getattr(session, method)(url, **kw)
            status = resp.status_code
            if status == 429 or status >= 500:
                raise requests.HTTPError(f"HTTP {status}")
            try:
                body = resp.json()
            except ValueError:
                log.warning("Nem JSON válasz: %s", url)
                return status, None
            return status, body
        except requests.RequestException as e:
            log.warning("HTTP hiba (%s. próba) %s: %s", attempt + 1, url, e)
            if attempt == 0:
                time.sleep(RETRY_DELAY)
    return status, None
