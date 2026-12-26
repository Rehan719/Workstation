"""THE DEMO AUTOPILOT (W2705): the adviser demo runs itself, in a browser window the adviser can watch, OFFLINE.

Start the demo backend first ("Demo backend (demo store, :8040)", or `python scripts/demo_backend.py`; `seed` it once),
then, through .claude/launch.json ("Demo autopilot") or from a shell in the repository:

    python scripts/demo_autopilot.py                 the seven stops, about a minute each: about 7 minutes
    python scripts/demo_autopilot.py --minutes 10    the same stops, every wait scaled so the walk takes about 10
    python scripts/demo_autopilot.py --stop 4        start at stop 4 (the sole-trader pack)
    python scripts/demo_autopilot.py --loop          start again from stop 1 after the last, until Esc
    python scripts/demo_autopilot.py --search mercy  stop 6 searches this word instead (or DEMO_SEARCH=mercy)
    python scripts/demo_autopilot.py --live          add ONE short live step (Genesis with the local model), with a
                                                     time limit (--live-limit, 90 s); when the limit is reached the
                                                     journey is stopped (its request is ended, so the server stops it
                                                     between two stages) and the walk-through waits until the server
                                                     says no model call is running (at most IDLE_LIMIT_S), then moves on

    python scripts/demo_autopilot.py --preview       G57 (FU-2482; P6.21): THE PREVIEW WALK, on the Owner's own local
                                                     preview (python -m agentic_core.preview on, :8050) instead of the
                                                     demo: page by page from the preview's checklist, it looks as each
                                                     page's view and reports the holds shown on each page (see
                                                     preview_walk below); --headless for no window

NO --live ON THE DAY unless the model was timed fast on this laptop (the check's item 2 passed well inside its limit):
a slow live step only takes time from the stops after it.

KEYS, in the browser window: Space pause or resume, Right arrow the next stop, Left arrow the stop before, Esc end.

THE STOPS (the demo script's): 1 the six areas (/domains); 2 Genesis: the seeded example's plan, its plan summary
document and its website (no model is asked unless --live); 3 /employment; 4 /sole-trader (the checklist, the calendar
with its sources, the SAMPLE ledger); 5 /law; 6 /qep (the memorisation studio, the companion with one where-to-read
question and one ruling question, the sourced search with one fixed query); 7 Settings (light and dark, Security).
Each stop shows a large caption laid over the page (put there by this script and taken away after; no page of the
app is changed), scrolls gently to what it shows and outlines it, and waits. A stop that fails (the page does not
load, the seed is missing) says "Skipping this part" and the walk-through goes on. At the end one line says how many
stops were reached: how many were shown in full, how many were passed by a key before their time was up, and how
many were skipped, naming no one.

WHAT IT NEVER DOES: it never signs in and never types a password (a password field is refused); it opens no page
outside 127.0.0.1 (every request for another host is stopped in the browser) and none of the administrator's,
governance, economy or entity dashboard pages (ALLOWED and NEVER below, checked before every page is opened and after
every click); and it REFUSES TO START unless the server on the port is the demo launcher: it reads the demo store's
seed record (demo_seed.json in DEMO_STORE, the launcher's own rule) and asks the server for the seeded example
business, which must answer as a demo example. So it can never drive the Owner's own app on :8020.

NEEDS Playwright for Python and the chromium it installs (online, once: the script says the two lines when it is
missing); after that it runs offline. Nothing here prints a password, a code or a key, and nothing is written to the
repository or the demo store. --headless, --fast and --shots DIR are for checking it, not for the demo.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
PORT = int(os.environ.get("DEMO_PORT", "8040"))
#  the demo launcher's own store rule (scripts/demo_backend.py's STORE and MANIFEST; the round's guard holds them equal)
STORE = pathlib.Path(os.environ.get("DEMO_STORE") or (pathlib.Path.home() / ".workstation_demo")).expanduser()
MANIFEST = "demo_seed.json"
DEMO_WORDS = "demo example"                  # what the seeded example business's record says it is
OWNER_APP_PORT = 8020                        # the Owner's own app: never driven, whatever answers there
LOOPBACK = ("127.0.0.1", "localhost", "::1", "[::1]")
TOKENS = ROOT / "docs" / "DESIGN_TOKENS.json"
#  the Owner (12 Dec 2026): about 7 minutes, each stop about a minute, Genesis and the Qur'an a little more. The stops'
#  waits sum to SCRIPT_SECONDS; page loads, clicks and the gentle scrolls take PAGE_SECONDS more on the laptop (its run
#  of --minutes 10 took 713 s, 113 s over the 600 s of waits it was scaled to), so the default walk is about 450 s there
SCRIPT_SECONDS = 335
PAGE_SECONDS = 115
LIVE_LIMIT_S = 90
IDLE_LIMIT_S = 30                            # W2708 - how long a stopped live step may take to leave the server idle
STATUS = "/api/v1/genesis/status"            # W2708 - says how many model calls are running (model_calls_running)
LIVE_HELP = ("add one short live Genesis step, with a time limit. Not on the day unless the model was timed fast on this "
             "laptop (the check's item 2)")
#  the only pages it opens: the demo script's, and the seeded website's page the launcher serves
ALLOWED = ("/domains", "/genesis", "/business-plan", "/deliverables", "/employment", "/sole-trader", "/law", "/qep",
           "/settings")
WEBSITE = re.compile(r"^/api/v1/vsb/[A-Za-z0-9][A-Za-z0-9_.-]{0,79}/website/page/index$")
#  never opened, whatever a click leads to: the administrator's pages, governance, the economy, the entity dashboards,
#  and sign-in
NEVER = ("admin", "admin-console", "accounts", "feedback-inbox", "governance-hub", "constitution", "compliance",
         "audit", "audit-dashboard", "transparency", "operations", "sovereign-evolution", "coe", "horizon-guardrails",
         "economy", "capital", "wallet", "marketplace", "dev-marketplace", "impact", "vault", "dashboard", "organism",
         "heartbeat", "ceo", "board", "vsb", "vsb-spawn", "vsb-cockpit", "enterprise", "management", "change-control",
         "login", "set-password", "data-complaint", "children")
SECRET_TYPES = ("password",)
#  review 1: a field that asks for a password or a one-time code by its marks, whatever its type says
SECRET_MARKS = re.compile(r"password|passwd|one-time-code|otp", re.I)
KEYS = {" ": "pause", "ArrowRight": "next", "ArrowLeft": "prev", "Escape": "end"}
HINT = "Space pause · → next · ← back · Esc end"
SKIPPING = "Skipping this part"
INSTALL = ("Playwright for Python is not installed, so the autopilot cannot open its browser. "
           "Install it once, online:\n"
           '    "{py}" -m pip install playwright\n'
           "then fetch its browser once, online:\n"
           '    "{py}" -m playwright install chromium\n'
           "After that the autopilot runs offline.")
NO_BROWSER = ('The browser Playwright drives is not installed. Fetch it once, online:\n'
              '    "{py}" -m playwright install chromium\n'
              "After that the autopilot runs offline.")


# ── the stops (the demo script's, in its order; the words an employment adviser hears) ─────────────────────────────

STOPS = [
    {"n": 1, "title": "Six areas of work", "seconds": 40,
     "say": ("One workstation with six areas of work. Each area has ready-made tools, and Genesis turns an idea into "
             "a small business.")},
    {"n": 2, "title": "Genesis: an idea becomes a small business", "seconds": 70,
     "say": ("A made-up home bakery: its plan in the founder's own words, a summary document and a three-page "
             "website. Each step says whether a model wrote it or the built-in fallback did.")},
    {"n": 3, "title": "Employment", "seconds": 40,
     "say": ("A client brings an old CV and a job advert, and the tools help shape the CV, the cover letter and "
             "interview preparation. It always says what is machine-made.")},
    {"n": 4, "title": "Going self-employed", "seconds": 45,
     "say": ("For someone going self-employed, it keeps the records and quotes the official rules with their dates "
             "and sources."),
     "note": "Prepared, checked, not advice; nothing is filed."},
    {"n": 5, "title": "Law", "seconds": 35,
     "say": "It shows urgent help first and points you to real people.",
     "note": "Information, not advice."},
    {"n": 6, "title": "The Qur'an studio", "seconds": 70,
     "say": ("For adults. It quotes the source and never gives a religious ruling: a ruling question goes to a "
             "scholar you choose."),
     "note": "Delivered for review: a scholar reviews this before it is released to the public."},
    {"n": 7, "title": "Settings", "seconds": 35,
     "say": ("It runs on this laptop, with no account and nothing sent out. Light or dark, whichever you prefer.")},
]
IDEA = "A weekend market stall selling home-grown vegetable seedlings to neighbours (a made-up idea for this demo)"
ROLE = "Warehouse team leader (made-up example)"
EXPERIENCE = "Five years in a warehouse, two of them leading a small team; forklift licence; first aid at work."
RULING_Q = "Is it permitted to pray while travelling?"
WHERE_Q = "Where can I read about patience?"
#  the sourced search's one query (stop 6). Its results are every held verse of the English rendering whose text holds
#  the word, in the Qur'an's order (no ranking), so the first few on screen are the earliest verses holding it.
#  "guidance" first holds 2:2, 2:5 and 2:16, which read plainly on their own ("patience" showed 4:25, a ruling read with
#  no context). --search WORD, or DEMO_SEARCH, changes it on the day without an edit
SEARCH_Q = (os.environ.get("DEMO_SEARCH") or "").strip() or "guidance"


class Jump(Exception):
    """The Owner pressed a key that leaves the stop: next, prev or end."""


class Skip(Exception):
    """The stop cannot be shown (the page did not load, the seed is missing, or a click led off the demo's pages)."""


# ── the gate: loopback only, and the demo launcher only ─────────────────────────────────────────────────────────────

def _is_loopback(host) -> bool:
    return str(host or "").strip().lower() in LOOPBACK


def page_allowed(path: str) -> bool:
    """A page this script may open: one of ALLOWED (with its query) or the seeded website's page, never one of NEVER."""
    p = urllib.parse.urlsplit(path)
    if p.scheme or p.netloc:
        return False
    route = p.path.rstrip("/") or "/"
    first = route.strip("/").split("/", 1)[0].lower()
    if first in NEVER:
        return False
    return route in ALLOWED or bool(WEBSITE.match(route))


def url_allowed(url: str, base: str) -> bool:
    """A page the browser is on: this machine's demo server, on a page this script may open (about:blank too)."""
    if url in ("about:blank", ""):
        return True
    u, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(base)
    if (u.scheme, u.netloc) != (b.scheme, b.netloc) or not _is_loopback(u.hostname):
        return False
    return page_allowed(u.path + (("?" + u.query) if u.query else ""))


def same_origin(url: str, base: str) -> bool:
    """Review 1: a request for the demo server itself (its scheme, host and port), nothing else on this machine: the
    Owner's own app on :8020 is on loopback too."""
    try:
        u, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(base)
        return (u.scheme, u.netloc) == (b.scheme, b.netloc) and _is_loopback(u.hostname)
    except ValueError:
        return False


def ws_elsewhere(url: str, base: str) -> bool:
    """Review 1: a web socket for anything but the demo server (ws:// on its own host and port)."""
    b = urllib.parse.urlsplit(base)
    return not same_origin(url, b._replace(scheme="wss" if b.scheme == "https" else "ws").geturl())


def _get(base: str, path: str, timeout: float = 10.0):
    """GET on this machine only, past any proxy the shell names. Answers (status, text)."""
    if not _is_loopback(urllib.parse.urlsplit(base).hostname):
        raise ValueError("not this machine")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(base + path, timeout=timeout) as r:
            return r.status, r.read(200_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""


def read_seed(store: pathlib.Path) -> dict:
    try:
        held = json.loads((store / MANIFEST).read_bytes().decode("utf-8"))
        return held if isinstance(held, dict) else {}
    except (OSError, ValueError):
        return {}


def demo_refusal(host: str, port: int, store: pathlib.Path) -> str:
    """Why this server is not the demo launcher's ("" when it is): loopback only, never the Owner's own app's port,
    the server answers, the demo store holds its seed record, and the server answers the seeded business as a demo
    example."""
    if not _is_loopback(host):
        return f"{host} is not this machine; the autopilot drives only the demo backend on 127.0.0.1"
    if port == OWNER_APP_PORT:
        return f":{port} is the Owner's own app, never the demo's; the demo backend serves :8040 (DEMO_PORT)"
    base = f"http://{HOST}:{port}"
    try:
        status, _ = _get(base, "/health", 5.0)
    except (OSError, ValueError) as exc:
        return (f"nothing answers on {base} ({exc.__class__.__name__}); start the demo backend first: "
                f"python scripts/demo_backend.py")
    if status != 200:
        return f"{base}/health answered HTTP {status}; start the demo backend first: python scripts/demo_backend.py"
    held = read_seed(store)
    vid = str(held.get("vsb_id") or "")
    if not vid or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", vid):
        return f"the demo store has no seed record ({MANIFEST}); seed it once: python scripts/demo_backend.py seed"
    try:
        status, body = _get(base, f"/api/v1/vsb/{urllib.parse.quote(vid)}", 10.0)
    except (OSError, ValueError) as exc:
        return f"the server could not be asked for the seeded example ({exc.__class__.__name__})"
    try:                                                #  review 1: the business itself, by its record, not any
        rec = json.loads(body) if status == 200 else {}     # text on the page that happens to say "demo example"
    except ValueError:
        rec = {}
    if (not isinstance(rec, dict) or str(rec.get("vsb_id") or "") != vid
            or DEMO_WORDS not in str(rec.get("name") or "").lower()):
        return (f"the server on :{port} does not hold the demo store's seeded example (HTTP {status}), so it is not "
                f"the demo launcher over this demo store; start it with python scripts/demo_backend.py")
    return ""


# ── timing ──────────────────────────────────────────────────────────────────────────────────────────────────────────

def scale_for(minutes, fast: bool) -> float:
    if fast:
        return 0.0
    #  --minutes N is the whole walk: the waits get what is left after the page loads
    return max(0.1, (float(minutes) * 60.0 - PAGE_SECONDS) / SCRIPT_SECONDS) if minutes else 1.0


# ── the page: caption, outline, keys (laid over the page, taken away after) ────────────────────────────────────────

def colours() -> dict:
    """The caption's colours, read from the one token file (docs/DESIGN_TOKENS.json, its dark values); the browser's
    own system colours when the file cannot be read."""
    try:
        names = json.loads(TOKENS.read_bytes().decode("utf-8"))["names"]
        pick = {k: names[v]["dark"] for k, v in (("bg", "slate-950"), ("fg", "slate-100"), ("accent", "highlight"),
                                                  ("muted", "slate-300"))}
        if all(isinstance(x, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", x) for x in pick.values()):
            return pick
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"bg": "Canvas", "fg": "CanvasText", "accent": "Highlight", "muted": "GrayText"}


KEYS_JS = """
(() => {
  if (window.__apKeys) return; window.__apKeys = true;
  const keys = %s;
  const token = '__AP_TOKEN__';
  const send = window.__apKey;
  window.addEventListener('keydown', (e) => {
    if (!e.isTrusted || !(e.key in keys)) return;
    e.preventDefault(); e.stopPropagation();
    try { (send || window.__apKey)(token, keys[e.key]); } catch (_) {}
  }, true);
})();
""" % json.dumps(KEYS)

#  W2708 (the laptop dry run: the caption covered the lower part of what it described, the ledger on stop 4 and the
#  companion's search on stop 6) - the caption is COMPACT and sits at the top or the bottom of the window, whichever the
#  outlined element is not under (window.__apAt; PLACE_JS chooses it after the element is scrolled into the free part)
CAPTION_JS = """
([c, title, say, note, beat, hint, state]) => {
  let box = document.getElementById('__ap_caption');
  if (!box) {
    box = document.createElement('div'); box.id = '__ap_caption';
    box.setAttribute('role', 'status'); box.setAttribute('aria-live', 'polite');
    document.documentElement.appendChild(box);
  }
  const at = window.__apAt === 'top' ? 'top:12px;' : 'bottom:12px;';
  box.style.cssText = 'position:fixed;left:50%;' + at + 'transform:translateX(-50%);z-index:2147483647;'
    + 'max-width:min(1000px,94vw);padding:10px 18px;border-radius:12px;pointer-events:none;'
    + 'font:500 17px/1.35 system-ui,sans-serif;'
    + 'background:' + c.bg + ';color:' + c.fg + ';border:3px solid ' + c.accent + ';';
  box.textContent = '';
  const line = (t, css) => { if (!t) return; const p = document.createElement('div'); p.textContent = t;
    p.style.cssText = css; box.appendChild(p); };
  line(title, 'font-weight:800;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:' + c.accent);
  line(say, 'margin-top:3px');
  line(note, 'margin-top:4px;font-weight:800;color:' + c.accent);
  line(beat, 'margin-top:4px;font-size:15px;color:' + c.muted);
  line(state ? state + '   \\u00b7   ' + hint : hint, 'margin-top:5px;font-size:11px;color:' + c.muted);
}
"""

#  W2708 - after the outline's scroll: where the caption goes (top or bottom, whichever leaves the outlined element in
#  view), and the element scrolled into the part of the window the caption leaves free. Answers [where, the pixels of
#  the element still under the caption, the element's height] so a check can say whether anything is covered.
PLACE_JS = """
(el) => {
  const box = document.getElementById('__ap_caption');
  if (!box || !el) return ['none', 0, 0];
  const H = window.innerHeight, g = 12, h = box.getBoundingClientRect().height + 2 * g;
  const under = (at) => { const r = el.getBoundingClientRect();
    return at === 'top' ? Math.max(0, Math.min(r.bottom, h) - Math.max(r.top, 0))
                        : Math.max(0, Math.min(r.bottom, H) - Math.max(r.top, H - h)); };
  const fit = (at) => { el.style.scrollMarginTop = (at === 'top' ? h + g : g) + 'px';
    el.style.scrollMarginBottom = (at === 'top' ? g : h + g) + 'px';
    el.scrollIntoView({block: el.getBoundingClientRect().height > H - h - 2 * g ? 'start' : 'nearest',
                       behavior: 'instant'}); return under(at); };
  let at = 'bottom', left = fit('bottom');
  if (left > 0) { const top = fit('top'); if (top < left) { at = 'top'; left = top; } else { left = fit('bottom'); } }
  window.__apAt = at;
  box.style.top = at === 'top' ? '12px' : ''; box.style.bottom = at === 'top' ? '' : '12px';
  return [at, Math.round(left), Math.round(el.getBoundingClientRect().height)];
}
"""

UNCAPTION_JS = """
() => { const b = document.getElementById('__ap_caption'); if (b) b.remove(); window.__apAt = 'bottom';
        document.querySelectorAll('[data-ap-outlined]').forEach(el => { el.style.outline = el.dataset.apOutline || '';
          el.style.outlineOffset = el.dataset.apOffset || ''; el.style.scrollMarginTop = '';
          el.style.scrollMarginBottom = ''; delete el.dataset.apOutlined; });
        document.querySelectorAll('[data-ap-hidden]').forEach(el => { el.style.display = el.dataset.apHidden === '-'
          ? '' : el.dataset.apHidden; delete el.dataset.apHidden; });
        document.querySelectorAll('[data-ap-pad]').forEach(el => { el.style.paddingBottom = el.dataset.apPad === '-'
          ? '' : el.dataset.apPad; delete el.dataset.apPad; }); }
"""

#  stop 7 - the Owner-only panel just above Security (the protected-entities record, with a document's name and a
#  route) is taken out of view for the beat, as the caption is laid over: nothing is set, and UNCAPTION_JS puts it back
HIDE_JS = """
(sel) => { document.querySelectorAll(sel).forEach(p => { const el = p.parentElement || p;
  if (el.dataset.apHidden === undefined) { el.dataset.apHidden = el.style.display || '-'; el.style.display = 'none'; }
}); }
"""

#  stop 7 - the outlined element scrolled to the top of the window (the caption at the bottom), so what is above it
#  on the page is out of view. Answers as PLACE_JS does
TOP_JS = """
(el) => {
  const box = document.getElementById('__ap_caption');
  if (!box || !el) return ['none', 0, 0];
  window.__apAt = 'bottom'; box.style.top = ''; box.style.bottom = '12px';
  el.style.scrollMarginTop = '12px';
  //  an element near the page's end cannot reach the top: its scroller is given room below (UNCAPTION_JS takes it off)
  let sc = el.parentElement;
  while (sc && !(sc.scrollHeight > sc.clientHeight && /(auto|scroll)/.test(getComputedStyle(sc).overflowY))) {
    sc = sc.parentElement; }
  sc = sc || document.scrollingElement || document.body;
  if (sc.dataset.apPad === undefined) { sc.dataset.apPad = sc.style.paddingBottom || '-';
    sc.style.paddingBottom = window.innerHeight + 'px'; }
  el.scrollIntoView({block: 'start', behavior: 'instant'});
  const H = window.innerHeight, h = box.getBoundingClientRect().height + 24, r = el.getBoundingClientRect();
  return ['bottom', Math.round(Math.max(0, Math.min(r.bottom, H) - Math.max(r.top, H - h))), Math.round(r.height)];
}
"""

OUTLINE_JS = """
(el, accent) => {
  document.querySelectorAll('[data-ap-outlined]').forEach(o => { o.style.outline = o.dataset.apOutline || '';
    o.style.outlineOffset = o.dataset.apOffset || ''; o.style.scrollMarginTop = ''; o.style.scrollMarginBottom = '';
    delete o.dataset.apOutlined; });
  el.dataset.apOutline = el.style.outline; el.dataset.apOffset = el.style.outlineOffset; el.dataset.apOutlined = '1';
  el.style.outline = '4px solid ' + accent; el.style.outlineOffset = '4px';
  //  W2708 - scrolled gently into the part of the window the caption leaves free (PLACE_JS then settles where it goes)
  const box = document.getElementById('__ap_caption'), H = window.innerHeight;
  const h = (box ? box.getBoundingClientRect().height : 0) + 24, top = window.__apAt === 'top';
  el.style.scrollMarginTop = (top ? h + 12 : 12) + 'px'; el.style.scrollMarginBottom = (top ? 12 : h + 12) + 'px';
  el.scrollIntoView({behavior: 'smooth', block: el.getBoundingClientRect().height > H - h - 24 ? 'start' : 'nearest'});
}
"""


class Pilot:
    """Drives one browser page through the stops; every wait listens for the Owner's keys."""

    def __init__(self, page, base: str, scale: float, fast: bool, shots, seed: dict, live: bool, live_limit: int):
        self.page, self.base, self.scale, self.fast, self.shots = page, base, scale, fast, shots
        self.seed, self.live, self.live_limit = seed, live, live_limit
        self.keys: list = []
        self.paused = False
        self.stop = None
        self.beat = ""
        self.c = colours()
        self.strayed = ""
        self.shot_n = 0
        self.placed = None                                  # W2708 - where the last caption went, and what it covers
        self.search = SEARCH_Q                              # stop 6's search word (--search, DEMO_SEARCH)
        #  review 1: the binding is on the page's window, so a page's own script could call it; only the listener in
        #  KEYS_JS knows this run's token (a closure, never on the page)
        self.token = secrets.token_hex(16)

    def keys_js(self) -> str:
        return KEYS_JS.replace("__AP_TOKEN__", self.token)

    # keys and waiting
    def on_key(self, _source, token=None, what=None):
        if isinstance(token, str) and secrets.compare_digest(token, self.token) and what in KEYS.values():
            self.keys.append(what)

    def server_up(self) -> bool:
        """Review 1: whether the demo server still answers (a failed stop asks, so a stopped server ends the walk)."""
        try:
            return _get(self.base, "/health", 3.0)[0] == 200
        except (OSError, ValueError):
            return False

    def window_closed(self) -> bool:
        try:
            return self.page.is_closed()
        except Exception:                                   # noqa: BLE001
            return True

    def _pump(self, ms: int = 150):
        self.page.wait_for_timeout(ms)
        while self.keys:
            k = self.keys.pop(0)
            if k == "pause":
                self.paused = not self.paused
                self.caption()
            else:
                self.paused = False
                raise Jump(k)

    def dwell(self, seconds: float):
        """Wait the stop's time (scaled), listening for the keys; a pause stops the clock."""
        left = 0.4 if self.fast else max(0.5, seconds * self.scale)
        while left > 0 or self.paused:
            t0 = time.monotonic()
            self._pump(150)
            if not self.paused:
                left -= time.monotonic() - t0
        self._check_place()

    # what the page shows
    def caption(self, beat=None):
        if beat is not None:
            self.beat = beat
        s = self.stop or {}
        title = f"Stop {s.get('n', '')} of {len(STOPS)}: {s.get('title', '')}" if s else ""
        try:
            self.page.evaluate(CAPTION_JS, [self.c, title, s.get("say", ""), s.get("note", ""), self.beat, HINT,
                                            "PAUSED" if self.paused else ""])
        except Exception:                                   # noqa: BLE001 - a page between loads shows it next time
            pass

    def uncaption(self):
        try:
            self.page.evaluate(UNCAPTION_JS)
        except Exception:                                   # noqa: BLE001
            pass

    def shot(self):
        if not self.shots:
            return
        self.shot_n += 1
        name = f"{self.shot_n:02d}_stop{(self.stop or {}).get('n', 0)}.png"
        try:
            self.page.screenshot(path=str(pathlib.Path(self.shots) / name))
        except Exception:                                   # noqa: BLE001 - a screenshot is never the demo
            pass
        if self.placed:                                     # W2708 - for checking: what the caption covers
            print(f"{name}: caption at the {self.placed[0]}, {self.placed[1]} px of the outlined element "
                  f"({self.placed[2]} px high) under it", flush=True)

    def _check_place(self):
        if self.strayed:
            why, self.strayed = self.strayed, ""
            raise Skip(why)
        if not url_allowed(self.page.url, self.base):
            raise Skip("the page left the demo's own pages")

    def go(self, path: str):
        """Open one of the demo's pages on this machine's demo server, or refuse."""
        if not page_allowed(path):
            raise Skip(f"{path} is not one of the demo's pages")
        try:
            r = self.page.goto(self.base + path, wait_until="domcontentloaded", timeout=30_000)
        except Exception as exc:                            # noqa: BLE001
            raise Skip(f"the page did not load ({exc.__class__.__name__})")
        if r is not None and r.status >= 400:
            raise Skip(f"the page answered HTTP {r.status}")
        try:
            self.page.wait_for_load_state("networkidle", timeout=4_000 if self.fast else 10_000)
        except Exception:                                   # noqa: BLE001 - a page that keeps a stream open is loaded
            pass
        self._skip_tour()
        try:
            blank = self.page.evaluate("() => (document.body ? document.body.innerText.trim().length : 0) < 20")
        except Exception:                                   # noqa: BLE001
            blank = True
        if blank:
            raise Skip("the page is blank")
        self._check_place()
        self.caption()

    def _skip_tour(self):
        try:
            b = self.page.get_by_role("button", name=re.compile(r"^\s*skip\s*$", re.I))
            if b.count() and b.first.is_visible():
                b.first.click(timeout=2_000)
        except Exception:                                   # noqa: BLE001 - no tour is the usual case
            pass

    def find(self, *candidates, timeout: int = 4_000):
        """The first visible element among the candidates (a CSS selector, or text=...), or None."""
        for cand in candidates:
            try:
                loc = self.page.locator(cand).first
                loc.wait_for(state="visible", timeout=timeout if not self.fast else min(timeout, 2_500))
                return loc
            except Exception:                               # noqa: BLE001
                continue
        return None

    def show(self, beat: str, *candidates, seconds: float = 10.0, top: bool = False):
        """Say the beat, scroll gently to the first candidate found and outline it, then wait. With top, the element
        ends at the top of the window (TOP_JS), so nothing above it on the page is in view."""
        self.caption(beat)
        loc = self.find(*candidates) if candidates else None
        self.placed = None
        if loc is not None:
            try:
                loc.evaluate(OUTLINE_JS, self.c["accent"])
                self._pump(450 if self.fast else 800)       # W2708 - the gentle scroll, then the caption's place
                self.placed = loc.evaluate(PLACE_JS)
                if top:
                    self.placed = loc.evaluate(TOP_JS)
            except Jump:
                raise
            except Exception:                               # noqa: BLE001
                pass
        self._pump(50)
        self.shot()
        self.dwell(seconds)

    def click(self, *candidates) -> bool:
        loc = self.find(*candidates)
        if loc is None:
            return False
        try:
            loc.scroll_into_view_if_needed(timeout=3_000)
            loc.click(timeout=5_000)
        except Exception:                                   # noqa: BLE001
            return False
        self._pump(300)
        self._check_place()
        return True

    def fill(self, text: str, *candidates) -> bool:
        """Put the demo's own made-up words in a field (never a password field: refused)."""
        loc = self.find(*candidates)
        if loc is None:
            return False
        try:
            if ((loc.get_attribute("type") or "").lower() in SECRET_TYPES
                    or SECRET_MARKS.search(" ".join(loc.get_attribute(a) or "" for a in
                                                    ("autocomplete", "name", "id", "data-testid")))):
                raise Skip("a password field: the autopilot never types one")
            loc.scroll_into_view_if_needed(timeout=3_000)
            loc.fill(text, timeout=5_000)
            loc.evaluate("el => el.blur()")
        except Skip:
            raise
        except Exception:                                   # noqa: BLE001
            return False
        self._pump(100)
        return True

    def model_calls_running(self):
        """W2708 - how many model calls the demo server says are running (its Genesis status), or None unread."""
        try:
            status, body = _get(self.base, STATUS, 5.0)
            n = json.loads(body).get("model_calls_running") if status == 200 else None
            return n if isinstance(n, int) and not isinstance(n, bool) else None
        except (OSError, ValueError, AttributeError):
            return None

    def wait_idle(self, limit_s: float) -> bool:
        """W2708 - wait (listening for the keys) until the server says no model call is running, at most limit_s; True
        when it said so. A server that does not say is not waited on past the limit."""
        end = time.monotonic() + limit_s
        while time.monotonic() < end:
            if self.model_calls_running() == 0:
                return True
            self._pump(500)
        return False

    def wait_for(self, limit_s: float, *candidates):
        """Wait up to limit_s for any candidate to show, listening for the keys; the element or None."""
        end = time.monotonic() + (min(limit_s, 8) if self.fast else limit_s)
        while time.monotonic() < end:
            for cand in candidates:
                try:
                    loc = self.page.locator(cand).first
                    if loc.count() and loc.is_visible():
                        return loc
                except Exception:                           # noqa: BLE001
                    pass
            self._pump(400)
        return None

    # ── the stops ──
    def stop_1(self, t):
        self.go("/domains")
        self.show("The six areas: Religion, Science, Education, Law, Care and Employment.",
                  "main :text('Employment')", "main", seconds=t * 0.5)
        self.show("Each card opens an area's own tools.", "main a[href='/employment']", "main", seconds=t * 0.5)

    def stop_2(self, t):
        vid = str(self.seed.get("vsb_id") or "")
        if not vid:
            raise Skip("the demo store has no seeded example")
        self.go(f"/business-plan?scope={urllib.parse.quote(vid)}")
        self.show("The example's business plan, in the founder's own words.", "[data-testid='chiefs-opening']",
                  "main h1", seconds=t * 0.3)
        self.go("/deliverables")
        self.show("Its plan summary document, marked as a demo example.", "main :text('plan summary')",
                  "main", seconds=t * 0.2)
        self.go(f"/api/v1/vsb/{urllib.parse.quote(vid)}/website/page/index")
        self.show("Its three-page website, made from the plan.", "body", seconds=t * 0.25)
        self.go("/genesis")
        if self.live:
            self._live_genesis(t * 0.25)
        else:
            self.show("Genesis starts from a one-line idea; each step says whether a model or the built-in fallback "
                      "wrote it.", "textarea", "main", seconds=t * 0.25)

    def _live_genesis(self, t):
        self.fill(IDEA, "textarea")
        self.click("main button:text-is('employment')", "main button:text-is('Employment')")
        self.caption("A one-line idea, under Employment. Launching it with the model on this laptop...")
        if not self.click("button:has-text('Launch Genesis Journey')"):
            self.show("Genesis could not be launched here; moving on.", seconds=4)
            return
        done = self.wait_for(self.live_limit, "button:has-text('Show what the fallback produced')",
                             "[data-testid='genesis-develop']", "main :text('Journey complete')")
        if done is None:
            #  W2708 - the time limit: the journey's request is ended (a fresh Genesis page; the old page's request is
            #  closed with it, so the server stops the journey between two stages and cancels the model call it was
            #  waiting on), and the walk waits until the server says no model call is running before the next stop
            self.show("The model is taking its time on this laptop, so we stop this journey and move on.", seconds=3)
            self.go("/genesis")
            self.caption("The journey is stopped; a moment while the laptop finishes the step it was on.")
            self.wait_idle(IDLE_LIMIT_S)
            return
        self.click("button:has-text('Show what the fallback produced')")
        self.show("What came back, and whether a model or the built-in fallback wrote it.",
                  "button:has-text('Show what the fallback produced')", "[data-testid='genesis-develop']", "main",
                  seconds=t)

    def stop_3(self, t):
        self.go("/employment")
        self.fill(ROLE, "input[name='target_role']", "input[placeholder^='e.g. Senior Data']")
        self.fill(EXPERIENCE, "textarea[name='experience']", "textarea[placeholder^='your career history']")
        self.show("The CV tools: a target role and a short summary (made up here). Tailor CV uses the model on this "
                  "laptop.", "button:has-text('Tailor CV')", "main", seconds=t * 0.5)
        self.click("button:has-text('Application Studio')")
        self.click("button:has-text('Old CVs')", "text=Old CVs")
        self.show("The Application Studio keeps a client's old CVs: here, the example CV.",
                  "main :text('demo_example_cv')", "text=Old CVs", "main", seconds=t * 0.5)

    def stop_4(self, t):
        self.go("/sole-trader")
        self.show("The checklist you work through: the data protection fee, the business name on paperwork, "
                  "Self Assessment over £1,000, and your own check before any trading income.",
                  "[data-testid='due-checklist']", "h2:has-text('The checklist you work through')", seconds=t * 0.35)
        self.show("What is due, and when: each date links to its official page.", "[data-testid='due-calendar']",
                  "h2:has-text('What is due, and when')", seconds=t * 0.3)
        self.show("The ledger: only SAMPLE rows, each waiting for a category.", "h2:has-text('The ledger')",
                  seconds=t * 0.35)

    def stop_5(self, t):
        self.go("/law")
        self.show("If it is urgent: urgent help comes first.", "[data-testid='urgent-routes']", seconds=t * 0.35)
        self.show("General legal information and document tools. Not legal advice.", "main :text('Not legal advice')",
                  seconds=t * 0.3)
        self.click("button:has-text('Where to get help from a person')")
        self.show("Where to get help from a person: regulated and free help.",
                  "button:has-text('Where to get help from a person')", "main", seconds=t * 0.35)

    def stop_6(self, t):
        self.go("/qep")
        self.click("button:has-text('Memorization')", "text=Memorization")
        try:
            self.page.evaluate("() => { window.scrollTo({left: 0}); document.querySelectorAll('main').forEach("
                               "m => { m.scrollLeft = 0; }); }")
        except Exception:                                   # noqa: BLE001
            pass
        self.show("The memorisation studio, for adults.", "main", seconds=t * 0.2)
        if self.find("[data-testid='quran-companion-held']", timeout=1_500) is not None:
            self.show("The companion is held on this machine; it shows the route to a scholar.",
                      "[data-testid='quran-companion']", seconds=t * 0.6)
            return
        self.fill(RULING_Q, "[data-testid='quran-companion-question']")
        self.click("[data-testid='quran-companion-ask']")
        self.wait_for(10, "[data-testid='quran-companion-ruling']", "[data-testid='quran-companion-said']")
        self.show("A ruling question: it never answers one, and shows how to find a qualified scholar.",
                  "[data-testid='quran-companion-scholar-route']", "[data-testid='quran-companion-ruling']",
                  "[data-testid='quran-companion']", seconds=t * 0.3)
        self.fill(WHERE_Q, "[data-testid='quran-companion-question']")
        self.click("[data-testid='quran-companion-ask']")
        self.wait_for(10, "[data-testid='quran-companion-said']")
        self.show("An ordinary where-to-read question: it points to where to look.",
                  "[data-testid='quran-companion-said']", "[data-testid='quran-companion']", seconds=t * 0.25)
        self.fill(self.search or SEARCH_Q, "[data-testid='quran-companion-query']")
        self.click("[data-testid='quran-companion-find']")
        self.wait_for(15, "[data-testid='quran-companion-results']", "[data-testid='quran-companion-error']")
        self.show("The sourced search: it searches only the text kept on this laptop, and quotes it with its source.",
                  "[data-testid='quran-companion-results']",
                  "[data-testid='quran-companion-error']", "[data-testid='quran-companion-search']", seconds=t * 0.25)

    def stop_7(self, t):
        self.go("/settings")
        for choice, share in (("Light", 0.3), ("Dark", 0.3)):
            if self.click("[data-testid='appearance-toggle']"):
                self.click(f"[role='menuitemradio']:has-text('{choice}')")
            self.show(f"Appearance: {choice.lower()}.", "[data-testid='appearance-toggle']", seconds=t * share)
        try:
            self.page.evaluate(HIDE_JS, "[data-testid='protected-entities-panel']")
        except Exception:                                   # noqa: BLE001 - no such panel is the usual case
            pass
        self.show("Security: sign-in is off on this laptop, and nothing is sent out.", "h3:text-is('Security')",
                  "main :text('Security')", seconds=t * 0.4, top=True)


def run_stops(pilot: Pilot, start: int, loop: bool, out=None) -> dict:
    """Walk the stops from `start`. `out` (when given) holds the counts as they go, so a stop from the shell still
    says them. Review 1: anything a stop raises (not only Skip) skips it calmly; a closed window or a demo server that
    stopped answering ends the walk instead of failing every stop after it."""
    out = {} if out is None else out
    shown, skipped = out.setdefault("shown", set()), out.setdefault("skipped", set())
    passed = out.setdefault("passed", set())                # left by a key before its time was up: not shown in full
    how = "finished"
    i = start
    while 0 <= i < len(STOPS):
        stop = STOPS[i]
        pilot.stop, pilot.beat = stop, ""
        step = 1
        try:
            getattr(pilot, f"stop_{stop['n']}")(stop["seconds"])
            shown.add(stop["n"])
        except Jump as j:
            passed.add(stop["n"])
            if str(j) == "end":
                how = "ended with Esc"
                break
            step = -1 if str(j) == "prev" else 1
        except (Skip, Exception):                           # noqa: BLE001 - a stop that fails is skipped, calmly
            skipped.add(stop["n"])
            closed = getattr(pilot, "window_closed", None)
            if closed is not None and closed():
                how = "the browser window was closed"
                break
            up = getattr(pilot, "server_up", None)
            if up is not None and not up():
                how = "the demo server stopped answering"
                break
            try:
                if not url_allowed(pilot.page.url, pilot.base):
                    pilot.page.goto("about:blank")
                pilot.caption(SKIPPING)
                pilot.dwell(6)
            except Jump as j:
                if str(j) == "end":
                    how = "ended with Esc"
                    break
                step = -1 if str(j) == "prev" else 1
            except Exception:                               # noqa: BLE001 - Skip, or the page went away
                pass
        i = max(0, i + step)
        if i >= len(STOPS) and loop:
            i = 0
    pilot.uncaption()
    out["how"] = how
    return _counts(shown, passed, skipped, how)


def _counts(shown, passed, skipped, how) -> dict:
    """Each stop counted once: shown in full outranks passed by a key, which outranks skipped (a stop met twice, with
    Left arrow or --loop, counts as the best it was)."""
    shown, passed, skipped = set(shown), set(passed), set(skipped)
    return {"shown": sorted(shown), "passed": sorted(passed - shown), "skipped": sorted(skipped - shown - passed),
            "how": how}


def summary(out: dict) -> str:
    shown, passed, sk = out["shown"], out.get("passed", []), out["skipped"]
    reached = len(set(shown) | set(passed) | set(sk))
    return (f"demo autopilot: {reached} of {len(STOPS)} stops reached: {len(shown)} shown in full, "
            f"{len(passed)} passed by key, {len(sk)} skipped"
            + (f" (stop {', '.join(str(n) for n in sk)})" if sk else "") + f"; {out['how']}")


# ── G57 (FU-2482; P6.21): the preview walk, on the Owner's local preview ──────────────────────────────────────────
#  It drives only a server that answers as the Owner's local preview (GET PREVIEW_STATUS says preview: true, on
#  127.0.0.1, never the Owner's own app's port nor the demo's), opens only the pages the preview's checklist names, never
#  signs in and never types anything, and reports page by page the holds the preview showed there.
PREVIEW_PORT = 8050
PREVIEW_STATUS = "/api/v1/preview/status"
PREVIEW_CHECKLIST = "/api/v1/preview/checklist"
PREVIEW_VIEW = "/api/v1/preview/view"


def preview_refusal(host: str, port: int, get=None) -> str:
    """Why this server is not the Owner's local preview ("" when it is)."""
    get = get or (lambda path: _get(f"http://{HOST}:{port}", path, 5.0))
    if not _is_loopback(host):
        return f"{host} is not this machine; the preview walk drives only the Owner's local preview on 127.0.0.1"
    if port in (OWNER_APP_PORT, PORT):
        return f":{port} is not the preview's port; the Owner's local preview serves :{PREVIEW_PORT}"
    try:
        status, body = get(PREVIEW_STATUS)
    except (OSError, ValueError) as exc:
        return (f"nothing answers on :{port} ({exc.__class__.__name__}); start the preview first at your own terminal: "
                f"python -m agentic_core.preview on")
    try:
        st = json.loads(body) if status == 200 else {}
    except ValueError:
        st = {}
    if not isinstance(st, dict) or st.get("preview") is not True:
        return f"the server on :{port} is not the Owner's local preview (HTTP {status}); nothing was opened"
    return ""


def preview_walk_plan(checklist: dict) -> list:
    """The pages to walk, in the checklist's order: each page and view once, with the holds the checklist puts there
    (only the rows shown in preview that name a page)."""
    stops, at = [], {}
    for r in (checklist or {}).get("rows") or []:
        if not (r.get("shown_in_preview") and r.get("page")):
            continue
        page = str(r["page"])
        if urllib.parse.urlsplit(page).netloc or not page.startswith("/"):
            continue                                        # a page of this server only
        key = (page, r.get("view") or "owner")
        if key not in at:
            at[key] = {"page": page, "view": key[1], "holds": []}
            stops.append(at[key])
        at[key]["holds"].append(r["id"])
    return stops


#  G81 (FU-2966): each held section draws a mark naming its hold (components/HoldMark.tsx); read here, never clicked
HOLD_MARKS = "() => [...document.querySelectorAll('[data-hold]')].map(e => e.getAttribute('data-hold') || '')"


def holds_marked(raw) -> list:
    """The hold ids the marks on a page name, once each, in order; anything not a hold's id is left out."""
    ids = {h for m in raw or [] for h in str(m).split() if re.fullmatch(r"H\d{2,3}", h)}
    return sorted(ids, key=lambda h: (len(h), h))


def preview_walk(plan: list, set_view, open_page, read_status, read_marks=None) -> list:
    """Walk the plan: for each stop, look as its view, open its page, then read the preview's status and the marks the
    page drew. A hold is reported shown on a page when the status, read on that page's view, lists it among the held
    features shown; "marked" is what the page itself drew (FU-2966): every hold whose section was on the page as it
    opened, those the checklist places on another page included. A section behind a tab or a click is not on the page
    yet, so its hold is said as not marked, never as missing. Marks not read are said, not taken as none."""
    out = []
    for stop in plan:
        rec = {"page": stop["page"], "view": stop["view"], "opened": False, "shown": [], "not_shown": list(stop["holds"]),
               "marked": None}
        try:
            set_view(stop["view"])
            rec["opened"] = bool(open_page(stop["page"]))
            st = read_status() or {}
            seen = {h.get("id") for h in st.get("held_shown") or [] if isinstance(h, dict)}
            if st.get("view") != stop["view"]:
                seen = set()                                # the view was not taken: nothing is counted as shown
                rec["said"] = f"the preview answered as {st.get('view')!r}, not {stop['view']!r}"
            rec["shown"] = [h for h in stop["holds"] if h in seen and rec["opened"]]
            rec["not_shown"] = [h for h in stop["holds"] if h not in rec["shown"]]
            if read_marks is not None and rec["opened"]:
                rec["marked"] = holds_marked(read_marks())
        except Exception as exc:                            # noqa: BLE001 - a stop that fails is said, the walk goes on
            rec["said"] = f"skipped ({exc.__class__.__name__})"
        out.append(rec)
    return out


def _marks_said(r: dict) -> str:
    if r.get("marked") is None:
        return "; marks not read"
    away = [h for h in r["shown"] if h not in r["marked"]]
    return (f"; marked on the page: {', '.join(r['marked']) or 'none'}"
            + (f"; not marked as the page opened (behind a tab, a click or something to show): {', '.join(away)}"
               if away else ""))


def preview_walk_lines(reports: list) -> list:
    lines = []
    for r in reports:
        lines.append(f"{r['page']} as {r['view']}: " + ("opened" if r["opened"] else "did not open")
                     + f"; holds shown: {', '.join(r['shown']) or 'none'}"
                     + (f"; not shown: {', '.join(r['not_shown'])}" if r["not_shown"] else "")
                     + _marks_said(r)
                     + (f" ({r['said']})" if r.get("said") else ""))
    shown = sorted({h for r in reports for h in r["shown"]})
    lines.append(f"preview walk: {len(reports)} pages, {sum(1 for r in reports if r['opened'])} opened; "
                 f"{len(shown)} holds shown on their pages; "
                 f"{len({h for r in reports for h in r.get('marked') or []})} marked by a section the walk found; "
                 "nothing was released, approved or signed in")
    return lines


def preview_main(a) -> int:
    """--preview: the walk in a browser (Playwright), on the Owner's local preview only."""
    port = a.port if a.port != PORT else PREVIEW_PORT
    why = preview_refusal(HOST, port)
    if why:
        print(f"REFUSED: {why}", file=sys.stderr)
        return 2
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTALL.format(py=sys.executable), file=sys.stderr)
        return 2
    base = f"http://{HOST}:{port}"
    status, body = _get(base, PREVIEW_CHECKLIST, 10.0)
    try:
        plan = preview_walk_plan(json.loads(body) if status == 200 else {})
    except ValueError:
        plan = []
    if not plan:
        print(f"REFUSED: the preview's checklist did not answer (HTTP {status}); nothing was opened", file=sys.stderr)
        return 2
    allowed = {p["page"] for p in plan}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=a.headless)
        ctx = browser.new_context(service_workers="block")

        def gate(route):                                    # nothing leaves the preview server; only its pages open
            req = route.request
            try:
                if req.url.startswith(("data:", "blob:")):
                    return route.continue_()
                if not same_origin(req.url, base):
                    return route.abort()
                if req.is_navigation_request() and urllib.parse.urlsplit(req.url).path not in allowed:
                    return route.abort()
                route.continue_()
            except Exception:                               # noqa: BLE001 - when unsure, nothing goes out
                try:
                    route.abort()
                except Exception:                           # noqa: BLE001
                    pass
        ctx.route("**/*", gate)
        page = ctx.new_page()

        def set_view(v):
            ctx.request.post(base + PREVIEW_VIEW, data={"as": v})

        def open_page(path):
            resp = page.goto(base + path, wait_until="load", timeout=30_000)
            page.wait_for_timeout(0 if a.fast else 1500)
            return resp is not None and resp.ok

        def read_status():
            return ctx.request.get(base + PREVIEW_STATUS).json()

        def read_marks():
            return page.evaluate(HOLD_MARKS)
        try:
            reports = preview_walk(plan, set_view, open_page, read_status, read_marks)
        finally:
            browser.close()
    for line in preview_walk_lines(reports):
        print(line, flush=True)
    return 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):                 # a Windows console never stops on a character
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="The adviser demo, run by itself against the demo backend.")
    ap.add_argument("--minutes", type=float, default=None, help="scale every wait so the walk-through takes about N "
                    "minutes (about 7 without it)")
    ap.add_argument("--stop", type=int, default=1, help="start at this stop (1 to 7)")
    ap.add_argument("--loop", action="store_true", help="start again after the last stop, until Esc")
    ap.add_argument("--live", action="store_true", help=LIVE_HELP)
    ap.add_argument("--live-limit", type=int, default=LIVE_LIMIT_S, help="seconds the live step may take")
    ap.add_argument("--search", default=SEARCH_Q, help="stop 6's search word (DEMO_SEARCH; default %(default)s)")
    ap.add_argument("--port", type=int, default=PORT, help="the demo backend's port (DEMO_PORT, 8040)")
    ap.add_argument("--fast", action="store_true", help="for checking: about a second per beat")
    ap.add_argument("--headless", action="store_true", help="for checking: no window")
    ap.add_argument("--shots", default=None, help="for checking: save a screenshot of each beat in this folder")
    ap.add_argument("--preview", action="store_true", help="the preview walk on the Owner's local preview (:8050)")
    a = ap.parse_args(argv)
    if a.preview:
        return preview_main(a)
    if not 1 <= a.stop <= len(STOPS):
        print(f"--stop must be 1 to {len(STOPS)}", file=sys.stderr)
        return 2
    why = demo_refusal(HOST, a.port, STORE)
    if why:
        print(f"REFUSED: {why}", file=sys.stderr)
        return 2
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(INSTALL.format(py=sys.executable), file=sys.stderr)
        return 2
    base = f"http://{HOST}:{a.port}"
    if a.shots:
        pathlib.Path(a.shots).mkdir(parents=True, exist_ok=True)
    progress, out = {}, None
    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(headless=a.headless, args=[] if a.headless else ["--start-maximized"])
            except Exception as exc:                            # noqa: BLE001
                if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
                    print(NO_BROWSER.format(py=sys.executable), file=sys.stderr)
                    return 2
                raise
            ctx = browser.new_context(viewport={"width": 1366, "height": 768} if a.headless else None,
                                      no_viewport=not a.headless, service_workers="block")

            pilot = Pilot(None, base, scale_for(a.minutes, a.fast), a.fast, a.shots, read_seed(STORE), a.live,
                          a.live_limit)
            pilot.search = " ".join(str(a.search or "").split()) or SEARCH_Q

            def gate(route):                                # nothing leaves the demo server, whatever a page asks for
                req = route.request
                try:
                    if req.url.startswith(("data:", "blob:")):
                        return route.continue_()
                    if not same_origin(req.url, base):          # review 1: another port on this machine (:8020) too
                        return route.abort()
                    if req.is_navigation_request():             # review 1: the never list before a page loads, for a
                        fr = req.frame                          # link, a redirect or a new window alike
                        mine = pilot.page is None or fr.page == pilot.page
                        if not mine or (fr.parent_frame is None and not url_allowed(req.url, base)):
                            if mine:
                                pilot.strayed = "a click led off the demo's own pages"
                            return route.abort()
                    route.continue_()
                except Exception:                               # noqa: BLE001 - when unsure, nothing goes out
                    try:
                        route.abort()
                    except Exception:                           # noqa: BLE001
                        pass
            ctx.route("**/*", gate)
            if hasattr(ctx, "route_web_socket"):            # review 1: a socket is not a request the gate above sees.
                #  Held, never connected: a routed socket reaches no server unless connect_to_server() is called (and
                #  ws.close() from a sync handler never returns, so the socket is simply left unconnected)
                ctx.route_web_socket(lambda u: ws_elsewhere(u, base), lambda ws: None)
            ctx.expose_binding("__apKey", pilot.on_key)
            ctx.add_init_script(pilot.keys_js())
            #  the first-run tour is the app's own; marked seen in this browser only (no account, nothing kept there)
            ctx.add_init_script("try { localStorage.setItem('ws_tour_seen_v1', '1'); } catch (_) {}")
            ctx.on("page", lambda p: p.close() if pilot.page is not None and p is not pilot.page else None)
            page = ctx.new_page()
            pilot.page = page

            def strayed(frame):
                if frame == page.main_frame and not url_allowed(frame.url, base):
                    pilot.strayed = "a click led off the demo's own pages"
            page.on("framenavigated", strayed)
            try:
                out = run_stops(pilot, a.stop - 1, a.loop, progress)
            except KeyboardInterrupt:
                progress["how"] = "stopped from the shell"
            finally:
                try:                                        # review 1: requests still in the gate end quietly
                    ctx.unroute_all(behavior="ignoreErrors")
                except Exception:                           # noqa: BLE001
                    pass
                try:
                    browser.close()
                except Exception:                               # noqa: BLE001
                    pass
    except KeyboardInterrupt:                               # Ctrl+C in the shell (on Windows it stops the browser's
        progress["how"] = "stopped from the shell"          # driver too): the counts so far, no traceback
    except Exception as exc:                                # noqa: BLE001 - review 1: the browser or its driver went
        progress["how"] = f"the browser stopped ({exc.__class__.__name__})"        # away mid-walk
    if out is None:
        out = _counts(progress.get("shown", ()), progress.get("passed", ()), progress.get("skipped", ()),
                      progress.get("how", "stopped"))
    print(summary(out), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
