"""G181 (FU-3621), the second review of the person's tick on each request: what the box and the answers tell the person is so.
The switch is turned on by a stand-in in these tests alone; nothing real is called and no key is set."""
import asyncio
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentic_core.ai import persons_mark as pm  # noqa: E402


def _under(asked, fn):
    token = pm._ASKED.set(asked)
    try:
        return fn()
    finally:
        pm._ASKED.reset(token)


def test_g181mr2_the_page_is_told_every_company_a_ticked_request_could_reach(monkeypatch):
    """With two providers in the Owner's order the gateway asks the second when the first fails: the box names both."""
    from agentic_core.ai import gateway as g, model_roles, spend_ledger as sl
    from agentic_core.ai.native import model_resource as mr
    monkeypatch.setattr(mr, "external_allowed", lambda: True)
    monkeypatch.setattr(g, "in_house_reachable", lambda: False)
    monkeypatch.setattr(g.gateway, "_keyed2002", lambda: ["anthropic", "openai"])
    monkeypatch.setattr(sl, "read_record", lambda: {"ok": True})
    monkeypatch.setattr(model_roles, "provider_order", lambda *_a: {"ok": True, "order": ["openai", "anthropic"], "why": ""})
    refused = []
    monkeypatch.setattr(model_roles, "admit_provider", lambda _r, p, *_a: {"send": p not in refused})
    d = asyncio.run(pm.possible(None))
    assert d["possible"] and d["to"] == "openai" and d["may_go_to"] == ["openai", "anthropic"], d
    refused.append("openai")
    d = asyncio.run(pm.possible(None))
    assert d["to"] == "anthropic" and d["may_go_to"] == ["anthropic"], d
    refused.append("anthropic")
    d = asyncio.run(pm.possible(None))
    assert d["possible"] is False and d["may_go_to"] == [], d


def test_g181mr2_a_section_not_composed_says_what_the_founder_can_do():
    from agentic_core.api import vsb
    out, own = {"who": vsb.OUTSIDE_MODEL}, {"who": vsb.PLATFORM_MODEL}
    door = {"type": "http", "method": "POST", "route": type("R", (), {"path": "/api/v1/vsb/{vsb_id}/body/{section}/compose"})()}
    said = _under(pm.Asked(door), lambda: vsb._unticked181(out))
    assert pm.NO_TICK in said and "tick the box" in said and "press Compose again" in said and "write this section yourself" in said
    #  ticked, and kept by another rule: that rule is named, and nobody is told to tick what they ticked
    a = pm.Asked(door, "0" * 32)
    a.stayed = "not sent: it names a child"
    said = _under(a, lambda: vsb._unticked181(out))
    assert "it names a child" in said and "not sent:" not in said and "tick the box" not in said and "yourself" in said, said
    #  sent, and the model gave nothing: not said to have been kept
    a.to.append("anthropic")
    said = _under(a, lambda: vsb._unticked181(out))
    assert "gave no answer" in said and "not asked" not in said and "yourself" in said, said
    #  a sign-in that cannot give a tick is not told to give one
    said = _under(pm.Asked(door, None, pm.NOT_A_PERSON), lambda: vsb._unticked181(out))
    assert pm.NOT_A_PERSON in said and "tick the box" not in said, said
    assert "yourself" in _under(pm.Asked(door), lambda: vsb._unticked181(own))


def test_g181mr2_the_owners_preflight_is_red_for_the_role_that_answers_people_until_the_rows_are_closed(tmp_path, monkeypatch):
    from scripts import organism_preflight as pf
    assert pf.CLOSED_FIRST["runtime_small"] == ("FU-3620", "FU-3624")
    real = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    got = pf.run("runtime_small")
    for i in pf.CLOSED_FIRST["runtime_small"]:
        assert (f"rows.{i}" in got["unmet"]) == (real[i]["status"] != "done"), i
    assert not [c for c in pf.run("development_principal")["checks"] if c["id"].startswith("rows.")]
    #  each on its own, on a made-up register: open, dropped or not there is unmet
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(pf, "ROOT", tmp_path)

    def unmet(rows):
        (tmp_path / "docs/FOLLOWUPS.json").write_text(json.dumps({"items": rows}), encoding="utf-8")
        return [c["id"] for c in pf._rows("runtime_small") if not c["ok"]]
    done = [{"id": i, "status": "done", "title": "t"} for i in pf.CLOSED_FIRST["runtime_small"]]
    assert unmet(done) == []
    for n, r in enumerate(done):
        for bad in ([{**r, "status": "open"}], [{**r, "status": "dropped"}], []):
            assert unmet([*done[:n], *bad, *done[n + 1:]]) == [f"rows.{r['id']}"]
    guide = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    ask = "First, while `python scripts/organism_preflight.py --role runtime_small` names FU-3620 or FU-3624 as unmet"
    assert guide.count(ask) == 1 and guide.index(ask) < guide.index("ai-allow-external=true\n")


def test_g181mr2_the_box_on_a_pending_section_says_that_nothing_is_composed_without_the_tick():
    """The floor never writes an entity's section, so there the box does not say that the platform answers itself."""
    page = (ROOT / "apps/workstation-superapp/src/components/PendingSections.tsx").read_text(encoding="utf-8")
    box = page[page.index("<SendOutside "):]
    assert 'without="nothing is composed, ' in box[:box.index("/>")]
