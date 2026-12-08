"""Telegram copy (Hungarian) and sending."""
from __future__ import annotations

import logging
import os
from datetime import date

from efw.baseline import Baseline
from efw.detect import Suspicion
from efw.http import request_json
from efw.models import VerifyResult, VerifyStatus

log = logging.getLogger("efw")

MONTHS = ["jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.",
          "nov.", "dec."]
CABIN_HU = {"economy": "turista", "premium_economy": "prémium turista", "business": "business",
            "first": "első"}
MAX_PAIRS = 3


def _eur(x: float) -> str:
    return f"{round(x):d} €"


def _pct(x: float) -> str:
    return f"−{round(x * 100):d}%"


def _d(d: date) -> str:
    return f"{MONTHS[d.month - 1]} {d.day}"


def _pair(dep: date, ret: date | None) -> str:
    if ret is None:
        return _d(dep)
    if (dep.year, dep.month) == (ret.year, ret.month):
        return f"{_d(dep)}–{ret.day}"
    return f"{_d(dep)} – {_d(ret)}"


def _city(iata: str, airports: dict) -> str:
    entry = airports.get(iata)
    return entry[1] if entry else iata


def format_first(items: list[Suspicion], airports: dict, unverified_only: bool = False,
                 max_pairs: int = MAX_PAIRS) -> str:
    items = sorted(items, key=lambda s: s.gap_eur, reverse=True)[:max_pairs]
    best = items[0]
    f = best.fare
    tag = ("⚠️ NEM ELLENŐRZÖTT (elfogyott a napi keret)" if unverified_only
           else "🔎 GYANÚS ÁR – ellenőrzés folyamatban")
    lines = [
        f"🔥 {_pct(best.gap_pct)}  (−{_eur(best.gap_eur)}) · {tag}",
        f"{_city(f.origin, airports)} → {_city(f.destination, airports)} · "
        f"{'retúr' if f.trip_type == 'return' else 'egyirányú'} · {CABIN_HU.get(f.cabin, f.cabin)}",
        f"Most: {_eur(f.price)}   |   Szokásos ár: {_eur(best.baseline.value)}",
        "Dátumok: " + " · ".join(_pair(s.fare.depart, s.fare.ret) for s in items),
        "✈️ közvetlen járat" + (f" · {f.airline}" if f.airline else ""),
        f.link,
    ]
    return "\n".join(lines)


def format_second(result: VerifyResult, base: Baseline) -> str:
    if result.status == VerifyStatus.CONFIRMED and result.google_price is not None:
        pct = (base.value - result.google_price) / base.value
        text = f"✅ Megerősítve – még elérhető: {_eur(result.google_price)} ({_pct(pct)})"
        if result.typical_low is not None and result.typical_high is not None:
            text += f" · Google szerint szokásos: {round(result.typical_low)}–{_eur(result.typical_high)}"
        return text
    if result.status == VerifyStatus.EXPIRED and result.google_price is not None:
        return f"❌ Már nem elérhető ({_eur(result.google_price)})"
    return "⚠️ Nem ellenőrizhető"


def format_health(hours: int) -> str:
    return f"⚠️ A Jegyvadász {hours} órája nem kap adatot."


def format_learning_started() -> str:
    return ("✅ Elindult a Jegyvadász. Az első 2–3 hétben árakat gyűjt, "
            "riasztás csak utána várható.")


def send(text: str, reply_to: int | None = None, session=None, token: str | None = None,
         chat_id: str | None = None) -> int | None:
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID", "")
    payload = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
    if reply_to is not None:
        payload["reply_to_message_id"] = reply_to
        payload["allow_sending_without_reply"] = True
    status, body = request_json(session, "post", f"https://api.telegram.org/bot{token}/sendMessage",
                                json=payload)
    if isinstance(body, dict) and body.get("ok"):
        return body["result"]["message_id"]
    log.warning("Telegram-küldés sikertelen (%s): %s", status,
                body.get("description") if isinstance(body, dict) else body)
    return None
