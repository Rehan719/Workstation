"""merged round G186 (FU-3516, P16.21 clause 4) - WHAT AN ERASURE REACHES IS IN THE PERSON'S OWN FILE, or is one of the
safety, security and administration records the Owner let it leave out, each named with why and how to ask; and what an
erasure cannot reach is said in its own record and in the file. Every person is made up."""
from __future__ import annotations

import base64
import hashlib
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests.test_g159_bundle import _held, _person, _put, _whole, biz  # noqa: E402,F401


def _tables(erasers=None, hooks=None):
    """What is wrong between the erasure's own table and the bundle's rules, said; [] when nothing is."""
    from agentic_core import retention as R
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B
    erased = set(R.ERASERS if erasers is None else erasers) | set(EP.HOOKS if hooks is None else hooks)
    carried, left = set(B.ERASED_AND_CARRIED), {s for *_said, stores in B.THE_EXCEPTION for s in stores}
    rules = {r[0] for r in B.PERSON_STORES} | {r[0] for r in B.PERSON_PARTS} | set(B.PERSON_READ)
    return ([f"{k}: the erasure takes it, and the person's file neither carries it nor says why not" for k in sorted(erased - carried - left)]
            + [f"{k}: said twice" for k in sorted(carried & left)] + [f"{k}: no eraser" for k in sorted((carried | left) - erased)]
            + [f"{k}: no rule reads {p}" for k, ps in B.ERASED_AND_CARRIED.items() for p in ps if p not in rules]
            + [f"{k}: not one of the three kinds" for k, *_rest in B.THE_EXCEPTION if k not in ("safety", "security", "administration")])


def test_g186_the_erasures_own_table_and_the_files_rules_say_the_same(monkeypatch):
    from agentic_core import retention as R
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import bundle as B
    assert _tables() == []
    #  two rows take nothing of a person's that is not elsewhere: said here, so a third is a decision
    assert [k for k, v in B.ERASED_AND_CARRIED.items() if not v] == ["pricing_terms_kept.json", "migration_bundles"]
    #  a store added tomorrow to either half of the erasure's table is red until it is in one of the two
    assert _tables(erasers={**R.ERASERS, "tomorrow.json": 1}) and _tables(hooks={**EP.HOOKS, "tomorrow": 1})
    #  a rule taken away is red for the store it read
    monkeypatch.setattr(B, "PERSON_PARTS", tuple(r for r in B.PERSON_PARTS if r[0] != "people/seats.json"))
    assert _tables() == ["people/seats.json: no rule reads people/seats.json"]


def test_g186_the_file_names_each_exception_with_why_and_how_to_ask_and_the_same_to_everybody(biz):  # noqa: F811
    from agentic_core.api.migrations import OMITTED_ROWS_MOST, _omitted_header
    from agentic_core.migration import bundle as B
    _z, man = _person(biz)
    said = {o["path"]: o["why"] for o in man["omitted"]}
    for kind, what, why, _stores in B.THE_EXCEPTION:
        assert said[f"{kind}: {what}"] == f"{kind} records: {why}. {B.ASK}"
    assert all(len(w) <= 300 for w in said.values()) and all(len(p) <= 200 for p in said)
    assert "a score still held" in " ".join(said) and "the answer composed" in " ".join(said)     # two safety records by field
    assert len(said) <= OMITTED_ROWS_MOST, "the page cuts the list"
    assert len(_omitted_header(man["omitted"])) < 14_000, "a proxy may take 16 KB of headers and no more"
    assert "nobody's name" in B.UNOWNED_SAID and "Owner's to set" in B.UNOWNED_SAID and B.UNOWNED_SAID in said.values()


def test_g186_a_person_takes_what_they_sent_and_what_was_streamed_to_them(biz):  # noqa: F811
    """Their uploads' and shared recordings' bytes, and their AG-UI runs; never another's, and never a file that would carry
    a key; restored beside the records."""
    from agentic_core.interop.agui import log
    from agentic_core.migration import bundle as B, restore as RS
    me, b, data = biz["rep"], biz["who"]["b"], biz["data"]
    raw = {"mine": b"MY-BYTES" + bytes(range(256)) * 900 + b"\0" * 400_000, "theirs": b"THEIR-BYTES", "key": b"k = sk-ant-" + b"a1B2" * 12}
    _put(data, "ingestion_registry.json", [
        {"file_id": f"f-{k}", "filename": f"{k}.bin", "stored_name": f"{k}.bin", "owner_id": (b if k == "theirs" else me)["username"]}
        for k in raw] + [{"file_id": "f-up", "filename": "up", "stored_name": "../users.json", "owner_id": me["username"]}])
    (data / "uploads").mkdir()
    for k, v in raw.items():
        (data / "uploads" / f"{k}.bin").write_bytes(v)
    (data / "qep_circle_recordings").mkdir()
    shares = []
    for n, p in ((1, me), (2, b)):
        sid = f"s-{n:016x}"
        shares.append({"id": sid, "what": "recording", "learner": p["username"], "learner_id": p["user_id"], "kind": "audio/webm"})
        (data / "qep_circle_recordings" / f"{sid}.bin").write_bytes(f"VOICE-{n}".encode())
    _put(data, "qep_circle.json", {"shares": shares})
    for p, w in ((me, "MY-STREAM"), (b, "THEIR-STREAM")):
        d = data / "agui" / log.account_folder(p["user_id"])
        d.mkdir(parents=True)
        (d / "run-1.jsonl").write_text(json.dumps({"row": "ev", "event": {"type": "TEXT", "delta": w}}) + "\n", encoding="utf-8")
    z, man = _person(biz)
    rows = {}
    for r in _held(z)["own_parts"]:
        rows.setdefault(r["kept_in"], []).append(r["record"])
    assert [(r["name"], r["sha256"], base64.b64decode(r["base64"])) for r in rows["uploads/*"]] == [
        ("mine.bin", hashlib.sha256(raw["mine"]).hexdigest(), raw["mine"])]
    assert [base64.b64decode(r["base64"]) for r in rows["qep_circle_recordings/*"]] == [b"VOICE-1"]
    assert [r["rows"][0]["event"]["delta"] for r in rows["agui/*"]] == ["MY-STREAM"]
    assert [o["count"] for o in man["omitted"] if o["why"] == B.FILE_SECRET_SAID] == [1]
    assert "THEIR-STREAM" not in _whole(z)
    assert all(RS.restore(z, biz["tmp"] / "back", by=me)["round_trip"].values())
    assert "MY-STREAM" in (biz["tmp"] / "back" / "migration_bundle" / "own_parts.jsonl").read_text(encoding="utf-8")


def test_g186_a_childs_records_go_to_the_childs_own_guardian_as_the_page_shows_them_and_to_nobody_else(biz, monkeypatch):  # noqa: F811
    """The children's own rules decide, each asked (children_of, record_of, view): consent withdrawn or the hold closed gives
    the page's answer. A recording the child was promised, a code and a sitting's key are in nobody's file."""
    from agentic_core.auth import child_accounts as CA
    from agentic_core.migration import bundle as B
    me, b = biz["rep"], biz["who"]["b"]
    kid = {"username": "kid-one", "user_id": "kid-id-0001", "child": {
        "display_name": "KID-NAME", "age_band": "8-10", "guardian": me["username"], "consent": {"at": "2026-12-01T00:00:00Z"}}}

    def children_of(user):
        if user.get("user_id") != me["user_id"]:
            raise CA.NotChildMode("not a guardian")
        return [kid]
    monkeypatch.setattr(CA, "children_of", children_of)
    today = CA._now()[:10]
    CA.consent_path().parent.mkdir(parents=True, exist_ok=True)
    CA._write_store(CA.facts_path(), {"kid-id-0001": {
        "sittings": {"SITTING-KEY": {"start": CA._now(), "last": CA._now(), "via": "code", "day": today}},
        "portions": [{"surah": 3, "from_ayah": 5, "to_ayah": 7, "on": today}],
        "recordings": [{"verse": "3:5", "on": today, "file": "SECRET-FILE.wav"}]}})
    monkeypatch.setattr(CA, "_guardian_open", lambda user: None)

    def parts(p):
        return {r["kept_in"]: r["record"] for r in B.live_parts(p["user_id"])}
    mine = parts(me)
    assert mine["child_facts.json"] == json.loads(json.dumps(CA.view(me, "kid-one"))), "wider or narrower than the page"
    assert mine["child_consent.json"]["display_name"] == "KID-NAME"
    assert "SITTING-KEY" not in json.dumps(mine) and "SECRET-FILE" not in json.dumps(mine)
    assert set(parts(b)) == {"users.json"} and "password" not in json.dumps(parts(b))
    z, man = _person(biz)
    assert "KID-NAME" in _whole(z) and "SECRET-FILE" not in _whole(z)
    assert "KID-NAME" not in _whole(_person(biz, by=b, name="b.zip")[0])
    assert any("promised to the child only" in o["why"] for o in man["omitted"])

    def shut(user):
        raise CA.NotChildMode(CA.NOT_HELD_OPEN)
    monkeypatch.setattr(CA, "_guardian_open", shut)
    assert "child_facts.json" not in parts(me) and "child_consent.json" in parts(me)


def test_g186_a_treaty_draft_and_a_circles_teachers_words_and_a_typed_plan_are_their_writers(biz, monkeypatch):  # noqa: F811
    from agentic_core.api.v250 import treaties
    me, b = biz["rep"], biz["who"]["b"]
    monkeypatch.setattr(treaties, "DRAFTS", [
        {"id": f"tr-{p['username']}", "owner_id": p["username"], "owner_account_id": p["user_id"], "terms": w}
        for p, w in ((me, "MY-TERMS"), (b, "THEIR-TERMS"))])
    _put(biz["data"], "qep_circle.json", {"circles": [{"id": f"c-{i}", "educator": p["username"], "educator_id": p["user_id"]}
                                                      for i, p in ((1, me), (2, b))],
                                          "assignments": [{"circle": "c-1", "learner": b["username"], "learner_id": b["user_id"],
                                                           "instruction": "MY-INSTRUCTION", "passage": "1:1"},
                                                          {"circle": "c-2", "learner": "x", "instruction": "THEIR-INSTRUCTION"}],
                                          "shares": [{"circle": "c-1", "learner": b["username"], "learner_id": b["user_id"],
                                                      "note": "THEIR-NOTE-TO-ME"}]})
    _put(biz["data"], "commissions.json", {"bd_plans": {biz["vid"]: {
        me["user_id"]: {"figures": [{"note": "MY-GUESS"}]}, b["user_id"]: {"figures": [{"note": "THEIR-GUESS"}]}}}})
    text = _whole(_person(biz)[0])
    for w in ("MY-TERMS", "MY-INSTRUCTION", "MY-GUESS"):
        assert w in text, w
    assert "THEIR-" not in text and b["username"] not in text and b["user_id"] not in text


def test_g186_a_score_is_in_the_file_once_a_reviewer_released_it_and_not_before(biz):  # noqa: F811
    """care/hold.py's own rule: nobody is shown a held score, its asker included; a decline's note is the reviewer's to them."""
    me = biz["rep"]
    _put(biz["data"], "care/holds.json", [
        {"hold_id": f"h-{s}", "owner": me["username"], "owner_account_id": me["user_id"], "tool": "news2", "state": s,
         "score": {"total": f"SCORE-{s}"}, "note": f"NOTE-{s}"} for s in ("held", "released", "declined")])
    text = _whole(_person(biz)[0])
    assert [w for w in ("SCORE-held", "NOTE-held", "SCORE-released", "NOTE-released", "SCORE-declined", "NOTE-declined") if w in text] == [
        "SCORE-released", "NOTE-released", "NOTE-declined"] and "h-held" in text


def test_g186_a_judge_of_a_challenge_takes_their_place_in_it_and_none_of_its_words(biz):  # noqa: F811
    me, b = biz["rep"], biz["who"]["b"]
    _put(biz["data"], "org/vsb-00000000aa/challenges.json", {"challenges": [
        {"id": "ch-1", "created_by": b["user_id"], "title": "THEIR-TITLE", "words": "THEIR-WORDS", "state": "open",
         "created_at": "2026-12-02T00:00:00Z", "judges": [me["user_id"]]}]})
    z, _man = _person(biz)
    assert "THEIR-" not in _whole(z)
    assert [r["record"] for r in _held(z)["own_parts"] if r["kept_in"] == "org/*/challenges.json"] == [
        {"created_at": "2026-12-02T00:00:00Z", "state": "open"}]


def test_g186_an_erasure_says_in_its_own_record_what_it_could_not_reach(biz, monkeypatch, tmp_path):  # noqa: F811
    """Older prompts under nobody's name, or another's, may hold the person's words: the report and the journal's line say
    how many, that nothing ages them out until the Owner sets it, and never that all is erased."""
    import sqlite3
    from agentic_core import retention as R
    from agentic_core.ai import logger as L
    from agentic_core.auth import erase_person as EP
    db = tmp_path / "interactions.db"
    monkeypatch.setattr(L.interaction_logger, "db_path", str(db))
    L.interaction_logger._init_db() if hasattr(L.interaction_logger, "_init_db") else None
    con = sqlite3.connect(str(db))
    con.executemany("INSERT INTO logs (timestamp, agent, user_query, ai_response, owner_id, owner_basis) VALUES ('2026-01-01', 'a', 'q', 'r', ?, ?)",
                    [(None, None), (None, None), ("someone", None), ("someone", None), ("someone", None), ("someone", "the signed-in person")])
    con.commit()
    con.close()
    said = R._unowned_said()
    assert "2 row(s) of the interaction log" in said and "3 older row(s) under other names" in said
    assert "nothing ages them out" in said and R.NOT_DECIDED in said and "not all of this person's words are known to be erased" in said
    kept = []
    monkeypatch.setattr(EP, "_append", lambda row: kept.append(row) or row)
    EP.journal_erased("made-up", {"user_id": "made-up-id"}, {"done": [], "unowned": said, "not_reached": "and these stores"})
    assert kept[0]["not_reached"] == [said, "and these stores"]
