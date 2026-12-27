"""RECONCILIATION TO THE PENNY (W3114, BM-13; P16.16; merged round G30).

Each imported finance record is reconciled to the SOURCE'S OWN REPORT, exactly, in integer minor units of its own
currency; EVERY DIFFERENCE, EVEN ONE MINOR UNIT, IS AN EXCEPTION, never absorbed (TOLERANCE_MINOR is nought and
there is no other):
  ageing()        AR or AP open items bucketed by days past due at a date (BUCKETS), against the source's aged report,
                  bucket by bucket, in total and per party when the report gives parties;
  bank()          a bank statement (bank.py: the running balance already checked line by line) against the imported
                  bank account's journals: the opening balance and the closing balance, each exactly;
  vat_return()    a VAT return held as a record, against the source's return report, box by box: nothing is computed,
                  nothing is filed (a VAT return here is a record of one filed elsewhere, by the business);
  inventory()     quantity times cost per item, as stated, to the inventory report (a product that is not a whole
                  number of minor units is an exception, stated, never rounded);
  fixed_assets()  the fixed-asset register (cost, accumulated depreciation, net book value: NBV is cost less
                  accumulated depreciation, exactly) to the register report;
  intercompany()  balances between group entities net to zero per pair and currency, or an exception;
  statements()    financial statements held as records: each one's stated total against its own lines.
A result says "reconciled" only when it holds no exception, and every result says NOT_REVIEWED.

RECONCILIATION PROPOSES; A PERSON DECIDES. propose_matches() pairs statement lines with journal lines by a stated
rule (same date and amount) and keeps each pair as "proposed"; only decide(), a person's act (a machine, a loop
principal or a model is refused), marks a pair accepted or rejected. Nothing here marks a match final by itself.

"NOT REVIEWED BY A PROFESSIONAL" is said of every finance view until a person records a review (record_review: the
professional's name and role and the date, as stated, never verified). No payment, payroll, tax filing or bank
instruction route exists under migration/ (a static guard on the names). The store is the mandate's own
(data/migrations/<mandate_id>/finance/reconcile.json), read strictly, written whole under its lock, bounded."""
from __future__ import annotations

import datetime
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional

from agentic_core.migration import finance as F
from agentic_core.migration import mandate as M

TOLERANCE_MINOR = 0
NOT_REVIEWED = F.NOT_REVIEWED
REVIEWED = "reviewed by a professional, as recorded by a person (name, role and date as stated; not verified)"
BUCKETS = ("current", "1_30", "31_60", "61_90", "over_90")
VAT_BOXES = tuple(str(i) for i in range(1, 10))
EXCEPTION_SAID = "each difference, even one minor unit, is an exception; none is absorbed"
MATCH_RULE = "the same date and the same amount, in the same currency"
DECISIONS = ("accept", "reject")
RUNS_MOST = 1_000
PARTY_REFS_MOST = 50                                    # source references kept with one party's exception
PROPOSALS_MOST = 20_000
REVIEWS_MOST = 1_000


Refused = F.Refused                                  # one refusal for the finance records


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _exc(kind: str, ref: str, what: str, expected: int, found: int, currency: str) -> Dict[str, Any]:
    return {"kind": kind, "ref": str(ref)[:120], "what": what, "expected_minor": expected, "found_minor": found,
            "difference_minor": found - expected, "currency": currency, "absorbed": False}


def _compare(out: List[Dict[str, Any]], kind: str, ref: str, what: str, expected: int, found: int, cur: str) -> None:
    if abs(found - expected) > TOLERANCE_MINOR:
        out.append(_exc(kind, ref, what, expected, found, cur))


def result(kind: str, exceptions: List[Dict[str, Any]], compared: int, **more: Any) -> Dict[str, Any]:
    return {"kind": kind, "reconciled": not exceptions, "exceptions": exceptions, "compared": compared,
            "tolerance_minor": TOLERANCE_MINOR, "said": EXCEPTION_SAID, "review": NOT_REVIEWED, **more}


def _m(v: Any, field: str) -> int:
    return F.minor(v, field)


# ── AR / AP ageing ───────────────────────────────────────────────────────────────────────────────────────────────

def bucket_of(due_on: str, as_of: str) -> str:
    days = (datetime.date.fromisoformat(as_of) - datetime.date.fromisoformat(due_on)).days
    if days <= 0:
        return "current"
    if days <= 30:
        return "1_30"
    if days <= 60:
        return "31_60"
    if days <= 90:
        return "61_90"
    return "over_90"


def ageing(items: Iterable[Dict[str, Any]], as_of: str, report: Dict[str, Any], *, ledger: str = "AR") -> Dict[str, Any]:
    """Open items [{ref, party, due_on, outstanding_minor, currency}] against the source's aged report
    {currency, totals {bucket: minor, total}, parties {party: {bucket: minor, total}}, party_refs {party: [ref]}}.
    An exception about a party carries the source references its figures came from (the items' refs and the report
    row's), so one data subject's erasure finds the party's name in a kept run (erase_subject_lines)."""
    as_of = F._date(as_of, "as_of")
    cur = F.currency_of(report.get("currency"))
    mine: Dict[str, Dict[str, int]] = {}
    refs_of: Dict[str, set] = {}
    for party, rs in (report.get("party_refs") or {}).items():
        refs_of.setdefault(str(party), set()).update(str(r) for r in (rs or []) if isinstance(r, str) and r)
    for it in items:
        if F.currency_of(it.get("currency")) != cur:
            raise Refused("an aged report is one currency; an item in another is reconciled against its own report")
        b = bucket_of(F._date(it.get("due_on"), "due_on"), as_of)
        p = F._text(it.get("party"), "party")
        ref = it.get("source_ref") or it.get("ref")
        if isinstance(ref, str) and ref:
            refs_of.setdefault(p, set()).add(ref)
        row = mine.setdefault(p, {k: 0 for k in BUCKETS})
        row[b] += _m(it.get("outstanding_minor"), "outstanding_minor")
    totals = {k: sum(r[k] for r in mine.values()) for k in BUCKETS}
    ex: List[Dict[str, Any]] = []
    n = 0
    rt = report.get("totals") or {}
    for k in BUCKETS + ("total",):
        found = sum(totals.values()) if k == "total" else totals[k]
        _compare(ex, f"{ledger} ageing", "totals", k, _m(rt.get(k, 0), k), found, cur)
        n += 1
    for party, rp in sorted((report.get("parties") or {}).items()):
        mp = mine.get(party, {k: 0 for k in BUCKETS})
        for k in BUCKETS:
            _compare(ex, f"{ledger} ageing", party, k, _m(rp.get(k, 0), k), mp[k], cur)
            n += 1
        #  review 1 of G30 - a party's stated total is compared too (a report whose party total differs from its own
        #  buckets, and so from ours, was reconciled with no exception)
        if "total" in rp:
            _compare(ex, f"{ledger} ageing", party, "total", _m(rp.get("total"), "total"), sum(mp.values()), cur)
            n += 1
    for party in sorted(set(mine) - set(report.get("parties") or {})):
        if report.get("parties"):
            _compare(ex, f"{ledger} ageing", party, "total", 0, sum(mine[party].values()), cur)
            n += 1
    for e in ex:                                        # a party's exception names where its figures came from
        if e["ref"] != "totals":
            e["source_refs"] = sorted(refs_of.get(e["ref"], ()))[:PARTY_REFS_MOST]
    return result(f"{ledger.lower()}_ageing", ex, n, as_of=as_of, currency=cur, buckets=totals)


def aged_report_from_upload(mandate_id: str, item_id: str, profile: str, currency: str) -> Dict[str, Any]:
    """A product's aged receivables or payables summary read from one upload's raw records (PROFILES[...]['aged'])."""
    prof = F.profile_of(profile, "aged")
    cur = F.currency_of(currency)
    totals, parties, party_refs = None, {}, {}
    for r in F.raw_rows(mandate_id, item_id):
        v = r.get("values") or {}
        party = (F._cell(v, prof["party"]) or "").strip()
        row = {k: F.minor_of_text(F._cell(v, prof[k]) or "", cur, field=f"{r['source_ref']} {k}") for k in BUCKETS}
        row["total"] = F.minor_of_text(F._cell(v, prof["total"]) or "", cur, field=f"{r['source_ref']} total")
        if party.lower() in ("total", "totals", "grand total"):
            totals = row
        elif party:
            parties[party] = row
            party_refs.setdefault(party, []).append(r["source_ref"])
    if totals is None:
        raise Refused("the aged report holds no total row, so there is no source total to reconcile to")
    return {"currency": cur, "totals": totals, "parties": parties, "party_refs": party_refs, "item_id": item_id}


# ── bank ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def bank(statement: Dict[str, Any], journals: Iterable[Dict[str, Any]], account: str) -> Dict[str, Any]:
    """The statement's opening and closing balances against the imported bank account's journals, exactly, in the
    statement's own currency: the opening is every line on `account` dated before the statement's first date, the
    closing every line on it dated up to its last. A journal line in another currency is not this account's."""
    cur = statement["currency"]
    js = list(journals)
    net = lambda upto, inclusive: sum(ln["debit_minor"] - ln["credit_minor"] for j in js  # noqa: E731
                                      for ln in j["lines"] if ln["account"] == account and ln["currency"] == cur
                                      and (j["date"] <= upto if inclusive else j["date"] < upto))
    ex: List[Dict[str, Any]] = []
    _compare(ex, "bank", account, "opening balance", net(statement["first_date"], False), statement["opening_minor"], cur)
    _compare(ex, "bank", account, "closing balance", net(statement["last_date"], True), statement["closing_minor"], cur)
    return result("bank", ex, 2, currency=cur, account=account, converted=False)


# ── VAT returns, inventory, fixed assets, intercompany, statements ───────────────────────────────────────────────

def vat_return(record: Dict[str, Any], report: Dict[str, Any]) -> Dict[str, Any]:
    """A VAT return held as a record {period, currency, boxes {"1".."9": minor}} against the source's return report,
    box by box. Nothing is computed or filed."""
    cur = F.currency_of(record.get("currency") or "GBP")
    rb, sb = record.get("boxes") or {}, report.get("boxes") or {}
    ex: List[Dict[str, Any]] = []
    for b in VAT_BOXES:
        if b in rb or b in sb:
            _compare(ex, "vat return", str(record.get("period") or "")[:40], f"box {b}", _m(sb.get(b, 0), f"box {b}"),
                     _m(rb.get(b, 0), f"box {b}"), cur)
    return result("vat_return", ex, len(VAT_BOXES), currency=cur, computed=False, filed=False,
                  filed_said="a record of a return the business filed elsewhere; nothing is filed by the platform")


def _qty(v: Any) -> Decimal:
    if isinstance(v, (float, bool)):
        raise Refused("a quantity is an exact number; a float is refused")
    try:
        d = Decimal(str(v).strip())
    except InvalidOperation:
        raise Refused("a quantity is an exact number") from None
    if not d.is_finite():
        raise Refused("a quantity is a finite number")
    return d


def inventory(items: Iterable[Dict[str, Any]], report: Dict[str, Any]) -> Dict[str, Any]:
    """[{item, quantity, unit_cost_minor, currency}] against {currency, items {item: value_minor}, total}."""
    cur = F.currency_of(report.get("currency"))
    ex: List[Dict[str, Any]] = []
    total, n = 0, 0
    rep = report.get("items") or {}
    for it in items:
        name = F._text(it.get("item"), "item")
        if F.currency_of(it.get("currency")) != cur:
            raise Refused("an inventory report is one currency")
        v = _qty(it.get("quantity")) * _m(it.get("unit_cost_minor"), "unit_cost_minor")
        if v != v.to_integral_value():
            ex.append({**_exc("inventory", name, "quantity x cost is not a whole minor unit (stated, never rounded)",
                              0, 0, cur), "value_as_stated": str(v)})
            continue
        total += int(v)
        _compare(ex, "inventory", name, "value", _m(rep.get(name, 0), name), int(v), cur)
        n += 1
    _compare(ex, "inventory", "total", "value", _m(report.get("total", 0), "total"), total, cur)
    return result("inventory", ex, n + 1, currency=cur)


def fixed_assets(register: Iterable[Dict[str, Any]], report: Dict[str, Any]) -> Dict[str, Any]:
    """[{asset, cost_minor, accumulated_depreciation_minor, nbv_minor, currency}] against
    {currency, cost, accumulated_depreciation, nbv}: NBV is cost less accumulated depreciation, exactly."""
    cur = F.currency_of(report.get("currency"))
    ex: List[Dict[str, Any]] = []
    sums = {"cost": 0, "accumulated_depreciation": 0, "nbv": 0}
    for a in register:
        name = F._text(a.get("asset"), "asset")
        if F.currency_of(a.get("currency")) != cur:
            raise Refused("a fixed-asset register is one currency")
        c, d, nbv = (_m(a.get("cost_minor"), "cost_minor"), _m(a.get("accumulated_depreciation_minor"), "acc dep"),
                     _m(a.get("nbv_minor"), "nbv_minor"))
        _compare(ex, "fixed assets", name, "net book value", c - d, nbv, cur)
        sums["cost"] += c
        sums["accumulated_depreciation"] += d
        sums["nbv"] += nbv
    for k in sums:
        _compare(ex, "fixed assets", "register total", k, _m(report.get(k, 0), k), sums[k], cur)
    return result("fixed_assets", ex, len(sums), currency=cur, totals=sums)


def intercompany(balances: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """[{entity, counterparty, balance_minor (owed to the entity, positive), currency}]: each pair nets to zero per
    currency, exactly, or an exception."""
    pairs: Dict[tuple, int] = {}
    for b in balances:
        e, c = F._text(b.get("entity"), "entity"), F._text(b.get("counterparty"), "counterparty")
        cur = F.currency_of(b.get("currency"))
        key = (min(e, c), max(e, c), cur)
        pairs[key] = pairs.get(key, 0) + _m(b.get("balance_minor"), "balance_minor")
    ex: List[Dict[str, Any]] = []
    for (a, b, cur), net in sorted(pairs.items()):
        _compare(ex, "intercompany", f"{a} / {b}", "net of both sides", 0, net, cur)
    return result("intercompany", ex, len(pairs))


def statements(records: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Financial statements held as records [{statement, currency, lines [{caption, minor}], stated_total}]: each
    one's stated total against its own lines, exactly."""
    ex: List[Dict[str, Any]] = []
    n = 0
    for s in records:
        name = F._text(s.get("statement"), "statement")
        cur = F.currency_of(s.get("currency"))
        tot = sum(_m(ln.get("minor"), "line") for ln in s.get("lines") or [])
        _compare(ex, "statement", name, "stated total", tot, _m(s.get("stated_total"), "stated_total"), cur)
        n += 1
    return result("statements", ex, n)


# ── the store: runs, proposals, a person's decisions and reviews ─────────────────────────────────────────────────

def _path(mandate_id: str):
    return M.zone_path(mandate_id, "finance", "reconcile.json")


def _new() -> Dict[str, Any]:
    return {"api": "reconcile/1", "runs": {}, "proposals": {}, "reviews": []}


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    if not M.valid_id(mandate_id):
        raise Refused("no such mandate", 404)
    return read_json_strict(_path(mandate_id), _new, expect=dict)


def _write(mandate_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(mandate_id))


def keep_run(mandate_id: str, res: Dict[str, Any], *, by: Any, subject: Optional[str] = None) -> Dict[str, Any]:
    """A reconciliation's result kept as a record (the representative's act); never changed after."""
    who = F.representative(mandate_id, by, "verify")
    run = dict(res, run_id="rec-" + uuid.uuid4().hex[:16], subject=subject, made_at=_now(), by=who)
    with M.acting(mandate_id, F.Refused, lambda: F.representative(mandate_id, by, "verify"), by), _lock(mandate_id):
        doc = _read(mandate_id)
        if len(doc["runs"]) >= RUNS_MOST:
            raise Refused(f"a mandate keeps at most {RUNS_MOST} reconciliation runs", 409)
        doc["runs"][run["run_id"]] = run
        _write(mandate_id, doc)
    return run


def propose_matches(mandate_id: str, statement: Dict[str, Any], journals: Iterable[Dict[str, Any]], account: str, *,
                    by: Any) -> List[Dict[str, Any]]:
    """Pairs of a settled statement line and a journal line on `account` by MATCH_RULE, each kept as PROPOSED (a
    proposal is never final); a line already in a proposal is not proposed again. The representative asks."""
    who = F.representative(mandate_id, by, "verify")
    cur = statement["currency"]
    js = [(j, ln) for j in journals for ln in j["lines"] if ln["account"] == account and ln["currency"] == cur]
    used: set = set()
    out = []
    with _lock(mandate_id):
        doc = _read(mandate_id)
        taken = {p["statement_ref"] for p in doc["proposals"].values()} | {p["journal_ref"] for p in doc["proposals"].values()}
        for sl in statement["lines"]:
            if sl.get("disposition") != "settled" or sl["source_ref"] in taken:
                continue
            for j, ln in js:
                if ln["source_ref"] in used or ln["source_ref"] in taken:
                    continue
                if j["date"] == sl["date"] and ln["debit_minor"] - ln["credit_minor"] == sl["amount_minor"]:
                    used.add(ln["source_ref"])
                    p = {"proposal_id": "mp-" + uuid.uuid4().hex[:16], "statement_ref": sl["source_ref"],
                         "journal_ref": ln["source_ref"], "amount_minor": sl["amount_minor"], "currency": cur,
                         "date": sl["date"], "rule": MATCH_RULE, "status": "proposed", "final": False,
                         "proposed_at": _now(), "asked_by": who, "decided": None,
                         "said": "proposed by a stated rule; a person decides"}
                    out.append(p)
                    break
        if len(doc["proposals"]) + len(out) > PROPOSALS_MOST:
            raise Refused(f"a mandate keeps at most {PROPOSALS_MOST} match proposals", 409)
        for p in out:
            doc["proposals"][p["proposal_id"]] = p
        if out:
            _write(mandate_id, doc)
    return out


def decide(mandate_id: str, proposal_id: str, decision: str, *, by: Any, note: str = "") -> Dict[str, Any]:
    """A PERSON's decision on one proposal (accept or reject): only this marks a match final. A machine, a loop
    principal or a model is refused (403); anyone but the representative meets the unknown id's 404."""
    who = F.representative(mandate_id, by, "verify")
    if decision not in DECISIONS:
        raise Refused(f"a decision is one of {', '.join(DECISIONS)}")
    with M.acting(mandate_id, F.Refused, lambda: F.representative(mandate_id, by, "verify"), by), _lock(mandate_id):   # G193 (FU-3580)
        doc = _read(mandate_id)
        p = doc["proposals"].get(proposal_id)
        if not isinstance(p, dict):
            raise Refused("no such proposal", 404)
        if p.get("final"):
            raise Refused("this proposal was decided already; a decision stays as it was made", 409)
        p.update(status="accepted" if decision == "accept" else "rejected", final=True,
                 decided={"by": who, "at": _now(), "note": str(note or "")[:200], "said": "a person's decision"})
        _write(mandate_id, doc)
    return p


def proposals(mandate_id: str, user: Any) -> List[Dict[str, Any]]:
    from agentic_core.migration import crosswalk as XW
    XW.reach(mandate_id, user, "read", kind="migration_finance")
    return list(_read(mandate_id)["proposals"].values())


def record_review(mandate_id: str, subject: str, given: Any, *, by: Any) -> Dict[str, Any]:
    """A person records that a professional reviewed a finance view (an import or a run): {name, role, reviewed_on},
    as stated, never verified. Until then the view says NOT_REVIEWED."""
    who = F.representative(mandate_id, by, "verify")
    if not isinstance(given, dict) or set(given) - {"name", "role", "reviewed_on"}:
        raise Refused("a review is {name, role, reviewed_on}, as stated")
    rv = {"review_id": "rv-" + uuid.uuid4().hex[:12], "subject": F._text(subject, "subject"),
          "name": F._text(given.get("name"), "name"), "role": F._text(given.get("role"), "role"),
          "reviewed_on": F._date(given.get("reviewed_on"), "reviewed_on"), "recorded_by": who, "recorded_at": _now(),
          "said": REVIEWED}
    with M.acting(mandate_id, F.Refused, lambda: F.representative(mandate_id, by, "verify"), by), _lock(mandate_id):
        doc = _read(mandate_id)
        if len(doc["reviews"]) >= REVIEWS_MOST:
            raise Refused(f"a mandate keeps at most {REVIEWS_MOST} review records", 409)
        doc["reviews"].append(rv)
        _write(mandate_id, doc)
    return rv


def review_state(mandate_id: str, subject: str) -> str:
    try:
        rvs = [r for r in _read(mandate_id)["reviews"] if r.get("subject") == subject]
    except Exception:                                   # noqa: BLE001 - a store not read is never read as reviewed
        return NOT_REVIEWED
    if not rvs:
        return NOT_REVIEWED
    r = rvs[-1]
    return f"{REVIEWED}: {r['name']}, {r['role']}, {r['reviewed_on']}"


def runs(mandate_id: str, user: Any) -> List[Dict[str, Any]]:
    from agentic_core.migration import crosswalk as XW
    XW.reach(mandate_id, user, "read", kind="migration_finance")
    return [dict(r, review=review_state(mandate_id, r["run_id"])) for r in _read(mandate_id)["runs"].values()]


def _ageing_exceptions(doc: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
    for run in doc["runs"].values():
        if str(run.get("kind") or "").endswith("_ageing"):
            for e in run.get("exceptions") or []:
                if isinstance(e, dict) and e.get("ref") not in (None, "totals", F.ERASED):
                    yield e


def erase_subject_lines(mandate_id: str, theirs: Callable[[Any], bool],
                        tomb: Optional[Dict[str, Any]] = None) -> int:
    """One data subject's erasure (finance.erase_hook calls it): a kept statement line's description and a proposal's
    references of theirs given the erased marker; amounts and counts stay. A kept ageing run's party name (an
    exception's ref) is the subject's when the party's source references, or the name itself, are theirs: that name is
    given the erased marker in every kept ageing run of the mandate, its references dropped and a tombstone
    {erased_at, journal_id, reason} put beside it, so the journal's replay after a restore erases it again."""
    if not _path(mandate_id).is_file():
        return 0
    with _lock(mandate_id):
        doc = _read(mandate_id)
        n = tombstone_doc(doc, theirs, tomb)
        if n:
            _write(mandate_id, doc)
    return n


def tombstone_doc(doc: Dict[str, Any], theirs: Callable[[Any], bool], tomb: Optional[Dict[str, Any]] = None) -> int:
    """The above on a reconciliation document in hand: the live store's, or a bundle's row a restore replays (G159)."""
    n = 0
    names = {e["ref"] for e in _ageing_exceptions(doc)
             if theirs(e["ref"]) or any(theirs(r) for r in e.get("source_refs") or [])}
    for e in _ageing_exceptions(doc):
        if e["ref"] in names:
            e.update(ref=F.ERASED, source_refs=[], tombstone=dict(tomb or {}))
            n += 1
    for run in doc["runs"].values():
        for ln in (run.get("statement") or {}).get("lines") or []:
            if theirs(ln.get("source_ref")) and ln.get("description") not in (None, F.ERASED):
                ln["description"] = F.ERASED
                n += 1
    for p in doc["proposals"].values():
        for k in ("statement_ref", "journal_ref"):
            if theirs(p.get(k)):
                p[k] = F.ERASED
                n += 1
    return n
