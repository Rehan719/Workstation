"""G144 (merged round "Audit readiness", records pass B, and the remaining design rows): the Phase 11 items the audit's
code gate still held with no open row, read against the tree clause by clause and marked; the last class literals a
guard read by their palette name (FU-2702, FU-2975; P11.17); and the channels' upkeep on the page (FU-3068; P9.4).

    test_g144_records_       every G144 COMPLETION RECORD cites guards the suite holds, its item is marked by G144's round
                             and has no open row; P9.4 is not marked: FU-3068 is open and names what it waits for
    test_g144_p117_p1114_    the appearance step's own planted defects, its 320px reflow and the shell mirrored
    test_g144_p118_          an `any` planted in packages/ui fails tsc's strict check
    test_fu2702_fu2975_      the codemod's dry run lists no skip but Arabic nodes; the guards read the semantic names
    test_fu3068_             the list beside a lost channel, the author's removal from the pair's channel, the pages

Nothing here boots a browser, touches the network or flips a switch: sign-in is turned on by monkeypatch in the test's
own process, and every account, entity and store is made-up."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp/src"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g42_entities import EA, EB, _in_force, g42  # noqa: E402,F401
from test_g82_organisation3 import _cut_off, _doors  # noqa: E402
from test_mvp_spine import client  # noqa: E402,F401

BY = "W3497"
HEAD = "COMPLETION RECORD (merged round G144, 2026-12-26)"
MARKED = ("P11.5", "P11.6", "P11.7", "P11.8", "P11.14", "P11.15", "P11.17", "P11.18")


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


def _module(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_g144_records_every_marked_item_cites_guards_the_suite_holds_and_p94_waited_for_the_owners_rule():
    """L1 each marked item's record is before its ROUNDS line, cites at least one guard, and every guard or rendered test
    it cites exists; L2 the item is marked by this round and none of its rows is open; L3 CHANGED ON PURPOSE (G164,
    2026-12-26): the Owner ruled who repairs ("Yes, only people in it"), so FU-3068 is closed and P9.4 is marked by G164."""
    from agentic_core import plan_followups as pf
    text = _read("docs/FABLE_DELIVERY_PROMPT.md")
    blocks = pf._item_blocks(pf.delivery_plan_body(text))
    items = {i["slot"]: i for i in pf.plan_items(text)}
    rows = [r for r in pf.raw_items(pf.load()) if isinstance(r, dict)]
    defined = set()
    for f in (ROOT / "integration_tests").glob("test_*.py"):
        defined |= set(re.findall(r"(?m)^(?:async )?def (test_\w+)\(", f.read_text(encoding="utf-8")))
    tsx = {p.name for p in (ROOT / "apps").rglob("*.test.ts*") if "node_modules" not in p.parts}
    assert {s for s, b in blocks.items() if HEAD in b} == set(MARKED), "L1"
    for slot in MARKED:
        block = blocks[slot]
        assert block.index(HEAD) < block.index("ROUNDS:"), ("L1", slot)
        rec = " ".join(block.split(HEAD, 1)[1].split("ROUNDS:", 1)[0].split())
        tests = set(re.findall(r"\btest_[a-z0-9_]+\b(?!\.py)", rec))
        assert tests and all(any(d.startswith(t) for d in defined) for t in tests), ("L1", slot, tests)
        assert set(re.findall(r"\b[\w.]+\.test\.tsx?\b", rec)) <= tsx, ("L1", slot)
        assert "blind" in rec, ("L1: the record does not say its guards were seen red", slot)
        assert items[slot]["done"] and items[slot]["done_by"] == BY and f"Marked done {BY}." in rec, ("L2", slot)
        assert not [r["id"] for r in rows if r.get("slot") == slot and r.get("status") == "open"], ("L2", slot)
    #  CHANGED ON PURPOSE (W3550, 28 Dec 2026): review of G144 found P11.21's clause (4) not met (no view named, no picture
    #  kept) and kept it open with its row; both closed together once the place the pictures are kept was on record
    kept = [r for r in rows if r.get("slot") == "P11.21" and "eleven" in r["title"]]
    assert items["P11.21"]["done_by"] == "W3550" and [(r["status"], r["closed_by"]) for r in kept] == [("done", "W3550")], "L3: P11.21"
    assert json.loads((ROOT / "docs/DESIGN_VIEWS.json").read_text(encoding="utf-8"))["kept_at"], "L3: P11.21 has no place"
    row = next(r for r in rows if r["id"] == "FU-3068")
    assert items["P9.4"]["done"] and items["P9.4"]["done_by"] == row["closed_by"] == "W3521", "L3"
    assert row["slot"] == "P9.4" and row["status"] == "done" and "only people in it" in row["close_note"], "L3"


def test_g144_p117_p1114_the_appearance_step_names_its_own_planted_defects_reflows_at_320_and_mirrors_the_shell():
    """P11.7's ACCEPT ("the step red on a planted 2:1 text pair, a planted 2000px-wide element, a planted infinite pulse
    under reduced motion") and P11.14's (320 for the shell; dir=rtl draws the dock on the left; zero physical sides).
    L1 before any route the step measures a page of its own holding the defects (and a 9px label, P11.6) WITH THE FUNCTIONS THE ROUTES ARE
       MEASURED WITH, and fails when one is not named;
    L2 each load at 375 is drawn again at 320, its overflow a failure as the others are, and a window that did not take
       that width is a failure, not a pass; at every width what the page column cuts off is a failure too (review of
       G144: the column hides what is wider than itself, so the window's width never grew and seven deep routes passed
       with a control out of reach);
    L3 the shell is drawn in English, Arabic and Urdu, the navigation and the dock each on its side of the page, or fails;
    L4 the census of the tree now: no physical side in the five shell files."""
    js = _read("scripts/appearance_smoke.mjs")
    plants, routes = js.index("const DEFECTS = `"), js.index("for (const [route] of ROUTES) {")
    assert plants < routes, "L1: the plants are measured after the routes"
    leg = js[plants:js.index("async function shot(")]
    for need in ("#planted-pair { color: #b8b8b8;", "#planted-wide { width: 2000px;", "#planted-small { font-size: 9px; }", "animation: planted-pulse 1s infinite",
                 "page.evaluate(measureText)", "page.evaluate(measureWidth)", "page.evaluate(measureLoops)",
                 "failures.push('planted: contrast:", "failures.push('planted: overflow:", "failures.push('planted: legibility:",
                 "failures.push('planted: motion:",
                 "failures.push('planted: overflow: the control past the page column", "#planted-main { width: 300px; overflow-x: hidden; }",
                 "reducedMotion: 'reduce'"):
        assert need in leg, ("L1", need)
    each = js[routes:js.index("const MIRRORED = ")]
    for fn in ("measureText", "measureWidth", "measureLoops"):
        assert f"page.evaluate({fn})" in each, ("L1: a route is measured by another function", fn)
    for need in ("export const REFLOW = 320;", "await page.setViewportSize({ width: REFLOW, height: 900 });",
                 "if (n.v !== REFLOW) find('overflow'", "else if (n.w > n.v + 1) find('overflow', String(n.w),",
                 "if (o.cut.length) find('overflow', '',", "if (n.v === REFLOW && n.cut.length) find('overflow', '',"):
        assert need in js, ("L2", need)
    mirror = js[js.index("const MIRRORED = "):js.index("await browser.close();\n\nconst seconds")]
    assert {m for m in re.findall(r"\['(\w\w)', '(\w+)'\]", mirror)} == {("en", "dark"), ("ar", "dark"), ("ar", "light"),
                                                                        ("ur", "dark")}, "L3"
    assert "rtl ? at.dock < at.page && at.page < at.nav : at.nav < at.page && at.page < at.dock" in mirror, "L3"
    assert "else failures.push(`${leg}: mirrored:" in mirror, "L3"
    ac = _module("scripts/appearance_census.py", "_g144_appearance_census")
    by = {f["path"]: f for f in ac.measure(ROOT, pinned=False)["files"]}
    for name in ("Shell", "Header", "Sidebar", "Dock", "CommandPalette"):
        rel = f"apps/workstation-superapp/src/components/layout/{name}.tsx"
        assert by[rel]["physical_sides"] == 0, ("L4", name)
        code = re.sub(r"/\*.*?\*/|(?<![:'\"`])//[^\n]*", "", _read(rel), flags=re.S)
        assert not re.search(r"(?<![\w-])(?:border-[lr]|rounded-[lr]|text-(?:left|right))(?![\w])", code), ("L4", name)


def test_g144_p118_an_any_planted_in_the_shared_package_fails_its_strict_type_check(tmp_path):
    """P11.8's ACCEPT ("a planted `any` in packages/ui fails tsc's strict check for the package"). strict alone passes an
    `any` a person writes, so packages/ui/src/noAny.ts reads every exported component's props.
    L1 the package is strict, index.tsx (which the app's build reads) carries the check, and no `any` is written in the
       package's code; L2 (where node and typescript are installed) a copy of the package passes tsc as it is, and fails
       it with a prop typed `any`, with a component's props typed `any`, and with an untyped component."""
    assert '"strict": true' in _read("packages/ui/tsconfig.json") and '"strict": true' in _read(
        "apps/workstation-superapp/tsconfig.json")
    assert "export type { UiIsTyped } from './noAny';" in _read("packages/ui/src/index.tsx"), "L1"
    assert "export type UiIsTyped = None<AnyIn<typeof import('./index')>>;" in _read("packages/ui/src/noAny.ts"), "L1"
    for f in sorted((ROOT / "packages/ui/src").glob("*.ts*")):
        code = re.sub(r"/\*.*?\*/|(?<![:'\"`])//[^\n]*", "", _read(f.relative_to(ROOT).as_posix()), flags=re.S)
        assert not re.search(r"(?::|\bas|<|,)\s*any\b(?=\s*[\[\]>;,)=&|{])", code), ("L1: an `any` is written", f.name)
    tsc, node = ROOT / "node_modules/typescript/bin/tsc", shutil.which("node")
    if node is None or not tsc.is_file():
        return                                            # the backend CI job installs no frontend tools
    #  as deep as the package, so its imports resolve as its own do; under data/, which git ignores and no census walks: a copy
    #  in packages/ was read by the capability census of a run beside this one, and test_w2000_ failed on 27 Dec 2026
    copy = ROOT / "data" / f"_g144_ui_{tmp_path.name}"
    try:
        shutil.copytree(ROOT / "packages/ui", copy, ignore=shutil.ignore_patterns("node_modules", "dist"))

        def check():
            ran = subprocess.run([node, str(tsc), "--noEmit", "-p", str(copy)], capture_output=True, text=True,
                                 cwd=ROOT, timeout=600)
            return ran.returncode, ran.stdout
        assert check()[0] == 0, ("L2: the package as it is", check()[1][:600])
        index = copy / "src/index.tsx"
        body = index.read_text(encoding="utf-8")
        for old, new, names in (("variant?: ButtonVariant", "variant?: any", '["Button", "variant"]'),
                                (", title, ...rest }: BadgeProps)", ", title, ...rest }: any)", '"Badge"'),
                                ("...props }: CardProps)", "...props })", "implicitly has an 'any' type")):
            assert old in body, old
            index.write_text(body.replace(old, new, 1), encoding="utf-8")
            code, out = check()
            assert code != 0 and names in out, ("L2: a planted `any` passed", new, out[:400])
    finally:
        shutil.rmtree(copy, ignore_errors=True)


def test_fu2702_fu2975_no_literal_is_kept_for_a_guard_and_the_codemod_skips_arabic_nodes_only():
    """FU-2702 and FU-2975 (P11.17). L1 the dry run over every wave and the class maps changes nothing, and every literal
    it skips is on an Arabic node, its aria-hidden state or its label; L2 no skip is a guard's, a rendered test's or a
    data-testid's; L3 the recorded fall of each wave is the census's (test_w2408_ and test_w2409_ compare them) and lower
    than it was with the guards' literals kept."""
    cm = _module("scripts/token_codemod.py", "_g144_token_codemod")
    roles = cm.table()
    rx, guards, pins, read = cm._colour_rx(roles), cm.guard_strings(), cm.pinned_lines(), cm.tested_classes()
    skips = []
    for rel in [f for w in cm.WAVES.values() for f in w] + list(cm.MAPS):
        raw, out, changes, kept = cm.plan(rel, roles, rx, guards, pins, read)
        assert changes == [] and out == raw, ("L1", rel, changes[:2])
        skips += [(rel, *s) for s in kept]
    left = [s for s in skips if not s[3].startswith(("an Arabic node", "Arabic script"))]
    assert left == [], ("L2: a literal kept for a guard", left[:5])
    assert 10 <= len(skips) <= 18, ("L1: the Arabic nodes' literals", len(skips))
    w = roles["measured_g31"]["waves"]
    assert roles["measured"]["after_uses"] < 577 and w["2"]["after_uses"] < 172 and w["4"]["after_uses"] < 148, "L3"


# ── FU-3068 (P9.4) ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu3068_a_lost_channel_is_listed_beside_the_others_and_its_readers_are_offered_its_repair(
        client, g42):  # noqa: F811
    """R1 one channel whose record cannot be read is listed as not read, in the refusal's own words, with no number
    guessed and nothing to post into, and the other channels are listed whole beside it; a reader is told they may repair
    it, the entity's owner or not (CHANGED ON PURPOSE, G164: the Owner's ruling of 26 Dec 2026); the list writes nothing. R2 a channels.json that cannot be read is still 503. R3 after the
    owner's repair it is listed as any other."""
    from agentic_core import holds
    from agentic_core.org import comms
    M, H = g42, _doors(client, g42)
    base = f"/api/v1/org/{EA}/channels"
    real = holds.is_open
    M["mp"].setattr(holds, "is_open", lambda h, u: True if h == "H44" else real(h, u))
    ids = [client.post(base, headers=H["a"], json={"kind": "announcements", "title": t}).json()["channel_id"]
           for t in ("made-up lost", "made-up whole")]
    here = comms.Here(EA)
    lost, whole = (comms.find_channel(EA, i, here.owner_id, here) for i in ids)
    comms.post(EA, whole, here.owner_id, here, "made-up words", "k-w", None, False, [])
    _cut_off(comms, M["mp"], lambda: comms.post(EA, lost, here.owner_id, here, "cut off", "k-1", None, False, []))
    folder = comms._log_dir(EA, ids[0])

    def snap():
        return {str(p): p.read_bytes() for p in folder.parent.rglob("*.json")}
    before = snap()
    r = client.get(base, headers=H["a"])
    assert r.status_code == 200, r.text[:300]
    got = {c["channel_id"]: c for c in r.json()["channels"]}
    assert got[ids[1]]["last_seq"] == 1 and "not_read" not in got[ids[1]], "R1: the whole channel"
    row = got[ids[0]]
    assert row["not_read"] and row["last_seq"] is None and row["may_post"] is False and row["may_repair"] is True, row
    with M["mp"].context() as m:                          # the same reader, no longer the entity's owner
        init = comms.Here.__init__

        def not_owner(self, *a, **k):
            init(self, *a, **k)
            self.owner_id = "acct-someone-else"
        m.setattr(comms.Here, "__init__", not_owner)
        shown = {c["channel_id"]: c for c in client.get(base, headers=H["a"]).json()["channels"]}
        assert shown[ids[0]]["may_repair"] is True, "R1: a reader who is not the owner is not offered the repair"
        assert client.post(f"{base}/{ids[0]}/repair", headers=H["a"], json={}).status_code == 409
    for not_typed in (True, "1"):                         # review of G144: `true` was read as 1 and repaired it
        assert client.post(f"{base}/{ids[0]}/repair", headers=H["a"], json={"confirm_last": not_typed}).status_code == 422
    assert snap() == before, "R1: the list, or a repair with no number, wrote"
    assert client.post(f"{base}/{ids[0]}/repair", headers=H["a"], json={"confirm_last": 1}).status_code == 200
    after = {c["channel_id"]: c for c in client.get(base, headers=H["a"]).json()["channels"]}
    assert "not_read" not in after[ids[0]] and after[ids[0]]["last_seq"] == 1, "R3"
    comms._channels_path(EA).write_bytes(b'{"channels": [')
    assert client.get(base, headers=H["a"]).status_code == 503, "R2"


def test_fu3068_an_author_removes_their_own_message_from_the_pair_channel_and_nobody_elses(client, g42):  # noqa: F811
    """Q1 the gate's order as the pair's read and post (401, 423 the hold H67, 404 no member, 404 no agreement); Q2 the
    author without the number typed back is refused (409) with nothing changed; with it the words are shown to neither
    side, its place, number and time stay, and the other side reads "removed by its author"; again is no second act. Q3
    the other entity's owner, and this entity's owner on the other side's message, are answered as for no id. Q4 the words
    are kept as the message's version, in the author's own export only, and the author's erasure blanks them. Q5 the
    messages around it are as they were."""
    from agentic_core import holds
    from agentic_core.org import comms
    M, H = g42, _doors(client, g42)
    U = "/api/v1/org/{}/between/{}"
    real = holds.is_open
    none = "msg-" + "0" * 12
    url = U.format(EA, EB) + f"/{none}/remove"
    assert client.post(url, json={"confirm_seq": 1}).status_code == 401
    assert client.post(url, headers=H["a"], json={"confirm_seq": 1}).status_code == 423, "Q1: H67"
    M["mp"].setattr(holds, "is_open", lambda h, u: True if h in ("H67", "H44") else real(h, u))
    M["mp"].setenv("A2A_ENTITIES", "true")
    assert client.post(url, headers=H["c"], json={"confirm_seq": 1}).status_code == 404
    assert client.post(url, headers=H["a"], json={"confirm_seq": 1}).status_code == 404, "Q1: no agreement"
    _in_force(M, EB, EA, ["a2a.message"], "b", "a")
    say = lambda s, d, h, t, k: client.post(U.format(s, d), headers=h, json={"body": t, "idempotency_key": k}).json()["message"]
    mine = say(EA, EB, H["a"], "G144-A first", "k1")
    theirs = say(EB, EA, H["b"], "G144-B answer", "k2")
    say(EA, EB, H["a"], "G144-A second", "k3")
    act = lambda s, d, h, m, n: client.post(U.format(s, d) + f"/{m['message_id']}/remove", headers=h, json={"confirm_seq": n})
    read = lambda s, d, h: client.get(U.format(s, d), headers=h).json()["messages"]
    before = read(EB, EA, H["b"])
    for n in (0, 2):
        r = act(EA, EB, H["a"], mine, n)
        assert r.status_code == 409 and "typed back" in r.json()["detail"], ("Q2", r.text[:200])
    assert act(EA, EB, H["a"], mine, True).status_code == 422, "Q2: `true` was read as the number 1"   # review of G144
    lost = act(EB, EA, H["b"], mine, 1)
    assert lost.status_code == 404 and act(EA, EB, H["a"], theirs, 2).status_code == 404, "Q3"
    assert lost.json() == act(EB, EA, H["b"], {"message_id": none}, 1).json(), "Q3: another's reads apart from none"
    assert read(EB, EA, H["b"]) == before, "Q2, Q3: a refusal changed something"
    r = act(EA, EB, H["a"], mine, 1)
    assert r.status_code == 200 and r.json()["message"]["removed"] == comms.REMOVED["author"], r.text[:300]
    seen = read(EB, EA, H["b"])
    assert "G144-A first" not in json.dumps(seen) and "G144-A first" not in json.dumps(read(EA, EB, H["a"])), "Q2"
    assert (seen[0]["seq"], seen[0]["at"], seen[0]["material"], seen[0]["removed"], seen[0]["author_label"]) == (
        1, before[0]["at"], None, comms.REMOVED["author"], f"a member of {EA}"), ("Q2", seen[0])
    assert seen[1:] == before[1:], "Q5"
    assert act(EA, EB, H["a"], mine, 1).json()["message"]["removed"] == comms.REMOVED["author"]
    out = client.get(f"/api/v1/org/{EA}/messages/export", headers=H["a"]).json()
    row = next(m for m in out["messages"] if m["seq"] == 1 and m["channel_kind"] == "between entities")
    assert row["removed"] == comms.REMOVED["author"] and [v["body"] for v in row["versions"]] == ["G144-A first"], "Q4"
    assert "G144-A" not in client.get(f"/api/v1/org/{EB}/messages/export", headers=H["b"]).text, "Q4"
    author = next(iter(comms._pair_logs()))[1].all_messages(next(iter(comms._pair_logs()))[1].head())[0]["author"]
    comms.erase_between(author)
    kept = "".join(p.read_text(encoding="utf-8") for p in comms._between_root().rglob("*.json"))
    assert "G144-A" not in kept and author not in kept and "G144-B answer" in kept, "Q4: an erasure left the words"


def test_fu3068_the_pages_ask_the_repair_and_the_removal_and_the_open_channel_is_never_repaired_by_opening_it(tmp_path):
    """The page's own rules, in its source: the first press asks the route what it would take with no number; the second
    sends what the owner typed; the page never fills the number in; a lost channel's messages are not asked for; the
    author's Remove sends the message's number only once it is typed. V the rendered tests, where node is installed."""
    page = _read("apps/workstation-superapp/src/pages/Messages.tsx")
    for need in ("onClick={() => askRepair(null)}", "onClick={() => askRepair(Number(repair.typed))}",
                 "disabled={repair.busy || !/^\\d+$/.test(repair.typed)}", "if (lostId === open) { setMsgs([]); return; }",
                 "{lost.may_repair ? ("):
        assert page.count(need) == 1, need
    assert page.count("askRepair(") == 2 and "typed: String(" not in page, "the repair is asked elsewhere, or typed for them"
    pair = _read("apps/workstation-superapp/src/components/org/BetweenChannel.tsx")
    assert "{m.yours && !m.removed && removing?.id !== m.message_id && (" in pair
    assert "disabled={busy || removing.typed !== String(m.seq)}" in pair and pair.count("remove(m)") == 1
    from test_mvp_spine import _m02_vitest
    for rel, need in (("pages/Messages.test.tsx", 2), ("components/org/BetweenChannel.test.tsx", 1)):
        assert _read("apps/workstation-superapp/src/" + rel).count("FU-3068") >= 1, rel
        cases = _m02_vitest(ROOT, rel, "", tmp_path)
        if cases is not None:
            assert len(cases) >= need and set(cases.values()) == {"passed"}, (rel, cases)
