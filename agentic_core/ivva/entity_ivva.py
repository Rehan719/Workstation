"""EACH ENTITY'S OWN IVVA (G130, P18.18; rows FU-3232..FU-3239, placeholders renumbered at the landing).

ONE AGENCY, ONE STORE. This is G119a/b's agency scoped to one entity (wave4.md G119: "G130 scopes the same kinds to one
entity"), not a second agency: its runs, its switch records and its prepared review requests are records of the one
runs store (agentic_core/ivva/agency.py, data_path("ivva", "runs.json")), each carrying the entity's id as its
"scope"; its evidence is the entity's own evidence store (agentic_core/assurance/entity.py append_evidence, E0-E3);
its job is a kind on the one queue (agentic_core/organism/jobs.py: ivva.entity_check, under the Owner's switch
auto_ivva, OFF), claimed only by the Owner's IVVA worker (agentic_core/ivva/worker.py), never by the beat.

  1. THE SEAT-SET (FU-3232). The entity's IVVA seat-set is read from G109's designer (agentic_core/org/design.py: its
     design's ivva and ivva_seat roles - IVVA_CORE, and the regulatory, domain and supply-chain seats its record calls
     for), proportionate to its surface and data classes, from G107's one catalogue. It is LATENT until the entity has
     records of its own (records_of: an archetype its owner confirmed, an offer its owner recorded, its own checks) and
     runs nothing until the entity's OWNER starts a run; a check whose seat is not in its seat-set is refused.
  2. ITS JOBS (FU-3232, FU-3238). A run is started by the entity's owner, a person at their own session (never a
     machine, a loop principal, an issued key, a service identity, a job running as one, an administrator who is not
     its owner, or another person: 404 for anyone who is not its owner, 403 for a machine that reached it). The job runs
     AS THAT ENTITY'S ivva identity (G111: account_kind ivva_service, scope the entity, read-only grants; made by its
     owner, POST /api/v1/org/{vsb_id}/service-identity kind ivva), read again at its claim and before it runs
     (job_refusal): the run its owner started, the owner still its owner with access, the identity this entity's own
     and live - never another entity's, never the platform's. A check reads ONLY that entity's own records
     (own_records), and a record of any other entity in its scope is refused (in_scope): nothing of another entity,
     and nothing of Workstation's own evidence, status or answers, is read.
     NO SCHEDULE unless the entity's switch (OFF) is set by that owner in person (set_switch, typing the entity's id
     back): then a change to the entity (assurance/entity.py on_write) files its checks as runs, each read again at its
     claim (the switch still on, its setter still the owner).
  3. ITS EVIDENCE (FU-3233). E0-E3 only: an entity's own IVVA is not independent of it, so nothing here is ever E4 or
     above. A check is E2 only when its planted defect turned it red (the blind went red); a check green on its plant
     is E1, never E2. Each class carries its honest label (LABELS).
     G147 (FU-3240): ITS REPOSITORY'S OWN TESTS are one of its checks (entity_repository_tests): a copy of the
     repository its owner generated is run by agentic_core/vbs/entity_repo.py run_tests_in_box (P18.10's box: network
     none, the copy read-only), then a second copy with ONE DEFECT PLANTED FOR ITS ARCHETYPE'S KIT (KIT_PLANTS), which
     must turn that kit's own workflow test red. Where the box cannot be used the run says "not evaluated" and records
     no evidence: the tests are never run outside it.
  4. HOLDS AND WHAT MAY APPLY (FU-3234, FU-3235). Its holds by construction (payment "not available", a child's data
     refused, no sharing between visitors, connect-src 'none'), read from the kits' own rules (agentic_core/vbs/
     kits.py), and which of the platform's regulatory rows (docs/REGULATORY_APPLICABILITY.json) and holds (G121's
     docs/TOUCH_CENSUS.json) MAY apply to this entity's business, from its own recorded activity: a prepared list for
     its owner, never a legal conclusion, never "applies", "exempt" or "compliant", and never the platform's status (a
     platform row resolved leaves the entity's view unchanged: the status is not read).
  5. REVIEW REQUESTS (FU-3236). Prepared packs, one per professional kind, for the entity's owner to send to outside
     reviewers THEMSELVES: nothing is sent by Workstation, and no reviewer is named. "sent", "answered" (with the
     answer document's sha256) and "recorded" are the entity owner's acts only; an AI seat, a machine or a job running
     as a service identity writing any of them is refused. No personal data in the entity's record means no DPIA
     request. Each question carries G124's fields (outside_review.QUESTION_FIELDS) and passes G124's own checks of a
     draft (FU-3240, G147): no answer, no claim, no name, no host, no fact IVVA already holds asked again.

No external model, nothing outward, no switch flipped, no name, email, address or model id. Nothing here approves,
releases, signs, decides or closes anything.
"""
from __future__ import annotations

import copy
import json
import pathlib
import re
import shutil
import tempfile
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.ivva import agency as A
from agentic_core.ivva import job_limits

ROOT = pathlib.Path(__file__).resolve().parents[2]
JOB_KIND = "ivva.entity_check"
RUN_KIND = "entity_check"
SWITCH_KIND = "entity_switch"
REQUEST_KIND = "entity_review_request"
OWN_CLASSES = ("E0", "E1", "E2", "E3")
NOT_INDEPENDENT = ("an entity's own IVVA is not independent of the entity: its evidence is E0-E3 only, never E4 or "
                   "above, and none of it is independently verified")
LABELS = {"E0": "recorded, not checked",
          "E1": "inspected by the entity's own IVVA; its planted defect did not turn the check red, so no more than "
                "an inspection",
          "E2": "the entity's own check, shown red on its planted defect and green on the record",
          "E3": "an executed observation of the entity's own"}
DRAFT_HEAD = "DRAFT - not advice, not a professional's view"
MAY_SAID = ("may apply: a list prepared for the entity's owner to take to a professional. It is not a legal "
            "conclusion and states none")
NOTHING_SENT = ("nothing is sent by Workstation: the entity's owner sends a request to a reviewer of their choosing "
                "themselves, and records here that they did")
LINE = "the entity's owner"
NOT_EVALUATED = "not evaluated"                         # G147: a run that could not be made here; no evidence recorded
REQUEST_STATES = ("prepared", "sent", "answered", "recorded")
OWNER_ACTS = REQUEST_STATES[1:]
DIGEST = re.compile(r"[0-9a-f]{64}")

NOT_FOUND = "No entity was found by that id."
PERSON_ONLY = ("Refused: the entity's own IVVA is started, switched and answered by the entity's owner, a person at "
               "their own session - never a machine, a loop principal, an issued key, a service identity, an AI seat "
               "or a job running as one. Nothing was changed.")
NO_RECORDS = ("The entity's IVVA seat-set is latent: the entity has no records of its own yet (an archetype its owner "
              "confirmed, an offer its owner recorded, or its own checks). Nothing was started.")
NO_IDENTITY = ("The entity has no live ivva identity, so its IVVA runs nothing: its owner makes one (POST "
               "/api/v1/org/{vsb_id}/service-identity with kind ivva, typing the entity's id back). Nothing was "
               "started.")
SCOPE_REFUSED = "refused: a record of another entity is in this entity's IVVA scope; its IVVA reads its own records only"


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── the entity, read by id ─────────────────────────────────────────────────────────────────────────────────────
def _load(vsb_id: str) -> Optional[Dict[str, Any]]:
    from agentic_core.api import vsb as _vsb
    try:
        ent = _vsb._load_vsb(str(vsb_id))
    except (OSError, ValueError):
        return None
    return ent if isinstance(ent, dict) and ent.get("vsb_id") == vsb_id else None


def _owner(vsb_id: str, user: Any) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """The entity and the person acting, when they are its owner at their own session; else Refused (404 for anyone
    who is not its owner, so another's entity is answered as an id that names none; 403 for a machine)."""
    from agentic_core.auth import entity_service as es, owner_ids
    from agentic_core.auth.core import auth_enabled
    vid = str(vsb_id)
    if not es.SCOPE_RE.fullmatch(vid) or vid == es.PLATFORM:
        raise Refused(404, NOT_FOUND)
    u = user if isinstance(user, dict) else None
    why = es.owner_refusal(vid, u)
    if why == "not found":
        raise Refused(404, NOT_FOUND)
    if why:
        raise Refused(403, PERSON_ONLY)
    from agentic_core.org import design as D
    if D.is_machine(u):
        raise Refused(403, PERSON_ONLY)
    ent = _load(vid)
    if ent is None:
        raise Refused(404, NOT_FOUND)
    uid = owner_ids.account_id_of(u) if auth_enabled() else None
    if auth_enabled() and not uid:
        raise Refused(403, PERSON_ONLY)
    return ent, {"kind": "person", "account": uid or A.SINGLE_USER, "as": LINE}


def _still_owner(vsb_id: str, account: str, users: Dict[str, Any]) -> Optional[str]:
    """Why the account that started (or switched) this entity's IVVA is no longer its owner with access, or None."""
    from agentic_core.auth import core, entity_service as es, owner_ids
    if account == A.SINGLE_USER:
        return ("refused: started with sign-in off and sign-in is on now; the entity's owner starts it again"
                if core.auth_enabled() else None)
    person = next((a for a in users.values() if isinstance(a, dict) and a.get("user_id") == account), None)
    ent = _load(vsb_id)
    if person is None or not es.is_person(person) or core.access_revoked(person) or ent is None \
            or not owner_ids.is_owner(person, ent):
        return "refused: the person who started this run is no longer the entity's owner with access; it runs nothing"
    return None


# ── its records, and its seat-set ──────────────────────────────────────────────────────────────────────────────
def records_of(ent: Dict[str, Any]) -> List[str]:
    """The entity's own records an IVVA run could verify (none at birth)."""
    from agentic_core.assurance import entity as AE
    from agentic_core.vbs import kits
    out = []
    if kits.confirmation(ent):
        out.append("its application archetype, confirmed by its owner")
    if isinstance(ent.get("offer"), dict) and ent["offer"].get("by_person") is True:
        out.append("its offer, recorded by its owner")
    if AE.valid_id(ent.get("vsb_id")) and any(isinstance(e, dict) and e.get("kind") == "own_check"
                                             for e in AE.evidence(ent["vsb_id"])):
        out.append("its own checks")
    return out


def entity_runs(vsb_id: str, kind: str = RUN_KIND) -> List[Dict[str, Any]]:
    return [r for r in A.runs() if r.get("kind") == kind and r.get("scope") == vsb_id]


def seat_set(ent: Dict[str, Any]) -> Dict[str, Any]:
    """The entity's IVVA seat-set from G109's designer: its design's, or the designer's reading of its record for an
    entity born before it. Latent until it has records; active only for runs its owner starts."""
    from agentic_core.org import design as D
    rec, basis = D.current(ent), "its organisation design (G109's designer, at its birth)"
    if rec is None:
        rec, basis = D.design(ent), ("G109's designer's reading of its record (it was born before the designer; "
                                     "nothing is written)")
    seats = [{"seat_id": r["seat_id"], "title": r.get("title"), "tier": r["tier"], "design_state": r.get("state")}
             for r in rec.get("roles") or [] if r.get("tier") in ("ivva", "ivva_seat")]
    recs = records_of(ent)
    owner_runs = [r for r in entity_runs(ent["vsb_id"]) if (r.get("started_by") or {}).get("kind") in
                  ("person", SWITCH_KIND)]
    state = ("latent: the entity has no records of its own yet" if not recs else
             "active for the runs its owner starts" if owner_runs else
             "latent: the entity has records; its owner starts its first run")
    return {"seats": seats, "seat_ids": sorted(s["seat_id"] for s in seats if s["tier"] == "ivva_seat"),
            "not_in_set": [n.get("seat_id") for n in rec.get("not_in_set") or []
                           if str(n.get("seat_id", "")).startswith("ivva_")],
            "state": state, "records": recs, "basis": basis, "line": LINE,
            "activated_by": "the entity's owner only: a run its owner starts; nothing activates it by itself"}


def identity(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.auth import core, entity_service as es
    try:
        _n, acct = es.find(core._load_users_strict(), vsb_id, es.IVVA_KIND)
    except Exception:                                   # noqa: BLE001 - a store not read whole is said, never guessed
        return {"made": None, "live": False, "said": "the users store could not be read whole"}
    return {"scope": vsb_id, "made": acct is not None, "live": bool(acct is not None and not es.access_revoked(acct)),
            "grants_are": "read only", "made_by": "the entity's owner (POST /api/v1/org/{vsb_id}/service-identity, "
                                                  "kind ivva)"}


# ── what a check reads: the entity's own records, and nothing else ────────────────────────────────────────────
def own_records(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.assurance import entity as AE
    from agentic_core.vbs import kits
    ent = _load(vsb_id) or {}
    return {"vsb_id": vsb_id,
            "entity": {k: copy.deepcopy(ent.get(k)) for k in ("vsb_id", "domain", "app_archetype", "offer")},
            "evidence": [e for e in (AE.evidence(vsb_id) if AE.valid_id(vsb_id) else []) if isinstance(e, dict)],
            "kit": {"csp": kits.CSP, "payment": kits.PAYMENT, "payment_none": kits.PAYMENT_NONE,
                    "adult_age": kits.ADULT_AGE, "device": kits.DEVICE_STATEMENT},
            "facts": entity_facts(ent) if ent else {}}


def in_scope(view: Dict[str, Any], vsb_id: str) -> None:
    """Refuses (Refused 403) a view holding any record that is not this entity's own."""
    named = [view.get("vsb_id"), (view.get("entity") or {}).get("vsb_id")]
    named += [e.get("of") for e in view.get("evidence") or []]
    if "repository" in view:                            # G147: a repository whose manifest names another entity
        named.append((view["repository"] or {}).get("vsb_id"))
    if any(n != vsb_id for n in named):
        raise Refused(403, SCOPE_REFUSED)


# ── the checks (each read-only; each with the defect it plants) ────────────────────────────────────────────────
def _c_holds(view: Dict[str, Any]) -> List[str]:
    k, f = view["kit"], []
    if "connect-src 'none'" not in k["csp"]:
        f.append("its app's page does not say connect-src 'none': the app could make a network call")
    if "not available" not in k["payment"]:
        f.append("its app does not say payment is not available")
    if not isinstance(k["adult_age"], int) or k["adult_age"] < 18:
        f.append("its app does not refuse a child's enrolment (adults only, 18 or over)")
    if "this device only" not in k["device"]:
        f.append("its app does not keep each visitor's entries on their own device: visitors could share")
    return f


def _p_holds(view: Dict[str, Any]) -> Dict[str, Any]:
    v = copy.deepcopy(view)
    v["kit"]["csp"] = v["kit"]["csp"].replace("connect-src 'none'", "connect-src *")
    return v


def _c_evidence(view: Dict[str, Any]) -> List[str]:
    from agentic_core.assurance import entity as AE
    f = []
    for e in view["evidence"]:
        if e.get("class") not in OWN_CLASSES:
            f.append(f"an evidence entry of the entity is at {str(e.get('class'))[:4]}, above E3")
        if e.get("kind") not in AE.EVIDENCE_KINDS:
            f.append(f"an evidence entry of a kind the entity cannot hold: {str(e.get('kind'))[:40]}")
    return f


def _p_evidence(view: Dict[str, Any]) -> Dict[str, Any]:
    v = copy.deepcopy(view)
    v["evidence"].append({"kind": "certification", "class": "E7", "of": view["vsb_id"]})
    return v


def _c_may_apply(view: Dict[str, Any]) -> List[str]:
    f = []
    for m in view.get("may_apply") or []:
        if re.search(r"\b(applies|exempt|compliant|not required)\b", str(m.get("said") or ""), re.I):
            f.append(f"the list states a conclusion for {m.get('row')}: it may only say 'may apply'")
        if "status" in m:
            f.append(f"the list carries the platform's status for {m.get('row')}")
    return f


def _p_may_apply(view: Dict[str, Any]) -> Dict[str, Any]:
    v = copy.deepcopy(view)
    v["may_apply"] = list(v.get("may_apply") or []) + [{"row": "planted", "said": "applies"}]
    return v


# ── G147 (FU-3240): its repository's own tests, in the box, with a blind per archetype kit ─────────────────────────
REPO_CHECK = "entity_repository_tests"
APP_SURFACES = ("webapp", "mobile")
#  each of the two runs, both inside the job's own limit with 10 s over, so that the box's stated verdict comes first
#  (G153 review: 50 s twice was inside 120 s and is not inside the measured limit)
BOX_SECONDS = (job_limits.seconds("ivva.entity_check") - 10) // 2
NO_REPOSITORY = ("The entity has no generated repository (its owner generates one: POST /api/v1/vsb/{vsb_id}/repo), so "
                 "it has no tests to run. Nothing was started.")
#  one defect a kit, in the kit's own script: (the words of agentic_core/vbs/kits.py KIT_JS, what replaces them, what it
#  breaks). A plant whose words are not in the script plants nothing: the tests stay green on it, so the check is E1
KIT_PLANTS: Dict[str, Tuple[str, str, str]] = {
    "appointments": ("db.bookings.push({ who: w,", "[].push({ who: w,", "a booking asked for is not kept"),
    "catalogue_orders": ("qty: Math.max(1, parseInt(val('or-qty'), 10) || 1)", "qty: 1",
                         "the quantity ordered is lost"),
    "courses": ("if (!(box && box.checked === true))", "if (false)", "the adults-only refusal is gone"),
    "intake_proposals": ("body: val('doc-body'), state: 'draft'", "body: val('doc-body'), state: 'final'",
                         "a proposal is kept as final before anyone marked it so"),
    "requests_reports": ("where: val('rq-where')", "where: ''", "where a fault is, is lost"),
}


class NotEvaluated(Exception):
    """The check could not be run here: nothing is recorded, and nothing is said to have passed."""


def _repo_root(vsb_id: str) -> pathlib.Path:
    from agentic_core.api import vsb as _vsb
    return pathlib.Path(_vsb._REPO_STORE) / str(vsb_id)


def has_repository(vsb_id: str) -> bool:
    return (_repo_root(vsb_id) / "manifest.json").is_file()


def repository_of(vsb_id: str) -> Dict[str, Any]:
    """The entity's own generated repository: whose its manifest says it is, and the kit of each app surface it holds."""
    root = _repo_root(vsb_id)
    try:
        owner = json.loads((root / "manifest.json").read_text(encoding="utf-8")).get("vsb_id")
    except (OSError, ValueError, AttributeError):
        raise NotEvaluated("not evaluated: the entity's repository could not be read whole (its manifest)") from None
    kits_: Dict[str, str] = {}
    for sf in APP_SURFACES:
        try:
            html = (root / sf / "index.html").read_text(encoding="utf-8")
        except (OSError, ValueError):
            continue
        m = re.search(r'<script type="application/json" id="appdata">(.*?)</script>', html, re.S)
        try:
            k = (json.loads(m.group(1)) if m else {}).get("kit") or {}
        except (ValueError, AttributeError):
            k = {}
        if isinstance(k, dict) and k.get("built") and k.get("kit"):
            kits_[sf] = str(k["kit"])
    return {"vsb_id": owner, "root": str(root), "kits": kits_, "planted": False}


def workflow_test(surface: str, kit: str) -> str:
    return f"{surface}: one {kit} workflow is completed and survives a reload"


def _run_repository_tests(repo: Dict[str, Any]) -> Dict[str, Any]:
    """A copy of the repository (its .git left out), the plant put in it when asked, its tests run in the box; the copy
    and the box's work folder are removed after. The entity's own repository is read, never written."""
    from agentic_core.sandbox import namespace
    from agentic_core.vbs import entity_repo
    where = pathlib.Path(tempfile.mkdtemp(prefix="ivva-entity-"))
    try:
        copy_, work = where / "copy", where / "work"
        work.mkdir()
        try:
            shutil.copytree(repo["root"], copy_, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        except (OSError, shutil.Error) as e:
            raise NotEvaluated(f"not evaluated: the repository could not be copied whole ({type(e).__name__})") from None
        if repo["planted"]:
            for sf, kit in repo["kits"].items():
                js = copy_ / sf / "kit.js"
                old, new, _what = KIT_PLANTS.get(kit) or ("", "", "")
                if old and js.is_file() and not js.is_symlink():
                    js.write_bytes(js.read_bytes().replace(old.encode("utf-8"), new.encode("utf-8")))
        try:
            return entity_repo.run_tests_in_box(copy_, work, timeout=BOX_SECONDS)
        except (entity_repo.Refused, namespace.Refused) as e:      # no box here, or none is made for these folders
            raise NotEvaluated(f"not evaluated: {str(getattr(e, 'detail', e))[:240]}") from None
    finally:
        shutil.rmtree(where, ignore_errors=True)


def _c_repository(view: Dict[str, Any]) -> List[str]:
    repo = view["repository"]
    out = _run_repository_tests(repo)
    lines = dict((m.group(2).strip(), m.group(1) == "ok") for m in
                 re.finditer(r"(?m)^(ok|not ok) \d+ - (.+)$", out["stdout"]))
    wanted = {workflow_test(sf, kit): sf for sf, kit in repo["kits"].items()}
    if repo["planted"]:
        #  red on the plant means the KIT'S OWN workflow test failed on every app that carries it: a changed file alone
        #  turns the repository's record of digests red, a run that did not finish turns nothing red, and neither counts
        red = [t for t in wanted if lines.get(t) is False]
        return red if wanted and len(red) == len(wanted) else []
    f = [f"its repository's test failed in the box: {t[:120]}" for t, ok in lines.items() if not ok]
    f += [f"its {sf} app's own workflow test did not run: {t[:120]}" for t, sf in wanted.items() if t not in lines]
    if not out["passed"] and not f:
        f.append("its repository's tests did not finish in the box" if out.get("timed_out") else
                 "its repository's tests did not pass in the box")
    return f


def _p_repository(view: Dict[str, Any]) -> Dict[str, Any]:
    return {**view, "repository": {**view["repository"], "planted": True}}


ENTITY_CHECKS: Dict[str, Dict[str, Any]] = {
    "entity_holds": {"what": "its holds by construction: connect-src 'none', payment not available, a child's "
                             "enrolment refused, each visitor's entries on their own device",
                     "seat": "ivva_release_readiness", "run": _c_holds, "plant": _p_holds},
    "entity_evidence_integrity": {"what": "its own evidence is its own, E0-E3, of kinds it may hold",
                                  "seat": "ivva_evidence_integrity", "run": _c_evidence, "plant": _p_evidence},
    "entity_may_apply": {"what": "what may apply to its business, prepared for its owner, with review requests; "
                                 "never a conclusion and never the platform's status",
                         "seat": "ivva_regulatory_analyst", "run": _c_may_apply, "plant": _p_may_apply,
                         "prepares": True},
    REPO_CHECK: {"what": "its repository's own tests, run in the box with the network none, with one defect planted "
                         "for its app's archetype", "seat": "ivva_release_readiness", "run": _c_repository,
                 "plant": _p_repository, "repository": True},
}


def grade(red_on_plant: bool) -> str:
    """E2 only when the planted defect turned the check red; a check green on its plant is E1, never E2."""
    return "E2" if red_on_plant else "E1"


def listing() -> List[Dict[str, Any]]:
    return [{"id": k, "what": v["what"], "seat": v["seat"], "classes": "E1, or E2 when its plant goes red"}
            for k, v in ENTITY_CHECKS.items()]


def record_evidence(vsb_id: str, cls: str, what: str) -> Dict[str, Any]:
    """The check's outcome in the entity's own evidence store; never above E3."""
    if cls not in OWN_CLASSES:
        raise Refused(409, f"refused: {NOT_INDEPENDENT}; nothing was recorded at {str(cls)[:4]}")
    from agentic_core.assurance import entity as AE
    return AE.append_evidence(vsb_id, {"kind": "own_check", "class": cls, "of": vsb_id, "what": what})


# ── what may apply, and its holds ──────────────────────────────────────────────────────────────────────────────
EU_WORDS = re.compile(r"\b(eu|europe|european union|european)\b", re.I)


def entity_facts(ent: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """The facts of the entity's recorded activity the list reads, each with where it was read."""
    from agentic_core.vbs import kits
    a = kits.archetype(ent)
    arch, dom = a["value"], str(ent.get("domain") or "").strip().lower()
    offer = isinstance(ent.get("offer"), dict) and ent["offer"].get("by_person") is True
    geo = ""
    try:
        from agentic_core.org import design as D
        g = D.read_concept(ent).get("geography") or {}
        geo = " ".join(str(q.get("quote") or "") for q in g.get("evidence") or [] if isinstance(q, dict)) \
            if isinstance(g, dict) else ""
    except Exception:                                   # noqa: BLE001 - a concept not read is said as not stated
        geo = ""
    kit = arch in kits.KITS_BUILT
    return {
        "personal_data": {"value": kit, "said": (f"its {arch} app keeps its customers' details (on their devices)"
                                                 if kit else "its record shows no app that keeps a person's details")},
        "consumers": {"value": kit or offer, "said": ("it offers to the public" if (kit or offer) else
                                                     "its record shows no offer to the public")},
        "care": {"value": dom in kits.CARE_DOMAINS, "said": f"its domain is {dom or 'not stated'}"},
        "law": {"value": dom == "law", "said": f"its domain is {dom or 'not stated'}"},
        "religious": {"value": dom in ("religion", "religious"), "said": f"its domain is {dom or 'not stated'}"},
        "eu_audience": {"value": bool(EU_WORDS.search(geo)), "said": ("its record names a European audience" if
                                                                       EU_WORDS.search(geo) else
                                                                       "its record names no European audience")},
        "shares_between_visitors": {"value": False, "said": "no: by construction, each visitor's entries stay on "
                                                            "their own device"},
        "children": {"value": False, "said": "no: by construction, a child's data is refused (courses are for adults)"},
        "payment": {"value": False, "said": "no: by construction, payment is not available"},
        "ai_in_app": {"value": False, "said": "no: its app calls no model (connect-src 'none')"},
    }


#  a platform regulatory row (docs/REGULATORY_APPLICABILITY.json) -> the fact of the entity that would make it MAY apply
ROW_FACT = {"uk-dp-dpia": "personal_data", "uk-dp-fee": "personal_data", "uk-dp-complaints": "personal_data",
            "uk-consumer-terms": "consumers", "uk-care-intended-purpose": "care", "uk-law-reserved": "law",
            "uk-osa-user-to-user": "shares_between_visitors", "uk-childrens-code": "children",
            "uk-money-simulated-wst": "payment", "uk-money-subscription": "payment",
            "uk-money-marketplace": "payment", "uk-money-custody": "payment", "uk-money-investment": "payment",
            "uk-money-tokenisation": "payment", "uk-money-swf": "payment", "eu-ai-act": "ai_in_app",
            "eu-cyber-resilience": "eu_audience"}
#  a hold's data class or activity (docs/TOUCH_CENSUS.json) -> the fact of the entity it needs
HOLD_FACT = {"religious": "religious", "care": "care", "law": "law", "children": "children", "money": "payment",
             "posted_words": "shares_between_visitors", "recording": "shares_between_visitors", "health": "care"}


def professional_kind(text: str) -> Optional[str]:
    t = str(text or "").lower()
    if t.startswith("no professional"):
        return None
    for word, kind in (("medical device", "a medical device regulatory professional"),
                       ("eu regulatory", "an EU regulatory professional"), ("solicitor", "a solicitor"),
                       ("accountant", "an accountant")):
        if word in t:
            return kind
    return "a professional of the kind the row names"


DOCS = ("docs/REGULATORY_APPLICABILITY.json", "docs/TOUCH_CENSUS.json")   # the two tracked registers read (in the image)


def _doc(rel: str) -> Dict[str, Any]:
    if rel not in DOCS:
        return {}
    try:
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def may_apply(ent: Dict[str, Any]) -> Dict[str, Any]:
    """Which of the platform's regulatory rows and holds MAY apply to this entity's business, from its own record.
    The platform's status for a row is never read: a row resolved for the platform says nothing of the entity."""
    facts = entity_facts(ent)
    rows, indicated, not_indicated, not_assessed = _doc("docs/REGULATORY_APPLICABILITY.json").get("rows") or [], \
        [], [], []
    for r in rows:
        fact = ROW_FACT.get(r.get("id"))
        base = {"row": r.get("id"), "activity": r.get("activity"), "jurisdiction": r.get("jurisdiction"),
                "obligation_class": r.get("obligation_class")}
        if fact is None:
            not_assessed.append({**base, "said": "not assessed for an entity: no rule reads its record for this row"})
        elif facts[fact]["value"]:
            indicated.append({**base, "because": facts[fact]["said"], "said": "may apply",
                              "professional_kind": professional_kind(r.get("professional"))})
        else:
            not_indicated.append({**base, "because": facts[fact]["said"], "said": "not indicated by its record"})
    ids = {m["row"] for m in indicated}
    holds = []
    for h in _doc("docs/TOUCH_CENSUS.json").get("holds") or []:
        need = [HOLD_FACT.get(c) for c in list(h.get("data_classes") or []) + [str(a).split(":")[0]
                                                                                for a in h.get("activities") or []]]
        hit = [n for n in need if n and facts.get(n, {}).get("value")]
        if hit and ids & set(h.get("rows") or []):
            holds.append({"hold": h.get("hold"), "because": facts[hit[0]]["said"],
                          "rows": sorted(ids & set(h.get("rows") or [])), "said": "may apply"})
    return {"may_apply": indicated, "not_indicated": not_indicated, "not_assessed": not_assessed,
            "holds_may_apply": holds, "facts": facts, "said": MAY_SAID,
            "status": "not read: the platform's answer for a row is the platform's, never the entity's"}


def holds_by_construction() -> List[Dict[str, str]]:
    from agentic_core.vbs import kits
    return [{"hold": "payment", "said": "not available", "by": "agentic_core/vbs/kits.py PAYMENT"},
            {"hold": "a child's data", "said": "refused: courses are for adults, 18 or over",
             "by": "agentic_core/vbs/kits.py ADULT_AGE"},
            {"hold": "sharing between visitors", "said": "none: each visitor's entries stay on their own device",
             "by": "agentic_core/vbs/kits.py DEVICE_STATEMENT"},
            {"hold": "network", "said": "connect-src 'none'" if "connect-src 'none'" in kits.CSP else "NOT SET",
             "by": "agentic_core/vbs/kits.py CSP"}]


def question(m: Dict[str, Any], run_id: str, cls: str, listed: Dict[str, Any]) -> Dict[str, Any]:
    """G147 (FU-3240) - one question in G124's fields (outside_review.QUESTION_FIELDS), read by G124's own checks of a
    draft (problems): a question they find anything on is not prepared as it stands (its quoted record is left out),
    and one they still find anything on is refused."""
    from agentic_core.ivva import outside_review as OR
    reg = f"docs/REGULATORY_APPLICABILITY.json#{m['row']}"

    def made(because: str) -> Dict[str, Any]:
        q = {"id": f"Q-{m['row']}", "kind": "regulatory row", "role": m["professional_kind"], "register": reg,
             "activity": because, "obligation": m["obligation_class"],
             "asks": ("Given what is established here, does the obligation quoted with this question apply to this "
                      f"business's activity quoted with it ({m['jurisdiction']}); and if it does, what must be in "
                      "place before the business opens to the public?"),
             "established": [{"class": "E0", "pointer": reg,
                              "says": "the platform's register names the obligation class to be asked about; its "
                                      "answer for the platform is not this entity's and is not read"},
                             {"class": cls, "pointer": f"this entity's own IVVA run {run_id}",
                              "says": "the activity quoted was read from the entity's own record"}],
             "not_asked": "what is established here: the activity the entity's own record shows",
             "unblocks": {"rows": [m["row"]], "holds": sorted(str(h["hold"]) for h in listed.get("holds_may_apply") or []
                                                              if m["row"] in h["rows"]), "release_item": None},
             "when": "when the entity's owner chooses to ask", "state": "prepared"}
        return {**q, "flags": OR.restates(q)}
    q = made(m["because"])
    if OR.problems({"questions": [q]}):
        q = made("an activity in the entity's own record, not quoted here")
    wrong = OR.problems({"questions": [q]})
    if wrong or set(q) != set(OR.QUESTION_FIELDS):
        raise Refused(409, f"refused: a review request's question is not one G124's checks pass ({(wrong or ['its fields'])[0][:120]})")
    return q


# ── review requests: prepared for its owner; its owner's acts only ─────────────────────────────────────────────
def prepare_requests(vsb_id: str, listed: Dict[str, Any], run_id: str, cls: str) -> List[str]:
    """One prepared pack per professional kind among the rows that may apply (none when nothing may; no DPIA request
    when the record shows no personal data). Kept in the one runs store, state "prepared"; nothing is sent."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for m in listed.get("may_apply") or []:
        if m.get("professional_kind"):
            groups.setdefault(m["professional_kind"], []).append(m)
    open_ = {(r.get("professional_kind"), tuple(r.get("rows") or ())) for r in entity_runs(vsb_id, REQUEST_KIND)
             if r.get("state") != "recorded"}
    made: List[Dict[str, Any]] = []
    for kind, ms in sorted(groups.items()):
        rows = tuple(sorted(m["row"] for m in ms))
        if (kind, rows) in open_:
            continue
        made.append({"id": "ivva-req-" + uuid.uuid4().hex[:12], "kind": REQUEST_KIND, "scope": vsb_id,
                     "state": "prepared", "heading": DRAFT_HEAD, "professional_kind": kind, "rows": list(rows),
                     "questions": [question(m, run_id, cls, listed) for m in ms],
                     "established": {"run": run_id, "class": cls, "label": LABELS[cls]},
                     "prepared_at": A._now(), "acts": [], "sent": NOTHING_SENT,
                     "started_by": {"kind": "ivva", "account": "the entity's ivva identity"}})
    if made:
        A._write(lambda rs: rs.extend(made))
    return [m["id"] for m in made]


def request_act(vsb_id: str, request_id: str, user: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    """The entity's owner records that they sent a request, that it was answered (the answer's sha256), or that the
    answer is recorded. Refused for anyone else, and for an AI seat, a machine or a job running as a service
    identity."""
    from agentic_core.auth import entity_service as es
    if es.acting() is not None or es.refusal(user):
        raise Refused(403, PERSON_ONLY)
    _ent, who = _owner(vsb_id, user)
    body = body if isinstance(body, dict) else {}
    to = body.get("state")
    if to not in OWNER_ACTS:
        raise Refused(422, f"the owner records one of {', '.join(OWNER_ACTS)}. Nothing was changed.")
    if to == "answered" and not (isinstance(body.get("digest"), str) and DIGEST.fullmatch(body["digest"])):
        raise Refused(422, "an answer is recorded by its document's sha256 digest. Nothing was changed.")
    out: Dict[str, Any] = {}

    def ch(rows):
        r = next((x for x in rows if x.get("id") == request_id and x.get("kind") == REQUEST_KIND
                  and x.get("scope") == vsb_id), None)
        if r is None:
            raise Refused(404, "No prepared request of this entity has that id. Nothing was changed.")
        if REQUEST_STATES.index(to) != REQUEST_STATES.index(r.get("state", "prepared")) + 1:
            raise Refused(409, f"The request is {r.get('state')}; the next act is "
                               f"{REQUEST_STATES[min(REQUEST_STATES.index(r.get('state', 'prepared')) + 1, 3)]}. "
                               "Nothing was changed.")
        act = {"state": to, "at": A._now(), "by": {"kind": "person", "account": who["account"]}}
        if to == "answered":
            act["digest"] = body["digest"]
        r.setdefault("acts", []).append(act)
        r["state"] = to
        out.update({k: r[k] for k in ("id", "state", "professional_kind", "rows")})
    A._write(ch)
    return {"request": out, "said": (NOTHING_SENT if to == "sent" else f"recorded as {to} by the entity's owner")}


# ── a run: started by the owner; the switch, set by the owner ──────────────────────────────────────────────────
def _file(vsb_id: str, check: str, started_by: Dict[str, str]) -> Dict[str, Any]:
    from agentic_core.auth import entity_service as es
    from agentic_core.organism import jobs
    acct = es.live(vsb_id, es.IVVA_KIND)
    if acct is None:
        raise Refused(409, NO_IDENTITY)
    rec = {"id": "ivva-run-" + uuid.uuid4().hex[:12], "kind": RUN_KIND, "scope": vsb_id, "check": check,
           "started_by": started_by, "started_at": A._now(), "state": "queued", "job": None}
    A._write(lambda rows: rows.append(rec))
    job = jobs.enqueue(JOB_KIND, payload={"as": acct["user_id"], "vsb_id": vsb_id, "run": rec["id"],
                                          "started_by": str(started_by["account"])[:120]})
    A._update(rec["id"], job=job["id"])
    return {**rec, "job": job["id"]}


def _startable(ent: Dict[str, Any], check: Any) -> Dict[str, Any]:
    spec = ENTITY_CHECKS.get(check) if isinstance(check, str) else None
    if spec is None:
        raise Refused(422, f"{str(check)[:60]!r} is not one of the entity's IVVA checks "
                           f"({', '.join(ENTITY_CHECKS)}). Nothing was started.")
    ss = seat_set(ent)
    if not ss["records"]:
        raise Refused(409, NO_RECORDS)
    if spec.get("repository") and not has_repository(ent["vsb_id"]):
        raise Refused(409, NO_REPOSITORY)
    if spec["seat"] not in ss["seat_ids"]:
        raise Refused(409, f"The check's seat ({spec['seat']}) is not in this entity's proportionate IVVA seat-set: "
                           "its record calls for no such seat. Nothing was started.")
    return spec


def start(vsb_id: str, user: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    """The entity's owner starts one run of one of its checks; its job is queued, run as its ivva identity."""
    ent, who = _owner(vsb_id, user)
    body = body if isinstance(body, dict) else {}
    _startable(ent, body.get("check"))
    rec = _file(vsb_id, body["check"], who)
    on = A.switch_on()
    return {"run": {k: rec[k] for k in ("id", "check", "state", "job", "started_at")},
            "said": ("queued on the one queue; it runs as the entity's ivva identity, read-only on its own records"
                     + ("" if on else "; " + A.OFF_SAID))}


def switch_records(vsb_id: str) -> List[Dict[str, Any]]:
    return entity_runs(vsb_id, SWITCH_KIND)


def switch_state(vsb_id: str) -> Dict[str, Any]:
    s = switch_records(vsb_id)
    last = s[-1] if s else None
    on = bool(last and last.get("on") is True and (last.get("started_by") or {}).get("kind") == "person")
    return {"on": on, "set_at": (last or {}).get("started_at"),
            "said": ("on: a change to the entity files its checks, each read again at its claim" if on else
                     "off: nothing is scheduled; only its owner starts a run")}


def set_switch(vsb_id: str, user: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    """The entity's owner, in person, turns its schedule on or off, typing its id back."""
    _ent, who = _owner(vsb_id, user)
    body = body if isinstance(body, dict) else {}
    if not isinstance(body.get("on"), bool):
        raise Refused(422, "on is true or false. Nothing was changed.")
    if body.get("typed") != vsb_id:
        raise Refused(422, "Type the entity's id back to confirm: what was typed is not it. Nothing was changed.")
    rec = {"id": "ivva-sw-" + uuid.uuid4().hex[:12], "kind": SWITCH_KIND, "scope": vsb_id, "on": body["on"],
           "started_by": who, "started_at": A._now()}
    A._write(lambda rows: rows.append(rec))
    return {"switch": switch_state(vsb_id)}


def on_change(ent: Any) -> List[str]:
    """A change to the entity (assurance/entity.py on_write): only while its switch is on, set by its owner in
    person, each check of its seat-set not already queued is filed as a run. Never raises: a switch not read is
    off."""
    try:
        vid = ent.get("vsb_id") if isinstance(ent, dict) else None
        if not vid or not A.store_path().exists() or not switch_state(vid)["on"]:
            return []
        setter = (switch_records(vid)[-1].get("started_by") or {}).get("account")
        queued = {r.get("check") for r in entity_runs(vid) if r.get("state") == "queued"}
        out = []
        for check in ENTITY_CHECKS:
            if check in queued:
                continue
            try:
                _startable(ent, check)
            except Refused:
                continue
            out.append(_file(vid, check, {"kind": SWITCH_KIND, "account": setter, "as": LINE})["id"])
        return out
    except Exception:                                   # noqa: BLE001 - an entity's save is never lost to its IVVA
        return []


# ── the job, read again at its claim and before it runs ────────────────────────────────────────────────────────
def job_refusal(job: Dict[str, Any]) -> Tuple[Optional[str], Optional[dict]]:
    """(why, None) when this entity's IVVA job may not run; else (None, the entity's own ivva account)."""
    from agentic_core.auth import core, entity_service as es
    p = job.get("payload") if isinstance(job, dict) else None
    if not isinstance(p, dict) or not all(p.get(k) for k in ("as", "vsb_id", "run", "started_by")) \
            or p["vsb_id"] == es.PLATFORM:
        return "refused: an entity's IVVA job carries its entity, its run, its owner and its ivva identity", None
    run = A.run_of(p["run"])
    if run is None or run.get("kind") != RUN_KIND or run.get("scope") != p["vsb_id"] \
            or run.get("job") not in (None, job.get("id")):
        return "refused: no run of this entity's owner is behind this job (a job a machine queued runs nothing)", None
    sb = run.get("started_by") or {}
    if sb.get("account") != p["started_by"] or sb.get("kind") not in ("person", SWITCH_KIND):
        return "refused: this entity's owner did not start this run; it runs nothing", None
    if sb.get("kind") == SWITCH_KIND and not switch_state(p["vsb_id"])["on"]:
        return "refused: the entity's switch is off now; a run its change filed runs nothing", None
    try:
        users = core._load_users_strict()
    except Exception:                                   # noqa: BLE001 - not read whole: nothing runs
        return "refused: the users store could not be read whole, so the run's identity is not checked", None
    why = _still_owner(p["vsb_id"], str(sb["account"]), users)
    if why:
        return why, None
    acct = next((a for a in users.values() if isinstance(a, dict) and a.get("user_id") == p["as"]), None)
    if acct is None or not es.is_ivva(acct) or acct.get("vsb_id") != p["vsb_id"]:
        return "refused: the job's identity is not this entity's own ivva identity; it runs nothing", None
    if es.access_revoked(acct):
        return "refused: the entity's ivva identity was revoked; it runs nothing", None
    return None, acct


def run(run_rec: Dict[str, Any], tick=lambda: None) -> Dict[str, Any]:
    """One run of one check over the entity's own records (the worker calls it, running as the entity's ivva
    identity). Writes the entity's own evidence entry (E1 or E2) and, for its may-apply check, prepared requests."""
    from agentic_core.auth import entity_service as es
    vid = run_rec.get("scope")
    a = es.acting()
    if not a or a.get("kind") != es.IVVA_KIND or a.get("scope") != vid:
        return {"state": "refused", "said": "an entity's IVVA run runs only as that entity's own ivva identity"}
    spec = ENTITY_CHECKS.get(run_rec.get("check"))
    if spec is None:
        return {"state": "refused", "said": "not one of the entity's IVVA checks; nothing ran"}
    view = own_records(vid)
    try:
        if spec.get("repository"):
            view["repository"] = repository_of(vid)
        in_scope(view, vid)
    except Refused as e:
        return {"state": "refused", "said": e.detail}
    except NotEvaluated as e:
        return {"state": NOT_EVALUATED, "said": str(e)}
    ent = _load(vid) or {}
    listed = may_apply(ent) if spec.get("prepares") else None
    if listed is not None:
        view["may_apply"] = listed["may_apply"]
    try:
        found = spec["run"](view)
        red = bool(spec["run"](spec["plant"](view)))
    except NotEvaluated as e:
        return {"state": NOT_EVALUATED, "said": str(e)}
    cls = grade(red)
    tick()                                              # G153 review - a job past its limit writes no evidence
    try:
        ev = record_evidence(vid, cls, f"{run_rec['check']} (run {run_rec['id']}): {len(found)} found; "
                                       f"{LABELS.get(cls, '')}")
    except (Refused, ValueError) as e:
        return {"state": "refused", "said": str(getattr(e, "detail", e))[:300]}
    out = {"state": "ran", "class": cls, "label": LABELS[cls], "verified": NOT_INDEPENDENT, "found": len(found),
           "findings": found[:20], "plant": "red" if red else "green", "evidence_at": ev.get("at"),
           "seat": spec["seat"]}
    if listed is not None:
        try:
            out["requests"] = prepare_requests(vid, listed, run_rec["id"], cls)
        except Refused as e:
            return {"state": "refused", "said": e.detail[:300]}
    return out


def readiness(vsb_id: str, seat_ids: List[str]) -> Dict[str, Any]:
    """G147 (FU-3240) - its readiness, counted from its own runs: the latest run of each check its seat-set holds, and
    what is not run. It never says the entity is ready: its owner decides."""
    latest = {r.get("check"): r for r in entity_runs(vsb_id)}
    rows = []
    for k, v in ENTITY_CHECKS.items():
        if v["seat"] not in seat_ids:
            rows.append({"check": k, "state": "not in its seat-set", "class": None, "found": None})
            continue
        r = latest.get(k)
        rows.append({"check": k, "state": r.get("state") if r else "not run", "class": (r or {}).get("class"),
                     "found": (r or {}).get("found")})
    return {"checks": rows, "ran": sum(1 for r in rows if r["state"] == "ran"),
            "with_findings": sum(1 for r in rows if r["state"] == "ran" and r["found"]),
            "not_run": [r["check"] for r in rows if r["state"] not in ("ran", "not in its seat-set")],
            "said": "a count of its own checks, never a statement that it is ready: its owner decides"}


def card(vsb_id: str, user: Any) -> Dict[str, Any]:
    """The entity's IVVA, for its owner: its seat-set, records, switch, runs, evidence with honest labels, holds,
    what may apply and its prepared review requests. Read-only."""
    from agentic_core.assurance import entity as AE
    ent, _who = _owner(vsb_id, user)
    ev = [{"kind": e.get("kind"), "class": e.get("class"), "at": e.get("at"), "what": e.get("what"),
           "label": LABELS.get(e.get("class"), "not an entity's class")}
          for e in (AE.evidence(vsb_id) if AE.valid_id(vsb_id) else []) if isinstance(e, dict)]
    ss = seat_set(ent)
    return {"entity": vsb_id, "seat_set": ss, "readiness": readiness(vsb_id, ss["seat_ids"]), "identity": identity(vsb_id),
            "switch": switch_state(vsb_id), "checks": listing(),
            "runs": [{k: r.get(k) for k in ("id", "check", "state", "class", "label", "plant", "found", "started_at",
                                            "finished_at", "said")} for r in entity_runs(vsb_id)][-20:],
            "evidence": ev, "holds_by_construction": holds_by_construction(), **may_apply(ent),
            "review_requests": [{k: r.get(k) for k in ("id", "state", "heading", "professional_kind", "rows",
                                                       "questions", "established", "sent")}
                                for r in entity_runs(vsb_id, REQUEST_KIND)],
            "verified": NOT_INDEPENDENT, "reports_to": LINE, "sent": NOTHING_SENT,
            "directing_acts": [], "decides": "nothing: its owner decides; a professional answers"}
