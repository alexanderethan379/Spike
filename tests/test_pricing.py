import pytest

from spike.deals import discount_pct, resale_margin
from spike.pricing.stats import fair_value, median, percentile


def test_median_and_p25():
    vals = [1800, 1900, 2000, 2100, 2200]
    assert median(vals) == 2000
    assert percentile(vals, 25) == 1900
    assert median([1, 2, 3, 4]) == 2.5


def test_percentile_empty():
    with pytest.raises(ValueError):
        percentile([], 50)


def test_fair_value_uses_seed_until_enough_samples():
    fv = fair_value(1980, [2000] * 3, min_samples=8, seed_weight=0.5)
    assert fv.source == "seed" and fv.median == 1980


def test_fair_value_blends():
    fv = fair_value(2000, [2200] * 10, min_samples=8, seed_weight=0.5)
    assert fv.source == "blend" and fv.median == 2100


def test_fair_value_none_without_seed_or_data():
    assert fair_value(None, [], 8, 0.5) is None


def test_discount_and_margin():
    assert round(discount_pct(1515, 1980), 1) == 23.5
    fees = {"selling_fee_pct": 12.8, "selling_fee_fixed": 0.30, "resale_postage": 15}
    # 1980 - 1515 - (253.44 + 0.30) - 15
    assert round(resale_margin(1980, 1515, fees), 2) == 196.26
