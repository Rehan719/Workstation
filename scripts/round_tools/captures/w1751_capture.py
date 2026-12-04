

def test_zz_m17_capture(client, tmp_path, monkeypatch):
    """M17 (W1751, W1752) - captures the answers the three new rendered tests mount against, through the real routes
    with sign-in on in this process only (monkeypatch), on a fresh store: made-up accounts (one, two), no token kept.
    Run once as a temporary test in a build copy (S/_m17_tools/mk_tmp_test.sh with this file appended); it writes the
    three fixtures under S/w1751_src/."""
    import json
    import pathlib
    out = pathlib.Path(__import__("os").environ["CAPTURE_OUT"] + "/w1751_src"
                       "/apps/workstation-superapp/src")
    names, H, run = _m17_people(client, tmp_path, monkeypatch, "m17cap")

    def ans(r):
        return {"status": r.status_code, "body": r.json()}
    #  the first person's hub records, which the second is not shown
    assert client.post("/api/v1/hub/message", headers=H["one"], json={
        "sender_id": "owner-console", "sender_role": "USER", "content": "M17 a made-up message of the first person"}
    ).status_code == 201
    assert client.post("/api/v1/hub/claude-code-handoff", headers=H["one"], json={
        "from_agent": "owner-console", "to_agent": "claude-code", "task_title": "M17 a made-up work-order",
        "task_description": "a made-up work-order of the first person", "priority": "normal"}).status_code == 201
    post_ask = {"sender_id": "owner-console", "sender_role": "USER", "content": "M17 a made-up post of the second person"}
    hub = {"agents": ans(client.get("/api/v1/hub/agents", headers=H["two"])),
           "messages": ans(client.get("/api/v1/hub/messages?limit=30", headers=H["two"])),
           "handoffs": ans(client.get("/api/v1/hub/handoffs?limit=20", headers=H["two"])),
           "post_ask": post_ask}
    hub["posted"] = ans(client.post("/api/v1/hub/message", headers=H["two"], json=post_ask))
    hub["messages_after"] = ans(client.get("/api/v1/hub/messages?limit=30", headers=H["two"]))
    assert hub["messages"]["body"] == [] and hub["handoffs"]["body"]["handoffs"] == [], hub
    assert hub["posted"]["status"] == 201 and "delivered_basis" in hub["posted"]["body"], hub["posted"]
    hz = {"records_person": ans(client.get("/api/v1/horizon/records?limit=25", headers=H["two"])),
          "consumption_person": ans(client.get("/api/v1/horizon/consumption?limit=100", headers=H["two"])),
          "archive_person": ans(client.get("/api/v1/horizon/archive", headers=H["two"]))}
    assert hz["records_person"]["body"]["records"] == [] and hz["records_person"]["body"].get("records_basis"), hz
    vid = {}
    for k in ("one", "two"):
        r = client.post("/api/v1/genesis/establish", headers=H[k], json={
            "problem": f"m17 a made-up problem for {k}", "ship_output": False, "name": f"M17 {k} capture"})
        assert r.status_code == 200, r.text[:300]
        vid[k] = r.json()["vsb_id"]
    eb = vid["two"]
    eco = {"vsb_id": eb,
           "portfolio": ans(client.get(f"/api/v1/economy/ventures/portfolio?vsb_id={eb}", headers=H["two"])),
           "candidates": ans(client.get(f"/api/v1/economy/ventures/candidates?vsb_id={eb}&top=5", headers=H["two"]))}
    assert eco["candidates"]["body"]["using_demo_candidates"] is True and eco["candidates"]["body"]["demo_set_basis"]
    for rel, data in (("components/organism/AgentHubPanel.withheld.fixture.json", hub),
                      ("pages/governance/HorizonCompanion.requests.fixture.json", hz),
                      ("pages/enterprise/EconomyOperations.demo.fixture.json", eco)):
        text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
        assert "access_token" not in text and "Bearer" not in text
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_text(text, encoding="utf-8")
