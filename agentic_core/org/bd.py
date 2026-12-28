"""BUSINESS DEVELOPMENT IN THE ORGANISATIONAL CASCADE (G108a, P18.2 part 1; rows FU-3162..FU-3166).

ONE PATH, ON THE EXISTING COMMISSIONS (FU-3163). A business development opportunity IS a commission
(agentic_core/api/commissions.py, source kind "bd_opportunity", under the entity's scope or Workstation's "platform")
carrying a `bd` block: the step it is in, of the seventeen STEPS below, and the history of every move with its evidence.
No second pipeline and no second customer store: the customers an opportunity names are the entity's own records
(agentic_core/customers/records.py, read only), and a pricing step reads the version the entity's prices are read under
(agentic_core/economy/price_catalogue.py, read only).

THE SEVENTEEN STEPS, in order: signals, opportunity, research, customer discovery, problem and demand validation,
competition, value proposition, business model, product or service design, pricing and unit economics, go-to-market,
THE OWNER'S AUTHORISATION, acquisition, onboarding and delivery, success, retention, renewal and expansion, and feedback.
A move goes to the next step only (or back to an earlier one, by a person, with a reason: rework; or to withdrawn, by a
person). Every move is a compare-and-set on the step read under the commission store's lock, and names its evidence.

THE OWNER'S AUTHORISATION (FU-3164) is a person's act, typed back: the entity's owner (Workstation's: the
administrator; with sign-in off the one person) types the commission's id back. A machine, a loop principal, an AI
account or a service identity is refused (403). The authorisation is bound to the path it authorised (the digest of
the history before it); NOTHING AFTER IT MOVES WITHOUT IT: each later move reads the history now (never the step field
alone) and is refused unless a person's authorisation stands on the path as it is (a return before it voids it).

THE ROLE SPLIT (FU-3165). Each step has one lead seat of the one catalogue (agentic_core/api/swarm.py, G107): the CBDO's
Business Development Centre leads the business development steps, the CPO product design, the CFO pricing, the CMO
acquisition, the COO onboarding, the CCO success and retention. A move names the seat whose work it records; only the
step's lead seat or the officer its line runs to may move it (a CMO never moves a business development step, the CBDO
never sets a price), and that seat must be active or pooled for the scope now (the entity's design, G109; Workstation's
own roster, G107). The Board's oversight is the Director of Strategy's recorded remit (`oversees` on its record).

NO OUTBOUND ACT (FU-3166). Nothing here contacts anyone outside: no send, no post, no mail, no call. There is no
"contacted" or "sent" step. Every step's output, acquisition's included, is a draft labelled so, with sent: false; a
person acts outside Workstation. Evidence that carries a contact detail (an address, a telephone number, a link) is
refused. The parties are made-up only until the Owner rules on FU-2922: a customer named must be the entity's own
made-up record, and an inline party must say made_up: true.

GENESIS (FU-3162) carries the path for a new entity's concept as drafts (genesis_path): each step with its lead seat,
that seat's state in the entity's design, and a draft read word for word from the record ("not stated" where it is
silent), on the entity as `business_development`. Birth opens no commission and writes no other store.

BDP'S EIGHT STAGES (G108c, FU-3189): Genesis also keeps the Business Development Plan - BDP's eight stages, read from the
bdp engine's own stage table, each played by its unit and drafted from the record the same way - on the entity as
`business_development_plan` (genesis_bdp), read back through the listing by the entity's owner only.

Deterministic: no model is called. Nothing decides: a person authorises and acts.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from typing import Any, Dict, List, Optional

PLATFORM = "platform"
SOURCE_KIND = "bd_opportunity"
AUTH_STEP = "owner_authorisation"
WITHDRAWN = "withdrawn"
#  (step id, title, lead seat, function, what its draft is)
STEPS: tuple = (
    ("signals", "Signals", "coe_bd_market_intelligence", "business_development", "the signals noticed, with their source"),
    ("opportunity", "Opportunity", "coe_bd_opportunity", "business_development", "the opportunity, stated"),
    ("research", "Research", "coe_bd_market_intelligence", "business_development", "what is known and its source"),
    ("customer_discovery", "Customer discovery", "coe_bd_opportunity", "business_development",
     "whom it would serve (made-up parties only)"),
    ("validation", "Problem and demand validation", "coe_bd_opportunity", "business_development",
     "the evidence of the problem and of demand"),
    ("competition", "Competition", "coe_bd_market_intelligence", "business_development", "the alternatives known"),
    ("value_proposition", "Value proposition", "coe_bd_opportunity", "business_development", "the value, stated"),
    ("business_model", "Business model", "coe_bd_venture", "business_development", "how it would earn and spend"),
    ("product_service_design", "Product or service design", "cascade_cpo", "product", "the offer's design"),
    ("pricing_unit_economics", "Pricing and unit economics", "cascade_cfo", "finance",
     "the price and the unit economics, made up or assumed, never money moved"),
    ("go_to_market", "Go-to-market", "coe_bd_gtm", "business_development", "the go-to-market plan"),
    (AUTH_STEP, "The owner's authorisation", None, "owner", "a person's typed-back act; nothing after it runs without it"),
    ("acquisition", "Acquisition", "cascade_cmo", "marketing", "drafts only: what a person may send, never sent here"),
    ("onboarding_delivery", "Onboarding and delivery", "cascade_coo", "operations", "the onboarding and delivery plan"),
    ("success", "Success", "cascade_cco", "customer", "the success measures"),
    ("retention_expansion", "Retention, renewal and expansion", "cascade_cco", "customer",
     "the renewal and expansion drafts"),
    ("feedback", "Feedback", "cascade_cbdo", "business_development", "what was learned, for the next signals"),
)
STEP_IDS = tuple(s[0] for s in STEPS)
AUTH_AT = STEP_IDS.index(AUTH_STEP)
#  the officer each function's line runs to (the split of the outside mandate: CMO, CBDO, CPO, CFO, COO, CLO)
OFFICER_OF = {"business_development": "cascade_cbdo", "product": "cascade_cpo", "finance": "cascade_cfo",
              "marketing": "cascade_cmo", "operations": "cascade_coo", "customer": "cascade_cco"}
#  the officers who read a step but never move it (the CLO checks terms; it leads no step)
READS = {"pricing_unit_economics": ["cascade_clo"], "acquisition": ["cascade_clo", "cascade_cbdo"],
         "go_to_market": ["cascade_cmo"]}
BOARD_OVERSEER = "dir_strategy"
OVERSIGHT = ("business development: reads each opportunity's path and its moves at the Board's review, and asks; it "
             "moves no step and authorises nothing (the owner's authorisation is a person's act)")
MOVING_STATES = ("active", "pooled")
NO_OUTBOUND = ("nothing outbound: no send, no post, no mail and no call is made here; a person acts outside Workstation")
DRAFT = "draft"
DRAFT_SAID = "a draft: a person reads it, decides and acts; nothing here sends it"
MADE_UP_ONLY = ("Parties are made-up only until the Owner rules on FU-2922: a customer named must be this entity's own "
                "made-up record, and an inline party must say made_up: true. Nothing was written.")
NO_CONTACT = ("Evidence carries no contact detail (an address, a telephone number or a link): business development "
              "drafts and never contacts anyone. Nothing was written.")
TYPED_BACK = "Type the opportunity's commission id back to authorise it: what was typed is not it. Nothing was written."
MACHINE = ("The owner's authorisation is a person's act: a machine, a loop principal, an AI account or a service "
           "identity never makes it. Nothing was written.")
SEAT_JOB_BOUND = ("A seat's job moves its opportunity one step forward, a step its seat leads, before the owner's "
                  "authorisation and never past it: the authorisation and every step after it are a person's to "
                  "record. Nothing was written.")
PERSON_ONLY = ("Only a person opens an opportunity, returns it to an earlier step or withdraws it. Nothing was "
               "written.")
NOT_AUTHORISED = ("No person's authorisation stands on this opportunity's path as it is now, so nothing after the "
                  "owner's authorisation moves. Nothing was written.")
SERVED_BY = "deterministic rules over the entity's own record; no model is called"
TEXT_MOST = 500
#  review 1 (G108a) - read after NFKC folding (a full-width at sign or digit is the same contact detail), a number
#  split by slashes is a telephone number, and a bare domain (with or without a path) is a link
_CONTACT = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+|https?://|www\.|\+?\d[\d\s()./-]{7,}\d"
                      r"|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|org|net|io|co|uk|info|biz|app|dev|ai|me)\b", re.I)
#  G108a review 2 - a source's date (2026-11-03, or with its time) is no telephone number: it is set aside before the
#  contact check, so a dated source is kept (G108b's benchmarks carry their source and date)
_DATE = re.compile(r"(?<![\d+])\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?Z?)?(?![\d-])")


class Refused(Exception):
    def __init__(self, status: int, word: str, said: str):
        super().__init__(said)
        self.status, self.word, self.said = status, word, said

    @property
    def detail(self) -> Dict[str, str]:
        return {"refused": self.word, "said": self.said}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def step(sid: str) -> Optional[Dict[str, Any]]:
    for i, (k, title, lead, fn, draft) in enumerate(STEPS):
        if k == sid:
            return {"step": k, "n": i + 1, "title": title, "lead_seat": lead, "function": fn,
                    "officer": OFFICER_OF.get(fn), "reads": list(READS.get(k, [])), "draft": draft,
                    "after_authorisation": i > AUTH_AT}
    return None


def steps() -> List[Dict[str, Any]]:
    return [step(k) for k in STEP_IDS]


def may_move(seat_id: Any, sid: str) -> bool:
    """The role split: the step's lead seat, or the officer its line runs to; never another function's seat."""
    s = step(sid)
    if not s or not s["lead_seat"]:
        return False
    return seat_id in (s["lead_seat"], s["officer"])


def check(seats: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    """The path's findings against the one catalogue (empty when whole): a lead seat or officer that is no seat; a lead
    whose line does not run to its function's officer; a marketing seat leading a business development step; no Board
    director overseeing business development."""
    from agentic_core.api import swarm as _swarm
    seats = _swarm.catalogue() if seats is None else seats
    by = {s["seat_id"]: s for s in seats}
    found: List[str] = []
    if len(STEPS) != 17 or STEP_IDS.count(AUTH_STEP) != 1:
        found.append("the path is not seventeen steps with one owner's authorisation")
    for s in steps():
        if s["step"] == AUTH_STEP:
            if s["lead_seat"] is not None:
                found.append("the owner's authorisation names a seat: it is a person's act")
            continue
        lead, off = s["lead_seat"], s["officer"]
        for x in (lead, off):
            if x not in by:
                found.append(f"{s['step']}: {x} is no seat of the catalogue")
        if lead in by and off in by and lead != off and off not in _swarm._ancestors(lead, by):
            found.append(f"{s['step']}: its lead {lead} does not report to {off}")
        if s["function"] == "business_development" and (lead == "cascade_cmo" or off == "cascade_cmo"):
            found.append(f"{s['step']}: a business development step led by the CMO")
    d = by.get(BOARD_OVERSEER) or {}
    if d.get("tier") != "board" or not any("business development" in str(o) for o in d.get("oversees") or []):
        found.append("no Board director's recorded remit oversees business development")
    return found


# ── the scope's seats ───────────────────────────────────────────────────────────────────────────────────────────────
def seat_state(scope: str, vsb: Optional[Dict[str, Any]], seat_id: str) -> Optional[str]:
    """The seat's state for the scope now: Workstation's own roster (G107) or the entity's design (G109)."""
    if scope == PLATFORM:
        from agentic_core.api import people
        row = next((s for s in people.platform_roster_seats() if s["seat_id"] == seat_id), None)
        return {"A": "active", "P": "pooled", "L": "latent"}.get((row or {}).get("state"), (row or {}).get("state"))
    from agentic_core.org import role_run
    return role_run.role_state(vsb or {}, seat_id).get("state")


def cbdo(scope: str, vsb: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    st = seat_state(scope, vsb, "cascade_cbdo")
    return {"seat_id": "cascade_cbdo", "state": st,
            "activation": ("Workstation's own roster (G107): changed only with a ratified platform_roster record"
                           if scope == PLATFORM else
                           "the entity's design (G109): the entity's owner activates it with an approved record")}


# ── the checks on what a move carries ──────────────────────────────────────────────────────────────────────────────
def _text(v: Any, need: bool = True) -> Optional[str]:
    t = " ".join(str(v or "").split())
    if (need and not t) or len(t) > TEXT_MOST:
        raise Refused(422, "EVIDENCE", f"Evidence of 1 to {TEXT_MOST} characters is needed. Nothing was written.")
    if _CONTACT.search(_DATE.sub(" ", unicodedata.normalize("NFKC", t))):   # review 1 folds, review 2 sets dates aside
        raise Refused(422, "CONTACT_DETAIL", NO_CONTACT)
    return t or None


def parties(scope: str, customer_ids: Any, inline: Any) -> List[Dict[str, Any]]:
    """The made-up parties a move names: the entity's own made-up customer records, by id, and inline parties that
    say made_up: true. Anything else is refused (FU-2922)."""
    out: List[Dict[str, Any]] = []
    ids = list(customer_ids or [])
    if ids:
        if scope == PLATFORM:
            raise Refused(422, "REAL_PARTY", MADE_UP_ONLY)
        from agentic_core.customers import records as rc
        try:
            doc = rc.read(scope)
        except Exception:                                # noqa: BLE001 - a store not read whole names nobody
            raise Refused(503, "STORE", "The entity's customer records could not be read whole. Nothing was written.")
        have = {k: c for k, c in (doc.get("customers") or {}).items() if isinstance(c, dict)}
        for i in ids[:20]:
            c = have.get(i)
            if not c or c.get("made_up") is not True:
                raise Refused(422, "REAL_PARTY", MADE_UP_ONLY)
            out.append({"customer_id": i, "made_up": True})
    for p in list(inline or [])[:20]:
        if not isinstance(p, dict) or p.get("made_up") is not True or set(p) - {"name", "made_up"}:
            raise Refused(422, "REAL_PARTY", MADE_UP_ONLY)
        out.append({"name": _text(p.get("name")), "made_up": True})
    return out


def _digest(history: List[Dict[str, Any]]) -> str:
    raw = json.dumps([{k: h.get(k) for k in ("from", "to", "seat_id", "evidence", "parties")} for h in history],
                     sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def authorisation(c: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The person's authorisation standing on this opportunity's path now, read from its history (never from the step
    field): the last move to the owner's authorisation, made by a person, typed back, bound to the history before it,
    with no return to an earlier step after it. None otherwise."""
    hist = list(((c or {}).get("bd") or {}).get("history") or [])
    for i in range(len(hist) - 1, -1, -1):
        h = hist[i]
        if h.get("to") == AUTH_STEP:
            ok = h.get("person") is True and h.get("typed_back") is True and h.get("binds") == _digest(hist[:i])
            later = hist[i + 1:]
            steps_ok = all(x.get("to") in STEP_IDS and STEP_IDS.index(x["to"]) > AUTH_AT
                           and x.get("kind") == "forward" for x in later)
            return h if ok and steps_ok else None
        if h.get("kind") == "return":
            return None
    return None


# ── open and move ──────────────────────────────────────────────────────────────────────────────────────────────────
def _who(scope: str) -> str:
    return "the administrator" if scope == PLATFORM else "the entity's owner"


def _is_machine(user: Any) -> bool:
    from agentic_core.org import design
    return design.is_machine(user)


def open_opportunity(scope: str, vsb: Optional[Dict[str, Any]], what: Any, evidence: Any, user: Any,
                     customer_ids: Any = None, inline: Any = None) -> Dict[str, Any]:
    """A person opens an opportunity: a commission of source kind bd_opportunity at the first step (signals), its
    lead seat the Market Intelligence unit. The caller has already been found to be the scope's person."""
    from agentic_core.api import commissions as cm
    from agentic_core.auth.owner_ids import account_id_of
    if _is_machine(user):
        raise Refused(403, "PERSON_ONLY", PERSON_ONLY)
    w = _text(what)
    ev = _text(evidence)
    ps = parties(scope, customer_ids, inline)
    seat = STEPS[0][2]
    if seat_state(scope, vsb, seat) not in MOVING_STATES and seat_state(scope, vsb, "cascade_cbdo") not in MOVING_STATES:
        raise Refused(409, "SEAT_LATENT", "Neither the Market Intelligence unit nor the CBDO is active or pooled here: "
                                          "a person activates the CBDO first. Nothing was written.")
    acct = account_id_of(user) if isinstance(user, dict) else None
    at = _now()
    first = {"from": None, "to": STEP_IDS[0], "kind": "open", "seat_id": seat, "by": _who(scope), "person": True,
             "principal_id": acct, "at": at, "evidence": ev, "parties": ps,
             "output": {"label": DRAFT, "said": DRAFT_SAID, "sent": False, "contacts": 0}}
    bd = {"step": STEP_IDS[0], "history": [first], "outbound": NO_OUTBOUND, "served_by": SERVED_BY,
          "made_up_only": True}
    try:
        return cm.propose(source_kind=SOURCE_KIND, source_ref=scope, scope=scope,
                          need={"what": w, "where": "business development", "evidence": ev},
                          criteria=["the opportunity's path reaches feedback with each step's evidence recorded"],
                          by_principal=_who(scope), principal_id=acct,
                          kind=("organisation" if scope != PLATFORM else None),
                          opened_by=(acct if scope != PLATFORM else None), bd=bd)
    except cm.Refused as e:
        raise Refused(e.status, e.word, e.said)


def move(scope: str, vsb: Optional[Dict[str, Any]], cid: str, from_step: str, to: str, seat_id: Any, evidence: Any,
         user: Any, typed: Any = None, customer_ids: Any = None, inline: Any = None,
         via: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """One move of an opportunity's path, recorded with its evidence; refused with nothing written when the step read
    is not the step now, the move is not the next step (or a person's return or withdrawal), the seat is not the step's
    lead or its officer, the seat is not active or pooled here, the owner's authorisation is not a person's typed-back
    act, or a step after it has no person's authorisation standing."""
    from agentic_core.api import commissions as cm
    from agentic_core.auth.owner_ids import account_id_of
    from agentic_core.config import store_lock
    machine = _is_machine(user)
    ev = _text(evidence)
    ps = parties(scope, customer_ids, inline)
    from agentic_core.org import design as _dz193
    #  G193 (FU-3580) - a seat's state is read below under the design's own lock, so it is not made latent before the move is written. The
    #  design's first: design.re_read opens a commission inside it
    with store_lock(_dz193._path()), store_lock(cm._store()):
        d = cm.read_all()
        c = d["commissions"].get(str(cid))
        if not isinstance(c, dict) or c.get("scope") != scope or not isinstance(c.get("bd"), dict):
            raise Refused(404, "NOT_FOUND", cm.NOT_FOUND)
        bd = c["bd"]
        now = bd.get("step")
        if from_step != now:
            raise Refused(409, "STATE_CHANGED", f"The opportunity is at {now}, not {str(from_step)[:40]}. Nothing was "
                                                "written.")
        if now == WITHDRAWN:
            raise Refused(409, "WITHDRAWN", "The opportunity was withdrawn; it is kept, and moves no further. Nothing "
                                            "was written.")
        i = STEP_IDS.index(now)
        if via is not None and not (to in STEP_IDS and i + 1 == STEP_IDS.index(to) < AUTH_AT):
            #  G108b (FU-3188) - a seat's job moves one step forward, before the owner's authorisation, never past it
            raise Refused(403, "SEAT_JOB_PAST_AUTHORISATION", SEAT_JOB_BOUND)
        rec: Dict[str, Any] = {"from": now, "to": to, "at": _now(), "evidence": ev, "parties": ps,
                               "principal_id": account_id_of(user) if isinstance(user, dict) else None}
        if to == WITHDRAWN or (to in STEP_IDS and STEP_IDS.index(to) <= i):
            if machine:
                raise Refused(403, "PERSON_ONLY", PERSON_ONLY)
            rec.update(kind="withdraw" if to == WITHDRAWN else "return", seat_id=None, by=_who(scope), person=True)
        elif to in STEP_IDS and STEP_IDS.index(to) == i + 1:
            rec["kind"] = "forward"
            if to == AUTH_STEP:
                if machine:
                    raise Refused(403, "MACHINE", MACHINE)
                if typed != c["id"]:
                    raise Refused(422, "TYPED_BACK", TYPED_BACK)
                rec.update(seat_id=None, by=_who(scope), person=True, typed_back=True,
                           binds=_digest(bd.get("history") or []),
                           said="authorised by a person, typed back: the steps after it may now be drafted")
            else:
                s = step(to)
                if s["after_authorisation"] and authorisation(c) is None:
                    raise Refused(409, "NOT_AUTHORISED", NOT_AUTHORISED)
                if not may_move(seat_id, to):
                    raise Refused(403, "ROLE_SPLIT", (
                        f"{s['title']} is led by {s['lead_seat']} (its officer {s['officer']}); "
                        f"{str(seat_id)[:40]} does not move it. Nothing was written."))
                st = seat_state(scope, vsb, str(seat_id))
                if st not in MOVING_STATES:
                    raise Refused(409, "SEAT_LATENT", f"{seat_id} is {st or 'not a role'} here: a person activates it "
                                                      "first. Nothing was written.")
                rec.update(seat_id=seat_id, by=(f"{seat_id}'s work, recorded by a machine" if machine else
                                                f"{seat_id}'s work, recorded by {_who(scope)}"), person=not machine,
                           output={"label": DRAFT, "said": DRAFT_SAID, "sent": False, "contacts": 0,
                                   **({"outbound": NO_OUTBOUND} if s["after_authorisation"] else {})})
                if to == "pricing_unit_economics" and scope != PLATFORM:
                    rec["reads"] = _price_terms(scope)
                if via is not None:
                    rec["via"] = {k: str(via.get(k) or "")[:40] for k in ("job_id", "assignment_id", "commission_id")}
        else:
            raise Refused(409, "TRANSITION_NOT_ALLOWED", (
                f"From {now} the path goes to {STEP_IDS[i + 1] if i + 1 < len(STEP_IDS) else 'nowhere further'} "
                "(or back, or withdrawn, by a person). Nothing was written."))
        bd.setdefault("history", []).append(rec)
        bd["step"] = to
        cm._write(d)
    return {"commission_id": c["id"], "step": to, "recorded": rec, "authorisation": bool(authorisation(c))}


def _price_terms(vsb_id: str) -> Dict[str, Any]:
    try:
        from agentic_core.economy import price_catalogue as pc
        return {"price_terms_version": pc.terms_of(vsb_id)["version"], "money": "none moved: a read of the version"}
    except Exception:                                    # noqa: BLE001 - said, never guessed
        return {"price_terms_version": None, "basis": "the price catalogue could not be read now"}


def shown(c: Dict[str, Any]) -> Dict[str, Any]:
    bd = c.get("bd") or {}
    return {"commission_id": c.get("id"), "scope": c.get("scope"), "what": (c.get("need") or {}).get("what"),
            "step": bd.get("step"), "next": _next(bd.get("step")), "history": list(bd.get("history") or []),
            "authorised": authorisation(c) is not None, "commission_state": c.get("state"),
            "outbound": bd.get("outbound"), "made_up_only": True, "records": _bdm().records_of(c)}


def _bdm():
    from agentic_core.org import bd_measures
    return bd_measures


def seat_step_refusal(scope: str, vsb: Optional[Dict[str, Any]], seat_id: str, link: Any) -> Optional[str]:
    """G108b (FU-3188) - why a seat's job (G110a's path) may not move this opportunity's step now, or None: the
    opportunity is the scope's, at the step the link read, the next step is one this seat leads (or is the officer of),
    before the owner's authorisation (never it, never past it), and the seat is active or pooled here."""
    from agentic_core.api import commissions as cm
    if not isinstance(link, dict):
        return "the business development step is not named"
    c = cm.read_all()["commissions"].get(str(link.get("commission_id") or ""))
    if not isinstance(c, dict) or c.get("scope") != scope or not isinstance(c.get("bd"), dict):
        return "the opportunity is not this entity's"
    frm, to = link.get("from_step"), link.get("to")
    if c["bd"].get("step") != frm:
        return f"the opportunity is at {c['bd'].get('step')}, not {str(frm)[:40]}"
    if frm not in STEP_IDS or to not in STEP_IDS or STEP_IDS.index(to) != STEP_IDS.index(frm) + 1:
        return "a seat's job moves its opportunity to the next step only"
    if STEP_IDS.index(to) >= AUTH_AT:
        return ("a seat's job never makes the owner's authorisation and never moves past it: those are a person's "
                "to record")
    if not may_move(seat_id, to):
        return f"{str(seat_id)[:40]} does not lead {to} (the role split)"
    if seat_state(scope, vsb, seat_id) not in MOVING_STATES:
        return f"{str(seat_id)[:40]} is not active or pooled here"
    return None


def _next(now: Any) -> Optional[Dict[str, Any]]:
    if now not in STEP_IDS or STEP_IDS.index(now) + 1 >= len(STEP_IDS):
        return None
    return step(STEP_IDS[STEP_IDS.index(now) + 1])


def listing(scope: str, vsb: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    from agentic_core.api import commissions as cm
    rows = [shown(c) for c in cm.read_all()["commissions"].values()
            if isinstance(c, dict) and c.get("scope") == scope and isinstance(c.get("bd"), dict)]
    out = {"scope": scope, "steps": steps(), "cbdo": cbdo(scope, vsb),
           "board_oversight": {"seat_id": BOARD_OVERSEER, "oversees": OVERSIGHT},
           "opportunities": rows, "outbound": NO_OUTBOUND, "made_up_only": MADE_UP_ONLY.split(":")[0]}
    if scope != PLATFORM and isinstance(vsb, dict) and isinstance(vsb.get("business_development"), dict):
        out["genesis_path"] = vsb["business_development"]
    #  G108c (FU-3189) - BDP's eight stages, drafted at birth, read back by the entity's owner here only
    if scope != PLATFORM and isinstance(vsb, dict) and isinstance(vsb.get("business_development_plan"), dict):
        out["business_development_plan"] = vsb["business_development_plan"]
    return out


# ── Genesis: the path for a new entity's concept, as drafts (FU-3162) ──────────────────────────────────────────────
#  (step -> the facets of the designer's reading of the record whose quote is its draft)
_GENESIS_FACETS = {"signals": ("objectives",), "opportunity": ("objectives", "products"), "research": ("industry",),
                   "customer_discovery": ("customers",), "validation": ("objectives",), "competition": (),
                   "value_proposition": ("products", "objectives"), "business_model": ("model", "resources"),
                   "product_service_design": ("products",), "pricing_unit_economics": ("model",),
                   "go_to_market": ("geography", "customers")}


def genesis_path(entity: Dict[str, Any]) -> Dict[str, Any]:
    """The seventeen steps for a new entity's concept: drafts read from its own record, each with its lead seat and that
    seat's state in its design. Opens no commission."""
    from agentic_core.org import design as _design
    concept = _design.read_concept(entity)
    roles = {r.get("seat_id"): r.get("state") for r in ((entity.get("organisation_design") or {}).get("roles") or [])}
    out = []
    for s in steps():
        row = {"step": s["step"], "title": s["title"], "lead_seat": s["lead_seat"],
               "lead_state": roles.get(s["lead_seat"]) if s["lead_seat"] else None}
        if s["step"] == AUTH_STEP:
            row["draft"] = None
            row["said"] = "waits for the entity's owner's typed-back act"
        elif s["after_authorisation"]:
            row["draft"] = None
            row["said"] = "not started: nothing after the owner's authorisation runs without it"
        else:
            e = _design._stated(concept, *_GENESIS_FACETS.get(s["step"], ()))
            row["draft"] = ({"label": DRAFT, "text": e["quote"][:300], "from": e["field"]} if e else
                            {"label": DRAFT, "text": _design.NOT_STATED, "from": None})
        out.append(row)
    return {"path": out, "cbdo_state": roles.get("cascade_cbdo"), "label": DRAFT, "served_by": SERVED_BY,
            "opens": "nothing: the entity's owner opens an opportunity (a commission) when they choose",
            "outbound": NO_OUTBOUND, "made_up_only": True}


# ── Genesis: BDP's eight stages for a new entity's concept, as drafts (G108c; P18.2 clause 1; FU-3189) ─────────────
#  The Business Development Plan is BDP's own eight stages, read from the engine's stage table
#  (agentic_core/api/intelligence.py, _BDP_STAGES - the bdp resource's engine), each bound to the Business Development
#  Centre's unit that plays it (wave 4's draft row 4141 matrix). At birth each stage is a DRAFT read word for word from the
#  entity's own record ("not stated" where it is silent): no model is called, so no fact, figure or party is invented,
#  and the drafts are labelled so. Kept on the entity as `business_development_plan`; read back by its owner through
#  GET /api/v1/org/{vsb_id}/bd (another person meets the unknown id's 404). Birth opens no commission and contacts no one.
BDP_PLAYED_BY = {"market_analysis": "coe_bd_market_intelligence", "value_proposition": "coe_bd_opportunity",
                 "customer_discovery": "coe_bd_opportunity", "business_model": "coe_bd_venture",
                 "go_to_market": "coe_bd_gtm", "financial_model": "coe_bd_proposals",
                 "risk_assessment": "cascade_cbdo", "executive_summary": "coe_bd_proposals"}
#  the risk stage is shared with the CRAO (draft row 4141); the CBDO answers for it in business development
BDP_SHARED_WITH = {"risk_assessment": "cascade_crao"}
#  (stage -> the facets of the designer's reading of the record whose first quote is its draft)
_BDP_FACETS = {"market_analysis": ("industry", "geography"), "value_proposition": ("products", "objectives"),
               "customer_discovery": ("customers",), "business_model": ("model", "resources"),
               "go_to_market": ("geography", "customers"), "financial_model": ("resources", "model"),
               "risk_assessment": ("risk", "compliance"), "executive_summary": ("objectives",)}
#  the eighth stage's name (the 22 Nov ruling, draft row 4143): an executive summary, never an investor's document
BDP_TITLES = {"executive_summary": "Executive summary"}
BDP_FIGURES = "none: no figure is supposed at birth; a figure is a person's, marked actual, forecast, assumed or simulated"


def bdp_stages() -> List[tuple]:
    """BDP's eight stages (id, title), in the engine's order, read from the bdp resource's own stage table."""
    from agentic_core.api.intelligence import _BDP_STAGES
    return [(k, BDP_TITLES.get(k, label)) for k, label, _desc in _BDP_STAGES]


def genesis_bdp(entity: Dict[str, Any]) -> Dict[str, Any]:
    """The Business Development Plan for a new entity's concept: BDP's eight stages, each a draft read from its own
    record with the unit that plays it and that unit's state in the design. Opens no commission; contacts no one."""
    from agentic_core.org import design as _design
    concept = _design.read_concept(entity)
    roles = {r.get("seat_id"): r.get("state") for r in ((entity.get("organisation_design") or {}).get("roles") or [])}
    out = []
    for sid, title in bdp_stages():
        e = _design._stated(concept, *_BDP_FACETS.get(sid, ()))
        unit = BDP_PLAYED_BY.get(sid)
        out.append({"stage": sid, "title": title, "played_by": unit, "played_by_state": roles.get(unit),
                    **({"shared_with": BDP_SHARED_WITH[sid]} if sid in BDP_SHARED_WITH else {}),
                    "draft": ({"label": DRAFT, "text": e["quote"][:300], "from": e["field"]} if e else
                              {"label": DRAFT, "text": _design.NOT_STATED, "from": None}),
                    "served_by": SERVED_BY, "sent": False})
    return {"stages": out, "engine": "bdp", "label": DRAFT, "said": DRAFT_SAID, "served_by": SERVED_BY,
            "figures": BDP_FIGURES, "opens": "nothing: the entity's owner opens an opportunity when they choose",
            "outbound": NO_OUTBOUND, "made_up_only": True}
