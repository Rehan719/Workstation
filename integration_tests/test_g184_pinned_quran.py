"""G184 (P6.18, FU-3540) - the pages serve the Uthmani text from the Owner's pinned file first, with no outside request.

No test here holds or composes a word of the Owner's file: the file these guards pin is 6,236 lines of plain English
placeholders, in the test's own folder, with the test's own digest. One guard drives the pages with the tree's own file, and
compares by digest and count, so that a red prints no verse.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
OPENING = "placeholder opening words here"
REL = "docs/quran/g184-made-up.txt"
AT = "2026-12-26T00:00:00Z"


def _rd():
    from agentic_core.religious_domain import api
    return api


def made_up(opening=True):
    """{(chapter, verse): a made-up line}, each verse once; chapters but 1 and 9 open with 1:1's words, as asked."""
    out = {}
    for s in range(1, 115):
        for a in range(1, _rd()._AYAH_COUNTS[s] + 1):
            own = f"g184 made up line {s} of {a}  with two spaces"
            out[(s, a)] = OPENING if (s, a) == (1, 1) else f"{OPENING} {own}" if opening and a == 1 and s != 9 else own
    return out


def as_file(verses):
    return ("".join(f"{s}|{a}|{t}\r\n" for (s, a), t in verses.items()) + "\r\n# made up for a test\r\n").encode("utf-8")


class Place:
    def __init__(self, root, mp):
        self.root, self.mp, self.asked = root, mp, []
        self.register = json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))

    def row(self):
        return next(r for r in self.register["rows"] if r["id"] == "tanzil-text-licence")

    def write(self):
        from agentic_core.religious_domain import passages
        (self.root / "docs/SOURCES.json").write_text(json.dumps(self.register), encoding="utf-8")
        passages._cache.update(mtime=None, rows=None)

    def pin(self, verses=None, raw=None):
        raw = as_file(made_up() if verses is None else verses) if raw is None else raw
        (self.root / REL).write_bytes(raw)
        self.row()["dataset_pins"] = {REL: hashlib.sha256(raw).hexdigest()}
        self.write()

    def keep(self, name, data):
        (_rd()._QURAN_CACHE / f"{name}.json").write_text(json.dumps({"fetched_at": AT, "data": data}), encoding="utf-8")


@pytest.fixture()
def place(tmp_path, monkeypatch):
    """A tree of the test's own for the file and the register, an empty store of kept texts, the setting ON, and a client
    that records and refuses every request."""
    from agentic_core.ai import quran_arabic_gate as gate
    from agentic_core.religious_domain import passages, pinned_text
    rd = _rd()
    (tmp_path / "docs/quran").mkdir(parents=True)
    (tmp_path / "kept").mkdir()
    p = Place(tmp_path, monkeypatch)
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(passages, "REGISTER", tmp_path / "docs/SOURCES.json")
    monkeypatch.setattr(passages, "_cache", {"mtime": None, "rows": None})
    monkeypatch.setattr(pinned_text, "_READ", {"pin": None, "verses": None})
    monkeypatch.setattr(rd, "_QURAN_CACHE", tmp_path / "kept")
    monkeypatch.setattr(rd, "_NO_TEXT_SINCE", {})
    monkeypatch.setenv("QURAN_TEXT_FETCH", "true")

    class Refuses:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def stream(self, method, url, **k):
            p.asked.append(url)
            raise OSError("g184: no request is made in a test")

        async def get(self, url, **k):
            self.stream("GET", url)
    monkeypatch.setattr(rd.httpx, "AsyncClient", Refuses)
    p.row()["dataset_pins"] = {}                                   # a guard pins its own file, or none
    p.write()
    return p


@pytest.fixture()
def client(place):
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    return TestClient(app)


def _publisher(path, words="kept from the publisher"):
    """A whole kept copy in the publisher's shape, placeholder words."""
    rd = _rd()
    if path == "/surah":
        return {"code": 200, "data": [{"number": s, "name": f"g184 name {s}", "englishName": f"G184 name {s}",
                                       "englishNameTranslation": f"g184 meaning {s}", "numberOfAyahs": rd._AYAH_COUNTS[s],
                                       "revelationType": "Meccan"} for s in range(1, 115)]}
    _, what, which, edition = path.split("/")
    if what == "surah":
        s = int(which)
        return {"code": 200, "data": {"number": s, "name": f"g184 name {s}", "englishNameTranslation": f"g184 meaning {s}",
                                      "edition": {"identifier": edition}, "ayahs": [
                                          {"numberInSurah": a, "text": f"{words} {s} {a}"} for a in range(1, rd._AYAH_COUNTS[s] + 1)]}}
    s, a = map(int, which.split(":"))
    return {"code": 200, "data": {"numberInSurah": a, "text": f"{words} {s} {a}", "juz": 3, "page": 42,
                                  "surah": {"number": s, "name": f"g184 name {s}"}, "edition": {"identifier": edition}}}


def test_g184_every_chapter_is_the_files_own_words_and_nobody_is_asked(place, client):
    """L1 all 114 chapters, read through the page's route, are the file's lines word for word: the opening words shown
    apart and the verse, set together again, are the line itself, for each first verse but those of chapters 1 and 9. L2 one
    verse, the practice, the next word, the sheet of a lesson and the spoken-practice text are the same words. L3 with the
    setting on, no request is made by any of them, and nothing is written beside the kept texts."""
    held = made_up()
    place.pin(held)
    for s in range(1, 115):
        got = client.get(f"/api/v1/qep/surah/{s}").json()
        lines = [x["text_arabic"] for x in got["ayaat"]]
        opens = s not in (1, 9)
        assert got["basmala"] == (OPENING if opens else None), (s, got["basmala"])
        if opens:
            lines[0] = f"{got['basmala']} {lines[0]}"
        assert lines == [held[(s, a)] for a in range(1, _rd()._AYAH_COUNTS[s] + 1)], s
        assert [x["number_in_surah"] for x in got["ayaat"]] == list(range(1, _rd()._AYAH_COUNTS[s] + 1))
    one = client.get("/api/v1/qep/ayah/2/1").json()
    assert (one["basmala"], one["basmala"] + " " + one["text_arabic"]) == (OPENING, held[(2, 1)]), one
    assert client.get("/api/v1/qep/hifz/practice/2/255?reveal=true").json()["text"] == held[(2, 255)]
    assert client.get("/api/v1/qep/hifz/practice/2/255/next?after_words=1").json()["word"] == held[(2, 255)].split()[1]
    from agentic_core.religious_domain import recitation_scoring as rs
    assert asyncio.run(rs._verse_text(114, 2)) == held[(114, 2)]
    assert place.asked == [] and list((place.root / "kept").iterdir()) == []


def _doors(client):
    from agentic_core.religious_domain import recitation_scoring as rs, sourced_search as ss
    from fastapi import HTTPException
    said = {}
    for url in ("/api/v1/qep/surah/2", "/api/v1/qep/ayah/2/3", "/api/v1/qep/hifz/practice/2/3"):
        r = client.get(url)
        said[url] = (r.status_code, r.json().get("detail", ""))
    r = client.post("/api/v1/qep/tajweed/analyse", json={"surah": 2, "ayah": 3, "recited_text": "x"})
    said["analyse"] = (r.status_code, r.json().get("detail", ""))
    try:
        asyncio.run(rs._verse_text(2, 3))
        said["scoring"] = (200, "")
    except HTTPException as e:
        said["scoring"] = (e.status_code, e.detail)
    return said, ss.fetched("arabic")


def test_g184_the_digest_is_read_at_every_load_and_nothing_stands_in_for_a_file_that_fails(place, client):
    """L1 a file read whole and then changed in one letter serves nothing at the next load, at any door, and says why; put
    back, it is served again. L2 the same for a file taken away, a second pin, a licence row not current, a file one verse
    short and a file with a verse of its own. L3 in each, a whole kept copy of the publisher's is there and the setting is
    on: neither is used."""
    from agentic_core.religious_domain import pinned_text as pt
    place.keep("surah_2_quran-uthmani", _publisher("/surah/2/quran-uthmani"))
    for a in (3,):
        for name in (f"ayah_2_{a}_quran-uthmani", f"ayah_full_2_{a}_quran-uthmani"):
            place.keep(name, _publisher(f"/ayah/2:{a}/quran-uthmani"))
    held = made_up()
    good = as_file(held)

    def ok():
        said, found = _doors(client)
        assert {k: v[0] for k, v in said.items()} == dict.fromkeys(said, 200) and len(found) == 6236, said

    def none(case):
        said, found = _doors(client)
        for door, (code, why) in said.items():
            assert code in (409, 503) and pt.NOT_SERVED in why, (case, door, code, why)
        assert found == {} and place.asked == [], (case, len(found), place.asked)
        assert pt.NOT_SERVED in client.get("/api/v1/qep/status").json()["components"]["quran_text"], case
    place.pin(held)
    ok()
    file = place.root / REL
    was = os.stat(file).st_mtime_ns
    file.write_bytes(good.replace(b"line 2 of 3 ", b"lime 2 of 3 "))
    os.utime(file, ns=(was, was))                                  # the same size and time: only the bytes tell
    none("one letter")
    file.write_bytes(good)
    ok()
    file.unlink()
    none("no file")
    file.write_bytes(good)
    place.row()["dataset_pins"]["docs/quran/second.txt"] = "0" * 64
    place.write()
    none("two pins")
    place.pin(held)
    place.row()["status"] = "named_not_read"
    place.write()
    none("terms not current")
    place.row()["status"] = "current"
    place.pin({k: v for k, v in held.items() if k != (50, 7)})
    none("a verse short")
    place.pin({**{k: v for k, v in held.items() if k != (50, 7)}, (1, 8): "g184 a verse of its own"})
    none("a verse of its own")
    place.pin(held)
    ok()


def test_g184_an_answer_names_the_project_its_page_and_notice_and_that_no_scholar_has_confirmed_it(place, client):
    """L1 each answer carrying the text gives the Tanzil Project's credit, its page and its copyright notice as the licence
    row has them, that row alone, and that a scholar has yet to confirm the edition. L2 no such answer names the publisher
    whose text this is not, but where a name, juz or page is said to be from it. L3 the study notes name the file."""
    place.pin()
    row = place.row()
    for url in ("/api/v1/qep/surah/2", "/api/v1/qep/ayah/2/3", "/api/v1/qep/hifz/practice/2/3", "/api/v1/qep/hifz/practice/2/3/next"):
        got = client.get(url).json()
        assert row["notice"] in got["credit"] and row["page"] in got["credit"] and got["source_link"] == row["page"], url
        assert "A scholar has yet to confirm this edition" in got["credit"] and got["edition_confirmed"] is False, got["credit"]
        assert [r["id"] for r in got["register_rows"]] == ["tanzil-text-licence"] == got["correspondence"]["register_rows"]
        assert "Tanzil Project" in got["source"] and all(x in got["licence"] for x in row["permits"]), url
        rest = {k: v for k, v in got.items() if k not in ("names_basis", "juz_page_basis", "correspondence")}
        assert "alquran" not in json.dumps(rest), (url, rest)
    got = client.post("/api/v1/religion/quran-tafsir", json={"surah": 2, "ayah_start": 3, "ayah_end": 3})
    assert got.status_code == 200, got.text[:300]
    got = got.json()
    assert got["arabic_text"] and "Tanzil Project" in got["arabic_source"] and row["notice"] in got["arabic_source"], got
    assert "alquran" not in got["arabic_source"] + got["disclaimer"], got["disclaimer"]
    status = client.get("/api/v1/qep/status").json()
    assert "alquran" not in json.dumps([status["components"]["quran_text"], status["constraints"]]), status["constraints"]


def test_g184_what_the_file_does_not_hold_is_from_a_kept_copy_and_said_so_or_said_not_to_be_here(place, client):
    """L1 with nothing kept: no name, juz or page is given, each said not to be here, and the chapters are listed by number
    with their counts. L2 with whole copies kept: the names, juz and page are theirs and said to be another source's, while
    the words stay the file's. L3 a broken kept list of names is not used. L4 no page of the text asks for any of them; the
    simple edition is still the publisher's, its own source named, and the file's words are never given under its name."""
    held = made_up()
    place.pin(held)
    from agentic_core.religious_domain import pinned_text as pt
    s, a = client.get("/api/v1/qep/surah/2").json(), client.get("/api/v1/qep/ayah/2/3").json()
    assert (s["name_arabic"], s["name_english"], s["names_basis"]) == ("", "", pt.NO_NAME), s["names_basis"]
    assert (a["surah_name"], a["juz"], a["page"]) == ("", None, None) and a["juz_page_basis"] == pt.NO_JUZ_PAGE, a
    assert place.asked == []
    place.mp.delenv("QURAN_TEXT_FETCH")
    listed = client.get("/api/v1/qep/suwar").json()
    assert [(x["number"], x["ayah_count"], x["name_transliteration"]) for x in listed["suwar"]] == [
        (i, _rd()._AYAH_COUNTS[i], None) for i in range(1, 115)] and pt.NO_NAME in listed["names_basis"], listed["names_basis"]
    broken = _publisher("/surah")
    broken["data"][1]["numberOfAyahs"] = 285
    place.keep("suwar_index", broken)
    assert client.get("/api/v1/qep/surah/2").json()["name_arabic"] == ""
    place.keep("suwar_index", _publisher("/surah"))
    place.keep("ayah_full_2_3_quran-uthmani", _publisher("/ayah/2:3/quran-uthmani"))
    s, a = client.get("/api/v1/qep/surah/2").json(), client.get("/api/v1/qep/ayah/2/3").json()
    assert (s["name_arabic"], s["names_basis"]) == ("g184 name 2", pt.NAME_FROM) and s["ayaat"][2]["text_arabic"] == held[(2, 3)]
    assert (a["text_arabic"], a["surah_name"], a["juz"], a["page"]) == (held[(2, 3)], "g184 name 2", 3, 42), a
    assert a["juz_page_basis"].startswith(pt.JUZ_PAGE_FROM) and a["names_basis"] == pt.NAME_FROM, a["juz_page_basis"]
    assert client.get("/api/v1/qep/suwar").json()["names_basis"] == pt.NAMES_FROM
    assert client.get("/api/v1/qep/surah/112?edition=quran-simple").status_code == 503
    place.keep("surah_112_quran-simple", _publisher("/surah/112/quran-simple"))
    simple = client.get("/api/v1/qep/surah/112?edition=quran-simple").json()
    assert simple["source"].startswith("alquran.cloud") and "edition_note" not in simple, simple["source"]
    assert simple["ayaat"][1]["text_arabic"] == "kept from the publisher 112 2" and simple["basmala"] is None, simple


def test_g184_the_opening_words_are_cut_between_two_words_or_not_at_all(place, client):
    """L1 a file whose first verses do not open with 1:1 is shown as it is, nothing cut. L2 a first verse whose line only
    begins like 1:1, inside a longer word, is not cut in that word."""
    held = made_up(opening=False)
    held[(3, 1)] = OPENING + "after g184 joined"
    place.pin(held)
    for s in (2, 3, 114):
        got = client.get(f"/api/v1/qep/surah/{s}").json()
        assert (got["basmala"], got["ayaat"][0]["text_arabic"]) == (None, held[(s, 1)]), (s, got["ayaat"][0])


def test_g184_the_search_reads_the_file_whole_and_only_the_file(place):
    """L1 the search's Arabic text is the file's 6,236 verses, not the kept copies beside it, and each is said to be the
    file's. L2 a first verse is searched and shown without the opening words. L3 the English rendering is as it was."""
    from agentic_core.religious_domain import sourced_search as ss
    held = made_up()
    place.pin(held)
    place.keep("surah_2_quran-uthmani", _publisher("/surah/2/quran-uthmani"))
    place.mp.setattr(ss, "read_query", lambda doc: ("arabic", doc["query"]))      # placeholder words are not Arabic letters
    assert ss.fetched("arabic") == {k: (v, None) for k, v in held.items()} and ss.fetched("english") == {}
    got = asyncio.run(ss.search({"query": "line 114 of 1 "}))
    assert [(p["surah_number"], p["ayah_number"]) for p in got["passages"]] == [(114, 1)], got["passages"]
    p = got["passages"][0]
    assert p["text_arabic"] == held[(114, 1)][len(OPENING) + 1:] and "Tanzil Project" in p["source"], p
    assert (got["covers"], got["so_far"], got["said"]) == (ss.COVERS_FILE, ss.COVERS_FILE, ss.SEARCHED_FILE)
    assert asyncio.run(ss.search({"query": OPENING}))["matched"] == 1              # 1:1 itself, no other first verse
    assert place.asked == []


def test_g184_no_hold_opens_no_approval_carries_over_and_no_verse_of_the_file_is_sold(place):
    """L1 the children's tools' pack names the file while it is pinned, so it is another pack: an approval of the pack
    before does not cover it. L2 the register's holds H23 and H34 are held as they were, and the pinning changes no answer
    of theirs. L3 the licence row still says commercial use is not settled, and a price on the text's own name is refused."""
    from agentic_core import holds
    from agentic_core.economy import not_for_sale as nfs
    from agentic_core.religious_domain import approval_pack as ap, pinned_text as pt
    before, was = ap.pack_hash(ap.RULES, ap.tools_now(), []), [(h, holds.released(h), holds.is_open(h, None)) for h in ("H23", "H34")]
    assert ap.tools_now() == ap.CHILDREN_TOOLS and before == ap.pack_hash(ap.RULES, ap.CHILDREN_TOOLS, [])
    place.pin()
    now = {t["id"]: t["arabic_from"] for t in ap.tools_now()}
    assert ap.pack_hash(ap.RULES, ap.tools_now(), []) != before
    assert not [k for k, v in now.items() if "alquran" in v] and pt.SOURCE in now["memorisation-practice"], now
    assert ap.assemble()["sections"]["tools"] == ap.tools_now()
    assert [(h, holds.released(h), holds.is_open(h, None)) for h in ("H23", "H34")] == was and not any(x[1] for x in was)
    assert nfs.commercial_use() == "not settled"
    assert "not for sale" in nfs.sale_refusal("A made-up booklet", _rd()._credit(pt.EDITION))


def test_g184_with_no_file_pinned_every_answer_is_as_it_was(place, client):
    """L1 the tree pins the chosen file or none. L2 with none pinned, an answer from the publisher's kept copy names the publisher, its two
    rows and its kept time, and holds none of this round's fields; nothing kept is still said not to be here. L3 the
    children's tools' pack is the one written."""
    from agentic_core.religious_domain import pinned_text as pt
    tree = json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))
    pins = next(r for r in tree["rows"] if r["id"] == pt.ROW)["dataset_pins"]
    assert pins == {} or list(pins) == ["docs/quran/tanzil-uthmani-v1.1.txt"], pins
    assert not pt.pinned()
    place.keep("suwar_index", _publisher("/surah"))
    place.keep("surah_112_quran-uthmani", _publisher("/surah/112/quran-uthmani"))
    place.keep("ayah_full_112_2_quran-uthmani", _publisher("/ayah/112:2/quran-uthmani"))
    for url in ("/api/v1/qep/surah/112", "/api/v1/qep/ayah/112/2", "/api/v1/qep/suwar"):
        got = client.get(url).json()
        assert got["source"].startswith("alquran.cloud"), (url, got["source"])
        assert not {"names_basis", "edition_note", "edition_confirmed", "source_link", "arabic_from"} & set(got), url
    ayah = client.get("/api/v1/qep/ayah/112/2").json()
    assert [r["id"] for r in ayah["register_rows"]] == ["tanzil-text-licence", "alquran-cloud-terms"]
    assert (ayah["surah_name"], ayah["juz"], ayah["page"]) == ("g184 name 112", 3, 42) and "scholar has yet" not in ayah["credit"]
    #  the publisher is asked as before for what is not kept, while the Owner's setting is on, and not once it is off
    assert place.asked and all(u.endswith("/ayah/1:1/quran-uthmani") for u in place.asked), place.asked
    was = list(place.asked)
    place.mp.delenv("QURAN_TEXT_FETCH")
    r = client.get("/api/v1/qep/surah/113")
    assert r.status_code == 503 and "not available here yet" in r.json()["detail"] and place.asked == was


# ── who may be shown the text before a scholar confirms the edition ──────────────────────────────────────────────────────

MINE = "g184 made up line"                         # the words of every line of the made-up file but 1:1
KEPT = "kept from the publisher"                    # the words of every older kept copy beside it
SHOWN = ("owner", "person", "adult", "scholar")     # the administrator, the install's own account, a review account, a scholar

def _name(who):
    return {"owner": "admin"}.get(who, f"g184-{who}")


NOT_SHOWN = ("signed_up", "tester", "revoked", "child", None)


@pytest.fixture()
def people(place, monkeypatch, tmp_path):
    """Sign-in on in this process, the test's own users and scholar stores, one account of each kind the hold tells apart,
    whole older copies of two chapters kept, and the setting that would ask the publisher ON."""
    from agentic_core.api import qep_children, scholar_review as sr
    from agentic_core.app_mvp import app
    from agentic_core.auth import core, review_accounts as ra
    from fastapi.testclient import TestClient
    base = tmp_path / "people"
    base.mkdir()
    store = base / "users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(ra, "_store", lambda: store)
    monkeypatch.setattr(sr, "_review_path", lambda: base / "review.json")
    monkeypatch.setattr(sr, "_roster_path", lambda: base / "roster.json")
    marks = {"owner": {"role": "admin"}, "person": {}, "scholar": {}, "signed_up": {core.SELF_SERVE_MARK: True},
             "tester": {"synthetic": True}, "revoked": {core.REVOKED: "2026-12-01T00:00:00Z"},
             "reviewer": {"role": core.REVIEWER_ROLE}}
    store.write_text(json.dumps({_name(k): {
        "user_id": f"g184-{k}-id", "username": _name(k), "role": "user", "hashed_password": "x", "api_keys": [],
        "created_at": "2026-11-29T09:00:00Z", **m} for k, m in marks.items()}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("ENVIRONMENT", "test")
    made, why = ra.make("g184-adult", mode=ra.ADULT, hashed="x")
    assert made, why
    made, why = ra.make("g184-child", mode=ra.CHILD, guardian="g184-adult", hashed="x")      # a review account, and a child's
    assert made, why
    users, tokens = json.loads(store.read_text(encoding="utf-8")), {}
    for name, acct in users.items():
        chain, jti = core._start_chain(acct)
        tokens[name] = core._pair(acct, chain, jti).access_token
    store.write_text(json.dumps(users), encoding="utf-8")
    tokens["g184-child"] = core.child_pair(core._get_user("g184-child"), "device").access_token
    monkeypatch.setitem(app.dependency_overrides, qep_children._held, lambda: None)       # the children's own gate opened
    for s in (2, 112):
        place.keep(f"surah_{s}_quran-uthmani", _publisher(f"/surah/{s}/quran-uthmani", KEPT))
    for name in ("ayah_112_2_quran-uthmani", "ayah_full_112_2_quran-uthmani"):
        place.keep(name, _publisher("/ayah/112:2/quran-uthmani", KEPT))
    place.pin()

    class People:
        def __init__(self):
            self.client = TestClient(app)

        def head(self, who):
            return {"Authorization": f"Bearer {tokens[_name(who)]}"} if who else {}

        def ask(self, who, method, url, body=None):
            return self.client.request(method, url, json=body, headers=self.head(who))

        def inside(self, who, call):
            """A call made as the request's own person, as the middleware sets it."""
            import contextvars
            from agentic_core.api import _ai_provenance as prov

            def run():
                prov.set_request_user(_name(who) if who else "")
                return call()
            return contextvars.copy_context().run(run)

        def confirm(self, who="scholar", **over):
            from agentic_core.religious_domain import pinned_text as pt
            rec = json.loads((base / "review.json").read_text(encoding="utf-8"))[pt.REVIEW_KEY]
            body = {"content_key": pt.REVIEW_KEY, "scholar_id": _name(who), "approve": True, "note": "",
                    "seen_hash": rec["body_hash"], **over}
            return self.ask(who, "POST", "/api/v1/scholar-review/decide", body)
    p = People()
    p.base, p.sr = base, sr
    return p


Q = "/api/v1/qep"
ROUTES = {
    "chapter": ("GET", f"{Q}/surah/112", None), "verse": ("GET", f"{Q}/ayah/112/2", None),
    "practice": ("GET", f"{Q}/hifz/practice/112/2?reveal=true", None),
    "next word": ("GET", f"{Q}/hifz/practice/112/2/next?after_words=1", None),
    "similar": ("GET", f"{Q}/hifz/similar?surahs=112", None),
    "recall": ("POST", f"{Q}/tajweed/analyse", {"surah": 112, "ayah": 2, "recited_text": "x"}),
    "child's practice": ("GET", f"{Q}/children/memorisation/112/2?reveal=true", None),
    "child's next word": ("GET", f"{Q}/children/memorisation/112/2/next?after_words=1", None),
    "child's sheet": ("GET", f"{Q}/children/teaching/sheet/112?from_ayah=1&to_ayah=3", None),
}
#  what each answer holds of the file when it is shown: words no other source here has
WORDS = {"next word": '"made"', "child's next word": '"made"'}


def _inner(people, place):
    """The readers of the text that are not a route of their own: scoring, the search, a lesson's named verse, the timings."""
    from agentic_core.religious_domain import recitation_scoring as rs, sourced_search as ss
    from fastapi import HTTPException
    rd = _rd()
    place.mp.setattr(ss, "read_query", lambda doc: ("arabic", doc["query"]))

    def scored():
        try:
            return asyncio.run(rs._verse_text(112, 2))
        except HTTPException as e:
            return e.status_code, e.detail
    return {"scoring": scored, "search": lambda: asyncio.run(ss.search({"query": "line 112 of 2"})),
            "older words searched": lambda: asyncio.run(ss.search({"query": KEPT})),
            "lesson": lambda: asyncio.run(rd._example_passages1723("[verse 112:2]")),
            "timings": lambda: asyncio.run(rd._timings_said(112, 2, [{"verse_key": "112:2"}]))}


def _all_shown(people, place, who, off=False):
    for name, (m, url, body) in ROUTES.items():
        if off and name == "child's sheet":
            continue                                               # a sheet is a signed-in adult's, whatever the text's source
        r = people.ask(who, m, url, body)
        assert r.status_code == 200 and WORDS.get(name, MINE) in r.text and KEPT not in r.text, (who, name, r.text[:300])
    notes = people.ask(who, "POST", "/api/v1/religion/quran-tafsir", {"surah": 112, "ayah_start": 2, "ayah_end": 2}).json()
    assert MINE in notes["arabic_text"], (who, notes["arabic_source"])
    got = {k: people.inside(who, call) for k, call in _inner(people, place).items()}
    assert MINE in got["scoring"] and got["search"]["matched"] == 1 and got["older words searched"]["matched"] == 0, (who, got)
    assert MINE in got["lesson"][0]["text_arabic"] and pt_held() not in json.dumps(got), who


def pt_held():
    from agentic_core.religious_domain import pinned_text
    return pinned_text.HELD


def _none_shown(people, place, who):
    HELD = pt_held()
    for name, (m, url, body) in ROUTES.items():
        r = people.ask(who, m, url, body)
        assert MINE not in r.text and KEPT not in r.text and '"made"' not in r.text, (who, name, r.text[:300])
        #  a sign-in that ended, nobody signed in, and a child outside child mode may be refused by a gate before the text
        if r.status_code in (401, 403) and (who in ("revoked", None) or who == "child" and "/children/" not in url):
            continue
        assert (r.status_code, r.json()) == (423, {"detail": HELD}), (who, name, r.status_code, r.text[:300])
    got = {k: people.inside(who, call) for k, call in _inner(people, place).items()}
    said = json.dumps(got)
    assert MINE not in said and KEPT not in said, (who, said[:400])
    assert got["scoring"][0] == 423 and got["scoring"][1].startswith(HELD), got["scoring"]
    for k in ("search", "older words searched"):
        assert (got[k]["matched"], got[k]["said"], got[k]["covers"], got[k]["so_far"]) == (0, HELD, HELD, HELD), (who, got[k])
    assert (got["lesson"][0]["text_arabic"], got["lesson"][0]["said"]) == (None, HELD), got["lesson"]
    assert got["timings"]["matches"] is False and got["timings"]["said"].startswith(HELD), got["timings"]


def test_g184_until_a_scholar_confirms_it_the_text_is_shown_in_preview_only(people, place):
    """L1 with sign-in on, the administrator, the install's own account, a review account and a scholar's own account read the
    file's words at every route and reader. L2 an account sign-up made, an AI tester's, a revoked one, a child's and nobody
    signed in read not one word of it anywhere: they get the one plain sentence, or the refusal of a gate that stands before
    the text. L3 no older kept copy stands in for it, and nobody is asked, with the setting on. L4 the study notes and the
    platform's status say the sentence, and name no verse."""
    HELD = pt_held()
    assert HELD == "The Arabic is here but is not shown until a scholar has confirmed this edition."
    for who in SHOWN:
        _all_shown(people, place, who)
    for who in NOT_SHOWN:
        _none_shown(people, place, who)
    for who in ("signed_up", "tester"):
        r = people.ask(who, "POST", "/api/v1/religion/quran-tafsir", {"surah": 112, "ayah_start": 2, "ayah_end": 2})
        assert r.status_code == 200 and MINE not in r.text and KEPT not in r.text, (who, r.text[:300])
        assert (r.json()["arabic_text"], r.json()["arabic_source"]) == (None, HELD) and r.json()["arabic_held"] == HELD and HELD in r.json()["disclaimer"], r.text[:400]
        assert people.ask(who, "GET", f"{Q}/status").json()["components"]["quran_text"] == HELD
    assert place.asked == [], place.asked


def test_g184_sign_up_open_or_a_production_machine_shows_nobody_new_and_sign_in_off_shows_the_one_person(people, place):
    """L1 with self-serve sign-up on, the install's ordinary account is the public's and is not shown the text; the
    administrator and the review account still are. L2 with sign-in off, the one person's own machine shows it. L3 with
    sign-in off on a production deployment, nobody is. L4 a register of holds that cannot be read whole opens nothing. L5 nor
    does a release of the study companion's hold to the public: it is not a scholar's word on this file. L6 the Owner's local
    preview shows it as the Owner and as an adult, and not as a child or as the public."""
    from agentic_core import holds, preview
    with place.mp.context() as m:
        m.setattr(holds, "released", lambda hold: True)
        _none_shown(people, place, "signed_up")
    place.mp.setenv("SELF_SERVE_" + "SIGNUP_ENABLED", "true")
    _none_shown(people, place, "person")
    _all_shown(people, place, "owner")
    _all_shown(people, place, "adult")
    place.mp.delenv("SELF_SERVE_" + "SIGNUP_ENABLED")
    place.mp.setenv("AUTH_ENABLED", "false")
    _all_shown(people, place, None, off=True)
    for word in ("production", "staging"):
        place.mp.setenv("ENVIRONMENT", word)
        r = people.ask(None, "GET", f"{Q}/ayah/112/2")
        assert (r.status_code, r.json()) == (423, {"detail": pt_held()}), (word, r.text[:200])
    place.mp.setenv("ENVIRONMENT", "test")
    for view, code in (("owner", 200), ("adult", 200), ("child", 423), ("public", 423)):
        with place.mp.context() as m:
            m.setattr(preview, "_STATE", {**preview._STATE, "on": True, "view": view})
            assert preview.active() and preview.view() == view
            assert people.inside(None, lambda: _rd()._pinned.opens()) is (code == 200), view
    broken = place.root / "holds.json"
    broken.write_text("{", encoding="utf-8")
    place.mp.setattr(holds, "REGISTER", broken)
    assert people.ask(None, "GET", f"{Q}/ayah/112/2").status_code == 423


def test_g184_the_list_of_chapters_says_the_text_is_not_shown(people, place):
    """L1 with a kept list of names, a reader the text is not shown to gets the names as before and the sentence, and is not
    told where a text they cannot read comes from. L2 with none kept, the chapters by number and the sentence (review 2: it was a
    refusal, and the learner could then mark no verse of their own). L3 the administrator gets both as
    the preview does."""
    place.mp.delenv("QURAN_TEXT_FETCH")
    r = people.ask("signed_up", "GET", f"{Q}/suwar")
    got = r.json()
    assert r.status_code == 200 and got["arabic_held"] == pt_held() and "arabic_from" not in got, r.text[:200]
    assert [(x["number"], x["ayah_count"]) for x in got["suwar"]] == [(s, _rd()._AYAH_COUNTS[s]) for s in range(1, 115)]
    assert {x[k] for x in got["suwar"] for k in ("name_arabic", "name_transliteration", "name_english")} == {None}
    assert people.ask("owner", "GET", f"{Q}/suwar").json()["total"] == 114
    place.keep("suwar_index", _publisher("/surah"))
    got = people.ask("signed_up", "GET", f"{Q}/suwar").json()
    assert got["total"] == 114 and got["arabic_held"] == pt_held() and "arabic_from" not in got, got["names_basis"]
    seen = people.ask("owner", "GET", f"{Q}/suwar").json()
    assert "arabic_held" not in seen and "Tanzil Project" in seen["arabic_from"]


def test_g184_only_a_scholars_own_dated_word_on_this_files_digest_opens_it_and_another_digest_closes_it(people, place, capsys):
    """L1 the Owner's command queues one statement naming the file's digest and approves nothing. L2 the administrator, a review
    account, an ordinary account, a tester, a name put on the roster that is no plain account's, a decision called from code
    (as the authoring reactor's is), one made as a loop principal and one with an issued key record nothing. L3 the rostered
    scholar's own approval at the decide route, on the statement shown, opens it to everybody else but where another gate
    stands, and every answer then says that a scholar confirmed it, and the day. L4 another digest closes it again, and so
    does the scholar's later rejection. L5 a file that fails its check is not queued."""
    from agentic_core.auth import loop_principals, owner_ids
    from agentic_core.religious_domain import passages, pinned_text as pt, scholar_texts as st
    sr = people.sr
    digest = next(iter(place.row()["dataset_pins"].values()))
    #  G191 (W3535): the same command asks how the carried font draws the signs. With no font file in this made-up tree that
    #  question is refused in words and the edition is queued all the same; with the file here, both are queued
    assert st.main(["submit"]) == 1
    said = capsys.readouterr().out
    assert f"{pt.REVIEW_KEY}: {sr.IN_REVIEW}" in said and f"{pt.SIGNS_KEY}: refused" in said
    (font, _digest), = passages.register_rows()[pt.FONT_ROW]["font"]["carried"].items()
    (place.root / font).parent.mkdir(parents=True)
    (place.root / font).write_bytes((ROOT / font).read_bytes())
    assert st.main(["submit"]) == 0 and f"{pt.SIGNS_KEY}: {sr.IN_REVIEW}" in capsys.readouterr().out
    rec = sr._load(sr._review_path())[pt.REVIEW_KEY]
    assert digest in rec["body"] and rec["state"] == sr.IN_REVIEW and pt.confirmation() is None
    shown = rec["body_hash"]
    for k in ("scholar", "adult", "owner", "tester", "reviewer"):
        sr.add_scholar(_name(k), f"Made-up {k}", "made up", "the Owner")
    before = sr._review_path().read_bytes()
    for who in ("owner", "adult", "tester", "reviewer", "person", "signed_up", "child"):
        assert people.confirm(who).status_code == 403, who
    assert people.confirm(seen_hash="0" * 64).status_code == 409 and people.confirm(seen_hash="").status_code in (409, 422)
    assert sr.decide(pt.REVIEW_KEY, "g184-scholar", True, seen_hash=shown)["reason"] == "not_decidable"
    from agentic_core.reactor.religion.qep_authoring.qep_authoring import QEPAuthoringReactor as Reactor
    out = asyncio.run(Reactor.__new__(Reactor)._approve_annotation(pt.REVIEW_KEY, {"scholar_id": "g184-scholar", "seen_hash": shown}))
    assert out["status"] == "DENIED", out
    ask = dict(attestation=sr.OWN_ACCOUNT, seen_hash=shown)
    with place.mp.context() as m:
        m.setattr(loop_principals, "acting", lambda: "g184 made-up loop")
        assert sr.decide(pt.REVIEW_KEY, "g184-scholar", True, **ask)["reason"] == "not_decidable"
    with place.mp.context() as m:
        m.setattr(owner_ids, "request_via_key", lambda: True)
        assert sr.decide(pt.REVIEW_KEY, "g184-scholar", True, **ask)["reason"] == "not_decidable"
    assert sr._review_path().read_bytes() == before and pt.confirmation() is None
    _none_shown(people, place, "signed_up")

    r = people.confirm()
    assert r.status_code == 200, r.text[:300]
    day = r.json()["record"]["reviewed_at"][:10]
    _all_shown(people, place, "signed_up")
    _all_shown(people, place, "tester")
    got = people.ask("signed_up", "GET", f"{Q}/surah/112").json()
    assert got["edition_confirmed"] is True and day in got["edition_note"] and day in got["credit"], got["edition_note"]
    assert "has yet to confirm" not in json.dumps(got)
    child = people.ask("child", "GET", f"{Q}/children/memorisation/112/2?reveal=true")
    assert child.status_code == 200 and MINE in child.text, child.text[:200]

    held = made_up()
    held[(112, 2)] += " and one word more"
    place.pin(held)                                                 # the same file's place, another digest
    _none_shown(people, place, "signed_up")
    place.pin()
    assert people.ask("signed_up", "GET", f"{Q}/ayah/112/2").status_code == 200      # the digest confirmed, as it was
    assert people.confirm(approve=False).status_code == 200
    _none_shown(people, place, "signed_up")
    (place.root / REL).write_bytes(b"1|1|short")
    sr._review_path().unlink()
    assert st.main(["submit"]) == 1 and not sr._review_path().exists()
    assert people.ask("signed_up", "GET", f"{Q}/ayah/112/2").json()["detail"].count(pt.NOT_SERVED) == 1


def test_g184_the_scholar_reads_the_whole_file_before_deciding_and_nobody_else_new_does(people, place):
    """Review 2. L1 with sign-up open, a rostered scholar's own account, for whom the text does not open yet, is given the
    file's own bytes, whole, whose digest is the one the statement names; no page opens to them for it. L2 the administrator
    reads it; an ordinary account, one sign-up made, a tester, a child, a revoked account and nobody signed in are given no
    letter of it, and a tester or a self-made account with its name on the roster only as its own kind allows. L3 on a
    production machine with sign-in off nobody is. L4 a file that is not as pinned is not handed over, and none pinned is said."""
    url = "/api/v1/scholar-review/edition-file"
    raw = (place.root / REL).read_bytes()
    people.sr.add_scholar("g184-scholar", "Made-up scholar", "made up", "the Owner")
    place.mp.setenv("SELF_SERVE_" + "SIGNUP_ENABLED", "true")
    _none_shown(people, place, "scholar")
    for who in ("scholar", "owner"):
        r = people.ask(who, "GET", url)
        assert r.status_code == 200 and r.content == raw, (who, r.status_code)
        assert hashlib.sha256(r.content).hexdigest() in _rd()._pinned.statement()
        assert REL.rsplit("/", 1)[-1] in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    for k in ("tester", "reviewer", "child"):
        people.sr.add_scholar(_name(k), f"Made-up {k}", "made up", "the Owner")
    for who in ("person", "signed_up", "tester", "child", "revoked", None):
        r = people.ask(who, "GET", url)
        assert r.status_code in (401, 403, 423) and MINE not in r.text, (who, r.status_code)
    assert people.ask("signed_up", "GET", url).json() == {"detail": pt_held()}
    (place.root / REL).write_bytes(raw + b"x")
    assert people.ask("scholar", "GET", url).status_code == 409
    place.pin()
    with place.mp.context() as m:
        m.setenv("AUTH_ENABLED", "false")
        assert people.ask(None, "GET", url).content == raw
        m.setenv("ENVIRONMENT", "production")
        assert people.ask(None, "GET", url).json() == {"detail": pt_held()}
    place.row()["dataset_pins"] = {}
    place.write()
    assert people.ask("scholar", "GET", url).status_code == 404


def test_g184_a_second_question_to_the_scholar_has_its_own_record_and_opens_no_text(people, place):
    """Review 2. L1 a question under the edition's own prefix (how the signs are drawn) is decided by the same people only: an
    administrator's account is refused. L2 the scholar's yes to it opens no text, and a yes to the file stands beside it."""
    from agentic_core.religious_domain import pinned_text as pt
    key = people.sr.EDITION_PREFIX + "signs-drawn"
    assert key != pt.REVIEW_KEY and pt.submit_for_review()
    seen = people.sr.submit(key, pt.SURFACE, "made up: how the signs are drawn", served_by="person")["body_hash"]
    for k in ("scholar", "owner"):
        people.sr.add_scholar(_name(k), f"Made-up {k}", "made up", "the Owner")
    assert people.confirm("owner", content_key=key, seen_hash=seen).status_code == 403
    assert people.confirm(content_key=key, seen_hash=seen).status_code == 200
    assert pt.confirmation() is None
    _none_shown(people, place, "signed_up")
    assert people.confirm().status_code == 200 and pt.confirmation() is not None
    assert people.sr.decision_of(key)["state"] == people.sr.APPROVED


def test_g184_a_learner_the_text_is_not_shown_to_keeps_the_plan_the_cards_and_the_reviews(people, place):
    """Review 2 - what the page says is still theirs is so: with the text not shown, a learner who opted in still sets a
    portion, makes cards, records a review of a due verse and reads the record back, and no answer holds a word of the text."""
    who, uid = "signed_up", _name("signed_up")
    place.mp.setattr(_rd()._consent, "stands", lambda *a, **k: (True, ""))       # opted in, whatever the wording's own state
    assert people.ask(who, "GET", f"{Q}/ayah/112/2").status_code == 423
    answers = [people.ask(who, "POST", f"{Q}/hifz/schedule", {"uid": uid, "surah_number": 112, "ayaat_range": [2, 3]}),
               people.ask(who, "POST", f"{Q}/hifz/portion", {"uid": uid, "track": "new_lesson", "unit": "ayah_range",
                                                             "start": "112:1", "end": "112:4"}),
               people.ask(who, "POST", f"{Q}/hifz/review", {"uid": uid, "ayah_ref": "112:2", "quality": 4}),
               people.ask(who, "GET", f"{Q}/hifz/progress/{uid}"), people.ask(who, "GET", f"{Q}/hifz/portions/{uid}")]
    for r in answers:
        assert r.status_code == 200 and MINE not in r.text and KEPT not in r.text, r.text[:300]
    assert answers[3].json()["total_ayaat_in_schedule"] == 2 and answers[3].json()["total_ayaat_memorised"] == 1
    assert answers[4].json()["portions"]["new_lesson"]["end"] == "112:4"


def test_g184_the_same_one_act_changes_the_words_beside_a_quote_and_in_the_memory_palace(people, place):
    """L1 before a scholar's word: the quotes answer and the palace say that no scholar has confirmed the text, and with H16
    released the palace keeps the words from everybody but the hold's own readers. L2 the scholar's one approval turns both
    sentences to the dated one and lets a release of H16 carry the words; it opens neither hold: the quotes stay a path not
    served to everybody else, and the palace held. L3 another digest puts all of it back."""
    from agentic_core import holds
    from agentic_core.ai import quran_arabic_gate as gate
    from agentic_core.auth import core
    from agentic_core.religious_domain import pinned_text as pt
    from agentic_core.religious_domain.immersive import palace
    signed_up, owner = (core._get_user(_name(k)) for k in ("signed_up", "owner"))
    was = holds.released

    def seen():
        quotes = people.ask("owner", "GET", "/api/v1/quran/quotes?refs=112:2:1-1").json()
        assert quotes["dataset_pinned"] is True
        assert people.ask("signed_up", "GET", "/api/v1/quran/quotes?refs=112:2:1-1").status_code == 404
        assert people.ask("signed_up", "GET", "/api/v1/qep/immersive/palace").status_code == 423
        (verse,) = palace.verses(112, 2, 2)
        assert MINE in verse["text_arabic"]
        with place.mp.context() as m:
            m.setattr(holds, "released", lambda h: h == "H16" or was(h))
            assert palace.text_for(owner) is True
            carried = palace.text_for(signed_up)
        said = {(x["not_confirmed"], x["confirmed"]) for x in (quotes, verse)}
        assert len(said) == 1, said
        return (*said.pop(), carried)
    people.sr.add_scholar("g184-scholar", "Made-up scholar", "made up", "the Owner")
    assert pt.submit_for_review() and seen() == (gate.NOT_CONFIRMED, None, False)
    r = people.confirm()
    assert r.status_code == 200, r.text[:200]
    none, dated, carried = seen()
    assert none is None and carried is True and dated == pt.note() and r.json()["record"]["reviewed_at"][:10] in dated
    held = made_up()
    held[(112, 2)] += " and one word more"
    place.pin(held)
    assert seen() == (gate.NOT_CONFIRMED, None, False)


def test_g184_the_font_line_stands_wherever_a_verse_is_drawn():
    """F1 every page file that draws Arabic draws the line (FU-3541), or is named here with why it draws no verse. F2 (changed on
    purpose by G191, W3535: the platform carries a font now) the line is always drawn: until the browser says the font has loaded
    it says what a device may leave out, then that no scholar has looked at how the signs are drawn (FU-3621); it takes nothing
    from an answer, so no confirmation removes it. F3 the scholar's page says it, and what the act is of, above the buttons, for the key the server decides."""
    import re
    from agentic_core.api import scholar_review as sr
    app = ROOT / "apps/workstation-superapp"
    no_verse = {"components/immersive/Articulation.tsx": "single letters", "components/qep/Worship.tsx": "the supplications' own kept text",
                "components/HearYourself.tsx": "one word of the verse the studio's card draws with the line beside it"}
    drawn = {p.relative_to(app / "src").as_posix(): p.read_text(encoding="utf-8") for p in (app / "src").rglob("*.tsx")
             if ".test." not in p.name}
    drawn = {k: v for k, v in drawn.items() if re.search(r"<(?!textarea|input)[a-z]+\b[^>]*?lang=\"ar\"", v)}
    assert len(drawn) == 13 and set(no_verse) < set(drawn), sorted(drawn)
    assert {k for k, v in drawn.items() if "<ScreenFontNote />" not in v} == set(no_verse)
    assert [k for k, v in drawn.items() if "<HearYourself" in v] == ["components/QEPStudio.tsx"]
    assert drawn["components/QEPStudio.tsx"].count("<ScreenFontNote />") == 3 and drawn["components/HifzPractice.tsx"].count("<ScreenFontNote />") == 2
    note = (app / "src/components/qep/ScreenFontNote.tsx").read_text(encoding="utf-8")
    carried = [p for p in [*(app / "src").rglob("*"), *(app / "public").rglob("*")] if p.suffix.lower() in (".woff", ".woff2", ".ttf", ".otf")]
    assert ("export const FONT_CARRIED = true;" in note) is bool(carried) and "ScreenFontNote: React.FC = () =>" in note
    line = note[note.index("export const ScreenFontNote"):note.index("export const FontCredit")]
    assert "{FONT_CARRIED && font === 'drawn' ? FONT_NOT_LOOKED_AT : FONT_NOTE}</span>" in line and "null" not in line
    assert "No scholar has yet looked at how this screen draws the letters and marks" in note
    assert f"EDITION_KEY = '{sr.EDITION_PREFIX}';" in note
    panel = (app / "src/components/qep/ScholarReviewPanel.tsx").read_text(encoding="utf-8")
    at = panel.index("<EditionActNote contentKey={it.content_key} />")
    assert panel.index("{it.body}</pre>") < at < panel.index("setDeciding(it.content_key)", at)
    assert "setDeciding(it.content_key)" not in panel[:at]


def test_g184_with_sign_in_off_the_owners_entry_for_a_scholar_says_it_is_attested(people, place):
    """L1 with sign-in off, the existing route records the named scholar's word entered by the Owner; the text's own note says
    that it is attested and not verified, on that day. L2 then a production machine shows it: it is confirmed."""
    from agentic_core.religious_domain import pinned_text as pt
    place.mp.setenv("AUTH_ENABLED", "false")
    pt.submit_for_review()
    people.sr.add_scholar("g184-scholar", "Made-up scholar", "made up", "the Owner")
    assert people.confirm().status_code == 200 and people.sr.ATTESTED in pt.note()
    place.mp.setenv("ENVIRONMENT", "production")
    assert people.ask(None, "GET", f"{Q}/ayah/112/2").status_code == 200


def test_g184_the_owners_real_file_is_what_the_pages_serve_and_a_closed_reader_gets_no_letter_of_it(client, place, monkeypatch):
    """R1 with the tree's own pin and file, all 114 chapters served hold 6,236 verses, each the file's own line by its digest,
    the opening of a chapter's first verse shown apart in the line's own bytes (112 chapters; 9 has none). R2 a verse alone and
    the practice serve the same. R3 the search reads the same. R4 where the text is not open, each chapter, first verse and
    practice answers the one sentence, with no Arabic letter. R5 no request is made."""
    from agentic_core.ai import quran_arabic_gate as gate
    from agentic_core.religious_domain import passages, pinned_text as pt, sourced_search as ss
    monkeypatch.setattr(gate, "ROOT", ROOT)
    monkeypatch.setattr(passages, "REGISTER", ROOT / "docs/SOURCES.json")
    passages._cache.update(mtime=None, rows=None)
    monkeypatch.setenv("AUTH_ENABLED", "false")
    ((path, pin),) = pt._row()["dataset_pins"].items()
    raw = (ROOT / path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == pin and pt.confirmation() is None

    def d(text):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    lines = {}
    for line in raw.decode("utf-8").splitlines():
        if line[:1].isdigit():
            s, a, text = line.split("|", 2)
            lines[(int(s), int(a))] = d(text)
    served, wrong, apart, one, wrong_one = 0, [], [], 0, []
    for s in range(1, 115):
        got = client.get(f"/api/v1/qep/surah/{s}").json()
        for v in got["ayaat"]:
            at, text = (s, v["number_in_surah"]), v["text_arabic"]
            if at[1] == 1 and got.get("basmala"):
                apart.append(s)
                text = got["basmala"] + " " + text
            served += 1
            wrong += [] if d(text) == lines[at] else [at]
        alone = client.get(f"/api/v1/qep/ayah/{s}/1").json()
        drill = client.get(f"/api/v1/qep/hifz/practice/{s}/1?reveal=true").json()
        whole = (alone["basmala"] + " " if alone.get("basmala") else "") + alone["text_arabic"]
        one += 1
        wrong_one += [] if d(whole) == lines[(s, 1)] and d(drill["text"]) == d(alone["text_arabic"]) else [s]
    assert (len(lines), served, wrong) == (6236, 6236, []), "R1"
    assert apart == [s for s in range(2, 115) if s != 9], ("R1", len(apart))
    assert (one, wrong_one) == (114, []), "R2"
    read = ss.fetched("arabic")
    assert len(read) == 6236 and [k for k in lines if d(read[k][0]) != lines[k]] == [], "R3"
    monkeypatch.setenv("ENVIRONMENT", "production")                # sign-in off on a production machine: closed
    assert not pt.opens()
    bad = []
    for s in range(1, 115):
        for url in (f"/api/v1/qep/surah/{s}", f"/api/v1/qep/ayah/{s}/1", f"/api/v1/qep/hifz/practice/{s}/1?reveal=true"):
            r = client.get(url)
            if r.status_code != 423 or r.json() != {"detail": pt.HELD} or any(gate.is_arabic(c) for c in r.text):
                bad.append((url, r.status_code))
    assert bad == [] and place.asked == [], ("R4 R5", bad[:5], len(place.asked))
