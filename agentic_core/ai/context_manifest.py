"""W2009 (P7.9; merged round N05) - WHAT THE LOOP WOULD SEND A MODEL, LISTED AND SCREENED BEFORE ANYTHING IS SENT.

build(commission, files_and_ranges, use_class=...) -> a manifest {commit, use_class, data_class, entries [{path, start,
end, sha256}], total_bytes, screened, digest, refused}. The class it carries is repository_text (agentic_core/ai/
data_class.py): bytes of tracked files at a named commit, after the privacy screen. It may be declared:
  * only with a development use class (W2001's register: development_build, development_review) that the register
    permits to carry repository_text;
  * only for paths `git ls-files` lists at that commit;
  * never under data/, docs/fidelity_runs/, the Owner's records (the stores their readers name: the children's
    release in religious_domain/approval_pack.py, the opt-in wording approval and the publisher's sign-off in
    religious_domain/consent.py - read there, never by importing the Owner's writer, which only the Owner's command
    runs) or any store path (agentic_core/store_paths.py's roots, the data root among them);
  * never for a module of a domain KEPT_IN_DOMAINS keeps on the platform (agentic_core/religious_domain/,
    agentic_core/care/, the legal bundle agentic_core/legal/, the children's pages): those stay on the floor.
The exact bytes of every range are screened (agentic_core/privacy_exposure.py screen_bytes: the five kinds of the
privacy screen, an email, an IP address, a model id's shape and a run of Arabic carrying marks); one finding refuses
the whole send. Nothing is skipped for a small file. A refused manifest says why and carries no text.
material(manifest) -> the text to hand the model as MATERIAL (agentic_core/ai/loop_prompt.py), only for a manifest that
was not refused; the manifest's digest goes into the call evidence and the manifest is kept with the job."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
from typing import Any, Dict, List, Optional

DATA_CLASS = "repository_text"
TREE = pathlib.Path(__file__).resolve().parents[2]
NEVER_PREFIXES = ("data/", "docs/fidelity_runs/")
#  the modules of the domains KEPT_IN_DOMAINS keeps on the platform (religion, care and health, children's education)
#  and the legal bundle: by module path, so a file in them never leaves, whatever it holds
KEPT_MODULES = ("agentic_core/religious_domain/", "agentic_core/care/", "agentic_core/legal/",
                "apps/workstation-superapp/src/pages/children/", "apps/workstation-superapp/src/components/children/")
#  review 1 (N05): the prefixes above missed most of the kept domains' modules - agentic_core/api/religion.py, care.py,
#  child_mode.py, qep_*.py, quran_quotes.py, agentic_core/reactor/religion/, agentic_core/governance/legal/,
#  agentic_core/auth/child_accounts.py, the QEP components and the Religion and Care hubs, knowledge/Religion/,
#  products/Religion/ and products/Care/, and their copies under _archive/ - over 500 tracked files. A path is refused
#  when any part of it NAMES a kept domain (in the one kept-text form, W2901), wherever it lies; refusing too much is the
#  safe side.
KEPT_WORDS = re.compile(r"religio|quran|qur.an|islam|tafsir|hadith|fiqh|sirah|tajw[ie]e?d|qiraat|aqidah|dawah|"
                        r"tazkiyah|ijazah|scholar|(?<![a-z])qep|(?<![a-z])care(?!er)|medical|clinical|legal|child|kids|"
                        r"pupil|safeguard")


def kept_form(rel: str) -> str:
    """W2901 - the form of a path the kept screen reads (agentic_core/ai/data_class.py kept_text_form)."""
    from agentic_core.ai import data_class as _dc
    return _dc.kept_text_form(rel)


MAX_FILES = 40
MAX_BYTES = 400_000
COMMIT = re.compile(r"^[0-9a-f]{7,64}$")


class Refused(ValueError):
    """A manifest that is not built, with the reason; nothing was read into it."""


def _git(*args: str, data: Optional[bytes] = None) -> bytes:
    #  merged round G07 (W2011): reached from the app now (the replay's job runner); a machine with no git is a refusal
    try:
        r = subprocess.run(["git", *args], cwd=str(TREE), capture_output=True, input=data, timeout=120,
                           env={"PATH": __import__("os").environ.get("PATH", ""), "GIT_TERMINAL_PROMPT": "0",
                                "GIT_NO_LAZY_FETCH": "1", "HOME": str(TREE / ".git")})
    except (OSError, subprocess.SubprocessError):
        raise Refused(f"git {args[0]} could not be run here, so nothing is listed or sent") from None
    if r.returncode != 0:
        raise Refused(f"git {args[0]} could not be read at this commit")
    return r.stdout


def declarable(use_class: Any) -> Optional[str]:
    """Why repository_text may not be declared with this use class, or None when it may."""
    if not isinstance(use_class, str) or not use_class.startswith("development_"):
        return f"repository text is declared only with a development use class, not {str(use_class)[:40]!r}"
    from agentic_core.ai import use_register
    if not use_register.permitted(use_class, DATA_CLASS):
        return f"W2001's register does not permit {use_class} to carry repository text"
    return None


def _store_roots() -> List[str]:
    """The store roots, as paths relative to the tree when they lie inside it (store_paths.py and the Owner's
    records), casefolded with a trailing slash."""
    out = []
    from agentic_core import store_paths as sp
    cands = [getattr(sp, n, None) for n in ("DATA_DIR", "LOG_DIR", "GENOME_DIR", "MODELS_DIR", "L7_DIR")]
    cands += [getattr(sp, n, None) for n in ("MEMORY_FILE", "INTERACTIONS_DB", "L7_REGISTRY_FILE", "MEETING_LOG_FILE")]
    #  CHANGED ON PURPOSE (2026-12-06, after W2205/W2008): the Owner's records' paths are read from the modules that
    #  read them (the same functions the Owner's writer writes through), not by importing the writer: W1728 holds that
    #  nothing under agentic_core imports it
    try:
        from agentic_core.religious_domain import approval_pack as _ap, consent as _cs
        cands += [_ap._release_path(), _cs._path(_cs.APPROVAL_STORE), _cs._path(_cs.SIGNOFF_STORE)]
    except Exception:                                    # noqa: BLE001 - an unread list refuses below
        raise Refused("the Owner's records' paths could not be read, so no manifest is built (fail closed)")
    root = TREE.resolve()
    for c in cands:
        if c is None:
            continue
        c = pathlib.Path(c) if pathlib.Path(c).is_absolute() else TREE / c
        try:
            rel = c.resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        out.append(rel.casefold().rstrip("/") + ("/" if c.suffix == "" else ""))
    return out


def path_refusal(rel: str, tracked: set, roots: List[str]) -> Optional[str]:
    """Why one path may not be in a manifest, or None."""
    low = rel.casefold()
    if "\\" in rel or rel.startswith("/") or ".." in rel.split("/") or "\0" in rel:
        return f"{rel[:80]!r} is not a plain path in the tree"
    if low.startswith(NEVER_PREFIXES):
        return f"{rel} is under data/ or docs/fidelity_runs/, which never leave"
    for r in roots:
        if low == r.rstrip("/") or (r.endswith("/") and low.startswith(r)):
            return f"{rel} is a store path (store_paths.py or the Owner's records), which never leaves"
    #  W2901 (MCP-A01; closes F2): the kept screen reads the one kept-text form (data_class.kept_text_form: Cf removed,
    #  NFKC, casefolded, marks stripped), so a full-width or zero-width spelling of a kept word is a kept word
    form = kept_form(rel)
    if form.startswith(KEPT_MODULES) or KEPT_WORDS.search(form):
        return f"{rel} is a module of a domain kept on the platform (religion, care, legal, children), which never leaves"
    if rel not in tracked:
        return f"{rel} is not a tracked file at this commit"
    return None


def build(commission: Any, files_and_ranges: Any, *, use_class: str, commit: Optional[str] = None,
          markers: Optional[List[str]] = None) -> Dict[str, Any]:
    """The manifest for one send (see the module). Raises Refused for what is never built; a manifest whose screen
    finds anything comes back with refused set and its findings by kind, path and line, and no text."""
    why = declarable(use_class)
    if why:
        raise Refused(why)
    if not isinstance(files_and_ranges, list) or not files_and_ranges or len(files_and_ranges) > MAX_FILES:
        raise Refused(f"a manifest names 1 to {MAX_FILES} files")
    commit = commit or _git("rev-parse", "HEAD").decode().strip()
    if not COMMIT.fullmatch(commit):
        raise Refused("the commit is not a commit id")
    tracked = set(p for p in _git("ls-tree", "-r", "-z", "--name-only", commit).decode("utf-8", "replace").split("\0") if p)
    roots = _store_roots()
    from agentic_core import privacy_exposure as pe
    marks = markers if markers is not None else pe.load_markers()
    if marks is None:                            # review 1 (N05): a screen that cannot read the names refuses
        raise Refused("the private-marker list could not be read, so names cannot be screened and nothing is sent "
                      "(fail closed)")
    entries, findings, texts, total = [], [], [], 0
    for item in files_and_ranges:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise Refused("a manifest entry is not {path, start, end}")
        rel = item["path"]
        no = path_refusal(rel, tracked, roots)
        if no:
            raise Refused(no)
        raw = _git("show", f"{commit}:{rel}")
        lines = raw.split(b"\n")
        start = int(item.get("start") or 1)
        end = int(item.get("end") or len(lines))
        if not 1 <= start <= end <= len(lines):
            raise Refused(f"{rel}: the range {start}-{end} is not within its {len(lines)} lines")
        chunk = b"\n".join(lines[start - 1:end])
        total += len(chunk)
        if total > MAX_BYTES:
            raise Refused(f"a manifest carries at most {MAX_BYTES} bytes")
        for f in pe.screen_bytes(rel, chunk, marks):
            findings.append({k: f[k] for k in ("path", "kind", "line", "what")})
        entries.append({"path": rel, "start": start, "end": end, "sha256": hashlib.sha256(chunk).hexdigest()})
        texts.append((rel, start, end, chunk.decode("utf-8", "replace")))
    m: Dict[str, Any] = {"commission": str(commission)[:80] if commission is not None else None, "commit": commit,
                         "use_class": use_class, "data_class": DATA_CLASS, "entries": entries, "total_bytes": total,
                         "screened": {"verdict": "refused" if findings else "nothing found",
                                      "markers_checked": marks is not None, "findings": findings,
                                      "basis": "agentic_core/privacy_exposure.py screen_bytes on the exact bytes of "
                                               "each range; a screen may refuse, never clear"},
                         "refused": bool(findings)}
    m["digest"] = hashlib.sha256(json.dumps({k: m[k] for k in ("commit", "use_class", "entries")},
                                            sort_keys=True).encode("utf-8")).hexdigest()
    if not findings:
        m["_texts"] = texts                       # held in memory for material(); never kept with the job
    return m


def kept(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """What is kept with the job: the manifest without its text."""
    return {k: v for k, v in manifest.items() if not k.startswith("_")}


def material(manifest: Dict[str, Any]) -> str:
    """The manifest's text, each range headed by its path and lines; only for a manifest that was not refused."""
    if manifest.get("refused") or "_texts" not in manifest:
        raise Refused("a refused manifest sends nothing")
    return "\n\n".join(f"[{rel} lines {s}-{e}]\n{t}" for rel, s, e, t in manifest["_texts"])


#  W2906 (MCP-A06, P14.8; merged round G23) - AN MCP RESULT IN THE MANIFEST: an entry of the kind mcp_result names the
#  row, the tool, the result's digest and its size, never its text. A result carrying material a kept class holds
#  (religion, care, children's education: data_class.why_kept over the one kept-text form) is refused here, so it is
#  never fenced and never reaches a model. agentic_core/mcp/material.py is the only caller.
MCP_RESULT = "mcp_result"


def mcp_result_entry(result: Dict[str, Any]) -> Dict[str, Any]:
    """The manifest entry for one MCP result (the perimeter's shape: {untrusted: "outside MCP", row, tool, outcome,
    texts, result_sha256}); Refused for anything else, for an outcome other than answered, or for kept material."""
    if not isinstance(result, dict) or result.get("untrusted") != "outside MCP" or not isinstance(result.get("texts"),
                                                                                                   list):
        raise Refused("an MCP result is the perimeter's answer, marked untrusted; nothing else is an mcp_result")
    if result.get("outcome") != "answered":
        raise Refused(f"an MCP result whose outcome is {str(result.get('outcome'))[:40]!r} is not material")
    texts = [t for t in result["texts"] if isinstance(t, str)]
    if len(texts) != len(result["texts"]):
        raise Refused("an MCP result's content is text only")
    from agentic_core.ai import data_class as _dc
    kept = _dc.why_kept("general", *[_dc.kept_text_form(t) for t in texts])
    if kept:
        raise Refused(f"an MCP result carrying material the platform keeps ({kept.get('names') or kept.get('by')}) "
                      "is never handed to a model")
    blob = "\n".join(texts).encode("utf-8")
    return {"kind": MCP_RESULT, "data_class": MCP_RESULT, "row": str(result.get("row"))[:64],
            "tool": str(result.get("tool"))[:64], "result_sha256": hashlib.sha256(blob).hexdigest(),
            "bytes": len(blob)}
