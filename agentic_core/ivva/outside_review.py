"""THE OUTSIDE-REVIEW MINIMISER (G124, P18.16 and P13.18): the narrowest outside questions, the packs (P13.18's dossier
generator, built once, here), and the states prepared -> sent -> answered -> recorded. An ivva.check of the Outside
Review Preparer seat (ivva_outside_review_preparer).

IVVA DOES EVERYTHING IT CAN IN-HOUSE AND ASKS OUTSIDE ONLY WHAT REMAINS (the Owner's priority of 24 Dec 2026). For each
regulatory applicability row that names a professional (23 of the register's rows; the data protection fee is the
Owner's own reading and is kept in-house), each hold whose release condition names a professional, and each of G128's
IP and licence questions, a question is PREPARED: what IVVA has already established, by evidence class (E0-E7, labels
never scores), is stated, so that a qualified person answers only what remains. No AI answers a question: a question
carries no answer, and a question restating a fact IVVA holds at E2 or above is flagged (P18.16 ACCEPT 2).

THE PACKS are grouped by professional kind (a role, never a person's name), the solicitor's single engagement first
and the only one before launch (decision B3, FU-1817; the wave 4 replan: "the solicitor is the only professional before
launch"); the scholar, the safeguarding lead, the QA signatory and the others later. Each pack is headed "DRAFT - not
advice, not a professional's view", holds its questions (each citing its register row), the evidence by pointer, the
deficiencies, the requested work, the retest, the independence asked and "fee: to be quoted"; the solicitor's includes
G128's IP and licence pack. `scripts/dossier.py pack ROLE --commit SHA` binds a pack to an exact clean commit with the
sha256 of every file it cites. No person's name, no e-mail, no host, no pound figure (P18.16 ACCEPT 4 and 5).

THE STATES. `prepared` is IVVA's (this module's render). `sent`, `answered` and `recorded` are the OWNER'S acts only,
written by the Owner's own command (python -m agentic_core.owner_records outside-review release ...; that command
refuses an AI agent's session, and its writer refuses a job running as a service identity, IVVA's among them: P18.16
ACCEPT 1). `sent` records that the Owner sent a pack OUTSIDE the platform, bound to the pack's digest: the platform
never sends anything, and before the product is complete (every Phase 18 item done: decision 2, "sent once, after
Phase 18 is built") the record is refused too, so nothing leaves. `answered` records the sha256 of the answer the
Owner holds on their own machine (the file and its text never enter the platform). `recorded` stores the Owner's own
summary of the answer for one question and its outcome, never the professional's text or name; the row or the hold
then moves only through the existing owner paths (the register's owner_record and status for a row; the Owner's
sign-off of the item on the list for a hold), which `next_owner_path` states and which this module never writes.

This module imports no writer: not agentic_core.owner_records, not the row writer, not a register's writer. send()
refuses, always.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.ivva import readiness as RD

ROOT = pathlib.Path(__file__).resolve().parents[2]
SEAT = "ivva_outside_review_preparer"
RENDER = "docs/assurance/REVIEW_REQUESTS.json"
SUMMARY = "docs/assurance/REVIEW_REQUESTS.md"
PACKS_DIR = "docs/assurance/outside_review"
HEADING = "DRAFT - not advice, not a professional's view"
FEE = "to be quoted"

INPUTS = {"register": "docs/REGULATORY_APPLICABILITY.json", "touch": "docs/TOUCH_CENSUS.json",
          "sources": "docs/SOURCES.json", "readiness": "docs/HOLD_READINESS.json", "ip": "docs/IP_LICENCE_PACK.json"}
IP_MD = "docs/IP_LICENCE_PACK.md"
MAIN_LICENCE_CHANGES = {"30b00b38": "2026-11-28", "6c3080b0": "2026-11-28"}     # FU-3161: the main branch's, from git

#  G137c (FU-3245): the six compliance drafts wave 4 named as the solicitor's pack's bodies, written by hand as DRAFTS
#  for a qualified professional's review (the Owner's ruling of 2026-12-25). Each is headed HEADING, then DRAFT_PAGE
#  as a quoted line; each fact cites a file of the tree as [file: PATH] and each law a dated row of SOURCES as
#  [row: ID]. They are included in the solicitor's pack and screened by draft_problems before anything is rendered.
DRAFTS: Tuple[Tuple[str, str], ...] = (
    ("docs/compliance/DPIA_CORE_DRAFT.md", "the data protection impact assessment's core"),
    ("docs/compliance/ONLINE_SAFETY_NOTES_DRAFT.md", "online safety notes"),
    ("docs/compliance/PROCESSORS_AND_DPO_QUESTIONS_DRAFT.md", "processors and the data protection officer: questions"),
    ("docs/compliance/CONSUMER_INFORMATION_QUESTIONS_DRAFT.md", "consumer information: questions"),
    ("docs/compliance/CARE_INTENDED_PURPOSE_DRAFT.md", "Care's intended purpose"),
    ("docs/compliance/LAW_BOUNDARY_DRAFT.md", "the Law boundary"),
)
DRAFT_PAGE = ("DRAFT \u2014 prepared by the platform's AI for a qualified professional's review; not legal advice; "
              "not approved; not in force")
#  G146 review 2 (FU-3264) - no rule about words can tell a name made of ordinary words from prose, so a draft does not
#  rest on one: each is pinned by the SHA-256 of the text read whole and found to name no person or firm. Any other text
#  is refused until a reader has read it whole again and pins it here.
#  Four read whole again and pinned at the batch L landing (W3493, 2026-12-26), as G152 changed them: no person or firm named
#  The Law boundary's read whole again and pinned by G174 (2026-12-26): one line on the regulator's research; none named
DRAFTS_READ = {
    "docs/compliance/DPIA_CORE_DRAFT.md":
        "bc9981f24c439f8eeb558b1efe2c502a1798ee8b628a63ede245342aa928dfb6",
    "docs/compliance/ONLINE_SAFETY_NOTES_DRAFT.md":
        "65a06d433dfa3383bd41f7d64246ae76321379349cfefede64a138608afd6161",
    "docs/compliance/PROCESSORS_AND_DPO_QUESTIONS_DRAFT.md":
        "32351198ac74aa953201bbed846de7cd81ae3b4e2a6e7dfaf0ba4e8fde42f199",
    "docs/compliance/CONSUMER_INFORMATION_QUESTIONS_DRAFT.md":
        "a4d32aaeaf353a4681c987165f6976aeb1386bd1f86dde847caaac73a1233c02",
    "docs/compliance/CARE_INTENDED_PURPOSE_DRAFT.md":
        "f6081c78f3f71cb5febf09bc66048da44983ecf3ce83ab6037054f285e4c2a3d",
    "docs/compliance/LAW_BOUNDARY_DRAFT.md":
        "fc47bf20ca08e6b37add7309eda2e31c6d62b15c977a558cbb2d850ee013fa3e",
}
_CITE_FILE = re.compile(r"\[file: ([^\]\s]+)\]")
_CITE_ROW = re.compile(r"\[row: ([a-z0-9][a-z0-9-]*)\]")

STATES = ("prepared", "sent", "answered", "recorded")
OWNER_STATES = ("sent", "answered", "recorded")
RECORD_KIND = "outside-review-state"
STORE = "owner_outside_review_states.json"
FINGERPRINT = "state_digest"
ATTESTATIONS = {"the_owners_own_act": "this state is the Owner's own act: the platform sent nothing, received nothing "
                                      "and answered nothing; a sent pack went outside the platform by the Owner's hand",
                #  G146 review 2 (FU-3248) - its own answer: the screen reads words and cannot prove it, so the Owner says it
                "no_word_names_a_person": "I have read every word given here, and none names a person or a firm (the name "
                                          "screen reads words, and cannot tell a name made of ordinary words)"}
ROW_OUTCOMES = ("resolved-by-professional", "not-identified", "unresolved")     # the register's own statuses
HOLD_OUTCOMES = ("answered", "unresolved")
SUMMARY_MOST = 600

#  the professional kinds, in the order their packs are listed: the solicitor first and the only one before launch
PROFESSIONALS: Tuple[Tuple[str, str, str], ...] = (
    ("a solicitor", "solicitor", "before launch: the one engagement (decision B3, FU-1817), sent by the Owner once, "
                                 "after Phase 18 is built (decision 2)"),
    ("a roster scholar", "scholar", "later: the religious deliveries stay held until a roster scholar signs off"),
    ("the safeguarding lead", "safeguarding-lead", "later: the children's features stay held until then"),
    ("a QA signatory", "qa-signatory", "later: on the Owner's engagement of a QA signatory (H69 stays restricted)"),
    ("a medical device regulatory professional", "medical-device", "later: only when a Care tool with a possible "
                                                                    "medical purpose is to go public"),
    ("an EU regulatory professional", "eu-regulatory", "later: before any EU audience"),
    ("a qualified person", "qualified-person", "later: when the Owner engages one"),
    ("a named reviewer", "named-reviewer", "later: when the Owner engages one"),
    ("teachers", "teachers", "later: when the Owner engages them"),
    ("moderators", "moderators", "later: when the Owner engages them"),
    ("named translators", "translators", "later: when the Owner engages them"),
)
ROLES = tuple(p[0] for p in PROFESSIONALS)
BEFORE_LAUNCH = ("a solicitor",)
SLUG = {p[0]: p[1] for p in PROFESSIONALS}
WHEN = {p[0]: p[2] for p in PROFESSIONALS}

#  a row's professional, read from its words (the register names the professional kind, never a person)
_ROW_PRO = ((r"\bsolicitor\b", "a solicitor"), (r"\bsafeguarding\b", "the safeguarding lead"),
            (r"medical device", "a medical device regulatory professional"),
            (r"\beu regulatory\b", "an EU regulatory professional"))
_NO_PROFESSIONAL = re.compile(r"(?i)^\s*no professional\b")

SAID = ("IVVA's preparation for an outside review, information only: the narrowest questions, what IVVA has "
        "established in-house by evidence class, and the packs. No AI answers a question, nothing is sent by the "
        "platform, and before the product is complete nothing leaves. Only the Owner sends, outside the platform, and "
        "only the Owner records a state.")
SEND_REFUSED = ("Refused: the platform sends nothing to anyone. The Owner sends a pack outside the platform, once, "
                "after Phase 18 is built (decision 2), and then records that with the Owner's own command (python -m "
                "agentic_core.owner_records outside-review release --state sent ...). Before the product is complete "
                "nothing leaves. Nothing was sent.")
NOTHING_LEAVES = ("before the product is complete nothing leaves (decisions 2 and 15): a pack is sent once, after "
                  "every Phase 18 item is done, and {open} still open")
NOTHING = "examined nothing"


class NotRead(Exception):
    """An input could not be read whole: nothing is prepared."""


# ── what a pack and a question never carry ─────────────────────────────────────────────────────────────────────
#  P18.16 ACCEPT 3: a draft's own words never say these (quoted register text, kept in fields of QUOTED, is apart)
CLAIMS = re.compile(r"(?i)\b(compliant|exempt|not required|approved|certified)\b")
QUOTED = ("what", "condition", "clause", "says", "question_as_written", "activity", "obligation")
#  P18.16 ACCEPT 5 and the brief: no pound figure, ever (a fee is "to be quoted")
POUNDS = re.compile(r"(?i)\u00a3|\bGBP\b|\b\d[\d,]*(?:\.\d+)?\s*(?:pounds?|quid)\b|\bpounds? sterling\b")
HOST = re.compile(r"(?i)\bhttps?://|\bwww\.|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|org|net|uk|io|gov|eu|info|biz)\b")
EMAIL = RD.EMAIL
IPV4 = RD.IPV4
#  a person's name: a title before a capitalised word, or a firm's style (P18.16 ACCEPT 4; never the professional's)
TITLED = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof|Professor|Sir|Dame|Lord|Lady)\.?\s+[A-Z][a-z]+")
FIRM = re.compile(r"\b(?:Ltd|Limited|LLP|PLC|plc|Solicitors|Chambers)\b|\bSRA (?:number|no\.?|id)\b")
#  an answer kept on a question is an AI's answer: a question is prepared, never answered by the platform
ANSWER_KEYS = ("answer", "answered", "answered_by", "advice", "conclusion", "opinion", "view", "ruling")
SENT_KEYS = ("sent", "sent_on", "sent_to", "recipient", "to", "addressee", "outbox")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _read(root: pathlib.Path, rel: str) -> Any:
    try:
        return json.loads((root / rel).read_text(encoding="utf-8"))
    except Exception as e:                  # noqa: BLE001 - not read whole: nothing is prepared
        raise NotRead(f"{rel} could not be read whole ({e.__class__.__name__}): {NOTHING}")


def read_inputs(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    t = {k: _read(root, v) for k, v in INPUTS.items()}
    if not (t["register"].get("rows") and t["readiness"].get("holds")):
        raise NotRead(f"the regulatory register or the hold readiness holds no row: {NOTHING}")
    return t


# ── the narrowest questions ────────────────────────────────────────────────────────────────────────────────────
def row_professionals(row: dict) -> List[str]:
    """The professional kinds a row's words name (roles only). Empty for "no professional": kept in-house."""
    text = str(row.get("professional") or "")
    if _NO_PROFESSIONAL.search(text):
        return []
    return [role for pat, role in _ROW_PRO if re.search(pat, text, re.I)]


def _when_of_row(row: dict, role: str) -> str:
    text = str(row.get("professional") or "").lower()
    if "when the trigger" in text:
        return "later: when the trigger is reached"
    return WHEN[role]


def _in_house_first(row: dict) -> Optional[str]:
    text = str(row.get("professional") or "")
    m = re.search(r"(?i)([^,(]*in-house first)", text)
    return m.group(1).strip() if m else None


#  the fields of a prepared question about a regulatory row, once: the platform's (row_question, with the flags questions()
#  adds) and each entity's own IVVA's (entity_ivva.question, FU-3240)
QUESTION_FIELDS = ("id", "kind", "role", "register", "activity", "obligation", "asks", "established", "not_asked",
                   "unblocks", "when", "state", "flags")


def row_question(row: dict, role: str, touch: Optional[dict], sources: Dict[str, dict],
                 packs: Dict[str, dict]) -> dict:
    rid = row["id"]
    holds = list(row.get("holds") or [])
    every = row.get("every") is True
    est = [{"class": "E0", "pointer": f"{INPUTS['register']}#{rid}",
            "says": "the register states the activity, the jurisdiction and the obligation class to be asked about, "
                    f"and its status: {row.get('status')}"}]
    for sid in row.get("sources") or []:
        s = sources.get(sid) or {}
        read = s.get("read_on") if s.get("status") not in (None, "named_not_read") else None
        est.append({"class": "E0", "pointer": f"{INPUTS['sources']}#{sid}",
                    "says": (f"a primary source read in-house on {read}" if read else
                             "a primary source named, not yet read in-house")})
    first = _in_house_first(row)
    if first:
        est.append({"class": "E0", "pointer": f"{INPUTS['register']}#{rid}",
                    "says": f"in-house first: {first}"})
    if touch is not None:
        why = sorted({t.get("because") for t in touch.get("touches") or [] if t.get("because")})
        est.append({"class": "E1", "pointer": f"{INPUTS['touch']}#{rid}",
                    "says": ("it touches every hold" if every else f"it touches {len(holds)} hold(s)")
                            + (f", by the holds' census facts ({', '.join(why)})" if why else "")
                            + " (scripts/touch_census.py, checked)"})
    tops = {}
    for h in holds:
        c = (packs.get(h) or {}).get("top_class") or "E0"
        tops[c] = tops.get(c, 0) + 1
    if tops:
        est.append({"class": "E1", "pointer": INPUTS["readiness"],
                    "says": "the touched holds' highest evidence held: "
                            + ", ".join(f"{n} at {c}" for c, n in sorted(tops.items()))})
    scope = ("before the platform opens to the public (the row touches every hold)" if every else
             f"before the {len(holds)} held feature(s) it touches open to the public" if holds else
             "before what it concerns opens to the public")
    asks = (f"Given what is established here, does the obligation quoted with this question apply to the activity "
            f"quoted with it ({row.get('jurisdiction')}); and if it does, what must be in place {scope}?")
    if role == "the safeguarding lead":
        asks = (f"Given what is established here, what must a safeguarding review see before the children's features "
                f"this row touches open ({row.get('jurisdiction')}), and what remains to be done for it?")
    return {"id": f"Q-{rid}" + ("" if role == row_professionals(row)[0] else f"-{SLUG[role]}"),
            "kind": "regulatory row", "role": role, "register": f"{INPUTS['register']}#{rid}",
            "activity": row.get("activity"), "obligation": row.get("obligation_class"),
            "asks": asks, "established": est,
            "not_asked": "what is established here: the activity, the features it touches and the sources read",
            "unblocks": {"rows": [rid], "holds": "every" if every else holds,
                         "release_item": row.get("release_item")},
            "when": _when_of_row(row, role), "state": "prepared"}


_SPLIT = re.compile(r",\s+|;\s+|\s+and\s+(?=(?:the|a|an|its|both|once)\b)")


def clause_of(condition: str, role: str) -> str:
    """The part of a hold's condition that names this professional: the narrowest thing to ask them."""
    pats = [p for p, r, _k in RD._WHO if r == role]
    parts = [p.strip() for p in _SPLIT.split(condition or "") if p.strip()]
    mine = [p for p in parts if any(re.search(pat, p.lower()) for pat in pats)]
    return "; ".join(mine) if mine else (condition or "")


def hold_question(p: dict, role: str, kind: str) -> dict:
    hid = p["id"]
    clause = clause_of(str(p.get("condition") or ""), role)
    est = [{"class": e.get("class"), "pointer": e.get("pointer"), "says": e.get("says")} for e in p.get("evidence") or []]
    est.append({"class": "E1", "pointer": f"{INPUTS['readiness']}#{hid}",
                "says": f"the hold is {'built' if p.get('built') else 'not built'} and held from the public; its "
                        f"phase: {p.get('phase')}"})
    return {"id": f"Q-{hid}-{SLUG[role]}", "kind": "hold condition", "role": role,
            "register": f"docs/HOLDS_REGISTER.json#{hid}", "what": p.get("what"), "clause": clause,
            "asks": (f"Given what is established here, what must {role} see to give the part of {hid}'s release "
                     f"condition quoted with this question ({kind}), and what remains to be done for it?"),
            "established": est, "not_asked": "what is established here: the hold's evidence by class and its state",
            "unblocks": {"rows": [], "holds": [hid]}, "phase": p.get("phase"),
            "when": WHEN[role], "state": "prepared"}


def ip_questions(ip: dict) -> List[dict]:
    """G128's questions for the solicitor (P18.16: the IP and licence inventory joins the solicitor's request)."""
    out = []
    for q in ip.get("questions") or []:
        if not isinstance(q, dict) or not q.get("id"):
            continue
        out.append({"id": f"Q-IP-{q['id']}", "kind": "IP and licence", "role": "a solicitor",
                    "register": f"{INPUTS['ip']}#{q['id']}", "question_as_written": q.get("question"),
                    "asks": "The question quoted here, as G128's inventory words it, on the records stated in the IP "
                            "and licence pack.",
                    "established": [{"class": "E1", "pointer": f"{INPUTS['ip']}#{q.get('part')}",
                                     "says": "read from git's own record and the registers by scripts/ip_licence_pack.py "
                                             f"at {str((ip.get('as_of') or {}).get('commit') or '')[:12]}"}],
                    "not_asked": "the commit record, the licence boundary and the package census, stated in the pack",
                    "unblocks": {"rows": [], "holds": []}, "when": WHEN["a solicitor"], "state": "prepared"})
    return out


def source_questions(t: Dict[str, Any]) -> List[dict]:
    """G152 (FU-3431): the questions a source row itself holds for the solicitor (questions_for_the_solicitor of
    docs/SOURCES.json), word for word, each with the row it stands on. No answer is given or suggested."""
    out = []
    for s in t["sources"].get("rows") or []:
        if not (isinstance(s, dict) and s.get("read_on") and s.get("questions_for_the_solicitor")):
            continue
        rows = [r["id"] for r in t["register"]["rows"] if s["id"] in (r.get("sources") or [])]
        for n, words in enumerate(s["questions_for_the_solicitor"], 1):
            out.append({"id": f"Q-SRC-{s['id']}-{n}", "kind": "source read", "role": "a solicitor",
                        "register": f"{INPUTS['sources']}#{s['id']}", "question_as_written": words,
                        "asks": "The question quoted here, as the row of the register of sources words it.",
                        "established": [{"class": "E0", "pointer": f"{INPUTS['sources']}#{s['id']}",
                                         "says": f"a source read in-house, last on {_last_read(s)}"}],
                        "not_asked": "what the source says: its row of the register of sources states it",
                        "unblocks": {"rows": rows, "holds": []}, "when": WHEN["a solicitor"], "state": "prepared"})
    return out


def _last_read(s: dict) -> str:
    """The latest date the row says it was read on (its own, or a whole or further read kept beside it)."""
    dates = [str(s.get("read_on"))] + [str((s.get(k) or {}).get("on")) for k in ("read_again", "read_whole", "words",
                                                                                  "commercial_words")
                                       if isinstance(s.get(k), dict) and (s.get(k) or {}).get("on")]
    return max(dates)


def restates(q: dict) -> List[str]:
    """P18.16 ACCEPT 2: each fact IVVA holds at E2 or above that the question's own asking restates (its words in the
    question). A professional is never asked what IVVA has already established at E2 or above."""
    asks = re.sub(r"\s+", " ", str(q.get("asks") or "").lower())
    out = []
    for e in q.get("established") or []:
        if str(e.get("class") or "E0") < "E2":
            continue
        says = re.sub(r"\s+", " ", str(e.get("says") or "").lower()).strip(" .")
        if len(says.split()) >= 4 and says in asks:
            out.append(f"{q.get('id')} restates a fact IVVA holds at {e.get('class')} ({e.get('pointer')})")
    return out


def questions(t: Dict[str, Any]) -> Tuple[List[dict], List[dict]]:
    """Every question, and what is kept in-house (a row that names no professional)."""
    packs = {p["id"]: p for p in t["readiness"]["holds"]}
    touch = {r["id"]: r for r in t["touch"].get("rows") or [] if isinstance(r, dict)}
    sources = {s["id"]: s for s in t["sources"].get("rows") or [] if isinstance(s, dict) and s.get("id")}
    out, in_house = [], []
    for row in t["register"]["rows"]:
        roles = row_professionals(row)
        if not roles:
            in_house.append({"row": row["id"], "register": f"{INPUTS['register']}#{row['id']}",
                             "who": "the Owner", "why": "the row names no professional: the Owner's own reading"})
            continue
        for role in roles:
            out.append(row_question(row, role, touch.get(row["id"]), sources, packs))
    for p in t["readiness"]["holds"]:
        if RD.RESTRICTED.get(p["id"], ("",))[0] == "never in this phase":
            continue                                    # H25: never in this phase, so nothing is asked of anyone
        seen = set()
        for w in RD.who_of(str(p.get("condition") or "")):
            if w["who"] in ROLES and w["who"] not in seen:
                seen.add(w["who"])
                out.append(hold_question(p, w["who"], w["kind"]))
    out += ip_questions(t["ip"]) + source_questions(t)
    for q in out:
        q["flags"] = restates(q)
    return out, in_house


# ── the packs: P13.18's dossier generator, once ────────────────────────────────────────────────────────────────
def ip_gaps(ip: dict) -> List[str]:
    """FU-3161 - which of the LICENSE changes the product's history holds the included IP and licence pack does not
    yet report, stated in the solicitor's pack while it is so. G128's generator reports every one it finds; the pack is
    read at one commit, and a working branch can hold fewer of them than the main branch does."""
    lb = (ip or {}).get("licence_boundary") or {}
    read = [c["commit"] for c in lb.get("changes") or [] if isinstance(c.get("commit"), str)]
    if read and not all(any(r.startswith(m) for r in read) for m in MAIN_LICENCE_CHANGES):
        return [f"The IP and licence pack included here was read at a commit whose history holds {len(read)} commit(s) "
                f"that changed LICENSE to all rights reserved ({', '.join(r[:8] for r in read)}). The main branch's "
                f"history holds {len(MAIN_LICENCE_CHANGES)}: "
                + " and ".join(f"{c} (dated {d})" for c, d in MAIN_LICENCE_CHANGES.items())
                + ". The generator reports each with its date when it is read there, and the pack is to be written again "
                "at the main branch's commit before it is handed over."]
    return []


def packs(qs: List[dict], t: Dict[str, Any]) -> List[dict]:
    by: Dict[str, List[dict]] = {}
    for q in qs:
        by.setdefault(q["role"], []).append(q)
    out = []
    every_hold = len(t["readiness"]["holds"])
    for role in ROLES:
        mine = by.get(role) or []
        if not mine:
            continue
        #  grouped so that one engagement answers the most: most rows and holds unblocked per question first
        mine.sort(key=lambda q: (-(len(q["unblocks"]["rows"]) * 100 + (every_hold if q["unblocks"]["holds"] == "every"
                                                                        else len(q["unblocks"]["holds"]))), q["id"]))
        holds = set()
        for q in mine:
            holds |= set(t_["id"] for t_ in t["readiness"]["holds"]) if q["unblocks"]["holds"] == "every" \
                else set(q["unblocks"]["holds"])
        rows = sorted({r for q in mine for r in q["unblocks"]["rows"]})
        cites = sorted({str(e.get("pointer") or "").split("#")[0] for q in mine for e in q["established"]}
                       | {q["register"].split("#")[0] for q in mine} - {""})
        includes = []
        if role == "a solicitor":
            includes = [INPUTS["ip"], IP_MD] + [d[0] for d in DRAFTS]
        if role == "a roster scholar":
            includes = [f"docs/assurance/packs/scholar/{s['id']}.md" for s in t["readiness"].get("scholar_packs") or []]
        hold_ids = sorted({h for q in mine for h in (q["unblocks"]["holds"] if q["unblocks"]["holds"] != "every"
                                                      else [])})
        deficiencies = [{"question": q["id"], "missing": "a professional's answer" if q["kind"] != "hold condition"
                         else "the part of the release condition quoted with the question"} for q in mine]
        out.append({
            "id": f"pack-{SLUG[role]}", "role": role, "heading": HEADING, "when": WHEN[role],
            "before_launch": role in BEFORE_LAUNCH, "state": "prepared",
            "scope": (f"{len(mine)} question(s): {len(rows)} regulatory row(s) and {len(holds)} hold(s) their answers "
                      "unblock" + ("; G128's IP and licence questions; and those the sources' own rows hold" if role == "a solicitor" else "")),
            "questions": [q["id"] for q in mine],
            "measure": {"questions": len(mine), "rows_unblocked": len(rows), "holds_unblocked": len(holds),
                        "per_question": [{"question": q["id"], "rows": len(q["unblocks"]["rows"]),
                                          "holds": every_hold if q["unblocks"]["holds"] == "every"
                                          else len(q["unblocks"]["holds"])} for q in mine]},
            "cites": cites + [i for i in includes if i not in cites], "includes": includes,
            "holds_named": hold_ids, "deficiencies": deficiencies,
            "drafts": [{"file": d[0], "what": d[1]} for d in DRAFTS] if role == "a solicitor" else [],
            "known_gaps": ip_gaps(t["ip"]) if role == "a solicitor" else [],
            "requested_work": "a written answer to each question, on what is established here; nothing more",
            "retest": ("after the answer, IVVA prepares again at the exact commit, and the Owner records each "
                       "question's outcome; the row or the hold moves only by the Owner's existing paths"),
            "independence_asked": ("a professional who had no part in building the platform answers in writing to "
                                   "the Owner; no AI answers any question"),
            "fee": FEE, "leaves": "nothing: the Owner sends outside the platform, once, after Phase 18 is built"})
    #  the solicitor's single engagement first (the only one before launch); then the scholar, the safeguarding lead,
    #  the QA signatory and the others later, in PROFESSIONALS' order
    out.sort(key=lambda p: (0 if p["role"] in BEFORE_LAUNCH else 1, ROLES.index(p["role"])))
    for n, p in enumerate(out, 1):
        p["order"] = n
    return out


def build(root: pathlib.Path = ROOT, t: Optional[Dict[str, Any]] = None) -> dict:
    t = t or read_inputs(root)
    qs, in_house = questions(t)
    ps = packs(qs, t)
    doc = {"about": ("G124 (P18.16, P13.18): the outside-review minimiser, rendered by scripts/dossier.py from the "
                     "regulatory register, the touch census, the sources register, the hold readiness and G128's IP "
                     "and licence pack. " + SAID),
           "seat": SEAT, "heading": HEADING, "states": list(STATES),
           "states_said": ("prepared is IVVA's; sent, answered and recorded are the Owner's acts only, by the Owner's "
                           "own command; the platform sends nothing, and before the product is complete nothing "
                           "leaves"),
           "measure": {"questions": len(qs), "kept_in_house": len(in_house),
                       "rows_asked": len({r for q in qs for r in q["unblocks"]["rows"]}),
                       "per_professional": [{"role": p["role"], "questions": p["measure"]["questions"],
                                             "rows_unblocked": p["measure"]["rows_unblocked"],
                                             "holds_unblocked": p["measure"]["holds_unblocked"]} for p in ps],
                       "flagged": sum(1 for q in qs if q["flags"])},
           "in_house": in_house, "questions": qs, "packs": ps}
    return doc


# ── what a draft never carries ─────────────────────────────────────────────────────────────────────────────────
def _own_words(x: Any, out: List[str], key: str = "") -> None:
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in QUOTED:
                _own_words(v, out, k)
    elif isinstance(x, list):
        for v in x:
            _own_words(v, out, key)
    elif isinstance(x, str):
        out.append(x)


def problems(doc: Any) -> List[str]:
    """Everything a prepared draft may never carry: an answer on a question (no AI answers one), a pack or question in
    any state but prepared (the platform never sends), a claim in its own words, a person's name, an e-mail, a host or
    an IP address, a pound figure, a role that is not a professional kind, and a question restating an E2+ fact."""
    out: List[str] = []
    for q in (doc.get("questions") if isinstance(doc, dict) else None) or []:
        if set(q) & set(ANSWER_KEYS):
            out.append(f"{q.get('id')} carries an answer: a question is prepared, never answered by an AI")
        if q.get("state") != "prepared":
            out.append(f"{q.get('id')} is {q.get('state')!r}: IVVA's render is prepared only")
        if q.get("role") not in ROLES:
            out.append(f"{q.get('id')}: who answers is {str(q.get('role'))[:40]!r}, not a professional kind")
        if not str(q.get("register") or "").startswith(("docs/",)):
            out.append(f"{q.get('id')} cites no register row")
        out += list(q.get("flags") or []) + restates(q)
    for p in (doc.get("packs") if isinstance(doc, dict) else None) or []:
        if p.get("state") != "prepared" or set(p) & set(SENT_KEYS):
            out.append(f"{p.get('id')} is shown as sent: the platform never sends, and only the Owner records a state")
        if p.get("heading") != HEADING:
            out.append(f"{p.get('id')} is not headed {HEADING!r}")
        if p.get("before_launch") and p.get("role") not in BEFORE_LAUNCH:
            out.append(f"{p.get('id')}: only the solicitor is engaged before launch")
    own: List[str] = []
    _own_words(doc, own)
    for s in own:
        if CLAIMS.search(s):
            out.append(f"a draft's own words claim {CLAIMS.search(s).group(1)!r}: {s[:60]}")
    out += screen(json.dumps(doc, ensure_ascii=False))
    return sorted(set(out), key=out.index)


def screen(text: str) -> List[str]:
    """No person's name, e-mail, host, IP address or pound figure (quoted text included)."""
    out = []
    if EMAIL.search(text):
        out.append("an e-mail address")
    if HOST.search(text):
        out.append(f"a host ({HOST.search(text).group(0)[:30]})")
    if [m for m in IPV4.findall(text) if m != "127.0.0.1"]:
        out.append("an IP address")
    if POUNDS.search(text):
        out.append("a pound figure (a fee is to be quoted, never stated)")
    if TITLED.search(text) or FIRM.search(text):
        out.append("a person's or a firm's name")
    return out


def draft_problems(rel: str, root: pathlib.Path = ROOT, text: Optional[str] = None) -> List[str]:
    """G137c (FU-3245): what one of the six drafts may never carry or lack. It is headed HEADING and DRAFT_PAGE; every
    [file: PATH] it cites is a file of the tree; every [row: ID] is a row of docs/SOURCES.json read with a date; it
    cites at least one of each; and, as every pack, it carries no claim in its own words (a quoted '>' line or a
    table row of the register's words aside), no person's or firm's name (titled, or bare: named_in, G146), e-mail,
    host, IP address or pound figure. The file itself (no TEXT given) must also be the text read whole and pinned."""
    pinned = text is None                   # the file itself, as the pack includes it; TEXT given is read by its words
    if text is None:
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except OSError:
            return ["the draft is not in the tree"]
    out: List[str] = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != f"# {HEADING}":
        out.append(f"not headed {HEADING!r}")
    if f"> {DRAFT_PAGE}" not in lines[:4]:
        out.append(f"the page does not say {DRAFT_PAGE!r} under its heading")
    files = _CITE_FILE.findall(text)
    rows = _CITE_ROW.findall(text)
    if text.count("[file:") != len(files) or text.count("[row:") != len(rows):
        out.append("a citation is not in the form [file: PATH] or [row: ID] on one line")
    if not files:
        out.append("cites no file of the tree")
    if not rows:
        out.append("cites no dated source")
    for f in sorted(set(files)):
        if not (root / f).is_file():
            out.append(f"cites {f}, which is not a file of the tree")
    try:
        dated = {r["id"]: r.get("read_on") for r in json.loads((root / INPUTS["sources"]).read_text(
            encoding="utf-8"))["rows"]}
    except Exception:                       # noqa: BLE001 - the register not read whole: no row is dated
        dated = {}
    for r in sorted(set(rows)):
        if not dated.get(r):
            out.append(f"cites the source {r}, which docs/SOURCES.json does not hold read with a date")
    out += screen(text)
    now = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if pinned and DRAFTS_READ.get(rel) != now:
        out.append(f"it is not the text that was read whole for a person's name: read it whole, take any out, then pin "
                   f"it in DRAFTS_READ ({now})")
    try:                                    # G146 (FU-3264) - a bare name, in capitals or in lower case, no title needed
        names = named_in(text, register_text(root=root) + "\n" + DRAFT_PHRASES, draft=True)
        if names:
            out.append(f"a person's or a firm's name, or a word neither the registers nor ordinary words hold: "
                       f"{', '.join(names[:3])}")
    except NotRead:
        out.append("the registers or the ordinary words could not be read whole, so the draft was not screened for a "
                   "name")
    out += [f"its own words claim {CLAIMS.search(ln).group(1)!r}: {ln[:60]}" for ln in lines
            if not ln.startswith((">", "|")) and CLAIMS.search(ln)]
    return out


def pack_md(p: dict, by_id: Dict[str, dict]) -> str:
    def q_(text) -> str:
        return "\n".join("> " + ln for ln in str(text or "").splitlines() or [""])
    out = [f"# {HEADING}", "", f"## The outside-review pack for {p['role']} ({p['id']})", "",
           "Prepared by IVVA's Outside Review Preparer; rendered by scripts/dossier.py; do not edit by hand. The "
           "platform sends nothing: only the Owner sends a pack, outside the platform, once, after Phase 18 is built, "
           "and only the Owner records its state. No AI has answered any question here.", "",
           f"- When: {p['when']}", f"- State: {p['state']}", f"- Scope: {p['scope']}",
           f"- Measure (counts, never costs): {p['measure']['questions']} question(s), "
           f"{p['measure']['rows_unblocked']} row(s) and {p['measure']['holds_unblocked']} hold(s) unblocked",
           f"- Fee: {p['fee']}", f"- Independence asked: {p['independence_asked']}",
           f"- Requested work: {p['requested_work']}", f"- Retest: {p['retest']}", "",
           "## The questions, narrowest first by what they unblock", ""]
    for n, qid in enumerate(p["questions"], 1):
        q = by_id[qid]
        out += [f"### {n}. {qid} ({q['kind']}; register: {q['register']})", ""]
        for k, label in (("activity", "The activity (the register's words)"),
                         ("obligation", "The obligation class (the register's words)"),
                         ("what", "What it is (the register's words)"),
                         ("clause", "The part of the release condition (the register's words)"),
                         ("question_as_written", "The question as its register words it")):
            if q.get(k):
                out += [f"{label}:", "", q_(q[k]), ""]
        unb = q["unblocks"]
        out += [f"Asked: {q['asks']}", "", f"Not asked: {q['not_asked']}.", "",
                f"Unblocks: rows {', '.join(unb['rows']) or 'none'}; holds "
                + ("every hold" if unb["holds"] == "every" else (", ".join(unb["holds"]) or "none")) + ".", "",
                f"When: {q['when']}.", "", "Established in-house (classes are labels, never scores; below E4 is not "
                "independently verified):", "", "| Class | Pointer | What it says |", "|---|---|---|"]
        for e in q["established"]:
            out.append(f"| {e['class']} | {e['pointer']} | {str(e['says'] or '').replace('|', '/')} |")
        out.append("")
    out += ["## Deficiencies", ""] + [f"- {d['question']}: {d['missing']}" for d in p["deficiencies"]] + [""]
    if p.get("drafts"):
        out += ["## The drafts (the pack's bodies)", "",
                "Each is headed as this pack is and written by the platform's AI for the professional's review: "
                "not advice, not in force, every fact citing the file of the tree it is read from and every law a "
                "dated row of docs/SOURCES.json. The professional reviews and corrects them; no AI has answered any "
                "question in them.", ""] + [f"- {d['file']}: {d['what']}" for d in p["drafts"]] + [""]
    if p.get("known_gaps"):
        out += ["## Known gaps in what is included", ""] + [f"- {g}" for g in p["known_gaps"]] + [""]
    out += ["## What it cites (each bound by its sha256 at an exact commit by `python scripts/dossier.py pack "
            f"{p['id']} --commit SHA`)", ""] + [f"- {c}" for c in p["cites"]] + [""]
    return "\n".join(out)


def summary_md(doc: dict) -> str:
    m = doc["measure"]
    out = ["# Outside-review requests: IVVA's preparation for the Owner", "", SAID, "",
           f"{m['questions']} question(s) over {m['rows_asked']} regulatory row(s), the holds whose release names a "
           f"professional, G128's IP and licence questions and those the sources' own rows hold; {m['kept_in_house']} row(s) kept in-house; "
           f"{m['flagged']} flagged. Rendered by scripts/dossier.py; do not edit by hand.", "",
           "| Order | Pack | Professional kind | When | Questions | Rows unblocked | Holds unblocked |",
           "|---|---|---|---|---|---|---|"]
    for p in doc["packs"]:
        out.append(f"| {p['order']} | {p['id']} | {p['role']} | {'before launch' if p['before_launch'] else 'later'} "
                   f"| {p['measure']['questions']} | {p['measure']['rows_unblocked']} | "
                   f"{p['measure']['holds_unblocked']} |")
    out += ["", "## Kept in-house", ""] + [f"- {r['row']}: {r['why']}" for r in doc["in_house"]]
    out += ["", "## The states", "", doc["states_said"] + ".", ""]
    return "\n".join(out)


def outputs(doc: dict, root: pathlib.Path = ROOT) -> Dict[pathlib.Path, str]:
    """Every file the render writes; refused whole (ValueError) if any carries what a draft may never carry."""
    by_id = {q["id"]: q for q in doc["questions"]}
    files: Dict[pathlib.Path, str] = {}
    for p in doc["packs"]:
        md = pack_md(p, by_id)
        p["digest"] = _sha(md.encode("utf-8"))
        files[root / PACKS_DIR / f"{p['id']}.md"] = md
    files[root / SUMMARY] = summary_md(doc)
    files[root / RENDER] = json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
    bad = problems(doc)
    for p in doc["packs"]:
        for d in p.get("drafts") or []:
            bad += [f"{d['file']}: {s}" for s in draft_problems(d["file"], root)]
    for path, text in files.items():
        if path.suffix == ".md":
            bad += [f"{path.name}: {s}" for s in screen(text)]
            bad += [f"{path.name}: {ln[:60]}" for ln in text.splitlines()
                    if not ln.startswith(">") and not ln.startswith("|") and CLAIMS.search(ln)]
    if bad:
        raise ValueError("the preparation carries what a draft never may: " + "; ".join(bad[:5]))
    return files


# ── the states: the Owner's records, read here and written only by the Owner's command ─────────────────────────
def store_path():
    from agentic_core.config import data_path
    return data_path(STORE)


def rendered(root: pathlib.Path = ROOT) -> dict:
    d = _read(root, RENDER)
    if not (isinstance(d, dict) and d.get("packs") and d.get("questions")):
        raise NotRead(f"{RENDER} holds no pack: {NOTHING}")
    return d


def _canon(body: dict) -> str:
    return _sha(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


_SHAPE = {"sent": {"state", "pack", "pack_digest"}, "answered": {"state", "pack", "document_digest"},
          "recorded": {"state", "request", "outcome", "summary"}}
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def record_shape(body: dict) -> dict:
    """A state record's fields, exactly (no other key: no name, no text of the professional's); {} when not."""
    st = body.get("state") if isinstance(body, dict) else None
    if st not in _SHAPE or set(body) != _SHAPE[st]:
        return {}
    for k in ("pack_digest", "document_digest"):
        if k in body and not _HEX64.match(str(body[k])):
            return {}
    return dict(body)


def state_records() -> List[dict]:
    """The Owner's state records in the order written (raises when not read whole: nothing is named)."""
    from agentic_core import holds as H
    rows = H._owner_records(store_path(), RECORD_KIND, FINGERPRINT, record_shape, ATTESTATIONS)
    for r in rows:
        if r.get("action") == "release":
            body = {k: v for k, v in r.items() if k not in ("kind", "action", "at", "by", "attestations", FINGERPRINT)}
            if _canon(body) != r.get(FINGERPRINT):
                raise ValueError("a state record whose fingerprint is not its fields'")
    return rows


def live(records: Optional[List[dict]] = None) -> List[dict]:
    """The state records not withdrawn, in the order written."""
    records = state_records() if records is None else records
    gone = {r[FINGERPRINT] for r in records if r.get("action") == "withdraw"}
    return [r for r in records if r.get("action") == "release" and r[FINGERPRINT] not in gone]


def product_complete(prompt_text: Optional[str] = None) -> Tuple[bool, List[str]]:
    """Whether the product is complete for sending (decision 2: after Phase 18 is built): every P18 item done."""
    from agentic_core import plan_followups as pf
    try:
        items = pf.plan_items(prompt_text if prompt_text is not None else pf.read_doc(pf.PROMPT))
    except Exception:                       # noqa: BLE001 - unread is never complete
        return False, ["the delivery plan could not be read"]
    if not items:
        return False, ["the delivery plan could not be read"]
    still = sorted({it["slot"] for it in items if not it["done"] and it["slot"] in pf.PHASE_18_ITEMS},
                   key=lambda s: int(s.split(".")[1]))
    return (not still), still


#  G124 review: the professional's own voice (a firm writes "we", "our view"); the Owner's summary speaks of them
VOICE = re.compile(r"(?i)\b(?:we|us|our|ours)\b")
_CAPS = re.compile(r"(?:^|(?<=[^A-Za-z0-9'\-]))([A-Z][A-Za-z'\-]*)")
OPENERS = ("Yes", "No", "It", "They", "The", "A", "An", "Not", "None", "Nothing", "Both", "Each", "Every")
_STARTS = re.compile(r"(?:^|[.!?:;]\s+|\n\s*)$")


def register_text(doc: Optional[dict] = None, root: Optional[pathlib.Path] = None) -> str:
    """The prepared questions' and the registers' own text, as written."""
    words = [json.dumps(doc, ensure_ascii=False)] if doc is not None else []
    for rel in INPUTS.values():                     # the registers' own words: the Act, the regulator, the source
        try:
            words.append(((root or ROOT) / rel).read_text(encoding="utf-8"))
        except OSError as e:
            raise NotRead(f"{rel} could not be read whole ({e.__class__.__name__}): {NOTHING}")
    return "\n".join(words)


def register_vocabulary(doc: dict) -> set:
    """The words the prepared questions and the registers use (as written): the summary's own vocabulary."""
    return set(_VOCAB.findall(register_text(doc))) | set(OPENERS)


#  G146 (FU-3248, FU-3264) - THE ONE NAME SCREEN BY ITS WORDS (agentic_core/person_names.py unknown_names), over the
#  Owner's summary and the six drafts: a word, in capitals or in lower case, that is neither an ordinary word nor the
#  registers' own reads as a name, wherever it stands; two capitalised words inside a sentence that the registers never
#  hold side by side do too. What no rule about words can catch is said in that module, and the Owner states it.
_VOCAB = re.compile(r"[A-Za-z][A-Za-z'\-]*")
_NOT_PROSE = re.compile(r"\[(?:file|row): [^\]\n]*\]|`[^`\n]*`|\bFU-\d+\b|\b\w*_\w+(?:\.\w+)?")
#  the names of places and laws the six drafts use beside each other and the registers do not
DRAFT_PHRASES = "United States"


def named_in(text: str, context: str, draft: bool = False) -> List[str]:
    """The words of TEXT that read as a person's or a firm's name beside CONTEXT (the registers' own text). DRAFT: the
    text is one of the six tracked drafts, whose citations, code spans and file names are not prose; in a text a person
    types nothing is passed over (G146 review 1: a name between backticks was kept as a confirmed field). A list of
    ordinary words not read whole raises NotRead: the text is not screened, so it is refused."""
    from agentic_core import person_names as PN
    known = {p for w in _VOCAB.findall(context) for p in (w, re.sub(r"'s$", "", w), *w.split("-"))} | set(OPENERS)
    try:
        return PN.unknown_names(_NOT_PROSE.sub(" ; ", text) if draft else text, known, phrases=context)
    except PN.Unread as e:
        raise NotRead(f"{e}: {NOTHING}") from None


def unknown_proper_words(text: str, doc: dict) -> List[str]:
    """G124 review - the capitalised words of a summary that the prepared questions and packs never use: a person's or
    a firm's name, typed bare ("Jane Smith", "Smith & Partners"). The Owner's summary uses the register's own proper
    words (the Act, the regulator, DPIA); a sentence's first word passes when the render uses it in lower case."""
    vocab = register_vocabulary(doc)
    lower = {w.lower() for w in vocab}
    out = []
    for m in _CAPS.finditer(text):
        w = re.sub(r"'s$", "", m.group(1))
        if w in vocab or (_STARTS.search(text[:m.start()]) and w.lower() in lower):
            continue
        out.append(w)
    return out


def summary_problems(text: str, doc: Optional[dict] = None) -> List[str]:
    """The Owner's summary of an answer: the Owner's own words, short; never the professional's text or name."""
    from agentic_core.person_names import places_of          # G146 review 1 - a refusal says where, never the words
    out = []
    if VOICE.search(text):
        out.append("the summary speaks as the professional (we, us, our): the Owner's own words about the answer, "
                   "never the professional's text")
    if doc is not None:
        odd = unknown_proper_words(text, doc)
        if odd:
            out.append(f"the summary names, at {places_of(text, odd) or 'a word'}, a capitalised word the prepared "
                       "questions and the registers never use: a person's or a firm's name is never kept (write the professional's "
                       "kind, in lower case)")
    if not text.strip():
        out.append("the summary is empty")
    if len(text) > SUMMARY_MOST:
        out.append(f"the summary is longer than {SUMMARY_MOST} characters: the Owner's summary, never the answer's text")
    if re.search(r"[\"\u201c\u201d][^\"\u201c\u201d]{40,}[\"\u201c\u201d]", text):
        out.append("the summary quotes a passage: the Owner's own words only, never the professional's text")
    out += screen(text)
    try:
        from agentic_core.api.v200.contribute import person_name_shapes, personal_shapes
        out += personal_shapes(text)
        #  G136a (FU-3248) - the platform's shared name screen, with the registers' own words as what is known: a
        #  person's name typed wholly in lower case ("jane smith says ...") is refused before anything is written
        out += [f"the summary holds {w}: a person's or a firm's name is never kept (write the professional's kind, "
                "in lower case)" for w in person_name_shapes(text, {w.lower() for w in register_vocabulary(
                    doc if doc is not None else rendered())})]
        #  G146 (FU-3248) - and by its words: a name in lower case inside a longer clause, with no cue beside it
        names = named_in(text, register_text(doc if doc is not None else rendered()))
        if names:
            out.append(f"the summary holds, at {places_of(text, names)}, what neither the registers nor ordinary words hold: a "
                       "person's or a firm's name is never kept (write the professional's kind; if it is not a name, "
                       "use an ordinary word)")
    except ImportError:                     # pragma: no cover - the platform's screen is always there
        out.append("the privacy screen could not be loaded")
    except NotRead:                         # the registers not read whole: the name screen cannot pass it
        out.append("the registers could not be read whole, so the summary could not be screened for a name")
    return out


def state_fields(given: Dict[str, Any], doc: Optional[dict] = None, records: Optional[List[dict]] = None,
                 complete: Optional[Tuple[bool, List[str]]] = None) -> Dict[str, Any]:
    """A state the Owner records, checked whole (raises ValueError, nothing written): its fields exactly; `sent` only
    once the product is complete and only of the pack as prepared now (its digest); `answered` only of a pack sent;
    `recorded` only of a question in an answered pack, with an outcome and the Owner's summary. Returns the subject
    with its fingerprint. Called by the Owner's command (owner_records); this module writes nothing."""
    body = {k: (v.strip() if isinstance(v, str) else v) for k, v in dict(given).items()}
    st = body.get("state")
    if st not in OWNER_STATES:
        raise ValueError(f"the state is one of {', '.join(OWNER_STATES)} (prepared is IVVA's), not {st!r}")
    if set(body) != _SHAPE[st]:
        extra = sorted(set(body) - _SHAPE[st])
        raise ValueError(f"a {st} record holds exactly {', '.join(sorted(_SHAPE[st]))}"
                         + (f"; never {', '.join(extra)} (no name, no text of the professional's)" if extra else ""))
    doc = doc if doc is not None else rendered()
    recs = live(records)
    packs_ = {p["id"]: p for p in doc["packs"]}
    qs = {q["id"]: q for q in doc["questions"]}

    def has(state: str, pack: str) -> bool:
        return any(r.get("state") == state and r.get("pack") == pack for r in recs)
    if st == "sent":
        done, still = complete if complete is not None else product_complete()
        if not done:
            raise ValueError(NOTHING_LEAVES.format(open=(", ".join(still[:6]) + (" ..." if len(still) > 6 else ""))
                                                   or "an item is"))
        p = packs_.get(body["pack"])
        if p is None:
            raise ValueError(f"{body['pack']!r} is not a prepared pack")
        if body["pack_digest"] != p.get("digest"):
            raise ValueError("the digest is not the pack's as prepared now: send the pack as it is, and record its "
                             "digest")
        if has("sent", p["id"]):
            raise ValueError(f"{p['id']} is recorded as sent already (once: decision 2)")
    elif st == "answered":
        if body["pack"] not in packs_ or not has("sent", body["pack"]):
            raise ValueError(f"{body['pack']!r} is not a pack recorded as sent")
        if not _HEX64.match(str(body["document_digest"])):
            raise ValueError("the answer is recorded by its sha256 only (the file stays on the Owner's machine)")
    else:
        q = qs.get(body["request"])
        if q is None:
            raise ValueError(f"{body['request']!r} is not a prepared question")
        pack = f"pack-{SLUG[q['role']]}"
        if not has("answered", pack):
            raise ValueError(f"{pack} is not recorded as answered")
        outcomes = ROW_OUTCOMES if q["kind"] == "regulatory row" else HOLD_OUTCOMES
        if body["outcome"] not in outcomes:
            raise ValueError(f"the outcome is one of {', '.join(outcomes)}")
        bad = summary_problems(str(body["summary"]), doc)
        if bad:
            raise ValueError("the summary is refused: " + "; ".join(bad))
        if any(r.get("state") == "recorded" and r.get("request") == q["id"] for r in recs):
            raise ValueError(f"{q['id']} is recorded already: withdraw that record first")
    if record_shape(body) != body:
        raise ValueError("the record is not whole")
    return {**body, FINGERPRINT: _canon(body)}


def states(doc: Optional[dict] = None, records: Optional[List[dict]] = None) -> Dict[str, Any]:
    """Each pack's and each question's state now, from the Owner's records (prepared when none)."""
    doc = doc if doc is not None else rendered()
    recs = live(records)
    out = {"packs": {}, "questions": {}}
    for p in doc["packs"]:
        st = "prepared"
        for s in ("sent", "answered"):
            if any(r.get("state") == s and r.get("pack") == p["id"] for r in recs):
                st = s
        out["packs"][p["id"]] = st
    for q in doc["questions"]:
        st = out["packs"].get(f"pack-{SLUG[q['role']]}", "prepared")
        if any(r.get("state") == "recorded" and r.get("request") == q["id"] for r in recs):
            st = "recorded"
        out["questions"][q["id"]] = st
    return out


def next_owner_path(request: str, doc: Optional[dict] = None, records: Optional[List[dict]] = None) -> Dict[str, Any]:
    """What the Owner's recorded outcome moves, and by which EXISTING owner path (this module writes neither)."""
    doc = doc if doc is not None else rendered()
    q = next((x for x in doc["questions"] if x["id"] == request), None)
    if q is None:
        raise ValueError(f"{request!r} is not a prepared question")
    recs = live(records)
    rec = next((r for r in recs if r.get("state") == "recorded" and r.get("request") == request), None)
    if rec is None:
        return {"request": request, "state": states(doc, records)["questions"][request], "moves": "nothing yet"}
    pack = f"pack-{SLUG[q['role']]}"
    ans = next((r for r in recs if r.get("state") == "answered" and r.get("pack") == pack), None)
    if q["kind"] == "regulatory row":
        rid = q["unblocks"]["rows"][0]
        if rec["outcome"] == "unresolved":
            path = f"the row {rid} stays unresolved and its item stays open"
        else:
            path = (f"the register's row {rid}: status {rec['outcome']} with owner_record {{kind: {RECORD_KIND}, "
                    f"digest: {ans['document_digest'] if ans else '?'}, on: {rec['at'][:10]}}} and a dated primary "
                    "source (scripts/regulatory_register.py --check), written by a round on this record; then the "
                    "Owner's sign-off of its item")
    elif q["kind"] == "hold condition":
        path = (f"the Owner's sign-off of the item that carries {', '.join(q['unblocks']['holds'])}'s condition on the "
                "list before public release, recorded by a round on the Owner's word; the hold stays held until the "
                "Owner's dated release and manifest" if rec["outcome"] == "answered" else
                "the hold stays held and its item stays open")
    else:
        path = "G128's IP and licence pack keeps the question; the Owner's own decision follows"
    return {"request": request, "state": "recorded", "outcome": rec["outcome"], "moves": path,
            "written_here": "nothing"}


def send(*_a: Any, **_k: Any) -> None:
    """There is no send. The Owner sends outside the platform (decision 15); this always refuses."""
    raise PermissionError(SEND_REFUSED)
