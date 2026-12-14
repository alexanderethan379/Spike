"""Scam-risk score. Flags listings; never hides them."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LOW, MEDIUM, HIGH = "LOW", "MEDIUM", "HIGH"


@dataclass
class ScamInput:
    discount_pct: float               # how far total cost is below median, e.g. 23.5
    feedback_score: int | None
    collection_only: bool
    text: str                         # title + any description text we have


@dataclass
class ScamResult:
    score: int
    level: str
    reasons: list[str] = field(default_factory=list)


def score_scam(inp: ScamInput, cfg: dict) -> ScamResult:
    pts = cfg.get("points", {})
    levels = cfg.get("levels", {"medium": 2, "high": 4})
    score, reasons = 0, []

    big = cfg.get("big_discount_pct", 35)
    if inp.discount_pct > big:
        score += pts.get("big_discount", 2)
        reasons.append(f"{inp.discount_pct:.0f}% below median")

    fb = inp.feedback_score
    low_fb = cfg.get("low_feedback_below", 10)
    if fb is not None and fb < low_fb:
        score += pts.get("low_feedback", 2)
        reasons.append(f"seller has {fb} feedback")
        if fb == 0:
            score += pts.get("new_account", 1)
            reasons.append("looks like a new account")

    if inp.collection_only:
        score += pts.get("collection_only", 1)
        reasons.append("collection only")

    text = inp.text.lower()
    for phrase in cfg.get("risky_phrases", []):
        if re.search(r"\b" + re.escape(phrase.lower()) + r"\b", text):
            score += pts.get("risky_text", 2)
            reasons.append(f'mentions "{phrase}"')
            break  # one hit is enough; don't stack on wording

    if score >= levels.get("high", 4):
        level = HIGH
    elif score >= levels.get("medium", 2):
        level = MEDIUM
    else:
        level = LOW
    return ScamResult(score, level, reasons)
