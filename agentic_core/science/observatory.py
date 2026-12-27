"""G33 (merged round; W2323, P10.17 clauses 2-6) - THE OBSERVATORY: A PERSON'S OWN SAVED SEARCHES, WATCHED; WHAT A RUN
FINDS IS REPORTED, AND FOR A LIVING REVIEW PROPOSED; NOTHING IS EDITED IN PLACE.

A TOPIC is a saved P10.7 query plan (the question, the person's terms, the providers) with a CADENCE: "manual" by
default (MQ17, ruled 4 Dec: the Observatory is run by hand); "daily" or "weekly" only as N04's job kind
science_observe (agentic_core/organism/jobs.py), whose switch auto_science_observe is the Owner's and OFF by default:
setting a schedule while it is off is refused, and nothing scheduled runs while it is off. A scheduled run asks each
provider at the scheduled priority with the person as its principal, so a fetched provider's request draws on the same
token buckets behind every interactive one (search.run's priority); the held providers send nothing at all.

A RUN (run_topic) screens every text the topic carries (its title, question and terms) with the hazardous-research
screen first (agentic_core/science/hazard.py: it FAILS CLOSED, so a held or refused screen runs nothing and keeps
nothing), then runs the plan through search.run (which screens the question and the compiled query again, keeps the
records in the person's own store and writes the manifest), and reports, against the topic's previous run:
  - NEW RECORDS: works not seen by an earlier run of this topic (the first run is the baseline, said so);
  - PREPRINT-TO-PUBLICATION LINKS: a preprint whose provider names its published version (arXiv's DOI), not reported
    before;
  - STATUS CHANGES on sources the person HOLDS (their evidence store, in the topic's scope): a retraction, correction
    or expression of concern a provider now gives on a work the store held with a better status before this run; and
    a trial registration whose registry status changed since the previous run;
  - for a WATCHED LIVING REVIEW (watch: {"review": id}, the person's own), an UPDATE PROPOSAL made by the review's
    own propose_update (P10.13): the person accepts it (a new version) or dismisses it; no version is edited;
  - for a WATCHED DOSSIER (watch: {"dossier": id}, the person's own; G63, FU-2765), a PROPOSED NEW VERSION drawn from the
    dossier's same inputs as they are at the run (dossier.propose: assembled again from the person's records, nothing
    searched for it), made only when it differs from the latest version; the person accepts it (dossier.remake appends
    the version) or dismisses it; no version is edited.
A NOTICE of the run goes only through the platform's one notification centre (agentic_core/notifications.py, W2205),
in-app, as its kind "science_observatory_run" (off until the person switches it on; ids and counts only, never a
title or a record's words): never e-mail or anything outside the platform.

THE STORE: the person's own Science evidence file (agentic_core/science/evidence.py), its map "observatory", under its
store_lock: so the account id, the entity scope (check_scope) and erasure (the file whole) are that store's. The
schedule's index (data/science/observatory_due.json: each scheduled topic's owner key, topic id and next time, ids and
times only) is written under its own store_lock; an entry whose topic is gone is dropped when read.

No model reads, matches, decides or approves anything here; a person accepts or dismisses every proposal."""
from __future__ import annotations

import copy
import datetime
import re
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.science import evidence, hazard, search

CADENCES = {"manual": None, "daily": 1, "weekly": 7}
JOB_KIND = "science_observe"
MAP = "observatory"
RUNS_KEPT = 50
_TOPIC = re.compile(r"obs-[0-9a-f]{16}")
NOTICE_KIND = "science_observatory_run"
NOTICE_TEMPLATE = "Observatory topic {topic} was run: {new} new records, {changes} status changes"
NOTICE_LINK = "/science?tab=manage"
FIRST_RUN = "the first run of this topic: every record it found is its baseline, so none is reported as new"
SWITCH_OFF = ("scheduled Observatory runs are off: the Owner's switch auto_science_observe is off, so this topic runs "
              "only by hand")
#  G63 (FU-2765): a dossier is watched; this sentence is kept for the page's older answers and is no longer raised
DOSSIER_NOT_WATCHED = ("a dossier (P10.14) is assembled from records at one time and is not watched: watch the review "
                       "it draws on, and make the dossier again (a new version) from what you accept")
NOT_EDITED = "nothing is edited in place: an update proposal is accepted or dismissed by the person"
DUE_STORE = ("science", "observatory_due.json")


class Refused(ValueError):
    pass


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def register_kind() -> Dict[str, Any]:
    """The notice kind in the centre's registry (one call per process), this module its only emitter."""
    from agentic_core import notifications as nt
    row = nt.KINDS.get(NOTICE_KIND)
    if row is None:
        return nt.register(NOTICE_KIND, NOTICE_TEMPLATE, (__name__,), label="Observatory topic run")
    if row.get("emitters") != (__name__,) or row.get("template") != NOTICE_TEMPLATE:
        raise RuntimeError(f"the centre's kind {NOTICE_KIND} is not the one the Observatory registers")
    return row


register_kind()


def _texts(topic: Dict[str, Any]) -> List[str]:
    return [str(x) for x in [topic.get("title"), topic.get("question")] + list(topic.get("terms") or []) if x]


def _screen(texts: List[str]) -> Dict[str, Any]:
    """Every text of the topic screened (fails closed): held or refused raises Refused with the screen's sentence."""
    got = hazard.screen(texts, "question")
    if got["outcome"] != "not_refused":
        raise Refused(got["said"])
    return {"outcome": got["outcome"], "said": got["said"]}


def _switch_on() -> bool:
    from agentic_core.organism import jobs
    try:
        return bool(jobs._switch_on(jobs.JOB_KINDS[JOB_KIND]["switch"]))
    except Exception:                                   # noqa: BLE001 - a switch that cannot be read is off
        return False


def _topics(doc: Dict[str, Any]) -> Dict[str, Any]:
    obs = doc.setdefault(MAP, {"topics": {}})
    if not isinstance(obs, dict) or not isinstance(obs.get("topics"), dict):
        raise evidence.Refused("store_shape", "the Observatory's topics in this file are not a map")
    return obs["topics"]


def _find(doc: Dict[str, Any], scope, topic_id: str) -> Dict[str, Any]:
    if not isinstance(topic_id, str) or not _TOPIC.fullmatch(topic_id):
        raise evidence.Unknown("topic")
    t = (doc.get(MAP) or {}).get("topics", {}).get(topic_id) if isinstance(doc.get(MAP), dict) else None
    if not isinstance(t, dict) or (scope is not evidence.ANY and t.get("vsb_id") != scope):
        raise evidence.Unknown("topic")
    return t


def _check(title: Any, question: Any, terms: Any, providers: Any) -> Dict[str, Any]:
    if not isinstance(question, str) or not question.strip() or len(question) > 2000:
        raise Refused("a topic names the person's question (1 to 2000 characters)")
    title = (title if isinstance(title, str) else "").strip()[:200] or question.strip()[:80]
    if not isinstance(terms, list) or not terms or len(terms) > 20 or \
            not all(isinstance(x, str) and x.strip() and len(x) <= 200 for x in terms):
        raise Refused("a topic names 1 to 20 terms of the person's, each at most 200 characters")
    known = list(search._adapters())
    provs = list(providers or ["crossref", "europepmc"])
    if not provs or len(set(provs)) != len(provs) or any(p not in known for p in provs):
        raise Refused(f"a topic's providers are some of {', '.join(known)}")
    return {"title": title, "question": question.strip(), "terms": [x.strip() for x in terms], "providers": provs}


def create_topic(owner_id: Optional[str], vsb_id, *, question: str, terms: List[str], title: str = "",
                 providers: Optional[List[str]] = None, watch: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A topic saved in the person's own store, its texts screened first (nothing is kept when held or refused). Its
    cadence is manual: a schedule is set apart (schedule()), and only while the Owner's switch is on."""
    scope = evidence.check_scope(owner_id, vsb_id)
    t = _check(title, question, terms, providers)
    screen = _screen(_texts(t))
    w = None
    if watch:
        if not isinstance(watch, dict) or set(watch) - {"review", "dossier"} or len(watch) != 1:
            raise Refused("a topic watches one living review (review: its id) or one dossier (dossier: its id), or "
                          "nothing")
        if "dossier" in watch:
            from agentic_core.science import dossier
            d = dossier.get(owner_id, scope, watch["dossier"])      # the person's own, in this scope, or unknown
            w = {"dossier": d["id"]}
        else:
            from agentic_core.science import review
            r = review._find(evidence.read(owner_id), watch["review"], review._person(review.person(owner_id)),
                             owner_only=True)
            if r.get("vsb_id") != scope:
                raise evidence.Unknown("review")
            w = {"review": r["id"]}
    tid = f"obs-{uuid.uuid4().hex[:16]}"
    topic = {"id": tid, "vsb_id": scope, **t, "cadence": "manual", "watch": w, "created_at": _iso(_now()),
             "screen": screen, "seen": {}, "runs": [], "last_run_at": None, "next_due_at": None}

    def put(doc):
        _topics(doc)[tid] = copy.deepcopy(topic)
        return copy.deepcopy(topic)
    return evidence.mutate(owner_id, put)


def list_topics(owner_id: Optional[str], vsb_id) -> List[Dict[str, Any]]:
    scope = evidence.check_scope(owner_id, vsb_id)
    doc = evidence.read(owner_id)
    obs = doc.get(MAP) if isinstance(doc.get(MAP), dict) else {}
    out = [view(t) for t in (obs.get("topics") or {}).values()
           if isinstance(t, dict) and (scope is evidence.ANY or t.get("vsb_id") == scope)]
    return sorted(out, key=lambda t: t["created_at"])


def view(t: Dict[str, Any]) -> Dict[str, Any]:
    """A topic as its owner reads it: its plan, cadence, watch and runs (the seen table is the comparison's own)."""
    return {k: copy.deepcopy(t.get(k)) for k in ("id", "vsb_id", "title", "question", "terms", "providers", "cadence",
                                                 "watch", "created_at", "last_run_at", "next_due_at", "runs")}


def get_topic(owner_id: Optional[str], vsb_id, topic_id: str) -> Dict[str, Any]:
    scope = evidence.check_scope(owner_id, vsb_id)
    return view(_find(evidence.read(owner_id), scope, topic_id))


# ── a run ───────────────────────────────────────────────────────────────────────────────────────────────────────────
class _Recording:
    """An adapter as given, every record it answered kept in memory for this run's comparison only (registrations
    and relations included, which the store does not keep)."""

    def __init__(self, inner: Any, name: str, into: List[Dict[str, Any]]):
        self._inner, self._name, self._into = inner, name, into
        self.DECLARED = getattr(inner, "DECLARED", {})

    def search(self, plan, **kw):
        got = self._inner.search(plan, **kw)
        for r in got.get("records") or []:
            self._into.append({"provider": self._name, "record": copy.deepcopy(r)})
        return got

    def __getattr__(self, name):
        return getattr(self._inner, name)


def work_key(source: Dict[str, Any]) -> Optional[str]:
    """One key per work across runs: its DOI, else PMID, else arXiv id, else a provider's own id."""
    ids = (source or {}).get("ids") or {}
    for k in ("doi", "pmid", "arxiv"):
        if ids.get(k):
            return f"{k}:{evidence.normalise_doi(ids[k]) if k == 'doi' else ids[k]}"
    for p, v in sorted((ids.get("provider_ids") or {}).items()):
        if v:
            return f"{p}:{v}"
    return None


def _value(x: Any) -> Any:
    return x.get("value") if isinstance(x, dict) else x


def _held_status(doc: Dict[str, Any], scope, source: Dict[str, Any]) -> List[Dict[str, Any]]:
    ids = evidence._ids(source.get("ids"))
    return [r for r in doc["sources"].values()
            if isinstance(r, dict) and r.get("vsb_id") == scope and evidence._same_work(r, ids)]


_BAD = ("retracted", "expression_of_concern", "corrected")


def run_topic(user: Any, owner_id: Optional[str], vsb_id, topic_id: str, *, adapters: Optional[Dict[str, Any]] = None,
              scheduled: bool = False, now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """One run of a topic (see the module's words): screened first, searched, compared, proposed and noticed; the
    run's report kept on the topic. A held or refused screen answers its sentence and keeps nothing."""
    scope = evidence.check_scope(owner_id, vsb_id)
    t = copy.deepcopy(_find(evidence.read(owner_id), scope, topic_id))
    scope = t["vsb_id"]
    if scheduled and (t.get("cadence") == "manual" or not _switch_on()):
        raise Refused(SWITCH_OFF if not _switch_on() else "this topic is run by hand only (its cadence is manual)")
    _screen(_texts(t))
    ad = dict(adapters) if adapters is not None else search._adapters()
    caught: List[Dict[str, Any]] = []
    wrapped = {k: _Recording(ad[k], k, caught) for k in t["providers"] if k in ad}
    before = evidence.read(owner_id)
    p = search.plan(t["question"], t["terms"], providers=t["providers"], rows=20)
    got = search.run(user, scope, p, adapters=wrapped, use_cache=False,
                     priority="scheduled" if scheduled else "interactive")
    if got.get("state") != "searched":
        raise Refused(got.get("said") or "the search did not run")
    at = _iso(now or _now())
    first = not t.get("runs")
    seen = t.get("seen") or {}
    new, links, changes, registrations, keys_now = [], [], [], [], {}
    #  G152 (FU-3013): the topic's store keeps nothing of a record whose provider does not permit its metadata to be kept,
    #  so such a record is not compared; the report says how many, and the person who ran it is shown them
    from agentic_core.science.providers import not_keepable
    asked: Dict[str, bool] = {}
    n_caught = len(caught)
    caught = [c for c in caught if not not_keepable(c["record"], asked)]
    not_compared = n_caught - len(caught)
    for c in caught:
        rec, src = c["record"], c["record"].get("source") or {}
        key = work_key(src)
        if not key:
            continue
        entry = keys_now.setdefault(key, {"provider": c["provider"], "title": _value(src.get("title")),
                                          "registration": None, "preprint_of": None})
        if key not in seen and not first and not any(n["key"] == key for n in new):
            new.append({"key": key, "title": _value(src.get("title")), "provider": c["provider"]})
        for rel in rec.get("relations") or []:
            if rel.get("kind") == "is_preprint_of" and rel.get("doi"):
                entry["preprint_of"] = rel["doi"]
                if (seen.get(key) or {}).get("preprint_of") != rel["doi"]:
                    held = any(evidence._same_work(s, {"doi": rel["doi"]}) for s in before["sources"].values()
                               if isinstance(s, dict) and s.get("vsb_id") == scope)
                    links.append({"preprint": key, "publication_doi": rel["doi"], "said_by": rel.get("said_by"),
                                  "publication_held": held})
        reg = _value(rec.get("registration"))
        if reg:
            entry["registration"] = reg
            was = (seen.get(key) or {}).get("registration")
            if was and was != reg:
                registrations.append({"key": key, "title": entry["title"], "from": was, "to": reg,
                                      "said_by": (rec.get("registration") or {}).get("said_by")})
        st = (src.get("status") or {}).get("state")
        if st in _BAD:
            for h in _held_status(before, scope, src):
                old = (h.get("status") or {}).get("state")
                order = ("retracted", "expression_of_concern", "corrected", "none_known", "not_checked")
                if old in order and order.index(st) < order.index(old) and \
                        not any(x["source_id"] == h["id"] and x["to"] == st for x in changes):
                    changes.append({"source_id": h["id"], "title": _value(h.get("title")), "from": old, "to": st,
                                    "said_by": (src.get("status") or {}).get("said_by"),
                                    "notice_id": (src.get("status") or {}).get("notice_id")})
    proposal = None
    if (t.get("watch") or {}).get("review") and new:
        from agentic_core.science import review
        try:
            #  G33 review 1: a scheduled run's proposal asks at the scheduled priority, as the run's own search does
            prop = review.propose_update(user, owner_id, t["watch"]["review"], review.person(owner_id),
                                         adapters=ad, priority="scheduled" if scheduled else "interactive")
            proposal = {"review": t["watch"]["review"], "proposal_id": prop["id"], "said": prop["said"],
                        "state": prop["state"], "nothing_edited": NOT_EDITED}
        except Exception as exc:                        # noqa: BLE001 - said, never guessed
            proposal = {"review": t["watch"]["review"], "proposal_id": None,
                        "said": f"no update proposal was made: {getattr(exc, 'detail', None) or exc}"}
    if (t.get("watch") or {}).get("dossier"):
        from agentic_core.science import dossier
        try:
            prop = dossier.propose(owner_id, scope, t["watch"]["dossier"], topic_id=topic_id)
            proposal = {**prop, "nothing_edited": NOT_EDITED}
        except Exception as exc:                        # noqa: BLE001 - said, never guessed
            proposal = {"dossier": t["watch"]["dossier"], "proposal_id": None,
                        "said": f"no new version was proposed: {getattr(exc, 'detail', None) or exc}"}
    n_changes = len(changes) + len(registrations)
    notice = _notice(owner_id, topic_id, len(new), n_changes)
    report = {"at": at, "by": "the schedule" if scheduled else "the person", "retrieval_id": got["id"],
              "first": first, "new": new, "preprint_links": links, "status_changes": changes,
              "registration_changes": registrations, "proposal": proposal, "notice": notice,
              "searched": got.get("said"), "not_compared": not_compared,
              "said": (FIRST_RUN if first else
                       f"{len(new)} new records, {len(links)} preprint-to-publication links, {n_changes} status "
                       f"changes on records held or registrations watched")
              + (f"; {not_compared} records not compared: their provider's metadata may not be kept here, so a change "
                 f"only that provider says (a retraction among them) is not noticed by this topic"
                 if not_compared else "")}

    def put(doc):
        tt = _find(doc, scope, topic_id)
        s = tt.setdefault("seen", {})
        for k, e in keys_now.items():
            prev = s.get(k) or {}
            s[k] = {"first_at": prev.get("first_at") or at, "registration": e["registration"] or prev.get("registration"),
                    "preprint_of": e["preprint_of"] or prev.get("preprint_of")}
        tt["runs"] = (tt.get("runs") or [])[-(RUNS_KEPT - 1):] + [copy.deepcopy(report)]
        tt["last_run_at"] = at
        days = CADENCES.get(tt.get("cadence"))
        tt["next_due_at"] = _iso((now or _now()) + datetime.timedelta(days=days)) if days else None
        return copy.deepcopy(report)
    out = evidence.mutate(owner_id, put)
    _due_put(owner_id, topic_id, _find(evidence.read(owner_id), scope, topic_id).get("next_due_at"))
    return out if scheduled else {**out, "shown_records": got.get("shown_records") or []}


def _notice(owner_id: Optional[str], topic_id: str, new: int, changes: int) -> str:
    """The run's notice, in-app only, through the one centre: stored only when sign-in is on and the person switched
    the kind on (ids and counts only)."""
    if owner_id is None:
        return "not stored: sign-in is off on this machine, so no notice is kept for a person"
    from agentic_core import notifications as nt
    try:
        n = nt.emit(owner_id, NOTICE_KIND, {"topic": topic_id, "new": new, "changes": changes}, link=NOTICE_LINK)
    except Exception as exc:                            # noqa: BLE001 - a notice not stored is said
        return f"not stored: {getattr(exc, 'detail', None) or exc.__class__.__name__}"
    return f"stored in-app ({n['notice_id']})" if n else "not stored: the person has not switched this notice on"


# ── proposals: accepted or dismissed by the person ─────────────────────────────────────────────────────────────────
def decide(owner_id: Optional[str], vsb_id, topic_id: str, proposal_id: str, decision: str) -> Dict[str, Any]:
    """The person's decision on an update proposal a run of this topic made for its watched review: accepted (the
    review's new version) or dismissed (the run unchanged). Nothing else edits the review."""
    if decision not in ("accept", "dismiss"):
        raise Refused("the decision is accept or dismiss")
    t = get_topic(owner_id, vsb_id, topic_id)
    did = (t.get("watch") or {}).get("dossier")
    if did:                                             # G63 (FU-2765): a watched dossier's proposal
        if not any((r.get("proposal") or {}).get("proposal_id") == proposal_id for r in t["runs"]):
            raise evidence.Unknown("proposal")
        from agentic_core.science import dossier
        return (dossier.accept_proposal(owner_id, t["vsb_id"], did, proposal_id) if decision == "accept"
                else dossier.dismiss_proposal(owner_id, t["vsb_id"], did, proposal_id))
    rid = (t.get("watch") or {}).get("review")
    if not rid or not any((r.get("proposal") or {}).get("proposal_id") == proposal_id for r in t["runs"]):
        raise evidence.Unknown("proposal")
    from agentic_core.science import review
    by = review.person(owner_id)
    return (review.accept_update(owner_id, rid, proposal_id, by) if decision == "accept"
            else review.dismiss_update(owner_id, rid, proposal_id, by))


# ── the schedule: N04's job kind science_observe, its switch the Owner's ───────────────────────────────────────────
def schedule(owner_id: Optional[str], vsb_id, topic_id: str, cadence: str,
             now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """A topic's cadence set by its owner: manual always; daily or weekly only while the Owner's switch is on (else
    refused, nothing changed)."""
    if cadence not in CADENCES:
        raise Refused(f"the cadence is one of {', '.join(CADENCES)}")
    if cadence != "manual" and not _switch_on():
        raise Refused(SWITCH_OFF)
    scope = evidence.check_scope(owner_id, vsb_id)
    at = now or _now()

    def put(doc):
        tt = _find(doc, scope, topic_id)
        tt["cadence"] = cadence
        days = CADENCES[cadence]
        tt["next_due_at"] = _iso(at) if days and not tt.get("last_run_at") else (
            _iso(at + datetime.timedelta(days=days)) if days else None)
        return view(tt)
    out = evidence.mutate(owner_id, put)
    _due_put(owner_id, topic_id, out["next_due_at"])
    return out


def _due_path():
    from agentic_core.config import data_path
    return data_path(*DUE_STORE)


def _due_put(owner_id: Optional[str], topic_id: str, next_at: Optional[str]) -> None:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    p = _due_path()
    key = f"{evidence.owner_key(owner_id)}:{topic_id}"
    with store_lock(p):
        doc = read_json_strict(p, missing=lambda: {"topics": {}}, expect=dict)
        topics = doc.setdefault("topics", {})
        if next_at:
            topics[key] = {"next_at": next_at}
        elif key in topics:
            del topics[key]
        else:
            return
        atomic_write_json(p, doc)


def due_entries(now: Optional[datetime.datetime] = None) -> List[str]:
    from agentic_core.config import read_json_strict
    p = _due_path()
    if not p.exists():
        return []
    doc = read_json_strict(p, missing=dict, expect=dict)
    at = _iso(now or _now())
    return sorted(k for k, v in (doc.get("topics") or {}).items()
                  if isinstance(v, dict) and isinstance(v.get("next_at"), str) and v["next_at"] <= at)


def due() -> bool:
    """jobs.DUE: a scheduled topic is due and the Owner's switch is on."""
    return _switch_on() and bool(due_entries())


async def run_job(job: Dict[str, Any], check) -> str:
    """science_observe's runner: each due topic run once at the scheduled priority, as its owner (the principal); an
    entry whose topic or owner is gone is dropped. Says what it ran, never a topic's words."""
    import asyncio
    from agentic_core.science import runs as _runs
    if not _switch_on():
        return "nothing run: " + SWITCH_OFF
    ran, dropped, refused = 0, 0, 0
    for key in due_entries():
        check()
        okey, _, tid = key.partition(":")
        try:
            owner_id = _runs._owner_of_key(okey)
            user = None
            if owner_id is not None:
                from agentic_core.auth import owner_ids
                user = owner_ids.account_by_id(owner_id)
                if not isinstance(user, dict):
                    raise evidence.Unknown("account")
            await asyncio.to_thread(run_topic, user, owner_id, evidence.ANY, tid, scheduled=True)
            ran += 1
        except (evidence.Unknown, _runs.Refused):
            _due_drop(key)
            dropped += 1
        except (Refused, evidence.Refused):
            #  a scheduled run refused (a held screen, the switch, a manual cadence) is tried again only at its next
            #  time, never every beat
            _due_push(key)
            refused += 1
    return f"science_observe: {ran} topics run, {refused} refused, {dropped} gone and dropped"


def _due_drop(key: str) -> None:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    p = _due_path()
    with store_lock(p):
        doc = read_json_strict(p, missing=lambda: {"topics": {}}, expect=dict)
        if key in (doc.get("topics") or {}):
            del doc["topics"][key]
            atomic_write_json(p, doc)


def erase_due(owner_id: str) -> int:
    """FU-3826 - an erased person's rows of the index: each stands under a digest of their account's id, and one left behind
    would stay for good while the Owner's switch is off."""
    if not _due_path().exists():
        return 0
    keys = [k for k in _due_keys() if k.partition(":")[0] == evidence.owner_key(owner_id)]
    for k in keys:
        _due_drop(k)
    return len(keys)


def _due_keys() -> List[str]:
    from agentic_core.config import read_json_strict
    return list((read_json_strict(_due_path(), missing=dict, expect=dict).get("topics") or {}))


def _due_push(key: str, days: int = 1) -> None:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    p = _due_path()
    with store_lock(p):
        doc = read_json_strict(p, missing=lambda: {"topics": {}}, expect=dict)
        if key in (doc.get("topics") or {}):
            doc["topics"][key] = {"next_at": _iso(_now() + datetime.timedelta(days=days))}
            atomic_write_json(p, doc)
