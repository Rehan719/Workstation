import re
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr

from agentic_core.auth import core as _core
from agentic_core.auth import testers as _testers
from agentic_core.auth.core import (auth_enabled, get_current_user, is_review_record, request_owner_id, require_admin,
                                    reviewer_mark, user_can_access)
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

router = APIRouter(prefix="/contribute", tags=["User Empowerment"])

#  W1672 - FEEDBACK, KEPT UNDER THE ACCOUNT THAT LEFT IT. This route kept whatever body it was sent in this process's
#  memory, under no one, and nothing read it. A person's feedback is now a text and the page it was left on, kept on
#  the data disk under their account (owner_id, as every record a request makes is), a reviewer's marked as a
#  reviewer's (reviewer_mark). Each person reads their own; an administrator reads everyone's. The store is read
#  whole before it is written, so one that cannot be read is never replaced.
#  W413 - nothing scores feedback; the answer says only that it was kept.
FEEDBACK_STORE = data_path("feedback.json")
TEXT_MAX = 4000
PAGE_MAX = 300


#  W1674 (P4.2, the testers' row) - THE FEEDBACK WORKFLOW PER ROLE. Every tester (an AI persona, or from January a
#  person invited in one of the eleven roles, agentic_core/auth/testers.py) leaves feedback through the form for their
#  own role: its questions, and how much it mattered. An AI tester's item names the run it was found in (RUN_ID's
#  shape, which W1675's harness makes) and its steps in that run's transcript, so it can be replayed; a person's never
#  carries a run. Every answer that shows an item says whether it is AI-simulated, and when it is, the label sentence.
#  The administrator reads everything in one inbox, people's and AI-simulated items counted apart (never one figure
#  that adds both), and triages each item: a row drafted, a duplicate, not a defect, or for the Owner. The Owner's
#  ruling of 2026-11-28 (about 14:15): a finding counts only if it reproduces on replay, so an AI tester's item never
#  takes "row drafted" - its row comes only from its tester pass's findings (W1676). A drafted row is exported for a
#  round to register through scripts/followups.py (scripts/feedback_rows.py); no route here writes the register or
#  any repository file. The store is still read whole and written whole under its lock (fine for a handful of testers
#  and eleven personas filing tens of items each; not for open use).
RUN_ID = r"^run-[0-9a-f]{16}$"
ANSWER_MAX = 1000
STEPS_MAX = 50
NOTE_MAX = 2000
TITLE_MAX = 200
WHY_MAX = 4000
HOW_MUCH = ("it stopped me", "it slowed me", "a small thing", "a suggestion")
ROW_DRAFTED, DUPLICATE, NOT_A_DEFECT, FOR_THE_OWNER = "row drafted", "duplicate", "not a defect", "for the Owner"
STATES = (ROW_DRAFTED, DUPLICATE, NOT_A_DEFECT, FOR_THE_OWNER)
NEW = "new"                                  # the state of an item no one has triaged
TRIAGED = "triaged"
SEVERITIES = ("high", "medium", "low")
GENERAL_QUESTIONS = (
    ("trying", "What were you trying to do?"),
    ("happened", "What happened?"),
    ("expected", "What did you expect to happen?"),
)
GENERAL_FORM = "general"
AI_ROW_REFUSED = ("An AI tester's finding becomes a row only through its tester pass's findings, once it reproduces "
                  "on replay.")
RUN_ONLY_AI = ("A run is named only on an AI tester's item (a synthetic account's), so nothing was kept: a person's "
               "feedback names no run.")
RUN_SHAPE = "The run must be of the shape run-<16 hex digits>, as a tester pass names its runs, so nothing was kept."
STEPS_NEED_RUN = "Steps are the step numbers of a run's transcript, so they need the run, and nothing was kept."
PERSON_WORDS = ("A person's words are never copied into a row: the administrator writes the draft in their own "
                "words, and a draft holding an address or a number's shape is held back from the export.")
_ID = re.compile(r"^[0-9a-f]{12}$")
_ROW_ID = re.compile(r"^FU-\d+$")


class FeedbackRequest(BaseModel):
    """W1674 - extra="forbid": a body that claims ai_simulated, tester_role or owner_role (or anything this form does
    not ask) is refused 422 with nothing kept; those come from the account alone."""
    model_config = ConfigDict(extra="forbid")
    text: StrictStr
    page: StrictStr = ""
    answers: Dict[StrictStr, StrictStr] = {}
    how_much: Optional[StrictStr] = None
    run: Optional[StrictStr] = None
    steps: List[StrictInt] = []


class RowDraft(BaseModel):
    """The administrator's draft of a register row, in their own words. Anything else sent with it (a provenance
    claimed by the body among it) is ignored: the provenance is built from the record."""
    model_config = ConfigDict(extra="ignore")
    title: StrictStr
    why: StrictStr
    severity: StrictStr
    files: List[StrictStr] = []


class TriageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: StrictStr
    note: StrictStr = ""
    draft: Optional[RowDraft] = None
    duplicate_of: Optional[StrictStr] = None


def _feedback(strict: bool) -> list:
    try:
        return read_json_strict(FEEDBACK_STORE, [], list)
    except StoreUnavailable as exc:
        if strict:
            raise HTTPException(status_code=503, detail=(f"The feedback store could not be read whole ({exc.problem}), "
                                                         f"so nothing was kept and it is left as it is."))
        raise HTTPException(status_code=503, detail=f"The feedback store could not be read whole ({exc.problem}).")


def _review_names() -> set:
    """W1950 - the review-accounts log's names, read once for an answer that counts: a review account's feedback is
    listed and marked, and left out of the own list's total, the inbox's counts and the export, as W1950 left it out
    of the listing's total. A log not read whole is refused (503), never a 500 nor a count read short."""
    from agentic_core.auth import review_accounts as _ra1950
    try:
        return _ra1950.logged_names()
    except (OSError, ValueError):
        raise HTTPException(status_code=503, detail="The review-accounts log could not be read whole, so the feedback "
                                                    "total cannot be given; nothing was changed.") from None


def _account(user: Any) -> Optional[dict]:
    """The caller's account record (its tester role and mark), read from the users store; none with sign-in off."""
    if not auth_enabled() or not isinstance(user, dict):
        return None
    acct = _core._get_user_strict(user.get("username"))    # W1710: read whole, or 503 (base-fix)
    return acct if isinstance(acct, dict) else None


def form_of(acct: Optional[dict]) -> Dict[str, Any]:
    """The form an account fills: its tester role's questions (W1673's registry), or the general form."""
    role_id = _testers.tester_role_of(acct)
    entry = _testers.role(role_id) if role_id else None
    questions = entry["feedback_questions"] if entry else GENERAL_QUESTIONS
    ai = _testers.is_synthetic(acct)
    return {"form": role_id or GENERAL_FORM, "role": role_id, "role_label": entry["label"] if entry else None,
            "questions": [{"id": q, "question": t} for q, t in questions], "how_much": list(HOW_MUCH),
            "ai_simulated": ai, **({"label": _testers.AI_SIMULATED_LABEL} if ai else {})}


def ai_simulated(rec: Any) -> bool:
    """Whether an item is AI-simulated: whatever testers.evidence_of_a_person says is not a person's."""
    return not _testers.evidence_of_a_person(rec)


def state_of(rec: dict) -> str:
    hist = ((rec.get("triage") or {}).get("history") or []) if isinstance(rec.get("triage"), dict) else []
    return hist[-1]["to"] if hist and isinstance(hist[-1], dict) and hist[-1].get("to") in STATES else NEW


def _label_of(role_id: Any) -> Optional[str]:
    entry = _testers.role(role_id)
    return entry["label"] if entry else None


def shown(rec: dict, everything: bool = False, held: Optional[set] = None) -> Dict[str, Any]:
    """One item as an answer shows it: always whether it is AI-simulated, with the label sentence and its run and
    steps when it is; the triage state word; and only for the administrator (everything) the history, the draft and
    the note, and whose it is. W1950 - a review account's item says so (review_account: its mark, or that the log
    names its owner); `held` is the log's names (none given: the mark alone)."""
    ai = ai_simulated(rec)
    out = {"feedback_id": rec.get("feedback_id"), "text": rec.get("text"), "page": rec.get("page"),
           "left_at": rec.get("left_at"), "form": rec.get("form_role") or GENERAL_FORM,
           "role_label": _label_of(rec.get("form_role")), "answers": dict(rec.get("answers") or {}),
           "how_much": rec.get("how_much"), "ai_simulated": ai, "state": state_of(rec)}
    if is_review_record(rec, held if held is not None else set()):
        out["review_account"] = rec.get(_core.REVIEW_MARK) or "named in the review-accounts log"
    if ai:
        out.update(label=_testers.AI_SIMULATED_LABEL, run=rec.get("run"), steps=list(rec.get("steps") or []),
                   row_from=AI_ROW_REFUSED)
    if everything:
        tri = rec.get("triage") if isinstance(rec.get("triage"), dict) else {}
        out.update(owner_id=rec.get("owner_id"), owner_role=rec.get("owner_role"),
                   history=list(tri.get("history") or []), draft=tri.get("draft"),
                   duplicate_of=tri.get("duplicate_of"))
    return out


_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
_PHONE = re.compile(r"(?<![\w+-])(?:\+44\s?|0)\d{2,4}[\s-]?\d{3,4}[\s-]?\d{3,4}(?![\w-])")
_POSTCODE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b")
_NINO = re.compile(r"\b[A-CEGHJ-PR-TW-Z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b")
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")


def _luhn(digits: str) -> bool:
    total, odd = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if odd:
            d = d * 2 - 9 if d > 4 else d * 2
        total, odd = total + d, not odd
    return total % 10 == 0


def personal_shapes(text: Any) -> List[str]:
    """THE PRIVACY SCREEN (W1674's export, scripts/feedback_rows.py, and the testers' harness and rows): the shapes
    of personal data a text holds, each NAMED, never echoed - an email address at any domain but example.com,
    example.co.uk or example.org; a phone number's, a UK postcode's, a National Insurance number's or a card number's
    (Luhn) shape; and whatever privacy_exposure.scan_one finds (credentials, case numbers, private markers)."""
    text = str(text or "")
    found = []
    for m in _EMAIL.finditer(text):
        if m.group(1).lower() not in _testers.EXAMPLE_DOMAINS:
            found.append("an email address at a real-looking domain")
            break
    cards = [m.group(0) for m in _CARD.finditer(text)]
    if any(_luhn(re.sub(r"\D", "", c)) for c in cards if 13 <= len(re.sub(r"\D", "", c)) <= 19):
        found.append("a card number's shape")
    elif _PHONE.search(text):
        found.append("a phone number's shape")
    if _POSTCODE.search(text):
        found.append("a UK postcode's shape")
    if _NINO.search(text):
        found.append("a National Insurance number's shape")
    from agentic_core.privacy_exposure import load_markers, scan_one
    for f in scan_one("feedback-draft.txt", text.encode("utf-8"), load_markers()):
        if f.get("kind") != "personal_document" and f["what"] not in found:
            found.append(f["what"])
    return found


#  G136a (FU-3248, FU-3160) - THE NAME SCREEN, shared beside the privacy screen above: the shapes of a person's name a
#  short text holds, each NAMED, never echoed. The platform keeps no census of people's names (no tracked file may hold
#  one), so the rule reads the SHAPES around a name, carefully, so that an ordinary description passes:
#    (1) a title before a word: Mr, Mrs, Ms, Mx, Dr, Prof, Professor, Sir, Dame, Lord, Lady (any case but "ms", "miss"
#        and "lord"/"lady" in lower case, which are ordinary words or units), the word after it not a small word;
#    (2) a word that says a person did something to a thing or answered ("serviced by", "fitted by", "owned by",
#        "spoke to", "ask for", "named", "called", "contact", ...) before two capitalised words that are not a firm's
#        style (Ltd, Limited, plc, LLP, Inc, Co, Group, Services, ...): "serviced by Jo Bloggs", never "by Bosch";
#  and, given `known` (the words the registers and the prepared questions use, lower case: outside_review's summary),
#  a person's name typed wholly in lower case:
#    (3) one or two words `known` never uses, before a word of speaking (says, advised, confirmed, ...) or after a cue
#        ("spoke to", "per", "from", "according to", "asked", ...), or as the possessive of such a word;
#    (4) exactly two words `known` never uses, neither inflected as English words are (-ed, -ing, -ly, -tion, ...),
#        standing as a clause of their own (between the text's ends or punctuation): "jane smith." or "- jane smith,".
#        A two-word fragment of ordinary words the registers never use ("minor tweak.") is refused by it too: the
#        Owner writes it as a sentence ("a minor tweak is asked for"), which passes.
#  WHAT IT CANNOT CATCH (said, not hidden): a capitalised name standing bare with no title or cue (it reads as a make or
#  model's name); a lower-case name inside a longer clause with no cue or word of speaking around it; a name that is
#  also a word the registers use ("will", "grace", "rose"); a single initial. The Owner's private-marker list (above)
#  still catches the names it lists.
_SMALL = frozenset(("the", "a", "an", "to", "of", "it", "this", "that", "these", "those", "any", "all", "each", "our",
                    "your", "their", "its", "out", "on", "in", "for", "with", "and", "or", "but", "not",
                    "no", "is", "was", "be", "as", "at", "so", "if", "we", "you", "they", "i", "me", "us",
                    "them", "one", "who", "what", "which", "there", "here", "then", "than", "more", "most", "some",
                    "none", "every", "both", "either", "neither", "own", "same", "such", "very", "too", "also", "only",
                    "just", "now", "yet", "still", "again", "further", "by", "from", "per", "via"))
_TITLE = re.compile(r"(?:(?<=[^A-Za-z])|^)(?:(?i:mr|mrs|mx|dr|prof|professor|sir|dame)|Ms|Miss|Lord|Lady)\.?\s+"
                    r"([A-Za-z][A-Za-z'\-]+)")
_FIRM = frozenset(("ltd", "limited", "plc", "llp", "inc", "co", "group", "services", "service", "solicitors",
                   "chambers", "partners", "company", "corporation", "corp", "gmbh", "uk", "store", "stores", "shop"))
_DID = (r"(?:serviced|repaired|fitted|installed|maintained|inspected|cleaned|checked|tested|signed|owned|lent|"
        r"borrowed|given|looked\s+after|cared\s+for|answered|advised|reviewed|written)\s+(?:by|to)|belongs\s+to|"
        r"spoke\s+(?:to|with)|speaking\s+(?:to|with)|ask\s+for|named|according\s+to|emailed|phoned|met\s+with")
_CUE_CAPS = re.compile(r"(?i:\b(?:" + _DID + r"|called|contact))\s+([A-Z][a-z'\-]+)\s+([A-Z][A-Za-z'\-]+)")
#  present-tense and plain past words of speaking only: a passive participle ("caution advised") is ordinary prose
_SPEAK = ("says", "said", "thinks", "thought", "wrote", "writes", "replied", "replies", "agrees", "recommends",
          "suggests", "explains", "believes", "feels", "considers", "warns", "doubts", "tells", "told", "confirms",
          "advises", "answers", "notes", "states")
_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*|[.,;:!?()\[\]\-\u2013\u2014\n]")
#  G136a review 2 - the cues rule (3) names ("per", "from", "asked") and the ones a summary uses for who answered
#  ("said", "told", "checked with", "consulted", "a call with"): lower-case only (rule (3) needs `known`)
_CUE_ONLY_LOWER = (r"per|from|asked|said|told|consulted|"
                   r"(?:checked|confirmed|agreed|discussed|call|meeting|spoke|talked|met)\s+with")
#  and the professional's kind, which the Owner is asked to write in a name's place, is never read as a name
_KINDS = frozenset(("counsel", "barrister", "barristers", "solicitor", "solicitors", "lawyer", "lawyers",
                    "accountant", "accountants", "adviser", "advisers", "advisor", "advisors", "scholar", "scholars",
                    "regulator", "regulators", "professional", "professionals", "auditor", "auditors"))
_CUE_LOWER = re.compile(r"(?i)\b(?:" + _DID + r"|" + _CUE_ONLY_LOWER + r")\s+([a-z][a-z'\-]+)(?:\s+([a-z][a-z'\-]+))?")
_INFLECTED = re.compile(r"(?:ed|ing|ly|tion|sion|ment|ness|ity|ous|ive|able|ible|ful|less|ise|ize|ance|ence)$")
_POSSESSIVE = re.compile(r"(?i)\b([a-z][a-z\-]+)'s\b")


def person_name_shapes(text: Any, known: Optional[set] = None) -> List[str]:
    """THE NAME SCREEN (G136a; FU-3248, FU-3160): the shapes of a person's name `text` holds, named, never echoed. See
    the rules above and what they cannot catch. `known`, when given, is the set of lower-case words the text's own
    context uses (outside_review: the registers and the prepared questions), which turns on rules (3) and (4)."""
    text = str(text or "")
    found: List[str] = []

    def add(what: str) -> None:
        if what not in found:
            found.append(what)
    for m in _TITLE.finditer(text):
        if m.group(1).lower() not in _SMALL:
            add("a person's name after a title (Mr, Mrs, Dr, ...)")
            break
    for m in _CUE_CAPS.finditer(text):
        if m.group(2).lower() not in _FIRM and m.group(1).lower() not in _SMALL:
            add("a person's name after a word that says a person acted (serviced by, spoke to, named, ...)")
            break
    if known is None:
        return found
    kn = {w.lower() for w in known} | _SMALL | _KINDS

    def unknown(w) -> bool:
        return bool(w) and w.lower() not in kn and w.lower() not in _SPEAK and w.isalpha()
    toks = _WORD.findall(text)
    words = [t for t in toks]
    for n, t in enumerate(words):
        if t.lower() in _SPEAK and t[:1].islower() and n >= 1:
            prev = [w for w in words[max(0, n - 2):n]]
            if prev and unknown(prev[-1]) and prev[-1][:1].islower() and (
                    len(prev) == 1 or not prev[0][:1].isalpha() or unknown(prev[0]) or prev[0].lower() in _SMALL):
                add("a person's name in lower case before a word of speaking (says, advised, ...)")
                break
    for m in _CUE_LOWER.finditer(text):
        a, b = m.group(1), m.group(2)
        if a[:1].islower() and unknown(a) and (b is None or unknown(b) or b.lower() in kn):
            add("a person's name in lower case after a word that says a person acted (spoke to, per, from, ...)")
            break
    for m in _POSSESSIVE.finditer(text):
        if m.group(1)[:1].islower() and unknown(m.group(1)):
            add("a person's name in lower case as a possessive (someone's view)")
            break
    clause: List[str] = []
    for t in words + ["."]:
        if t[:1].isalpha():
            clause.append(t)
            continue
        if len(clause) == 2 and all(w[:1].islower() and unknown(w) and not _INFLECTED.search(w) for w in clause):
            add("two words the registers never use, standing alone in lower case: a name's shape")
        clause = []
    return found


def provenance_of(rec: dict) -> str:
    """The sentence a drafted row's why opens with, built from the record, never from a body."""
    label = _label_of(rec.get("form_role")) or "general"
    if ai_simulated(rec):
        return (f"From feedback {rec.get('feedback_id')}, left by an AI tester in the {label} role (AI-simulated: not "
                f"a person's evidence).")
    return f"From feedback {rec.get('feedback_id')}, left by a person invited in the {label} role."


def _write(change) -> Any:
    """Read the store whole, change it, write it whole, under the lock: a store that cannot be read is never
    replaced. change(kept) returns what to answer, or raises before anything is written."""
    try:
        with store_lock(FEEDBACK_STORE):
            kept = _feedback(strict=True)
            said = change(kept)
            atomic_write_json(FEEDBACK_STORE, kept)
            return said
    except TimeoutError:
        raise HTTPException(status_code=503, detail=("The feedback store stayed locked by another writer, so nothing "
                                                     "was kept: send it again.")) from None


@router.get("/feedback/form")
async def feedback_form(user: dict | None = Depends(get_current_user)):
    """W1674 - the caller's form: their tester role's questions (or the general form, for an account with no tester
    role and with sign-in off), the four how-much choices, and, for an AI tester, the AI-simulated label."""
    if user is not None and not isinstance(user, dict):
        user = None
    return form_of(_account(user))


@router.post("/feedback")
async def submit_feedback(req: FeedbackRequest, user: dict | None = Depends(get_current_user)):
    if user is not None and not isinstance(user, dict):
        user = None
    text = (req.text or "").strip()
    page = (req.page or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail="The feedback has no text, so nothing was kept.")
    if len(text) > TEXT_MAX:
        raise HTTPException(status_code=422, detail=(f"The feedback is {len(text)} characters long, more than the "
                                                     f"{TEXT_MAX} kept, so nothing was kept: send it in parts."))
    if page and (not page.startswith("/") or len(page) > PAGE_MAX):
        raise HTTPException(status_code=422, detail=(f"The page must be this site's address of a page, starting "
                                                     f"with / and at most {PAGE_MAX} characters, so nothing was kept."))
    acct = _account(user)
    form = form_of(acct)
    asked = {q["id"] for q in form["questions"]}
    answers = {}
    for qid, said in (req.answers or {}).items():
        if qid not in asked:
            raise HTTPException(status_code=422, detail=(f"The question {qid[:40]!r} is not on this account's form, so "
                                                         f"nothing was kept."))
        if len(said) > ANSWER_MAX:
            raise HTTPException(status_code=422, detail=(f"An answer is at most {ANSWER_MAX} characters, so nothing "
                                                         f"was kept."))
        if said.strip():
            answers[qid] = said.strip()
    how_much = (req.how_much or "").strip() or None
    if how_much is not None and how_much not in HOW_MUCH:
        raise HTTPException(status_code=422, detail=("How much it mattered is one of: " + ", ".join(HOW_MUCH) +
                                                     ". Nothing was kept."))
    run = (req.run or "").strip() or None
    steps = list(req.steps or [])
    if steps and run is None:
        raise HTTPException(status_code=422, detail=STEPS_NEED_RUN)
    if run is not None:
        if not _testers.is_synthetic(acct):
            raise HTTPException(status_code=422, detail=RUN_ONLY_AI)
        if not re.fullmatch(RUN_ID, run):
            raise HTTPException(status_code=422, detail=RUN_SHAPE)
    if len(steps) > STEPS_MAX or any(s < 1 for s in steps):
        raise HTTPException(status_code=422, detail=(f"Steps are at most {STEPS_MAX} positive step numbers, so "
                                                     f"nothing was kept."))
    from agentic_core.auth import owner_ids as _oi2707      # W2707 - bound to its maker's account id on save
    rec = reviewer_mark(_oi2707.stamp({"feedback_id": uuid.uuid4().hex[:12], "text": text, "page": page,
                                       "owner_id": request_owner_id(user), "left_at": time.strftime(
                                           "%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, "owner_id", user))
    rec.update(form_role=form["role"], answers=answers, how_much=how_much)
    if run is not None:
        rec.update(run=run, steps=steps)

    def add(kept):
        kept.append(rec)
    _write(add)
    view = shown(rec)
    return {"status": "kept", "feedback_id": rec["feedback_id"], "page": page, "owner_id": rec["owner_id"],
            "owner_role": rec.get("owner_role"), "left_at": rec["left_at"],
            **{k: view[k] for k in ("form", "role_label", "answers", "how_much", "ai_simulated", "state")},
            **({k: view[k] for k in ("label", "run", "steps", "row_from")} if view["ai_simulated"] else {})}


@router.get("/feedback")
async def list_feedback(user: dict | None = Depends(get_current_user)):
    """W1672 - the caller's own feedback, newest first; an administrator's (or, with sign-in off, the one person's)
    reading is everyone's. W1674 - each item with its label and its triage state word only (never the
    administrator's note)."""
    if user is not None and not isinstance(user, dict):
        user = None
    from agentic_core.auth import owner_ids as _oi2707      # W2707 - by the account id, never the name
    mine = [r for r in _feedback(strict=False) if isinstance(r, dict) and _oi2707.may_reach(user, r, "owner_id",
                                                                                           FEEDBACK_STORE)]
    held = _review_names()                       # W1950 - listed and marked, left out of the total
    review = sum(1 for r in mine if is_review_record(r, held))
    return {"feedback": [shown(r, held=held) for r in reversed(mine)], "total": len(mine) - review,
            **({"review_records_not_counted": review} if review else {})}


def _counts(items: List[dict], held: set) -> Dict[str, Any]:
    """People's and AI-simulated items counted apart, per form and in total; no figure adds the two. W1950 - a review
    account's item is in neither (the inbox says how many it left out)."""
    by_role: Dict[str, Dict[str, int]] = {}
    people = ai = 0
    for r in items:
        if is_review_record(r, held):
            continue
        slot = by_role.setdefault(r.get("form_role") or GENERAL_FORM, {"people": 0, "ai_simulated": 0})
        if _testers.evidence_of_a_person(r):
            slot["people"] += 1
            people += 1
        else:
            slot["ai_simulated"] += 1
            ai += 1
    return {"by_form": by_role, "people": people, "ai_simulated": ai}


@router.get("/feedback/inbox")
async def feedback_inbox(role: Optional[str] = None, kind: str = "all", state: Optional[str] = None,
                         user: dict = Depends(require_admin)):
    """W1674 - THE ADMINISTRATOR'S INBOX: every item, newest first, filtered by form (role), kind (people,
    ai-simulated, all) and state; the counts with people and AI-simulated kept apart."""
    if kind not in ("people", "ai-simulated", "all"):
        raise HTTPException(status_code=422, detail="kind is one of: people, ai-simulated, all.")
    if state is not None and state not in STATES + (NEW,):
        raise HTTPException(status_code=422, detail="state is one of: " + ", ".join(STATES + (NEW,)) + ".")
    #  review 2 of G08 (FU-2644) - feedback.json is a store a migration writes into (owner_ids.CUSTOMER_STORES): an
    #  item naming a customer business is listed and counted only for an administrator who reaches it
    from agentic_core.auth import owner_ids as _oi2644
    items = _oi2644.listed_rows(user, [r for r in _feedback(strict=False) if isinstance(r, dict)])
    held = _review_names()                       # W1950 - a review account's item: listed (all), marked, not counted
    review = sum(1 for r in items if is_review_record(r, held))
    shown_items = [r for r in reversed(items)
                   if (role is None or (r.get("form_role") or GENERAL_FORM) == role)
                   and (kind == "all" or (not is_review_record(r, held)
                                          and (kind == "people") == _testers.evidence_of_a_person(r)))
                   and (state is None or state_of(r) == state)]
    return {"feedback": [shown(r, everything=True, held=held) for r in shown_items], "counts": _counts(items, held),
            "states": list(STATES), "new_state": NEW, "how_much": list(HOW_MUCH), "person_words": PERSON_WORDS,
            "row_from": AI_ROW_REFUSED, **({"review_records_not_counted": review} if review else {})}


@router.post("/feedback/{feedback_id}/triage")
async def triage_feedback(feedback_id: str, req: TriageRequest, user: dict = Depends(require_admin)):
    """W1674 - TRIAGE, by the administrator: a state and a note, appended to the item's history (nothing earlier is
    rewritten; the item's text and answers never change). A row drafted carries the administrator's draft, its why
    opened by the provenance sentence built from the record; a duplicate names a register id or another item. An AI
    tester's item never takes "row drafted" (the ruling of 2026-11-28, about 14:15)."""
    if req.state not in STATES:
        raise HTTPException(status_code=422, detail="The state is one of: " + ", ".join(STATES) + ". Nothing was written.")
    if len(req.note) > NOTE_MAX:
        raise HTTPException(status_code=422, detail=f"A note is at most {NOTE_MAX} characters. Nothing was written.")
    by = (user or {}).get("username") or "admin"

    def change(kept):
        rec = next((r for r in kept if isinstance(r, dict) and r.get("feedback_id") == feedback_id), None)
        from agentic_core.auth import owner_ids as _oi2644
        if rec is not None and not _oi2644.admin_reach(user, rec, "record"):
            rec = None                   # review 2 of G08 (FU-2644) - a customer business's item: its 404 without a grant
        if rec is None:
            raise HTTPException(status_code=404, detail=f"No feedback {feedback_id[:40]!r} is kept. Nothing was written.")
        tri = rec.get("triage") if isinstance(rec.get("triage"), dict) else {}
        extra: Dict[str, Any] = {}
        if req.state == ROW_DRAFTED:
            if ai_simulated(rec):
                raise HTTPException(status_code=422, detail=AI_ROW_REFUSED)
            d = req.draft
            if d is None or not d.title.strip() or not d.why.strip():
                raise HTTPException(status_code=422, detail="A row drafted carries a draft with a title and a why. "
                                                            "Nothing was written.")
            if len(d.title) > TITLE_MAX or len(d.why) > WHY_MAX or d.severity not in SEVERITIES:
                raise HTTPException(status_code=422, detail=(f"A draft's title is at most {TITLE_MAX} characters, its "
                                                             f"why at most {WHY_MAX} and its severity one of "
                                                             f"{', '.join(SEVERITIES)}. Nothing was written."))
            if any(not f.strip() or f.startswith("/") or ".." in f.split("/") for f in d.files):
                raise HTTPException(status_code=422, detail="A draft's files are repository paths. Nothing was written.")
            prov = provenance_of(rec)
            extra["draft"] = {"title": d.title.strip(), "why": f"{prov} {d.why.strip()}", "severity": d.severity,
                              "files": [f.strip() for f in d.files], "provenance": prov}
        elif req.state == DUPLICATE:
            dup = (req.duplicate_of or "").strip()
            known = {r.get("feedback_id") for r in kept if isinstance(r, dict)} - {feedback_id}
            if not (_ROW_ID.fullmatch(dup) or (_ID.fullmatch(dup) and dup in known)):
                raise HTTPException(status_code=422, detail=("A duplicate names a register row (FU-<digits>) or "
                                                             "another kept feedback item. Nothing was written."))
            extra["duplicate_of"] = dup
        hist = list(tri.get("history") or [])
        hist.append({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "from": state_of(rec),
                     "to": req.state, "note": req.note.strip(), "by": by})
        tri = {**tri, **extra, "history": hist}
        rec["triage"] = tri
        return shown(rec, everything=True)
    item = _write(change)
    return {"status": TRIAGED, "item": item}


@router.get("/feedback/row-drafts")
async def feedback_row_drafts(user: dict = Depends(require_admin)):
    """W1674 - THE EXPORT: every person's item whose latest state is "row drafted", with its draft and provenance, for
    a round to register through scripts/feedback_rows.py. No username, no email address, no note. A draft the privacy
    screen finds a shape in is listed as held, the shape named, never its text. An AI-simulated item is never here.
    W1950 - nor a review account's: it is counted in review_records_not_counted, never exported."""
    drafts, held = [], []
    names, review = _review_names(), 0
    from agentic_core.auth import owner_ids as _oi2644
    for r in _oi2644.listed_rows(user, _feedback(strict=False)):   # review 2 of G08 (FU-2644) - a customer's: a grant
        if not isinstance(r, dict) or state_of(r) != ROW_DRAFTED or ai_simulated(r):
            continue
        if is_review_record(r, names):
            review += 1
            continue
        d = (r.get("triage") or {}).get("draft") or {}
        shapes = personal_shapes(f"{d.get('title', '')}\n{d.get('why', '')}")
        if shapes:
            held.append({"feedback_id": r.get("feedback_id"), "held": True, "shapes": shapes})
            continue
        drafts.append({"feedback_id": r.get("feedback_id"), "form": r.get("form_role") or GENERAL_FORM,
                       "ai_simulated": False, "provenance": d.get("provenance"),
                       "draft": {k: d.get(k) for k in ("title", "why", "severity", "files")}})
    return {"export": "w1674-row-drafts", "exported_at": time.strftime("%Y-%m-%d", time.gmtime()),
            "drafts": drafts, "held": held, "person_words": PERSON_WORDS,
            **({"review_records_not_counted": review} if review else {})}

VOTE_REFUSED = ("No enhancement proposal register exists on this deployment, so there is nothing to vote on and "
                "no vote is recorded.")


@router.post("/vote")
async def vote_enhancement(proposal_id: str):
    """W967 (P5.10 clause 4) - this answered "recorded" for any proposal id and kept nothing. Nothing records a
    vote, so it is refused with that sentence."""
    raise HTTPException(status_code=404, detail=f"{VOTE_REFUSED} (Asked: {proposal_id}.)")
