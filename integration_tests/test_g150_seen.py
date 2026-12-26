"""G150 (merged round) - WHAT A PERSON SEES, RENDERED (FU-2171, FU-399), AND THE CAPTURES WRITTEN AGAIN (FU-2097).

The census (scripts/page_guard_census.py) names each scan and the render beside it; no scan was removed. Its W1976
entries are held by test_w1976_; this file holds this round's, which name their test as "case", by the same rule."""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

APP = "apps/workstation-superapp/src"
NOT_THERE = re.compile(r"\s*\)?\s*\)?\s*\.(?:toBeNull\(\)|not\.toBeInTheDocument\(\)|toBeFalsy\(\)|toHaveLength\(0\)|toEqual\(\[\]\))")


def _census():
    import page_guard_census as pc
    return pc


def _block(body: str, title: str) -> str:
    """The body of the one test of this title in a rendered test file (its quotes read as the file escapes them)."""
    at = [m for q in ("'", '"', "`") for m in re.finditer(r"\n  it\(" + q + re.escape(title.replace(q, "\\" + q)) + q, body)]
    if len(at) != 1:
        return ""
    end = body.find("\n  });", at[0].end())
    late = body.find("\n  }, ", at[0].end())
    end = min(x for x in (end, late) if x > 0)
    return body[at[0].end():end]


def _reads(body: str, blk: str, tid: str) -> list:
    helpers = re.findall(r"(?m)^\s*(?:const|(?:async )?function) (\w+)\b[^\n]*(?:\n(?!  it\()[^\n]*){0,14}?ByTestId\(\s*['\"`]"
                         + re.escape(tid) + r"['\"`]", body)
    rx = r"ByTestId\(\s*['\"`]" + re.escape(tid) + r"['\"`]" + "".join(r"|\b" + h + r"\(" for h in set(helpers))
    return [m for m in re.finditer(rx, blk) if not NOT_THERE.match(blk[m.end():m.end() + 60])]


def test_g150_each_scan_an_open_item_names_is_held_beside_a_render_that_reads_it_present():
    """FU-399. C1 the census is current and lists no scan-only claim an open item names; C2 each of G150's entries: the
    file renders a page the scan names, from a captured answer, the test of that title is in it once, reads each
    data-testid as present (not only as absent) and waits for the page first, and the id is one the scan's page
    declares; C3 no scan was removed: every scan named is still in the spine, and the claims W1976's rows count are
    still counted by its own guard; C4 the rows: FU-399 is closed only while C1 holds."""
    pc = _census()
    d = pc.census(ROOT)
    assert pc.dumps(d) == (ROOT / pc.OUT).read_text(encoding="utf-8"), "C1: page_guard_census.py --write"
    assert d["scan_only_open_item"] == {} and d["totals"]["scan_only_open_item"] == 0, "C1"
    ours = [r for r in pc.RENDERS if "case" in r]
    assert {r["scan"] for r in ours} == set(pc.OPEN_ITEM_SCANS) and len(ours) == len(pc.G150_HELD), "C2: a scan unheld"
    bad = []
    for r in ours:
        body = (ROOT / r["rendered"]).read_text(encoding="utf-8")
        page, blk = d["tests"][r["scan"]], _block(body, r["case"])
        if not re.search(r"(?m)^import \w+ from '(?:\.\.?/)+[\w./-]+\.fixture\.json';", body):
            bad.append((r["case"], "reads no captured answer"))
        if r["rendered"] not in page["rendered_tests"]:
            bad.append((r["case"], "renders no page its scan names"))
        if not blk:
            bad.append((r["case"], "not in the file once by that title"))
            continue
        for tid in r["testids"]:
            hits = _reads(body, blk, tid)
            if not hits:
                bad.append((r["case"], tid, "never read as present"))
            elif not re.search(r"waitFor\(|\.find(?:All)?By|\bawait\b", blk[:hits[-1].end()]):
                bad.append((r["case"], tid, "read before the page settles"))
            if not set(d["testids"].get(tid, {}).get("pages", [])) & set(page["pages"]):
                bad.append((r["case"], tid, "declared by no page the scan names"))
    assert not bad, ("C2", bad)
    spine = pc.spine_tests((ROOT / pc.SPINE).read_text(encoding="utf-8"))
    assert not [r["scan"] for r in pc.RENDERS if r["scan"] not in spine], "C3: a scan was removed"
    fu = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert fu["FU-399"]["status"] == "done" and "G150" in fu["FU-399"]["note"], "C4"
    left = d["totals"]["scan_only_no_open_clause"]
    assert fu["FU-2171"]["status"] == ("open" if left else "done") and f"{left} claims" in fu["FU-2171"]["title"], "C4"


def test_g150_the_captures_are_named_and_the_seven_written_again_set_a_switch_only_through_monkeypatch():
    """FU-2097. F1 the seven fixtures are captured by the kept test and no longer listed as having none; F2 it writes
    each of the seven, sets a switch by monkeypatch alone and names no outside host (test_w1769's own screen reads it);
    F3 what a rerun is compared by finds a changed status and a lost field; F4 the row's count is INDEX's."""
    from test_mvp_spine import _m15_capture_problems
    idx = json.loads((ROOT / "scripts/round_tools/captures/INDEX.json").read_text(encoding="utf-8"))["fixtures"]
    cap = "scripts/round_tools/captures/g150_signin_capture.py"
    text = (ROOT / cap).read_text(encoding="utf-8")
    seven = [k for k, e in idx.items() if cap in e.get("scripts", [])]
    assert len(seven) == 7 and all(k[len(APP) + 1:] in text and "how" not in idx[k] for k in seven), seven
    for name in ("g150_signin_capture.py", "g150_seen_capture.py"):
        src = (ROOT / "scripts/round_tools/captures" / name).read_text(encoding="utf-8")
        assert _m15_capture_problems(name, src) == [], name
    assert "monkeypatch.setenv(s, \"true\")" in text and "os.environ[" not in text.replace('os.environ["CAPTURE_OUT"]', "")
    ns: dict = {}
    exec(compile(text[text.index("def same_shape("):text.index("def _kept(")], cap, "exec"), ns)
    a = {"x": {"status": 200, "body": {"k": 1, "l": [{"m": 1}]}}}
    assert ns["same_shape"](a, a) == []
    b = {"x": {"status": 404, "body": {"k": 2, "l": [{"n": 1}]}}}
    assert ns["same_shape"](a, b) == ["/x/body/l[0]/m gone", "/x/body/l[0]/n new", "/x/status 200 is now 404"]
    row = next(r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"] if r["id"] == "FU-2097")
    m15 = [k for k, e in idx.items() if e.get("how") and e.get("not_kept")]
    assert row["status"] == ("open" if m15 else "done") and f"{len(m15)} of the fixtures" in row["note"], (len(m15), m15)
