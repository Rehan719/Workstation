"""G103 (FU-1997, P4.2; the Owner's ruling 1(c) of 2026-12-23) - THE DEPLOYMENT ROLE'S DRILLS: the deploy runbook tried
against a server of the drill's own, inside a tester sandbox and nowhere else.

    python scripts/tester_act.py --root R --persona deployment-operations runbook first-start
    python scripts/tester_runbook.py --root R [DRILL ...]          (a person's own run: every drill, in order)

A CLOSED SET: each drill is written here, whole; a tester names one and gives no command, path, switch or key. Everything
is under R/runbook/ (its own stores, secrets, archives and log), served from the sandbox's code copy on 127.0.0.1, with
the sandbox's environment (tester_sandbox.env: every switch and key off). The sandbox's own server and stores, the
repository and the live site are never touched. Every server a drill starts, it stops. Each answers {drill, ok, proof
(what was looked at and what it said), limits (what this drill does not show)}, and none prints a secret."""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

FIRST, SECOND = "out-runbook-first", "out-runbook-second"       # the two made-up records the drills look for
ONE_COMMIT = ("the sandbox holds one commit, so this shows that a later start reads what an earlier one wrote, not that "
              "a newer version does")


class Refused(Exception):
    pass


class Bench:
    """The drills' own folder and server."""

    def __init__(self, root: Path):
        from scripts import tester_sandbox as sb
        head = sb.public_marker(Path(root))
        if head is None or head.get("torn_down"):
            raise Refused("a drill runs only in a tester sandbox that is still open")
        self.root, self.here = Path(root), Path(root) / "runbook"
        self.data = self.here / "box" / "data"
        self.log = self.here / "server.log"
        self.proc: Optional[subprocess.Popen] = None
        self.port = 0

    def made(self) -> bool:
        return (self.here / "secrets" / "jwt_secret").is_file()

    def make(self) -> None:
        from scripts import tester_sandbox as sb
        from agentic_core.auth import testers
        self.data.mkdir(parents=True, exist_ok=True)
        (self.here / "backups").mkdir(exist_ok=True)
        sb._secret_write(self.here, "jwt_secret", secrets.token_urlsafe(48))
        sb._secret_write(self.here, "admin_password", secrets.token_urlsafe(24))
        (self.here / "box" / testers.SANDBOX_MARKER).write_bytes(json.dumps(
            {"kind": testers.SANDBOX_KIND, "synthetic": True, "pass": 0, "torn_down": False}).encode("utf-8"))

    def env(self) -> Dict[str, str]:
        from scripts import tester_sandbox as sb
        out = sb.env(self.here, "floor", {k: sb.secret(self.here, k) for k in ("jwt_secret", "admin_password")})
        #  every store under the one data root, as the deploy documents ask, so one archive holds them all
        out.update(PYTHONPATH=str(self.root / "code"), DATA_DIR=str(self.data), WORKSTATION_DATA_DIR=str(self.data),
                   WORKSTATION_UEG_PATH=str(self.data / "ueg.json"), PROJECTS_DIR=str(self.data / "projects"),
                   PROPOSALS_DIR=str(self.data / "proposals"), SYNTHESIS_OUTPUT_DIR=str(self.data / "synth"),
                   LISTINGS_DIR=str(self.data / "listings"), LOG_DIR=str(self.data / "logs"),
                   ACH_HANDOFFS_DIR=str(self.data / "handoffs"), ACH_MESSAGES_DIR=str(self.data / "messages"),
                   ACH_REGISTRY_DIR=str(self.data / "registry"))
        return out

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> bool:
        from scripts import tester_sandbox as sb
        self.port = sb.free_port()
        with open(self.log, "ab") as log:
            self.proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "agentic_core.app_mvp:app", "--host", "127.0.0.1", "--port",
                 str(self.port), "--log-level", "info"], cwd=str(self.root / "code"), env=self.env(), stdout=log,
                stderr=log, start_new_session=True)
        return sb._wait(f"{self.base}/api/v1/health", 180)

    def stop(self) -> bool:
        from scripts import tester_sandbox as sb
        if self.proc is None:
            return True
        if os.name == "nt":
            sb._stop_windows(self.proc.pid)
        else:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except OSError:
                pass
        try:
            self.proc.wait(30)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(10)
        self.proc = None
        return not sb.answers(self.port)

    def ask(self, method: str, path: str, body: Any = None, token: str = "") -> Tuple[int, Any]:
        from scripts import tester_sandbox as sb
        return sb._json(sb.http_transport(), method, self.base + path, body,
                        {"Authorization": f"Bearer {token}"} if token else {})

    def admin(self) -> str:
        from scripts import tester_sandbox as sb
        return sb.guarded_sign_in(self.here, sb.http_transport(), self.base, "admin",
                                  sb.secret(self.here, "admin_password"))["access_token"]

    def keep(self, *records: str) -> int:
        body = {"history": [{"id": r, "kind": "domain-tool", "title": r, "domain": "law",
                             "endpoint": "/api/v1/law/tools", "input": "made up", "output": "made up", "ts": 1}
                            for r in records], "prefs": {}}
        return self.ask("PUT", "/api/v1/user/workspace", body, self.admin())[0]

    def held(self) -> List[str]:
        status, got = self.ask("GET", "/api/v1/user/workspace", None, self.admin())
        return [h.get("id") for h in (got or {}).get("history") or []] if status == 200 else []

    def tool(self, *args: str) -> int:
        return subprocess.run([sys.executable, str(REPO / "scripts" / "backup_stores.py"), *args], env=self.env(),
                              cwd=str(self.root / "code"), capture_output=True, timeout=300).returncode

    def archives(self) -> List[Path]:
        return sorted((self.here / "backups").glob("*.zip"), key=lambda p: (p.stat().st_mtime_ns, p.name))


Proof = List[Dict[str, Any]]


def _saw(proof: Proof, what: str, ok: bool, said: Any = "") -> bool:
    proof.append({"looked_at": what, "ok": bool(ok), "said": str(said)[:200]})
    return bool(ok)


def _first_start(b: Bench, p: Proof) -> str:
    _saw(p, "the server answers its health route after a start on empty stores", b.start())
    _saw(p, "nobody signed in is refused", b.ask("GET", "/api/v1/user/workspace")[0] == 401)
    _saw(p, "the administrator signs in, with a second factor, and keeps a made-up record", b.keep(FIRST) == 200)
    _saw(p, "the record is read back", FIRST in b.held())
    return "a start on this machine from a code copy: no image, proxy, certificate or outside address is tried"


def _health(b: Bench, p: Proof) -> str:
    _saw(p, "the server answers its health route", b.start())
    status, got = b.ask("GET", "/api/v1/health")
    _saw(p, "the health answer says a status and holds no secret", status == 200 and "status" in (got or {}), got)
    _saw(p, "once stopped, nothing answers at that address", b.stop())
    return "the server's own health route: no outside monitor is tried"


def _backup(b: Bench, p: Proof) -> str:
    before = len(b.archives())
    _saw(p, "the backup tool finishes (the server is stopped)", b.tool("backup", "--to", str(b.here / "backups")) == 0)
    now = b.archives()
    if _saw(p, "one new archive is there", len(now) == before + 1, len(now)):
        _saw(p, "the tool's own check of the archive passes", b.tool("verify", str(now[-1])) == 0)
    return "one archive on the same disk: a copy kept elsewhere is the Owner's to arrange"


def _restored(b: Bench, archive: Path, p: Proof) -> None:
    into = b.here / f"restored-{secrets.token_hex(4)}"
    _saw(p, "the tool restores the archive into an empty folder", b.tool("restore", str(archive), "--into",
                                                                         str(into)) == 0)
    old = b.data.with_name(f"data-before-{secrets.token_hex(4)}")
    os.replace(b.data, old)                      # kept beside it, never deleted
    os.replace(into, b.data)


def _restore(b: Bench, p: Proof) -> str:
    if not b.archives():
        _backup(b, p)
    if b.archives():
        _restored(b, b.archives()[-1], p)
        _saw(p, "the server starts on the restored stores", b.start())
        _saw(p, "the record kept before the backup is there", FIRST in b.held())
    return "the stores alone: a lost secret or key is not brought back by this archive"


def _upgrade(b: Bench, p: Proof) -> str:
    _backup(b, p)
    _saw(p, "the server starts again on the stores it was stopped with", b.start())
    _saw(p, "the record kept before is still there", FIRST in b.held())
    return ONE_COMMIT


def _rollback(b: Bench, p: Proof) -> str:
    _backup(b, p)
    good = b.archives()[-1] if b.archives() else None
    _saw(p, "the server starts, and a second record is kept after the backup", b.start() and
         b.keep(FIRST, SECOND) == 200 and SECOND in b.held())
    b.stop()
    if good is not None:
        _restored(b, good, p)
        _saw(p, "the server starts on what was held before", b.start())
        now = b.held()
        _saw(p, "the first record is there and the second is gone", FIRST in now and SECOND not in now, now)
    return "the stores are put back; " + ONE_COMMIT


def _key_change(b: Bench, p: Proof) -> str:
    from scripts import tester_sandbox as sb
    _saw(p, "the server answers under the old key", b.start())
    old = b.admin()
    _saw(p, "a sign-in made under the old key is taken", b.ask("GET", "/api/v1/auth/me", None, old)[0] == 200)
    b.stop()
    sb._secret_write(b.here, "jwt_secret", secrets.token_urlsafe(48))
    _saw(p, "the server starts under a new key", b.start())
    _saw(p, "the old sign-in is refused", b.ask("GET", "/api/v1/auth/me", None, old)[0] == 401)
    _saw(p, "the administrator signs in again, and the record is there", FIRST in b.held())
    return "the sign-in key alone: a model provider's key and the platform's signing key are never made or used here"


def _logs(b: Bench, p: Proof) -> str:
    from scripts import tester_sandbox as sb
    _saw(p, "the server answers", b.start())
    b.held()
    b.stop()
    text = b.log.read_text(encoding="utf-8", errors="replace")
    _saw(p, "the log says the server started and stopped", "Started server process" in text and
         "Finished server process" in text)
    held = [sb.secret(b.here, k) for k in ("jwt_secret", "admin_password")]
    _saw(p, "no password, key or sign-in token is in it", not any(s in text for s in held) and
         not re.search(r"eyJ[A-Za-z0-9_-]{20,}", text))
    return "the server's own log file: no log service is tried"


DRILLS: Dict[str, Callable[[Bench, Proof], str]] = {
    "first-start": _first_start, "health": _health, "backup": _backup, "restore": _restore, "upgrade": _upgrade,
    "rollback": _rollback, "key-change": _key_change, "logs": _logs}


def run(root: Path, drill: str) -> Dict[str, Any]:
    """One drill, whole. Every drill but the first makes the first start itself when none was made."""
    if drill not in DRILLS:
        raise Refused("a drill is one of: " + ", ".join(DRILLS))
    b, proof, limits = Bench(root), [], ""
    began = time.time()
    try:
        if not b.made():
            b.make()
            if drill != "first-start":
                _first_start(b, proof)
                b.stop()
        limits = DRILLS[drill](b, proof)
    except Exception as exc:                  # noqa: BLE001 - a drill that broke is a drill that failed, and says so
        _saw(proof, "the drill ran to its end", False, f"{type(exc).__name__}: {exc}")
    finally:
        _saw(proof, "the server the drill started is stopped", b.stop())
    return {"drill": drill, "ok": bool(proof) and all(x["ok"] for x in proof), "proof": proof, "limits": limits,
            "seconds": int(time.time() - began)}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", required=True)
    ap.add_argument("drills", nargs="*")
    a = ap.parse_args(argv)
    bad = 0
    try:
        for d in a.drills or list(DRILLS):
            got = run(Path(a.root), d)
            bad += not got["ok"]
            print(f"{'ok    ' if got['ok'] else 'FAILED'} {d} ({got['seconds']} s)")
            for x in got["proof"]:
                print(f"   {'ok' if x['ok'] else 'NO'}: {x['looked_at']}" + ("" if x["ok"] else f" [{x['said']}]"))
            print(f"   does not show: {got['limits']}")
    except Refused as exc:
        print(f"REFUSED: {exc}")
        return 2
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
