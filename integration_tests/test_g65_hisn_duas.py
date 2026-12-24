"""G65 (merged round "Duas by topic from a stored selection of Hisn al-Muslim (sunnah.com)"): FU-2855's design replaced,
P6.6 clause 5, on the Owner's source record of 2026-12-18 (the sunnah.com API maintainer, by email).

Guards: the source row and the registers (test_g65_source_), the selection record (test_g65_selection_), the fetch
command and its one gate (test_g65_fetch_), the duas shown by topic (test_g65_duas_) and the census of what the tree holds
(test_g65_census_). The rider (the Owner's ruling of 2026-12-18 ~17:10): the English's two gates (test_g65_english_),
the selector by the Owner's criteria (test_g65_select_) and the public route's guard (test_g65_public_). Sign-in on in this process only (monkeypatch), made-up accounts (W1905's world), every store in the
test's own folder. NOTHING CONNECTS OUTWARD: the fetch is driven against a stand-in server on the loopback (127.0.0.1)
that answers made-up placeholder words; no real dua text, Arabic or English, is in this file. No switch is flipped in a
tracked file, nothing is approved outside a made-up roster read through the real gate, nothing is released."""
from __future__ import annotations

import http.server
import json
import pathlib
import re
import sys
import threading
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _w1905_setup, client  # noqa: E402,F401

Q = "/api/v1/qep"
KEY = "made-up-key-g65-0123456789"
NEW = ("agentic_core/religious_domain/worship/hisn.py", "agentic_core/religious_domain/worship/hisn_fetch.py",
       "docs/HISN_SELECTION.json", "integration_tests/test_g65_hisn_duas.py", "scripts/hisn_select.py")
_ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")


# ── helpers ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _selection(tmp_path, monkeypatch, entries, topics=None, english=None):
    from agentic_core.religious_domain.worship import hisn
    d = json.loads(hisn.SELECTION.read_text(encoding="utf-8"))
    if "mu-topic" not in {t["id"] for t in d["criteria"]["topics"]}:
        d["criteria"]["topics"].append({"id": "mu-topic", "label": "made-up topic of duas", "match": ["made-up"]})
    d["topics"] = topics if topics is not None else [
        {"id": "mu-topic", "version": 1, "label": "made-up topic of duas", "scholar": "A Made-up Scholar",
         "source_topic": 1, "core": "mu-topic"}]
    d["entries"] = [{"ref": f"hisn:{n}", "topic_id": "mu-topic", "chosen_on": "2026-12-18",
                     "chosen_by": "a made-up chooser, in a test"} for n in entries]
    if english is not None:
        d["english"] = english
    p = tmp_path / "g65_selection.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(hisn, "SELECTION", p)
    store = tmp_path / "g65_store" / "entries.json"
    monkeypatch.setattr(hisn, "store_path", lambda: store)
    return d, store


#  G74: the Owner's recorded selection (the laptop run of 2026-12-22, FU-2884), held to its rules by its numbers
OWNERS_RUN = {"on": "2026-12-22", "entries": 150, "topics": 132, "core_topics": 32, "core_entries": 50,
              "criteria_matched": 14}
_TOP_KEYS = {"about", "collection", "source_row", "provider", "collection_size", "cap", "cap_reasoning",
             "core_topic_cap", "other_topic_cap", "per_topic_reasoning", "criteria", "english", "topics", "entries",
             "changed_by"}
_ENGLISH_KEYS = {"review_accounts", "review_ruling", "public", "public_ruling", "why"}
_CRITERIA_KEYS = {"ruling", "reasoning", "coverage", "order", "topics", "max_entries", "max_per_core_topic",
                  "max_per_other_topic", "source_topics", "prefer", "how_matched", "scholar_confirms", "adopted_by"}


def owners_selection(sel=None):
    """G74: the tree's selection is the Owner's recorded one and holds to its rules, checked here on its own terms as
    well as by the record's check: references only (no field beyond a reference, its topic, its date and its chooser;
    no Arabic anywhere in the file); each reference one entry, 1 to 267 or 75a, named once; every one of the 132 topics
    once (hisn-topic-<n>, source topic n, no scholar yet, labelled in the criteria's words or by its number only);
    every topic covered, a core topic holding at most 3 and any other exactly 1; the run's counts (150 entries, 32 core
    topics holding 50, all 14 criteria topics matched, none by more than 3 topics of the source); the English still
    closed to the public. Returns the selection."""
    from agentic_core.religious_domain.worship import hisn
    tree = ROOT / "docs/HISN_SELECTION.json"
    raw = tree.read_text(encoding="utf-8")
    assert not _ARABIC.search(raw), "Arabic script in the selection"
    assert raw.isascii(), "a script other than plain ASCII in the selection (no text of an entry, in any script)"
    sel = hisn.read_selection(tree) if sel is None else sel
    hisn.check(sel)
    assert set(sel) == _TOP_KEYS, sorted(set(sel) ^ _TOP_KEYS)
    assert json.dumps(sel, ensure_ascii=False).isascii(), "a script other than ASCII in the selection (escaped)"
    #  G74 review 1: no text tucked under a nested key either (the record's check leaves these blocks open)
    assert set(sel["english"]) == _ENGLISH_KEYS and set(sel["english"]["review_ruling"]) == {"by", "on"}, \
        sorted(set(sel["english"]) ^ _ENGLISH_KEYS)
    assert set(sel["criteria"]) == _CRITERIA_KEYS and set(sel["criteria"]["ruling"]) == {"by", "on", "words"}, \
        sorted(set(sel["criteria"]) ^ _CRITERIA_KEYS)
    assert all(set(t) == {"id", "label", "match"} for t in sel["criteria"]["topics"])
    assert set(sel["collection_size"]) == {"topics", "entries"}
    crit = {t["id"]: t["label"] for t in sel["criteria"]["topics"]}
    topics, entries = sel["topics"], sel["entries"]
    assert len(topics) == OWNERS_RUN["topics"] == sel["collection_size"]["topics"]
    assert sorted(t["source_topic"] for t in topics) == list(range(1, 133))
    for t in topics:
        n = t["source_topic"]
        assert set(t) == {"id", "version", "label", "scholar", "source_topic", "core"}, t
        assert (t["id"], t["version"], t["scholar"]) == (f"hisn-topic-{n}", 1, ""), t
        want = f"{crit[t['core']]} (topic {n})" if t["core"] is not None else f"Hisn al-Muslim, topic {n}"
        assert t["label"] == want, t
    assert len(entries) == OWNERS_RUN["entries"] == sel["cap"]
    refs = [e["ref"] for e in entries]
    assert len(set(refs)) == len(refs), "an entry named twice"
    for e in entries:
        assert set(e) == {"ref", "topic_id", "chosen_on", "chosen_by"}, e
        m = re.fullmatch(r"hisn:([1-9][0-9]{0,2}|75a)", e["ref"])
        assert m and (m.group(1) == "75a" or int(m.group(1)) <= 267), e["ref"]
        assert e["chosen_on"] == OWNERS_RUN["on"] and \
            e["chosen_by"] == "the Owner's rulings of 2026-12-18, by their criteria (scripts/hisn_select.py)", e
    per = {t["id"]: 0 for t in topics}
    for e in entries:
        per[e["topic_id"]] += 1                          # a topic outside the 132 is a KeyError: red
    core = [t for t in topics if t["core"] is not None]
    for t in topics:
        cap = sel["core_topic_cap"] if t["core"] is not None else sel["other_topic_cap"]
        assert 1 <= per[t["id"]] <= cap and (t["core"] is not None or per[t["id"]] == 1), (t["id"], per[t["id"]])
    assert (len(core), sum(per[t["id"]] for t in core)) == (OWNERS_RUN["core_topics"], OWNERS_RUN["core_entries"])
    matched = [t["core"] for t in core]
    assert set(matched) == set(crit) and len(crit) == OWNERS_RUN["criteria_matched"]
    assert max(matched.count(c) for c in crit) <= 3
    assert (sel["english"]["public"], sel["english"]["public_ruling"]) == (False, None)
    return sel


def empty_copy():
    """G74: the tree's record with its topics and entries emptied, as text: where a test drives the selector (which
    writes only into an empty selection) or builds its own selection, it starts from this, never the Owner's."""
    d = json.loads((ROOT / "docs/HISN_SELECTION.json").read_text(encoding="utf-8"))
    d["topics"], d["entries"] = [], []
    return json.dumps(d, indent=1) + "\n"


def _gate(monkeypatch, tmp_path, decided=True):
    """The registers as the Owner would leave them once fetching is admitted (tmp copies; the tree's say it is not):
    the PERMITTED_USE row given admission with a dated decision of the Owner's. Fresh egress state and counts."""
    from agentic_core.ai import use_register
    from agentic_core.science import egress
    uses = json.loads((ROOT / "docs/PERMITTED_USE.json").read_text(encoding="utf-8"))
    for r in uses["rows"]:
        if r["id"] == "retrieval_sunnah_hisn" and decided:
            r.update(admission=True, admission_decision={"by": "the Owner", "on": "2026-12-18"})
    d = tmp_path / "g65_registers"
    d.mkdir(exist_ok=True)
    (d / "PERMITTED_USE.json").write_text(json.dumps(uses, indent=1), encoding="utf-8")
    monkeypatch.setattr(use_register, "PERMITTED_USE", d / "PERMITTED_USE.json")
    monkeypatch.setattr(egress, "_BUCKETS", {})
    monkeypatch.setattr(egress, "_CIRCUITS", {})
    counts = tmp_path / "g65_counts" / "egress_counts.json"
    monkeypatch.setattr(egress, "counts_path", lambda: counts)
    monkeypatch.setattr(egress, "_sleep", lambda s: None)
    facts = []
    monkeypatch.setattr(egress, "_fact", lambda *a, **k: facts.append(json.dumps([str(x) for x in a])))
    return egress, facts


#  the stand-in's made-up source: ONE book holding 132 chapters (G67: the topics are its chapters; titles in placeholder
#  words, some carrying the criteria's match words), its 268 entries 1 to 267 and "75a" (no 268), each in one chapter
#  by its chapterId, in the source's order, and the made-up length of each core chapter's placeholder Arabic: no real
#  title or text of the source
_TITLES = {1: "made-up when waking", 2: "made-up before sleep", 3: "made-up morning and evening",
           4: "made-up leaving the home", 5: "made-up eating", 6: "made-up travel", 7: "made-up travel again",
           8: "made-up travel third", 9: "made-up travel fourth", 10: "made-up istikhara"}
_RANGES = {**{k: (5 * k - 4, 5 * k) for k in range(1, 6)}, 6: (26, 28), 7: (29, 31), 8: (32, 34), 9: (35, 37),
           10: (38, 39), **{n: (40 + 2 * (n - 11), 41 + 2 * (n - 11)) for n in range(11, 117)},
           **{n: (n + 135, n + 135) for n in range(117, 133)}}


def _ids(n):
    lo, hi = _RANGES[n]
    out = []
    for k in range(lo, hi + 1):
        out.append(str(k))
        if k == 75:
            out.append("75a")
    return out


TOPIC_INDEX = [(n, _TITLES.get(n, f"made-up topic {n}"), _ids(n)) for n in range(1, 133)]
SOURCE_ORDER = [(e, n) for n, _t, ids in TOPIC_INDEX for e in ids]
TOPIC_ENTRIES = {1: [(1, 40), (2, 10), (3, 30), (4, 5), (5, 50)],
                 2: [(6, 20), (7, 25), (8, 5), (9, 50), (10, 15)], 3: [(n, 100 - n) for n in range(11, 16)],
                 4: [(n, 9) for n in range(16, 21)], 5: [(21, 7), (22, 3), (23, 9), (24, 9), (25, 9)],
                 6: [(26, 1), (27, 1), (28, 1)], 7: [(29, 1), (30, 1), (31, 1)], 8: [(32, 1), (33, 1), (34, 1)],
                 9: [(35, 1), (36, 1), (37, 1)], 10: [(38, 12), (39, 6)]}
_SIZE = {str(x): sz for rows in TOPIC_ENTRIES.values() for x, sz in rows}


def _paged(items, q):
    """A page as the published source pages (limit capped at 100; page from 1; next null at the end)."""
    limit, page = min(int(q.get("limit", "50")), 100), int(q.get("page", "1"))
    part = items[(page - 1) * limit:page * limit]
    return {"data": part, "total": len(items), "limit": limit, "previous": page - 1 or None,
            "next": page + 1 if page * limit < len(items) else None}


def chapter_item(n, t):
    return {"bookNumber": "1", "chapterId": f"{n}.00", "chapter": [
        {"lang": "en", "chapterNumber": str(n), "chapterTitle": t, "intro": None, "ending": None},
        {"lang": "ar", "chapterNumber": str(n), "chapterTitle": "made-up", "intro": None, "ending": None}]}


def entry_item(e, n):
    return {"collection": "hisn", "bookNumber": "1", "chapterId": f"{n}.00", "hadithNumber": e, "hadith": [
        {"lang": "en", "chapterNumber": str(n), "chapterTitle": "made-up", "urn": 1, "body":
         f"made-up english placeholder {e}", "grades": []},
        {"lang": "ar", "chapterNumber": str(n), "chapterTitle": "made-up", "urn": 2, "body": "x" * _SIZE.get(e, 1),
         "grades": []}]}


BOOKS = {"data": [{"bookNumber": "1", "book": [{"lang": "en", "name": "made-up book"}, {"lang": "ar", "name": None}],
                   "hadithStartNumber": 1, "hadithEndNumber": 267, "numberOfHadith": 268}],
         "total": 1, "limit": 100, "previous": None, "next": None}


class _StandIn:
    """A stand-in for the source's API on the loopback (127.0.0.1 only): answers made-up placeholder words for any
    entry number, and records each path and each key header it was sent."""

    def __init__(self):
        seen = self.seen = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):              # noqa: N802
                seen.append((self.path, self.headers.get("X-API-Key")))
                path = self.path.split("?")[0]
                q = dict(urllib.parse.parse_qsl(self.path.partition("?")[2]))
                m = re.fullmatch(r"/v1/collections/hisn/hadiths/(\d+|75a)", path)
                if path == "/v1/collections/hisn/books":
                    return self._json(BOOKS)
                if path == "/v1/collections/hisn/books/1/chapters":
                    return self._json(_paged([chapter_item(n, t) for n, t, _i in TOPIC_INDEX], q))
                if path == "/v1/collections/hisn/books/1/hadiths":
                    return self._json(_paged([entry_item(e, n) for e, n in SOURCE_ORDER], q))
                if not m:
                    self.send_response(404)
                    self.end_headers()
                    return
                n = m.group(1)
                body = json.dumps({"collection": "hisn", "hadithNumber": n, "hadith": [
                    {"lang": "en", "body": f"made-up english placeholder {n}"},
                    {"lang": "ar", "body": f"made-up arabic placeholder {n}"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _json(self, obj):
                body = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def transport(self):
        import httpx
        inner = httpx.HTTPTransport()
        port = self.port

        class Forward(httpx.BaseTransport):
            def handle_request(self, request):
                url = httpx.URL(scheme="http", host="127.0.0.1", port=port, path=request.url.path)
                if request.url.query:                               # G66: the page asked reaches the stand-in
                    url = url.copy_with(query=request.url.query)
                return inner.handle_request(httpx.Request(request.method, url, headers=request.headers))
        return Forward()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def _approve(monkeypatch, approved):
    from agentic_core.api import scholar_review as sr
    #  G81 (FU-2154), CHANGED ON PURPOSE: an approval carries the fingerprint of the text the scholar was shown, as
    #  decide() now records it; one without it is withheld (APPROVED_UNSEEN)
    recs = {k: {"state": sr.APPROVED, "body": b, "body_hash": sr.body_hash(b), "reviewer_id": "g65-scholar",
                "reviewed_at": "2026-12-18T00:00:00Z", "seen_hash": sr.body_hash(b)} for k, b in approved.items()}
    monkeypatch.setattr(sr, "roster", lambda: {"g65-scholar": {"name": "A Made-up Scholar"}})
    monkeypatch.setattr(sr, "_load", lambda p: recs)


# ── the source row and the registers ─────────────────────────────────────────────────────────────────────────────────
def test_g65_source_row_records_the_answer_as_read_and_the_host_is_an_outbound_source_off_by_default():
    """L1 the SOURCES row: current, read on 2026-12-18 by the Owner from the maintainer's email (named so, no person, no
    address); permits a stored selection shown verbatim with credit and link, paid use no change; not the whole
    collection; the translator and rights holder not read. L2 the host registered as an outbound source and OFF: the
    PERMITTED_USE row held with admission false; the operating row in the source-fetch lane, base https on the row's
    hosts, its key read from the environment; the register check finds no problem and no host reached that is not
    permitted; no tracked file sets SOURCE_FETCH, and the code names neither host."""
    import importlib.util
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]}
    r = rows["sunnah-com-hisn-al-muslim"]
    assert (r["status"], r["read_on"]) == ("current", "2026-12-18"), r
    assert r["read_by"].startswith("the Owner, from the sunnah.com API maintainer's answer by email"), r["read_by"]
    text = json.dumps(r)
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text), "an email address in the row"
    assert "store a selection" in r["permits"][0] and "word for word" in r["permits"][0] and "Sunnah.com" in r["permits"][0]
    assert "link to each entry" in r["permits"][0] and "paid use does not change it" in r["permits"][1]
    assert "whole collection" in r["not_permitted"][0]
    assert "translated the English" in r["not_read"] and "rights" in r["not_read"]
    uses = {u["id"]: u for u in json.loads((ROOT / "docs/PERMITTED_USE.json").read_text(encoding="utf-8"))["rows"]}
    u = uses["retrieval_sunnah_hisn"]
    assert (u["type"], u["admission"], u["status"]) == ("retrieval, not a model", False, "held") and \
        "admission_decision" not in u
    ops = {o["id"]: o for o in json.loads((ROOT / "docs/SCHOLARLY_PROVIDERS.json").read_text(encoding="utf-8"))["rows"]}
    o = ops["retrieval_sunnah_hisn"]
    assert (o["lane"], o["auth"], o["key_env"]) == ("source_fetch", "key_from_secret", "SUNNAH_API_KEY")
    #  G67: the one book, its chapters (the topics) and its entries, each list in pages of 100 (the published source's
    #  cap), the page a whole number from 1 to 3; an entry 1 to 267 or 75a
    assert sorted(o["operations"]) == ["hisn_book_entries", "hisn_books", "hisn_entry", "hisn_topics"]
    assert o["operations"]["hisn_entry"]["path_params"] == {"number": "int:1-267+75a"}
    assert "path_params" not in o["operations"]["hisn_books"] and "query" not in o["operations"]["hisn_books"]
    for op in ("hisn_topics", "hisn_book_entries"):
        assert o["operations"][op]["path_params"] == {"book": "int:0-99"} and \
            o["operations"][op]["query"] == {"page": "int:1-3"} and o["operations"][op]["fixed"] == {"limit": "100"}
    spec = importlib.util.spec_from_file_location("_g65_sources_check", ROOT / "scripts/sources_check.py")
    sc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sc)
    res = sc.check(sc.load())
    assert res["scholarly_problems"] == [] and res["not_to_be_used_but_reached"] == [] and not res["row_problems"], res
    for f in list((ROOT / "agentic_core").rglob("*.py")) + list((ROOT / "apps/workstation-superapp/src").rglob("*.ts*")):
        t = f.read_text(encoding="utf-8", errors="replace")
        assert "sunnah.com/" not in t.lower() and "api.sunnah.com" not in t.lower(), ("the code names the host", f)
        assert not re.search(r"SOURCE_FETCH['\"]?\]?\s*=\s*['\"]true", t), ("a tracked file sets SOURCE_FETCH", f)
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert re.search(r"^# SOURCE_FETCH=false$", env, re.M) and not re.search(r"^SOURCE_FETCH", env, re.M)
    assert not re.search(r"^SUNNAH_API_KEY", env, re.M)


# ── the selection ────────────────────────────────────────────────────────────────────────────────────────────────────
def _topics132(crit):
    """132 made-up topics, one per topic of the source; the first 14 core (one per criteria topic), the rest not."""
    ids = [t["id"] for t in crit["topics"]]
    return [{"id": f"hisn-topic-{n}", "version": 1, "label": f"made-up topic {n}", "scholar": "",
             "source_topic": n, "core": ids[n - 1] if n <= len(ids) else None} for n in range(1, 133)]


def test_g65_selection_lists_references_only_is_empty_and_refuses_more_than_its_cap_or_a_topic_wholesale(
        tmp_path, monkeypatch):
    """L1 the tree's selection (G74: the Owner's run of 2026-12-22, owners_selection) is references only, its cap 150 of 268 (the Owner's ruling "utilise all as
    appropriate"), 3 a core topic and 1 any other, with its reasoning. L2 one entry at a time: a range, a chapter, a
    wildcard, a list, the collection, a number past the collection and an entry twice are refused. L3 a second entry
    under a topic that is not core is refused; a fourth under a core topic is refused; every topic covered and the
    core topics filled to 150 holds; a 151st entry is refused, and the whole collection (268) is refused as such.
    L4 an entry carrying text (any field beyond its reference, topic, date and chooser) is refused; the old 60/5 caps
    and a topic outside the source's 132 or named twice are refused."""
    from agentic_core.religious_domain.worship import hisn
    sel = owners_selection()                             # G74: the Owner's recorded run, held to its rules
    assert (sel["cap"], hisn.CAP) == (150, 150) < (268, 268)
    assert (sel["core_topic_cap"], sel["other_topic_cap"]) == (3, 1) and "per_topic_cap" not in sel
    assert sel["collection_size"] == {"topics": 132, "entries": 268} and "never the whole collection" in \
        sel["cap_reasoning"] and "FU-2883" in sel["cap_reasoning"]
    s = dict(sel, topics=_topics132(sel["criteria"]), entries=[])
    for bad in ("hisn:1-10", "hisn:chapter:3", "hisn:*", "hisn", ["hisn:1", "hisn:2"], "hisn:0", "hisn:268",
                "hisn:269", "hisn:75A", "hisn:76a", "hisn:75b",
                "hisn:01", "bukhari:1", " hisn:1"):
        try:
            hisn.add_entry(s, bad, "hisn-topic-1", "2026-12-18", "made-up")
        except hisn.Malformed as exc:
            assert str(exc) == hisn.WHOLESALE, (bad, exc)
        else:
            raise AssertionError(("L2: added", bad))
    s1 = hisn.add_entry(s, "hisn:1", "hisn-topic-1", "2026-12-18", "made-up")
    try:
        hisn.add_entry(s1, "hisn:1", "hisn-topic-2", "2026-12-18", "made-up")
        raise AssertionError("L2: an entry twice")
    except hisn.Malformed as exc:
        assert str(exc) == hisn.TWICE
    #  L3: one per topic (coverage), then the 14 core topics to 3 each: 132 + 18 = 150
    n, cur = 1, dict(s)
    for t in range(1, 133):
        cur = hisn.add_entry(cur, f"hisn:{n}", f"hisn-topic-{t}", "2026-12-18", "made-up")
        n += 1
    try:
        hisn.add_entry(cur, f"hisn:{n}", "hisn-topic-100", "2026-12-18", "made-up")
        raise AssertionError("L3: a second entry under a topic that is not core")
    except hisn.Malformed as exc:
        assert str(exc) == hisn.OVER_TOPIC.format(cap=1)
    for t in range(1, 10):
        for _ in range(2):
            cur = hisn.add_entry(cur, f"hisn:{n}", f"hisn-topic-{t}", "2026-12-18", "made-up")
            n += 1
        if t == 1:
            try:
                hisn.add_entry(cur, "hisn:267", "hisn-topic-1", "2026-12-18", "made-up")
                raise AssertionError("L3: a fourth under a core topic")
            except hisn.Malformed as exc:
                assert str(exc) == hisn.OVER_TOPIC.format(cap=3)
    assert len(cur["entries"]) == 150
    try:
        hisn.add_entry(cur, f"hisn:{n}", "hisn-topic-12", "2026-12-18", "made-up")
        raise AssertionError("L3: a 151st entry")
    except hisn.Malformed as exc:
        assert str(exc) == hisn.OVER_CAP.format(cap=150)
    whole = json.loads(json.dumps(cur))
    whole["entries"] = [{"ref": f"hisn:{k}", "topic_id": "hisn-topic-1", "chosen_on": "2026-12-18", "chosen_by": "x"}
                        for k in range(1, 269)]
    try:
        hisn.check(whole)
        raise AssertionError("L3: the whole collection")
    except hisn.Malformed as exc:
        assert str(exc) == hisn.WHOLE
    for doc in (dict(cur, cap=268), dict(cur, cap=60), dict(cur, core_topic_cap=5), dict(cur, per_topic_cap=5),
                dict(cur, topics=cur["topics"] + [dict(cur["topics"][0], id="made-up-133", source_topic=133)]),
                dict(cur, topics=cur["topics"] + [dict(cur["topics"][0], id="made-up-dup")])):
        try:
            hisn.check(doc)
            raise AssertionError("L4: passed")
        except hisn.Malformed:
            pass
    texty = json.loads(json.dumps(cur))
    texty["entries"][0]["text"] = "made-up words"
    try:
        hisn.check(texty)
        raise AssertionError("L4: an entry carrying text")
    except hisn.Malformed:
        pass
    p = tmp_path / "sel.json"
    hisn.write_selection(cur, p)
    assert len(hisn.read_selection(p)["entries"]) == 150


def test_g65_selection_criteria_are_the_owners_ruling_and_bind_its_topics():
    """The rider (the Owner's rulings of 2026-12-18, ~17:10 and "utilise all as appropriate"). L1 the record's criteria
    block is the Owner's dated ruling with its reasoning ("the source permits a selection, not the whole collection;
    this covers every topic"): every one of the 132 topics covered by its single most commonly used entry; the
    daily-essentials topics in the ruling's order (waking and sleeping ... guidance (istikhara)) up to 3 each; at most
    150; the shorter commonly used entries preferred; a scholar confirming before the public release; the references
    the Owner's run of 2026-12-22 chose by them (G74), held to their rules. L2 the criteria are checked: a block not the Owner's, caps not the module's (the old 60/5 among them), no
    reasoning, no coverage, no topic or a topic without its match words is refused. L3 a core topic names a criteria
    topic; its scholar may be empty (named when a scholar confirms) and is never shown to the public without approval."""
    from agentic_core.religious_domain.worship import hisn
    sel = hisn.read_selection()
    c = sel["criteria"]
    assert (c["ruling"]["by"], c["ruling"]["on"], c["max_entries"], c["max_per_core_topic"], c["max_per_other_topic"],
            c["source_topics"]) == ("the Owner", "2026-12-18", 150, 3, 1, 132)
    assert c["reasoning"].startswith("the source permits a selection, not the whole collection; this covers every topic")
    assert "every one of the source's 132 topics" in c["coverage"] and "most commonly used" in c["coverage"]
    assert [t["label"] for t in c["topics"]] == [
        "Waking and sleeping", "Morning and evening", "Entering and leaving the home",
        "The mosque and the call to prayer", "After prayer", "Eating and drinking", "Dressing", "The toilet", "Travel",
        "Distress and anxiety", "Illness and visiting the sick", "Seeking forgiveness", "Parents and family",
        "Guidance (istikhara)"]
    assert "coverage first" in c["order"] and "shorter, commonly used" in c["prefer"]
    assert "before the public release" in c["scholar_confirms"] and "never read" in c["how_matched"]
    owners_selection(sel)                                # G74: the Owner's run of 2026-12-22 under these criteria
    for bad in (dict(c, ruling={"by": "a machine", "on": "2026-12-18"}), dict(c, max_entries=60),
                dict(c, max_entries=268), dict(c, max_per_core_topic=5), dict(c, max_per_topic=5),
                dict(c, reasoning="made-up"), dict(c, coverage=""), dict(c, topics=[]), dict(c, prefer=""),
                dict(c, topics=[{"id": "x", "label": "made-up"}]),
                dict(c, topics=c["topics"] + [{"id": "x", "label": "made-up", "match": ["*"]}])):
        try:
            hisn.check(dict(sel, criteria=bad))
            raise AssertionError(("L2: criteria passed", bad))
        except hisn.Malformed:
            pass
    stray = dict(sel, topics=[{"id": "hisn-topic-9", "version": 1, "label": "made-up", "scholar": "",
                               "source_topic": 9, "core": "made-up-other"}])
    try:
        hisn.check(stray)
        raise AssertionError("L3: a core topic outside the criteria")
    except hisn.Malformed:
        pass
    ok = dict(sel, topics=[{"id": "hisn-topic-9", "version": 1, "label": "Travel (topic 9)", "scholar": "",
                            "source_topic": 9, "core": "travel"}],
              entries=[{"ref": "hisn:7", "topic_id": "hisn-topic-9", "chosen_on": "2026-12-18", "chosen_by": "made-up"}])
    assert hisn.check(ok)["topics"][0]["scholar"] == ""


def test_g65_english_two_gates_review_accounts_now_the_public_only_on_fu_3400_or_the_owners_ruling():
    """The rider. L1 the tree's record: gate 1 (review accounts) OPEN on the Owner's dated ruling of 2026-12-18; gate 2
    (the public) CLOSED, no ruling; the old single switch ("shown") is refused. L2 gate 1 needs the Owner's dated
    ruling; gate 2 opens only with public true AND the Owner's dated record with its basis (FU-2883 answered, or the
    Owner's ruling): true alone, a ruling not the Owner's, undated or without a basis keeps it shut."""
    from agentic_core.religious_domain.worship import hisn
    sel = hisn.read_selection()
    e = sel["english"]
    assert (e["review_accounts"], e["review_ruling"], e["public"], e["public_ruling"]) == (
        True, {"by": "the Owner", "on": "2026-12-18"}, False, None)
    assert hisn.english_for_review(sel) is True and hisn.english_public(sel) is False
    assert "FU-2883" in e["why"] and "never altered or generated" in e["why"]
    try:
        hisn.check(dict(sel, english=dict(e, shown=True)))
        raise AssertionError("L1: the old switch")
    except hisn.Malformed:
        pass
    assert not hisn.english_for_review(dict(sel, english=dict(e, review_ruling=None)))
    assert not hisn.english_for_review(dict(sel, english=dict(e, review_accounts=False)))
    good = {"by": "the Owner", "on": "2027-01-10", "basis": "FU-2883 answered: made-up record"}
    for rul, pub in ((None, True), (good, False), (dict(good, by="a machine"), True), (dict(good, on="soon"), True),
                     (dict(good, basis=" "), True), ({"by": "the Owner", "on": "2027-01-10"}, True)):
        assert not hisn.english_public(dict(sel, english=dict(e, public=pub, public_ruling=rul))), (rul, pub)
    assert hisn.english_public(dict(sel, english=dict(e, public=True, public_ruling=good)))


# ── the fetch ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g65_fetch_runs_only_on_the_worker_or_server_by_reference_through_the_one_gate_and_keeps_no_key(
        client, monkeypatch, tmp_path, caplog, capsys):
    """L1 refused in a learner-facing process (the web application is loaded in this one), before anything is sent.
    L2 refused on a machine that is neither the worker nor the server. L3 the setting off: SOURCE_OFF; on, with the
    tree's registers (admission false): NO_DECISION; the Owner's stop of everything refuses it; a scholarly request
    never admits this row. L4 admitted (tmp registers), against the stand-in on the loopback: only the selection's
    entries are asked for, one each, by number; the key reaches the stand-in in its header and nowhere else (not the
    store, a fact, a log, the command's output); the store keeps reference, link, credit, time and the Arabic exactly as
    answered with its digest, and the English exactly as answered with its digest (the Owner's ruling of 2026-12-18: the
    English is included; who sees it is decided at display). L5 a learner's request for duas never fetches."""
    import logging
    from agentic_core.religious_domain.worship import hisn, hisn_fetch
    caplog.set_level(logging.DEBUG)
    _selection(tmp_path, monkeypatch, [7, 12])
    egress, facts = _gate(monkeypatch, tmp_path)
    stand = _StandIn()
    try:
        monkeypatch.setattr(egress, "_TRANSPORT", stand.transport())
        monkeypatch.setenv("SOURCE_FETCH", "true")
        monkeypatch.setenv("WS_LOOP_WORKER", "on")
        monkeypatch.setenv("SUNNAH_API_KEY", KEY)
        who = {"username": "g65-owner"}
        #  L1
        assert egress.learner_facing_process() is True
        assert hisn_fetch.run(who)["said"] == hisn_fetch.NOT_HERE
        assert egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 7}, principal=who)["said"] == \
            egress.SOURCE_LEARNER
        assert stand.seen == []
        monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
        #  L2
        monkeypatch.delenv("WS_LOOP_WORKER")
        monkeypatch.delenv("WS_MACHINE_ROLE", raising=False)
        assert hisn_fetch.run(who)["said"] == hisn_fetch.NOT_HERE and stand.seen == []
        monkeypatch.setenv("WS_MACHINE_ROLE", "release")
        assert hisn_fetch.where_refused() is None
        monkeypatch.delenv("WS_MACHINE_ROLE")
        monkeypatch.setenv("WS_LOOP_WORKER", "on")
        #  L3
        for v in ("True", " true", "false", ""):
            monkeypatch.setenv("SOURCE_FETCH", v)
            assert egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 7}, principal=who)["said"] == \
                egress.SOURCE_OFF
        monkeypatch.setenv("SOURCE_FETCH", "true")
        _gate(monkeypatch, tmp_path, decided=False)
        assert egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 7}, principal=who)["said"] == \
            egress.NO_DECISION
        egress, facts = _gate(monkeypatch, tmp_path)
        from agentic_core.interop import admit
        monkeypatch.setattr(admit, "outbound_refusal", lambda: "made-up: the Owner stopped everything")
        assert egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 7}, principal=who)["said"] == \
            "made-up: the Owner stopped everything"
        monkeypatch.setattr(admit, "outbound_refusal", lambda: None)
        monkeypatch.setenv("SCHOLARLY_RETRIEVAL", "true")
        assert egress.admitted(hisn.PROVIDER) == (False, egress.NO_ROW)
        assert egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": "7 or text"}, principal=who)["ok"] is False
        assert egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 7}, principal=None)["said"] == \
            egress.NO_PRINCIPAL
        real_rows = egress.operating_rows()
        texty = json.loads(json.dumps(real_rows))
        texty[hisn.PROVIDER]["operations"]["hisn_entry"]["query"] = {"q": "text"}
        monkeypatch.setattr(egress, "operating_rows", lambda: texty)
        assert egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 7, "q": "made-up words"},
                                   principal=who)["said"] == egress.SOURCE_PARAMS_ONLY
        monkeypatch.setattr(egress, "operating_rows", lambda: real_rows)
        assert stand.seen == []
        #  L4
        assert hisn_fetch.main(["--as", "g65-owner"]) == 0
        assert sorted(p for p, _k in stand.seen) == ["/v1/collections/hisn/hadiths/12", "/v1/collections/hisn/hadiths/7"]
        assert {k for _p, k in stand.seen} == {KEY}
        kept = hisn.read_store()
        assert sorted(kept) == ["12", "7"]
        e = kept["7"]
        assert (e["ref"], e["number"], e["arabic"], e["english"], e["credit"]) == \
            ("hisn:7", 7, "made-up arabic placeholder 7", "made-up english placeholder 7", "Sunnah.com"), e
        assert e["english_sha256"] == hisn.digest(e["english"])
        assert e["link"] == "https://sunnah.com/hisn:7" and e["arabic_sha256"] == hisn.digest(e["arabic"])
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", e["fetched_at"])
        out = capsys.readouterr()
        raw = hisn.store_path().read_text(encoding="utf-8")
        for where, text in (("store", raw), ("facts", "\n".join(facts)), ("log", caplog.text),
                            ("output", out.out + out.err)):
            assert KEY not in text, ("the key reached", where)
        #  L5
        calls = []
        monkeypatch.setattr(egress, "fetch_source", lambda *a, **k: calls.append(a) or {"ok": False})
        mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
        assert client.get(f"{Q}/worship/duas", headers=H["la"]).status_code == 200
        assert client.get(f"{Q}/worship/duas?dua_topic=mu-topic", headers=H["la"]).status_code in (200, 404)
        assert calls == [], "a learner's request fetched"
    finally:
        stand.close()


# ── the duas shown ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_g65_duas_by_topic_are_shown_word_for_word_from_the_store_only_as_a_scholar_approved_their_digest(
        client, monkeypatch, tmp_path):
    """L1 fails closed: an empty selection (NO_SELECTION); entries chosen and no text kept (NOTHING_STORED); a topic of
    duas then is 404. L2 text kept, roster empty: the PUBLIC is shown no topic and no dua (H09); a review account (the
    route, H09's reviewer view) sees the topic and each entry labelled "awaiting scholar approval", the Arabic and the
    English each exactly as stored. L3 the topic and an entry's exact text approved at its digest-bound key: the public
    is shown that entry word for word with its reference, "Sunnah.com" and its link, the English held back and said so;
    the entry not approved is not shown to the public and is awaiting for the review account, which sees the English
    beside the Arabic. L4 the kept text changed: its key changes, the public sees nothing, the review account sees it
    awaiting. L5 no model is asked on any of it."""
    import importlib
    from agentic_core.ai import gateway as _gwm
    from agentic_core.religious_domain.worship import duas as DU
    from agentic_core.religious_domain.worship import hisn
    _orc = importlib.import_module("agentic_core.ai.native.orchestrator")
    calls = []
    monkeypatch.setattr(_orc.native_engine, "generate", lambda *a, **kw: calls.append(a) or "")
    real_qm = type(_gwm.gateway).query_meta

    async def _qm(self, *a, **kw):
        calls.append(a)
        return await real_qm(self, *a, **kw)
    monkeypatch.setattr(type(_gwm.gateway), "query_meta", _qm)
    mods, N, H, pw = _w1905_setup(client, monkeypatch, tmp_path)
    LA = H["la"]                                   # a review account: H09's reviewer view
    #  L1
    _selection(tmp_path, monkeypatch, [])
    got = client.get(f"{Q}/worship/duas", headers=LA).json()
    assert (got["duas"], got["duas_said"]) == ([], DU.NO_SELECTION), got
    _selection(tmp_path, monkeypatch, [7, 12])
    got = client.get(f"{Q}/worship/duas", headers=LA).json()
    assert (got["duas"], got["duas_said"], got["dua_topics"]) == ([], DU.NOTHING_STORED, []), got
    assert client.get(f"{Q}/worship/duas?dua_topic=mu-topic", headers=LA).status_code == 404
    sel, _store = _selection(tmp_path, monkeypatch, [7, 12])
    recs = [{"ref": f"hisn:{n}", "number": n, "link": f"https://sunnah.com/hisn:{n}", "credit": "Sunnah.com",
             "fetched_at": "2026-12-18T10:00:00Z", "arabic": f"made-up arabic placeholder {n}",
             "arabic_sha256": hisn.digest(f"made-up arabic placeholder {n}"),
             "english": f"made-up english placeholder {n}",
             "english_sha256": hisn.digest(f"made-up english placeholder {n}")} for n in (7, 12)]
    assert hisn.put_entries(recs, sel) == 2
    #  L2
    pub = DU.answer(False)
    assert pub["dua_topics"] == [] and pub["duas"] == [] and pub["duas_said"] == DU.NO_DUA_TOPICS, pub
    try:
        DU.answer(False, dua_topic="mu-topic")
        raise AssertionError("L2: the public reached an unapproved topic")
    except Exception as exc:                        # noqa: BLE001 - HTTPException 404
        assert getattr(exc, "status_code", None) == 404
    got = client.get(f"{Q}/worship/duas?dua_topic=mu-topic", headers=LA).json()
    assert [t.get("awaiting") for t in got["dua_topics"]] == [DU.AWAITING], got
    assert [(d["dua_id"], d["arabic"], d["english"], d["awaiting"], d["approved"]) for d in got["duas"]] == [
        ("hisn:7", "made-up arabic placeholder 7", "made-up english placeholder 7", "awaiting scholar approval", False),
        ("hisn:12", "made-up arabic placeholder 12", "made-up english placeholder 12", "awaiting scholar approval",
         False)], got
    assert got["english_said"] == DU.ENGLISH_REVIEW_ONLY
    #  L3
    k7 = hisn.review_key(recs[0], False)
    assert k7 == f"hisn-dua:7:{hisn.digest('made-up arabic placeholder 7')[:16]}"
    _approve(monkeypatch, {"dua-topic:mu-topic:v1": "made-up topic of duas", k7: "made-up arabic placeholder 7"})
    pub = DU.answer(False)
    assert [t["topic_id"] for t in pub["dua_topics"]] == ["mu-topic"] and pub["duas"] == [], pub
    pub = DU.answer(False, dua_topic="mu-topic")
    assert [(d["dua_id"], d["arabic"], d["credit"], d["link"], d["english"], d["approved"]) for d in pub["duas"]] == \
        [("hisn:7", "made-up arabic placeholder 7", "Sunnah.com", "https://sunnah.com/hisn:7", None, True)], pub
    assert "awaiting" not in pub["duas"][0] and pub["dua_drafts"] == []
    assert pub["duas"][0]["reference"] == "Hisn al-Muslim 7 (hisn:7)" and pub["english_said"] == DU.ENGLISH_HELD
    got = client.get(f"{Q}/worship/duas?dua_topic=mu-topic", headers=LA).json()
    assert [(d["dua_id"], d["approved"], d.get("awaiting"), d["english"]) for d in got["duas"]] == [
        ("hisn:7", True, None, "made-up english placeholder 7"),
        ("hisn:12", False, DU.AWAITING, "made-up english placeholder 12")], got
    assert client.get(f"{Q}/worship/duas?dua_topic=other", headers=LA).status_code == 404
    #  L4
    changed = dict(recs[0], arabic="made-up arabic placeholder 7, changed",
                   arabic_sha256=hisn.digest("made-up arabic placeholder 7, changed"))
    hisn.put_entries([changed], sel)
    assert hisn.review_key(changed, False) != k7
    assert DU.answer(False, dua_topic="mu-topic")["duas"] == []
    got = client.get(f"{Q}/worship/duas?dua_topic=mu-topic", headers=LA).json()
    assert [d.get("awaiting") for d in got["duas"]] == [DU.AWAITING, DU.AWAITING], got
    #  a kept text that no longer matches its digest is not read at all
    raw = json.loads(hisn.store_path().read_text(encoding="utf-8"))
    raw["entries"]["12"]["arabic"] = "made-up tampered"
    hisn.store_path().write_text(json.dumps(raw), encoding="utf-8")
    assert "12" not in hisn.read_store()
    #  L5
    assert calls == [], ("a model was asked", calls[:2])


def test_g65_english_public_gate_opened_shows_the_english_only_with_an_approval_of_arabic_and_english(
        tmp_path, monkeypatch):
    """The rider's second English gate, at display. L1 closed: the public is shown the Arabic of an approved entry, no
    English, and ENGLISH_HELD. L2 opened (the Owner's dated record, made-up, in a tmp copy): the key changes to the
    Arabic with its English, so the entry approved at its Arabic alone is withheld from the public; approved at the
    exact Arabic and English, both are shown word for word as stored, and nothing is said held back."""
    from agentic_core.religious_domain.worship import duas as DU
    from agentic_core.religious_domain.worship import hisn
    sel, _store = _selection(tmp_path, monkeypatch, [7])
    rec = {"ref": "hisn:7", "number": 7, "link": "https://sunnah.com/hisn:7", "credit": "Sunnah.com",
           "fetched_at": "2026-12-18T10:00:00Z", "arabic": "made-up arabic placeholder 7",
           "arabic_sha256": hisn.digest("made-up arabic placeholder 7"), "english": "made-up english placeholder 7",
           "english_sha256": hisn.digest("made-up english placeholder 7")}
    hisn.put_entries([rec], sel)
    k_ar = hisn.review_key(rec, False)
    both = "made-up arabic placeholder 7\n\nmade-up english placeholder 7"
    k_both = hisn.review_key(rec, True)
    assert k_ar != k_both
    _approve(monkeypatch, {"dua-topic:mu-topic:v1": "made-up topic of duas", k_ar: "made-up arabic placeholder 7"})
    pub = DU.answer(False, dua_topic="mu-topic")
    assert [(d["arabic"], d["english"]) for d in pub["duas"]] == [("made-up arabic placeholder 7", None)]
    assert pub["english_said"] == DU.ENGLISH_HELD
    opened = dict(sel["english"], public=True,
                  public_ruling={"by": "the Owner", "on": "2027-01-10", "basis": "made-up: FU-2883 answered"})
    _selection(tmp_path, monkeypatch, [7], english=opened)
    hisn.put_entries([rec], hisn.read_selection())
    assert DU.answer(False, dua_topic="mu-topic")["duas"] == []
    _approve(monkeypatch, {"dua-topic:mu-topic:v1": "made-up topic of duas", k_both: both})
    pub = DU.answer(False, dua_topic="mu-topic")
    assert [(d["arabic"], d["english"]) for d in pub["duas"]] == [
        ("made-up arabic placeholder 7", "made-up english placeholder 7")] and pub["english_said"] is None


def test_g65_public_guard_refuses_any_unapproved_entry_on_the_public_route(tmp_path, monkeypatch):
    """The rider (H09 not weakened). L1 the guard passes an entry approved at exactly its shown text. L2 it refuses
    (503, PUBLIC_UNAPPROVED, nothing shown) an entry labelled awaiting, one not marked approved, one whose key the
    gate does not approve, and one whose shown text is not the approved text (the English added). L3 the public answer
    runs through the guard: an approval that the first check misreads still cannot carry an unapproved entry out."""
    from fastapi import HTTPException
    from agentic_core.api import scholar_review as sr
    from agentic_core.religious_domain.worship import duas as DU
    from agentic_core.religious_domain.worship import hisn
    sel, _store = _selection(tmp_path, monkeypatch, [7])
    rec = {"ref": "hisn:7", "number": 7, "link": "https://sunnah.com/hisn:7", "credit": "Sunnah.com",
           "fetched_at": "2026-12-18T10:00:00Z", "arabic": "made-up arabic placeholder 7",
           "arabic_sha256": hisn.digest("made-up arabic placeholder 7"), "english": None}
    hisn.put_entries([rec], sel)
    key = hisn.review_key(rec, False)
    _approve(monkeypatch, {"dua-topic:mu-topic:v1": "made-up topic of duas", key: "made-up arabic placeholder 7"})
    good = {"arabic": "made-up arabic placeholder 7", "english": None, "review_key": key, "approved": True}
    assert DU.public_guard([good]) == [good]
    for bad in (dict(good, awaiting=DU.AWAITING), dict(good, approved=False), dict(good, review_key="hisn-dua:7:x"),
                dict(good, english="made-up english placeholder 7")):
        try:
            DU.public_guard([good, bad])
            raise AssertionError(("L2: passed", bad))
        except HTTPException as exc:
            assert (exc.status_code, exc.detail) == (503, DU.PUBLIC_UNAPPROVED)
    #  L3: the first check misreads (approves any key at any text); the guard re-reads through a gate that does not
    real = sr.published_body
    seen = {"n": 0}

    def flaky(k, body):
        if k.startswith("hisn-dua:"):
            seen["n"] += 1
            if seen["n"] == 1:
                return body, sr.APPROVED, "made-up"
        return real(k, body)
    _approve(monkeypatch, {"dua-topic:mu-topic:v1": "made-up topic of duas"})
    monkeypatch.setattr(sr, "published_body", flaky)
    try:
        DU.answer(False, dua_topic="mu-topic")
        raise AssertionError("L3: an unapproved entry reached the public answer")
    except HTTPException as exc:
        assert exc.status_code == 503


# ── the selector ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _select_mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_g65_hisn_select", ROOT / "scripts/hisn_select.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_g65_select_chooses_by_the_owners_criteria_writes_references_only_and_fetches_only_the_chosen(
        client, monkeypatch, tmp_path, capsys):
    """The rider's selector (scripts/hisn_select.py), against the stand-in on the loopback with made-up placeholders.
    L1 refused off the development worker and in a learner-facing process, before anything is sent; with SOURCE_FETCH
    off the gate refuses it and nothing is written; a list of topics that does not name all 132 chooses nothing.
    L2 admitted (tmp registers): the list of topics is read ONCE, then one request per CORE topic only (never another
    topic, never more than 3 source topics a criteria topic), then one request per chosen entry; nothing else.
    L3 the choice keeps the criteria: every one of the 132 topics covered by one entry (a core topic's shortest, any
    other's first in the source's order); then the core topics up to 3 each in the criteria's order, the shorter first;
    never past 150 (the cap binding is checked on the chooser too); references only written, core topics labelled in
    the Owner's words, no scholar yet, no title of the source in the tree; the selection passes the record's check.
    L4 the key reaches the stand-in only; a second run without --replace refuses."""
    from agentic_core.religious_domain.worship import hisn
    owners_selection()                                   # G74: the tree holds the Owner's run, to its rules
    sel_mod = _select_mod()
    p = tmp_path / "g65_selection.json"
    p.write_text(empty_copy(), encoding="utf-8")         # the selector writes only into an empty selection
    monkeypatch.setattr(hisn, "SELECTION", p)
    store = tmp_path / "g65_store" / "entries.json"
    monkeypatch.setattr(hisn, "store_path", lambda: store)
    egress, facts = _gate(monkeypatch, tmp_path)
    real_rows = egress.operating_rows()
    quick = json.loads(json.dumps(real_rows))
    quick[hisn.PROVIDER]["rate_limit"]["platform_rps"] = 1000      # the test's pace only: the day's cap is the row's
    monkeypatch.setattr(egress, "operating_rows", lambda: quick)
    stand = _StandIn()
    try:
        monkeypatch.setattr(egress, "_TRANSPORT", stand.transport())
        monkeypatch.setenv("SUNNAH_API_KEY", KEY)
        monkeypatch.setenv("WS_LOOP_WORKER", "on")
        monkeypatch.setenv("SOURCE_FETCH", "true")
        who = {"username": "g65-owner"}
        #  L1
        assert sel_mod.run(who)["said"] == sel_mod.NOT_WORKER        # the web application is loaded in this process
        monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
        monkeypatch.delenv("WS_LOOP_WORKER")
        monkeypatch.setenv("WS_MACHINE_ROLE", "release")
        assert sel_mod.run(who)["said"] == sel_mod.NOT_WORKER
        monkeypatch.delenv("WS_MACHINE_ROLE")
        monkeypatch.setenv("WS_LOOP_WORKER", "on")
        monkeypatch.setenv("SOURCE_FETCH", "false")
        assert sel_mod.run(who)["said"] == egress.SOURCE_OFF
        assert stand.seen == [] and hisn.read_selection()["entries"] == []
        monkeypatch.setenv("SOURCE_FETCH", "true")
        short = [chapter_item(n, t) for n, t, _i in TOPIC_INDEX[:131]]
        assert sel_mod.source_topics({"data": short}) == []
        #  L2
        assert sel_mod.main(["--as", "g65-owner"]) == 0
        paths = [pth.split("?")[0] for pth, _k in stand.seen]
        #  G67: the one book, then its chapters in two pages and its entries in three (limit 100), then nothing more
        assert [pth for pth, _k in stand.seen[:6]] == [
            "/v1/collections/hisn/books?limit=100",
            "/v1/collections/hisn/books/1/chapters?limit=100&page=1",
            "/v1/collections/hisn/books/1/chapters?limit=100&page=2",
            "/v1/collections/hisn/books/1/hadiths?limit=100&page=1",
            "/v1/collections/hisn/books/1/hadiths?limit=100&page=2",
            "/v1/collections/hisn/books/1/hadiths?limit=100&page=3"]
        assert all(re.fullmatch(r"/v1/collections/hisn/hadiths/(\d+|75a)", pth) for pth in paths[6:]), paths
        #  L3
        sel = hisn.read_selection()
        by_topic = {}
        for e in sel["entries"]:
            by_topic.setdefault(e["topic_id"], []).append(e["ref"][5:])
        assert sorted(by_topic) == sorted(f"hisn-topic-{n}" for n in range(1, 133)), "a topic not covered"
        assert by_topic["hisn-topic-1"] == ["4", "2", "3"] and by_topic["hisn-topic-2"] == ["8", "10", "6"]
        assert by_topic["hisn-topic-3"] == ["15", "14", "13"] and by_topic["hisn-topic-5"] == ["22", "21", "23"]
        assert by_topic["hisn-topic-6"] == ["26", "27", "28"] and by_topic["hisn-topic-9"] == ["35"]
        assert by_topic["hisn-topic-10"] == ["39", "38"] and by_topic["hisn-topic-50"] == ["118"]
        assert by_topic["hisn-topic-28"] == ["74"] and len(sel["entries"]) == 149 <= 150
        tops = {t["id"]: t for t in sel["topics"]}
        assert tops["hisn-topic-1"]["label"] == "Waking and sleeping (topic 1)" and \
            tops["hisn-topic-1"]["core"] == "waking-sleeping"
        assert tops["hisn-topic-9"]["core"] is None and tops["hisn-topic-9"]["label"] == "Hisn al-Muslim, topic 9"
        assert all(t["scholar"] == "" and t["version"] == 1 for t in sel["topics"]) and len(sel["topics"]) == 132
        assert all(set(e) == {"ref", "topic_id", "chosen_on", "chosen_by"} and e["chosen_by"] == sel_mod.CHOSEN_BY
                   for e in sel["entries"])
        assert "made-up" not in p.read_text(encoding="utf-8"), "a title or text of the source was written"
        entry_reads = sorted(pth for pth in paths if re.fullmatch(r"/v1/collections/hisn/hadiths/(\d+|75a)", pth))
        assert entry_reads == sorted(f"/v1/collections/hisn/hadiths/{e['ref'][5:]}" for e in sel["entries"])
        assert len(paths) == 6 + len(sel["entries"])
        kept = hisn.read_store()
        assert sorted(kept) == sorted(e["ref"][5:] for e in sel["entries"])
        #  the cap binds: coverage first, then the core topics' extras, never past the cap
        core = sel_mod.match(sel["criteria"], TOPIC_INDEX)
        ranked = {n: [str(x) for _s, x in sorted((sz, x) for x, sz in TOPIC_ENTRIES[n])] for n in core}
        picks = sel_mod.choose(sel["criteria"], TOPIC_INDEX, core, ranked, 135, 3)
        assert len(picks) == 135 and {t for t, _n in picks} == set(range(1, 133))
        #  L4
        out = capsys.readouterr()
        for where, text in (("selection", p.read_text(encoding="utf-8")), ("facts", "\n".join(facts)),
                            ("output", out.out + out.err)):
            assert KEY not in text, ("the key reached", where)
        assert {k for _p, k in stand.seen} == {KEY}
        assert sel_mod.run(who)["said"] == sel_mod.HAS_ENTRIES
    finally:
        stand.close()


# ── the census ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g65_census_no_dua_text_in_the_tree_no_model_or_network_on_the_learner_path_and_the_fu_rows():
    """No Arabic script and no stored text in the round's files; the learner path (duas.py, hisn.py) imports no model
    path and no network client, and only hisn_fetch.py reaches the gate; the selection's entries are references; the
    G50 fail-closed row is replaced in its design (FU-2855 note) and the Owner's two waits are OWNER rows."""
    import ast
    for rel in NEW:
        assert not _ARABIC.search((ROOT / rel).read_text(encoding="utf-8")), (rel, "Arabic script")
    for rel in ("agentic_core/religious_domain/worship/duas.py", "agentic_core/religious_domain/worship/hisn.py"):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        mods = {getattr(n, "module", None) or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {
            a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        bad = [m for m in mods if re.search(r"gateway|orchestrator|native|httpx|requests|urllib|socket|aiohttp|"
                                            r"anthropic|openai|ollama|hisn_fetch", m)]
        assert bad == [], (rel, bad)
    fetch = (ROOT / "agentic_core/religious_domain/worship/hisn_fetch.py").read_text(encoding="utf-8")
    assert "egress.fetch_source(" in fetch and "httpx" not in fetch
    users = [p for p in (ROOT / "agentic_core").rglob("*.py") if p.name != "hisn_fetch.py" and re.search(
        r"import\s+hisn_fetch|hisn_fetch\s+import|import_module\([^)]*hisn_fetch|hisn_fetch\.(?:run|main)\(",
        p.read_text(encoding="utf-8"))]
    assert [p.name for p in users] == [], ("something calls the fetch", users)
    #  review 1: the gate's source lane is called by the fetch command alone (the one place that asks only for the
    #  selection's entries, by reference), so no other code can walk the collection's numbers through it
    #  as_posix: on Windows the relative path reads with backslashes, and the allow-list is written with "/"
    callers = sorted(p.relative_to(ROOT).as_posix() for d in ("agentic_core", "scripts")
                     for p in (ROOT / d).rglob("*.py")
                     if re.search(r"\bfetch_source\b", p.read_text(encoding="utf-8"))
                     and p.name not in ("hisn_fetch.py", "egress.py"))
    #  review 2: the rider's selector is the one other caller (built on G65 before review 1); each reaches only its own
    #  operations of the row: the fetch the selection's entries, the selector the list of topics and a topic's entries
    assert callers == ["scripts/hisn_select.py"], ("the source lane is reached from elsewhere", callers)
    ops_of = {rel: set(re.findall(r"fetch_source\(hisn\.PROVIDER,\s*\"(\w+)\"", (ROOT / rel).read_text(encoding="utf-8")))
              for rel in ("agentic_core/religious_domain/worship/hisn_fetch.py", "scripts/hisn_select.py")}
    assert ops_of == {"agentic_core/religious_domain/worship/hisn_fetch.py": {"hisn_entry"},
                      "scripts/hisn_select.py": {"hisn_books", "hisn_topics", "hisn_book_entries"}}, ops_of
    #  G67: the list of books (the run's and the probe's), the chapters' pages and the entries' pages
    assert len(re.findall(r"fetch_source\(", (ROOT / "scripts/hisn_select.py").read_text(encoding="utf-8"))) == 4
    sel = json.loads((ROOT / "docs/HISN_SELECTION.json").read_text(encoding="utf-8"))
    assert all(set(e) == {"ref", "topic_id", "chosen_on", "chosen_by"} for e in sel["entries"])
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    q3 = [r for r in rows.values() if r["slot"] == "OWNER" and "question 3" in r["title"] and "Hisn" in r["why"]]
    pick = [r for r in rows.values() if r["slot"] == "OWNER" and "selection" in r["title"] and "Hisn" in r["why"]]
    assert len(q3) == 1 and "before the duas' public release" in q3[0]["title"] and q3[0]["status"] == "open"
    assert "no further questions to sunnah.com until then" in q3[0]["title"]
    #  CHANGED ON PURPOSE (G101, W3426): FU-2884 closed on the Owner's ruling of 23 Dec 2026 (sheet A18): its run is done
    assert len(pick) == 1 and (pick[0]["status"], pick[0].get("closed_by")) in (("open", None), ("done", "W3426"))
    assert pick[0]["title"] == ("OWNER: run scripts/hisn_select.py at the Owner's next laptop sitting; the selection is "
                                "adopted by the Owner's ruling of 2026-12-18; a scholar on the roster confirms it "
                                "before the public release")
    #  the rider's selector: through the one gate only, no network client of its own, and nothing calls it
    sel_src = (ROOT / "scripts/hisn_select.py").read_text(encoding="utf-8")
    assert "egress.fetch_source(" in sel_src and not re.search(r"import (httpx|requests|urllib|socket)", sel_src)
    assert "write_selection(" in sel_src and "put_entries(" not in sel_src and "hisn_fetch.run(" in sel_src
    callers = [p for p in list((ROOT / "agentic_core").rglob("*.py")) + list((ROOT / "scripts").rglob("*.py"))
               if p.name != "hisn_select.py" and re.search(r"import\s+hisn_select|hisn_select\s+import|hisn_select\.(?:run|main)\(|"
                                                           r"spec_from_file_location\([^)]*hisn_select",
                                                           p.read_text(encoding="utf-8", errors="replace"))]
    assert callers == [], ("something calls the selector", callers)
    assert rows["FU-2855"]["status"] == "open" and "G65" in rows["FU-2855"]["note"]


# ── review 1 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g65r1_the_source_lane_follows_no_redirect_and_sends_its_key_to_the_base_host_only(monkeypatch, tmp_path):
    """Review 1: an answer that redirects (even to a host the terms row names, the publisher's own site) is refused, and
    nothing more is asked: the key goes to the operating row's base host once, and nowhere else."""
    import http.server
    import threading
    import httpx
    from agentic_core.religious_domain.worship import hisn
    _selection(tmp_path, monkeypatch, [7])
    egress, _facts = _gate(monkeypatch, tmp_path)
    seen = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):                  # noqa: N802
            seen.append((self.path, self.headers.get("X-API-Key"), self.headers.get("Host")))
            if self.path.startswith("/v1/"):
                self.send_response(302)
                self.send_header("Location", "https://sunnah.com/hisn")
                self.end_headers()
                return
            body = json.dumps({"hadith": [{"lang": "ar", "body": "made-up placeholder"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    inner = httpx.HTTPTransport()

    class Forward(httpx.BaseTransport):
        def handle_request(self, request):
            hdrs = dict(request.headers)
            hdrs["host"] = request.url.host
            url = httpx.URL(scheme="http", host="127.0.0.1", port=port, path=request.url.path)
            return inner.handle_request(httpx.Request(request.method, url, headers=hdrs))
    try:
        monkeypatch.setattr(egress, "_TRANSPORT", Forward())
        monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
        monkeypatch.setenv("SOURCE_FETCH", "true")
        monkeypatch.setenv("SUNNAH_API_KEY", KEY)
        out = egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 7}, principal={"username": "g65-owner"})
        assert (out["ok"], out["said"]) == (False, egress.REDIRECT_REFUSED), out
        assert seen == [("/v1/collections/hisn/hadiths/7", KEY, "api.sunnah.com")], seen
    finally:
        srv.shutdown()
        srv.server_close()


def test_g65r1_a_kept_link_that_is_not_the_entrys_own_is_not_shown(client, monkeypatch, tmp_path):
    """Review 1: the approval binds the text, not the link; a kept entry whose link is not the operating row's link
    for that entry is not shown at all (its approved text included)."""
    from agentic_core.religious_domain.worship import hisn
    _mods, _N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    sel, _store = _selection(tmp_path, monkeypatch, [7])
    rec = {"ref": "hisn:7", "number": 7, "link": "https://sunnah.com/hisn:7", "credit": "Sunnah.com",
           "fetched_at": "2026-12-18T10:00:00Z", "arabic": "made-up arabic placeholder 7",
           "arabic_sha256": hisn.digest("made-up arabic placeholder 7"), "english": None}
    hisn.put_entries([rec], sel)
    _approve(monkeypatch, {"dua-topic:mu-topic:v1": "made-up topic of duas",
                           hisn.review_key(rec, False): rec["arabic"]})
    got = client.get(f"{Q}/worship/duas?dua_topic=mu-topic", headers=H["la"]).json()
    assert [d["link"] for d in got["duas"]] == ["https://sunnah.com/hisn:7"], got
    raw = json.loads(hisn.store_path().read_text(encoding="utf-8"))
    raw["entries"]["7"]["link"] = "https://made-up.example/elsewhere"
    hisn.store_path().write_text(json.dumps(raw), encoding="utf-8")
    got = client.get(f"{Q}/worship/duas?dua_topic=mu-topic", headers=H["la"]).json()
    assert got["duas"] == [], got


# ── review 2 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g65r2_each_source_operation_has_its_own_days_cap_so_the_gate_never_reads_every_topic(monkeypatch, tmp_path):
    """Review 2: the gate, not only the selector, bounds a day's reading. G67 (the topics are the one book's chapters,
    each entry's chapter learnt from the book's entries in pages): the pages of the book's entries, with their text, at
    most 7 a day (a probe's one page, a run's three and one retry's three), so the whole book passes through at most
    twice in a day whatever calls it; the list of books 3, the chapters' pages 6; an entry at most 150; an operation
    with no cap of its own refused. The provider's day's cap (200) still bounds them all."""
    from agentic_core.religious_domain.worship import hisn
    egress, _facts = _gate(monkeypatch, tmp_path)
    rows = json.loads(json.dumps(egress.operating_rows()))
    ops = rows[hisn.PROVIDER]["operations"]
    assert {k: v.get("daily") for k, v in ops.items()} == {"hisn_entry": 150, "hisn_books": 3, "hisn_topics": 6,
                                                           "hisn_book_entries": 7}
    assert sum(v["daily"] for v in ops.values()) <= rows[hisn.PROVIDER]["rate_limit"]["platform_daily"]
    rows[hisn.PROVIDER]["rate_limit"]["platform_rps"] = 1000      # the test's pace only
    monkeypatch.setattr(egress, "operating_rows", lambda: rows)
    stand = _StandIn()
    try:
        monkeypatch.setattr(egress, "_TRANSPORT", stand.transport())
        monkeypatch.setattr(egress, "learner_facing_process", lambda: False)
        monkeypatch.setenv("SOURCE_FETCH", "true")
        monkeypatch.setenv("SUNNAH_API_KEY", KEY)
        who = {"username": "g65-owner"}
        got = [egress.fetch_source(hisn.PROVIDER, "hisn_book_entries", {"book": 1, "page": 1 + n % 3}, principal=who)
               for n in range(8)]
        assert all(g["ok"] for g in got[:7]), [g.get("said") for g in got[:7] if not g["ok"]][:1]
        assert (got[7]["ok"], got[7]["said"]) == (False, egress.OP_DAILY_CAP)
        assert len(stand.seen) == 7
        assert egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 7}, principal=who)["ok"] is True
        del ops["hisn_entry"]["daily"]
        out = egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": 8}, principal=who)
        assert (out["ok"], out["said"]) == (False, egress.OP_DAILY_CAP) and len(stand.seen) == 8
    finally:
        stand.close()
