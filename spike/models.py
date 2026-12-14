"""Source-agnostic listing record."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Listing:
    source: str
    item_id: str
    title: str
    url: str
    price: float                     # BIN price, or current bid for auctions
    postage: float | None            # None = unknown / calculated at checkout
    currency: str
    is_auction: bool
    collection_only: bool
    feedback_score: int | None
    condition_id: int | None
    created_at: datetime | None
    ends_at: datetime | None = None
    description: str = ""

    @property
    def total_cost(self) -> float:
        return self.price + (self.postage or 0.0)
