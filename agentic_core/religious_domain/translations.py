"""THE BAHASA DICTIONARY AND THE VOLUNTEER TRANSLATOR WORKFLOW (G48: W1904, P6.2 clause 5; FU-2822). Not a route
module: agentic_core/api/qep_moderation.py's translations router asks it.

P6.2 CLAUSE 5, as written: "a Bahasa dictionary and a volunteer translator workflow for interface strings with a named
reviewer, each locale's coverage stated (decision 24)". ACCEPT: "no sacred text enters the translator workflow (X10)".

1. PEOPLE TRANSLATE; A NAMED PERSON REVIEWS. A translator and a reviewer for a locale are named only by the Owner's
   command on the machine (no route, page or model names one):

       python -m agentic_core.religious_domain.translations name-translator ACCOUNT --locale ms --confirm ACCOUNT
       python -m agentic_core.religious_domain.translations name-reviewer ACCOUNT --locale ms --confirm ACCOUNT

   Each is an adult account whose access stands (never a child's, a reviewer-role account's or a tester's); one person
   is not both for one locale. Until the Owner's dated release of hold H60 only an account the hold opens for (the
   administrator and the Owner's review accounts) is named. A translator proposes a string in their own words; the
   locale's named reviewer approves it or returns it with a note, under their name; a reviewer never reviews their own.
2. NO MODEL TRANSLATES. Nothing here imports or calls a model, a gateway or a translation service (a static guard reads
   this file). The deterministic floor and every model are out of this workflow.
3. NO SACRED TEXT (X10). The workflow's source is the interface's own English strings (docs/LOCALE_COVERAGE.json, made by
   scripts/locale_coverage.py from apps/workstation-superapp/src/lib/i18n.tsx), less any string in Arabic script or
   under a sacred key prefix (SACRED_PREFIXES). A proposal in Arabic script or carrying a verse marker is refused. The
   Qur'an, its renderings, duas and every religious text stay out: they are quoted from their named sources only.
4. THE DICTIONARY. The approved strings are the locale's dictionary. The Owner's command exports them to a file the
   Owner commits as apps/workstation-superapp/src/locales/<locale>.json; the interface shows a locale only once its
   file holds a string, and falls back to English for every string it does not hold.
5. COVERAGE IS STATED for each locale: the strings its shipped file holds of the interface's English, and the strings
   approved here and not yet shipped.

HOLD H60: every route answers 423 unless sign-in is on and either the Owner's dated release of H60 is in its row or the
account signed in is one the hold opens for.

ONE STORE: STORE under the data root, read whole and written whole by replace under its lock (W1517). Its retention
entry is docs/RETENTION_REGISTER.json; the erasure is erase_person.HOOKS' row.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import time
import unicodedata
import uuid
from typing import Any, Dict, List, Optional

STORE = "qep_translations.json"
COMMAND = "python -m agentic_core.religious_domain.translations"
HOLD_ID = "H60"
PARTS = ("translators", "reviewers", "proposals")
LOCALES = {"ms": "Bahasa Melayu"}                # decision 24: Bahasa first
TEXT_CAP = 300
NOTE_CAP = 300
ERASED = "an erased account"
SACRED_PREFIXES = ("quran.", "ayah.", "surah.", "verse.", "dua.", "hadith.", "tafsir.", "scripture.")
COVERAGE_FILE = pathlib.Path(__file__).resolve().parents[2] / "docs" / "LOCALE_COVERAGE.json"
_ARABIC = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in (
    (0x600, 0x6FF), (0x750, 0x77F), (0x870, 0x8FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF), (0x10EC0, 0x10EFF),
    (0x10E60, 0x10E7F), (0x1EE00, 0x1EEFF))) + "]")

HELD = ("Held: the volunteer translator workflow is built and held from the public until the Owner's dated release. "
        "It is open only to the Owner's review accounts (hold H60), and this account is not one of them. Nothing was "
        "read or written.")
SIGNED_OUT = "Sign-in is off, so nothing is kept here: a translation is kept under a signed-in person's name."
CHILD_NEVER = "This is a child's account: the translator workflow is for adult volunteers. Nothing was read or written."
REVIEWER_NEVER = ("This is a reviewer's account: a reviewer reads only its own, so it neither translates nor reviews "
                  "a translation. Nothing was read or written.")
NO_LOCALE = "That is not a locale of the translator workflow; nothing was read or written."
NOT_A_TRANSLATOR = "This account is not a named translator for this locale; nothing was written."
NOT_THE_REVIEWER = "Only this locale's named reviewer reviews a translation; nothing was changed."
OWN_WORK = "A reviewer never reviews their own translation: it goes to another named reviewer. Nothing was changed."
NO_KEY = "That is not one of the interface's strings open to translation; nothing was written."
SACRED = ("No sacred text enters the translator workflow (X10): the Qur'an, its renderings and every religious text "
          "are quoted from their named sources only, and text in Arabic script is not taken here. Nothing was written.")
ONLY_OWNER = ("Until the Owner's dated release of hold H60 only the administrator's account or one of the Owner's own "
              "review accounts is named here. Nothing was written.")
NO_MODEL = "people translate, and a named person reviews; no model translates anything here"


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── the gate (hold H60) ───────────────────────────────────────────────────────────────────────────────────────────
def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    from agentic_core import preview as _pv3400
    return auth_enabled() or _pv3400.person() is not None


def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def _never(user) -> Optional[str]:
    from agentic_core.auth import core as _core
    if _core.is_child_account(user):
        return CHILD_NEVER
    if _core.is_reviewer(user):
        return REVIEWER_NEVER
    return None


def opens(user) -> bool:
    from agentic_core import holds
    u = user if isinstance(user, dict) else None
    return bool(_signed_in() and u and u.get("username") and u.get("user_id")
                and (_released() or holds.is_open("H60", u)))


def caller(user) -> dict:
    u = user if isinstance(user, dict) else None
    if not _signed_in():
        raise Refusal(423, SIGNED_OUT)
    if isinstance(u, dict) and _never(u):
        raise Refusal(403, _never(u))
    if not opens(u):
        raise Refusal(423, HELD)
    return u


# ── the source strings and the coverage (docs/LOCALE_COVERAGE.json) ──────────────────────────────────────────────
#  G48 review 1: what a proposal could carry Arabic script or a verse marker in without writing it plainly - an invisible
#  or bidirectional format character (Unicode Cf) splitting a marker, an escape (a JSON \uXXXX, a \xXX or an HTML
#  numeric character reference) that a later reader turns into Arabic script, an Arabic-script block composed_text's own
#  rule reads (the Siyaq numbers among them), and the marker in another letter case or spaced. An interface string needs
#  no escape, so any is refused.
_ESCAPE = re.compile(r"\\[uU][0-9a-fA-F]{4}|\\[xX][0-9a-fA-F]{2}|&#[xX]?[0-9a-fA-F]+;?", re.ASCII)
_MARKER = re.compile(r"\{\{\s*quran\s*:")


def _plain(text: Any) -> str:
    """The text NFKC-folded, with every format character (Unicode Cf) taken out."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", str(text or "")) if unicodedata.category(ch) != "Cf")


def is_sacred(key: str, text: Any) -> bool:
    from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RE
    raw = str(text or "")
    t = _plain(raw)
    return (str(key).lower().startswith(SACRED_PREFIXES) or any(rx.search(x) for rx in (_ARABIC, VOICE_ARABIC_RE)
                                                                for x in (t, raw))
            or bool(_ESCAPE.search(t)) or bool(_MARKER.search(t.casefold())))


def coverage_register() -> Dict[str, Any]:
    try:
        d = json.loads(COVERAGE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal(503, "the locales' coverage register could not be read whole; nothing was read") from None
    if not isinstance(d, dict) or not isinstance(d.get("source"), dict) or not isinstance(d.get("locales"), dict):
        raise Refusal(503, "the locales' coverage register could not be read whole; nothing was read")
    return d


def source() -> Dict[str, str]:
    """The interface's English strings open to translation: none in Arabic script, none under a sacred prefix."""
    return {k: v for k, v in coverage_register()["source"].items() if isinstance(v, str) and not is_sacred(k, v)}


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), lambda: {k: [] for k in PARTS}, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the translations' store could not be read whole; nothing was read or written") from None
    if set(d) != set(PARTS) or not all(isinstance(d[k], list) and all(isinstance(x, dict) for x in d[k])
                                       for k in PARTS):
        raise Refusal(503, "the translations' store could not be read whole; nothing was read or written")
    return d


def _change(fn):
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read()
        out = fn(d)
        atomic_write_json(p, d)
    return out


def _same(entry: Dict[str, Any], user: dict) -> bool:
    return (isinstance(user, dict) and entry.get("account") == user.get("username") and bool(entry.get("account_id"))
            and str(entry.get("account_id")) == str(user.get("user_id") or ""))


def _named(d: Dict[str, Any], part: str, locale: str, user: dict) -> bool:
    return any(_same(x, user) and x.get("locale") == locale for x in d[part])


def _locale(locale: str) -> str:
    if locale not in LOCALES:
        raise Refusal(404, NO_LOCALE)
    return locale


# ── 1. the Owner's command ────────────────────────────────────────────────────────────────────────────────────────
def name(part: str, account: str, locale: str) -> Dict[str, Any]:
    """Name ACCOUNT a translator or a reviewer for LOCALE. Called by main() alone: no route reaches it."""
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import circle as _ci
    _locale(locale)
    acct = _core._load_users_strict().get(str(account or ""))
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct):
        raise Refusal(404, "the users store holds no account of that name whose access stands; nothing was written")
    no = _never(acct) or _ci._a_tester(acct)
    if no:
        raise Refusal(403, no)
    if not _released():
        from agentic_core import holds
        if not (acct.get("role") == "admin" or _core._review_kind_of(acct) == "owner-review") \
                or not holds.is_open("H60", acct):
            raise Refusal(409, ONLY_OWNER)
    other = "reviewers" if part == "translators" else "translators"

    def run(d):
        if _named(d, part, locale, acct):
            raise Refusal(409, "that account is already named for this locale; nothing was written")
        if _named(d, other, locale, acct):
            raise Refusal(409, "one person is not both translator and reviewer for one locale; nothing was written")
        x = {"account": acct["username"], "account_id": acct["user_id"], "locale": locale, "named_on": _today(),
             "named_by": COMMAND}
        d[part].append(x)
        return x
    return _change(run)


def dictionary(locale: str) -> Dict[str, str]:
    """The locale's approved strings: the latest approved proposal per key, of keys still open to translation."""
    src = source()
    out: Dict[str, str] = {}
    for p in _read()["proposals"]:
        if p.get("locale") == locale and p.get("status") == "approved" and p.get("key") in src:
            out[p["key"]] = p["text"]
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=COMMAND, description="The Owner's command: the volunteer translator workflow.")
    sub = ap.add_subparsers(dest="what", required=True)
    for n, said in (("name-translator", "name ACCOUNT a translator"), ("name-reviewer", "name ACCOUNT the reviewer")):
        p = sub.add_parser(n, help=said)
        p.add_argument("account")
        p.add_argument("--locale", required=True)
        p.add_argument("--confirm", required=True, help="the account's name typed again")
    e = sub.add_parser("export", help="write the locale's approved strings to a file, for the Owner to commit")
    e.add_argument("--locale", required=True)
    e.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        if a.what == "export":
            _locale(a.locale)
            got = dictionary(a.locale)
            pathlib.Path(a.out).write_bytes((json.dumps(got, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
                                            .encode("utf-8"))           # LF on every machine (W1189)
            print(f"{len(got)} approved string(s) of {a.locale} written to the file named")
            return 0
        if a.confirm != a.account:
            print("the name typed again does not match, so nothing was written")
            return 1
        x = name("translators" if a.what == "name-translator" else "reviewers", a.account, a.locale)
    except Refusal as r:
        print(f"not done: {r.detail}")
        return 1
    print(f"{x['account']} is named for {x['locale']} from {x['named_on']}")
    return 0


# ── 2. the routes' work ───────────────────────────────────────────────────────────────────────────────────────────
def coverage(user: Optional[dict] = None) -> Dict[str, Any]:
    """Each locale's coverage, stated: what its shipped file holds of the interface's English, and what is approved
    here and not yet shipped; and the caller's own part in the workflow."""
    reg = coverage_register()
    d = _read()
    rows = []
    for code, row in sorted(reg["locales"].items()):
        r = {"locale": code, **{k: row.get(k) for k in ("name", "keys", "of", "percent", "said")}}
        if code in LOCALES:
            r["approved_here"] = len(dictionary(code))
            r["workflow"] = True
        rows.append(r)
    mine = []
    if isinstance(user, dict):
        for part, as_ in (("translators", "translator"), ("reviewers", "reviewer")):
            mine += [{"locale": x["locale"], "as": as_} for x in d[part] if _same(x, user)]
    return {"locales": rows, "mine": mine, "source_strings": len(source()), "made_by": NO_MODEL,
            "sacred_text": SACRED}


def work(user: dict, locale: str) -> Dict[str, Any]:
    _locale(locale)
    d = _read()
    as_t, as_r = _named(d, "translators", locale, user), _named(d, "reviewers", locale, user)
    if not (as_t or as_r):
        raise Refusal(403, NOT_A_TRANSLATOR)
    src = source()
    approved = dictionary(locale)
    props = [p for p in d["proposals"] if p.get("locale") == locale and (
        (as_r and p.get("status") == "proposed") or _same({"account": p.get("by"), "account_id": p.get("by_id")},
                                                          user))]
    return {"locale": locale, "as": "reviewer" if as_r else "translator",
            "strings": [{"key": k, "english": v, "approved": approved.get(k)} for k, v in sorted(src.items())],
            "proposals": [{k: p.get(k) for k in ("id", "key", "text", "by", "on", "status", "reviewed_by",
                                                 "reviewed_on", "note")} for p in props],
            "made_by": NO_MODEL}


def propose(user: dict, locale: str, key: str, text: Any) -> Dict[str, Any]:
    _locale(locale)
    src = source()
    raw = str(text or "")
    if is_sacred(key, raw) or (key in coverage_register()["source"] and key not in src):
        raise Refusal(422, SACRED)
    if key not in src:
        raise Refusal(404, NO_KEY)
    t = " ".join(unicodedata.normalize("NFKC", raw).split())
    if not t or len(t) > TEXT_CAP or re.search(r"[\x00-\x1f\x7f]", t):
        raise Refusal(422, f"a translation is 1 to {TEXT_CAP} characters on one line, in the translator's own words")

    def run(d):
        if not _named(d, "translators", locale, user):
            raise Refusal(403, NOT_A_TRANSLATOR)
        p = {"id": f"tp-{uuid.uuid4().hex[:16]}", "locale": locale, "key": key, "text": t, "by": user["username"],
             "by_id": str(user["user_id"]), "on": _today(), "status": "proposed", "reviewed_by": None,
             "reviewed_by_id": None, "reviewed_on": None, "note": None}
        d["proposals"].append(p)
        return p
    p = _change(run)
    return {"proposal": {k: p[k] for k in ("id", "key", "text", "by", "on", "status")}, "made_by": NO_MODEL}


def review(user: dict, locale: str, pid: str, decision: str, note: Any) -> Dict[str, Any]:
    _locale(locale)
    if decision not in ("approve", "return"):
        raise Refusal(422, "the decision is approve or return; nothing was changed")
    n = " ".join(str(note or "").split()) or None
    if n and len(n) > NOTE_CAP:
        raise Refusal(422, f"a note is at most {NOTE_CAP} characters")
    if decision == "return" and not n:
        raise Refusal(422, "a returned translation carries the reviewer's note; nothing was changed")

    def run(d):
        if not _named(d, "reviewers", locale, user):
            raise Refusal(403, NOT_THE_REVIEWER)
        p = next((p for p in d["proposals"] if p.get("id") == str(pid) and p.get("locale") == locale), None)
        if p is None or p.get("status") != "proposed":
            raise Refusal(404, "no proposal of that id waits for review; nothing was changed")
        if str(p.get("by_id")) == str(user.get("user_id")):
            raise Refusal(403, OWN_WORK)
        p.update({"status": "approved" if decision == "approve" else "returned", "reviewed_by": user["username"],
                  "reviewed_by_id": str(user["user_id"]), "reviewed_on": _today(), "note": n})
        return p
    p = _change(run)
    return {"proposal": {k: p[k] for k in ("id", "key", "text", "by", "status", "reviewed_by", "reviewed_on", "note")},
            "made_by": NO_MODEL}


# ── the erasure (agentic_core/retention.py) ───────────────────────────────────────────────────────────────────────
def erase_hook(name_, acct) -> int:
    """The erasure hook table's row (agentic_core/auth/erase_person.py HOOKS): erase_person by the account's name."""
    return erase_person(str(name_ or ""))


def erase_person(who: str) -> int:
    """The person taken off the roster; an approved proposal keeps its words under ERASED (it ships in the interface); one
    nobody decided goes, and a returned one keeps the decision without its words (FU-3826); a review keeps its decision under ERASED,
    without the note."""
    if not who or not _path().exists():
        return 0

    def run(d):
        n = 0
        for part in ("translators", "reviewers"):
            before = len(d[part])
            d[part] = [x for x in d[part] if x.get("account") != who]
            n += before - len(d[part])
        before = len(d["proposals"])
        d["proposals"] = [p for p in d["proposals"] if not (p.get("by") == who and p.get("status") == "proposed")]
        n += before - len(d["proposals"])
        for p in d["proposals"]:
            if p.get("by") == who:
                p.update({"by": ERASED, "by_id": None, "text": p.get("text") if p.get("status") == "approved" else "[erased]"})
                n += 1
            if p.get("reviewed_by") == who:
                p.update({"reviewed_by": ERASED, "reviewed_by_id": None, "note": "[erased]" if p.get("note") else p.get("note")})
                n += 1
        return n
    return _change(run)


if __name__ == "__main__":
    raise SystemExit(main())
