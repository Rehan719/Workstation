"""G62 (merged round "Design 3": the shell's remaining rows, the pages' truth rows) - the rows built in this round, one
guard each (test_fu<id>_). Nothing here boots a browser, touches the network or flips a switch; the rendered tests run
where the frontend's runner is installed (the backend CI job installs none, and says so by skipping their legs).

    FU-2186 (P2.41)  the synthesis studio's website is kept inert where it is stored and where it is drawn
    FU-2189 (P4.1)   the SPA's shell is served with a Content-Security-Policy that names its one inline script
    FU-2700 (P11.11) a web app manifest names the IDBO mark and the app
    FU-2701 (P11.11) the Active/Rest/Evolution mode nothing could set is gone
    FU-2878 (P6.2)   every setting worked out from what an adult states is read by a page (G143: layout again)
    FU-2429 (P2.40)  the economy page says the gate's refusals in their own words; the retired statuses are gone
    FU-2256 (P2.40)  the sign-in page asks nothing a signed-in session needs; the session is read once
    FU-2089 (P5.1)   an establishment that does not save its entity leaves nothing on the living roster
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import pathlib
import re
import struct
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"
SRC = APP / "src"
sys.path.insert(0, str(ROOT))


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


def _code(rel: str) -> str:
    """The file without its // and /* */ comments (a sentence about a control is not the control)."""
    text = _read(rel)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(re.sub(r"(?<![:'\"`])//.*$", "", ln) for ln in text.splitlines())


def _vitest(rel: str, tmp_path, n: int):
    """Run one rendered test file alone, as the spine's runner does; None where node or vitest is not installed."""
    sys.path.insert(0, str(ROOT / "integration_tests"))
    from test_mvp_spine import _m02_vitest
    cases = _m02_vitest(ROOT, rel, "", tmp_path)
    if cases is not None:
        assert len(cases) == n and set(cases.values()) == {"passed"}, (rel, cases)
    return cases


@pytest.fixture(scope="module")
def g62_client():
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


#  a made-up page writing a letter by each route W738's rule cannot read as text
MADE_UP_PAGE = (
    '<!DOCTYPE html><html><head><title>G62 made-up page</title>'
    '<style>h1::before{content:"\\0627";color:#111} ol{list-style-type:"\\0628"} .k{justify-content:center}'
    '.e{font-family:"x\\0644"} @counter-style g62{system:cyclic;symbols:"\\0645"}</style>'
    '<script>document.body.append(String.fromCharCode(1575))</script></head>'
    '<body onload="document.title=String.fromCharCode(1576)"><h1>G62 made-up heading</h1>'
    "<p style=\"color:#222;content:'\\0646'\">G62 made-up words</p>"
    '<img src="x" onerror="this.alt=String.fromCharCode(1577)"><a href="javascript:void(0)">go</a>'
    '<iframe srcdoc="x"></iframe><object data="x"></object><meta http-equiv="refresh" content="0;url=x">'
    '<scr<script>x</script>ipt>void 0</script></body></html>')


def _routes_left(doc: str) -> list:
    left = []
    for name, pat in (("script element", r"<\s*script\b"), ("event attribute", r"\son[a-z]+\s*="),
                      ("javascript address", r"javascript:"), ("nested frame", r"<\s*iframe\b"),
                      ("object", r"<\s*object\b"), ("refresh", r"http-equiv\s*=\s*\"?refresh"),
                      ("generated content", r"(^|[;{\s\"'])content\s*:"), ("marker string", r"list-style-type\s*:\s*[\"']"),
                      ("counter style", r"@counter-style"), ("CSS escape", r"\\0[0-9a-f]{3}")):
        if re.search(pat, doc, re.I):
            left.append(name)
    return left


def test_fu2186_the_synthesis_website_is_kept_inert_where_it_is_stored_and_where_it_is_drawn(tmp_path, monkeypatch):
    """FU-2186 (P2.41; religious content: W738's rule reaches the preview). ACCEPT: the preview runs no script a model
    wrote and draws no generated style content; a rendered test with a made-up page writing a letter by each route.
    L1 the server's transform takes every route out, keeps the page's words, withholds a style sheet's Arabic escape
       and is idempotent;
    L2 /generate's website is stored, returned and downloaded inert (its model answer stood in for by the made-up
       page); the stream's stored copy goes through the same transform;
    L3 the page's transform is the server's: the same Arabic ranges and the same withheld mark;
    L4 the preview frame grants nothing (no allow-scripts) and is drawn from previewDocument; the tab it opens is the
       same inert page;
    V  SynthesisStudio.preview.g62.test.tsx (3): the studio streamed the page, the preview opened, no route left."""
    from agentic_core.synthesis.inert_page import inert
    from agentic_core.religious_domain.composed_text import ARABIC_SCRIPT_RANGES, WITHHELD_MARK
    #  L1
    assert len(_routes_left(MADE_UP_PAGE)) == 10, _routes_left(MADE_UP_PAGE)
    out = inert(MADE_UP_PAGE)
    assert _routes_left(out) == [], _routes_left(out)
    assert inert(out) == out
    for kept in ("G62 made-up heading", "G62 made-up words", "justify-content:center", "color:#111"):
        assert kept in out, kept
    assert WITHHELD_MARK in out
    #  L2 - /generate, the model's answer stood in for
    from agentic_core.synthesis import api as syn

    async def _made_up(self, prompt, tag, said=None):
        return MADE_UP_PAGE
    monkeypatch.setattr(syn.SynthesisManager, "_query", _made_up)
    res = asyncio.run(syn.synthesis_manager.generate_output(
        syn.SynthesisRequest(content_ids=[], output_type="website", instructions="G62 a made-up topic"), None))
    assert _routes_left(res["content"]) == [], _routes_left(res["content"])
    assert "G62 made-up heading" in res["content"]
    stored = (syn.synthesis_manager.output_dir / f"{res['output_id']}.html").read_text(encoding="utf-8")
    assert _routes_left(stored) == [], _routes_left(stored)
    api = _read("agentic_core/synthesis/api.py")
    stream = api[api.index('ext = "html" if otype == "website" else "md"'):]
    assert stream.index("content = _inert2186s(content)") < stream.index("output_path.write_text("), (
        "L2: the stream's stored copy is written before it is made inert")
    #  L3 - the page reads Arabic by the frontend's one pattern (lib/arabicVoice.ts, the backend's VOICE ranges, which
    #  hold every range of W738's; test_w1826 holds it the only one)
    page = _read("apps/workstation-superapp/src/lib/inertPage.ts")
    assert "import { holdsArabicScript } from './arabicVoice';" in page and "0x06" not in page.lower()
    from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RANGES
    assert set(map(tuple, ARABIC_SCRIPT_RANGES)) <= set(map(tuple, VOICE_ARABIC_RANGES))
    assert json.dumps(WITHHELD_MARK) in page.replace("export const WITHHELD_MARK =\n  ", "export const WITHHELD_MARK = ")
    #  L4
    st = _code("apps/workstation-superapp/src/pages/synthesis/SynthesisStudio.tsx")
    assert "allow-scripts" not in st and 'sandbox=""' in st, "L4: the preview frame may run scripts"
    assert "setPreviewHtml(previewDocument(content));" in st and st.count("setPreviewHtml(") == 2
    assert "const blob = new Blob([previewHtml], { type: 'text/html' });" in st
    assert "PREVIEW_POLICY = \"default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:\"" in page
    _vitest("pages/synthesis/SynthesisStudio.preview.g62.test.tsx", tmp_path, 4)


def test_fu2186_review1_no_removal_joins_an_arabic_reference_and_no_slashed_event_attribute_stays():
    """G62 review 1 (FU-2186; religious content). W738's rule reads the website BEFORE inert() (on /generate and in the
    stream's filter), so a removal that joins two halves of an HTML reference makes Arabic the rule never saw:
    '&#x6<script>x</script>27;' became '&#x627;', and the preview drew the letter (checked in Chromium). A removed
    element now leaves a space. An event attribute after a slash (<svg/onload=...>) is an attribute too: it stayed."""
    import html as _html
    from agentic_core.synthesis.inert_page import inert
    from agentic_core.religious_domain.composed_text import ARABIC_SCRIPT_RE, withhold_arabic
    page = "<p>&#x6<script>x</script>27;&#x6<template></template>44;&#160<base>8;&#x6<meta http-equiv=refresh>2a;</p>"
    seen, _ = withhold_arabic(page)
    assert seen == page, "the probe must be one W738's rule passes as it stands"
    out = inert(seen)
    assert not ARABIC_SCRIPT_RE.search(_html.unescape(out)), out
    out = inert('<svg/onload="x()"></svg><img src="x"/onerror="y()"><a href=/onboarding>k</a>')
    assert "onload" not in out and "onerror" not in out and "/onboarding" in out, out


def _inline_scripts(html: str) -> list:
    return [m.group(1) for m in re.finditer(r"<script(?![^>]*\bsrc\s*=)[^>]*>(.*?)</script>", html, re.S | re.I)]


def _sha(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()


def _unnamed(policy: str, html: str) -> list:
    """The inline scripts of a served shell the policy's script-src does not name by hash."""
    src = re.search(r"(?:^|;\s*)script-src ([^;]+)", policy).group(1)
    return [s[:40] for s in _inline_scripts(html) if f"'sha256-{_sha(s)}'" not in src.split()]


def test_fu2189_the_spa_shell_is_served_with_a_policy_that_names_its_one_inline_script(tmp_path):
    """FU-2189 (P4.1; auth: the shell's policy). ACCEPT: the SPA is served with a Content-Security-Policy that admits
    its own scripts (the pre-paint script by its hash) and the origins it reads, with a guard that reads the header
    from the served shell and fails on an inline script the policy does not name.
    L1 the built pages mounted on a fresh app (a planted build of index.html as written): /, a deep route and
       /index.html each carry the policy, and every inline script of the served shell is named by its hash;
    L2 a planted inline script the policy does not name is found (the guard's own reading, driven);
    L3 the policy: same-origin scripts and reads, no eval or plugin objects, framed by itself, base and forms its own;
       the recitation player's media admitted (docs/PRIVACY_FACTS.json's recitation_audio);
    L4 index.html keeps Unix line endings on every checkout (.gitattributes), so the hash holds on Windows too."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core import app_mvp, spa_csp
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_bytes((APP / "index.html").read_bytes())
    (dist / "manifest.webmanifest").write_bytes((APP / "public/manifest.webmanifest").read_bytes())
    fresh = FastAPI()
    assert app_mvp._mount_pages(fresh, dist) is True
    c = TestClient(fresh)
    #  L1
    for path in ("/", "/science", "/index.html"):
        r = c.get(path)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"], (path, r.status_code)
        pol = r.headers.get("content-security-policy")
        assert pol == spa_csp.POLICY, (path, pol)
        assert _inline_scripts(r.text), "L1: the shell has no inline script to name"
        assert _unnamed(pol, r.text) == [], ("L1: an inline script the policy does not name", path)
    assert _sha(_inline_scripts(_read("apps/workstation-superapp/index.html"))[0]) == spa_csp.PRE_PAINT_SHA256
    #  L1b - the built pages, where a build exists (Vite keeps the pre-paint script as written, so its hash holds)
    built = APP / "dist" / "index.html"
    if built.is_file():
        bapp = FastAPI()
        assert app_mvp._mount_pages(bapp, built.parent) is True
        br = TestClient(bapp).get("/")
        assert _unnamed(br.headers["content-security-policy"], br.text) == [], "L1b: the built shell's inline script"
        assert '<link rel="manifest" href="/manifest.webmanifest"' in br.text
    #  L2
    #  written as bytes: Windows' text mode would turn the shell's line ends into CRLF and change its own script's hash
    (dist / "index.html").write_bytes(r.text.replace("</head>", "<script>void 'g62 planted'</script></head>")
                                      .encode("utf-8"))
    planted = c.get("/")
    assert _unnamed(planted.headers["content-security-policy"], planted.text) == ["void 'g62 planted'"]
    #  L3
    d = dict(spa_csp.DIRECTIVES)
    assert d["default-src"] == "'self'" and d["connect-src"] == "'self'" and d["object-src"] == "'none'"
    assert d["script-src"].split() == ["'self'", f"'sha256-{spa_csp.PRE_PAINT_SHA256}'"]
    assert "unsafe-eval" not in spa_csp.POLICY and "'unsafe-inline'" not in d["script-src"]
    assert d["frame-ancestors"] == "'self'" and d["base-uri"] == "'self'" and d["form-action"] == "'self'"
    facts = json.loads(_read("docs/PRIVACY_FACTS.json"))["facts"]
    #  CHANGED ON PURPOSE by G62b (FU-2990): media names the publisher's pinned audio hosts, never any https: host
    AUDIO_HOSTS = spa_csp.AUDIO_HOSTS
    assert facts["recitation_audio"]["proxied_by_the_server"] is False and "https:" not in d["media-src"].split()
    assert [h for h in d["media-src"].split() if h.startswith("https://")] == [f"https://{h}" for h in AUDIO_HOSTS]
    #  a manifest is served as a file, not the shell, and carries no policy of the shell's
    m = c.get("/manifest.webmanifest")
    assert m.status_code == 200 and m.json()["name"] == "Workstation IDBO"
    #  L4
    assert "apps/workstation-superapp/index.html text eol=lf" in _read(".gitattributes")
    assert b"\r\n" not in (APP / "index.html").read_bytes()


def _png_size(path: pathlib.Path) -> tuple:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and b[12:16] == b"IHDR", path
    return struct.unpack(">II", b[16:24])


def test_fu2700_a_web_app_manifest_names_the_idbo_mark_and_the_app(g62_client):
    """FU-2700 (P11.11 clause 1). ACCEPT: a manifest served beside the pages names the mark (SVG and the PNG sizes
    installers ask for) and the app's name; a guard reads it from the built pages; nothing else of an install is
    claimed.
    L1 index.html links the manifest; the manifest names the app, the favicon (the mark) and 192 and 512 PNGs, each a
       file of public/ (Vite copies public/ into the build as it is) of the size it says;
    L2 the PNGs are drawn from the favicon by scripts/render_app_icons.py (no rasteriser on the machine: the mark's
       own elements drawn); the sizes it writes are the manifest's;
    L3 nothing else of an install: no install prompt, no offline claim, no share target, no shortcuts."""
    html = _read("apps/workstation-superapp/index.html")
    assert '<link rel="manifest" href="/manifest.webmanifest" />' in html
    m = json.loads(_read("apps/workstation-superapp/public/manifest.webmanifest"))
    assert m["name"] == "Workstation IDBO" and m["short_name"] and m["start_url"] == "/" and m["display"] == "standalone"
    icons = {i["src"]: i for i in m["icons"]}
    assert icons["/favicon.svg"]["type"] == "image/svg+xml" and icons["/favicon.svg"]["sizes"] == "any"
    for s in (192, 512):
        i = icons[f"/icon-{s}.png"]
        assert i["type"] == "image/png" and i["sizes"] == f"{s}x{s}"
        assert _png_size(APP / f"public/icon-{s}.png") == (s, s)
    #  L2
    tool = _read("scripts/render_app_icons.py")
    assert "SIZES = (192, 512)" in tool and 'PUBLIC / "favicon.svg"' in tool
    #  L3
    for claim in ("beforeinstallprompt", "share_target", "shortcuts", "offline_enabled"):
        assert claim not in json.dumps(m) and claim not in _code("apps/workstation-superapp/src/App.tsx"), claim


def test_fu2701_the_mode_nothing_could_set_is_gone():
    """FU-2701 (P11.11). ACCEPT: the mode, its setter and the two greys are removed, with the guard that no file sets or
    reads a mode nothing writes."""
    roots = [ROOT / "packages", SRC]
    seen = []
    for r in roots:
        for f in r.rglob("*"):
            if f.suffix in (".ts", ".tsx") and "node_modules" not in f.parts and f.is_file():
                code = f.read_text(encoding="utf-8", errors="replace")
                for word in ("currentMode", "setCurrentMode", "ModeType"):
                    if word in code:
                        seen.append((str(f.relative_to(ROOT)), word))
    assert seen == [], seen
    side = _code("apps/workstation-superapp/src/components/layout/Sidebar.tsx")
    cc = _code("packages/ui/src/CommandCenter.tsx")
    assert "grayscale-[30%]" not in side and "grayscale-[50%]" not in cc
    assert "export type ModeType" not in _read("packages/shared/types.ts")


def test_fu2878_every_setting_worked_out_from_what_an_adult_states_is_read_by_a_page():
    """FU-2878 (P6.2). ACCEPT: no setting is worked out that no page reads. CHANGED ON PURPOSE (G143, P6.2 clause 4,
    which names layout): G62 took layout out because no page read it; it is worked out again and the shell reads it.
    L1 the server's settings are theme, density, pacing, layout and navigation, for every combination of the four
    answers; L2 the page puts the layout into the preferences and the shell's layout memory reads it from them (its
    drawing is test_g143_p62_layout_'s and Shell.stated.g143.test.tsx's)."""
    from agentic_core.api import stated_settings as st
    assert list(st.SETTINGS) == ["theme", "density", "pacing", "layout", "navigation"]
    import itertools
    for combo in itertools.product(*st.OPTIONS.values()):
        assert list(st.adapt(**dict(zip(st.OPTIONS, combo)))) == list(st.SETTINGS), combo
    assert "layout: w.layout?.value" in _code("apps/workstation-superapp/src/components/StatedSettings.tsx")
    assert "layout?: 'simple' | 'standard';" in _code("apps/workstation-superapp/src/lib/userPrefs.ts")
    assert "getPrefs()" in _code("apps/workstation-superapp/src/lib/layoutMemory.ts")


def test_fu2429_the_economy_page_says_the_gates_refusals_in_their_own_words(tmp_path):
    """FU-2429 (P2.40). ACCEPT: the refusal's own sentence rendered, the dead branches dropped.
    L1 the transfer route's gate refusal (W3201's 503) is marked X-Transfer-Refused-By: gate beside its debit headers;
    L2 the page says a 503 so marked as the gate's, in the route's sentence, and any other failure as before;
    L3 no branch for 'ungated_bypass_logged' or 'allowed_action_retried'; the retry inside the gate is said by its
       own field;
    V  EconomyOperations.gate.g62.test.tsx (3)."""
    eco = _read("agentic_core/api/economy.py")
    i = eco.index('"X-Transfer-Refused-By": "gate"')
    block = eco[eco.rindex("raise HTTPException(status_code=503,", 0, i):i]
    assert '"X-Transfer-Debited": "unknown" if transfer_id else "false",' in block
    assert eco.count("X-Transfer-Refused-By") == 1
    page = _code("apps/workstation-superapp/src/pages/enterprise/EconomyOperations.tsx")
    assert "setGateRefused(r.status === 503 && r.headers.get('X-Transfer-Refused-By') === 'gate');" in page
    assert 'data-testid="transfer-gate-refused"' in page and "{err && !gateRefused && <p" in page
    for gone in ("ungated_bypass_logged", "allowed_action_retried"):
        assert gone not in page, gone
    assert "result.governance?.retried_inside_gate" in page
    _vitest("pages/enterprise/EconomyOperations.gate.g62.test.tsx", tmp_path, 3)


def test_fu2256_the_sign_in_page_asks_nothing_a_signed_in_session_needs(tmp_path):
    """FU-2256 (P2.40). ACCEPT: before sign-in nothing that needs a signed-in session is asked and nothing reconnects;
    the session read once.
    L1 whoami shares a read still out for the token held now (never one for another token) and keeps nothing after;
    L2 the appearance hold is not asked when the session answers 401;
    L3 the shell reads the session before the avatar and asks the avatar's status only once the session is read and
       is not 401; the streams socket waits for the session as before (W2704);
    V  lib/signedOut.g62.test.tsx (4).
    Left (named in the notes): ChildModeGate and ReviewBand still read /auth/me themselves (two reads beside whoami's)."""
    auth = _code("apps/workstation-superapp/src/lib/auth.ts")
    fn = auth[auth.index("export async function whoami()"):]
    fn = fn[:fn.index("\n}\n")]
    assert "if (_whoOut && _whoOut.token === held) return _whoOut.answer;" in fn
    assert "finally { if (_whoOut === out) _whoOut = null; }" in fn
    hold = _code("apps/workstation-superapp/src/lib/appearanceHold.ts")
    assert "try { session = (await whoami()).mode; } catch { session = 'unknown'; }" in hold
    assert hold.index("if (session === 'anonymous') return APPEARANCE_HELD;") < hold.index(
        "apiJson<AppearanceHold>(APPEARANCE_HOLD_ROUTE)")
    shell = _code("apps/workstation-superapp/src/components/layout/Shell.tsx")
    assert shell.count("useIdentity()") == 1 and shell.index("const identity = useIdentity();") < shell.index(
        "const avatar = useAvatarSession(identity !== null && identity.mode !== 'anonymous');")
    assert "streamProtocols, biometrics.streamsServed === true);" in shell
    hook = _code("apps/workstation-superapp/src/hooks/useAvatarSession.ts")
    assert "export function useAvatarSession(asks: boolean = true) {" in hook and "if (asks) checkAiStatus();" in hook
    _vitest("lib/signedOut.g62.test.tsx", tmp_path, 4)


def test_fu2089_an_establishment_that_does_not_save_its_entity_leaves_nothing_on_the_roster(g62_client, monkeypatch):
    """FU-2089 (P5.1). ACCEPT: an establishment that does not save its entity leaves nothing on the living roster (the
    registration is undone); a guard raises between the two and reads the roster.
    L1 the blocking path: the delivery swarm raises after the registration and before the save; the roster holds no
       new entry, and no entity was saved under it;
    L2 the stream: the same raise inside the stream; the roster holds no new entry;
    L3 an establishment that saves its entity keeps its roster entry (the undo touches only an unsaved id)."""
    from agentic_core.api import genesis as gn
    from agentic_core.economy import living_vsbs as lv

    def roster() -> set:
        return set(lv._load())

    def _boom(*a, **k):
        raise RuntimeError("G62 made-up raise between the registration and the save")
    body = {"problem": "g62 a made-up repair cooperative", "domain": "care", "concept": "c", "design": "d",
            "commercialisation": "m", "ship_output": False}
    #  L1
    before = roster()
    with monkeypatch.context() as m:
        m.setattr(gn, "_attach_delivery_swarm", _boom)
        with pytest.raises(RuntimeError, match="G62 made-up raise"):
            g62_client.post("/api/v1/genesis/establish", json={**body, "name": f"G62 Coop {uuid.uuid4().hex[:4]}"})
    assert roster() - before == set(), ("L1: a roster entry with no entity", roster() - before)
    #  L2
    before = roster()
    with monkeypatch.context() as m:
        m.setattr(gn, "_attach_delivery_swarm", _boom)
        try:
            with g62_client.stream("POST", "/api/v1/genesis/establish/stream",
                                   json={**body, "name": f"G62 Coop {uuid.uuid4().hex[:4]}"}) as r:
                for _ in r.iter_lines():
                    pass
        except RuntimeError:
            pass
    assert roster() - before == set(), ("L2: a roster entry with no entity", roster() - before)
    #  L3
    before = roster()
    ok = g62_client.post("/api/v1/genesis/establish", json={**body, "name": f"G62 Coop {uuid.uuid4().hex[:4]}"})
    assert ok.status_code == 200, ok.text[:300]
    vid = ok.json()["vsb_id"]
    assert vid in roster() - before and gn._entity_saved1736(vid)
