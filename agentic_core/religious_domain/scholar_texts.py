"""WHERE A PERSON ENTERS THE FIXED RELIGIOUS TEXTS, WITH EACH TEXT'S DIGEST AND SIGN-OFF (G158; P6.4 clause 4, P6.6
clauses 3-6; FU-2145, FU-2856; holds H09, H13, H51, H53, H54).

docs/SCHOLAR_TEXTS.json holds five lists, EMPTY in this tree: memorisation method tips, reflection prompts, the Fitrah
aid's aspects, topics of ayat and guidance texts. A person enters each record word for word from a source whose register
row is current; no model writes, rewords, shortens or translates one, and nothing here composes one. entered(kind) is
what the five features read, and it gives only a record problems() finds nothing wrong with: its shape, its source row
current (and, for a tip, the method source and no other), its SHA-256 the digest of its exact text, no Arabic script
anywhere in it (a passage is named by reference only), and, where a scholar supplied it, a scholar_id on the roster
(the name is read from the roster, never written in a tracked file). So today every list is empty and each feature says
so in its own words.

NOTHING HERE APPROVES OR RELEASES. A record given here is still withheld from a learner until a scholar on the roster
approves its exact text at its version (agentic_core/api/scholar_review.published_body); a review account sees it marked
"draft, not approved by a scholar". The Owner's commands, at the machine (no route does any of them):
    python -m agentic_core.religious_domain.scholar_texts check     what is wrong with each record (exit 1 if anything)
    python -m agentic_core.religious_domain.scholar_texts digest    the SHA-256 of each record's text as it stands
    python -m agentic_core.religious_domain.scholar_texts submit    queue each record the Owner signed (owner_signed_on)
                                                                    for a scholar's review; the rest are refused.
                                                                    G184: and, while the Qur'an's text file is pinned, the
                                                                    statement naming its digest (pinned_text.py)
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import pathlib
import re
import sys
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEXTS_FILE = ROOT / "docs" / "SCHOLAR_TEXTS.json"
#  kind -> the fields of its own, beside COMMON
KINDS: Dict[str, Tuple[str, ...]] = {
    "tip": ("text",), "reflection-prompt": ("theme", "text"), "fitrah-aspect": ("scholar_id", "text"),
    "ayat-topic": ("scholar_id", "topic", "references"), "guidance-text": ("topic", "text")}
COMMON = ("id", "version", "source", "where", "entered_on", "owner_signed_on", "sha256")
SURFACES = {"tip": "memorisation-method-tip", "reflection-prompt": "reflection-prompt",
            "fitrah-aspect": "fitrah-aspect", "ayat-topic": "ayat-topic", "guidance-text": "guidance-text"}
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
SHAPE = "a field is missing, unknown or out of its shape"
TWICE = "two records of this kind carry the same id and version"
NO_SOURCE = "its source is not a current row of the register of sources that permits a use"
NOT_THE_METHOD = "a tip comes only from the memorisation method source"
DIGEST = "its sha256 is not the digest of its text as it stands"
ARABIC = "Arabic script: a passage is named by reference, never typed here"
NO_SCHOLAR = "its scholar_id is not on the roster"
RELABELLED = ("its source, place, topic, theme or scholar is not the one its version was submitted with: enter it as a new "
              "version")
UNSIGNED = "the Owner has not signed it (owner_signed_on)"
QUEUED_BY = "person"


def catalogue(path: Optional[pathlib.Path] = None) -> Dict[str, List[Any]]:
    """The records by kind as read now; a file that cannot be read whole gives none (every feature then says empty)."""
    try:
        doc = json.loads(pathlib.Path(path or TEXTS_FILE).read_text(encoding="utf-8"))
        rec = doc["records"]
        return {k: list(rec[k]) if isinstance(rec.get(k), list) else [] for k in KINDS}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {k: [] for k in KINDS}


def body(kind: str, rec: Dict[str, Any]) -> str:
    """The exact text a scholar approves, as each feature gives it to the gate."""
    if kind == "ayat-topic":
        from agentic_core.religious_domain.worship import duas as _duas
        return _duas._body(rec)
    return str(rec.get("text") or "")


def digest(kind: str, rec: Dict[str, Any]) -> str:
    return hashlib.sha256(body(kind, rec).encode("utf-8")).hexdigest()


def review_key(kind: str, rec: Dict[str, Any]) -> str:
    return f"{kind}:{rec.get('id')}:v{rec.get('version')}"


def reference(kind: str, rec: Dict[str, Any]) -> str:
    """What a scholar is shown beside the text, and what binds it: where it is from and how it is labelled."""
    own = [f"{f} {rec[f]}" for f in KINDS[kind] if f in ("scholar_id", "theme", "topic")]
    return ", ".join([rec["source"], rec["where"], *own])


def _day(v: Any) -> bool:
    try:
        return isinstance(v, str) and _dt.date.fromisoformat(v).isoformat() == v
    except ValueError:
        return False


def _shaped(kind: str, rec: Any) -> bool:
    if not isinstance(rec, dict) or set(rec) != set(COMMON) | set(KINDS[kind]):
        return False
    if not (isinstance(rec["id"], str) and _ID.fullmatch(rec["id"]) and type(rec["version"]) is int and rec["version"] > 0
            and _day(rec["entered_on"]) and (rec["owner_signed_on"] is None or _day(rec["owner_signed_on"]))):
        return False
    words = [f for f in ("source", "where", "sha256", *KINDS[kind]) if f != "references"]
    if not all(isinstance(rec[f], str) and rec[f].strip() for f in words):
        return False
    if kind == "reflection-prompt":
        from agentic_core.religious_domain.reflection import prompts as _prompts
        return rec["theme"] in _prompts.THEMES
    if kind == "ayat-topic":
        from agentic_core.religious_domain.worship import duas as _duas
        return _duas._well_formed(rec)
    return True


def problems(kind: str, rec: Any, rows: Optional[Dict[str, Any]] = None) -> List[str]:
    """What keeps a record from being read (empty: nothing does but the scholar's approval)."""
    from agentic_core.api import scholar_review as _sr
    from agentic_core.religious_domain import composed_text as _ct
    from agentic_core.religious_domain import passages as _passages
    from agentic_core.religious_domain.memorisation_extras import tips as _tips
    if not _shaped(kind, rec):
        return [SHAPE]
    out: List[str] = []
    table = _passages.register_rows() if rows is None else rows
    row = (table or {}).get(rec["source"])
    if not (isinstance(row, dict) and row.get("status") == "current" and row.get("permits")):
        out.append(NO_SOURCE)
    if kind == "tip" and rec["source"] != _tips.METHOD_ROW:
        out.append(NOT_THE_METHOD)
    if rec["sha256"] != digest(kind, rec):
        out.append(DIGEST)
    if _ct.VOICE_ARABIC_RE.search(unicodedata.normalize("NFKC", json.dumps(rec, ensure_ascii=False))):
        out.append(ARABIC)
    if "scholar_id" in KINDS[kind] and not isinstance(_sr.roster().get(rec["scholar_id"]), dict):
        out.append(NO_SCHOLAR)
    #  review 1 - the gate binds the text alone, so a changed place, topic or scholar would have kept its approval
    queued = _sr._load(_sr._review_path()).get(review_key(kind, rec))
    if isinstance(queued, dict) and queued.get("reference") != reference(kind, rec):
        out.append(RELABELLED)
    return out


def standing(path: Optional[pathlib.Path] = None) -> List[Tuple[str, str, Dict[str, Any], List[str]]]:
    """(kind, key, record, problems) for every record entered."""
    out = []
    for kind, recs in catalogue(path).items():
        keys = [review_key(kind, r) for r in recs if isinstance(r, dict)]
        for r in recs:
            key = review_key(kind, r) if isinstance(r, dict) else f"{kind}:?"
            out.append((kind, key, r, problems(kind, r) + ([TWICE] if keys.count(key) > 1 else [])))
    return out


def entered(kind: str) -> Tuple[Dict[str, Any], ...]:
    """The records a feature reads: only those with nothing wrong; each scholar's name read from the roster."""
    from agentic_core.api import scholar_review as _sr
    out = []
    for k, _key, rec, wrong in standing():
        if k != kind or wrong:
            continue
        r = {f: rec[f] for f in ("id", "version", "where", *KINDS[kind]) if f != "scholar_id"}
        if "scholar_id" in KINDS[kind]:
            r["scholar"] = str(_sr.roster()[rec["scholar_id"]].get("name") or "")
        out.append(r)
    return tuple(out)


def submit_for_review() -> List[Tuple[str, str]]:
    """The Owner's command: queue each signed record with nothing wrong for a scholar's review. Approves nothing."""
    from agentic_core.api import scholar_review as _sr
    out = []
    for kind, key, rec, wrong in standing():
        if not wrong and rec["owner_signed_on"] is None:
            wrong = [UNSIGNED]
        if wrong:
            out.append((key, "refused: " + "; ".join(wrong)))
            continue
        got = _sr.submit_if_new(key, SURFACES[kind], body(kind, rec), served_by=QUEUED_BY,
                                reference=reference(kind, rec))
        out.append((key, str(got.get("state"))))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv not in (["check"], ["digest"], ["submit"]):
        print("usage: python -m agentic_core.religious_domain.scholar_texts check | digest | submit")
        return 2
    rows = standing()
    drawing_refused = 0
    if argv == ["submit"]:                  # G184 - the pinned edition is confirmed on this same record
        from agentic_core.religious_domain import pinned_text as _pt
        filed = _pt.submit_for_review()
        if filed:
            print(f"{filed[0]}: {filed[1]}")
            if filed[1].startswith("refused") or filed[1] == "not_queued":
                return 1
            signs = _pt.submit_signs_for_review()       # G191 (FU-3621) - how the font draws it, a question of its own
            if signs:
                print(f"{signs[0]}: {signs[1]}")          # a refusal here is said, and stops no other text
                drawing_refused = int(signs[1].startswith("refused") or signs[1] == "not_queued")
    if not rows:
        print("no text is entered: every list of docs/SCHOLAR_TEXTS.json is empty")
        return drawing_refused
    if argv == ["digest"]:
        for kind, key, rec, _wrong in rows:
            print(f"{key}: {digest(kind, rec) if isinstance(rec, dict) else 'not a record'}")
        return 0
    if argv == ["submit"]:
        got = submit_for_review()
        for key, state in got:
            print(f"{key}: {state}")
        return 1 if any(s.startswith("refused") or s == "not_queued" for _k, s in got) else drawing_refused
    for _kind, key, _rec, wrong in rows:
        print(f"{key}: {'; '.join(wrong) if wrong else 'nothing wrong; it waits for the sign-offs'}")
    return 1 if any(w for *_x, w in rows) else 0


if __name__ == "__main__":                  # pragma: no cover - the Owner's command
    raise SystemExit(main())
