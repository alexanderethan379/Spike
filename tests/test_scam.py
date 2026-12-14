import pytest

from spike.scoring.scam import HIGH, LOW, MEDIUM, ScamInput, score_scam


def s(cfg, disc=20, fb=500, coll=False, text="RTX 5090"):
    return score_scam(ScamInput(disc, fb, coll, text), cfg.section("scam"))


def test_clean_listing_is_low(cfg):
    r = s(cfg)
    assert r.level == LOW and r.score == 0 and r.reasons == []


def test_example_four_feedback_is_medium(cfg):
    r = s(cfg, disc=23, fb=4)
    assert r.level == MEDIUM
    assert "seller has 4 feedback" in r.reasons


def test_big_discount_alone_is_medium(cfg):
    r = s(cfg, disc=40)
    assert r.level == MEDIUM and "40% below median" in r.reasons


def test_exactly_35_pct_not_flagged(cfg):
    assert s(cfg, disc=35).score == 0


def test_feedback_10_not_flagged(cfg):
    assert s(cfg, fb=10).score == 0


def test_zero_feedback_counts_as_new_account(cfg):
    r = s(cfg, fb=0)
    assert r.score == 3 and "looks like a new account" in r.reasons


def test_collection_only_alone_is_low(cfg):
    r = s(cfg, coll=True)
    assert r.level == LOW and r.score == 1


@pytest.mark.parametrize("text", [
    "RTX 5090 message me on WhatsApp",
    "Bank transfer only, RTX 5090",
    "pay via paypal friends and family",
])
def test_risky_text(cfg, text):
    r = s(cfg, text=text)
    assert r.level == MEDIUM


def test_risky_text_does_not_stack(cfg):
    assert s(cfg, text="whatsapp me, bank transfer").score == 2


def test_everything_is_high(cfg):
    r = s(cfg, disc=50, fb=0, coll=True, text="whatsapp me")
    assert r.level == HIGH and len(r.reasons) == 5


def test_unknown_feedback_not_penalised(cfg):
    assert s(cfg, fb=None).score == 0
