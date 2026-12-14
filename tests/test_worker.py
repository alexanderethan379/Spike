from datetime import datetime, timedelta, timezone

from spike.alerts.format import format_alert
from spike.db import DB
from spike.models import Listing
from spike.sources.ebay import parse_item
from spike.worker import Worker

NOW = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)


def listing(item_id="1", title="MSI RTX 5090 Suprim, boxed, barely used", price=1500, postage=15,
            fb=4, auction=False, ends=None, created=NOW):
    return Listing("ebay", item_id, title, f"https://www.ebay.co.uk/itm/{item_id}", price, postage, "GBP",
                   auction, False, fb, 3000, created, ends)


def make(cfg):
    return Worker(cfg, DB(":memory:"), client=None, dry_run=True)


def test_end_to_end_deal_and_alert_text(cfg):
    w = make(cfg)
    deals = w.process([listing()], now=NOW)
    assert len(deals) == 1
    text = format_alert(deals[0], now=NOW)
    assert text.startswith("🔥 RTX 5090 (used) — £1,500 + £15 postage")
    assert "Median £1,980 (seed) | 23% below" in text
    assert "Scam risk: MEDIUM (seller has 4 feedback)" in text
    assert text.endswith("https://www.ebay.co.uk/itm/1")


def test_not_a_deal_at_fair_price(cfg):
    assert make(cfg).process([listing(price=1900)], now=NOW) == []


def test_never_alerts_twice(cfg):
    w = make(cfg)
    for d in w.process([listing()], now=NOW):
        w.alert(d)
    assert w.process([listing()], now=NOW) == []  # seen
    # even if processed again, the alerts table refuses a second row
    assert w.db.create_alert("ebay", "1", "x", "used", 1, 1, 1, "LOW", "m") is False


def test_old_listing_ignored(cfg):
    assert make(cfg).process([listing(created=NOW - timedelta(hours=3))], now=NOW) == []


def test_auction_only_inside_ending_window(cfg):
    w = make(cfg)
    far = listing("a1", price=900, auction=True, ends=NOW + timedelta(hours=5))
    soon = listing("a2", price=900, auction=True, ends=NOW + timedelta(minutes=10))
    deals = w.process([far, soon], now=NOW)
    assert [d.listing.item_id for d in deals] == ["a2"]
    assert "[AUCTION, current bid, ends in 10m]" in format_alert(deals[0], now=NOW)
    assert w.db.recent_prices("rtx5090", "used", 14) == []  # bids don't feed the median


def test_parse_ebay_item():
    item = {
        "itemId": "v1|123|0", "legacyItemId": "123", "title": "RTX 5090",
        "price": {"value": "1500.00", "currency": "GBP"},
        "buyingOptions": ["FIXED_PRICE", "BEST_OFFER"],
        "shippingOptions": [{"shippingCostType": "FIXED", "shippingCost": {"value": "15.00", "currency": "GBP"}}],
        "seller": {"username": "x", "feedbackScore": 4},
        "conditionId": "3000", "itemWebUrl": "https://www.ebay.co.uk/itm/123",
        "itemCreationDate": "2026-12-14T14:59:00.000Z",
    }
    l = parse_item(item)
    assert (l.item_id, l.price, l.postage, l.feedback_score, l.is_auction, l.collection_only) == \
        ("123", 1500.0, 15.0, 4, False, False)


def test_parse_collection_only_auction():
    item = {"itemId": "v1|9|0", "title": "RTX 5090", "buyingOptions": ["AUCTION"],
            "price": {"value": "100", "currency": "GBP"}, "currentBidPrice": {"value": "820", "currency": "GBP"},
            "itemEndDate": "2026-12-14T15:10:00.000Z"}
    l = parse_item(item)
    assert l.is_auction and l.price == 820 and l.collection_only and l.postage is None
