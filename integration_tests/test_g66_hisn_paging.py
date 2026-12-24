"""G66 (the fix of the Owner's laptop sitting of 2026-12-20, FU-2884): the list of Hisn al-Muslim's topics read in pages,
the published source's shapes taken exactly, and the Owner's terminal command that records the dated fetch-admission
decision egress.decided() reads.

Guards: the list in pages (test_g66_pages_), the shapes (test_g66_shapes_), the day's cap of the list (test_g66_cap_) and
the Owner's admission command (test_g66_admission_). NOTHING CONNECTS OUTWARD: the source is G65's stand-in on the
loopback (127.0.0.1) answering made-up placeholder words, or a stand-in for the gate itself; no real dua text, Arabic or
English, is in this file. The admission is never written to the tree: the command is driven against a tmp copy of the
register, through monkeypatched stand-ins for the terminal, the AI-session markers and the typed answer."""
from __future__ import annotations

import datetime
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g65_hisn_duas import (BOOKS, KEY, SOURCE_ORDER, TOPIC_INDEX, _gate, _StandIn, chapter_item,  # noqa: E402
                                empty_copy, entry_item, owners_selection)

PROVIDER = "retrieval_sunnah_hisn"


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(f"_g66_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _book(n, t, _ids=None, **over):
    """G67: a topic is a chapter of the one book (G65's stand-in shape), with fields overridden or (None) removed."""
    c = chapter_item(n, t)
    c.update(over)
    return {k: v for k, v in c.items() if v is not None}


def _selector_against(monkeypatch, tmp_path, pages):
    """The selector with the gate replaced by a stand-in answering the one book for the list of books, `pages` (page ->
    the answer) for the book's chapters, and a refusal for its entries: returns (the selector, the pages asked)."""
    from agentic_core.religious_domain.worship import hisn
    from agentic_core.science import egress
    sel = _mod("hisn_select")
    p = tmp_path / "g66_selection.json"
    p.write_text(empty_copy(), encoding="utf-8")          # G74: the selector writes only into an empty selection
    monkeypatch.setattr(hisn, "SELECTION", p)
    asked = []

    def fake(provider, operation, params, *, principal):
        assert provider == hisn.PROVIDER, provider
        if operation == "hisn_books":
            return {"ok": True, "json": BOOKS}
        if operation == "hisn_book_entries":
            return {"ok": False, "said": "made-up: the entries are not answered here"}
        assert operation == "hisn_topics" and params["book"] == 1, (operation, params)
        asked.append(params["page"])
        return {"ok": True, "json": pages(params["page"])}
    monkeypatch.setattr(egress, "fetch_source", fake)
    monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    return sel, asked, p


# ── the list in pages ────────────────────────────────────────────────────────────────────────────────────────────────
def test_g66_pages_the_list_is_read_in_pages_of_100_following_next_and_never_past_three(monkeypatch, tmp_path):
    """L1 the operating row asks limit 100 (the published source's cap) and a page from 1 to 3; the list of 132 topics
    (G67: the one book's chapters) is read as page 1 then page 2, each one request. L2 a "next" that is not the
    following page, a "next" that runs past 3 pages, a missing "next" or a wrong "total" refuses the run whole and writes
    nothing; a malformed "next" never loops (at most 3 pages are asked). L3 joined pages that miss or repeat a topic
    refuse whole, as before."""
    from agentic_core.science import egress
    owners_selection()                                   # G74: the tree holds the Owner's run, to its rules
    o = egress.operating_rows()[PROVIDER]["operations"]["hisn_topics"]
    assert (o["fixed"], o["query"], o["required"]) == ({"limit": "100"}, {"page": "int:1-3"}, ["page"])
    books = [_book(*t) for t in TOPIC_INDEX]

    def paged(page, nxt=None, total=132, data=None):
        part = books[(page - 1) * 100:page * 100] if data is None else data
        return {"data": part, "total": total, "limit": 100, "previous": page - 1 or None,
                "next": (page + 1 if page * 100 < 132 else None) if nxt is None else nxt}
    #  L1 - through a stand-in for the gate: the selector stops after the list (no entry is answered here)
    before = None
    for pages, want in (
            (lambda pg: paged(pg, nxt=7), [1]),                                    # a next that skips
            (lambda pg: paged(pg, nxt=pg + 1, data=books[:10]), [1, 2, 3]),        # a next that never ends
            (lambda pg: {"data": books[:100], "total": 132}, [1]),                 # no next at all
            (lambda pg: paged(pg, total=131), [1]),                                # a wrong total
            (lambda pg: paged(pg, nxt="2"), [1]),                                  # a next that is not a number
            (lambda pg: paged(pg, data=books[:100] if pg == 1 else books[100:131]), [1, 2]),   # one topic short
            (lambda pg: paged(pg, data=books[:100] if pg == 1 else books[99:131]), [1, 2])):   # one twice
        sel, asked, p = _selector_against(monkeypatch, tmp_path, pages)
        before = p.read_text(encoding="utf-8")
        out = sel.run({"username": "g66-owner"})
        assert out["said"] == sel.NO_INDEX and asked == want and out["requests"] == 1 + len(want), (out, asked, want)
        assert p.read_text(encoding="utf-8") == before, "something was written"
    #  L2's good case: two pages joined name all 132 once, and the run goes on to the entries
    sel, asked, p = _selector_against(monkeypatch, tmp_path, paged)
    good, nxt = sel.next_page(paged(1), 1)
    assert (good, nxt) == (True, 2) and sel.next_page(paged(2), 2) == (True, None)
    assert len(sel.source_topics({"data": paged(1)["data"] + paged(2)["data"]})) == 132
    assert sel.next_page(paged(3, nxt=4), 3) == (False, None) and sel.MAX_PAGES == 3
    out = sel.run({"username": "g66-owner"})
    assert asked == [1, 2] and out["said"] == "made-up: the entries are not answered here", out


def test_g66_pages_through_the_one_gate_against_the_stand_in_two_counted_requests(monkeypatch, tmp_path):
    """Against G65's stand-in on the loopback, through the real gate: the list (G67: the book's chapters) is asked as
    limit=100&page=1 and limit=100&page=2, each counted against the list's own day's cap; the key reaches the stand-in
    only."""
    from agentic_core.religious_domain.worship import hisn
    egress, _facts = _gate(monkeypatch, tmp_path)
    rows = json.loads(json.dumps(egress.operating_rows()))
    rows[hisn.PROVIDER]["rate_limit"]["platform_rps"] = 1000      # the test's pace only
    monkeypatch.setattr(egress, "operating_rows", lambda: rows)
    stand = _StandIn()
    try:
        monkeypatch.setattr(egress, "_TRANSPORT", stand.transport())
        monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
        monkeypatch.setenv("SOURCE_FETCH", "true")
        monkeypatch.setenv("SUNNAH_API_KEY", KEY)
        who = {"username": "g66-owner"}
        got = [egress.fetch_source(hisn.PROVIDER, "hisn_topics", {"book": 1, "page": n}, principal=who) for n in (1, 2)]
        assert [g["ok"] for g in got] == [True, True]
        assert [p for p, _k in stand.seen] == ["/v1/collections/hisn/books/1/chapters?limit=100&page=1",
                                               "/v1/collections/hisn/books/1/chapters?limit=100&page=2"]
        assert (len(got[0]["json"]["data"]), got[0]["json"]["next"], len(got[1]["json"]["data"]),
                got[1]["json"]["next"]) == (100, 2, 32, None)
        assert egress.count_today(f"{hisn.PROVIDER}:hisn_topics") == 2
        bad = egress.fetch_source(hisn.PROVIDER, "hisn_topics", {"book": 1, "page": 4}, principal=who)
        assert bad["ok"] is False and len(stand.seen) == 2, "a page past 3 was asked"
        assert egress.fetch_source(hisn.PROVIDER, "hisn_topics", {}, principal=who)["ok"] is False
        assert egress.fetch_source(hisn.PROVIDER, "hisn_topics", {"book": 1}, principal=who)["ok"] is False
        assert {k for _p, k in stand.seen} == {KEY}
    finally:
        stand.close()


# ── the day's cap of the list ────────────────────────────────────────────────────────────────────────────────────────
def test_g66_cap_the_list_has_room_for_a_run_of_two_pages_and_one_retry_and_no_more(monkeypatch, tmp_path):
    """hisn_topics' own day's cap (G67: 6, the probe's two pages, a run's two and one retry's two), the operations' caps
    together within the provider's 200; the seventh request of the list in a day is refused by the gate before it is
    sent."""
    from agentic_core.religious_domain.worship import hisn
    egress, _facts = _gate(monkeypatch, tmp_path)
    rows = json.loads(json.dumps(egress.operating_rows()))
    ops = rows[hisn.PROVIDER]["operations"]
    assert ops["hisn_topics"]["daily"] == 6 and ops["hisn_book_entries"]["fixed"] == {"limit": "100"}
    assert sum(v["daily"] for v in ops.values()) <= rows[hisn.PROVIDER]["rate_limit"]["platform_daily"]
    rows[hisn.PROVIDER]["rate_limit"]["platform_rps"] = 1000
    monkeypatch.setattr(egress, "operating_rows", lambda: rows)
    stand = _StandIn()
    try:
        monkeypatch.setattr(egress, "_TRANSPORT", stand.transport())
        monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
        monkeypatch.setenv("SOURCE_FETCH", "true")
        monkeypatch.setenv("SUNNAH_API_KEY", KEY)
        who = {"username": "g66-owner"}
        got = [egress.fetch_source(hisn.PROVIDER, "hisn_topics", {"book": 1, "page": n}, principal=who)
               for n in (1, 2, 1, 2, 1, 2, 1)]
        assert [g["ok"] for g in got] == [True] * 6 + [False]
        assert got[6]["said"] == egress.OP_DAILY_CAP and len(stand.seen) == 6
    finally:
        stand.close()


# ── the shapes ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g66_shapes_the_published_sources_topic_and_entry_shapes_are_taken_exactly_and_others_refused():
    """G67: a topic is a chapter {chapterId (1 to 132, as a whole number, a number with no fraction or digits with an
    optional ".0..."), chapter [{lang, chapterTitle, ...}] with an English title}; an entry {hadithNumber (1 to 267 or
    75a, a string), chapterId (one of the chapters), hadith [{lang, body, ...}]}, every entry once and every chapter
    holding one. Each departure refuses the whole list, or the entries, rather than reading past it."""
    sel = _mod("hisn_select")
    books = [_book(*t) for t in TOPIC_INDEX]
    assert len(sel.source_topics({"data": books})) == 132
    for form in (1, 1.0, "1", "1.00"):
        assert len(sel.source_topics({"data": [_book(*TOPIC_INDEX[0], chapterId=form)] + books[1:]})) == 132, form
    for over in ({"chapterId": True}, {"chapterId": "1.5"}, {"chapterId": 1.5}, {"chapterId": "01"}, {"chapterId": 0},
                 {"chapterId": 133}, {"chapterId": "one"}, {"chapter": {"lang": "en", "chapterTitle": "made-up"}},
                 {"chapter": [{"lang": "en"}]}, {"chapter": []},
                 {"chapter": [{"lang": "ar", "chapterTitle": "made-up"}]}, {"chapterId": None}):
        bad = [_book(*TOPIC_INDEX[0], **over)] + books[1:]
        assert sel.source_topics({"data": bad}) == [], over
    items = [entry_item(e, n) for e, n in SOURCE_ORDER]
    nums = list(range(1, 133))
    got = sel.source_entries({"data": items}, nums)
    assert got is not None and len(got) == 268 and got[75][:2] == ("75a", 28)
    for i, over in ((0, {"hadithNumber": 1}), (0, {"hadithNumber": "268"}), (75, {"hadithNumber": "75A"}),
                    (0, {"chapterId": "133"}), (0, {"chapterId": None}), (0, {"hadith": {"lang": "ar", "body": "x"}}),
                    (0, {"hadith": [{"lang": "ar", "text": "x"}]}), (1, {"hadithNumber": "1"})):
        bad = list(items)
        bad[i] = dict(bad[i], **over)
        assert sel.source_entries({"data": bad}, nums) is None, (i, over)
    assert sel.source_entries({"data": items[:-1]}, nums) is None                           # one short
    assert sel.source_entries({"data": items}, nums[:-1]) is None                           # a chapter not listed
    moved = [dict(x, chapterId="1.00") if x["chapterId"] == "132.00" else x for x in items]
    assert sel.source_entries({"data": moved}, nums) is None                                # a chapter left empty
    assert sel.source_entries({"data": None}, nums) is None
    src = (ROOT / "scripts/hisn_select.py").read_text(encoding="utf-8")
    assert "entries is None" in src and "NO_TOPIC" in src


# ── the Owner's admission command ────────────────────────────────────────────────────────────────────────────────────
def _admission(monkeypatch, tmp_path, *, ai=False, tty=True, typed=PROVIDER):
    from agentic_core import owners_terminal as ot
    from agentic_core.ai import use_register
    adm = _mod("source_admission")
    p = tmp_path / "g66_registers" / "PERMITTED_USE.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text((ROOT / "docs/PERMITTED_USE.json").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(use_register, "PERMITTED_USE", p)
    monkeypatch.setattr(ot, "in_an_ai_session", lambda environ=None: ai)
    monkeypatch.setattr(ot, "typed_at_a_terminal", lambda: tty)
    asked = []

    def answer(prompt=""):
        asked.append(prompt)
        if isinstance(typed, BaseException):
            raise typed
        return typed
    monkeypatch.setattr("builtins.input", answer)
    return adm, p, asked


def _rows(p):
    return {r["id"]: r for r in json.loads(p.read_text(encoding="utf-8"))["rows"]}


def test_g66_admission_the_owners_terminal_command_writes_only_the_dated_admission_fields(monkeypatch, tmp_path, capsys):
    """L1 refused in an AI agent's session before anything is read or asked, and when stdin is not a terminal; a name
    typed again that is not the source's, or none, writes nothing. L2 typed back at a terminal: the one row's admission
    true and admission_decision {by the Owner, on today} are written, nothing else in the file changes, the register
    still reads whole, and the gate reads it as decided; no key is written (the key in the environment is not in the
    file). L3 withdraw: admission false, dated; the gate reads it as not decided. L4 a row that is not a source of the
    source-fetch lane (a model's row) is refused. L5 the tree's row is as shipped: admission false, no decision."""
    from agentic_core.ai import use_register
    from agentic_core.science import egress
    monkeypatch.setenv("SUNNAH_API_KEY", KEY)
    #  L1
    for kw, said in (({"ai": True}, "AI agent's session"), ({"tty": False}, "typed again at a terminal"),
                     ({"typed": "retrieval_sunnah"}, "not the source's"), ({"typed": EOFError()}, "not typed again")):
        adm, p, asked = _admission(monkeypatch, tmp_path, **kw)
        before = p.read_bytes()
        assert adm.main(["admit", PROVIDER]) == 2, kw
        assert said in capsys.readouterr().out, kw
        assert p.read_bytes() == before, ("written", kw)
        if "ai" in kw or "tty" in kw:
            assert asked == [], ("asked before the refusal", kw)
    #  L2
    adm, p, asked = _admission(monkeypatch, tmp_path)
    old = _rows(p)
    assert adm.main(["admit", PROVIDER]) == 0 and len(asked) == 1 and PROVIDER in asked[0]
    new = _rows(p)
    today = datetime.date.today().isoformat()
    assert new[PROVIDER]["admission"] is True and new[PROVIDER]["admission_decision"] == {"by": "the Owner", "on": today}
    assert {k: v for k, v in new[PROVIDER].items() if k not in ("admission", "admission_decision")} == \
        {k: v for k, v in old[PROVIDER].items() if k not in ("admission", "admission_decision")}
    assert {k: v for k, v in new.items() if k != PROVIDER} == {k: v for k, v in old.items() if k != PROVIDER}
    whole_old = json.loads((ROOT / "docs/PERMITTED_USE.json").read_text(encoding="utf-8"))
    whole_new = json.loads(p.read_text(encoding="utf-8"))
    assert {k: v for k, v in whole_new.items() if k != "rows"} == {k: v for k, v in whole_old.items() if k != "rows"}
    assert KEY not in p.read_text(encoding="utf-8") and KEY not in capsys.readouterr().out
    reg = use_register.registers()
    assert reg["ok"] and egress.decided(reg["uses"]["rows"][PROVIDER])
    assert not list(p.parent.glob("*.tmp")), "a temporary file was left"
    #  L3
    adm2, p2, _a = _admission(monkeypatch, tmp_path)
    p2.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    assert adm2.main(["withdraw", PROVIDER]) == 0
    row = _rows(p2)[PROVIDER]
    assert row["admission"] is False and row["admission_decision"] == {"by": "the Owner", "on": today}
    reg = use_register.registers()
    assert reg["ok"] and not egress.decided(reg["uses"]["rows"][PROVIDER])
    #  L4
    adm3, p3, _a = _admission(monkeypatch, tmp_path)
    other = next(r["id"] for r in json.loads(p3.read_text(encoding="utf-8"))["rows"] if r["type"] != adm3.RETRIEVAL)
    before = p3.read_bytes()
    monkeypatch.setattr("builtins.input", lambda prompt="": other)
    assert adm3.main(["admit", other]) == 2 and "not a source of the source-fetch lane" in capsys.readouterr().out
    assert p3.read_bytes() == before
    #  CHANGED ON PURPOSE by G93 (W3425, FU-2297): a scholarly row with an operating row is taken now (test_g93_); one
    #  with no operating row is still refused
    monkeypatch.setattr("builtins.input", lambda prompt="": "retrieval_openalex")
    assert adm3.main(["admit", "retrieval_openalex"]) == 2 and \
        "not a source of the source-fetch lane" in capsys.readouterr().out
    assert p3.read_bytes() == before
    try:
        adm3.record(PROVIDER, "yes", PROVIDER)
        raise AssertionError("a decision that is not true or false was taken")
    except adm3.Refused:
        pass
    #  L5
    shipped = {r["id"]: r for r in whole_old["rows"]}[PROVIDER]
    assert shipped["admission"] is False and "admission_decision" not in shipped


def test_g66_admission_census_the_command_reads_no_key_sends_nothing_and_is_documented():
    """The command sends nothing and reads no key (no network client, no fetch through the gate, no environment read of
    its own); it takes the Owner's word through owners_terminal (the AI-session markers before the terminal) and writes
    with store_lock and the whole-file replace writer; nothing calls it; DEPLOYMENT.md and the selector's own steps name
    it; the FU rows carry the sitting."""
    src = (ROOT / "scripts/source_admission.py").read_text(encoding="utf-8")
    assert not re.search(r"import (httpx|requests|urllib|socket)|fetch_source\(|os\.environ|getenv", src)
    assert src.index("ot.in_an_ai_session()") < src.index("ot.typed_at_a_terminal()") < src.index("input(")
    assert "with store_lock(p):" in src and "atomic_write_json(p, doc, indent=1, newline=\"\\n\", final_newline=True)" in src
    assert "use_register.check_uses(doc)" in src
    callers = [p for d in ("agentic_core", "scripts") for p in (ROOT / d).rglob("*.py")
               if p.name != "source_admission.py" and re.search(
                   r"import\s+source_admission|source_admission\s+import|source_admission\.(?:main|record)\(",
                   p.read_text(encoding="utf-8", errors="replace"))]
    assert callers == [], ("something calls the Owner's command", callers)
    dep = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "python scripts/source_admission.py admit retrieval_sunnah_hisn" in dep
    assert "scripts/source_admission.py" in (ROOT / "scripts/hisn_select.py").read_text(encoding="utf-8")
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert rows["FU-2914"]["status"] == "done" and "2026-12-20" in rows["FU-2914"]["close_note"]
    #  CHANGED ON PURPOSE (G101, W3426): FU-2884 closed on the Owner's ruling of 23 Dec 2026 (sheet A18): its run
    #  is done; its note keeps the sitting's record
    assert (rows["FU-2884"]["status"], rows["FU-2884"].get("closed_by")) in (("open", None), ("done", "W3426")) \
        and "G66" in rows["FU-2884"]["note"] and \
        "2026-12-20" in rows["FU-2884"]["note"]

def test_g66_admission_refuses_a_linked_or_foreign_owned_register(monkeypatch, tmp_path, capsys):
    """review 1 - the command writes the register only when it is a regular file, not a link, kept by this process's
    user and writable by no other (holds.store_kept_by_the_owners_user: POSIX uid and mode, Windows owner SID and DACL);
    anything else refuses and writes nothing, the link's target untouched."""
    import os
    from agentic_core import holds
    from agentic_core.ai import use_register
    #  a link to the register
    adm, p, _a = _admission(monkeypatch, tmp_path)
    real = tmp_path / "elsewhere.json"
    real.write_bytes(p.read_bytes())
    p.unlink()
    try:                                                 # G74: skipped only where Windows cannot make a link (PR 479)
        p.symlink_to(real)
    except OSError:
        assert os.name != "posix", "a link could not be made"
        import warnings
        warnings.warn("G74: the link leg is skipped: this system refuses to make a symbolic link here")
    else:
        before = real.read_bytes()
        assert adm.main(["admit", PROVIDER]) == 2 and "not one this command writes" in capsys.readouterr().out
        assert p.is_symlink() and real.read_bytes() == before
    #  another user may write it
    adm, p, _a = _admission(monkeypatch, tmp_path)
    os.chmod(p, 0o666)
    before = p.read_bytes()
    assert adm.main(["admit", PROVIDER]) == 2 and "not one this command writes" in capsys.readouterr().out
    assert p.read_bytes() == before
    #  owned by another account (the platform's check, Windows' owner SID and DACL included, is the one asked)
    adm, p, _a = _admission(monkeypatch, tmp_path)
    os.chmod(p, 0o600)
    asked = []

    def foreign(path):
        asked.append(pathlib.Path(path))
        raise ValueError("a store of the Owner's records owned by another Windows account (S-1-5-21-x)")
    monkeypatch.setattr(holds, "store_kept_by_the_owners_user", foreign)
    before = p.read_bytes()
    assert adm.main(["admit", PROVIDER]) == 2 and "another Windows account" in capsys.readouterr().out
    assert p.read_bytes() == before and asked == [use_register.PERMITTED_USE]


def test_g66_landing_a_null_text_in_another_language_does_not_refuse_the_list():
    """G66 landing (review 2's risk): the source leaves a language's name or body null where it has none; one null
    Arabic name keeps the topic (its English title is read), one null Arabic body leaves that entry unranked, and a
    missing key, or a null English title, still refuses."""
    sel = _mod("hisn_select")
    assert sel._langs([{"lang": "en", "name": "Morning"}, {"lang": "ar", "name": None}], "name")
    assert not sel._langs([{"lang": "en", "name": "Morning"}, {"lang": "ar"}], "name")
    assert sel._en([{"lang": "en", "name": None}, {"lang": "ar", "name": "x"}], "name") is None
    #  G67: an entry with a null Arabic body is still one of the collection, but is not ranked
    items = [entry_item(e, n) for e, n in SOURCE_ORDER]
    items[0] = dict(items[0], hadith=[{"lang": "en", "body": "e"}, {"lang": "ar", "body": None}])
    got = sel.source_entries({"data": items}, list(range(1, 133)))
    assert got is not None and got[0] == ("1", 1, None) and "1" not in sel.ranked_of(got, 1)
