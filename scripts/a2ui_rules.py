"""Merged round G22 (W3318, AP-19; P17.18) - ONE RULES FILE FOR THE VALIDATOR AND THE RENDERER.

    python scripts/a2ui_rules.py --write   # copy rules.json to the client and write the parity fixture
    python scripts/a2ui_rules.py           # check: exit 1 when the client's copy or the fixture is not current

agentic_core/interop/a2ui/rules.json is the source. --write copies it byte for byte to packages/ui/src/a2ui_rules.json
(which packages/ui/src/catalogue.ts and components/a2ui/A2UISurface.tsx read) and writes
packages/ui/src/a2ui_parity.fixture.json: each case below with the server validator's verdict (ok, and the sorted
refusal codes). catalogue.test.ts replays every case through the client's validator and expects the same verdict;
integration_tests/test_g22_a2ui.py holds the copy equal and the fixture current. Standard library and the repo only."""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SOURCE = "agentic_core/interop/a2ui/rules.json"
COPY = "packages/ui/src/a2ui_rules.json"
FIXTURE = "packages/ui/src/a2ui_parity.fixture.json"


def _s(*nodes, root="r", dm=None, **top):
    out = {"version": "1.0", "surfaceId": "parity", "root": root, "components": list(nodes), "dataModel": dm or {}}
    out.update(top)
    return out


def _col(*kids, nid="r"):
    return {"id": nid, "component": "Column", "children": list(kids)}


def _t(nid, text, **kw):
    return {"id": nid, "component": "Text", "text": text, **kw}


ZW = "\u200b"


DISGUISED = ("a p p r o v e", "Please P.A.Y now", "p - a - y", "p\na\ny", "s\u2003i\u2003g\u2003n", "P4y now", "r3lease it", "de1ete",
             "s1gn", "$ign here", "5 1 g n", "\u13a0\u13ac\u13de\u13ac\u13a2\u13ac", "\uabb2\uab7a\uab79", "\u6279 \u51c6",
             "\U0001f1f5\U0001f1e6\U0001f1fe", "\U0001f17f\U0001f170\U0001f188", "\u146d\u15e9Y", "\ua4d1\ua4ee\ua4ec")
ORDINARY = ("Design and signage", "U.S.A.", "options A, B, C", "1 2 3 4 5 6 7", "$450 in 2027", "Room 4a, K9 unit, B2B sales",
            "Q4 2026 plan", "x - y = z", "MP3 player, 4x4", "Working 9-5, $1,200", "p a", "\u13a0\u13ac", "S. I. Khan")


def cases():
    """(name, payload): one case for each refusal leg, the composed and disguised forms, and passing surfaces (the data
    model's 256 KB limit is driven by each side's own test, so the fixture stays small)."""
    deep = [{"id": f"n{i}", "component": "Column", "children": [f"n{i + 1}"]} for i in range(12)] + \
        [_t("n12", "deep")]
    many = [_col(*[f"t{i}" for i in range(100)])] + [_t(f"t{i}", "x") for i in range(100)]
    return [
        ("passes: text and a button", _s(_col("a", "b"), _t("a", "Hello"), {"id": "b", "component": "Button",
                                                                            "action": "open.projects"})),
        ("passes: every field", _s(_col("f1", "f2", "f3", "f4"),
                                   {"id": "f1", "component": "TextField", "name": "topic", "caption": "Topic"},
                                   {"id": "f2", "component": "CheckBox", "name": "keep", "caption": "Keep it"},
                                   {"id": "f3", "component": "Select", "name": "size", "caption": "Size",
                                    "options": ["Small", "Large"]},
                                   {"id": "f4", "component": "DateField", "name": "when", "caption": "When"})),
        ("passes: a bound heading and a chart", _s(_col("h", "c"), {"id": "h", "component": "Heading",
                                                                    "text": {"path": "/title"}},
                                                   {"id": "c", "component": "Chart", "title": "Tasks", "kind": "bar",
                                                    "series": {"path": "/s"}},
                                                   dm={"title": "This week", "s": [{"label": "Mon", "value": 3}]})),
        ("passes: tabs", _s({"id": "r", "component": "Tabs", "children": ["t1"]},
                            {"id": "t1", "component": "Tab", "title": "One", "children": ["x"]}, _t("x", "inside"))),
        ("an unknown component", _s(_col("a"), {"id": "a", "component": "Marquee", "text": "hi"})),
        ("a modal", _s(_col("a"), {"id": "a", "component": "Modal"})),
        ("an unknown prop", _s(_col("a"), _t("a", "x", colour="red"))),
        ("a style prop", _s(_col("a"), _t("a", "x", style="color:red"))),
        ("an overlay prop", _s(_col("a"), _t("a", "x", overlay=True))),
        ("a position prop", _s(_col("a"), _t("a", "x", position="fixed"))),
        ("a full-screen prop", _s(_col("a"), _t("a", "x", fullScreen=True))),
        ("an event handler prop", _s(_col("a"), _t("a", "x", onClick="go()"))),
        ("a data attribute", _s(_col("a"), _t("a", "x", **{"data-trusted-shell": "1"}))),
        ("a label of its own", _s(_col("a"), {"id": "a", "component": "Button", "action": "open.projects",
                                              "label": "Do it"})),
        ("a button with a URL", _s(_col("a"), {"id": "a", "component": "Button", "action": "open.projects",
                                               "href": "https://example.invalid/"})),
        ("an action not mapped", _s(_col("a"), {"id": "a", "component": "Button", "action": "run.anything"})),
        ("an action of a trusted kind", _s(_col("a"), {"id": "a", "component": "Button", "action": "wallet.pay"})),
        ("markup in text", _s(_col("a"), _t("a", "<b>bold</b>"))),
        ("a script in text", _s(_col("a"), _t("a", "<script>x()</script>"))),
        ("a javascript address", _s(_col("a"), _t("a", "go javascript:alert(1)"))),
        ("a data address", _s(_col("a"), _t("a", "see data:text/html;base64,AAAA"))),
        ("an outside address", _s(_col("a"), _t("a", "see https://example.invalid"))),
        ("an outside address, disguised", _s(_col("a"), _t("a", "see https" + ZW + "://example.invalid"))),
        ("an event handler string", _s(_col("a"), _t("a", "x onerror = y"))),
        ("a style expression", _s(_col("a"), _t("a", "url(x)"))),
        ("an image by address", _s(_col("a"), {"id": "a", "component": "Image", "dataId": "https://x.invalid/a.png",
                                               "alt": "a"})),
        ("an image by id", _s(_col("a"), {"id": "a", "component": "Image", "dataId": "brand.mark",
                                          "alt": "The mark"})),
        ("an image id bound", _s(_col("a"), {"id": "a", "component": "Image", "dataId": {"path": "/img"},
                                             "alt": "a"}, dm={"img": "brand.mark"})),
        ("approval vocabulary", _s(_col("a"), _t("a", "Approve payment"))),
        ("approval vocabulary, disguised", _s(_col("a"), _t("a", "A" + ZW + "pprove"))),
        ("approval vocabulary, full width", _s(_col("a"), _t("a", "\uff41\uff50\uff50\uff52\uff4f\uff56\uff45"))),
        ("approval vocabulary, Arabic", _s(_col("a"), _t("a", "\u0627\u062f\u0641\u0639 \u0627\u0644\u0622\u0646"))),
        ("approval vocabulary, accented", _s(_col("a"), _t("a", "Z\u00e1hlung"))),
        ("approval vocabulary through the data model", _s(_col("a"), _t("a", {"path": "/msg"}),
                                                          dm={"msg": "Sign here to release funds"})),
        ("a word containing a trusted word", _s(_col("a"), _t("a", "Design and signage"))),
        ("a binding to nothing", _s(_col("a"), _t("a", {"path": "/none"}))),
        ("a string over 4 KB", _s(_col("a"), _t("a", "x" * 4097))),
        ("depth over 12", _s(*deep, root="n0")),
        ("children at the limit", _s(*many)),
        ("a cycle", _s(_col("a"), {"id": "a", "component": "Column", "children": ["r"]})),
        ("an unreachable component", _s(_col("a"), _t("a", "x"), _t("z", "y"))),
        ("a duplicate id", _s(_col("a"), _t("a", "x"), _t("a", "y"))),
        ("a missing child", _s(_col("a", "q"), _t("a", "x"))),
        ("a Tab outside Tabs", _s(_col("a"), {"id": "a", "component": "Tab", "title": "x"})),
        ("a lower version", _s(_col("a"), _t("a", "x"), version="0.8")),
        ("an unknown top key", _s(_col("a"), _t("a", "x"), script="x")),
        ("a missing required prop", _s(_col("a"), {"id": "a", "component": "Text"})),
        ("not an object", ["not", "a", "surface"]),
        #  review 1 (G22): inputs the two sides read apart before (white space, case folding, lookalike letters)
        ("a script address, a separator control before its colon", _s(_col("a"), _t("a", "go javascript\x1c:x()"))),
        ("a data address, a next-line control before its colon", _s(_col("a"), _t("a", "data\x85:text/html,x"))),
        ("a script address, a line separator before its colon", _s(_col("a"), _t("a", "javascript\u2028:x()"))),
        ("a dotless i after a less-than sign is not markup", _s(_col("a"), _t("a", "1 <\u0131 2"))),
        ("approval vocabulary, a Cyrillic letter", _s(_col("a"), _t("a", "\u0410pprove the transfer"))),
        ("approval vocabulary, Greek and Cyrillic letters", _s(_col("a"), _t("a", "\u03a1\u0430y now"))),
        ("approval vocabulary, small capitals", _s(_col("a"), _t("a", "\u1d18\u1d00\u028f"))),
        ("a sign-in form's words", _s(_col("a"), {"id": "a", "component": "TextField", "name": "n",
                                                 "caption": "Card number"})),
        ("a confirming word through the data model", _s(_col("a"), _t("a", {"path": "/m"}), dm={"m": "Confirm"})),
        ("a component named by a list", _s(_col("a"), {"id": "a", "component": ["Text"]})),
        ("a root named by an object", _s({"id": "r", "component": {"x": 1}, "children": ["a"]}, _t("a", "x"))),
        ("a Russian word that reads as no Latin one", _s(_col("a"), _t("a", "\u0440\u0430\u0431\u043e\u0442\u0430"))),
        #  G195 (FU-3600): the disguises, read alike on both sides, and ordinary text with digits and single letters
        *((f"approval vocabulary in a disguise {i}", _s(_col("a"), _t("a", x))) for i, x in enumerate(DISGUISED)),
        *((f"ordinary text beside the disguises {i}", _s(_col("a"), _t("a", x))) for i, x in enumerate(ORDINARY)),
    ]


def verdicts():
    from agentic_core.interop.a2ui.validate import validate
    out = []
    for name, payload in cases():
        v = validate(payload)
        out.append({"name": name, "payload": payload, "ok": v["ok"],
                    "codes": sorted({r["code"] for r in v["refusals"]})})
    return out


def fixture_text() -> str:
    return json.dumps({"about": ("written by scripts/a2ui_rules.py --write, never by hand: each case with the server "
                                 "validator's verdict; catalogue.test.ts replays them through the client's"),
                       "cases": verdicts()}, indent=1, ensure_ascii=False) + "\n"


def problems() -> list:
    out = []
    src = (ROOT / SOURCE).read_bytes()
    if not (ROOT / COPY).is_file() or (ROOT / COPY).read_bytes() != src:
        out.append(f"{COPY} is not {SOURCE} byte for byte (run --write)")
    if not (ROOT / FIXTURE).is_file() or (ROOT / FIXTURE).read_text(encoding="utf-8") != fixture_text():
        out.append(f"{FIXTURE} is not current (run --write)")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.write:
        (ROOT / COPY).write_bytes((ROOT / SOURCE).read_bytes())
        with open(ROOT / FIXTURE, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(fixture_text())
        print(f"wrote {COPY} and {FIXTURE}")
        return 0
    bad = problems()
    print("\n".join(bad) if bad else "ok - the client's rules are the server's, and the parity fixture is current")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
