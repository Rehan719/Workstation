"""Capture FourthColumn.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1067_capture.py TREE OUT).

The shell's fourth column (components/layout/FourthColumn.tsx) docks beside every page. Its history tab reads the
avatar sessions and the platform's own commit log. What each route answered (the heartbeat stopped, as the suite
does; no model installed), in this order: the avatar sessions on a fresh store; a session opened through the
avatar's own route and a made-up question asked in a second, through its chat route, and the sessions read again;
the commit log of a made-up repository (three made-up commits by a made-up author); the log of a directory that is
no repository; the log of a repository git will not read for the user the server runs as (dubious ownership, with
git's own remedy in its reason); and the sessions route's own 500 when its read fails inside. Each answer is kept
as {status, body}. Nothing is deleted. Made up for this capture; no person's text."""
import asyncio
import json
import os
import subprocess
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1067cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
#  the log routes run git as the server would: no global or system configuration of this machine is read
_noconf = os.path.join(d, "gitconfig-empty")
open(_noconf, "w").close()
os.environ.update(GIT_CONFIG_GLOBAL=_noconf, GIT_CONFIG_NOSYSTEM="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.avatars.api as AV                 # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


def made_up_repo(prefix):
    """A repository of three made-up commits by a made-up author."""
    repo = tempfile.mkdtemp(prefix=prefix)
    env = {**os.environ, "GIT_AUTHOR_NAME": "w1067-capture", "GIT_AUTHOR_EMAIL": "capture@example.invalid",
           "GIT_COMMITTER_NAME": "w1067-capture", "GIT_COMMITTER_EMAIL": "capture@example.invalid"}
    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q"], cwd=repo, check=True, env=env)
    for msg in ("W1067 made up: list the repair cafe's opening hours",
                "W1067 made up: add the volunteers' tool list",
                "W1067 made up: say which tools need a second pair of hands"):
        subprocess.run(["git", "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-q", "-m", msg],
                       cwd=repo, check=True, env=env)
    return repo


def log_in(where):
    """The commit-log route, run from `where` as the server's working directory."""
    here = os.getcwd()
    os.chdir(where)
    try:
        return kept(c.get("/api/v1/workstation/git-history", params={"limit": 12}))
    finally:
        os.chdir(here)


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["sessions"] = kept(c.get("/api/v1/avatar/sessions"))
    out["session_opened"] = kept(c.post("/api/v1/avatar/session"))
    out["chat_ask"] = {"message": "W1067 made up: which tools does a repair cafe volunteer bring?",
                       "context": "employment"}
    out["chat"] = kept(c.post("/api/v1/avatar/chat", json=out["chat_ask"]))
    out["sessions_after"] = kept(c.get("/api/v1/avatar/sessions"))

    out["git_history"] = log_in(made_up_repo("w1067repo_"))
    out["git_unreadable"] = log_in(tempfile.mkdtemp(prefix="w1067plain_"))
    #  a repository owned by another user: git refuses it, and says how to allow it
    foreign = made_up_repo("w1067foreign_")
    subprocess.run(["chown", "-R", "65534:65534", foreign], check=True)
    out["git_refused"] = log_in(foreign)

    class _Unreadable(dict):
        def items(self):
            raise RuntimeError("W1067 capture: the sessions' read made to fail inside the route")
    real = AV._sessions
    AV._sessions = _Unreadable()
    try:
        out["sessions_failed"] = kept(c.get("/api/v1/avatar/sessions"))
    finally:
        AV._sessions = real

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k, v in out.items():
    if isinstance(v, dict) and "status" in v:
        print(k, v["status"], json.dumps(v["body"])[:260])
    else:
        print(k, json.dumps(v)[:160])
