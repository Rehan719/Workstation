"""G181 (FU-9752), the second review of the person's tick on each request: what the box and the answers tell the person is so.
The switch is turned on by a stand-in in these tests alone; nothing real is called and no key is set."""
import asyncio
import importlib.util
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


def test_g181mr2_the_rows_to_close_before_the_switch_are_checked_and_the_runbook_asks_first():
    spec = importlib.util.spec_from_file_location("outside_doors_r2", ROOT / "scripts/outside_doors.py")
    od = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(od)
    rows = json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
    assert od.BEFORE_THE_SWITCH == ("FU-9751", "FU-9755") and {"FU-9751", "FU-9755"} <= {r["id"] for r in rows}
    done = [{"id": i, "status": "done", "title": "t"} for i in od.BEFORE_THE_SWITCH]
    assert od.still_open(done) == []
    for i, r in enumerate(done):
        for bad in ({**r, "status": "open"}, {**r, "status": "dropped"}, None):
            left = od.still_open([*done[:i], *([bad] if bad else []), *done[i + 1:]])
            assert len(left) == 1 and left[0].startswith(r["id"]), left
    assert od.main(["before"]) == (1 if od.still_open(rows) else 0)
    guide = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    ask = "First run `python scripts/outside_doors.py before`"
    assert guide.count(ask) == 1 and guide.index(ask) < guide.index("ai-allow-external=true\n")


def test_g181mr2_the_box_on_a_pending_section_says_that_nothing_is_composed_without_the_tick():
    """The floor never writes an entity's section, so there the box does not say that the platform answers itself."""
    page = (ROOT / "apps/workstation-superapp/src/components/PendingSections.tsx").read_text(encoding="utf-8")
    box = page[page.index("<SendOutside "):]
    assert 'without="nothing is composed, ' in box[:box.index("/>")]
