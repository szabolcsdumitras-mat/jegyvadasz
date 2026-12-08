"""Hungarian overview page (Jegyvadász): today's cheapest direct fare per destination vs. the usual price."""
from __future__ import annotations

import html
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

from efw.baseline import compute_baseline
from efw.config import Config
from efw.detect import check, is_europe
from efw.models import Fare
from efw.store import MADRID, madrid_day
from efw.telegram import _pair  # shared Hungarian date formatting

POOLED_MIN = 3
TITLES = {
    "ALC": "Alicante – közvetlen nemzetközi járatok",
    "VLC": "Valencia – közvetlen nemzetközi járatok",
    "MAD": "Madrid – 5 óránál hosszabb közvetlen járatok",
}


@dataclass
class Row:
    origin: str
    destination: str
    city: str
    fare: Fare | None
    usual: float | None
    pooled: bool
    pct: float | None
    hot: bool


def _cheapest_per_destination(fares: list[Fare]) -> dict[str, Fare]:
    best: dict[str, Fare] = {}
    for f in fares:
        cur = best.get(f.destination)
        # prefer return fares; within the same trip type, the cheapest
        key = (f.ret is None, f.price)
        if cur is None or key < (cur.ret is None, cur.price):
            best[f.destination] = f
    return best


def build_rows(store, cfg: Config, airports: dict, now: datetime) -> dict[str, list[Row]]:
    out: dict[str, list[Row]] = {}
    since = now - timedelta(days=cfg.baseline_days)
    for origin in cfg.origins:
        rows = []
        for dest, f in _cheapest_per_destination(store.fares_seen_on(origin, madrid_day(now))).items():
            own = compute_baseline(store, cfg, f, now)
            usual, pooled, hot = None, False, False
            if own:
                usual = own.value
                hot = check(f, own, is_europe(dest, cfg, airports), cfg) is not None
            else:
                obs = [o.price for o, _ in store.observations(origin, dest, f.cabin, f.trip_type, since)]
                if len(obs) >= POOLED_MIN:
                    usual, pooled = median(obs), True
            pct = (usual - f.price) / usual if usual else None
            city = airports.get(dest, (None, dest))[1]
            rows.append(Row(origin, dest, city, f, usual, pooled, pct, hot))
        rows.sort(key=lambda r: (r.pct is None, -(r.pct or 0), r.fare.price if r.fare else 0))
        out[origin] = rows
    return out


def _e(x) -> str:
    return html.escape(str(x), quote=True)


def _eur(x: float) -> str:
    return f"{round(x):d} €"


def _row_html(r: Row) -> str:
    f = r.fare
    if r.usual is None:
        usual, diff = "—", "még tanul"
    else:
        usual = ("~" if r.pooled else "") + _eur(r.usual)
        diff = f"−{round(r.pct * 100):d}%" if r.pct and r.pct > 0 else f"+{round(-(r.pct or 0) * 100):d}%"
    cls = ' class="hot"' if r.hot else ""
    return (f"<tr{cls}><td>{'🔥 ' if r.hot else ''}{_e(r.city)}</td><td>{_e(_eur(f.price))}</td>"
            f"<td>{_e(usual)}</td><td>{_e(diff)}</td><td>{_e(_pair(f.depart, f.ret))}</td>"
            f'<td><a href="{_e(f.link)}" target="_blank" rel="noopener">Megnyitás</a></td></tr>')


CSS = """body{font-family:system-ui,sans-serif;margin:0;padding:12px;background:#fafafa;color:#222}
h1{font-size:1.2em}h2{font-size:1.05em;margin-top:1.6em}nav a{margin-right:12px}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:520px;background:#fff}
th,td{padding:6px 8px;border-bottom:1px solid #eee;text-align:left;white-space:nowrap}
tr.hot{background:#fff1e6;font-weight:600}.muted{color:#888}"""


def render_html(rows: dict[str, list[Row]], now: datetime, airports: dict) -> str:
    stamp = now.astimezone(MADRID).strftime("%H:%M")
    nav = " ".join(f'<a href="#{o}">{_e(TITLES.get(o, o).split(" –")[0])}</a>' for o in rows)
    parts = [
        "<!DOCTYPE html>", '<html lang="hu"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Jegyvadász</title>", f"<style>{CSS}</style></head><body>",
        f"<h1>Jegyvadász · frissítve: {stamp}</h1>", f"<nav>{nav}</nav>",
    ]
    for origin, items in rows.items():
        parts.append(f'<h2 id="{_e(origin)}">{_e(TITLES.get(origin, origin))}</h2>')
        if not items:
            parts.append('<p class="muted">Még nincs adat.</p>')
            continue
        parts.append('<div class="wrap"><table><tr><th>Cél</th><th>Most</th><th>Szokásos</th>'
                     "<th>Különbség</th><th>Dátumok</th><th></th></tr>")
        parts.extend(_row_html(r) for r in items)
        parts.append("</table></div>")
    parts.append('<p class="muted">Csak közvetlen járatok. A szokásos ár az elmúlt 60 nap ára; '
                 "„~” = az útvonal összes hónapja alapján.</p></body></html>")
    return "\n".join(parts)


def write_page(content: str, path: str = "site/index.html") -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
