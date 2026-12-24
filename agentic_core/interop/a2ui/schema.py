"""G97 (FU-2909; P17.21) - THE VENDORED-SCHEMA LEG: an A2UI surface against the published 1.0 schema itself.

check(messages) -> {"state", "checked", "refusal", ...}. The release is read from the compatibility register
(versions.release_state("A2UI")), and only WHOLE: every declared file present under the release's own folder with the
register's sha256. Then:
  * the message root is found by what the files SAY, never by a guessed name: the one file whose schema describes both
    createSurface and updateComponents. None, or more than one, is refused;
  * every reference is resolved INSIDE the release (a file by its $id, else by its name when one file alone has it);
    a reference to anything else is refused. Nothing is fetched: the registry's only reader is the release's own files;
  * each message is validated (jsonschema). The first the schema refuses refuses the surface.
Absent (the Owner has not vendored the release, FU-2868), the answer is state "pending", checked False, and a refusal
sentence: validate.py refuses an OUTSIDE party's surface on it, and lets the platform's own surfaces stand on the
catalogue rules (as since G22), saying they were not schema-checked.

messages_of(surface) writes this platform's own surface as the published messages (createSurface, updateDataModel,
updateComponents; the root component's id is "root"). THE MESSAGE SHAPES ARE WRITTEN FROM THE PUBLISHED DESCRIPTION, NOT
READ FROM THE RELEASE, which is not in this tree: the sitting that vendors it runs this leg over the platform's own
surfaces before anything relies on it (FU-2909 stays open until then). Nothing here connects, fetches or writes.

G93's landing (W3425): the Owner vendored the release whole at sitting G (23 Dec 2026), and this leg, run over the
platform's own surfaces, refused every one, for two reasons the release itself shows: (1) its messages hold
"version": {"const": "1.0"}, so a message's version is written "1.0" (it was "v1.0"); (2) common_types.json holds
patterns with Unicode property escapes (\\p{XID_Start}), which Python's re cannot read (the check answered "could not
check"), so every pattern of the release is read with the `regex` module (in the product's lock), never re. The
release's files all declare draft 2020-12; one that declares anything else is refused (Unusable)."""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List, Optional

#  the one catalogue this platform draws (a name, not an address): an outside surface made for another is refused
CATALOGUE_ID = "urn:workstation:a2ui:catalogue:1"
ROOT_ID = "root"
MARKS = ("createSurface", "updateComponents")
BASE = "a2ui-release:///"


class Unusable(ValueError):
    """The release cannot check anything: a fixed sentence."""


def messages_of(surface: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The platform's own surface as published messages (its root component's id written "root")."""
    ver = str(surface.get("version"))                         # G93 landing: the release's const "1.0" (was "v1.0")
    sid = surface.get("surfaceId") or "surface"
    root = surface.get("root")

    def named(i: Any) -> Any:                                  # the root is "root"; a component that held it, the root's
        return ROOT_ID if i == root else root if i == ROOT_ID else i
    comps = []
    for n in surface.get("components") or []:
        c = {**n, "id": named(n.get("id"))}
        if isinstance(n.get("children"), list):
            c["children"] = [named(k) for k in n["children"]]
        comps.append(c)
    return [{"version": ver, "createSurface": {"surfaceId": sid, "catalogId": CATALOGUE_ID}},
            {"version": ver, "updateDataModel": {"surfaceId": sid, "path": "/", "value": surface.get("dataModel") or {}}},
            {"version": ver, "updateComponents": {"surfaceId": sid, "components": comps}}]


def _describes(doc: Any) -> set:
    """The message names a schema document describes at its top: its own properties, and its branches' (oneOf, anyOf),
    a branch by a local reference followed once."""
    if not isinstance(doc, dict):
        return set()
    out = set(doc.get("properties") or {})
    for key in ("oneOf", "anyOf"):
        for b in doc.get(key) or []:
            ref = b.get("$ref") if isinstance(b, dict) else None
            if isinstance(ref, str) and ref.startswith("#/"):
                cur: Any = doc
                for part in ref[2:].split("/"):
                    cur = cur.get(part) if isinstance(cur, dict) else None
                b = cur
            if isinstance(b, dict):
                out |= set(b.get("properties") or {})
    return out


def _load(paths: List[str], base: pathlib.Path) -> Dict[str, Any]:
    docs = {}
    for p in paths:
        try:
            docs[p] = json.loads((base / p).read_bytes().decode("utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            raise Unusable("refused: a file of the vendored A2UI release could not be read as JSON") from None
    return docs


DIALECT = "https://json-schema.org/draft/2020-12/schema"


def _patterns(cls: Any) -> Any:
    """G93 landing: cls with `pattern` and `patternProperties` read by the regex module (Unicode property escapes, as
    the release writes them); every other keyword is cls's own."""
    import jsonschema
    import regex

    def pattern(validator: Any, patrn: Any, instance: Any, schema: Any) -> Any:
        if validator.is_type(instance, "string") and not regex.search(patrn, instance):
            yield jsonschema.ValidationError(f"{instance!r} does not match {patrn!r}")

    def pattern_properties(validator: Any, pp: Any, instance: Any, schema: Any) -> Any:
        if not validator.is_type(instance, "object"):
            return
        for patrn, sub in pp.items():
            for k, v in instance.items():
                if regex.search(patrn, k):
                    yield from validator.descend(v, sub, path=k, schema_path=patrn)
    return jsonschema.validators.extend(cls, {"pattern": pattern, "patternProperties": pattern_properties})


def validator(paths: List[str], base: pathlib.Path) -> Any:
    """The release's message validator, every reference inside the release (see the module), or Unusable."""
    import jsonschema
    from referencing import Registry, Resource
    from referencing.exceptions import NoSuchResource
    from referencing.jsonschema import DRAFT202012
    docs = _load(paths, base)
    #  G93 landing: every file is draft 2020-12, and its "$schema" is set aside so that a reference into another file
    #  is read by THIS validator (with its regex patterns), not by the dialect's own class
    if any(not isinstance(d, dict) or d.get("$schema", DIALECT) != DIALECT for d in docs.values()):
        raise Unusable("refused: a file of the vendored A2UI release is not a draft 2020-12 JSON Schema")
    docs = {p: {k: v for k, v in d.items() if k != "$schema"} for p, d in docs.items()}
    roots = [p for p, d in docs.items() if set(MARKS) <= _describes(d)]
    if len(roots) != 1:
        raise Unusable("refused: the vendored A2UI release names no single message schema (exactly one file describes "
                       "createSurface and updateComponents)")
    resources = {p: Resource.from_contents(d, default_specification=DRAFT202012) for p, d in docs.items()}

    def inside(uri: str) -> Any:
        """The registry's only reader: a file of the release by its name, when one file alone has it. Never a fetch."""
        name = str(uri).split("#", 1)[0].rstrip("/").rsplit("/", 1)[-1]
        hit = [p for p in resources if p.rsplit("/", 1)[-1] == name]
        if len(hit) != 1:
            raise NoSuchResource(ref=uri)
        return resources[hit[0]]
    reg = Registry(retrieve=inside).with_resources(
        [(r.id() or BASE + p, r) for p, r in resources.items()])
    doc = docs[roots[0]]
    cls = _patterns(jsonschema.Draft202012Validator)
    try:
        cls.check_schema(doc)
    except jsonschema.exceptions.SchemaError:
        raise Unusable("refused: the vendored A2UI message schema is not a JSON Schema") from None
    target = resources[roots[0]].id() or BASE + roots[0]
    return cls({"$ref": target}, registry=reg)


def check(messages: Any, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The leg's answer for these messages (see the module): "checked" True only when every message was read against
    the whole release; "refusal" the sentence that refuses the surface, or None."""
    from agentic_core.interop import versions as V
    base = pathlib.Path(root or V.ROOT)
    try:
        out = dict(V.release_state("A2UI", root))
    except Exception as exc:                                    # noqa: BLE001 - not read is said, never passed
        out = {"state": "unread", "why": type(exc).__name__}
    out.update(checked=False, refusal=None)
    if out.get("state") != "whole":
        out["refusal"] = str(out.get("why") or V.SCHEMA_RELEASE_PENDING)
        return out
    try:
        v = validator(list(out["paths"]), base.resolve())
        for i, m in enumerate(messages):
            if next(v.iter_errors(m), None) is not None:
                out["refusal"] = f"refused: message {i + 1} is not a message of the published A2UI schema"
                break
        out["checked"] = True
    except Unusable as e:
        out["refusal"] = str(e)
    except Exception as exc:                                    # noqa: BLE001 - a reference outside the release, a loop
        out["refusal"] = ("refused: the vendored A2UI schema could not check this surface inside its own release "
                          f"({type(exc).__name__}); nothing outside it is read")
    return out
