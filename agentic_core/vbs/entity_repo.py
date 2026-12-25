"""G116 (P18.10, "the entity's repository complete: tests in the box, dependencies, deploy notes, reproducible bytes").

The entity's repository is the one P5.4 built (agentic_core/api/vsb.py generate_vsb_repo, POST /api/v1/vsb/{id}/repo):
there is no second packager. This module renders the files that make it a repository an enterprise can keep and run
without the platform, and the checks its generator runs before anything is committed:

  * TESTS IN THE BOX (FU-3194): tests/app.test.mjs, the kits' rendered workflow tests (EntityKits.test.ts, G115b)
    adapted to run from the entity's repository alone: Node.js's own test runner, a small stand-in for the parts of a
    page the kit's script uses, the page's own data and the kit's own script. One workflow per kit is completed and
    survives a reload; every network call is stood in for and none may be made. tests/repository.test.mjs checks the
    repository's own records (the digests, the dependency record, the deploy notes). run_tests_in_box() runs them in
    the namespace box (agentic_core/sandbox/namespace.py: network none, the clone read-only), on a worker only.
  * DEPENDENCIES (FU-3195): package.json (no dependency, no devDependency, the test command) and .node-version (the
    test runner's Node.js major, pinned), DEPENDENCIES.md, and sbom.json (CycloneDX 1.5, no component, no timestamp,
    no serial number). sbom() REFUSES a third-party component and a host anywhere in the SBOM (409, nothing written).
  * DEPLOY NOTES (FU-3196): DEPLOY.md - how to serve the folder as static files; not hosted by the platform; Google
    Cloud static hosting named only as the platform's planned target, never as done; no secret, no account.
  * REPRODUCIBLE BYTES (FU-3197): SHA256SUMS, the sha256 of every file but the records of a generation
    (BUILD_RECORDS: each carries when it was made), sorted by path; the build digest is the sha256 of SHA256SUMS.
    Generating the same entity twice gives the same digest.
  * NOTHING OF ANOTHER ENTITY'S OR THE PLATFORM'S OWN (FU-3198): foreign() scans every file the repository will hold
    for another entity's id, the platform's own folders (its data root, its source tree, a home folder), an email
    address, a network address other than loopback and the platform's private registers; the generator refuses
    (409, nothing committed) on any finding, and names the file and the kind, never the value.

Nothing here connects outward, publishes or deploys anything, or flips a switch."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
from typing import Any, Dict, Iterable, List, Optional

MODULE = "agentic_core/vbs/entity_repo.py"
VERSION = 1

#  the records of a generation: each carries when, or by what run, it was made, so none is in the reproducible bytes.
#  The first four are W936's (P5.4); the surfaces' own records (site.json, app.json, coverage.json) carry their
#  generation's time and quality record; SHA256SUMS is the digest list itself.
BUILD_RECORDS = ("manifest.json", "VERSION", "CHANGELOG.md", "compliance/QUALITY.md", "web/site.json",
                 "webapp/app.json", "mobile/app.json", "webapp/coverage.json", "mobile/coverage.json", "SHA256SUMS")
SUMS = "SHA256SUMS"
TEST_FILES = ("tests/app.test.mjs", "tests/repository.test.mjs")
TEST_COMMAND = "node --test " + " ".join(TEST_FILES)
NODE_MAJOR = "22"
#  the files this module writes into every entity's repository (the platform's layout, filled from the record)
LAYOUT = ("package.json", ".node-version", "DEPENDENCIES.md", "DEPLOY.md", "sbom.json") + TEST_FILES
BUILD_BASIS = ("SHA256SUMS lists the sha256 of every file in the repository except .git and the records of a "
               "generation (" + ", ".join(BUILD_RECORDS) + "), sorted by path; the build digest is the sha256 of "
               "SHA256SUMS. Each record carries when it was made, so it is left out; every other file is the same "
               "bytes each time the same entity is generated")
NOT_HOSTED = "not hosted by the platform"


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


# ── dependencies: package.json, .node-version, DEPENDENCIES.md, sbom.json ─────────────────────────────────────────────
#  the components the entity's app uses: none. A test plants one here to see the SBOM refused.
COMPONENTS: tuple = ()
HOST = re.compile(r"(?i)(?:[a-z][a-z0-9+.-]*://|\bwww\.|\b(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:com|org|net|io|"
                  r"co|uk|dev|app|cloud|edu|gov|info|biz|me|ai|xyz|site|online|tech|eu|de|fr|us)\b|"
                  r"\b(?:\d{1,3}\.){3}\d{1,3}\b)")


def _strings(o: Any) -> Iterable[str]:
    if isinstance(o, dict):
        for k, v in o.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from _strings(v)
    elif isinstance(o, str):
        yield o


def refuse_hosts(doc: Dict[str, Any], what: str) -> None:
    """A host (a scheme, a domain name, a network address) anywhere in the document is refused: the repository's
    dependency records name no place to fetch anything from."""
    for s in _strings(doc):
        if HOST.search(s):
            raise Refused(409, f"the entity's {what} would name a host, and an entity's dependency record names no "
                               f"place to fetch from, so nothing was written")


def sbom(vsb: Dict[str, Any], components: Optional[Iterable[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The entity app's software bill of materials: CycloneDX 1.5, the app itself and no component. A third-party
    component is refused (the app uses none), and so is a host anywhere in it (FU-3195)."""
    comps = list(COMPONENTS if components is None else components)
    if comps:
        raise Refused(409, "the entity's sbom.json would list a third-party component, and the generated app uses "
                           "none (it is the kit's own script and the page's own data), so nothing was written")
    vid = str(vsb.get("vsb_id") or "")
    doc = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
           "metadata": {"component": {"type": "application", "bom-ref": vid, "name": str(vsb.get("name") or vid),
                                      "description": ("the entity's website, web app and phone app: static files "
                                                      "and the kit's own script, run in a browser")}},
           "components": [], "dependencies": [{"ref": vid, "dependsOn": []}]}
    refuse_hosts(doc, "sbom.json")
    return doc


def package_json(vsb: Dict[str, Any], slug: str) -> Dict[str, Any]:
    doc = {"name": slug or "entity-app", "private": True,
           "description": "This business's own website, web app and phone app: static files, no build step.",
           "scripts": {"test": TEST_COMMAND}, "engines": {"node": f"{NODE_MAJOR}.x"},
           "dependencies": {}, "devDependencies": {}}
    refuse_hosts(doc, "package.json")
    return doc


def dependencies_md(name: str) -> str:
    return (f"# Dependencies - {name}\n\n"
            "## What the app uses\n"
            "Nothing from outside this repository. The website is static pages; the web app and the phone app are "
            "the page's own data and the kit's own script (`kit.js`), run in a browser. No library, framework, font "
            "or script is loaded from anywhere else, and the pages make no network call.\n\n"
            "- Third-party components: none. `sbom.json` (CycloneDX 1.5) lists the app and no component, and names "
            "no host.\n"
            "- `package.json` declares no dependency and no development dependency, so there is nothing to install "
            "and no lock file.\n\n"
            "## What the tests use\n"
            f"Node.js's own test runner, and nothing installed. The version is pinned to Node.js {NODE_MAJOR} "
            "(`.node-version`, and `engines` in `package.json`), the version the tests are run with when the "
            "repository is generated. From this folder:\n\n"
            f"    {TEST_COMMAND}\n\n"
            "or `npm test`. The tests read only this repository's files and make no network call.\n\n"
            "## Reproducible bytes\n"
            "`SHA256SUMS` lists the sha256 of every file except the records of a generation; check it with "
            "`sha256sum -c SHA256SUMS`. Generating this entity again from the same record gives the same files.\n")


def deploy_md(name: str, generated: Dict[str, bool]) -> str:
    built = [label for key, label in (("website", "the website (web/)"), ("webapp", "the web app (webapp/)"),
                                      ("mobile", "the phone app (mobile/)")) if generated.get(key)]
    return (f"# Deploying {name}\n\n"
            f"This repository is {NOT_HOSTED}. Nothing in it has been deployed, published or hosted: it is the "
            "business's own, to serve where its owner chooses.\n\n"
            "## What is served\n"
            + (("Generated here: " + ", ".join(built) + ". ") if built else "No surface has been generated yet. ")
            + "Every surface is static files: there is no server-side app, no database and no build step. The web "
            "app and the phone app keep what is entered on the visitor's own device, and make no network call.\n\n"
            "## Serving it\n"
            "Any static file server can serve this folder as it is; the three surfaces link to each other as "
            "sibling folders, so serve the whole folder. To try it on your own computer:\n\n"
            "    python3 -m http.server 8000\n\n"
            "then open the pages `RUN.md` names. The phone app installs from the browser (add to home screen) when "
            "it is served over HTTPS or from the computer it runs on; it is an installable web app, not a store "
            "app, and nothing is submitted to any app store.\n\n"
            "## What it needs\n"
            "No secret, no key and no account: none is kept in this repository and none is needed to serve it. The "
            "pages carry their own content security policy (connect-src 'none').\n\n"
            "## The platform's planned hosting\n"
            "The platform plans to offer static hosting on Google Cloud. That is a plan, not done: this repository "
            "has not been put there or anywhere else, and no account has been made for it.\n")


def repo_files(vsb: Dict[str, Any], generated: Dict[str, bool], slug: str) -> Dict[str, str]:
    """The files this module adds to the entity's repository, each the same bytes for the same record. Refused (409)
    where a dependency record would list a component or name a host."""
    name = str(vsb.get("name") or vsb.get("vsb_id") or "")
    return {"package.json": json.dumps(package_json(vsb, slug), indent=2) + "\n",
            ".node-version": NODE_MAJOR + "\n",
            "DEPENDENCIES.md": dependencies_md(name),
            "DEPLOY.md": deploy_md(name, generated),
            "sbom.json": json.dumps(sbom(vsb), indent=2) + "\n",
            "tests/app.test.mjs": APP_TEST_JS,
            "tests/repository.test.mjs": REPO_TEST_JS}


# ── reproducible bytes ────────────────────────────────────────────────────────────────────────────────────────────
def sums(root) -> Dict[str, Any]:
    """SHA256SUMS's text (sha256sum's own format, sorted by path) and the build digest, from the files on disk."""
    root = pathlib.Path(root)
    rows = []
    for p in sorted(root.rglob("*"), key=lambda q: q.relative_to(root).as_posix()):
        if p.is_file() and ".git" not in p.relative_to(root).parts:
            rel = p.relative_to(root).as_posix()
            if rel not in BUILD_RECORDS:
                rows.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {rel}")
    text = "\n".join(rows) + "\n"
    return {"text": text, "digest": hashlib.sha256(text.encode("utf-8")).hexdigest(), "file_count": len(rows),
            "records_left_out": list(BUILD_RECORDS), "basis": BUILD_BASIS}


# ── nothing of another entity's or the platform's own ─────────────────────────────────────────────────────────────
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
IPV4 = re.compile(r"(?<![\d.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![\d.])")
#  G116 review 2 - an IPv6 address (full, or shortened with "::" and holding a digit), other than loopback (::1)
IPV6 = re.compile(r"(?i)(?<![\w:])(?:(?:[0-9a-f]{1,4}:){7}[0-9a-f]{1,4}|(?=[0-9a-f:]*\d)(?:[0-9a-f]{1,4}:){1,7}:"
                  r"(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4}){0,6})?|::(?:[0-9a-f]{1,4}:){0,6}[0-9a-f]{1,4})(?![\w:])")
HOME = re.compile(r"(?:/home/[A-Za-z0-9._-]+/|/Users/[A-Za-z0-9._-]+/|[A-Za-z]:\\\\?Users\\\\?)")
REGISTERS = ("FOLLOWUPS.json", "FABLE_DELIVERY_PROMPT", "WORKSTATION_IDBO_LIVING_PLAN", "owner_records",
             "users.json", "vsb_entities/")


def _platform_paths() -> List[str]:
    from agentic_core import store_paths
    out = set()
    for p in (getattr(store_paths, "DATA_DIR", None), pathlib.Path(__file__).resolve().parents[2]):
        if p:
            for q in {str(p), os.path.realpath(str(p))}:
                if len(q) > 4:
                    out.add(q)
    return sorted(out)


def foreign(texts: Dict[str, str], own_id: str, other_ids: Iterable[str]) -> List[Dict[str, str]]:
    """What in the repository's files is not this entity's own: another entity's id, the platform's own folders, a
    home folder, an email address, a network address other than loopback, a platform register. Each finding names
    the file and the kind, never the value."""
    others = sorted({str(i) for i in other_ids if i and str(i) != own_id and len(str(i)) >= 6}, key=len, reverse=True)
    other_re = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(i) for i in others) + r")(?![\w-])") if others else None
    paths = _platform_paths()
    out: List[Dict[str, str]] = []
    for path in sorted(texts):
        t = texts[path]
        kinds = []
        if other_re and other_re.search(t):
            kinds.append("another entity's id")
        if any(p in t for p in paths):
            kinds.append("a folder of the platform's own (its data root or its source tree)")
        if HOME.search(t):
            kinds.append("a home folder")
        if EMAIL.search(t):
            kinds.append("an email address")
        if any(m.group(1) != "127" and m.group(0) != "0.0.0.0" and all(int(g) < 256 for g in m.groups())
               for m in IPV4.finditer(t)) or any(m.group(0) != "::1" for m in IPV6.finditer(t)):
            kinds.append("a network address other than loopback")
        if any(r in t for r in REGISTERS):
            kinds.append("a register of the platform's own")
        out += [{"path": path, "kind": k} for k in kinds]
    return out


def tree_texts(root, overrides: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Every file under root but .git, as text, with OVERRIDES (the files about to be written) in place of disk."""
    root = pathlib.Path(root)
    texts: Dict[str, str] = {}
    if root.is_dir():
        for p in root.rglob("*"):
            if p.is_file() and ".git" not in p.relative_to(root).parts:
                try:
                    texts[p.relative_to(root).as_posix()] = p.read_bytes().decode("utf-8", "replace")
                except OSError:
                    continue
    texts.update(overrides or {})
    return texts


# ── the tests, run in the namespace box ───────────────────────────────────────────────────────────────────────────
def run_tests_in_box(repo, work, timeout: float = 120) -> Dict[str, Any]:
    """Run the repository's own tests (TEST_COMMAND) in the namespace box: network none, the repository read-only,
    one writable work folder, an environment built from nothing. Refused where the box is not evaluable (not a
    worker, not Linux, no bubblewrap) or Node.js is absent: never run outside the box."""
    from agentic_core.sandbox import contain, namespace
    a = namespace.availability()
    if not a["available"]:
        raise Refused(503, a["why"])
    node = shutil.which("node")
    if not node:
        raise Refused(503, "not evaluable here: Node.js is absent, so the repository's tests cannot be run")
    node = os.path.realpath(node)
    env = contain.scrubbed_env(str(work), None)
    #  the TAP reporter named, not left to Node's default: Node 23 and later print the spec reporter ("ℹ pass 9") even
    #  when stdout is not a terminal, and the counts below are read from TAP's "# pass 9" lines
    argv = namespace.wrap([node, "--test", "--test-reporter=tap", *TEST_FILES], copy=pathlib.Path(repo), work=pathlib.Path(work), env=env,
                          bwrap=a["bwrap"], extra_ro=[str(pathlib.Path(node).parents[1])])
    r = contain.run_argv(argv, str(repo), env, timeout, cpu_seconds=int(timeout), address_mb=8192)
    counts = {k: int(v) for k, v in re.findall(r"(?m)^# (pass|fail|tests) (\d+)$", r.get("stdout") or "")}
    return {"exit": r.get("exit"), "passed": r.get("exit") == 0 and counts.get("fail", 1) == 0 and counts.get("pass", 0) > 0,
            "counts": counts, "stdout": r.get("stdout") or "", "stderr": r.get("stderr") or "",
            "timed_out": r.get("timed_out"), "in_box": True, "network": "none"}


# ── the JavaScript the repository carries (the same bytes for every entity) ─────────────────────────────────────
APP_TEST_JS = r"""// The app's own tests, written into this repository by the generator that wrote the app (tests/app.test.mjs).
// They need Node.js's own test runner and nothing else: no package is installed, nothing is fetched, and they read
// only this repository's files. Run them from the repository's folder with:  node --test tests/
//
// Each app folder (webapp/, mobile/) whose page carries a solution kit is loaded as it is written: the page's own
// data, the kit's own script, a storage that stands in for the browser's. One workflow of the kit is completed
// through the page's own buttons, the page is loaded again with the same storage, and what was entered is still
// there. Every network call the script could make is stood in for and recorded, and none may be made.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const SURFACES = ['webapp', 'mobile'];
const OUTBOUND = [/\bfetch\s*\(/, /XMLHttpRequest/, /\bWebSocket\b/, /sendBeacon/, /\bEventSource\b/];
const ENT = { '&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'" };
const unesc = (s) => s.replace(/&(?:amp|lt|gt|quot|#39);/g, (m) => ENT[m]);
const VOID = new Set(['input', 'br', 'img', 'meta', 'link', 'hr']);

// ── a small stand-in for the parts of a page the kit's script uses ──────────────────────────────────────────────────
class El {
  constructor(tag, attrs) {
    this.tagName = tag.toUpperCase();
    this.attrs = attrs;
    this.id = attrs.id || '';
    this.value = attrs.value || '';
    this.checked = 'checked' in attrs;
    this.text = '';
    this.onclick = null;
    this.onchange = null;
    this.files = null;
    this.dataset = {};
    for (const k of Object.keys(attrs)) {
      if (k.startsWith('data-')) this.dataset[k.slice(5).replace(/-(\w)/g, (_, c) => c.toUpperCase())] = attrs[k];
    }
  }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  click() { if (this.onclick) this.onclick(); }
  get textContent() { return this.text; }
  set textContent(v) { this.text = String(v); }
  remove() {}
}

function attrsOf(s) {
  const a = {};
  s.replace(/([\w-]+)(?:="([^"]*)")?/g, (_, k, v) => { a[k] = v === undefined ? '' : unesc(v); return ''; });
  return a;
}

class Box extends El {
  constructor() { super('div', { id: 'app' }); this.kids = []; this.html = ''; }
  set innerHTML(html) {
    this.html = String(html);
    this.kids = [];
    this.text = '';
    const open = [];
    const re = /<(\/?)([a-zA-Z][\w-]*)([^>]*)>|([^<]+)/g;
    let m;
    while ((m = re.exec(this.html))) {
      if (m[4] !== undefined) {
        const t = unesc(m[4]);
        this.text += t;
        for (const e of open) e.text += t;
        continue;
      }
      const tag = m[2].toLowerCase();
      if (m[1]) {
        const i = open.map((e) => e.tagName).lastIndexOf(tag.toUpperCase());
        if (i >= 0) {
          const [closed] = open.splice(i, open.length - i);
          if (tag === 'option') {
            const sel = open.slice().reverse().find((e) => e.tagName === 'SELECT');
            if (sel && !sel.picked) { sel.value = closed.text; sel.picked = true; }
          }
        }
        continue;
      }
      const el = new El(tag, attrsOf(m[3]));
      this.kids.push(el);
      if (!VOID.has(tag)) open.push(el);
    }
  }
  get innerHTML() { return this.html; }
  querySelectorAll(sel) {
    const m = /^\[([\w-]+)\]$/.exec(sel);
    if (!m) throw new Error(`the stand-in page answers only [attribute] selectors, not ${sel}`);
    return this.kids.filter((e) => m[1] in e.attrs);
  }
  find(id) { for (let i = this.kids.length - 1; i >= 0; i--) if (this.kids[i].id === id) return this.kids[i]; return null; }
}

function page(surface) {
  const p = join(ROOT, surface, 'index.html');
  if (!existsSync(p)) return null;
  const html = readFileSync(p, 'utf8');
  const m = html.match(/<script type="application\/json" id="appdata">([\s\S]*?)<\/script>/);
  const js = existsSync(join(ROOT, surface, 'kit.js')) ? readFileSync(join(ROOT, surface, 'kit.js'), 'utf8') : '';
  let data = null;
  try { data = m ? JSON.parse(m[1]) : null; } catch (e) { data = null; }
  return { surface, html, raw: m ? m[1] : '', data, js };
}

const kitPages = SURFACES.map(page).filter((p) => p && p.data && p.data.kit && p.data.kit.built);

function boot(p, storage, calls) {
  const app = new Box();
  const appdata = new El('script', { id: 'appdata' });
  appdata.text = p.raw;
  const document = {
    getElementById: (id) => (id === 'app' ? app : id === 'appdata' ? appdata : app.find(id)),
    createElement: (t) => new El(t, {}),
    body: { appendChild() {} },
  };
  const stop = (what) => function () { calls.push(what); throw new Error('no network'); };
  const ctx = {
    document,
    localStorage: {
      getItem: (k) => (storage.has(k) ? storage.get(k) : null),
      setItem: (k, v) => { storage.set(k, String(v)); },
      removeItem: (k) => { storage.delete(k); },
    },
    navigator: { sendBeacon: stop('sendBeacon') },
    fetch: stop('fetch'),
    XMLHttpRequest: stop('XMLHttpRequest'),
    WebSocket: stop('WebSocket'),
    EventSource: stop('EventSource'),
    Blob: function Blob() {},
    URL: { createObjectURL: () => '' },
    FileReader: function FileReader() {},
  };
  vm.runInNewContext(p.js, ctx, { filename: `${p.surface}/kit.js` });
  const u = {
    app,
    type(id, v) { const el = document.getElementById(id); assert.ok(el, `the page has no field ${id}`); el.value = v; },
    press(name) {
      const el = app.kids.find((e) => e.tagName === 'BUTTON' && e.text.trim() === name);
      assert.ok(el, `the page has no button "${name}"`);
      el.click();
    },
    tab(label) {
      const el = app.kids.find((e) => e.tagName === 'BUTTON' && 'tab' in e.dataset && e.text === label);
      assert.ok(el, `the page has no tab "${label}"`);
      el.click();
    },
    tabs() { return app.kids.filter((e) => e.tagName === 'BUTTON' && 'tab' in e.dataset).map((e) => e.text); },
    says(t) { assert.ok(app.text.includes(t), `the page does not say ${JSON.stringify(t)}`); },
    pick() { const el = document.getElementById('pick'); return el ? el.value : ''; },
  };
  return u;
}

function session(p) {
  const storage = new Map();
  const calls = [];
  const K = p.data.kit;
  const label = (m) => K.modules[m].label;
  return {
    K, calls, label,
    load: () => boot(p, storage, calls),
    stored: () => JSON.parse(storage.get(K.store_key) || 'null'),
  };
}

function addService(s, u) {
  u.tab(s.label('products_services'));
  u.type('svc-name', 'A test service');
  u.press('Add');
}

// ── one workflow per kit, through the page's own buttons, then the page loaded again ──────────────────────────────────
const FLOWS = {
  appointments(s) {
    let u = s.load();
    addService(s, u);
    u.tab(s.label('scheduling'));
    const what = u.pick();
    assert.ok(what, 'nothing can be booked');
    u.type('bk-who', 'A Test Client');
    u.type('bk-day', '2027-01-04');
    u.type('bk-time', '10:00');
    u.press('Request the booking');
    u.says('Booking requested.');
    u.press('Confirm');
    u.says('confirmed');
    u = s.load();
    u.tab(s.label('scheduling'));
    u.says(`${what} for A Test Client`);
    u.says('confirmed');
    assert.equal(s.stored().db.bookings.length, 1);
  },
  catalogue_orders(s) {
    let u = s.load();
    addService(s, u);
    u.tab(s.label('orders'));
    const what = u.pick();
    assert.ok(what, 'nothing can be ordered');
    u.says('Payment is not available in this app');
    u.type('or-who', 'A Test Customer');
    u.type('or-qty', '2');
    u.press('Request the order');
    u.says('Order requested.');
    u = s.load();
    u.tab(s.label('orders'));
    u.says(`2 x ${what} for A Test Customer`);
    assert.equal(s.stored().db.orders[0].state, 'requested');
    assert.doesNotMatch(u.app.innerHTML, /checkout|card number|pay now/i);
  },
  courses(s) {
    let u = s.load();
    addService(s, u);
    u.tab(s.label('scheduling'));
    const what = u.pick();
    assert.ok(what, 'nothing can be enrolled on');
    u.says('adults only');
    assert.ok(!u.app.kids.some((e) => e.tagName === 'INPUT' && ['number', 'date'].includes(e.attrs.type)), 'an age is asked');
    const box = () => u.app.find('en-adult');
    assert.ok(box() && box().checked === false, 'the 18-or-over box is not there, unticked');
    u.type('en-who', 'A Test Learner');
    u.press('Ask to enrol');
    u.says('Refused: this course is for adults only');
    assert.equal(s.stored().db.enrolments.length, 0, 'an enrolment not declared 18 or over was kept');
    u.type('en-who', 'A Test Adult');
    box().checked = true;
    u.press('Ask to enrol');
    u.says('Enrolment requested.');
    const kept = s.stored().db.enrolments;
    assert.equal(kept.length, 1);
    assert.deepEqual(Object.keys(kept[0]).sort(), ['at', 'state', 'what', 'who'], 'more than the enrolment was kept');
    u = s.load();
    u.tab(s.label('scheduling'));
    u.says(`${what} for A Test Adult`);
  },
  intake_proposals(s) {
    let u = s.load();
    u.tab(s.label('projects_workflows'));
    u.type('br-who', 'A Test Firm');
    u.type('br-what', 'A test brief');
    u.press('Describe it');
    u.says('Brief received.');
    u.press('Proposal drafted');
    u.says('proposal drafted');
    u.tab(s.label('documents'));
    u.type('doc-title', 'A test proposal');
    u.type('doc-for', 'A Test Firm');
    u.type('doc-body', 'Two beds and a path.');
    u.press('Keep it');
    u.says('Kept as a draft.');
    u.press('Mark final');
    u.says('final');
    u = s.load();
    u.tab(s.label('projects_workflows'));
    u.says('A test brief - A Test Firm');
    u.says('proposal drafted');
    assert.equal(s.stored().db.documents[0].state, 'final');
  },
  requests_reports(s) {
    let u = s.load();
    u.tab(s.label('support'));
    u.type('rq-kind', 'report');
    u.type('rq-who', 'A Test Tenant');
    u.type('rq-what', 'A dripping tap');
    u.type('rq-where', 'Flat 2');
    u.press('Make it');
    u.says('Kept as open.');
    u.tab(s.label('projects_workflows'));
    u.press('Move to in progress');
    u.says('in progress');
    u = s.load();
    u.tab(s.label('projects_workflows'));
    u.says('report: A dripping tap (Flat 2) - A Test Tenant');
    u.says('in progress');
  },
};

if (!kitPages.length) {
  test('no app here carries a solution kit, so no workflow is run', () => {
    for (const surface of SURFACES) {
      const p = page(surface);
      if (p) assert.ok(p.html.includes('<html'), `${surface}/index.html is not a page`);
    }
  });
}

for (const p of kitPages) {
  const kit = p.data.kit.kit;
  test(`${p.surface}: the page makes no network call and loads only its own script`, () => {
    assert.match(p.html, /connect-src 'none'/);
    for (const re of OUTBOUND) assert.doesNotMatch(p.js, re);
    const scripts = [...p.html.matchAll(/<script[^>]*\ssrc="([^"]+)"/g)].map((x) => x[1]);
    assert.deepEqual(scripts, ['kit.js']);
  });
  test(`${p.surface}: the page shows exactly the ${kit} kit's modules, for this business`, () => {
    const s = session(p);
    const u = s.load();
    assert.deepEqual(u.tabs(), Object.keys(s.K.modules).map(s.label));
    assert.ok(p.data.name && u.app.text.includes(p.data.name), 'the page does not name the business');
    assert.deepEqual(s.calls, []);
  });
  test(`${p.surface}: one ${kit} workflow is completed and survives a reload`, () => {
    assert.ok(FLOWS[kit], `no workflow is written for the ${kit} kit`);
    const s = session(p);
    FLOWS[kit](s);
    assert.deepEqual(s.calls, [], 'the app made a network call');
  });
}
"""

REPO_TEST_JS = r"""// The repository's own records, checked from this folder alone (tests/repository.test.mjs, written by the generator).
// Node.js's own test runner and nothing else: run with  node --test tests/
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const RECORDS = new Set(__RECORDS__);
const HOST = /(?:[a-z][a-z0-9+.-]*:\/\/|\bwww\.|\b(?:\d{1,3}\.){3}\d{1,3}\b)/i;

function files(dir) {
  const out = [];
  for (const name of readdirSync(dir)) {
    if (name === '.git' || name === 'node_modules') continue;
    const p = join(dir, name);
    if (statSync(p).isDirectory()) out.push(...files(p));
    else out.push(relative(ROOT, p).split(sep).join('/'));
  }
  return out;
}
const read = (p) => readFileSync(join(ROOT, p), 'utf8');

test('SHA256SUMS lists every file but the records of a generation, and each digest is the file on disk', () => {
  assert.ok(existsSync(join(ROOT, 'SHA256SUMS')), 'SHA256SUMS is missing');
  const rows = read('SHA256SUMS').trim().split('\n').map((l) => { const m = /^([0-9a-f]{64}) {2}(.+)$/.exec(l); assert.ok(m, `a line of SHA256SUMS is not "digest  path": ${l}`); return [m[2], m[1]]; });
  const listed = rows.map((r) => r[0]);
  assert.deepEqual(listed, [...listed].sort(), 'SHA256SUMS is not sorted by path');
  const expected = files(ROOT).filter((p) => !RECORDS.has(p)).sort();
  assert.deepEqual(listed, expected, 'SHA256SUMS does not list exactly the files on disk');
  for (const [p, d] of rows) assert.equal(createHash('sha256').update(readFileSync(join(ROOT, p))).digest('hex'), d, `${p} is not the bytes SHA256SUMS records`);
});

test('the app depends on nothing: no package, no component, no host', () => {
  const pkg = JSON.parse(read('package.json'));
  assert.deepEqual(pkg.dependencies, {});
  assert.deepEqual(pkg.devDependencies, {});
  assert.equal(pkg.engines.node, `${read('.node-version').trim()}.x`);
  const bom = JSON.parse(read('sbom.json'));
  assert.equal(bom.bomFormat, 'CycloneDX');
  assert.deepEqual(bom.components, []);
  assert.doesNotMatch(JSON.stringify(bom), HOST);
  assert.doesNotMatch(JSON.stringify(pkg), HOST);
});

test('the deploy notes say the repository is not hosted by the platform, and keep no secret', () => {
  const d = read('DEPLOY.md');
  assert.match(d, /not hosted by the platform/);
  assert.match(d, /No secret, no key and no account/);
  assert.match(d, /That is a plan, not done/);
});
""".replace("__RECORDS__", json.dumps(list(BUILD_RECORDS)))
