"""THE ONE PLACE AN ENTITY'S BIRTH WRITES ITS PROFILE, AND WHAT A NEW ENTITY INHERITS: THE CODE OF AN ORGANISATION,
NEVER ANOTHER'S DATA (W2216, merged round G28 (R10); P9.14 clauses 1-3; integration I9 of the merged plan: one entity
profile, written once at birth; the W2810 line moved here from agentic_core/api/genesis.py, MANDATE 7 of 6 Dec).

BIRTH (born): /establish (agentic_core/api/genesis.py _save_claimed1736) saves a new entity inside `with born(vsb_id):`
and that is the only birth there is. The entity's ONE profile (agentic_core/assurance/entity.py, V07's, with the
reserved keys of I9) is appended by the one writer of the entity store (agentic_core/api/vsb.py _save_vsb ->
assurance.entity.on_write), and it is written "at birth" only inside born(): assurance.entity.birth is entered here
and nowhere else in the tree (test_g28_org2.py's census holds that; a second writer of the birth is refused). The
rounds that fill a reserved key (AP-33's interop genome, OS-02b's capability reference) call into the profile through
this hook, never beside it: G42 (AP-33, W3332) writes the protocol fields inside the mcp_profile key at the same birth
(assurance.entity.mcp_default), and genome() is the one call that reads them back for the census.

WHAT A NEW ENTITY STARTS WITH (P9.14 clause 1): the organisation's CODE - every control the platform runs, named by
file in assurance.entity.CONTROLS_INHERITED, the design's token version (D09, W2411, as the profile's design_tokens
key), and the routes every entity is served by - and NO record: born() writes nothing to any organisation store, so the
census below reads zero for a fresh entity. NEVER INHERITED (clause 3): members, messages, transcripts, knowledge,
assignments, pay runs, private records, credentials and governance privileges (NEVER_INHERITED). The lab is not
eligible until the Owner says (LAB).

THE CENSUS (census; clause 2): every P9 store and N07's entity scope (the loop's commissions of the entity's scope),
and the science stores' rows naming the entity's vsb_id, each counted for one entity, read whole (a store that cannot
be read is said, never read as empty). Served to the entity's owner at GET /api/v1/org/{vsb_id}/inheritance.
Isolation itself (another entity's ids answered 404, byte-identical) is each route's; test_g28_org2.py drives it on
every P9 route and stream with a fresh entity.
"""
from __future__ import annotations

import contextlib
import json
import pathlib
import re
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

NEVER_INHERITED: Tuple[str, ...] = ("members", "messages", "transcripts", "knowledge", "assignments", "pay runs",
                                    "private records", "credentials", "governance privileges")
INHERITED: Tuple[str, ...] = (
    "the controls the platform runs, each by its file (agentic_core/assurance/entity.py CONTROLS_INHERITED)",
    "the design's token version (D09, W2411: the profile's design_tokens key)",
    "the routes every entity is served by, each with its own membership and isolation rule",
)
LAB = "lab: not eligible until the Owner says"
INTER_ENTITY = ("Two entities share a channel only while an agreement both owners made at the terminal names it "
                "(G42, P17.31): built and held (H67), off (A2A_ENTITIES); each side reads only that channel, and a "
                "channel's members are members of one entity only.")


@contextlib.contextmanager
def born(vsb_id: Any) -> Iterator[None]:
    """THE BIRTH: the entity record saved inside this is the birth's, and its one profile is written "at birth" (the
    entity store's one writer appends it, assurance.entity.on_write). Nothing else is written here."""
    from agentic_core.assurance import entity as _ae
    with _ae.birth(vsb_id):
        yield


# ── the census ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _org(vsb_id: str, name: str) -> pathlib.Path:
    from agentic_core.org import comms
    return comms._channels_path(vsb_id).parent / name


def _count_doc(path: pathlib.Path, *keys: str) -> int:
    from agentic_core.config import read_json_strict
    doc = read_json_strict(path, dict, expect=dict)
    n = 0
    for k in keys:
        v = doc.get(k)
        n += len(v) if isinstance(v, (list, dict)) else 0
    return n


def _module_path(mod: str, vsb_id: str) -> pathlib.Path:
    import importlib
    return pathlib.Path(importlib.import_module(f"agentic_core.org.{mod}")._path(vsb_id))


def _messages(vsb_id: str) -> int:
    from agentic_core.org import comms
    return comms.stored_in_channels(vsb_id)                  # FU-2816 (G71): each channel's head, either shape


def _seats(vsb_id: str) -> int:
    from agentic_core.api import people
    from agentic_core.config import read_json_strict
    held = read_json_strict(people._seats_path(), dict, expect=dict).get(vsb_id) or {}
    return len(held) if isinstance(held, dict) else 0


def _commissions(vsb_id: str) -> int:
    from agentic_core.api import commissions
    return len(commissions.for_entity(vsb_id))


def _science(vsb_id: str) -> int:
    """Rows under the science stores that name this entity's vsb_id (the stores are keyed by their owner)."""
    from agentic_core.science import evidence
    root = pathlib.Path(evidence._path("x")).parent.parent     # the science stores' folder, named by their own module
    n = 0

    def walk(x: Any) -> None:
        nonlocal n
        if isinstance(x, dict):
            if x.get("vsb_id") == vsb_id:
                n += 1
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for p in sorted(root.rglob("*.json")) if root.is_dir() else []:
        walk(json.loads(p.read_text(encoding="utf-8")))
    return n


#  every P9 store, and N07's entity scope: (what it holds, how its records of one entity are counted)
def _agreements(vsb_id: str) -> int:
    from agentic_core.mcp import federation
    return federation.naming(vsb_id)


def _between(vsb_id: str) -> int:
    from agentic_core.org import comms
    return comms.between_count(vsb_id)


def genome(vsb_id: str) -> Dict[str, Any]:
    """G42 (AP-33, W3332; P17.32) - THE ONE CALL into the profile for the interop genome: the protocol fields the
    entity's one profile carries now (written at birth by born(), through the entity store's one writer). Ids and
    words only; {} for an id naming no entity."""
    from agentic_core.assurance import entity as _ae
    from agentic_core.mcp import grants
    ent = grants._entity(vsb_id)
    return dict((_ae.mcp_profile(ent) or {}).get("protocol") or {}) if isinstance(ent, dict) else {}


STORES: Tuple[Tuple[str, Callable[[str], int]], ...] = (
    ("seats and their fills (members)", _seats),
    ("channels and communities", lambda v: _count_doc(_org(v, "channels.json"), "channels")),
    ("messages", _messages),
    ("meetings", lambda v: _count_doc(_module_path("meetings", v), "meetings")),
    ("AI roles and drafts", lambda v: _count_doc(_module_path("ai_participant", v), "roles", "drafts")),
    ("assignments", lambda v: _count_doc(_module_path("assignments", v), "assignments")),
    ("knowledge records and answers", lambda v: _count_doc(_module_path("knowledge", v), "records", "derived")),
    ("recordings, transcripts and summaries", lambda v: _count_doc(_module_path("meeting_store", v), "items",
                                                                   "sessions")),
    ("mentoring offers and pairs", lambda v: _count_doc(_module_path("mentoring", v), "offers", "pairs")),
    ("challenges", lambda v: _count_doc(_module_path("challenges", v), "challenges")),
    ("pathways and progress", lambda v: _count_doc(_module_path("pathways", v), "pathways", "progress")),
    ("the loop's commissions of the entity's scope (N07)", _commissions),
    ("science rows naming the entity", _science),
    #  G34 (W2912, MCP-C01, P14.11): R10's census extended to the agreements between entities (records of the one
    #  grant ledger naming the entity on either side): a fresh entity, a mitosis child among them, reads zero
    ("MCP agreements naming the entity (P14.11)", _agreements),
    #  G42 (W3331, AP-32, P17.31): the pair channels' messages naming the entity on either side (a fresh entity: zero)
    ("messages of channels between entities (P17.31)", _between),
)


def _genome_said(vsb_id: str) -> Dict[str, Any]:
    try:
        return genome(vsb_id)
    except Exception as e:                              # noqa: BLE001 - said, never guessed
        return {"unreadable": type(e).__name__}


#  Review 1 of G164 (OWNER RULING 2026-12-26: the entity's owner is not told that a private channel exists) - what a
#  reader of the census is counted in these stores: only the channels they read, and what is kept with those. The
#  sentence is the same whatever is there, so it tells nothing either.
COUNTED = ("channels, their messages, the AI drafts asked for in them and the knowledge kept for one are counted only "
           "where you read them; whatever the counts, nothing here says whether there is a channel you are not in")


def _read_by(vsb_id: str, reader: str, here: Any) -> Dict[str, Callable[[str], int]]:
    from agentic_core.org import ai_participant, comms, knowledge

    def yours() -> List[str]:
        return [str(c.get("channel_id")) for c in comms.read_channels(vsb_id)
                if reader in comms.readers(c, here) or (c.get("kind") == comms.COMMUNITY and not c.get("archived_at"))]

    def read() -> set:
        return {str(c.get("channel_id")) for c in comms.read_channels(vsb_id) if reader in comms.readers(c, here)}

    def roles(_v: str) -> int:
        doc, mine = ai_participant._read(vsb_id), read()
        return (sum(1 for r in doc["roles"] if isinstance(r, dict) and r.get("channel_id") in mine)
                + sum(1 for d in doc["drafts"] if isinstance(d, dict) and d.get("asked_by") == reader))

    def kept(_v: str) -> int:
        doc = knowledge._read(vsb_id)
        return (sum(1 for r in doc["records"] if not knowledge.of_an_unread_channel(r, vsb_id, reader, here))
                + sum(1 for d in doc.get("derived") or [] if isinstance(d, dict) and d.get("asked_by") == reader))
    return {"channels and communities": lambda _v: len(yours()),
            "messages": lambda _v: sum(comms.open_log(vsb_id, c).head()["seq"] for c in read()),
            "AI roles and drafts": roles, "knowledge records and answers": kept}


def census(vsb_id: str, reader: Optional[str] = None, here: Any = None) -> Dict[str, Any]:
    """What one entity holds in every P9 store and N07's scope, as counts: a fresh entity reads zero in each. With a
    reader (the route's), what is kept in channels is counted only where they read it (COUNTED)."""
    rows: List[Dict[str, Any]] = []
    theirs = _read_by(vsb_id, reader, here) if reader else {}
    for what, count in STORES:
        count = theirs.get(what, count)
        try:
            rows.append({"store": what, "records": int(count(vsb_id))})
        except Exception as e:                          # noqa: BLE001 - said, never read as empty
            rows.append({"store": what, "records": None, "unreadable": type(e).__name__})
    return {"vsb_id": vsb_id, "stores": rows, "inherited": list(INHERITED), "never_inherited": list(NEVER_INHERITED),
            "lab": LAB, "inter_entity": INTER_ENTITY, "interop_genome": _genome_said(vsb_id),
            "fresh": all(r["records"] == 0 for r in rows), **({"counted": COUNTED} if reader else {})}


# ── FU-2580 (merged round G59; P9.14) - the census of lineage writers ─────────────────────────────────────────────────
#  A function named for a clone, a succession or a closure of an entity that writes the entity store (vsb._save_vsb)
#  must carry the profile (agentic_core/assurance/entity.py carry) in the same function. None exists today; the census
#  reads every module of agentic_core and names any that does not, so the path that builds one cannot forget it.
LINEAGE_NAME = re.compile(r"(?:clone|succe(?:ed|ssion|ssor)|closure|close_entity|wind_?up|dissol)", re.IGNORECASE)


def lineage_writers(root: pathlib.Path) -> List[str]:
    """Each "file::function" named for a clone, succession or closure that writes the entity store and does not call
    carry() ([] when none)."""
    import ast
    out: List[str] = []
    for p in sorted((root / "agentic_core").rglob("*.py")):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not LINEAGE_NAME.search(fn.name):
                continue
            calls = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                     for n in ast.walk(fn) if isinstance(n, ast.Call)}
            if "_save_vsb" in calls and "carry" not in calls:
                out.append(f"{p.relative_to(root).as_posix()}::{fn.name}")
    return out
