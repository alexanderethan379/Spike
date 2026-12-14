"""Median / percentile engine and fair-value blending."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence


def percentile(values: Sequence[float], pct: float) -> float:
    """Linear-interpolation percentile (same as numpy's default). pct in 0..100."""
    if not values:
        raise ValueError("percentile of empty sequence")
    data = sorted(values)
    if len(data) == 1:
        return float(data[0])
    k = (len(data) - 1) * pct / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi:
        return float(data[int(k)])
    return data[lo] + (data[hi] - data[lo]) * (k - lo)


def median(values: Sequence[float]) -> float:
    return percentile(values, 50)


@dataclass
class FairValue:
    median: float
    p25: float
    samples: int
    source: str  # "seed", "blend"


def fair_value(
    seed_median: float | None,
    observed: Sequence[float],
    min_samples: int,
    seed_weight: float,
) -> FairValue | None:
    """Seeded reference price, blended with observed UK asking prices once there are enough."""
    if len(observed) >= min_samples:
        obs_med, obs_p25 = median(observed), percentile(observed, 25)
        if seed_median is None:
            return FairValue(obs_med, obs_p25, len(observed), "observed")
        w = seed_weight
        med = seed_median * w + obs_med * (1 - w)
        p25 = (seed_median * 0.88) * w + obs_p25 * (1 - w)
        return FairValue(med, p25, len(observed), "blend")
    if seed_median is None:
        return None
    return FairValue(seed_median, seed_median * 0.88, len(observed), "seed")
