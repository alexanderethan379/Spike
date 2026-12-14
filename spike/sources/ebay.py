"""eBay Browse API client (official API, application token only, no user login)."""
from __future__ import annotations

import base64
import logging
import time
from datetime import datetime, timezone
from typing import Callable

import requests

from spike.models import Listing

log = logging.getLogger(__name__)

TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
SCOPE = "https://api.ebay.com/oauth/api_scope"


class EbayError(RuntimeError):
    pass


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _money(obj: dict | None) -> float | None:
    if not obj or obj.get("value") is None:
        return None
    return float(obj["value"])


def parse_item(item: dict) -> Listing:
    buying = item.get("buyingOptions") or []
    is_auction = "AUCTION" in buying and "FIXED_PRICE" not in buying
    price = _money(item.get("currentBidPrice")) if is_auction else None
    if price is None:
        price = _money(item.get("price")) or 0.0

    ship_opts = item.get("shippingOptions") or []
    postage = None
    fixed_costs = [
        _money(o.get("shippingCost"))
        for o in ship_opts
        if o.get("shippingCostType", "FIXED") == "FIXED" and o.get("shippingCost")
    ]
    fixed_costs = [c for c in fixed_costs if c is not None]
    if fixed_costs:
        postage = min(fixed_costs)

    seller = item.get("seller") or {}
    fb = seller.get("feedbackScore")
    cond = item.get("conditionId")
    return Listing(
        source="ebay",
        item_id=str(item.get("legacyItemId") or item["itemId"]),
        title=item.get("title", ""),
        url=item.get("itemWebUrl", ""),
        price=price,
        postage=postage,
        currency=(item.get("price") or {}).get("currency", "GBP"),
        is_auction=is_auction,
        collection_only=not ship_opts,
        feedback_score=int(fb) if fb is not None else None,
        condition_id=int(cond) if cond and str(cond).isdigit() else None,
        created_at=_parse_dt(item.get("itemCreationDate")),
        ends_at=_parse_dt(item.get("itemEndDate")),
        description=item.get("shortDescription", "") or "",
    )


class EbayClient:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        marketplace: str = "EBAY_GB",
        on_call: Callable[[], None] | None = None,
        session: requests.Session | None = None,
    ):
        if not client_id or not client_secret:
            raise EbayError("EBAY_CLIENT_ID / EBAY_CLIENT_SECRET missing from .env")
        self.client_id, self.client_secret = client_id, client_secret
        self.marketplace = marketplace
        self.on_call = on_call or (lambda: None)
        self.http = session or requests.Session()
        self._token: str | None = None
        self._token_expiry = 0.0

    def _get_token(self) -> str:
        if self._token and time.time() < self._token_expiry - 120:
            return self._token
        basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        r = self.http.post(
            TOKEN_URL,
            headers={"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
            data={"grant_type": "client_credentials", "scope": SCOPE},
            timeout=20,
        )
        if r.status_code != 200:
            raise EbayError(f"token request failed: {r.status_code} {r.text[:300]}")
        body = r.json()
        self._token = body["access_token"]
        self._token_expiry = time.time() + int(body.get("expires_in", 7200))
        return self._token

    def search(
        self,
        category_ids: list[str],
        *,
        auctions: bool,
        location_country: str = "GB",
        limit: int = 200,
        query: str | None = None,
    ) -> list[Listing]:
        filters = [f"itemLocationCountry:{location_country}", "priceCurrency:GBP"]
        if auctions:
            filters.append("buyingOptions:{AUCTION}")
            sort = "endingSoonest"
        else:
            filters.append("buyingOptions:{FIXED_PRICE|BEST_OFFER}")
            sort = "newlyListed"
        params = {
            "category_ids": ",".join(category_ids),
            "filter": ",".join(filters),
            "sort": sort,
            "limit": str(limit),
        }
        if query:
            params["q"] = query
        headers = {
            "Authorization": f"Bearer {self._get_token()}",
            "X-EBAY-C-MARKETPLACE-ID": self.marketplace,
            "X-EBAY-C-ENDUSERCTX": f"contextualLocation=country={location_country}",
        }
        self.on_call()
        r = self.http.get(SEARCH_URL, params=params, headers=headers, timeout=30)
        if r.status_code == 401:
            self._token = None
            raise EbayError("401 from eBay (token expired/invalid); will retry next poll")
        if r.status_code == 429:
            raise EbayError("429 rate limited by eBay")
        if r.status_code != 200:
            raise EbayError(f"search failed: {r.status_code} {r.text[:300]}")
        items = r.json().get("itemSummaries") or []
        out = []
        for it in items:
            try:
                out.append(parse_item(it))
            except Exception as e:  # one malformed item must not kill the poll
                log.warning("skipping unparsable item %s: %s", it.get("itemId"), e)
        return out
