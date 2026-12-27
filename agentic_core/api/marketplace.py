"""
Marketplace API — real JSON-persisted product listings + WST purchase.

Routes (all under /api/v1/marketplace):
  GET  /listings            — all listings (platform catalog + user listings)
  POST /listings            — create a new user listing
  GET  /listings/{id}       — single listing
  PATCH /listings/{id}      — update (owner only — no auth in MVP, uses creator_id field)
  DELETE /listings/{id}     — delete listing
  POST /listings/{id}/purchase — deduct WST from token ledger, record sale

Also exposes:
  GET /api/v230/marketplace/products — backward-compat alias for old frontend calls

W1787 (merged round M38, P5.2; OWNER RULING 2026-09-27 and 2026-11-22): a listing made from an entity's deliverable
(/listings/from-entity, keyed by source_deliverable_id) carries no typed price. Every read gives its price from
pricing.price_of on that read (W1123's formula over the deliverable's declared cost, under the entity's terms), with
the basis; with no declared cost it reads "not priced: its cost is not declared" and cannot be bought; a hand price
on it is refused 409 (hand listings keep their behaviour). Its sale, in virtual WST and under the purchase's one
lock, records a revenue event for the seller's entity naming the receipt and, unless the deliverable's cost is
already on the books, the declared cost as a cost event naming the receipt (revenue.record_sale); the next cycle
consumes both. The receipt says virtual WST and names both events. Nothing here charges real money.
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from pathlib import Path
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path
from typing import Optional

# W505 (FU-017) — this module moves virtual WST and had no logger: a refund that fails leaves the buyer out
# of pocket, and that must reach an operator's eyes as well as the chain.
logger = logging.getLogger("api.marketplace")

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, PrivateAttr

from agentic_core.auth.core import get_current_user, request_owner_id, user_can_access
from agentic_core.auth import owner_ids as _oi2707      # W2707 - a listing's maker is its account id

router = APIRouter(tags=["Marketplace"])

_LISTINGS_DIR = Path((os.getenv("LISTINGS_DIR") or str(data_path("marketplace"))))
_LISTINGS_DIR.mkdir(parents=True, exist_ok=True)

# ── Models ────────────────────────────────────────────────────────────────────

class Listing(BaseModel):
    id: str = ""
    name: str
    description: str = ""
    author: str = "Community"
    category: str = "Product"
    price_wst: float = 0.0
    # P3.7 (W586) — WHETHER A PRICE WAS SET, in the record rather than inferred from the number.
    # `price_wst` keeps its meaning exactly: 0 has always meant "nobody priced this" by convention, and
    # the marketplace page already renders that as "unpriced — not for sale". The convention worked but
    # lived only in the reader, so a record could not distinguish an unpriced product from one priced at
    # zero and every future reader had to be told. These two say it. Old documents default to
    # `priced: False`, which is what a 0 already meant, so nothing that was true stops being true.
    priced: bool = False
    price_basis: str = ""
    tier: str = "Standard"
    tags: list[str] = []
    certified: bool = False
    # P3.7 (W586) — the entity DELIVERABLE this listing was made from, when it was made from one. It is
    # the dedupe key for /listings/from-entity: listing the same product twice would double an entity's
    # apparent catalogue without anything being produced.
    source_deliverable_id: str = ""
    status: str = "active"   # active | sold_out | draft | held (W322 — §11 FAIL)
    compliance: dict = {}    # §11 (W322) — the listing's real screen verdict (overall + verdicts)
    sales_count: int = 0
    created_at: float = 0.0
    updated_at: float = 0.0
    creator_id: str = "community"
    #  W2707 - WHOSE IT IS, BY THE ACCOUNT'S ID (auth/owner_ids.py): creator_id stays the maker's name, for display; the
    #  id it is bound to (null: no account's), why and when. Kept on the file, never answered, never patched.
    owner_account_id: Optional[str] = Field(default=None, exclude=True)
    owner_account_basis: Optional[str] = Field(default=None, exclude=True)
    owner_account_bound_at: Optional[str] = Field(default=None, exclude=True)
    _kept: bool = PrivateAttr(default=False)     # FU-9911 - it was read from its file: one erased since is never written back
    # W392 — where this listing came from, so the UI never has to guess:
    #   "catalog" → derived from a REAL registered product; identity is a fact, price is unset.
    #   "user"    → created by someone through POST /listings, with a price they chose.
    origin: str = "user"
    route: str = ""          # the real in-app route for a catalog-derived listing ("" otherwise)
    # W293 — optional VSB attribution: sales of this listing are recognised as that VSB's revenue
    vsb_id: str = ""

class CreateListingRequest(BaseModel):
    name: str
    description: str = ""
    author: str = "Community"
    category: str = "Product"
    price_wst: float = 0.0
    tier: str = "Standard"
    tags: list[str] = []
    creator_id: str = "community"
    vsb_id: str = ""

class PurchaseRequest(BaseModel):
    user_id: str = "demo_user"
    quantity: int = Field(default=1, ge=1, le=1000)   # W444 — 0/negative quantities were accepted


# ── Persistence helpers ───────────────────────────────────────────────────────

def _listing_path(listing_id: str) -> Path:
    return _LISTINGS_DIR / f"{listing_id}.json"


def _read_doc(path: Path) -> dict | None:
    """Read a listing file whatever encoding it was written in.

    W392 — a real listing in the dev store held byte 0x97 (a cp1252 em-dash), and this mattered more
    than it looks. `read_text()` with no encoding uses the PLATFORM default: cp1252 on Windows, where
    it happens to decode, and UTF-8 on Linux, where it raises. `_all_listings` swallowed that with a
    bare `except: pass`, so the same store showed the listing in Windows development and silently
    DROPPED it in Linux CI and production. Decode explicitly, widest-compatible last, and never let a
    legacy encoding make a record disappear.
    """
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return json.loads(path.read_text(encoding=enc))
        except UnicodeDecodeError:
            continue
        except (OSError, ValueError):
            return None
    return None


def _load(listing_id: str) -> Listing:
    p = _listing_path(listing_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found")
    doc = _read_doc(p)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found")
    listing = Listing(**doc)
    listing._kept = True
    return listing

def _save(listing: Listing) -> Listing:
    listing.updated_at = time.time()
    from agentic_core.config import store_lock
    with store_lock(_LISTINGS_DIR):                   # FU-9911 - its owner as it stands now; one erased since stays erased
        try:
            atomic_write_json(_listing_path(listing.id), _oi2707.as_it_stands(_listing_path(listing.id), {
                **listing.model_dump(), **_oi2707.keys_of(listing)}, "creator_id", kept=listing._kept))   # W2707
        except _oi2707.Gone:
            raise HTTPException(status_code=404, detail=f"Listing {listing.id} not found") from None
        listing._kept = True
    return listing

def _all_listings() -> list[Listing]:
    listings = []
    for f in sorted(_LISTINGS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        doc = _read_doc(f)
        if doc is None:
            continue
        try:
            listings.append(Listing(**doc))
        except Exception:
            pass
    return listings

# W392 — the six listings this module used to write at first boot. Every one was invented: a made-up
# product ("Sovereign Synthesis Pack"), a made-up price (5,000 WST), and `certified: True` asserted by
# nobody. They were never shown, because the frontend deliberately refused to display them — but they
# sat in the data store as if real, and any API consumer would have read them as certified products.
# They are retired on boot and replaced by listings derived from the REAL product catalogue.
_INVENTED_SEED_NAMES = {
    "Sovereign Synthesis Pack",
    "Digital Reactor — Religion Domain",
    "Capital Intelligence Module",
    "AI CEO Consultation Bundle",
    "Forge Multi-Step Pipeline Pack",
    "Incubator Evolution Engine Pro",
}


def _retire_invented_seeds() -> list[str]:
    """Remove the fabricated demo listings. Anything with a recorded sale is KEPT and reported —
    a receipt must never point at a listing that vanished, even a fabricated one."""
    removed, kept = [], []
    for path in _LISTINGS_DIR.glob("*.json"):
        doc = _read_doc(path)
        if doc is None:
            continue
        if doc.get("name") in _INVENTED_SEED_NAMES and doc.get("creator_id") in {"platform", "community"}:
            if doc.get("sales_count"):
                # A recorded sale means a receipt points here, so the record must survive. But it
                # must stop ASSERTING things nobody established: the invented certification is
                # dropped and the listing is moved to "draft", which the public list already filters
                # out while GET /listings/{id} still resolves it for the receipt. Retained, not
                # advertised.
                if doc.get("certified") or doc.get("status") != "draft":
                    doc["certified"] = False
                    doc["status"] = "draft"
                    doc["description"] = (
                        (doc.get("description") or "").rstrip()
                        + " [Retired sample listing: retained because it carries a recorded sale. "
                          "Its original 'certified' flag was asserted by no certifying process.]"
                    ).strip()
                    doc["updated_at"] = time.time()
                    atomic_write_json(path, doc)
                kept.append(doc.get("name", "?"))
                continue
            try:
                path.unlink()
                removed.append(doc.get("name", "?"))
            except OSError:
                pass
    if kept:
        import logging
        logging.getLogger(__name__).warning(
            "marketplace: retired-in-place %d fabricated seed listing(s) that carry sales "
            "(certification dropped, withdrawn from the public list, receipts still resolve): %s",
            len(kept), kept)
    return removed


def _retire_unserved_seeds() -> list[str]:
    """W470 — a catalogue-derived listing for a directory the catalogue no longer serves (a legacy
    signature-product archive, a source pointer) is withdrawn: a store seeded before W470 carried the six
    archives as active listings with category 'Domain' and a route to the hub, under a catalogue grid that
    badges the same directory 'legacy archive'. As with the fabricated seeds, one with a recorded sale is kept
    for its receipt, moved to draft and told what it is."""
    try:
        from agentic_core.catalog.api import served_products
        served = {str(p.get("slug", "")).lower() for p in served_products()}
    except Exception:                                        # a catalogue read must never block boot
        return []
    removed, kept = [], []
    for path in _LISTINGS_DIR.glob("*.json"):
        doc = _read_doc(path)
        if doc is None or doc.get("origin") != "catalog":
            continue
        slug = next((t for t in (doc.get("tags") or []) if isinstance(t, str)), "")
        if slug in served:
            continue
        if doc.get("sales_count"):
            if doc.get("status") != "draft" or doc.get("route"):
                doc["status"], doc["route"], doc["certified"] = "draft", "", False
                doc["description"] = ((doc.get("description") or "").rstrip()
                                      + " [Withdrawn: the catalogue no longer serves this directory — it is a legacy "
                                        "archive or a source pointer, not a product. Retained for its recorded sale.]").strip()
                doc["updated_at"] = time.time()
                atomic_write_json(path, doc)
            kept.append(doc.get("name", "?"))
            continue
        try:
            path.unlink()
            removed.append(doc.get("name", "?"))
        except OSError:
            pass
    if removed or kept:
        import logging
        logging.getLogger(__name__).warning("marketplace: withdrew %d catalogue listing(s) for unserved directories "
                                            "(%d kept as draft for their sales): %s", len(removed), len(kept), removed + kept)
    return removed


def _rename_seeds_to_the_catalogue() -> list[str]:
    """W673 - A SEEDED LISTING CARRIES THE CATALOGUE'S CURRENT NAME. Seeding runs once, so a catalogue name
    changed afterwards (the fund, renamed by the Owner's ruling of 2026-10-12) stayed in the store under its
    old name and was shown to a person. Only a catalogue-derived listing is touched, only its name, and the
    name it had is kept on the record. A store that cannot be read is left alone."""
    try:
        from agentic_core.catalog.api import served_products
        names = {str(p.get("slug", "")).lower(): p.get("name") for p in served_products()}
    except Exception:                                        # a catalogue read must never block boot
        return []
    renamed = []
    for path in _LISTINGS_DIR.glob("*.json"):
        doc = _read_doc(path)
        if doc is None or doc.get("origin") != "catalog":
            continue
        slug = next((t for t in (doc.get("tags") or []) if isinstance(t, str)), "")
        now = names.get(slug)
        if not now or doc.get("name") == now:
            continue
        doc["previous_names"] = list(doc.get("previous_names") or []) + [doc.get("name")]
        doc["name"] = now
        doc["updated_at"] = time.time()
        atomic_write_json(path, doc)
        renamed.append(f"{slug}: {doc['previous_names'][-1]} -> {now}")
    return renamed


def _seed_from_catalog() -> int:
    """Seed listings from the REAL registered product catalogue — only the entries a route serves (W470).

    Every field here is a fact about something that exists: name, category and tier come from the
    product the catalogue actually serves, and `route` is the real in-app route. What is NOT known is
    left unset rather than invented — `price_wst` stays 0 (nobody has priced these) and `certified`
    stays False (nothing has certified them). The UI reports both as unset rather than as "free" or
    "certified", so the marketplace can be real without asserting anything nobody established.
    """
    # Seed when there is no catalogue-derived listing yet — NOT merely when the store is empty.
    # "Empty" was wrong: a single retired fabrication kept for its receipt left the store non-empty,
    # so seeding never ran and the marketplace showed nothing but that fabrication.
    for path in _LISTINGS_DIR.glob("*.json"):
        doc = _read_doc(path)
        if doc is not None and doc.get("origin") == "catalog":
            return 0
    try:
        from agentic_core.catalog.api import served_products   # local: avoids an import cycle at boot
        products = served_products()
    except Exception:                                        # a catalogue read must never block boot
        return 0
    n = 0
    for prod in products:                                    # served only: never a legacy archive or a source pointer
        lid = uuid.uuid4().hex[:12]
        listing = Listing(
            id=lid,
            # P3.7 (W586) — the docstring above has always said price is unset for these; now the
            # record says it too rather than leaving a reader to infer it from a 0.
            priced=False,
            price_basis=("NOT PRICED - derived from a product the catalogue serves; its identity is a "
                         "fact and nobody has priced it. This is the absence of a price, not a price "
                         "of zero"),
            name=prod.get("name") or prod.get("slug", "Unnamed"),
            description=", ".join(prod.get("features") or []) or "Registered product in the live catalogue.",
            author="Platform catalogue",
            category=(prod.get("category") or "Product").split(" (")[0].strip(),
            price_wst=0.0,          # unset, not free — nobody has priced this
            tier=prod.get("tier") or "Standard",
            tags=[t for t in [str(prod.get("slug", "")).lower()] if t],
            certified=False,        # nothing has certified this
            status="active",
            creator_id="platform",
            origin="catalog",
            route=prod.get("route") or "",
            created_at=time.time(),
            updated_at=time.time(),
        )
        atomic_write_json(_listing_path(lid), listing.model_dump())
        n += 1
    return n


_retire_invented_seeds()
_retire_unserved_seeds()
_rename_seeds_to_the_catalogue()
_seed_from_catalog()


# ── W1787: the price of a listing made from an entity's deliverable, read on every read ──────────────────────
NOT_PRICED_NO_COST = "not priced: its cost is not declared"
PRICE_RULE_1787 = ("a listing made from an entity's deliverable takes its price from the deliverable's declared cost by "
                   "the ruled formula (OWNER RULING 2026-11-19, FU-1185), read on every read; it is never typed (P5.2)")


#  the holds register's row for the sale (docs/HOLDS_REGISTER.json), found there by HOLD_WHAT_1787: with sign-in on,
#  buying a listing made from an entity's deliverable is answered for the Owner's review accounts only, every other
#  account 423 before anything is debited; with sign-in off (the Owner's own install) it is answered
HOLD_ID_1787 = "H38"
HOLD_WHAT_1787 = ("a sale of a listing made from an entity's deliverable, at the price read from its declared cost, in "
                  "virtual WST: the seller's revenue event and the cost posted once (P5.2's sale piece)")
#  review 2 of M38: a sale is between two parties; the entity's own owner (or the listing's maker) buying it would book
#  as the entity's revenue what its owner paid itself, and spend the deliverable's one cost posting on no sale
SELF_SALE_1787 = ("Not bought: this listing was made from an entity's deliverable, and the account buying it owns the "
                  "entity or made the listing. A sale is recorded as the entity's revenue from a buyer, so its own "
                  "owner buying it is refused. Nothing was charged.")
HELD_1787 = ("Held from the public: buying a listing made from an entity's deliverable is built and ON for the Owner's "
             "review accounts only (its row of the holds register); this account is not one of those. Nothing was "
             "charged.")


def _held_1787(user) -> None:
    from agentic_core import holds
    from agentic_core.auth.core import auth_enabled
    if auth_enabled() and not holds.is_open("H38", user if isinstance(user, dict) else None):
        raise HTTPException(status_code=423, detail=HELD_1787)


def _own_sale_1787(listing: "Listing", buyer_id: str) -> bool:
    """Review 2 of M38: whether the buyer (the id the purchase is bound to) made the listing or owns its entity. An
    entity whose record cannot be read is judged by the listing's maker alone (its owner made it, at from-entity)."""
    if str(buyer_id or "") == str(listing.creator_id or ""):
        return True
    try:
        from agentic_core.api.vsb import _load_vsb
        vsb = _load_vsb(str(listing.vsb_id)) or {}
    except Exception:                            # noqa: BLE001 - the maker's id above still decides
        return False
    #  W2703 - the entity's owner is its account id: the buyer's name is read as the account holding it now
    from agentic_core.auth import owner_ids as _oi2703
    return _oi2703.name_is_owner(str(buyer_id or ""), vsb)


def _from_entity(listing: "Listing") -> bool:
    return bool(listing.source_deliverable_id) and bool(listing.vsb_id) and listing.origin == "vsb"


def _entity_price(listing: "Listing") -> dict:
    """The price of an entity's listing now: {priced, price_wst, price_basis, price_read}. Never typed and never a
    default: an absent cost, a deliverable that is gone or not for sale (P5.5), or inputs that cannot be read leave it
    not priced, with the reason."""
    from fastapi import HTTPException as _HE
    from agentic_core.api import pricing as _pr
    vid, did = str(listing.vsb_id), str(listing.source_deliverable_id)
    read = {"from": "pricing.price_of", "vsb_id": vid, "deliverable_id": did, "rule": PRICE_RULE_1787}

    def unpriced(why: str, **more) -> dict:
        #  the record says NOT PRICED, and that this is the absence of a price, not a price of zero (P3.7, W586)
        return {"priced": False, "price_wst": 0.0, "price_says": why,
                "price_basis": (f"NOT PRICED - {why[len('not priced: '):] if why.startswith('not priced: ') else why}. "
                                "This is the absence of a price, not a price of zero"),
                "price_read": {**read, **more, "price_wst": None}}
    try:
        from agentic_core.api import deliverables as _dl
        d = next((x for x in _dl._load() if isinstance(x, dict) and str(x.get("id") or "") == did
                  and str(x.get("vsb_id") or "") == vid), None)
    except Exception as exc:                     # noqa: BLE001 - said, never priced on a guess
        return unpriced(f"not priced: the entity's deliverables could not be read ({type(exc).__name__})")
    if d is None:
        return unpriced("not priced: the deliverable this listing was made from is not on the entity's record")
    from agentic_core.economy.not_for_sale import named_exclusion
    ex = named_exclusion(d)
    if ex:
        return unpriced(f"not priced: this deliverable names {ex['what']}, which is not for sale (P5.5)")
    try:
        p = _pr.price_of(vid, did)
    except _HE as exc:
        return unpriced(f"not priced: its price could not be read ({str(exc.detail)[:200]})")
    if p.get("price_wst") is None:
        return unpriced(NOT_PRICED_NO_COST + " (a deliverable whose cost is missing has no price; its owner declares it "
                        "at POST /api/v1/economy/deliverable-cost)", missing=p.get("missing"), terms=p.get("terms"))
    if not (isinstance(p["price_wst"], (int, float)) and p["price_wst"] > 0):
        #  review 2 of M38: a declared cost that rounds to nothing gives a price of nothing, which is not a price (P3.7)
        return unpriced("not priced: its declared cost rounds to nothing, so the formula gives no price above zero",
                        terms=p.get("terms"))
    #  review 2 of M38: every reader of the marketplace sees this, so the declaration's author (an account name) is left
    #  out; the cost, what it is made of and when it was declared are the price's inputs (its basis)
    cost = {k: v for k, v in ((p.get("inputs") or {}).get("cost") or {}).items() if k != "declared_by"}
    return {"priced": True, "price_wst": p["price_wst"], "price_says": f"{p['price_wst']} WST (virtual), read now",
            "price_basis": (f"{p['price_wst']} WST (virtual), read now from the declared cost of {cost.get('cost_wst')} "
                            f"WST by the ruled formula: " + str(p["arithmetic"].get("basis") or "")),
            "price_read": {**read, "price_wst": p["price_wst"], "arithmetic": p["arithmetic"], "terms": p.get("terms"),
                           "declared_cost": cost, "computed_at": p.get("computed_at")}}


def _other_texts(x) -> list:
    """Review 1 of G152 - a listing's other words a page shows: read for the sourced text too, so it is not sold as an
    author, a category, a tier or a price's basis."""
    return [str(getattr(x, k, "") or "") for k in ("author", "category", "tier", "price_basis")]


def _refuse_priced_text(price, *texts, other=()) -> None:
    """G152 - a listing with a price that names the faith content (P5.5) or carries the Qur'an's sourced text is refused
    (409): not made, not changed, not bought. An unpriced listing is not touched by this."""
    from agentic_core.economy.not_for_sale import sale_refusal, source_text_refusal
    try:
        priced = float(price or 0) > 0
    except (TypeError, ValueError):
        priced = True
    why = (sale_refusal(*texts) or source_text_refusal(*texts, *other)) if priced else None
    if why:
        raise HTTPException(status_code=409, detail=f"Refused: {why}.")


def _shown(listing: "Listing") -> dict:
    """A listing as every read answers it: an entity's listing with its price read now (W1787); others as stored, but one
    priced before G152 that names the faith content or carries the Qur'an's text, which reads as not priced (so the
    feed and the checkout, which read this, offer none)."""
    out = listing.model_dump()
    if _from_entity(listing):
        out.update(_entity_price(listing))
    elif listing.price_wst and listing.price_wst > 0:
        from agentic_core.economy.not_for_sale import sale_refusal, source_text_refusal
        texts = (listing.name, listing.description, " ".join(listing.tags or []))
        why = sale_refusal(*texts) or source_text_refusal(*texts, *_other_texts(listing))
        if why:
            out.update(priced=False, price_wst=0.0, price_basis=f"NOT PRICED - {why}. This is the absence of a price, "
                                                                "not a price of zero")
    return out


#  FU-2088 (W1796, merged round G14; P5.1 isolation between people): a published listing named its maker's account to
#  every reader - creator_id, and for a listing made from an entity an author set to the entity owner's account name.
#  With sign-in on, a reader who is neither the listing's maker nor an administrator reads it without creator_id, and
#  an author that is an account name is said as the seller's entity's name, or as "the seller". Sign-in off (one
#  person on their own machine) answers every field as before.
SELLER_SAID = "the seller"


def _account_names() -> set | None:
    """The account names, read whole (W1710's strict read); None when the store cannot be read, and then every author
    is said as the seller (fail closed: an unreadable store cannot tell an account name from a pen name)."""
    try:
        from agentic_core.auth.core import _load_users_strict
        return {str(k) for k in (_load_users_strict() or {})}
    except Exception:
        return None


def _for_reader(out: dict, listing: "Listing", user: dict | None, names: set | None = None) -> dict:
    """FU-2088 - a listing as a reader who may not reach its maker reads it: no creator_id, and no account name as
    its author (the seller's entity's name, or 'the seller')."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled() or _oi2707.may_reach(user, listing, "creator_id"):
        return out
    names = _account_names() if names is None else names
    out = {k: v for k, v in out.items() if k != "creator_id"}
    author = str(out.get("author") or "")
    if author and (names is None or author == str(listing.creator_id or "") or author in names or listing.origin == "vsb"):
        said = SELLER_SAID
        if listing.vsb_id:
            try:
                from agentic_core.api.vsb import _load_vsb
                said = str((_load_vsb(listing.vsb_id) or {}).get("name") or "").strip() or SELLER_SAID
            except Exception:
                said = SELLER_SAID
        out["author"] = said if (names is not None and said not in names) else SELLER_SAID
    return out


#  W1796 (G14; P5.14 clause 5): what an edit of a listing may name. A field the listing does not hold, or one an edit
#  never changes (whose it is, what it was made from, its sales, its screen), is refused by name before the listing is
#  read; nothing is dropped. EDIT_ROUTES in api/_strict_models.py is the census that holds this.
_IMMUTABLE_BY_EDIT = ("id", "created_at", "updated_at", "certified", "creator_id", "sales_count",
                      "compliance", "status", "origin", "route",
                      #  W1787: what a listing was made from is provenance too: never re-pointed by a patch
                      "source_deliverable_id",
                      #  W2707: whose it is, by the account's id, is never re-pointed by a patch either
                      "owner_account_id", "owner_account_basis", "owner_account_bound_at")


def _edit_fields(patch) -> dict:
    """W1796 - the edit read whole: refused (422) naming each field a listing does not hold or an edit never changes."""
    if not isinstance(patch, dict):
        raise HTTPException(status_code=422, detail="An edit of a listing is an object of the listing's own fields.")
    unknown = sorted(str(k) for k in patch if k not in Listing.model_fields)
    if unknown:
        raise HTTPException(status_code=422, detail=(
            f"Not changed: {', '.join(repr(k[:40]) for k in unknown)} {'is' if len(unknown) == 1 else 'are'} not a "
            f"field of a listing, so nothing was kept."))
    fixed = sorted(str(k) for k in patch if k in _IMMUTABLE_BY_EDIT)
    if fixed:
        raise HTTPException(status_code=422, detail=(
            f"Not changed: {', '.join(repr(k) for k in fixed)} {'is' if len(fixed) == 1 else 'are'} never changed by "
            f"an edit (whose a listing is, what it was made from, its sales and its screen are its record), so nothing "
            f"was kept."))
    return dict(patch)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/api/v1/marketplace/listings")
async def list_marketplace_listings(
    category: Optional[str] = None,
    search: Optional[str] = None,
    certified_only: bool = False,
    user: dict | None = Depends(get_current_user),
) -> list[dict]:
    # §11 (W322) — held listings never surface on the public marketplace
    listings = [l for l in _all_listings() if l.status != "held"]
    if category:
        listings = [l for l in listings if l.category.lower() == category.lower()]
    if certified_only:
        listings = [l for l in listings if l.certified]
    if search:
        q = search.lower()
        listings = [l for l in listings if q in l.name.lower() or q in l.description.lower() or any(q in t for t in l.tags)]
    from agentic_core.auth.core import labelled as _lb1900, tester_labels as _tl1900   # W1900 - a tester's listing said as one
    if user is not None and not isinstance(user, dict):
        user = None
    shown = [l for l in listings if l.status != "draft"]
    from agentic_core.auth.core import auth_enabled as _ae2088
    names = _account_names() if _ae2088() else set()
    return _lb1900([_for_reader(_shown(l), l, user, names) for l in shown], _tl1900(shown))    # FU-2088


def _require_vsb_attribution(vsb_id: str, user: dict | None) -> None:
    """§14×§12 (W311) — a listing may only be revenue-attributed to a VSB the CALLER owns:
    previously any caller could point vsb_id at another tenant's entity and inject spoofed
    marketplace revenue into its economy. 404 (never 403) — the entity is never confirmed.
    Single-user mode (auth off) is unguarded by design: there is no tenant boundary to protect,
    and registered-only entities (no full record) must stay attributable (back-compat)."""
    if not vsb_id:
        return
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return
    from agentic_core.api.vsb import _load_vsb
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
    vsb = _load_vsb(vsb_id)
    if not vsb or not _oi2703.may(user, vsb):
        raise HTTPException(status_code=404, detail=f"VSB {vsb_id} not found.")


def _screen_listing(name: str, description: str, tags: list) -> dict:
    """§11 (W322) — the marketplace is INSIDE the compliance perimeter: every listing's public
    text (name + description + tags) is screened by the real engines. overall='fail' → the
    listing is HELD (never active, never purchasable) until an edit re-screens clean.
    Previously a haram listing went live and was purchasable with zero screening."""
    try:
        from agentic_core.api.compliance import screen_compliance
        s = screen_compliance(f"{name}\n{description}\n{' '.join(tags or [])}")
        # W483 — an ESCALATION (a severe-harm or extractive term the lexicon cannot judge) used to be
        # a FAIL and held the listing. It must still hold it: the marketplace is a public surface, and
        # "hold for a person to read" is the right answer to a term nothing here can interpret.
        _esc = sorted({f"{v['framework']}:{d}" for v in (s.get("verdicts") or [])
                       for d in (v.get("escalate") or [])})
        # W492 (FU-182) — this second writer dropped the screen's own `basis` ("a screen can refuse and
        # can escalate; it cannot clear — only a row with coverage 'engine' may carry a pass"), so the
        # drawer's emerald "pass" pill had nothing qualifying it. Carried through now, with the assessed
        # areas, so no surface can present a keyword screen as a certification.
        return {"overall": s.get("overall"), "compliant": s.get("compliant"),
                "verdicts": s.get("verdicts"),
                "coverage_gaps": s.get("coverage_gaps") or [],
                "assessed_by": s.get("assessed_by") or [],
                "basis": s.get("basis"),
                "escalations": _esc,
                "hold": bool(_esc) or s.get("overall") == "fail"}
    except Exception as exc:   # a screen fault never silently passes NOR blocks — recorded honestly
        # W492 (FU-182) — an error result carried no `hold`, so a listing whose screen RAISED went live
        # and was purchasable with nothing known about it. A screen that could not run is not a pass:
        # the listing is held, exactly as an escalation is held, until a screen actually completes.
        return {"overall": "error", "error": str(exc)[:160], "hold": True,
                "verdicts": [], "coverage_gaps": [], "assessed_by": [],
                "basis": ("the compliance screen could not run for this listing, so nothing about it was "
                          "assessed; it is held until a screen completes")}


@router.post("/api/v1/marketplace/listings")
async def create_listing(req: CreateListingRequest,
                         user: dict | None = Depends(get_current_user)) -> dict:
    if user is not None and not isinstance(user, dict):
        user = None
    _require_vsb_attribution(req.vsb_id, user)
    #  W627 (FU-541) - §17.5's KPI gate applies to EVERY listing an entity releases, not to one route. The
    #  gate sat only on /listings/from-entity, so the same entity refused there listed a priced product
    #  here with no KPI check. A listing with no vsb_id is a person's own and releases no entity's work.
    if req.vsb_id:
        from agentic_core.api.business_plan import kpi_release_gate as _kpi_gate
        _gate = _kpi_gate(req.vsb_id)
        if not _gate["ok"]:
            raise HTTPException(status_code=409, detail={
                "error": "kpi_gate", "reason": _gate["reason"], "detail": _gate["detail"],
                "objectives": _gate["objectives"], "missing_kpi": _gate["missing"],
                "where": f"set a KPI on each objective at /api/v1/business-plan/{req.vsb_id}",
            })
    _refuse_priced_text(req.price_wst, req.name, req.description, " ".join(req.tags or []),       # G152
                        other=_other_texts(req))
    _screen = _screen_listing(req.name, req.description, req.tags)
    lid = uuid.uuid4().hex[:12]
    listing = Listing(
        id=lid,
        name=req.name,
        description=req.description,
        author=req.author,
        category=req.category,
        price_wst=req.price_wst,
        # P3.7 (W586) — said in the record, not left to a reader's reading of the number
        priced=bool(req.price_wst and req.price_wst > 0),
        price_basis=(f"priced by its creator at {req.price_wst} WST"
                     if (req.price_wst and req.price_wst > 0) else
                     "NOT PRICED - whoever created this listing set no price, so it is not for sale. "
                     "This is the absence of a price and not a price of zero"),
        tier=req.tier,
        tags=req.tags,
        # §14 (W311) — attribution is server-stamped under auth; a client cannot claim another creator
        creator_id=request_owner_id(user, req.creator_id),
        vsb_id=req.vsb_id,
        certified=False,
        # W483 — held by the screen's own `hold`: a FAIL, or an escalation a person must read.
        status="held" if _screen.get("hold") else "active",   # §11 (W322/W483)
        compliance=_screen,
        created_at=time.time(),
        updated_at=time.time(),
    )
    _oi2707.bind_model(listing, "creator_id", user)       # W2707 - bound to the maker's account id on save
    _save(listing)
    if listing.status == "held":
        try:
            from agentic_core.gaas.v5 import UEGLogger
            UEGLogger().log({"type": "marketplace.listing_held", "listing_id": lid,
                             "overall": _screen.get("overall"),
                             # W492 (refutation) - a listing held because the screen RAISED did not FAIL
                             # a screen; nothing was assessed. The constitutional record says which.
                             "note": ("§11 screen COULD NOT RUN — nothing was assessed; held off the "
                                      "marketplace until a screen completes"
                                      if _screen.get("overall") == "error" else
                                      "§11 screen FAIL — held off the marketplace until re-screened clean")})
        except Exception:
            pass
    return listing.model_dump()


@router.post("/api/v1/marketplace/listings/from-entity/{vsb_id}")
async def list_entity_products(vsb_id: str,
                               user: dict | None = Depends(get_current_user)) -> dict:
    """§13 × §12 — list an ENTITY's own products on the marketplace, once each, unpriced until priced.

    P3.7 clause (3). An entity's products are its DELIVERABLES: before this, nothing put them on the
    marketplace at all. A listing could carry a `vsb_id` when a person created one by hand, and the
    commercialise stage's label claimed the Commercial CoE "creates marketplace listing" with no
    mechanism behind it.

    EVERY FIELD IS A FACT ABOUT SOMETHING THAT EXISTS, which is the rule `_seed_from_catalog` set: the
    name, type and description come from the deliverable the entity actually produced. NOTHING INVENTS A
    PRICE - each listing is created unpriced with a basis saying so, because what an entity should charge
    is the Owner's to decide and a default would read as a price somebody set. The §11 screen runs exactly
    as it does for a hand-made listing, so a listing that fails it is HELD off the marketplace.

    It is idempotent per deliverable: `source_deliverable_id` is the dedupe key, because listing the same
    product twice would double an entity's apparent catalogue without anything being produced.
    """
    if user is not None and not isinstance(user, dict):
        user = None
    #  ownership first: a caller may only list the products of an entity they own
    _require_vsb_attribution(vsb_id, user)
    from agentic_core.api.vsb import refuse_restricted as _rr3111
    _rr3111(vsb_id, "marketplace listing")    # BM-10 (W3111, G38) - nothing of a restricted business goes before others

    #  R5 (Owner ruling 2026-10-05b) — §17.5's KPI GATE. Nothing gated delivery on KPIs, so an entity
    #  could put products on the marketplace with no measurable objective behind them. Listing is
    #  RELEASE - making something available to others - so the gate sits here, after ownership and before
    #  anything is published. Composing a deliverable is NOT gated: producing is not releasing, and
    #  blocking composition would stop an entity working on anything before it had decided how to
    #  measure it. BINDING CONDITION FROM THE RULING: the refusal names WHICH objectives lack a KPI,
    #  because this gate blocks flows that worked yesterday and a bare refusal would read as a fault.
    from agentic_core.api.business_plan import kpi_release_gate as _kpi_gate
    _gate = _kpi_gate(vsb_id)
    if not _gate["ok"]:
        raise HTTPException(status_code=409, detail={
            "error": "kpi_gate", "reason": _gate["reason"], "detail": _gate["detail"],
            "objectives": _gate["objectives"], "missing_kpi": _gate["missing"],
            "where": f"set a KPI on each objective at /api/v1/business-plan/{vsb_id}",
        })

    #  the deliverables store is read through its OWN module, filtered here: that module's `_load`
    #  returns every row, and marketplace has a `_load` of its own, so it is called on the module rather
    #  than imported by name.
    try:
        from agentic_core.api import deliverables as _dl
        produced = [d for d in _dl._load()
                    if isinstance(d, dict) and str(d.get("vsb_id") or "") == str(vsb_id)]
    except Exception as exc:
        raise HTTPException(status_code=503, detail=(
            f"the entity's deliverables could not be read, so nothing was listed: "
            f"{type(exc).__name__}: {exc}"))

    already = {str(l.source_deliverable_id) for l in _all_listings() if l.source_deliverable_id}
    created, skipped, held = [], [], []
    for d in produced:
        did = str(d.get("id") or "")
        if not did or did in already:
            skipped.append(did or "(a deliverable with no id)")
            continue
        _name = str(d.get("title") or d.get("type") or "Untitled deliverable")[:160]
        _screen = _screen_listing(_name, str(d.get("brief") or ""), [str(d.get("type") or "")])
        lid = uuid.uuid4().hex[:12]
        listing = Listing(
            id=lid,
            name=_name,
            description=str(d.get("brief") or "A product this entity produced.")[:400],
            author=str(d.get("owner_id") or "the entity"),
            category=str(d.get("type") or "Product").title(),
            price_wst=0.0,
            priced=False,
            #  W1787: nothing is typed; every read gives the price from the declared cost by the ruled formula
            price_basis=("its price is read on every read from the deliverable's declared cost by the ruled formula "
                         "(OWNER RULING 2026-11-19); nothing typed here"),
            tier="Standard",
            tags=[t for t in (str(d.get("type") or ""),) if t],
            creator_id=request_owner_id(user, str(d.get("owner_id") or "the entity")),
            vsb_id=vsb_id,
            source_deliverable_id=did,
            origin="vsb",
            certified=False,
            status="held" if _screen.get("hold") else "active",
            compliance=_screen,
            created_at=time.time(),
            updated_at=time.time(),
        )
        _oi2707.bind_model(listing, "creator_id", user)   # W2707 - bound to the maker's account id on save
        _save(listing)
        created.append({"listing_id": lid, "name": _name, "deliverable_id": did,
                        "status": listing.status})
        if listing.status == "held":
            held.append(lid)

    return {
        "vsb_id": vsb_id,
        "deliverables_found": len(produced),
        "listed": created,
        "listed_count": len(created),
        "already_listed": skipped,
        "held_by_the_screen": held,
        "basis": (
            f"{len(created)} of {len(produced)} product(s) this entity produced were listed; "
            f"{len(skipped)} were already on the marketplace. No listing carries a typed price: each "
            f"one's price is read on every read from its deliverable's declared cost by the ruled formula "
            f"(W1787, OWNER RULING 2026-11-19), and one whose cost is not declared reads "
            f"'{NOT_PRICED_NO_COST}' and cannot be bought. "
            + (f"{len(held)} were HELD off the marketplace by the §11 screen." if held else
               "None was held by the §11 screen.")
            if produced else
            "this entity has produced NO deliverables, so it has no products to list - which is different "
            "from having products nobody listed"),
    }


@router.get("/api/v1/marketplace/listings/{listing_id}")
async def get_listing(listing_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """W1751 (FU-1982) - a listing the marketplace does not advertise (a draft, one retired to draft so its receipts
    keep resolving, or one held by the section 11 screen) is its maker's: with sign-in on, anyone else asking for it by
    its id is answered as for an id that names no listing (the one answer of W1075's rule); an administrator reaches
    every one. An advertised listing is read by everyone, as the list gives it."""
    if user is not None and not isinstance(user, dict):
        user = None
    listing = _load(listing_id)
    if listing.status in _NOT_ADVERTISED and not _oi2707.may_reach(user, listing, "creator_id"):   # W2707
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found")
    return _for_reader(_shown(listing), listing, user)                    # FU-2088


#  W1751 - the statuses the public list leaves out (draft, held), so a read by id answers them to their maker only
_NOT_ADVERTISED = ("draft", "held")


@router.patch("/api/v1/marketplace/listings/{listing_id}")
async def update_listing(listing_id: str, patch: dict,
                         user: dict | None = Depends(get_current_user)) -> dict:
    if user is not None and not isinstance(user, dict):
        user = None
    patch = _edit_fields(patch)                     # W1796 (G14): an undeclared or fixed field is refused by name
    listing = _load(listing_id)
    # §14 (W311) — mutations are OWNER-SCOPED (404, never 403); attribution fields are immutable
    # by patch; re-pointing vsb_id requires ownership of the TARGET entity.
    if not _oi2707.may_reach(user, listing, "creator_id"):          # W2707 - by the account id
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found")
    #  W1787 (P5.2): a listing made from an entity's deliverable takes its price from the formula on read; a hand price,
    #  or a move to another entity that would read another's costs, is refused, nothing written
    if _from_entity(listing):
        typed = sorted(k for k in ("price_wst", "priced", "price_basis", "vsb_id") if k in patch)
        if typed:
            raise HTTPException(status_code=409, detail=(
                f"Not changed: {', '.join(typed)} cannot be set on this listing. The rule: {PRICE_RULE_1787}. "
                f"Declare the deliverable's cost instead (POST /api/v1/economy/deliverable-cost)."))
    if "vsb_id" in patch and patch.get("vsb_id") != listing.vsb_id:
        _require_vsb_attribution(str(patch.get("vsb_id") or ""), user)
    # W444 — the raw-dict patch was applied via setattr with NO validation: price_wst "free"
    # (or a negative/NaN price) persisted verbatim, the next Listing(**doc) raised, and
    # _all_listings silently DROPPED the record — an owner could corrupt their listing into
    # invisibility, and a negative price made purchases skip the ledger while sales_count
    # climbed. The merged result must re-validate as a Listing before anything is saved.
    # W444 refuter catch: origin/route are PROVENANCE ('catalog' asserts derivation from a real
    # registered product) — an owner could forge them by patch; immutable now.
    allowed = dict(patch)                           # W1796: _edit_fields refused every other field, by name
    allowed["updated_at"] = time.time()
    if "price_wst" in allowed:
        try:
            _p = float(allowed["price_wst"])
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="price_wst must be a number.")
        import math as _math
        if not _math.isfinite(_p) or _p < 0:
            raise HTTPException(status_code=422, detail="price_wst must be a finite number ≥ 0.")
        allowed["price_wst"] = round(_p, 2)
    try:
        listing = type(listing)(**{**listing.model_dump(), **_oi2707.keys_of(listing), **allowed})   # W2707: kept
        listing._kept = True
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Invalid patch: {str(e)[:300]}")
    if not _from_entity(listing):
        _refuse_priced_text(listing.price_wst, listing.name, listing.description, " ".join(listing.tags or []),   # G152
                            other=_other_texts(listing))
    # §11 (W322) — a public-text edit RE-SCREENS; a clean re-screen is the ONLY way off hold,
    # and a failing edit puts an active listing on hold (status/compliance are never patchable).
    if any(k in patch for k in ("name", "description", "tags")) or listing.status == "held":
        listing.compliance = _screen_listing(listing.name, listing.description, listing.tags)
        listing.status = ("held" if listing.compliance.get("hold")
                          else ("active" if listing.status == "held" else listing.status))
    return _shown(_save(listing))


@router.delete("/api/v1/marketplace/listings/{listing_id}")
async def delete_listing(listing_id: str, user: dict | None = Depends(get_current_user),
                         confirm: Optional[str] = None) -> dict:
    if user is not None and not isinstance(user, dict):
        user = None
    p = _listing_path(listing_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Listing not found")
    listing = _load(listing_id)
    if not _oi2707.may_reach(user, listing, "creator_id"):    # W311 — owner-scoped, 404-never-403; W2707 by id
        raise HTTPException(status_code=404, detail="Listing not found")
    #  W1797 (G14): removing a listing cannot be undone, so it needs its name typed back, asked of its maker only
    from agentic_core.api._irreversible import typed_back as _tb1797
    _tb1797(confirm, listing.name, "the listing's name")
    # W444 — the module's own invariant: "a receipt must never point at a listing that
    # vanished". A SOLD listing is retired to draft (kept, not advertised), never unlinked.
    if getattr(listing, "sales_count", 0) > 0:
        listing.status = "draft"
        _save(listing)
        return {"deleted": None, "retired_to_draft": listing_id,
                "note": (f"listing has {listing.sales_count} recorded sale(s) — retained as a "
                         "draft so its receipts keep resolving; it is no longer advertised")}
    p.unlink()
    from agentic_core.auth import one_delete                       # G193 (FU-3552)
    return {"deleted": listing_id, "retired_to_draft": None, "journal": one_delete.journal("listing", listing_id, user)}


async def _refund_or_record(ledger, user_id: str, amount: float, why: str, closes: str | None = None) -> str:
    """W505 (FU-017) — give back a charge whose sale was never recorded, or record the debt loudly.

    Returns a sentence for the caller. A refund that fails is NOT swallowed: the buyer is out of pocket
    with nothing recording what they bought, and the only honest response is a durable record that can be
    reconciled plus a message saying the charge stands. A silent failure here looks like a clean error
    while money has moved."""
    if not ledger or amount <= 0:
        return ""
    #  G156 (FU-3453): `closes` names the open sale the charge was for, so the refund and the sale's end are one write
    user_id = getattr(ledger, "payer_key", None) or user_id      # review 2 of W2707 - the wallet it was taken from
    try:
        await ledger.credit_tokens(user_id, amount, f"refund: {why}", **({"closes": closes} if closes else {}))
        return (f" Your {amount} WST was refunded because the sale could not be recorded.")
    except Exception as refund_err:
        try:
            from agentic_core.economy.governance import _ueg_log
            _ueg_log({"type": "marketplace.charge_not_refunded", "user_id": user_id,
                      "amount_wst": amount, "because": why[:200],
                      "refund_error": f"{type(refund_err).__name__}: {str(refund_err)[:160]}",
                      "note": ("the buyer was charged, the sale was NOT recorded, and the refund also "
                               "failed - this debt is owed and must be reconciled by hand" if not closes else
                               #  G156: the wallet store still names the sale, so a refund by hand would be a second one
                               "the buyer was charged and neither the sale nor the refund was written - the sale "
                               f"{closes} stays open in the wallet store, and the next start or purchase finishes it "
                               "or gives the charge back, once: not by hand"),
                      "disclaimer": "Virtual/simulated WST — no real funds moved."})
        except Exception:
            pass
        logger.error("marketplace: %s WST charged to %s was NOT refunded after %s (refund failed: %s)",
                     amount, user_id, why[:120], str(refund_err)[:160])
        if closes:
            return (f" Your {amount} WST was charged and could NOT be refunded just now; the sale {closes} is kept open "
                    f"and is finished, or your WST given back, once, at the next start or purchase.")
        return (f" Your {amount} WST was charged and could NOT be refunded automatically; the debt is "
                f"recorded for reconciliation. Quote this listing and your user id.")


@router.post("/api/v1/marketplace/listings/{listing_id}/purchase")
async def purchase_listing(listing_id: str, req: PurchaseRequest,
                           user: dict | None = Depends(get_current_user)) -> dict:
    """
    Deduct WST from the user's token ledger and record the sale.
    Returns purchase receipt.
    §14 (W317): under auth the purchase is CALLER-BOUND — tokens are deducted from the
    authenticated user's own ledger; a caller-supplied user_id can no longer spend another
    tenant's WST. Single-user mode keeps the request value (back-compat).
    W3325 (AP-26, merged round G35): the purchase logic is purchase() below, shared with the Agentic Commerce
    facade's WST mode (agentic_core/interop/commerce/modes.py); this route calls it unchanged, so its behaviour is
    byte-identical.
    """
    return await purchase(listing_id, req, user)


#  W3325 (AP-26, P17.25; merged round G35) - THE PURCHASE LOGIC, extracted from purchase_listing so the route and the
#  commerce facade share one sequence (one lock, one debit, one ledger write: the ledger is never written from the
#  facade). expect_total_wst is the facade's only addition: the amount a person approved, read again INSIDE the lock
#  before anything is debited, so a price that moved since the approval charges nothing (409). The route passes none,
#  and every line it runs is the line it ran before.
EXPECT_DIFFERS = ("Not bought: the price read now ({now} WST) is not the amount the person approved ({approved} WST). "
                  "Nothing was charged.")


#  G44a (P17.35): reference, the facade's too: its checkout session's id, written on the receipt with the sale, so a
#  process killed between the purchase and the order finds its own purchase again. The route passes none, and its
#  receipt is the receipt it was.
async def purchase(listing_id: str, req: PurchaseRequest, user: dict | None, *,
                   expect_total_wst=None, reference: str | None = None) -> dict:
    """The marketplace's purchase (see purchase_listing). Raises HTTPException as the route answers."""
    from agentic_core.auth.core import request_owner_id
    req.user_id = request_owner_id(user if isinstance(user, dict) else None, req.user_id)
    listing = _load(listing_id)
    #  M17 review 1 (W1751, FU-1982) - a draft or held listing is its maker's: anyone else buying it by its id was told
    #  it exists and what it is (409 "Listing is draft" or "held"); now answered as for an id that names no listing
    _buyer1751 = user if isinstance(user, dict) else None
    if listing.status in _NOT_ADVERTISED and not _oi2707.may_reach(_buyer1751, listing, "creator_id"):   # W2707
        raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found")
    if listing.status == "sold_out":
        raise HTTPException(status_code=409, detail="Listing is sold out")
    if listing.status == "held":   # §11 (W322) — a FAIL-screened listing is not purchasable
        raise HTTPException(status_code=409,
                            detail="Listing is held by the §11 compliance screen and cannot be purchased.")
    # W444 refuter catch (reproduced): a DRAFT listing — including one its owner just deleted,
    # retired to draft so receipts keep resolving — stayed fully purchasable by id, selling and
    # charging WST after deletion. Anything not 'active' is not for sale.
    if listing.status != "active":
        raise HTTPException(status_code=409,
                            detail=f"Listing is {listing.status} — not offered for sale.")

    total_cost = listing.price_wst * req.quantity
    #  W1787 (P5.2): an entity's listing is bought at its price read now, never a typed one; not priced, not bought
    _sale1787 = None
    if _from_entity(listing):
        _held_1787(_buyer1751)                   # W1787: held from the public before anything is read or debited
        if _own_sale_1787(listing, req.user_id):  # review 2 of M38: not a sale to its own owner
            raise HTTPException(status_code=409, detail=SELF_SALE_1787)
        _p1787 = _entity_price(listing)
        if not _p1787["priced"]:
            raise HTTPException(status_code=409, detail=f"Not bought: {_p1787['price_says']}; it cannot be bought.")

    # §12 (W348) — the WHOLE virtual-WST purchase sequence is SERIALISED under one cross-process
    # lock, with the balance loaded FRESH inside it: previously each request constructed its own
    # in-memory TokenLedger, so N concurrent purchases each saw the starting balance, each
    # "deducted" in memory, and the last snapshot write won — the audit confirmed 17 sales on an
    # 11-sale balance with only ONE charge persisted, plus torn listing/receipt state.
    from agentic_core.config import data_path as _dp, store_lock
    with store_lock(_dp("token_ledger_snapshot.json")):
        await recover_sales()             # G156: a sale an earlier process left half made is settled before this one
        # W348 — the listing is RELOADED inside the lock: each racer otherwise increments its own
        # stale pre-lock copy's sales_count and the last writer wins (audit: 4 recorded of 11).
        listing = _load(listing_id)
        if listing.status in _NOT_ADVERTISED and not _oi2707.may_reach(_buyer1751, listing, "creator_id"):   # W2707
            raise HTTPException(status_code=404, detail=f"Listing {listing_id} not found")   # M17 review 1
        if listing.status == "sold_out":
            raise HTTPException(status_code=409, detail="Listing is sold out")
        if listing.status == "held":
            raise HTTPException(status_code=409,
                                detail="Listing is held by the §11 compliance screen and cannot be purchased.")
        if listing.status != "active":   # W444 — re-checked inside the lock like the others
            raise HTTPException(status_code=409,
                                detail=f"Listing is {listing.status} — not offered for sale.")
        #  W1787 - the price is read again inside the lock: the cost declared now is the one sold at and posted
        if _from_entity(listing):
            _p1787 = _entity_price(listing)
            if not _p1787["priced"]:
                raise HTTPException(status_code=409,
                                    detail=f"Not bought: {_p1787['price_says']}; it cannot be bought.")
            total_cost = round(_p1787["price_wst"] * req.quantity, 2)
            _sale1787 = _p1787
        else:                                            # G152: a listing priced before the rule is not bought either
            _refuse_priced_text(listing.price_wst, listing.name, listing.description, " ".join(listing.tags or []),
                                other=_other_texts(listing))
        if expect_total_wst is not None and round(total_cost, 2) != expect_total_wst:      # W3325 (the facade only)
            raise HTTPException(status_code=409, detail=EXPECT_DIFFERS.format(now=round(total_cost, 2),
                                                                              approved=expect_total_wst))
        #  G156 (FU-3453) - THE RECEIPT IS MADE BEFORE THE DEBIT AND TRAVELS WITH IT: the debit's own write names the
        #  whole sale, so a process killed anywhere after it leaves what recover_sales() needs to finish it
        receipt = {
            "receipt_id": uuid.uuid4().hex[:16],
            "listing_id": listing_id,
            "listing_name": listing.name,
            "user_id": req.user_id,
            "quantity": req.quantity,
            "total_cost_wst": total_cost,
            "purchased_at": time.time(),
            "status": "confirmed",
            **({"reference": reference} if reference else {}),
        }
        if _sale1787 is not None:
            receipt.update(currency="WST (virtual)", virtual=True, real_money=False,
                           price_wst=_sale1787["price_wst"], price_read=_sale1787["price_read"])
        # W505 (FU-017) — what was actually charged, so a later failure can give it back exactly once.
        # A free listing never enters a refund path at all.
        _charged = 0.0
        _ledger = None
        if total_cost > 0:
            try:
                from agentic_core.commercial.token_ledger import TokenLedger, UserTier
                ledger = TokenLedger()   # constructed INSIDE the lock → fresh balance load
                #  review 2 of W2707 - the buyer's own wallet by their account, never an earlier account's under the name
                from agentic_core.commercial.token_ledger import key_for as _key2707
                ledger.payer_key = _key2707(req.user_id, _buyer1751, ledger.ledgers)
                ledger.initialize_user(ledger.payer_key, UserTier.FREE)
                #  G193 (FU-3554) - which wallet was charged and whose books hold the sale, so that it can be reversed whole
                receipt.update(wallet_id=ledger.wallet_id(ledger.payer_key), seller_vsb=getattr(listing, "vsb_id", "") or "")
                success = ledger.consume_tokens(ledger.payer_key, total_cost, f"Purchase: {listing.name}",
                                                sale={"receipt": receipt, "vsb_id": getattr(listing, "vsb_id", "") or "",
                                                      "from_entity": _sale1787 is not None,
                                                      "sales_before": listing.sales_count})
                if not success:
                    raise HTTPException(
                        status_code=402,
                        detail=f"Insufficient WST balance. Required: {total_cost} WST."
                    )
                _charged, _ledger = total_cost, ledger   # W505 (FU-017) — the charge is now compensable
            except HTTPException:
                raise
            except StoreUnavailable as exc:
                #  W3201 (review) - the wallet store could not be read whole: nothing was debited or written
                raise HTTPException(status_code=503, detail=(
                    f"Not bought: {exc}. Nothing was debited. {ledger.repair_note()}.")) from None
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Ledger error: {exc}")

        # Record sale (still inside the lock — the listing write is part of the money sequence)
        _rid = receipt["receipt_id"]
        listing.sales_count += req.quantity
        # W505 (FU-017) — the charge is already made; a save that fails must not leave it standing.
        try:
            _save(listing)
        except Exception as _save_err:
            _note = await _refund_or_record(_ledger, req.user_id, _charged,
                                            f"the listing {listing_id} could not be saved", closes=_rid)
            raise HTTPException(status_code=503, detail=(
                f"The sale could not be recorded ({type(_save_err).__name__}).{_note}")) from None

        # W505 (FU-017) — the last step that can strand a charge. The listing already records the sale here,
        # so the refund message says both facts rather than implying nothing happened.
        #  G156: written under the purchase's one lock for every sale (a listing's own sale wrote it after the lock was
        #  let go, where another process's recovery could have met the sale half made)
        _rdir = data_path("marketplace/receipts")
        try:
            _rdir.mkdir(parents=True, exist_ok=True)
            atomic_write_json(_rdir / f"{_rid}.json", receipt)
        except Exception as _rcpt_err:
            _note = await _refund_or_record(_ledger, req.user_id, _charged,
                                            f"the receipt for listing {listing_id} could not be written", closes=_rid)
            raise HTTPException(status_code=503, detail=(
                f"Your purchase was charged and the sale recorded, but no receipt could be written "
                f"({type(_rcpt_err).__name__}).{_note}")) from None
        #  W1787 (P5.2; OWNER RULING 2026-11-22) - still under the purchase's one lock, after the debit: the receipt is
        #  written, then the sale is recorded in the seller's books, naming the receipt; an entity's sale's receipt then
        #  names both events
        receipt.update(_recognise(listing, _sale1787, receipt))
        if _sale1787 is not None:
            try:
                atomic_write_json(_rdir / f"{_rid}.json", receipt)
            except Exception as _again:                 # the receipt stands; the answer names the events
                logger.error("marketplace: receipt %s could not be rewritten with its events (%s)",
                             _rid, type(_again).__name__)
        if _ledger is not None:
            try:
                _ledger.close_sale(_rid)
            except Exception as _open_still:            # the next recovery finds the receipt and closes it, moving nothing
                logger.error("marketplace: sale %s could not be closed (%s)", _rid, type(_open_still).__name__)
    return receipt


def _recognise(listing: "Listing", sale: dict | None, receipt: dict) -> dict:
    """What the sale adds to the seller's books, as the receipt's own keys. Never raises."""
    total_cost = receipt["total_cost_wst"]
    if sale is not None:
        return _record_sale_1787(listing, sale, receipt, receipt["quantity"])
    said: dict = {}
    # W293 (§12×§5) — a sale of a VSB-attributed listing is RECOGNISED as that VSB's revenue: the
    # (W1787: a listing made from an entity's deliverable never reaches here; its sale is recorded under the lock)
    # same WST the buyer's TokenLedger deducted feeds the seller's next autonomous economy cycle
    # (two ledgers, one flow, counted once per side). Best-effort — recognition failure never
    # breaks the purchase.
    if total_cost > 0 and getattr(listing, "vsb_id", ""):
        try:
            from agentic_core.economy.revenue import record_event
            record_event(listing.vsb_id, "revenue", total_cost, "marketplace_sale",
                         ref=receipt["receipt_id"],
                         note=f"sale of '{listing.name}' ×{receipt['quantity']} (virtual WST)")
            said["revenue_recognised_for"] = listing.vsb_id
        except Exception as exc:
            # §12 (W348) — recognition failure is LOUD, never silent: the purchase stands (the
            # buyer was charged) but the receipt and the UEG both carry the honest miss so the
            # seller's books can be reconciled — the audit found this branch swallowing 170
            # recognition failures invisibly.
            said["revenue_recognition_failed"] = str(exc)[:160]
            try:
                from agentic_core.gaas.v5 import UEGLogger
                UEGLogger().log({"type": "marketplace.recognition_failed",
                                 "receipt_id": receipt["receipt_id"],
                                 "vsb_id": listing.vsb_id, "amount_wst": total_cost,
                                 "error": str(exc)[:160]})
            except Exception:
                pass
    return said


#  G156 (FU-3453) - A PURCHASE CUT OFF BY THE PROCESS'S END IS FINISHED OR GIVEN BACK, ONCE. An exception was refunded or
#  recorded (W505); a killed process was not, and its buyer stayed charged with no receipt. The debit now names its sale
#  in the ledger's own write (TokenLedger.open_sales). recover_sales() runs at the server's start and, under the
#  purchase's one lock, before every purchase. For each open sale:
#    - its receipt is on disk: nothing is owed the buyer; the seller's books are brought level and the sale closed;
#    - its listing can still be read: the listing's count and the receipt are written as the purchase would have, from
#      the sale the debit named (its own id, price and time; nothing is read again or charged again), then closed;
#    - its listing cannot be read: the charge is given back, and that credit and the sale's end are one write.
#  Each step can be cut off and run again: the count is set to a figure, never added to; the receipt has one name; the
#  books are asked for the receipt first. Virtual WST only. A sale that cannot be settled now stays open and is said.
def _on_the_books(receipt_id: str) -> dict | None:
    """The sale as the seller's books already hold it, in the receipt's own keys, or None when they do not."""
    from agentic_core.economy import revenue
    kept = {e["kind"]: {"id": e["id"], "amount_wst": e["amount_wst"], "source": e["source"], "ref": e["ref"]}
            for e in revenue._read_rows()
            if e.get("ref") == receipt_id and e.get("source") in ("marketplace_sale", "marketplace_sale_cost")}
    return {"revenue_event": kept["revenue"], "cost_event": kept.get("cost")} if "revenue" in kept else None


def _settle(ledger, rid: str, sale: dict) -> str:
    receipt = dict(sale["receipt"])
    path = data_path("marketplace/receipts") / f"{rid}.json"
    try:
        listing = _load(receipt["listing_id"])
    except (HTTPException, ValueError):                  # gone, or not a listing any more (pydantic's error is a ValueError)
        listing = None
    if not path.exists():
        if listing is None:
            ledger.credit_now(sale["payer_key"], sale["amount_wst"],
                              f"refund: the listing {receipt['listing_id']} of a purchase cut off is gone", closes=rid)
            return "refunded"
        if listing.sales_count < sale["sales_before"] + receipt["quantity"]:
            listing.sales_count = sale["sales_before"] + receipt["quantity"]
            _save(listing)
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, receipt)
        done = "completed"
    else:
        done = "closed"
    if listing is not None and sale.get("vsb_id"):
        listing.vsb_id = sale["vsb_id"]                  # the seller at the sale; this copy is never saved
        told = _on_the_books(rid)
        told = ({"revenue_recognised_for": sale["vsb_id"], **told} if told else
                _recognise(listing, ({"price_wst": receipt["price_wst"], "price_read": receipt["price_read"]}
                                     if sale.get("from_entity") else None), receipt))
        if sale.get("from_entity") and "revenue_event" not in (_read_doc(path) or {}):
            atomic_write_json(path, {**receipt, **told})
    ledger.close_sale(rid)
    return done


async def recover_sales() -> dict:
    """settle_sales, for a caller that awaits it."""
    return settle_sales()


def settle_sales() -> dict:
    """Settle every open sale (above). Never raises: {"completed", "closed", "refunded", "open"}, counts only."""
    said = {"completed": 0, "closed": 0, "refunded": 0, "open": 0}
    from agentic_core.config import store_lock
    try:
        with store_lock(data_path("token_ledger_snapshot.json")):
            from agentic_core.commercial.token_ledger import TokenLedger
            for rid, sale in list(TokenLedger().open_sales.items()):
                try:                                     # each on a fresh read: a failed one changes no other's figures
                    said[_settle(TokenLedger(), rid, sale)] += 1
                except Exception as exc:                 # noqa: BLE001 - said; it stays open for the next time
                    said["open"] += 1
                    logger.error("marketplace: the open sale %s was not settled (%s)", rid, type(exc).__name__)
    except Exception as exc:                             # noqa: BLE001 - an unreadable wallet store refuses the purchase itself
        logger.error("marketplace: open sales could not be read (%s)", type(exc).__name__)
    return said


def _record_sale_1787(listing: "Listing", sale: dict, receipt: dict, quantity: int) -> dict:
    """W1787: the sale's events (revenue.record_sale), or, when they could not be written, the miss said loudly on the
    receipt and in the UEG, as W348 said a recognition failure: the buyer was charged and the sale stands."""
    from agentic_core.api.pricing import _key
    cost = (sale["price_read"].get("declared_cost") or {}).get("cost_wst")
    key = _key(str(listing.vsb_id), str(listing.source_deliverable_id))
    try:
        from agentic_core.economy.revenue import record_sale
        ev = record_sale(str(listing.vsb_id), round(sale["price_wst"] * quantity, 2), receipt["receipt_id"], key,
                         float(cost), note=f"sale of '{listing.name}' x{quantity} (virtual WST)")
    except Exception as exc:                     # noqa: BLE001 - said on the receipt and in the UEG, never swallowed
        try:
            from agentic_core.gaas.v5 import UEGLogger
            UEGLogger().log({"type": "marketplace.recognition_failed", "receipt_id": receipt["receipt_id"],
                             "vsb_id": listing.vsb_id, "amount_wst": receipt["total_cost_wst"],
                             "error": str(exc)[:160]})
        except Exception:
            pass
        return {"revenue_recognition_failed": str(exc)[:160]}
    before = ev["cost_on_the_books"]
    #  review 2 of M38: a cost re-declared after the first sale is not posted again (once per deliverable); the receipt
    #  says so when the cost declared now differs from the one on the books
    redeclared = (before is not None and isinstance(before.get("amount_wst"), (int, float))
                  and round(float(before["amount_wst"]), 2) != round(float(cost), 2))
    return {"revenue_recognised_for": listing.vsb_id,
            "revenue_event": {"id": ev["revenue"]["id"], "amount_wst": ev["revenue"]["amount_wst"],
                              "source": ev["revenue"]["source"], "ref": ev["revenue"]["ref"]},
            "cost_event": ({"id": ev["cost"]["id"], "amount_wst": ev["cost"]["amount_wst"],
                            "source": ev["cost"]["source"], "ref": ev["cost"]["ref"]} if ev["cost"] else None),
            "cost_basis": (f"the deliverable's declared cost ({cost} WST) is posted once, at this sale, naming this "
                           f"receipt" if ev["cost"] else
                           f"the deliverable's declared cost is already on the books (event {before['id']}, receipt "
                           f"{before.get('ref')}), so it is not posted again"
                           + (f"; the cost declared now ({cost} WST) differs from the {before['amount_wst']} WST on the "
                              f"books, which stands: a deliverable's cost is posted once, at its first sale"
                              if redeclared else "")),
            "says": ("virtual WST: the buyer's ledger was debited and the seller's entity records the sale as revenue "
                     "its next cycle consumes; no real money moved")}


# ── Backward-compat alias (old frontend calls /api/v230/marketplace/products) ─

@router.get("/api/v230/marketplace/products")
async def marketplace_products_v230(user: dict | None = Depends(get_current_user)) -> list[dict]:
    """Backward-compat alias — returns active listings in the old product shape."""
    listings = [l for l in _all_listings() if l.status == "active"]
    #  W1900 review 2 (the tester-record key) - the old shape drops the owner, so a tester's listing is told apart from
    #  the listing models themselves, as the active listings' own list tells it
    from agentic_core.auth.core import labelled as _lb1900, tester_labels as _tl1900
    return _lb1900([
        {
            "id": l.id,
            "name": l.name,
            "author": _for_reader({"author": l.author}, l, user if isinstance(user, dict) else None)["author"],
            "price": _shown(l)["price_wst"],
            "category": l.category,
            "certified": l.certified,
            "description": l.description,
        }
        for l in listings
    ], _tl1900(listings))
