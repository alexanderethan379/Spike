import pytest

from spike.matching.normalise import detect_condition, match_title


def m(cfg, title, cond_id=None):
    return match_title(title, cfg.enabled_models, cfg.exclude_phrases, cond_id)


# --- Ethan's examples ---
def test_suprim_barely_used_matches_5090_used(cfg):
    r = m(cfg, "MSI RTX 5090 Suprim, boxed, barely used")
    assert r.ok and r.model.key == "rtx5090" and r.condition == "used"


def test_box_only_rejected(cfg):
    r = m(cfg, "RTX 5090 BOX ONLY")
    assert not r.ok and "box only" in r.rejected


@pytest.mark.parametrize("title", [
    "Empty box for RTX 5090 Founders Edition",
    "RTX 5090 FAULTY no display",
    "Nvidia RTX 5090 for parts",
    "Gaming laptop RTX 5090 32GB",
    "WANTED: RTX 5090 cash waiting",
    "Photo of RTX 5090 - read description",
    "RTX 5090 spares or repair",
    "RTX 5090 box-only",
    "rtx 5090 empty_box",
])
def test_exclusions(cfg, title):
    assert not m(cfg, title).ok


@pytest.mark.parametrize("title,cond", [
    ("Gigabyte RTX 5090 Gaming OC brand new sealed", "new"),
    ("ASUS ROG Astral GeForce RTX5090 32GB BNIB", "new"),
    ("NVIDIA GeForce RTX 5090 Founders Edition refurbished", "refurb"),
    ("Zotac 5090 Solid OC - like new", "used"),
    ("Palit GeForce RTX 5090 GameRock pre-owned", "used"),
])
def test_conditions_from_title(cfg, title, cond):
    r = m(cfg, title)
    assert r.ok and r.model.key == "rtx5090" and r.condition == cond


def test_condition_falls_back_to_ebay_field(cfg):
    assert m(cfg, "NVIDIA GeForce RTX 5090 Founders Edition", 1000).condition == "new"
    assert m(cfg, "NVIDIA GeForce RTX 5090 Founders Edition", 3000).condition == "used"
    assert m(cfg, "NVIDIA GeForce RTX 5090 Founders Edition").condition == "used"


def test_ebay_for_parts_condition_rejected(cfg):
    assert not m(cfg, "RTX 5090 Founders Edition", 7000).ok


@pytest.mark.parametrize("title", [
    "RTX 5090D China edition",
    "EK water block for RTX 5090 FE",
    "RTX 4090 Founders Edition",          # 4090 disabled in Phase 1
    "AMD Radeon RX 9070 XT",
    "RTX 50900 typo listing",
])
def test_non_matches(cfg, title):
    assert not m(cfg, title).ok


def test_word_boundaries_with_all_models(all_models_cfg):
    r = m(all_models_cfg, "MSI RTX 5070 Ti Ventus 16GB used")
    assert r.ok and r.model.key == "rtx5070ti"
    assert not m(all_models_cfg, "RTX 5070 12GB").ok  # plain 5070 is not on the list


def test_ambiguous_titles_rejected(all_models_cfg):
    r = m(all_models_cfg, "Upgraded to 5090, selling my RTX 4090")
    assert not r.ok and r.rejected.startswith("ambiguous")


def test_detect_condition_like_new_is_used():
    assert detect_condition("like new") == "used"
