"""G193's last rows (W3545): one damaged children's record shuts one family's record and nothing else (FU-3782), and a reversed cost is
not on the books (FU-3781). Made-up accounts, children, entities and WST; nothing connects outward."""
from __future__ import annotations

import json
import pathlib
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from agentic_core.auth import child_accounts as CA, core, erase_person as EP, one_delete as OD  # noqa: E402
from test_g188_children import World, H  # noqa: E402
from test_g193_money import biz  # noqa: E402,F401
from test_g164_owner_rulings import g60_client, move  # noqa: E402,F401
from test_g180_review1 import _open_now, right  # noqa: E402,F401
from test_mvp_spine import client  # noqa: E402,F401

CUT = b'{"children": {"1": [{"surah": 1, "cut sh'


def _rec(thing):
    return {"children": {"1": [{"surah": 1, "from_ayah": 1, "to_ayah": 2, "on": "2026-12-01"}],
                         "2": [{"surah": 2, "from_ayah": 1, "to_ayah": 2, "on": "2026-12-01"}]},
            "ids": {"children:1": thing, "children:2": f"stays-{len(thing)}"}, "began_at": "2026-12-01T00:00:00Z"}


# ── FU-3782: the replay ───────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture()
def folder(monkeypatch, tmp_path):
    """Three adults' children's records, the middle one to be damaged, and a journal that holds a delete of one child's practice."""
    from agentic_core.api import qep_children as Q
    monkeypatch.setattr(EP, "journal_paths", lambda: [tmp_path / "journal.jsonl"])
    monkeypatch.setattr(Q, "data_path", lambda *a: tmp_path.joinpath(*a))
    files = sorted(Q._record_path(n) for n in ("ann", "bob", "cy"))
    files[0].parent.mkdir()
    for n, p in enumerate(files):
        p.write_text(json.dumps(_rec("gone" if n == 2 else f"cp{n}")), encoding="utf-8")
    assert OD.journal("child_part", "gone").startswith("journalled")
    return files


@pytest.mark.parametrize("damage", [CUT, b'{"children": ["1"]}', b'{"children": {"1": {"a": 1}}, "ids": {}}', b'{"ids": [1]}', b"[]"])
def test_g193_l_a_damaged_childrens_record_stays_shut_by_itself_and_the_others_are_cleaned(folder, damage):
    bad, held = folder[1], json.loads(folder[0].read_bytes())
    bad.write_bytes(damage)
    out = EP.replay(via="g193 last")
    assert out["stopped"] is None and EP.held() is None, out
    assert [r["file"] for r in out["shut"]] == [str(bad)] and f"children_practice/{bad.name} stays shut" in out["said"], out
    assert bad.read_bytes() == damage, "a file nobody can read was changed"
    now = json.loads(folder[2].read_bytes())
    assert list(now["children"]) == ["2"] and "gone" not in folder[2].read_text(encoding="utf-8"), "another adult's file was not cleaned"
    assert json.loads(folder[0].read_bytes()) == held
    #  mended with what was deleted still in it: looked through before anyone reads it
    bad.write_text(json.dumps(_rec("gone")), encoding="utf-8")
    assert EP.shut_moved()
    EP.look_again()
    assert EP.shut_stores() == [] and list(json.loads(bad.read_bytes())["children"]) == ["2"]


@pytest.mark.parametrize("why", ["the disk", "locked"])
def test_g193_l_a_whole_childrens_record_that_could_not_be_looked_through_still_holds(folder, monkeypatch, why):
    from agentic_core.api import qep_children as Q
    from agentic_core.config import StoreUnavailable
    load = Q._load

    def fails(p):
        if pathlib.Path(p) == folder[1]:
            raise OSError("the disk") if why == "the disk" else StoreUnavailable(p, "stayed locked by another process")
        return load(p)
    monkeypatch.setattr(Q, "_load", fails)
    assert EP.replay(via="g193 last")["stopped"] and EP.held(), "a thing deleted could still be shown from it"


def test_g193_l_a_learners_delete_of_everything_meets_a_damaged_record_and_the_rest_is_served(folder, monkeypatch, tmp_path):
    from agentic_core.api import qep_children as Q
    from agentic_core.auth import owner_ids
    from agentic_core.religious_domain.immersive import palace
    ann, seen = {"username": "ann", "user_id": "u-ann"}, []
    monkeypatch.setattr(owner_ids, "_users", lambda: {"ann": ann})
    monkeypatch.setattr(palace, "replay_self_delete", lambda key, at: seen.append(key) or 0)
    for _ in range(2):
        EP.journal_self_deleted("qep_learner", "ann", "u-ann", "name:made-up")
    bad = Q._record_path("ann")
    bad.write_bytes(CUT)
    out = EP.replay(via="g193 last")
    assert out["stopped"] is None and EP.held() is None and len(seen) == 2, (out, "what comes after that record was not looked through")
    assert sorted(r["what"] for r in out["shut"] if r["file"] == str(bad)) == sorted(
        {"an adult's own children's record", OD.KINDS["child_part"][0]}), out["shut"]
    bad.write_text(json.dumps(_rec("mended")), encoding="utf-8")
    EP.look_again()
    assert not bad.exists() and EP.shut_stores() == [], "what the adult deleted came back with the mended file"


# ── FU-3782: the child ────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture()
def world(client, monkeypatch, tmp_path):  # noqa: F811
    return World(client, monkeypatch, tmp_path)


@pytest.mark.parametrize("whose", ["the child's", "the guardian's"])
def test_g193_l_child_mode_is_never_open_to_a_child_whose_record_cannot_be_read_and_help_answers_everybody(world, whose):
    from agentic_core.api import qep_children as Q
    w = world
    kid, other = w.K["stays"], w.K["withdrawn"]
    old, fine = w.sign_in("stays"), w.sign_in("withdrawn")
    whole = w.c.get(f"{H}/home", headers=old).json()
    assert whole["tools"] and whole["learning"]
    p = pathlib.Path(Q._record_path((kid if whose == "the child's" else w.G["stays"])["username"]))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(CUT)
    assert OD.journal("child_part", "gone").startswith("journalled")
    assert not EP.replay(via="g193 last").get("held") and [r["file"] for r in EP.shut_stores()] == [str(p)]
    #  not signed in anew, not handed the device, not read about, and its page holds help and nothing else
    assert w.reached("stays") <= {"an old sign-in", "a teacher"}, w.reached("stays")
    home = w.c.get(f"{H}/home", headers=old)
    assert home.status_code == 200 and home.json()["tools"] == home.json()["learning"] == [], home.text
    assert home.json()["hello"] == CA.RECORD_SHUT_CHILD and home.json()["tell_someone"]["urgent"] == list(CA.URGENT)
    from agentic_core.app_mvp import app
    shut = [(m.upper(), path) for path, ms in app.openapi()["paths"].items() for m in ms if core.child_may_call(m, path)]
    acct, got = core._get_user(kid["username"]), {}
    for m, path in shut:
        try:
            core._refuse_outside_child_mode(acct, SimpleNamespace(method=m, url=SimpleNamespace(path=path)))
            got[(m, path)] = "answers"
        except core.HTTPException as exc:
            got[(m, path)] = exc.status_code
    assert len(shut) > 10 and {k for k, v in got.items() if v == "answers"} == set(core.CHILD_ALWAYS), got
    assert w.c.post(f"{H}/ask", headers=old, json={"question": "what is a vowel"}).status_code == 403
    #  telling someone is kept and reaches the queue, for this child too
    r = w.c.post(f"{H}/tell-someone", headers=old, json={"text": "made up words", "page": "home"})
    assert r.status_code == 200 and r.json()["sent"] and "made up words" in CA.queue_path().read_text(encoding="utf-8"), r.text
    #  help, safeguarding, sign-in and every other child, as before
    assert w.c.get("/api/v1/support/help-now").status_code == 200
    assert w.c.post("/api/v1/care/safeguarding", json={}, headers=w.head("admin")).status_code == 422
    assert w.head("admin") and w.head(w.G["stays"]["username"]) and w.head(w.N["user"])
    assert w.c.get(f"{H}/safeguarding", headers=w.head("admin")).status_code in (200, 403)
    assert w.c.get(f"{H}/home", headers=fine).json()["tools"] and {"signs in", "read about"} <= w.reached("withdrawn")
    said = json.dumps(w.c.get("/api/v1/waiting", headers=w.head("admin")).json()["unread"])
    assert p.name in said and kid["username"] not in said and w.G["stays"]["username"] not in said, said
    #  its guardian is told, and may still take the consent back
    dig = w.c.get(f"{H}/guardian/digest", headers=w.head(w.G["stays"]["username"]))
    assert dig.status_code == 200 and "cannot be read" in dig.json()["children"][0]["lines"][0], dig.text
    assert w.c.get(f"{H}/guardian", headers=w.head(w.G["stays"]["username"])).status_code == 200
    assert p.read_bytes() == CUT
    p.write_text(json.dumps(_rec("made-up")), encoding="utf-8")
    assert w.c.get(f"{H}/home", headers=old).json()["tools"] == whole["tools"] and "signs in" in w.reached("stays")
    p.write_bytes(CUT)
    assert w.post("stays", "withdraw", {"display_name": kid["child"]["display_name"]}).status_code == 200
    assert other["user_id"] != kid["user_id"] and "an old sign-in" not in w.reached("stays")


@pytest.mark.parametrize("whose", ["the child's", "the guardian's"])
def test_g193_l_a_child_whose_record_is_damaged_can_still_complain_read_the_answer_and_say_what_is_hard(world, whose):
    """G193 met G194: the refusal was written before the three doors were, so a damaged record would have shut them."""
    from agentic_core.api import qep_children as Q
    from agentic_core.auth import child_ways as cw
    w, signed = world, world.sign_in("stays")
    whole = w.c.get(f"{H}/home", headers=signed).json()["ways"]
    p = pathlib.Path(Q._record_path((w.K["stays"] if whose == "the child's" else w.G["stays"])["username"]))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(CUT)
    assert w.c.post(f"{H}/ask", headers=signed, json={"question": "what is a vowel"}).status_code == 403, "the record is not shut"
    home = w.c.get(f"{H}/home", headers=signed).json()
    assert home["tools"] == home["learning"] == [] and whole and home["ways"] == whole, home
    made = w.c.post(f"{H}/my-information", headers=signed, json={"words": "made up: my page is shut"})
    assert made.status_code == 200 and made.json()["number"] and made.json()["key"], made.text
    read = w.c.post(f"{H}/my-information/answer", headers=signed, json={"reference": made.json()["number"], "key": made.json()["key"]})
    assert read.status_code == 200 and read.json() == {"said": cw.stands("received"), "answers": []}, read.text
    hard = w.c.post(f"{H}/hard-to-use", headers=signed, json={"words": "made up: I cannot open my page"})
    assert hard.status_code == 200 and hard.json()["number"], hard.text
    queue = CA.queue_path().read_text(encoding="utf-8")
    assert made.json()["number"] in queue and hard.json()["number"] in queue, "the lead is not told of both"
    assert p.read_bytes() == CUT


# ── FU-3781 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("taken", [False, True])
def test_g193_l_a_reversed_cost_is_not_on_the_books_so_the_next_sale_posts_it_once(biz, taken):  # noqa: F811
    from agentic_core.api import genesis
    b, key = biz, f"{biz.v}/made-up"

    def journey():
        out = genesis.journey_summary1825({"journey_id": "made-up", "established_vsb": b.v},
                                          core._get_user(b.N["own"]))
        got = next(s for s in out["stages"] if "cost_posted_wst" in json.dumps(s) and "sale" in json.dumps(s))
        return _find(got, "cost_posted_wst"), _find(got, "revenue_wst")

    def _find(x, k):
        if isinstance(x, dict):
            return x[k] if k in x else next((v for v in (_find(y, k) for y in x.values()) if v is not None), None)
        return None

    def sale(n, cost):
        return b.RV.record_sale(b.v, 100.0, f"r-{n}", key, cost)
    wrong = sale(1, 60.0)["cost"]
    assert sale(2, 60.0)["cost"] is None and journey() == (60.0, 200.0)
    if taken:
        b.RV.consume_events(b.v, [wrong["id"]])
    b.RV.reverse_event(b.v, wrong["id"], "cca-made-up")
    assert b.RV.cost_on_the_books(key) is None and journey() == (0.0, 200.0), "a reversed cost still counts"
    third = sale(3, 6.0)
    assert third["cost"]["amount_wst"] == 6.0 and third["cost_on_the_books"] is None
    assert sale(4, 6.0)["cost_on_the_books"]["id"] == third["cost"]["id"] == b.RV.cost_on_the_books(key)["id"]
    assert journey() == (6.0, 400.0)
    b.RV.reverse_event(b.v, third["revenue"]["id"], "cca-made-up", whole=True)
    assert journey() == (6.0, 300.0), "a reversed sale still counts"
