"""G62b (the second half of merged round G62, "Design 3") - one guard each (test_fu<id>_, test_g62b_ for the new row).
Nothing here boots a browser, touches the network or flips a switch (the retired doors are opened by monkeypatch for one
request each, as their own guards do); the rendered tests run where the frontend's runner is installed.

    FU-3420 (P5.1, placeholder) /vsb/spawn and the Studio's doors leave nothing on the living roster when the entity
                                 is not saved (FU-2089's pattern, found by G62's review 1)
    FU-2990 (P4.1)   the SPA's policy admits media from the publisher's pinned audio hosts only, never any https: host
    FU-2256 (P2.40)  progressed (row open): the child-mode gate and the review band read the session through whoami's read
    FU-2169 (P5.1)   the Cockpit draws the entity's terms and usage; the Genesis panel draws what is always free
    FU-2240 (P11.15) the dock's labels, the voice note, a posture badge and the first-run tour clear their floor
    FU-2238, FU-2239 (P11.14, P11.8) the smoke finds neither any more: no open row excuses either finding
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/workstation-superapp/src"
sys.path.insert(0, str(ROOT))


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


def _code(rel: str) -> str:
    """The file without its // and /* */ comments (a sentence about a control is not the control)."""
    text = re.sub(r"/\*.*?\*/", "", _read(rel), flags=re.S)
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
def client():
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


def _roster() -> set:
    from agentic_core.economy import living_vsbs as lv
    return set(lv._load())


def _boom(*a, **k):
    raise RuntimeError("G62b made-up raise between the registration and the save")


def test_g62b_the_spawn_and_studio_doors_leave_nothing_on_the_roster_when_the_entity_is_not_saved(client, monkeypatch):
    """FU-3420 (placeholder; P5.1; found by G62's review 1: FU-2089's pattern on the other doors). ACCEPT: a generation
    that does not save its entity leaves nothing on the living roster; a guard raises between the registration
    (enrich_vsb_entity) and the save on each door and reads the roster.
    L1 /vsb/spawn's stream (the retired door's kept code, opened for the request): the status derivation raises
       after the registration; the roster holds no new entry;
    L2 the Studio's /vsb/spawn: its status derivation raises after the registration; no new entry;
    L3 the Studio's cascade (/studio/synthesise): its save raises after the registration; no new entry;
    L4 a spawn that saves its entity keeps its roster entry, and an id on the roster before a door ran is never taken
       off by the undo (roster_undone_unsaved reads what was there)."""
    from agentic_core.api import synthesis_studio as ss
    from agentic_core.api import vsb as V
    #  L1
    before = _roster()
    with monkeypatch.context() as m:
        m.setattr(V, "SPAWN_ROUTE_RETIRED", False)
        m.setattr(V, "_derived_status", _boom)
        try:
            with client.stream("POST", "/api/v1/vsb/spawn", json={"challenge": "G62b a made-up repair cooperative",
                                                                  "name": "G62b Spawned"}) as r:
                for _ in r.iter_lines():
                    pass
        except RuntimeError:
            pass
    assert _roster() - before == set(), ("L1: a roster entry with no entity (/vsb/spawn)", _roster() - before)
    #  L2
    before = _roster()
    with monkeypatch.context() as m:
        m.setattr(ss, "STUDIO_SPAWN_RETIRED", False)
        m.setattr(V, "_rederive", _boom)
        with pytest.raises(RuntimeError, match="G62b made-up raise"):
            client.post("/api/v1/studio/vsb/spawn", json={"project_id": "g62b-project", "solution_name": "G62b Studio Co",
                                                          "challenge": "G62b a made-up garden", "domain": "enterprise"})
    assert _roster() - before == set(), ("L2: a roster entry with no entity (Studio spawn)", _roster() - before)
    #  L3
    before = _roster()
    with monkeypatch.context() as m:
        m.setattr(ss, "STUDIO_SYNTHESISE_RETIRED", False)
        m.setattr(ss, "_save_vsb", _boom)
        try:
            with client.stream("POST", "/api/v1/studio/synthesise", json={
                    "challenge": "G62b a made-up bakery cooperative", "domain": "enterprise", "realm": "enterprise"}) as r:
                for _ in r.iter_lines():
                    pass
        except RuntimeError:
            pass
    assert _roster() - before == set(), ("L3: a roster entry with no entity (Studio cascade)", _roster() - before)
    #  L4
    before = _roster()
    with monkeypatch.context() as m:
        m.setattr(ss, "STUDIO_SPAWN_RETIRED", False)
        ok = client.post("/api/v1/studio/vsb/spawn", json={"project_id": "g62b-project", "solution_name": "G62b Kept Co",
                                                           "challenge": "G62b a made-up kept garden", "domain": "enterprise"})
    assert ok.status_code == 200, ok.text[:300]
    eid = ok.json()["entity_id"]
    assert eid in _roster() - before and ss._load_vsb(eid), "L4: a saved entity's roster entry was taken off"
    V.roster_undone_unsaved(eid, True, False)              # on the roster before: never taken off
    assert eid in _roster()
    V.roster_undone_unsaved(eid, False, True)              # saved: never taken off
    assert eid in _roster()


def test_fu3220_the_policy_admits_media_from_the_pinned_audio_hosts_only():
    """FU-2990 (P4.1). ACCEPT: the audio host the publisher's API uses is pinned (the API module's constant, read by
    agentic_core/spa_csp.py) and media-src names it in place of https:, with a guard that the policy's media hosts are
    the pinned ones.
    L1 media-src is 'self', data:, blob: and https://<host> for each pinned host, and nothing else (no bare https:,
       no wildcard);
    L2 the hosts are pinned once: bare names in quran_foundation.AUDIO_HOSTS, and spa_csp.py names no host itself;
    L3 no other directive admits an outside origin."""
    import ast
    from agentic_core import spa_csp
    d = dict(spa_csp.DIRECTIVES)
    #  the pinned constant, read from the module's text (W1724: only the religious routes import that module)
    src = _read("agentic_core/religious_domain/quran_foundation.py")
    pinned = next(tuple(ast.literal_eval(n.value)) for n in ast.parse(src).body if isinstance(n, ast.Assign)
                  and any(getattr(t, "id", None) == "AUDIO_HOSTS" for t in n.targets))
    #  L1
    assert pinned and spa_csp.AUDIO_HOSTS == pinned
    assert d["media-src"].split() == ["'self'", "data:", "blob:"] + [f"https://{h}" for h in pinned]
    assert "*" not in d["media-src"]
    #  L2
    assert all(re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", h) for h in pinned), pinned
    code = "\n".join(ln for ln in _read("agentic_core/spa_csp.py").splitlines() if not ln.lstrip().startswith("#"))
    code = re.sub(r'"""(.*?)"""', "", code, flags=re.S)
    assert not re.search(r"[a-z0-9-]+\.(com|org|net|foundation|cloud|uk)\b", code), "spa_csp.py names a host itself"
    assert "def _pinned_audio_hosts()" in code and "AUDIO_HOSTS = _pinned_audio_hosts()" in code
    #  L3
    for k, v in d.items():
        if k != "media-src":
            assert "https" not in v and "*" not in v, (k, v)


def test_fu2256_the_gate_and_the_band_read_the_session_through_whoamis_one_read(tmp_path):
    """FU-2256 (P2.40), progressed; the row stays open (see its note: at 375px the boot probe's read ends before the
    shell's identity hook mounts, so /login asks twice there). ACCEPT: before sign-in nothing that
    needs a signed-in session is asked and nothing reconnects; the session read once.
    L1 ChildModeGate and ReviewBand fetch /auth/me nowhere; they read sessionBody (lib/auth.ts), which shares whoami's
       read for the token held now and keeps nothing once the answer is in;
    L2 the gate hands its answer to what it draws (lib/sessionAnswer.ts) and the band reads it there, asking nothing;
       the gate still fails closed;
    L3 no page or component outside lib/auth.ts asks GET /auth/me itself but the sign-in page's second-factor read;
    V  lib/sessionOnce.g62b.test.tsx (3): the gate, the band and three whoami readers at once ask once."""
    gate = _code("apps/workstation-superapp/src/components/ChildModeGate.tsx")
    band = _code("apps/workstation-superapp/src/components/ReviewBand.tsx")
    auth = _code("apps/workstation-superapp/src/lib/auth.ts")
    #  L1
    for name, t in (("gate", gate), ("band", band)):
        assert "/api/v1/auth/me" not in t and "sessionBody()" in t, name
    fn = auth[auth.index("export async function sessionBody()"):]
    fn = fn[:fn.index("\n}\n")]
    assert "const shared = _whoOut && _whoOut.token === held ? _whoOut : null;" in fn
    assert "const asked = shared ? shared.answer : whoami();" in fn and "mine.seen.ok ? mine.seen.body : null" in fn
    who = auth[auth.index("export async function whoami()"):]
    who = who[:who.index("\n}\n")]
    assert "seen.ok = r.ok; seen.body = d;" in who and "finally { if (_whoOut === out) _whoOut = null; }" in who
    #  L2
    assert "<SessionAnswer.Provider value={answer}>{children}</SessionAnswer.Provider>" in gate
    assert "const read = useContext(SessionAnswer);" in band
    assert "if (read !== undefined) { setReview(reviewOf(read)); return undefined; }" in band
    assert ".catch(() => { if (live) setMode('held'); });" in gate
    #  L3
    askers = sorted(p.relative_to(SRC).as_posix() for p in SRC.rglob("*.ts*")
                    if ".test." not in p.name and "'/api/v1/auth/me'" in _code(str(p.relative_to(ROOT))))
    assert askers == ["lib/auth.ts", "pages/Login.tsx"], askers
    _vitest("lib/sessionOnce.g62b.test.tsx", tmp_path, 3)


def test_fu2169_the_cockpit_draws_terms_and_usage_and_genesis_the_free_list(client, tmp_path):
    """FU-2169 (P5.1). The Cockpit's terms and usage panel and the Genesis panel's free list, from the server.
    L1 the Cockpit's economy tab draws CockpitTerms for the entity open there; the Genesis page draws GenesisFreeList
       beside the price;
    L2 each reads GET /api/v1/pricing/terms (the Cockpit also the pricing page's usage reader) and types no sentence
       of the terms: every <p> and <li> of terms text is a field of the answer;
    L3 the route serves what they read: free_always (heading, qep, domains), entities and nothing_is_charged;
    V  components/CockpitTerms.g62b.test.tsx (3)."""
    cockpit = _code("apps/workstation-superapp/src/pages/enterprise/VSBCockpit.tsx")
    econ = cockpit[cockpit.index("{tab === 'economy' && ("):cockpit.index("{tab === 'transform' && (")]
    assert "<CockpitTerms vsbId={selected} />" in econ
    gj = _code("apps/workstation-superapp/src/pages/synthesis/GenesisJourney.tsx")
    assert gj.index("<GenerationPrice />") < gj.index("<GenesisFreeList />") < gj.index("<GenerationPrice />") + 80
    #  L2
    ct = _code("apps/workstation-superapp/src/components/CockpitTerms.tsx")
    gf = _code("apps/workstation-superapp/src/components/GenesisFreeList.tsx")
    assert "apiJson<Terms>('/api/v1/pricing/terms')" in ct and "<UsageView vsbId={vsbId} />" in ct
    assert "apiJson<Terms>('/api/v1/pricing/terms')" in gf
    for t in ("{mine.says}", "{m}</li>", "{terms.nothing_is_charged}"):
        assert t in ct, t
    for t in ("{f.heading}", "{x.name} · {x.said}"):
        assert t in gf, t
    #  L3
    terms = client.get("/api/v1/pricing/terms").json()
    assert {"heading", "qep", "domains"} <= set(terms["free_always"]) and isinstance(terms["entities"], list)
    assert isinstance(terms["nothing_is_charged"], str) and terms["nothing_is_charged"]
    _vitest("components/CockpitTerms.g62b.test.tsx", tmp_path, 3)


_SMOKE_ROWS = ("FU-2238", "FU-2239", "FU-2240")


def test_fu2240_the_small_labels_and_the_tour_clear_their_floor_and_no_row_excuses_the_smoke_findings():
    """FU-2240 (P11.15), with FU-2238 (P11.14) and FU-2239 (P11.8). The appearance smoke (scripts/appearance_smoke.mjs,
    run by G62b in Chromium against the built SPA at 375px and 1280px in both themes) found none of FU-2238's or
    FU-2239's findings and only FU-2240's labels; those are now drawn in an ink that clears the floor, and the tour in
    the token colours (measured: 38 texts of the tour's three steps, every one at or over 4.5:1).
    L1 the dock's figure and voice panel are no longer dimmed (opacity-70 and opacity-60 took their labels under the
       floor in light), the context chip and the voice panel's status draw text-ink-secondary, not text-ink-muted; the
       voice note text-ink-secondary, not text-slate-500; the homeostasis badge's reduced tint /10 (was /20);
    L2 the tour's card, words, Back and arrow are the tokens (TOUR_THEME, TOUR_BACK), in both themes;
    L3 the three rows are closed, so no open row of the register carries an appearance-smoke key of theirs: the smoke
       fails on any of their findings again."""
    av = _code("apps/workstation-superapp/src/components/avatar/AvatarWidget.tsx")
    assert '<span className="text-xs font-semibold text-ink-secondary truncate">{context}</span>' in av
    #  CHANGED ON PURPOSE (G144, FU-2702): the page draws this in the semantic name, so the guard reads that name
    assert "break-words text-xs text-ink-secondary text-center leading-snug\">{VOICE_OFF_HERE}</p>" in av
    vv = _code("apps/workstation-superapp/src/components/avatar/VoiceVisualizer.tsx")
    assert "${isLive ? barColor : 'text-ink-secondary'}" in vv and "'text-ink-muted'}" not in vv
    na = _code("apps/workstation-superapp/src/pages/developers/NativeAI.tsx")
    #  CHANGED ON PURPOSE (G144, FU-2975): the page draws this in the semantic name, so the guard reads that name
    assert ": homeo.posture === 'reduced' ? 'bg-warn/10 text-warn'" in na       # was /20: 4.4:1 in light
    shell = _code("apps/workstation-superapp/src/components/layout/Shell.tsx")
    assert '<div className="h-[78%] aspect-square shrink-0 min-h-0">' in shell             # the dock's figure undimmed
    assert '<div className="h-full w-[28%] max-w-[80px] min-w-[44px] shrink-0 py-1.5">' in shell
    #  L2
    tour = _code("apps/workstation-superapp/src/components/FirstRunTour.tsx")
    assert ("export const TOUR_THEME = { backgroundColor: 'rgb(var(--ws-surface))', textColor: 'rgb(var(--ws-ink))',\n"
            "  arrowColor: 'rgb(var(--ws-surface))', primaryColor: 'rgb(var(--ws-accent))' };") in tour
    assert "export const TOUR_BACK = { color: 'rgb(var(--ws-ink))' };" in tour
    assert "styles={{ options: TOUR_THEME, tooltip: TOUR_CARD, buttonNext: TOUR_NEXT, buttonBack: TOUR_BACK }}" in tour
    #  L3
    items = json.loads(_read("docs/FOLLOWUPS.json"))["items"]
    rows = {r["id"]: r for r in items if r.get("id") in _SMOKE_ROWS}
    assert set(rows) == set(_SMOKE_ROWS) and all(r["status"] == "done" for r in rows.values()), (
        {k: r["status"] for k, r in rows.items()})
    #  CHANGED ON PURPOSE (review of batch 3's landing, 2026-12-24): the check is read as its own word, so an overflow
    #  finding is still refused while G105's axe keys (FU-3053) may name an element by a class such as .overflow-x-auto
    key = re.compile(r"`appearance smoke: ([a-z]+) \S+ (dark|light|\*) (375|1280|\*)(?: \"([^\"`]*)\")?`")
    texts = {"Idle", "general", "ceo", "products", "reduced", "Back", "Last", "Next (Step 2 of 3)",
             "No voice input on this page: the compani", "Register DID", "Efficiency", "Economics"}
    for r in items:
        if r.get("status") == "open" and "scripts/appearance_smoke.mjs" in (r.get("files") or []):
            for m in key.finditer(f"{r.get('title', '')} {r.get('why', '')}"):
                assert m.group(4) not in texts and m.group(1) != "overflow", (r["id"], m.group(0))
