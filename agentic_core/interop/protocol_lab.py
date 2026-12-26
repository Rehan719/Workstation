"""W3334 (AP-35, P17.34; merged round G98) - THE PROTOCOL LAB: three experiments of the ONE experiment register
(docs/LAB_EXPERIMENTS.json, integration I13; O02's runner, records and comparison), each recorded as data.

  E4  VERSION DRIFT. Every namespace of docs/PROTOCOL_REGISTER.json is offered its accepted versions, a version below
      its floor, a newer one, and things that are not versions; each answer of versions.negotiate is a row.
  E5  A NEW UPSTREAM REVISION AGAINST THE REGISTER. A vendored schema is compared with a revision of it, difference by
      difference (differences(): what is gone, newly required, added, or changed in a way a person must read), beside
      the register's answer to its version. The experiment's revisions are MADE UP here from the vendored schema, with
      the changes planted known, so the reading itself is checked; a real revision is read by the Owner's command,
      `python -m agentic_core.lab revision NS FILE --version V`, from a file the Owner copied. It adopts nothing: the
      register is written by a person, and a schema is vendored only at the Owner's terminal.
  E6  NATIVE AGAINST PROTOCOL OVERHEAD. One synthetic operation (the MCP reference surface's sum of two integers)
      called directly, and through each protocol's own codec and checks here: MCP 2026-07-28 (wire and dispatcher) and
      A2A 1.0 (its JSON-RPC body, core types and artifact). WHAT IS MEASURED is that work in one process and nothing
      else (PATHS says it for each): no listener, sign-in, admission, vendored-schema check or network is in the
      figure. Every figure is computed from the batches' own clock readings, which are kept beside it, and the
      verifier computes it again; with no kept run there is no figure, and overhead() says "not measured".
      G166 (FU-3062): and the MCP call over HTTP, through a listener on the loopback with sign-in on, in the arm's own
      sandbox (LISTENED; the listener is the drive's, agentic_core/lab/drives.py: nothing here listens).

A RELEASE OF SEVERAL FILES (G166, FU-3062) is read file by file: `revision NS FOLDER --version V` compares each file the
register names with the folder's file of that name, says which are gone or new, and names each it could not compare (a
file declared and not vendored yet) with why. E5 plants a made-up release for each such namespace beside its others.

RESULTS ARE DATA (P17.34 ACCEPT 1): each trial keeps its rows, differences or readings whole (runner.py's `data`). NO
WEIGHTED TOTAL (ACCEPT 2): arms are compared criterion by criterion (record.compare), a record or definition holding
a score-like key is refused, and overhead() gives one row per protocol and nothing over them.

Nothing here listens, connects, reaches a model, imports a protocol library or sets a switch. It runs on the Owner's
command on a development worker, in the arm's own copy (agentic_core/lab/drives.py); no route runs it."""
from __future__ import annotations

import json
import os
import pathlib
import platform
import random
import statistics
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.interop import versions as V

NOT_MEASURED = "not measured: no kept run of E6 has a native reading, and no figure is given without one"
MOST_BYTES = 8 * 1024 * 1024
MOST_DIFFERENCES = 400
WARM_CALLS, BATCHES, CALLS = 200, 9, 500


class Refused(ValueError):
    """Nothing was compared or measured."""


# ── E4: version drift ───────────────────────────────────────────────────────────────────────────────────────────
OFFERS = ("accepted", "older", "newer", "not_a_version")
_NOT_VERSIONS = ("latest", "", "v1", "1.0, 0.3", None, 1)


def _moved(version: str, by: int) -> str:
    """A made-up version beside a real one: a date's year moved; another version's first number raised, or its last
    number that is not zero lowered."""
    sep = "-" if "-" in version else "."
    parts = [int(x) for x in version.split(sep)]
    at = 0 if sep == "-" or by > 0 else max(i for i, x in enumerate(parts) if x)
    parts[at] += by
    return sep.join(f"{x:0{len(old)}d}" for x, old in zip(parts, version.split(sep)))


def drift(offer: str, root: Optional[pathlib.Path] = None) -> List[Dict[str, Any]]:
    """The register's answer to each offer of one kind, a row each."""
    if offer not in OFFERS:
        raise Refused(f"an offer is one of {', '.join(OFFERS)}")
    out = []
    for ns, r in sorted(V.rows(root).items()):
        spoken = r["status"] in V.SPOKEN
        if offer == "not_a_version":
            offered: List[Any] = list(_NOT_VERSIONS) if spoken else ["1.0"]
        elif not spoken:
            continue
        else:
            offered = {"accepted": list(r["accepted"]), "older": [_moved(r["floor"], -1)],
                       "newer": [_moved(max(r["accepted"], key=V._key), 1)]}[offer]
        for o in offered:
            a = V.negotiate(ns, o, root)
            out.append({"namespace": ns, "spoken": spoken, "kind": offer, "offered": o, "pinned": r["pinned_version"],
                        "accepted": a["ok"], "answered": a.get("version"), "refusal": a.get("refusal")})
    return out


# ── E5: a revision against the vendored schema ──────────────────────────────────────────────────────────────────
#  what a difference does to a message written for the pinned version
BREAKING = ("definition_removed", "property_removed", "required_added", "value_removed", "type_changed",
            "variant_removed", "file_removed")
ADDITIVE = ("file_added", "definition_added", "property_added", "required_removed", "value_added", "variant_added")
TO_READ = "changed_read_it"                      # another keyword differs: a person reads it, nothing is guessed
_WORDS_ONLY = ("description", "title", "$comment", "examples", "default", "$id", "$schema", "$anchor")
_MAPS = {"properties": "property", "$defs": "definition", "definitions": "definition"}
_VARIANTS = ("anyOf", "oneOf", "allOf")


def _canonical(v: Any) -> str:
    return json.dumps(v, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _bare(v: Any) -> Any:
    """A schema without its words (a description changed is no difference in what a message may be). The names inside
    a map (a property called "title") are names, never words."""
    if isinstance(v, dict):
        return {k: ({n: _bare(s) for n, s in x.items()} if k in _MAPS and isinstance(x, dict) else _bare(x))
                for k, x in v.items() if k not in _WORDS_ONLY}
    return [_bare(x) for x in v] if isinstance(v, list) else v


def _walk(old: Any, new: Any, where: str, out: List[Dict[str, str]]) -> None:
    if _canonical(old) == _canonical(new):
        return
    if not isinstance(old, dict) or not isinstance(new, dict):
        out.append({"kind": TO_READ, "where": where, "what": "the schema"})
        return

    def said(kind: str, what: Any) -> None:
        out.append({"kind": kind, "where": where, "what": str(what)[:120]})
    for k in sorted(set(old) | set(new)):
        a, b = old.get(k), new.get(k)
        if _canonical(a) == _canonical(b) and (k in old) == (k in new):
            continue
        if k in _MAPS:
            a, b = a or {}, b or {}
            for n in sorted(set(a) - set(b)):
                said(_MAPS[k] + "_removed", n)
            for n in sorted(set(b) - set(a)):
                said(_MAPS[k] + "_added", n)
            for n in sorted(set(a) & set(b)):
                _walk(a[n], b[n], f"{where}/{n}", out)
        elif k == "required":
            for n in sorted(set(b or []) - set(a or [])):
                said("required_added", n)
            for n in sorted(set(a or []) - set(b or [])):
                said("required_removed", n)
        elif k == "enum" and isinstance(a, list) and isinstance(b, list):
            for n in [x for x in a if x not in b]:
                said("value_removed", n)
            for n in [x for x in b if x not in a]:
                said("value_added", n)
        elif k in ("type", "const", "$ref"):
            said("type_changed", k)
        elif k in _VARIANTS and isinstance(a, list) and isinstance(b, list) and k != "allOf":
            was, now = {_canonical(x) for x in a}, {_canonical(x) for x in b}
            for n in sorted(was - now):
                said("variant_removed", n)
            for n in sorted(now - was):
                said("variant_added", n)
        elif k == "items" and isinstance(a, dict) and isinstance(b, dict):
            _walk(a, b, f"{where}/items", out)
        else:
            said(TO_READ, k)


def differences(old: Any, new: Any) -> List[Dict[str, str]]:
    """Every difference between two schemas that a message can meet, {kind, where, what}; the words apart."""
    out: List[Dict[str, str]] = []
    _walk(_bare(old), _bare(new), "", out)
    return sorted(out, key=lambda d: (d["kind"], d["where"], d["what"]))


def revision(ns: str, new: Any, version: Any, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """A revision's schema read against the vendored one, beside the register's answer to its version. Adopts nothing."""
    try:
        old = json.loads(V.schema(ns, root).read_bytes().decode("utf-8"))
        row = V.rows(root)[ns]
    except V.Refused as e:
        raise Refused(str(e)) from None
    if not V.stands_alone(row):
        raise Refused(f"{ns}'s schema is several files: each is compared by itself, and no command here does that yet")
    if not isinstance(new, dict):
        raise Refused("a revision's schema is a JSON object")
    found = differences(old, new)
    a = V.negotiate(ns, version, root)
    return {"namespace": ns, "pinned": row["pinned_version"], "offered": version, "accepted_now": a["ok"],
            "refusal": a.get("refusal"), "breaking": sum(d["kind"] in BREAKING for d in found),
            "additive": sum(d["kind"] in ADDITIVE for d in found),
            "to_read": sum(d["kind"] == TO_READ for d in found), "differences": found[:MOST_DIFFERENCES],
            "differences_kept": min(len(found), MOST_DIFFERENCES), "differences_found": len(found),
            "said": "read against the register and adopted by nothing here: the register is a person's to write"}


def revision_file(ns: str, path: Any, version: str, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The Owner's command: a revision's schema from a file the Owner copied (JSON, at most 8 MB)."""
    p = pathlib.Path(path)
    if p.is_dir():
        return release_folder(ns, p, version, root)
    try:
        if p.stat().st_size > MOST_BYTES:
            raise Refused("a schema over 8 MB is not read")
        doc = json.loads(p.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as e:
        if isinstance(e, Refused):
            raise
        raise Refused(f"the revision's file could not be read as JSON ({e.__class__.__name__})") from None
    return revision(ns, doc, version, root)


# ── a release of several files, read file by file (G166, FU-3062) ───────────────────────────────────────────────
MOST_FILES = 64
_ADDED = "made_up_addition.json"


def _schema_in(name: str, raw: bytes) -> Dict[str, Any]:
    """One file of a release as a JSON Schema: itself, or for a .proto the one the pinned generator makes of it."""
    if len(raw) > MOST_BYTES:
        raise Refused("a schema over 8 MB is not read")
    try:
        if name.endswith(".proto"):
            from agentic_core.interop import proto_schema
            raw = proto_schema.json_schema(raw.decode("utf-8"))
        doc = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as e:
        raise Refused(f"{name[:80]} could not be read as a schema ({e.__class__.__name__})") from None
    if not isinstance(doc, dict):
        raise Refused(f"{name[:80]} is not a JSON object")
    return doc


def _vendored(ns: str, root: Optional[pathlib.Path] = None) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, str]]]:
    """({file: its schema}, [{file, why}]) of a namespace's vendored files, by their names under its version's folder: each
    one the register hands out, and each it does not, a declared file not vendored yet among them, with why. A file
    generated from a vendored .proto is not read twice: its .proto is."""
    try:
        row = V.rows(root)[ns]
    except V.Refused as e:
        raise Refused(str(e)) from None
    except KeyError:
        raise Refused(V.REFUSE_NAMESPACE) from None
    files, held, not_read = row["schema_files"], {}, []
    rel = row.get("schema_release") or {}
    folder = rel.get("folder") or (files[0]["path"].rsplit("/", 1)[0] + "/" if files else "")
    for i, f in enumerate(files):
        name = f["path"][len(folder):] if f["path"].startswith(folder) else f["path"]
        if (f.get("derived_from") or {}).get("from"):
            continue
        try:
            held[name] = _schema_in(name, V.schema(ns, root, i).read_bytes())
        except V.Refused as e:
            not_read.append({"file": name, "why": str(e)})
    for d in (rel.get("declared") or {}).get("files") or []:
        if d["name"] not in held and d["name"] not in {n["file"] for n in not_read}:
            not_read.append({"file": d["name"], "why": V.SCHEMA_PENDING})
    return held, not_read


def release_differences(old: Dict[str, Any], new: Dict[str, Any]) -> List[Dict[str, str]]:
    """Every difference between two releases, {file: schema} each: a file gone or new, and each file's own."""
    out = [{"kind": "file_removed", "where": "", "what": n} for n in set(old) - set(new)]
    out += [{"kind": "file_added", "where": "", "what": n} for n in set(new) - set(old)]
    for n in set(old) & set(new):
        out += [{**d, "where": n + "#" + d["where"]} for d in differences(old[n], new[n])]
    return sorted(out, key=lambda d: (d["kind"], d["where"], d["what"]))


def release(ns: str, new: Dict[str, Any], version: Any, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """A release's files read against the vendored ones, beside the register's answer to its version. Adopts nothing."""
    old, not_read = _vendored(ns, root)
    if not old:
        raise Refused(not_read[0]["why"] if not_read else V.SCHEMA_NONE)
    skip = {n["file"] for n in not_read}
    found = release_differences(old, {n: s for n, s in new.items() if n not in skip})
    a, row = V.negotiate(ns, version, root), V.rows(root)[ns]
    return {"namespace": ns, "pinned": row["pinned_version"], "offered": version, "accepted_now": a["ok"],
            "refusal": a.get("refusal"), "files_compared": sorted(set(old) & set(new)), "files_not_compared": not_read,
            "breaking": sum(d["kind"] in BREAKING for d in found), "additive": sum(d["kind"] in ADDITIVE for d in found),
            "to_read": sum(d["kind"] == TO_READ for d in found), "differences": found[:MOST_DIFFERENCES],
            "differences_kept": min(len(found), MOST_DIFFERENCES), "differences_found": len(found),
            "said": "read against the register and adopted by nothing here: the register is a person's to write"}


def release_folder(ns: str, folder: Any, version: str, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The Owner's command on a folder: every .json and .proto file in it, each a plain file inside it."""
    base, new = pathlib.Path(folder), {}
    try:
        found = sorted(p for p in base.rglob("*") if p.suffix in (".json", ".proto"))
        if not found or len(found) > MOST_FILES:
            raise Refused(f"a release's folder holds 1 to {MOST_FILES} .json or .proto files")
        for p in found:
            if p.is_symlink() or not p.is_file() or base.resolve() not in p.resolve().parents:
                raise Refused("a release's file is a plain file inside its folder")
            if p.stat().st_size > MOST_BYTES:
                raise Refused("a schema over 8 MB is not read")
            name = p.relative_to(base).as_posix()
            new[name] = _schema_in(name, p.read_bytes())
    except OSError as e:
        raise Refused(f"the release's folder could not be read ({e.__class__.__name__})") from None
    return release(ns, new, version, root)


def _objects(files: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """(file, where, schema) of every object with properties a made-up difference can be planted in, in order."""
    out = []
    for n in sorted(files):
        for k in ("$defs", "definitions"):
            for d in sorted(files[n].get(k) or {}):
                out.append((n, f"{n}#/{d}", files[n][k][d]))
        out.append((n, f"{n}#", files[n]))
    return [o for o in out if isinstance(o[2], dict) and isinstance(o[2].get("properties"), dict) and o[2]["properties"]]


def made_up_release(files: Dict[str, Dict[str, Any]], kind: str) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """A made-up revision of a release and the differences planted in it: a file gone or new, and two inside the files."""
    if kind not in REVISIONS:
        raise Refused(f"a made-up revision is one of {', '.join(REVISIONS)}")
    new = json.loads(json.dumps(files))
    if kind == "same":
        return new, []
    if kind == "additive":
        _n, where, obj = _objects(new)[0]
        obj["properties"]["madeUpOptional"] = {"type": "string"}
        new[_ADDED] = {"type": "object"}
        return new, [{"kind": "file_added", "where": "", "what": _ADDED},
                     {"kind": "property_added", "where": where, "what": "madeUpOptional"}]
    objects = _objects(new)
    gone_file = next(n for n in sorted(new, reverse=True) if n != objects[0][0])
    left = [o for o in objects if o[0] != gone_file]
    first, last = left[0], left[-1]
    del new[gone_file]
    first[2]["required"] = sorted({*first[2].get("required", []), "madeUpRequired"})
    planted = [{"kind": "file_removed", "where": "", "what": gone_file},
               {"kind": "required_added", "where": first[1], "what": "madeUpRequired"}]
    if last is not first:
        name = sorted(last[2]["properties"])[0]
        del last[2]["properties"][name]
        planted.append({"kind": "property_removed", "where": last[1], "what": name})
    return new, sorted(planted, key=lambda d: (d["kind"], d["where"], d["what"]))


def every_revision(kind: str, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """E5's whole answer: revisions(), and a made-up release for each namespace whose schema is several files, every one
    vendored; the rest stay named as not run."""
    got = revisions(kind, root)
    done = {r["namespace"] for r in got["rows"]}
    for ns, r in sorted(V.rows(root).items()):
        if ns in done or r["status"] not in V.SPOKEN or len(r["schema_files"]) < 2 \
                or V.release_state(ns, root)["state"] != "whole":
            continue
        new, planted = made_up_release(_vendored(ns, root)[0], kind)
        offered = r["pinned_version"] if kind == "same" else _moved(max(r["accepted"], key=V._key), 1)
        got["rows"].append({**release(ns, new, offered, root), "planted": planted})
        done.add(ns)
    return {"rows": got["rows"], "not_run": [n for n in got["not_run"] if n["namespace"] not in done]}


REVISIONS = ("same", "breaking", "additive")


def made_up_revision(schema: Dict[str, Any], kind: str) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """A made-up revision of a schema and the differences planted in it (its first definitions that allow each)."""
    if kind not in REVISIONS:
        raise Refused(f"a made-up revision is one of {', '.join(REVISIONS)}")
    new = json.loads(json.dumps(schema))
    if kind == "same":
        return new, []
    defs = new["$defs"]
    objects = [n for n in sorted(defs) if isinstance(defs[n].get("properties"), dict) and defs[n]["properties"]]
    first = objects[0]
    if kind == "additive":
        defs["MadeUpAddition"] = {"type": "object", "properties": {"madeUp": {"type": "string"}}}
        defs[first]["properties"]["madeUpOptional"] = {"type": "string"}
        return new, [{"kind": "definition_added", "where": "", "what": "MadeUpAddition"},
                     {"kind": "property_added", "where": f"/{first}", "what": "madeUpOptional"}]
    second = objects[1]
    gone = sorted(defs[second]["properties"])[0]
    del defs[second]["properties"][gone]
    defs[first]["required"] = sorted({*defs[first].get("required", []), "madeUpRequired"})
    last = objects[-1]
    del defs[last]
    return new, sorted([{"kind": "property_removed", "where": f"/{second}", "what": gone},
                        {"kind": "required_added", "where": f"/{first}", "what": "madeUpRequired"},
                        {"kind": "definition_removed", "where": "", "what": last}],
                       key=lambda d: (d["kind"], d["where"], d["what"]))


def revisions(kind: str, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """E5's rows: each namespace whose one schema file is vendored, a made-up revision of it read against it; the
    namespaces whose schema is pending are named as not run."""
    rows, not_run = [], []
    for ns, r in sorted(V.rows(root).items()):
        if r["status"] not in V.SPOKEN:
            continue
        state = V.release_state(ns, root)
        #  G160: a declared release's one file that stands alone is still read by itself while the others are pending
        if not V.stands_alone(r) or state["state"] not in ("whole", "pending") or r["schema_files"][0]["sha256"] is None:
            not_run.append({"namespace": ns, "why": f"its schema is not one vendored file here ({state['state']})"})
            continue
        old = json.loads(V.schema(ns, root).read_bytes().decode("utf-8"))
        new, planted = made_up_revision(old, kind)
        offered = r["pinned_version"] if kind == "same" else _moved(max(r["accepted"], key=V._key), 1)
        rows.append({**revision(ns, new, offered, root), "planted": planted})
    return {"rows": rows, "not_run": not_run}


# ── E6: native against protocol overhead ────────────────────────────────────────────────────────────────────────
def _native() -> Callable[[int, int], str]:
    from agentic_core.mcp.dispatch import ReferenceSurface
    s = ReferenceSurface()
    return lambda a, b: s.call("reference_add", {"a": a, "b": b}, lambda: False)


def _mcp() -> Callable[[int, int], str]:
    from agentic_core.mcp import dispatch as D, wire
    d = D.Dispatcher(D.ReferenceSurface())
    meta = {D.META_VERSION: D.MODERN, D.META_CAPABILITIES: {}}

    def call(a: int, b: int) -> str:
        raw = wire.encode({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": "reference_add", "arguments": {"a": a, "b": b}, "_meta": meta}})
        answer = json.loads(wire.encode(d.handle(wire.parse(raw), lambda: False)))
        return answer["result"]["content"][0]["text"]
    return call


def _a2a() -> Callable[[int, int], str]:
    from agentic_core.interop.a2a import types as T
    native = _native()

    def call(a: int, b: int) -> str:
        raw = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": {
            "messageId": "m-1", "role": T.ROLES[0], "parts": [{"data": {"a": a, "b": b}}]}}}).encode("ascii")
        args = T.send_params(T.loads(raw)["params"])["message"]["parts"][0]["data"]
        art = T.artifact({"artifactId": "a-1", "parts": [{"text": native(args["a"], args["b"])}]})
        answer = T.loads(json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"artifacts": [art]}}).encode("ascii"))
        return answer["result"]["artifacts"][0]["parts"][0]["text"]
    return call


PATHS: Dict[str, Tuple[Callable[[], Callable[[int, int], str]], str]] = {
    "native": (_native, "the operation called directly"),
    "mcp": (_mcp, "the operation through MCP's codec and dispatcher here: the request written and parsed, the revision "
                  "and method checked, the answer written and read; no session, listener, grant or network"),
    "a2a": (_a2a, "the operation through A2A's codec and core types here: the request written, parsed under its limits "
                  "and checked, the artifact checked, the answer written and read; no listener, sign-in, admission, "
                  "task store, vendored-schema check or network"),
}


#  G166 (FU-3062) - the path that needs a listener: the drive starts it in the arm's sandbox and hands measure() the call
LISTENED: Dict[str, str] = {
    "mcp_listener": "the same MCP call over HTTP, through a listener on the loopback in the arm's own sandbox with sign-in "
                    "on: a kept-alive connection, the bearer token checked by the platform's own sign-in at every call, "
                    "the revision and method checked, the answer written and read; no remote-access gate (its switch is "
                    "off), Origin check, session, grant, rate limit, vendored-schema check, AG-UI or agent-client path, "
                    "and no network beyond the machine",
}


def covers(path: str) -> str:
    return LISTENED[path] if path in LISTENED else PATHS[path][1]


def microseconds(batches_ns: List[int], calls: int) -> Dict[str, float]:
    """The figures of one trial, from its batches' clock readings: microseconds for one call."""
    each = [b / calls / 1000.0 for b in batches_ns]
    return {"microseconds_per_call": round(statistics.median(each), 3), "fastest_batch": round(min(each), 3),
            "slowest_batch": round(max(each), 3)}


def measure(path: str, seed: str, clock: Callable[[], int] = time.perf_counter_ns,
            listened: Optional[Callable[[int, int], str]] = None) -> Dict[str, Any]:
    """One trial of one path: BATCHES batches of CALLS calls after WARM_CALLS, each batch's reading kept. A path through a
    listener is measured only by the drive that started one and hands its call (`listened`)."""
    if path not in PATHS and path not in LISTENED:
        raise Refused(f"a path is one of {', '.join((*PATHS, *LISTENED))}")
    if (path in LISTENED) is not (listened is not None):
        raise Refused("a path through a listener is measured by the drive that started one, and no other path is")
    call, rnd = listened or PATHS[path][0](), random.Random(str(seed))
    pairs = [(rnd.randrange(10 ** 6), rnd.randrange(10 ** 6)) for _ in range(CALLS)]
    for a, b in pairs[:WARM_CALLS]:
        call(a, b)
    batches, right = [], True
    for _ in range(BATCHES):
        t0 = clock()
        got = [call(a, b) for a, b in pairs]
        batches.append(clock() - t0)
        right = right and got == [str(a + b) for a, b in pairs]
    return {"path": path, "covers": covers(path), "batches_ns": batches, "calls_in_a_batch": CALLS, "answers_right": right,
            "machine": {"python": platform.python_version(), "system": platform.system(), "cpus": os.cpu_count()},
            "measures": microseconds(batches, CALLS)}


def overhead(rec: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """A kept run of E6 read as one row per path, each beside native; nothing is computed over the rows."""
    arms = (rec or {}).get("arms") or {}
    got = {str(a.get("setting")).split("=", 1)[-1]: (a.get("measures") or {}).get("microseconds_per_call")
           for a in arms.values()}
    base = got.get("native")
    if (rec or {}).get("experiment") != "E6" or not isinstance(base, (int, float)) or base <= 0:
        return {"measured": False, "said": NOT_MEASURED, "rows": []}
    rows = []
    for path, us in got.items():
        if path in PATHS or path in LISTENED:
            known = isinstance(us, (int, float))
            rows.append({"path": path, "microseconds_per_call": us if known else "not measured",
                         "over_native_microseconds": round(us - base, 3) if known else "not measured",
                         "times_native": round(us / base, 1) if known else "not measured", "covers": covers(path)})
    #  G98 review 1: the figures are labelled with the machine that measured them, as each trial kept it (a run whose
    #  trials kept none says so; nothing here reads the machine it is shown on)
    machines = []
    for t in rec.get("trials") or []:
        m = (t.get("data") or {}).get("machine") if isinstance(t, dict) and t.get("outcome") == "pass" else None
        m = {k: m.get(k) for k in ("python", "system", "cpus")} if isinstance(m, dict) else None
        if m and m not in machines:
            machines.append(m)
    return {"measured": True, "run_id": rec.get("run_id"), "ended_at": rec.get("ended_at"), "rows": rows,
            "machine": machines or "not kept: no passing trial of this run kept the machine it ran on",
            "said": "measured on one machine, named here, for the work each row names and nothing else"}


# ── what a trial's child runs (agentic_core/lab/drives.py) ──────────────────────────────────────────────────────
def observe(setting: str, seed: str) -> Dict[str, Any]:
    """One trial's end state for its setting: offer=<kind> (E4), revision=<kind> (E5) or path=<path> (E6)."""
    what, _, value = str(setting).partition("=")
    if what == "offer":
        rows = drift(value)
        return {"rows": rows, "measures": {"offers": len(rows), "accepted": sum(r["accepted"] for r in rows)}}
    if what == "revision":
        got = every_revision(value)
        return {**got, "measures": {k: sum(r[k] for r in got["rows"]) for k in ("breaking", "additive", "to_read")}}
    if what == "path":
        return measure(value, seed)
    raise Refused("a setting is offer=, revision= or path=")
