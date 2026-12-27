"""G186 step 5 (FU-3826) - WHAT A PERSON'S ERASURE TAKES OUT OF THE STORES WHOSE ROWS ONE RULE CAN READ.

Two rules, and which store is under which is TAKEN and DENAMED below, nowhere else:
  TAKEN    the record is the person's own (a work-order they filed, a message, a design, what they typed to be observed): it
           goes whole;
  DENAMED  the record is a business's, the platform's or somebody else's as well (a directive, an acceptance, an invoice, a
           quality defect): the fact stays, with its times, amounts and states; the account that did it becomes "an erased
           account", and the words that person wrote themselves become "[erased]", only where the row names them as the writer.
Whose a row is: by the account's id it is bound to; else by the name, for a row made while this account held it. A row that
states no time, under a name another account also held, is nobody's here and is kept (the bundle's own rule, whose()).

The same rules read the folders an Owner's script set stores aside in (quarantine/*, _pruned_*), with the rows a person's
file would carry of any other store there (bundle.PERSON_STORES)."""
from __future__ import annotations

import fnmatch
import json
import pathlib
import re
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

ERASED = "an erased account"
WORDS = "[erased]"
#  a time a row states under a key of its own, beside the migration's own keys (owner_ids.MADE_KEYS)
TIMES = ("declared_at", "added_at", "accepted_at", "approved_at", "edited_at", "generated_at", "offered_at", "decided_at",
         "purchased_at", "filed_at", "reflection_tag_at", "corrected_at", "entered_at", "closed_at", "set_at", "applied_at", "last_updated")
_STOPPED = re.compile(r"(Stopped by |ATS mode \w+, set by )(.+?) at (\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d)|None)(: .*)?\Z", re.S)
_BUSINESS = re.compile(r"vsb-[0-9a-z]+\Z")


class Who:
    """One account, as a store may name it."""

    def __init__(self, name: str, acct: Any):
        from agentic_core.auth import owner_ids as oi
        self.name, self.uid, self.oi = name, oi.person_id(name, acct), oi
        self.sure = {self.uid, f"account:{self.uid}", f"{name}{oi.acct_key(self.uid)}"} if self.uid else set()
        try:                                            # whether no other account ever held the name
            held, gone = oi._users().get(name), oi._removed(name)
            self.alone = all(x is None or oi.key_of(x, name) == self.uid for x in (held, gone))
        except oi.Unread:
            from agentic_core.retention import Refused
            raise Refused("the users store or the names' history could not be read whole") from None

    def named(self, v: Any, made: Any = None) -> bool:
        """Whether V, kept in a record made at MADE, is this account."""
        if not isinstance(v, str) or not v:
            return False
        v = v[5:] if v.startswith("user:") else v
        if v in self.sure:
            return True
        if v != self.name:
            return False
        if not self.uid or self.alone:
            return True
        try:
            return made is not None and self.oi.account_for_name(v, made)[0] == self.uid
        except self.oi.Unread:
            return False

    def owns(self, rec: Any, fields: Tuple[str, ...], made: Any = None) -> bool:
        """Whether the record is this account's: its binding first, then the first of FIELDS it gives."""
        if not isinstance(rec, dict):
            return False
        if rec.get(self.oi.ENTITY_ACCOUNT):
            return rec[self.oi.ENTITY_ACCOUNT] == self.uid
        return self.named(next((rec[f] for f in fields if rec.get(f)), None), when(rec) or made)


def when(rec: Any) -> Any:
    from agentic_core.auth import owner_ids as oi
    if not isinstance(rec, dict):
        return None
    got = oi.made_at_any(rec, oi.STATED_ONLY)
    return got if got is not None else next((rec[k] for k in TIMES if oi._iso(rec.get(k))), None)


def _blank(rec: dict, path: str) -> None:
    head, _, rest = path.partition(".")
    v = rec.get(head)
    if rest:
        if isinstance(v, dict):
            _blank(v, rest)
    elif v not in (None, "", [], {}) and not isinstance(v, (bool, int, float)):
        rec[head] = [] if isinstance(v, list) else {} if isinstance(v, dict) else WORDS


def denamed(doc: Any, who: Who, rules: tuple, made: Any = None) -> int:
    """RULES [(a field that names an account, or lists them; the words that account wrote beside it: their names, or a function
    of the row that says them)] over every mapping of DOC. How many rows changed."""
    n = 0
    if isinstance(doc, dict):
        made = when(doc) or made
        hit, words = False, []
        for field, wrote in rules:
            v = doc.get(field)
            if isinstance(v, list) and any(who.named(x, made) for x in v):
                doc[field] = [ERASED if who.named(x, made) else x for x in v]
            elif who.named(v, made):
                doc[field] = ERASED
            else:
                continue
            hit = True
            words += wrote(doc) if callable(wrote) else wrote
        if hit:
            for w in words:
                _blank(doc, w)
            if doc.get(who.oi.ENTITY_ACCOUNT) == who.uid:
                for k in who.oi.KEYS:
                    doc.pop(k, None)
            n += 1
        for v in doc.values():
            n += denamed(v, who, rules, made)
    elif isinstance(doc, list):
        for v in doc:
            n += denamed(v, who, rules, made)
    return n


# ── the two tables ────────────────────────────────────────────────────────────────────────────────────────────────
def _no_business(r: dict) -> bool:
    """A design, a deliverable or a listing made for no business is its maker's alone."""
    return not (r.get("vsb_id") or r.get("entity_id"))


#  {the register's store: (its files, the fields that say whose a record is, which of a person's records go or None for all, what)}
TAKEN: Dict[str, Tuple[str, Tuple[str, ...], Optional[Callable[[dict], bool]], str]] = {
    "handoffs": ("handoffs/*.json", ("filed_by",), None, "the work-orders the person filed, each whole"),
    "agent_messages": ("agent_messages/*.json", ("posted_by",), None, "the hub messages the person posted, each whole"),
    "horizon/lessons.json": ("horizon/lessons.json", ("owner_id",), None,
                             "the lessons the person wrote; a change filed from one is Change Control's own record"),
    "resource_compositions.json": ("resource_compositions.json", ("owner_id",), None, "the person's compositions"),
    "composition_runs.json": ("composition_runs.json", ("owner_id",), None, "the runs of the person's compositions"),
    "assembly_specifications.json": ("assembly_specifications.json", ("owner_id", "saved_by"), None,
                                     "the assembly specifications the person saved"),
    "deliverables.json": ("deliverables.json", ("owner_id",), _no_business,
                          "the person's deliverables made for no business; a business's stay with it (decision 19)"),
    "swarm_cascades.json": ("swarm_cascades.json", ("owner_id",), _no_business,
                            "the person's own swarm designs, for no business; a business's stay with it (decision 19)"),
    "meeting_log.json": ("meeting_log.json", ("owner_id",), None,
                         "the debates the person called with the AI officers, in the file an earlier version kept and in this "
                         "process's memory"),
}
#  a Board record: what stays is that it was given, when, of which scope and kind, and how it was governed
_BOARD_STAYS = ("directive_id", "id", "created_at", "at", "business_plan_scope", "scope", "kind", "unprompted", "restated_kind",
                "owner_source", "objectives_added", "objectives_parsed", "objectives_fallback", "ai_provenance", "governance",
                "delegation_chain", "directors_engaged", "owner", "instructed_by", "asked_by", "status")


def _board_words(r: dict) -> list:
    return [k for k in r if k not in _BOARD_STAYS and not k.startswith("owner_account")]


def _as_shown(r: dict) -> list:
    from agentic_core.api.operational_excellence import _shown_as
    r["resource"] = _shown_as(str(r.get("resource") or ""))
    return []


_DEFECT = ("meta.description", "meta.organisation", "delivery_ref.required_sections")
_REFLECTION = ("reflection_tag", "reflection_tag_basis")
#  {the register's store: (its files, the rules denamed() takes, what)}
DENAMED: Dict[str, Tuple[str, tuple, str]] = {
    "board_directives.json": ("board_directives.json", (("owner", _board_words), ("instructed_by", _board_words),
                                                        ("asked_by", _board_words)),
                              "the Board's record that a directive was given or a topic put, when and of which scope, stays; who "
                              "gave it is taken out, with their words and what was composed from them"),
    "delivery_acceptances.json": ("delivery_acceptances.json", (("accepted_by", ()),),
                                  "that a named version of a delivery was accepted, and when, stays; who accepted is taken out"),
    "avatars/ratifications.json": ("avatars/ratifications.json", (("user_id", ("purpose",)), ("signatories", ()), (
        "recorded_by", ()), ("revoked_by", ()), ("cosigned_by", ())),
                                   "that an approval was given, for which modes and when, stays, ended; the learner's name and "
                                   "the purpose they wrote are taken out"),
    "qms_state_vbs.json": ("qms_state_*.json", (("owner_id", _DEFECT), ("corrected_by", ("correction",)), ("by", ("reason",))),
                           "every defect stays, with its figures, its state and its dates; who reported, corrected or closed it is "
                           "taken out with what they wrote"),
    "horizon/intent.json": ("horizon/intent.json", (("reflection_tag_by", _REFLECTION),),
                            "what the person typed to be observed goes whole; their words on another record are taken out"),
    "horizon/consumption.json": ("horizon/consumption.json", (("value", ()), ("used_well_by", ("used_well",)), (
        "what_was_formed_by", ("what_was_formed",))),
                                 "a run's figures stay; the account it was attributed to is taken out"),
    "deliverable_costs.json": ("deliverable_costs.json", (("declared_by", ()),),
                               "a business's declared cost stays with it (decision 19); who declared it is taken out"),
    "entity_specialists.json": ("entity_specialists.json", (("added_by", ()), ("ended_by", ()), ("by", ())),
                                "a business's list of its specialists, who are other people, stays with it (decision 19); who "
                                "entered one is taken out"),
    "entity_signatures.json": ("entity_signatures.json", (("entered_by", ()), ("withdrawn_by", ()), ("by", ())),
                               "a specialist's sign-off proves a version was reviewed and stays with the business (decision 19); "
                               "who entered it is taken out"),
    "computed:agentic_core/economy/profiles.py:_path": (
        "entity_profiles/*.json", (("declared_by", ()), ("cleared_by", ()), ("by", ())),
        "a business's own profile stays with it (decision 19); who declared a field is taken out"),
    "economy_invoices.json": ("economy_invoices.json", (("raised_by", ()), ("edited_by", ()), ("approved_by", ()), (
        "voided_by", ()), ("by", ())),
                              "an invoice is a record of the books two businesses share and is kept: its number, lines, amounts and "
                              "dates; who raised, changed or approved it is taken out"),
    "economy_owner_accruals_pending.json": ("economy_owner_accruals_pending.json", (("owner", ()), ("requested_by", ())),
                                            "an accrual that waits to be booked stays; the owner's name on it is taken out"),
    "vsb_contracts.json": ("vsb_contracts.json", (("by", ("reason",)), ("accepted_by", ()), ("offered_by", ()), ("rejected_by", ())),
                           "a contract between two businesses stays with both; who withdrew or answered it is taken out"),
    "marketplace/receipts": ("marketplace/receipts/*.json", (("user_id", ()),),
                             "the receipt of a sale stays, for the seller's books are made of it; the buyer's name is taken out"),
    "operations_outcomes.json": ("operations_outcomes.json", (("named_by", _as_shown),),
                                 "a run's figures stay; the words the person typed in its label (a specialism, a kind of document, "
                                 "a composition's name) are taken out"),
    "method_amendments.json": ("method_amendments.json", (("filed_by", ("title",)),),
                               "that a batch of lessons was filed, and its change record's id, stays; who filed it is taken out, with "
                               "the title they typed"),
    "method_breaches.json": ("method_breaches.json", (("filed_by", ("what_happened",)),),
                             "that a rule was recorded as broken, and in which round, stays, for the count acts; who recorded it is "
                             "taken out, with what they wrote"),
    "economy": ("economy/*_ledger.json", (("requested_by", ("reason",)),),
                "a posting is never repriced or removed; who asked for a reversal, and their reason, are taken out. The memo of a "
                "transfer between two businesses stays with both their books"),
    "transformation_runs": ("transformation_runs/*.json", (("asked_by", ()),),
                            "a business's transformation run stays with it (decision 19), and the platform's own is an "
                            "administrator's; who asked for it is taken out"),
    "capability_decisions.json": ("capability_decisions.json", (("decided_by", ()), ("decided_by_id", ()), ("ratified_by", ())),
                                  "that a capability was decided on, how and when, stays; which administrator decided is taken out"),
    "model_lifecycle.json": ("model_lifecycle.json", (("decided_by", ()),),
                             "what happened to a model stays; which administrator decided is taken out"),
    "ops_approvals.json": ("ops_approvals.json", (("executor", ()), ("closed_by", ())),
                           "that an approval was used or a circuit closed, and when, stays; who did it is taken out"),
    "review_misses.json": ("review_misses.json", (("entered_by", ()),),
                           "what an AI reviewer missed stays, for the count acts; who entered it is taken out"),
    "avatars/balance_objectives.json": ("avatars/balance_objectives.json", (("set_by", ()),),
                                        "the objectives stay in force; who set them is taken out"),
    "organism_config.json": ("organism_config.json", (("updated_by", ()),),
                             "the platform's settings stay in force; who changed one last is taken out"),
    "organism_config_history.json": ("organism_config_history.json", (("updated_by", ("reason",)),),
                                     "each change of a setting stays, with its values and time; who made it is taken out, with the "
                                     "reason they typed"),
    "organism_suspension.json": ("organism_suspension.json", (("set_by", ("reason",)),),
                                 "a stop stays in force; who stopped it is taken out, with the reason they typed"),
    "ops_briefs.json": ("ops_briefs.json", (), "each day's brief stays; who stopped ATS, and the reason they typed, are taken out"),
}
#  a row of the person's that is a business's too, by the field that names it: it stays with the business (decision 19)
WITH_A_BUSINESS = {"genesis_journeys/*.json": "established_vsb", "digital_twins/*.json": "entity_scope",
                   "agreements.json": "concerns_entity", "assets.json": "concerns_entity", "marketplace/*.json": "vsb_id",
                   "journey_artefacts/*.json": "established_vsb"}
SET_ASIDE = ("quarantine/*", "_pruned_*/files", "_pruned_*")


def _root() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path())


def _folder(rel: str) -> List[pathlib.Path]:
    """The files of a pattern in the live data folder; the hub's two folders may have been moved by their variables."""
    if rel.startswith(("handoffs/", "agent_messages/")):
        from agentic_core.api import agent_hub
        return sorted((agent_hub._HANDOFF_DIR if rel.startswith("handoffs/") else agent_hub._MSG_DIR).glob("*.json"))
    if rel.startswith("qms_state_"):
        return sorted(_root().glob(rel))
    return sorted(_root().glob(rel))


def _changed(p: pathlib.Path, fn: Callable[[Any], Tuple[int, Any]]) -> int:
    """P read whole under its lock, FN's answer (how many, the document or None to take the file away) written. A file that cannot
    be read stops the erasure at its store, said."""
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.retention import _strict
    with store_lock(p):
        if not p.exists():
            return 0
        n, doc = fn(_strict(p, None))
        if n and doc is None:
            p.unlink()
        elif n:
            atomic_write_json(p, doc)
    return n


def _without(doc: Any, mine: Callable[[Any, Any], bool], one: bool) -> Tuple[int, Any]:
    """DOC without the records MINE says are the person's: itself (one file a record), or its rows."""
    if one:
        return (1, None) if mine(doc, None) else (0, doc)
    if isinstance(doc, list):
        kept = [r for r in doc if not mine(r, None)]
        return len(doc) - len(kept), kept
    if isinstance(doc, dict):
        out = {k: v for k, v in doc.items() if not mine(v, k)}
        return len(doc) - len(out), out
    return 0, doc


def _take(store: str, p: pathlib.Path, who: Who) -> int:
    rel, fields, only, _what = TAKEN[store]
    return _changed(p, lambda doc: _without(doc, lambda r, _k: who.owns(r, fields) and (only is None or only(r)), "*" in rel))


def _dename(store: str, p: pathlib.Path, who: Who) -> int:
    def fn(doc: Any) -> Tuple[int, Any]:
        n = 0
        if store == "horizon/intent.json":
            n, doc = _without(doc, lambda r, _k: who.owns(r, ("owner_id",)), False)
        if store == "transformation_runs":
            n += _charter(doc, who)
        if store == "ops_briefs.json":
            n += _brief(doc, who)
        n += denamed(doc, who, DENAMED[store][1])
        if store == "avatars/ratifications.json" and n:
            _ended(doc)
        return n, doc
    return _changed(p, fn)


def erase_catalogue_acts(name: str, acct: Any) -> int:
    """A business's proposal stays with it (decision 19); who curated an offering or declined it, and why, is taken out."""
    who, p = Who(name, acct), _root() / "proposed_catalogue.json"
    return _changed(p, lambda doc: (denamed(doc, who, (("by", ("reason",)),)), doc))


def _brief(doc: Any, who: Who, day: Any = None) -> int:
    """The brief is sentences: "ATS mode OFF, set by <who> at <when>" and "Stopped by <who> at <when>: <their reason>"."""
    n = 0
    if isinstance(doc, dict):
        for k, v in doc.items():
            m = _STOPPED.match(v) if isinstance(v, str) else None
            if m and who.named(m[2], m[3]):
                doc[k] = f"{m[1]}{ERASED} at {m[3]}" + (": [erased]" if m[4] else "")
                n += 1
    for v in doc.values() if isinstance(doc, dict) else doc if isinstance(doc, list) else ():
        n += _brief(v, who)
    return n


def _charter(doc: Any, who: Who) -> int:
    """The Chief's title says whose charter it carries ("<name>'s standing charter"): in a run of a business they own."""
    if isinstance(doc, dict) and not doc.get("asked_by"):
        return 0                                        # an earlier version's run names nobody who asked: whose is not known
    if not who.owns(doc, ("asked_by",)):
        return 0
    said, n = f"{who.name}'s standing charter", 0

    def walk(v: Any) -> Any:
        nonlocal n
        if isinstance(v, str) and said in v:
            n += 1
            return v.replace(said, f"{ERASED}'s standing charter")
        return {k: walk(x) for k, x in v.items()} if isinstance(v, dict) else [walk(x) for x in v] if isinstance(v, list) else v
    new = walk(dict(doc))
    doc.clear()
    doc.update(new)
    return 1 if n else 0


def _ended(doc: Any) -> None:
    """An approval whose learner is gone opens nothing: it is ended at the erasure, and names only the avatar's own modes."""
    from agentic_core.avatars.core import ratifications as rat
    for r in (doc or {}).get("ratifications") or []:
        if isinstance(r, dict) and r.get("user_id") == ERASED:
            r["revoked_at"] = r.get("revoked_at") or rat._now()
            r["modes"] = [m for m in r.get("modes") or [] if m in MODES]


MODES = ("instructor", "copilot", "inspector", "coach", "explorer", "emergency")


def run(store: str) -> Callable[[str, Any], int]:
    """The erasure's step for one store of the two tables (retention.ERASERS)."""
    def erase(name: str, acct: Any) -> int:
        who = Who(name, acct)
        table, step = (TAKEN, _take) if store in TAKEN else (DENAMED, _dename)
        n = sum(step(store, p, who) for p in _folder(table[store][0]))
        if store == "meeting_log.json":
            from agentic_core.ai.ceo import memory_v01
            log = memory_v01.meeting_log.log
            mine = [e for e in log if who.owns(e, ("owner_id",))]
            for e in mine:
                log.remove(e)
            n += len(mine)
        if store in ("handoffs", "agent_messages"):
            n += _hub_counts(who)
        return n
    return erase


def _hub_counts(who: Who) -> int:
    """What the hub's own sweep removed is counted under each owner's name (agent_hub_retention.json): the person's count goes."""
    from agentic_core.api import agent_hub
    p = agent_hub._retention_path()

    def fn(doc: Any) -> Tuple[int, Any]:
        at = (doc or {}).get("accounts") if isinstance(doc, dict) else None
        mine = [k for k, v in at.items() if who.named(k, (v or {}).get("last_removed_at"))] if isinstance(at, dict) else []
        for k in mine:
            del at[k]
        return len(mine), doc
    return _changed(p, fn) if p.exists() else 0


# ── the stores with a rule of their own ───────────────────────────────────────────────────────────────────────────
def erase_proposals(name: str, acct: Any) -> int:
    """evolution_proposals.json: a proposal composed from the person's own context goes; one an administrator has decided or sent to
    Change Control stays as that fact, its words and its maker taken out, and the change filed from it loses the same words."""
    p, filed = _root() / "evolution_proposals.json", []
    n = _proposals(p, Who(name, acct))

    def erased(doc: Any) -> Tuple[int, Any]:
        #  every erased row's change and not only this person's: one brought back by a restore is taken out again by the replay
        filed.extend(str(r["cca_id"]) for r in doc if isinstance(r, dict) and r.get("cca_id") and r.get("maker_account_id") == ERASED)
        return 0, doc
    if p.exists():
        _changed(p, erased)
    return n + sum(change_words(c) for c in filed)


def change_words(cca_id: str) -> int:
    """change_control/<id>.json, filed from a person's proposal (FU-3800): its title, description, rationale and what a review wrote
    of them are taken out, and wherever else the record repeats them. What was asked, by whom and what was decided stay. A decision's
    digest stays as it was taken, so a change decided and not yet applied is refused from here on: its body is not the one decided."""
    from agentic_core.api import change_control
    if not change_control._valid_cca_id(cca_id):
        return 0
    path = pathlib.Path(change_control._cca_path(cca_id))

    def fn(doc: Any) -> Tuple[int, Any]:
        if not isinstance(doc, dict) or doc.get("words_erased"):
            return 0, doc
        title = str(doc.get("title") or "")
        said = sorted({w for w in (title, title.partition("] ")[2], doc.get("description"), doc.get("rationale"))
                       if isinstance(w, str) and len(w) > 3}, key=len, reverse=True)

        def out(v: Any) -> Any:
            if isinstance(v, str):
                for w in said:
                    v = v.replace(w, WORDS)
                return v
            return {k: out(x) for k, x in v.items()} if isinstance(v, dict) else [out(x) for x in v] if isinstance(v, list) else v
        doc = out(doc)
        for w in ("title", "description", "rationale", "review_result"):
            _blank(doc, w)
        doc["words_erased"] = "the person whose proposal this was filed from was erased, and the proposal's words with them"
        return 1, doc
    return _changed(path, fn) if path.exists() else 0


def _proposals(p: pathlib.Path, who: Who) -> int:
    def fn(doc: Any) -> Tuple[int, Any]:
        rows, n = [], 0
        for r in doc if isinstance(doc, list) else []:
            if isinstance(r, dict) and who.uid and r.get("maker_account_id") == who.uid:
                n += 1
                if r.get("status") == "pending" and not r.get("cca_id"):
                    continue
                for w in ("title", "description", "rationale"):
                    _blank(r, w)
                r["maker_account_id"] = ERASED
            rows.append(r)
        return n, rows
    return _changed(p, fn) if p.exists() else 0


def erase_integration(name: str, acct: Any) -> int:
    """integration/: the person's activity and preferences files; a security report they sent stays as the platform's record that
    one was received, without their words or name."""
    from agentic_core.api import integration_surface as surface
    from agentic_core.config import store_lock
    who = Who(name, acct)
    with store_lock(surface._DATA):                     # the lock the folder's writers take: one beside a file would keep its name
        return sum(_integration(p, who) for p in sorted(pathlib.Path(surface._DATA).glob("*.json")))


def _integration(p: pathlib.Path, who: Who) -> int:
    n = 0
    if p.exists():
        kind, _, whose = p.stem.partition("_")
        if kind in ("activity", "prefs"):
            #  a row written since says whose it is; a file of an earlier version is the person's its name says
            def rows(doc: Any, said: str = whose, made: float = p.stat().st_mtime) -> Tuple[int, Any]:
                def mine(r: Any, _k: Any) -> bool:
                    return who.owns(r, ("owner_id",)) if isinstance(r, dict) and r.get("owner_id") else who.named(said, made)
                if not isinstance(doc, list):
                    return (1, None) if who.named(said, made) else (0, doc)
                got, kept = _without(doc, mine, False)
                return got, kept or None
            n += _changed(p, rows)
        elif p.name == "bounty.json":
            def bounty(doc: Any) -> Tuple[int, Any]:
                return denamed(doc, who, (("owner_id", ("title", "description", "reporter", "severity")),)), doc
            n += _changed(p, bounty)
    return n


def erase_listings(name: str, acct: Any) -> int:
    """marketplace/: a listing the person made for no business goes when nothing was sold; one that was sold, or a business's own,
    stays for the receipts and the books that name it, its maker taken out and no longer for sale where no business sells it."""
    from agentic_core.api import marketplace as mk
    from agentic_core.config import store_lock
    who = Who(name, acct)
    with store_lock(mk._LISTINGS_DIR):                  # the lock a listing's one writer takes
        return sum(_listing(p, who) for p in sorted(pathlib.Path(mk._LISTINGS_DIR).glob("*.json")))


def _listing(p: pathlib.Path, who: Who) -> int:
    def fn(doc: Any) -> Tuple[int, Any]:
        if not isinstance(doc, dict) or not who.owns(doc, ("creator_id",)):
            return 0, doc
        if _no_business(doc) and not doc.get("sales_count"):
            return 1, None
        doc.update(creator_id=ERASED, author=ERASED)
        if _no_business(doc):
            doc.update(name=WORDS, description=WORDS, tags=[], category="", status="draft")
        for k in who.oi.KEYS:
            doc.pop(k, None)
        return 1, doc
    return _changed(p, fn)


def wallet_keys(ledgers: Any, who: Who) -> List[str]:
    return [k for k, v in (ledgers or {}).items() if who.named(k, (v or {}).get("created_at") if isinstance(v, dict) else None)]


def erase_wallet(name: str, acct: Any) -> int:
    """token_ledger_snapshot.json: the person's wallet goes, its virtual balance with it. A purchase cut off half way is finished or
    given back first (marketplace.settle_sales); one that still cannot be is kept only where a business sold it, for that
    business's half, naming nobody; it then credits no wallet."""
    from agentic_core.api.marketplace import settle_sales
    who, p = Who(name, acct), _root() / "token_ledger_snapshot.json"
    if not p.exists():
        return 0
    settle_sales()
    return _wallet(p, who)


def _wallet(p: pathlib.Path, who: Who) -> int:
    def fn(doc: Any) -> Tuple[int, Any]:
        if not isinstance(doc, dict):
            return 0, doc
        ledgers = doc.get("ledgers") if isinstance(doc.get("ledgers"), dict) else {}
        mine = set(wallet_keys(ledgers, who))
        for k in mine:
            del ledgers[k]
        n, sales = len(mine), doc.get("open_sales") if isinstance(doc.get("open_sales"), dict) else {}
        for rid, s in list(sales.items()):
            receipt = s.get("receipt") if isinstance(s.get("receipt"), dict) else {}
            if s.get("payer_key") in mine or who.named(s.get("payer_key"), receipt.get("purchased_at")):
                n += 1
                if s.get("vsb_id"):
                    s["payer_key"] = receipt["user_id"] = ERASED
                else:
                    del sales[rid]
        if not sales:
            doc.pop("open_sales", None)
        return n, doc
    return _changed(p, fn)


def _entity_actions(p: pathlib.Path, who: Who) -> int:
    from agentic_core.ops.actions import _AN_ACCOUNT

    def typed(r: dict) -> list:
        return ["for"] if r.get("for") and not _AN_ACCOUNT.match(str(r["for"])) else []
    return _changed(p, lambda doc: (denamed(doc, who, (("by", typed), *((k, ()) for k in ("for", "offered_by", "accepted_by", "applied_by")))), doc))


#  the stores with a rule of their own, by the file: the same rule is run on a copy set aside
OWN_RULES = {"evolution_proposals.json": _proposals, "integration/*.json": _integration, "marketplace/*.json": _listing,
             "token_ledger_snapshot.json": _wallet, "ops_entity_actions.json": _entity_actions}


def erase_seat_owners(name: str, acct: Any) -> int:
    """people/seats.json beside the seat's own holder: who entered another person's seat, and the owner's name kept with it."""
    p = _root() / "people" / "seats.json"
    who = Who(name, acct)
    return _changed(p, lambda doc: (denamed(doc, who, (("entered_by", ()), ("owner_id", ()))), doc)) if p.exists() else 0


# ── what an Owner's script set aside ──────────────────────────────────────────────────────────────────────────────
def set_aside() -> Iterator[Tuple[pathlib.Path, pathlib.Path]]:
    """(the folder that stands for a data folder, a JSON file in it) of quarantine/* and _pruned_*."""
    root, seen = _root(), set()
    for pat in SET_ASIDE:
        for d in sorted(root.glob(pat)):
            for p in sorted(d.rglob("*.json")) if d.is_dir() else ():
                if p not in seen:
                    seen.add(p)
                    yield d, p


def erase_set_aside(name: str, acct: Any) -> int:
    """The rows of the person's in every store set aside: the two tables above, and for any other store the rows a person's file
    carries (bundle.PERSON_STORES), but for those a business keeps."""
    from agentic_core.migration import bundle as B
    who, n = Who(name, acct), 0
    keys = B._keys_of(who.uid or "-", [name])
    from agentic_core.ai import logger
    for db in sorted({p for pat in SET_ASIDE for d in _root().glob(pat) for p in d.rglob("interactions.db")}):
        n += logger.erase_owner(name, db)               # the log's own rule, over a copy of it
    for d, p in set_aside():
        rel = p.relative_to(d).as_posix()

        def fits(pat: str) -> bool:
            return fnmatch.fnmatchcase(rel, pat) and rel.count("/") == pat.count("/")
        took = [s for s, r in TAKEN.items() if fits(r[0])]
        named = [s for s, r in DENAMED.items() if fits(r[0])]
        if rel == "manifest.json":                      # what a script took out of one record, kept in its own list
            n += _changed(p, lambda doc: (denamed(doc, who, DENAMED["operations_outcomes.json"][1]), doc))
        n += sum(_take(s, p, who) for s in took) + sum(_dename(s, p, who) for s in named)
        own = [r for pat, r in OWN_RULES.items() if fits(pat)]
        n += sum(r(p, who) for r in own)
        for pat, at, by, _fields in B.PERSON_STORES if not took and not named and not own else ():
            if not fits(pat):
                continue
            made, stays = p.stat().st_mtime if "*" in pat else None, WITH_A_BUSINESS.get(pat)
            if pat == "vsb_entities/*.json":            # no erasure removes a business (decision 19)
                continue

            def mine(r: Any, key: Any) -> bool:
                part = r
                for f in by:
                    f = f.split("|")[0]
                    if "." in f:
                        part, f = r.get(f.split(".")[0]) if isinstance(r, dict) else None, f.split(".")[1]
                    v = key if f == B.KEY else pathlib.PurePosixPath(rel).stem if f == B.FILE else \
                        part.get(f) if isinstance(part, dict) else None
                    if v:
                        if v in keys and keys[v] is None:
                            return True
                        if isinstance(part, dict) and part.get(who.oi.ENTITY_ACCOUNT):
                            return part[who.oi.ENTITY_ACCOUNT] == who.uid
                        return isinstance(v, str) and v in keys and who.named(who.name, when(part) or made) or who.named(
                            v, when(part) or made)
                return False

            def fn(doc: Any) -> Tuple[int, Any]:
                def goes(r: Any, key: Any) -> bool:
                    return mine(r, key) and not (stays and isinstance(r, dict) and r.get(stays))
                if at is None:
                    return _without(doc, goes, "*" in pat and isinstance(doc, dict))
                got, part = _without(doc.get(at), goes, False) if isinstance(doc, dict) and at in doc else (0, None)
                if got:
                    doc[at] = part
                return got, doc
            n += _changed(p, fn)
        if rel == "qep_circle.json":                    # a circle they taught goes whole, and what it holds of its learners' work
            n += _changed(p, lambda doc: _circles(doc, who))
        if _by_register_goes(rel):                      # and last, whoever a row that stays still names
            n += _changed(p, lambda doc: _unnamed(doc, who))
    return n


def _circles(doc: Any, who: Who) -> Tuple[int, Any]:
    if not isinstance(doc, dict):
        return 0, doc
    taught = {c.get("id") for c in doc.get("circles") or [] if isinstance(c, dict) and (
        who.named(c.get("educator_id")) or who.named(c.get("educator"), when(c)))}
    n = 0
    for part, rows in doc.items():
        if taught and isinstance(rows, list):
            doc[part] = [r for r in rows if not (isinstance(r, dict) and (r.get("circle") in taught or part == "circles" and r.get("id") in taught))]
            n += len(rows) - len(doc[part])
    return n, doc


def _by_register_goes(rel: str) -> bool:
    """Whether an erasure reaches the store a set-aside file came from: one the register keeps whole is kept whole here too."""
    from agentic_core import retention as R
    reg = R.load_register()
    rows = [e for e in reg["stores"] if e["store"] in R.entry_for(rel, reg)]
    return bool(rows) and not any(e.get("kept") for e in rows)


def _unnamed(doc: Any, who: Who) -> Tuple[int, Any]:
    """Every value and key that is the account, to the letter, replaced: a copy no page reads has no use for whose a row was, and
    the rules of its live store (a circle's learner, a listing's maker) take the same names there one by one."""
    n = 0

    def is_them(x: Any) -> bool:
        return isinstance(x, str) and (x in who.sure or x == who.name and who.alone)

    def walk(v: Any) -> Any:
        nonlocal n
        if is_them(v):
            n += 1
            return ERASED
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            n += sum(map(is_them, v))
            return {ERASED if is_them(k) else k: walk(x) for k, x in v.items()}
        return v
    new = walk(doc)
    return n, new


def sweep_locks(name: str, acct: Any) -> int:
    """What is left named for the person: their emptied notices file, and locks. A store named for the
    person leaves its lock's file behind, with their name or their account's id in it. Once the account is gone nothing writes such a store again (its sign-ins and keys ended first), so the lock goes too, taken before it is removed."""
    from agentic_core.config import remove_lock
    who, n = Who(name, acct), 0
    if who.uid:                                         # an emptied notices file, whose name is the account's id
        from agentic_core import notifications as nt
        try:
            p = nt._path(who.uid)
        except nt.Refused:
            p = None
        n += _changed(p, lambda doc: (1, None) if doc == nt._new() else (0, doc)) if p is not None and p.exists() else 0
    return n + sum(remove_lock(store) is True for store in _locked_names(who))


LOCKS_LEFT = ("{n} empty lock file(s) named after the account could not be removed: another program had them open. They hold nothing "
              "but the name; running the erasure again removes them")


def locks_left(name: str, acct: Any) -> int:
    """How many locks named for the person stand after sweep_locks: a program had each open for longer than it waits."""
    return len(_locked_names(Who(name, acct)))


def _locked_names(who: "Who") -> List[pathlib.Path]:
    """Every store that is gone and whose lock is named for the person."""
    out = []
    for lock in sorted(_root().rglob("*.lock")):
        store = lock.with_name(lock.name[:-len(".lock")])
        stem = pathlib.PurePosixPath(store.name).stem
        said = stem.partition("_")[2] if stem.startswith(("activity_", "prefs_")) else stem
        if not store.exists() and (said in who.sure or said == who.name and who.alone):
            out.append(store)
    return out
