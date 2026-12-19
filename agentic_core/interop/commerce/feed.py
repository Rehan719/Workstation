"""W3326 (AP-27, P17.26; merged round G35) - THE ENTITY'S PRODUCT FEED.

feed(merchant) lists ONE entity's own listings and nothing of any other entity (marketplace sovereignty): only those
whose vsb_id is the merchant's, active (never a draft, held or sold-out listing), and priced above nothing, each
price read NOW (the marketplace's _shown: W1787's price for an entity's deliverable, read on every read), in minor
units of XWS (never "WST" in a currency field, S-14).

IT REVEALS NO PERSON'S DATA: each product is built from an allow-list of fields (id, title, description, category,
tags, price, availability); the maker's account (creator_id, owner_account_*), its author line, its sales count and its
screen are never copied. The feed is inside this instance only: a WST feed is never offered to an outside agent
(OD-P8), and nothing here publishes it."""
from __future__ import annotations

from typing import Any, Dict, List

from agentic_core.interop.commerce import checkout, modes, types

FIELDS = ("id", "title", "description", "category", "tags", "price", "availability")


def feed(merchant: Any) -> Dict[str, Any]:
    from agentic_core.api import marketplace as M
    why = checkout.merchant_refusal(merchant)
    if why:
        raise checkout.Refused(why, 404)
    items: List[Dict[str, Any]] = []
    for listing in M._all_listings():
        if str(getattr(listing, "vsb_id", "") or "") != merchant or listing.status != "active":
            continue
        shown = M._shown(listing)
        if not shown.get("priced"):
            continue
        try:
            unit = modes.minor_of_ledger(shown.get("price_wst"))
        except modes.Refused:
            continue
        if unit <= 0:
            continue
        items.append({"id": listing.id, "title": str(listing.name)[:200], "description": str(listing.description)[:2000],
                      "category": str(listing.category)[:80], "tags": [str(t)[:40] for t in (listing.tags or [])][:20],
                      "price": {"amount": unit, "currency": modes.CURRENCY[modes.WST]},
                      "availability": "in_stock"})
    return {"merchant": merchant, "mode": modes.WST, "items": items, "compat": types.COMPAT,
            "offered_outside": False, "said": "inside this instance only; a WST feed is never offered to an outside agent"}
