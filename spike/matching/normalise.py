"""Turn a listing title into (model, condition), or a rejection reason."""
from __future__ import annotations

import re
from dataclasses import dataclass

from spike.config import Model

NEW, USED, REFURB = "new", "used", "refurb"

# eBay conditionId -> condition. 7000 = for parts / not working.
EBAY_CONDITIONS = {
    1000: NEW, 1500: NEW, 1750: NEW,
    2000: REFURB, 2010: REFURB, 2020: REFURB, 2030: REFURB, 2500: REFURB,
    2750: USED, 3000: USED, 4000: USED, 5000: USED, 6000: USED,
}
EBAY_FOR_PARTS = 7000

_REFURB = re.compile(r"\b(refurb(?:ished)?|renewed|reconditioned)\b", re.I)
_USED = re.compile(
    r"\b(used|barely used|pre[-\s]?owned|second[-\s]?hand|like new|as new|ex[-\s]?mining|open box)\b", re.I
)
_NEW = re.compile(r"\b(brand new|new|sealed|bnib|unopened)\b", re.I)


@dataclass
class MatchResult:
    model: Model | None = None
    condition: str | None = None
    rejected: str | None = None

    @property
    def ok(self) -> bool:
        return self.model is not None and self.rejected is None


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("_", " ")).strip()


def _phrase_regex(phrase: str) -> re.Pattern:
    words = [re.escape(w) for w in phrase.split()]
    return re.compile(r"\b" + r"[\s\-_/]*".join(words) + r"\b", re.I)


def find_excluded(text: str, phrases: list[str]) -> str | None:
    for p in phrases:
        if _phrase_regex(p).search(text):
            return p
    return None


def detect_condition(title: str, ebay_condition_id: int | None = None) -> str:
    """Title wording wins (sellers often pick the wrong eBay condition); eBay's field is the fallback."""
    if _REFURB.search(title):
        return REFURB
    if _USED.search(title):
        return USED
    if _NEW.search(title):
        return NEW
    if ebay_condition_id in EBAY_CONDITIONS:
        return EBAY_CONDITIONS[ebay_condition_id]
    return USED


def match_title(
    title: str,
    models: list[Model],
    exclude_phrases: list[str],
    ebay_condition_id: int | None = None,
) -> MatchResult:
    text = _clean(title)

    if ebay_condition_id == EBAY_FOR_PARTS:
        return MatchResult(rejected="ebay condition: for parts")

    bad = find_excluded(text, exclude_phrases)
    if bad:
        return MatchResult(rejected=f"excluded phrase: {bad}")

    hits = [m for m in models if any(p.search(text) for p in m.patterns)]
    if not hits:
        return MatchResult(rejected="no model")
    if len(hits) > 1:
        # e.g. "RTX 4090 / 5090" - too ambiguous to price safely
        return MatchResult(rejected="ambiguous: " + ", ".join(m.label for m in hits))

    model = hits[0]
    for rp in model.reject_patterns:
        if rp.search(text):
            return MatchResult(model=model, rejected=f"model reject: {rp.pattern}")

    return MatchResult(model=model, condition=detect_condition(text, ebay_condition_id))
