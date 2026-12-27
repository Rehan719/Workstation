"""DUAS AND AYAT BY A TOPIC THE LEARNER CHOOSES, FROM A LICENSED SOURCE ONLY (W1913; P6.6 clause 5; holds H53 and H09).

AYAT: a topic's list of ayat is a FIXED RECORD (TOPICS): its id, version, the topic's words, the passages it names BY
REFERENCE ONLY ({{quran:SURAH:AYAH:FIRST-LAST}}, W1956's form), the scholar who supplied it and where it is taken
from. A topic is offered only when it names its scholar and a scholar on the roster approved it at its version (the
review gate's key ayat-topic:<id>:v<n>, over the topic's words and its references). The Arabic of each passage is never
here: the page draws each reference through W1956's renderer (GET /api/v1/quran/quotes, components/qep/QuotedText.tsx),
which inserts the licensed dataset's own bytes, and while no dataset is pinned (FU-2164, the Owner's) answers that the
Arabic is withheld: the feature fails closed. Records are entered in
docs/SCHOLAR_TEXTS.json (scholar_texts.py). TOPICS is EMPTY in this tree (no scholar has supplied a list).
DUAS (G65, replacing G50's fail-closed source, FU-2855): duas come only from the KEPT SELECTION of Hisn al-Muslim
(worship/hisn.py), on the source row SOURCE_ROW of docs/SOURCES.json (the sunnah.com API maintainer's answer, by email,
read by the Owner on 2026-12-18: a selection may be stored and shown word for word, crediting Sunnah.com with a link to
each entry). The learner chooses a dua topic of the selection (its words a person entered, naming the scholar who
supplied them, shown only as a roster scholar approved them at dua-topic:<id>:v<n>); each entry of that topic is shown
ONLY from the stored text, word for word, with its reference, "Sunnah.com" and its link, and only when a scholar on the
roster approved its exact text at its digest-bound key (hisn.review_key; H09). THE OWNER'S RULING OF 2026-12-18 ~17:10:
a review account (H09's reviewer view) also sees the entries not yet approved, each labelled "awaiting scholar
approval", and the English beside the Arabic (the selection's english.review_accounts gate); the PUBLIC sees only
approved entries (public_guard refuses any other), and the English only once its public gate opens (FU-2883 recorded
answered, or the Owner's ruling: ENGLISH_HELD until then). The Arabic and the English are each shown word for word as
stored. It FAILS CLOSED: no row (NO_SOURCE), a row not current (NOT_READ), an empty selection
(NO_SELECTION), a selection not read whole (SELECTION_UNREAD) or no stored text (NOTHING_STORED) shows no dua and says
so. Nothing is fetched here or at a learner's request (the fetch is a worker's command, hisn_fetch.py). No dua is
written, bundled, rewritten, summarised or translated here, and no model is asked or sees the text; Arabic is never
composed (W1826: no voice reads it).
"""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List, Optional, Tuple

KIND = "ayat-topic"
SOURCE_ROW = "sunnah-com-hisn-al-muslim"
#  each: {"id": "t1", "version": 1, "topic": "<the scholar's words>", "references": ["2:255:1-10"],
#         "scholar": "<as the scholar asks to be named>", "where": "<the place in the scholar's list>"}
TOPICS: Tuple[Dict[str, Any], ...] = ()
NO_TOPICS = ("No topic of ayat is offered: a topic's ayat are a list a named scholar supplies and a scholar on the "
             "roster approves, and none has been supplied, so the list is empty. Nothing is chosen for you here.")
WITHHELD = "No topic of ayat is offered yet: {why}"
NO_SOURCE = ("No dua is shown: duas come only from a source recorded in the register of sources as permitting a "
             "stored selection, and none is recorded. None is written here in its place.")
NOT_READ = ("No dua is shown: the register's source of duas is not read and current, so its text is not "
            "shown.")
NO_SELECTION = ("No dua is shown: duas come only from a selection of Hisn al-Muslim that the Owner and a scholar "
                "choose, entry by entry, and none has been chosen yet. None is written here in its place.")
SELECTION_UNREAD = "No dua is shown: the selection of duas could not be read whole, so nothing from it is shown."
NOTHING_STORED = ("No dua is shown: the selection's text has not been fetched and kept yet, so there is nothing to "
                  "show. Nothing is fetched at a learner's request.")
STORE_UNREAD = "No dua is shown: the kept text could not be read whole, so nothing from it is shown."
READY = ("Each dua is from Hisn al-Muslim as Sunnah.com holds it, shown word for word with its reference and a link, "
         "and only as a scholar on the roster approved its exact text.")
ENGLISH_HELD = ("The English is held back: who translated it, and who holds its rights, is not yet known, so the "
                "Arabic and the reference are shown alone.")
ENGLISH_REVIEW_ONLY = ("The English is shown to review accounts only: who translated it, and who holds its rights, is "
                       "asked before the public release; until it is answered or the Owner rules, the public is shown "
                       "the Arabic and the reference alone.")
AWAITING = "awaiting scholar approval"
PUBLIC_UNAPPROVED = ("refused: a dua not approved by a scholar on the roster at its exact text never reaches the public "
                     "view, so nothing is shown")
NO_DUA_TOPICS = "No topic of duas is offered: no topic of the selection is approved as it stands."
NOT_A_DUA_TOPIC = "dua_topic names no topic of duas offered now."
DUAS_WITHHELD = "This dua is not shown yet: {why}"
DUA_SOURCE = "Hisn al-Muslim"
DUA_CREDIT = "Sunnah.com"
QUOTED = ("each passage is named by reference and drawn by the renderer from the licensed dataset's own bytes; while "
          "no dataset is pinned its Arabic is withheld and says so")
NOT_A_TOPIC = "topic_id names no topic offered now."


def _entered() -> Tuple[Dict[str, Any], ...]:
    """G158 - the records entered by a person in docs/SCHOLAR_TEXTS.json with nothing wrong (none today)."""
    from agentic_core.religious_domain import scholar_texts as _st
    return TOPICS or _st.entered(KIND)


def _body(rec: Dict[str, Any]) -> str:
    return json.dumps({"topic": rec.get("topic"), "references": list(rec.get("references") or [])},
                      ensure_ascii=False, sort_keys=True)


def _well_formed(rec: Dict[str, Any]) -> bool:
    from agentic_core.ai import quran_arabic_gate as _qag
    refs = rec.get("references")
    return isinstance(refs, (list, tuple)) and bool(refs) and all(
        isinstance(r, str) and _qag.REFERENCE.fullmatch("{{quran:" + r + "}}") for r in refs)


def _row_state(root: Optional[pathlib.Path] = None) -> Optional[str]:
    """None when the source row is current and permits something; else NO_SOURCE or NOT_READ."""
    root = pathlib.Path(root or pathlib.Path(__file__).resolve().parents[3])
    try:
        rows = json.loads((root / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]
    except Exception:                       # noqa: BLE001 - a register not read whole: no source
        return NO_SOURCE
    hit = [r for r in rows if isinstance(r, dict) and r.get("id") == SOURCE_ROW]
    if not hit:
        return NO_SOURCE
    if hit[0].get("status") != "current" or not [p for p in hit[0].get("permits") or [] if str(p).strip()]:
        return NOT_READ
    return None


def _selection_and_store() -> Tuple[Optional[str], Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """(the first reason nothing can be shown or None, the selection, the stored entries)."""
    from agentic_core.religious_domain.worship import hisn
    why = _row_state()
    if why:
        return why, {}, {}
    try:
        sel = hisn.read_selection()
    except Exception:                       # noqa: BLE001 - a selection not read whole shows nothing
        return SELECTION_UNREAD, {}, {}
    if not sel["entries"]:
        return NO_SELECTION, sel, {}
    try:
        stored = hisn.read_store()
    except Exception:                       # noqa: BLE001 - StoreUnavailable: nothing shown
        return STORE_UNREAD, sel, {}
    chosen = {str(hisn.number_of(e["ref"])) for e in sel["entries"]}
    stored = {k: v for k, v in stored.items() if k in chosen}
    if not stored:
        return NOTHING_STORED, sel, {}
    return None, sel, stored


def source_state() -> str:
    """The sentence for the duas: the first reason none can be shown, or READY."""
    return _selection_and_store()[0] or READY


def public_guard(duas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The public view's last check (H09; the Owner's ruling of 2026-12-18): every dua it carries is re-read through the
    one review gate at its own key and must be approved at exactly the text shown (the Arabic, and the English only
    where the public gate let it in), and carry no awaiting label. Any other: HTTP 503 PUBLIC_UNAPPROVED, nothing shown."""
    from fastapi import HTTPException
    from agentic_core.api import scholar_review as _sr
    for d in duas:
        body = d.get("arabic") if not d.get("english") else f"{d.get('arabic')}\n\n{d.get('english')}"
        got, state, _why = _sr.published_body(str(d.get("review_key") or ""), body)
        if d.get("awaiting") or d.get("approved") is not True or state != _sr.APPROVED or got != body:
            raise HTTPException(status_code=503, detail=PUBLIC_UNAPPROVED)
    return duas


def _duas(dua_topic: Optional[str], review: bool) -> Dict[str, Any]:
    from fastapi import HTTPException
    from agentic_core.api import scholar_review as _sr
    from agentic_core.religious_domain import reflection as _r
    from agentic_core.religious_domain.worship import hisn
    why, sel, stored = _selection_and_store()
    out: Dict[str, Any] = {"duas": [], "duas_said": why or READY, "dua_topics": [], "dua_topic": dua_topic,
                           "english_said": ENGLISH_HELD, "dua_drafts": []}
    if why:
        if dua_topic is not None:
            raise HTTPException(status_code=404, detail=NOT_A_DUA_TOPIC)
        return out
    public_en = hisn.english_public(sel)
    show_en = public_en or (review and hisn.english_for_review(sel))
    out["english_said"] = None if public_en else (ENGLISH_REVIEW_ONLY if show_en else ENGLISH_HELD)
    shown, drafts, twhy = _r.approved(sel["topics"], hisn.TOPIC_KIND, lambda t: t.get("label") or "", review,
                                      named_scholar=True)
    out["dua_topics"] = [{"topic_id": t["id"], "topic": t["label"], "scholar": t["scholar"]} for t in shown]
    if review:      # a review account sees every topic of the selection; one not yet approved is labelled so
        out["dua_topics"] += [{"topic_id": t["id"], "topic": t["label"], "scholar": t["scholar"], "awaiting": AWAITING}
                              for t in drafts]
        out["dua_drafts"] = [{"topic": d.get("label"), "band": d["band"], "withheld_because": d["withheld_because"]}
                             for d in drafts]
    if not shown:                   # said as the public would see it; a review account still sees the awaiting
        out["duas_said"] = NO_DUA_TOPICS
    if dua_topic is None:
        return out
    if dua_topic not in {t["topic_id"] for t in out["dua_topics"]}:
        raise HTTPException(status_code=404, detail=NOT_A_DUA_TOPIC)
    for e in sel["entries"]:
        if e["topic_id"] != dua_topic:
            continue
        rec = stored.get(str(hisn.number_of(e["ref"])))
        #  G65 review 1: the link shown is the operating row's own link for that entry, never one the store says (the
        #  approval binds the text, not the link, so a kept link that differs is not shown and its dua with it)
        if rec is None or rec.get("link") != hisn.entry_link(rec["number"]):
            continue
        body = hisn.body_of(rec, public_en)
        key = hisn.review_key(rec, public_en)
        got, state, dwhy = _sr.published_body(key, body)
        ok = state == _sr.APPROVED and got == body
        if not ok and not review:
            continue
        item = {"dua_id": rec["ref"], "reference": f"{DUA_SOURCE} {rec['number']} ({rec['ref']})",
                "arabic": rec["arabic"], "english": rec.get("english") if show_en else None,
                "source": DUA_CREDIT, "credit": DUA_CREDIT, "link": rec["link"],
                "fetched_at": rec["fetched_at"], "review_key": key, "approved": ok}
        if not ok:
            item["awaiting"] = AWAITING
            out["dua_drafts"].append({"topic": rec["ref"], "band": _r.DRAFT_BAND,
                                      "withheld_because": DUAS_WITHHELD.format(why=dwhy)})
        out["duas"].append(item)
    if not review:
        out["duas"] = public_guard(out["duas"])
    return out


def answer(review: bool, topic_id: Optional[str] = None,
           records: Optional[Tuple[Dict[str, Any], ...]] = None, dua_topic: Optional[str] = None) -> Dict[str, Any]:
    from fastapi import HTTPException
    from agentic_core.ai import quran_arabic_gate as _qag
    from agentic_core.religious_domain import reflection as _r
    rows = tuple(t for t in (_entered() if records is None else records) if _well_formed(t))
    shown, drafts, why = _r.approved(rows, KIND, _body, review, named_scholar=True)
    topics = [{"topic_id": str(t["id"]), "version": t.get("version"), "topic": t.get("topic"),
               "scholar": t.get("scholar"), "where": t.get("where")} for t in shown]
    chosen: List[Dict[str, Any]] = []
    if topic_id is not None:
        hit = [t for t in shown if str(t["id"]) == topic_id]
        if not hit:
            raise HTTPException(status_code=404, detail=NOT_A_TOPIC)
        chosen = [{"reference": "{{quran:" + r + "}}", "ref": r} for r in hit[0]["references"]]
    out = {"topics": topics, "topic_id": topic_id, "ayat": chosen, "quoted": QUOTED,
           "dataset_pinned": _qag.dataset() is not None,
           "said": NO_TOPICS if not rows else (WITHHELD.format(why=why) if not shown else
                                               "Each topic below was supplied by the scholar named beside it and "
                                               "approved as it stands."),
           "model": _r.NO_MODEL, **_duas(dua_topic, review)}
    if review:
        out.update(drafts=[{"topic_id": str(d["id"]), "topic": d.get("topic"), "references": d.get("references"),
                            "band": d["band"], "withheld_because": d["withheld_because"]} for d in drafts],
                   drafts_band=_r.DRAFT_BAND)
    return out
