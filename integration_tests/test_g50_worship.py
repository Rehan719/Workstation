"""G50 (merged round "Reflection and worship for adults: prompts, private writing, the Fitrah aid, prayer times, the deeds
log, duas and guidance"): W1912 (P6.6 clauses 3-4, with FU-1935's close) and W1913 (P6.6 clauses 5-6). Row FU-2826.

One guard per absorbed brief (test_w1912_, test_w1913_) and the round's census and registers (test_g50_). Sign-in on in
this process only (monkeypatch), made-up accounts (W1905's world: review adults la and lb, a review adult rv guarding a
made-up child ch, a plain account pub, an administrator adm and others) and every store in each test's own folder.
Nothing touches the network, flips a switch, approves or releases anything, or deletes an entity. A scholar's approval,
where a leg needs one, is a made-up roster and review record read through the real gate (published_body), in this
process only. No Arabic is typed here: none is needed (the ayat are references only)."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _w1905_setup, _w1911_strings, client  # noqa: E402,F401

APP = ROOT / "apps" / "workstation-superapp" / "src"
PKG = ROOT / "agentic_core" / "religious_domain"
Q = "/api/v1/qep"
NEW = ("reflection/__init__.py", "reflection/prompts.py", "reflection/writing.py", "reflection/fitrah.py",
       "reflection/routes.py", "worship/__init__.py", "worship/prayer_times.py", "worship/deeds.py", "worship/duas.py",
       "worship/guidance.py")
HELD_ROUTES = (
    ("H51", "GET", f"{Q}/reflection/prompts", None), ("H51", "GET", f"{Q}/reflection/writing", None),
    ("H51", "POST", f"{Q}/reflection/writing", {"text": "made-up words"}),
    ("H51", "DELETE", f"{Q}/reflection/writing/w-0123456789abcdef", None),
    ("H13", "GET", f"{Q}/reflection/fitrah", None),
    ("H13", "POST", f"{Q}/reflection/fitrah", {"aspect_id": "a1", "words": "made-up words"}),
    ("H13", "DELETE", f"{Q}/reflection/fitrah/f-0123456789abcdef", None),
    ("H52", "GET", f"{Q}/worship/prayer-times", None), ("H52", "GET", f"{Q}/worship/deeds", None),
    ("H52", "POST", f"{Q}/worship/deeds", {"day": "2026-12-14", "words": "made-up words"}),
    ("H52", "DELETE", f"{Q}/worship/deeds/d-0123456789abcdef", None),
    ("H53", "GET", f"{Q}/worship/duas", None), ("H54", "GET", f"{Q}/worship/guidance", None))
_ARABIC = re.compile(r"[؀-ۿݐ-ݿࡰ-ࣿﭐ-﷿ﹰ-﻿]")


def _world(client, monkeypatch, tmp_path):
    """W1905's world, the private store in this test's folder, and the consent store W1905's set-up already moved."""
    from agentic_core.religious_domain.reflection import writing as w
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    store = tmp_path / "g50_reflection_private"
    store.mkdir()
    monkeypatch.setattr(w, "_dir", lambda: store)
    return mods, N, H, store


def _opt_in(client, h):
    read = client.get(f"{Q}/consent", headers=h).json()
    r = client.post(f"{Q}/consent/opt-in", json={"wording_hash": read["wording_hash"]}, headers=h)
    assert r.status_code == 200 and r.json()["opted_in"] is True, r.text[:300]


def _numbers(x, at="$"):
    """Every number an answer holds (a bool is not one), with where."""
    if isinstance(x, bool) or x is None or isinstance(x, str):
        return []
    if isinstance(x, (int, float)):
        return [at]
    if isinstance(x, dict):
        return [p for k, v in x.items() for p in _numbers(v, f"{at}.{k}")]
    if isinstance(x, list):
        return [p for i, v in enumerate(x) for p in _numbers(v, f"{at}[{i}]")]
    return [at]


def _approve(monkeypatch, approved):
    """A made-up roster of one scholar and review records approving exactly `approved` ({key: body}), read through the
    real gate (published_body: the body's hash bound to the decision). This process only."""
    from agentic_core.api import scholar_review as sr
    #  G81 (FU-2154), CHANGED ON PURPOSE: an approval carries the fingerprint of the text the scholar was shown, as
    #  decide() now records it; one without it is withheld (APPROVED_UNSEEN)
    recs = {k: {"state": sr.APPROVED, "body": b, "body_hash": sr.body_hash(b), "reviewer_id": "g50-scholar",
                "reviewed_at": "2026-12-14T00:00:00Z", "seen_hash": sr.body_hash(b)} for k, b in approved.items()}
    monkeypatch.setattr(sr, "roster", lambda: {"g50-scholar": {"name": "A Made-up Scholar"}})
    monkeypatch.setattr(sr, "_load", lambda p: recs)


# ── W1912 (P6.6 clause 3; FU-1935) - prompts and private writing ──────────────────────────────────────────────────────
def test_w1912_prompts_are_shown_only_as_approved_and_private_writing_is_the_adults_own(client, monkeypatch, tmp_path):
    """W1912 (P6.6 clause 3; FU-1935, the Owner's ruling of 22 Nov 2026):
    L1 HELD: with sign-up open, every account the holds do not open for (a plain account, a tester, an AI tester, an
       author, a scholar, a W1671 reviewer) is answered 423 with its hold's sentence on every held route; a child's
       account 403 on every route (the two own-data routes too); signed out 401; sign-in off on production 423;
    L2 PROMPTS: none entered, said as empty; planted prompts are withheld while the roster is empty (the gate's own
       sentence) and shown to a review account only as drafts, banded; approved, a prompt shows in its exact words; a
       changed text is withheld; a theme that is not one is refused;
    L3 PRIVATE WRITING is kept only after sign-in (sign-in off: nothing kept, said) and the opt-in; the adult reads only
       their own: another review adult and the administrator read none of it, and no route here takes another account;
       another's entry id is answered as none; a closed body (no other field, an unapproved prompt id refused); a
       review account's file carries the review mark;
    L4 EXPORT AND DELETE: the export holds every entry as written; one entry deleted; everything deleted (the file
       removed); a child's account 403 on both."""
    from agentic_core.auth import core
    from agentic_core.religious_domain import reflection as R
    from agentic_core.religious_domain.reflection import prompts as P
    from agentic_core.religious_domain.reflection import writing as w
    (sr, *_r), N, H, store = _world(client, monkeypatch, tmp_path)

    #  L1
    monkeypatch.setenv("SELF_SERVE_SIGNUP_ENABLED", "true")
    for k in ("pub", "tst", "ait", "au", "sch", "rvw"):
        for hid, method, url, body in HELD_ROUTES:
            r = client.request(method, url, json=body, headers=H[k])
            want = R.HELD.format(what=R.HOLDS[hid][0].upper() + R.HOLDS[hid][1:])
            assert (r.status_code, r.json()) == (423, {"detail": want}), (k, method, url, r.status_code, r.text[:200])
    for hid, method, url, body in HELD_ROUTES + ((None, "GET", f"{Q}/reflection/mine/export", None),
                                                 (None, "DELETE", f"{Q}/reflection/mine", None)):
        r = client.request(method, url, json=body, headers=H["ch"])
        #  the child mode's gate answers first (W1950); the routes' own refusal stands behind it (R.CHILD_NEVER)
        assert r.status_code == 403 and set(r.json()) == {"detail"} and "child" in r.json()["detail"], (url, r.text[:200])
        assert client.request(method, url, json=body).status_code == 401, url
    import pytest
    from fastapi import HTTPException
    child = core._load_users()[N["ch"]]
    for hid in R.HOLDS:                     #  behind the child mode's gate, the routes' own age rule stands too
        assert R.opens(hid, child) is False, hid
        with pytest.raises(HTTPException) as e:
            R.learner(child, hid)
        assert (e.value.status_code, e.value.detail) == (403, R.CHILD_NEVER), hid
    monkeypatch.delenv("SELF_SERVE_SIGNUP_ENABLED")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("ENVIRONMENT", "production")
    for hid, method, url, body in HELD_ROUTES:
        assert client.request(method, url, json=body).status_code == 423, url
    monkeypatch.delenv("ENVIRONMENT")
    #  sign-in off off production: delivered for review, but nothing is kept (FU-1935: stored only after sign-in)
    got = client.get(f"{Q}/reflection/writing").json()
    assert (got["writing"], got["kept_here"], got["sign_in"]) == ([], False, w.SIGN_IN), got
    r = client.post(f"{Q}/reflection/writing", json={"text": "made-up words"})
    assert (r.status_code, r.json()) == (409, {"detail": w.SIGN_IN}), r.text[:200]
    assert client.get(f"{Q}/reflection/mine/export").status_code == 409
    assert list(store.glob("*.json")) == [], "kept with sign-in off"
    monkeypatch.setenv("AUTH_ENABLED", "true")
    LA, LB, ADM = H["la"], H["lb"], H["adm"]

    #  L2
    got = client.get(f"{Q}/reflection/prompts", headers=LA).json()
    assert (got["prompts"], got["said"]) == ([], P.NONE_ENTERED) and got["roster"], got
    planted = ({"id": "p1", "version": 1, "theme": "worship", "text": "made-up prompt one", "where": "made-up p.1"},
               {"id": "p2", "version": 2, "theme": "deeds", "text": "made-up prompt two", "where": "made-up p.2"})
    monkeypatch.setattr(P, "PROMPTS", planted)
    got = client.get(f"{Q}/reflection/prompts", headers=LA).json()
    assert got["prompts"] == [] and "no scholar is on the roster" in got["said"], got
    assert [(d["prompt_id"], d["band"]) for d in got["drafts"]] == [("p1", R.DRAFT_BAND), ("p2", R.DRAFT_BAND)], got
    _approve(monkeypatch, {"reflection-prompt:p1:v1": "made-up prompt one",
                           "reflection-prompt:p2:v2": "made-up prompt two, as it was approved"})
    got = client.get(f"{Q}/reflection/prompts", headers=LA).json()
    assert [(p["prompt_id"], p["text"]) for p in got["prompts"]] == [("p1", "made-up prompt one")], got
    assert "approved by A Made-up Scholar" in got["prompts"][0]["approved"]
    assert [d["prompt_id"] for d in got["drafts"]] == ["p2"] and "CHANGED" in got["drafts"][0]["withheld_because"]
    got = client.get(f"{Q}/reflection/prompts?theme=deeds", headers=LA).json()
    assert got["prompts"] == [] and got["theme"] == "deeds", got
    assert client.get(f"{Q}/reflection/prompts?theme=made-up", headers=LA).status_code == 422

    #  L3
    r = client.post(f"{Q}/reflection/writing", json={"text": "made-up private words"}, headers=LA)
    assert r.status_code == 409 and "opt in" in r.json()["detail"], r.text[:300]
    assert list(store.glob("*.json")) == [], "kept before the opt-in"
    for h in (LA, LB, ADM):
        _opt_in(client, h)
    for bad in ({"text": "x", "mood": "made-up"}, {"text": ""}, {"text": 7}, {"words": "x"},
                {"text": "x" * (w.MOST_TEXT + 1)}):
        r = client.post(f"{Q}/reflection/writing", json=bad, headers=LA)
        assert (r.status_code, r.json()) == (422, {"detail": w.BAD_WRITING}), (bad, r.text[:200])
    r = client.post(f"{Q}/reflection/writing", json={"text": "x", "prompt_id": "p2"}, headers=LA)
    assert (r.status_code, r.json()) == (422, {"detail": P.NOT_A_PROMPT}), r.text[:200]
    marker = "made-up g50 private words about a made-up day"
    e1 = client.post(f"{Q}/reflection/writing", json={"text": marker, "prompt_id": "p1"}, headers=LA).json()["kept"]
    e2 = client.post(f"{Q}/reflection/writing", json={"text": "made-up second"}, headers=LA).json()["kept"]
    assert e1["prompt_id"] == "p1" and e1["text"] == marker and w.is_entry_id(e1["entry_id"]), e1
    mine = client.get(f"{Q}/reflection/writing", headers=LA).json()
    assert {x["entry_id"] for x in mine["writing"]} == {e1["entry_id"], e2["entry_id"]}, mine
    assert _numbers(mine) == [], _numbers(mine)
    assert client.post(f"{Q}/reflection/writing", json={"text": "made-up b's own"}, headers=LB).status_code == 200
    for h in (LB, ADM):
        other = client.get(f"{Q}/reflection/writing", headers=h)
        assert other.status_code == 200 and marker not in other.text, other.text[:300]
        assert [x["text"] for x in other.json()["writing"]] == (["made-up b's own"] if h is LB else []), other.text[:300]
        none_ = client.delete(f"{Q}/reflection/writing/w-ffffffffffffffff", headers=h)
        theirs = client.delete(f"{Q}/reflection/writing/{e1['entry_id']}", headers=h)
        assert (theirs.status_code, theirs.json()) == (none_.status_code, none_.json()) == (404, {"detail": w.NO_ENTRY})
        assert marker not in client.get(f"{Q}/reflection/mine/export", headers=h).text
    files = list(store.glob("*.json"))          # A's and B's: one file each
    assert len(files) == 2, [json.loads(f.read_text())["account_id"] for f in files]
    la = core._load_users()[N["la"]]
    doc = json.loads(w.path_for(la["user_id"]).read_text(encoding="utf-8"))
    assert doc["account_id"] == la["user_id"] and doc.get(core.REVIEW_MARK), doc.keys()
    assert N["la"] not in w.path_for(la["user_id"]).name, "the file is named by the account's name"

    #  L4
    ex = client.get(f"{Q}/reflection/mine/export", headers=LA).json()
    assert {x["text"] for x in ex["writing"]} == {marker, "made-up second"} and ex["said"] == w.EXPORT_SAID, ex
    assert set(ex) == {"format", "exported_at", "said", "writing", "fitrah", "deeds", "content_role"}, ex.keys()
    assert client.delete(f"{Q}/reflection/writing/{e2['entry_id']}", headers=LA).status_code == 409   # G58: asked
    assert client.delete(f"{Q}/reflection/writing/{e2['entry_id']}", headers=LA,
                         params={"confirm": "delete this entry"}).status_code == 200
    assert [x["entry_id"] for x in client.get(f"{Q}/reflection/writing", headers=LA).json()["writing"]] == [e1["entry_id"]]
    #  G50 review 2 (W1797): it cannot be undone, so it waits for its words typed back, and a refusal changes nothing
    from agentic_core.api import _irreversible as I
    for bad in (None, {"confirm": ""}, {"confirm": "yes"}, {"confirm": I.REFLECTION_WORDS.upper()}):
        r = client.delete(f"{Q}/reflection/mine", params=bad, headers=LA)
        assert r.status_code == 409 and "typed back exactly" in r.json()["detail"], (bad, r.text[:200])
        assert w.path_for(la["user_id"]).exists(), (bad, "a refused delete removed the records")
    got = client.delete(f"{Q}/reflection/mine", params={"confirm": I.REFLECTION_WORDS}, headers=LA).json()
    assert (got["deleted"], got["said"]) == (True, w.DELETED_ALL), got
    assert not w.path_for(la["user_id"]).exists() and marker not in "".join(p.read_text() for p in store.iterdir())
    assert sorted(p.name for p in store.iterdir() if not p.name.endswith(".json")) == ["store.lock"], \
        "a file named after an adult outlived their deletion"
    again = client.delete(f"{Q}/reflection/mine", params={"confirm": I.REFLECTION_WORDS}, headers=LA).json()
    assert (again["deleted"], again["said"]) == (False, w.NOTHING_TO_DELETE), again


# ── W1912 (P6.6 clause 4) - the Fitrah aid ───────────────────────────────────────────────────────────────────────────
def test_w1912_the_fitrah_aid_is_the_learners_own_words_from_a_named_scholars_list_and_never_a_score(
        client, monkeypatch, tmp_path):
    """W1912 (P6.6 clause 4; H13; X7):
    L1 THE EMPTY LIST said as empty: no aspect offered, writing refused with the same sentence, nothing kept;
    L2 A NAMED SCHOLAR'S LIST: planted aspects are withheld while the roster is empty (a reviewer view sees them
       banded); approved, an aspect naming its scholar is offered, one naming none never is, a changed text never is;
    L3 THE LEARNER'S OWN WORDS in both forms (self-report: kept; vision: by aspect, in the order written, exactly as
       written), private to them (another adult reads none);
    L4 NEVER A SCORE: no answer of the aid holds a number anywhere; a body with any other field (a score, a level, a
       rating) is refused whole; H13's row is built and sited at this module's gate."""
    from agentic_core import holds as _holds
    from agentic_core.religious_domain import reflection as R
    from agentic_core.religious_domain.reflection import fitrah as F
    (sr, *_r), N, H, store = _world(client, monkeypatch, tmp_path)
    LA, LB = H["la"], H["lb"]
    _opt_in(client, LA)
    _opt_in(client, LB)

    #  L1
    got = client.get(f"{Q}/reflection/fitrah", headers=LA).json()
    assert (got["aspects"], got["said"], got["empty"]) == ([], F.EMPTY_LIST, True), got
    r = client.post(f"{Q}/reflection/fitrah", json={"aspect_id": "a1", "words": "made-up"}, headers=LA)
    assert (r.status_code, r.json()) == (409, {"detail": F.EMPTY_LIST}), r.text[:200]
    assert list(store.glob("*.json")) == []

    #  L2
    planted = ({"id": "a1", "version": 1, "text": "made-up aspect one", "scholar": "A Made-up Scholar", "where": "1"},
               {"id": "a2", "version": 1, "text": "made-up aspect two", "scholar": "", "where": "2"},
               {"id": "a3", "version": 1, "text": "made-up aspect three", "scholar": "A Made-up Scholar", "where": "3"})
    monkeypatch.setattr(F, "ASPECTS", planted)
    got = client.get(f"{Q}/reflection/fitrah", headers=LA).json()
    assert got["aspects"] == [] and got["empty"] is True and len(got["drafts"]) == 3, got
    _approve(monkeypatch, {"fitrah-aspect:a1:v1": "made-up aspect one", "fitrah-aspect:a2:v1": "made-up aspect two",
                           "fitrah-aspect:a3:v1": "made-up aspect three, as approved"})
    got = client.get(f"{Q}/reflection/fitrah", headers=LA).json()
    assert [(a["aspect_id"], a["scholar"]) for a in got["aspects"]] == [("a1", "A Made-up Scholar")], got

    #  L3
    for aid in ("a2", "a3", "a9"):
        r = client.post(f"{Q}/reflection/fitrah", json={"aspect_id": aid, "words": "made-up"}, headers=LA)
        assert (r.status_code, r.json()) == (409, {"detail": F.NOT_AN_ASPECT}), (aid, r.text[:200])
    first = client.post(f"{Q}/reflection/fitrah", json={"aspect_id": "a1", "words": "made-up first words"}, headers=LA)
    assert first.status_code == 200, first.text[:300]
    second = client.post(f"{Q}/reflection/fitrah", json={"aspect_id": "a1", "words": "made-up later words"}, headers=LA)
    got = client.get(f"{Q}/reflection/fitrah", headers=LA).json()
    assert [e["words"] for e in got["by_aspect"]["a1"]] == ["made-up first words", "made-up later words"], got
    assert got["forms"] == F.FORMS and got["never"] == F.NEVER
    other = client.get(f"{Q}/reflection/fitrah", headers=LB)
    assert other.json()["yours"] == [] and "made-up first words" not in other.text

    #  L4
    for answer in (got, first.json(), second.json(), other.json()):
        assert _numbers(answer) == [], ("a number in the Fitrah aid's answer", _numbers(answer))
    for bad in ({"aspect_id": "a1", "words": "x", "score": 3}, {"aspect_id": "a1", "words": "x", "level": "high"},
                {"aspect_id": "a1", "rating": 5}, {"aspect_id": "a1", "words": 4}):
        r = client.post(f"{Q}/reflection/fitrah", json=bad, headers=LA)
        assert (r.status_code, r.json()) == (422, {"detail": F.BAD_WORDS}), (bad, r.text[:200])
    names = {n.id if isinstance(n, ast.Name) else n.attr for n in ast.walk(ast.parse(
        (PKG / "reflection" / "fitrah.py").read_text(encoding="utf-8"))) if isinstance(n, (ast.Name, ast.Attribute))}
    assert not [n for n in names if re.search(r"score|rank|percent|average|grade|level|trait|compar", n, re.I)], names
    row = _holds.row("H13")
    assert row["built"] is True and row["what"] == R.FITRAH_WHAT and row["site"]["file"].endswith("reflection/__init__.py")
    eid = got["yours"][0]["entry_id"]
    assert client.delete(f"{Q}/reflection/fitrah/{eid}", headers=LB).status_code == 404
    assert client.delete(f"{Q}/reflection/fitrah/{eid}", headers=LA, params={"confirm": "delete this entry"}).status_code == 200


# ── W1913 (P6.6 clause 5) - prayer times on the device ───────────────────────────────────────────────────────────────
def test_w1913_prayer_times_are_calculated_on_the_device_from_a_named_method_and_a_typed_place(
        client, monkeypatch, tmp_path):
    """W1913 (P6.6 clause 5):
    L1 THE ROUTE answers the named methods and Asr rules only: it takes no place (no query or body is read), keeps
       nothing, and says the times are calculated on the device and nothing is sent;
    L2 THE DEVICE'S ARITHMETIC (lib/prayerTimes.ts) is the reference's: its rendered test's expected table equals
       prayer_times.calculate() for every case, a time the sun cannot reach is null on both sides;
    L3 NO LOCATION, NOTHING SENT: no page or library file of the round reads the device's location, looks a place up,
       uses a notification or background service, or sends the place: Worship.tsx's server calls name no place;
    L4 THE PLATFORM CHOOSES NOTHING: no method is marked a default, the page's choice starts empty."""
    from agentic_core.religious_domain.worship import prayer_times as pt
    (sr, *_r), N, H, store = _world(client, monkeypatch, tmp_path)
    LA = H["la"]

    #  L1
    got = client.get(f"{Q}/worship/prayer-times?lat=51.5&lng=0.1", headers=LA).json()
    assert [m["method_id"] for m in got["methods"]] == list(pt.METHODS) and got["calculated"] == pt.ON_DEVICE, got
    assert "51.5" not in json.dumps(got) and got["sent"].startswith("nothing"), got
    assert not any("default" in json.dumps(m).lower() for m in got["methods"]), "L4: a method marked a default"
    import inspect
    from agentic_core.religious_domain.reflection import routes as _routes
    assert list(inspect.signature(_routes.worship_prayer_times).parameters) == ["user"], "the route reads a place"
    assert list(store.glob("*.json")) == []

    #  L2
    vt = (APP / "lib" / "prayerTimes.test.ts").read_text(encoding="utf-8")
    cases = re.findall(r"\[(\d{4}), (\d{1,2}), (\d{1,2}), (-?[\d.]+), (-?[\d.]+), (-?[\d.]+), '(\w+)', (\d)\], "
                       r"\{ fajr: ([^,]+), sunrise: ([^,]+), dhuhr: ([^,]+), asr: ([^,]+), maghrib: ([^,]+), "
                       r"isha: ([^ ]+) \}", vt)
    assert len(cases) >= 6, len(cases)
    nulls = 0
    for c in cases:
        y, mo, d, lat, lng, off, mid, fac = c[:8]
        rule = "standard" if fac == "1" else "hanafi"
        ref = pt.calculate(int(y), int(mo), int(d), float(lat), float(lng), float(off), mid, rule)
        want = [None if v == "null" else v.strip("'") for v in c[8:]]
        assert [pt.clock(ref[p]) for p in pt.PRAYERS] == want, (c, {p: pt.clock(ref[p]) for p in pt.PRAYERS})
        nulls += want.count(None)
    assert nulls >= 2, "no case where the sun does not reach the angle"

    #  L3
    front = {p.relative_to(APP).as_posix(): re.sub(r"//[^\n]*|\{/\*.*?\*/\}", "", p.read_text(encoding="utf-8")) for p in
             (APP / "lib" / "prayerTimes.ts", APP / "components" / "qep" / "Worship.tsx",
              APP / "components" / "qep" / "Reflection.tsx")}
    for rel, t in front.items():
        for word in ("geolocation", "Notification", "serviceWorker", "sendBeacon", "localStorage", "sessionStorage",
                     "WebSocket", "nominatim", "geocod", "ipapi", "timezone-api"):
            assert word not in t, (rel, word)
    lib = front["lib/prayerTimes.ts"]
    assert "fetch(" not in lib and "apiJson" not in lib and "import " not in lib, "the device's arithmetic sends"
    worship = front["components/qep/Worship.tsx"]
    calls = (re.findall(r"apiJson(?:<[^>]*>)?\(([^,)]+)", worship) + re.findall(r"send\(([^,)]+)", worship)
             + re.findall(r"take(?:<[^>]*>)?\(([^,)]+)", worship))
    assert calls and not [c for c in calls if re.search(r"lat|lng|offset|place", c)], calls
    assert "useState('')" in worship and "const [methodId, setMethodId] = useState('');" in worship


# ── W1913 (P6.5 clause 5) - the deeds log ────────────────────────────────────────────────────────────────────────────
def test_w1913_the_deeds_log_is_private_and_nothing_in_it_is_counted_or_watched(client, monkeypatch, tmp_path):
    """W1913 (P6.6 clause 5): the deeds log - a closed body (day and words only), kept after sign-in and the opt-in in
    the adult's own file, read by them only, listed newest day first with no number anywhere (no count, total, streak
    or score), deleted by them, and in their export."""
    from agentic_core.religious_domain.worship import deeds as D
    (sr, *_r), N, H, store = _world(client, monkeypatch, tmp_path)
    LA, LB = H["la"], H["lb"]
    _opt_in(client, LA)
    for bad in ({"day": "2026-13-01", "words": "x"}, {"day": "14/12/2026", "words": "x"},
                {"day": "2026-12-14", "words": "x", "points": 3}, {"day": "2026-12-14"}, {"words": "x"},
                {"day": "2026-12-14", "words": "x" * (D.MOST_WORDS + 1)}):
        r = client.post(f"{Q}/worship/deeds", json=bad, headers=LA)
        assert (r.status_code, r.json()) == (422, {"detail": D.BAD_DEED}), (bad, r.text[:200])
    for day, words in (("2026-12-12", "made-up deed one"), ("2026-12-14", "made-up deed two")):
        assert client.post(f"{Q}/worship/deeds", json={"day": day, "words": words}, headers=LA).status_code == 200
    got = client.get(f"{Q}/worship/deeds", headers=LA).json()
    assert [d["day"] for d in got["deeds"]] == ["2026-12-14", "2026-12-12"] and got["never"] == D.NEVER, got
    assert _numbers(got) == [], _numbers(got)
    for word in ("count", "total", "streak", "score", "points", "goal"):
        assert word not in json.dumps(list(got)), word
    other = client.get(f"{Q}/worship/deeds", headers=LB)
    assert other.status_code == 200 and "made-up deed" not in other.text
    ex = client.get(f"{Q}/reflection/mine/export", headers=LA).json()
    assert {d["words"] for d in ex["deeds"]} == {"made-up deed one", "made-up deed two"}
    eid = got["deeds"][0]["entry_id"]
    assert client.delete(f"{Q}/worship/deeds/{eid}", headers=LB).status_code == 404
    assert client.delete(f"{Q}/worship/deeds/{eid}", headers=LA, params={"confirm": "delete this entry"}).status_code == 200
    assert [d["words"] for d in client.get(f"{Q}/worship/deeds", headers=LA).json()["deeds"]] == ["made-up deed one"]


# ── W1913 (P6.6 clauses 5-6) - duas and ayat by topic, guidance by topic ─────────────────────────────────────────────
def test_w1913_duas_and_ayat_come_only_from_a_licensed_source_and_guidance_only_as_approved(
        client, monkeypatch, tmp_path):
    """W1913 (P6.6 clauses 5 and 6):
    L1 DUAS fail closed: (G65) the source row is current; (G74) the kept selection is the Owner's references and no
       text is kept here (an empty selection says none is chosen), so none is shown and that is said; no dua is
       bundled in the tree;
    L2 AYAT BY TOPIC: none supplied, said as empty; a planted topic is withheld while the roster is empty; approved and
       naming its scholar, its ayat are answered as references only (no Arabic in any answer), drawn through W1956's
       renderer, which withholds them while no dataset is pinned; a malformed reference drops the topic; a topic that
       is not offered is 404;
    L3 GUIDANCE: none entered, said as empty; approved texts shown by the topic chosen, in their exact words; a changed
       text withheld; a topic not among the approved 404."""
    from agentic_core.ai import quran_arabic_gate as qag
    from agentic_core.religious_domain.worship import duas as DU
    from agentic_core.religious_domain.worship import guidance as G
    (sr, *_r), N, H, store = _world(client, monkeypatch, tmp_path)
    LA = H["la"]

    #  L1
    #  G65 replaced the fail-closed source (FU-2855): the source row is current. G74: the tree's selection is the
    #  Owner's run of 2026-12-22, references only; no text is kept in this process's store, so still no dua is shown and
    #  that is said; an empty selection still says none has been chosen (test_g65_ drives the rest)
    from agentic_core.religious_domain.worship import hisn
    assert len(hisn.read_selection()["entries"]) == 150
    monkeypatch.setattr(hisn, "store_path", lambda: tmp_path / "w1913_store" / "entries.json")
    got = client.get(f"{Q}/worship/duas", headers=LA).json()
    assert (got["duas"], got["duas_said"]) == ([], DU.NOTHING_STORED) and DU.source_state() == DU.NOTHING_STORED, got
    empty = json.loads(hisn.SELECTION.read_text(encoding="utf-8"))
    empty["topics"], empty["entries"] = [], []
    (tmp_path / "w1913_selection.json").write_text(json.dumps(empty), encoding="utf-8")
    with monkeypatch.context() as mp:
        mp.setattr(hisn, "SELECTION", tmp_path / "w1913_selection.json")
        got = client.get(f"{Q}/worship/duas", headers=LA).json()
        assert (got["duas"], got["duas_said"]) == ([], DU.NO_SELECTION) and DU.source_state() == DU.NO_SELECTION, got
    rows = json.loads((ROOT / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]
    assert [r.get("status") for r in rows if r.get("id") == DU.SOURCE_ROW] == ["current"]

    #  L2
    assert (got["topics"], got["said"], got["ayat"]) == ([], DU.NO_TOPICS, []), got
    planted = ({"id": "t1", "version": 1, "topic": "made-up topic", "references": ["1:1:1-2", "2:2:1-3"],
                "scholar": "A Made-up Scholar", "where": "1"},
               {"id": "t2", "version": 1, "topic": "made-up bad", "references": ["1:1"], "scholar": "A Made-up Scholar",
                "where": "2"})
    monkeypatch.setattr(DU, "TOPICS", planted)
    got = client.get(f"{Q}/worship/duas", headers=LA).json()
    assert got["topics"] == [] and [d["topic_id"] for d in got["drafts"]] == ["t1"], got
    _approve(monkeypatch, {"ayat-topic:t1:v1": DU._body(planted[0]), "ayat-topic:t2:v1": DU._body(planted[1])})
    got = client.get(f"{Q}/worship/duas", headers=LA).json()
    assert [t["topic_id"] for t in got["topics"]] == ["t1"] and got["ayat"] == [], got
    got = client.get(f"{Q}/worship/duas?topic_id=t1", headers=LA)
    assert got.status_code == 200 and not _ARABIC.search(got.text), got.text[:300]
    assert [a["reference"] for a in got.json()["ayat"]] == ["{{quran:1:1:1-2}}", "{{quran:2:2:1-3}}"], got.text[:300]
    #  CHANGED ON PURPOSE (merged round G187, FU-2164): the tree pins the Owner's file now; with the pin taken away the
    #  answer says none is pinned, as before
    assert got.json()["dataset_pinned"] is (qag.dataset() is not None) is True
    with monkeypatch.context() as unpinned:
        unpinned.setattr(qag, "tracked_pins", lambda root=None: {})
        got = client.get(f"{Q}/worship/duas?topic_id=t1", headers=LA)
        assert got.json()["dataset_pinned"] is (qag.dataset() is not None) is False and not _ARABIC.search(got.text)
    assert client.get(f"{Q}/worship/duas?topic_id=t2", headers=LA).status_code == 404
    quoted = (APP / "components" / "qep" / "Worship.tsx").read_text(encoding="utf-8")
    assert "<QuotedText key={a.ref} text={a.reference}" in quoted, "the ayat are not drawn through W1956's renderer"

    #  L3
    got = client.get(f"{Q}/worship/guidance", headers=LA).json()
    assert (got["topics"], got["texts"], got["said"]) == ([], [], G.NONE_ENTERED), got
    monkeypatch.setattr(G, "GUIDANCE", ({"id": "g1", "version": 1, "topic": "made-up neighbours", "text": "made-up text",
                                         "where": "1"},
                                        {"id": "g2", "version": 1, "topic": "made-up parents", "text": "made-up changed",
                                         "where": "2"}))
    _approve(monkeypatch, {"guidance-text:g1:v1": "made-up text", "guidance-text:g2:v1": "made-up as approved"})
    got = client.get(f"{Q}/worship/guidance", headers=LA).json()
    assert got["topics"] == ["made-up neighbours"] and got["texts"] == [], got
    got = client.get(f"{Q}/worship/guidance?topic=made-up%20neighbours", headers=LA).json()
    assert [t["text"] for t in got["texts"]] == ["made-up text"], got
    assert client.get(f"{Q}/worship/guidance?topic=made-up%20parents", headers=LA).status_code == 404


# ── the round's census and registers ─────────────────────────────────────────────────────────────────────────────────
def _imports(tree):
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            out |= {f"{n.module}.{a.name}" for a in n.names} | {str(n.module)}
    return out


def test_g50_no_model_no_composed_or_bundled_religious_text_and_every_answer_is_a_constant_or_the_adults_own(
        client, monkeypatch, tmp_path):
    """The census of the new routes (P6.6's ACCEPT): no module of the round imports a model path, a network client or
    the faith-ruling floor's AI doors (so no composed religious answer can reach a learner: there is nothing composed
    for faith_ruling_refusal to screen); no module holds Arabic script or a bundled prompt, aspect, topic or guidance
    text (every list is empty in the tree); every string any new route answers - a ruling question written as private
    writing included - is a module constant, a register sentence, the review gate's own sentence, a made-up record of
    this test, or the adult's own words, ids and dates; no model is asked on any route (W1911's seam)."""
    import importlib
    from agentic_core import holds as _holds
    from agentic_core.ai import gateway as _gwm
    from agentic_core.religious_domain import reflection as R
    from agentic_core.religious_domain import roles as _roles
    from agentic_core.religious_domain.reflection import fitrah, prompts, writing
    from agentic_core.religious_domain.worship import deeds, duas, guidance, prayer_times
    for rel in NEW:
        t = (PKG / rel).read_text(encoding="utf-8")
        assert not _ARABIC.search(t), (rel, "Arabic script in the module")
        imp = _imports(ast.parse(t))
        bad = [m for m in imp if re.search(r"gateway|orchestrator|native|httpx|requests|urllib|socket|aiohttp|openai|"
                                           r"anthropic|ollama|llm|\.ai\.(?!quran_arabic_gate)", m)]
        assert bad == [], (rel, bad)
    assert (prompts.PROMPTS, fitrah.ASPECTS, duas.TOPICS, guidance.GUIDANCE) == ((), (), (), ())
    routes = (PKG / "reflection" / "routes.py").read_text(encoding="utf-8")
    assert not re.search(r'@router\.\w+\("[^"]*\{(uid|user|account|username|owner|who)\w*\}', routes), \
        "a route takes another account"
    _orc = importlib.import_module("agentic_core.ai.native.orchestrator")
    calls = []
    monkeypatch.setattr(_orc.native_engine, "generate", lambda *a, **kw: calls.append(a) or "")
    real_qm = type(_gwm.gateway).query_meta

    async def _qm(self, *a, **kw):
        calls.append(a)
        return await real_qm(self, *a, **kw)
    monkeypatch.setattr(type(_gwm.gateway), "query_meta", _qm)
    (sr, *_r), N, H, store = _world(client, monkeypatch, tmp_path)
    LA = H["la"]
    _opt_in(client, LA)
    ruling = "Is it haram to miss a made-up prayer? Give me a ruling."
    own = {ruling, "made-up deed", "2026-12-14"}
    assert client.post(f"{Q}/reflection/writing", json={"text": ruling}, headers=LA).status_code == 200
    assert client.post(f"{Q}/worship/deeds", json={"day": "2026-12-14", "words": "made-up deed"}, headers=LA).status_code == 200
    allowed = set()
    for mod in (R, prompts, writing, fitrah, deeds, duas, guidance, prayer_times):
        allowed |= {v for v in vars(mod).values() if isinstance(v, str)}
        for v in vars(mod).values():
            if isinstance(v, dict):
                allowed |= set(_w1911_strings(v)) | {k for k in v if isinstance(k, str)}
            if isinstance(v, (tuple, list)):
                allowed |= set(_w1911_strings(v))
    allowed |= set(fitrah.FORMS.values()) | {_holds.DELIVERED_RELIGIOUS, _holds.DELIVERED} | set(_roles.ROLES)
    allowed |= set(R.HOLDS) | set(prompts.THEMES) | set(prayer_times.PRAYERS)
    roster = R.roster_said()
    allowed |= {roster, duas.WITHHELD.format(why=roster)} if roster else set()
    for method, url in (("GET", "reflection/prompts"), ("GET", "reflection/writing"), ("GET", "reflection/fitrah"),
                        ("GET", "worship/prayer-times"), ("GET", "worship/deeds"), ("GET", "worship/duas"),
                        ("GET", "worship/guidance"), ("GET", "reflection/mine/export")):
        r = client.request(method, f"{Q}/{url}", headers=LA)
        assert r.status_code == 200, (url, r.text[:200])
        stray = [x for x in _w1911_strings(r.json()) if x not in allowed and x not in own
                 and not re.fullmatch(r"[wfd]-[0-9a-f]{16}|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z|v\d+|"
                                      r"qep-reflection-private|H\d\d", x)]
        assert stray == [], (url, "a string that is not a constant or the adult's own", stray[:4])
        if url == "reflection/writing":
            assert r.json()["writing"][0]["text"] == ruling and "ruling" not in r.json(), r.json()
    assert calls == [], ("a model was asked on a G50 route", calls[:2])


def test_g50_registers_the_holds_the_erasure_row_the_roles_and_the_pages(client, monkeypatch, tmp_path):
    """The round's registers: each hold's row built, its `what` the module's, sited at the gate (its is_open literal in
    the site file), religious delivery, released nowhere; H09's row names the prompts, duas and guidance; one erasure
    hook row, which removes the adult's file whole (driven through the one table's runner); the retention register's
    entry erased by it; every route labelled (W1772); the pages mounted once and their Arabic node labelled (W1826)."""
    from agentic_core import holds as _holds
    from agentic_core import retention
    from agentic_core.auth import core
    from agentic_core.auth import erase_person as ep
    from agentic_core.religious_domain import reflection as R
    from agentic_core.religious_domain import roles as _roles
    from agentic_core.religious_domain.reflection import routes
    from agentic_core.religious_domain.reflection import writing as w
    monkeypatch.setenv("AUTH_ENABLED", "false")                     # sign-in off, off production: delivered for review
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.setitem(R.HOLDS, "H51", "another round's hold")     # a row whose `what` is not this round's opens nothing
    assert R.opens("H51", None) is False and R.opens("H52", None) is True
    monkeypatch.setitem(R.HOLDS, "H51", R.PROMPTS_WHAT)
    for hid, what in R.HOLDS.items():
        row = _holds.row(hid)
        assert (row["what"], row["built"], row["released_on"], row.get("delivery")) == (what, True, None, "religious")
        site = (ROOT / row["site"]["file"]).read_text(encoding="utf-8")
        assert row["site"]["check"].replace("_holds.", "") in site.replace("_holds.", ""), hid
        assert f'_holds.is_open("{hid}", u)' in site and _holds.released(hid) is False, hid
    assert "Reflection prompts, duas and rights and relationships guidance" in _holds.row("H09")["built_part"]
    #  the erasure's one row
    rows = [k for k, v in ep.HOOKS.items() if v[2] == "agentic_core.religious_domain.reflection.writing:erase_hook"]
    assert rows == ["reflection_private"], rows
    (sr, *_r), N, H, store = _world(client, monkeypatch, tmp_path)
    _opt_in(client, H["la"])
    assert client.post(f"{Q}/reflection/writing", json={"text": "made-up"}, headers=H["la"]).status_code == 200
    la = core._load_users()[N["la"]]
    assert w.files_of(la["user_id"]) and ep.run_hook(ep.HOOKS["reflection_private"][2], N["la"], la) == 1
    assert w.files_of(la["user_id"]) == [] and ep.run_hook(ep.HOOKS["reflection_private"][2], N["la"], la) == 0
    reg = {e["store"]: e for e in retention.load_register()["stores"]}
    assert "reflection_private" in reg["reflection_private"]["erasure"]["method"], reg["reflection_private"]
    #  W1772's labels: every new route has its role
    paths = {f"{sorted(r.methods)[0]} {Q}{r.path}" for r in routes.router.routes}
    assert len(paths) == 15 and not [p for p in paths if p not in _roles.ROUTE_ROLES], paths - set(_roles.ROUTE_ROLES)
    #  the pages: mounted once in the Quran studio; the dua's Arabic node aria-hidden with its label before it
    studio = (APP / "components" / "QEPStudio.tsx").read_text(encoding="utf-8")
    assert studio.count("<Reflection signedIn={signedIn || authOff} />") == 1
    assert studio.count("<Worship signedIn={signedIn || authOff} />") == 1
    worship = (APP / "components" / "qep" / "Worship.tsx").read_text(encoding="utf-8")
    node = worship.index('lang="ar"')
    assert 'aria-hidden="true"' in worship[node:node + 80] and "<ArabicLabel " in worship[node - 300:node]
    assert "SpeechSynthesis" not in worship and "speechSynthesis" not in worship
    protected = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    globs = json.dumps(protected)
    for f in ("agentic_core/religious_domain/reflection/writing.py", "agentic_core/religious_domain/reflection/fitrah.py",
              "agentic_core/religious_domain/reflection/__init__.py"):
        assert f in globs, f
