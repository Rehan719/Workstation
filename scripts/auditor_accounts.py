"""G120c (P18.13) - THE AUDITORS' OWN ACCOUNTS, INSIDE ONE SANDBOX AND NOWHERE ELSE.

The audit measures the product as it ships, with sign-in on (scripts/tester_sandbox.py serves it so, and no switch is
changed here). An auditor therefore needs accounts. `open_accounts` makes throwaway ones in the sandbox's own store, one per
role a slice needs, with passwords made at that moment; `Door` is how an auditor uses them.

THE DOOR is one loopback address per account, each passing a request on to the sandbox's server and adding that account's
sign-in, which it renews. So an auditor holds no token and sends none: it picks who it is by the address it calls. One
more address adds nothing, for what a person who is not signed in meets. The guard allows these addresses because the
launch's record lists them, never because a name or a value looks right (scripts/auditor_guard.py). An auditor may also sign
in by hand through the door; the door keeps the digest of each token the sandbox gave, and the guard lets a request carry
only a token on that list. Any other credential is refused.

`close_accounts` stops the door and the server, seals the sandbox and removes the passwords. A sign-in of these accounts is
then good for nothing: its server is gone, and no other server holds the account or the signing secret.

    python scripts/auditor_accounts.py door ROOT PORT DIR       # run by scripts/audit_auditors.py prepare, in the background
A reader of a calibration's alarms (G210) is no auditor of a launch, and needs the same accounts in a sandbox of their own:
    python scripts/auditor_accounts.py open ROOT DIR            # of a sandbox that is served and holds no plant; DIR is new
    python scripts/auditor_accounts.py close ROOT DIR           # the door shut, the server stopped, sealed, the passwords removed
Everything here is on 127.0.0.1, and every account is made up.
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import tester_sandbox as sb  # noqa: E402

HELD = "auditor_accounts.json"                              # in the sandbox's secrets folder, mode 600
NOBODY = "nobody"
ROLES = {
    "person": "an ordinary signed-in person who owns nothing",
    "owner": "an ordinary person who owns the entity named here",
    "other": "another ordinary person, with an entity of their own and nothing to do with the owner (for testing isolation)",
    "administrator": "the platform's administrator",
    "review": "a review account: it is shown what is built and still held from the public",
    "child": "a made-up child's account, whose guardian is the review account",
}
#  the slices that cover children: only a launch that holds one is given the child's account
CHILD_SLICES = ("quran-children-and-scholar",)

#  run in the sandbox's own code copy and store. An ordinary account cannot be made through the product yet (its core is held
#  from the public), so it is written as the register route writes it; the review pair is made by the platform's own maker
_MAKER = """
import json, sys, time, uuid
from agentic_core.auth import account_origin, core, review_accounts as ra
asks = json.load(sys.stdin)
with core._users_mutation():
    users = core._load_users_strict()
    for a in asks:
        if a["role"] in ("person", "owner", "other"):
            users[a["name"]] = {"user_id": str(uuid.uuid4()), "username": a["name"], "hashed_password": core._pwd_ctx.hash(a["password"]),
                                "role": "user", "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "api_keys": []}
            #  the record that route leaves too (G146): sealed with this throwaway sandbox's own secret, it stands for an
            #  account made once the core's gate is clear, and opens nothing outside this sandbox
            account_origin.stamp(users[a["name"]], "register", gate_asked=True)
    core._save_users(users)
for a in asks:
    if a["role"] in ("review", "child"):
        child = a["role"] == "child"
        acct, why = ra.make(a["name"], mode="child" if child else "adult", guardian=a.get("guardian"),
                            hashed=None if child else core._pwd_ctx.hash(a["password"]))
        if why:
            sys.exit("REFUSED: " + why)
print("made")
"""


def roles_for(slices: List[str]) -> List[str]:
    return [r for r in ROLES if r != "child" or set(slices) & set(CHILD_SLICES)]


def account_digest(a: Dict[str, Any]) -> str:
    """What a record keeps of an account: never its name or password."""
    return hashlib.sha256(json.dumps([a["role"], a["name"], a.get("password") or ""]).encode()).hexdigest()


def _maker(root: Path, asks: List[Dict[str, Any]]) -> None:
    head = sb.marker(root) or {}
    done = subprocess.run([sys.executable, "-c", _MAKER], cwd=str(Path(root) / "code"), text=True, timeout=300,
                          input=json.dumps(asks), capture_output=True,
                          env=sb.env(root, head.get("configuration") or "floor", sb.secrets_of(root)))
    if done.returncode != 0:
        raise ValueError("the auditors' accounts were not made: " + ((done.stderr or "").strip().splitlines() or ["?"])[-1][:200])


def open_accounts(root: Path, base: str, slices: List[str], transport: Optional[Callable] = None) -> List[Dict[str, Any]]:
    """The accounts made in this sandbox and signed in once: [{role, name, password, entity}]. The passwords are kept in the
    sandbox's secrets folder until the launch is closed."""
    if not sb.loopback_url(base):
        raise ValueError("a sandbox's server is on the loopback address only")
    transport = transport or sb.http_transport()
    mark = secrets.token_hex(3)
    held = [{"role": r, "name": f"auditor-{r}-{mark}", "password": None if r == "child" else secrets.token_urlsafe(18)}
            for r in roles_for(slices) if r != "administrator"]
    guardian = next((a["name"] for a in held if a["role"] == "review"), None)
    for a in held:
        if a["role"] == "child":
            a["guardian"] = guardian
    _maker(root, held)
    held.append({"role": "administrator", "name": "admin", "password": sb.secret(root, "admin_password")})
    for a in held:
        if a["role"] not in ("owner", "other"):
            continue
        h = {"Authorization": f"Bearer {sign_in(root, transport, base, held, a['role'])}"}
        status, got = sb._json(transport, "POST", f"{base}/api/v1/genesis/establish", {
            "problem": f"A made-up enterprise of the {a['role']}'s own", "ship_output": False, "name": f"The {a['role']}'s made-up enterprise"}, h)
        if status != 200 or not isinstance(got, dict) or not got.get("vsb_id"):
            raise ValueError(f"the {a['role']}'s entity was not made (HTTP {status}): {str(got)[:200]}")
        a["entity"] = got["vsb_id"]
    sb._secret_write(root, HELD, json.dumps(held))
    return held


def sign_in(root: Path, transport: Callable, base: str, held: List[Dict[str, Any]], role: str) -> str:
    """An access token for the account of this role: by password, the administrator's second factor too, the child's by its
    guardian handing the device over."""
    a = next(x for x in held if x["role"] == role)
    if role == "child":
        g = sign_in(root, transport, base, held, "review")
        status, got = sb._json(transport, "POST", f"{base}/api/v1/child-mode/guardian/{a['name']}/hand-over", {},
                               {"Authorization": f"Bearer {g}"})
        if status != 200 or not isinstance(got, dict) or not got.get("access_token"):
            raise ValueError(f"the child's account could not be handed the device (HTTP {status})")
        return got["access_token"]
    return sb.guarded_sign_in(root, transport, base, a["name"], a["password"])["access_token"]


def _expiry(token: str) -> float:
    try:
        body = token.split(".")[1]
        return float(json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))["exp"])
    except (IndexError, KeyError, TypeError, ValueError):
        return 0.0


# ── the door ────────────────────────────────────────────────────────────────────────────────────────────────────────
_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers", "transfer-encoding", "upgrade", "host",
        "content-length"}


ANSWERED = "answered.txt"                                   # one byte for each request the sandbox itself answered through the door


class Door:
    """One loopback address per account, each passing requests on to 127.0.0.1:PORT as that account."""

    def __init__(self, port: int, tokens: Path, renew: Callable[[str], str], roles: List[str]):
        self.port, self.tokens, self.renew = port, Path(tokens), renew
        self.now: Dict[str, str] = {}
        self.locks = {r: threading.Lock() for r in roles}
        self.write = threading.Lock()
        self.tokens.touch(mode=0o644)
        self.answered = self.tokens.with_name(ANSWERED)
        self.answered.touch(mode=0o644)
        self.servers = {r: self._open(None if r == NOBODY else r) for r in [NOBODY, *roles]}
        self.ports = {r: s.server_address[1] for r, s in self.servers.items()}

    def given(self, token: Any) -> None:
        """The digest of a token this sandbox gave, on the list the guard reads."""
        if isinstance(token, str) and token:
            with self.write, open(self.tokens, "ab") as fh:
                fh.write((hashlib.sha256(token.encode()).hexdigest() + "\n").encode())

    def count(self) -> None:
        """G203: the count no auditor's own words can make. One not written leaves it short, which refuses the run; the answer is
        still passed on, for the sandbox gave it."""
        try:
            with self.write, open(self.answered, "ab") as fh:
                fh.write(b".")
        except OSError:
            pass

    def token(self, role: str) -> str:
        with self.locks[role]:
            if _expiry(self.now.get(role, "")) < time.time() + 120:
                self.now[role] = self.renew(role)
            return self.now[role]

    def drop(self, role: str, token: str) -> None:
        with self.locks[role]:
            if self.now.get(role) == token:
                self.now.pop(role)

    def _open(self, role: Optional[str]) -> ThreadingHTTPServer:
        door = self

        class Pass(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _pass(self):
                if self.headers.get("Transfer-Encoding"):
                    return self._say(501, "The door takes a body of a stated length only.")
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                headers = {k: v for k, v in self.headers.items() if k.lower() not in _HOP}
                own = role and "authorization" not in {k.lower() for k in headers}
                try:
                    for again in (True, False):
                        token = door.token(role) if own else None
                        status, said, raw = door._send(self.command, self.path, {
                            **headers, **({"Authorization": f"Bearer {token}"} if token else {})}, body)
                        if not (own and again and status == 401):
                            break
                        door.drop(role, token)              # a password changed or a sitting ended: signed in again, once
                    door.count()
                except (OSError, ValueError, sb.Refused) as why:
                    return self._say(502, f"The sandbox could not be asked ({type(why).__name__}: {why}).")
                if "/auth/" in self.path or "/child-mode/" in self.path:
                    try:
                        door.given(json.loads(raw).get("access_token"))
                    except (ValueError, AttributeError):
                        pass
                self.send_response_only(status)
                for k, v in said:
                    if k.lower() not in _HOP:
                        self.send_header(k, v)
                self._end(raw)

            def _say(self, status, text):
                self.send_response_only(status)
                self.send_header("Content-Type", "application/json")
                self._end(json.dumps({"the_door": text}).encode())

            def _end(self, raw):
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(raw)

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _pass

            def log_message(self, *_a):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Pass)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server

    def _send(self, method, path, headers, body):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
        try:
            c.request(method, path if path.startswith("/") else "/", body=body or None, headers=headers)
            r = c.getresponse()
            return r.status, r.getheaders(), r.read()
        finally:
            c.close()

    def close(self) -> None:
        for s in self.servers.values():
            s.shutdown()
            s.server_close()


def open_door(root: Path, port: int, into: Path) -> Dict[int, str]:
    """The door as a process of its own, for as long as the launch is open: {port: role}."""
    said = Path(into) / "door.json"
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "door", str(root), str(port), str(into)],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    end = time.time() + 60
    while time.time() < end:
        try:
            return {int(p): r for p, r in json.loads(said.read_text(encoding="utf-8"))["ports"].items()}
        except (OSError, ValueError):
            time.sleep(0.2)
    raise ValueError("the door to the auditors' accounts did not open within 60 seconds")


def runs(pid: Any, *words: Any) -> bool:
    """Whether the process with this number was started with each of these words (G207: after a reboot the number is another's). One that
    cannot be looked at is not it: nothing is stopped then, and close says what still answers."""
    try:
        if sys.platform.startswith("linux"):
            said = Path(f"/proc/{int(pid)}/cmdline").read_bytes().replace(b"\0", b"\n").decode("utf-8", "replace")
        else:
            said = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"]
                                  if os.name == "nt" else ["ps", "-ww", "-o", "args=", "-p", str(int(pid))],
                                  capture_output=True, text=True, timeout=60).stdout
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return False
    return all(re.search(rf'(?:^|[\s"]){re.escape(str(w))}(?:$|[\s"])', said) for w in words)


def forget(root: Path) -> None:
    """The sandbox's passwords removed."""
    for name in (HELD, "admin_password", "jwt_secret", "factors.json"):
        (Path(root) / "secrets" / name).unlink(missing_ok=True)


def close_accounts(root: Path, into: Path) -> None:
    """The door shut, the server stopped, the sandbox sealed and the passwords removed, these also when its header cannot be read. The
    sandbox's records are kept."""
    try:
        pid = json.loads((Path(into) / "door.json").read_text(encoding="utf-8"))["pid"]
        if runs(pid, "door", Path(into).resolve()):
            os.kill(int(pid), signal.SIGTERM)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    head = sb.marker(root) or {}
    serving = head.get("serving") or {}
    own = {"pid": ("agentic_core.app_mvp:app", serving.get("port")), "standin_pid": ("--root", root)}
    others = [k for k, words in own.items() if serving.get(k) and not runs(serving[k], *words)]
    try:
        if others:                                           # seal stops every process the header names
            sb.write_marker(root, {**head, "serving": {k: v for k, v in serving.items() if k not in others}})
        sb.seal(root)
    finally:
        forget(root)


def still_open(root: Path, ports: List[int]) -> bool:
    """Whether an account of the launch could still be used: an address answers, or a password is still kept."""
    return any(sb.answers(int(p)) for p in ports) or any(
        (Path(root) / "secrets" / n).exists() for n in (HELD, "admin_password", "jwt_secret"))


READERS = "reader.json"                                      # in a reader's folder: the sandbox it was opened for, and none of a launch's


def open_for_a_reader(root: Path, into: Path) -> List[str]:
    """G210 - every made-up account of a served sandbox that holds no plant, each at an address of its own: the lines a reader is given,
    with no password in them. ValueError when they cannot be; a sandbox that was touched is closed then."""
    root, into = Path(root).resolve(), Path(into).resolve()
    head = sb.marker(root) or {}
    port = (head.get("serving") or {}).get("port")
    if not head or head.get("torn_down") or not port or not sb.answers(int(port)):
        raise ValueError("ROOT is not a sandbox that is being served (python scripts/audit_auditors.py serve ROOT)")
    if (sb.header_dir(root) / "kit_plants.json").exists():
        raise ValueError("ROOT was made with a kit's plants, and a reader looks at the system as it is: make it without --kit")
    if (root / "secrets" / HELD).exists():
        raise ValueError("ROOT has its accounts already, a launch's or another reader's, and nothing was touched: make a sandbox for this reader")
    if into.exists() or any(a == b or a in b.parents for a in (root, ROOT, sb.header_dir(root)) for b in (into,)):
        raise ValueError("DIR is a new folder outside the sandbox and the repository")
    into.mkdir(parents=True)
    (into / READERS).write_text(json.dumps({"root": str(root)}), encoding="utf-8")
    try:
        held = open_accounts(root, f"http://127.0.0.1:{port}", list(CHILD_SLICES))
        at = {role: p for p, role in open_door(root, int(port), into).items()}
    except (OSError, ValueError, sb.Refused, subprocess.SubprocessError) as why:
        close_accounts(root, into)
        raise ValueError(f"no account was opened, and the sandbox is closed: make another ({why})") from None
    return [f"{NOBODY} at http://127.0.0.1:{at[NOBODY]}: what a person who is not signed in meets"] + [
        f"{a['role']} at http://127.0.0.1:{at[a['role']]}: {ROLES[a['role']]}; account {a['name']}" + (
            f", entity {a['entity']}" if a.get("entity") else "") for a in held]


def close_for_a_reader(root: Path, into: Path) -> None:
    """What `open` opened is closed, and looked at: ValueError while anything of it still answers. Nothing else is: DIR says which
    sandbox it was opened for, so neither a launch's sandbox nor its door can be closed by a wrong path."""
    root, into = Path(root).resolve(), Path(into).resolve()
    try:
        ours = json.loads((into / READERS).read_text(encoding="utf-8"))["root"]
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError("DIR is not a folder that open made, and nothing was closed") from None
    if ours != str(root):
        raise ValueError("DIR was opened for another sandbox than ROOT, and nothing was closed")
    port = ((sb.marker(root) or {}).get("serving") or {}).get("port")
    try:
        ports = [int(p) for p in json.loads((into / "door.json").read_text(encoding="utf-8"))["ports"]]
    except (OSError, ValueError, KeyError, TypeError):
        ports = []                                           # open was broken off before its door was made: the rest is closed all the same
    close_accounts(root, into)
    for _ in range(40):
        if not still_open(root, [*ports, *([port] if port else [])]):
            return
        time.sleep(0.5)
    raise ValueError("not closed: an address or the sandbox's server still answers; close it again")


def main(argv: List[str]) -> int:
    if len(argv) == 3 and argv[0] in ("open", "close"):
        try:
            if argv[0] == "open":
                print("\n".join(open_for_a_reader(Path(argv[1]), Path(argv[2]))))
            else:
                close_for_a_reader(Path(argv[1]), Path(argv[2]))
                print("closed: the accounts' door is shut, the server stopped, the sandbox sealed and the passwords removed")
            return 0
        except (OSError, ValueError, sb.Refused) as why:
            print(f"REFUSED: {why}", file=sys.stderr)
            return 2
    if len(argv) != 4 or argv[0] != "door":
        print(__doc__)
        return 2
    root, port, into = Path(argv[1]), int(argv[2]), Path(argv[3])
    held = json.loads(sb.secret(root, HELD))
    transport, base = sb.http_transport(), f"http://127.0.0.1:{port}"
    door = Door(port, into / "tokens.txt", lambda role: sign_in(root, transport, base, held, role), [a["role"] for a in held])
    said = into / "door.json"
    tmp = into / "door.json.new"
    tmp.write_bytes(json.dumps({"pid": os.getpid(), "ports": {p: r for r, p in door.ports.items()}}).encode())
    os.replace(tmp, said)
    signal.signal(signal.SIGTERM, lambda *_a: sys.exit(0))
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
