from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from efw.models import Fare

MADRID = ZoneInfo("Europe/Madrid")

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    origin TEXT, destination TEXT, cabin TEXT, depart TEXT, ret TEXT, airline TEXT,
    madrid_day TEXT, price REAL, currency TEXT, link TEXT, seen_at TEXT,
    PRIMARY KEY (origin, destination, cabin, depart, ret, airline, madrid_day)
);
CREATE INDEX IF NOT EXISTS obs_group ON observations (origin, destination, cabin, seen_at);
CREATE TABLE IF NOT EXISTS alerts (key TEXT PRIMARY KEY, price REAL, at TEXT, message_id INTEGER);
CREATE TABLE IF NOT EXISTS serp_daily (day TEXT PRIMARY KEY, used INTEGER);
CREATE TABLE IF NOT EXISTS serp_weekly (week TEXT, kind TEXT, used INTEGER, PRIMARY KEY (week, kind));
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
"""


def madrid_day(dt: datetime) -> date:
    return dt.astimezone(MADRID).date()


class Store:
    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(db_path)
        self.db.executescript(SCHEMA)

    def add_fares(self, fares: list[Fare]) -> int:
        n = 0
        with self.db:
            for f in fares:
                cur = self.db.execute(
                    """INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT DO UPDATE SET price=excluded.price, link=excluded.link,
                           seen_at=excluded.seen_at
                       WHERE excluded.price < observations.price""",
                    (f.origin, f.destination, f.cabin, f.depart.isoformat(),
                     f.ret.isoformat() if f.ret else "", f.airline,
                     madrid_day(f.seen_at).isoformat(), f.price, f.currency, f.link,
                     f.seen_at.isoformat()),
                )
                n += cur.rowcount
        return n

    def observations(self, origin: str, destination: str, cabin: str, trip_type: str,
                     since: datetime, depart_month: str | None = None) -> list[tuple[Fare, date]]:
        ret_clause = "ret = ''" if trip_type == "oneway" else "ret != ''"
        if depart_month:  # "YYYY-MM"; depart is stored as ISO date text
            ret_clause += f" AND substr(depart, 1, 7) = '{depart_month[:7]}'"
        rows = self.db.execute(
            f"""SELECT origin, destination, airline, depart, ret, cabin, price, currency, link,
                       seen_at, madrid_day FROM observations
                WHERE origin=? AND destination=? AND cabin=? AND {ret_clause} AND seen_at >= ?""",
            (origin, destination, cabin, since.isoformat()),
        ).fetchall()
        out = []
        for o, d, al, dep, ret, cab, price, cur, link, seen, day in rows:
            out.append((Fare(o, d, al, date.fromisoformat(dep),
                             date.fromisoformat(ret) if ret else None, cab, price, cur, link,
                             datetime.fromisoformat(seen)), date.fromisoformat(day)))
        return out

    def fares_seen_on(self, origin: str, day: date, cabin: str = "economy") -> list[Fare]:
        rows = self.db.execute(
            """SELECT origin, destination, airline, depart, ret, cabin, price, currency, link, seen_at
               FROM observations WHERE origin=? AND cabin=? AND madrid_day=?""",
            (origin, cabin, day.isoformat())).fetchall()
        return [Fare(o, d, al, date.fromisoformat(dep), date.fromisoformat(ret) if ret else None,
                     cab, price, cur, link, datetime.fromisoformat(seen))
                for o, d, al, dep, ret, cab, price, cur, link, seen in rows]

    def prune(self, before: datetime) -> int:
        with self.db:
            return self.db.execute("DELETE FROM observations WHERE seen_at < ?",
                                   (before.isoformat(),)).rowcount

    def last_alert(self, key: str) -> tuple[datetime, float] | None:
        row = self.db.execute("SELECT at, price FROM alerts WHERE key=?", (key,)).fetchone()
        return (datetime.fromisoformat(row[0]), row[1]) if row else None

    def record_alert(self, key: str, price: float, at: datetime, message_id: int) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO alerts VALUES (?,?,?,?)",
                            (key, price, at.isoformat(), message_id))

    def serp_used(self, day: date) -> int:
        row = self.db.execute("SELECT used FROM serp_daily WHERE day=?", (day.isoformat(),)).fetchone()
        return row[0] if row else 0

    def serp_add(self, day: date, n: int = 1) -> None:
        with self.db:
            self.db.execute("""INSERT INTO serp_daily VALUES (?, ?)
                               ON CONFLICT(day) DO UPDATE SET used = used + excluded.used""",
                            (day.isoformat(), n))

    def serp_used_week(self, iso_week: str, kind: str) -> int:
        row = self.db.execute("SELECT used FROM serp_weekly WHERE week=? AND kind=?",
                              (iso_week, kind)).fetchone()
        return row[0] if row else 0

    def serp_add_week(self, iso_week: str, kind: str, n: int = 1) -> None:
        with self.db:
            self.db.execute("""INSERT INTO serp_weekly VALUES (?, ?, ?)
                               ON CONFLICT(week, kind) DO UPDATE SET used = used + excluded.used""",
                            (iso_week, kind, n))

    def get_meta(self, k: str) -> str | None:
        row = self.db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return row[0] if row else None

    def set_meta(self, k: str, v: str | None) -> None:
        with self.db:
            if v is None:
                self.db.execute("DELETE FROM meta WHERE k=?", (k,))
            else:
                self.db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
