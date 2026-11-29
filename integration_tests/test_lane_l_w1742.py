"""LANE-L W1742 (P5.18, P5.15) - the matter clerk, built for the Owner's own legal matter, serves on the Owner's own
install only (a production machine answers 404 to everyone), and the Law page's heading and hand-off say plainly what
the page is.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1742.py -q
The page's half is LawHub.test.tsx and DomainTool.test.tsx, run with vitest.
"""
import asyncio
import os
import pathlib
import re
import uuid

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "apps" / "workstation-superapp" / "src"


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


def _code(path):
    """A file's code with its comments left out (Python # comments and TS // and {/* */} comments)."""
    t = path.read_text(encoding="utf-8")
    #  a JSX comment may span lines; a line comment ends at its line (with DOTALL a "#.*$" would eat the whole file)
    t = re.sub(r"\{/\*.*?\*/\}", "", t, flags=re.S)
    return re.sub(r"#[^\n]*|//[^\n]*", "", t)


def test_w1742_the_matter_clerk_serves_on_the_owners_own_install_only_and_the_law_page_says_plainly_what_it_is(
        client, monkeypatch):
    """W1742 (lane L). Held here:
    L1 on a production machine (ENVIRONMENT=production, by monkeypatch), the clerk's three routes answer 404 with the
       one sentence to everyone: sign-in off, and sign-in on as an administrator and as an ordinary account; nothing
       of the clerk ran (the assembler, the approver and the folder's reader are never called); with sign-in on, a
       caller not signed in is refused 401 by the sign-in layer first;
    L2 on a production machine the lists leave the clerk out: /law/tools names statute, help and time_limit with the
       sentence in its basis; /law/templates lists no filing-shaped template and no matter jurisdiction; /generate
       answers a filing-shaped id as an id it does not list, naming no clerk route;
    L3 on the Owner's own install every answer is as before;
    L4 the rule is W1692's, imported: law.py's code names no ENVIRONMENT and no getenv, and a stand-in for
       sole_trader.on_a_production_machine turns L1 on;
    L5 the page: no "Bastion of Order" and no project card; the clerk's card is drawn once, inside a condition on the
       server's list; the hand-off is offered on no Law answer."""
    import agentic_core.auth.core as _ac
    from agentic_core.api import law as LAW
    from agentic_core.api import sole_trader as _st
    from agentic_core.legal import bundle as _bundle
    from agentic_core.legal import specialist as _sp
    ran = []
    for mod, name in ((_sp, "assemble"), (_sp, "approve"), (_bundle, "status"), (_bundle, "resolve_bundle_dir")):
        real = getattr(mod, name)

        def _spy(*a, _real=real, _name=name, **k):
            ran.append(_name)
            return _real(*a, **k)
        monkeypatch.setattr(mod, name, _spy)
    filing = list(_sp.FILING_SHAPED)
    routes = (("post", "/api/v1/law/matter/assemble", {"template_id": filing[0]}),
              ("post", "/api/v1/law/matter/artefacts/w1742-made-up/approve", None),
              ("get", "/api/v1/law/bundle", None))

    def drive(headers=None):
        out = []
        for method, url, body in routes:
            r = getattr(client, method)(url, **({"json": body} if body is not None else {}), headers=headers or {})
            out.append((url, r.status_code, (r.json() if r.headers.get("content-type", "").startswith("application/json")
                                             else {}).get("detail")))
        return out

    #  L3 first - the Owner's own install: as before
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    tools = client.get("/api/v1/law/tools").json()
    assert [t["id"] for t in tools["needs_no_model"]] == ["statute", "help", "time_limit", "matter"]
    assert LAW.MATTER_KEPT_ELSEWHERE not in tools["basis"]
    tpl = client.get("/api/v1/law/templates").json()
    assert set(filing) <= {t["id"] for t in tpl["templates"]} and tpl["matter_jurisdiction"], tpl.keys()
    et1 = client.post("/api/v1/law/generate", json={"template_id": filing[0]})
    assert et1.status_code == 409 and "POST /api/v1/law/matter/assemble" in et1.json()["detail"], et1.text[:200]
    own = drive()
    assert own[0][1] == 200 and own[2][1] == 200 and own[1][1] in (404, 409), own
    assert LAW.MATTER_KEPT_ELSEWHERE not in str(own), own
    assert "assemble" in ran and "status" in ran, ran

    #  L1 - a production machine: 404 to everyone, nothing of the clerk run
    monkeypatch.setenv("ENVIRONMENT", "production")
    ran.clear()
    off = drive()
    assert all(code == 404 and detail == LAW.MATTER_KEPT_ELSEWHERE for _u, code, detail in off), off
    monkeypatch.setenv("AUTH_ENABLED", "true")
    tag = uuid.uuid4().hex[:6]
    names = {"admin": f"w1742-admin-{tag}", "user": f"w1742-user-{tag}"}
    users = _ac._load_users()
    for role, name in names.items():
        users[name] = {"user_id": name, "username": name, "hashed_password": _ac._pwd_ctx.hash("pw12345678"),
                       "role": role, "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
    _ac._save_users(users)
    for role, name in names.items():
        tok = client.post("/api/v1/auth/token", data={"username": name, "password": "pw12345678"})
        assert tok.status_code == 200, tok.text[:200]
        got = drive({"Authorization": "Bearer " + tok.json()["access_token"]})
        assert all(code == 404 and detail == LAW.MATTER_KEPT_ELSEWHERE for _u, code, detail in got), (role, got)
    nobody = drive()
    assert all(code == 401 for _u, code, _d in nobody), ("not signed in: the sign-in layer answers first", nobody)
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert ran == [], ("the clerk ran on a production machine", ran)

    #  L2 - a production machine's lists leave the clerk out
    tools = client.get("/api/v1/law/tools").json()
    assert [t["id"] for t in tools["needs_no_model"]] == ["statute", "help", "time_limit"], tools["needs_no_model"]
    assert LAW.MATTER_KEPT_ELSEWHERE in tools["basis"]
    tpl = client.get("/api/v1/law/templates").json()
    assert not ({t["id"] for t in tpl["templates"]} & set(filing)) and tpl["total"] == len(tpl["templates"]), tpl
    assert "matter_jurisdiction" not in tpl and "matter_jurisdiction_basis" not in tpl and tpl["matter"] == LAW.MATTER_KEPT_ELSEWHERE
    for fid in filing:
        g = client.post("/api/v1/law/generate", json={"template_id": fid})
        assert g.status_code == 404 and "matter/assemble" not in g.json()["detail"], (fid, g.text[:300])
    assert ran == []

    #  L4 - the rule is W1692's, imported and called; a stand-in for it turns L1 on
    code = _code(ROOT / "agentic_core" / "api" / "law.py")
    assert "ENVIRONMENT" not in code and "getenv" not in code, "the production rule was copied into law.py"
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    assert drive()[2][1] == 200
    monkeypatch.setattr(_st, "on_a_production_machine", lambda: True)
    assert all(code == 404 for _u, code, _d in drive()), "the clerk does not follow W1692's rule"
    monkeypatch.setattr(_st, "on_a_production_machine", lambda: False)

    #  L5 - the page and the hand-off
    page = _code(SRC / "pages" / "domains" / "LawHub.tsx")
    raw = (SRC / "pages" / "domains" / "LawHub.tsx").read_text(encoding="utf-8")
    assert "Bastion of Order" not in raw and "<StartProjectCTA" not in raw and "StartProjectCTA" not in page
    assert page.count("<MatterAssemblyPanel />") == 1
    at = page.index("<MatterAssemblyPanel />")
    assert "t?.id === 'matter'" in page[max(0, at - 300):at], "the clerk's card is not drawn on the server's list"
    assert page.index("<StatutePanel />") < at < page.index("<DomainTool")
    tool = (SRC / "components" / "DomainTool.tsx").read_text(encoding="utf-8")
    assert "!endpoint.startsWith(ADVICE_SURFACE) && !keepsNothing(endpoint) && (" in tool
