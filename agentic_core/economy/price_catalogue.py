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
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

PATH = Path(__file__).resolve().with_name("price_catalogue.json")
SCHEMA = "workstation.price_catalogue/1"
TOP_KEYS = ("schema", "about", "currency", "free_always", "not_for_sale", "conditions_before_any_charge",
            "unrecorded_reads_as", "versions")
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
    "R6": "every GBP figure is integer pence and every rate a decimal string; no float anywhere in the file",
    "R7": "each version's modes are known ones, each mode with exactly the figures it needs; a held version has none",
    "R8": "each version's digest is the sha256 of its canonical JSON without the digest",
}
#  R7: what each mode may carry (review 1 of M26: "exactly the figures it needs", so a figure no path reads is
#  refused rather than carried). A flat operating fee's shape is W1783's to set, so it is not closed here.
_KEYS = {
    "generation": {"once": {"mode", "price_pence", "ruled_on", "waived_for", "credit"}, "free": {"mode"}},
    "operation": {"none": {"mode"}},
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
                   "conditions_before_any_charge": {"generation", "gates", "gates_ruled"}}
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
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s*cent)", re.IGNORECASE)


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


def validate(doc: Any) -> List[str]:
    """Every failure of the eight rules (RULES), each tagged with its rule; [] when the file holds."""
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
        if st != "held":
            rl = v.get("rulings")
            if not (isinstance(rl, list) and rl and all(isinstance(r, dict) and _is_date(r.get("on"))
                                                         and str(r.get("says") or "").strip() for r in rl)):
                out.append(f"R5: {vid}: its rulings are not a list, each with a date and what it says")
    operative = [v.get("id") for v in vs if v.get("status") == "operative"]
    if not operative:
        out.append("R5: no version is operative")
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
                and not key.endswith("_pence"):
            out.append(f"R6: {path} is a number ({val}) outside a figure in pence; a version's figures are pence")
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
        elif o["mode"] == "flat_per_entity" and not (isinstance(o.get("offers"), list) and o["offers"]):
            out.append(f"R7: {vid}: a flat operating fee names no offers")
        if t.get("vat") != "not_determined" or not str(t.get("reason") or "").strip():
            out.append(f"R7: {vid}: tax is not vat not_determined with its reason")
    #  R8 the digests
    for v in vs:
        dg = v.get("digest")
        if not (isinstance(dg, str) and _DIGEST.match(dg)):
            out.append(f"R8: {v.get('id')}: no sha256 digest")
        elif dg != digest(v):
            out.append(f"R8: {v.get('id')}: the digest stored ({dg[:19]}...) is not the digest of the version as it "
                       f"stands ({digest(v)[:19]}...): a figure was changed in place")
    return out


_lock = threading.Lock()
_cache: Dict[Tuple[str, int, int], Any] = {}


def load(path: Optional[Path] = None) -> Dict[str, Any]:
    """The catalogue, validated and expanded; raises CatalogueRefused with every reason when it fails. Read again
    whenever the file changes (its path, size and modification time), and never written."""
    p = Path(path or PATH)
    try:
        st = p.stat()
    except OSError as e:
        raise CatalogueRefused([f"the file could not be read ({type(e).__name__})"]) from None
    key = (str(p), st.st_mtime_ns, st.st_size)
    with _lock:
        hit = _cache.get(key)
    if hit is None:
        try:
            doc = _parse(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            hit = CatalogueRefused([f"the file is not readable JSON ({type(e).__name__})"])
        else:
            reasons = validate(doc)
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
    return str(at)[:10]


def operative_for_new_entity(at: Any = None, path: Optional[Path] = None) -> Dict[str, Any]:
    """The version a new entity would be made under at `at` (a UTC day; now when omitted): an operative version in
    effect that day and not closed to new entities, the latest in effect. Refused when there is none."""
    day = _day(at)
    open_ = [v for v in load(path)["versions"] if v["status"] == "operative" and v["effective_from"] <= day
             and (v.get("closed_to_new_entities_from") is None or day < v["closed_to_new_entities_from"])]
    if not open_:
        raise CatalogueRefused([f"no version is open to a new entity on {day}"])
    return max(open_, key=lambda v: v["effective_from"])


def terms_for_entity(vsb_id: Any = None, path: Optional[Path] = None) -> Dict[str, Any]:
    """The version an entity's prices are read under. No record names its version yet (a later round's), so every
    entity reads as the version the file names in unrecorded_reads_as."""
    cat = load(path)
    return next(v for v in cat["versions"] if v["id"] == cat["unrecorded_reads_as"])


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
