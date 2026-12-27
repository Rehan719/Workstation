"""Merged round G174 - the five readings of the Owner's sitting I of 26 December 2026, entered.

docs/OWNER_SITTING_I_2026-12-26.md is the only source of every fact here. What these tests hold:

  C1 (FU-3016) nidirect's four texts are the reading's copied text to the character, every address and mark with it;
  C2 a 999 line stands first in each block: nidirect's own sentence where its copied part has one, else this platform's
     own line, said as this platform's and never as nidirect's;
  C3 no Northern Ireland number, word or step is outside a block marked for Northern Ireland on any Care answer, and no
     England number or step is inside one; England's steps are said as England's;
  C4 a copy that was changed is not shown, and the 999 line and the page's address still are;
  C5 Scotland's and Wales's pages are named by the register's address only, nothing of them quoted;
  C6 a child's own page gives Childline's number and age as the reading prints them, by phone or online; never its cost,
     its hours or a nation; and 999 comes first;
  C10 whom to call is open in each block, in whole parts of nidirect's text; C8 a nation no page is held for is told so,
     with 999 and an address; C9 nothing says that the platform watches, will call or will answer;
  C11 the Care page and the child page say 999 from their own text when no answer comes, in the server's words;
  C7 (review 2) the copy and its register row are pinned in the code: a changed text with its digest made right again, a
     changed date or licence line, in either file, is not shown;
  S2 (review 2, FU-3522) silence is not permission: with the clearance stood in for, no value resting on the IAU's files is
     shown, nor by a line added to docs/SOURCES.json; a changed licence line or date withholds the SI Brochure's too;
  S1 (FU-2737) the three source rows are read, dated and carry their licence words; the ten values are the reading's;
     the day is no longer called a unit accepted for use with the SI; nothing is shown before the Owner's clearance;
  L1 (FU-2106) the regulator's page and both reports are entered as read whole, and the two counts of who took part are
     recorded as a disagreement, neither said as the number;
  U1 (FU-2061) the framework's page is read, nothing of it quoted; its two pages name two owners of the mark, said as that;
  K1 (FU-3440) the forming of a company is a dated row, what was not read kept, named on the trigger's row, which opens
     nothing;
  E1 (FU-2062) the admissions route names both pages, each with its nation and level.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ON = "2026-12-26"
NI = "Northern Ireland"
READING = (ROOT / "docs/OWNER_SITTING_I_2026-12-26.md").read_text(encoding="utf-8")
SITUATIONS = ("seriously_ill_or_injured", "mental_health_crisis", "child at risk", "adult at risk")


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _rows():
    return {r["id"]: r for r in _load("docs/SOURCES.json")["rows"]}


def _copied():
    """The four copied texts as the reading holds them, cut here without the script that wrote the copy."""
    out = [p.split("<!-- copied text ends -->")[0] for p in READING.split("<!-- copied text begins -->")[1:]]
    assert len(out) == 4
    return dict(zip(SITUATIONS, (t.removeprefix("\n\n").removesuffix("\n\n") for t in out)))


@pytest.fixture()
def care(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.api import _ai_provenance as ap, care as C

    async def _made_up(*a, **k):
        return {"output": "## Immediate Safety\ng174 made-up", "served_by": "g174-made-up", "is_external": False}
    monkeypatch.setattr(ap.gateway, "query_meta", _made_up)
    app = FastAPI()          # the Care router alone: no startup, no beat
    app.include_router(C.router)
    with TestClient(app) as c:
        yield c


def _answers(c):
    con = {"concern": "g174 a made-up concern", "setting": "community", "jurisdiction": "England (Care Act 2014)"}
    obs = {"resp_rate": "22", "spo2": "93", "oxygen": "air", "systolic_bp": "105", "pulse": "112", "temp": "38.4",
           "consciousness": "alert"}
    for name, path, body in (
            ("child", "safeguarding", {**con, "concern_about": "a child or young person"}),
            ("adult", "safeguarding", {**con, "concern_about": "an adult"}),
            ("training", "risk-assess", {"tool": "news2", "patient_data": obs, "purpose": "training"}),
            ("held", "risk-assess", {"tool": "news2", "patient_data": obs}),
            ("plan", "care-plan", {"patient_profile": {"age": "80"}, "care_needs": ["g174 made up"]}),
            ("handover", "handover", {"patient_summary": "g174 made up", "current_situation": "g174 made up"})):
        r = c.post("/api/v1/care/" + path, json=body)
        assert r.status_code == 200, (name, r.text[:300])
        yield name, r.json()


def _split(o):
    """(every string outside a block marked for Northern Ireland, every string inside one)."""
    if isinstance(o, dict):
        if o.get("nation") == NI and "text" in o:
            return [], _strings(o)
        parts = [_split(v) for v in o.values()]
    elif isinstance(o, list):
        parts = [_split(v) for v in o]
    else:
        return ([o] if isinstance(o, str) else []), []
    return [s for p in parts for s in p[0]], [s for p in parts for s in p[1]]


def _strings(o):
    if isinstance(o, str):
        return [o]
    return [s for v in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else []) for s in _strings(v)]


def test_g174_c1_nidirects_four_texts_are_the_readings_to_the_character():
    from agentic_core.legal import urgent as U
    copied = _copied()
    for s, text in copied.items():
        got = U.northern_ireland(s)
        assert got["text"] == text, (s, "not the reading's text, character for character")
        assert f"- Address: <{got['page']}>\n- Title: {got['title']}\n- Modified: {got['modified']} (" in READING, s
        assert got["licence"].startswith("Contains public sector information licensed under the Open Government Licence")
        assert got["licence"] in " ".join(READING.split()), "the attribution is not the reading's"
        assert got["sources"][0]["read_on"] == ON and got["sources"][0]["read"] is True, got["sources"]
    #  the page's own slips and marks are kept
    assert "national telephone:116 123 (this number" in copied["mental_health_crisis"]
    assert U.northern_ireland("mental_health_crisis")["text"].count("’") == copied["mental_health_crisis"].count("’") > 0
    spec = importlib.util.spec_from_file_location("_g174_steps", ROOT / "scripts/nidirect_steps.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.main(["check"]) == 0


def test_g174_c2_a_999_line_stands_first_and_the_platforms_own_is_never_said_as_nidirects():
    from agentic_core.api import care as C
    from agentic_core.legal import urgent as U
    assert U.OWN_LINE == C.RISK_URGENT, "Care's own line and the block's own line differ"
    for s, text in _copied().items():
        b = U.northern_ireland(s)
        keys = list(b)
        assert keys.index("first") < keys.index("text") and "999" in b["first"]["text"], (s, b["first"])
        if "999" in text:
            assert b["first"]["whose"] == "nidirect" and b["first"]["text"] in text, (s, b["first"])
            under = re.search(r'under "(.+)"$', b["first"]["said"]).group(1)
            part = text.split(f"**{under}**", 1)[1].split("\n\n**", 1)[0]
            assert b["first"]["text"] in part, (s, "said under a heading it does not stand under")
        else:
            assert s == "child at risk", s
            assert b["first"]["whose"] == "this platform" and b["first"]["text"] == C.RISK_URGENT, b["first"]
            assert "not nidirect's" in b["first"]["said"] and "no 999 line" in b["first"]["said"], b["first"]
            assert "999" not in b["text"], "a 999 line was put in nidirect's words"


def test_g174_c3_no_northern_ireland_number_is_given_as_englands_nor_englands_as_northern_irelands(care, monkeypatch):
    from types import SimpleNamespace
    from agentic_core.api import care as C
    from agentic_core.legal import urgent as U
    #  each answer's own id is ten random hex characters, and one that held "101" read as a telephone number (red once in
    #  a while): the id is made that one here, and only the id is left out of what is read
    unlucky = "f101bcdefa"
    monkeypatch.setattr(C, "uuid", SimpleNamespace(uuid4=lambda: SimpleNamespace(hex=unlucky + "0" * 22)))
    copied = _copied()
    #  every telephone number of the four texts (999 is every nation's)
    phones = {n for t in copied.values() for n in re.findall(r"\b0\d{2,4}(?: \d{2,4}){1,3}\b|\b116 123\b|\b101\b", t)}
    assert {"028 9504 9999", "028 9504 1744", "0808 808 8000", "028 9066 4422", "0800 1111", "101"} <= phones, phones
    lines = {ln.lstrip("- ").strip("*") for t in copied.values() for ln in t.split("\n") if len(ln) > 40}
    england = [x for s in U.SITUATIONS if s.get("for") == "care" for x in s["steps"]]
    want = {"child": "child at risk", "adult": "adult at risk"}
    for name, j in _answers(care):
        assert list(j)[:2] == ["danger_first", "urgent"], (name, list(j)[:3])
        outside, inside = _split(j)
        assert outside.count(unlucky) == (name != "held"), (name, "the answer's own id; a held answer has none")
        out = "\n".join(x for x in outside if x != unlucky)
        for n in phones:
            assert not re.search(rf"(?<!\d){re.escape(n)}(?!\d)", out), (name, n, "outside Northern Ireland's block")
        assert not [ln for ln in lines if ln in out], (name, "nidirect's words outside Northern Ireland's block")
        ins = "\n".join(inside)
        assert not re.search(r"\b111\b", ins) and "nhs.uk" not in ins, (name, "England's service in the block")
        assert not [x for x in england if x in ins], (name, "England's steps in Northern Ireland's block")
        blocks = {r["id"]: r.get("northern_ireland") for r in j["urgent"]}
        assert blocks["getting_worse"] is None and all(blocks[s] for s in SITUATIONS[:2]), name
        for r in j["urgent"]:
            assert r["nations"] == ["England"] and r["steps_for"].startswith("For England,"), (name, r["id"])
            assert (NI in r["nations_not_read"]) is (r["id"] == "getting_worse"), (name, r["id"])
        assert (j.get("northern_ireland") or {}).get("text") == copied.get(want.get(name)), (name, "the wrong page")
        for b in [b for b in [*blocks.values(), j.get("northern_ireland")] if b]:
            assert b["nation"] == NI and b["heading"].startswith("If you are in Northern Ireland:"), b["heading"]
            assert "Northern Ireland only, not for England, Scotland or Wales" in b["not_for"], b["not_for"]
    #  Law's answers carry none of it
    assert not any("northern_ireland" in r or "steps_for" in r for r in U.shown())


def test_g174_c4_a_changed_copy_is_not_shown_and_the_999_line_and_address_still_are(monkeypatch, tmp_path):
    from agentic_core.legal import urgent as U
    doc = json.loads(U.NI_COPY.read_text(encoding="utf-8"))
    real = doc["situations"]["adult at risk"]["text"]
    doc["situations"]["adult at risk"]["text"] = real.replace("028 9504 1744", "028 9504 1745")
    changed = tmp_path / "changed.json"
    changed.write_text(json.dumps(doc), encoding="utf-8")
    wrong_nation = tmp_path / "nation.json"
    wrong_nation.write_text(json.dumps({**doc, "nation": "England"}), encoding="utf-8")
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    try:
        for f, s in ((changed, "adult at risk"), (wrong_nation, "child at risk"), (broken, "mental_health_crisis"),
                     (tmp_path / "none.json", "seriously_ill_or_injured")):
            monkeypatch.setattr(U, "NI_COPY", f)
            U._ni_copy.cache_clear()
            b = U.northern_ireland(s)
            assert b["text"] is None and b["not_shown"] == U.NI_NOT_SHOWN and b["licence"] is None, (f.name, b)
            assert b["first"]["text"] == U.OWN_LINE and b["first"]["whose"] == "this platform", (f.name, b["first"])
            assert b["page"].startswith("https://www.nidirect.gov.uk/articles/"), f.name
    finally:
        monkeypatch.undo()
        U._ni_copy.cache_clear()
    assert U.northern_ireland("adult at risk")["text"] == real


def test_g174_c7_a_copy_or_a_register_row_changed_with_its_digest_made_right_is_not_shown(monkeypatch, tmp_path):
    import copy as _copy
    import hashlib
    from agentic_core.legal import urgent as U
    s = "adult at risk"
    real = json.loads(U.NI_COPY.read_text(encoding="utf-8"))

    def refused(b, what):
        assert b["text"] is None and b["not_shown"] == U.NI_NOT_SHOWN, (what, "shown")
        assert b["licence"] is None and b["modified"] is None and b["title"] is None, what
        assert b["first"]["text"] == U.OWN_LINE and b["page"] == U.NI_AT_RISK[s][0], what

    def text(d):
        t = d["situations"][s]["text"].replace("028 9504 1744", "028 9504 1745")
        d["situations"][s].update(text=t, sha256=hashlib.sha256(t.encode("utf-8")).hexdigest())
    try:
        for what, change in (("the text and its digest", text),
                             ("the digest", lambda d: d["situations"][s].update(sha256="0" * 64)),
                             ("the date", lambda d: d["situations"][s].update(modified="25 December 2026")),
                             ("the title", lambda d: d["situations"][s].update(title="made up")),
                             ("the licence line", lambda d: d.update(licence="made up"))):
            d = _copy.deepcopy(real)
            change(d)
            f = tmp_path / "changed.json"
            f.write_bytes((json.dumps(d, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
            monkeypatch.setattr(U, "NI_COPY", f)
            U._ni_copy.cache_clear()
            refused(U.northern_ireland(s), what)
        #  the real copy with Windows line ends is the same copy
        f.write_bytes((ROOT / "agentic_core/legal/nidirect_steps.json").read_bytes().replace(b"\r\n", b"\n")
                      .replace(b"\n", b"\r\n"))
        U._ni_copy.cache_clear()
        assert U.northern_ireland(s)["text"] == real["situations"][s]["text"]
    finally:
        monkeypatch.undo()
        U._ni_copy.cache_clear()
    rows = _rows()
    held = rows[U.NI_ROW]
    assert U.ni_row_pin(held) == U.NI_ROW_SHA256, "the row was changed: read the page again, then pin it"
    pages = [{**p, "modified": "2026-12-25T00:00:00+00:00"} for p in held["pages"]]
    for ch in ({"read_on": "2027-03-01"}, {"licence_says": "made up"}, {"licence_page": "https://example.invalid/"},
               {"pages": pages}, {"page_date": "made up"}, {"read_by": "made up"}, {"status": "named_not_read"}):
        b = U.northern_ireland(s, {**rows, U.NI_ROW: {**held, **ch}})
        refused(b, ch)
        assert b["sources"][0]["read"] is False and "read_on" not in b["sources"][0], (ch, "a changed date is shown")
    refused(U.northern_ireland(s, {k: v for k, v in rows.items() if k != U.NI_ROW}), "the row taken away")
    #  a register that cannot be read at all: the pinned copy is shown and said as not checked, as on every route
    monkeypatch.setattr(U._tl, "_register", lambda: None)
    b = U.northern_ireland(s)
    assert b["text"] and b["sources"][0]["checked"].startswith("NOT CHECKED"), b["sources"]


def test_g174_c5_scotlands_and_waless_pages_are_named_by_a_link_only():
    from agentic_core.legal import urgent as U
    rows = _rows()
    held = {"seriously_ill_or_injured": "someone is seriously ill or injured",
            "mental_health_crisis": "someone may harm themselves"}
    got = {r["id"]: r for r in U.shown(domain="care")}
    for nation, rid in (("Scotland", "nhs-inform-scotland-urgent-pages"), ("Wales", "nhs-111-wales-urgent-pages")):
        pages = {p["situation"]: p["page"] for p in rows[rid]["pages"]}
        for sid, said in held.items():
            here = [p for p in got[sid]["places"] if p["nation"] == nation]
            assert [p["link"] for p in here] == [pages[said]], (sid, nation)
            assert here[0]["own_site"] == U.LINKED_ONLY and here[0]["number"] is None and here[0]["linked_only"], here
            assert nation in got[sid]["nations_not_read"], (sid, nation)
        assert not [p for p in got["getting_worse"]["places"] if p["nation"] == nation], "a page nobody read is named"
        assert pages["a child or adult may be at risk of abuse"] is None, "a page was found: name it"
    f = {r["id"]: r for r in _load("docs/FOLLOWUPS.json")["items"]}["FU-3016"]
    assert f["status"] == "open" and "G174 (2026-12-26)" in f["note"], f["status"]


def test_g174_c6_a_child_is_told_of_childline_only_what_the_reading_shows_and_999_first():
    """CHANGED ON PURPOSE (G174 review 1; the coordinator's decision of 2026-12-26 under the Owner's standing ruling, told
    to the Owner the same day): the child page gives Childline's number as nidirect prints it, and claims no more."""
    from agentic_core.auth import child_accounts as ca
    part = _copied()["mental_health_crisis"].split("**Childline**", 1)[1]
    number = re.search(r"^- telephone: (.+)$", part, re.M).group(1)
    ages = re.search(r"^(If you're under \d+, you can contact Childline):$", part, re.M).group(1)
    online = re.search(r"^- Childline <(.+)>$", part, re.M).group(1)
    said = [x for x in ca.URGENT if "Childline" in x]
    assert said == [f"{ages}, by phone on {number} or online."], said
    assert re.findall(r"\d[\d ]*\d", said[0]) == re.findall(r"\d[\d ]*\d", ages) + [number], "a number the reading does not give"
    assert not re.search(r"free|any time|always|24|hour|open|will|answer|UK|Ireland|England", said[0]), said
    assert not re.search(r"free|any time|24|hours", part), "the reading now shows more: the line may say it"
    assert ca.URGENT[0].startswith("If you are in danger right now, call 999"), "999 is not the first thing said"
    row = _rows()["nidirect-urgent-care-pages"]
    held = row["childline"]
    assert (held["telephone"], held["words"], held["online"], held["read_on"]) == (number, ages + ":", online, ON), held
    page = next(p for p in row["pages"] if p["situation"] == "someone may harm themselves")
    assert (held["page"], held["modified"]) == (page["page"], page["modified"]), held
    assert held["decided"].startswith("the coordinator, 2026-12-26") and "told to the Owner" in held["decided"], held
    assert "agentic_core/auth/child_accounts.py" in row["used_by"]
    f = {r["id"]: r for r in _load("docs/FOLLOWUPS.json")["items"]}["FU-3520"]
    assert f["status"] == "open" and "the coordinator" in f["note"], f["note"]


def test_g174_c10_whom_to_call_is_open_and_is_whole_parts_of_nidirects_text():
    from agentic_core.legal import urgent as U
    need = {"seriously_ill_or_injured": ["**'Phone First' service**\n\n"],
            "mental_health_crisis": ["**Where to go for help**\n\n", "- telephone: 0808 808 8000\n"],
            "child at risk": ["Gateway Service Teams contact details <https://"],
            "adult at risk": ["028 9504 9999", "telephone 999"]}
    for s, text in _copied().items():
        b = U.northern_ireland(s)
        for n in need[s]:
            assert n in b["open_text"], (s, n, "is not open")
        #  whole parts, in the page's order: each stands in the text and ends where the next heading begins
        rest = text
        for h in U.NI_OPEN[s] or ():
            part = re.search(rf"\*\*{re.escape(h)}\*\*\n\n.*?(?=\n\n\*\*[^\n]+\*\*\n\n|\Z)", rest, re.S)
            assert part and part.group(0) in b["open_text"], (s, h, "is not whole, or not in the page's order")
            rest = rest[part.end():]
        assert b["open_text"] == text if U.NI_OPEN[s] is None else len(b["open_text"]) < len(text), s
        assert b["whole_said"] == U.NI_WHOLE_SAID, s
    #  a heading that is not found leaves nothing folded
    assert U._open_text("mental_health_crisis", "**Other**\n\nx") == "**Other**\n\nx"


def test_g174_c8_where_no_page_is_held_for_a_nation_it_is_said_with_999_and_an_address(care):
    """A person worried about a child or an adult at risk in Scotland or Wales was told nothing of either nation."""
    rows = _rows()
    links = [next(p["page"] for p in rows[r]["pages"] if p["situation"] == "someone is seriously ill or injured")
             for r in ("nhs-inform-scotland-urgent-pages", "nhs-111-wales-urgent-pages")]
    texts = {n: j["guidance"] for n, j in _answers(care) if n in ("child", "adult")}
    for nation in ("Scotland", "Wales", "Northern Ireland", "Narnia"):
        r = care.post("/api/v1/care/safeguarding", json={"concern": "g174 a made-up concern", "jurisdiction": nation,
                                                         "concern_about": "an adult"})
        assert r.status_code == 422, r.text[:300]
        texts[nation] = r.json()["detail"]
        assert texts[nation].startswith("If anyone is in immediate danger, call 999"), texts[nation]
        #  Northern Ireland's service is a Trust's, not a council's: the council is named for the nations it is right for
        assert "In Scotland or Wales, ask the local council" in texts[nation], texts[nation]
    for name, text in texts.items():
        said = text.split("For Scotland and Wales, this platform holds no page for ", 1)
        assert len(said) == 2, (name, "Scotland and Wales are not named")
        said = said[1].split("\n\n", 1)[0]
        assert "none was found" in said and "call 999" in said and all(x in said for x in links), (name, said)
        assert text.index("999") < text.index("For Scotland and Wales"), name
        assert not re.search(r"\b111\b(?!\.wales)|028 |0808", said), (name, "another nation's number", said)
    assert "a child at risk: none" in texts["child"] and "an adult at risk: none" in texts["adult"], texts


def test_g174_c9_no_care_or_child_words_say_that_the_platform_watches_calls_or_answers(care):
    from agentic_core.auth import child_accounts as ca
    from agentic_core.legal import urgent as U
    said = [*ca.URGENT, U.NI_HEADING, U.NI_NOT_FOR, U.NI_NOT_SHOWN, U.OWN_LINE, U.OWN_LINE_SAID, U.NI_WHOLE_SAID,
            U.no_page_at_risk("child at risk")]
    said += [s for _n, j in _answers(care) for s in [j["danger_first"], j.get("guidance") or ""]]
    bad = re.compile(r"\bwe (?:will|are|can|watch|monitor)\b|\bwill (?:call|ring|phone|contact|answer|reply)\b|"
                     r"\b(?:watching|monitored|monitoring)\b", re.I)
    assert not [s for s in said if bad.search(s)], [s for s in said if bad.search(s)]


def test_g174_c11_the_lines_drawn_when_nothing_can_be_shown_are_the_servers_own():
    """The Care page and the child page say 999 from their own text when no answer comes; it is the server's line."""
    from agentic_core.auth import child_accounts as ca
    from agentic_core.legal import urgent as U
    src = ROOT / "apps/workstation-superapp/src"
    child = (src / "pages/children/ChildMode.tsx").read_text(encoding="utf-8")
    assert f"IN_DANGER = '{ca.URGENT[0]}'" in child
    #  FU-3521 (the coordinator's decision of 27 December 2026): all three, in the server's order, with no answer too
    own = re.search(r"export const HELP = \[\n  IN_DANGER,\n  (.+),\n  (.+),\n\];", child)
    assert own and [json.loads(own[1]), own[2].strip("'")] == list(ca.URGENT[1:]) and "999" in ca.URGENT[0], own
    assert "0800 1111" in ca.URGENT[1] and "teacher" in ca.URGENT[2] and len(ca.URGENT) == 3, ca.URGENT
    assert f"DANGER_LINE = '{U.OWN_LINE}'" in (src / "components/NidirectSteps.tsx").read_text(encoding="utf-8")
    hub = (src / "pages/domains/CareHub.tsx").read_text(encoding="utf-8")
    assert f'data-testid="care-danger-always" className="text-sm font-bold text-danger">{U.OWN_LINE}</p>' in hub


#  the ten values, as the reading's table gives them (the computed ones by their two inputs)
VALUES = {"si-speed-of-light": 299792458, "si-caesium-frequency": 9192631770, "earth-equatorial-radius": 6.3781e6,
          "jupiter-equatorial-radius": 7.1492e7, "solar-radius": 6.957e8, "astronomical-unit": 149597870700, "day": 86400}
COMPUTED = {"caesium-wavelength": 0.0326122557, "caesium-period": 1.08782776e-10, "light-time-one-au": 499.004784}


def test_g174_s1_the_scale_values_are_checked_their_rows_read_and_nothing_is_shown_without_clearance(monkeypatch):
    from agentic_core.science import cus
    from agentic_core.science.cus import scales
    doc = _load("docs/instruments/cus/scales.json")
    held = {x["id"]: x for x in doc["constants"] + doc["scales"]}
    assert set(held) == set(VALUES) | set(COMPUTED) and len(held) == 10
    assert {k: held[k]["value"] for k in VALUES} == VALUES
    assert "accepted for use" not in json.dumps(doc) and held["day"]["quantity"] == "the day (a non-SI unit)"
    rows = _rows()
    for rid, words in (("bipm-si-brochure-9", "Creative Commons Attribution 4.0 International"),
                       ("iau-2012-resolution-b2", "The file itself carries no licence words"),
                       ("iau-2015-resolution-b3", "The file itself carries no licence words")):
        r = rows[rid]
        assert (r["status"], r["read_on"]) == ("current", ON) and r["not_read"], rid
        assert words in r["licence_says"] and "licence_named" not in r, (rid, r["licence_says"])
        assert r["page"] in READING, (rid, r["page"])
        if rid.startswith("iau"):
            assert "does not name the resolutions" in r["licence_says"] and "is not stated" in r["licence_says"], rid
    #  the clearance is not touched: as shipped nothing of the instrument is read or shown
    assert cus.cleared() is False
    with pytest.raises(cus.NotCleared):
        scales.navigator()
    monkeypatch.setattr(cus, "cleared", lambda: True)         # stood in for, in this test only
    nav = scales.navigator()
    by = {r["id"]: r for g in nav["groups"].values() for r in g}
    #  review 2 (FU-3522): only the SI Brochure's are shown; the five resting on the IAU's files are withheld
    assert set(by) == {"caesium-wavelength", "caesium-period", "day"}, set(by)
    assert {w["id"] for w in nav["withheld"]} == IAU_VALUES
    values = {**VALUES, "light-time-one-au": VALUES["astronomical-unit"] / VALUES["si-speed-of-light"],
              "caesium-wavelength": by["caesium-wavelength"]["value"], "caesium-period": by["caesium-period"]["value"]}
    for k, v in COMPUTED.items():
        assert abs(values[k] / v - 1) < 1e-8, (k, values[k])


IAU_VALUES = {"earth-equatorial-radius", "jupiter-equatorial-radius", "solar-radius", "astronomical-unit",
              "light-time-one-au"}


def test_g174_s2_silence_is_not_permission_and_no_clearance_or_added_line_opens_the_iaus_values(monkeypatch):
    from agentic_core.science import cus
    from agentic_core.science.cus import scales
    monkeypatch.setattr(cus, "cleared", lambda: True)         # the clearance alone, stood in for
    shipped = scales._rows()

    def shown(**changed):
        rows = {k: {**v, **changed.get(k.split("-")[0], {})} for k, v in shipped.items()}
        monkeypatch.setattr(scales, "_rows", lambda: rows)
        nav = scales.navigator()
        return {r["id"] for g in nav["groups"].values() for r in g}, {w["id"]: w["why"] for w in nav["withheld"]}
    ids, why = shown()
    assert set(why) == IAU_VALUES and not ids & IAU_VALUES
    assert all("no words of permission" in w and "no recorded answer" in w for w in why.values()), why
    #  a permission typed into the register alone opens nothing; nor does a pin with no permission in the row
    typed = {"kind": "words", "words": "made up (test)", "on": ON, "notice": "made up (test)"}
    assert not shown(iau={"permission": typed})[0] & IAU_VALUES
    with monkeypatch.context() as m:
        m.setattr(scales, "PERMITTED", {k: scales.pin(r) for k, r in shipped.items() if k.startswith(("iau", "bipm"))})
        assert not shown()[0] & IAU_VALUES, "a row with no permission opened"
        for bad in ({**typed, "words": " "}, {**typed, "kind": "silence"}, {**typed, "on": None}, "yes", True):
            m.setattr(scales, "PERMITTED", {k: scales.pin({**r, "permission": bad}) for k, r in shipped.items()})
            assert not shown(iau={"permission": bad})[0] & IAU_VALUES, bad
    #  both together, as a recorded answer would be entered, do open them: the withholding is not a dead end
    with monkeypatch.context() as m:
        answer = {**typed, "kind": "answer"}
        m.setattr(scales, "PERMITTED", {**scales.PERMITTED, **{
            k: scales.pin({**r, "permission": answer}) for k, r in shipped.items() if k.startswith("iau")}})
        assert IAU_VALUES <= shown(iau={"permission": answer})[0]
    #  the SI Brochure's: shown with the notice its licence asks for, and a changed line withholds every value
    monkeypatch.setattr(scales, "_rows", lambda: shipped)
    for g in scales.navigator()["groups"].values():
        for r in g:
            n = r["source"]["notice"]
            assert all(x in n for x in ("BIPM", "Creative Commons Attribution 4.0 International", r["source"]["page"],
                                        "https://creativecommons.org/licenses/", "unchanged")), n
    held = shipped["bipm-si-brochure-9"]
    for ch in ({"licence_says": held["licence_says"] + " x"}, {"read_on": "2026-12-27"}, {"page_date": "2027"},
               {"permission": {**held["permission"], "words": "any use"}}, {"page": "https://example.invalid/"}):
        ids, why = shown(bipm=ch)
        assert ids == set() and "not as it was" in why["day"], (ch, ids)
    #  each IAU row says what would open it, and the register keeps the question open
    for rid in ("iau-2012-resolution-b2", "iau-2015-resolution-b3"):
        assert "NOT SHOWN" in shipped[rid]["says"] and "What would open it" in shipped[rid]["says"], rid
        assert "permission" not in shipped[rid] and rid not in scales.PERMITTED, rid


def test_g174_l1_the_regulators_page_and_both_reports_are_read_whole_and_the_two_counts_stay_unsettled():
    r = _rows()["lsb-ai-consumer-expectations-2026"]
    assert r["read_on"] == ON and "read whole" in r["read_by"] and "read_again" not in r
    assert [(x["date"], x["pages"]) for x in r["reports"]] == [("April 2026", 76), ("13 April 2026", 67)]
    assert all(x["page"] in READING and x["read"].startswith("whole") for x in r["reports"])
    people = [d for d in r["disagreements"] if "took part" in d["about"]]
    assert len(people) == 1 and people[0]["settled"] is False and "Neither is settled" in people[0]["said"]
    for n in ("60", "40", "48", "30"):
        assert re.search(rf"\b{n}\b", people[0]["said"]), n
    #  nothing the reading does not say: who the second report's research was for, or that the 1,000 were anyone but "the
    #  report's" legal service users (the page says adults)
    assert [x["by"] for x in r["reports"]][1] == "M·E·L Research" and "the report calls legal service users" in r["says"]
    #  neither count is said anywhere else of the row, nor in what the Law page says of it
    from agentic_core.legal import expectations as X
    rest = json.dumps({k: v for k, v in r.items() if k != "disagreements"}, ensure_ascii=False) + X.SOURCE_BASIS
    assert not re.search(r"\b(?:60|40|48|30)\b(?! (?:June|April))", rest.replace("2026/06", "")), "a count is quoted as settled"
    assert "summaris" not in X.SOURCE_BASIS and "read whole on 26 December 2026" in X.SOURCE_BASIS
    assert "not something its survey measured" in X.SOURCE_BASIS


def test_g174_u1_understanding_by_design_is_read_named_only_and_its_marks_owner_recorded():
    r = _rows()["framework-understanding-by-design"]
    assert (r["status"], r["read_on"]) == ("current", ON) and r["page"] in READING
    assert r["licence_says"].startswith("all rights reserved")
    assert "ASCD" in r["trade_mark"] and "Backward Design, LLC" in r["trade_mark"]
    #  the reading says the two pages differ on the owner; that it changed hands is not read
    assert "two pages differ" in r["trade_mark"] and "changed" not in r["trade_mark"], r["trade_mark"]
    low = json.dumps(r, ensure_ascii=False).lower()
    for held in ("three stages", "seven", "six kinds", "planning backward", "evidence of understanding", "lasting"):
        assert held not in low, (held, "something of the framework is held")
    from agentic_core.api import education as E
    rows, standing, review = E._sources_rows()
    said = E._row_said1820(E._FRAMEWORK_ROWS["ubd"], rows, standing, review)
    assert said["read"] is True and said["page"] == r["page"]
    assert next(f for f in E._FRAMEWORKS if f["id"] == "ubd")["held"] == "name only"


def test_g174_k1_forming_a_company_is_a_dated_row_on_the_trigger_and_opens_nothing():
    r = _rows()["companies-act-2006-forming-a-company"]
    assert (r["status"], r["read_on"]) == ("current", ON) and "not legal advice" in r["says"]
    for part in ("Part 5", "sections 22 to 28", "Part 21A", "Part 24", "Part 10", "section 1110B", "the regulations",
                 "Companies House's own guidance", "only as far as registration"):
        assert part in r["not_read"], (part, "not kept as not read")
    for s in ("s.9(3A)", "s.9A", "s.12(4) to (7)", "s.12A(1A)", "s.16(6)", "s.11(2)"):
        assert s in r["not_in_force"], (s, "a duty not in force is not said so")
    assert all(p["page"] in READING for p in r["pages"]) and r["page"] in READING
    row = next(x for x in _load("docs/REGULATORY_APPLICABILITY.json")["rows"] if x["id"] == "uk-incorporation-trigger-1")
    assert row["sources"] == ["companies-act-2006-business-names", r["id"]]
    assert row["status"] == "unresolved" and row["holds"] == ["H25", "H31", "H36", "H38"], row["status"]
    assert "opens nothing and is not legal advice" in row["note"], row["note"]
    from agentic_core import holds
    assert all(holds.rows()[h]["released_on"] is None for h in row["holds"]), "a hold was released"


def test_g174_e1_the_admissions_route_names_both_pages_with_their_nation_and_level():
    import asyncio
    from agentic_core.api import education as E
    body = asyncio.run(E.routes_out())
    assert [r["id"] for r in body["routes"]] == ["funding", "qualifications", "admissions", "providers"]
    a = body["routes"][2]
    assert (a["level"], a["nation"]) == ("school", ["England"])
    assert [b["source_row"] for b in a["beside"]] == ["ucas-filling-in-your-application"]
    b, row = a["beside"][0], _rows()["ucas-filling-in-your-application"]
    assert (b["page"], b["read_on"], b["nation"], b["level"]) == (row["page"], row["read_on"], ["UK"],
                                                                  "university or college"), b
    text = json.dumps({k: v for k, v in b.items() if k not in ("read_on", "status_said", "read_by")})
    assert not re.search(r"deadline|2027|January|Personal details", text), text
    assert not [r["id"] for r in body["routes"] if r.get("beside") and r["id"] != "admissions"]
