"""Review 2 of G193 - one damaged file stays shut and the platform is served. Everything is made up, in the test's own folder; nothing
connects outward."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from agentic_core.auth import erase_person as EP, one_delete as OD  # noqa: E402
from test_g188_older_copies import T0, _archived, _put, _restored, _world, root  # noqa: E402,F401

CUT = b'[{"id": "gone", "text": "cut sh'
#  stores no delete of one thing may touch: books, a consent, a no, a concern
NEVER = ("economy/x.json", "revenue_events.json", "people/pay_runs.json", "qep_trust/ledger.json", "child_consent.json", "qep_consent/gone.json",
         "qep_moderation.json", "care/holds.json", "scholar_pack_decisions.json", "safeguarding_queue.jsonl")

START = r'''
import json, os, pathlib, sys
from fastapi.testclient import TestClient
from agentic_core.app_mvp import app
root = pathlib.Path(os.environ["DATA_DIR"])
out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    for name, how, path in (("help", "get", "/api/v1/support/help-now"), ("sign-in", "post", "/api/v1/auth/token"),
                            ("safeguarding", "post", "/api/v1/care/safeguarding"), ("uploads", "get", "/api/v1/ingest/list"),
                            ("waiting", "get", "/api/v1/waiting"), ("projects", "get", "/api/v1/projects/")):
        r = getattr(c, how)(path, **({"json": {}} if how == "post" else {}))
        out[name] = [r.status_code, r.text[:200000]]
    out["untouched"] = (root / "ingestion_registry.json").read_bytes().decode()
    rows = [{"file_id": i, "filename": i + ".txt", "status": "EXTRACTED", "extracted_text": "made up", "category": "document",
             "size": 1, "content_type": "text/plain", "timestamp": "2026-01-01T00:00:00"} for i in ("gone", "stays")]
    (root / "ingestion_registry.json").write_text(json.dumps(rows), encoding="utf-8")
    r = c.get("/api/v1/ingest/list")
    out["mended"] = [r.status_code, r.text]
    out["on disk"] = (root / "ingestion_registry.json").read_text(encoding="utf-8")
    from agentic_core.auth import erase_person as EP
    out["shut"] = [x["kind"] for x in EP.shut_stores()]
print("ANSWER" + json.dumps(out))
'''


def test_g193_r2_the_platform_starts_and_serves_with_three_damaged_files_and_a_mended_one_shows_nothing_deleted(tmp_path):
    """Three stores are cut short, every kind has a delete journalled: the start is not stopped, help, sign-in and safeguarding answer,
    the shut stores are named to the administrator, and one put back while the platform runs is looked through before it is read."""
    data, home = tmp_path / "data", tmp_path / "home"
    data.mkdir()
    home.mkdir()
    env = {**os.environ, "DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "HOME": str(home), "AI_DISABLE_LOCAL": "1",
           "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8", "PROJECTS_DIR": str(data / "projects"),
           "LISTINGS_DIR": str(data / "listings")}
    for k in ("AUTH_ENABLED", "ERASURE_JOURNAL_MIRROR"):
        env.pop(k, None)
    for f in ("interactions.db", "ingestion_registry.json"):
        (data / f).write_bytes(CUT)
    from agentic_core.religious_domain import circle
    (data / circle.STORE).parent.mkdir(parents=True, exist_ok=True)
    (data / circle.STORE).write_bytes(CUT)
    never = json.dumps([{"id": "gone", "user_id": "gone", "amount": 1, "decision": "return"}]).encode()
    for f in NEVER:
        (data / f).parent.mkdir(parents=True, exist_ok=True)
        (data / f).write_bytes(never)
    mk = subprocess.run([sys.executable, "-c", "import json,sys\nfrom agentic_core.auth import one_delete as OD\n"
                         "[OD.journal(k, 'gone') for k in OD.KINDS]"], env=env, cwd=str(ROOT), capture_output=True, text=True)
    assert mk.returncode == 0 and (data / EP.JOURNAL_NAME).is_file(), mk.stderr[-1500:]
    r = subprocess.run([sys.executable, "-c", START], env=env, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    got = next((x for x in r.stdout.splitlines() if x.startswith("ANSWER")), None)
    assert got, (r.stdout + r.stderr)[-2500:]
    out = json.loads(got[6:])
    for name in ("help", "sign-in", "safeguarding"):
        assert out[name][0] < 500 and out[name][0] != 404, (name, out[name])
    assert out["uploads"][0] == 503 and "stays shut" in out["uploads"][1], "a damaged list was shown as an empty one"
    assert out["untouched"].encode() == CUT
    said = [x["said"] for x in json.loads(out["waiting"][1])["unread"] if x["store"] == "a store that is shut"]
    assert out["waiting"][0] == 200 and said and all(f in said[0] for f in ("interactions.db", "ingestion_registry.json",
                                                                            pathlib.Path(circle.STORE).name)), said
    assert out["mended"][0] == 200 and "stays" in out["mended"][1] and '"gone"' not in out["mended"][1], out["mended"]
    assert '"gone"' not in out["on disk"] and sorted(out["shut"]) == ["circle", "kept"], out["shut"]
    #  another store's own start may add to a row (whose it is); each row stands with every word it had
    row = json.loads(never)[0]
    now = {f: json.loads((data / f).read_text(encoding="utf-8")) for f in NEVER}
    changed = {f: d for f, d in now.items() if len(d) != 1 or {k: d[0].get(k) for k in row} != row}
    assert not changed, (changed, "a delete of one thing reached a book, a consent, a no or a concern")


@pytest.fixture()
def one(monkeypatch, tmp_path):
    """The journal in the test's folder, with one circle line; the circle's store beside it."""
    from agentic_core.religious_domain import circle as C
    p, store = tmp_path / "journal.jsonl", tmp_path / "circle.json"
    monkeypatch.setattr(EP, "journal_paths", lambda: [p])
    monkeypatch.setattr(C, "_path", lambda: store)
    assert OD.journal("circle", "gone").startswith("journalled")
    return store


def test_g193_r2_only_a_file_nobody_can_read_stays_shut_and_every_other_failure_holds(one, monkeypatch):
    from agentic_core.religious_domain import circle as C
    one.write_bytes(CUT)
    out = EP.replay(via="g193r2")
    assert out["stopped"] is None and EP.held() is None and [s["kind"] for s in out["shut"]] == ["circle"], out
    assert "stays shut" in out["said"] and one.read_bytes() == CUT
    one.write_text(json.dumps(C._empty()), encoding="utf-8")
    assert EP.shut_moved()
    EP.look_again()
    assert EP.shut_stores() == [] and EP.held() is None and not EP.shut_moved()

    def fails(*a, **k):
        raise OSError("the disk")
    monkeypatch.setattr(C, "_read", fails)
    assert EP.replay(via="g193r2")["stopped"] and EP.held(), "a whole file that could not be looked through was served"


def test_g193_r2_a_marker_that_does_not_read_is_looked_into_and_never_passed_over(one):
    one.write_bytes(CUT)
    EP.shut_path().write_bytes(b"{")
    assert EP.shut_stores() is None and EP.shut_moved()
    EP.look_again()
    assert [r["kind"] for r in EP.shut_stores()] == ["circle"]


def test_g193_r2_nothing_is_recalled_while_the_log_is_shut(one, monkeypatch, tmp_path):
    from agentic_core.ai.memory import memory
    monkeypatch.setattr(memory, "storage_path", str(tmp_path / "memory.json"))
    memory.add_memory("User: made up words about gardens", {"owner_id": "ann"})
    assert memory.query_memory("made up words about gardens", owner_id="ann")
    EP._mark_shut([{"kind": "kept", "what": "x", "file": str(tmp_path / "log"), "why": "x", "seen": None}])
    assert memory.query_memory("made up words about gardens", owner_id="ann") == []


def test_g193_r2_each_kind_names_its_own_file_or_is_taken_out_unread():
    from agentic_core import older_copies as OC
    from agentic_core.store_paths import DATA_DIR
    assert set(OD.KINDS) - set(OD.FILE) == {"project", "listing", "child_part"} and set(OD.MANY) == {"child_part"}
    for k, where in OD.FILE.items():
        p = pathlib.Path(where({"user_id": "gone", "part": f"{k}:gone"})).resolve()
        rel = p.relative_to(pathlib.Path(DATA_DIR).resolve()).as_posix() if pathlib.Path(DATA_DIR).resolve() in p.parents else p.name
        assert not OC.is_book(rel) and rel not in OC.ADDED_TO and "consent" not in rel, (k, rel)


def test_g193_r2_a_later_no_in_a_live_copy_that_lacks_an_older_one_is_said(root, tmp_path, monkeypatch, capsys):  # noqa: F811
    """Each copy holds a decision the other lacks: the archive's stands, and the Owner is told that the live one's are not in it."""
    pack = "scholar_pack_decisions.json"
    _world(root, later=True)
    _put(root, pack, [{"decision": "approve", "at": T0}, {"decision": "return", "at": T0}])
    archive = _archived(root, tmp_path)
    _put(root, pack, [{"decision": "return", "at": T0}, {"decision": "return", "at": "2026-12-01T00:00:00Z"}])
    said = _restored(root, archive, tmp_path / "back", monkeypatch, capsys)
    assert pack in next(x for x in said.splitlines() if "ALSO HOLDS DECISIONS THE ARCHIVE DOES NOT" in x)
    assert not any("NOT CHECKED" in x and pack in x for x in said.splitlines()), "it was held against the live copy"
