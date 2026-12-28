"""G128 (P18.16) - THE IP AND LICENCE-HISTORY INVENTORY: THE SOLICITOR'S PACK, PREPARED ONLY.

    python scripts/ip_licence_pack.py                        # print the summary; writes nothing
    python scripts/ip_licence_pack.py --write [--as-of REV]  # write docs/IP_LICENCE_PACK.json and docs/IP_LICENCE_PACK.md
    python scripts/ip_licence_pack.py --check                # exit 1: the outputs are stale, or carry what they may not
    python scripts/ip_licence_pack.py --check --at-head      # the same, and exit 1 when a commit is later than the pack

Six parts, each READ from the record that holds it: (1) first-party authorship by commit, from git's own history;
(2) the licence boundary, FOUND by git (each commit whose LICENSE says all rights reserved and whose parent's gives the
Apache License; when the change was committed more than once, every one is reported with its date), never typed here; (3) third-party packages, carried from the licence census
(docs/CAPABILITY_CENSUS.json; its own check is scripts/capability_census.py --check-supply) and never scanned again;
(4) vendored schemas, from the protocol register's records (docs/PROTOCOL_REGISTER.json), and every other file that came
whole or in part from an outside word list, data set or publication, with its licence, its source and whether it ships
(FU-3773; a data file, or a Markdown document that ships, that carries a licence's words, or that cannot be read as text, and is not listed is red); (5) the templates the
platform writes into an entity's repository and the terms statement they carry, read from the generator's source;
(6) questions for the solicitor, with no answer given.

IT STATES RECORDS, NEVER A LEGAL OPINION, AND NOTHING IS SENT: no network, no outside account, no letter. NOBODY IS
NAMED: identities are compared in memory only; an output holds counts and commit ids, "the Owner", and "AI-assisted
(trailer)". Before a write, and at every check, the outputs are refused (exit 1) if they carry a name or an email that
git's history holds, or an email, web address, IP address, pound figure, model id or credential shape.

THE PACK IS READ AT ONE COMMIT (as_of). It cannot count the commit that carries it, so --check reads the history again
at as_of and is red when as_of is not in this branch's history, when LICENSE has changed since, or when any part
differs; later commits are said, and are red only with --at-head (for the day the pack is handed over). --write keeps
the recorded as_of unless --as-of moves it: a commit that is about to be amended or rebased is never picked silently.
Exit 2 when the history cannot be read whole (no git, a shallow clone): it examined nothing, which is never a pass.
"""
from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT_JSON = "docs/IP_LICENCE_PACK.json"
OUT_MD = "docs/IP_LICENCE_PACK.md"
CENSUS = "docs/CAPABILITY_CENSUS.json"
GENERATOR = "agentic_core/api/vsb.py"
LICENCE_FILE = "LICENSE"
MOST_COMMITS = 100_000
SECONDS = 120                     # every git command's limit
SHOWN = 12                        # characters of a commit id in the outputs
OWNER, AI = "the Owner", "AI-assisted (trailer)"
AUTHORS = {
    "owner": "the Owner's author identity",
    "ai_or_bot": "an AI assistant's or an automated account's author identity",
    "local_build": "a local build identity on a reserved or local address, which identifies no person",
    "unresolved": "an identity this inventory does not resolve",
}
#  the words that make an identity or a trailer an AI assistant's; compared in memory, never written out
_AI = re.compile(r"(?i)\b(?:claude|anthropic|jules|qwen|copilot|gemini|codex|cursor|devin|chatgpt|openai|llama)\b|\[bot\]")
_LOCAL = re.compile(r"(?i)@(?:[a-z0-9.-]+\.)?(?:example\.(?:com|org|net)|localhost|local|invalid|test)$")
_TRAILER = re.compile(r"(?im)^(?:co-authored-by|co-developed-by|assisted-by|generated-by)[ \t]*:[ \t]*(.+)$")
_RESERVED = re.compile(r"(?i)\ball rights reserved\b")
_APACHE = re.compile(r"(?i)\bapache license\b")
_STATED = re.compile(r"(?i)versions published before (\d{4}-\d{2}-\d{2}) were released under the apache license")


class Refused(Exception):
    """The pack could not be made, in words. code 2: nothing was examined; 1: what was found cannot be written."""

    def __init__(self, said: str, code: int = 2):
        super().__init__(said)
        self.code = code


def _git(root: pathlib.Path, *args: str, data: Optional[bytes] = None) -> bytes:
    #  no transport is allowed: in a partial clone git would otherwise fetch a missing object from the remote by itself
    env = {**os.environ, "GIT_ALLOW_PROTOCOL": "none"}
    try:
        r = subprocess.run(["git", "-c", "log.showSignature=false", "-c", "core.quotePath=false", *args], cwd=str(root),
                           input=data, capture_output=True, timeout=SECONDS, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Refused(f"git could not be run ({type(e).__name__}): examined nothing") from None
    if r.returncode:
        raise Refused(f"git {args[0]} did not answer: examined nothing")
    return r.stdout


def _json(root: pathlib.Path, rel: str) -> Any:
    try:
        return json.loads((root / rel).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Refused(f"{rel} could not be read ({type(e).__name__}): examined nothing") from None


# ── the history: one bounded command ────────────────────────────────────────────────────────────────────────────────
def _whole(root: pathlib.Path) -> None:
    if _git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise Refused("this clone is shallow, so its history is not whole: examined nothing")


def read_history(root: pathlib.Path, rev: str) -> List[Dict[str, Any]]:
    """Every commit reachable from REV, newest first, by ONE git command with a limit on its count and its time."""
    _whole(root)
    raw = _git(root, "log", "-z", f"--max-count={MOST_COMMITS + 1}", "--no-notes", "--no-mailmap", "--date-order",
               "--format=%H%x1f%P%x1f%cs%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B", rev, "--")
    out = []
    for rec in raw.decode("utf-8", "replace").split("\0"):
        if not rec.strip():
            continue
        h, parents, day, an, ae, cn, ce, body = rec.lstrip("\n").split("\x1f", 7)
        out.append({"id": h, "parents": parents.split(), "day": day, "author": (an, ae), "committer": (cn, ce),
                    "trailers": [t.strip() for t in _TRAILER.findall(body)]})
    if not out:
        raise Refused("git listed no commit: examined nothing")
    if len(out) > MOST_COMMITS:
        raise Refused(f"the history holds more than {MOST_COMMITS} commits, this command's limit: nothing was written")
    return out


def _kind(identity: Tuple[str, str]) -> Optional[str]:
    name, email = identity
    if _AI.search(name) or _AI.search(email):
        return "ai_or_bot"
    return "local_build" if _LOCAL.search(email) else None


def owner_identity(history: List[Dict[str, Any]]) -> Tuple[str, str]:
    """The one identity that began the history: of the commits with no parent, the author that is neither an AI
    assistant's nor a local build's. Found, never typed; refused when it is not exactly one."""
    roots = {c["author"] for c in history if not c["parents"] and _kind(c["author"]) is None}
    if len(roots) != 1:
        raise Refused(f"the Owner's identity is not one identity among the first commits ({len(roots)} found): "
                      "nothing was written")
    return roots.pop()


def _trailer_name(t: str) -> str:
    return t.split("<", 1)[0].strip()


def forbidden_names(history: List[Dict[str, Any]]) -> Set[str]:
    """What no output may hold: every email of the history, and every person's name (an author, committer or
    co-author that is not an AI assistant's or a local build's) and the part of their address before the @, each
    whole and by its parts of four letters or more."""
    out: Set[str] = set()
    for c in history:
        ids = [c["author"], c["committer"]]
        for t in c["trailers"]:
            m = re.search(r"<([^>]*)>", t)
            ids.append((_trailer_name(t), m.group(1) if m else ""))
        for name, email in ids:
            if "@" in email:
                out.add(email.lower())
            if _kind((name, email)) is None and name.lower() != "github":     # the host's own web committer
                at = email.split("@", 1)[0]                # an address can hold a surname that no name field does
                out |= {p.strip().lower() for p in (name, at, *re.findall(r"[^\W\d_]+", f"{name} {at}"))
                        if len(p.strip()) >= 4}
    return out


def _ids(commits: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """A group as a count, its first and last commit with their days, and every id, oldest first."""
    rows = list(commits)[::-1]

    def end(c: Dict[str, Any]) -> Dict[str, str]:
        return {"commit": c["id"][:SHOWN], "date": c["day"]}
    return {"count": len(rows), "first": end(rows[0]) if rows else None, "last": end(rows[-1]) if rows else None,
            "commits": [c["id"][:SHOWN] for c in rows]}


def _sort(history: List[Dict[str, Any]]) -> Dict[str, Tuple[str, bool, bool, bool]]:
    """commit id -> (author kind, an AI co-author trailer, the Owner's co-author trailer, another's)."""
    owner = owner_identity(history)
    out = {}
    for c in history:
        ai = own = other = False
        for t in c["trailers"]:
            if _AI.search(t):
                ai = True
            elif _trailer_name(t) == owner[0]:
                own = True
            else:
                other = True
        who = "owner" if c["author"][0] == owner[0] else (_kind(c["author"]) or "unresolved")
        out[c["id"]] = (who, ai, own, other)
    return out


def _table(ids: Iterable[str], sort: Dict[str, Tuple[str, bool, bool, bool]]) -> Dict[str, int]:
    n = collections.Counter(f"{sort[i][0]}, {'with' if sort[i][1] else 'no'} AI trailer" for i in ids)
    return dict(sorted(n.items()))


def authorship(history: List[Dict[str, Any]], sort: Dict[str, Tuple[str, bool, bool, bool]]) -> Dict[str, Any]:
    return {
        "basis": ("each commit's author field and its co-author lines (Co-Authored-By and similar, at the start of a "
                  "line anywhere in the message). The Owner is the one identity, not an assistant's, that authored "
                  "the history's first commit. This is what the records say: a commit with no trailer says nothing "
                  "either way about AI help, and no line of code is attributed to anyone here"),
        "commits": len(history),
        "merges": sum(1 for c in history if len(c["parents"]) > 1),
        "author_kinds": AUTHORS,
        "groups": {f"{k}, {w} AI trailer": _ids(c for c in history if sort[c["id"]][0] == k
                                                and sort[c["id"]][1] == (w == "with"))
                   for k in AUTHORS for w in ("with", "no")},
        "trailers": {AI: sum(1 for s in sort.values() if s[1]),
                     f"{OWNER} (trailer)": sum(1 for s in sort.values() if s[2]),
                     "another co-author (trailer)": sum(1 for s in sort.values() if s[3])},
        "ai_recorded_by_author_or_trailer": sum(1 for s in sort.values() if s[0] == "ai_or_bot" or s[1]),
        "owner_recorded_by_author_or_trailer": sum(1 for s in sort.values() if s[0] == "owner" or s[2]),
    }


# ── the licence boundary, found by git ──────────────────────────────────────────────────────────────────────────────
def _objects(root: pathlib.Path, names: List[str]) -> Dict[str, Optional[str]]:
    """Each `commit:path` as text (None: not there), all by one git command."""
    raw = _git(root, "cat-file", "--batch", data="".join(n + "\n" for n in names).encode())
    out: Dict[str, Optional[str]] = {}
    at = 0
    for n in names:
        end = raw.index(b"\n", at)
        head = raw[at:end].decode("utf-8", "replace")
        if head.endswith(" missing"):
            out[n], at = None, end + 1
            continue
        size = int(head.rsplit(" ", 1)[1])
        out[n] = raw[end + 1:end + 1 + size].decode("utf-8", "replace")
        at = end + 1 + size + 1
    return out


def licence_changes(root: pathlib.Path, rev: str, history: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The commits that touched LICENSE, the ones that first added it, and EVERY commit that changed its terms: its own
    text says all rights reserved, no parent's does, and a parent's gives the Apache License. The same change can be
    committed on two lines of work that are joined later, or be undone and made again (`back`): each is reported, oldest
    first, and none is chosen (FU-3161). Refused only when there is none."""
    by = {c["id"]: c for c in history}
    touched = _git(root, "log", "--full-history", "--format=%H", rev, "--", LICENCE_FILE).decode().split()
    if not touched:
        raise Refused("no commit of this history touches LICENSE: examined nothing")
    names = [f"{x}:{LICENCE_FILE}" for h in touched for x in (h, *by[h]["parents"])]
    text = _objects(root, list(dict.fromkeys(names)))

    def said(c: str) -> str:
        return text[f"{c}:{LICENCE_FILE}"] or ""

    def turned(h: str, to: "re.Pattern[str]", was: "re.Pattern[str]") -> bool:
        parents = by[h]["parents"]
        return bool(to.search(said(h)) and not any(to.search(said(p)) for p in parents)
                    and any(was.search(said(p)) for p in parents))
    changed = [h for h in touched if turned(h, _RESERVED, _APACHE)]
    if not changed:
        raise Refused("no commit of this history changed LICENSE from the Apache License to all rights reserved: "
                      "nothing was written")
    order = {c["id"]: n for n, c in enumerate(reversed(history))}               # oldest first, a parent before its child
    changed.sort(key=lambda h: (by[h]["day"], order[h]))
    added = [h for h in touched if said(h) and not any(said(p) for p in by[h]["parents"])]
    back = sorted((h for h in touched if _APACHE.search(said(h)) and not _RESERVED.search(said(h))
                   and by[h]["parents"] and all(_RESERVED.search(said(p)) for p in by[h]["parents"])),
                  key=lambda h: (by[h]["day"], order[h]))
    days = {h: _STATED.search(said(h)) for h in changed}
    return {"touched": touched, "added": added, "changed": changed, "back": back,
            "stated": {h: m.group(1) if m else None for h, m in days.items()},
            "one_text": len({said(h) for h in changed}) == 1}


def _ancestors(start: Iterable[str], by: Dict[str, Dict[str, Any]]) -> Set[str]:
    seen, todo = set(), list(start)
    while todo:
        h = todo.pop()
        if h not in seen:
            seen.add(h)
            todo.extend(by[h]["parents"])
    return seen


def _descendants(start: str, history: List[Dict[str, Any]]) -> Set[str]:
    kids: Dict[str, List[str]] = collections.defaultdict(list)
    for c in history:
        for p in c["parents"]:
            kids[p].append(c["id"])
    seen, todo = set(), [start]
    while todo:
        h = todo.pop()
        if h not in seen:
            seen.add(h)
            todo.extend(kids[h])
    return seen


def _tree(root: pathlib.Path, rev: str) -> Dict[str, str]:
    out = {}
    for e in _git(root, "ls-tree", "-r", "-z", rev).decode("utf-8", "replace").split("\0"):
        if e:
            meta, path = e.split("\t", 1)
            out[path] = meta.split()[2]
    return out


def boundary(root: pathlib.Path, rev: str, history: List[Dict[str, Any]],
             sort: Dict[str, Tuple[str, bool, bool, bool]]) -> Dict[str, Any]:
    by = {c["id"]: c for c in history}
    ch = licence_changes(root, rev, history)
    at, many = by[ch["changed"][0]], len(ch["changed"]) > 1
    after = set().union(*(_descendants(h, history) for h in ch["changed"]))
    before = set().union(*(_ancestors(by[h]["parents"], by) for h in ch["changed"])) - after
    beside = set(by) - before - after
    held = set().union(*(_descendants(h, history) for h in ch["added"]))

    def side(ids: Set[str]) -> Dict[str, Any]:
        g = _ids(c for c in history if c["id"] in ids)
        return {"count": g["count"], "first": g["first"], "last": g["last"], "by_author": _table(ids, sort)}
    names = " or ".join(h[:SHOWN] for h in ch["changed"])
    was, now = _tree(root, at["parents"][0]), _tree(root, rev)

    def files(prefixes: Tuple[str, ...]) -> Dict[str, int]:
        a = {p: x for p, x in was.items() if p.startswith(prefixes)}
        b = {p: x for p, x in now.items() if p.startswith(prefixes)}
        return {"at_the_last_commit_before": len(a), "of_those_the_same_now": sum(1 for p in a if b.get(p) == a[p]),
                "of_those_changed_since": sum(1 for p in a if p in b and b[p] != a[p]),
                "of_those_no_longer_at_that_path": sum(1 for p in a if p not in b),
                "added_since": sum(1 for p in b if p not in a), "now": len(b)}
    also = ("It also says that versions published before the day it states were released under the Apache License 2.0 and "
            "remain under it for those who obtained them")
    joined = [h for h in ch["changed"] if _ancestors(by[h]["parents"], by) & (set(ch["changed"]) - {h})]
    fact = f"LICENSE says all rights reserved from the commit below on. {also}"
    if many:
        fact = (f"The history holds {len(ch['changed'])} commits that each changed LICENSE away from the Apache "
                "License, listed below with their dates"
                + ("; none of them is in another's history" if not joined else "") + ". "
                + ("LICENSE says the same words, all rights reserved, at each of them" if ch["one_text"]
                   else "LICENSE says all rights reserved at each of them, and its words are not the same at each")
                + f". {also}")
    if ch["back"]:
        fact += (f". LICENSE gave the Apache License again at {len(ch['back'])} commit(s), listed below, so the commits "
                 "counted from the change on include some at which LICENSE says the Apache License")
    return {
        "fact": fact,
        "found_by": ("git: each commit whose LICENSE says all rights reserved, whose parent's does not and gives the "
                     "Apache License"),
        "changes": [{"commit": h, "date": by[h]["day"], "day_stated_in_licence": ch["stated"][h],
                     "days_agree": ch["stated"][h] == by[h]["day"]} for h in ch["changed"]],
        #  the first of them, as the pack's one-change readers have it; every one is in `changes`
        "commit": at["id"], "date": at["day"], "day_stated_in_licence": ch["stated"][at["id"]],
        "days_agree": all(ch["stated"][h] == by[h]["day"] for h in ch["changed"]),
        "back_to_apache": [{"commit": h, "date": by[h]["day"]} for h in ch["back"]],
        "licence_file_first_added": [{"commit": h[:SHOWN], "date": by[h]["day"]} for h in reversed(ch["added"])],
        "commits_touching_licence": len(ch["touched"]),
        "before": {"range": f"every ancestor of {names}" + (" that is not one of them or later than one" if many else ""),
                   **side(before)},
        "before_with_no_licence_file_yet": side(before - held),
        "after": {"range": f"{names} and every descendant, to as_of", **side(after)},
        "neither": side(beside),
        "files": {"basis": ("tracked files by path and content at the last commit before the "
                            + ("first change listed" if many else "change") + " and at as_of; a file "
                            "moved to another path counts as no longer at that path and as added"),
                  "whole tree": files(("",)),
                  "product code (agentic_core, apps, packages)": files(("agentic_core/", "apps/", "packages/"))},
        "publication": ("git records commits, not publications: which versions were published, where and when is not "
                        "in this record"),
    }


# ── the parts other registers hold: carried, never worked out again ─────────────────────────────────────────────────
def third_party(census: Dict[str, Any]) -> Dict[str, Any]:
    """The licence census's own rows and counts. This function is handed the census and opens nothing."""
    caps = census.get("capabilities") or []
    lib = [c for c in caps if c.get("kind") == "library"]
    supply = census.get("supply_chain") or {}
    if not lib or not supply.get("licences"):
        raise Refused(f"{CENSUS} holds no library row or no licence section: examined nothing")
    lic = supply["licences"]
    n = collections.Counter((c["ecosystem"], c["scope"], c["licence_class"]) for c in lib)
    return {
        "source": f"{CENSUS} (its own check: scripts/capability_census.py --check-supply)",
        "basis": lic["basis"],
        "packages": len(lib), "components": supply["sbom"]["components"], "locks": supply["sbom"]["locks"],
        "class_counts": lic["counts"],
        "by_scope": [{"ecosystem": e, "scope": s, "class": k, "packages": v} for (e, s, k), v in sorted(n.items())],
        "licence_words": dict(sorted(collections.Counter(c["licence_declared"] for c in lib).items())),
        "not_permissive_or_unknown": [
            {"package": c["id"].split(":", 2)[2], "ecosystem": c["ecosystem"], "scope": c["scope"],
             "declared": c["declared"], "licence": c["licence_declared"], "class": c["licence_class"]}
            for c in lib if c["licence_class"] != "permissive"],
        "admissions": [{k: a[k] for k in ("ecosystem", "package", "licence", "licence_class", "scope", "decided_by", "on")}
                       for a in lic["admissions"]],
        "tracked_font_files": len(lic["fonts"]["files"]),
        #  G191 (W3535) - each by its digest, its licence and the licence's own file, as the census's rows hold them
        "font_files": [{k: r[k] for k in ("file", "name", "version", "sha256", "licence_declared", "licence_files")}
                       for r in lic["fonts"].get("rows") or []],
        "separate_programs": [{"id": c["id"], "licence": c["licence_declared"], "class": c["licence_class"]}
                              for c in caps if c.get("kind") != "library" and "licence_declared" in c],
        "separate_programs_basis": ("programs the platform may talk to, as the census records them, none in the "
                                    "product's lock files"),
        "data_and_model_terms": dict(sorted(collections.Counter(
            f"{d['kind']}, {'a permitted use recorded' if d['permits_recorded'] else 'no permitted use recorded'}"
            for d in lic["datasets"]).items())),
        "data_and_model_terms_basis": "the census's rows of docs/SOURCES.json, by kind; each row's terms are read there",
        #  G136b (FU-3106) - the packages outside the product, as the census's licence rows hold them
        #  (the version is the census's: a four-part version reads as an address to this pack's screen, so the pack
        #  names the package and its pin file, and the census row beside it holds the version)
        "outside_product": [{k: r[k] for k in ("environment", "package", "pinned", "licence_declared",
                                               "licence_class")} for r in lic.get("outside_product") or []],
        "outside_product_basis": ("the packages pinned for the separate worker environments (locks/worker/) and the CI "
                                  "heavy tools (.github/heavy/), and the worker modules still pending, each installed "
                                  "in an environment of its own and never in the product: as the census's licence "
                                  "rows hold them (the Owner's pip record's word, else unknown)"),
        "not_covered": "the retired code under _archive/ is not in the census",
    }


def vendored(root: pathlib.Path) -> Dict[str, Any]:
    """The protocol register's own records of each vendored schema, through its one reader."""
    from agentic_core.interop import versions as V
    try:
        rows = V.rows(root)
    except V.Refused as e:
        raise Refused(f"the protocol register was refused ({e}): examined nothing") from None
    files, pending, own = [], [], []
    for ns, r in sorted(rows.items()):
        for f in r["schema_files"]:
            if f["source_repo"] == "this repository":
                #  named by the register's row, never by the file's path: a legacy sketch's old path is spoken only by
                #  the register itself (W3300), so the pack points at the row that holds it
                own.append({"protocol": ns, "recorded_in": f"{V.REGISTER_REL}, row {ns}"})
            elif f["sha256"] is None:
                pending.append({"protocol": ns, "path": f["path"], "licence": r["licence"]})
            else:
                files.append({"protocol": ns, "version": r["pinned_version"], "path": f["path"], "licence": r["licence"],
                              "source_repository": f["source_repo"], "source_path": f["source_path"],
                              "source_commit": f["commit"], "sha256": f["sha256"], "read_on": f["read_on"]})
        #  G160 (FU-2869, FU-3450): a file its release declares and nobody has vendored yet is pending, by its own name
        pending += [{"protocol": ns, "path": r["schema_release"]["folder"] + f["name"], "licence": r["licence"]}
                    for f, why in V.declared_left(r) if why.startswith("declared")]
    if not files:
        raise Refused("the protocol register names no vendored schema: examined nothing")
    folder = root / "agentic_core" / "interop" / "schemas"
    notices = [p for p in folder.rglob("*") if re.match(r"(?i)(?:licen[cs]e|notice|copying)", p.name)]
    #  G187 - and the text another party wrote that is kept whole in the tree: the licence row's own pin and words
    kept = [{"row": r["id"], "path": path, "sha256": sha, "licence": (r.get("licence_check") or {}).get("licence", "not read"),
             "commercial_use": (r.get("licence_check") or {}).get("commercial_use", "not read"),
             "duties": (r.get("licence_check") or {}).get("duties") or []}
            for r in json.loads((root / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]
            for path, sha in sorted((r.get("dataset_pins") or {}).items())]
    return {"source": f"{V.REGISTER_REL} (its own check: scripts/protocol_register.py check)",
            "texts": kept, "texts_basis": "the rows of docs/SOURCES.json that pin a file, each with that row's own words",
            "basis": "the licence is the register's word for the protocol; no licence is read again here",
            "files": files, "by_licence": dict(sorted(collections.Counter(f["licence"] for f in files).items())),
            "licence_or_notice_files_beside_them": len(notices), "pending": pending, "written_here": own}


# ── the files that came from outside (FU-3773) ──────────────────────────────────────────────────────────────────────
def _nidirect(d: Dict[str, Any]) -> str:
    return re.sub(r",?\s*<[^>]*>", "", d["licence"])


def _examples(rows: str):
    """Each licence or access word the rows of a file of published worked examples state, with how many state it."""
    def read(d: Dict[str, Any]) -> str:
        n = collections.Counter(r.get("licence_or_access") or r["source"]["licence_or_access"] for r in d[rows])
        return "; ".join(f"{k} ({v})" for k, v in sorted(n.items()))
    return read


#  Each file, what of it came from outside, its source and its licence. Where the file keeps its own record of either,
#  the word is READ from it (a function of the parsed file); otherwise it is typed here, from the file's own page.
#  None: the file states no licence, and the pack says so.
OUTSIDE: Dict[str, Dict[str, Any]] = {
    "agentic_core/ai/kept_vocabulary.json": {
        "what": "terms for care and health words, chosen from the database by a stated rule",
        "source": lambda d: d["source"]["name"],
        "licence": lambda d: f"{d['source']['licence'][0]} licence, its whole notice kept in the file"},
    "agentic_core/adapters/fixtures/processor_samples.json": {
        "what": "a payment processor's own published sample objects, one member left out",
        "source": lambda d: f"{d['source']['repository']}, {d['source']['path']}, at commit {d['source']['commit'][:SHOWN]}",
        "licence": lambda d: f"{d['licence']}, its whole text kept in the file"},
    "agentic_core/legal/nidirect_steps.json": {
        "what": "the urgent steps of four pages, word for word",
        "source": lambda d: f"nidirect, the four pages the file names ({d['nation']})", "licence": _nidirect},
    "docs/owner_sitting1/stats_examples.json": {
        "what": "the numbers of published worked examples of statistics methods; no passage",
        "source": "the publication each row names", "licence": _examples("examples")},
    "docs/SCIENCE_STATS_VALIDATION.json": {
        "what": "the same published worked examples, as the methods' cases",
        "source": "the publication each row names", "licence": _examples("published_worked_examples")},
    "knowledge/Religion/General/Loving-Allahs-Beloved-by-Life-With-Allah.pdf": {
        "what": "a whole publication, kept as reading", "source": "its publisher, Life With Allah", "licence": None},
    "inputs/Business Model Canvas.pdf": {
        "what": "the canvas as its publisher issues it", "source": "Strategyzer AG",
        "licence": "Creative Commons Attribution-ShareAlike 3.0 Unported"},
    "inputs/Business_Model_Canvas exp.png": {
        "what": "the canvas as an image", "source": "Business Model Foundry AG (Strategyzer)",
        "licence": "Creative Commons Attribution-ShareAlike 3.0 Unported"},
    "inputs/Business-Model-Canvas-content.png": {
        "what": "another publisher's version of the canvas, as an image", "source": "not shown in the image",
        "licence": None},
    "integration_tests/fixtures/statute_order_article_unapplied.xml": {
        "what": "the publisher's data file of one article of a statutory order, word for word",
        "source": "legislation.gov.uk, SI 1994/1624, article 7",
        "licence": "Crown copyright, Open Government Licence v3.0"},
    "CODE_OF_CONDUCT.md": {
        "what": "the covenant's text, adapted", "source": "Contributor Covenant, version 1.4",
        "licence": "Creative Commons Attribution 4.0"},
    "docs/OWNER_SITTING_I_2026-12-26.md": {
        "what": "the steps of nidirect's four urgent pages, word for word (its part b); the rest is the reader's own words",
        "source": "nidirect, the four pages the file names (Northern Ireland)",
        "licence": "Crown copyright, Open Government Licence v3.0"},
}
#  Data files that carry a licence's words, or that are not text, and hold nothing taken from outside: each with why.
_ANSWER = "a test's captured answer of the platform, quoting the credit of a source this pack or docs/SOURCES.json lists"
_REGISTER = "a register of this project that names licences; it holds no text or data under one"
_PROSE = "this project's own document, which names the licences of tools, packages or sources; it holds no text under one"
NOT_OUTSIDE: Dict[str, str] = {
    "agentic_core/ai/own_sentences.json": "example sentences written for this project; some name a licence",
    "agentic_core/ordinary_words.json": "words gathered from this repository's own prose; one is spelt as a licence is",
    "apps/workstation-superapp/public/icon-192.png": "the application's own icon",
    "apps/workstation-superapp/public/icon-512.png": "the application's own icon",
    "apps/workstation-superapp/public/models/practice-bench.glb": "a model of a bench made for this project",
    "meta/twins.db": "an empty store of this project's own tables",
    "meta/workstation.db": "a store of this project's own tables",
    "integration_tests/fixtures/scholarly_europepmc_search.json": "a made-up answer in a provider's shape",
    "docs/agent_runs_2026-12-26.json": "this project's own record of its runs",
    **{f"apps/workstation-superapp/src/{f}.fixture.json": _ANSWER for f in (
        "components/HifzPractice.listen", "components/QEPStudio.consent", "components/QEPStudio",
        "components/StatutePanel.provision", "components/law/LawSources", "pages/TransformationDashboard.held",
        "pages/developers/NativeAI.configured", "pages/developers/NativeAI", "pages/developers/PoolPanel",
        "pages/domains/CareHub", "pages/domains/CareHub.urgent", "pages/domains/ScienceHub.g33")},
    **{f: _REGISTER for f in (
        CENSUS, OUT_JSON, "docs/DEPENDENCY_AUDIT.json", "docs/FOLLOWUPS.json", "docs/LICENCE_ADMISSIONS.json",
        "docs/MCP_CONFORMANCE.json", "docs/MODELS.json", "docs/PROTOCOL_REGISTER.json", "docs/SOURCES.json",
        "docs/assurance/REVIEW_REQUESTS.json", ".github/heavy/a2a.requirements.txt",
        ".github/heavy/ap2.requirements.txt", ".github/heavy/docling.layout.sha256", "locks/worker/a2ui.txt",
        "docs/ATTACK_CENSUS.json", "docs/BEFORE_PUBLIC_RELEASE.json", "docs/PROTECTED_PATHS.json",
        "docs/THREAT_MODEL.json", "docs/instruments/CUS.json")},
    OUT_MD: "this pack's own page",
    **{f: _PROSE for f in (
        "docs/ACCELERATION_OPTIONS.md", "docs/DEPLOYMENT.md", "docs/FABLE_DELIVERY_PROMPT.md",
        "docs/INSTRUMENT_CELL_BRIEF_ASSESSMENT.md", "docs/OWNER_SITTINGS.md", "docs/QURAN_EDUCATION_PLATFORM_VISION.md",
        "docs/REMAINING_WORK_MEASURED.md", "docs/RESUME_ON_MY_MACHINE.md", "docs/TRUTH_SWEEP_W477.md",
        "docs/V44_ROUNDS_PREP.md", "docs/WORKSTATION_IDBO_LIVING_PLAN.md", "docs/assurance/REASSESSMENT_WORKLIST.md",
        "docs/assurance/outside_review/pack-solicitor.md", "docs/business/FORMATION_WORKPACK.md",
        "docs/business/NAME_AND_BRAND_SCREEN.md", "docs/letters/QUL_DATA_PERMISSION_REQUEST.md",
        "docs/letters/QURANIC_AUDIO_DATASET_REQUEST.md")},
}
#  a program, a page or a package manager's lock (part 3 holds its packages) is no data file; the retired tree is not covered; the audit's own answer files are never opened
_PROGRAM = re.compile(r"(?i)\.(?:py|tsx?|jsx?|[mc]js|css|html|sh|ya?ml|toml|sql|ps1|cfg|ini|tf|bat|lock|in|sol|proto)$|-lock\.json$")
_NOT_READ = re.compile(r"^_archive/|^docs/audit_kits/|AUDIT_CALIBRATION|HOLDOUT|^docs/instruments/AUDIT_|TESTER_PASSES")
#  the words of a licence or of a credit, short names and full ones; an acronym only as a word of its own, in capitals
_LICENCE_WORDS = re.compile(
    r"(?i:creative commons|\bCC[ -]?(?:BY|0|NC|SA|ND)\b|\bMIT\b|\bBSD\b|\b[AL]?GPL|general public licen|"
    r"\bapache[- ]?(?:licen|software licen|2)|open government licen|open font licen|open database licen|"
    r"open data commons|mozilla public|\bunlicense\b|wordnet|public domain|\u00a9|copyright \(c\)|crown copyright|"
    r"princeton|project gutenberg|wikipedia)|\b(?:ISC|MPL|OGL|OFL|ODbL|ODC|EUPL|EPL|CDDL|CDLA)\b")


def _files(root: pathlib.Path) -> List[str]:
    return [f for f in _git(root, "ls-files", "-z").decode("utf-8").split("\0") if f and (root / f).is_file()]


def _ships(root: pathlib.Path, files: List[str]) -> Any:
    """Where a tracked file goes: the image's own copies, by scripts/supply_chain_checks.py, or the built pages."""
    from scripts import supply_chain_checks as sc
    image: Set[str] = set()
    if (root / sc.DOCKERFILE).exists():
        try:
            image = set(sc.image_files(root, sc.last_stage((root / sc.DOCKERFILE).read_text(encoding="utf-8")),
                                       files))
        except sc.Refused as e:
            raise Refused(f"what the image copies could not be read ({e}): examined nothing") from None

    def where(f: str) -> str:
        return "the release image" if f in image else "the built pages" if re.match(
            r"apps/workstation-superapp/(?:public/|src/assets/)", f) else "the repository only"
    return where


def _listed_elsewhere(t: Dict[str, Any], v: Dict[str, Any]) -> Dict[str, str]:
    """The outside files other tables of this pack hold, each with the table: fonts, vendored schemas and texts."""
    return {**{f: "part 3, fonts" for r in t["font_files"] for f in (r["file"], *r["licence_files"])},
            **{f["path"]: "part 4, schemas" for f in v["files"]}, **{x["path"]: "part 4, texts" for x in v["texts"]}}


def outside(root: pathlib.Path, elsewhere: Dict[str, str]) -> Dict[str, Any]:
    """Every file of the tree that came, whole or in part, from outside: its licence, its source and where it goes."""
    where, rows = _ships(root, _files(root)), []
    for f, r in sorted(OUTSIDE.items()):
        p = root / f
        if not p.is_file():                       # a listed file that is gone is found stale by the row it leaves
            continue
        raw = p.read_bytes()
        try:
            d = json.loads(raw) if any(callable(r[k]) for k in ("source", "licence")) else None
            src, lic = (r[k](d) if callable(r[k]) else r[k] for k in ("source", "licence"))
        except (ValueError, KeyError, TypeError, IndexError) as e:
            raise Refused(f"{f} does not state its own source and licence ({type(e).__name__})", code=1) from None
        rows.append({"file": f, "what": r["what"], "source": src, "licence": lic or "none stated in the file",
                     "goes_to": where(f), "sha256": hashlib.sha256(raw).hexdigest()})
    return {"basis": ("each file kept from an outside word list, data set or publication, its licence and source read from "
                      "the file's own record where it keeps one; every tracked data file, and every Markdown document that "
                      "ships, that carries a licence's words or is not text is listed, here or in the table named, or named "
                      "in scripts/ip_licence_pack.py with why it is this project's own. What is not read for it: program, "
                      "page, style, script and settings files; package locks; Markdown that does not ship; _archive/; and "
                      "the audit's own answer files, which are not opened. A file taken from outside that names no licence "
                      "and no source is not found by this, and a file named there as this project's own is not read again"),
            "files": rows,
            "listed_in_another_table": [{"file": f, "table": t, "goes_to": where(f)}
                                        for f, t in sorted(elsewhere.items()) if (root / f).is_file()]}


def unlisted(root: pathlib.Path, elsewhere: Dict[str, str]) -> List[str]:
    """Every data file, and every shipped Markdown document, that carries a licence's words, or is not text, and that
    no table of this pack accounts for."""
    files = _files(root)
    where, out = _ships(root, files), []
    for f in files:
        if f in OUTSIDE or f in elsewhere or f in NOT_OUTSIDE or f == LICENCE_FILE \
                or _PROGRAM.search(f) or _NOT_READ.search(f):
            continue
        if f.lower().endswith(".md") and where(f) == "the repository only":
            continue
        try:
            m = _LICENCE_WORDS.search((root / f).read_bytes().decode("utf-8"))
        except UnicodeDecodeError:
            out.append(f"{f} is not text and is not listed: say in scripts/ip_licence_pack.py where it came from")
            continue
        if m:
            out.append(f"{f} carries a licence's words ({m.group(0)!r}) and is not listed: say in "
                       "scripts/ip_licence_pack.py where it came from")
    return out


def templates(root: pathlib.Path) -> Dict[str, Any]:
    """The files the entity repository generators write and the terms statement they carry, read from the source of
    agentic_core/api/vsb.py as text (it is not run)."""
    try:
        tree = ast.parse((root / GENERATOR).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError) as e:
        raise Refused(f"{GENERATOR} could not be read ({type(e).__name__}): examined nothing") from None
    statement = None
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) \
                and n.targets[0].id == "_REPO_TERMS":
            statement = ast.literal_eval(n.value)
    paths: Dict[str, bool] = {}
    writers: Set[str] = set()
    for fn in (n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        for n in ast.walk(fn):
            #  f["README.md"] = ... : the generators' one way of naming a file of the repository
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Subscript) \
                    and isinstance(n.targets[0].value, ast.Name) and n.targets[0].value.id in ("f", "files") \
                    and isinstance(n.targets[0].slice, ast.Constant) and isinstance(n.targets[0].slice.value, str) \
                    and re.search(r"\.[a-z]+$|^[A-Z]+$", n.targets[0].slice.value):
                p = n.targets[0].slice.value
                terms = any(isinstance(x, ast.Name) and x.id == "_REPO_TERMS" for x in ast.walk(n.value))
                paths[p] = paths.get(p, False) or terms
                writers.add(fn.name)
    if not statement or not paths:
        raise Refused(f"{GENERATOR} holds no terms statement or writes no file: examined nothing")
    return {"source": f"{GENERATOR} (_REPO_TERMS; {', '.join(sorted(writers))})",
            "basis": ("the files the generators write under a fixed name; records written beside them (the manifest, the "
                      "version, the change log, the run instruction, the board pack) are not listed"),
            "files": sorted(paths), "statement": statement,
            "statement_is_in": sorted(p for p, t in paths.items() if t),
            "licence_files_written": sorted(p for p in paths if re.match(r"(?i)(?:.*/)?(?:licen[cs]e|copying|notice)", p))}


def _changed_at(b: Dict[str, Any]) -> str:
    return ", and at commit ".join(f"{c['commit'][:SHOWN]}, dated {c['date']}" for c in b["changes"])


# ── the questions: asked, never answered ────────────────────────────────────────────────────────────────────────────
def questions(d: Dict[str, Any]) -> List[Dict[str, str]]:
    a, b, t, v = (d[k] for k in ("authorship", "licence_boundary", "third_party", "vendored"))
    unknown = [r for r in t["not_permissive_or_unknown"] if r["class"] == "unknown"]
    bare = [r["file"].rsplit("/", 1)[1] for r in v["outside_data"]["files"]
            if r["licence"] == "none stated in the file" and r["goes_to"] == "the release image"]
    local = sum(a["groups"][f"local_build, {w} AI trailer"]["count"] for w in ("with", "no"))
    rows = [
        ("authorship", f"{a['ai_recorded_by_author_or_trailer']} of {a['commits']} commits record an AI assistant as "
         "author or co-author. For code and documents made that way at the Owner's direction, does copyright subsist, "
         "and if so who is the author and first owner?"),
        ("authorship", "What record of the arrangements for making that work, beyond the commit record listed here, "
         "should the Owner keep?"),
        ("authorship", f"{local} commits carry a local build identity that identifies no person. Is a further record of "
         "who made them needed, and in what form?"),
        ("licence_boundary", f"LICENSE changed at commit {_changed_at(b)}. Is the change to all "
         "rights reserved effective for versions published from that day, as LICENSE words it?"),
        ("licence_boundary", "What may a person who obtained an earlier version under the Apache License 2.0 still do "
         "with it, and with the same files where a later version contains them unchanged "
         f"({b['files']['whole tree']['of_those_the_same_now']} files)?"),
        ("licence_boundary", f"{b['before_with_no_licence_file_yet']['count']} commits before the change are not later "
         "than any LICENSE file. On what terms, if any, does a person hold a version published from one of them?"),
        ("licence_boundary", "What evidence of which versions were published, and when, should be kept, given that git "
         "dates commits and not publications?"),
        ("licence_boundary", "LICENSE names its holder as the owner of the project, and the earlier text named a "
         "business name. What should the notice name as the holder?"),
        ("third_party", f"The licence of {len(unknown)} packages ({sum(r['scope'] == 'runtime' for r in unknown)} of them "
         "used at run time) is recorded as unknown. Which of them need their licence read before the product is "
         "distributed or offered as a service?"),
        ("third_party", "For the packages recorded as permissive, what notices must accompany the product, and does "
         "serving it over a network rather than distributing it change that?"),
        ("third_party", "Some separate programs are recorded under the GPL or the AGPL, each run as its own process. "
         "Does the way the platform talks to them place any duty on the platform's own code?"),
        ("third_party", "fpdf2 is recorded under the LGPL-3.0-only and runs, unchanged, inside the platform's own "
         "process, on the Owner's word of 26 Dec 2026. If the software itself is ever handed to customers rather than "
         "offered as a service, what would that licence require of the product, its notices and its source?"),
        ("vendored", f"{len(v['files'])} published schema files are kept in the repository, and "
         f"{v['licence_or_notice_files_beside_them']} licence or notice files are kept beside them. What notice, if any, "
         "must accompany each?"),
        *([("vendored", f"The release image holds another party's work that states no licence ({', '.join(bare)}). "
            "On what terms, if any, may the platform keep it there?")] if bare else []),
        ("vendored", "Some data files were made from, or quote, an outside source under a licence that asks for a notice, or "
         "that limits commercial use (the last table of part 4). What must accompany each, and may each stay in a product "
         "that is offered for payment?"),
        ("templates", "Each entity repository's README carries the terms statement quoted in part 5. On what terms "
         "should a founder receive the files the platform writes, and the parts of them that are the platform's own "
         "templates?"),
        ("templates", "Until terms are chosen, what may a founder who has already received such a repository do "
         "with it?"),
    ]
    return [{"id": f"S{i}", "part": p, "question": q} for i, (p, q) in enumerate(rows, 1)]


def build(root: pathlib.Path = ROOT, rev: str = "HEAD") -> Tuple[Dict[str, Any], Set[str]]:
    """The pack at REV, and what no output of it may hold."""
    t0 = time.monotonic()
    full = _git(root, "rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}").decode().strip()
    history = read_history(root, full)
    t1 = time.monotonic()
    sort = _sort(history)
    doc: Dict[str, Any] = {
        "about": ("G128 (P18.16): the IP and licence-history inventory, prepared for the solicitor's review and sent to "
                  "nobody. Generated by scripts/ip_licence_pack.py and never typed by hand; --check generates it again. "
                  "It states what the records say, as counts and commit ids. It is not legal advice and gives no "
                  "opinion; no person is named in it."),
        "as_of": {"commit": full, "date": next(c["day"] for c in history if c["id"] == full)},
        "authorship": authorship(history, sort),
        "licence_boundary": boundary(root, full, history, sort),
        "third_party": third_party(_json(root, CENSUS)),
        "vendored": vendored(root),
        "templates": templates(root),
    }
    doc["vendored"]["outside_data"] = outside(root, _listed_elsewhere(doc["third_party"], doc["vendored"]))
    doc["questions"] = questions(doc)
    doc["timing"] = {"full_run_seconds": round(time.monotonic() - t0, 1), "history_read_seconds": round(t1 - t0, 1),
                     "basis": "one run on the machine that wrote this file; not compared by --check"}
    return doc, forbidden_names(history)


# ── the rendered pack ───────────────────────────────────────────────────────────────────────────────────────────────
def _md_table(head: List[str], rows: List[List[Any]]) -> List[str]:
    def cell(x: Any) -> str:
        return str(x).replace("|", "\\|").replace("\n", " ")
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head),
            *("| " + " | ".join(cell(x) for x in r) + " |" for r in rows), ""]


def _ends(g: Dict[str, Any]) -> List[str]:
    return [f"`{g[k]['commit']}` ({g[k]['date']})" if g[k] else "none" for k in ("first", "last")]


def render(d: Dict[str, Any]) -> str:
    a, b, t, v, g = (d[k] for k in ("authorship", "licence_boundary", "third_party", "vendored", "templates"))
    o = ["# The IP and licence-history inventory: the solicitor's pack", "",
         f"_Generated by `scripts/ip_licence_pack.py` from `{OUT_JSON}`; do not edit by hand._", "",
         "Prepared for the solicitor's review. Nothing here has been sent to anyone. It states what the project's records "
         "say, as counts and commit ids; it is not legal advice and gives no opinion. No person is named: \"the Owner\" "
         "is the project's owner, and \"AI-assisted (trailer)\" is a commit whose message credits an AI assistant.", "",
         f"Read at commit `{d['as_of']['commit'][:SHOWN]}` ({d['as_of']['date']}). Every commit id of each group in part 1 "
         f"is in `{OUT_JSON}`.", "",
         "## 1. First-party authorship, by commit", "", f"Basis: {a['basis']}.", "",
         f"{a['commits']} commits, {a['merges']} of them merges.", ""]
    o += _md_table(["Author field", AI, "Commits", "First", "Last"],
                   [[AUTHORS[k.split(",")[0]], "yes" if ", with " in k else "no", x["count"], *_ends(x)]
                    for k, x in a["groups"].items() if x["count"]])
    o += _md_table(["Co-author lines", "Commits"], [[k, n] for k, n in a["trailers"].items()])
    o += [f"An AI assistant is recorded as author or co-author on {a['ai_recorded_by_author_or_trailer']} commits, and "
          f"the Owner on {a['owner_recorded_by_author_or_trailer']}; a commit can be in both.", "",
          "## 2. The licence boundary", "", f"{b['fact']}.", ""]
    o += _md_table(["Record", "Value"], [
        *(row for c in b["changes"] for row in (
            ["The commit that changed LICENSE" if len(b["changes"]) == 1 else "A commit that changed LICENSE",
             f"`{c['commit']}`"], ["Its date in git", c["date"]],
            ["The day LICENSE states", c["day_stated_in_licence"] or "none"],
            ["The two days agree", "yes" if c["days_agree"] else "NO"])),
        *(["LICENSE gave the Apache License again at", f"`{c['commit']}` ({c['date']})"] for c in b["back_to_apache"]),
        ["LICENSE first added at", ", ".join(f"`{x['commit']}` ({x['date']})" for x in b["licence_file_first_added"])]])
    o += [f"Found by {b['found_by']}.", ""]
    o += _md_table(["Commits", "Count", "First", "Last"], [
        ["Before the change", b["before"]["count"], *_ends(b["before"])],
        ["- of those, not later than any LICENSE file", b["before_with_no_licence_file_yet"]["count"],
         *_ends(b["before_with_no_licence_file_yet"])],
        ["The change and after it", b["after"]["count"], *_ends(b["after"])],
        ["Neither (a line of work beside the change)", b["neither"]["count"], *_ends(b["neither"])]])
    kinds = sorted(set(b["before"]["by_author"]) | set(b["after"]["by_author"]))
    o += _md_table(["Author field and AI trailer", "Before", "From the change on"], [
        [f"{AUTHORS[k.split(',')[0]]},{k.split(',')[1]}", b["before"]["by_author"].get(k, 0),
         b["after"]["by_author"].get(k, 0)] for k in kinds])
    scopes = [k for k in b["files"] if k != "basis"]
    o += _md_table(["Files", *scopes],
                   [[k.replace("_", " "), *(b["files"][s][k] for s in scopes)] for k in b["files"]["whole tree"]])
    o += [f"Basis: {b['files']['basis']}.", "", f"{b['publication'][0].upper()}{b['publication'][1:]}.", "",
          "## 3. Third-party packages and their licences", "", f"Carried from {t['source']}. The census's basis: "
          f"{t['basis']}.", "", f"{t['packages']} packages, {t['components']} components.", ""]
    o += _md_table(["Ecosystem", "Scope", "Licence class", "Packages"],
                   [[r["ecosystem"], r["scope"], r["class"].replace("_", " "), r["packages"]] for r in t["by_scope"]])
    o += _md_table(["Licence, as declared", "Packages"], [[k, n] for k, n in t["licence_words"].items()])
    o += ["Recorded with a licence class other than permissive or unknown:", ""]
    o += _md_table(["Package", "Scope", "Licence", "Class"],
                   [[r["package"], r["scope"], r["licence"], r["class"].replace("_", " ")]
                    for r in t["not_permissive_or_unknown"] if r["class"] != "unknown"])
    o += ["The Owner's admissions of such a package:", ""]
    o += _md_table(["Package", "Licence", "For", "On"], [[x["package"], x["licence"], x["scope"], x["on"]]
                                                        for x in t["admissions"]])
    direct = [r["package"] for r in t["not_permissive_or_unknown"] if r["class"] == "unknown" and r["declared"]]
    o += [f"Licence recorded as unknown and declared directly by the product ({len(direct)}): "
          f"{', '.join(direct) or 'none'}. Every other one recorded as unknown is listed in `{OUT_JSON}`.", "",
          f"Separate programs: {t['separate_programs_basis']}.", ""]
    o += _md_table(["Program", "Licence", "Class"], [[r["id"], r["licence"], r["class"].replace("_", " ")]
                                                    for r in t["separate_programs"]])
    o += [f"Data and model terms: {t['data_and_model_terms_basis']}.", ""]
    o += _md_table(["Kind", "Rows"], [[k, n] for k, n in t["data_and_model_terms"].items()])
    _out = collections.Counter(r["licence_class"] for r in t["outside_product"])
    o += [f"Outside the product ({len(t['outside_product'])} packages in {len({r['environment'] for r in t['outside_product']})} "
          f"pin files): {t['outside_product_basis']}. By class: "
          + (", ".join(f"{k.replace('_', ' ')} {n}" for k, n in sorted(_out.items())) or "none")
          + f". Each is listed in `{OUT_JSON}`.", ""]
    if t["font_files"]:
        o += _md_table(["Font", "Version", "File", "Licence", "Its licence's file"],
                       [[f["name"], f["version"], f["file"].rsplit("/", 1)[1], f["licence_declared"],
                         ", ".join(x.rsplit("/", 1)[1] for x in f["licence_files"]) or "none"] for f in t["font_files"]])
    o += [f"Font files tracked: {t['tracked_font_files']}. Not covered: {t['not_covered']}.", "",
          "## 4. Vendored schemas and their source licences", "", f"Carried from {v['source']}; {v['basis']}.", ""]
    o += _md_table(["Protocol", "Version", "File", "Licence", "Source repository", "Source commit", "Read on"],
                   [[f["protocol"], f["version"], f["path"].rsplit("/", 1)[1], f["licence"], f["source_repository"],
                     f"`{f['source_commit'][:SHOWN]}`" if f["source_commit"] else "not recorded", f["read_on"]]
                    for f in v["files"]])
    o += [f"Texts of another party kept whole in the tree: {v['texts_basis']}.", ""]
    o += _md_table(["Row", "File", "Licence", "Commercial use", "Duties"],
                   [[x["row"], x["path"], x["licence"], x["commercial_use"], "; ".join(x["duties"])] for x in v["texts"]])
    o += [f"Licence or notice files kept beside them: {v['licence_or_notice_files_beside_them']}. Named in the register "
          f"but not yet in the tree: {len(v['pending'])}. Written in this project, not vendored: "
          f"{len(v['written_here'])}.", "",
          f"Files that came from an outside word list, data set or publication: {v['outside_data']['basis']}.", ""]
    o += _md_table(["File", "What of it is from outside", "Source", "Licence", "Goes to"],
                   [[x["file"], x["what"], x["source"], x["licence"], x["goes_to"]] for x in v["outside_data"]["files"]])
    o += [f"Outside files listed in this pack's other tables: {len(v['outside_data']['listed_in_another_table'])}, of which "
          f"{sum(x['goes_to'] != 'the repository only' for x in v['outside_data']['listed_in_another_table'])} ship; each "
          f"is named in `{OUT_JSON}`.", "",
          "## 5. Templates the platform writes into an entity's repository", "", f"Read from {g['source']}; {g['basis']}.", "",
          *(f"- `{p}`" for p in g["files"]), "",
          f"The terms statement, carried in {', '.join(f'`{p}`' for p in g['statement_is_in']) or 'no file'}:", "",
          *(f"> {x}".rstrip() for x in g["statement"].strip().splitlines()), "",
          f"Licence files written into an entity's repository: {', '.join(g['licence_files_written']) or 'none'}.", "",
          "## 6. Questions for the solicitor", "",
          "Raised by the parts above. No answer is given or suggested here.", ""]
    title = {"authorship": 1, "licence_boundary": 2, "third_party": 3, "vendored": 4, "templates": 5}
    o += [f"{i}. {q['question']} (part {title[q['part']]})" for i, q in enumerate(d["questions"], 1)]
    return "\n".join(o) + "\n"


def texts(doc: Dict[str, Any]) -> Dict[str, str]:
    return {OUT_JSON: json.dumps(doc, indent=1, ensure_ascii=False) + "\n", OUT_MD: render(doc)}


# ── what no output may hold ─────────────────────────────────────────────────────────────────────────────────────────
def refusals(rel: str, text: str, names: Iterable[str]) -> List[str]:
    """Why TEXT may not stand as an output: by kind and line, never the matched text."""
    from agentic_core import privacy_exposure as pe
    out = [f"{rel}:{f['line']}: {f['what']}" for f in pe.screen_bytes(rel, text.encode("utf-8"), pe.load_markers())]
    low = text.lower()

    def line(at: int) -> int:
        return text.count("\n", 0, at) + 1
    for n in sorted(names):
        m = re.search(r"(?<![^\W\d_])" + re.escape(n) + r"(?![^\W\d_])", low)
        if m:
            out.append(f"{rel}:{line(m.start())}: a name or an address git's history holds")
    for what, rx in (("a web address", r"(?i)\b(?:https?|ftp)://|\bwww\."), ("a pound figure", r"\u00a3|\bGBP\b")):
        m = re.search(rx, text)
        if m:
            out.append(f"{rel}:{line(m.start())}: {what}")
    return out


def _same(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {k: x for k, x in doc.items() if k != "timing"}


def problems(root: pathlib.Path = ROOT, at_head: bool = False) -> Tuple[List[str], int]:
    """Every reason the tracked outputs may not stand, and the number of commits later than the pack."""
    have = _json(root, OUT_JSON)
    rev = (have.get("as_of") or {}).get("commit") if isinstance(have, dict) else None
    if not isinstance(rev, str) or not re.fullmatch(r"[0-9a-f]{40}", rev):
        return [f"{OUT_JSON} does not say the commit it was read at"], 0
    _whole(root)
    if rev not in set(_git(root, "rev-list", "HEAD").decode().split()):
        return [f"the pack was read at {rev[:SHOWN]}, which is not in this branch's history: write it again with "
                "--as-of"], 0
    later = int(_git(root, "rev-list", "--count", f"{rev}..HEAD"))
    doc, names = build(root, rev)
    out = [f"{OUT_JSON}: {k} is stale" for k in dict.fromkeys([*_same(doc), *_same(have)]) if doc.get(k) != have.get(k)]
    out += unlisted(root, _listed_elsewhere(doc["third_party"], doc["vendored"]))
    #  the page is the stored register rendered: its text must follow from the register beside it and from the records
    try:
        shown = (root / OUT_MD).read_text(encoding="utf-8")
    except OSError:
        shown = ""
    if shown != render(doc):
        out.append(f"{OUT_MD} is stale")
    try:
        licence_now = (root / LICENCE_FILE).read_text(encoding="utf-8")
    except OSError:
        licence_now = None
    if licence_now != _objects(root, [f"{rev}:{LICENCE_FILE}"])[f"{rev}:{LICENCE_FILE}"]:
        out.append("LICENSE has changed since the commit the pack was read at")
    out += refusals(OUT_JSON, (root / OUT_JSON).read_text(encoding="utf-8"), names)
    out += refusals(OUT_MD, shown, names)
    if at_head and later:
        out.append(f"{later} commit(s) are later than the pack: write it again with --as-of HEAD")
    return out, later


def write(root: pathlib.Path = ROOT, as_of: Optional[str] = None) -> Dict[str, Any]:
    rev = as_of
    if rev is None:
        rev = _json(root, OUT_JSON)["as_of"]["commit"] if (root / OUT_JSON).exists() else "HEAD"
    doc, names = build(root, rev)
    made = texts(doc)
    bad = unlisted(root, _listed_elsewhere(doc["third_party"], doc["vendored"])) + [p for rel, text in made.items() for p in refusals(rel, text, names)]
    if bad:
        raise Refused("nothing was written: " + "; ".join(bad), code=1)
    for rel, text in made.items():
        (root / rel).write_bytes(text.encode("utf-8"))
    return doc


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the IP and licence-history inventory (G128)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--at-head", action="store_true", help="with --check: red when a commit is later than the pack")
    ap.add_argument("--as-of", help="the commit to read the history at (with --write, or to print)")
    a = ap.parse_args(argv)
    try:
        if a.check:
            bad, later = problems(ROOT, a.at_head)
            for p in bad:
                print(f"PROBLEM - {p}")
            print(f"{len(bad)} problem(s)" if bad else
                  f"ok - the pack is what the records say; {later} commit(s) are later than it")
            return 1 if bad else 0
        doc = write(ROOT, a.as_of) if a.write else build(ROOT, a.as_of or "HEAD")[0]
    except Refused as e:
        print(f"ip_licence_pack: REFUSED - {e}")
        return e.code
    b, t = doc["licence_boundary"], doc["timing"]
    print(f"{'written' if a.write else 'read'} at {doc['as_of']['commit'][:SHOWN]}: {doc['authorship']['commits']} commits; "
          f"LICENSE changed at {_changed_at(b)}; {b['before']['count']} before, {b['after']['count']} "
          f"from it on; {doc['third_party']['packages']} packages; {len(doc['vendored']['files'])} vendored schemas; "
          f"{len(doc['questions'])} questions; {t['full_run_seconds']} s ({t['history_read_seconds']} s of it the history)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
