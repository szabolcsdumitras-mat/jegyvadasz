"""SerpApi search budget. The daily cap covers verification AND premium sampling, so the
monthly total stays under the free plan's 250 searches (8/day x 31 = 248)."""
from __future__ import annotations

from datetime import datetime

from efw.config import Config
from efw.store import madrid_day


class Budget:
    def __init__(self, store, cfg: Config, now: datetime):
        self.store, self.cfg = store, cfg
        self.day = madrid_day(now)
        y, w, _ = self.day.isocalendar()
        self.week = f"{y}-W{w:02d}"

    def can_verify(self) -> bool:
        return self.store.serp_used(self.day) < self.cfg.serp_daily

    def spend(self) -> None:
        self.store.serp_add(self.day)

    def can_sample_premium(self) -> bool:
        return (self.can_verify()
                and self.store.serp_used_week(self.week, "premium") < self.cfg.serp_premium_weekly)

    def spend_premium(self) -> None:
        self.store.serp_add_week(self.week, "premium")
        self.spend()
