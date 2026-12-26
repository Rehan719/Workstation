"""G04 (W3003, W3004; OS-01b; P15.6, P15.7) - THE OWNER'S SEARCH AND WATCH, RUN ON THE OWNER'S MACHINE, CHECKED OFFLINE.

    python scripts/capability_watch.py search --online --gap FU-#### --kind library --candidates NAME [NAME ...]
    python scripts/capability_watch.py search --online --gap FU-#### --kind library --ecosystem npm --keyword FUNCTION
    python scripts/capability_watch.py search --online --gap FU-#### --kind model --hub REPO_ID
    python scripts/capability_watch.py search --online --gap FU-#### --kind model --keyword FUNCTION
    python scripts/capability_watch.py search --online --gap FU-2748 --kind model --pool REPO_ID [REPO_ID ...]
    python scripts/capability_watch.py watch --online [--native-ai http://localhost:8000]
    python scripts/capability_watch.py check                (offline: no network; CI runs it)
    python scripts/capability_watch.py record-decision --cca ID   (W3006: a person's decision onto its lead row)

SEARCH (P15.6). For a named gap (a FOLLOWUPS row, an OSEL scenario or a census id), against a fixed host list only:
pypi.org (its JSON), registry.npmjs.org, huggingface.co (its model API), raw.githubusercontent.com and api.github.com
(the latest release only, unauthenticated). A redirect off the list is refused, an answer over 2 MB is refused, and no
link is followed. What leaves the machine: package names, a hub repository id, a function word from the fixed
vocabulary, and nothing from the repository. It keeps structured fields only (no README, no description), scrubs home
paths, the user's and the machine's names, re-scans what it would write (no model id's shape, no home path) and writes
lead rows into the ONE capability register's `leads` block (docs/CAPABILITY_CENSUS.json, with its lead rows and
functions recomputed as the census computes them). A model lead is tracked by slot, keyed tag (agentic_core/model_tag.py,
K_local) and the hub's revision digest; its repository id goes only to the untracked sidecar. A row is not screened as
passed by being found. G157 (FU-2748): --pool reads the native pool's own models: each repository id is matched to its slot
of the dated register (its entry's id, whole, in the repository's name; none or two is refused). Only --pool gives a pool
slot: whatever --hub or --keyword finds takes a slot past the pool's, and a person's decision on one build of a slot's
model is never carried to another build. agentic_core/capability_lifecycle.py screens it, and use is the Owner's decision.

WATCH (P15.7). For each incumbent library: its latest release, the licence at the latest and whether the installed
version is yanked or deprecated (PyPI, npm); advisories are read from docs/DEPENDENCY_AUDIT.json (V11's python side and
W2706's npm side), never queried again; with --native-ai, the promoted local model's digest from the platform's own
route on this machine. Each finding raises ONE FOLLOWUPS row by title through scripts/followups.py add, keyed (id,
reason, upstream version), never closes a row and changes nothing else: no lock, flag, switch or lifecycle state is
written by any path in this script (a static guard holds that). It writes docs/CAPABILITY_WATCH.json.

THE OWNER'S STEP. search and watch refuse in CI, on the release machine (WS_MACHINE_ROLE=release), inside an agent
session (agentic_core/capability_lifecycle.py AGENT_MARKERS) and without --online; --saved FILE reads saved answers
instead of the network (the guards' way). check never asks anything of any host.

CHECK. The leads block validates (P15.2's schema; recorded_by is the script's; every gap resolves; rows never fall),
each lead's recorded_on is not in the future, the sidecar folder is ignored by git, the register keeps its form
(json.dumps(indent=1, ensure_ascii=False) and a newline), and the watch record's lock fingerprints are the locks':
otherwise "watch stale: the Owner's step" (a fail), never "current". Before the first watch it reads "not run: the
Owner's step", which is not a fail."""
from __future__ import annotations

import argparse
import datetime as _dt
import getpass
import hashlib
import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import urllib.parse
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core import capability_lifecycle as cl  # noqa: E402
from agentic_core import model_tag as mt  # noqa: E402
from agentic_core.ai.native import model_resource as _mr  # noqa: E402

REGISTER = "docs/CAPABILITY_CENSUS.json"
WATCH_RECORD = "docs/CAPABILITY_WATCH.json"
HOSTS = ("pypi.org", "registry.npmjs.org", "huggingface.co", "raw.githubusercontent.com", "api.github.com")
MAX_BYTES = 2 * 1024 * 1024
MAX_HITS = 20
NO_RELEASE_MONTHS = 18          # declared policy, not a measurement (OD-O5 may change the period)
CADENCE = ("before M48, then monthly and before any redeploy (OD-O5: the Owner's sittings as recommended on "
           "11 Dec; sitting (2) ~4 Jan runs the first watch)")
NOT_RUN = "not run: the Owner's step (sitting (2); then monthly)"
STALE = "watch stale: the Owner's step"
LOCKS = ("poetry.lock", "package-lock.json")
NOTHING = "examined nothing"


class Refused(Exception):
    pass


# ── the fetcher: fixed hosts, no link followed, a size cap ─────────────────────────────────────────────────────────
class Fetcher:
    """GET (or a saved answer) from the fixed hosts only. A saved answer is {url: {"status": 200, "body": ...} or
    {"redirect": URL}}; the network is asked only when no saved answers were given."""

    def __init__(self, saved: Optional[Dict[str, Any]] = None):
        self.saved = saved
        self.asked: List[str] = []

    @staticmethod
    def _host_ok(url: str) -> str:
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" or u.hostname not in HOSTS:
            raise Refused(f"refused: {u.hostname or url!r} is not one of the fixed hosts ({', '.join(HOSTS)})")
        return u.hostname

    def get(self, url: str) -> Any:
        self._host_ok(url)
        self.asked.append(url)
        if self.saved is not None:
            ans = self.saved.get(url)
            if ans is None:
                raise Refused(f"no saved answer for {url}")
            if "redirect" in ans:
                self._host_ok(ans["redirect"])                 # a redirect off the list is refused here
                return self.get(ans["redirect"])
            body = ans.get("body")
            raw = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")
            if len(raw) > MAX_BYTES:
                raise Refused(f"refused: the answer from {urllib.parse.urlsplit(url).hostname} is over 2 MB")
            return json.loads(raw)
        return self._net(url)

    def _net(self, url: str) -> Any:
        import urllib.request
        host_ok = self._host_ok

        class _Redirects(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                host_ok(newurl)
                return super().redirect_request(req, fp, code, msg, headers, newurl)
        opener = urllib.request.build_opener(_Redirects)
        req = urllib.request.Request(url, headers={"User-Agent": "capability-watch", "Accept": "application/json"})
        with opener.open(req, timeout=60) as r:
            raw = r.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Refused(f"refused: the answer from {urllib.parse.urlsplit(url).hostname} is over 2 MB")
        return json.loads(raw)


# ── scrub and re-scan ──────────────────────────────────────────────────────────────────────────────────────────────
_HOME = re.compile(r"(?:/home/|/Users/|[A-Za-z]:\\\\?Users\\\\?)[^\s/\\\"']+")


def scrub(obj: Any, names: Optional[List[str]] = None) -> Any:
    """Every string with a home path, the user's name or the machine's name replaced (as W2902's transcripts)."""
    if names is None:
        names = [n for n in {getpass.getuser(), socket.gethostname()} if n and len(n) >= 3
                 and n.lower() not in ("root", "user", "admin", "runner", "localhost")]
    if isinstance(obj, dict):
        return {scrub(k, names): scrub(v, names) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v, names) for v in obj]
    if isinstance(obj, str):
        s = _HOME.sub("<home>", obj)
        for n in names:
            s = re.sub(re.escape(n), "<scrubbed>", s, flags=re.I)
        return s
    return obj


def rescan(obj: Any) -> List[str]:
    text = json.dumps(obj, ensure_ascii=False)
    out = []
    if mt.MODEL_ID.search(text):
        out.append("a string with a model id's shape")
    if _HOME.search(text):
        out.append("a home path")
    return out


# ── the register ───────────────────────────────────────────────────────────────────────────────────────────────────
def _dumps(obj: Any) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False) + "\n"


def read_register(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    try:
        return json.loads((root / REGISTER).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Refused(f"the register ({REGISTER}) could not be read ({exc.__class__.__name__}), so it {NOTHING}")


def gap_ids(held: Dict[str, Any], root: pathlib.Path = ROOT) -> set:
    reg = json.loads((root / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    return ({r.get("id") for r in reg.get("items") or [] if isinstance(r, dict)}
            | {e.get("id") for e in held.get("capabilities") or [] if isinstance(e, dict)})


def _write_register(held: Dict[str, Any], block: Dict[str, Any], root: pathlib.Path) -> None:
    from scripts import capability_census as cc
    new = cc.refresh_leads(held, block, root)
    (root / REGISTER).write_bytes(_dumps(new).encode("utf-8"))            # LF on every machine


# ── search (P15.6) ─────────────────────────────────────────────────────────────────────────────────────────────────
def _licence_as_read(words: str, url: str, today: str) -> Dict[str, Any]:
    from agentic_core.ai.loop_prompt import instruction_like
    w = " ".join(str(words or "").split())[:200]
    if not w or instruction_like(w) or len(w) > 120:
        return {"words": "unknown", "quote": "", "url": url, "read_on": today}
    return {"words": w, "quote": w, "url": url, "read_on": today}


def _requires_python(spec: Any) -> str:
    return " ".join(str(spec or "").split())[:40]


def pypi_lead(f: Fetcher, name: str) -> Dict[str, Any]:
    url = f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json"
    d = f.get(url)
    info = d.get("info") or {}
    ver = str(info.get("version") or "")
    files = (d.get("releases") or {}).get(ver) or d.get("urls") or []
    date = str((files[0] or {}).get("upload_time") or "")[:10] if files else ""
    words = (info.get("license_expression") or "").strip() or (info.get("license") or "").strip()
    return {"upstream": name.lower(), "publisher": f"pypi.org/project/{name.lower()}", "words": words, "url": url,
            "release": {"version": ver, "date": date},
            "requires": {"python": _requires_python(info.get("requires_python")), "shell": False, "docker": False,
                         "gpu": False, "network": False, "first_use_download": False, "remote_code": False,
                         "weight_format": "not a model"}}


def npm_lead(f: Fetcher, name: str) -> Dict[str, Any]:
    url = f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}"
    d = f.get(url)
    ver = str((d.get("dist-tags") or {}).get("latest") or "")
    v = (d.get("versions") or {}).get(ver) or {}
    lic = v.get("license") if isinstance(v.get("license"), str) else (v.get("license") or {}).get("type", "")
    return {"upstream": name, "publisher": f"registry.npmjs.org/{name}", "words": lic or "", "url": url,
            "release": {"version": ver, "date": str((d.get("time") or {}).get(ver) or "")[:10]},
            "requires": {"python": "", "shell": False, "docker": False, "gpu": False, "network": False,
                         "first_use_download": False, "remote_code": False, "weight_format": "not a model"}}


def hub_lead(f: Fetcher, repo_id: str) -> Dict[str, Any]:
    url = f"https://huggingface.co/api/models/{repo_id}"
    d = f.get(url)
    tags = [str(t) for t in d.get("tags") or []]
    lic = next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), "") or \
        str((d.get("cardData") or {}).get("license") or "")
    names = [str(s.get("rfilename") or "") for s in d.get("siblings") or [] if isinstance(s, dict)]
    exts = {n.rsplit(".", 1)[-1].lower() for n in names if "." in n}
    fmt = "safetensors" if "safetensors" in exts else "gguf" if "gguf" in exts else \
        next((e for e in ("bin", "pt", "pth", "pkl", "ckpt") if e in exts), "not read")
    remote = any(re.match(r"(?:.*/)?(?:modeling|configuration)_\w+\.py$", n) for n in names) or \
        bool((d.get("config") or {}).get("auto_map"))
    return {"repo_id": repo_id, "revision": str(d.get("sha") or ""), "words": lic, "url": url,
            "release": {"version": str(d.get("sha") or "")[:12], "date": str(d.get("lastModified") or "")[:10]},
            "gated": bool(d.get("gated")),
            "requires": {"python": "", "shell": False, "docker": False, "gpu": False, "network": False,
                         "first_use_download": True, "remote_code": remote, "weight_format": fmt}}


def keyword_hits(f: Fetcher, ecosystem: str, word: str) -> List[str]:
    from scripts.capability_census import FUNCTIONS
    if word not in FUNCTIONS:
        raise Refused(f"refused: {word!r} is not a word of the fixed function vocabulary (free text is never sent)")
    q = urllib.parse.quote(word)
    if ecosystem == "npm":
        d = f.get(f"https://registry.npmjs.org/-/v1/search?text=keywords:{q}&size={MAX_HITS}")
        return [str((o.get("package") or {}).get("name")) for o in (d.get("objects") or [])[:MAX_HITS]]
    if ecosystem == "hub":
        d = f.get(f"https://huggingface.co/api/models?search={q}&limit={MAX_HITS}")
        return [str(m.get("id") or m.get("modelId")) for m in (d or [])[:MAX_HITS] if isinstance(m, dict)]
    raise Refused("refused: PyPI has no search interface: a Python candidate is named by a person (--candidates)")


def _next_slot(rows: List[Dict[str, Any]], kind: str) -> str:
    n = [int(m.group(1)) for r in rows for m in [re.match(rf"^lead_{kind}_(\d+)$", str(r.get("slot") or
                                                                                         r.get("lead_id") or ""))] if m]
    #  G157 (FU-2748): the pool's own slots (the dated register's) are never given to another model
    least = len(_mr.candidate_slots()) if kind == "model" else 0
    return f"lead_{kind}_{max([*n, least]) + 1}"


def pool_slot(repo_id: str) -> Optional[str]:
    """G157 (FU-2748) - the native pool's slot this hub repository is, or None: the one dated entry whose id stands whole
    in the repository's own name (never the owner's part of it)."""
    name = str(repo_id).rsplit("/", 1)[-1].lower()
    hits = [s["slot"] for s in _mr.candidate_slots()
            if re.search(rf"(?<![a-z0-9.]){re.escape(str(s['entry']).lower())}(?![a-z0-9.])", name)]
    return hits[0] if len(hits) == 1 else None


def search(args: argparse.Namespace, root: pathlib.Path = ROOT, fetcher: Optional[Fetcher] = None,
           data_dir: Optional[pathlib.Path] = None, today: Optional[str] = None) -> Dict[str, Any]:
    """Writes the lead rows for one gap; returns {written: [lead ids], kept_words: [...]}."""
    if not args.gap:
        raise Refused("refused: a lead exists only with a named gap (--gap)")
    why = cl.owner_step_refused(bool(args.online) or fetcher is not None)
    if why:
        raise Refused(why)
    today = today or _dt.date.today().isoformat()
    held = read_register(root)
    block = held.get("leads") if isinstance(held.get("leads"), dict) else {"first_count": 0, "rows": []}
    block = {"first_count": block.get("first_count", 0), "rows": [dict(r) for r in block.get("rows") or []]}
    if args.gap not in gap_ids(held, root):
        raise Refused(f"refused: the gap {args.gap} does not resolve (no such FOLLOWUPS row, scenario or census id)")
    function = args.function or ""
    if function not in __import__("scripts.capability_census", fromlist=["FUNCTIONS"]).FUNCTIONS:
        raise Refused("refused: --function names one of the 25 functions of the census's vocabulary")
    f = fetcher or Fetcher()
    found: List[Tuple[str, Dict[str, Any]]] = []
    pool: List[str] = []
    if args.kind == "model":
        pool = list(getattr(args, "pool", None) or [])
        lost = [i + 1 for i, r in enumerate(pool) if pool_slot(r) is None]
        if lost or len({pool_slot(r) for r in pool}) != len(pool):
            raise Refused(f"refused: --pool names a repository that is no slot of the native pool, or one slot twice "
                          f"(number {', '.join(map(str, lost)) or 'repeated'}): {NOTHING}")
        repos = pool or [args.hub] if pool or args.hub else keyword_hits(f, "hub", args.keyword) if args.keyword else []
        for repo in repos:
            found.append(("model", hub_lead(f, repo)))
    else:
        eco = args.ecosystem or "pypi"
        names = list(args.candidates or []) or (keyword_hits(f, eco, args.keyword) if args.keyword else [])
        for name in names:
            found.append((args.kind, pypi_lead(f, name) if eco == "pypi" else npm_lead(f, name)))
    if not found:
        raise Refused(f"refused: nothing was named or found, so the search {NOTHING}")
    written = []
    by_id = {r["lead_id"]: r for r in block["rows"]}
    for kind, facts in found:
        cls = cl.classify_licence(facts["words"])
        row = {"kind": kind, "function": function, "gap_ref": args.gap,
               "licence_as_read": _licence_as_read(facts["words"], facts["url"], today),
               "code_licence_class": cls["class"], "release": facts["release"], "advisories": [],
               "requires": facts["requires"], "disposition": "lead", "recorded_by": cl.RECORDED_BY,
               "recorded_on": today, "decisions": []}
        if kind == "model":
            key = mt.tag_key(data_dir)
            tag = mt.model_tag(facts["repo_id"], key)
            old = next((r for r in block["rows"] if r.get("model_tag") == tag), None)
            #  G157 review: a pool slot is given only where --pool names it. A keyword or --hub find whose name carries an
            #  entry's id (a retrained copy of a pool model) is another model, and takes a slot past the pool's
            slot = (pool_slot(facts["repo_id"]) if pool else None) or (
                old["slot"] if old else _next_slot(block["rows"], "model"))
            held_by = by_id.get(slot)
            if held_by and held_by.get("model_tag") != tag:     # the slot named again with another build of its model
                if held_by.get("decisions"):
                    raise Refused(f"refused: a person's decision stands on {slot} for another build of its model, and it "
                                  f"is never carried to this one: {NOTHING}")
                block["rows"] = [r for r in block["rows"] if r["lead_id"] != slot]
            row.update({"lead_id": slot, "slot": slot, "upstream": slot, "publisher": "huggingface.co (by tag)",
                        "model_tag": tag, "revision_digest": facts["revision"] or "not read",
                        "weight_licence_class": cls["class"], "file_sha256": "none"})
            row["licence_as_read"]["url"] = "huggingface.co (the model API, by the sidecar's id)"
            mt.write_sidecar(slot, {"repo_id": facts["repo_id"], "revision": facts["revision"],
                                    "gated": facts["gated"], "runtime_tag": None, "read_on": today}, data_dir)
        else:
            lid = "lead_" + re.sub(r"[^a-z0-9_\-]", "-", f"{kind}_{facts['upstream'].lower()}")[:72]
            row.update({"lead_id": lid, "upstream": facts["upstream"], "publisher": facts["publisher"]})
            old = by_id.get(lid)
        if old:                                         # a person's words on a row are kept across writes
            for k in ("disposition", "note", "decisions"):
                if k in old:
                    row[k] = old[k]
        row = scrub(row)
        bad = rescan(row)
        if kind == "model" and facts["repo_id"].lower() in json.dumps(row, ensure_ascii=False).lower():
            bad.append("the model's repository id")
        if bad:
            raise Refused(f"refused: the row for {row['lead_id']} would carry {bad[0]}: nothing was written")
        probs = cl.validate_row(row, gap_ids=gap_ids(held, root), today=today)
        if probs:
            raise Refused("refused: " + "; ".join(probs[:3]))
        block["rows"] = [r for r in block["rows"] if r["lead_id"] != row["lead_id"]] + [row] if old else \
            block["rows"] + [row]
        by_id[row["lead_id"]] = row
        written.append(row["lead_id"])
    if not block.get("first_count"):
        block["first_count"] = len(block["rows"])
    probs = cl.validate_leads(block, gap_ids=gap_ids(held, root), previous=held.get("leads"), today=today)
    if probs:
        raise Refused("refused: " + "; ".join(probs[:3]))
    _write_register(held, block, root)
    return {"written": written, "asked": len(f.asked)}


# ── watch (P15.7) ──────────────────────────────────────────────────────────────────────────────────────────────────
def lock_fingerprints(root: pathlib.Path = ROOT) -> Dict[str, str]:
    return {n: hashlib.sha256((root / n).read_text(encoding="utf-8").replace("\r\n", "\n").encode()).hexdigest()
            for n in LOCKS}


def _months_between(a: str, b: str) -> Optional[int]:
    try:
        x, y = _dt.date.fromisoformat(a[:10]), _dt.date.fromisoformat(b[:10])
    except ValueError:
        return None
    return (y.year - x.year) * 12 + (y.month - x.month) - (1 if y.day < x.day else 0)


def _followups_add(title: str, why: str, severity: str) -> str:
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "followups.py"), "add", "--title", title, "--why", why,
                        "--source", "capability_watch (the Owner's watch)", "--severity", severity,
                        "--files", WATCH_RECORD], cwd=str(ROOT), capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise Refused(f"followups.py add refused the row: {(r.stdout + r.stderr).strip()[:300]}")
    m = re.search(r"FU-\d+", r.stdout)
    return m.group(0) if m else "?"


def _advisories(root: pathlib.Path) -> Dict[Tuple[str, str], List[Dict[str, Any]]]:
    try:
        rec = json.loads((root / "docs/DEPENDENCY_AUDIT.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for eco, entries in (("npm", rec.get("entries") or []), ("pypi", (rec.get("python") or {}).get("entries") or [])):
        for e in entries:
            if isinstance(e, dict) and e.get("status") == "open":
                out[(eco, str(e.get("package")))] = [a for a in e.get("advisories") or [] if isinstance(a, dict)]
    return out


def watch(args: argparse.Namespace, root: pathlib.Path = ROOT, fetcher: Optional[Fetcher] = None,
          raise_row: Callable[[str, str, str], str] = _followups_add, today: Optional[str] = None,
          native: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    why = cl.owner_step_refused(bool(args.online) or fetcher is not None)
    if why:
        raise Refused(why)
    today = today or _dt.date.today().isoformat()
    held = read_register(root)
    f = fetcher or Fetcher()
    prev = _read_watch(root)
    prev_inc = ((prev.get("last_run") or {}).get("incumbents") or {})
    raised = list(prev.get("raised") or [])
    keys = {r["key"] for r in raised}
    reg = json.loads((root / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    titles = {r.get("title") for r in reg.get("items") or [] if isinstance(r, dict)}
    adv = _advisories(root)
    incumbents: Dict[str, Any] = {}
    new_rows = []

    def finding(cid: str, reason: str, version: str, severity: str, why_: str) -> Dict[str, Any]:
        key = f"{cid}|{reason}|{version}"
        title = f"The capability watch found {reason} for {cid} ({version})"
        fu = None
        if key not in keys and title not in titles:
            fu = raise_row(title, why_, severity)
            raised.append({"key": key, "title": title, "row": fu, "on": today})
            keys.add(key)
            titles.add(title)
            new_rows.append(fu)
        return {"reason": reason, "version": version, "severity": severity, "row": fu or "already raised"}

    for e in held.get("capabilities") or []:
        if e.get("kind") != "library" or e.get("lifecycle") != "incumbent":
            continue
        cid, eco, name = e["id"], e["ecosystem"], e["id"].split(":", 2)[2]
        installed = e["versions"][-1]
        try:
            facts = pypi_lead(f, name) if eco == "pypi" else npm_lead(f, name)
        except Refused:
            raise
        except Exception as exc:                        # noqa: BLE001 - one upstream not answering is said, not hidden
            incumbents[cid] = {"installed": installed, "latest": "not read", "said": exc.__class__.__name__}
            continue
        latest = facts["release"]["version"]
        then = (prev_inc.get(cid) or {}).get("licence_now") or e.get("licence_declared") or "unknown"
        now = facts["words"] or "unknown"
        found = []
        if latest and latest != installed:
            found.append(finding(cid, "a newer release", latest, "low",
                                 f"{name} {latest} is released; {installed} is installed. Nothing is upgraded: a lock "
                                 f"change is its own round after a person's decision."))
        if then != "unknown" and now != then:
            found.append(finding(cid, "a licence change", latest or installed, "medium",
                                 f"{name}'s licence read {then!r} and now reads {now!r} at its latest release; its "
                                 f"class is screened again (V11's table) before any use."))
        for a in adv.get((eco, name), []):
            found.append(finding(cid, f"the advisory {a.get('id')}", installed,
                                 a.get("severity") if a.get("severity") in ("critical", "high", "medium", "low")
                                 else ("medium" if a.get("severity") == "moderate" else "high"),
                                 f"{a.get('id')} is open on the installed {name} {installed} (the dependency record)."))
        if _yanked_or_deprecated(f, eco, name, installed, facts):
            found.append(finding(cid, "a yanked or deprecated release", installed, "medium",
                                 f"the installed {name} {installed} is yanked or deprecated upstream."))
        months = _months_between(facts["release"]["date"], today) if facts["release"]["date"] else None
        if months is not None and months >= NO_RELEASE_MONTHS:
            found.append(finding(cid, f"no release in {NO_RELEASE_MONTHS} months", latest or installed, "low",
                                 f"{name}'s latest release is {months} months old (declared policy, not a measure)."))
        incumbents[cid] = {"installed": installed, "latest": latest, "licence_then": then, "licence_now": now,
                           "findings": found}
    if native is not None or getattr(args, "native_ai", None):
        st = native if native is not None else _native_state(args.native_ai)
        if st.get("promoted") and st.get("digest_then") and st.get("digest_now") != st.get("digest_then"):
            incumbents["model:promoted_default"] = {
                "findings": [finding("model:promoted_default", "a digest that no longer matches its promotion",
                                     str(st.get("digest_then"))[:19], "high",
                                     "the local runtime reports another build than the one promoted; it is not "
                                     "served as the default until evaluated and promoted again")]}
    record = {"about": ("G04 (W3004, P15.7): the Owner's watch. Written by scripts/capability_watch.py watch on the "
                        "Owner's machine; check reads it offline. It raises rows and changes nothing."),
              "policy": {"no_release_months": NO_RELEASE_MONTHS, "cadence": CADENCE},
              "status": "run", "runs": int(prev.get("runs") or 0) + 1,
              "last_run": {"on": today, "lock_fingerprints": lock_fingerprints(root), "incumbents": incumbents},
              "raised": raised}
    _write_watch(scrub(record), root)
    return {"raised": new_rows, "incumbents": len(incumbents)}


def _yanked_or_deprecated(f: Fetcher, eco: str, name: str, installed: str, facts: Dict[str, Any]) -> bool:
    if eco == "pypi":
        d = f.get(f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json")
        files = (d.get("releases") or {}).get(installed) or []
        return bool(files) and all(bool(x.get("yanked")) for x in files if isinstance(x, dict))
    d = f.get(f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}")
    return bool(((d.get("versions") or {}).get(installed) or {}).get("deprecated"))


def _native_state(base: str) -> Dict[str, Any]:
    """The platform's own route on this machine (loopback only): the promoted default's digest then and now."""
    import urllib.request
    u = urllib.parse.urlsplit(base)
    import ipaddress
    try:
        loopback = u.hostname == "localhost" or ipaddress.ip_address(u.hostname or "").is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise Refused("refused: --native-ai names the platform on this machine only (a loopback address)")
    with urllib.request.urlopen(base.rstrip("/") + "/api/v1/native-ai/lifecycle", timeout=30) as r:
        d = json.loads(r.read(MAX_BYTES))
    return d.get("promoted_default_state") or {}


def _read_watch(root: pathlib.Path) -> Dict[str, Any]:
    try:
        return json.loads((root / WATCH_RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_watch(record: Dict[str, Any], root: pathlib.Path) -> None:
    bad = rescan(record)
    if bad:
        raise Refused(f"refused: the watch record would carry {bad[0]}: nothing was written")
    (root / WATCH_RECORD).write_bytes(_dumps(record).encode("utf-8"))     # LF on every machine


# ── check (offline) ────────────────────────────────────────────────────────────────────────────────────────────────
def check(root: pathlib.Path = ROOT, today: Optional[str] = None) -> Tuple[List[str], List[str]]:
    """(problems, said). Never asks anything of any host."""
    out: List[str] = []
    said: List[str] = []
    try:
        text = (root / REGISTER).read_bytes().decode("utf-8").replace("\r\n", "\n")
        held = json.loads(text)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        return [f"the register could not be read ({exc.__class__.__name__}): {NOTHING}"], said
    if text != _dumps(held):
        out.append(f"{REGISTER} is not in its own form (json.dumps indent=1, ensure_ascii=False, a newline)")
    block = held.get("leads")
    out += cl.validate_leads(block, gap_ids=gap_ids(held, root), today=today)
    if isinstance(block, dict) and isinstance(block.get("rows"), list) and not out:
        from scripts import capability_census as cc
        try:
            again = cc.refresh_leads(held, block, root)
        except cc.Refused as r:
            out.append(str(r.code))
        else:
            if again.get("capabilities") != held.get("capabilities") or again.get("functions") != held.get("functions"):
                out.append("the register's lead rows or functions are not what its leads block gives: write leads "
                           "only through this script")
        said.append(f"{len(block['rows'])} lead row(s), each valid")
    r = subprocess.run(["git", "check-ignore", "-q", f"data/{mt.SIDECAR_DIR}/x.json"], cwd=str(ROOT),
                       capture_output=True, timeout=60)
    if r.returncode != 0:
        out.append(f"data/{mt.SIDECAR_DIR}/ is not ignored by git: a model's id could reach a tracked file")
    w = _read_watch(root)
    if not w:
        out.append(f"{WATCH_RECORD} could not be read")
    elif w.get("status") == "not run":
        said.append(NOT_RUN)
    else:
        fp = (w.get("last_run") or {}).get("lock_fingerprints")
        if fp != lock_fingerprints(root):
            out.append(f"{STALE}: the locks are not the ones the watch of {(w.get('last_run') or {}).get('on')} read")
        else:
            said.append(f"the watch of {(w.get('last_run') or {}).get('on')} read these locks")
        out += rescan(w)
    return out, said


# ── record-decision (W3006, P15.9; merged round G20) ───────────────────────────────────────────────────────────────
DECISION_KINDS = {"capability.promote": "promote", "capability.retire": "retire"}


def record_decision(cca_id: str, root: pathlib.Path = ROOT, env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Append a person's capability.promote or capability.retire decision to its lead row's `decisions` (the only path
    that writes them), after checking it on the live Change Control record: a person's decision (W2111's
    persons_decision: never a machine, a marker, the biobus or a loop principal), HIGH ratified by another person, the
    record's payload its own digest's, the lead a row of the register. The row keeps no person's name: the decider is
    said as a kind ("a person") with a short reference to their account id. Asks nothing of any host; refused in CI,
    on the release machine and in an agent session (the Owner's step)."""
    why = cl.owner_step_refused(False, needs_online=False, env=env)
    if why:
        raise Refused(why)
    from agentic_core.api import change_control as CC
    from agentic_core.ops import approvals as A
    c = CC._load_change(cca_id) if isinstance(cca_id, str) and CC._valid_cca_id(cca_id) else None
    if not isinstance(c, dict):
        raise Refused(f"refused: no Change Control record {str(cca_id)[:40]!r}, so it {NOTHING}")
    p, pwhy = A.payload_of(c)
    if p is None or p.get("action_id") not in DECISION_KINDS:
        raise Refused(f"refused: change {cca_id} is not a capability.promote or capability.retire approval ({pwhy})")
    try:
        person = A.persons_decision(c)
        if CC.effective_tier(c) == "HIGH":
            A._ratified_by_a_person(c)
    except A.Refused as r:
        raise Refused(f"refused: {r.reason}") from None
    if CC.body_binding(c).get("same_body") is not True:
        raise Refused(f"refused: change {cca_id}'s body is not the body the person decided")
    args = p.get("args") if isinstance(p.get("args"), dict) else {}
    lead_id = str(args.get("lead_id") or "")
    held = read_register(root)
    block = held.get("leads") if isinstance(held.get("leads"), dict) else {"first_count": 0, "rows": []}
    block = {"first_count": block.get("first_count", 0), "rows": [dict(r) for r in block.get("rows") or []]}
    row = next((r for r in block["rows"] if r.get("lead_id") == lead_id), None)
    if row is None:
        raise Refused(f"refused: the lead {lead_id[:40]!r} is not a row of the register, so it {NOTHING}")
    decisions = list(row.get("decisions") or [])
    if any(d.get("approval_id") == cca_id for d in decisions if isinstance(d, dict)):
        raise Refused(f"refused: change {cca_id} is already recorded on {lead_id}")
    at = next((e.get("at") for e in reversed(c.get("audit_trail") or [])
               if isinstance(e, dict) and e.get("event") == "approved"), None) or c.get("decided_at")
    decision = {"lead_id": lead_id, "kind": DECISION_KINDS[p["action_id"]], "at": str(at or ""),
                "decided_by_kind": cl.PERSON,
                "decided_by": "a person" + (" at the console" if person.get("name") == A.CONSOLE else
                                            " (a verified administrator's account)"),
                "decided_by_ref": hashlib.sha256(str(person.get("user_id")).encode("utf-8")).hexdigest()[:16],
                "approval_id": cca_id, "evidence_digests": list(args.get("evidence_digests") or []),
                "build_digest": args.get("build_digest"), "payload_sha256": A.digest(p)}
    row["decisions"] = decisions + [decision]
    _write_register(held, block, root)
    return decision


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the Owner's capability search and watch (P15.6, P15.7)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("--gap", default=None)
    s.add_argument("--kind", choices=cl.KINDS, required=True)
    s.add_argument("--function", default=None)
    s.add_argument("--ecosystem", choices=("pypi", "npm"), default=None)
    s.add_argument("--candidates", nargs="*", default=None)
    s.add_argument("--keyword", default=None)
    s.add_argument("--hub", default=None)
    s.add_argument("--pool", nargs="*", default=None, help="the native pool's own models, by repository id (FU-2748)")
    s.add_argument("--online", action="store_true")
    s.add_argument("--saved", default=None, help="saved answers ({url: answer}) instead of the network")
    w = sub.add_parser("watch")
    w.add_argument("--online", action="store_true")
    w.add_argument("--native-ai", default=None)
    w.add_argument("--saved", default=None)
    sub.add_parser("check")
    rd = sub.add_parser("record-decision")
    rd.add_argument("--cca", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            probs, said = check()
            for x in said:
                print("capability watch: " + x)
            if probs:
                print("capability watch: FAIL")
                for p in probs:
                    print("  " + p)
                return 1
            print("capability watch: ok")
            return 0
        if a.cmd == "record-decision":
            d = record_decision(a.cca)
            print(f"capability watch: {d['kind']} of {d['lead_id']} recorded from {d['approval_id']}")
            return 0
        fetcher = Fetcher(json.loads(pathlib.Path(a.saved).read_text(encoding="utf-8"))) if a.saved else None
        if a.cmd == "search":
            res = search(a, fetcher=fetcher)
            print(f"capability watch: {len(res['written'])} lead row(s) written: {', '.join(res['written'])}")
        else:
            res = watch(a, fetcher=fetcher)
            print(f"capability watch: {res['incumbents']} incumbent(s) read; {len(res['raised'])} row(s) raised")
        return 0
    except Refused as r:
        print(f"capability watch: {r}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
