"""Hourly run: collect -> baseline -> detect -> instant Telegram -> verify -> reply."""
from __future__ import annotations

import logging
import os
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable

from efw.alerting import alert_key, group_suspicions, should_alert
from efw.baseline import compute_baseline, group_key
from efw.budget import Budget
from efw.config import Config, load_config
from efw.detect import Suspicion, check, is_europe, load_airports
from efw.models import Fare
from efw.scope import in_scope
from efw.page import build_rows, render_html, write_page
from efw.sources import serpapi, travelpayouts
from efw.store import Store
from efw import telegram

log = logging.getLogger("efw")
HEALTH_HOURS = 6


@dataclass
class Deps:
    store: Store
    airports: dict
    fetch: Callable[[str, datetime], list[Fare]]
    search_google: Callable[[Fare], object]
    send: Callable[..., int | None]
    extra_suspicions: Callable[["Deps", Config, datetime, Budget], list[Suspicion]] | None = None


@dataclass
class RunReport:
    fares_collected: int = 0
    alerts_sent: int = 0
    verified: int = 0
    errors: list[str] = field(default_factory=list)


def _collect(cfg: Config, now: datetime, deps: Deps, rep: RunReport) -> list[Fare]:
    fares: list[Fare] = []
    # Origins are fetched in parallel to keep each hourly run short (GitHub Actions minutes).
    with ThreadPoolExecutor(max_workers=max(1, len(cfg.origins))) as pool:
        futures = {origin: pool.submit(deps.fetch, origin, now) for origin in cfg.origins}
        for origin, fut in futures.items():  # config order: MAD and BCN first
            try:
                got = fut.result()
            except Exception as e:  # one bad origin must not stop the run
                log.exception("Adatgyűjtési hiba: %s", origin)
                rep.errors.append(f"{origin}: {e}")
                continue
            fares.extend(f for f in got if in_scope(f, cfg, deps.airports))
    unknown = sorted({f.destination for f in fares if f.destination not in deps.airports})
    if unknown:
        log.info("Ismeretlen reptér(ek), bővíthető a data/airports.csv: %s", ", ".join(unknown))
    return fares


def _cheapest_per_itinerary(fares: list[Fare]) -> list[Fare]:
    best: dict[tuple, Fare] = {}
    for f in fares:
        k = (f.origin, f.destination, f.cabin, f.depart, f.ret, f.airline)
        if k not in best or f.price < best[k].price:
            best[k] = f
    return list(best.values())


def _detect(cfg: Config, now: datetime, deps: Deps, fares: list[Fare]) -> list[Suspicion]:
    out = []
    cache: dict[str, object] = {}
    for f in _cheapest_per_itinerary(fares):
        key = group_key(f)
        if key not in cache:  # one history query per group per run
            cache[key] = compute_baseline(deps.store, cfg, f, now)
        base = cache[key]
        if base is None:
            continue
        s = check(f, base, is_europe(f.destination, cfg, deps.airports), cfg)
        if s:
            out.append(s)
    return out


def _alert(cfg: Config, now: datetime, deps: Deps, susp: list[Suspicion], budget: Budget,
           rep: RunReport) -> None:
    for group in group_suspicions(susp, cfg):
        try:
            _alert_group(cfg, now, deps, group, budget, rep)
        except Exception:  # one bad group must not stop the others or the health check
            log.exception("Riasztási hiba: %s", alert_key(group[0].fare))


def _alert_group(cfg: Config, now: datetime, deps: Deps, group: list[Suspicion], budget: Budget,
                 rep: RunReport) -> None:
    best = group[0]
    key = alert_key(best.fare)
    if not should_alert(deps.store, key, best.fare.price, now, cfg):
        return
    europe = is_europe(best.fare.destination, cfg, deps.airports)
    if budget.can_verify():
        mid = deps.send(telegram.format_first(group, deps.airports, max_pairs=cfg.max_pairs))
        if mid is None:
            return
        rep.alerts_sent += 1
        result = serpapi.verify(best, budget, cfg, europe, search=deps.search_google)
        rep.verified += 1
        deps.send(telegram.format_second(result, best.baseline), reply_to=mid)
        deps.store.record_alert(key, best.fare.price, now, mid)
    elif best.gap_pct >= cfg.unverified_pct:
        mid = deps.send(telegram.format_first(group, deps.airports, unverified_only=True,
                                              max_pairs=cfg.max_pairs))
        if mid is not None:
            rep.alerts_sent += 1
            deps.store.record_alert(key, best.fare.price, now, mid)


def _health(now: datetime, deps: Deps, rep: RunReport) -> None:
    st = deps.store
    if rep.fares_collected > 0:
        st.set_meta("last_success", now.isoformat())
        st.set_meta("health_alerted", None)
        return
    last = st.get_meta("last_success")
    if last is None:  # never succeeded yet: start the clock now
        st.set_meta("last_success", now.isoformat())
        return
    elapsed = now - datetime.fromisoformat(last)
    if elapsed > timedelta(hours=HEALTH_HOURS) and not st.get_meta("health_alerted"):
        if deps.send(telegram.format_health(int(elapsed.total_seconds() // 3600))) is not None:
            st.set_meta("health_alerted", "1")


def run_once(cfg: Config, now: datetime, deps: Deps) -> RunReport:
    rep = RunReport()
    st = deps.store
    if not st.get_meta("learning_sent"):
        if deps.send(telegram.format_learning_started()) is not None:
            st.set_meta("learning_sent", "1")

    fares = _collect(cfg, now, deps, rep)
    rep.fares_collected = len(fares)
    st.add_fares(fares)
    st.prune(now - timedelta(days=cfg.baseline_days))

    budget = Budget(st, cfg, now)
    susp = _detect(cfg, now, deps, fares)
    if deps.extra_suspicions:
        try:
            susp += deps.extra_suspicions(deps, cfg, now, budget)
        except Exception:
            log.exception("Prémium mintavételi hiba")
    _alert(cfg, now, deps, susp, budget, rep)
    _health(now, deps, rep)
    return rep


def _real_deps(cfg: Config, store: Store, airports: dict, months: list[int]) -> Deps:
    from efw.premium import sample_premium
    return Deps(
        store=store, airports=airports,
        fetch=lambda origin, now: travelpayouts.fetch_direct_fares(
            origin, None, "economy", now, month_indices=months),
        search_google=serpapi.search_google,
        send=telegram.send,
        extra_suspicions=sample_premium,
    )


def _dry_deps(store: Store, airports: dict) -> Deps:
    ids = iter(range(1, 10_000))

    def send(text, reply_to=None):
        print(("↳ " if reply_to else "") + text + "\n")
        return next(ids)

    return Deps(store=store, airports=airports, fetch=lambda origin, now: [],
                search_google=lambda fare: None, send=send)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config(os.environ.get("EFW_CONFIG", "config.toml"))
    airports = load_airports(cfg.airports_path)
    started = time.monotonic()
    if os.environ.get("EFW_DRY_RUN") == "1":
        store = Store(os.path.join(tempfile.mkdtemp(), "dry.sqlite"))
        deps = _dry_deps(store, airports)
    else:
        missing = [k for k in ("TRAVELPAYOUTS_TOKEN", "SERPAPI_KEY", "TELEGRAM_BOT_TOKEN",
                               "TELEGRAM_CHAT_ID") if not os.environ.get(k)]
        if missing:
            log.error("Hiányzó titkos kulcs(ok): %s", ", ".join(missing))
            return 2
        store = Store(cfg.db_path)
    now = datetime.now(timezone.utc)
    last_far = store.get_meta("last_far_fetch")
    months = travelpayouts.months_for_run(now, cfg, datetime.fromisoformat(last_far) if last_far else None)
    if os.environ.get("EFW_DRY_RUN") != "1":
        deps = _real_deps(cfg, store, airports, months)
    rep = run_once(cfg, now, deps)
    if len(months) > cfg.near_months and rep.fares_collected > 0 and not rep.errors:
        store.set_meta("last_far_fetch", now.isoformat())
    site_dir = os.environ.get("EFW_SITE_DIR") or (tempfile.mkdtemp() if os.environ.get("EFW_DRY_RUN") == "1" else "site")
    try:
        write_page(render_html(build_rows(store, cfg, airports, now), now, airports),
                   os.path.join(site_dir, "index.html"))
    except Exception:
        log.exception("Az áttekintő oldal elkészítése nem sikerült")
    log.info("Kész %.1f mp alatt: %d ár, %d riasztás, %d ellenőrzés, hibák: %s",
             time.monotonic() - started, rep.fares_collected, rep.alerts_sent, rep.verified,
             rep.errors or "nincs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
