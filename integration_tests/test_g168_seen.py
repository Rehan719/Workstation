"""G168 (merged round) - THE LAST CLAIMS ABOUT WHAT A PERSON SEES (FU-2171), WHAT AN UNREAD ID CARRIES (FU-3445), AND THE
LAST THIRTEEN CAPTURES (FU-2097). The tasks from outside (FU-3060) are test_g168_outside.py's.

The census (scripts/page_guard_census.py) names each scan and the render beside it; no scan was removed."""
from __future__ import annotations

import json
import re

from test_g150_seen import NOT_THERE, ROOT, _block, _census, _reads


def _row(rid):
    return next(r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"] if r["id"] == rid)


def _present(body: str, blk: str, tid: str) -> list:
    """Where the test reads the id as present: G150's rule, and a one-line helper of the file, given the id or fixed on it."""
    t = r"['\"`]" + re.escape(tid) + r"['\"`]"
    given = {n for n, _a in re.findall(r"(?m)^\s*const (\w+) = (?:async )?\((\w+): string\) =>[^\n]*?ByTestId\(\2\)", body)}
    fixed = re.findall(r"(?m)^\s*const (\w+) = (?:async )?\([^)\n]*\) =>[^\n]*?ByTestId\(\s*" + t, body)
    rx = [rf"\b{n}\(\s*{t}" for n in given] + [rf"\b{n}\(\)" for n in fixed]
    more = [m for r in rx for m in re.finditer(r, blk) if not NOT_THERE.match(blk[m.end():m.end() + 60])]
    return sorted(_reads(body, blk, tid) + more, key=lambda m: m.end())


def test_g168_each_of_the_last_scan_only_claims_is_held_beside_a_render_that_reads_it_present():
    """FU-2171. C1 no claim about what a person sees is held by a scan alone, and the census is current; C2 each of
    G168's entries: the file renders a page the scan names, from a captured answer; the test of that title is in it once;
    it reads each data-testid (or, where the sentence has none, the words the entry names) as present and waits for the
    page first; the id is one a page of the scan declares; C3 no scan was removed, and the one re-classed says why;
    C4 the row's count is the census's."""
    pc = _census()
    d = pc.census(ROOT)
    assert pc.dumps(d) == (ROOT / pc.OUT).read_text(encoding="utf-8"), "C1: page_guard_census.py --write"
    assert d["scan_only_no_open_clause"] == [] and d["totals"]["scan_only_seen_claims"] == 0, "C1"
    ours = [r for r in pc.RENDERS if "seen" in r]
    assert len(ours) == len(pc.G168_HELD) and len({r["scan"] for r in ours}) == 31, (len(ours), len({r["scan"] for r in ours}))
    bad = []
    for r in ours:
        body = (ROOT / r["rendered"]).read_text(encoding="utf-8")
        page, blk = d["tests"][r["scan"]], _block(body, r["seen"])
        if not re.search(r"(?m)^import \w+ from '(?:\.\.?/)+[\w./-]+\.fixture\.json';", body):
            bad.append((r["seen"], "reads no captured answer"))
        if r["rendered"] not in page["rendered_tests"]:
            bad.append((r["seen"], "renders no page its scan names"))
        if not blk:
            bad.append((r["seen"], "not in the file once by that title"))
            continue
        if not r["testids"] and not r.get("reads"):
            bad.append((r["seen"], "names nothing it reads"))
        for what in [*r["testids"], *([None] if r.get("reads") else [])]:
            ends = [m.end() for m in _present(body, blk, what)] if what else [blk.find(r["reads"])] if r["reads"] in blk else []
            if not ends:
                bad.append((r["seen"], what or r["reads"], "never read as present"))
            elif not re.search(r"waitFor\(|\.find(?:All)?By|\bawait\b", blk[:ends[-1]]):
                bad.append((r["seen"], what, "read before the page settles"))
            if what and not set(d["testids"].get(what, {}).get("pages", [])) & set(page["pages"]):
                bad.append((r["seen"], what, "declared by no page the scan names"))
    assert not bad, ("C2", bad)
    spine = pc.spine_tests((ROOT / pc.SPINE).read_text(encoding="utf-8"))
    over = {k: v for k, v in pc.OVERRIDES.items() if v[1].startswith("G168")}
    assert not [n for n in [r["scan"] for r in ours] + list(over) if n not in spine], "C3: a scan was removed"
    assert len(over) == 1 and all(k == "source" and len(why) > 100 for k, why in over.values()), "C3"
    #  review of G168: the one line of it a person sees is held by the render its reason names
    render = (ROOT / pc.SRC / "pages/enterprise/ChangeControlAgency.records.test.tsx").read_text(encoding="utf-8")
    assert "ChangeControlAgency.records.test.tsx" in next(iter(over.values()))[1], "C3"
    assert "not.toContain('Loading details')" in _block(render, "G168 review: a change whose details could not be read "
                                                        "says so and why, and is not left loading or called empty"), "C3"
    row = _row("FU-2171")
    assert row["status"] == "done" and row["title"].startswith("0 claims") and row["closed_by"], "C4"


def test_g168_every_unread_id_says_what_it_carries_and_none_a_person_acts_on_is_unread():
    """FU-3445. A1 the rule reads the element: a refusal, a price, a status line and a warning are "acts", a button
    "control", an element with no words "structure", a plain sentence "says", and a wrapper whose id says refusal is
    never structure; A2 every unread id carries one of the four and they add up; A3 none a person acts on is unread, and
    each such id has a test that reads it as present, not only as absent; A4 the row says the counts."""
    pc = _census()
    page = """<div data-testid="a-wrap">{/* a refused note */}<p data-testid="a-refusal">{err}</p></div>
      <div data-testid="b-refused-list">{xs.map(x => <li key={x}>{x}</li>)}</div>
      <button type="button" onClick={() => go()} data-testid="b-go">Go</button>
      <span data-testid="c-note">Counted from {n} records</span>
      <span data-testid="d-line">Costs {n} WST a month</span>
      <p role="status" data-testid="e-said">{said}</p>
      <p data-testid="f-line" className="text-danger">{x.why}</p>"""
    assert {i: pc.kind_of(page, i) for i in ("a-wrap", "a-refusal", "b-refused-list", "b-go", "c-note", "d-line", "e-said", "f-line")} == {
        "a-wrap": "structure", "a-refusal": "acts", "b-refused-list": "acts", "b-go": "control", "c-note": "says",
        "d-line": "acts", "e-said": "acts", "f-line": "acts"}, "A1"
    d = pc.census(ROOT)
    t = d["totals"]
    unread = {i: e for i, e in d["testids"].items() if not e["exercised"]}
    assert all(e["carries"] in ("acts", "says", "control", "structure") for e in unread.values()), "A2"
    n = {k: t[f"testids_{k}_not_exercised"] for k in ("acts", "says", "control", "structure")}
    assert sum(n.values()) == t["testids_not_exercised"] == len(unread) > 100, ("A2", n)
    assert n["acts"] == 0, ("A3: read each in a rendered test on a captured answer",
                            sorted(i for i, e in unread.items() if e["carries"] == "acts"))
    src = ROOT / pc.SRC
    rendered = [f.read_text(encoding="utf-8") for f in src.rglob("*.test.tsx")]
    pages = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for p in src.rglob("*.tsx") if ".test." not in p.name}
    only_absent = []
    for i, e in d["testids"].items():
        if "acts" not in {pc.kind_of(pages[p], i) for p in e["pages"]}:
            continue
        if not any(not NOT_THERE.match(b[m.end():m.end() + 60]) for b in rendered if i in b
                   for m in re.finditer(r"['\"`]" + re.escape(i) + r"['\"`]", b)):
            only_absent.append(i)
    assert only_absent == [], ("A3: a test asserts it only absent", only_absent)
    row = _row("FU-3445")
    assert row["status"] == "done" and re.search(r"\d+ mark structure only", row["note"]), "A4"


def test_g168_the_last_captures_set_a_switch_only_by_monkeypatch_and_reach_no_outside_host():
    """FU-2097. F1 each of the thirteen fixtures names the kept capture and no longer has a "how" in its place; F2 the three
    kept captures pass the screen every kept script passes (test_w1769's), and none runs without CAPTURE_OUT; F3 no
    fixture in the INDEX waits for a script; F4 the row's count is INDEX's."""
    from test_mvp_spine import _m15_capture_problems
    idx = json.loads((ROOT / "scripts/round_tools/captures/INDEX.json").read_text(encoding="utf-8"))["fixtures"]
    cap = "scripts/round_tools/captures/g168_capture.py"
    ours = [k for k, e in idx.items() if cap in e.get("scripts", [])]
    assert len(ours) == 13 and all("how" not in idx[k] for k in ours), ours
    text = (ROOT / cap).read_text(encoding="utf-8")
    assert not [k for k in ours if k.split("/src/")[1].split("/")[-1].removesuffix(".fixture.json") not in text], "F1"
    for name in ("g168_capture.py", "g168_outside_capture.py", "g168_immersive_capture.py"):
        src = (ROOT / "scripts/round_tools/captures" / name).read_text(encoding="utf-8")
        assert _m15_capture_problems(name, src) == [], name
        assert 'os.environ.get("CAPTURE_OUT")' in src and "pytest.skip(" in src, name
    left = [k for k, e in idx.items() if e.get("how") and e.get("not_kept")]
    row = _row("FU-2097")
    assert left == [] and row["status"] == "done" and "0 of the fixtures" in row["note"], left


def test_g168_a_captured_answer_that_is_varied_is_marked_as_made_up():
    """Review of G168. Where a capture did not hold the state a claim quotes, a G168 test lays a part over the captured
    answer. M1 every such test says, in its own block, that the part is made up; M2 the rule finds the ones there are."""
    seen, bad = 0, []
    for f in sorted((ROOT / _census().SRC).rglob("*.test.tsx")):
        body = f.read_text(encoding="utf-8")
        for m in re.finditer(r"(?ms)^  it(?:\.each\(.*?\))?\((['\"])(G168 .*?)\1, .*?^  \}\);", body):
            if re.search(r"\{ \.\.\.(?!props|OWNER|PERSON|init)", m.group(0)):
                seen += 1
                if not re.search(r"made[- ]up", m.group(0), re.I):
                    bad.append((f.name, m.group(2)))
    assert not bad, ("M1", bad)
    assert seen > 40, ("M2", seen)
