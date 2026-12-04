#  Capture (W1761, merged round M39; FU-399 part 115, P2.41) of the three fixtures the "held at 1 by the work budget"
#  chips are rendered against. A TEST, not a script: appended to a copy's integration_tests/test_mvp_spine.py and run
#  there with -k test_w1761_capture_held, with W1761_CAPTURE_OUT naming a folder (the fixtures land under it at the
#  tree's paths; with it unset the test is skipped and writes nothing). The work budget is switched on through
#  monkeypatch, in the test's own process only, and the window's capacity spent, so the budget holds and every answer
#  says why in the server's own words.
#    pages/Deliverables.held.fixture.json        list_empty, types, formats; list and one after a made-up brief is
#                                                produced on the floor while the budget holds
#    pages/organism/OrganismDashboard.held.fixture.json   status, signals (n=30), homeostasis (the native AI's)
#    pages/synthesis/ResourceFabric.held.fixture.json     the request and the simulation of a made-up composition


def test_w1761_capture_held(client, monkeypatch):
    import json
    import os
    import pathlib

    import pytest

    out_dir = os.environ.get("W1761_CAPTURE_OUT")
    if not out_dir:
        pytest.skip("a capture: run only with W1761_CAPTURE_OUT naming a folder")
    from agentic_core.molecular import work_budget as wb
    monkeypatch.setenv("WORKSTATION_WORK_BUDGET", "true")
    wb.spend(wb.CAPACITY_SECONDS + 60.0)                  # the window's capacity spent: the throttle holds
    g = wb.gate()
    assert g["enabled"] and g["holds"], g

    def write(rel, obj):
        p = pathlib.Path(out_dir) / "apps/workstation-superapp/src" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((json.dumps(obj, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))

    def ok(r, code=200):
        assert r.status_code == code, (r.request.method, str(r.request.url), r.status_code, r.text[:300])
        return r.json()

    dl = {"list_empty": ok(client.get("/api/v1/deliverables")), "types": ok(client.get("/api/v1/deliverables/types")),
          "formats": ok(client.get("/api/v1/deliverables/output-formats"))}
    first = dl["types"]["types"][0]
    tid = first["id"] if isinstance(first, dict) else first
    did = ok(client.post("/api/v1/deliverables/produce", json={
        "type": tid, "title": "W1761 made-up brief",
        "brief": "A one-page plan for a made-up seed swap that meets monthly: aims, the first three meetings, roles."}))["id"]
    dl["list"] = ok(client.get("/api/v1/deliverables"))
    dl["list"]["deliverables"] = [x for x in dl["list"]["deliverables"] if x.get("id") == did]
    dl["one"] = ok(client.get(f"/api/v1/deliverables/{did}"))
    assert ((dl["one"].get("homeostasis") or {}).get("work_budget") or {}).get("holds"), dl["one"].get("homeostasis")
    write("pages/Deliverables.held.fixture.json", dl)

    org = {"status": ok(client.get("/api/v1/organism/status")),
           "signals": ok(client.get("/api/v1/organism/signals?n=30")),
           "homeostasis": ok(client.get("/api/v1/native-ai/homeostasis"))}
    assert (org["homeostasis"].get("work_budget") or {}).get("holds"), org["homeostasis"].get("work_budget")
    write("pages/organism/OrganismDashboard.held.fixture.json", org)

    req = {"name": "W1761 made-up cascade", "resource_ids": ["cognitive_cascade"], "usage_area": "synthesis",
           "config": {}}
    sim = ok(client.post("/api/v1/resources/compose/simulate", json=req))
    cap = (sim.get("model") or {}).get("organism_capacity") or {}
    assert (cap.get("work_budget") or {}).get("holds"), cap
    write("pages/synthesis/ResourceFabric.held.fixture.json", {"request": req, "simulate": sim})
