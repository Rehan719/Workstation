"""W2305 (merged round SC03, P10.6 clauses 1-5) - THE ADAPTER CONTRACT for scholarly providers, the join across them, and
the one way an adapter's records reach the evidence store (W2302).

Every adapter (crossref.py, europepmc.py; SC12's providers copy this contract) is a module with a DECLARED dict (the
keys in CONTRACT_KEYS: what the provider offers, as it describes it, and this platform's figures for it, read from
docs/SCHOLARLY_PROVIDERS.json) and the functions Adapter names. Each sends only through agentic_core/science/egress.py
(request), so the setting, the Owner's decision, the terms row, the hold, the data class, the rates, the circuit and the
size cap hold for every call. An adapter answers a SEARCH as one of:
  {"state": "searched", "said": "searched; nothing matched" | "searched; N found ...", "records": [...]}
  {"state": "not_searched", "said": "not searched: <the gate's sentence>", "kind": one of ERRORS, "records": []}
A RECORD is {"source": a SOURCE in the evidence store's shape (every field {value, said_by}, dates by kind, rights and
status each with said_by), "abstract": {value, said_by, raw_sha256} or None, "licence": {value, said_by} or None,
"notices": [...], "relations": [...]}. An abstract arrives as markup (JATS, HTML): it is reduced to plain text here
(tags taken out, entities read, spaces folded) and the digest of what was received is kept beside it; no markup reaches a
page from here. Whether an abstract may be KEPT is the operating row's abstract_may_be_stored (into the record's rights,
which the evidence store obeys); it may still be shown to the person who asked.

THE JOIN (join): records whose normalised DOIs are equal become one SOURCE with both providers' ids and fields, each
field keeping who said it (the first provider's where both say one, the other's where only it does); a record with a
PMID and no DOI joins another only by the same PMID; NEVER BY TITLE (two works with near-equal titles and different DOIs
stay two: W2306 marks a possible duplicate, never merges one).

keep(user, vsb_id, record, raw) writes a record into the caller's evidence store (origin "provider"), by the account's id
(agentic_core/auth/owner_ids.py), and its abstract as a span whose text the store keeps only where the rights allow.

REVIEW 2 (records and what is shown, 2026-12-06): (1) what may be KEPT is tied to the terms row as well as the operating
row and the licence: keep() sets abstract_may_be_stored and full_text_may_be_stored true only where egress.may_keep says
so for the provider that said the rights and the provider that said the abstract (as shipped: never), whatever the record
it is given says; (2) a status a kept record already holds is never made better by a later retrieval that does not know
the notice (a retraction Crossref gave stays when Europe PMC later says none_known: the worst said stays, with its
sayer); (3) plain() takes out only what is shaped as markup, so "p<0.05 and q>1" in an abstract survives as text, and
every other field a page may show (type, language, a licence address, an id, a date, a relation's kind) is plain text of
a checked shape or nothing; (4) PMIDs join two records only where their DOIs do not differ; (5) a search stopped by a
refusal after its first page says so, never that the page cap stopped it.

G33 (merged round; W2322, P10.17 clause 1): the SECOND PROVIDER SET (openalex.py, ncbi.py, arxiv.py, ctgov.py) keeps
this contract but sends NOTHING: each answers only from the Owner's recorded held copy (held.py), never through the
egress gate, and keep() keeps a held record's abstract only as that provider's own terms row allows (held.may_keep)."""
from __future__ import annotations

import copy
import hashlib
import html
import re
import unicodedata
from typing import Any, Dict, List, Optional, Protocol

CONTRACT_KEYS = ("provider", "operations", "disciplines", "query_syntax", "pagination", "metadata_fields",
                 "abstract_availability", "full_text_availability", "citations_offered", "corrections_offered", "auth",
                 "rate_limits", "licence_notes", "availability", "errors", "documentation_read")
ERRORS = ("unavailable", "refused", "rate_limited", "malformed", "empty")
NOTHING_MATCHED = "searched; nothing matched"
MAX_PAGES = 3                      # a search reads at most this many pages, and says so when more were offered
NOTICE_KINDS = ("retraction", "correction", "expression_of_concern", "other")
STATUS_FOR = {"retraction": "retracted", "expression_of_concern": "expression_of_concern", "correction": "corrected"}
#  the worst first: a retraction is said over a concern, a concern over a correction
STATUS_ORDER = ("retracted", "expression_of_concern", "corrected", "none_known", "not_checked")


class Adapter(Protocol):
    DECLARED: Dict[str, Any]

    def search(self, plan: Dict[str, Any], *, user: Any = None, principal: Any = None,
               priority: str = "interactive") -> Dict[str, Any]: ...


def declared_ok(declared: Dict[str, Any]) -> List[str]:
    """What a DECLARED dict lacks of the contract (empty when whole)."""
    return [k for k in CONTRACT_KEYS if k not in declared] + [k for k in declared if k not in CONTRACT_KEYS]


def availability(provider: str) -> Dict[str, Any]:
    from agentic_core.science import egress
    ok, why = egress.admitted(provider)
    return {"admitted": ok, "why": why}


#  review 2: what is shaped as markup - a tag (a letter or "/" right after "<"), a comment, a declaration or a processing
#  instruction - and nothing else: "p<0.05 and q>1" or "a < b" in an abstract is text and stays
_TAG = re.compile(r"(?s)<!--.*?(?:-->|$)|<[!?][^<>]*>|</?[A-Za-z][^<>]*>")


def plain(markup: Any, limit: int = 20000) -> Optional[str]:
    """Markup reduced to text: tags (JATS, HTML, a script's included) taken out with their script or style body, entities
    read, spaces folded. None for nothing."""
    if not isinstance(markup, str) or not markup.strip():
        return None
    t = re.sub(r"(?is)<\s*(script|style)\b.*?<\s*/\s*\1\s*>", " ", markup)
    t = _TAG.sub(" ", t)
    t = html.unescape(t)
    t = re.sub(r"(?is)<\s*(script|style)\b.*?<\s*/\s*\1\s*>", " ", t)
    t = _TAG.sub(" ", t)                             # markup that was escaped once is taken out after reading it
    t = "".join(c for c in t if unicodedata.category(c) not in ("Cc", "Cf") or c in "\n\t")
    t = re.sub(r"\s+", " ", unicodedata.normalize("NFC", t)).strip()
    return t[:limit] or None


def said(value: Any, by: str) -> Optional[Dict[str, Any]]:
    return None if value in (None, "", []) else {"value": value, "said_by": by}


def word(value: Any, limit: int = 64) -> Optional[str]:
    """A short provider word (a type, a language) as plain text, or None (review 2)."""
    t = plain(value) if isinstance(value, str) else None
    return t[:limit] if t else None


_LINK = re.compile(r"https?://[A-Za-z0-9.-]{1,253}(?::[0-9]{1,5})?(?:/[A-Za-z0-9._~!$&'()*+,;=:@%/?#-]*)?")


def link(value: Any) -> Optional[str]:
    """A licence's address as a page may show it: http or https, plain ASCII, no quote, angle bracket or space; else
    None (review 2: never a javascript: or data: address)."""
    s = value.strip() if isinstance(value, str) else ""
    return s if len(s) <= 500 and _LINK.fullmatch(s) else None


def day(value: Any) -> Optional[str]:
    """A date as a provider gives one, kept only in the shapes YYYY, YYYY-MM, YYYY-MM-DD (with a time, Z) (review 2)."""
    s = value if isinstance(value, str) else ""
    return s if re.fullmatch(r"[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}:[0-9]{2}Z?)?)?)?", s) else None


PROVIDER_ROWS = {"crossref": "retrieval_crossref", "europepmc": "retrieval_europe_pmc"}


#  G152 (FU-3013) - SHOWN AND NOT KEPT. The words Europe PMC's row quotes on keeping metadata are its operator's general
#  terms, which do not name Europe PMC, so its row does not list "metadata" in permits_keeping: a record it said any part
#  of is shown to the person who asked, credited, and written nowhere (keep refuses it).
CREDIT = {"crossref": "Crossref", "europepmc": "Europe PMC"}
NOT_KEPT_SAID = ("shown and not kept: this platform holds no permission to keep {who}'s metadata (the question is open, "
                 "docs/SOURCES.json)")


class NotKept(ValueError):
    """A record not written: a provider that said part of it does not permit its metadata to be kept here."""


def sayers(record: Dict[str, Any]) -> set:
    """Every fetched provider (PROVIDER_ROWS) that said any part of a record."""
    out: set = set()

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            if isinstance(x.get("said_by"), str):
                out.add(x["said_by"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(record)
    src = (record.get("source") or {}) if isinstance(record, dict) else {}
    out |= set(str(src.get("provider") or "").split("+")) | set((src.get("ids") or {}).get("provider_ids") or {})
    return out & set(PROVIDER_ROWS)


def not_keepable(record: Dict[str, Any], _asked: Optional[Dict[str, bool]] = None) -> List[str]:
    """The providers that said part of this record and whose metadata may not be kept (empty: it may be kept)."""
    from agentic_core.science import egress
    asked = {} if _asked is None else _asked
    for s in sayers(record):
        if s not in asked:
            asked[s] = egress.metadata_may_be_kept(PROVIDER_ROWS[s])
    return sorted(s for s in sayers(record) if not asked[s])


def shown_only(record: Dict[str, Any], who: List[str]) -> Dict[str, Any]:
    """What a page shows of a record that is not kept: its bibliographic result with its credit, never an abstract."""
    src = record.get("source") or {}

    def val(f):
        x = src.get(f)
        return x.get("value") if isinstance(x, dict) else None
    names = " and ".join(CREDIT.get(w, w) for w in who)
    ids = src.get("ids") or {}
    dates = {k: d.get("value") for k, d in (src.get("dates") or {}).items() if isinstance(d, dict)}
    st = src.get("status") or {}
    return {"title": val("title"), "authors": val("authors"), "venue": val("venue"), "type": val("type"), "dates": dates,
            "ids": {k: ids[k] for k in ("doi", "pmid", "pmcid") if ids.get(k)},
            "licence": (record.get("licence") or {}).get("value"),
            "status": {"state": st.get("state"), "notice_id": st.get("notice_id"), "said_by": st.get("said_by")},
            "credit": f"from {names}", "kept": False, "said": NOT_KEPT_SAID.format(who=names)}


def ascii_doi(raw: Any) -> Optional[str]:
    """A provider's DOI normalised (the evidence store's rule), or None for none or one carrying a character that is not
    plain ASCII (a look-alike letter is never taken as a DOI's)."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = unicodedata.normalize("NFC", raw)
    if not s.isascii():
        return None
    from agentic_core.science.evidence import Refused, normalise_doi
    try:
        return normalise_doi(s)
    except Refused:
        return None


def digest(text: Any) -> Optional[str]:
    return hashlib.sha256(text.encode("utf-8")).hexdigest() if isinstance(text, str) else None


def status_from(notices: List[Dict[str, Any]], by: str, at: str, checked: bool) -> Dict[str, Any]:
    """A source's status from the notices a provider gave: the worst said, with the notice; none_known where the provider
    was asked and gave none; not_checked where it was not asked."""
    states = [(STATUS_FOR[n["kind"]], n) for n in notices if n.get("kind") in STATUS_FOR]
    if states:
        state, n = min(states, key=lambda s: STATUS_ORDER.index(s[0]))
        return {"state": state, "notice_id": n.get("notice_doi") or n.get("notice_id"), "said_by": by,
                "checked_at": at}
    if checked:
        return {"state": "none_known", "notice_id": None, "said_by": by, "checked_at": at}
    return {"state": "not_checked", "notice_id": None, "said_by": None, "checked_at": None}


def searched(records: List[Dict[str, Any]], total: Any, pages_read: int, more: bool) -> Dict[str, Any]:
    if not records:
        return {"state": "searched", "said": NOTHING_MATCHED, "records": [], "total_offered": total}
    s = f"searched; {len(records)} found"
    if more:
        s += f" (the provider offered more; this search reads at most {MAX_PAGES} pages, so the rest were not read)"
    return {"state": "searched", "said": s, "records": records, "total_offered": total, "pages_read": pages_read}


def stopped(records: List[Dict[str, Any]], total: Any, pages_read: int, why: str) -> Dict[str, Any]:
    """A search whose later page was refused or failed: what was read, and why reading stopped (review 2: never said as
    the page cap)."""
    out = searched(records, total, pages_read, False)
    out["said"] = (f"searched; {len(records)} found before reading stopped ({why})" if records
                   else f"searched; nothing read before reading stopped ({why})")
    out["stopped"] = why
    return out


def not_searched(answer: Dict[str, Any]) -> Dict[str, Any]:
    kind = answer.get("kind") if answer.get("kind") in ERRORS else "unavailable"
    return {"state": "not_searched", "said": f"not searched: {answer.get('said')}", "kind": kind, "records": []}


# ── the join ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _key(rec: Dict[str, Any]) -> Optional[tuple]:
    ids = (rec.get("source") or {}).get("ids") or {}
    if ids.get("doi"):
        return ("doi", ids["doi"])
    if ids.get("pmid"):
        return ("pmid", ids["pmid"])
    return None


def _merge(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(a)
    sa, sb = out["source"], b["source"]
    ia, ib = sa["ids"], sb.get("ids") or {}
    for k in ("doi", "pmid", "pmcid", "arxiv"):
        ia[k] = ia.get(k) or ib.get(k)
    ia["provider_ids"] = dict(sorted({**(ib.get("provider_ids") or {}), **(ia.get("provider_ids") or {})}.items()))
    for f in ("title", "venue", "publisher", "type", "language", "authors"):
        if sa.get(f) is None and sb.get(f) is not None:
            sa[f] = copy.deepcopy(sb[f])
    for kind, d in (sb.get("dates") or {}).items():
        sa.setdefault("dates", {}).setdefault(kind, copy.deepcopy(d))
    ra, rb = sa.get("rights") or {}, sb.get("rights") or {}
    if rb.get("oa_status") is not None and ra.get("oa_status") is None:
        sa["rights"] = copy.deepcopy(rb)           # the open-access provider's rights, with its said_by
        if ra.get("licence_url") and not sa["rights"].get("licence_url"):
            sa["rights"]["licence_url"] = ra["licence_url"]
    st = [s for s in (sa.get("status"), sb.get("status")) if isinstance(s, dict)]
    if st:
        sa["status"] = copy.deepcopy(min(st, key=lambda s: STATUS_ORDER.index(s.get("state", "not_checked"))))
    sa["provider"] = "+".join(sorted(set(str(sa.get("provider", "")).split("+")) | set(str(sb.get("provider", "")).split("+"))))
    out["abstract"] = out.get("abstract") or copy.deepcopy(b.get("abstract"))
    out["licence"] = out.get("licence") or copy.deepcopy(b.get("licence"))
    out["notices"] = out.get("notices", []) + [n for n in b.get("notices", []) if n not in out.get("notices", [])]
    out["relations"] = out.get("relations", []) + [r for r in b.get("relations", []) if r not in out.get("relations", [])]
    return out


def join(*lists: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """One SOURCE per work across the providers' lists: by normalised DOI, else by PMID; never by title."""
    out: List[Dict[str, Any]] = []
    by: Dict[tuple, int] = {}
    for recs in lists:
        for rec in recs:
            ids = (rec.get("source") or {}).get("ids") or {}
            hit = None
            for k in (("doi", ids.get("doi")), ("pmid", ids.get("pmid"))):
                if k[1] and k in by:
                    other = out[by[k]]["source"]["ids"].get("doi")
                    if k[0] == "pmid" and ids.get("doi") and other and other != ids.get("doi"):
                        continue                    # review 2: a shared PMID never joins two different DOIs
                    hit = by[k]
                    break
            if hit is None:
                out.append(copy.deepcopy(rec))
                hit = len(out) - 1
            else:
                out[hit] = _merge(out[hit], rec)
            m = out[hit]["source"]["ids"]
            for k in (("doi", m.get("doi")), ("pmid", m.get("pmid"))):
                if k[1]:
                    by.setdefault(k, hit)
    return out


# ── into the evidence store ───────────────────────────────────────────────────────────────────────────────────────
def keep(user: Any, vsb_id: Optional[str], record: Dict[str, Any], raw: Optional[bytes] = None) -> Dict[str, Any]:
    """The record into the caller's own evidence store (origin provider), by the account's id; its abstract as a span
    whose text is kept only where the rights allow. Answers the stored source."""
    from agentic_core.auth import core, owner_ids
    from agentic_core.science import egress, evidence
    who = not_keepable(record)
    if who:                                         # G152 (FU-3013): refused before anything is written
        raise NotKept(NOT_KEPT_SAID.format(who=" and ".join(CREDIT.get(w, w) for w in who)))
    owner = owner_ids.account_id_of(user) if core.auth_enabled() else None
    source = copy.deepcopy(record["source"])
    ab = record.get("abstract")
    #  review 2 (1): kept only where the terms row allows it too, for each provider whose words would be kept
    rights = source.get("rights")
    from agentic_core.science.providers import held as _held2322
    sayer_r = str((rights or {}).get("said_by") or "") if isinstance(rights, dict) else ""
    sayer_a = str((ab or {}).get("said_by") or sayer_r)
    if isinstance(rights, dict) and (sayer_r in _held2322.SAYERS or sayer_a in _held2322.SAYERS):
        #  G33 (W2322): a HELD provider's record is kept as its own terms row allows (held.may_keep: a row read and
        #  current that lists it), for the provider that said the rights and the one that said the abstract; a
        #  record said by a held provider and a fetched one keeps only what both allow
        def _held_may(sayer: str, what: str) -> bool:
            if sayer in _held2322.SAYERS:
                return _held2322.may_keep(_held2322.SAYERS[sayer], what)
            row = PROVIDER_ROWS.get(sayer)
            return bool(row and egress.may_keep(row, what))
        rights["abstract_may_be_stored"] = bool(rights.get("abstract_may_be_stored") is True
                                                and _held_may(sayer_r, "abstract") and _held_may(sayer_a, "abstract"))
        rights["full_text_may_be_stored"] = bool(rights.get("full_text_may_be_stored") is True
                                                 and _held_may(sayer_r, "full_text"))
    elif isinstance(rights, dict):
        by_rights = PROVIDER_ROWS.get(str(rights.get("said_by") or ""))
        by_ab = PROVIDER_ROWS.get(str((ab or {}).get("said_by") or rights.get("said_by") or ""))
        rights["abstract_may_be_stored"] = bool(
            rights.get("abstract_may_be_stored") is True and by_rights and by_ab
            and egress.may_keep(by_rights, "abstract") and egress.may_keep(by_ab, "abstract"))
        rights["full_text_may_be_stored"] = bool(
            rights.get("full_text_may_be_stored") is True and by_rights and egress.may_keep(by_rights, "full_text"))
    #  review 2 (2): a notice already kept for this work is never undone by a provider that does not know it
    ids = evidence._ids(source.get("ids"))
    scope = evidence.check_scope(owner, vsb_id)
    held = [r for r in evidence.read(owner)["sources"].values()
            if isinstance(r, dict) and r.get("vsb_id") == scope and evidence._same_work(r, ids)]
    if isinstance(source.get("status"), dict):          # (a retrieval that says no status keeps the kept one: SC02)
        new_st = source["status"]
        for r in held:
            old_st = r.get("status") if isinstance(r.get("status"), dict) else None
            if old_st and old_st.get("state") in STATUS_ORDER and new_st.get("state") in STATUS_ORDER and \
                    STATUS_ORDER.index(old_st["state"]) < STATUS_ORDER.index(new_st["state"]):
                new_st = {k: old_st.get(k) for k in ("state", "notice_id", "said_by", "checked_at")}
        source["status"] = new_st
    src = evidence.add_source(owner, vsb_id, source, "provider", raw=raw)
    if isinstance(ab, dict) and ab.get("value"):
        evidence.add_span(owner, vsb_id, src["id"], {"kind": "abstract"}, ab["value"], "provider")
    return src
