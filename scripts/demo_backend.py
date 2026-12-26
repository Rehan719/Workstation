"""THE DEMO BACKEND (W2700): the whole product in one process, on the Owner's own laptop, for an adviser demo, offline.

Started through .claude/launch.json ("Demo backend (demo store, :8040)") or from a shell in the repository:

    python scripts/demo_backend.py            serve the built pages and the platform on 127.0.0.1:8040
    python scripts/demo_backend.py seed       write the made-up example into the demo store (offline, no model)
    python scripts/demo_backend.py seed --fresh
                                              a clean demo store: the old one is renamed aside with the date (never
                                              deleted), a new one is seeded, and the Qur'an text already fetched is
                                              copied across from the old one (no network, nothing typed or composed)
    python scripts/demo_backend.py prepare    ONLINE, once, in two parts. 1: the named English rendering of the
                                              meanings is fetched for the search (it asks first); it saves no Arabic.
                                              2: opening the three studio pages (the list of surahs, surah 1 and the
                                              verse it shows first) keeps the provider's own Qur'an text, fetched and
                                              never composed, for offline use
    python scripts/demo_backend.py check      the readiness check: PASS or FAIL per item, then READY or NOT READY

THE DEMO STORE is its own PERSISTENT folder (DEMO_STORE, else .workstation_demo in the user's home folder), never inside
the repository. The launcher REFUSES TO START when that folder is, holds or sits inside the Owner's real data: the
repository's data folder, any data, projects, proposals, synthesis or listings folder named in this process's
environment or in the repository's .env (the store the :8020 backend reads among them), or the legal bundle's folder.
Every setting is made in THIS PROCESS's environment only; nothing is written to a tracked file or to the Owner's .env.
The legal bundle's folder is an empty folder inside the demo store, so nothing of the legal matter is reachable.
The Owner's .env is NOT loaded in this process (review 1): its signing key, admin password and provider keys stay out;
only the local model's settings are taken from it, and a model address that is not this machine refuses the start.
Nor are the shell's own keys and file settings (review 2): every setting whose name says it is a key, a secret, a token,
a password or a credential, and every folder or file setting the platform could follow (a name ending _DIR, _PATH,
_ROOT, _FILE or _FOLDER), is left out of this process before the demo store's own are set.

SIGN-IN IS OFF in this process (the Owner's decision): one person, the Owner, at their own laptop. No account, login or
invitation is made for anyone. The launcher sets none of the platform's held switches (the sole-trader pack's, real
money's, self-serve sign-up's, the external provider's): it refuses to start when the environment or .env turns real
money, self-serve sign-up or the external provider on, or names a production deployment, and says which.

THE LOCAL MODEL IS ON (unlike the sign-in check): DEMO_MODEL for this process when it names one; else the SMALL MODEL
read from this machine, when the local runtime has it installed (W2708: a laptop's CPU answered the larger default too
slowly): the runtime role's setting (WS_MODEL_RUNTIME_SMALL, agentic_core/ai/model_roles.py), else the demo store's
sidecar (demo_small_model.json, written once by `remember-model <tag>`; G63, FU-2511: this file names no model);
else the in-house model the usual setting names; else the installed model the platform itself chooses from the same
list (the smallest; one shared rule). `serve` and `check` say which. No external provider is asked. `seed`
and the check's network-refused leg run with the local model off.

THE PAGES are the built ones (apps/workstation-superapp/dist), served by this one process; when they are missing the
launcher says how to build them and does not start.

Nothing here prints a password, a code or a key.
"""
from __future__ import annotations

import json
import os
import pathlib
import socket
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
DIST = ROOT / "apps" / "workstation-superapp" / "dist"
PORT = int(os.environ.get("DEMO_PORT", "8040"))
STORE = pathlib.Path(os.environ.get("DEMO_STORE") or (pathlib.Path.home() / ".workstation_demo")).expanduser()
SUBS = ("data", "projects", "proposals", "synth", "listings")
BUNDLE = "legal_bundle_empty"
MANIFEST = "demo_seed.json"
#  as CI builds it (.github/workflows/spine.yml): one install at the repository's root, from its one lock file (npm ci
#  installs exactly the tested versions), then the app's build as a workspace. Never `npm --prefix apps/... install`:
#  it writes a second lock file in the app's folder, ignores the root's and links the repository into the app
BUILD = ("from the repository's root folder, npm ci, then npm run build --workspace=apps/workstation-superapp "
         "(not npm --prefix apps/workstation-superapp install)")
DEMO = "A demo example, made up for an adviser demo: no real person, business, place or account."
MODEL_LIMIT_S = 60
WARM_LIMIT_S = 180                                    # W2708 - the warm-up request's limit, before the timed prompt
#  W2708 (the laptop dry run of 6 Dec 2026: a cold model gave no answer within the check's limit on a laptop's CPU) - the
#  small model the demo picks when the local runtime has it installed and DEMO_MODEL names none. G63 (FU-2511): it is
#  read from the machine, never named here: the runtime role's setting, else the demo store's own sidecar file
SMALL_ROLE_SETTING = "WS_MODEL_RUNTIME_SMALL"         # agentic_core/ai/model_roles.RUNTIME_SMALL_SETTING (held equal)
SMALL_SIDECAR = "demo_small_model.json"               # in the demo store, outside the repository: {"small_model": tag}
#  W2708 - what `seed --fresh` carries across from the store it sets aside: the Qur'an text cache (the provider's text,
#  already fetched under its terms: the rendering's verses and the studio's pages), copied as it is
CARRIED = ("data", "quran_cache")
ASIDE = ".set-aside-"                                 # W2708 - the old store's new name: <store>.set-aside-<date>[-n]
FRESH = ".fresh-"                                     # W2708 review 1 - the copy made first: <store>.fresh-<date>[-n]
#  W2708 review 1 - where the running demo backend says the model it was started with (configured_default)
LIFECYCLE = "/api/v1/native-ai/lifecycle"
MODEL_MEANS = ("What item 2 means: the demo still runs without the model. Every step that would ask it uses the "
               "built-in fallback instead, and each step says so.")
VERSES = 6236
TAX_YEAR = "2026-27"                                  # the SAMPLE rows' tax year, the ledger's year shown
LEAST_VERSES = 1000
#  the Owner's real stores, by the settings that name them
OWNER_STORES = ("DATA_DIR", "WORKSTATION_DATA_DIR", "PROJECTS_DIR", "PROPOSALS_DIR", "SYNTHESIS_OUTPUT_DIR",
                "LISTINGS_DIR", "LEGAL_BUNDLE_DIR", "LEGAL_MATTER_FOLDER", "ACH_MESSAGES_DIR", "ACH_REGISTRY_DIR",
                "ACH_HANDOFFS_DIR")
#  switches the launcher never sets; it refuses to start while one of these is on
HELD_ON = ("REAL_MONEY_ENABLED", "SELF_SERVE_SIGNUP", "SELF_SERVE_SIGNUP_ENABLED", "AI_ALLOW_EXTERNAL")
ON_WORDS = ("1", "true", "yes", "on")
#  review 1 - THE OWNER'S .env IS NOT LOADED IN THIS PROCESS (the platform's load_dotenv is switched off here by
#  PYTHON_DOTENV_DISABLED): its signing key, its admin password, its provider keys and every other value stay out of
#  the demo. Only the local model's own settings are taken from it, and the model's address only when it is this machine
DOTENV_OFF = "PYTHON_DOTENV_DISABLED"
MODEL_KEYS = ("OLLAMA_MODEL", "WS_MODEL_RUNTIME_SMALL", "OLLAMA_URL", "OLLAMA_BASE_URL")
MODEL_URLS = ("OLLAMA_URL", "OLLAMA_BASE_URL")
#  the signing key and the admin password: never this process's, whatever the shell holds; the demo store makes its own
SECRETS = ("JWT_SECRET", "ADMIN_PASSWORD")
#  the Owner's private folder in the home folder (the privacy screen's markers): refused as a store like the rest
PRIVATE_HOME = ".workstation"
#  review 2 - THE SHELL'S OWN KEYS AND FILE SETTINGS ARE LEFT OUT TOO: the shell (or the program that started this
#  process) may carry the Owner's attestation or digest key, a payment or provider key, the Quran Foundation's
#  credentials, or a setting that points the platform at one of the Owner's files (the register's root, the ops beat,
#  the governance files). Shown on a copy: the shell's WORKSTATION_FOLLOWUPS_ROOT made the demo read the register from
#  the folder it named. Read by the NAME's shape, so a setting added later is left out without a change here
SECRET_NAME = r"(?:^|_)(?:API_?KEY|KEY|SECRET|TOKEN|PASSWORD|PASSWD|PASSPHRASE|CREDENTIALS?|CLIENT_ID)(?:_|$)"
FILE_NAME = r"_(?:DIR|PATH|ROOT|FILE|FOLDER)$"
#  file settings kept: the browser's own install, and the certificates a machine's network needs (for `prepare`)
FILE_KEPT = ("PLAYWRIGHT_BROWSERS_PATH", "SSL_CERT_FILE", "SSL_CERT_DIR", "VIRTUAL_ENV")

# ── the made-up example (every record says it is one) ────────────────────────────────────────────────────────────────
IDEA = ("A home bakery that bakes sourdough loaves and buns to order for neighbours each weekend, taking orders from "
        "a weekly list and delivering by bicycle. " + DEMO)
NAME = "The Corner Loaf (demo example)"
CONCEPT = ("The Corner Loaf bakes a small, fixed weekly batch of sourdough loaves and cinnamon buns in a home kitchen "
           "and sells them to people living nearby. Orders close on Thursday evening, baking happens on Friday night "
           "and loaves are delivered by bicycle on Saturday morning, so nothing is baked that has not been ordered. "
           + DEMO)
DESIGN = ("A one-page weekly order list (loaf, bun box, or both), a printed bake schedule, a delivery route of at most "
          "twenty doors, and a simple ledger of flour, energy and packaging costs against takings. The kitchen is "
          "registered with the local council as a food business before the first sale. " + DEMO)
COMMERCIALISATION = ("Price a loaf at four pounds fifty and a box of four buns at six pounds; start with twelve "
                     "regular orders from a neighbourhood notice board, grow by word of mouth to forty a week, and "
                     "review costs every month. Income and costs are kept as a sole trader would keep them. " + DEMO)
REPORT = ("# The Corner Loaf: plan summary (demo example)\n\n" + DEMO + "\n\n## Concept\n\n" + CONCEPT
          + "\n\n## Design\n\n" + DESIGN + "\n\n## Commercialisation\n\n" + COMMERCIALISATION + "\n")
#  a SAMPLE bank export: fictional rows in the current tax year, 2026 to 2027 (6 April 2026 to 5 April 2027), each
#  dated before the demo and saying SAMPLE in its own text, so the ledger opens on the year it is
BANK_CSV = ("Date,Description,Amount\n"
            "05/10/2026,SAMPLE demo row: weekly loaf orders paid in,186.00\n"
            "06/10/2026,SAMPLE demo row: flour and salt from a wholesaler,-42.30\n"
            "12/10/2026,SAMPLE demo row: weekly loaf orders paid in,201.50\n"
            "14/10/2026,SAMPLE demo row: paper bags and labels,-18.75\n"
            "19/10/2026,SAMPLE demo row: weekly loaf orders paid in,214.00\n"
            "21/10/2026,SAMPLE demo row: bicycle basket repair,-25.00\n"
            "26/10/2026,SAMPLE demo row: weekly loaf orders paid in,198.25\n"
            "28/10/2026,SAMPLE demo row: kitchen energy share,-31.60\n")
CV_NAME = "demo_example_cv.txt"
CV = ("DEMO EXAMPLE CV - made up for an adviser demo; no real person.\n\n"
      "Profile: a home baker running a small weekly bread round, looking for a part-time role in a bakery or cafe.\n"
      "Experience: runs The Corner Loaf (a demo example), baking about forty loaves a week to order; plans the "
      "weekly bake, keeps the order list and the accounts, and delivers by bicycle.\n"
      "Skills: sourdough and enriched doughs, food hygiene practice, stock and cost keeping, customer service.\n")


# ── the refusals, read before anything is set or imported ──────────────────────────────────────────────────────────

def _dotenv() -> dict:
    """The repository's .env as the platform would read it, values never printed."""
    p = ROOT / ".env"
    if not p.is_file():
        return {}
    try:
        from dotenv import dotenv_values
        return {k: v for k, v in dotenv_values(p).items() if v is not None}
    except Exception:                                   # noqa: BLE001 - an unreadable .env is read by hand
        out = {}
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip().removeprefix("export ").strip()] = v.strip().strip("'\"")
        return out


def _real(p) -> pathlib.Path:
    return pathlib.Path(os.path.realpath(os.path.expanduser(str(p))))


def _overlaps(a: pathlib.Path, b: pathlib.Path) -> bool:
    return a == b or a in b.parents or b in a.parents


def store_refusal(store: pathlib.Path, env=None, dotenv=None) -> str:
    """Why the demo store may not be used, or '' when it may. Reads the paths only; nothing is created."""
    env = os.environ if env is None else env
    dotenv = _dotenv() if dotenv is None else dotenv
    s = _real(store)
    home = _real(pathlib.Path.home())
    if s == home or s in home.parents or s == pathlib.Path(s.anchor):
        return "the demo store is the home folder, holds it, or is a drive's root; name a folder of its own"
    owner = [("the repository's data folder", ROOT / "data"),
             ("the Owner's private folder in the home folder", pathlib.Path.home() / PRIVATE_HOME)]
    for where, values in (("this process's environment", env), ("the repository's .env", dotenv)):
        for key in OWNER_STORES:
            v = str(values.get(key) or "").strip()
            if v:
                owner.append((f"{key} in {where}", pathlib.Path(v)))
    for what, path in owner:
        #  review 2: a relative setting (DATA_DIR=data) is read by the Owner's backend from its own working folder, the
        #  repository's when started from launch.json: it is compared as read from there and from here
        for p in ((path,) if path.is_absolute() or str(path).startswith("~") else (path, ROOT / path)):
            if _overlaps(s, _real(p)):
                return f"the demo store is, holds or sits inside the Owner's real store ({what})"
    if _overlaps(s, _real(ROOT)):
        return "the demo store is inside the repository (or holds it); it must be a folder outside it"
    return ""


def switch_refusal(env=None, dotenv=None) -> str:
    """Why this process may not start as the demo, or ''. The launcher turns none of these on or off."""
    env = os.environ if env is None else env
    dotenv = _dotenv() if dotenv is None else dotenv
    for key in HELD_ON:
        for where, values in (("this process's environment", env), ("the repository's .env", dotenv)):
            if str(values.get(key) or "").strip().lower() in ON_WORDS:
                return (f"{key} is on in {where}; the demo runs with it off, and the launcher does not change it. "
                        f"Turn it off there, or start the demo from an environment without it")
    for where, values in (("this process's environment", env), ("the repository's .env", dotenv)):
        for key in MODEL_URLS:
            url = str(values.get(key) or "").strip()
            if url and not _loopback_url(url):
                return (f"{key} in {where} names a model that is not on this machine; the demo asks only the local "
                        f"model on this laptop. Remove it there, or start the demo from an environment without it")
    for where, values in (("this process's environment", env), ("the repository's .env", dotenv)):
        if str(values.get("ENVIRONMENT") or "").strip().lower() in ("production", "prod"):
            return (f"ENVIRONMENT names a production deployment in {where}; the sole-trader pack is not served there "
                    f"with sign-in off, so the demo would not show it")
    return ""


def _this_machine(host) -> bool:
    """Whether a host is this machine: localhost, or a loopback ADDRESS (127.x.x.x, ::1). Review 2: a NAME that only
    starts with "127." (say, one under example.net) is another machine's, and is not taken for this one."""
    import ipaddress
    h = str(host or "").strip().lower().strip("[]")
    if h == "localhost":
        return True
    try:
        return ipaddress.ip_address(h.split("%", 1)[0]).is_loopback
    except ValueError:
        return False


def _loopback_url(url: str) -> bool:
    from urllib.parse import urlsplit
    try:
        host = (urlsplit(url if "//" in url else "//" + url).hostname or "").lower()
    except ValueError:
        return False
    return _this_machine(host)


def installed_models(timeout: float = 5.0):
    """W2708 - the models the local runtime on this machine lists (its /api/tags), or None when it does not answer or the
    model address is not this machine."""
    rows = installed_rows(timeout)
    return None if rows is None else sorted({str(m.get("name") or "") for m in rows} - {""})


def installed_rows(timeout: float = 5.0):
    """fix481e - the rows the local runtime on this machine lists (its /api/tags: name and size), or None as
    installed_models. The platform's own rule (model_resource.choose_installed) reads them."""
    import httpx
    url = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
    if not _loopback_url(url):
        return None
    base = url.rsplit("/api/", 1)[0] if "/api/" in url else url
    try:
        r = httpx.get(base.rstrip("/") + "/api/tags", timeout=timeout, trust_env=False)
        rows = (r.json() or {}).get("models") if r.status_code == 200 else None
    except (httpx.HTTPError, ValueError, AttributeError):
        return None
    if not isinstance(rows, list):
        return None
    return [m for m in rows if isinstance(m, dict)]


def _sidecar_path(store=None) -> pathlib.Path:
    return pathlib.Path(store or STORE).expanduser() / SMALL_SIDECAR


def small_model(store=None) -> tuple:
    """G63 (FU-2511) - (the small model's tag or "", where it was read): the runtime role's setting on this machine,
    else the demo store's sidecar; neither is a tracked file, and this file names no model."""
    named = os.environ.get(SMALL_ROLE_SETTING, "").strip()
    if named:
        return named, f"the runtime role's setting ({SMALL_ROLE_SETTING})"
    try:
        side = json.loads(_sidecar_path(store).read_text(encoding="utf-8"))
        tag = str((side or {}).get("small_model") or "").strip() if isinstance(side, dict) else ""
    except (OSError, ValueError):
        tag = ""
    return (tag, f"the demo store's sidecar ({SMALL_SIDECAR})") if tag else ("", "no small model is named on this "
                                                                              "machine")


def remember_model(tag: str, store=None) -> pathlib.Path:
    """G63 (FU-2511) - `remember-model <tag>`: the small model's tag kept in the demo store's sidecar (one file, replaced
    whole), never in the repository."""
    tag = str(tag or "").strip()
    if not tag or len(tag) > 120 or any(c.isspace() for c in tag):
        raise SeedStop("a model tag is one word of at most 120 characters")
    p = _sidecar_path(store)
    if _overlaps(_real(p.parent), _real(ROOT)):
        raise SeedStop("the demo store's sidecar is never written inside the repository")
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_bytes((json.dumps({"small_model": tag}) + "\n").encode("utf-8"))      # LF on every machine (W1189)
    os.replace(tmp, p)
    return p


def demo_model() -> tuple:
    """W2708 - (the model the demo uses, why): DEMO_MODEL when it names one; else the small model read from this machine
    (small_model: the role's setting, else the demo store's sidecar; G63) when the local runtime has it installed; else the usual setting's model (OLLAMA_MODEL); else (fix481e) the installed model the platform itself
    would choose from the same list (model_resource.choose_installed: the smallest the runtime lists), so the demo and
    the platform cannot drift; with none installed, none (G20 W2507: no model name is typed), and item 2 says so."""
    named = os.environ.get("DEMO_MODEL", "").strip()
    if named:
        return named, "DEMO_MODEL names it"
    rows = installed_rows()
    have = None if rows is None else sorted({str(m.get("name") or "") for m in rows} - {""})
    small, small_from = small_model()
    if small and have is not None and small in have:
        return small, (f"the small model is installed, so the demo uses it (read from {small_from}; DEMO_MODEL "
                       f"overrides this)")
    usual = os.environ.get("OLLAMA_MODEL", "").strip()
    if usual:
        return usual, ("the usual setting names it; the small model is "
                       + ("not named on this machine" if not small else "not installed" if have is not None
                          else "not known: the local runtime did not answer"))
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from agentic_core.ai.native import model_resource as mr
    chosen = (mr.choose_installed(rows) or "").strip()
    if chosen:
        return chosen, ("the platform's own choice from the installed models (the smallest the local runtime lists; "
                        "OLLAMA_MODEL is unset; DEMO_MODEL overrides this)")
    return "", ("no model is named and the local runtime lists " + ("none" if have is not None else
                                                                     "nothing: it did not answer"))


def dotenv_can_be_kept_out() -> bool:
    """The installed python-dotenv honours PYTHON_DOTENV_DISABLED (the pinned 1.2.2 does), so the platform's
    load_dotenv reads nothing of the Owner's .env in this process."""
    try:
        from dotenv import main as dm
    except Exception:                                   # noqa: BLE001 - no dotenv: nothing loads the .env at all
        return True
    return hasattr(dm, "_load_dotenv_disabled")


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def configure(store: pathlib.Path, *, local_model: bool) -> None:
    """This process's settings only: the demo store's folders, sign-in off, the local model on or off."""
    store = _real(store)
    dotenv = _dotenv()
    for sub in SUBS:
        (store / sub).mkdir(parents=True, exist_ok=True)
    (store / BUNDLE).mkdir(parents=True, exist_ok=True)
    #  the Owner's .env is not loaded here (review 1); the local model's settings alone are taken from it (switch_refusal
    #  has refused a model address that is not this machine), and the shell's signing key and admin password are dropped
    for k in MODEL_KEYS:
        if k not in os.environ and str(dotenv.get(k) or "").strip():
            os.environ[k] = str(dotenv[k]).strip()
    for k in SECRETS:
        os.environ.pop(k, None)
    left_out(os.environ)
    os.environ.update({
        DOTENV_OFF: "1",
        "DATA_DIR": str(store / "data"),
        "WORKSTATION_DATA_DIR": str(store / "data"),
        "WORKSTATION_UEG_PATH": str(store / "data" / "ueg.json"),
        "PROJECTS_DIR": str(store / "projects"),
        "PROPOSALS_DIR": str(store / "proposals"),
        "SYNTHESIS_OUTPUT_DIR": str(store / "synth"),
        "LISTINGS_DIR": str(store / "listings"),
        #  the agent hub's three folders, which a .env may point elsewhere: the demo store's own
        "ACH_MESSAGES_DIR": str(store / "data" / "agent_messages"),
        "ACH_REGISTRY_DIR": str(store / "data" / "agent_registry"),
        "ACH_HANDOFFS_DIR": str(store / "data" / "handoffs"),
        #  the legal bundle's folder is an empty one of the demo's, and this process is marked as not the Owner's
        #  running platform, so the folder this machine names for the matter is never opened
        "LEGAL_BUNDLE_DIR": str(store / BUNDLE),
        "WORKSTATION_AUDIT_BACKEND": "1",
        #  W2704 - this process serves a demo store: the repository's own follow-up register is never shown in it
        "WORKSTATION_DEMO_STORE": "1",
        #  the Owner's decision: sign-in off in this process (single person, the Owner)
        "AUTH_ENABLED": "false",
        "PYTHONIOENCODING": "utf-8",
    })
    os.environ.pop("LEGAL_MATTER_FOLDER", None)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    if local_model:
        os.environ.pop("AI_DISABLE_LOCAL", None)
        #  W2708 - DEMO_MODEL, else the small model when it is installed, else the usual setting's (demo_model)
        model, _why = demo_model()
        if model:
            os.environ["OLLAMA_MODEL"] = model
    else:
        os.environ["AI_DISABLE_LOCAL"] = "1"


def left_out(env) -> list:
    """Review 2: the shell's keys, secrets, tokens, passwords and credentials, and its folder and file settings, taken
    out of `env` (this process's environment) by their names' shape; the names are returned, never a value."""
    import re
    out = sorted(k for k in env if k not in FILE_KEPT and not k.upper().startswith("XDG_")
                 and (re.search(SECRET_NAME, k.upper()) or re.search(FILE_NAME, k.upper())))
    for k in out:
        env.pop(k, None)
    return out


def dist_elsewhere(dist=None, port=None) -> list:
    """Review 2: an address with a port that is not this demo's, built into the pages (VITE_API_BASE_URL at build
    time sends the pages' stream socket there: the Owner's own backend on :8020, say). [] when there is none."""
    import re
    dist, port = (DIST if dist is None else dist), (PORT if port is None else port)
    found = set()
    files = [dist / "index.html"] + sorted((dist / "assets").glob("*.js")) if dist.is_dir() else []
    for f in files:
        try:
            text = f.read_bytes().decode("utf-8", "replace")
        except OSError:
            continue
        for m in re.finditer(r"(?:https?|wss?)://[A-Za-z0-9.\-\[\]:]*?:(\d{2,5})(?![0-9])", text):
            if int(m.group(1)) != port:
                found.add(m.group(0)[:80])
    return sorted(found)


def _refuse_or_go(store: pathlib.Path) -> None:
    why = store_refusal(store) or switch_refusal()
    if not why and not dotenv_can_be_kept_out():
        why = ("the installed python-dotenv cannot be told to leave the Owner's .env out of this process; install the "
               "pinned one first: pip install -r requirements.txt")
    if why:
        print(f"REFUSED: {why}. Nothing was started or written.", file=sys.stderr)
        raise SystemExit(2)


# ── no network: the seed and the check's offline leg ────────────────────────────────────────────────────────────────

_TRIED: list = []


def _loopback(address) -> bool:
    host = address[0] if isinstance(address, tuple) and address else address
    return isinstance(host, str) and (host == "testserver" or _this_machine(host))


def refuse_network() -> list:
    """Outbound network refused in this process (loopback only): a name that is not this machine's is not looked up and
    a connection elsewhere is not made, each attempt recorded; no proxy is used, so nothing is sent through one.
    Returns the list the attempts are recorded in."""
    if getattr(socket.socket, "_demo_guarded", False):
        return _TRIED
    plain_connect, plain_connect_ex, plain_create = socket.socket.connect, socket.socket.connect_ex, socket.create_connection
    plain_lookup = socket.getaddrinfo

    def getaddrinfo(host, *a, **k):
        name = host.decode("ascii", "replace") if isinstance(host, bytes) else host
        if name is not None and not _loopback(str(name)):
            _TRIED.append(str(name))
            raise socket.gaierror(socket.EAI_NONAME, "outbound network refused for the demo check")
        return plain_lookup(host, *a, **k)

    def connect(self, address):
        if not _loopback(address):
            _TRIED.append(str(address[0] if isinstance(address, tuple) else address))
            raise OSError("outbound network refused for the demo check")
        return plain_connect(self, address)

    def connect_ex(self, address):
        if not _loopback(address):
            _TRIED.append(str(address[0] if isinstance(address, tuple) else address))
            return 111
        return plain_connect_ex(self, address)

    def create_connection(address, *a, **k):
        if not _loopback(address):
            _TRIED.append(str(address[0]))
            raise OSError("outbound network refused for the demo check")
        return plain_create(address, *a, **k)

    socket.socket.connect, socket.socket.connect_ex, socket.create_connection = connect, connect_ex, create_connection
    socket.getaddrinfo = getaddrinfo
    if sys.platform == "win32":                         # review 1: Windows' asyncio connects without socket.connect
        import asyncio.windows_events as we
        plain_iocp = we.IocpProactor.connect

        def iocp_connect(self, conn, address):
            if not _loopback(address):
                _TRIED.append(str(address[0] if isinstance(address, tuple) else address))
                raise OSError("outbound network refused for the demo check")
            return plain_iocp(self, conn, address)
        we.IocpProactor.connect = iocp_connect
    socket.socket._demo_guarded = True
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        os.environ.pop(k, None)
    return _TRIED


def _client():
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    return TestClient(app)


# ── seed ────────────────────────────────────────────────────────────────────────────────────────────────────────────

class SeedStop(Exception):
    pass


def _ok(r, what: str) -> dict:
    if r.status_code >= 300:
        raise SeedStop(f"{what} was refused (HTTP {r.status_code}): {r.text[:300]}")
    return r.json()


def seed_texts() -> dict:
    """Every text the seed writes, by name (the guard screens each)."""
    return {"idea": IDEA, "name": NAME, "concept": CONCEPT, "design": DESIGN, "commercialisation": COMMERCIALISATION,
            "report": REPORT, "bank_csv": BANK_CSV, "cv": CV}


def screen_texts() -> list:
    """Findings of the repository's privacy screen over the seed's texts (with the Owner's private markers where the
    machine holds the list): [(name, kind)]; empty means nothing was found among the kinds checked."""
    from agentic_core import privacy_exposure as pe
    markers = pe.load_markers() if hasattr(pe, "load_markers") else None
    return [(name, f["kind"]) for name, text in seed_texts().items()
            for f in pe.scan_one(f"demo/{name}.txt", text.encode("utf-8"), markers=markers)]


def read_manifest(store: pathlib.Path) -> dict:
    try:
        held = json.loads((store / MANIFEST).read_bytes().decode("utf-8"))
        return held if isinstance(held, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_manifest(store: pathlib.Path, held: dict) -> None:
    tmp = store / (MANIFEST + ".tmp")
    tmp.write_bytes((json.dumps(held, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    os.replace(tmp, store / MANIFEST)


def _cache_files(folder: pathlib.Path) -> list:
    """W2708 (review 1) - the files of a Qur'an text cache that `seed --fresh` carries: the provider's fetched texts only,
    as the platform writes them (<name>.json), never a lock file, a half-written temporary file or a link."""
    if not folder.is_dir():
        return []
    return [f for f in sorted(folder.iterdir())
            if f.suffix == ".json" and not f.name.startswith(".") and not f.is_symlink() and f.is_file()]


def _rename(src: pathlib.Path, dst: pathlib.Path) -> None:
    """W2708 (review 1) - a folder renamed, tried again for a few seconds while Windows reports it in use (a virus scan
    of files just written, an Explorer window): never replacing anything, since dst is a free name."""
    for i in range(10):
        try:
            os.rename(src, dst)
            return
        except PermissionError:
            if i == 9:
                raise
            time.sleep(0.5)


def set_aside(store: pathlib.Path) -> dict:
    """W2708 - `seed --fresh`: the demo store in use is RENAMED ASIDE beside itself with the date
    (<store>.set-aside-<date>, -2, -3 ... when taken), never deleted; a new store takes its place, holding the Qur'an
    text cache the old one held (the provider's text, already fetched under its terms: the rendering's verses and the
    studio's pages; its <name>.json files only), copied file by file, each read back and compared, with no network and
    nothing typed or composed. Review 1: the copy is made FIRST, into a new folder beside the store
    (<store>.fresh-<date>[-n]); only when every file reads back the same is the old store renamed aside and the new
    folder renamed into its place, so a copy that fails (a full disk, a file that differs) or a store in use leaves the
    demo store as it was. Refused while something answers on the demo's port (its store would be in use). Returns what
    was carried ({"from": the old store's new name, "files", "bytes"}), which the seed record keeps for the check."""
    import shutil
    if port_in_use(PORT):
        raise SeedStop(f"something answers on :{PORT} (the demo backend?); stop it first, so its store is not in use. "
                       f"Nothing was renamed or written")
    if not store.exists():
        store.mkdir(parents=True)
        return {"from": "", "files": 0, "bytes": 0}
    day = time.strftime("%Y-%m-%d")

    def free(mark: str) -> pathlib.Path:
        p, n = store.with_name(f"{store.name}{mark}{day}"), 2
        while p.exists():
            p, n = store.with_name(f"{store.name}{mark}{day}-{n}"), n + 1
        return p
    new = free(FRESH)
    kept = f"the demo store was not changed, and the part-made copy is left beside it ({new.name}), not deleted"
    files = total = 0
    try:
        dst = new.joinpath(*CARRIED)
        dst.mkdir(parents=True)
        for f in _cache_files(store.joinpath(*CARRIED)):
            shutil.copyfile(f, dst / f.name)
            if (dst / f.name).read_bytes() != f.read_bytes():
                raise SeedStop(f"a file of the Qur'an text cache was not copied as it is ({f.name}); {kept}")
            files, total = files + 1, total + f.stat().st_size
    except OSError as exc:
        raise SeedStop(f"the Qur'an text cache could not be copied ({exc.__class__.__name__}); {kept}") from None
    aside = free(ASIDE)
    try:
        _rename(store, aside)
    except OSError as exc:
        raise SeedStop(f"the old demo store could not be renamed aside ({exc.__class__.__name__}); close what holds it "
                       f"open (the demo backend, a window on its folder) and run again. The demo store was not "
                       f"changed; the copy made first is left beside it ({new.name}), not deleted") from None
    try:
        _rename(new, store)
    except OSError as exc:
        try:
            _rename(aside, store)
            back = "the old demo store was put back in its place"
        except OSError:
            back = f"the old demo store is kept, renamed aside ({aside.name}): rename it back to {store.name}"
        raise SeedStop(f"the new store could not be put in place ({exc.__class__.__name__}); {back}. The copy is left "
                       f"beside it ({new.name}), not deleted") from None
    return {"from": aside.name, "files": files, "bytes": total}


def carried_missing(store: pathlib.Path, carried) -> str:
    """W2708 - '' when what `seed --fresh` copied across is all still in the store (at least as many files of the Qur'an
    text cache, holding at least as many bytes: the cache only ever adds), else the sentence why not."""
    if not isinstance(carried, dict) or not carried.get("files"):
        return ""
    have = _cache_files(store.joinpath(*CARRIED))
    if len(have) < int(carried["files"]) or sum(f.stat().st_size for f in have) < int(carried.get("bytes") or 0):
        return (f"seed --fresh copied {int(carried['files']):,} file(s) of the Qur'an text across, and only {len(have):,} "
                f"are here now; run python scripts/demo_backend.py seed --fresh again (the old store is kept aside)")
    return ""


def seed(store: pathlib.Path, carried=None) -> dict:
    """The made-up example, written through the platform's own routes in this process (no model, no network). Run it
    again and it adds nothing: each record is looked for first. W2708: `carried` (from set_aside) is kept in the seed
    record, so the check confirms the copied Qur'an text."""
    found = screen_texts()
    if found:
        raise SeedStop(f"the privacy screen found {len(found)} finding(s) in the seed's own texts: {found}")
    tried = refuse_network()
    c = _client()
    held = read_manifest(store)
    if carried is not None:
        held["carried"] = dict(carried)
    did = []
    jid = held.get("journey_id")
    if not (jid and c.get(f"/api/v1/genesis/journey/{jid}/summary").status_code == 200):
        j = _ok(c.post("/api/v1/genesis/journey", json={"problem": IDEA}), "the Genesis journey")
        jid, held["journey_id"], held["journey_no_model"] = j["journey_id"], j["journey_id"], bool(j.get("no_model"))
        held.pop("vsb_id", None)
        did.append("a Genesis journey")
        _write_manifest(store, held)
    vid = held.get("vsb_id")
    if not (vid and c.get(f"/api/v1/vsb/{vid}").status_code == 200):
        #  established from the example's own founder text (the demo's made-up input, recorded as the founder's), not
        #  from the journey's no-model text, so the plan, documents and website read as a plan and nothing waits on
        #  the model; the journey stays in Genesis's record as the idea's first run
        e = _ok(c.post("/api/v1/genesis/establish", json={
            "problem": IDEA, "name": NAME, "concept": CONCEPT, "design": DESIGN,
            "commercialisation": COMMERCIALISATION, "entity_type": "sole"}), "establishing the example business")
        vid = held["vsb_id"] = e.get("vsb_id") or (e.get("entity") or {}).get("vsb_id")
        if not vid:
            raise SeedStop("establishing the example business answered with no entity id")
        did.append("the example business, established with its plan")
        _write_manifest(store, held)
    if c.get(f"/api/v1/vsb/{vid}/website").status_code != 200:
        _ok(c.post(f"/api/v1/vsb/{vid}/website"), "the example business's website")
        did.append("its website")
    did_ids = [d.get("id") for d in (c.get("/api/v1/deliverables").json() or {}).get("deliverables", [])] \
        if c.get("/api/v1/deliverables").status_code == 200 else []
    if not (held.get("deliverable_id") and held["deliverable_id"] in did_ids):
        d = _ok(c.post("/api/v1/deliverables/produce", json={
            "type": "report", "title": "The Corner Loaf: plan summary (demo example)", "brief": IDEA,
            "domain": "enterprise", "realm": "enterprise", "content": REPORT, "vsb_id": vid}), "the plan summary document")
        held["deliverable_id"] = d.get("id")
        did.append("a plan summary document")
        _write_manifest(store, held)
    imp = _ok(c.post("/api/v1/sole-trader/ledger/import", json={"csv": BANK_CSV}), "the SAMPLE bank file")
    if imp.get("added"):
        did.append(f"{imp['added']} SAMPLE bank lines in the sole-trader ledger")
    listed = _ok(c.get("/api/v1/ingest/list"), "the careers page's uploads")
    if not any(isinstance(x, dict) and x.get("filename") == CV_NAME for x in listed):
        _ok(c.post("/api/v1/ingest/", files={"file": (CV_NAME, CV.encode("utf-8"), "text/plain")},
                   data={"category": "cv_history"}), "the example CV for the careers page")
        did.append("an example CV for the careers page")
    held.update({"what": DEMO, "seeded_at": held.get("seeded_at") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    _write_manifest(store, held)
    if tried:
        raise SeedStop(f"the seed tried the network ({len(tried)} attempt(s)); it must run offline")
    return {"added": did, "manifest": held}


# ── prepare (online, once) ──────────────────────────────────────────────────────────────────────────────────────────

PREPARE_SAYS = (
    "prepare, part 1 of 2: the named English rendering of the meanings is fetched for the search (it asks first). "
    "This part saves no Arabic.",
    "prepare, part 2 of 2: opening the three studio pages (the list of surahs, surah 1 and the verse it shows first) "
    "keeps the provider's own Qur'an text, fetched and never composed, for offline use.")


def prepare() -> int:
    """W1957b's command against the demo store, in two parts (W2708: said as exactly what each does). 1: the provider's
    own fetch of the named English rendering of the meanings, for the search (it asks first, and fetches nothing unless
    its name is typed again); it saves no Arabic. 2: what the Quran pages open first (the list of surahs, the studio's
    first surah and the page's shown verse) is opened once through the platform's own routes, which keep the
    provider's own Qur'an text in the same cache, as fetched, so the pages show it offline. Nothing is composed or
    edited."""
    from agentic_core.religious_domain import rendering_fetch as rf
    print(PREPARE_SAYS[0], flush=True)
    code = rf.main([rf.WORD])
    if code != 0:
        return code
    print(PREPARE_SAYS[1], flush=True)
    #  G156 (FU-3447): the platform asks the text's publisher only where the Owner has set QURAN_TEXT_FETCH; this command
    #  switches nothing on, so it says what to set and keeps what it can (a text already kept answers)
    from agentic_core.religious_domain import api as _rd156
    if not _rd156.text_fetch_on():
        print(f"{_rd156.TEXT_SETTING} is not set to true, so no text is fetched: only what is already kept opens. To "
              f"fetch, set {_rd156.TEXT_SETTING}=true for this run and run prepare again.", flush=True)
    c = _client()
    for path in PREPARE_OPENS:
        try:
            r = c.get(path)
            print(f"{path}: {'the provider’s text is kept for offline use' if r.status_code == 200 else f'not kept (HTTP {r.status_code})'}")
            code = code or (0 if r.status_code == 200 else 1)
        except Exception as exc:                        # noqa: BLE001 - said, and the run says it did not finish
            print(f"{path} was not opened ({exc.__class__.__name__})")
            code = 1
    return code


# ── the readiness check ─────────────────────────────────────────────────────────────────────────────────────────────

#  what each demo page asks the server when it opens (read from the pages: DashboardNew, GenesisJourney and
#  JourneySummary, EmploymentHub and ApplicationStudio, SoleTrader and SoleTraderDue, LawHub and its panels,
#  QEPReligionHub with QEPStudio, QuranCompanion and the sourced search, Settings and its panels). {vsb} and {journey}
#  are the seeded example's; {year} the ledger's year shown
PAGE_CALLS = {
    "/ (home)": ["/api/v1/projects/", "/api/v1/projects/stats/summary", "/api/v1/waiting", "/api/v1/native-ai/status"],
    "Genesis (the seeded idea)": ["/api/v1/genesis/price", "/api/v1/economy/entity-types",
                                  "/api/v1/genesis/journey/{journey}/summary", "/api/v1/vsb/{vsb}",
                                  "/api/v1/vsb/{vsb}/website", "/api/v1/business-plan?scope={vsb}",
                                  "/api/v1/deliverables"],
    "/employment": ["/api/v1/ingest/list", "/api/v1/kept/employment"],
    "/sole-trader": ["/api/v1/sole-trader/ledger", "/api/v1/sole-trader/checklist", "/api/v1/sole-trader/calendar",
                     "/api/v1/sole-trader/company-pack", "/api/v1/sole-trader/summary?tax_year={year}"],
    "/law": ["/api/v1/law/templates", "/api/v1/law/tools", "/api/v1/law/urgent", "/api/v1/law/checklists",
             "/api/v1/law/kept", "/api/v1/assets", "/api/v1/agreements"],
    "/qep (studio, sourced search, companion)": ["/api/v1/qep/status", "/api/v1/qep/suwar", "/api/v1/qep/surah/1",
                                                 "/api/v1/qep/ayah/2/1", "/api/v1/qep/translation/status", "/api/v1/qep/quran-companion",
                                                 "POST /api/v1/qep/sourced-search"],
    "Settings (Appearance)": ["/api/v1/avatar/ratifications", "/api/v1/economy/protected-entities"],
}
SEARCH_QUERY = {"query": "mercy"}
#  what the Quran pages open first, opened once by `prepare` so the cache holds it offline
PREPARE_OPENS = ("/api/v1/qep/suwar", "/api/v1/qep/surah/1", "/api/v1/qep/ayah/2/1")
ITEMS = ("1 the backend answers /health", f"2 the local model answers a short prompt within {MODEL_LIMIT_S} s",
         "3 the seeded examples are in the store", f"4 at least {LEAST_VERSES:,} verses are fetched for search",
         "5 each demo page's data calls answer", "6 nothing needs the network")


def _calls(held: dict, year: str) -> dict:
    sub = {"{vsb}": str(held.get("vsb_id") or "none-seeded"), "{journey}": str(held.get("journey_id") or "none-seeded"),
           "{year}": year}
    out = {}
    for page, calls in PAGE_CALLS.items():
        out[page] = []
        for call in calls:
            for k, v in sub.items():
                call = call.replace(k, v)
            out[page].append(call)
    return out


#  review 1: the only calls a hold may answer with sign-in off. W2702 (the Owner's rulings of 5 Dec 2026): sourced search
#  and the companion are delivered for review and answer with sign-in off on a machine that is not a production
#  deployment; on a production machine they still answer 423, listed here apart. A 423 from any other call is a FAIL.
#  review 2 - DATA, READ GENERICALLY: each call the Owner's decision lets be held, by the `what` of its row in the holds
#  register (docs/HOLDS_REGISTER.json, found by its `what`, never by an id). A 423 is HELD only from one of these calls,
#  and only while the register holds that row unreleased; a call that opens answers 200 and is counted as answered. So
#  when a later round opens a call with sign-in off, nothing here changes; when a call is no longer to be held, its
#  line is taken out of this table and nothing else.
HELD_BY_DECISION = {
    "POST /api/v1/qep/sourced-search": "the search of the sourced text",
    "/api/v1/qep/quran-companion": "the companion on the Quran pages and spoken navigation",
}


def _register_holds(what: str) -> bool:
    """Whether the holds register holds a row with this `what`, not released; False where it cannot be read whole."""
    try:
        reg = json.loads((ROOT / "docs" / "HOLDS_REGISTER.json").read_bytes().decode("utf-8"))
        return any(isinstance(r, dict) and r.get("what") == what and not r.get("released_on") for r in reg["holds"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _held_answer(status: int, body: str, call: str = "") -> bool:
    """A hold's own answer (423 with its sentence) from a call the Owner's decision holds, its hold in the register:
    held, not broken."""
    return (status == 423 and "Held" in body and call in HELD_BY_DECISION
            and _register_holds(HELD_BY_DECISION[call]))


def _ask(get, post, call: str):
    if call.startswith("POST "):
        r = post(call[5:], SEARCH_QUERY)
    else:
        r = get(call)
    return r


def _judge_pages(get, post, held: dict, year: str) -> tuple:
    """(failures, holds, passed) over every page's calls."""
    fails, holds, passed = [], [], 0
    for page, calls in _calls(held, year).items():
        for call in calls:
            try:
                status, body = _ask(get, post, call)
            except Exception as exc:                    # noqa: BLE001 - said as the call's failure
                fails.append(f"{page}: {call} did not answer ({exc.__class__.__name__})")
                continue
            if status < 300:
                passed += 1
            elif _held_answer(status, body, call):
                holds.append(f"{page}: {call} is held for this account (423): {body[:160]}")
            else:
                fails.append(f"{page}: {call} answered HTTP {status}: {body[:160]}")
    return fails, holds, passed


def _http(base: str):
    import httpx
    cl = httpx.Client(base_url=base, timeout=30.0, trust_env=False)

    def get(path):
        r = cl.get(path)
        return r.status_code, r.text

    def post(path, body):
        r = cl.post(path, json=body)
        return r.status_code, r.text
    return get, post


#  G20 review 2 - what served_model answers when the running demo backend says it was started with NO model named: with
#  no default local name in code (W2507), a backend started while the local runtime did not answer (and with no setting
#  naming one) asks no model at all, so warming one now readies nothing for it
NONE_SERVED = "(no model named)"


def served_model(get) -> str:
    """W2708 review 1 - the model the running demo backend was started with (its lifecycle answer's configured_default),
    or '' when it does not say. G20 review 2: NONE_SERVED when it answers that it was started with no model named
    (configured_default null: W2507 took the default local name out of code)."""
    try:
        status, body = get(LIFECYCLE)
        life = json.loads(body) if status == 200 else None
        said = life.get("configured_default") if isinstance(life, dict) else None
    except Exception:                                   # noqa: BLE001 - not said is not known
        return ""
    if isinstance(life, dict) and "configured_default" in life and said is None:
        return NONE_SERVED
    return said.strip() if isinstance(said, str) else ""


def _model_answers(served: str = "") -> tuple:
    """(passed, said): W2708 - the model the demo uses (demo_model: DEMO_MODEL, else the small model when it is
    installed, else the usual setting's), said first; then it is WARMED (one tiny request, up to WARM_LIMIT_S: a cold
    model on a laptop's CPU loads slowly), and then a short prompt is TIMED against MODEL_LIMIT_S. Review 1: when the
    running demo backend says it was started with another model (`served`: say, Ollama was not up when it started),
    nothing is warmed and the item FAILs, saying to restart the demo backend, since warming one model readies nothing
    for a server that asks another."""
    import httpx
    model, why = demo_model()
    if not model:
        return False, ("no local model is named (the usual setting, or DEMO_MODEL for this process), and the local "
                       "runtime lists none to choose: the platform names no default (W2507), so start Ollama with the "
                       "small model installed, or name one")
    if served == NONE_SERVED:
        return False, (f"the demo backend was started with no local model named (the local runtime did not answer "
                       f"when it started, say), but the model to use now is {model} ({why}); restart the demo backend, "
                       f"then run the check again")
    if served and served != model:
        return False, (f"the demo backend was started with the model {served}, but the model to use now is {model} "
                       f"({why}); restart the demo backend, then run the check again")
    print(f"      the model: {model} ({why})", flush=True)
    url = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
    print(f"      warming the model (one tiny request, up to {WARM_LIMIT_S} s)...", flush=True)
    t0 = time.monotonic()
    try:
        r = httpx.post(url, json={"model": model, "prompt": "Hi.", "stream": False, "keep_alive": "30m",
                                  "options": {"num_predict": 1}}, timeout=WARM_LIMIT_S, trust_env=False)
    except httpx.TimeoutException:
        return False, f"the local model {model} did not finish warming within {WARM_LIMIT_S} s"
    except httpx.HTTPError as exc:
        return False, f"no local model answers ({exc.__class__.__name__}): start Ollama, and pull the model the setting names"
    if r.status_code != 200:
        return False, f"the local model {model} answered HTTP {r.status_code} while warming (is it pulled?)"
    print(f"      warmed in {time.monotonic() - t0:.1f} s; now timing a short prompt", flush=True)
    t0 = time.monotonic()
    try:
        r = httpx.post(url, json={"model": model, "prompt": "Reply with the single word: ready.", "stream": False,
                                  "keep_alive": "30m", "options": {"num_predict": 8}},
                       timeout=MODEL_LIMIT_S, trust_env=False)
    except httpx.TimeoutException:
        return False, f"the local model {model} was warm but gave no answer within {MODEL_LIMIT_S} s"
    except httpx.HTTPError as exc:
        return False, f"no local model answers ({exc.__class__.__name__}): start Ollama, and pull the model the setting names"
    took = time.monotonic() - t0
    try:
        said = str((r.json() or {}).get("response") or "").strip()
    except ValueError:
        said = ""
    if r.status_code != 200 or not said:
        return False, f"the local model answered HTTP {r.status_code} with no text (is the model the setting names pulled?)"
    return True, f"the local model {model} answered in {took:.1f} s (limit {MODEL_LIMIT_S} s); it is now warm"


def _browser(base: str) -> tuple:
    """(state, said): each demo page loaded in chromium where Playwright is installed, with its console errors."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:                                   # noqa: BLE001 - not installed is said, never a failure
        return "SKIPPED", "Playwright is not installed here, so no page was loaded in a browser"
    paths = ["/", "/genesis", "/employment", "/sole-trader", "/law", "/qep", "/settings"]
    errors = {}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            for path in paths:
                seen = []
                pg = b.new_page()
                pg.on("console", lambda m, seen=seen: seen.append(m.text[:160]) if m.type == "error" else None)
                pg.goto(base + path, wait_until="networkidle", timeout=30_000)
                pg.close()
                if seen:
                    errors[path] = seen
            b.close()
    except Exception as exc:                            # noqa: BLE001 - a browser that could not run is said
        return "SKIPPED", f"the browser could not be run ({exc.__class__.__name__})"
    if errors:
        return "FAIL", "console errors: " + "; ".join(f"{k}: {len(v)} ({v[0]})" for k, v in errors.items())
    return "PASS", f"{len(paths)} pages loaded in chromium with no console error"


def check(store: pathlib.Path) -> int:
    """PASS or FAIL per item, then READY or NOT READY. Every item runs, whatever an earlier one found."""
    results = []

    def say(item, ok, why):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {item}: {why}", flush=True)

    base = f"http://127.0.0.1:{PORT}"
    held = read_manifest(store)
    #  the store's settings first, so nothing of the platform is read before it names the demo store; then the
    #  outbound network is refused in this process (loopback stays open: the backend and the local model are here)
    configure(store, local_model=False)
    tried = refuse_network()
    c = None
    try:
        c = _client()                                   # the platform, in this process, over the demo store
    except Exception as exc:                            # noqa: BLE001
        print(f"      the platform could not be loaded in this process ({exc.__class__.__name__})")
    # 1
    up = False
    try:
        get, post = _http(base)
        status, _ = get("/health")
        up = status == 200
        say(ITEMS[0], up, f"{base}/health answered HTTP {status}")
    except Exception as exc:                            # noqa: BLE001
        say(ITEMS[0], False, f"nothing answers at {base} ({exc.__class__.__name__}); start the demo backend first")
    # 2
    try:
        #  W2708 review 1 - the model the running backend was started with, so the one warmed is the one it asks
        say(ITEMS[1], *_model_answers(served=served_model(get) if up else ""))
    except Exception as exc:                            # noqa: BLE001 - the rest still run
        say(ITEMS[1], False, f"the local model could not be asked ({exc.__class__.__name__})")
    # 3, 4, 6 read the store in this process, the network refused
    missing = []
    if not held:
        missing.append(f"no seed record ({MANIFEST}); run: python scripts/demo_backend.py seed")
    elif c is None:
        #  review 1: the manifest alone is not the store; with no platform to read it, the item cannot pass
        missing.append("the platform could not be loaded, so the store was not read")
    else:
        for what, path in (("the Genesis journey", f"/api/v1/genesis/journey/{held.get('journey_id')}/summary"),
                           ("the example business", f"/api/v1/vsb/{held.get('vsb_id')}"),
                           ("its website", f"/api/v1/vsb/{held.get('vsb_id')}/website"),
                           ("its plan summary document", f"/api/v1/deliverables/{held.get('deliverable_id')}")):
            if c.get(path).status_code != 200:
                missing.append(f"{what} is not in the store")
        ledger = c.get("/api/v1/sole-trader/ledger")
        if ledger.status_code != 200 or not any("SAMPLE" in str(ln.get("description")) for ln in ledger.json().get("lines", [])):
            missing.append("the SAMPLE bank lines are not in the sole-trader ledger")
        listed = c.get("/api/v1/ingest/list")
        if listed.status_code != 200 or not any(isinstance(x, dict) and x.get("filename") == CV_NAME for x in listed.json()):
            missing.append("the example CV is not in the careers page's uploads")
    say(ITEMS[2], not missing, "; ".join(missing) or "the journey, the business with its plan, website and document, "
                                                    "the SAMPLE ledger lines and the example CV are all there")
    try:
        from agentic_core.religious_domain import rendering_fetch as rf
        n = rf.held_total()
        #  W2708 - what `seed --fresh` copied across is confirmed: as many files, holding as many bytes, are here
        short = carried_missing(store, held.get("carried"))
        say(ITEMS[3], n >= LEAST_VERSES and not short, f"{n:,} of {VERSES:,} verses are held for search"
            + ("" if n >= LEAST_VERSES else "; run once, online: python scripts/demo_backend.py prepare")
            + (f"; {short}" if short else (f"; the {held['carried']['files']:,} files seed --fresh copied across are "
                                           f"all here" if isinstance(held.get("carried"), dict)
                                           and held["carried"].get("files") else "")))
    except Exception as exc:                            # noqa: BLE001
        say(ITEMS[3], False, f"the verses held could not be counted ({exc.__class__.__name__})")
    year = TAX_YEAR
    if c is not None:
        try:
            year = c.get("/api/v1/sole-trader/ledger").json().get("tax_year_shown") or year
        except Exception:                               # noqa: BLE001 - the default year is asked
            pass
    # 5 against the running backend, with the browser where it is installed
    holds_all = []
    if up:
        fails, holds, passed = _judge_pages(get, post, held, year)
        holds_all = holds
        state, said = _browser(base)
        if state == "FAIL":
            fails.append(said)
        away = dist_elsewhere()
        if away:
            fails.append(f"the built pages name another address for the platform ({', '.join(away)}); build them "
                         f"again with VITE_API_BASE_URL unset")
        say(ITEMS[4], not fails, (f"{passed} calls answered" + (f"; {len(holds)} held" if holds else "")
                                  + (f"; FAILED: {' | '.join(fails)}" if fails else "") + f"; browser {state}: {said}"))
    else:
        say(ITEMS[4], False, "the backend does not answer, so no page's calls were made")
    # 6 the same calls in this process, outbound network refused
    if c is not None:
        def lget(path):
            r = c.get(path)
            return r.status_code, r.text

        def lpost(path, body):
            r = c.post(path, json=body)
            return r.status_code, r.text
        fails, holds, passed = _judge_pages(lget, lpost, held, year)
        if not up:
            holds_all = holds
        bad = fails + ([f"{len(tried)} outbound connection(s) were tried ({', '.join(sorted(set(tried)))[:200]})"]
                       if tried else [])
        say(ITEMS[5], not bad, (f"with outbound network refused, {passed} calls answered and none tried the network"
                                if not bad else "; ".join(bad)))
    else:
        say(ITEMS[5], False, "the platform could not be loaded, so nothing was asked with the network refused")
    for h in holds_all:
        print(f"HELD  {h}")
    if not results[1]:
        print(f"      {MODEL_MEANS}")                    # W2708 - what NOT READY because of the model means
    ready = all(results)
    if not ready and results[1:2] == [False] and all(results[:1] + results[2:]):
        print("NOT READY because of the model only (item 2): the demo still runs, and its steps use the built-in "
              "fallback and say so")
        return 1
    print(("READY" if ready else "NOT READY") + (f" ({len(holds_all)} call(s) held for this account: sign-in is off, "
                                                   f"on a production machine, where a held feature opens for no one)"
                                                   if holds_all else ""))
    return 0 if ready else 1


# ── serve ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def serve(store: pathlib.Path) -> int:
    if port_in_use(PORT):
        print(f"REFUSED: something already answers on :{PORT}; stop it first, or set DEMO_PORT.", file=sys.stderr)
        return 2
    if not (DIST / "index.html").is_file():
        print(f"REFUSED: the built pages are missing ({DIST.relative_to(ROOT).as_posix()}). Build them once: {BUILD}.",
              file=sys.stderr)
        return 2
    away = dist_elsewhere()
    if away:
        print(f"REFUSED: the built pages name another address for the platform ({', '.join(away)}), so a page would "
              f"talk to a backend that is not the demo's. Build them again with VITE_API_BASE_URL unset: {BUILD}.",
              file=sys.stderr)
        return 2
    gone = len(left_out(dict(os.environ)))
    configure(store, local_model=True)
    import uvicorn
    print(f"demo backend: store {store} · http://127.0.0.1:{PORT} · sign-in off for this process · local model on"
          + f" ({os.environ.get('OLLAMA_MODEL') or 'none named'}: {demo_model()[1]})"
          + (f" · {gone} key or file setting(s) of the shell left out" if gone else ""), flush=True)
    uvicorn.run("agentic_core.app_mvp:app", host="127.0.0.1", port=PORT, reload=False, log_level="warning")
    return 0


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    what = args[0] if args else "serve"
    for stream in (sys.stdout, sys.stderr):             # review 1: a Windows console or pipe never stops a line it
        try:                                            # cannot show (a page's answer may carry any character)
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    fresh = args[1:] == ["--fresh"] and what == "seed"   # W2708
    remember = what == "remember-model" and len(args) == 2       # G63 (FU-2511)
    if what not in ("serve", "seed", "prepare", "check", "remember-model") or (args[1:] and not (fresh or remember)):
        print("usage: python scripts/demo_backend.py [serve | seed [--fresh] | prepare | check | remember-model <tag>]",
              file=sys.stderr)
        return 2
    _refuse_or_go(STORE)
    if remember:
        try:
            print(f"remembered: the small model's tag is kept in {remember_model(args[1], _real(STORE))}")
        except SeedStop as exc:
            print(f"NOT REMEMBERED: {exc}.", file=sys.stderr)
            return 1
        return 0
    store = _real(STORE)                                # review 1: the folder itself, past any link or junction
    carried = None
    if fresh:
        try:
            carried = set_aside(store)
        except SeedStop as exc:
            print(f"NOT SEEDED: {exc}.", file=sys.stderr)      # review 1: what was and was not changed, said by it
            return 1
    if what == "serve":
        return serve(store)
    if what == "check":
        return check(store)
    configure(store, local_model=False)
    if what == "prepare":
        return prepare()
    try:
        out = seed(store, carried=carried)
    except SeedStop as exc:
        print(f"NOT SEEDED: {exc}. What was written before the stop is kept; run seed again.", file=sys.stderr)
        return 1
    print("seeded: " + (", ".join(out["added"]) if out["added"] else "nothing new; the example was already there")
          + f". Store: {store}")
    if carried is not None and carried.get("from"):
        print(f"fresh: the old demo store was renamed aside, not deleted ({carried['from']}); "
              f"{carried['files']:,} file(s) of the Qur'an text it had already fetched were copied across (no network)")
    elif carried is not None:
        print("fresh: there was no demo store yet, so a new one was made and nothing was copied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
