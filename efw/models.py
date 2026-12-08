from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum

CABINS = ("economy", "premium_economy", "business", "first")


@dataclass(frozen=True)
class Fare:
    origin: str
    destination: str
    airline: str
    depart: date
    ret: date | None
    cabin: str
    price: float
    currency: str
    link: str
    seen_at: datetime
    duration_min: int | None = None  # outbound flight time in minutes, if known

    @property
    def trip_type(self) -> str:
        return "oneway" if self.ret is None else "return"

    @property
    def nights(self) -> int | None:
        return None if self.ret is None else (self.ret - self.depart).days


class VerifyStatus(Enum):
    CONFIRMED = "confirmed"
    EXPIRED = "expired"
    NO_RESULT = "no_result"
    ERROR = "error"
    SKIPPED_BUDGET = "skipped_budget"


@dataclass(frozen=True)
class VerifyResult:
    status: VerifyStatus
    google_price: float | None = None
    typical_low: float | None = None
    typical_high: float | None = None
