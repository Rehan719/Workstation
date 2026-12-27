"""merged round G186 (FU-3517, P4.2) - WHAT IS READ INTO A PERSON'S PROMPT IS WHAT THAT PERSON MAY READ.

The AI CEO and a cascade handed every signed-in person's prompt the Owner's Board directives and the platform's plan, and an
answer from a business's records kept its other members' words in the asker's log. Every person is made up."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="module")
def drove(tmp_path_factory):
    """words_prompts_drive.py, once, in a process of its own on a fresh root."""
    tmp = tmp_path_factory.mktemp("g186p")
    data = tmp / "data"
    data.mkdir()
    env = {**os.environ, "DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "ueg.json"),
           "LISTINGS_DIR": str(data / "marketplace"), "PROJECTS_DIR": str(data / "projects"), "AI_DISABLE_LOCAL": "1",
           "AUTH_ENABLED": "true", "GATEWAY_RPM": "6000", "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(ROOT / "integration_tests" / "words_prompts_drive.py"), str(tmp / "out.json")],
                       cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads((tmp / "out.json").read_text(encoding="utf-8"))


def test_g186_the_ai_ceo_hands_nobody_but_an_administrator_the_boards_words(drove):
    """Each person asked while an administrator's directive and plan, and two businesses' directives, stood on the Board."""
    P, A = drove["prompts"], drove["answers"]
    for who in ("alice", "bobby", "carol", "david", "paren"):
        assert drove["codes"][f"ceo {who}"] == 200
        assert P[f"ceo {who}"] == [who], (who, P[f"ceo {who}"])          # their own question, and nobody else's words
        assert set(A[f"ceo {who}"]) <= {who} and A[f"said {who}"] is True, "the answer shows none, and says whose they are"
    #  the owner of a business is handed that business's; one of its members is told it is not there
    assert P["ceo-own alice"] == ["alice"] and drove["codes"]["ceo-other carol"] == 404 and "ceo-other carol" not in P
    #  an administrator reads the Board (require_admin, W505), but of a customer's business only under a grant (W3104)
    assert P["ceo adama"] == ["adama", "alice", "bobby"] and P["ceo-customer adama"] == ["adama", "bobby"]
    assert "alice" not in A["ceo-customer adama"]


def test_g186_a_cascade_reads_and_changes_the_platforms_plan_for_an_administrator_alone(drove):
    P = drove["prompts"]
    assert drove["codes"]["cascade alice"] == 200 and P["cascade alice"] == ["alice"] and drove["answers"]["cascade alice"] == ["alice"]
    assert drove["objective"] == [True, False], "the platform's objective took no word from a person who may not read it"
    #  review 2: shown on her page as it stands, a refusal and no error, its sentence whole
    assert drove["bound"] == "the platform's plan is an administrator's, so nothing was written to it"
    assert "adama" in P["cascade adama"]
    assert drove["codes"]["align alice"] == 403                          # the Board's and the evolution cycle's own rule


def test_g186_an_answer_from_a_business_reads_what_its_asker_reads_and_leaves_the_others_words_where_they_are(drove):
    P = drove["prompts"]
    assert P["answer alice"] == P["answer carol"] == ["alice", "carol", "david"]     # records for the whole business: members
    assert P["answer-safe alice"] == ["david"]                                     # a channel she reads
    assert not P.get("answer-safe carol") and drove["codes"]["answer-out paren"] == 404   # one she does not; and no member
    assert len(drove["log"]) == 3
    for agent, who, q, r, kept, said, typed in drove["log"]:
        assert who in ("alice", "carol") and q == [] and r == [], (who, q, r)
        assert kept.startswith("[NOT KEPT HERE: ") and said.startswith("[NOT KEPT: ") and typed.startswith("w")
    assert drove["memory"] == []


def test_g186_the_avatar_grounds_in_a_business_for_its_owner_and_for_an_administrator_by_the_one_rule(drove):
    """W3104 (owner_ids.admin_reach, kind "entity"), by api/vsb.py entity_for_caller: not once it is a customer's business."""
    P = drove["prompts"]
    assert P["avatar alice"] == ["alice"] and P["avatar carol"] == ["carol"] and P["avatar paren"] == ["paren"]
    assert P["avatar adama"] == ["adama", "alice"] and P["avatar-customer adama"] == ["adama"]


def test_g186_with_sign_in_off_the_one_person_reads_the_board_as_before(monkeypatch):
    from agentic_core.ai import words_owner as W
    from agentic_core.api import _ai_provenance as A
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert W.platform_records_open() and W.asker({"username": "x", "role": "user"}) is None
    monkeypatch.setenv("AUTH_ENABLED", "true")
    assert not W.platform_records_open({"username": "x", "role": "user"})
    assert W.platform_records_open({"username": "x", "role": "admin"})
    #  in code, within a person's request: the request's person, never nobody; an account that is gone has no right
    was = A.request_user()
    try:
        A.set_request_user("nobody-by-this-name")
        assert not W.platform_records_open()
        with W.platform_work("the heartbeat"):
            assert W.platform_records_open()
    finally:
        A.set_request_user(was)
