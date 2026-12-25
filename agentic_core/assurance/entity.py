"""V07 (W2810, W2815; P13.11, P13.12) and MCP-A03 (W2903, P14.4) - THE ONE ENTITY PROFILE, AND THE ENTITY'S OWN EVIDENCE.

THE RULE (P13.11): a generated entity inherits the platform's CONTROLS - the same code paths, named below by file
(CONTROLS_INHERITED) - and NO certification, approval, scholar sign-off, professional review, outside document,
release, calibration, or the platform's review-gate decisions (NOT_INHERITED). The MCP part (P14.4) is the same rule:
the entity inherits the MCP controls (the exclusions, admission, the ceilings) and NO MCP capability: no grant, no
admitted row, no delegation. Only a person widens it. The capability part (P15.10, OS-02b; merged round G29) is the
same rule again: the key capability_profile inherits the platform's incumbents BY REFERENCE (their digest at birth),
licence-scoped (commercial-use classes only: agentic_core/capability_scope.py), with no lead, search, promotion,
retirement or credential; a child's is a fresh default naming its parent.

ONE PROFILE, WRITTEN ONCE AT BIRTH (integration I9 of the merged plan, rounds_v2): an append-only history per entity in
the runtime store data_path("vsb_assurance") (STORE), one file per entity named by its id, never tracked docs. An
entry is never rewritten: a change is a new entry. Its keys are V07's own fields and the RESERVED_KEYS, each filled
by the round named beside it and by no other; an entry carrying any other key is refused. MCP-A03 fills mcp_profile.

  * WHERE IT IS WRITTEN: on_write(), which agentic_core/api/vsb.py _save_vsb calls after every write of an entity
    record (the one writer of the entity store), so an entity is profiled whichever door made it. /establish marks
    the write as the birth (`with birth(vsb_id):`, agentic_core/api/genesis.py _save_claimed1736); R10's genesis_hook
    (merged round G28) moves that one marked line, with no change here. An entity born earlier (before V07), a
    mitosis child, or one whose newest entry has no mcp_profile (written before MCP-A03) is read as the computed
    profile (current()) and has the entry appended on its next write.
  * THE EVIDENCE (P13.12): beside the history, the entity's own evidence entries, E0-E3 only (EVIDENCE_CLASSES): its
    establishment record (written at birth) and its own checks (append_evidence). Its review-gate decisions are given
    BY REFERENCE in view(), read from the record's review_gates at each read, never copied. An entry of a kind the
    entity cannot inherit (an outside document, a sign-off, a release, a calibration, a certification, an approval,
    the platform's review-gate decision), of a class above E3, or naming another entity - its parent among them - is
    refused. The merged plan's integration I10 makes this store one KIND of the one evidence index (merged round
    G11); no second entity store is made there.
  * LINEAGE: a child's profile names its parent (born_of.parent, or the parent the living roster recorded at
    establishment) and copies nothing of the parent's: not its evidence, documents, grants or profile entries.
  * READ (P13.12 ACCEPT 1): only through the entity's own record route, GET /api/v1/vsb/{vsb_id}, after its owner
    check, so another entity's profile and evidence are answered exactly as an unknown id. The listing shows only
    reachable entities (the route's own may()).
  * ERASURE (P13.12 ACCEPT 3): the hook table (agentic_core/auth/erase_person.py HOOKS) reaches this store: an account
    id on an evidence entry (by_account) becomes "an erased account". Nothing else here names a person, and no entity
    is deleted.

Nothing here sets a switch, sends anything, or reads a calibration, a holdout or a tracked platform document into an
entity's record."""
from __future__ import annotations

import contextlib
import contextvars
import copy
import datetime
import json
import pathlib
import re
from typing import Any, Dict, Iterator, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
STORE = "vsb_assurance"
VSB_ID = re.compile(r"^vsb-[0-9a-f]{10}\Z")
PROFILE_VERSION = 1
ERASED = "an erased account"

#  P13.11 - the controls an entity inherits: the SAME code paths the platform runs, each named by its file
CONTROLS_INHERITED: Tuple[Tuple[str, str], ...] = (
    ("isolation: an entity is its owner's, by account id", "agentic_core/auth/owner_ids.py"),
    ("the holds register: a held feature is held for the entity too", "agentic_core/holds.py"),
    ("the Arabic gate", "agentic_core/ai/quran_arabic_gate.py"),
    ("the data classes: what is kept on the platform", "agentic_core/ai/data_class.py"),
    ("the money switch: REAL_MONEY_ENABLED", "agentic_core/economy/owner_payments.py"),
    ("the spend ceilings: the external cap", "agentic_core/ai/gateway.py"),
    ("the loop's principals: a proposer files, a person decides", "agentic_core/auth/loop_principals.py"),
    ("the MCP exclusions: what no MCP surface lists or projects", "agentic_core/mcp/exclusions.py"),
)
NOT_INHERITED: Tuple[str, ...] = (
    "certification", "approval", "scholar sign-off", "professional review", "outside document", "release manifest",
    "calibration", "the platform's review-gate decisions",
)
INHERITED_EVIDENCE_CLASS_CAP = "E3 for controls"
ENTITY_REVIEW_GATES = "read from the record's review_gates at each read (not copied)"
ENTITY_RELEASE = "none"
#  P13.12 - an entity's own evidence is E0-E3; E4-E7 (reproduced, calibrated, an outside professional's review, a
#  certification) are never an entity's by inheritance and never entered here
EVIDENCE_CLASSES = ("E0", "E1", "E2", "E3")
EVIDENCE_KINDS = ("establishment", "own_check")
#  kinds refused whatever they say: what the rule says an entity never inherits
NOT_INHERITED_KINDS = ("outside_document", "external_document", "external-document", "certification", "approval",
                       "scholar_sign_off", "professional_review", "release_manifest", "release-manifest",
                       "calibration", "platform_review_gate_decision")

#  I9 - THE RESERVED KEYS of the one profile, each filled by the round named and by no other
RESERVED_KEYS: Dict[str, str] = {
    "mcp_profile": "MCP-A03 (W2903, P14.4; merged round G03)",
    "interop_genome": "AP-33 (W3332, P17.32; merged round G42)",
    "capability_profile": "OS-02b (W3007, P15.10; merged round G29)",
    "design_tokens": "D09 (merged round G14)",
    "migration_profile": "BM-10 (W3111, P16.13; merged round G38)",
}
FILLED_HERE = ("mcp_profile", "design_tokens",     # design_tokens: D09 (W2411, merged round G14)
               "capability_profile",              # OS-02b (W3007, P15.10; merged round G29)
               "migration_profile")               # BM-10 (W3111, P16.13; merged round G38): customer businesses only
V07_KEYS = ("profile_version", "vsb_id", "written", "at", "controls_inherited", "platform_commit",
            "inherited_evidence_class_cap", "not_inherited", "entity_review_gates", "entity_release", "parent_vsb")

#  P14.4 (S11) - the MCP profile every entity is born with: no capability
MCP_PROJECTIONS_ALLOWED = ("entity.overview", "entity.cascades", "resources.list", "resources.contract",
                           "resources.availability")
MCP_PROTOCOL_REVISIONS = ("2026-07-28", "2025-11-25")


def mcp_default(entity: Any = None, derived_from: Optional[str] = None, state: str = "active") -> Dict[str, Any]:
    """The MCP profile an entity is born with (no capability), carrying AP-33's protocol fields (PROTOCOL_FIELDS) under
    "protocol": the interop genome is IN this key, never a second one (W3332, amended S-13)."""
    return {"profile_version": 1, "protocol_revisions": list(MCP_PROTOCOL_REVISIONS),
            "projections_allowed": list(MCP_PROJECTIONS_ALLOWED), "outbound_rows": [], "side_effect_ceiling": "S0",
            "delegation": "none", "transitive": False, "depth": 0, "secrets": "none",
            "grants": ("none inherited: only the entity's owner grants, at the platform machine's terminal "
                       "(python -m agentic_core.mcp grant)"),
            "protocol": protocol_default(entity, derived_from, state)}


#  W3332 (AP-33, P17.32; merged round G42) - THE INTEROP GENOME: the protocol fields of the one profile's mcp_profile
#  key (no second key: RESERVED_KEYS' interop_genome stays reserved and is never filled; the amended brief S-13 put the
#  fields in MCP-A03's key). Written at birth (the one birth, R10's genesis_hook.born), at clone, mitosis and succession
#  (a fresh default naming the parent in derived_from: capability only), and a new entry appends each life-cycle
#  state (dormant, active again on waking, retired). NEVER INHERITED: authority, credentials, delegations, peers or
#  agreements - a child's agreements list is empty and its profile carries no parent key, grant or peer. NO ERASE AND NO
#  DELETE PATH: retention.erase is a person's erasure and keeps entity records (decision 19); the profile names no
#  person (ids only), so a person's erasure leaves every profile entry byte-identical (append-only, _write's check).
#  Existing entities are given the fields by genome_migration() (dry run first; idempotent), the carried-by-clone row's
#  migration (FU-2580's carry()).
PROTOCOL_FIELDS: Tuple[Tuple[str, str], ...] = (
    ("namespaces_allowed", "the protocol namespaces the entity may speak: A2A within this instance, under an agreement "
                           "only; none for an entity of a domain kept on the platform (religion, care, education) or "
                           "the QEP's; read from the coverage matrix (P17.33, FU-2988), which opens no outward "
                           "namespace here"),
    ("outward", "false: nothing of the entity is spoken outside this instance (P17.37/P17.38 are the Owner's)"),
    ("listener", "false: no listener is the entity's"),
    ("agreements", "ids only; none at birth: an agreement is made by both owners at the terminal, never inherited"),
    ("derived_from", "the parent a clone, mitosis child or successor came from (capability only), else null"),
    ("state", "active, dormant or retired: each a new entry, never a rewrite"),
)
PROTOCOL_STATES = ("active", "dormant", "retired")
GENOME_INHERITS = "capability only: never authority, credentials, delegations, peers or agreements"
QEP_ENTITY_TYPE = "qep_waqf_trust"


def kept_realm(entity: Any) -> Optional[str]:
    """Why this entity speaks no protocol namespace at all, or None: the QEP's entity (QEP content never crosses) or a
    domain the one rule keeps on the platform (ai/data_class.kept_in)."""
    if not isinstance(entity, dict):
        return None
    eco = entity.get("economy") if isinstance(entity.get("economy"), dict) else {}
    et = entity.get("entity_type") or eco.get("entity_type")
    if et == QEP_ENTITY_TYPE:
        return "the QEP's entity: QEP content never crosses"
    from agentic_core.ai import data_class as _dc
    for d in (entity.get("domain"), entity.get("realm")):
        if d and _dc.kept_in(d):
            return f"its domain is kept on the platform ({_dc.kept_in(d)})"
    return None


def life_state(entity: Any, load: bool = False) -> str:
    """G42 review 2 - the protocol state an entity's life cycle says now (the living roster's lifecycle_state: dormant,
    retired, else active), for the fields written where no move appended one: a legacy entry read as the default and
    the genome migration. The roster is read through its own module: when that module is loaded, or when load (the
    migration) - never imported by a plain read, as its paths are fixed at its import. A roster not read says active
    (a migration never invents a retirement)."""
    import sys
    vid = entity.get("vsb_id") if isinstance(entity, dict) else entity
    try:
        lv = sys.modules.get("agentic_core.economy.living_vsbs")
        if lv is None and load:
            from agentic_core.economy import living_vsbs as lv
        roster = lv._load() if lv is not None and valid_id(vid) else {}
        rec = roster.get(vid) if isinstance(roster, dict) else None
    except Exception:                                       # noqa: BLE001 - see the docstring
        rec = None
    st = rec.get("lifecycle_state") if isinstance(rec, dict) else None
    return st if st in ("dormant", "retired") else "active"


LANE_NAMESPACES = ("A2A",)      # the in-instance namespaces an entity speaks (the entity lane, AP-11): A2A only
IN_INSTANCE = ("internal_only", "allowed_outward")


def matrix_namespaces(kept: Optional[str]) -> Tuple[List[str], str]:
    """FU-2988 (G42c, G41 landed) - an entity's namespaces_allowed and its basis: the lane's in-instance namespaces
    that the coverage matrix (docs/PROTOCOL_COVERAGE.json, AP-34) lets an entity's metadata take inside this instance
    (its cell internal_only or allowed_outward; never outward here: outward stays false), intersected with the entity's
    realm (none for the QEP's entity or a kept domain). A matrix that cannot be read whole gives none. Read when the
    fields are written (birth, clone, mitosis, succession, the migration); an entry written stays as it was."""
    if kept:
        return [], kept
    try:
        from agentic_core.interop import coverage
        d = coverage.load()
    except Exception:                                       # noqa: BLE001 - a matrix not read gives no namespace
        d = None
    if d is None:
        return [], "docs/PROTOCOL_COVERAGE.json could not be read whole, so no namespace"
    out, why = [], []
    for ns in LANE_NAMESPACES:
        val, rule = coverage.cell({"id": "", "data_class": "entity_metadata"}, ns, d)
        why.append(f"{ns} {val} ({rule or 'no row'})")
        if val in IN_INSTANCE:
            out.append(ns)
    return out, ("docs/PROTOCOL_COVERAGE.json, entity metadata: " + ", ".join(why)
                 + "; within this instance only, under an agreement naming the operation")


def protocol_default(entity: Any = None, derived_from: Optional[str] = None, state: str = "active") -> Dict[str, Any]:
    if state not in PROTOCOL_STATES:
        raise Refused("a protocol state is active, dormant or retired")
    allowed, basis = matrix_namespaces(kept_realm(entity))
    return {"profile_version": 1, "namespaces_allowed": allowed, "namespaces_basis": basis,
            "outward": False, "listener": False, "agreements": [],
            "derived_from": derived_from if valid_id(derived_from) else None, "state": state,
            "inherits": GENOME_INHERITS}


class Refused(ValueError):
    """An evidence entry the rule refuses; the message names why, never the entry's text."""


def valid_id(vsb_id: Any) -> bool:
    return isinstance(vsb_id, str) and bool(VSB_ID.match(vsb_id))


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── the birth marker ───────────────────────────────────────────────────────────────────────────────────────────────
_BIRTH: contextvars.ContextVar = contextvars.ContextVar("vsb_assurance_birth", default=None)


@contextlib.contextmanager
def birth(vsb_id: Any) -> Iterator[None]:
    """/establish's write of a new entity: the profile on_write appends inside this is the birth's."""
    tok = _BIRTH.set(str(vsb_id or ""))
    try:
        yield
    finally:
        _BIRTH.reset(tok)


# ── what the platform is ──────────────────────────────────────────────────────────────────────────────────────────
def platform_commit() -> str:
    """The commit the platform runs, read from git's own files beside the code (no process is started); said as not
    recorded where there are none (an image built without them)."""
    try:
        g = ROOT / ".git"
        if g.is_file():                                        # a linked worktree: "gitdir: <path>"
            line = g.read_text(encoding="utf-8").strip()
            g = (ROOT / line.split(":", 1)[1].strip()).resolve() if line.startswith("gitdir:") else g
        head = (g / "HEAD").read_text(encoding="utf-8").strip()
        if re.fullmatch(r"[0-9a-f]{40}", head):
            return head
        ref = head.split(":", 1)[1].strip() if head.startswith("ref:") else ""
        common = g
        if (g / "commondir").is_file():
            common = (g / (g / "commondir").read_text(encoding="utf-8").strip()).resolve()
        for base in (g, common):
            p = base / ref
            if ref and p.is_file():
                sha = p.read_text(encoding="utf-8").strip()
                if re.fullmatch(r"[0-9a-f]{40}", sha):
                    return sha
        packed = common / "packed-refs"
        if ref and packed.is_file():
            for ln in packed.read_text(encoding="utf-8").splitlines():
                parts = ln.split(" ")
                if len(parts) == 2 and parts[1] == ref and re.fullmatch(r"[0-9a-f]{40}", parts[0]):
                    return parts[0]
    except (OSError, ValueError, IndexError):
        pass
    return "not recorded: no git record beside the code"


def parent_of(entity: Any) -> Optional[str]:
    """The entity's parent: a division's born_of, else the parent the living roster recorded at its establishment."""
    if not isinstance(entity, dict):
        return None
    bo = entity.get("born_of")
    if isinstance(bo, dict) and valid_id(bo.get("parent")):
        return str(bo["parent"])
    vid = entity.get("vsb_id")
    if not valid_id(vid):
        return None
    try:
        from agentic_core.economy import living_vsbs
        rec = living_vsbs._load().get(vid)
    except Exception:                                       # noqa: BLE001 - an unread roster names no parent
        return None
    pid = rec.get("parent_vsb") if isinstance(rec, dict) else None
    return str(pid) if valid_id(pid) else None


def build_entry(entity: Dict[str, Any], written: str) -> Dict[str, Any]:
    """One profile entry for this entity now (V07's fields and the reserved key filled here)."""
    return {"profile_version": PROFILE_VERSION, "vsb_id": str(entity.get("vsb_id")), "written": written, "at": _now(),
            "controls_inherited": [{"control": c, "file": f} for c, f in CONTROLS_INHERITED],
            "platform_commit": platform_commit(),
            "inherited_evidence_class_cap": INHERITED_EVIDENCE_CLASS_CAP,
            "not_inherited": list(NOT_INHERITED),
            "entity_review_gates": ENTITY_REVIEW_GATES,
            "entity_release": ENTITY_RELEASE,
            "parent_vsb": parent_of(entity),
            "mcp_profile": mcp_default(entity, parent_of(entity)),
            "design_tokens": design_profile(entity),
            "capability_profile": capability_default(entity),
            **({"migration_profile": migration_profile_of(entity)} if migration_profile_of(entity) else {})}


#  BM-10 (W3111, P16.13; merged round G38) - THE ONE KEY migration_profile: only an entity born (or made restricted) by
#  Established Business Genesis carries it, built from its own record's `established` block {mandate_id, mode,
#  target_kind, restricted, born_at}; an entity of the new-business journey never carries the key, so its profile is
#  what it was. A child of a parent with subsidiaries gets its own (naming its own mandate), never the parent's.
MIGRATION_PROFILE_KEYS = ("mandate_id", "mode", "target_kind", "restricted", "born_at")


def migration_profile_of(entity: Any) -> Optional[Dict[str, Any]]:
    est = entity.get("established") if isinstance(entity, dict) else None
    if not isinstance(est, dict) or entity.get("customer_business") is not True:
        return None
    return {"profile_version": 1, **{k: est.get(k) for k in MIGRATION_PROFILE_KEYS},
            #  G60 (FU-2814): a person's activation, once made, is carried here (an entity not activated has no key)
            **({"activated": dict(est["activated"])} if isinstance(est.get("activated"), dict) else {}),
            "outward_acts": "refused while restricted (agentic_core/api/vsb.py RESTRICTED_SAID)",
            "mcp_outbound": "none: the entity's MCP profile holds no outbound row, and a restricted entity's call is "
                            "refused at the perimeter"}


def capability_default(entity: Any) -> Dict[str, Any]:
    """OS-02b (W3007, P15.10; merged round G29) - the reserved key capability_profile: the entity inherits the
    platform's incumbents BY REFERENCE (the register's incumbents digest at birth), licence-scoped, with no lead, search,
    promotion, retirement or credential of its own (agentic_core/capability_scope.py). A child gets a fresh default
    naming its parent: nothing of the parent's profile is copied. Never rewritten: the digest in force at each run is
    on the run's own record (capability_digest)."""
    from agentic_core import capability_scope as _cs
    return _cs.profile_default(parent_of(entity))


def design_profile(entity: Any) -> Dict[str, Any]:
    """D09 (W2411, merged round G14; P11.19) - the reserved key design_tokens: the token version the entity draws from
    and its accent as decided (its own where it clears its floors, else the platform's). The accent itself is the
    owner's field on the entity record (design.accent); this key only records what was in force, entry by entry."""
    from agentic_core import design_tokens as _dt
    d = entity.get("design") if isinstance(entity, dict) else None
    decided = _dt.accent_check(d.get("accent") if isinstance(d, dict) else None)
    return {"version": _dt.version(), "source": "docs/DESIGN_TOKENS.json",
            "accent": {s: {"accent": v["accent"], "own": bool(v["own"])} for s, v in sorted(decided.items())}}


def check_entry(e: Any) -> None:
    """An entry is V07's keys and reserved keys only, claims no class above E3 and no release."""
    if not isinstance(e, dict):
        raise Refused("a profile entry is not an object")
    extra = sorted(set(e) - set(V07_KEYS) - set(RESERVED_KEYS))
    if extra:
        raise Refused(f"a profile entry carries keys that are neither V07's nor reserved: {', '.join(extra)}")
    if e.get("entity_release") != ENTITY_RELEASE or e.get("inherited_evidence_class_cap") != \
            INHERITED_EVIDENCE_CLASS_CAP:
        raise Refused("a profile entry claims a release or an evidence class above E3")
    text = json.dumps(e, sort_keys=True)
    if re.search(r"\bE[4-7]\b", text):
        raise Refused("a profile entry names an evidence class above E3")


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _folder() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("vsb_assurance"))         # STORE: one file per entity, named by its id


def _path(vsb_id: str) -> pathlib.Path:
    if not valid_id(vsb_id):                                # an id is checked before any path is built
        raise Refused("not an entity id")
    return _folder() / f"{vsb_id}.json"


def _read(vsb_id: str) -> Dict[str, Any]:
    """The entity's assurance file read whole (StoreUnavailable when it cannot be); a new one when there is none."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    p = _path(vsb_id)
    doc = read_json_strict(p, lambda: {"vsb_id": vsb_id, "profiles": [], "evidence": []}, expect=dict)
    if doc.get("vsb_id") != vsb_id or not isinstance(doc.get("profiles"), list) or \
            not isinstance(doc.get("evidence"), list):
        raise StoreUnavailable(p, "not an assurance file of this entity")
    return doc


def history(vsb_id: str) -> List[Dict[str, Any]]:
    return list(_read(vsb_id)["profiles"])


def evidence(vsb_id: str) -> List[Dict[str, Any]]:
    return list(_read(vsb_id)["evidence"])


def _write(vsb_id: str, change) -> Dict[str, Any]:
    """Read whole, change by appending only, write atomically, under the file's lock."""
    from agentic_core.config import atomic_write_json, store_lock
    p = _path(vsb_id)
    with store_lock(p):
        doc = _read(vsb_id)
        before = (len(doc["profiles"]), len(doc["evidence"]), json.dumps(doc, sort_keys=True))
        out = change(doc)
        #  APPEND-ONLY, checked: what was there is still there, in its place, unchanged
        n_p, n_e, _ = before
        old = json.loads(before[2])
        if doc["profiles"][:n_p] != old["profiles"] or doc["evidence"][:n_e] != old["evidence"]:
            raise Refused("an assurance file is appended to, never rewritten")
        if len(doc["profiles"]) != n_p or len(doc["evidence"]) != n_e:
            atomic_write_json(p, doc)
        return out


def on_write(entity: Any) -> Dict[str, Any]:
    """Called by vsb._save_vsb after an entity record is written: append the profile when the entity has none, or an
    entry carrying mcp_profile when its newest has none (S11). NEVER RAISES: an entity saved is not lost to a profile
    not appended; it is then computed on read and appended on the next write, and the answer says why."""
    vid = entity.get("vsb_id") if isinstance(entity, dict) else None
    if not valid_id(vid):
        return {"appended": False, "why": "not an entity id this store keys"}
    born = _BIRTH.get() == vid

    def change(doc: Dict[str, Any]) -> Dict[str, Any]:
        if not doc["profiles"]:
            e = build_entry(entity, ("at birth: Established Business Genesis (/established)"
                                     if born and migration_profile_of(entity) else "at birth: /establish") if born else
                            "on its first write after V07 (born earlier, or by a door other than /establish)")
            check_entry(e)
            doc["profiles"].append(e)
            if born:
                doc["evidence"].append({"kind": "establishment", "class": "E3", "of": vid, "at": e["at"],
                                        "by_account": entity.get("owner_account_id") or None,
                                        "what": ("the entity's own establishment: the /establish run and the record "
                                                 "it stored (an executed observation)"),
                                        "established_through": entity.get("established_through")})
            return {"appended": True, "written": e["written"]}
        last = doc["profiles"][-1]
        if isinstance(last, dict) and "mcp_profile" not in last:
            e = {**copy.deepcopy(last), "written": "on its next write: the mcp_profile key added (MCP-A03, S11)",
                 "at": _now(), "mcp_profile": mcp_default(entity, parent_of(entity)),
                 "design_tokens": design_profile(entity)}
            if "capability_profile" not in last:             # OS-02b (W3007): the same entry carries its default
                e["capability_profile"] = capability_default(entity)
            check_entry(e)
            doc["profiles"].append(e)
            return {"appended": True, "written": e["written"]}
        #  OS-02b (W3007, P15.10; G29): a profile written before the key has it appended on the next write, once; the
        #  key is never rewritten after (the incumbents digest it records is the one in force when it was added)
        if isinstance(last, dict) and "capability_profile" not in last:
            e = {**copy.deepcopy(last), "written": "on its next write: the capability_profile key added (OS-02b)",
                 "at": _now(), "capability_profile": capability_default(entity)}
            check_entry(e)
            doc["profiles"].append(e)
            return {"appended": True, "written": e["written"]}
        #  BM-10 (W3111, G38): an existing business made a restricted customer business by Established Business
        #  Genesis has the key appended on its next write, once (never rewritten: a change is a new entry)
        mig = migration_profile_of(entity)
        if isinstance(last, dict) and mig and last.get("migration_profile") != mig:
            e = {**copy.deepcopy(last), "written": "on its next write: the migration_profile key added (BM-10)",
                 "at": _now(), "migration_profile": mig}
            check_entry(e)
            doc["profiles"].append(e)
            return {"appended": True, "written": e["written"]}
        #  D09 (W2411, G14): the tokens or the accent in force changed (or the entry predates the key): a new entry
        design = design_profile(entity)
        if isinstance(last, dict) and last.get("design_tokens") != design:
            e = {**copy.deepcopy(last), "written": ("on its next write: the design_tokens key " +
                                                    ("changed" if "design_tokens" in last else "added") + " (D09)"),
                 "at": _now(), "design_tokens": design}
            check_entry(e)
            doc["profiles"].append(e)
            return {"appended": True, "written": e["written"]}
        return {"appended": False, "why": "the profile is current"}
    #  G130 (P18.18; FU-3232) - the entity's own IVVA files its checks on a change only while the entity's switch, set
    #  by its owner in person, is on (agentic_core/ivva/entity_ivva.py on_change: off by default, never raises)
    from agentic_core.ivva import entity_ivva as _e130
    _e130.on_change(entity)
    try:
        return _write(vid, change)
    except Exception as exc:                                # noqa: BLE001 - see the docstring
        return {"appended": False, "why": f"not appended ({type(exc).__name__}): computed on read until the next write"}


def current(entity: Dict[str, Any]) -> Dict[str, Any]:
    """The entity's profile now: its newest entry (mcp_profile read as the default where it has none), or, for an
    entity with no entry, the profile computed at this read. Raises StoreUnavailable for a file not read whole."""
    vid = entity.get("vsb_id")
    hist = history(vid) if valid_id(vid) else []
    if not hist:
        e = build_entry(entity, "computed at this read: appended on the entity's next write")
        return {**e, "computed_on_read": True}
    e = copy.deepcopy(hist[-1])
    if "mcp_profile" not in e:
        e["mcp_profile"] = mcp_default(entity, parent_of(entity), life_state(entity))
        e["mcp_profile_defaulted"] = "read as the default: the key is appended on the entity's next write"
    elif isinstance(e["mcp_profile"], dict) and "protocol" not in e["mcp_profile"]:     # W3332 (G42)
        e["mcp_profile"] = {**e["mcp_profile"], "protocol": protocol_default(entity, parent_of(entity),
                                                                             life_state(entity))}
        e["protocol_defaulted"] = "read as the default: the fields are appended by the genome migration (AP-33)"
    if "capability_profile" not in e:                            # OS-02b (W3007, G29)
        e["capability_profile"] = capability_default(entity)
        e["capability_profile_defaulted"] = "read as the default: the key is appended on the entity's next write"
    if "design_tokens" not in e:                                 # D09 (W2411, G14)
        e["design_tokens"] = design_profile(entity)
        e["design_tokens_computed"] = "computed at this read: the key is appended on the entity's next write"
    return e


def mcp_profile(entity: Dict[str, Any]) -> Dict[str, Any]:
    return current(entity)["mcp_profile"]


def capability_profile(entity: Dict[str, Any]) -> Dict[str, Any]:
    return current(entity)["capability_profile"]


def append_evidence(vsb_id: str, entry: Dict[str, Any], by_account: Optional[str] = None) -> Dict[str, Any]:
    """The entity's own check, appended. Refused (Refused): a class outside E0-E3; a kind the entity cannot inherit;
    an entry naming another entity (its parent among them) or carrying a document; an entry already in the parent's
    evidence (a copy). Returns the entry as kept."""
    if not valid_id(vsb_id):
        raise Refused("not an entity id")
    if not isinstance(entry, dict):
        raise Refused("an evidence entry is an object")
    kind = str(entry.get("kind") or "")
    if kind in NOT_INHERITED_KINDS or kind not in EVIDENCE_KINDS or kind == "establishment":
        raise Refused(f"an evidence entry of this kind is not the entity's own: {kind or 'no kind'}")
    if entry.get("class") not in EVIDENCE_CLASSES:
        raise Refused("an entity's own evidence is E0-E3 only")
    if str(entry.get("of") or vsb_id) != vsb_id or any(k in entry for k in ("from_vsb", "document", "documents",
                                                                              "issuer", "expires")):
        raise Refused("an evidence entry names another entity or carries a document")
    kept = {"kind": kind, "class": entry["class"], "of": vsb_id, "at": _now(),
            "by_account": by_account or None, "what": str(entry.get("what") or "")[:500]}

    def change(doc: Dict[str, Any]) -> Dict[str, Any]:
        parent = None
        for p in reversed(doc["profiles"]):
            if isinstance(p, dict):
                parent = p.get("parent_vsb")
                break
        if valid_id(parent):
            same = {(x.get("kind"), x.get("class"), x.get("what")) for x in evidence(parent) if isinstance(x, dict)}
            if (kept["kind"], kept["class"], kept["what"]) in same:
                raise Refused("an entry of the parent's evidence is not copied to its child")
        doc["evidence"].append(kept)
        return kept
    return _write(vsb_id, change)


# ── what a reader is given ────────────────────────────────────────────────────────────────────────────────────────
def _review_gates_by_reference(entity: Dict[str, Any]) -> Dict[str, Any]:
    rg = entity.get("review_gates") if isinstance(entity.get("review_gates"), dict) else {}
    dec = rg.get("decisions") if isinstance(rg.get("decisions"), dict) else {}
    hist = rg.get("decision_history") if isinstance(rg.get("decision_history"), dict) else {}
    return {"stages": [str(s) for s in (rg.get("stages") or []) if isinstance(s, str)],
            "decisions": [{"stage": str(k), "decision": (v or {}).get("decision") if isinstance(v, dict) else None,
                           "dcs_hash": (v or {}).get("dcs_hash") if isinstance(v, dict) else None}
                          for k, v in sorted(dec.items())],
            #  FU-2581 (W1798, G14): every decision on each stage, oldest first, by reference (who decided and when)
            "every_decision": [{"stage": str(k), "decision": x.get("decision"), "decided_by": x.get("decided_by"),
                                "at": x.get("at"), "seal": x.get("seal")}
                               for k, xs in sorted(hist.items()) if isinstance(xs, list)
                               for x in xs if isinstance(x, dict)],
            "basis": ("the entity's OWN review-gate decisions, read from its record at this read by reference (never "
                      "copied); the platform's review-gate decisions are not the entity's")}


def view(entity: Dict[str, Any]) -> Dict[str, Any]:
    """What the entity's own record route answers under `assurance` (after its owner check)."""
    vid = entity.get("vsb_id")
    try:
        prof = current(entity)
        ev = evidence(vid) if valid_id(vid) else []
        n = len(history(vid)) if valid_id(vid) else 0
    except Exception as exc:                                # noqa: BLE001 - said, never guessed
        return {"state": "not read", "why": f"the entity's assurance file could not be read whole "
                                            f"({type(exc).__name__})"}
    return {"state": "read", "profile": prof, "history_entries": n, "evidence": ev,
            "entity_review_gates": _review_gates_by_reference(entity),
            "platform_sign_offs": ("none shown: the platform's sign-offs, releases, calibrations and outside "
                                   "documents are the platform's, never an entity's (P13.11)"),
            "basis": ("the entity inherits the platform's controls (named by file) and no certification; its "
                      "evidence here is its own, E0-E3")}


def profile_file(entity: Dict[str, Any]) -> str:
    """ASSURANCE_PROFILE.json in the entity's repository (P13.12 ACCEPT 4): the profile and the entity's own evidence;
    no platform document. Never raises: a file not read whole is said in the file."""
    try:
        doc: Dict[str, Any] = {"profile": current(entity),
                               "evidence": evidence(entity["vsb_id"]) if valid_id(entity.get("vsb_id")) else []}
    except Exception as exc:                                # noqa: BLE001
        doc = {"profile": None, "why": f"the entity's assurance file could not be read whole ({type(exc).__name__})"}
    for e in doc.get("evidence") or []:
        if isinstance(e, dict):
            e.pop("by_account", None)                       # the repository names no account
    doc["platform_documents"] = "none: an entity's repository carries no platform document (P13.12)"
    return json.dumps(doc, indent=2, sort_keys=True) + "\n"


# ── erasure ───────────────────────────────────────────────────────────────────────────────────────────────────────
def erase_person(account_id: Any) -> int:
    """The erasure's step (the hook table's row HOOKS["vsb_assurance"], run by agentic_core.retention.erase): every
    evidence entry made by this account keeps its place, its by_account replaced by "an erased account". Each file is read whole first (StoreUnavailable
    stops the erasure, said by the caller). No entity, profile or entry is removed. Returns entries changed."""
    from agentic_core.config import atomic_write_json, store_lock
    if not isinstance(account_id, str) or not account_id:
        return 0
    n = 0
    folder = _folder()
    if not folder.is_dir():
        return 0
    for p in sorted(folder.glob("vsb-*.json")):
        vid = p.stem
        if not valid_id(vid):
            continue
        with store_lock(p):
            doc = _read(vid)
            hit = 0
            for e in doc["evidence"]:
                if isinstance(e, dict) and e.get("by_account") == account_id:
                    e["by_account"] = ERASED
                    hit += 1
            if hit:
                atomic_write_json(p, doc)
                n += hit
    return n


# ── FU-2580 (merged round G59; P9.14, P13.12, P14.4) - clone, succession and closure carry the profile ──────────────
#  The platform has no clone, succession or closure path yet (only /establish, a division's born_of and the repository
#  zip). carry() is the one call such a path makes when it is built, and agentic_core/org/genesis_hook.py
#  lineage_writers() is the census that holds it: any function named for a clone, a succession or a closure that writes
#  the entity store (vsb._save_vsb) without calling carry() turns integration_tests/test_g59_ops_org.py red.
#    clone or succession: the NEW entity's history gets an entry naming its parent (parent_vsb), its mcp_profile the
#      default (no grant, no admitted row, no delegation), its capability_profile a fresh default naming the parent; NO
#      evidence, document, grant or profile entry of the parent's is copied, so a successor never claims its
#      predecessor's certification;
#    closure: the ENDING entity's own history is appended an entry that says it closed (never rewritten, never deleted:
#      no entity is deleted), its evidence kept as it is.
LINEAGE_KINDS = ("clone", "succession", "closure")


def carry(kind: str, entity: Dict[str, Any], parent: Optional[str] = None) -> Dict[str, Any]:
    """The profile carried by a clone, a succession (the new entity, naming its parent) or a closure (the ending entity
    itself), appended only. Refused (Refused) for another kind, an id this store does not key, or a clone or a
    succession with no parent."""
    if kind not in LINEAGE_KINDS:
        raise Refused(f"carry() is for {', '.join(LINEAGE_KINDS)} only")
    vid = entity.get("vsb_id") if isinstance(entity, dict) else None
    if not valid_id(vid):
        raise Refused("not an entity id this store keys")
    if kind != "closure" and not valid_id(parent):
        raise Refused(f"a {kind} names the entity it came from")
    if kind != "closure" and parent == vid:
        raise Refused(f"a {kind} is a new entity, not its parent")

    def change(doc: Dict[str, Any]) -> Dict[str, Any]:
        if kind == "closure":
            last = doc["profiles"][-1] if doc["profiles"] else build_entry(entity, "computed at closure")
            e = {**copy.deepcopy(last), "written": "at closure: the entity ended; its history and evidence are kept",
                 "at": _now()}
            mp = e.get("mcp_profile") if isinstance(e.get("mcp_profile"), dict) else mcp_default(entity)
            e["mcp_profile"] = {**mp, "protocol": {**(mp.get("protocol") or protocol_default(entity)),
                                                   "state": "retired"}}      # W3332 (G42): retirement keeps the record
        else:
            e = build_entry(entity, f"at {kind}: a new entity from {parent}; nothing of its parent's is copied")
            e["parent_vsb"] = parent
            e["mcp_profile"] = mcp_default(entity, parent)
        check_entry(e)
        doc["profiles"].append(e)
        return {"appended": True, "written": e["written"], "parent_vsb": e.get("parent_vsb")}
    return _write(vid, change)


# ── W3332 (AP-33, P17.32; merged round G42) - life-cycle states and the migration of existing entities ─────────────────
def append_state(entity: Any, state: str) -> Dict[str, Any]:
    """A new entry whose protocol fields carry this life-cycle state (dormant, active again on waking, retired), when
    the newest entry's differs. Appended only; the entity and its records are kept. NEVER RAISES: the life-cycle move
    already recorded is not undone by a profile not appended (said in the answer, read as before)."""
    vid = entity.get("vsb_id") if isinstance(entity, dict) else None
    if not valid_id(vid) or state not in PROTOCOL_STATES:
        return {"appended": False, "why": "not an entity id this store keys, or not a protocol state"}

    def change(doc: Dict[str, Any]) -> Dict[str, Any]:
        last = doc["profiles"][-1] if doc["profiles"] else build_entry(entity, "computed at a life-cycle move")
        mp = last.get("mcp_profile") if isinstance(last.get("mcp_profile"), dict) else mcp_default(entity)
        proto = mp.get("protocol") if isinstance(mp.get("protocol"), dict) else protocol_default(entity,
                                                                                                    parent_of(entity))
        if doc["profiles"] and proto.get("state") == state:
            return {"appended": False, "why": "the profile already says so"}
        e = {**copy.deepcopy(last), "written": f"at a life-cycle move: {state} (AP-33)", "at": _now(),
             "mcp_profile": {**mp, "protocol": {**proto, "state": state}}}
        check_entry(e)
        doc["profiles"].append(e)
        return {"appended": True, "written": e["written"]}
    try:
        return _write(vid, change)
    except Exception as exc:                                # noqa: BLE001 - see the docstring
        return {"appended": False, "why": f"not appended ({type(exc).__name__})"}


def _entity_record(vid: str) -> Dict[str, Any]:
    try:
        from agentic_core.mcp import grants
        rec = grants._entity(vid)
    except Exception:                                       # noqa: BLE001 - a record not read: its id alone
        rec = None
    return rec if isinstance(rec, dict) else {"vsb_id": vid}


def genome_migration(apply: bool = False) -> Dict[str, Any]:
    """Existing entities given the protocol fields: every assurance file whose newest entry's mcp_profile has none.
    A DRY RUN unless apply: it names the entities it would append to and writes nothing. Applied, one entry each,
    appended under the file's lock; run again it changes nothing (idempotent). A file not read whole is named, never
    guessed. Ids and counts only."""
    folder = _folder()
    out: Dict[str, Any] = {"dry_run": not apply, "would_append" if not apply else "appended": [], "current": 0,
                           "unreadable": []}
    key = "would_append" if not apply else "appended"
    for p in sorted(folder.glob("vsb-*.json")) if folder.is_dir() else []:
        vid = p.stem
        if not valid_id(vid):
            continue
        try:
            hist = history(vid)
        except Exception:                                   # noqa: BLE001 - named, never guessed
            out["unreadable"].append(vid)
            continue
        last = hist[-1] if hist else None
        mp = last.get("mcp_profile") if isinstance(last, dict) else None
        if not isinstance(last, dict) or (isinstance(mp, dict) and isinstance(mp.get("protocol"), dict)):
            out["current"] += 1
            continue
        if not apply:
            out[key].append(vid)
            continue
        ent = _entity_record(vid)

        def change(doc: Dict[str, Any]) -> Dict[str, Any]:
            cur = doc["profiles"][-1]
            m = cur.get("mcp_profile")
            if isinstance(m, dict) and isinstance(m.get("protocol"), dict):
                return {"appended": False}
            #  G42 review 2: an entry older than the mcp_profile key gets the key and its fields here, as the dry run
            #  said (mcp_default already carries the fields, so testing them first skipped it); the state is the
            #  entity's life cycle now, not "active" for a dormant or retired one
            m = {k: v for k, v in m.items() if k != "protocol"} if isinstance(m, dict) else mcp_default(ent)
            e = {**copy.deepcopy(cur), "written": "by the genome migration: the protocol fields added (AP-33)",
                 "at": _now(), "mcp_profile": {**m, "protocol": protocol_default(ent, cur.get("parent_vsb"),
                                                                                 life_state(ent, load=True))}}
            check_entry(e)
            doc["profiles"].append(e)
            return {"appended": True}
        try:
            if _write(vid, change).get("appended"):
                out[key].append(vid)
        except Exception:                                   # noqa: BLE001
            out["unreadable"].append(vid)
    return out
