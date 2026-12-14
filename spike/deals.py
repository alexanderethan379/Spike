"""Decide whether a matched listing is a deal and build the alert data."""
from __future__ import annotations

from dataclasses import dataclass

from spike.models import Listing
from spike.pricing.stats import FairValue
from spike.scoring.scam import ScamInput, ScamResult, score_scam


@dataclass
class Deal:
    listing: Listing
    model_label: str
    condition: str
    fair: FairValue
    discount_pct: float
    margin: float
    scam: ScamResult


def discount_pct(total: float, med: float) -> float:
    return (med - total) / med * 100.0


def resale_margin(med: float, total: float, fees_cfg: dict) -> float:
    """median - total cost - selling fees - onward postage."""
    fees = med * fees_cfg.get("selling_fee_pct", 12.8) / 100.0 + fees_cfg.get("selling_fee_fixed", 0.30)
    return med - total - fees - fees_cfg.get("resale_postage", 15.0)


def evaluate(
    listing: Listing,
    model_label: str,
    condition: str,
    fair: FairValue,
    cfg: dict,
) -> Deal | None:
    """Return a Deal if total cost is at least min_discount_pct below the median."""
    total = listing.total_cost
    disc = discount_pct(total, fair.median)
    if disc < cfg["deals"].get("min_discount_pct", 15):
        return None
    scam = score_scam(
        ScamInput(
            discount_pct=disc,
            feedback_score=listing.feedback_score,
            collection_only=listing.collection_only,
            text=f"{listing.title}\n{listing.description}",
        ),
        cfg.get("scam", {}),
    )
    return Deal(listing, model_label, condition, fair, disc, resale_margin(fair.median, total, cfg.get("fees", {})), scam)
