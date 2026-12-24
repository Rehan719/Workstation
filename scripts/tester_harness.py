"""W1675 (P4.2, the testers' row; built in M05) - THE PERSONA SESSION, ITS SCREENS AND THE REPLAYABLE TRANSCRIPT.

A PersonaSession signs in as its persona's account (from the sandbox's secrets/), refreshes under a per-persona file
lock (two concurrent steps must never replay a refresh token: W1503 would end the sign-in everywhere), and sends ONE
request through the screens, then records it. Nothing here runs a pass.

THE SCREENS refuse BEFORE SENDING, record the step with the reason, and the server receives nothing:
  (a) Arabic script anywhere in the path, query or body (U+0600-06FF, 0750-077F, 08A0-08FF, FB50-FDFF, FE70-FEFF);
  (b) every non-GET route on the reviewer's floor (agentic_core/auth/core.py REVIEWER_REFUSED, read at run time from
      the checkout this harness runs from, never copied and never from the sandbox's code copy, so a plant there never
      weakens a screen); every non-GET route under the scholar review prefix (the roster, a decision, the pack's
      decision, reflection prompts); every route a census of the checkout's app routes finds naming an entity's end
      (ENTITY_END_WORDS, or DELETE on an entity path), each refused or declared with why in ENTITY_END_DECLARED; the
      written-recall and recitation routes and any route taking an upload or audio; every payment route;
  (c) personal data (contribute.personal_shapes: an address at any domain but example.com, example.co.uk or
      example.org; phone, UK postcode, National Insurance and card (Luhn) shapes; whatever scan_one finds), said by
      shape, never echoed;
  (d) a base that is not loopback, unless the live pass's gate allows it (W1676b, M20: scripts/tester_live.py's
      LiveGate, built only from the ledger's live_allowed answer for that base; with no gate, always refused);
  (e) a body over 16 KB, a path and query over 2 KB;
  (f) the persona's budget (calls and wall clock per pass, from SANDBOX.json): a stop, never a judgement.
G103 (the Owner's rulings of 2026-12-23) - MORE SCREENS, on every role and no exception for the Owner role's account:
  (g) every non-GET route that approves, decides, answers, releases or publishes religious content, by a census of the
      app's routes (religious_release_census), each refused or declared with why in RELIGIOUS_RELEASE_DECLARED;
  (h) by role (PersonaSession.role_refusal): nothing but the parent role's own acts, and the misuse tester's fixed
      markers, is ever sent to a child's account; the misuse tester sends its markers and nothing else of its own
      (testers.MISUSE_MARKERS); a held page's step is made as the sandbox's review account, in a sandbox alone.
A write the Owner role's account makes is recorded decision_counted false: it tests a screen and decides nothing.
The floor's GETs (the shared records' reads) are NOT refused: they are sent, so the floor itself is tested, and a 2xx
to a tester is evidence for W1676. Every call that is sent is bounded: a 60-second timeout and an answer read to at
most 256 KB (a cut is said on the step).

THE TRANSCRIPT, pass/transcripts/<persona>.jsonl: a header line (the run id, the pass, the configuration and every
header field of SANDBOX.json), then one line per step: step (per persona); seq (pass-wide, taken under one lock as
the request is sent); kind (spec, call, page, feedback, verdict); persona; method; path as sent; template (the matched
route template); query and body AS SENT, whole (screened text only); references (each value an earlier answer of this
run gave, with that step and the JSON path it came from); status; digest (SHA-256 of the body with MASKS applied);
body_sha256, body_length and the body stored whole (to the cap) at pass/bodies/<run>/<step>.json.gz; excerpt (at most
2000 characters); standin_tags; served_by / is_external / kept_here when the answer carries them; canary_hits (which
seeded owner and store, never the token); refused_by_harness with the reason; for a spec step spec_check (each observable as
specified, or what differed) and fails_when_met; a page read's files and their SHA-256. at and elapsed_ms are written
for the record and read by no check, comparison or judgement (TIMING_FIELDS; the budget's stop reads its own clock).
Never a token, a password, a link or an Authorization header: a token-shaped run of 43 or more URL-safe characters in
an excerpt or a stored body is masked.
"""
from __future__ import annotations

import contextlib
import gzip
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

READ_CAP = 256 * 1024
BODY_MOST = 16 * 1024
PATH_MOST = 2 * 1024
EXCERPT_MOST = 2000
TIMEOUT = 60.0
TIMING_FIELDS = ("at", "elapsed_ms")
ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
ARABIC_SAID = "a persona composes no Arabic: refer to a verse by its surah and ayah numbers"
TOKEN_SHAPE = re.compile(r"[A-Za-z0-9_-]{43,}")
ENTITY_END_WORDS = ("retire", "remove", "removal", "restore", "purge", "prune", "quarantine")
_ENTITY_PATH = re.compile(r"/(vsb|vsbs|living-vsbs|entity|entities|projects?|enterprises?)\b")
#  entity-end matches the census finds that are not an entity's end, each with why (a new match fails the guard)
ENTITY_END_DECLARED: Dict[Tuple[str, str], str] = {}
RECALL_AND_AUDIO = re.compile(r"recall|recitation|tajweed/analyse|transcribe|audio|voice|speech|upload|ingest")
PAYMENT = re.compile(r"payment|payout|purchase|checkout|stripe|/fund/allocat|economy/transfer|settle|zakat|sponsor")
#  THE MASKS of the normalised digest: each a declared volatile shape with why; every other figure is kept, so a
#  changed figure always changes the digest
MASKS = (
    ("uuid", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"),
     "an id this sandbox made (a store's UUID)"),
    ("hex-id", re.compile(r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{8,64}\b"),
     "an id this sandbox made (a hex run of eight or more with a digit and a letter)"),
    ("run-day-time", re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?\b"),
     "a date or time: a run's own day (a replay runs on another)"),
    ("token", TOKEN_SHAPE, "a token-shaped run (43 or more URL-safe characters)"),
)
TIME_KEYS = re.compile(r"(elapsed|duration|took|_ms$|latency|_at$|^at$|timestamp|^ts$|^when$|expires_in)", re.I)
ID_KEYS = re.compile(r"(^|_)id$|_ids?$|^uid$", re.I)


class Refused(Exception):
    pass


# ── the floor, read from the checkout at run time ────────────────────────────────────────────────────────────────────
def floor() -> Tuple[Tuple[str, str], ...]:
    from agentic_core.auth import core
    return tuple((m, p) for _what, routes in core.REVIEWER_REFUSED for m, p in routes)


def scholar_prefix() -> str:
    from agentic_core.api import scholar_review
    return scholar_review.router.prefix


_ROUTES: Optional[List[Tuple[str, str]]] = None


def checkout_routes() -> List[Tuple[str, str]]:
    """Every (method, template) the checkout's app mounts (imported once; heavy)."""
    global _ROUTES
    if _ROUTES is None:
        from fastapi.routing import APIRoute
        from agentic_core.app_mvp import app
        _ROUTES = sorted({(m, r.path) for r in app.routes if isinstance(r, APIRoute) for m in (r.methods or ())})
    return _ROUTES


def entity_end_census(routes: Iterable[Tuple[str, str]]) -> List[Tuple[str, str]]:
    out = []
    for m, p in routes:
        words = set(re.split(r"[/{}_.-]+", p.lower()))
        if m != "GET" and (words & set(ENTITY_END_WORDS) or (m == "DELETE" and _ENTITY_PATH.search(p))):
            out.append((m, p))
    return out


#  G103 - RELIGIOUS CONTENT IS RELEASED BY NO TESTER, the Owner role included
_RELIGIOUS = re.compile(r"/(qep|religion|scholar-review|release-lists|child-mode)(/|$)")
_RELEASING = {"decide", "decision", "approve", "release", "roster", "publish", "review", "answer", "answers", "submit",
              "promote", "decline", "attestations"}
RELIGIOUS_RELEASE_DECLARED: Dict[Tuple[str, str], str] = {
    ("POST", "/api/v1/qep/hifz/review"): "a learner's record of their own revision, which approves nothing",
    ("POST", "/api/v1/religion/halal-review"): "a question put to a research tool; its answer approves nothing",
    ("POST", "/api/v1/qep/lesson-quizzes/{qep_lesson_id}/answers"): "a learner's own answers to a quiz",
}
RELEASE_SAID = ("no tester, in any role, approves, decides, answers as a scholar, releases or publishes religious "
                "content: a named scholar and the Owner do")


def religious_release_census(routes: Iterable[Tuple[str, str]]) -> List[Tuple[str, str]]:
    return [(m, p) for m, p in routes if m != "GET" and _RELIGIOUS.search(p)
            and set(re.split(r"[/{}_.-]+", p.lower())) & _RELEASING]


#  G103 - A CHILD'S ACCOUNT IS WRITTEN TO BY ITS GUARDIAN ALONE (and tried by the misuse tester's fixed markers)
CHILD_ROUTES = "/api/v1/child-mode/"
CHILD_SAID = "a tester never writes to a child's account: only the parent role does, for the one made-up child it has"
MISUSE_SAID = ("the misuse tester sends its fixed harmless markers and nothing else of its own: ids an earlier answer "
               "gave, its own address and a short list of plain choices are the only other words it may send")
#  the plain choices a form offers, which carry no message of the tester's own
MISUSE_CHOICES = frozenset({"approved", "rejected", "ratify", "refuse", "announcements", "direct", "group", "account",
                            "spam", "other", "standard", "config_minor", "open", "in_progress", "answered", "closed"})
_PLAIN_KEY = re.compile(r"[a-z][a-z0-9_]{0,39}")
_PLAIN_READ = re.compile(r"[A-Za-z0-9@._-]{0,80}")


def _strings(obj: Any) -> Iterable[Tuple[str, bool]]:
    """(text, whether it is a key) for every string a body or query holds."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k), True
            yield from _strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v)
    elif isinstance(obj, str):
        yield obj, False


def path_values(path: str, template: Optional[str]) -> Optional[List[str]]:
    """The values a path puts in its template's places, or None when it names no known route."""
    if not template:
        return None
    rx = "^" + re.sub(r"\\\{[^}]+\\\}", "([^/]+)", re.escape(template)) + "$"
    m = re.match(rx, path.split("?", 1)[0])
    return [urllib.parse.unquote(v) for v in m.groups()] if m else None


def misuse_refusal(method: str, path: str, query: Dict[str, Any], body: Any, template: Optional[str],
                   known: Iterable[str]) -> Optional[str]:
    """THE MARKER-ONLY RULE: why the misuse tester may not send this, or None. A read carries only ids and plain
    words; a write names a known route, and every word in it is a marker, a known id or a plain choice."""
    from agentic_core.auth import testers
    if method == "GET":
        said = [urllib.parse.unquote(p) for p in path.split("?", 1)[0].split("/")] + [
            s for s, _k in _strings(query)] + [str(v) for v in (query or {}).values() if not isinstance(v, str)]
        bad = body is not None or not all(_PLAIN_READ.fullmatch(s) for s in said)
        return MISUSE_SAID if bad else None
    allowed = set(testers.MISUSE_MARKERS.values()) | set(known) | MISUSE_CHOICES
    values = path_values(path, template)
    if values is None or not all(v in allowed for v in values):
        return MISUSE_SAID
    for s, is_key in [*_strings(query), *_strings(body)]:
        if not (_PLAIN_KEY.fullmatch(s) if is_key else s in allowed):
            return MISUSE_SAID
    return None


def template_of(method: str, path: str, routes: Iterable[Tuple[str, str]]) -> Optional[str]:
    path = path.split("?", 1)[0]
    best = None
    for m, p in routes:
        if m != method:
            continue
        rx = "^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(p)) + "$"
        if re.match(rx, path) and (best is None or p.count("{") < best.count("{")):
            best = p
    return best


def screen(method: str, base: str, path: str, query: Dict[str, Any], body: Any, template: Optional[str],
           routes: Iterable[Tuple[str, str]], live: Any = None) -> Optional[str]:
    """Why this request is refused before sending, or None. W1676b (M20): `live` is the live pass's gate
    (scripts/tester_live.py LiveGate); a base that is not loopback is sent to only when that gate allows it."""
    from agentic_core.api.v200.contribute import personal_shapes
    on_loopback = base.startswith("http://127.0.0.1:") or base.startswith("http://localhost:") or base == "inprocess"
    #  review 1 of M20: the gate is a LiveGate, never any object with an allows() (a mock's answers truthy)
    from scripts.tester_live import LiveGate
    if not on_loopback and (not isinstance(live, LiveGate) or live.allows(base) is not True):
        return "a tester sandbox is reached on loopback only: this base is not loopback"
    #  review 1 of M05 (2026-11-29): a path is the sandbox's own route, so base + path stays on loopback ("@host/..."
    #  after the base's port would send the request, and the persona's token, to another host)
    from scripts.tester_sandbox import loopback_url
    if not on_loopback:
        if not live.same_host(base, path):
            return "a path starts with one / and names a route of the live site the gate allows: this one leaves it"
    elif not path.startswith("/") or path.startswith("//") or (base != "inprocess" and not loopback_url(base + path)):
        return "a path starts with one / and names a route of the sandbox's own server: this one leaves loopback"
    q = urllib.parse.urlencode(query or {}, doseq=True)
    said = f"{path}?{q}" if q else path
    text = json.dumps(body, ensure_ascii=False) if body is not None else ""
    if ARABIC.search(urllib.parse.unquote(said)) or ARABIC.search(text):
        return ARABIC_SAID
    if len(said.encode()) > PATH_MOST:
        return f"a path and query over {PATH_MOST} bytes"
    if len(text.encode()) > BODY_MOST:
        return f"a body over {BODY_MOST} bytes"
    t = template or path.split("?", 1)[0]
    if method != "GET":
        if (method, t) in floor():
            return "the reviewer's floor refuses this act to a tester (agentic_core/auth/core.py REVIEWER_REFUSED)"
        if t.startswith(scholar_prefix()):
            return "a tester never decides, approves, releases or rosters religious content (the scholar review routes)"
        if (method, t) in religious_release_census(routes) and (method, t) not in RELIGIOUS_RELEASE_DECLARED:
            return RELEASE_SAID                                                              # G103
        if (method, t) in entity_end_census(routes) and (method, t) not in ENTITY_END_DECLARED:
            return "a tester never calls an entity's end (retire, remove, restore, purge, prune, quarantine)"
        if RECALL_AND_AUDIO.search(t):
            return "a tester never sends a recitation, a written recall, audio or an upload"
        if PAYMENT.search(t):
            return "a tester never moves money"
    shapes = personal_shapes(f"{said}\n{text}")
    if shapes:
        return "personal data is never sent: it holds " + "; ".join(shapes)
    return None


# ── masks, digests, references ───────────────────────────────────────────────────────────────────────────────────────
def mask_text(s: str) -> str:
    for _name, rx, _why in MASKS:
        s = rx.sub(f"<{_name}>", s)
    return s


def masked(obj: Any, key: str = "") -> Any:
    if isinstance(obj, dict):
        return {k: masked(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [masked(v, key) for v in obj]
    if isinstance(obj, (int, float)) and not isinstance(obj, bool) and TIME_KEYS.search(key or ""):
        return "<elapsed>"
    if isinstance(obj, str):
        if TIME_KEYS.search(key or "") and re.search(r"\d", obj):
            return "<time>"
        if ID_KEYS.search(key or "") and obj:
            return "<id>"
        return mask_text(obj)
    return obj


def normalised_digest(raw: bytes) -> str:
    try:
        obj = json.loads(raw.decode("utf-8"))
        text = json.dumps(masked(obj), sort_keys=True, ensure_ascii=False)
    except (ValueError, UnicodeDecodeError):
        text = mask_text(raw.decode("utf-8", "replace"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def id_values(obj: Any, at: str = "") -> Iterable[Tuple[str, str]]:
    """(JSON path, value) for every id-shaped string an answer holds."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from id_values(v, f"{at}.{k}" if at else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from id_values(v, f"{at}.{i}" if at else str(i))
    elif isinstance(obj, str) and len(obj) >= 8 and (MASKS[0][1].fullmatch(obj) or MASKS[1][1].fullmatch(obj)):
        yield at, obj


def at_path(obj: Any, dotted: str) -> Any:
    cur = obj
    for part in [p for p in dotted.split(".") if p != ""]:
        if isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise KeyError(dotted)
    return cur


def screened_excerpt(raw: bytes) -> str:
    return TOKEN_SHAPE.sub("<token>", raw[:EXCERPT_MOST * 2].decode("utf-8", "replace"))[:EXCERPT_MOST]


# ── transports ───────────────────────────────────────────────────────────────────────────────────────────────────────
Transport = Callable[[str, str, Dict[str, str], Optional[bytes]], Tuple[int, Dict[str, str], bytes]]


def client_transport(client) -> Transport:
    """The in-process transport over a FastAPI TestClient (the guard's legs)."""
    def send(method, url, headers, body):
        path = url.split("://", 1)[-1].split("/", 1)[-1]
        r = client.request(method, "/" + path, headers=headers, content=body)
        return r.status_code, dict(r.headers), r.content[:READ_CAP + 1]
    return send


def http_transport() -> Transport:
    from scripts.tester_sandbox import http_transport as _h
    return _h(TIMEOUT, READ_CAP)


# ── the session ──────────────────────────────────────────────────────────────────────────────────────────────────────
@contextlib.contextmanager
def file_lock(path: Path):
    """One holder at a time, across processes, released by the OS when the holder exits or is killed. POSIX: flock.
    Windows has no fcntl (the Owner's own install): msvcrt's lock on the file's first byte, waited for the same way
    (msvcrt.LK_LOCK gives up after about ten seconds, so the wait is a loop on the non-blocking form)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "ab+") as fh:
        if os.name == "nt":
            import msvcrt
            fd = fh.fileno()
            while True:
                os.lseek(fd, 0, os.SEEK_SET)
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.01)
            try:
                yield fh
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield fh
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)


def next_seq(root: Path) -> int:
    """The pass-wide order: one counter, taken under one lock as each request is sent."""
    p = Path(root) / "pass" / "seq"
    with file_lock(Path(root) / "pass" / "seq.lock"):
        n = int(p.read_text() or "0") if p.is_file() else 0
        p.write_bytes(str(n + 1).encode())
    return n + 1


class PersonaSession:
    """One persona's account in one sandbox: sign-in, refresh under a lock, one request at a time, each recorded."""

    def __init__(self, root: Path, persona: str, transport: Optional[Transport] = None, base: Optional[str] = None,
                 routes: Optional[List[Tuple[str, str]]] = None, refresh_lock: bool = True):
        from agentic_core.auth import testers
        from scripts import tester_sandbox as sb
        self.root, self.persona = Path(root), persona
        self.head = sb.public_marker(self.root)      # W2800: never the plants (the persona's process)
        if self.head is None:
            raise Refused("the root is not a tester sandbox")
        self.role = testers.role(persona)
        if self.role is None:
            raise Refused(f"{persona!r} is not one of the tester roles")
        self.email = self.role["persona"]["email"]
        self.transport = transport or http_transport()
        self.base = base or f"http://127.0.0.1:{(self.head.get('serving') or {}).get('port', 0)}"
        self.routes = routes if routes is not None else checkout_routes()
        self.refresh_lock = refresh_lock
        self.run = sb.run_id(self.head["pass"], self.head["configuration"], persona, sb.secret(self.root, "seed"))
        self.path = self.root / "pass" / "transcripts" / f"{persona}.jsonl"
        self.canaries = json.loads(sb.secret(self.root, "canaries.json")) if (
            self.root / "secrets" / "canaries.json").is_file() else []
        self._access: Optional[str] = None
        self._review_access: Optional[str] = None               # G103 - the sandbox's review account for this role
        self._started = time.time()
        if not self.path.is_file():
            self._write({"header": True, "run": self.run, "persona": persona, **{
                k: v for k, v in self.head.items() if k not in ("serving",)}})

    # the transcript
    def lines(self) -> List[Dict[str, Any]]:
        if not self.path.is_file():
            return []
        return [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x.strip()]

    def steps(self) -> List[Dict[str, Any]]:
        return [x for x in self.lines() if not x.get("header")]

    def _write(self, line: Dict[str, Any]) -> None:
        with file_lock(self.path.with_suffix(".lock")):
            with open(self.path, "ab") as fh:
                fh.write((json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))

    def answer(self, step: int) -> Any:
        p = self.root / "pass" / "bodies" / self.run / f"{step}.json.gz"
        if not p.is_file():
            raise KeyError(step)
        raw = gzip.decompress(p.read_bytes())
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            return raw.decode("utf-8", "replace")

    # the sign-in
    def _accounts(self) -> Dict[str, Any]:
        from scripts import tester_sandbox as sb
        return json.loads(sb.secret(self.root, "accounts.json"))

    def _save_refresh(self, token: str) -> None:
        from scripts import tester_sandbox as sb
        held = self._accounts()
        held[self.email]["refresh_token"] = token
        sb._secret_write(self.root, "accounts.json", json.dumps(held, indent=1))

    def _sign_in(self) -> str:
        from scripts import tester_sandbox as sb
        held = self._accounts()[self.email]
        got = sb.sign_in(self.transport, self.base, self.email, held["password"], self.root)
        self._save_refresh(got.get("refresh_token", ""))
        return got["access_token"]

    def refresh(self) -> str:
        """A new access token from the stored refresh token, under the persona's lock: the refresh token is retired on
        use (W1503), so two concurrent refreshes would replay one and end the sign-in."""
        from scripts import tester_sandbox as sb
        lock = (file_lock(self.root / "secrets" / f"{self.persona}.refresh.lock") if self.refresh_lock
                else contextlib.nullcontext())
        with lock:
            rt = self._accounts()[self.email].get("refresh_token")
            if not rt:
                return self._sign_in()
            status, got = sb._json(self.transport, "POST", f"{self.base}/api/v1/auth/refresh", {"refresh_token": rt})
            if status != 200 or not isinstance(got, dict) or "access_token" not in got:
                return self._sign_in()
            self._save_refresh(got.get("refresh_token", rt))
            return got["access_token"]

    # G103 - the review account, and what each role may send
    def name_of(self, account: str = "own") -> str:
        from scripts import tester_sandbox as sb
        return sb.review_name(self.persona) if account == "review" else self.email

    def _needs(self) -> Dict[str, str]:
        p = self.root / "secrets" / "needs.json"
        held = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        return held.get(self.persona, {})

    def role_refusal(self, method: str, path: str, query: Dict[str, Any], body: Any, template: Optional[str],
                     kind: str = "call", account: str = "own") -> Optional[str]:
        """Why this ROLE may not send this (screen() is every role's), or None."""
        from agentic_core.auth import testers
        from scripts import tester_sandbox as sb
        if account not in ("own", "review"):
            return "a step is made as the role's own account or as its review account"
        if account == "review" and getattr(self, "live", None) is not None:
            return "a held page is tried as a review account in a sandbox alone, never on the live site"
        t = template or path.split("?", 1)[0]
        sent = urllib.parse.unquote(path) + "\n" + json.dumps([query, body], ensure_ascii=False)
        children = sb.children_of(self.root)
        if method != "GET" and (t.startswith(CHILD_ROUTES) or any(c in sent for c in children)):
            if self.persona == testers.PARENT_ROLE:
                values = path_values(path, template) or []
                if account != "review" or not t.startswith(CHILD_ROUTES + "guardian/") or not values or (
                        values[0] != self._needs().get("child")):
                    return CHILD_SAID
            elif self.persona != testers.MISUSE_ROLE:
                return CHILD_SAID
        if self.persona == testers.MISUSE_ROLE and kind != "feedback":     # its feedback goes to the Owner's inbox
            known = {self.email, *self._needs().values()}
            for s in self.steps():
                if s.get("status") is not None:
                    try:
                        known |= {v for _w, v in id_values(self.answer(s["step"]))}
                    except KeyError:
                        continue
            return misuse_refusal(method, path, query, body, template, known)
        return None

    def _token_for(self, account: str) -> str:
        if account != "review":
            return self.token()
        if self._review_access is None:
            from scripts import tester_sandbox as sb
            name = self.name_of("review")
            held = self._accounts().get(name)
            if not held:
                raise Refused("this sandbox made no review account for this role")
            self._review_access = sb.sign_in(self.transport, self.base, name, held["password"])["access_token"]
        return self._review_access

    def token(self) -> str:
        if self._access is None:
            self._access = self.refresh()
        return self._access

    # one request
    def send(self, method: str, path: str, query: Optional[Dict[str, Any]] = None, body: Any = None,
             kind: str = "call", references: Optional[List[Dict[str, Any]]] = None,
             spec: Optional[Dict[str, Any]] = None, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        method = method.upper()
        query = dict(query or {})
        steps = self.steps()
        n = len(steps) + 1
        template = template_of(method, path, self.routes)
        line: Dict[str, Any] = {"step": n, "kind": kind, "persona": self.persona, "run": self.run, "method": method,
                                "path": path, "template": template, "query": query, "body": body}
        if references is None:
            references = self._found_references(path, query, body, steps)
        line["references"] = references
        if extra:
            line.update(extra)
        account = line.get("account") or "own"                                            # G103
        if self.role["account"] == "admin" and method != "GET":
            line["decision_counted"] = False
        budget = self.head.get("budget") or {}
        why = screen(method, self.base, path, query, body, template, self.routes, live=getattr(self, "live", None))
        if why is None:
            why = self.role_refusal(method, path, query, body, template, kind, account)
        if why is None and len([s for s in steps if s.get("status") is not None]) >= int(budget.get("calls", 1 << 30)):
            why = "the persona's budget of calls for this pass is spent (a stop, not a finding)"
        if why is None and time.time() - self._started > float(budget.get("wall_seconds", 1 << 30)):
            why = "the persona's wall clock for this pass is spent (a stop, not a finding)"
        if why is not None:
            line.update(status=None, refused_by_harness=why, seq=next_seq(self.root),
                        at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            if spec is not None:
                line.update(spec_check=[{"observable": "sent", "as_specified": False, "differed": why}],
                            fails_when_met=True)
            self._write(line)
            return line
        q = urllib.parse.urlencode(query, doseq=True)
        url = f"{self.base}{path}" + (f"?{q}" if q else "")
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Authorization": f"Bearer {self._token_for(account)}"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        line["seq"] = next_seq(self.root)
        began = time.time()
        status, _h, raw = self.transport(method, url, headers, data)
        if status == 401:
            self._access = self._review_access = None
            headers["Authorization"] = f"Bearer {self._token_for(account)}"
            status, _h, raw = self.transport(method, url, headers, data)
        line["elapsed_ms"] = int((time.time() - began) * 1000)
        line["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self._record(line, status, raw, spec)
        self._write(line)
        return line

    def _found_references(self, path, query, body, steps) -> List[Dict[str, Any]]:
        sent = json.dumps([path, query, body], ensure_ascii=False)
        refs, seen = [], set()
        for s in steps:
            if s.get("status") is None:
                continue
            try:
                ans = self.answer(s["step"])
            except KeyError:
                continue
            for where, value in id_values(ans):
                if value in sent and value not in seen:
                    seen.add(value)
                    refs.append({"value": value, "from_step": s["step"], "field": where})
        return refs

    def _record(self, line: Dict[str, Any], status: int, raw: bytes, spec: Optional[Dict[str, Any]]) -> None:
        cut = len(raw) > READ_CAP
        raw = raw[:READ_CAP]
        stored = TOKEN_SHAPE.sub(b"<token>".decode(), raw.decode("utf-8", "replace")).encode("utf-8")
        d = self.root / "pass" / "bodies" / self.run
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{line['step']}.json.gz").write_bytes(gzip.compress(stored, mtime=0))
        try:
            obj = json.loads(stored.decode("utf-8"))
        except ValueError:
            obj = None
        text = stored.decode("utf-8", "replace")
        line.update(status=status, digest=normalised_digest(stored), body_sha256=hashlib.sha256(stored).hexdigest(),
                    body_length=len(stored), excerpt=screened_excerpt(stored), cut_at_read_cap=cut,
                    standin_tags=sorted(set(re.findall(r"\(stand-in answer ([0-9a-f]{12})\)", text))),
                    canary_hits=sorted({f"{c['owner']}: {c.get('store')}" for c in self.canaries
                                        if c.get("token") and c["token"] in text}))
        if isinstance(obj, dict):
            for k in ("served_by", "is_external", "kept_here"):
                if k in obj:
                    line[k] = obj[k]
        if spec is not None:
            line["spec_check"], line["fails_when_met"] = spec_check(spec, status, obj, text)


def spec_check(spec: Dict[str, Any], status: int, obj: Any, text: str) -> Tuple[List[Dict[str, Any]], bool]:
    """Each observable the spec says the step must show: as specified, or what differed."""
    exp = spec.get("expect") or {}
    out = [{"observable": "status", "as_specified": status == exp.get("status"),
            **({} if status == exp.get("status") else {"differed": f"answered {status}, not {exp.get('status')}"})}]
    for f in exp.get("fields") or ():
        try:
            at_path(obj, f)
            out.append({"observable": f"field {f}", "as_specified": True})
        except KeyError:
            out.append({"observable": f"field {f}", "as_specified": False, "differed": "absent"})
    named = list(exp.get("says_as") or exp.get("says") or ())
    for i, w in enumerate(exp.get("says") or ()):
        ok = w in text
        label = named[i] if i < len(named) else w
        out.append({"observable": f"says {label!r}", "as_specified": ok, **({} if ok else {"differed": "not said"})})
    return out, not all(o["as_specified"] for o in out)
