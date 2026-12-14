"""Polling loop: fetch -> match -> price -> score -> alert."""
from __future__ import annotations

import logging
import os
import random
import time
from datetime import datetime, timedelta, timezone

from spike.alerts.format import format_alert
from spike.alerts.send import send_alert
from spike.config import Config
from spike.db import DB
from spike.deals import Deal, evaluate
from spike.matching.normalise import match_title
from spike.models import Listing
from spike.pricing.stats import fair_value
from spike.sources.ebay import EbayClient, EbayError

log = logging.getLogger("spike")


class Worker:
    def __init__(self, cfg: Config, db: DB, client: EbayClient | None, dry_run: bool = False):
        self.cfg, self.db, self.client, self.dry_run = cfg, db, client, dry_run
        self.poll_no = 0

    # ---------- core logic (no network; unit-testable) ----------
    def process(self, listings: list[Listing], now: datetime | None = None) -> list[Deal]:
        now = now or datetime.now(timezone.utc)
        poll = self.cfg.section("polling")
        max_age = timedelta(minutes=poll.get("max_listing_age_minutes", 60))
        auction_window = timedelta(minutes=self.cfg.section("deals").get("auction_ending_within_minutes", 30))
        fv_cfg = self.cfg.section("fair_value")
        deals: list[Deal] = []

        for l in listings:
            if l.is_auction:
                if not l.ends_at or not (now <= l.ends_at <= now + auction_window):
                    continue
            else:
                if self.db.is_seen(l.source, l.item_id):
                    continue

            m = match_title(l.title, self.cfg.enabled_models, self.cfg.exclude_phrases, l.condition_id)
            if not l.is_auction:
                self.db.mark_seen(l, m.model.key if m.ok else None, m.condition)
            if not m.ok:
                log.debug("skip %s: %s | %s", l.item_id, m.rejected, l.title)
                continue

            if not l.is_auction:
                # asking prices feed the rolling median (auction bids would drag it down)
                self.db.add_price(l.source, l.item_id, m.model.key, m.condition, l.total_cost)
                if l.created_at and now - l.created_at > max_age:
                    continue

            observed = self.db.recent_prices(m.model.key, m.condition, fv_cfg.get("window_days", 14))
            fair = fair_value(
                m.model.seed_median.get(m.condition),
                observed,
                fv_cfg.get("min_samples", 8),
                fv_cfg.get("seed_weight", 0.5),
            )
            if fair is None:
                continue
            deal = evaluate(l, m.model.label, m.condition, fair, self.cfg.raw)
            if deal:
                deals.append(deal)
        return deals

    def alert(self, deal: Deal) -> None:
        l = deal.listing
        msg = format_alert(deal)
        created = self.db.create_alert(
            l.source, l.item_id, deal.model_label, deal.condition, l.total_cost,
            deal.fair.median, deal.discount_pct, deal.scam.level, msg,
        )
        if not created:
            return  # already alerted for this listing
        log.info("DEAL %s", msg.replace("\n", " | "))
        if self.dry_run:
            self.db.mark_sent(l.source, l.item_id, "dry-run")
            return
        channel = send_alert(msg)
        if channel:
            self.db.mark_sent(l.source, l.item_id, channel)
        else:
            log.error("alert not delivered; will retry next poll")

    def retry_unsent(self) -> None:
        if self.dry_run:
            return
        for source, item_id, msg in self.db.unsent_alerts():
            channel = send_alert(msg)
            if channel:
                self.db.mark_sent(source, item_id, channel)

    # ---------- polling ----------
    def budget_ok(self) -> bool:
        poll = self.cfg.section("polling")
        cap = poll.get("daily_call_limit", 5000) * poll.get("daily_call_safety", 0.9)
        return self.db.calls_today() < cap

    def poll_once(self) -> None:
        self.poll_no += 1
        ebay = self.cfg.section("ebay")
        every = self.cfg.section("polling").get("auction_every_n_polls", 2)
        runs = [False] + ([True] if self.poll_no % every == 0 else [])
        for group in self.cfg.active_groups():
            for auctions in runs:
                if not self.budget_ok():
                    log.warning("daily eBay call budget reached (%d); skipping", self.db.calls_today())
                    return
                try:
                    listings = self.client.search(
                        group.category_ids,
                        auctions=auctions,
                        location_country=ebay.get("location_country", "GB"),
                        limit=ebay.get("page_size", 200),
                    )
                except EbayError as e:
                    log.warning("eBay: %s", e)
                    continue
                if not listings and not auctions:
                    log.warning("eBay returned 0 listings for %s (categories %s); check category_ids",
                                group.name, group.category_ids)
                for deal in self.process(listings):
                    self.alert(deal)
        self.retry_unsent()
        log.info("poll %d done, eBay calls today: %d", self.poll_no, self.db.calls_today())

    def run_forever(self) -> None:
        poll = self.cfg.section("polling")
        interval, jitter = poll.get("interval_seconds", 75), poll.get("jitter_seconds", 10)
        backoff = 0
        while True:
            start = time.time()
            try:
                self.poll_once()
                backoff = 0
            except Exception:
                log.exception("poll crashed")
                backoff = min(backoff * 2 or 60, 900)
            delay = max(5.0, interval + random.uniform(-jitter, jitter) - (time.time() - start)) + backoff
            time.sleep(delay)


def build_client(db: DB, marketplace: str) -> EbayClient:
    return EbayClient(
        os.getenv("EBAY_CLIENT_ID", ""),
        os.getenv("EBAY_CLIENT_SECRET", ""),
        marketplace=marketplace,
        on_call=db.count_call,
    )
