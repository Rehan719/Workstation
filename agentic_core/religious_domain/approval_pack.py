"""THE SCHOLAR'S APPROVAL PACK - everything a child could ever be shown, seen and decided AS ONE WHOLE.

Owner ruling 2026-10-14 (verbatim): "I want the tools built so that the scholar can see what to approve as a
whole". The children's Education and Quran tools are built and HELD; nothing reaches a child until sign-in is on
AND a named scholar on the roster has approved the CURRENT pack.

WHAT THE PACK IS. Three sections, assembled from the tree and the review store, never typed twice:
  rules            the fixed rules every children's tool keeps (from the Owner's rulings), stated once here
  tools            each children's tool as a child would meet it: who runs it, what the child sees, the exact
                   wording on screen, the steps, and where any Arabic comes from (CHILDREN_TOOLS, below)
  learner_content  every learner-facing item awaiting or holding a scholar's decision in the review store,
                   with its text - the research tools' items (keys "religion-research:") are adult tools and are
                   not in the children's pack

ONE DECISION, BOUND TO THE WHOLE. The pack's hash covers all three sections' substance (the items' text by
their body hashes, not their states). A decision records the hash it was made on. If anything in the pack
changes afterwards - one word of a screen, one rule, one item - the hash moves and the approval no longer
applies: the pack reads "changed since it was approved" and the children's tools are held again.

WHO DECIDES: a scholar on the roster (scholar_review.roster()). With sign-in off the Owner enters the decision on
the named scholar's behalf, recorded as ATTESTED; with sign-in on only the scholar's own account decides. A
decision is "approve" or "return" with notes, overall and per section. Nothing here can approve for a scholar.

THE OWNER'S RELEASE (W1728, FU-1929; the rulings of 2026-10-13, 2026-11-20 and 2026-11-22). The gate has a third
condition: a dated release record of the Owner's that names the current pack's fingerprint and the approval it holds,
dated on or after that approval, attesting yes (each dated) to the other conditions the rulings set. The record is
written only by the Owner's command on the machine (agentic_core/owner_records.py, run with python -m), never by a
route, a page, a tester, a reviewer or an AI account: this module reads it, and nothing under agentic_core imports the
writer. A later record withdraws a release. What each tool receives and retains is in its entry, from its route's code.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Dict, List, Optional

#  the rules, as the Owner ruled them (dates in the rulings record); stated ONCE, shown to the scholar whole
RULES: List[Dict[str, str]] = [
    {"id": "R1", "rule": "Qur'anic Arabic is never written by AI. Every verse a child sees is fetched from a sourced "
                         "edition, with the edition named on the screen."},
    {"id": "R2", "rule": "A child's recitation is never scored, never marked, and nothing appears to correct it. A "
                         "reference recitation may be listened to; it is a published reciter's, never a synthesised voice."},
    {"id": "R3", "rule": "A child's audio never leaves the device and is never sent to an outside service."},
    {"id": "R4", "rule": "No rankings or leaderboards, no awards, no streaks. A challenge is only against the child's "
                         "own past, and a circle sees only its shared total."},
    {"id": "R5", "rule": "No religious ruling is shown unless this scholar has approved that exact text; anything else is "
                         "withheld, and the screen says so. No AI explains a verse, so no such explanation is offered."},
    {"id": "R6", "rule": "A parent or teacher runs every children's tool. A child does not sign in, and no child's "
                         "name, age or school is recorded."},
    {"id": "R7", "rule": "Nothing about a child's progress is kept as a measure of the child; what is kept is which "
                         "portions were practised and when, for the adult running the tool."},
]

#  every children's tool route is under this one prefix, on agentic_core/api/qep_children.py's router, which asks
#  the gate before any handler runs (W943)
CHILDREN_PREFIX = "/api/v1/qep/children"
#  W1813 - each tool's screen, at /children/<tool id> (App.tsx), held behind the same gate: closed, it draws only the
#  gate's sentence from the route's 423
CHILDREN_SCREENS = "/children"

#  W1728 - the cache the Quran tools share, said where a children's tool fetches a verse
_VERSE_CACHE_KEPT = ("Nothing about the child, the adult or how it went. A verse this machine had not fetched before is "
                     "kept, as the edition gave it, in the platform's shared Quran text cache (quran_cache/ in the data "
                     "folder), which every Quran tool reads; it holds nothing of who asked, stays until the cache is "
                     "cleared, and the person who runs the machine can remove it.")

#  each children's tool AS A CHILD WOULD MEET IT. A tool is listed here in the same change that builds it, with the
#  routes it serves: test_w943's census fails on a route under CHILDREN_PREFIX that this list does not describe,
#  and on a route it describes that is not mounted.
CHILDREN_TOOLS: List[Dict[str, Any]] = [
    #  W943 - P5.21 clause 4, the first tool
    {"id": "memorisation-practice",
     "name": "Memorisation practice, run by a parent or teacher",
     "run_by": ("a parent or teacher, on their own screen, sitting with the child. The adult chooses the verse; "
                "the child does not sign in and is not named"),
     "what_a_child_sees": ("The first word of one verse, fetched from the named edition, with the edition named "
                           "(more of its first words if the adult chooses). The next word, or the whole verse, "
                           "only when the adult shows it. No mark, no score, no count, and no record of how it "
                           "went."),
     "steps": ["The adult chooses a surah and a verse the child is learning.",
               "The screen shows the verse's first word, as fetched from the named edition, and names the edition.",
               "The child says the rest of the verse from memory to the adult. Nothing listens, and nothing marks it.",
               "If the child pauses, the adult may show the next word.",
               "The adult may show the whole verse, for the child to look at with them.",
               "Nothing is recorded: not the child, not the verse, and not how it went."],
     "wording": ["Say the rest of this verse from memory, to the grown-up with you.",
                 "Nothing here listens to you or marks you.",
                 "Show the next word",
                 "Show the whole verse",
                 "This verse is shown as it was fetched from:",
                 #  F02 (W1971; the row W1809 found) - read by a screen reader before the verse, which is hidden from its
                 #  synthesised voice; the screen puts the passage's numbers before it. New words for the scholar and the
                 #  safeguarding review to sign off with the pack: the pack's fingerprint moves, so no earlier approval
                 #  covers it, and the gate stays held (423) until the pack is approved and released again
                 ("The Arabic shown here is the verse as fetched from the named edition. A screen reader's synthesised "
                  "voice does not read it out, and no recitation is offered on this screen.")],
     "arabic_from": ("the verse as fetched from alquran.cloud, edition quran-uthmani, with the edition and its "
                     "provenance named beside it. Nothing is generated, and a verse that cannot be fetched is not "
                     "shown."),
     #  W1728 - what the tool is given and what it keeps, from its route's code (qep_children.py)
     "receives": ("from the adult only: the surah and verse chosen, how many first words to show, and whether to show "
                  "the next word or the whole verse. Nothing from the child: nothing listens, and the route takes no "
                  "name, voice or answer."),
     "retains": _VERSE_CACHE_KEPT,
     "screen": f"{CHILDREN_SCREENS}/memorisation-practice",
     "routes": [f"GET {CHILDREN_PREFIX}/memorisation/{{surah_number}}/{{ayah_number}}",
                f"GET {CHILDREN_PREFIX}/memorisation/{{surah_number}}/{{ayah_number}}/next"]},
    #  W944 - P5.21 clause 4, the second tool
    {"id": "own-past-challenge",
     "name": "A challenge against the child's own past, run by a parent or teacher",
     "run_by": ("a parent or teacher, signed in on their own account. The child is one of the adult's numbered "
                "children, 1 to 9, and is never named"),
     "what_a_child_sees": ("How many portions they have practised this week, beside their own earlier weeks. Never "
                           "another child's number, and no rank, award, streak or score."),
     "steps": ["After a practice, the adult notes the portion the child practised: a surah, and its first and last "
               "verse.",
               "The platform keeps which portion was practised and on which day, for this adult and this numbered "
               "child only.",
               "The adult opens the challenge. It shows this week's count of portions practised beside the child's "
               "own earlier weeks.",
               "Nothing compares the child with any other child, and nothing counts days in a row.",
               "The adult can remove the child's record at any time, and nothing of it is kept afterwards."],
     "wording": ["Portions practised this week: {this_week}.",
                 "Last week: {last_week}.",
                 "Can you practise as many this week as last week?",
                 "This is only about you. Nobody else sees it, and you are not compared with anyone."],
     "arabic_from": "none: this tool shows no Arabic, only the surah and verse numbers the adult noted.",
     "receives": ("from the signed-in adult only: which of their numbered children (1 to 9) it is for and, when the "
                  "adult notes one, the portion practised (a surah, its first verse and its last). Nothing from the "
                  "child, and no child's name, age or school."),
     "retains": ("which portion was practised and on which day, for each numbered child, in one file for this adult "
                 "(children_practice/ in the data folder, named by a digest of the adult's account, never by a name). "
                 "It stays until the adult removes the child's record, which takes all of it; nothing expires it by "
                 "itself, and the person who runs the machine can remove the file. The weekly counts are worked out "
                 "when read and are not kept."),
     "screen": f"{CHILDREN_SCREENS}/own-past-challenge",
     "routes": [f"POST {CHILDREN_PREFIX}/challenge/{{child}}/practised",
                f"GET {CHILDREN_PREFIX}/challenge/{{child}}",
                f"DELETE {CHILDREN_PREFIX}/challenge/{{child}}"]},
    #  W945 - P5.21 clause 4, the third tool
    {"id": "teaching-aids",
     "name": "Teaching aids for a teacher",
     "run_by": "a teacher, or a parent teaching, signed in on their own account and preparing a lesson",
     "what_a_child_sees": ("A sheet of one portion, shown or printed: each verse as fetched from the named edition, "
                           "with the edition named, or for recall practice only each verse's first word. No mark, "
                           "score or name is on it."),
     "steps": ["The teacher chooses a surah, and the first and last verse of a portion of at most 40 verses.",
               "The sheet lists each verse of the portion as fetched from the named edition, and names the edition.",
               "For recall practice, the teacher may choose the sheet that shows only each verse's first word.",
               "A verse that cannot be fetched is named as missing, and nothing is put in its place.",
               "Nothing is recorded about the teacher's class or any child."],
     "wording": ["Portion: surah {surah}, verses {from_ayah} to {to_ayah}.",
                 "Each verse is shown as it was fetched from:",
                 "Say the rest of each verse from memory.",
                 "Not available, so not shown:",
                 #  F02 (W1971) - read by a screen reader before each verse, hidden from its synthesised voice (as above)
                 ("The Arabic on this sheet is each verse as fetched from the named edition. A screen reader's synthesised "
                  "voice does not read it out, and no recitation is offered on this sheet.")],
     "arabic_from": ("each verse as fetched from alquran.cloud, edition quran-uthmani, with the edition named on "
                     "the sheet. Nothing is generated, and a verse that cannot be fetched is named as missing and "
                     "not shown."),
     "receives": ("from the signed-in teacher only: the surah, the first and last verse of the portion, and whether "
                  "to show only each verse's first word. Nothing about the class or any child."),
     "retains": _VERSE_CACHE_KEPT,
     "screen": f"{CHILDREN_SCREENS}/teaching-aids",
     "routes": [f"GET {CHILDREN_PREFIX}/teaching/sheet/{{surah_number}}"]},
    #  W946 - P5.21 clause 4, the fourth tool
    {"id": "private-reflection",
     "name": "Private written reflection, on prompts a scholar has approved",
     "run_by": "a parent or teacher, signed in on their own account, sitting with the child",
     "what_a_child_sees": ("One reflection prompt at a time, in the exact words a scholar approved, and a space to "
                           "write in. What they write stays on the device; nobody sees it unless the child shows "
                           "them."),
     "steps": ["A person proposes each prompt, which goes to the scholar's review. This platform composes none.",
               "Only a prompt a scholar on the roster has approved, in its exact words, is shown.",
               "The child writes in the space on the device. Nothing they write is sent anywhere.",
               "Nothing reads, judges or keeps what the child wrote, and nothing says anything about the child's "
               "faith."],
     "wording": ["Write what you think. There is no right or wrong answer.",
                 "What you write stays on this device. Nobody sees it unless you show them."],
     "arabic_from": ("none: a prompt holds no Arabic. One that does is refused when it is proposed, because every "
                     "verse a child sees is fetched from a named edition."),
     "receives": ("nothing from the child: no route here takes a reflection. The route reads, from the review "
                  "store, the prompts a scholar on the roster approved, for the signed-in adult."),
     "retains": "nothing: what the child writes stays on the device and is never sent, so nothing of it is kept.",
     "screen": f"{CHILDREN_SCREENS}/private-reflection",
     "routes": [f"GET {CHILDREN_PREFIX}/reflection/prompts"]},
    #  W947 - P5.21 clause 4, the fifth tool
    {"id": "self-check-in",
     "name": "Check-ins the child answers, run by a parent or teacher",
     "run_by": "a parent or teacher, signed in on their own account, sitting with the child",
     "what_a_child_sees": ("A few short questions about their practice, each with answers to choose from, "
                           "including I'd rather not say. Any question can be skipped. Nothing is guessed about the "
                           "child, and nothing they answer is sent or kept."),
     "steps": ["The adult opens the check-in with the child.",
               "The child reads each question and chooses an answer, or skips it.",
               "The answers are shown back on the screen, to the child and the adult.",
               "When the screen is closed the answers are gone: nothing the child chose is sent or kept, and "
               "nothing is worked out from it."],
     "questions": [{"id": "feel", "question": "How did practising feel today?",
                    "answers": ["Easy", "Just right", "Hard", "I'd rather not say"]},
                   {"id": "help", "question": "Is there anything you would like help with next time?",
                    "answers": ["Yes", "No", "I'd rather not say"]}],
     "wording": ["Answer only if you want to. You can skip any question.",
                 "Your answers stay on this screen. They are not saved or sent.",
                 "Skip"],
     "arabic_from": "none: this tool shows no Arabic.",
     "receives": ("nothing from the child: no route here takes an answer. The signed-in adult asks for the "
                  "questions, which are this entry's own."),
     "retains": "nothing: the child's answers stay on the screen and are gone when it is closed.",
     "screen": f"{CHILDREN_SCREENS}/self-check-in",
     "routes": [f"GET {CHILDREN_PREFIX}/check-in/questions"]},
    #  W1814 (merged round M36) - P5.21 clause 4, the tajwid companion (tool 7; ruled in reformed on 2026-10-14). Held
    #  behind this gate and hold H02 (docs/HOLDS_REGISTER.json)
    {"id": "tajwid-companion",
     "name": "The tajwid companion, run by a parent or teacher",
     "run_by": ("a parent or teacher, signed in on their own account, sitting with the child. The child is one of the "
                "adult's numbered children, 1 to 9, and is never named"),
     "what_a_child_sees": ("The tajwid rules a scholar on the roster has approved, each in its exact approved words, "
                           "naming its transmission (Hafs from Asim). Beside each rule, its example is said as not "
                           "available until a recitation source's terms permit it, with nothing in its place. The child "
                           "may record themselves and listen back on the device. Their teacher's written words, if "
                           "any. No mark, score, count of mistakes or correction of the recitation."),
     "steps": ["A person proposes each rule, which goes to the scholar's review. This platform composes none and types "
               "no Arabic.",
               "Only a rule a scholar on the roster has approved, in its exact words, is shown, with its transmission; "
               "an edited rule waits for a new approval.",
               "Each rule's example is said as not available until a recitation source's terms permit it, and nothing "
               "is put in its place: no other recording and no synthesised voice.",
               "The child may record themselves and listen back. The recording stays on the device: it is never sent "
               "or kept, and it is gone when it is discarded or the page is closed.",
               "Nothing listens to, scores, marks or corrects the recitation.",
               "The teacher may write words of feedback for the child. They are kept for the teacher and this "
               "numbered child only, never as a score, until the teacher removes them."],
     "wording": ["Read the rule with the grown-up with you, then try it yourself.",
                 ("Record yourself and listen back on this device. Nothing is sent, kept or marked, and your recording "
                  "is gone when you discard it or close this page."),
                 "Your teacher's words for you:",
                 "A scholar approved this rule in these exact words:"],
     "arabic_from": ("none typed: a rule holds no Arabic script (one that does is refused when it is proposed); a "
                     "verse a rule names is named by its address, and an example is named by its address in a "
                     "recitation source whose terms permit the use, and none does yet."),
     "receives": ("from the signed-in adult only: which of their numbered children (1 to 9) it is for and, when the "
                  "adult writes it, their feedback in words (and the approved rule it is about). Nothing from the "
                  "child: no route takes a recording, a voice, a name or an answer."),
     "retains": ("the teacher's written feedback for each numbered child, in one file for this adult "
                 "(children_practice/ in the data folder, named by a digest of the adult's account, never by a name), "
                 "until the teacher removes it; the person who runs the machine can remove the file. Nothing of the "
                 "child's recording: it stays on the device. The rules are the review store's, which a person "
                 "proposed and a scholar approved."),
     "screen": f"{CHILDREN_SCREENS}/tajwid-companion",
     "routes": [f"GET {CHILDREN_PREFIX}/companion/{{child}}",
                f"POST {CHILDREN_PREFIX}/companion/{{child}}/feedback",
                f"DELETE {CHILDREN_PREFIX}/companion/{{child}}/feedback"]},
    #  W1815 (merged round M36) - P5.21 clause 4, a circle's shared total (tool 6). Held behind this gate and hold H03
    {"id": "circle-total",
     "name": "A circle's shared total, run by a teacher",
     "run_by": ("a teacher, signed in on their own account, for a circle of at least three of their numbered children "
                "(1 to 9). No child is named, signed in or given an account"),
     "what_a_child_sees": ("How many portions their circle practised this week, beside the circle's own earlier weeks. "
                           "Never one child's count, a rank, a name or a comparison of one child with another."),
     "steps": ["The teacher keeps one children's circle of at least three of their numbered children.",
               "After a practice, the teacher notes the portion a child of the circle practised: a surah, and its "
               "first and last verse. Which child it was is checked against the circle and is not kept.",
               "The platform keeps which portions were noted for the circle and on which day, for this teacher only.",
               "The total shows this week's portions for the circle beside its own earlier weeks.",
               "Nothing counts one child, ranks children or compares one with another, and nothing counts days in a "
               "row.",
               "The teacher can remove the circle at any time, and nothing of it is kept afterwards."],
     "wording": ["Our circle practised {this_week} portions this week.",
                 "Last week our circle practised {last_week}.",
                 "This is the whole circle's total. Nobody is counted alone, and nobody is compared with anyone."],
     "arabic_from": "none: this tool shows no Arabic, only counts of the portions the teacher noted.",
     "receives": ("from the signed-in teacher only: the numbered children (1 to 9) in their circle and, when the "
                  "teacher notes one, the portion practised (a surah, its first verse and its last) and which of the "
                  "circle's numbered children practised it, which is checked and not kept. Nothing from the child, "
                  "and no child's name, age or school."),
     "retains": ("the circle (its numbered children and the day each was added) and which portions were noted for "
                 "the circle on which day, without which child, in one file for this teacher (children_practice/ in "
                 "the data folder, named by a digest of the teacher's account, never by a name). It stays until the "
                 "teacher removes the circle, which takes all of it; the person who runs the machine can remove the "
                 "file. The weekly totals are worked out when read and are not kept."),
     "screen": f"{CHILDREN_SCREENS}/circle-total",
     "routes": [f"POST {CHILDREN_PREFIX}/circle",
                f"POST {CHILDREN_PREFIX}/circle/portions",
                f"GET {CHILDREN_PREFIX}/circle/total",
                f"DELETE {CHILDREN_PREFIX}/circle"]},
]

PACK_STORE = "scholar_pack_decisions.json"
_RESEARCH_PREFIX = "religion-research:"


def _store_path():
    from agentic_core.config import data_path
    return data_path(PACK_STORE)


def arabic_from(tool: Dict[str, Any]) -> str:
    """Where a tool's Arabic comes from NOW (G184): its entry as written, or, while the Owner's file of the text is pinned,
    that file. The pack then reads differently, so an approval given before the file was pinned does not cover it."""
    from agentic_core.religious_domain import pinned_text as _pinned
    said = str(tool["arabic_from"])
    if "alquran.cloud" not in said or not _pinned.pinned():
        return said
    return (f"{_pinned.SOURCE}, edition {_pinned.EDITION}, each verse as the file has it, with the edition and its credit "
            f"named beside it. Nothing is generated or asked for, and a verse that cannot be read is not shown. "
            "It is shown only once a scholar has confirmed this file as the edition, but for the preview the holds register allows")


def tools_now() -> List[Dict[str, Any]]:
    return [{**t, "arabic_from": arabic_from(t)} for t in CHILDREN_TOOLS]


def _learner_items() -> List[Dict[str, Any]]:
    from agentic_core.api.scholar_review import _load, _review_path
    recs = _load(_review_path())
    return sorted(({"content_key": k, "surface": r.get("surface"), "reference": r.get("reference"),
                    "body": r.get("body"), "body_hash": r.get("body_hash"), "state": r.get("state")}
                   for k, r in recs.items() if not str(k).startswith(_RESEARCH_PREFIX)),
                  key=lambda r: str(r["content_key"]))


def pack_hash(rules: List[Dict[str, str]], tools: List[Dict[str, Any]], items: List[Dict[str, Any]]) -> str:
    """The fingerprint of the WHOLE pack: rules and tools as written, items by their text's hash (not state)."""
    substance = {"rules": rules, "tools": tools,
                 "learner_content": [{"content_key": i["content_key"], "body_hash": i["body_hash"]} for i in items]}
    return hashlib.sha256(json.dumps(substance, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:32]


def _decisions() -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    p = _store_path()
    if not p.exists():
        return []
    return read_json_strict(p, list, expect=list) or []


def assemble() -> Dict[str, Any]:
    """The whole pack, with what its current state is and why."""
    items = _learner_items()
    tools = tools_now()
    h = pack_hash(RULES, tools, items)
    ds = _decisions()
    on_this = [d for d in ds if d.get("pack_hash") == h]
    latest = on_this[-1] if on_this else None
    earlier = [d for d in ds if d.get("pack_hash") != h and d.get("decision") == "approve"]
    if latest and latest.get("decision") == "approve":
        state, basis = "approved", (f"approved as a whole by {latest['scholar_id']} on {latest['at']} "
                                    f"({latest['attestation']})")
    elif latest:
        state, basis = "returned", f"returned by {latest['scholar_id']} on {latest['at']} with notes"
    elif earlier:
        state, basis = "changed_since_approval", ("an earlier pack was approved, and this pack has changed since: "
                                                  "the approval does not carry over, and review is open again")
    else:
        state, basis = "awaiting_review", "no scholar has decided on this pack"
    return {"pack_hash": h, "state": state, "basis": basis, "decision": latest,
            "sections": {"rules": RULES, "tools": tools, "learner_content": items},
            "counts": {"rules": len(RULES), "tools": len(CHILDREN_TOOLS), "learner_content": len(items)},
            "whole": ("one decision covers everything in this pack; a change to any part re-opens review")}


def decide(scholar_id: str, decision: str, notes: str = "", section_notes: Optional[Dict[str, str]] = None,
           *, seen_hash: str, entered_by: str, attestation: str) -> Dict[str, Any]:
    """Record a decision on the CURRENT pack. Refused when the scholar is not on the roster, when the decision is
    not approve or return, or when the pack changed after the scholar read it (seen_hash)."""
    from agentic_core.api.scholar_review import roster
    from agentic_core.config import atomic_write_json, store_lock
    if decision not in ("approve", "return"):
        return {"ok": False, "detail": "A decision on the pack is 'approve' or 'return'."}
    if scholar_id not in roster():
        return {"ok": False, "detail": (f"{scholar_id!r} is not on the scholar roster, so no decision on the pack can "
                                        f"be recorded for them.")}
    current = assemble()["pack_hash"]
    if seen_hash != current:
        return {"ok": False, "detail": ("The pack changed after it was read (it is not the pack you saw). Read it "
                                        "again and decide on what it holds now.")}
    rec = {"pack_hash": current, "decision": decision, "scholar_id": scholar_id, "notes": str(notes)[:4000],
           "section_notes": {k: str(v)[:4000] for k, v in (section_notes or {}).items()
                             if k in ("rules", "tools", "learner_content")},
           "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "entered_by": entered_by,
           "attestation": attestation}
    p = _store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        ds = _decisions()
        ds.append(rec)
        atomic_write_json(p, ds)
    return {"ok": True, "decision": rec}


# ── W1728 (FU-1929) - THE OWNER'S DATED RELEASE, the gate's third condition ───────────────────────────────────────
#  Written only by agentic_core/owner_records.py, the Owner's command on the machine; read here, never written here.
RELEASE_STORE = "owner_release_records.json"
RELEASE_KIND = "children-release"
#  the other conditions of 2026-10-13 and 2026-11-20, each attested yes, with the day it held, by the Owner: no name,
#  address or other personal detail is in a record
RELEASE_ATTESTATIONS: Dict[str, str] = {
    "safeguarding_lead_named": "a safeguarding lead is named",
    "childrens_code_read_and_registered": ("the regulator's children's-data code has been read and entered as a "
                                           "register row"),
    "learner_headings_built": "P5.12's four learner-facing headings are built",
    "independent_safeguarding_review_done": "an independent safeguarding review is done",
}
_RECORD_FIELDS = {"kind", "action", "pack_hash", "approval_at", "at", "attestations", "by"}
import re as _re1728                                             # noqa: E402

_STAMP = _re1728.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def _release_path():
    from agentic_core.config import data_path
    return data_path(RELEASE_STORE)


def release_records() -> List[Dict[str, Any]]:
    """The Owner's release records, in the order written (read strictly: a store that cannot be read is refused)."""
    from agentic_core.config import read_json_strict
    p = _release_path()
    if not p.exists():
        return []
    return [r for r in (read_json_strict(p, list, expect=list) or []) if isinstance(r, dict)]


def _day(value: Any) -> Optional[str]:
    import datetime as _dt
    s = str(value or "")
    try:
        return s if len(s) == 10 and _dt.date.fromisoformat(s).isoformat() == s else None
    except ValueError:
        return None


def _attested(a: Any, at: str) -> bool:
    return (isinstance(a, dict) and set(a) == {"answer", "on"} and a.get("answer") == "yes"
            and bool(_day(a.get("on"))) and str(a["on"]) <= at[:10])


def released(st: Dict[str, Any]) -> tuple:
    """(released, what is said): the third condition, for the pack as assembled. The latest record for this pack
    decides; it must be a release naming the approval the pack holds now, dated on or after it, carrying every
    attestation and nothing the gate does not read, and dated no later than now. A store that cannot be read
    releases nothing: the tools stay held, and the gate says why (review 1)."""
    from agentic_core.config import StoreUnavailable
    try:
        records = release_records()
    except StoreUnavailable:
        return False, ("the Owner's release records cannot be read, so no release is read from them (the Owner's "
                       "command on the machine shows them)")
    mine = [r for r in records if r.get("kind") == RELEASE_KIND and r.get("pack_hash") == st["pack_hash"]]
    if not mine:
        return False, ("no dated release record of the Owner's names this pack (only the Owner's command on the "
                       "machine writes one)")
    last = mine[-1]
    at = str(last.get("at") or "")
    if last.get("action") != "release":
        return False, f"the Owner's release of this pack was withdrawn ({at or 'undated'})"
    if set(last) - _RECORD_FIELDS:
        return False, "the Owner's release record of this pack carries more than a release record holds"
    dec = st.get("decision") or {}
    if st.get("state") != "approved" or last.get("approval_at") != dec.get("at"):
        return False, "the Owner's release record of this pack does not name the approval the pack holds now"
    if not (_STAMP.fullmatch(at) and at >= str(dec.get("at") or "")):
        return False, "the Owner's release record of this pack is not dated on or after the approval it names"
    if at > time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()):
        return False, "the Owner's release record of this pack is dated after now, so it is not read yet"
    att = last.get("attestations") if isinstance(last.get("attestations"), dict) else {}
    if set(att) - set(RELEASE_ATTESTATIONS):
        return False, "the Owner's release record of this pack attests more than the conditions"
    missing = [said for key, said in RELEASE_ATTESTATIONS.items() if not _attested(att.get(key), at)]
    if missing:
        return False, ("the Owner's release record of this pack does not attest, dated, that "
                       + "; nor that ".join(missing))
    return True, f"the Owner released this pack on {at}"


#  W1728 - THE SEAM W1950 FILLS (the Owner's ruling of 28 Nov ~22:20 UK): the account kinds W1950 builds open this
#  hold for themselves, and for no one else. "reviewer" here is W1950's account kind, not W1672's reviewer role.
#  W1950 - filled: the kind is read from the users store (core.review_account_kind: by the signed-in account's name and
#  id, made by the Owner's command, not revoked, sign-in on), never from the dict a caller passes; qep_children._held
#  passes the signed-in person, and the gate's three conditions for everyone else stay as they are.
REVIEW_ACCOUNT_KINDS = ("owner-review", "reviewer")


def review_account_opens(user: Any = None) -> bool:
    """Whether `user` is a review account that may see the held children's tools (W1950): one the Owner's command
    made, of a kind in REVIEW_ACCOUNT_KINDS. Every other account, and everyone with sign-in off, is not."""
    from agentic_core.auth.core import review_account_kind
    if review_account_kind(user) in REVIEW_ACCOUNT_KINDS:
        return True
    #  W3400 (P6.21) - the Owner's local preview (this process only; made-up children only): its views but the public's
    #  look as a review account would. Preview off: False, as before
    from agentic_core import preview as _pv3400
    return _pv3400.person() is not None


#  W2808 review 1 (FU-2451) - the children's tools' row of the holds register, which the Owner's release manifest must
#  name before they open to the public
CHILDREN_HOLD = "H01"
MANIFEST_HELD = ("the Owner's current release manifest does not name the children's tools (H01) with every outside "
                 "document it relies on current (none is recorded, it is withdrawn, or it cannot be read whole)")
MANIFEST_NAMES = "the Owner's current release manifest names the children's tools (H01)"
#  W2808 review 2 - EVERY children's row of the holds register (a row whose `what` names a child or a guardian, or whose
#  site is a children's one: holds.stays_held's words), each named in the manifest ON ITS OWN before it opens to the
#  public; H01 names the gate's tools only. H01 here; H02 and H03 at their routes (api/qep_children.py _own_hold); H24
#  through holds.released("H24") (auth/review_accounts.py); H17 is not built and has no site: the round that builds it
#  asks holds.manifest_allows("H17") or holds.released("H17") (test_w2808_review2_ fails until it does).
#  G49 (FU-2075): and H63, a teacher's link to a child's account (auth/teacher_vetting.py link asks holds.released)
CHILDREN_HOLDS = ("H01", "H02", "H03", "H17", "H24", "H63")
MANIFEST_HELD_FOR = ("HELD: {what} is held from the public: the Owner's current release manifest does not name it "
                     "({hold}) with every outside document it relies on current; the children's tools' row (H01) "
                     "names none of the others")


def children_tools_open(user: Any = None) -> Dict[str, Any]:
    """THE GATE every children's tool asks. Open only when sign-in is on AND the current pack is approved AND the
    Owner's dated release record names it (W1728) AND (W2808 review 1) the Owner's current release manifest names H01
    with its documents current. Held, the basis names every condition missing."""
    from agentic_core.auth.core import auth_enabled
    st = assemble()
    signed = bool(auth_enabled())
    approved = st["state"] == "approved"
    rel, rel_said = released(st)
    from agentic_core import holds as _holds      # W1950 - the register's H01, asked only when the gate is held
    #  W2808 review 1 (FU-2451) - AND the Owner's current release manifest naming H01, every outside document it
    #  relies on current: asked after the three conditions above, so it only ever holds the tools back (an additional
    #  refusal only); an unreadable store, no manifest or a withdrawn one holds them
    man = bool(signed and approved and rel and _holds.manifest_allows(CHILDREN_HOLD))
    ok = signed and approved and rel and man
    why = []
    if not signed:
        why.append("sign-in is off, and no children's tool opens before it is on")
    if not approved:
        why.append(f"the scholar's approval pack is {st['state'].replace('_', ' ')}: {st['basis']}")
    if not rel:
        why.append(rel_said)
    if signed and approved and rel and not man:
        why.append(MANIFEST_HELD)
    out = {"open": ok, "pack_hash": st["pack_hash"], "pack_state": st["state"], "released": rel,
           "basis": (f"open: sign-in is on, the current pack is approved, {rel_said}, and {MANIFEST_NAMES}" if ok
                     else "HELD: " + "; and ".join(why))}
    if not ok and review_account_opens(user) and _holds.is_open("H01", user):
        out.update(open=True, review_account=True, band=_holds.BAND,
                   basis="open for this review account only; held from the public: " + "; and ".join(why))
    return out


def as_document(pack: Optional[Dict[str, Any]] = None) -> str:
    """The pack as ONE document a scholar can read, print or keep (Markdown). W1698 - `pack` is the pack as the caller
    may read it (agentic_core/api/scholar_review.py narrows its learner content with sign-in on); assembled whole when
    none is given."""
    st = assemble() if pack is None else pack
    lines = [f"# The approval pack for the children's tools", "",
             f"Pack {st['pack_hash']} - state: {st['state'].replace('_', ' ')}. {st['basis']}.", "",
             "One decision covers everything below. A change to any part re-opens review.", "",
             "## 1. The rules every children's tool keeps", ""]
    lines += [f"- **{r['id']}** {r['rule']}" for r in st["sections"]["rules"]]
    lines += ["", "## 2. The tools, as a child would meet them", ""]
    if not st["sections"]["tools"]:
        lines.append("No children's tool is built yet. Each one is added here in the change that builds it.")
    for t in st["sections"]["tools"]:
        lines += [f"### {t.get('name')}", f"Run by: {t.get('run_by')}", "", f"What the child sees: {t.get('what_a_child_sees')}", ""]
        lines += [f"{i}. {s}" for i, s in enumerate(t.get("steps") or [], 1)]
        lines += ["", "Exact wording on screen:"] + [f"> {w}" for w in (t.get("wording") or [])]
        if t.get("questions"):                                    # W947 - a tool's questions, word for word
            lines += ["", "Questions, each with the answers to choose from:"]
            lines += [f"- {q['question']} ({' / '.join(q['answers'])})" for q in t["questions"]]
        lines += ["", f"Where any Arabic comes from: {t.get('arabic_from')}", ""]
        #  W1728 - what each tool is given and what it keeps; W1813 - its screen, held behind the gate
        lines += [f"What it receives: {t.get('receives')}", "", f"What it retains: {t.get('retains')}", ""]
        if t.get("screen"):
            lines += [f"Its screen: {t['screen']} (held, like the tool, until the gate opens)", ""]
    lines += ["## 3. Learner-facing text awaiting or holding a decision", ""]
    if not st["sections"]["learner_content"]:
        #  W1698 - a section withheld from this reader is said as withheld, never as one with nothing in it
        lines.append(str(st.get("learner_content_basis")) if st.get("learner_content_withheld")
                     else "None is in the review store yet.")
    for i in st["sections"]["learner_content"]:
        lines += [f"### {i['content_key']} ({i.get('surface')}) - {i.get('state')}", "", str(i.get("body") or ""), ""]
    return "\n".join(lines) + "\n"
