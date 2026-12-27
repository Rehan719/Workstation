"""G195 (W3540, FU-3530) - a representative's own act reads a customer's system once, through the one pull gate, and what came
is kept before the checkpoint moves. Everything here is made up and on the loopback."""
import json

import pytest
from test_g87_centre_acts import LOOP, MACHINE, _app, _held_open, _people, _same404
from test_g96_migration_pulls import FOR, SECRET_NAME, SWITCH, server  # noqa: F401 - the loopback reference server

PATH = "/api/v1/migrations/{mid}/sources/pull"


@pytest.fixture
def made(monkeypatch, tmp_path, server):  # noqa: F811
    from agentic_core.migration import mandate as M, synthetic
    from test_g96_migration_pulls import _in
    who = _people(monkeypatch, tmp_path, "g195")
    _held_open(monkeypatch)
    sid, bare = (synthetic.make_source(n)["source_id"] for n in ("pull", "files"))

    def mandate():
        return M.make({"entity_target": {"kind": "new", "name": "G195 made-up bakery"},
                       "sources": [{"source_id": sid, "hosts": ["127.0.0.1"]}, {"source_id": bare}],
                       "datasets": ["customers"], "operations": ["read", "stage"], "expires_at": _in(days=30),
                       "purposes": ["move the business's own records onto the platform"],
                       "basis_of_authority": "the business's sole director (as stated)"}, by=who["rep"])["mandate_id"]
    monkeypatch.delenv(SWITCH, raising=False)
    monkeypatch.setenv(FOR, "")
    state = {"now": who["rep"]}
    server.routes["/c"] = (200, {"items": [{"id": 1, "source_ref": "theirs"}, {"id": 2, "source_ref": "theirs too"}]}, {})
    body = {"source_id": sid, "kind": "rest", "config": {"url": server.url("/c"), "cursor": "id", "source": "crm",
                                                         "object": "customers"}}
    return {"who": who, "state": state, "c": _app(state), "mid": mandate(), "mandate": mandate, "body": body, "bare": bare,
            "server": server}


def _files(mid):
    from agentic_core.migration import mandate as M
    d = M.zone_path(mid, "raw", "files")
    return sorted(p for p in d.rglob("*") if p.is_file()) if d.is_dir() else []


def _checkpoint(mid):
    from agentic_core.migration.sources import remote as R
    return (R._state(mid, "rest:crm|customers").get("checkpoint") or {}).get("value")


def test_g195_pull_the_representative_reads_one_named_source_and_the_checkpoint_waits_for_the_records(made, monkeypatch):
    from agentic_core.adapters import pull as G
    from agentic_core.migration import staging as ST
    c, mid, body, server = made["c"], made["mid"], made["body"], made["server"]  # noqa: F811
    url = PATH.format(mid=mid)
    #  off: refused for the representative before anything of the request is looked at
    r = c.post(url, json={**body, "source_id": "nothing", "kind": "nothing"})
    assert r.status_code == 403 and r.json()["detail"] == G.OFF and server.seen == []
    monkeypatch.setenv(SWITCH, "true")
    #  to everyone else the id names nothing, on or off; a machine is no person
    for k in ("other", "adm"):
        made["state"]["now"] = made["who"][k]
        _same404(c, PATH, "POST", body, mid)
    for m in (MACHINE, LOOP):
        made["state"]["now"] = m
        assert c.post(url, json=body).status_code == 403
    made["state"]["now"] = made["who"]["rep"]
    #  only a source the mandate names, at that source's own hosts; a credential's value is never taken
    for bad, code in (({**body, "source_id": made["bare"]}, 422), ({**body, "source_id": "nothing"}, 422),
                      ({**body, "kind": "sqlite"}, 422), ({**body, "config": {**body["config"], "url": "http://[::1]:9/c"}}, 403),
                      ({**body, "config": {**body["config"], "token": "x"}}, 422), ({**body, "object": ["x"]}, 422),
                      ({**body, "object": "customers"}, 422),       # review 1: a name that would have been passed over in silence
                      ({"source_id": body["source_id"], "kind": "sql_server", "config": {
                          "dialect": "mysql", "host": "127.0.0.1", "database": "shop"}}, 422)):
        r = c.post(url, json=bad)
        assert r.status_code == code, (bad, r.status_code, r.text[:200])
    assert server.seen == [] and _files(mid) == [], "a refused pull opened or kept something"
    #  the records could not be kept: nothing is left behind and the checkpoint has not moved
    with monkeypatch.context() as mp:
        def full(*a, **k):
            raise ST.Refused("no room", 507)
        mp.setattr(ST, "land", full)
        assert c.post(url, json=body).status_code == 507
    assert _checkpoint(mid) is None and not [p for p in _files(mid)]
    #  kept, then moved
    seen = []
    real = ST.land
    monkeypatch.setattr(ST, "land", lambda *a, **k: seen.append(_checkpoint(mid)) or real(*a, **k))
    r = c.post(url, json=body)
    got = r.json()["pull"]
    assert r.status_code == 200 and (got["records"], got["checkpoint"], got["item"]["zone"]) == (2, "moved", "raw"), r.text[:300]
    assert seen == [None] and _checkpoint(mid) == 2
    [f] = _files(mid)
    rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
    #  each with its own reference, and the customer's field of the same name is theirs still
    assert got["reference_field"] == "pulled_source_ref" and [r["pulled_source_ref"] for r in rows] == [
        "rest:crm:customers:1", "rest:crm:customers:2"] and [r["source_ref"] for r in rows] == ["theirs", "theirs too"]
    again = c.post(url, json=body).json()["pull"]
    assert again["records"] == 0 and again["item"] is None and len(_files(mid)) == 1


def test_g195_pull_a_file_held_for_a_person_leaves_the_checkpoint_and_two_at_once_are_one(made, monkeypatch):
    from agentic_core.migration import staging as ST
    from agentic_core.migration.sources import remote as R
    c, mid, body = made["c"], made["mid"], made["body"]
    monkeypatch.setenv(SWITCH, "true")
    with monkeypatch.context() as mp:
        mp.setattr(ST, "land", lambda *a, **k: {"zone": "quarantine", "item_id": a[1]})
        got = c.post(PATH.format(mid=mid), json=body).json()["pull"]
    assert got["checkpoint"] == "kept" and got["said"] == R.HELD and _checkpoint(mid) is None
    during = []

    def land(*a, **k):
        during.append(c.post(PATH.format(mid=mid), json=body).status_code)
        return {"zone": "raw"}
    with monkeypatch.context() as mp:
        mp.setattr(ST, "land", land)
        assert c.post(PATH.format(mid=mid), json=body).status_code == 200
    assert during == [409] and R._PULLING == set(), "the same source was read twice at once, or stayed taken"


def test_g195_pull_no_representative_can_have_another_customers_credential_sent_to_a_machine_of_their_own(made, monkeypatch):
    from agentic_core.adapters import pull as G
    from agentic_core.sandbox import contain
    c, mid, server = made["c"], made["mid"], made["server"]  # noqa: F811
    monkeypatch.setenv(SWITCH, "true")
    monkeypatch.setenv(SECRET_NAME, "made-up-value")
    body = {**made["body"], "config": {**made["body"]["config"], "credential_ref": SECRET_NAME}}
    theirs = made["mandate"]()
    for word in ("", f"{theirs}|127.0.0.1|{SECRET_NAME}", f"{mid}|records.example.test|{SECRET_NAME}",
                 f"{mid}|127.0.0.1|{SECRET_NAME}_2", f"|127.0.0.1|{SECRET_NAME}", f"{mid}|127.0.0.1", "*"):
        monkeypatch.setenv(FOR, word)
        r = c.post(PATH.format(mid=mid), json=body)
        assert r.status_code == 403 and r.json()["detail"] == G.NOT_ITS_CREDENTIAL, (word, r.text[:200])
    assert server.seen == [], "a credential nobody gave this mandate was sent"
    monkeypatch.setenv(FOR, f"x|y|z, {mid}|127.0.0.1|{SECRET_NAME}")
    r = c.post(PATH.format(mid=mid), json=body)
    assert r.status_code == 200 and [a for _, a in server.seen] == ["Bearer made-up-value"], r.text[:200]
    assert "made-up-value" not in r.text and contain.forbidden_name(FOR)
