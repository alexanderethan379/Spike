"""Usage:
    python -m spike                 # run the worker forever
    python -m spike --once          # one poll, then exit
    python -m spike --dry-run       # log deals, don't send alerts
    python -m spike --test-alert    # send a sample alert to check Telegram/Discord
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv

from spike.alerts.format import format_alert
from spike.alerts.send import send_alert
from spike.config import DEFAULT_CONFIG, load_config
from spike.db import DB
from spike.deals import evaluate
from spike.models import Listing
from spike.pricing.stats import FairValue
from spike.sources.ebay import EbayError
from spike.worker import Worker, build_client


def sample_alert_text(cfg) -> str:
    l = Listing("ebay", "TEST", "MSI RTX 5090 Suprim, boxed, barely used", "https://www.ebay.co.uk/",
                1500, 15, "GBP", False, False, 4, 3000, datetime.now(timezone.utc))
    deal = evaluate(l, "RTX 5090", "used", FairValue(1980, 1740, 0, "seed"), cfg.raw)
    return "[TEST] " + format_alert(deal)


def main() -> int:
    ap = argparse.ArgumentParser(prog="spike")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--db", default="spike.db")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--test-alert", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    load_dotenv()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    cfg = load_config(args.config)

    if args.test_alert:
        channel = send_alert(sample_alert_text(cfg))
        print(f"sent via {channel}" if channel else "FAILED: check TELEGRAM_* / DISCORD_WEBHOOK_URL in .env")
        return 0 if channel else 1

    db = DB(args.db)
    try:
        client = build_client(db, cfg.section("ebay").get("marketplace", "EBAY_GB"))
    except EbayError as e:
        print(f"Setup problem: {e}")
        return 1
    worker = Worker(cfg, db, client, dry_run=args.dry_run)
    logging.info("watching: %s", ", ".join(m.label for m in cfg.enabled_models))
    if args.once:
        worker.poll_once()
    else:
        worker.run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
