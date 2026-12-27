"""THE PRIVACY FACTS, MEASURED FROM THE TREE (W1746, merged round M14; P4.2).

    python -m agentic_core.privacy_facts            # writes docs/PRIVACY_FACTS.json from the tree
    python -m agentic_core.privacy_facts --check    # exit 1 on any difference, naming the fact; 2 if it examined nothing

The privacy notice draft leaves three things to the Owner: whether the server's request log keeps network addresses,
for how long, and whether it is sent to the hosting provider's logging service; whether recitation audio plays in the
browser straight from the publisher's service; and what the app saves in the browser. Each is answered here FROM THE
TREE, never typed: the image's command (Dockerfile), the release machine's start script (deploy/gcp/startup.sh: the
containers' log options, the front's Caddyfile, the forwarded-address setting), the deployment guide's keys, the
request log's filter (agentic_core/access_log.py), the pages' loads from other hosts (apps/workstation-superapp/public
and every index.html), the recitation player (qep/ReferencePlayer.tsx, W1774) and its sentence (religious_domain/api.py), the
publishers the server fetches from, and the browser-storage keys with the files that write them. Where the tree
cannot say, the fact says "not in the tree: for the Owner to confirm on the machine" with the read-only check.

No fact is a legal judgement: whether browser storage needs consent is the solicitor's question. Not an HTTP route.
A publisher whose hosts a register row of docs/SOURCES.json lists is named by that row, not by its hosts.
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = "docs/PRIVACY_FACTS.json"
NOT_IN_TREE = "not in the tree: for the Owner to confirm on the machine"
APP = "apps/workstation-superapp"
#  the publishers' fetch sites (W1746 L6): the server's own request to a content publisher
PUBLISHER_FILES = ("agentic_core/legal/guidance.py", "agentic_core/legal/statute.py", "agentic_core/legal/judgment.py",
                   "agentic_core/religious_domain/api.py", "agentic_core/religious_domain/quran_foundation.py",
                   #  W1957b - the Owner's command that fetches the named rendering whole into the routes' cache
                   "agentic_core/religious_domain/rendering_fetch.py")
#  review 2 (2026-11-29): an unquoted src= or href= is a load too, as the guard's own pattern reads it
_LOAD = re.compile(r"""<script[^>]+src\s*=\s*["']?(?:https?:)?//|<link[^>]+href\s*=\s*["']?(?:https?:)?//|"""
                   r"""@import\s+(?:url\()?["']?(?:https?:)?//|url\(\s*["']?(?:https?:)?//""", re.I)
_SET = re.compile(r"\b(localStorage|sessionStorage)\s*\.\s*setItem\(\s*([^,]+?)\s*,")
#  W1776 (merged round M29) - a cache opened, a database opened, a service worker registered: each by its name
_OPEN = re.compile(r"\b(caches|indexedDB)\s*\.\s*open\(\s*([^,)]+?)\s*[,)]")
_WORKER = re.compile(r"\bserviceWorker\s*\.\s*register\(\s*([^,)]+?)\s*[,)]")


class Unread(Exception):
    """A file the facts are read from is not in the tree."""


def _read(root: pathlib.Path, rel: str) -> str:
    p = root / rel
    if not p.is_file():
        raise Unread(rel)
    return p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


def _const(root: pathlib.Path, rel: str, name: str) -> Any:
    for n in ast.walk(ast.parse(_read(root, rel))):
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            if all(isinstance(x, (ast.Constant, ast.BinOp, ast.operator)) for x in ast.walk(n.value)):
                #  a literal, or arithmetic over literals (15 * 60): nothing else is evaluated
                return eval(compile(ast.Expression(n.value), rel, "eval"), {"__builtins__": {}})  # noqa: S307
            return ast.literal_eval(n.value)
    raise Unread(f"{rel}: {name}")


def _run_text(text: str, rel: str) -> Dict[str, Any]:
    ns: Dict[str, Any] = {"__name__": "_privacy_facts_" + rel.replace("/", "_").replace(".", "_")}
    exec(compile(text, rel, "exec"), ns)          # noqa: S102 - the tree's own filter module, run to measure it
    return ns


def _cut_measured(root: pathlib.Path) -> Optional[Tuple[int, int]]:
    """Review 2 (2026-11-29): the request log filter of THIS tree, run over uvicorn's record shape (documentation
    addresses built at run time), not read from its install line: the prefixes it keeps of an IPv4 and an IPv6 address,
    or None when it keeps a whole address, a query string or a 6to4 address's embedded IPv4, or cannot be run. Before
    this, a filter changed to keep more still measured as cut short, and --check passed."""
    import ipaddress
    import logging
    import types
    rel = "agentic_core/access_log.py"
    if not (root / rel).is_file():
        return None
    try:
        #  read as every other file here is (_read), and run in a namespace of its own: the tree's text, not this
        #  process's imported module, so --root measures the tree it names
        mod = types.SimpleNamespace(**_run_text(_read(root, rel), rel))
        v4, v6 = ".".join(["203", "0", "113", "77"]), ":".join(["2001", "db8", "1234", "5678", "9", "a", "b", "c"])
        six = ":".join(["2002", "cb00", "714d", "", "1"])
        said = []
        for client in (f"{v4}:51234", f"[{v6}]:443", f"{v6}:443", f"{six}:443"):
            rec = logging.LogRecord("uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
                                    (client, "GET", "/p?who=x", "1.1", 200), None)
            mod.AddressCutShort().filter(rec)
            said.append(rec.getMessage())
        nets = [m.split(" - ", 1)[0] for m in said]
        if any("?" in m or "who=x" in m for m in said) or v4 in said[0] or "cb00:714d" in said[3] or v4 in said[3]:
            return None
        n4, n6a, n6b = (ipaddress.ip_network(x) for x in nets[:3])
        if n6a != n6b or n4.version != 4 or n6a.version != 6 or ipaddress.ip_address(v4) not in n4 or (
                ipaddress.ip_address(v6) not in n6a):
            return None
        return n4.prefixlen, n6a.prefixlen
    except Exception:                         # noqa: BLE001 - a filter that cannot be run is not measured as cutting
        return None


def request_log(root: pathlib.Path) -> Dict[str, Any]:
    docker = _read(root, "Dockerfile")
    cmd = [ln for ln in docker.splitlines() if ln.startswith("CMD ")]
    start = _read(root, "deploy/gcp/startup.sh")
    caddy = start.split("front_caddyfile() {", 1)[1].split("\n}", 1)[0] if "front_caddyfile() {" in start else ""
    opts = re.findall(r"--log-opt max-size=(\w+) --log-opt max-file=(\d+)", start)
    app = _read(root, "agentic_core/app_mvp.py")
    cut = _cut_measured(root)
    filtered = "_access_log.install()" in app and cut is not None and cut[0] <= 24 and cut[1] <= 48
    size, files = (opts[0] if opts else (None, None))
    return {
        "what": (f"one line per request: the client's network (IPv4 cut to /{cut[0]}, IPv6 to /{cut[1]}), the method, "
                 f"the path without its query string, the HTTP version and the status" if filtered else
                 "one line per request: the client's full address and port, the method, the path with its query "
                 "string, the HTTP version and the status"),
        "access_log_on": bool(cmd) and "uvicorn" in cmd[-1] and "--no-access-log" not in cmd[-1],
        "address_is_the_persons": "FORWARDED_ALLOW_IPS" in start,
        "address_basis": ("behind the release machine's front the platform takes the address the front forwards "
                          "(FORWARDED_ALLOW_IPS is the front's own), so the address logged is the person's device's"),
        "address_cut_short": filtered,
        "where": "the platform container's standard output, kept by Docker's log driver on the machine",
        "log_driver": "Docker's default (no --log-driver is set in the tree): json-file unless the machine's Docker is "
                      "set otherwise, which is " + NOT_IN_TREE,
        "containers_with_log_options": len(opts),
        "max_size": size, "max_file": int(files) if files else None,
        "how_long": (f"up to {files} files of {size} each per container, with no time limit; each machine start stops "
                     f"and removes both containers, which deletes their logs" if opts else NOT_IN_TREE),
        "removed_at_start": "docker stop caddy workstation" in start and "docker rm caddy workstation" in start,
        "front_logs": ("no: the Caddyfile the start script writes has no log directive" if caddy and not re.search(
            r"\blog\b", caddy) else "the Caddyfile has a log directive"),
        "front_log_basis": "what Caddy does with no log directive: its documentation page not read in this round",
        "read_from": ["Dockerfile (CMD)", "deploy/gcp/startup.sh (start_front, front_caddyfile, main)",
                      "agentic_core/access_log.py (AddressCutShort, run over the record shape)",
                      "agentic_core/app_mvp.py (the install line)"],
    }


def logging_agent(root: pathlib.Path) -> Dict[str, Any]:
    start, guide = _read(root, "deploy/gcp/startup.sh"), _read(root, "docs/DEPLOYMENT.md")
    m = re.search(r"gcloud compute instances create (\S+) --zone=(\S+)", guide)
    name, zone = (m.group(1), m.group(2)) if m else ("MACHINE", "ZONE")
    return {
        "what": "whether the hosting provider's logging agent ships the containers' logs to its logging service",
        "set_by_the_tree": "google-logging-enabled" in start or "google-logging-enabled" in guide,
        "state": ("not set by the tree; whether the machine's metadata turns it on is read on the machine: "
                  + NOT_IN_TREE),
        "machine_account_may_write_logs": "roles/logging.logWriter" in guide,
        "owner_check": (f"gcloud compute instances describe {name} --zone={zone} "
                        f"--format=\"value(metadata.items[].key)\" (read only: lists the metadata keys; "
                        f"google-logging-enabled absent or false means the agent is off)"),
        "basis": "what the provider's machine image does with the key unset: its documentation page not read in this round",
        "read_from": ["deploy/gcp/startup.sh", "docs/DEPLOYMENT.md (the machine's name and zone, the Logs Writer role)"],
    }


def platform_stores(root: pathlib.Path) -> Dict[str, Any]:
    app, core = _read(root, "agentic_core/app_mvp.py"), _read(root, "agentic_core/auth/core.py")
    window = _const(root, "agentic_core/auth/core.py", "ATTEMPT_WINDOW_S") if "ATTEMPT_WINDOW_S" in core else None
    return {
        "what": "what the platform's own stores keep of an address",
        "horizon_membrane": ("method, path, status and time; no address" if "async def _horizon_observe" in app
                             else NOT_IN_TREE),
        "failed_sign_ins": (f"counted by name and address in process memory for {int(window) // 60} minutes, lost at "
                            f"a restart; never written" if window and "_ATTEMPTS: dict = {}" in core else NOT_IN_TREE),
        "data_complaints": _data_complaints(root, window),
        "read_from": ["agentic_core/app_mvp.py (_horizon_observe)", "agentic_core/auth/core.py (_ATTEMPTS, ATTEMPT_WINDOW_S)",
                      "agentic_core/support/data_complaints.py (make)", "agentic_core/api/data_complaints.py"],
    }


def _data_complaints(root: pathlib.Path, window: Any) -> str:
    """G176 (FU-3489) - what is kept of a complaint anyone makes about their data, read from the record its store
    writes: the fact names each field, so a field added there changes this fact and the check says so."""
    store = root / "agentic_core/support/data_complaints.py"
    if not store.is_file() or not window:
        return NOT_IN_TREE
    made = next((n for n in ast.walk(ast.parse(store.read_text(encoding="utf-8")))
                 if isinstance(n, ast.FunctionDef) and n.name == "make"), None)
    held = next((n for n in ast.walk(made) if isinstance(n, ast.Dict)
                 and any(isinstance(k, ast.Constant) and k.value == "key_sha256" for k in n.keys)), None) if made else None
    if held is None:
        return NOT_IN_TREE
    fields = ", ".join(str(getattr(k, "value", "?")) for k in held.keys)
    return (f"a complaint about how data is used (data_complaints.json) is kept as: {fields}; no network address and no "
            f"account of the person; the address (or, signed in, the account's name) is counted in process memory for "
            f"{int(window) // 60} minutes, then dropped when the next try by anyone is counted; lost at a restart")


def _index_pages(root: pathlib.Path) -> List[pathlib.Path]:
    """Every index.html of the apps (and the root's), node_modules, builds and caches left out (links not followed)."""
    import os
    out = [root / "index.html"] if (root / "index.html").is_file() else []
    for top, dirs, names in os.walk(root / "apps"):
        dirs[:] = [d for d in dirs if d not in ("node_modules", "dist", ".git", ".vite", "coverage")
                   and not os.path.islink(os.path.join(top, d))]
        if "index.html" in names:
            out.append(pathlib.Path(top) / "index.html")
    return sorted(out)


def third_party_loads(root: pathlib.Path) -> Dict[str, Any]:
    pub = root / APP / "public"
    if not (root / APP / "index.html").is_file():
        raise Unread(f"{APP}/index.html")
    #  public/ may be absent (W1746 removed its one file, and git keeps no empty folder): then it holds nothing
    files = sorted(p for p in pub.rglob("*") if p.is_file()) if pub.is_dir() else []
    files += _index_pages(root)
    #  review 1 (2026-11-29): the page code too (tests and fixtures left out), so the fonts and pdf.js's worker are
    #  read, not typed
    src = root / APP / "src"
    if not src.is_dir():
        raise Unread(f"{APP}/src")
    code = sorted(p for p in src.rglob("*") if p.is_file() and p.suffix.lower() in (".ts", ".tsx", ".js", ".jsx", ".css")
                  and ".test." not in p.name and "__tests__" not in p.parts)
    files += code
    found = []
    for p in files:
        if p.suffix.lower() in (".html", ".htm", ".css", ".js", ".jsx", ".ts", ".tsx", ".svg", ".webmanifest", ".json",
                                ".txt", ".xml"):
            if _LOAD.search(p.read_text(encoding="utf-8", errors="replace")):
                found.append(p.relative_to(root).as_posix())
    css = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in code if p.suffix.lower() == ".css")
    ts = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in code if p.suffix.lower() != ".css")
    font_from_another_host = bool(re.search(r"@font-face[^}]*url\(\s*[\"']?(?:https?:)?//", css, re.I | re.S))
    worker_bundled = bool(re.search(r"pdf\.worker[\w.]*\?url['\"]", ts)) and not re.search(
        r"workerSrc\s*=\s*[\"'`](?:https?:)?//", ts)
    return {"what": "a script, stylesheet or font a page loads from another host",
            "files_examined": len(files), "pages_that_load_from_another_host": found,
            "stale_demonstration_page_present": (pub / "embed-test.html").exists(),
            "fonts": ("no stylesheet of the page code loads a font from another host" if not font_from_another_host
                      else "a stylesheet of the page code loads a font from another host"),
            "pdf_worker": ("pdf.js's worker is bundled (imported by the page code as a file of the build)"
                           if worker_bundled else "pdf.js's worker is not shown bundled by the page code"),
            "links": "links to other sites are navigations the person chooses, not loads",
            "read_from": [f"{APP}/public/ (every file)", "every index.html of the apps, node_modules and builds left out",
                          f"{APP}/src (the page code: .ts, .tsx, .js, .jsx and .css, tests left out)"]}


def recitation_audio(root: pathlib.Path) -> Dict[str, Any]:
    #  W1774 (merged round M24) - the one player, on the review card and the hidden-verse card
    studio = _read(root, f"{APP}/src/components/qep/ReferencePlayer.tsx")
    tag = re.search(r"<audio\b[^>]*>", studio)
    return {"what": "the recitation player's audio, the one load from another party into the browser",
            "source": "the address the Quran Foundation's API returned (register row quran-foundation-developer-terms)",
            "preload": (re.search(r'preload="(\w+)"', tag.group(0)).group(1) if tag and 'preload="' in tag.group(0)
                        else None),
            "loaded_before_play": not (tag and 'preload="none"' in tag.group(0)),
            "proxied_by_the_server": False,
            "who_sees_the_address": "the publisher's audio service sees the device's network address when play is pressed",
            "sentence_before_play": _const(root, "agentic_core/religious_domain/api.py", "AUDIO_PLAY_SENTENCE"),
            "shown_beside_the_player": 'data-testid="listen-play-notice"' in studio and "{listen.play_notice}" in studio,
            "served_when": "only where the foundation's credentials are set; otherwise the route answers 503",
            "read_from": [f"{APP}/src/components/qep/ReferencePlayer.tsx (the audio element; the review card and the hidden-verse card both use it)",
                          "agentic_core/religious_domain/api.py (recitation_audio, AUDIO_PLAY_SENTENCE)"]}


def fetched_by_the_server(root: pathlib.Path) -> List[Dict[str, Any]]:
    rows = json.loads(_read(root, "docs/SOURCES.json"))["rows"]
    by_host = {h: r["id"] for r in rows for h in (r.get("hosts") or [])}
    out = []
    for rel in PUBLISHER_FILES:
        text = _read(root, rel)
        if "httpx" not in text:
            continue
        hosts = sorted(set(re.findall(r"https://([A-Za-z0-9.-]+)", text)))
        named = sorted({by_host[h] for h in hosts if h in by_host})
        out.append({"file": rel,
                    "hosts": [h for h in hosts if h not in by_host],
                    "register_rows_whose_hosts_it_fetches": named,
                    "receives": "the server's request; no person's address or words"})
        #  G156 (FU-3447) - a page load can cause this one, so when it happens and what governs it are facts too, read
        #  from the module: its setting, that every request passes the one door, and the pause after a text not given
        setting = re.search(r'^TEXT_SETTING = "([A-Z_]+)"$', text, re.M)
        if setting:
            pause = re.search(r"^ASK_AGAIN_S = (\d+)$", text, re.M)
            if text.count("httpx.AsyncClient(") != 1 or not pause:
                raise Unread(f"{rel}: more than one place asks the publisher, or no pause is stated")
            out[-1].update(
                setting=setting.group(1), setting_by_default="off: only the exact word true, set on the machine, turns it on",
                asked_when="a page or a tool shows a text this machine does not keep yet and the setting is on",
                sends="a chapter or verse number and an edition's name",
                asked_again=f"never once kept; a text not given, not for {int(pause.group(1)) // 60} minutes")
    return out


def browser_storage(root: pathlib.Path) -> Dict[str, Any]:
    src = root / APP / "src"
    if not src.is_dir():
        raise Unread(f"{APP}/src")
    found: Dict[Tuple[str, str], set] = {}
    for p in sorted(src.rglob("*")):
        if p.suffix not in (".ts", ".tsx") or ".test." in p.name or "__tests__" in p.parts:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        consts = dict(re.findall(r"""(?:export\s+)?const\s+([A-Z_][A-Z0-9_]*)\s*=\s*['"]([^'"]+)['"]""", text))
        for kind, arg in _SET.findall(text):
            key = _key(arg.strip(), consts)
            found.setdefault((kind, key), set()).add(p.relative_to(root).as_posix())
    store = {"localStorage": [], "sessionStorage": []}
    for (kind, key), writers in sorted(found.items()):
        store[kind].append({"key": key, "written_by": sorted(writers)})
    store.update(_device_stores(root, src))
    server = [p.relative_to(root).as_posix() for p in sorted((root / "agentic_core").rglob("*.py"))
              if "__pycache__" not in p.parts and p.name != "privacy_facts.py" and re.search(r"set_cookie\(|Set-Cookie", p.read_text(
                  encoding="utf-8", errors="replace"))]
    pages = sorted({p.relative_to(root).as_posix() for p in src.rglob("*") if p.suffix in (".ts", ".tsx")
                    and ".test." not in p.name and "document.cookie" in p.read_text(encoding="utf-8", errors="replace")})
    return {"what": "what the app keeps in the browser", **store,
            "cookies": {"set_by_the_server": server, "written_by_a_page": pages},
            "keys_basis": ("each key is read from the setItem call that writes it in page code (tests left out); a "
                           "key ending in * is a prefix the page completes; a new key is a difference --check reports"),
            "consent_basis": "whether any of this needs consent is the solicitor's question, not a fact measured here"}


def _device_stores(root: pathlib.Path, src: pathlib.Path) -> Dict[str, Any]:
    """W1776 (merged round M29) - the caches and IndexedDB databases page code and public/ open, and the service
    workers page code registers, each by its name with the files that open or register it (tests left out)."""
    files = [p for p in sorted(src.rglob("*")) if p.suffix in (".ts", ".tsx") and ".test." not in p.name
             and "__tests__" not in p.parts]
    pub = root / APP / "public"
    files += sorted(p for p in pub.rglob("*.js") if p.is_file()) if pub.is_dir() else []
    opened: Dict[Tuple[str, str], set] = {}
    workers: Dict[str, set] = {}
    for p in files:
        text = p.read_text(encoding="utf-8", errors="replace")
        consts = dict(re.findall(r"""(?:export\s+)?const\s+([A-Z_][A-Z0-9_]*)\s*=\s*['"]([^'"]+)['"]""", text))
        rel = p.relative_to(root).as_posix()
        for kind, arg in _OPEN.findall(text):
            opened.setdefault((kind, _key(arg.strip(), consts)), set()).add(rel)
        for arg in _WORKER.findall(text):
            workers.setdefault(_key(arg.strip(), consts), set()).add(rel)
    return {"caches": [{"name": n, "opened_by": sorted(w)} for (k, n), w in sorted(opened.items()) if k == "caches"],
            "indexedDB": [{"name": n, "opened_by": sorted(w)} for (k, n), w in sorted(opened.items()) if k == "indexedDB"],
            "service_workers": [{"script": s, "registered_by": sorted(w)} for s, w in sorted(workers.items())],
            "device_stores_basis": ("each cache, database and worker is read from the call that opens or registers it "
                                    "in page code and public/ (tests left out); a new one is a difference --check "
                                    "reports")}


#  G185 (FU-3512) - THE BROWSER'S OWN SPEECH ENGINES. A browser may turn a voice into words, or read words aloud, by a
#  service of its maker: the browser's act, which no page can see. THE RECORD of the page files that may name either
#  engine (one), of the files that open one through it, and of the file that shows where the voice or the words go
#  beside each control. A file found and not recorded here is a finding, whatever docs/PRIVACY_FACTS.json holds.
SPEECH_MODULE = f"{APP}/src/lib/browserSpeech.ts"
SPEECH_HEARS = {f"{APP}/src/components/DictateButton.tsx": f"{APP}/src/components/DictateButton.tsx",
                f"{APP}/src/pages/enterprise/VSBCockpit.tsx": f"{APP}/src/pages/enterprise/VSBCockpit.tsx"}
SPEECH_READS = {f"{APP}/src/hooks/useAvatarSession.ts": f"{APP}/src/components/avatar/ConversationPanel.tsx",
                f"{APP}/src/pages/enterprise/VSBCockpit.tsx": f"{APP}/src/pages/enterprise/VSBCockpit.tsx"}
SPEECH_CLOSED = {"/religion", "/qep", "/children", "/care", "/law", "/safeguarding"}
_SPEECH_NAME = re.compile(r"\b\w*(?:SpeechRecognition|[sS]peechSynthesis)\w*")


def _page_files(root: pathlib.Path) -> List[pathlib.Path]:
    """Every page file the app or a package ships: its code, its public scripts and its page (tests left out)."""
    out = []
    for top in ("apps", "packages"):
        for p in sorted((root / top).rglob("*")) if (root / top).is_dir() else []:
            if p.suffix in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".html") and p.is_file() and ".test." not in p.name \
                    and not {"node_modules", "dist", "__tests__"} & set(p.parts):
                out.append(p)
    return out


def browser_speech(root: pathlib.Path) -> Dict[str, Any]:
    module = _read(root, SPEECH_MODULE)
    names, hears, reads = [], [], []
    for p in _page_files(root):
        text, rel = p.read_text(encoding="utf-8", errors="replace"), p.relative_to(root).as_posix()
        if _SPEECH_NAME.search(text):
            names.append(rel)
        if rel != SPEECH_MODULE and re.search(r"\bopenRecogniser\b", text):      # review 1: under any other name too
            hears.append(rel)
        if rel != SPEECH_MODULE and re.search(r"\breadAloud\b", text):
            reads.append(rel)
    said = {n: "".join(re.findall(r"'([^']*)'", m.group(1))) for n in ("HEARD_ELSEWHERE", "READ_ELSEWHERE",
            "READ_ON_DEVICE", "READ_NOT_HERE", "NO_BROWSER_VOICE")
            if (m := re.search(rf"export const {n} = (.*?);\n", module, re.S))}
    lists = {n: re.findall(r"'([^']+)'", m.group(1)) for n in ("CLOSED_PAGES", "CLOSED_SUBJECTS")
             if (m := re.search(rf"export const {n} = \[(.*?)\]", module))}
    return {"what": ("the browser's own speech engines, opened by a page: a browser may send the voice, or the words it "
                     "reads aloud, to the company that makes it, perhaps in another country; the platform never "
                     "receives the voice, and cannot see where the browser sent it"),
            "other_party": "the maker of the person's browser (whichever browser they use)",
            "off_until": "the person presses the control; the sentence is beside it before that",
            "named_by": names, "voice_to_words": hears, "words_to_voice": reads,
            "closed_pages": lists.get("CLOSED_PAGES", []), "closed_subjects": lists.get("CLOSED_SUBJECTS", []),
            "said_beside_the_control": said,
            "on_this_device_said_only_when": "the browser marks the voice it reads with as local; of the microphone, never",
            "read_from": [SPEECH_MODULE, "agentic_core/privacy_facts.py SPEECH_HEARS and SPEECH_READS"]}


def speech_findings(root: pathlib.Path = ROOT) -> List[str]:
    """What the record of speech files does not hold, or a control that does not say where the voice or words go."""
    d, out = browser_speech(root), []
    for rel in d["named_by"]:
        if rel != SPEECH_MODULE:
            out.append(f"{rel} names the browser's speech engine itself: only {SPEECH_MODULE} may")
    if re.search(r"\.\s*available\b|\bprocessLocally\s*[:=]", _code(_read(root, SPEECH_MODULE))):   # review 1
        out.append(f"{SPEECH_MODULE} asks the browser whether it hears on the device: that closes the page in some browsers")
    for kind, found, record, said in (("voice into words", d["voice_to_words"], SPEECH_HEARS, "HEARD_ELSEWHERE"),
                                      ("words into voice", d["words_to_voice"], SPEECH_READS, "READ_ELSEWHERE")):
        out += [f"{rel} opens the browser's {kind} and is not on the record" for rel in found if rel not in record]
        out += [f"{rel} is on the record for {kind} and opens nothing" for rel in record if rel not in found]
        out += [f"{shows} does not show where the {kind} may be done" for shows in sorted(set(record.values()))
                if len(re.findall(rf"\b{said}\b", _read(root, shows))) < 2]        # imported and drawn
    missing = SPEECH_CLOSED - set(d["closed_pages"])
    out += [f"{p} is not closed to the browser's recogniser" for p in sorted(missing)]
    if len(d["said_beside_the_control"]) != 5:
        out.append(f"{SPEECH_MODULE} does not hold its five sentences")
    return out


#  G185 (review 1) - WHAT browser_storage() CANNOT READ, FOUND. It reads a kept item from the plain call that keeps it, in
#  src/ (and public/ for the device stores). A key written any other way (a store handed to a variable, an assignment, a
#  library's own keeping, a cookie written by script, a file outside those folders) was in no fact, so the page that says
#  it lists every item said nothing of it. Each such way is a finding; the uses that keep nothing are named here.
_STORES = r"(?:localStorage|sessionStorage|indexedDB|caches)"
_PLAIN = {"localStorage": "getItem|setItem|removeItem|key|length", "sessionStorage": "getItem|setItem|removeItem|key|length",
          "indexedDB": "open|deleteDatabase|databases", "caches": "open|delete|has|match|keys"}
STORE_HELD = {f"{APP}/src/lib/clearKept.ts": "reads and removes what the page lists; it calls no setItem",
              f"{APP}/src/lib/pageSignIn.ts": "compares the store an event names; it calls no setItem"}
_KEEPS_ITSELF = re.compile(r"\bcookieStore\b|\bdocument\s*\.\s*cookie\b|\bnavigator\s*\.\s*storage\b|\bzustand/middleware\b|"
                           r"\bcreateJSONStorage\b|\bautoSaveId\b|\bScrollRestoration\b|\bcreateSessionStorage\b")


def _code(text: str) -> str:
    """Page code with its comments blanked (a '//' after a ':' or a quote is an address, not a comment)."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"(?m)(?<![:'\"`\\])//.*$", "", text)


def storage_findings(root: pathlib.Path = ROOT) -> List[str]:
    """Each way page code keeps something in the browser that the facts would not hold."""
    out = []
    measured = f"{APP}/src/"
    public = f"{APP}/public/"
    for p in _page_files(root):
        rel = p.relative_to(root).as_posix()
        if not (rel.startswith((measured, public, "packages/")) or rel == f"{APP}/index.html"):
            continue                                    # not built and not served
        code = _code(p.read_text(encoding="utf-8", errors="replace"))
        for m in re.finditer(rf"(['\"]?)\b({_STORES})\b(['\"]?)", code):
            after = code[m.end():]
            if re.match(rf"\s*(?:\?\.|\.)\s*(?:{_PLAIN[m.group(2)]})\b", after):
                continue
            quoted = m.group(1) and m.group(3) and not code[:m.start()].rstrip().endswith("[")
            typeof = re.search(r"typeof\s+(?:window\s*\.\s*)?$", code[:m.start()])
            if not (quoted or typeof or rel in STORE_HELD):
                out.append(f"{rel} uses {m.group(2)} otherwise than by its plain calls, so what it keeps is not measured")
        if len(re.findall(r"\.\s*setItem\s*\(", code)) != len(_SET.findall(code)):
            out.append(f"{rel} keeps an item by a setItem whose store or key is not read")
        if _KEEPS_ITSELF.search(code):
            out.append(f"{rel} keeps something by {_KEEPS_ITSELF.search(code).group(0)}, which is not measured")
        kept = _SET.search(code) or _OPEN.search(code) or _WORKER.search(code)
        read = p.suffix in (".ts", ".tsx") if rel.startswith(measured) else rel.startswith(public) and not _SET.search(code)
        if kept and not read:
            out.append(f"{rel} keeps something in the browser and is not among the files the facts are read from")
    return sorted(set(out))


def _key(arg: str, consts: Dict[str, str]) -> str:
    m = re.fullmatch(r"""['"]([^'"]+)['"]""", arg)
    if m:
        return m.group(1)
    m = re.fullmatch(r"`([^`$]*)\$\{.*`", arg)
    if m:
        return m.group(1) + "*"
    if arg in consts:
        return consts[arg]
    m = re.fullmatch(r"([A-Z_][A-Z0-9_]*)\s*\+.*", arg)
    if m and m.group(1) in consts:
        return consts[m.group(1)] + "*"
    return f"(not resolved: {arg})"


def measure(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    return {
        "about": ("The privacy facts the notice needs, measured from the tree by agentic_core/privacy_facts.py "
                  "(W1746, merged round M14); never typed. Shape: facts.<name> is one fact - what is kept or loaded, "
                  "where, for how long or when it ends, read_from (the files and functions it is read from) and, where "
                  "the tree cannot say, the words 'not in the tree: for the Owner to confirm on the machine' with the "
                  "read-only check. fetched_by_the_server is a list, one entry per publisher fetch file. `python -m "
                  "agentic_core.privacy_facts --check` fails on any difference from the tree. No fact is a legal "
                  "judgement."),
        "facts": {
            "request_log": request_log(root),
            "logging_agent": logging_agent(root),
            "platform_stores": platform_stores(root),
            "loaded_from_another_party": third_party_loads(root),
            "recitation_audio": recitation_audio(root),
            "fetched_by_the_server": fetched_by_the_server(root),
            "kept_in_the_browser": browser_storage(root),
            "browser_speech": browser_speech(root),
        },
    }


def render(d: Dict[str, Any]) -> str:
    return json.dumps(d, indent=1, ensure_ascii=False) + "\n"


def differences(want: Any, have: Any, at: str = "") -> List[str]:
    if isinstance(want, dict) and isinstance(have, dict):
        out = []
        for k in sorted(set(want) | set(have)):
            if k not in have:
                out.append(f"{at}{k}: in the tree, not in the file")
            elif k not in want:
                out.append(f"{at}{k}: in the file, not in the tree")
            else:
                out += differences(want[k], have[k], f"{at}{k}.")
        return out
    return [] if want == have else [f"{at.rstrip('.')}: the tree says {json.dumps(want, ensure_ascii=False)[:160]}, "
                                    f"the file {json.dumps(have, ensure_ascii=False)[:160]}"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m agentic_core.privacy_facts")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--facts", default=None, help="the facts file to check (default: docs/PRIVACY_FACTS.json)")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    try:
        d = measure(root)
    except Unread as e:
        print(f"examined nothing: {e} is not in the tree at {root}, so no fact was measured")
        return 2
    out = pathlib.Path(a.facts) if a.facts else root / OUT
    #  G185 (FU-3512, FU-3513) - red whether writing or checking
    found = ["SPEECH " + f for f in speech_findings(root)] + ["STORAGE " + f for f in storage_findings(root)]
    for line in found:
        print(line)
    if found:
        return 1
    if not a.check:
        out.write_text(render(d), encoding="utf-8")
        print(f"written: {out}")
        return 0
    if not out.is_file():
        print(f"{out} is not there: run python -m agentic_core.privacy_facts to write it")
        return 1
    try:
        have = json.loads(out.read_text(encoding="utf-8"))
    except ValueError as e:
        print(f"{out} is not JSON ({e})")
        return 1
    diff = differences(d, have)
    if diff or render(have) != out.read_text(encoding="utf-8"):
        for line in diff or ["the file is not in its own shape (json.dumps(d, indent=1, ensure_ascii=False))"]:
            print("DIFFERS " + line if diff else line)
        return 1
    print(f"ok - examined {len(d['facts'])} facts; {out.name} is the tree's")
    return 0


if __name__ == "__main__":
    sys.exit(main())
