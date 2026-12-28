"""FU-3821, review 2 (G188) - AN ERASED PERSON STAYS ERASED IN THE STORES A SNAPSHOT NOW CARRIES, AND WHAT IS LEFT OUT IS SAID.
The drive below runs in a process of its own on a fresh data folder; its people and their words are made up."""
import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys

import pytest

from test_g188_older_copies import root  # noqa: F401

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
WORDS = "zebra-quilt-lantern"


def drive(to):
    import bundle_marks_drive as MD
    data = pathlib.Path(os.environ["DATA_DIR"])
    d = MD.start(data)
    MD.world(d, data)
    from agentic_core import retention as R
    from agentic_core.api.v290 import realms as RL
    from agentic_core.auth import erase_person as EP
    from agentic_core.model_tag import sidecar_path
    from agentic_core.ops import snapshots as SN
    from agentic_core.synthesis.content_production import content_pipeline
    ea, uid, name = d.biz["alice"], d.uid["bobby"], d.names["bobby"]
    alone = {"id": f"{WORDS}-one", "name": f"{WORDS} alone"}
    several = {"id": f"{WORDS}-two", "name": f"{WORDS} several", "description": WORDS, "template": WORDS, "ai_assistant_id": WORDS,
               "member_count": 3, "governance": {"custom_constitution_stub": WORDS, "roles": [WORDS], "posting_rights": WORDS}}
    for who, body in (("bobby", alone), ("bobby", several), ("alice", {"id": "hers", "name": "alices own"})):
        d.got(who, "POST", "/api/realms/v2/create", body)
    d.got("alice", "PUT", f"/api/v1/people/{ea}/seats/{d.seat['bobby']}/fill", {"kind": "person", "label": WORDS, "account_id": uid})
    realms, out = pathlib.Path(RL._REALMS_DIR), {}

    def holding(*what):
        return sorted(p.relative_to(data).as_posix() for q in (realms, data / "people") for p in q.rglob("*") if p.is_file()
                      and any(w in p.name or w in p.read_text(encoding="utf-8") for w in what))

    def hers():
        return {p.name: p.read_text(encoding="utf-8") for p in realms.glob("*.json") if d.uid["alice"] in p.read_text(encoding="utf-8")}
    #  the folders and files no row named, and those passed over in silence
    content_pipeline.produce_scientific_draft("made up topic", "made up data")
    content_pipeline.generate_manim_animation("pass")
    side = pathlib.Path(sidecar_path("made-up-lead"))
    for p in (side, data / "jobs" / "sandbox" / "made-up" / "result.json", data / "_pruned_20260101" / "manifest.json",
              data / "quarantine" / "20260101" / "memory.json", data / "migration_bundle" / "sources.jsonl",
              data / "ops_sandbox" / "sink.jsonl", data / ".made_up" / "x.json"):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{}", encoding="utf-8")
    kept_beside = sorted(realms.glob("*-one.json"))[0]
    kept_beside.with_name(kept_beside.name + ".before-restore-20260101").write_bytes(kept_beside.read_bytes())
    before, hers_before = [p for p in holding(uid, WORDS) if ".before-" not in p], hers()
    sid = SN.take(by="review 2")["snapshot"]
    assert SN.verify(sid)["state"] == "verified"
    m = SN.manifest(sid)
    out["not named"] = [o["path"] for o in m["omitted"] if o["why"] == SN.NOT_NAMED]
    out["said"] = {o["path"]: o["why"] for o in m["omitted"] if o["path"].endswith("/")}
    out["copied"] = [r["path"] for r in m["files"]]
    #  what the command says before the act: a wrong name typed again changes nothing
    shown = io.StringIO()
    EP.__dict__["input"] = lambda q="": "not the name"
    with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(shown):
        out["refused"] = EP.main([name])
    del EP.__dict__["input"]
    out["before"], out["unchanged"] = shown.getvalue(), [p for p in holding(uid, WORDS) if ".before-" not in p] == before
    rep = R.erase(name)
    out["stopped"], out["report"] = rep["stopped"], R.report_text(rep)
    out["held before"], out["held after"] = before, holding(uid, WORDS)
    out["kept"] = [json.loads(p.read_text(encoding="utf-8")) for p in realms.glob("erased-*.json")]
    #  the live seats hold nothing of theirs now, so the older copy may go back over them, and the replay follows; then as after a loss
    seats = data / "people" / "seats.json"
    rows = {r["path"]: r["sha256"] for r in m["files"]}
    try:
        SN._do_restore(sid, "people/seats.json", rows["people/seats.json"], "made-up")
        out["seats"] = "put back"
    except SN.Refused as e:
        out["seats"] = str(e)
    seats.unlink(missing_ok=True)
    #  each older copy put back: the journal's replay erases it again, and makes no second record
    out["back"] = {}
    for r in m["files"]:
        if r["path"] in before:
            SN._do_restore(sid, r["path"], r["sha256"], "made-up")
            out["back"][r["path"]] = holding(uid, WORDS)
    out["kept once"], out["hers"] = len(list(realms.glob("erased-*.json"))), hers() == hers_before and len(hers_before)
    out["held"] = EP.held()
    out["now"] = R.older_copies_said()
    pathlib.Path(to).write_text(json.dumps(out), encoding="utf-8")
    os._exit(0)


def test_g188n_an_erased_person_stays_erased_in_the_stores_a_snapshot_now_carries(tmp_path):
    data, out = tmp_path / "data", tmp_path / "out.json"
    data.mkdir()
    env = {**os.environ, "DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "LISTINGS_DIR": str(data / "marketplace"),
           "WORKSTATION_UEG_PATH": str(data / "meta" / "gaas_v5_ueg.json"), "PROJECTS_DIR": str(data / "projects"),
           "AI_DISABLE_LOCAL": "1", "AUTH_ENABLED": "true", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, __file__, str(out)], cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8",
                       timeout=900)
    assert r.returncode == 0 and out.is_file(), r.stderr[-3000:]
    got = json.loads(out.read_text(encoding="utf-8"))
    #  L1 - the stores the walk of the source found
    assert got["not named"] == [], "a store is written, and no register row or stated exception names it"
    assert any(p.startswith("draft_") for p in got["copied"]) and any(p.startswith("ANIM-") for p in got["copied"]), got["copied"]
    for folder in ("capability_sidecar/", "jobs/sandbox/", "_pruned_20260101/", "quarantine/", "migration_bundle/", "ops_sandbox/",
                   ".made_up/"):
        assert len(got["said"].get(folder, "")) > 10, (folder, "left out, and the manifest does not say so", got["said"])
    #  L2 - before the act
    assert got["refused"] != 0 and got["unchanged"], got["before"]
    assert "1 realm(s) they made go whole; 1 that say they have other members stay" in got["before"], got["before"]
    assert "1 local snapshot(s) were taken before this" in got["before"], got["before"]
    #  L3 - erased, and nobody else's touched
    assert got["stopped"] is None and len(got["held before"]) == 3 and got["held after"] == [], got
    assert got["hers"] == 1, "another person's realm was changed"
    [kept] = got["kept"]
    assert kept["name"] == "[erased]" and kept["member_count"] == 3 and kept["maker_account_id"] is None, kept
    assert "OLDER COPIES  1 local snapshot(s)" in got["report"], got["report"]
    assert got["seats"] == "put back", got["seats"]
    #  L4 - each older copy put back brings nobody back
    assert sorted(got["back"]) == got["held before"] and not any(got["back"].values()), got["back"]
    assert got["kept once"] == 1 and not got["held"], got
    assert "1 older copies beside a store" in got["now"] and "2 folders set aside" in got["now"], got["now"]


def test_g188n_the_look_finds_each_workers_folder(tmp_path):
    """mktemp's tmp.AbC has an extension, and a worker's folder is tmp__gw0.AbC: the look passed over it in silence."""
    import conftest
    for root in (tmp_path / "tmp.AbC", tmp_path / "store", tmp_path / "a[b].c"):
        made = [conftest._per_worker(str(root), f"gw{n}") for n in (0, 11)]
        for m in made:
            os.mkdir(m)
        assert sorted(conftest._workers_folders(str(root))) == sorted(made), root


def test_g188n_a_refused_book_of_money_says_the_way_out():
    """A joint book that moved money is not put back: the refusal names the reversal the book has, and each named route is there,
    or says that it has none."""
    import re
    from agentic_core import older_copies as OC
    from agentic_core.app_mvp import app
    from agentic_core.economy.book_reversals import BOOKS
    routes = {re.sub(r"\{[^}]*\}", "{}", r.path.replace("{book}", b)) for r in app.routes for b in BOOKS
              if "POST" in (getattr(r, "methods", None) or ())}
    named = [re.sub(r"\{[^}]*\}", "{}", x) for w in OC.REVERSED_BY.values() for x in re.findall(r"POST (/[^ )]+)", w)]
    #  G193 (FU-3554) - the other six have their reversal now, or say why they need none (test_g193_money.py drives each)
    assert len(named) == 10 and set(named) <= routes, (named, sorted(r for r in routes if "reverse" in r))
    assert "transfer back" in OC.way_out("economy/v-1.json") and "allocation is reversed" in OC.way_out("CAPITAL_FUND.json")
    assert [p for p in OC.JOINT if OC.way_out(p.replace("*", "v-1.json")) == OC.NO_REVERSAL] == ["economy_invoices.json"]
    assert OC.way_out("memory.json") == ""


def test_g188n_the_wallets_are_carried_and_no_restore_gives_spent_credits_back(root, monkeypatch):  # noqa: F811
    """The wallets' store was left out of every snapshot as "a credential", for the "token" in its name."""
    import hashlib
    from agentic_core.commercial.token_ledger import TokenLedger
    from agentic_core.ops import snapshots as SN
    monkeypatch.setenv("DATA_DIR", str(root))
    rel, live = SN.NO_CREDENTIAL[0], root / SN.NO_CREDENTIAL[0]
    TokenLedger().credit_now("made-up-a", 5.0, "made up")
    (root / "made_token.json").write_text("{}", encoding="utf-8")
    take, left = SN._candidates()
    assert rel in [r for _, r, _ in take], [x for x in left if x["path"] == rel]
    assert "a credential" in next(x["why"] for x in left if x["path"] == "made_token.json")
    #  it holds these fields and no secret: one added to it makes it a credential's store, and this red
    doc = json.loads(live.read_text(encoding="utf-8"))
    assert set(doc) <= {"ledgers", "last_tx_hash", "open_sales"} and set(doc["ledgers"]["made-up-a"]) == {
        "balance", "tier", "total_consumed", "last_refill", "created_at", "public_key"}, doc
    sid = SN.take(by="g188n wallets")["snapshot"]
    copy = SN.folder() / sid / "files" / rel
    assert SN._moved_since(rel, copy, live) is None
    TokenLedger().consume_tokens("made-up-a", 3.0, "made up")
    was = live.read_bytes()
    with pytest.raises(SN.Refused, match="a wallet was charged or credited.*The way out: "):
        SN._do_restore(sid, rel, hashlib.sha256(copy.read_bytes()).hexdigest(), "made-up")
    assert live.read_bytes() == was


def test_g188n_a_zone_named_quarantine_is_no_folder_set_aside():
    from agentic_core.ops import snapshots as SN
    assert SN.not_entered("quarantine") and SN.not_entered("_pruned_ops_x") and SN.not_entered("jobs/sandbox")
    assert SN.not_entered("migrations/m-1/quarantine") is None and SN.not_entered("org") is None and SN.not_entered("realms") is None


if __name__ == "__main__":
    drive(sys.argv[1])
