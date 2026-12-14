"""Alert text, e.g.

🔥 RTX 5090 (used) — £1,500 + £15 postage
Median £1,980 | 23% below | Est. resale margin £340
Scam risk: MEDIUM (seller has 4 feedback)
https://www.ebay.co.uk/itm/...
"""
from __future__ import annotations

from datetime import datetime, timezone

from spike.deals import Deal


def gbp(v: float) -> str:
    sign = "-" if v < 0 else ""
    return f"{sign}£{abs(v):,.0f}"


def format_alert(deal: Deal, now: datetime | None = None) -> str:
    l = deal.listing
    if l.postage is None:
        postage = "postage unknown" if not l.collection_only else "collection only"
    elif l.postage == 0:
        postage = "free postage"
    else:
        postage = f"{gbp(l.postage)} postage"

    kind = ""
    if l.is_auction:
        kind = " [AUCTION, current bid"
        if l.ends_at:
            now = now or datetime.now(timezone.utc)
            mins = max(0, int((l.ends_at - now).total_seconds() // 60))
            kind += f", ends in {mins}m"
        kind += "]"

    risk = deal.scam.level
    if deal.scam.reasons:
        risk += " (" + "; ".join(deal.scam.reasons) + ")"

    basis = "" if deal.fair.source != "seed" else " (seed)"
    return (
        f"🔥 {deal.model_label} ({deal.condition}) — {gbp(l.price)} + {postage}{kind}\n"
        f"Median {gbp(deal.fair.median)}{basis} | {int(deal.discount_pct)}% below | "
        f"Est. resale margin {gbp(deal.margin)}\n"
        f"Scam risk: {risk}\n"
        f"{l.url}"
    )
