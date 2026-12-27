"""G31 (merged round "Design 2": page waves 2-4 with AG-UI on every streaming page): D07 (W2409; P11.17), D08 (W2410;
P11.18) and AP-16 (W3315; P17.16; AP-17 folded in). One guard per absorbed brief (test_w2409_, test_w2410_,
test_w3315_) and the landing's (test_g31_). Nothing here boots a browser, touches the network or sets a switch: the
codemod and the censuses read source as text, the two routes are read by the AST, and the rendered tests run where the
frontend's runner is installed (the backend CI job installs none, and their legs then skip, as G12's do). Religious
content and children's pages: two reviews; no Arabic node, label, gate or held state is changed."""
from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/workstation-superapp/src"
sys.path.insert(0, str(ROOT))
ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


def _module(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _vitest(rel: str, tmp_path, n: int):
    """Run one rendered test file alone, as the spine's runner does; None where node or vitest is not installed."""
    sys.path.insert(0, str(ROOT / "integration_tests"))
    from test_mvp_spine import _m02_vitest
    cases = _m02_vitest(ROOT, rel, "", tmp_path)
    if cases is not None:
        assert len(cases) == n and set(cases.values()) == {"passed"}, (rel, cases)
    return cases


_CHECKED: dict = {}


def _codemod_check() -> str:
    """The codemod's dry run over every wave, once per process (it reads every integration test's strings)."""
    if "out" not in _CHECKED:
        ran = subprocess.run([sys.executable, str(ROOT / "scripts/token_codemod.py"), "--check"], capture_output=True,
                             text=True, cwd=ROOT, timeout=900)
        _CHECKED["out"] = (ran.returncode, ran.stdout)
    code, out = _CHECKED["out"]
    assert code == 0 and "would change: 0 literals" in out, out[-600:]
    return out


def _fall(cm, waves) -> tuple[int, int]:
    tok = json.loads(_read("docs/DESIGN_TOKENS.json"))
    palette = set(tok["names"]) - {"surface"}
    now = {f["path"]: f for f in json.loads(_read("docs/APPEARANCE_CENSUS.json"))["files"]}
    files = [f for w in waves for f in cm.WAVES[w]]
    after = sum(n for p in files for name, by in now[cm._path(p).relative_to(ROOT).as_posix()]["names"].items()
                if name in palette for n in by.values())
    rec = tok["roles"]["measured_g31"]["waves"]
    base = sum(rec[w]["base_uses"] for w in waves)
    assert after == sum(rec[w]["after_uses"] for w in waves), ("the recorded fall is not the census's", waves, after)
    assert all(rec[w]["files"] == len(cm.WAVES[w]) for w in waves)
    return base, after


# ── W2409 (D07; P11.17) ─────────────────────────────────────────────────────────────────────────────────────────────
def test_w2409_page_waves_two_and_three_draw_the_semantic_tokens_and_keep_their_guards(tmp_path):
    """P11.17, held by:
    L1 THE WAVES: scripts/token_codemod.py's WAVE_2 holds every page the item names (VSBCockpit, NativeAI, GenesisJourney,
       ResourceFabric, Settings, the governance, support, marketplace and operations pages) and the AG-UI pages themed in
       the same pass (I18); WAVE_3 the pages later rounds wrote; none of them in SKIPPED, which keeps only the shell,
       packages/ui, App.tsx and the two pages a brief keeps whole (G79: the class maps run with the waves);
    L2 THE CODEMOD: its dry run over every wave changes nothing (idempotent, and applied); a class a rendered test reads
       through getAttribute('class') is skipped (Scene.test.tsx's), and the table's new danger, warn and info names
       map to semantic names with the text role;
    L3 THE FALL: D07's pages (WAVE_2 and WAVE_3) fell by at least 80% from the base (docs/DESIGN_TOKENS.json's
       roles.measured_g31, equal to the appearance census now); page wave 1's record moved with the table;
    L4 THE ENDINGS: the CRLF pages (Settings.tsx, ScienceHub.tsx; LearnTeachModule.tsx in wave 4) keep CRLF whole, and no
       wave file mixes its endings;
    L5 THE CONTRAST: the contrast census written over the tree has no unregistered failing pair in either theme."""
    cm = _module("scripts/token_codemod.py", "_g31_token_codemod")
    names = {pathlib.PurePosixPath(p).name for p in cm.WAVE_2}
    for named in ("VSBCockpit.tsx", "NativeAI.tsx", "GenesisJourney.tsx", "ResourceFabric.tsx", "Settings.tsx",
                  "GovernanceHub.tsx", "Support.tsx", "LivingMarketplace.tsx", "SovereignEvolution.tsx",
                  "OperationalExcellence.tsx", "OpsToday.tsx", "CEOChat.tsx", "Messages.tsx", "ProjectsHub.tsx",
                  "SynthesisStudio.tsx", "AgentHubPanel.tsx"):
        assert named in names, ("L1", named)
    waves = set(cm.WAVE_2) | set(cm.WAVE_3) | set(cm.WAVE_4)
    assert not waves & set(cm.SKIPPED) and not waves & set(cm.WAVE_1), sorted(waves & set(cm.SKIPPED))
    assert set(cm.SKIPPED) == {
        "App.tsx", "components/PreviewBanner.tsx", "components/ReviewBand.tsx", "components/TechnicalDetails.tsx",
        "components/layout/CommandPalette.tsx", "components/layout/Dock.tsx", "components/layout/FourthColumn.tsx",
        "components/layout/Header.tsx", "components/layout/Shell.tsx", "components/layout/Sidebar.tsx",
        "packages/ui/src/index.tsx", "packages/ui/src/states.tsx", "packages/ui/src/toaster.tsx"}, sorted(cm.SKIPPED)
    #  CHANGED ON PURPOSE (G79, FU-2975): the class maps' file left SKIPPED and is run with the waves (cm.MAPS; held
    #  by test_g79_design4.py)
    assert all(cm._path(f).is_file() for f in waves)

    out = _codemod_check()
    assert f"in {len(cm.WAVE_1) + len(waves) + len(cm.MAPS)} files" in out, out[-200:]   # G79: + MAPS, on purpose
    reads = cm.tested_classes()
    #  CHANGED ON PURPOSE (G144, FU-2975): the page draws this in the semantic name, so the guard reads that name
    assert "text-warn" in reads.get("apps/workstation-superapp/src/components/immersive/Scene.tsx", set())
    tok = json.loads(_read("docs/DESIGN_TOKENS.json"))
    roles = tok["roles"]
    for name, to in (("red-300", "danger"), ("red-400", "danger"), ("red-500", "danger"), ("amber-200", "warn"),
                     ("sky-200", "info")):
        assert roles["text"][name] == to and "text" in tok["semantic"][to]["roles"], ("L2", name)

    base, after = _fall(cm, ("2", "3"))
    assert base > 3000 and after <= 0.2 * base, ("L3: D07's fall", base, after)
    w1 = roles["measured"]
    assert w1["after_uses"] <= 0.2 * w1["base_uses"] and "G31" in w1["after_note"]

    for f in waves:
        raw = cm._path(f).read_bytes()
        assert raw.count(b"\r\n") in (0, raw.count(b"\n")), ("L4: mixed endings", f)
    for f in ("pages/Settings.tsx", "pages/domains/ScienceHub.tsx", "components/LearnTeachModule.tsx"):
        raw = cm._path(f).read_bytes()
        assert raw.count(b"\r\n") == raw.count(b"\n") > 0, ("L4: a CRLF page lost its endings", f)

    cc = json.loads(_read("docs/CONTRAST_CENSUS.json"))
    for theme in ("dark", "light"):
        assert cc[theme]["computed"] is True and cc[theme]["unregistered_count"] == 0, ("L5", theme)


# ── W2410 (D08; P11.18) ─────────────────────────────────────────────────────────────────────────────────────────────
def test_w2410_the_religion_quran_and_children_pages_are_themed_and_no_arabic_node_is_touched(tmp_path):
    """P11.18, held by:
    L1 THE WAVE: WAVE_4 holds the pages the item names (QEPStudio, QEPFlagshipFeatures, LearnTeachModule, Competitions,
       QepDonorStatement, ChildMode, GuardianPanel, DictateButton, the religion hubs) and the rest of the religion, Qur'an
       and children's files; the dry run over it changes nothing; its pages fell by at least 80%;
    L2 THE ARABIC RULE: the codemod never edits a literal on a line holding Arabic script or inside the opening tag of an
       Arabic node or its label (font-arabic, lang="ar", aria-hidden, ArabicLabel, arabic-label): a planted file's
       literals there are skipped and the same literal elsewhere is rewritten;
    L3 NO ARABIC LINE CHANGED: no literal the codemod would rewrite in WAVE_4's files holds Arabic script or sits on such a
       line (run over each file as written now: none is left to change, and each skip of this kind is named);
    L4 THE STATES KEPT: recitation scoring is drawn as held from the public; the guardian keeps the child's theme
       control (W1920); every Arabic node of W1826's pages is still aria-hidden with its label before it (W1826's own
       count, read here: QEPStudio 4, HifzPractice 3, QEPReligionHub 3)."""
    cm = _module("scripts/token_codemod.py", "_g31_token_codemod4")
    names = {pathlib.PurePosixPath(p).name for p in cm.WAVE_4}
    for named in ("QEPStudio.tsx", "QEPFlagshipFeatures.tsx", "LearnTeachModule.tsx", "Competitions.tsx",
                  "QepDonorStatement.tsx", "ChildMode.tsx", "GuardianPanel.tsx", "DictateButton.tsx", "ReligionHub.tsx",
                  "QEPReligionHub.tsx", "HifzPractice.tsx", "RecitationScoring.tsx", "QuotedText.tsx"):
        assert named in names, ("L1", named)
    _codemod_check()
    base, after = _fall(cm, ("4",))
    assert base > 1000 and after <= 0.2 * base, ("L1: the fall", base, after)

    roles = cm.table()
    rx = cm._colour_rx(roles)
    ar = chr(0x627) + chr(0x628)
    planted = tmp_path / "PlantedQuran.tsx"
    planted.write_text(
        'const a = "text-slate-400";\n'
        f'const b = <p className="text-white" dir="rtl">{ar}</p>;\n'
        '<p className="font-arabic text-white" aria-hidden="true">{verse}</p>\n'
        '<span className="sr-only text-slate-400" data-x="arabic-label">{label}</span>\n'
        '<ArabicLabel className="text-slate-500" passage={p} />\n'
        'const c = "text-white";\n', encoding="utf-8")
    orig = cm._path
    try:
        cm._path = lambda rel: planted                                   # noqa: E731 - the planted copy only
        _raw, out, changes, skips = cm.plan("PlantedQuran.tsx", roles, rx, {}, {})
    finally:
        cm._path = orig
    assert [c[2] for c in changes] == ['"text-ink-muted"', '"text-ink"'], changes
    assert len(skips) == 4 and all(s[2].startswith("an Arabic node") for s in skips), skips
    assert all(ln in out for ln in planted.read_text(encoding="utf-8").splitlines()[1:5]), "L2: an Arabic node edited"

    guards, pins, read = cm.guard_strings(), cm.pinned_lines(), cm.tested_classes()
    for rel in cm.WAVE_4:
        raw, out, changes, skips = cm.plan(rel, roles, rx, guards, pins, read)
        assert changes == [] and out == raw, ("L3: a literal left to change", rel, changes[:2])
        text = raw.replace("\r\n", "\n").splitlines()
        assert not [s for s in skips if ARABIC.search(text[s[0] - 1]) and not s[2].startswith(("an Arabic", "Arabic"))]

    rs = _read("apps/workstation-superapp/src/components/qep/RecitationScoring.tsx")
    assert 'aria-label="Recitation scoring, held from the public"' in rs
    gp = _read("apps/workstation-superapp/src/components/GuardianPanel.tsx")
    assert 'data-testid="guardian-theme"' in gp and "void post('theme', { theme: e.target.value });" in gp
    tag_re = re.compile(r"<(p|span|div)\b(?:[^<>{}]|\{[^{}]*\})*>")
    for rel, n in (("components/QEPStudio.tsx", 4), ("components/HifzPractice.tsx", 3),
                   ("pages/domains/QEPReligionHub.tsx", 3)):
        t = _read("apps/workstation-superapp/src/" + rel)
        nodes = [m for m in tag_re.finditer(t) if "font-arabic" in m.group(0) or 'lang="ar"' in m.group(0)]
        assert len(nodes) == n and all('aria-hidden="true"' in m.group(0) for m in nodes), (rel, len(nodes))


# ── W3315 (AP-16; P17.16) ───────────────────────────────────────────────────────────────────────────────────────────
SIX = ("pages/CEOChat.tsx", "pages/projects/ProjectsHub.tsx", "pages/synthesis/GenesisJourney.tsx",
       "pages/synthesis/SynthesisStudio.tsx", "components/organism/AgentHubPanel.tsx", "pages/Messages.tsx")


def test_w3315_every_streaming_reader_uses_the_one_ag_ui_client_and_the_religion_and_children_pages_keep_its_rules(
        tmp_path):
    """P17.16 ACCEPT, held by:
    L1 THE CENSUS (ACCEPT 1): scripts/agui_census.py's measure equals docs/AGUI_CENSUS.json; its column agui is yes for
       all 13 streaming readers (AP-15's seven and AP-16's six) and no for no file; a planted file reading a stream itself
       is "no", one calling aguiPost "yes", a comment naming a reader nothing; lib/stream.ts is gone and nothing imports
       it or streamPost;
    L2 THE SIX: CEOChat, ProjectsHub, GenesisJourney and SynthesisStudio call aguiPost with a stop (an AbortController's
       signal, a "Stop the run" button); the Agent Hub and Messages read their feed by aguiFeed (no EventSource, no
       getReader) and close it when the page leaves; aguiFeed sends the AG-UI header by fetch;
    L3 THE TWO ROUTES: genesis.py's establish stream and synthesis_studio.py's synthesise answer through the one adapter
       (agui_respond with the request and the route), and make no StreamingResponse themselves;
    L4 THE RELIGION AND CHILDREN'S PAGES (ACCEPT 2, applies when built): the census holds every file of the set to the
       rules, none refused today and none streaming; a planted religion page that reads AG-UI without P6.16's label is
       refused, one that draws an Arabic node of its own beside a stream is refused, and a children's page that names
       or resolves an interrupt is refused, streaming or not;
    V1 the rendered tests (src/lib/agui.pages.g31.test.tsx, 16 cases): on each run page the stop, the resume from the
       last id with the request not sent again, and a run's error shown; on each feed the AG-UI header, a frame drawn,
       the read ended on leaving, and a refusal said by its reason."""
    ac = _module("scripts/agui_census.py", "_g31_agui_census")
    doc = ac.measure()
    assert ac.dump(doc) == _read("docs/AGUI_CENSUS.json"), "L1: docs/AGUI_CENSUS.json is not the tree's"
    assert len(doc["readers"]) == 13 and {r["agui"] for r in doc["readers"]} == {"yes"}, doc["readers"]
    assert sum(1 for r in doc["readers"] if r["moved_by"] == "AP-16") == 6
    assert doc["totals"]["no"] == 0 and doc["totals"]["yes"] == 13, doc["totals"]
    assert ac.column("const r = await fetch(u); const x = r.body.getReader();") == "no"
    assert ac.column("const es = new EventSource('/api/v1/x');") == "no"
    assert ac.column("import { aguiPost } from '../lib/agui';\nawait aguiPost<E>('/api/v1/x', {}, f, d, e);") == "yes"
    assert ac.column("// await reader.getReader() and new EventSource( in a comment\nconst a = 1;") == "not_streaming"
    #  G31 review 2: a walk that read nothing, or missed a named reader, is refused (exit 2) and writes nothing
    assert ac.main(["--write"], root=tmp_path) == 2 and not (tmp_path / ac.OUT).exists()
    part = tmp_path / "part"
    (part / ac.APP / "pages").mkdir(parents=True)
    (part / ac.APP / "pages/Other.tsx").write_text("const a = 1;\n", encoding="utf-8")
    assert ac.main(["--write"], root=part) == 2 and not (part / ac.OUT).exists()
    assert not (SRC / "lib/stream.ts").exists()
    for f in SRC.rglob("*.ts*"):
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"from '[./]*(lib/)?stream'", t) and "streamPost(" not in t, f

    for rel in SIX:
        code = ac.code_only(_read("apps/workstation-superapp/src/" + rel))
        assert "getReader" not in code and "new EventSource" not in code, ("L2", rel)
        if rel in ("components/organism/AgentHubPanel.tsx", "pages/Messages.tsx"):
            assert re.search(r"aguiFeed<[^>]*>\(", code), ("L2: the feed", rel)
            assert ("es.close();" in code) if "AgentHub" in rel else ("feed.close();" in code), rel
        else:
            assert "await aguiPost<any>(" in code and "signal: ctl.signal" in code, ("L2: the run", rel)
            assert 'aria-label="Stop the run"' in code and "new AbortController()" in code, ("L2: the stop", rel)
    client = ac.code_only(_read("apps/workstation-superapp/src/lib/agui.ts"))
    feed = client[client.index("export function aguiFeed<E>("):]
    assert "headers: { [STREAM_HEADER]: STREAM_VALUE }" in feed and "method: 'GET'" in feed and "signal: ctl.signal" in feed
    assert "return { close: () => ctl.abort() };" in feed

    for mod, fn, route in (("agentic_core/api/genesis.py", "genesis_establish_stream", "/api/v1/genesis/establish/stream"),
                           ("agentic_core/api/synthesis_studio.py", "synthesise", "/api/v1/studio/synthesise")):
        src = _read(mod)
        node = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.AsyncFunctionDef) and n.name == fn)
        seg = ast.get_source_segment(src, node)
        assert "StreamingResponse(" not in seg and seg.count("agui_respond(request, ") == 1, (mod, "L3")
        assert f'route="{route}"' in seg and "user=user" in seg, (mod, "L3")
        assert "request" in [a.arg for a in node.args.args], (mod, "L3")

    rc = doc["religion_children"]
    assert rc["files"] >= 55 and rc["readers"] == [] and rc["refusals"] == {}, rc
    qep = "apps/workstation-superapp/src/components/qep/PlantedResult.tsx"
    child = "apps/workstation-superapp/src/pages/children/PlantedChild.tsx"
    reads = "import { aguiPost } from '../../lib/agui';\nawait aguiPost<any>('/api/v1/x', {}, f, d, e);\n"
    labelled = reads + "const b = aiLabelOf(d); return <AiLabel block={b} />;\n"
    assert any(w.startswith("label:") for w in ac.rule_refusals(qep, reads))
    assert ac.rule_refusals(qep, labelled) == []
    assert any(w.startswith("arabic:") for w in ac.rule_refusals(qep, labelled + '<p className="font-arabic">{t}</p>'))
    assert any(w.startswith("interrupt:") for w in ac.rule_refusals(child, "if (ev.name === 'ws.interrupt') resolve();"))
    assert any(w.startswith("interrupt:") for w in ac.rule_refusals(child, "fetch(`/api/v1/agui/runs/${id}/resume`);"))
    assert ac.rule_refusals("apps/workstation-superapp/src/pages/CEOChat.tsx", reads) == []      # not of the set
    _vitest("lib/agui.pages.g31.test.tsx", tmp_path, 16)



def test_g31r1_a_religion_or_children_page_reading_ag_ui_meets_the_rules_however_it_imports_the_client():
    """Review 1 (merged round G31, security): the census's reader test read only `import { aguiPost } from '../lib/agui'`
    in single quotes, so a religion page importing the client in double quotes, with an extension, by a renamed name or
    as a namespace was "not_streaming" and escaped the label and Arabic rules; and the Arabic rule read only
    font-arabic and lang="ar", so lang='ar', lang={'ar'}, lang="ar-SA" and a right-to-left node beside a stream passed.
    Each is now a reader held to the rules; a file importing only refusalOf stays no reader."""
    ac = _module("scripts/agui_census.py", "_g31r1_agui_census")
    qep = "apps/workstation-superapp/src/components/qep/PlantedResult.tsx"
    readers = ('import { aguiPost } from "../../lib/agui";\nawait aguiPost<any>("/x", {}, f, d, e);\n',
               "import { aguiFeed, NO_STREAM } from '../../lib/agui.ts';\naguiFeed('/x', f, o, e);\n",
               "import { aguiPost as post } from '../../lib/agui';\nawait post('/x', {}, f, d, e);\n",
               "import * as A from '../../lib/agui';\nawait A.aguiPost('/x', {}, f, d, e);\n")
    for code in readers:
        assert ac.column(code) == "yes", code
        assert any(w.startswith("label:") for w in ac.rule_refusals(qep, code)), code
    assert ac.column("import { refusalOf } from './agui';\nrefusalOf(r);\n") == "not_streaming"
    labelled = readers[0] + "const b = aiLabelOf(d); return <AiLabel block={b} />;\n"
    assert ac.rule_refusals(qep, labelled) == []
    for node in ("<p lang='ar'>{t}</p>", "<p lang={'ar'}>{t}</p>", '<p lang="ar-SA">{t}</p>', '<p dir="rtl">{t}</p>'):
        assert any(w.startswith("arabic:") for w in ac.rule_refusals(qep, labelled + node)), node
    assert ac.rule_refusals(qep, labelled + '<p lang="en">{t}</p>') == []

# ── the landing's registers ─────────────────────────────────────────────────────────────────────────────────────────
def test_g31_the_registers_name_the_round_s_rows_and_files():
    """FOLLOWUPS: P17.16's row closed by W3315 (its two later rows open on the item); the two new rows on P11.17 open;
    the contrast row carries the renamed keys; the delivery prompt's three items carry their progress lines; G21's
    streaming-route census holds the two routes (seventeen calls over eleven modules)."""
    fu = {r["id"]: r for r in json.loads(_read("docs/FOLLOWUPS.json"))["items"]}
    assert (fu["FU-2784"]["status"], fu["FU-2784"]["closed_by"]) == ("done", "W3315") and "G31" in fu["FU-2784"]["note"]
    #  CHANGED ON PURPOSE (review of batch 3's landing, 2026-12-24): P17.16's two later rows were built by merged round
    #  G86 (the agui.run runner; the routes' text on AG-UI's text events) and closed at its landing, W3442
    assert [(fu[f]["status"], fu[f]["closed_by"], fu[f]["slot"]) for f in ("FU-2881", "FU-2882")] == \
        [("done", "W3442", "P17.16")] * 2
    new = [r for r in fu.values() if r.get("source", "").startswith(("W2409", "W2410")) and "G31" in r["source"]]
    #  CHANGED ON PURPOSE (review of batch 3's landing, 2026-12-24): merged round G79 built FU-2976 (the fills' and
    #  borders' semantic tokens) and closed it at its landing, W3440. CHANGED ON PURPOSE (2026-12-26): merged round G144
    #  built the rest of FU-2975 and closed it, W3497
    assert len(new) == 2 and {r["slot"] for r in new} == {"P11.17"}
    assert {r["id"]: (r["status"], r.get("closed_by")) for r in new} == {"FU-2975": ("done", "W3497"),
                                                                          "FU-2976": ("done", "W3440")}
    assert "`dark: ink-muted on sky-900`" in fu["FU-2237"]["why"] and "`dark: ink on sky-600`" in fu["FU-2237"]["why"]
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    for w in ("PROGRESS W2409 (merged round G31", "PROGRESS W2410 (merged round G31", "PROGRESS W3315 (merged round G31"):
        assert fable.count(w) == 1, w
    g21 = _read("integration_tests/test_g21_agui.py")
    assert "assert sum(calls.values()) == 17, calls" in g21 and '"agentic_core/api/genesis.py", "agentic_core/api/synthesis_studio.py"}' in g21
