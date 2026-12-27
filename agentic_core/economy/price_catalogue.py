"""THE PRICE CATALOGUE - one tracked, versioned file holds the terms the Owner ruled, and this module reads it.

W1781 (merged round M26, P5.2; part 1 of the row on the price catalogue). agentic_core/economy/price_catalogue.json
holds every price figure and mode the platform reads: its first version, v1-ruled-2026, is the terms in force today
(the Owner's rulings of 2026-10-12, 2026-10-13, 2026-11-19 and 2026-11-22), so every answer is what it was before
the file existed. Model C (v2) is a later round's; the success plan is entered as held, with no figures.

- load() reads the file, validates it by hand (validate(): eight rules, every failure listed) and expands what it
  names FROM elsewhere (the Domains from agentic_core.taxonomy.DOMAINS, what is not for sale from
  not_for_sale.EXCLUSIONS), never a list typed into the file. A file that fails is REFUSED with its reasons
  (CatalogueRefused), never defaulted: a price answers 503 with them, a cycle shows its fee and posts none, the
  Genesis panel says the price could not be read.
- digest(version) is the sha256 of the version's canonical JSON without its "digest": sorted keys, (',', ':'),
  UTF-8. Each version carries its own, so a figure changed in place no longer matches and the file is refused.
- version(id), operative_for_new_entity(at) and terms_for_entity(vsb_id): until a record names the version it was
  made under, every entity reads as the version the file names in unrecorded_reads_as (v1-ruled-2026).
- ruled(*keys) gives the module names the older code reads (PLATFORM_FEE_RATE, PRICE_GBP, PLATFORM_MARGIN,
  CREDIT_RULE, PLATFORM_FEE_RULING) from that version at import; None when the file is refused, and the paths that
  compute read the file again on each call.

W1782 and W1783 (merged round M30, P5.2; parts 2 and 3 of the row on the price catalogue):
- PINS holds each version's digest as ruled. The tracked file (TRACKED) is refused by R8 when a pinned version's
  digest differs or a pinned version is gone, so a version edited in place with its digest made again is refused by
  the loader itself, not only by a guard (review 2 of M26). A new version is a new entry with its own pin; a round that
  must move a pin (W1786 closes v1 to new entities) moves it here with its reason.
- born_under(at) is the stamp a new registration carries (the version open to a new entity at that instant);
  terms_of(entity, at) the terms an entity's prices are read under: its owner's latest recorded choice whose month has
  begun (economy/price_choices.py), else its born_under, else UNRECORDED, read as the version unrecorded_reads_as
  names, with the reason. A record is read, never written back.
- v2-free-build-flat-operate (model C, W1783) is entered proposed, with no effective date: no entity is made under it
  and none can choose it until a later round puts it in force; R7 closes its mode's terms to the ones
  economy/billing_months.py counts.

W1784 (merged round M34, P5.2 and P3.32): model_prices, a top-level block, holds the external provider's per-token
prices as verified at its pricing page on 2026-12-04 (its row in docs/SOURCES.json), by the catalogue's classes (standard
and fast: the one model whose prices were confirmed, at its standard rate and in its fast mode; never a model id; no
price that reading did not confirm), in integer micro-units of a US dollar per million tokens, with its own digest
pinned (PRICES_PIN).
v2 gains allowances.external_model_work, the fair-use ceiling: per entity per UTC calendar month, a share of an offer
at a labelled exchange rate, the limit in micro-units and the digest of the prices it is counted at, each figure tied
to its words (R7). v2's pin moved with it (CHANGED ON PURPOSE: v2 is proposed, so no entity is under it). The tally
and the ceiling are economy/usage.py's; price_run(class, tokens) prices one run, upper bounds said.

W1786 (merged round M38, P5.2; decision 4 of 2026-11-27): model C is in force for new entities from the day the round
that put it in force states (written in the round, never read from the clock of the day it was applied: review 1 of
M38): v2 operative, its effective_from that day; v1 closed to new entities from the same day and operative for every
entity under it. Both pins moved with the reason; the digests the two versions had before are kept in EARLIER_DIGESTS,
so a record made then (a born_under stamp, a fee posting's terms) still names a version the catalogue holds
(digest_names). R5 also refuses a version closed to new entities while not operative, and a closing that leaves a day on
which no version is open to a new entity.

Nothing here writes the file: there is no runtime writer. Nothing here charges, posts or calls a payment provider;
GBP figures are integer pence, and a rate is a decimal string read through Decimal, never a float in the file.
"""
from __future__ import annotations

import copy
import hashlib
import json
import logging
import re
import threading
from datetime import date, datetime, timezone
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

PATH = Path(__file__).resolve().with_name("price_catalogue.json")
SCHEMA = "workstation.price_catalogue/1"
TOP_KEYS = ("schema", "about", "currency", "free_always", "not_for_sale", "conditions_before_any_charge",
            "unrecorded_reads_as", "versions", "model_prices")
FROM_DOMAINS = "FROM agentic_core.taxonomy.DOMAINS"
FROM_NOT_FOR_SALE = "FROM agentic_core.economy.not_for_sale.EXCLUSIONS"
FROM_CONDITIONS = "FROM agentic_core.economy.generation_price.CONDITIONS"
FROM_RESERVE = "FROM agentic_core.economy.metabolism.EconomicMetabolism.run_cycle reserve_rate default"
STATUSES = ("operative", "proposed", "held")
GENERATION_MODES = ("once", "free")
ENTITY_FEE_MODES = ("profit_share_taken_first", "none")
OPERATION_MODES = ("none", "flat_per_entity")
DELIVERABLE_RULES = ("cost_over_one_less_reserve_and_margin",)
TERM_BLOCKS = ("generation", "operation", "entity_fee", "deliverable_pricing", "tax")
RULES = {
    "R1": "the file's shape: its schema, its top-level keys, and an about that says it charges nothing",
    "R2": "the currency is GBP in pence (minor unit penny, exponent 2); any other is refused",
    "R3": "QEP and every Domain are free always, the Domains named FROM the taxonomy, never typed in the file",
    "R4": "what is not for sale and the conditions before any charge are named FROM their modules, with the five gates",
    "R5": "the versions: unique ids, a known status, dates, rulings, and unrecorded records read as an operative one",
    "R6": ("every GBP figure is integer pence and every rate a decimal string; no float anywhere in the file; a count "
           "of months (a key ending _months) is a whole number from 0 to 24"),
    "R7": "each version's modes are known ones, each mode with exactly the figures it needs; a held version has none",
    "R8": ("each version's digest is the sha256 of its canonical JSON without the digest; in the tracked file, each "
           "pinned version is present with its pinned digest"),
}
#  R7: what each mode may carry (review 1 of M26: "exactly the figures it needs", so a figure no path reads is
#  refused rather than carried). A flat operating fee's shape is W1783's to set, so it is not closed here.
_KEYS = {
    "generation": {"once": {"mode", "price_pence", "ruled_on", "waived_for", "credit"}, "free": {"mode"}},
    "operation": {"none": {"mode"},
                  #  W1783: model C's terms, closed to what billing_months.py counts
                  "flat_per_entity": {"mode", "offers", "period", "free_months", "billable", "exempt", "ruling"}},
    "entity_fee": {"profit_share_taken_first": {"mode", "rate", "share_in_words", "unit", "exempt", "unregistered",
                                                "ruling", "memo"},
                   "none": {"mode", "unit", "ruling"}},
    "deliverable_pricing": {"rule", "margin", "reserve", "unit", "ruling"},
    "tax": {"vat", "reason"},
}
#  review 2 of M26: ASCII digits only and \Z, not $ (\d took "0.\u0662\u0665", Arabic-Indic digits, and $ a trailing
#  newline; Decimal read both as 0.25, so a rate no reader or grep sees as 0.25 was in force)
_ID = re.compile(r"\A[a-z0-9][a-z0-9-]{1,63}\Z")
_RATE = re.compile(r"\A0\.[0-9]{1,4}\Z")
_DIGEST = re.compile(r"\Asha256:[0-9a-f]{64}\Z")
#  the largest whole number a page's JavaScript reads exactly; a figure above it is not a price (review 2 of M26)
PENCE_MAX = 2 ** 53 - 1
#  R1 closes the top-level blocks the loader reads (review 2 of M26: a figure under free_always was carried, read by
#  no path, and refused by no rule)
_TOP_BLOCK_KEYS = {"free_always": {"qep", "domains", "basis"},
                   "conditions_before_any_charge": {"generation", "gates", "gates_ruled"},
                   #  W1784: the provider's verified prices by class, a reading with its source and date
                   "model_prices": {"source", "read_on", "read_by", "confidence", "currency", "unit", "classes",
                                    "unclassed_at", "unclassed_why", "total_only_at", "total_only_why",
                                    "smaller_band_when", "digest"}}
#  W1784: the model classes, the figures a price band carries, and the allowance's terms as economy/usage.py counts
#  them (R7), so a term the tally or the ceiling does not follow is refused rather than carried
#  review 1 of M34: only the prices the verified reading of 2026-12-04 confirmed (one model, at its standard rate and in
#  its fast mode); the classes of W1780's earlier reading (small, medium, large) carried figures no verified reading holds
MODEL_CLASSES = ("standard", "fast")
MICRO_MAX = 2 ** 53 - 1
_FX = re.compile(r"\A[0-9]\.[0-9]{2,4}\Z")
ALLOWANCE_KEYS = {"per", "of_offer", "share", "share_in_words", "share_is", "usd_per_gbp", "usd_per_gbp_is",
                  "limit_micro_usd", "counted_at", "model_prices_digest", "past_the_limit", "never_counted", "ruling"}
ALLOWANCE_PER = "entity_per_calendar_month_utc"
ALLOWANCE_PAST = "the entity's own AI work runs on the platform's own model until the month ends; nothing is charged"
ALLOWANCE_NEVER = "QEP and every Domain, free always"
#  R7: the terms the fee path implements, so a version saying otherwise is refused rather than silently not followed
#  (review 2 of M26: exempt [] or "unregistered": "posted" were accepted and ignored)
_FEE_EXEMPT = ["non_distributing", "apex"]
_FEE_UNREGISTERED = "shown, never posted"
_WAIVABLE = ("non_distributing",)
_UNIT = "WST (virtual)"
#  R7: the words a person is told must state the figure in force (review 2 of M26: rate "0.30" with "a quarter" and
#  "25%" in its memo and ruling was accepted, and the cycle then told a person "a quarter" while taking 30%)
_SHARE_WORDS = {"a quarter": Decimal("0.25"), "a fifth": Decimal("0.2"), "a tenth": Decimal("0.1"),
                "half": Decimal("0.5")}
_PERCENT = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*(?:%|per\s*cent)", re.IGNORECASE)      # W1782: ASCII digits only
#  W1783: model C's terms as billing_months.py implements them; a version saying otherwise is refused (R7), so no
#  term is carried that the counting does not follow
FLAT_PERIOD = "calendar_month_utc"
FLAT_FREE_MONTHS = {"month_of_establishment": "free, not counted", "following_full_months": 3}
FLAT_BILLABLE = "active_at_any_moment_in_the_month"
FLAT_EXEMPT = ["non_distributing", "apex", "unregistered", "paused_throughout", "retired"]
FLAT_OFFERS = {"operate_monthly": "one calendar month (UTC)",
               "operate_yearly": "twelve billable calendar months (UTC), extended by each month paused throughout"}
_POUNDS = re.compile(r"\b([0-9]+) pounds\b")
#  review 1 of M30: each "N pounds" tied to its own offer's period ("a month" the monthly offer, "a year" the yearly), so
#  figures swapped between the offers, or an offer the ruling never states, are refused
_POUNDS_PER = re.compile(r"\b([0-9]+) pounds a (month|year)\b")
_OFFER_PERIOD = {"operate_monthly": "month", "operate_yearly": "year"}
_NTH = re.compile(r"\b([0-9]+)(?:st|nd|rd|th) operating month\b")
_MONTHS_MAX = 24
_DATE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")      # review 2 of M30: a day as written, ASCII digits


def _is_day(s: str) -> bool:
    """review 2 of M30: a calendar day written YYYY-MM-DD (ASCII digits) that exists."""
    try:
        return bool(_DATE.match(s)) and bool(date.fromisoformat(s))
    except ValueError:
        return False
#  each version's digest as ruled (review 2 of M26: "hold the pins in price_catalogue.py and have R8 refuse a pinned
#  version whose digest differs, so production refuses it too"). Checked for the tracked file; a test catalogue in tmp
#  is not pinned. v1 as ruled (W1781); v2 as entered by W1783; the success plan as held (W1781).
PINS = {
    #  CHANGED ON PURPOSE (W1786, merged round M38, 2026-12-04): v1 is closed to new entities from the day model C
    #  came into force (decision 4); its terms are unchanged and it stays operative for every entity under it. Its
    #  digest as ruled before is kept in EARLIER_DIGESTS
    "v1-ruled-2026": "sha256:9df3c5e4fd3315078c345cb92ffa1e01dac4d204a9a0c458313b56d0a5bbaa46",
    #  CHANGED ON PURPOSE (W1784, merged round M34, 2026-12-04): v2 carries the fair-use allowance (W1784 enters it,
    #  as W1783's notes said it must); v2 is proposed, so no entity is under it and no record names its old digest.
    #  CHANGED ON PURPOSE (W1786, merged round M38, 2026-12-04): v2 is operative for new entities from that day
    #  (decision 4); its terms are unchanged; its digest as entered is kept in EARLIER_DIGESTS
    "v2-free-build-flat-operate": "sha256:c7bdef83bca28ac3e47a51599b35cd0665701b5bd38bfb3c2de72d2e8459c1be",
    "f-success-plan": "sha256:e981f79fc0b9eeb58e4d14e2e590794cac47f5892d7ec8def494d07a85932f48",
}
#  W1784: the provider's prices as verified on 2026-12-04 (model_prices), pinned as the versions are; a new reading is
#  a round that moves this pin with its reason, and a version counting at the old prices names their digest. CHANGED
#  ON PURPOSE by review 1 of M34: the reading of 2026-11-30 carried prices the verified reading does not confirm
PRICES_PIN = "sha256:326f2aa570b4a096362d9bb257bc6404b30430c41ff8a5a39ea6806e72d4e244"
TRACKED = PATH
#  W1786: the digest each version had before an act a round recorded on it (v1's closing to new entities, v2's coming
#  into force). A record made before the act (a born_under stamp, a fee posting's terms, a choice) names the digest of
#  the version then; it is that version still, never repriced and never written back
EARLIER_DIGESTS = {
    "v1-ruled-2026": ("sha256:34507f21d9f47e21ed616d680a132342277df43ce19f30919b388a6c5f6dc7e4",),
    "v2-free-build-flat-operate": ("sha256:c57cbefafd47b26d1140acf2d23e63a31e2f730e96fef66436fe9e91822e9b65",),
}


def digest_names(vid: Any, dg: Any, version_now: Optional[Dict[str, Any]] = None) -> bool:
    """W1786: whether a record's digest names the version `vid` (its digest now, or one EARLIER_DIGESTS keeps)."""
    if not isinstance(dg, str) or not isinstance(vid, str):
        return False
    now = version_now or {}
    return (now.get("id") == vid and dg == now.get("digest")) or dg in EARLIER_DIGESTS.get(vid, ())


class CatalogueRefused(Exception):
    """The catalogue could not be read or failed a rule: nothing is priced from it, and nothing is defaulted."""

    def __init__(self, reasons: List[str]):
        self.reasons = list(reasons) or ["the price catalogue was refused"]
        super().__init__("; ".join(self.reasons))

    def said(self) -> str:
        return ("The price catalogue (agentic_core/economy/price_catalogue.json) was refused, so nothing is priced "
                "from it: " + "; ".join(self.reasons))


class _Float(str):
    """A number the file wrote with a decimal point or an exponent: kept as its text so rule R6 can refuse it."""


class _Obj(dict):
    """A JSON object as parsed, with the keys it wrote more than once (json keeps the last silently)."""
    dups: Tuple[str, ...] = ()


def _pairs(pairs: List[Tuple[str, Any]]) -> "_Obj":
    o = _Obj(pairs)
    if len(o) != len(pairs):
        seen: List[str] = []
        o.dups = tuple(sorted({k for k, _ in pairs if k in seen or seen.append(k)}))
    return o


def _parse(text: str) -> Any:
    #  NaN, Infinity and -Infinity are floats too (review 1 of M26): kept as their text, so R6 refuses them.
    #  A key written twice is recorded (review 2 of M26): json reads only the last, so a reader of the file could see
    #  one figure while the code read another, with every digest unchanged; R1 refuses it
    return json.loads(text, parse_float=_Float, parse_constant=_Float, object_pairs_hook=_pairs)


def _canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest(version: Dict[str, Any]) -> str:
    """The sha256 of one version's canonical JSON without its digest, as "sha256:<hex>"."""
    body = {k: v for k, v in version.items() if k != "digest"}
    return "sha256:" + hashlib.sha256(_canonical(body)).hexdigest()


def _strings(obj: Any):
    if isinstance(obj, str) and not isinstance(obj, _Float):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _walk(obj: Any, path: str = ""):
    yield path, obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk(v, f"{path}[{i}]")


def _is_date(v: Any) -> bool:
    try:
        return isinstance(v, str) and date.fromisoformat(v).isoformat() == v
    except ValueError:
        return False


def _domains() -> Tuple[str, ...]:
    from agentic_core.taxonomy import DOMAINS
    return tuple(DOMAINS)


def validate(doc: Any, pins: Optional[Dict[str, str]] = None) -> List[str]:
    """Every failure of the eight rules (RULES), each tagged with its rule; [] when the file holds. `pins` (the
    tracked file's: PINS) adds R8's pinned digests."""
    out: List[str] = []
    if not isinstance(doc, dict):
        return ["R1: the file is not a JSON object"]
    #  R1 the shape
    if tuple(doc) != TOP_KEYS:
        out.append(f"R1: the top-level keys are {list(doc)}, not {list(TOP_KEYS)} in that order")
    if doc.get("schema") != SCHEMA:
        out.append(f"R1: the schema is {doc.get('schema')!r}, not {SCHEMA!r}")
    if "charges nothing" not in str(doc.get("about") or ""):
        out.append("R1: the about does not say the catalogue charges nothing")
    for path, val in _walk(doc):
        if getattr(val, "dups", ()):
            out.append(f"R1: {path or 'the file'} writes the key(s) {', '.join(val.dups)} more than once; json reads only "
                       f"the last, so the file does not say one thing")
    for block, keys in _TOP_BLOCK_KEYS.items():
        if isinstance(doc.get(block), dict) and set(doc[block]) - keys:
            out.append(f"R1: {block} carries {', '.join(sorted(set(doc[block]) - keys))}, which nothing reads")
    #  R2 the currency
    cur = doc.get("currency")
    if not isinstance(cur, dict) or cur != {"code": "GBP", "minor_unit": "penny", "exponent": 2, "others": "refused"}:
        out.append(f"R2: the currency is {cur!r}; only GBP in pence (minor unit penny, exponent 2, others refused) "
                   f"is read")
    #  R3 free always, the Domains named FROM the taxonomy
    fa = doc.get("free_always")
    if not isinstance(fa, dict) or fa.get("qep") is not True or fa.get("domains") != FROM_DOMAINS:
        out.append(f"R3: free_always is not QEP true with the Domains {FROM_DOMAINS!r}")
    try:
        names = _domains()
    except Exception as e:                       # noqa: BLE001 - said, and the file is then refused
        names = ()
        out.append(f"R3: the Domains could not be read from the taxonomy ({type(e).__name__})")
    typed = sorted({n for s in _strings(doc) for n in names if re.search(rf"(?i)\b{re.escape(n)}\b", s)})
    if typed:
        out.append(f"R3: a Domain's name is typed in the file ({', '.join(typed)}); the Domains are read FROM the "
                   f"taxonomy")
    #  R4 named FROM their modules, and the five gates
    if doc.get("not_for_sale") != FROM_NOT_FOR_SALE:
        out.append(f"R4: not_for_sale is not {FROM_NOT_FOR_SALE!r}")
    cb = doc.get("conditions_before_any_charge")
    gates = cb.get("gates") if isinstance(cb, dict) else None
    if not isinstance(cb, dict) or cb.get("generation") != FROM_CONDITIONS:
        out.append(f"R4: conditions_before_any_charge does not name the generation conditions {FROM_CONDITIONS!r}")
    if not (isinstance(gates, list) and len(gates) == 5 and all(isinstance(g, str) and g.strip() for g in gates)
            and "real-money switch" in str(gates[-1])):
        out.append("R4: the gates before any charge are not five, quoted, the Owner's real-money switch last")
    #  R5 the versions
    vs = doc.get("versions")
    if not isinstance(vs, list) or not vs or not all(isinstance(v, dict) for v in vs):
        out.append("R5: versions is not a non-empty list of objects")
        vs = []
    ids = [v.get("id") for v in vs]
    if len(set(map(str, ids))) != len(ids):
        out.append(f"R5: a version id is used twice ({ids})")
    for v in vs:
        vid = v.get("id")
        if not (isinstance(vid, str) and _ID.match(vid)):
            out.append(f"R5: the version id {vid!r} is not a lower-case id")
        st = v.get("status")
        if st not in STATUSES:
            out.append(f"R5: {vid}: the status {st!r} is not one of {', '.join(STATUSES)}")
        if st == "operative" and not _is_date(v.get("effective_from")):
            out.append(f"R5: {vid}: an operative version has no effective_from date")
        if st == "proposed" and v.get("effective_from") is not None:
            out.append(f"R5: {vid}: a proposed version carries an effective date")
        if v.get("closed_to_new_entities_from") is not None and not _is_date(v.get("closed_to_new_entities_from")):
            out.append(f"R5: {vid}: closed_to_new_entities_from is not a date")
        #  W1786: only a version in force is closed to new entities (a proposed or held one is open to none)
        elif v.get("closed_to_new_entities_from") is not None and (
                st != "operative" or not _is_date(v.get("effective_from"))):
            out.append(f"R5: {vid}: it is closed to new entities while not operative")
        if st != "held":
            rl = v.get("rulings")
            if not (isinstance(rl, list) and rl and all(isinstance(r, dict) and _is_date(r.get("on"))
                                                         and str(r.get("says") or "").strip() for r in rl)):
                out.append(f"R5: {vid}: its rulings are not a list, each with a date and what it says")
    operative = [v.get("id") for v in vs if v.get("status") == "operative"]
    if not operative:
        out.append("R5: no version is operative")
    #  W1786: a version closed to new entities from a day leaves another open that day (operative, in effect, not
    #  closed), so no day comes when a new entity can be made under nothing
    opens = [v for v in vs if v.get("status") == "operative" and _is_date(v.get("effective_from"))
             and (v.get("closed_to_new_entities_from") is None or _is_date(v.get("closed_to_new_entities_from")))]
    for v in opens:
        shut = v.get("closed_to_new_entities_from")
        if shut and not any(w is not v and w["effective_from"] <= shut and (
                w.get("closed_to_new_entities_from") is None or shut < w["closed_to_new_entities_from"]) for w in opens):
            out.append(f"R5: {v.get('id')}: closed to new entities from {shut} with no other version open to them "
                       f"that day")
    if doc.get("unrecorded_reads_as") not in operative:
        out.append(f"R5: unrecorded_reads_as ({doc.get('unrecorded_reads_as')!r}) is not an operative version")
    #  R6 integer pence and decimal-string rates; no float
    for path, val in _walk(doc):
        if isinstance(val, _Float):
            out.append(f"R6: {path} is written as a float ({val}); pence are integers and rates decimal strings")
        key = path.rsplit(".", 1)[-1]
        if key.endswith("_pence") and (isinstance(val, bool) or not isinstance(val, int) or val < 0
                                       or val > PENCE_MAX):
            out.append(f"R6: {path} is {val!r}, not a whole number of pence (at most {PENCE_MAX})")
        if path.startswith("versions[") and isinstance(val, int) and not isinstance(val, bool) \
                and not key.endswith("_pence") and not key.endswith("_months") \
                and not (key == "limit_micro_usd" and ".allowances." in path):
            out.append(f"R6: {path} is a number ({val}) outside a figure in pence; a version's figures are pence")
        if key.endswith("_months") and path.startswith("versions[") and isinstance(val, int) \
                and not isinstance(val, bool) and not 0 <= val <= _MONTHS_MAX:
            out.append(f"R6: {path} is {val}, not a count of months from 0 to {_MONTHS_MAX}")
        if path.startswith("model_prices.") and not isinstance(val, (dict, list, str)) and not (
                isinstance(val, int) and not isinstance(val, bool) and 0 < val <= MICRO_MAX
                and (key.endswith("_micro_usd") or key.endswith("_tokens"))):
            out.append(f"R6: {path} is {val!r}: model_prices holds whole micro-units and token counts above zero only")
        if key == "limit_micro_usd" and (isinstance(val, bool) or not isinstance(val, int) or not 0 < val <= MICRO_MAX):
            out.append(f"R6: {path} is {val!r}, not a whole number of micro-units above zero")
        if key in ("rate", "margin") and not (isinstance(val, str) and not isinstance(val, _Float) and _RATE.match(val)):
            out.append(f"R6: {path} is {val!r}, not a decimal string below one")
    #  R7 the modes
    for v in vs:
        vid = v.get("id")
        if v.get("status") == "held":
            if [b for b in TERM_BLOCKS if b in v]:
                out.append(f"R7: {vid}: a held version carries figures ({[b for b in TERM_BLOCKS if b in v]})")
            continue
        missing = [b for b in TERM_BLOCKS if not isinstance(v.get(b), dict)]
        if missing:
            out.append(f"R7: {vid}: no {', '.join(missing)}")
            continue
        g, o, f, d, t = (v[b] for b in TERM_BLOCKS)
        for block, shape in ((g, _KEYS["generation"].get(g.get("mode"))), (o, _KEYS["operation"].get(o.get("mode"))),
                             (f, _KEYS["entity_fee"].get(f.get("mode"))),
                             (d, _KEYS["deliverable_pricing"]), (t, _KEYS["tax"])):
            extra = sorted(set(block) - shape) if shape is not None else []
            if extra:
                out.append(f"R7: {vid}: {', '.join(extra)} is not a figure or term its mode reads")
        if g.get("mode") not in GENERATION_MODES:
            out.append(f"R7: {vid}: generation.mode {g.get('mode')!r} is not one of {', '.join(GENERATION_MODES)}")
        elif g["mode"] == "once" and not (isinstance(g.get("price_pence"), int) and not isinstance(g.get("price_pence"), bool)
                                          and g["price_pence"] > 0 and _is_date(g.get("ruled_on"))
                                          and isinstance(g.get("credit"), dict) and g["credit"].get("rule")
                                          and _is_date(g["credit"].get("ruled_on"))):
            out.append(f"R7: {vid}: generation once has no price_pence above zero, no ruled_on, or no credit rule")
        elif g["mode"] == "free" and "price_pence" in g:
            out.append(f"R7: {vid}: generation free carries a price")
        if g.get("mode") == "once" and isinstance(g.get("price_pence"), int) and g["price_pence"] % 100:
            out.append(f"R7: {vid}: generation price_pence {g['price_pence']} is not whole pounds; the statement answers "
                       f"in whole pounds (a pence price needs a round that answers in pence)")
        if g.get("mode") == "once" and not (isinstance(g.get("waived_for"), list)
                                            and set(map(str, g["waived_for"])) <= set(_WAIVABLE)):
            out.append(f"R7: {vid}: generation waived_for {g.get('waived_for')!r} names a case the statement does not "
                       f"implement (only {', '.join(_WAIVABLE)})")
        if f.get("mode") not in ENTITY_FEE_MODES:
            out.append(f"R7: {vid}: entity_fee.mode {f.get('mode')!r} is not one of {', '.join(ENTITY_FEE_MODES)}")
        elif f["mode"] == "profit_share_taken_first" and not all(str(f.get(k) or "").strip() for k in (
                "rate", "share_in_words", "ruling", "memo")):
            out.append(f"R7: {vid}: a profit share taken first has no rate, share_in_words, ruling or memo")
        elif f["mode"] == "none" and "rate" in f:
            out.append(f"R7: {vid}: an entity fee of none carries a rate")
        if f.get("mode") == "profit_share_taken_first":
            if f.get("exempt") != _FEE_EXEMPT or f.get("unregistered") != _FEE_UNREGISTERED:
                out.append(f"R7: {vid}: entity_fee exempt {f.get('exempt')!r} and unregistered {f.get('unregistered')!r} "
                           f"are not the terms the fee path implements ({_FEE_EXEMPT}, {_FEE_UNREGISTERED!r})")
            r = f.get("rate")
            if isinstance(r, str) and not isinstance(r, _Float) and _RATE.match(r):
                rate = Decimal(r)
                if rate <= 0:
                    out.append(f"R7: {vid}: a profit share taken first at a rate of {r} takes nothing; its mode is none")
                words = str(f.get("share_in_words") or "")
                said = _SHARE_WORDS.get(words)
                own = [Decimal(x) for x in _PERCENT.findall(words)]
                pct = [Decimal(x) for k in ("memo", "ruling") for x in _PERCENT.findall(str(f.get(k) or ""))]
                if (said is None and len(own) != 1) or (said is not None and said != rate) \
                        or any(x != rate * 100 for x in own + pct):
                    out.append(f"R7: {vid}: the fee's words ({f.get('share_in_words')!r}, its memo and ruling) do not "
                               f"state its rate {r}")
        for blk, name in ((f, "entity_fee"), (d, "deliverable_pricing")):
            if blk.get("unit") != _UNIT:
                out.append(f"R7: {vid}: {name}.unit is {blk.get('unit')!r}, not {_UNIT!r}")
        m = d.get("margin")
        if isinstance(m, str) and not isinstance(m, _Float) and _RATE.match(m) and any(
                Decimal(x) != Decimal(m) * 100 for x in _PERCENT.findall(str(d.get("ruling") or ""))):
            out.append(f"R7: {vid}: deliverable_pricing's ruling does not state its margin {m}")
        if d.get("rule") not in DELIVERABLE_RULES or d.get("reserve") != FROM_RESERVE or not d.get("margin") \
                or not str(d.get("ruling") or "").strip():
            out.append(f"R7: {vid}: deliverable_pricing is not {DELIVERABLE_RULES[0]} with a margin, the cycle's "
                       f"reserve and its ruling")
        if o.get("mode") not in OPERATION_MODES:
            out.append(f"R7: {vid}: operation.mode {o.get('mode')!r} is not one of {', '.join(OPERATION_MODES)}")
        elif o["mode"] == "flat_per_entity":
            out.extend(_flat_faults(vid, o))
        if t.get("vat") != "not_determined" or not str(t.get("reason") or "").strip():
            out.append(f"R7: {vid}: tax is not vat not_determined with its reason")
        if "allowances" in v:
            out.extend(_allowance_faults(vid, v, doc.get("model_prices")))
    #  R8 the digests, and in the tracked file the pins
    for pid, pin in (pins or {}).items():
        have = [v for v in vs if v.get("id") == pid]
        if not have:
            out.append(f"R8: {pid}: a pinned version is not in the file; a version is never removed")
        elif digest(have[0]) != pin:
            out.append(f"R8: {pid}: the version as it stands ({digest(have[0])[:19]}...) is not the version pinned "
                       f"({pin[:19]}...): a version is never edited in place; a new one is a new entry")
    #  W1784: the provider's prices carry their own digest, pinned for the tracked file
    out.extend(_prices_faults(doc.get("model_prices"), pinned=pins is not None))
    for v in vs:
        dg = v.get("digest")
        if not (isinstance(dg, str) and _DIGEST.match(dg)):
            out.append(f"R8: {v.get('id')}: no sha256 digest")
        elif dg != digest(v):
            out.append(f"R8: {v.get('id')}: the digest stored ({dg[:19]}...) is not the digest of the version as it "
                       f"stands ({digest(v)[:19]}...): a figure was changed in place")
    return out


def _flat_faults(vid: Any, o: Dict[str, Any]) -> List[str]:
    """R7 for a flat operating fee (W1783): exactly the terms billing_months.py counts, each offer a known one with a
    whole-pence price above zero and its own words, and the ruling's figures the offers' own."""
    out: List[str] = []
    offers = o.get("offers")
    if not (isinstance(offers, list) and offers and all(isinstance(x, dict) for x in offers)):
        return [f"R7: {vid}: a flat operating fee names no offers"]
    ids = [x.get("id") for x in offers]
    if len(set(map(str, ids))) != len(ids) or not set(map(str, ids)) <= set(FLAT_OFFERS):
        out.append(f"R7: {vid}: the offers {ids} are not distinct known offers ({', '.join(FLAT_OFFERS)})")
    for x in offers:
        if set(x) != {"id", "price_pence", "covers"}:
            out.append(f"R7: {vid}: the offer {x.get('id')!r} carries {sorted(x)}, not id, price_pence and covers")
        pp = x.get("price_pence")
        if not (isinstance(pp, int) and not isinstance(pp, bool) and pp > 0):
            out.append(f"R7: {vid}: the offer {x.get('id')!r} has no price in pence above zero")
        if x.get("id") in FLAT_OFFERS and x.get("covers") != FLAT_OFFERS[x["id"]]:
            out.append(f"R7: {vid}: the offer {x.get('id')!r} says it covers {x.get('covers')!r}, not what the "
                       f"counting implements ({FLAT_OFFERS[x['id']]!r})")
    if o.get("period") != FLAT_PERIOD:
        out.append(f"R7: {vid}: a flat operating fee's period is {o.get('period')!r}, not {FLAT_PERIOD!r}")
    if o.get("free_months") != FLAT_FREE_MONTHS:
        out.append(f"R7: {vid}: free_months is {o.get('free_months')!r}, not the counting's {FLAT_FREE_MONTHS!r}")
    if o.get("billable") != FLAT_BILLABLE:
        out.append(f"R7: {vid}: billable is {o.get('billable')!r}, not {FLAT_BILLABLE!r}")
    if o.get("exempt") != FLAT_EXEMPT:
        out.append(f"R7: {vid}: exempt is {o.get('exempt')!r}, not the terms the counting implements {FLAT_EXEMPT}")
    ruling = str(o.get("ruling") or "")
    #  review 1 of M30: the words tied offer by offer (a set of figures let the two offers' figures be swapped, and an
    #  offer go unstated); an offer's price is whole pounds, since its ruling states it in pounds
    want = set()
    for x in offers:
        pp = x.get("price_pence")
        if x.get("id") in _OFFER_PERIOD and isinstance(pp, int) and not isinstance(pp, bool) and pp > 0:
            if pp % 100:
                out.append(f"R7: {vid}: the offer {x.get('id')!r} is {pp} pence, not whole pounds, so its ruling "
                           f"cannot state it")
            want.add((pp // 100, _OFFER_PERIOD[x["id"]]))
    said = {(int(n), per) for n, per in _POUNDS_PER.findall(ruling)}
    loose = len(_POUNDS.findall(ruling)) != len(_POUNDS_PER.findall(ruling))
    nth = {int(n) for n in _NTH.findall(ruling)}
    fm = o.get("free_months") if isinstance(o.get("free_months"), dict) else {}
    first = (fm.get("following_full_months") + 1) if isinstance(fm.get("following_full_months"), int) else None
    if not ruling.strip() or not said or said != want or loose or not nth <= {first}:
        out.append(f"R7: {vid}: the operating ruling's words ({ruling[:60]!r}) do not state each offer's figure with "
                   f"its period ({sorted(want)}) and the first billable month ({first})")
    return out


def _prices_faults(mp: Any, pinned: bool) -> List[str]:
    """W1784 - the provider's verified prices (R1 shape, R6 figures, R7 terms, R8 digest): the classes, each with its
    bands (two only when split at one prompt size; one otherwise), unread models at the dearest class by its output
    rate, a tokens-only run at the output rate, read at a source with a date and confirmed there."""
    if not isinstance(mp, dict):
        return ["R1: model_prices is not an object"]
    out: List[str] = []
    if not (str(mp.get("source") or "").strip() and _is_date(mp.get("read_on")) and mp.get("currency") == "USD"
            and mp.get("confidence") == "CONFIRMED"):
        out.append("R7: model_prices is not USD, CONFIRMED, read at a named source on a date")
    cl = mp.get("classes")
    if not (isinstance(cl, dict) and tuple(cl) == MODEL_CLASSES):
        return out + [f"R7: model_prices' classes are not {', '.join(MODEL_CLASSES)}, in that order"]
    dearest = {}
    for name, c in cl.items():
        bands = c.get("bands") if isinstance(c, dict) else None
        if not (isinstance(c, dict) and set(c) == {"described_as", "bands"} and isinstance(bands, list) and bands
                and all(isinstance(b, dict) for b in bands)):
            out.append(f"R7: model_prices: the class {name} has no described_as and bands")
            continue
        for b in bands:
            if not (isinstance(b.get("input_micro_usd"), int) and isinstance(b.get("output_micro_usd"), int)) \
                    or set(b) - {"input_micro_usd", "output_micro_usd", "prompts_up_to_tokens", "prompts_over_tokens"}:
                out.append(f"R7: model_prices: a band of {name} is not an input and an output rate (and its prompt size)")
        if len(bands) == 2:
            lo, hi = bands
            if not (set(lo) >= {"prompts_up_to_tokens"} and set(hi) >= {"prompts_over_tokens"}
                    and lo.get("prompts_up_to_tokens") == hi.get("prompts_over_tokens")):
                out.append(f"R7: model_prices: {name}'s two bands are not split at one prompt size")
        elif len(bands) != 1 or set(bands[0]) & {"prompts_up_to_tokens", "prompts_over_tokens"}:
            out.append(f"R7: model_prices: {name} has neither one band nor two split at one prompt size")
        outs = [b.get("output_micro_usd") for b in bands if isinstance(b.get("output_micro_usd"), int)]
        dearest[name] = max(outs) if outs else 0
    if dearest and mp.get("unclassed_at") != max(dearest, key=lambda k: dearest[k]):
        out.append(f"R7: model_prices: an unclassed model is priced at {mp.get('unclassed_at')!r}, not the dearest "
                   f"listed class")
    if mp.get("total_only_at") != "output":
        out.append("R7: model_prices: a run reporting only a total is not priced at the output rate (the upper bound)")
    dg = mp.get("digest")
    if not (isinstance(dg, str) and _DIGEST.match(dg)) or dg != digest(mp):
        out.append("R8: model_prices: its stored digest is not the digest of the prices as they stand")
    elif pinned and dg != PRICES_PIN:
        out.append("R8: model_prices: the prices as they stand are not the prices pinned: a reading is never edited in "
                   "place; a new one is a round that moves the pin")
    return out


def _allowance_faults(vid: Any, v: Dict[str, Any], mp: Any) -> List[str]:
    """W1784 - R7 for a version's fair-use allowance: exactly the terms economy/usage.py counts, the limit the figure
    its words state (a share of a named offer at a labelled exchange rate), counted at the prices this file holds."""
    al = v.get("allowances")
    a = al.get("external_model_work") if isinstance(al, dict) else None
    if not (isinstance(al, dict) and set(al) == {"external_model_work"} and isinstance(a, dict)):
        return [f"R7: {vid}: allowances is not one external_model_work allowance"]
    out: List[str] = []
    if set(a) != ALLOWANCE_KEYS:
        out.append(f"R7: {vid}: the allowance carries {sorted(set(a) ^ ALLOWANCE_KEYS)} beyond or short of its terms")
    if (a.get("per"), a.get("counted_at"), a.get("past_the_limit"), a.get("never_counted")) != (
            ALLOWANCE_PER, "model_prices", ALLOWANCE_PAST, ALLOWANCE_NEVER):
        out.append(f"R7: {vid}: the allowance's period, prices, past-the-limit or never-counted terms are not the "
                   f"ones the tally and the ceiling implement")
    if not (isinstance(mp, dict) and a.get("model_prices_digest") == mp.get("digest")):
        out.append(f"R7: {vid}: the allowance is not counted at the prices this file holds (their digest)")
    offers = {x.get("id"): x.get("price_pence") for x in ((v.get("operation") or {}).get("offers") or [])
              if isinstance(x, dict)}
    pp, sh, fx = offers.get(a.get("of_offer")), a.get("share"), a.get("usd_per_gbp")
    if not (isinstance(pp, int) and not isinstance(pp, bool)):
        return out + [f"R7: {vid}: the allowance names no offer of this version ({a.get('of_offer')!r})"]
    if not (isinstance(sh, str) and not isinstance(sh, _Float) and _RATE.match(sh) and Decimal(sh) > 0):
        return out + [f"R7: {vid}: the allowance's share is not a decimal string above zero and below one"]
    if not (isinstance(fx, str) and not isinstance(fx, _Float) and _FX.match(fx) and Decimal(fx) > 0):
        return out + [f"R7: {vid}: the allowance's exchange rate is not a decimal string"]
    if not str(a.get("usd_per_gbp_is") or "").startswith("ASSUMED"):
        out.append(f"R7: {vid}: the allowance's exchange rate is not labelled ASSUMED (no rate was read at a page)")
    if not str(a.get("share_is") or "").startswith("UNRULED"):           # review 1 of M34: the share is no ruling
        out.append(f"R7: {vid}: the allowance's share is not labelled UNRULED (the Owner ruled no share)")
    words, ruling = str(a.get("share_in_words") or ""), str(a.get("ruling") or "")
    said = _SHARE_WORDS.get(words)
    pct = [Decimal(x) for x in _PERCENT.findall(ruling)]
    if said != Decimal(sh) or not pct or any(x != Decimal(sh) * 100 for x in pct) or fx not in ruling:
        #  review 2 of M34: a refusal is served whole (CatalogueRefused.said(): the public generation price's 503
        #  among them), so it names no figure that, with the limit, gives the operating price (decision 2)
        out.append(f"R7: {vid}: the allowance's words (its share in words and its ruling) do not state its share and "
                   f"its exchange rate")
    want = int((Decimal(pp) * Decimal(sh) * Decimal(fx) * 10000).to_integral_value(rounding=ROUND_HALF_UP))
    if a.get("limit_micro_usd") != want:
        out.append(f"R7: {vid}: the allowance's limit is not its offer's price x its share x its exchange rate, in "
                   f"micro-units of a US dollar (rounded half up)")
    return out


_lock = threading.Lock()
_cache: Dict[Tuple[str, bool, tuple], Any] = {}


def load(path: Optional[Path] = None) -> Dict[str, Any]:
    """The catalogue, validated and expanded; raises CatalogueRefused with every reason when it fails. Read again
    whenever the file changes (its path, size and modification time), and never written."""
    p = Path(path or PATH)
    from agentic_core.config import file_identity
    try:
        is_now = file_identity(p)                # G193 (FU-3570): through a descriptor, so Windows sees an edit too
    except OSError as e:
        raise CatalogueRefused([f"the file could not be read ({type(e).__name__})"]) from None
    pinned = _is_tracked(p)                      # W1782: the pins are part of what was checked, so part of the key
    #  review 2 of M30: the file's inode and change time are in the key too: a file replaced with one of the same size
    #  and modification time (a copy that keeps times, a rename over it) served the figures read before
    key = (str(p), pinned, is_now)
    with _lock:
        hit = _cache.get(key)
    if hit is None:
        try:
            doc = _parse(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            hit = CatalogueRefused([f"the file is not readable JSON ({type(e).__name__})"])
        else:
            reasons = validate(doc, pins=PINS if pinned else None)
            if reasons:
                hit = CatalogueRefused(reasons)
            else:
                from agentic_core.economy.not_for_sale import EXCLUSIONS
                hit = {**doc, "expanded": {"domains": list(_domains()),
                                           "not_for_sale": [str(x["id"]) for x in EXCLUSIONS]}}
        with _lock:
            _cache.clear()
            _cache[key] = hit
    if isinstance(hit, CatalogueRefused):
        raise CatalogueRefused(hit.reasons)
    return copy.deepcopy(hit)


def _is_tracked(p: Path) -> bool:
    """Whether a path is the tracked catalogue (the pins are checked for it; a test catalogue in tmp is not pinned)."""
    try:
        return p.resolve() == Path(TRACKED).resolve()
    except OSError:
        return True                              # a path that cannot be resolved is checked as the tracked one


def conditions_before_any_charge(path: Optional[Path] = None) -> Dict[str, Any]:
    """The conditions the generation price names (read from its module) and the five gates, as the file quotes them."""
    cat = load(path)
    from agentic_core.economy.generation_price import CONDITIONS
    return {"generation": list(CONDITIONS), "gates": list(cat["conditions_before_any_charge"]["gates"])}


def version(vid: str, path: Optional[Path] = None) -> Dict[str, Any]:
    for v in load(path)["versions"]:
        if v["id"] == vid:
            return v
    raise KeyError(f"the price catalogue holds no version {vid!r}")


def _day(at: Any) -> str:
    if at is None:
        return datetime.now(timezone.utc).date().isoformat()
    if isinstance(at, datetime):
        return (at.astimezone(timezone.utc) if at.tzinfo else at).date().isoformat()
    if isinstance(at, date):
        return at.isoformat()
    #  review 2 of M30: a time is read as the UTC day it falls on (an offset's local date was read), and a day is a
    #  day as written (YYYY-MM-DD) or refused, never compared as text it is not
    s = str(at)
    if len(s) > 10:
        return _instant(s)[:10]
    if not _is_day(s):
        raise CatalogueRefused([f"the day {s[:40]!r} could not be read as a day (YYYY-MM-DD)"])
    return s


def operative_for_new_entity(at: Any = None, path: Optional[Path] = None) -> Dict[str, Any]:
    """The version a new entity would be made under at `at` (a UTC day; now when omitted): an operative version in
    effect that day and not closed to new entities, the latest in effect. Refused when there is none."""
    day = _day(at)
    open_ = [v for v in load(path)["versions"] if v["status"] == "operative" and v["effective_from"] <= day
             and (v.get("closed_to_new_entities_from") is None or day < v["closed_to_new_entities_from"])]
    if not open_:
        raise CatalogueRefused([f"no version is open to a new entity on {day}"])
    return max(open_, key=lambda v: v["effective_from"])


class TermsUnknown(CatalogueRefused):
    """An entity's terms could not be read (its roster record or its choices could not be read whole, or the version
    its record names is not in the catalogue): nothing is priced on a guess."""

    def said(self) -> str:
        return "This entity's price terms could not be read, so nothing is priced from them: " + "; ".join(self.reasons)


def _instant(at: Any) -> str:
    """A UTC instant as YYYY-MM-DDTHH:MM:SSZ (now when omitted); a date reads as its first instant."""
    if at is None:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(at, datetime):
        return (at.astimezone(timezone.utc) if at.tzinfo else at).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(at, date):
        return at.isoformat() + "T00:00:00Z"
    s = str(at)
    if len(s) <= 10:
        #  review 2 of M30: a day as written (YYYY-MM-DD), else refused: "2027-2-1" compared as text put October's
        #  choices in force in February
        if not _is_day(s):
            raise TermsUnknown([f"the day {s[:40]!r} could not be read as a day (YYYY-MM-DD)"])
        return s + "T00:00:00Z"
    #  review 1 of M30: a time with an offset is read as the UTC instant it names (compared as text, 00:30+01:00 on 1
    #  February put a choice of that month in force half an hour before February began in UTC)
    try:
        t = datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
    except ValueError:
        raise TermsUnknown([f"the instant {s[:40]!r} could not be read as a time"]) from None
    return (t.astimezone(timezone.utc) if t.tzinfo else t).strftime("%Y-%m-%dT%H:%M:%SZ")


def unrecorded_said(path: Optional[Path] = None) -> str:
    """What a record made before records named their version is read as: "UNRECORDED, read as <version>"."""
    return f"UNRECORDED, read as {load(path)['unrecorded_reads_as']}"


UNRECORDED_WHY = ("this record was made before a record named the price version it was made under (W1782); every "
                  "cycle since W1124 applied that version's fee to every registered entity, so it is read as that "
                  "version. It is read so, never written back")


def born_under(at: Any = None, path: Optional[Path] = None) -> Dict[str, Any]:
    """The stamp a new registration carries: the version open to a new entity at that instant, its digest, the
    instant. Raises CatalogueRefused when the file is refused or no version is open (register() then records that)."""
    when = _instant(at)
    v = operative_for_new_entity(when, path)
    return {"version": v["id"], "digest": v["digest"], "at": when}


def _roster_record(vsb_id: Any) -> Optional[Dict[str, Any]]:
    from agentic_core.economy import living_vsbs as _lv
    try:
        rec = _lv._load().get(str(vsb_id))
    except Exception as e:                       # noqa: BLE001 - said, never read as "no record"
        raise TermsUnknown([f"the living roster could not be read whole ({type(e).__name__})"]) from None
    return rec if isinstance(rec, dict) else None


def terms_of(entity: Any = None, at: Any = None, path: Optional[Path] = None) -> Dict[str, Any]:
    """The terms an entity's prices are read under at `at` (now when omitted), and how that is known: {version,
    digest, source, says, basis}. `entity` is a roster record or an entity's id (read from the roster); None is no
    entity (the version unrecorded records read as, read without the roster). Sources, in order:
    - "choice": the owner's latest recorded choice whose month has begun (price_choices.py, W1783);
    - "born_under": the version the record names (stamped at registration, W1782);
    - "born_under_not_read": the record says the catalogue could not be read at registration: read as the version
      open to a new entity on its registration day, which the record never claimed;
    - "unrecorded": no record names a version: UNRECORDED, read as unrecorded_reads_as, with UNRECORDED_WHY.
    Nothing is written. Raises CatalogueRefused when the file is refused, TermsUnknown when the entity's records
    cannot be read whole or name a version the catalogue does not hold."""
    cat = load(path)
    by_id = {v["id"]: v for v in cat["versions"]}
    when = _instant(at)

    def answer(vid: str, source: str, says: str, basis: str) -> Dict[str, Any]:
        if vid not in by_id:
            raise TermsUnknown([f"the version {vid!r} this entity's record names is not in the price catalogue"])
        return {"version": vid, "digest": by_id[vid]["digest"], "source": source, "says": says, "basis": basis}
    rec = entity if isinstance(entity, dict) else (_roster_record(entity) if entity not in (None, "") else None)
    vsb_id = (rec or {}).get("vsb_id") if isinstance(entity, dict) else entity
    if vsb_id not in (None, ""):
        from agentic_core.economy import price_choices as _ch
        try:
            chosen = _ch.in_force(str(vsb_id), when)
        except Exception as e:                   # noqa: BLE001 - said, never read as "no choice"
            raise TermsUnknown([f"the entity's recorded choices of terms could not be read whole ({type(e).__name__})"]) \
                from None
        if chosen:
            return answer(chosen["version"], "choice", f"chosen by its owner, in force from {chosen['effective_from']}",
                          f"its owner's choice recorded at {chosen['at']} (request {chosen['request_id']}), in force from "
                          f"the first instant of the next UTC month ({chosen['effective_from']})")
    bu = (rec or {}).get("born_under")
    if isinstance(rec, dict) and "born_under" in rec and not isinstance(bu, dict):
        #  review 1 of M30: a record that carries a born_under which is not a stamp is not the old shape (no born_under
        #  at all): it is not read as UNRECORDED, read as v1, which the record never said
        raise TermsUnknown([f"this entity's record carries a born_under that is not a stamp ({type(bu).__name__})"])
    if isinstance(bu, dict) and bu.get("kept_terms_unread"):
        #  W1786: the terms kept when the entity left the roster could not be read when it came back: not read as the
        #  version open that day, which would move an entity made under v1 to model C on a guess
        raise TermsUnknown(["the terms this entity was made under, kept when it left the roster, could not be read "
                            "when it was registered again"])
    if isinstance(bu, dict) and bu.get("version"):
        return answer(str(bu["version"]), "born_under", f"made under {bu['version']}",
                      f"the version open to a new entity when it was registered ({bu.get('at')}), recorded then")
    if isinstance(bu, dict) and (bu.get("version") is not None or "basis" not in bu):
        #  review 2 of M30: a dict that is neither a stamp nor register()'s "could not be read" record ({} or a version
        #  of "") is not read as the version open that day, which the record never said
        raise TermsUnknown(["this entity's record carries a born_under that is neither a stamp nor the record of a "
                            "catalogue unread at registration"])
    if isinstance(bu, dict):
        day = str((rec or {}).get("registered_at") or bu.get("at") or when)[:10]
        v = operative_for_new_entity(day, path)
        return answer(v["id"], "born_under_not_read", f"read as {v['id']}, the version open to a new entity on {day}",
                      f"its record says the catalogue could not be read when it was registered ({bu.get('basis')}); it is "
                      f"read as the version open to a new entity that day, which the record never claimed")
    return answer(cat["unrecorded_reads_as"], "unrecorded", f"UNRECORDED, read as {cat['unrecorded_reads_as']}",
                  UNRECORDED_WHY)


def terms_for_entity(vsb_id: Any = None, path: Optional[Path] = None, at: Any = None) -> Dict[str, Any]:
    """The version an entity's prices are read under (terms_of; W1782): its owner's choice in force, else the version
    its record was made under, else the version unrecorded records read as. No entity (None) reads as that version
    without reading the roster, as the names older code reads at import do."""
    t = terms_of(vsb_id, at, path)
    return version(t["version"], path)


def ruled(*keys: str) -> Any:
    """One figure or text of the version unrecorded records read as, for the names older code reads at import; None,
    logged, when the file is refused (the paths that compute read it again on each call and refuse then)."""
    try:
        obj: Any = terms_for_entity()
        for k in keys:
            obj = obj[k]
        return obj
    except (CatalogueRefused, KeyError, TypeError) as e:
        logger.error("price catalogue: %s could not be read (%s)", ".".join(keys), e)
        return None


def rate_of(text: Any) -> Optional[float]:
    """A decimal-string rate as the float the virtual WST arithmetic multiplies by (W1124's, kept as built)."""
    if text is None:
        return None
    try:
        return float(Decimal(str(text)))
    except InvalidOperation:
        return None


def pounds_of(pence: Any) -> Any:
    """Whole pence as pounds: an int when the pence are whole pounds, else a Decimal; never a float."""
    if pence is None or isinstance(pence, bool) or not isinstance(pence, int):
        return None
    return pence // 100 if pence % 100 == 0 else Decimal(pence).scaleb(-2)


# ── W1784 (merged round M34, P5.2): the provider's prices by class, and a version's allowance ─────────────────────────
def model_prices(path: Optional[Path] = None) -> Dict[str, Any]:
    """The provider's verified prices by class (validated with the file; CatalogueRefused when it is refused)."""
    return load(path)["model_prices"]


def allowance(version_obj: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """A version's fair-use allowance for external model work, or None when the version carries none (v1)."""
    al = version_obj.get("allowances") if isinstance(version_obj, dict) else None
    return al.get("external_model_work") if isinstance(al, dict) else None


def price_run(model_class: Optional[str], tokens: int, prices: Dict[str, Any]) -> Dict[str, Any]:
    """One external run's cost in whole micro-units of a US dollar, at the verified prices `prices` holds, and how it
    was priced. A class the prices do not list (no model is classed: the catalogue names none) is priced at the dearest
    listed class; a run reporting one tokens total, at the output rate; a class split at a prompt size, at its larger
    prompts' band whenever the total exceeds the smaller band's prompt size. Each is an upper bound and says so. Decimal, rounded up to a
    whole micro-unit (ROUND_CEILING), so the figure is never below what the prices give; never a float."""
    if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
        raise ValueError("a run's tokens are a whole count of at least zero")
    said = [prices["total_only_why"]]
    cls = model_class if model_class in prices["classes"] else prices["unclassed_at"]
    if cls != model_class:
        said.insert(0, prices["unclassed_why"])
    bands = prices["classes"][cls]["bands"]
    band = bands[0]
    if len(bands) == 2:
        band = bands[0] if tokens <= bands[0]["prompts_up_to_tokens"] else bands[1]
        said.append(prices.get("smaller_band_when") or "a total above the smaller band's prompt size is priced at "
                                                       "the larger prompts' band: an upper bound")
    rate = band[prices["total_only_at"] + "_micro_usd"]
    micro = int((Decimal(tokens) * Decimal(rate) / Decimal(1000000)).to_integral_value(rounding=ROUND_CEILING))
    return {"model_class": cls, "micro_usd": micro, "rate_micro_usd_per_million": rate, "upper_bound": True,
            "priced_at": prices["digest"], "basis": "; ".join(said)}


# ── W1786 (merged round M38): the rollback drill's later version ─────────────────────────────────────────────────────
def with_later_version(doc: Dict[str, Any], restating: str, new_id: str, effective_from: str,
                       why: str) -> Dict[str, Any]:
    """A copy of the catalogue `doc` with one version added after the others: `new_id`, restating the terms of
    `restating` (its generation, operation, entity fee, deliverable pricing and tax, as they stand), operative from
    `effective_from` for new entities, with a ruling saying why, and its own digest. The rollback a later round would
    make, and the drill W1786's guard runs on a test copy: every earlier version is left as it is (its digest
    unchanged), so no record made under one is repriced; nothing is written here. Raises ValueError when the source
    version is not there, the id is taken, or the day is not a day after every earlier version's effective date."""
    out = copy.deepcopy(dict(doc))
    vs = out.get("versions") or []
    src = next((v for v in vs if isinstance(v, dict) and v.get("id") == restating), None)
    if src is None or any(isinstance(v, dict) and v.get("id") == new_id for v in vs):
        raise ValueError("the version to restate is not in the catalogue, or the new id is taken")
    if not _is_day(str(effective_from)) or any(isinstance(v, dict) and _is_date(v.get("effective_from"))
                                               and v["effective_from"] >= effective_from for v in vs):
        raise ValueError("a later version takes effect after every earlier one")
    later = {"id": new_id, "status": "operative", "ruled_by": src.get("ruled_by"),
             "provenance": f"restates {restating}'s terms, operative for new entities from {effective_from}",
             "effective_from": effective_from, "closed_to_new_entities_from": None,
             "rulings": [{"on": effective_from, "item": "rollback", "says": str(why)}],
             **{b: copy.deepcopy(src[b]) for b in TERM_BLOCKS if b in src}}
    later["digest"] = digest(later)
    out["versions"] = list(vs) + [later]
    return out
