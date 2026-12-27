"""
VSB (Virtual Sovereign Business) — Full Spawn Pipeline

This is the flagship feature of Workstation IDBO. It takes a user's challenge
description and spawns a complete Virtual Sovereign Business entity through
the full intelligence pipeline:

  Challenge
    → Six Cognitive Engines (a fixed-response frame today, not analysis; three further meta engines
      are PLANNED under the delivery plan's P3.13 and do not run)
    → MJM Orchestrator (meta-judgement: assess, validate, specify)
    → GaaS Constitutional Gate (alignment check)
    → Genomic Registry (encode VSB DNA into epigenetic memory)
    → Agent Swarm Configuration (CEO → C-Suite → CoE)
    → Digital Twin (validate the solution model)
    → VSB Entity persisted + dashboard accessible

  POST /api/v1/vsb/spawn         — RETIRED behind SPAWN_ROUTE_RETIRED (Owner ruling 2026-10-13): answers 410
  GET  /api/v1/vsb               — list all spawned VSBs
  GET  /api/v1/vsb/{vsb_id}      — get VSB state and vitals
  POST /api/v1/vsb/{vsb_id}/evolve — trigger evolution cycle
  GET  /api/v1/vsb/{vsb_id}/genome — get VSB genome from epigenetic registry
"""
from __future__ import annotations

import functools
import json
import time
import uuid
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path

from fastapi import APIRouter, Depends, HTTPException, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from agentic_core.api._ai_provenance import reply_evidence as _reply_evidence   # W698: the level travels with the record
from fastapi.responses import StreamingResponse, HTMLResponse
from pydantic import BaseModel

from agentic_core.ai.gateway import gateway
from agentic_core.ai.forecast_rule import NO_FIGURES     # G165 (FU-3443)
from agentic_core.vbs.quality import gate_word
from agentic_core.auth.core import get_current_user
from agentic_core.organism.biobus import biobus
from agentic_core.cognitive.cascade_v16 import UltimateCognitiveCascade
from agentic_core.mjm.mjm import MJMOrchestratorV4
from agentic_core.genetic_immune.genomic_registry import GenomicRegistry
router = APIRouter(prefix="/api/v1/vsb", tags=["vsb"])

_cascade = UltimateCognitiveCascade()
_mjm = MJMOrchestratorV4()
_genome_registry = GenomicRegistry()

# GaaS needs YAML genome/legal files — wrap gracefully
_gaas = None
try:
    from agentic_core.governance.gaas.gaas_validator import GaaSValidatorV4
    import os
    _genome_yaml = os.getenv("GAAS_GENOME_PATH", "")
    _legal_yaml = os.getenv("GAAS_LEGAL_PATH", "")
    if _genome_yaml and _legal_yaml and os.path.exists(_genome_yaml) and os.path.exists(_legal_yaml):
        _gaas = GaaSValidatorV4(_genome_yaml, _legal_yaml)
except Exception:
    pass

_VSB_STORE = data_path("vsb_entities")
_VSB_STORE.mkdir(parents=True, exist_ok=True)

_CONCEPT_TO_COMMERCIALISE_STAGES = [
    ("intake",       "Challenge Intake",         "CEO receives and decomposes the challenge"),
    ("research",     "Research & Discovery",      "Research CoE synthesises domain knowledge and evidence"),
    ("design",       "Solution Design",           "Design CoE architects the optimal solution"),
    ("build",        "Build & Development",       "Engineering CoE develops the solution via Factory"),
    ("validate",     "Digital Twin Validation",   "Science CoE validates solution in digital twin simulation"),
    ("commercialise","Commercialisation",          "Commercial CoE creates marketplace listing and launch plan"),
    ("genome",       "Genome Encoding",           "VSB constitution encoded in epigenetic registry"),
    ("launch",       "VSB Entity Launch",         "VSB entity created and operational"),
]


#  BM-10 (W3111, merged round G38; P16.13) - ESTABLISHED BUSINESS GENESIS ON THE REAL EIGHT STAGES. The BMAF pathway's
#  stages of an established business, each mapped onto one of the eight stages above or onto "after launch" (the
#  entity's existing operating state). No stage is invented: commercialise and genome have no counterpart for a business
#  that already trades and already has its own constitution, so they are recorded NOT APPLICABLE, never marked done.
#  api/genesis.py's established pathway writes one record per stage from this table (and the new-business journey is
#  untouched by it).
ESTABLISHED_STAGES = (
    ("identity", "intake"), ("authority", "intake"), ("discovery", "intake"),
    ("digital shadow", "research"), ("appraisal", "research"),
    ("blueprint", "design"),
    ("restricted entity", "build"), ("extraction", "build"), ("staging", "build"), ("transformation", "build"),
    ("assimilation", "validate"), ("verification", "validate"), ("rehearsal", "validate"),
    ("activation", "launch"),
    ("stabilisation", "after launch"), ("continual transformation", "after launch"),
)
AFTER_LAUNCH = "after launch"
NOT_APPLICABLE_ESTABLISHED = "not applicable: an established business"
ESTABLISHED_NOT_APPLICABLE = ("commercialise", "genome")

#  BM-10 (W3111, P16.13 clause 2) - THE RESTRICTED FLAG. A customer business born by Established Business Genesis is
#  restricted (its record's restricted: true) until its activation: every OUTWARD act (a delivery or ship, a listing put
#  before others, a payment or pay run, an outbound MCP call) and every CASCADE action (a cascade, an orchestration, an
#  evolution, the chief's instruction, tending) is refused with this sentence, after the caller's own owner check (so
#  another person meets the unknown id first). A proposal is still recorded: only acting on it is refused.
RESTRICTED_SAID = ("refused: this business is a restricted customer business (born by Established Business Genesis): "
                   "no outward act and no cascade action until a person's activation; proposals are still recorded")
RESTRICTED_ACTS = ("repo", "website", "web app", "phone app", "board pack", "ship", "repo cascade", "evolve",
                   "evolution apply", "swarm run", "cascade", "contract delivery", "orchestrate", "chief instruction",
                   "tending", "marketplace listing", "pay run", "payment", "invoice", "mcp outbound")


def is_restricted(vsb: "object") -> bool:
    """Whether an entity (its record, or its id read now) is restricted. An id that names no readable record is not."""
    import re as _re3111
    if isinstance(vsb, str):
        try:
            vsb = _load_vsb(vsb) if _re3111.fullmatch(r"vsb-[0-9a-f]{10}", vsb) else None
        except (OSError, ValueError):
            vsb = None
    return isinstance(vsb, dict) and vsb.get("restricted") is True


def refuse_restricted(vsb: "object", act: str) -> None:
    """409 when the entity is restricted (RESTRICTED_SAID), naming the act; called after the caller's owner check."""
    if is_restricted(vsb):
        raise HTTPException(status_code=409, detail={"error": RESTRICTED_SAID, "act": act, "restricted": True})


def _vsb_path(vsb_id: str) -> Path:
    return _VSB_STORE / f"{vsb_id}.json"


#  merged round G58 (FU-2582) - EVERY READ-MODIFY-WRITE OF AN ENTITY RECORD IS SERIALISED. _save_vsb wrote the record
#  whole with no lock, so two writers of one entity (two requests, or a request and the heartbeat) that had each read
#  it lost one change: the later write replaced the earlier one's. Now the write holds the entity file's store_lock
#  across a read of the file as it is on disk and the write, and writes the THREE-WAY MERGE: every top-level field the
#  writer changed since it read the record (_load_vsb remembers what it read) over the record as it is now, so a
#  change another writer made meanwhile to another field is kept. A writer that did not read through _load_vsb (a new
#  entity) writes its record whole, as before. G82 (FU-2930): a field both writers changed is merged at every depth, or the
#  later writer is refused (see _merged). The writer's own record is brought up to what was written.
_READ_AS: "collections.OrderedDict[int, tuple]" = __import__("collections").OrderedDict()
_READ_AS_MOST = 512
_READ_AS_LOCK = __import__("threading").Lock()


def _remember(obj: dict) -> None:
    import copy
    with _READ_AS_LOCK:
        _READ_AS[id(obj)] = (obj, copy.deepcopy(obj))
        _READ_AS.move_to_end(id(obj))
        while len(_READ_AS) > _READ_AS_MOST:
            _READ_AS.popitem(last=False)


def _read_as(obj: dict):
    with _READ_AS_LOCK:
        held = _READ_AS.get(id(obj))
    return held[1] if held is not None and held[0] is obj else None


def _load_vsb(vsb_id: str) -> dict | None:
    p = _vsb_path(vsb_id)
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    if isinstance(d, dict):
        _remember(d)                                 # G58 (FU-2582) - what this writer read, for the merge
    return d


#  G82 (FU-2930) - THE MERGE REACHES INTO NESTED MAPS AND LISTS. Two writers that each read the record and changed the
#  SAME top-level field (two keys of one map, two rows of one list) lost the earlier change: the later writer's whole
#  field went over it. Now, where both changed a field since the later writer read it:
#    a map     is merged key by key, at every depth;
#    a list    is merged by its rows: each row by its own id where every row has one, else by what each writer added and
#              took out, the earlier writer's order kept and the later one's additions after it;
#    a plain value (a word, a number, a time) is the later writer's, as an ordinary later write of it always is;
#    anything that cannot be merged without guessing (one writer removed or replaced the whole of what the other
#    changed; both rewrote every row of a list; a list only put in another order) REFUSES THE LATER WRITE (409,
#    CHANGED_MEANWHILE): nothing is written, and what the earlier writer wrote stands.
CHANGED_MEANWHILE = ("This entity was changed by another writer while this change was being made, and the two could not be "
                     "put together ({where}), so this one was not saved and nothing was written. Read the entity again "
                     "and make the change again.")
_ABSENT = object()


class WriteConflict(HTTPException):
    """G82 (FU-2930) - the later of two writers of one part of an entity record, refused with nothing written."""

    def __init__(self, where: str):
        super().__init__(status_code=409, detail=CHANGED_MEANWHILE.format(where=where))


def _as_written(x):
    """A value as the store holds it (a tuple a list, a key a word), so what was written compares with what is read."""
    try:
        return json.loads(json.dumps(x))
    except (TypeError, ValueError):
        return x


def _same(a, b) -> bool:
    if a is _ABSENT or b is _ABSENT:
        return a is b
    return a == b or _as_written(a) == _as_written(b)


def _row_key(*lists) -> "str | None":
    """The field that names every row of all these lists, once in each, or None."""
    rows = [r for x in lists for r in x]
    if not rows or not all(isinstance(r, dict) for r in rows):
        return None
    for k in sorted(set.intersection(*[set(r) for r in rows]), key=lambda k: (k != "id", str(k))):
        if (k in ("id", "key") or str(k).endswith("_id")) and all(isinstance(r[k], (str, int)) for r in rows) \
                and all(len({r[k] for r in x}) == len(x) for x in lists):
            return k
    return None


def _merged_list(base: list, mine: list, disk: list, where: str) -> list:
    k = _row_key(base, mine, disk)
    if k is not None:
        b, m, d = ({r[k]: r for r in x} for x in (base, mine, disk))
        got = _merged(b, m, d, where)
        order = [r[k] for r in disk] + [r[k] for r in mine if r[k] not in d]
        return [got[i] for i in order if i in got]
    from collections import Counter

    def sig(r) -> str:
        return json.dumps(r, sort_keys=True, default=str)
    b, m, d = (Counter(sig(r) for r in x) for x in (base, mine, disk))
    gone, added = b - m, m - b
    if not gone and not added:                               # the later writer only put the rows in another order
        raise WriteConflict(where)
    if base and not (b & m) and not (b & d):                 # both rewrote every row
        raise WriteConflict(where)
    out = []
    for r in disk:
        if gone[sig(r)] > 0:
            gone[sig(r)] -= 1
        else:
            out.append(r)
    for r in mine:
        if added[sig(r)] > 0:
            added[sig(r)] -= 1
            out.append(r)
    return out


def _merged(base: dict, mine: dict, disk: dict, where: str = "") -> dict:
    """G58 (FU-2582) - the record on disk with every field this writer changed since BASE (set or removed); G82
    (FU-2930): a field both writers changed merged at every depth, or WriteConflict (see above)."""
    out = dict(disk)
    for k in [*mine, *(x for x in base if x not in mine)]:
        b, m, d = base.get(k, _ABSENT), mine.get(k, _ABSENT), disk.get(k, _ABSENT)
        if _same(m, b):
            continue                                         # not changed here: what is on disk stands
        at = f"{where}.{k}" if where else str(k)
        if _same(d, b) or _same(d, m):                       # the earlier writer did not touch it (or wrote the same)
            pass
        elif isinstance(m, dict) and isinstance(d, dict):
            out[k] = _merged(b if isinstance(b, dict) else {}, m, d, at)
            continue
        elif isinstance(m, (list, tuple)) and isinstance(d, list):
            out[k] = _merged_list(list(b) if isinstance(b, (list, tuple)) else [], list(m), d, at)
            continue
        elif any(isinstance(x, (dict, list, tuple)) for x in (m, d)):
            raise WriteConflict(at)
        if m is _ABSENT:
            out.pop(k, None)
        else:
            out[k] = m
    return out


def _save_vsb(vsb: dict, path: "Path | None" = None) -> None:
    """The one writer of the entity store. PATH: where a record kept by its entity_id lives (api/synthesis_studio.py,
    G82, FU-2927); else the entity's own file."""
    from agentic_core.auth.core import reviewer_mark       # W1672 - a reviewer's entity is marked as a reviewer's
    #  W2703 (F07) - the record is bound to its owner's account id before it is written (auth/owner_ids.py: bind)
    from agentic_core.auth import owner_ids as _oi2703
    from agentic_core.config import store_lock as _lock2582
    caller, path = vsb, path or _vsb_path(vsb["vsb_id"])
    base = _read_as(caller)
    vsb = _oi2703.bind(vsb, _oi2703.existing_record(path))
    with _lock2582(path):                                    # G58 (FU-2582) - the read and the write, one lock
        if base is not None and path.exists():
            try:
                disk = json.loads(path.read_text())
            except (OSError, ValueError):
                disk = None
            if isinstance(disk, dict):
                vsb = _merged(base, vsb, disk)
        atomic_write_json(path, reviewer_mark(vsb))
    if vsb is not caller:                                    # the writer's record brought up to what was written
        caller.clear()
        caller.update(vsb)
        vsb = caller
    _remember(caller)
    #  V07 (W2810, P13.11; W2903 S11) - THE ONE ENTITY PROFILE, appended once the record is written: at birth when
    #  /establish marks the write, else on the first write that finds none (agentic_core/assurance/entity.py). It
    #  never raises: a profile not appended is computed on read and appended on the next write
    from agentic_core.assurance import entity as _ae2810
    _ae2810.on_write(vsb)


# ── §13 — VSB IDBO Entity Repository generator (increment 1) ──────────────────
# Scaffolds a coherent, version-controlled repo for an established VSB from its REAL entity data, on the
# native fabric, in-house — quality-gated (§10) + compliance-screened (§11) + document-controlled (§6).
# HONEST: docs/config are real, generated from the entity; web/webapp/mobile are clearly-labelled
# scaffolds for later increments — never fabricated as built/compiled/running apps.
_REPO_STORE = data_path("vsb_repos")


def _repo_slug(s: str) -> str:
    out = "".join(ch if (ch.isalnum() or ch in "-_") else "-" for ch in (s or "vsb").lower())
    return out.strip("-")[:40] or "vsb"


def _owner_written(vsb: dict) -> dict:
    """W615 (FU-486, FU-488, M1 v8 R2.6 R3.1) — the mission / vision / strategy the OWNER wrote in this entity's
    business plan, and nothing else. Three surfaces (the repo's BUSINESS_PLAN.md, the web and phone apps' plan
    tab, the Board Pack's Constitutional layer) printed the founder's problem statement under "Vision" and
    "Deliver: <problem>" under "Mission", and none read the plan the Owner edits. Establishment seeds a
    templated vision ("A self-running … VSB IDBO"), so only an OWNER-EDITED field stands as the entity's own.
    Returns {field: text}, plus `_unreadable` when the plan could not be read whole."""
    out: dict = {}
    try:
        from agentic_core.api.business_plan import _load as _bp_load615
        plan = _bp_load615(vsb.get("business_plan_scope") or vsb.get("vsb_id")) or {}
    except Exception as exc:
        return {"_unreadable": f"{type(exc).__name__}: {exc}"}
    edits = plan.get("owner_edits") or {}
    for field in ("mission", "vision", "strategy"):
        text = str(plan.get(field) or "").strip()
        if text and edits.get(field):
            out[field] = text
    return out


def _plan_objectives_md(vsb: dict) -> str:
    """W800 (FU-981, ledger v17 R2[8]) - the aims and objectives in this entity's plan record, for BUSINESS_PLAN.md.

    The repo plan had no aims or objectives while the plan record held seeded ones, so the two said different
    things about one entity. Each objective is written as recorded; one the platform seeded at establishment is
    labelled as a draft nobody has measured, because it is not an objective anyone set. A plan that cannot be read
    is said, never shown as an entity with no objectives."""
    try:
        from agentic_core.api.business_plan import _load as _bp_load800, is_seeded_draft as _seeded800
        plan = _bp_load800(vsb.get("business_plan_scope") or vsb.get("vsb_id")) or {}
    except Exception as exc:                     # noqa: BLE001 - said in the file, never read as "none"
        return (f"## Aims & Objectives\n_The entity's plan could not be read ({type(exc).__name__}), so its aims "
                f"and objectives are NOT shown here; this is not a statement that it has none._\n\n")
    aims = [str(a).strip() for a in (plan.get("aims") or []) if str(a).strip()]
    objs = [o for o in (plan.get("objectives") or []) if isinstance(o, dict)]
    lines = [f"- Aim: {a[:300]}" for a in aims]
    for o in objs:
        _kpi = str(o.get("kpi") or "").strip()
        lines.append(f"- {str(o.get('title') or 'untitled')[:200]} — "
                     + (f"KPI: {_kpi[:200]}" if _kpi else "no KPI set")
                     + f"; timeline: {o.get('timeline') or 'not set'}; owner: {o.get('owner_role') or 'not set'}"
                     + (" — SEEDED by the platform at establishment: a draft nobody has measured, not an "
                        "objective anyone set" if _seeded800(o) else ""))
    if not lines:
        lines = ["_No aims or objectives are recorded in this entity's plan._"]
    return "## Aims & Objectives\n" + "\n".join(lines) + "\n\n"


def _autonomy_phrase(vsb: dict) -> str:
    """W623 (FU-518) — the entity's operating state in words, read from its derived status, never a constant."""
    st = str(vsb.get("status") or "").strip()
    return {"operating": "operating: the organism runs its economic cycles",
            "held": "held: a review gate blocks progress",
            "held - screen failed": "held: its latest compliance screen failed, so its economy is held and nothing is shipped",
            "body pending": "body pending: sections still await the owned model",
            }.get(st, f"{st or 'status not derived'}: not yet operating on its own")


#  W1204 (FU-1880) - THE TERMS A HANDED-OVER REPOSITORY CARRIES: none yet. The Owner accepted on 2026-11-22 that,
#  until the solicitor answers (FU-1817; question 6 for a solicitor in docs/business/FORMATION_WORKPACK.md), each
#  entity repository's README says no terms have been chosen. No licence file is written and no licence is named.
_REPO_TERMS = ("## Terms\n"
               "No terms have been chosen for this repository, and no licence has been chosen for it. Until "
               "terms are chosen, nothing in it grants a licence. The terms on which a founder receives an "
               "entity repository are a question for a solicitor, not yet answered.\n")


#  W1924 (merged round G55; P6.13 clause 3) - THE ENTITY'S OUTPUTS BY KIND. Product, service and platform are output
#  kinds of an entity's repository (OUTPUTS.md), beside the documents: each kind lists the entity's own deliverables
#  of that type, read from the deliverables store by this entity's id, and a kind with none says so; nothing is
#  composed here. A store that cannot be read is said, never shown as an entity with no outputs.
OUTPUT_KINDS = ("product", "service", "platform")


def _outputs_md(vsb: dict) -> str:
    head = (f"# Outputs - {vsb.get('name') or vsb.get('vsb_id')}\n\nThe entity's outputs by kind: product, service "
            "and platform. Each line is one of this entity's own deliverables of that kind, as recorded; a kind with "
            "none says so. Nothing in this file was composed for it.\n\n")
    try:
        from agentic_core.api.deliverables import _load as _dl_load1924
        rows = [d for d in _dl_load1924() if isinstance(d, dict) and d.get("vsb_id") == vsb.get("vsb_id")]
    except Exception as exc:                     # noqa: BLE001 - said in the file, never read as "none"
        return head + (f"_The deliverables could not be read ({type(exc).__name__}), so this entity's outputs are "
                       "NOT shown here; this is not a statement that it has none._\n")
    out = [head]
    for kind in OUTPUT_KINDS:
        mine = [d for d in rows if d.get("type") == kind]
        out.append(f"## {kind.title()}\n")
        out.extend(f"- {str(d.get('title') or 'untitled')[:200]} (deliverable `{d.get('id')}`, made "
                   f"{d.get('created_at') or 'at a time not recorded'})\n" for d in mine[-20:])
        if not mine:
            out.append(f"_No {kind} has been produced for this entity._\n")
        out.append("\n")
    return "".join(out)


def _build_repo_files(vsb: dict) -> dict:
    """Build the bespoke repo file-set (path -> content) from REAL VSB entity data."""
    name = vsb.get("name") or vsb.get("vsb_id")
    domain, realm = vsb.get("domain", "enterprise"), vsb.get("realm", "enterprise")
    challenge = vsb.get("challenge", "")
    bp = _blueprint(vsb)                     # W301 - canonical accessor (both shapes)
    concept, design, commercial = bp["concept"], bp["design"], bp["commercialisation"]
    f: dict = {}
    f["README.md"] = (
        #  W623 (FU-518, M1 v9 R2.1) — the tagline says what the entity IS, from its derived status. "Living,
        #  intelligently autonomous" was a constant on every repository, including one whose own record says
        #  nothing operates it (Self-run off).
        f"# {name}\n\n> VSB IDBO enterprise — {_autonomy_phrase(vsb)} — bespoke to: {challenge}\n\n"
        f"- **Domain:** {domain} · **Realm:** {realm} · **Entity:** `{vsb.get('vsb_id')}`\n"
        # §4 (W573, M1 R2.1) - THE README IS A READER, and it shipped "Stage: commercialise" into
        # every repository a founder downloads. It now prints the derived stage and, where none is
        # reached, says so and why - a repo on disk outlives the page that would have explained it.
        f"- **Stage:** {_stage_label(vsb)} · **Status:** {vsb.get('status')}\n"
        f"- **Stage basis:** {vsb.get('stage_basis') or 'not recorded on this entity'}\n\n"
        "This repository is the enterprise's living body — genome/identity, business plan, organisation, "
        "digital resources, AI-swarm cascades, compliance + quality record, and the integrated "
        "Website / Web app / Phone app surfaces. Generated in-house on Workstation's own AI fabric; "
        "the §10 quality verdict (pass, fail or not assessable), the §11 compliance screen and the §6 "
        "document-control seal are recorded in `compliance/QUALITY.md`.\n\n"
        "## Structure\n"
        "- `IDENTITY.md` · `genome.json` — genome / identity\n"
        "- `BUSINESS_PLAN.md` — " + "{BP_SECTIONS}" + "\n"
        "- `ORGANISATION.md` — Chief → Board → AI CEO → C-Suite → CoE → Build-to-Order\n"
        "- `OUTPUTS.md` — the entity's outputs by kind: product, service and platform (W1924)\n"
        "- `resources/cascades.json` — native AI-swarm cascades (reconfigurable, re-runnable)\n"
        "- `compliance/QUALITY.md` — live compliance + quality record (see `manifest.json`)\n"
        #  G116 (P18.10) - the repository's own tests, dependency record, deploy notes and digests
        "- `tests/` — the app's own tests: `node --test tests/app.test.mjs tests/repository.test.mjs` (Node.js's own "
        "test runner, nothing installed; see `DEPENDENCIES.md`)\n"
        "- `DEPENDENCIES.md` · `package.json` · `.node-version` · `sbom.json` — what the app and its tests depend on: "
        "no third-party component\n"
        "- `DEPLOY.md` — how to serve it as static files; it is not hosted by the platform\n"
        "- `SHA256SUMS` — the sha256 of every file but the records of a generation (reproducible bytes)\n"
        #  W635 (FU-578) - said where the reader is sent: the download does not carry these two
        "- NOTE: a downloaded archive carries the declared files only. `manifest.json` and the version history "
        "(`.git`) stay in the platform's copy of this repository, so the pointers to `manifest.json` here "
        "resolve there, not in a zip\n"
        # W574 (M1 R2.4) — this said "(scaffold)" unconditionally. The README is written BEFORE the
        # surfaces are generated, so at this point it genuinely cannot know which they are: it now
        # points at the one place that is computed from disk rather than guessing, instead of
        # asserting the answer that happened to be wrong.
        "- `web/`, `webapp/`, `mobile/` — integrated Website / Web app / Phone app "
        "(see `integrated_surfaces` in `manifest.json` for which are generated and which are "
        "still scaffolds; none is a built or running app)\n"
        "\n" + _REPO_TERMS)                  # W1204 (FU-1880) - the repository's terms, said last
    # §8 (W310) — the §13 body EXPRESSES the genome: applied (CCA-approved) mutations are part of
    # the entity's shipped identity, not just a hidden record field.
    _mut = vsb.get("applied_mutations") or []
    _mut_md = ("\n## Applied mutations (CCA-approved)\n"
               + "\n".join(f"- **{m.get('trait')}** — {str(m.get('proposed_change'))[:160]} "
                           f"_(cca {m.get('cca_id')}, {m.get('applied_at')})_" for m in _mut[-10:])
               + "\n") if _mut else ""
    f["IDENTITY.md"] = (f"# Identity — {name}\n\nGenome spec:\n\n```json\n"
                        f"{json.dumps(vsb.get('genome_spec') or {}, indent=2)[:4000]}\n```\n\n"
                        f"Epigenetic traits: {vsb.get('epigenetic_traits')}\n" + _mut_md)
    # §4 (W304) — the journey's OPERATIONAL intelligence + selection EVIDENCE live in the repo
    # (honest stubs when the entity was established without them — never invented content).
    gj = vsb.get("genesis_journey") if isinstance(vsb.get("genesis_journey"), dict) else {}
    _ops_txt = str(gj.get("operations") or "").strip()
    f["OPERATIONS.md"] = (f"# Operational Intelligence — {name}\n\n"
                          + (_ops_txt[:8000] if _ops_txt else
                             "_Not provided at establishment — run a Genesis journey with "
                             "establish=true to carry the §4.7 operational intelligence here._\n"))
    _cand = gj.get("selected_candidate") if isinstance(gj.get("selected_candidate"), dict) else {}
    _sv = gj.get("stage_verifications") if isinstance(gj.get("stage_verifications"), dict) else {}
    _ev_lines = [f"# Selection & Verification Evidence — {name}", ""]
    if _cand:
        # W613 (FU-485, M1 v8 R2.5) — THE HEADING AND THE SIMULATION LINE ARE COMPUTED FROM THE RUN. Both were
        # written unconditionally, so a file that later said "TIE" and "no comparison happened" opened by
        # calling the winner "evidence-ranked", and printed "simulated evidence" for a digital-twin stage the
        # same file calls "a structured frame, not a simulation". A tie or identical candidates mean nothing
        # was ranked on evidence; a floor-served twin means nothing was simulated.
        _tie0 = _cand.get("tie") if isinstance(_cand.get("tie"), dict) else {}
        _nd0 = _cand.get("candidates_distinct")
        _ranked = not _tie0.get("detected") and not (isinstance(_nd0, int) and _nd0 <= 1)
        _sba0 = ((vsb.get("ai_provenance") or {}).get("served_by_agent") or {})
        _sim_agents0 = [a for a in _sba0 if a.startswith(("genesis_twin_", "genesis_cand"))]
        from agentic_core.vbs.quality import floor_served as _floor_served0
        _sim_floor0 = (all(_sba0[a] == "native" for a in _sim_agents0) if _sim_agents0
                       else _floor_served0((vsb.get("ai_provenance") or {}).get("served_by")))
        #  W668 (ledger v16 R2.1) - WHOSE FIGURES THESE ARE. Establish sealed whatever candidate and stage
        #  evidence its request carried; a score nobody ran shipped as "simulated evidence". When the figures
        #  came from the request and not from this platform's own journey record, the file says so first.
        _src668 = ((vsb.get("genesis_journey") or {}).get("evidence_source") or {})
        _caller668 = _src668.get("source") == "caller"
        _ev_lines += [("## Candidate Supplied by the Caller (NOT measured by this platform)" if _caller668 else
                       "## Selected Candidate (§4.5 evidence-ranked)" if _ranked else
                       "## Candidate Carried Forward (NOT evidence-ranked — see comparison below)"),
                      #  W797 (FU-980 R1[2]) - a candidate that was not ranked has no rank to print
                      (f"- id: {_cand.get('id')} · rank: {_cand.get('rank')} · score: {_cand.get('score')}"
                       if _cand.get("rank") is not None else
                       f"- id: {_cand.get('id')} · NOT RANKED: "
                       + str(_cand.get("not_ranked_basis") or "the candidate carries no rank, so none is printed")),
                      f"- coverage {_cand.get('coverage')} · specificity {_cand.get('specificity')} · structure {_cand.get('structure')}",
                      f"- framing: {str(_cand.get('framing') or '')[:160]}"]
        if _caller668:
            _ev_lines += [f"- source of every candidate and stage figure in this file: {_src668.get('basis')}"]
        if _cand.get("simulation_score") is not None and _caller668:
            _ev_lines += [f"- score supplied by the caller: {_cand.get('simulation_score')} - NOT simulated "
                          f"evidence: this platform ran no simulation for it"]
        elif _cand.get("simulation_score") is not None:       # §4.5 (W305) — simulated evidence
            _ev_lines += [(f"- simulated evidence: {_cand.get('simulation_score')} "
                           f"(modelled {_cand.get('modelled_score')}; declared weights 60/40)") if not _sim_floor0 else
                          (f"- twin-stage score: {_cand.get('simulation_score')} — NOT simulated evidence: the "
                           f"deterministic floor served the digital-twin stage, so this scores the shape of a "
                           f"frame (modelled {_cand.get('modelled_score')}; declared weights 60/40)")]
            if _cand.get("simulation"):
                # W450 (P1.2) — the floor's "simulation" is a headings frame over the problem's
                # bigrams; it shipped as evidence. When the twin/candidate agents were floor-served
                # the excerpt is an honest pending state, never the scaffold.
                _sba = ((vsb.get("ai_provenance") or {}).get("served_by_agent") or {})
                _sim_agents = [a for a in _sba if a.startswith(("genesis_twin_", "genesis_cand"))]
                from agentic_core.vbs.quality import floor_served as _floor_served
                _sim_floor = (all(_sba[a] == "native" for a in _sim_agents) if _sim_agents
                              else _floor_served((vsb.get("ai_provenance") or {}).get("served_by")))
                _ev_lines += ["", "### Simulation excerpt",
                              ("simulation pending the owned model — the deterministic floor served the "
                               "digital-twin stage; its output is a structured frame, not a simulation"
                               if _sim_floor else str(_cand.get("simulation"))[:800])]
        # W449 (ledger 3.11, R2.5) — the page said TIE / identical candidates; the shipped evidence
        # file did not. Now it does, beside the selected candidate it qualifies.
        _tie = _cand.get("tie") if isinstance(_cand.get("tie"), dict) else {}
        _nd = _cand.get("candidates_distinct")
        _notes = []
        if _tie.get("detected"):
            _notes.append("TIE — " + str(_tie.get("resolved_by") or "resolved by list order, NOT by evidence"))
        if isinstance(_nd, int) and _nd <= 1:
            _notes.append(f"candidates_distinct={_nd} — the ranked alternatives were identical text; "
                          "no comparison happened")
        if _notes:
            _ev_lines += ["- comparison: " + "; ".join(_notes)]
        _ev_lines += [""]
    if _sv:
        _ev_lines += ["## Stage Verifications (proxies; not assessable on the floor)"]   # W635 (FU-579)
        # W436 — `verified: None` means NOT ASSESSABLE (floor-served: the proxies cannot fail on
        # floor output). Rendering the raw None into a shipped evidence file would leave the reader
        # to guess; say what it means instead.
        _ev_lines += [f"- {k}: verified="
                      + ("not assessable (floor-served)" if v.get("verified") is None
                         else str(v.get("verified")))
                      + f" · score={v.get('score')} · sections {v.get('sections_present')}"
                      for k, v in _sv.items() if isinstance(v, dict)]
    if not _cand and not _sv:
        _ev_lines += ["_Not provided at establishment — the journey's ranked candidates and stage "
                      "verifications appear here when established via a full Genesis journey._"]
    f["EVIDENCE.md"] = "\n".join(_ev_lines) + "\n"
    f["genome.json"] = json.dumps({"vsb_id": vsb.get("vsb_id"), "name": name, "domain": domain,
                                   "realm": realm, "generation": vsb.get("generation"),
                                   "genome_spec": vsb.get("genome_spec")}, indent=2)
    #  W615 (FU-486) — Vision, Mission and Strategy appear only when the Owner wrote them; the founder's problem
    #  statement is headed as what it is. The README's list of sections is then READ FROM THIS FILE, so the two
    #  cannot disagree (it promised Mission and Strategy sections this file never had).
    _ow = _owner_written(vsb)
    f["BUSINESS_PLAN.md"] = (f"# Business Plan — {name}\n\n## Executive Summary\n{(concept or challenge)[:1200]}\n\n"
                             f"## Concept\n{concept[:2000]}\n\n"
                             + "".join(f"## {k.title()}\n{_ow[k][:2000]}\n\n" for k in ("vision", "mission", "strategy") if _ow.get(k))
                             + ("" if _ow.get("vision") else
                                f"## Founder's Problem Statement\n{challenge}\n\n_No vision has been written by "
                                f"the Owner; this is the problem the entity was founded on, not a vision._\n\n")
                             + f"## Design & Development\n{str(design)[:2000]}\n\n"
                             f"## Commercialisation\n{str(commercial)[:2000]}\n\n"
                             #  W800 (FU-981 R2[8]) - the plan record's aims and objectives, and what was not written
                             + _plan_objectives_md(vsb)
                             + ("" if (_ow.get("mission") and _ow.get("strategy")) else
                                "_No " + " or ".join(k for k in ("mission", "strategy") if not _ow.get(k))
                                + " has been written by the Owner, so none is shown._\n"))
    import re as _re615
    f["README.md"] = f["README.md"].replace("{BP_SECTIONS}", " · ".join(
        _re615.findall(r"(?m)^## (.+)$", f["BUSINESS_PLAN.md"])))
    f["ORGANISATION.md"] = (f"# Organisation — {name}\n\nChief → Board → AI CEO → C-Suite → Centres of "
                            f"Excellence → Build-to-Order.\n\n## AI CEO\n"
                            #  W635 (FU-579) - the field holds the commercialisation text the founder gave, not a
                            #  CEO charter; it is labelled as what it is
                            #  ledger v17 R2.1 - the label and the text are derived together, from now
                            #  W700 - both blocks were cut at 2,000 characters INSIDE a json fence, so a board
                            #  of any size shipped as text that does not parse and said nothing about it. They
                            #  are written whole: a repository file is not a line of a prompt.
                            f"{_ceo_handed(vsb)['note']}\n```json\n"
                            f"{json.dumps(_ceo_handed(vsb)['value'] or {}, indent=2)}\n```\n\n"
                            f"## Board\n```json\n{json.dumps(vsb.get('board') or {}, indent=2)}\n```\n")
    f["resources/cascades.json"] = json.dumps({"native_swarm": vsb.get("native_swarm"),
                                               "swarm_config": vsb.get("swarm_config")}, indent=2)[:6000]
    f["OUTPUTS.md"] = _outputs_md(vsb)                    # W1924 (G55) - product, service and platform
    f["compliance/QUALITY.md"] = ("# Compliance & Quality Record\n\nThe living QMS quality record (gate · "
                                  "§10 bar · §11 compliance verdicts · document-control hash) for this "
                                  "repository is in `manifest.json` → `quality_assurance`.\n")
    f["web/index.html"] = (f"<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
                           f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
                           f"<title>{_esc(name)}</title></head><body><h1>{_esc(name)}</h1><p>{_esc(challenge)}</p>"
                           f"<p><em>Integrated Website — scaffold; full site generated in a later increment.</em></p>"
                           f"</body></html>")
    f["webapp/README.md"] = (f"# {name} — Web app (scaffold)\n\nReconfigurable web-app surface for the VSB "
                             "entity. Spec → scaffold; built in a later increment (not a compiled app).\n")
    f["mobile/README.md"] = (f"# {name} — Phone app (scaffold)\n\nMobile (PWA / native) surface for the VSB "
                             "entity. Spec → scaffold; built in a later increment (not a compiled app).\n")
    f["mobile/manifest.webmanifest"] = json.dumps({"name": name, "short_name": str(name or "VSB")[:12],
                                                    "start_url": "/", "display": "standalone"}, indent=2)
    #  W938 (P5.4) - the website links to the web app and the phone app as its siblings (W627); until one is
    #  generated, its link lands on a page that says so instead of on a file that is not there
    for _folder, _label in (("webapp", "Web app"), ("mobile", "Phone app")):
        f[f"{_folder}/index.html"] = (
            f"<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{_esc(name)} - {_label}</title></head><body><h1>{_esc(name)} - {_label}</h1>"
            f"<p>The {_label.lower()} has not been generated yet. This page is a placeholder in the entity's "
            f"repository.</p><p><a href=\"../web/index.html\">Website</a></p></body></html>")
    #  V07 (W2815, P13.12 ACCEPT 4) - the repository carries the entity's assurance profile and its own evidence,
    #  and no platform document (agentic_core/assurance/entity.py profile_file)
    from agentic_core.assurance import entity as _ae2815
    f["ASSURANCE_PROFILE.json"] = _ae2815.profile_file(vsb)
    return f


def _blueprint(vsb: dict) -> dict:
    """§4×§13 (W301) — the CANONICAL genesis-blueprint accessor. Both writers store FLAT keys
    ({concept, design, commercialisation}) while every §13 reader expected phase_* keys — so each
    Genesis-established entity silently shipped a GENERIC repo/website/board-pack (the challenge
    fallback masked the loss). Accepts BOTH shapes (flat preferred — the only shape ever written;
    phase_* as the legacy fallback), always returns strings."""
    bp = vsb.get("genesis_blueprint") if isinstance(vsb.get("genesis_blueprint"), dict) else {}
    p1 = bp.get("phase_1_conceptualisation")
    return {
        "concept": str(bp.get("concept")
                       or ((p1 or {}).get("concept", "") if isinstance(p1, dict) else p1 or "")),
        "design": str(bp.get("design") or bp.get("phase_2_design_development", "") or ""),
        "commercialisation": str(bp.get("commercialisation")
                                 or bp.get("phase_3_commercialisation", "") or ""),
    }


def _body_served_by(vsb):
    """W475 (ledger v4 R2.1) — the provenance the shipped documents' gate measures against: the entity's own body
    when it has one; 'template' when the generator composed the document from scaffold (no concept / design /
    commercialisation, or fields still 'content pending the owned model'), so the gate records 'not assessable'
    instead of passing README boilerplate against the generator's own headings."""
    bp = _blueprint(vsb)       # (refutation) establishment stores the body under genesis_blueprint, never top-level
    body = [bp.get(k) or str(vsb.get(k) or "") for k in ("concept", "design", "commercialisation")]
    if not any(b.strip() for b in body) or any("content pending the owned model" in b for b in body):
        return "template"
    # W479 (FU-121 refutation 4) — the servers of THIS body (concept, design, commercialisation) when recorded per
    # agent; the aggregate map also counts calls outside the body (lens, MJM, candidates, twin), which must never
    # make floor-served body text assessable. Entities from before W479 carry only the aggregate.
    prov = vsb.get("ai_provenance") or {}
    if prov.get("served_by_agent"):
        from agentic_core.api.genesis import body_served_by
        return body_served_by(prov, ("genesis_concept", "genesis_design", "genesis_commercial")) or "template"
    return prov.get("served_by")


def _refuse_pending_name(vsb: dict) -> None:
    """W450 (P1.2, refuter F2) — 'a slug never ships' was enforced only at birth: every publish endpoint
    and the Cockpit's Ship button would still print a pending working name on 15+ files. The public
    surfaces and the ship refuse until the founder names the enterprise (POST /{id}/name)."""
    if vsb.get("name_pending"):
        raise HTTPException(status_code=409, detail=(
            f"name pending — the founder names the enterprise before its body is published: "
            f"POST /api/v1/vsb/{vsb.get('vsb_id')}/name"))


def _require_vsb_access(vsb_id: str, user: dict | None) -> dict:
    """§17.5×§14 (W295) — owner-scoping guard for the per-VSB MANAGEMENT surfaces (repo · website ·
    webapp · mobile · board-pack · review-gates · evolve · ship · repo-cascade), which previously
    had NO tenant isolation: any user could manage any entity. 404 (never 403) when scoped out —
    another tenant's entity is never confirmed to exist. Single-user mode (auth off) unchanged.
    Defensive: a non-dict `user` (an internal call that leaked the FastAPI Depends sentinel) is
    treated as None — the OUTER handler already enforced the guard for internal cross-calls."""
    if user is not None and not isinstance(user, dict):
        user = None
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
    vsb = _load_vsb(vsb_id)
    if not vsb or not _oi2703.may(user, vsb):
        raise HTTPException(status_code=404, detail=f"VSB {vsb_id} not found.")
    _read_as186(user, vsb)
    return vsb


def _read_as186(user: dict | None, vsb: dict) -> None:
    """G186 (FU-3517), review 1 - an entity read by a person who is not its owner (an administrator): what this request
    composes from it is kept in no log or recall of theirs (ai/words_owner.py reads_anothers)."""
    from agentic_core.ai import words_owner as _wo186
    from agentic_core.auth import owner_ids as _oi186
    _wo186.reads_anothers(user, lambda: _oi186.is_owner(user, vsb), f"the business {vsb.get('vsb_id')}",
                          vsb.get("challenge"), vsb.get("problem"))


def _whose_words186(fn):
    """G186 review 1 - the entity the reader below gave, said as read by its reader (_read_as186)."""
    @functools.wraps(fn)
    def read(vsb_id, user):
        vsb = fn(vsb_id, user)
        if vsb:
            _read_as186(user, vsb)
        return vsb
    return read


@_whose_words186
def entity_for_caller(vsb_id: str | None, user: dict | None) -> dict | None:
    """W1075 - the entity an id names, if this caller may read it; None when it names none OR another person's.

    One answer for both, so a route that reads an entity by a caller-named id tells a second person nothing an id
    that names no entity would not: the avatar's grounding, the studio's entity read and the twin blueprint each
    read any id they were given. With sign-in off every entity is the caller's, as before; an administrator reads
    every entity (user_can_access). A non-dict `user` is an in-process call holding the dependency marker, read as
    nobody, as _require_vsb_access reads it."""
    if not vsb_id:
        return None
    if user is not None and not isinstance(user, dict):
        user = None
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
    try:
        vsb = _load_vsb(str(vsb_id))
    except (OSError, ValueError):          # an id that is no readable record names no entity
        return None
    if not vsb or not _oi2703.may(user, vsb):
        return None
    return vsb


def names_anothers_entity(vsb_id: str | None, user: dict | None) -> bool:
    """W1075 - does this id name an entity this caller may not reach? For the routes that file a record against an
    entity by a caller-named id (a defect, a change, an outcome, a deliverable): each filed one against another
    person's entity. An id that names no entity at all is False here; those routes record it as named, as before."""
    if not vsb_id:
        return False
    if user is not None and not isinstance(user, dict):
        user = None
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
    try:
        vsb = _load_vsb(str(vsb_id))
    except (OSError, ValueError):
        return False
    if not vsb:
        return False
    if not _oi2703.may(user, vsb):
        return True
    _read_as186(user, vsb)
    return False


def _version_control_commit(root, vsb_id: str, surface: str, qa: Dict[str, Any] | None) -> Dict[str, Any]:
    """§13 (W289) — the entity repository is a genuinely VERSION-CONTROLLED whole: git-init on the
    first generation (safe: the store lives under gitignored data/, so the nested .git is invisible
    to the platform repo), one commit per generation with a structured message (surface · QMS gate ·
    compliance overall · DCS seal). Fail-soft to a SHA3-512 hash-CHAIN entry in versions.json when
    git is unavailable — whichever mechanism actually ran is recorded honestly.

    G171 (FU-3452) - every git step's result is read. A commit git REFUSED (a signer that did not answer, a locked
    index) was answered as made: mechanism 'git', an empty or an older commit's id. It is now said as refused:
    `commit` None, `recorded` False and a `note` naming the step. The files are kept, and the next commit carries them.
    The hash chain is not used then: the repository's history is git's, and one more file would move its version."""
    q = ((qa or {}).get("quality") or {})
    msg = (f"{surface}: QMS structure gate {gate_word(q.get('qms_gate_passed'))} · "
           f"compliance {((q.get('compliance') or {}).get('overall'))} · "
           f"seal {str(q.get('quality_record_hash'))[:12]}")
    try:
        import subprocess

        def _git(*args):
            return subprocess.run(["git", *args], cwd=str(root), capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=30)
        if not (root / ".git").exists():
            if _git("init").returncode != 0:
                raise RuntimeError("git init failed")
            _git("config", "user.email", "organism@workstation.local")
            _git("config", "user.name", "Workstation Organism")
        refused = no_changes = None
        for step in (("add", "-A"), ("diff", "--cached", "--quiet"), ("commit", "-m", msg)):
            try:
                r = _git(*step)
                code, why = r.returncode, (r.stderr or r.stdout)
            except subprocess.TimeoutExpired:
                code, why = None, "no answer in 30 seconds"
            if step[0] == "diff" and code in (0, 1):     # 0: nothing is staged; 1: there is something to commit
                no_changes = code == 0
                if no_changes:
                    break
            elif code != 0:
                refused = f"git {step[0]} " + ("did not answer in 30 seconds" if code is None else f"ended {code}")
                import logging                           # git's own words can hold a server path: the log only
                logging.getLogger("vsb").warning("entity repository %s: %s: %s", vsb_id, refused, str(why)[:300])
                break
        head = _git("rev-parse", "--verify", "-q", "HEAD")
        total = _git("rev-list", "--count", "HEAD").stdout.strip()
        if not refused and head.returncode != 0:
            refused = "the repository holds no commit"
        if refused:
            return {"mechanism": "git", "commit": None, "commits_total": int(total or 0), "message": msg,
                    "recorded": False, "note": (f"git refused this commit ({refused}): this generation's files are "
                                                "written but not committed, and the next commit carries them")}
        return {"mechanism": "git", "commit": head.stdout.strip()[:12], "commits_total": int(total or 0),
                "message": msg, "no_changes": bool(no_changes)}
    except Exception as exc:
        import hashlib
        from agentic_core.config import StoreUnavailable as _SU1517, read_json_strict as _strict1517
        chain_path = root / "versions.json"
        #  W1517 (FU-1916) - THE HASH CHAIN IS READ WHOLE OR LEFT AS IT IS. A chain that could not be read was started
        #  again from nothing and written over the old one, so every earlier entry was lost without a word. Now this
        #  generation's entry is not added, the answer says why, and versions.json keeps its bytes.
        try:
            chain = _strict1517(chain_path, list, expect=list)
            if chain and not (isinstance(chain[-1], dict) and isinstance(chain[-1].get("hash"), str)):
                raise _SU1517(chain_path, "its last entry carries no hash")
        except _SU1517 as _why1517:
            return {"mechanism": "hash-chain", "commit": None, "commits_total": None, "message": msg,
                    "recorded": False, "note": (f"git unavailable ({str(exc)[:60]}), and {_why1517}: this "
                                                "generation's entry was not added to versions.json")}
        prev = chain[-1]["hash"] if chain else None
        entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "surface": surface,
                 "message": msg, "prev": prev,
                 "hash": hashlib.sha3_512(json.dumps({"surface": surface, "msg": msg, "prev": prev},
                                                     sort_keys=True).encode()).hexdigest()[:32]}
        chain.append(entry)
        atomic_write_json(chain_path, chain)   # W1517 (FU-1916) - written whole by replace
        return {"mechanism": "hash-chain", "commit": entry["hash"][:12], "commits_total": len(chain),
                "message": msg, "note": f"git unavailable ({str(exc)[:60]})"}


def _commit_said(version_control: Any) -> Dict[str, Any]:
    """G171 (FU-3452) - the commit for an answer that carries only its id: an id that is None says why beside it."""
    vc = version_control if isinstance(version_control, dict) else {}
    return {"commit": vc.get("commit"), **({"commit_refused": vc.get("note")} if vc.get("recorded") is False else {})}


#  W936 (P5.4) - THE REPOSITORY'S VERSION, FROM WHAT ACTUALLY CHANGED. These files are records of one generation (the
#  manifest, the version and the changelog describe the tree; the quality record is sealed per generation), so they
#  are not compared: the version moves only when a file of the entity's own changes.
_GENERATION_RECORDS = ("manifest.json", "VERSION", "CHANGELOG.md", "compliance/QUALITY.md")
_VERSION_BASIS = ("the version is 1 on the first generation and moves by one only when a file of the entity's own "
                  "changed since the last version, compared by sha256 (digests); manifest.json, VERSION, CHANGELOG.md "
                  "and compliance/QUALITY.md are records of a generation and are not compared. CHANGELOG.md names "
                  "every file added, changed or removed in each version")


def _repo_digests(root) -> Dict[str, str]:
    """sha256 of every file of the entity's own under the repository root: not .git, not a generation's records."""
    import hashlib
    out: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.parts:
            rel = p.relative_to(root).as_posix()
            if rel not in _GENERATION_RECORDS:
                out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _prior_repo_manifest(vsb_id: str, root) -> Dict[str, Any] | None:
    """The last manifest: the platform's copy, else the one the repository carries; None when neither exists. When
    one exists and neither can be read, only the version the repository's VERSION file holds is known."""
    found = False
    for p in (_REPO_STORE / f"{vsb_id}.manifest.json", root / "manifest.json"):
        if p.exists():
            found = True
            try:
                m = json.loads(p.read_text(encoding="utf-8"))
            except Exception:                       # noqa: BLE001 - the other copy is tried
                continue
            if isinstance(m, dict):
                return m
    if not found:
        return None
    try:
        return {"version": int((root / "VERSION").read_text(encoding="utf-8").strip())}
    except Exception:                               # noqa: BLE001 - no version is known: said in the changelog
        return {}


def _repo_version(prior: Dict[str, Any] | None, digests: Dict[str, str]) -> Dict[str, Any]:
    """The version this generation carries, whether it moved, and the files added, changed and removed."""
    before = dict((prior or {}).get("digests") or {})
    try:
        last = int((prior or {}).get("version") or 0)
    except (TypeError, ValueError):
        last = 0
    added = sorted(set(digests) - set(before))
    removed = sorted(set(before) - set(digests))
    changed = sorted(k for k in set(digests) & set(before) if digests[k] != before[k])
    moved = prior is None or not last or bool(added or removed or changed)
    if prior is None:
        note = "The first version: every file is new."
    elif "digests" not in prior:
        note = ("The generation before this one recorded no digests, so every file is listed as added"
                + (" and the version is counted again from 1." if not last else "."))
    else:
        note = None
    return {"version": last + 1 if moved else last, "moved": moved, "added": added, "changed": changed,
            "removed": removed, "note": note}


def _replace_bytes(p, data: bytes) -> None:
    """W1735 (FU-1995) - write DATA as the whole of P by replace: a temporary file in P's own folder, written, flushed
    and fsynced, then os.replace. A kill mid-write leaves P as it was; the bytes are kept as given (LF on every
    system). The temporary file is removed when anything fails, and the error propagates."""
    import os as _os1735
    import tempfile as _tf1735
    fd, tmp = _tf1735.mkstemp(dir=str(p.parent), prefix=f".{p.name}.", suffix=".tmp")
    try:
        try:
            view = memoryview(data)
            while view:
                view = view[_os1735.write(fd, view):]
            _os1735.fsync(fd)
        finally:
            _os1735.close(fd)
        _os1735.replace(tmp, str(p))
    except BaseException:
        try:
            _os1735.unlink(tmp)
        except OSError:
            pass
        raise


def _write_changelog(root, name: str, ver: Dict[str, Any]) -> "str | None":
    """Prepend this version's entry to CHANGELOG.md: every file added, changed or removed, by name.

    W1735 (FU-1995) - WRITTEN WHOLE BY REPLACE (_replace_bytes), so a kill mid-write never loses the earlier entries,
    which are only in this file. A changelog that cannot be read whole is LEFT AS IT IS (never written over with this
    version alone) and the sentence returned says so, as does a write that failed; None when it was written."""
    p = root / "CHANGELOG.md"
    try:
        old = p.read_bytes().decode("utf-8") if p.exists() else ""
    except (OSError, UnicodeDecodeError) as e:
        return (f"CHANGELOG.md could not be read whole ({type(e).__name__}), so it was left as it is: version "
                f"{ver.get('version')}'s entry was not written into it, and nothing in it was written over")
    earlier = old[old.index("## Version "):] if "## Version " in old else ""
    head = (f"# Changelog - {name}\n\n"
            "Each version is a generation of this repository in which a file of the entity's own changed, compared by "
            "sha256. manifest.json, VERSION, CHANGELOG.md and compliance/QUALITY.md are records of a generation and are "
            "not compared.\n\n")
    lines = [f"## Version {ver['version']} - {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}"]
    if ver.get("note"):
        lines.append(ver["note"])
    lines += [f"- {k}: {f}" for k in ("added", "changed", "removed") for f in ver[k]]
    try:
        _replace_bytes(p, (head + "\n".join(lines) + "\n\n" + earlier).encode("utf-8"))
    except OSError as e:
        return (f"CHANGELOG.md could not be written ({type(e).__name__}), so it is as it was: version "
                f"{ver.get('version')}'s entry is not in it")
    return None


#  W937 (P5.4) - WHICH PART OF THE REPOSITORY EACH FILE IS, so a reader is not handed a template as a business
_PART_SAYS = {
    "own": "the entity's own: its record, or the body its founder or the model composed for it",
    "template": ("the platform's template: this entity has no body of its own yet, so these sections are the "
                 "template's and not a business plan"),
    "layout": "the platform's standard layout, filled from this entity's record",
    "generated": "generated from this entity's data by Workstation's {surface} generator: source, not a built or running app",
    "scaffold": "a placeholder for the {surface}, which has not been generated",
    "board_pack": "the entity's latest board pack, assembled from its live data (version {version})",
    "record": "a record of this generation of the repository, not part of the entity",
    "unknown": "not written by Workstation's generators, so what it is is not known",
}
_LAYOUT_FILES = ("README.md", "ORGANISATION.md", "OPERATIONS.md", "EVIDENCE.md", "resources/cascades.json",
                 "RUN.md", "OUTPUTS.md")   # W938 (P5.4); W1924 (G55) - the outputs by kind
#  W938 (P5.4) - WHAT EACH SURFACE IS, WHERE IT OPENS, AND A WORD ON HOW. One static server from the repository's
#  folder serves all three, so the links between them resolve.
_RUN_PORT = 8000
_RUN_SURFACES = (("website", "web/index.html", "Its pages link to each other and to the two apps."),
                 ("webapp", "webapp/index.html", "It reads data.json, so it is served rather than opened as a file."),
                 ("mobile", "mobile/index.html", "Open it in a phone's browser to install it as an app."))


def _run_instruction(name: str, generated: Dict[str, bool]) -> str:
    """RUN.md: how this repository runs on its own, said from what is on disk."""
    out = [f"# Running {name} on its own\n",
           "This repository needs nothing from Workstation to be read or run. Its website is static pages, and its web "
           "app and phone app run in a browser: none of them is a server-side app, and nothing here is deployed.\n",
           "From this repository's folder, serve it with Python's own static server:\n",
           f"    python3 -m http.server {_RUN_PORT}\n"]
    for surface, page, note in _RUN_SURFACES:
        label = _SURFACE_NAMES[surface]
        if generated.get(surface):
            out.append(f"- The {label}: open http://localhost:{_RUN_PORT}/{page}. {note}")
        else:
            out.append(f"- The {label} has not been generated yet: {page} is a placeholder page that says so.")
    return "\n".join(out) + "\n"
_OWN_FILES = ("IDENTITY.md", "genome.json")
_SURFACES = {"web": "website", "webapp": "webapp", "mobile": "mobile"}
_SURFACE_NAMES = {"website": "website", "webapp": "web app", "mobile": "phone app"}
_SCAFFOLD_FILES = ("web/index.html", "webapp/README.md", "mobile/README.md", "mobile/manifest.webmanifest",
                   "webapp/index.html", "mobile/index.html")   # W938 - the placeholder pages the website links to
#  a pack's per-assembly fields: its quality record is sealed per assembly, and when it was assembled is not its content
_PACK_PER_ASSEMBLY = ("generated_at", "unchanged", "quality_assurance", "narrative_record_hash", "owner_id")


def _repo_part(path: str, generated: Dict[str, bool], body_is_template: bool, board_version: Any) -> Dict[str, str]:
    """Which part of the repository one file is, and the sentence that says so."""
    top = path.split("/", 1)[0]
    if path in _GENERATION_RECORDS or path == "SHA256SUMS":     # G116 (FU-3197) - the digest list is a record too
        part = "record"
    elif path == "board/BOARD_PACK.json":
        part = "board_pack"
    elif top in _SURFACES and "/" in path:
        surface = _SURFACES[top]
        part = "generated" if generated.get(surface) else ("scaffold" if path in _SCAFFOLD_FILES else "unknown")
        return {"part": part, "part_says": _PART_SAYS[part].format(surface=_SURFACE_NAMES[surface], version=board_version)}
    elif path == "BUSINESS_PLAN.md":
        part = "template" if body_is_template else "own"
    elif path in _OWN_FILES:
        part = "own"
    elif path in _LAYOUT_FILES or path in _er116.LAYOUT:        # G116 - tests, dependencies, deploy notes
        part = "layout"
    else:
        part = "unknown"
    return {"part": part, "part_says": _PART_SAYS[part].format(surface="", version=board_version)}


def _manifest_history(vsb_id: str, kind: str = "manifest") -> list:
    """§13 (W289) — the prior manifest is APPENDED to history instead of silently overwritten."""
    p = _REPO_STORE / f"{vsb_id}.{kind}.json"
    if not p.exists():
        return []
    try:
        prior = json.loads(p.read_text(encoding="utf-8"))
        hist = list(prior.get("manifest_history") or [])
    except Exception as e:
        #  W1517 (FU-1916) - SAID, NEVER A SILENT START AGAIN: each generation's manifest supersedes the last whole,
        #  by design, and carries the history forward. One that could not be read was answered as no history, so the
        #  lineage started again without a word; the history now says its earlier entries could not be read.
        return [{"history_not_read": (f"the earlier {kind} manifest could not be read whole ({type(e).__name__}), "
                                      "so the entries before this generation are not carried")}]
    hist.append({"generated_at": prior.get("generated_at"),
                 "file_count": prior.get("file_count"),
                 "qms_gate_passed": ((prior.get("quality_assurance") or {}).get("quality") or {}).get("qms_gate_passed"),
                 "version_control": (prior.get("version_control") or {}).get("commit")})
    return hist[-20:]


#  G116 (P18.10; FU-3198) - NOTHING OF ANOTHER ENTITY'S OR THE PLATFORM'S OWN IN AN ENTITY'S REPOSITORY
from agentic_core.vbs import entity_repo as _er116      # noqa: E402


def _refuse_foreign116(vsb_id: str, texts: Dict[str, str], said: str) -> None:
    """409 when a file the repository would hold carries another entity's id or anything of the platform's own; the
    detail names each file and kind, never the value."""
    others = [p.stem for p in _VSB_STORE.glob("*.json")] if _VSB_STORE.is_dir() else []
    found = _er116.foreign(texts, vsb_id, others)
    if found:
        raise HTTPException(status_code=409, detail={
            "refused": f"the entity's repository would carry what is not its own, so {said}",
            "findings": found[:40], "basis": _er116.MODULE + " foreign"})


@router.post("/{vsb_id}/repo")
async def generate_vsb_repo(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """Generate the bespoke VSB IDBO Entity Repository (§13) for an established VSB — real scaffold files on
    the native fabric, QMS-gated + compliance-screened + document-controlled. The Website/Web-app/Phone-app
    directories are honest scaffolds (later increments), never claimed as built/running apps."""
    vsb = _require_vsb_access(vsb_id, user)
    _refuse_if_screen_failed(vsb_id, "repository generation")      # W670 (ledger v16 R2.5)
    _refuse_gated(vsb, "repo")   # W452 (refuter F3) — the body's generators honour the gate as the ship does
    files = _build_repo_files(vsb)
    root = _REPO_STORE / vsb_id
    # W450 (P1.2, ledger 1.2 / R2.9) — the repo step writes one-line SCAFFOLD placeholders for
    # web/webapp/mobile. Run after a birth-ship (the Genesis card's "Generate VSB Repository"),
    # it overwrote the shipped three-page website with the 471-byte scaffold and the PWA manifest
    # with a bare one, while the ship manifest still said stale=false. A surface a richer
    # generator already produced is never regressed: its scaffold placeholders are dropped here.
    _generated = {"website": (root / "web" / "site.json").exists(),
                  "webapp": (root / "webapp" / "app.json").exists(),
                  "mobile": (root / "mobile" / "app.json").exists()}
    for _scaffold, _surface in (("web/index.html", "website"), ("webapp/README.md", "webapp"),
                                ("mobile/README.md", "mobile"), ("mobile/manifest.webmanifest", "mobile"),
                                ("webapp/index.html", "webapp"), ("mobile/index.html", "mobile")):   # W938
        if _generated[_surface]:
            files.pop(_scaffold, None)
            #  W667 (ledger v16 R2.4) - dropping the placeholder from THIS write left the one an earlier write
            #  put on disk: a README under the entity's old working name calling the folder a scaffold "built
            #  in a later increment", beside the generated app. A README that still says so is removed; one
            #  that does not is somebody's own text and is left alone.
            if _scaffold.endswith("README.md"):
                _stale = root / _scaffold
                try:
                    if _stale.is_file() and "built in a later increment" in _stale.read_text(
                            encoding="utf-8", errors="replace"):
                        _stale.unlink()
                except OSError:
                    pass
    from agentic_core.vbs.quality import assure_delivery
    combined = "\n".join(v for k, v in files.items() if k.endswith(".md"))
    # required sections = content headings that genuinely appear in the repo docs (not filenames)
    qa = await assure_delivery(combined, ["Business Plan", "Organisation", "Identity", "Executive Summary"],
                               label="vsb_repo",
                               sections_by_construction=("the required sections are headings this generator writes into every "
                               "entity's repository whatever its content, so coverage is 1.0 by construction "
                               "and cannot say whether the repository is designed for this entity"),

                               served_by=_body_served_by(vsb))
    # §13 (W289) — compliance/QUALITY.md is the REAL record now (the sealed verdicts of THIS
    # generation), not a pointer note to a snapshot.
    _q = (qa.get("quality") or {})
    _comp = (_q.get("compliance") or {})
    files["compliance/QUALITY.md"] = (
        f"# Compliance + Quality Record — {vsb.get('name')}\n\n"
        f"Generated {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} — the SEALED record of this "
        f"generation (§10 QMS + §11 federated screen), document-controlled via the owned DCMS.\n\n"
        f"## §10 Quality\n"
        f"- QMS structure gate (declared sections present, no stub marker found; the content was not "
        f"read): {gate_word(_q.get('qms_gate_passed')).upper()}\n"
        f"- Basis: {_q.get('qms_basis')}\n"
        f"- Delivery coverage: {_q.get('delivery_coverage')}\n"
        # W489 (refutation) — this line is SEALED as §10 evidence for THIS generation, so it must not
        # read as this entity's record: one QMS store serves every entity and tenant on the install.
        f"- Non-conformance rate (platform-wide, all entities and tenants — NOT this VSB's own record): "
        f"{_q.get('qms_non_conformance_rate') if _q.get('qms_non_conformance_rate') is not None else 'not measured (0 gates run)'}\n"
        f"- Document-control seal: {_q.get('quality_record_hash')}\n\n"
        f"## §11 Compliance ({_comp.get('overall', 'unscreened')})\n"
        #  W700 - the reason was cut at 160 characters with no mark, in the file that records why a screen
        #  failed. It is written whole, on one line.
        + "".join(f"- {v['framework']}: {v['status']} — {' '.join(str(v['reason']).split())}\n"
                  for v in (_comp.get("verdicts") or []))
        + "\nRe-screened continuously when the organism's auto_compliance beat is enabled (W288).\n")
    #  G116 (P18.10; FU-3194..FU-3196) - the app's own tests, its dependency record and the deploy notes, the same bytes
    #  for the same record. A dependency record listing a component or naming a host is refused, nothing written
    try:
        files.update(_er116.repo_files(vsb, _generated, _repo_slug(vsb.get("name") or vsb_id)))
    except _er116.Refused as _r116:
        raise HTTPException(status_code=_r116.status, detail=_r116.detail)
    _refuse_foreign116(vsb_id, _er116.tree_texts(root, {**files, "manifest.json": ""}),   # rewritten below
                       "nothing was written")
    written = []
    for path, content in files.items():
        fp = root / path
        fp.parent.mkdir(parents=True, exist_ok=True)
        #  W656 (ledger v15 R2.6) - THE BYTES COUNTED ARE THE BYTES WRITTEN. write_text turned each newline into
        #  CR LF on Windows, so the file was larger than the figure recorded for it one line below.
        _data = content.encode("utf-8")
        fp.write_bytes(_data)
        written.append({"path": path, "bytes": len(_data)})
    #  W938 (P5.4) - THE REPOSITORY SAYS HOW IT RUNS ON ITS OWN, from what is on disk now
    (root / "RUN.md").write_bytes(_run_instruction(vsb.get("name") or vsb_id, _generated).encode("utf-8"))
    #  W937 (P5.4) - THE BOARD PACK IS IN THE REPOSITORY IT IS PART OF: the latest assembled pack, in the fields that
    #  describe its content and version. Its per-assembly quality record and timestamps stay on the platform, so an
    #  unchanged pack assembled again leaves the repository's version where it was.
    _pack_file = _BOARDPACK_STORE / vsb_id / "latest.json"
    _board937: Dict[str, Any] = {"in_repository": False, "says": (
        f"no board pack has been assembled for this entity yet (POST /api/v1/vsb/{vsb_id}/board-pack), so the "
        f"repository carries none")}
    if _pack_file.exists():
        try:
            _pack = json.loads(_pack_file.read_text(encoding="utf-8"))
            (root / "board").mkdir(parents=True, exist_ok=True)
            (root / "board" / "BOARD_PACK.json").write_bytes(json.dumps(
                {k: v for k, v in _pack.items() if k not in _PACK_PER_ASSEMBLY}, indent=2).encode("utf-8"))
            _board937 = {"in_repository": True, "path": "board/BOARD_PACK.json", "version": _pack.get("version"),
                         "content_hash": _pack.get("content_hash"), "says": (
                f"board/BOARD_PACK.json is the entity's latest board pack, version {_pack.get('version')}; its "
                f"per-assembly quality record and timestamps stay on the platform")}
        except Exception as _e937:                   # noqa: BLE001 - said in the manifest, never read as no pack
            _board937 = {"in_repository": False, "says": (
                f"the latest board pack could not be read ({type(_e937).__name__}), so the repository's copy was "
                f"not written this generation")}
    #  G116 (FU-3197) - REPRODUCIBLE BYTES: the sha256 of every file but the records of a generation, and the digest of
    #  that list, which is the same each time the same entity is generated
    _build116 = _er116.sums(root)
    _replace_bytes(root / _er116.SUMS, _build116["text"].encode("utf-8"))
    #  W936 (P5.4) - A VERSION AND A CHANGELOG FROM WHAT ACTUALLY CHANGED, written before the tree is counted and
    #  before the commit, so the repository and any clone of it carry them
    _prior936 = _prior_repo_manifest(vsb_id, root)
    _digests = _repo_digests(root)
    _ver = _repo_version(_prior936, _digests)
    (root / "VERSION").write_bytes(f"{_ver['version']}\n".encode("utf-8"))
    _cl1735 = None      # W1735 (FU-1995) - why the changelog was left as it is, when it was
    if _ver["moved"] or not (root / "CHANGELOG.md").exists():
        _cl1735 = _write_changelog(root, vsb.get("name") or vsb_id, _ver if _ver["moved"] else {**_ver, "note": (
            "CHANGELOG.md was not on disk and is written again; the entries before this version are not held.")})
    #  §13 (W574, M1 R2.2) — THE REPOSITORY IS WHAT IS ON DISK, not what this call wrote. The count,
    #  the byte total and the tree were all built from `written` — the files THIS generator produced
    #  — while the website, web-app and phone-app generators write their own and never update the
    #  manifest. A founder was shown "9 files · 10,656 bytes" and a nine-path tree for a repository
    #  holding 30 files and 87,171 bytes, with every generated surface file missing: the card looked
    #  complete, which is why nothing about it invited checking. Walking the tree answers the
    #  question the card actually asks, whoever wrote the files.
    #  manifest.json is EXCLUDED, and that is a correctness requirement rather than tidiness: this
    #  manifest describes a tree that contains it, and writing it changes its own size — counted in,
    #  the totals are stale by exactly the difference between this manifest and the last one. The
    #  field name says what was counted so the exclusion is not a silent one.
    #  WHERE THE PER-FILE `bytes` SURFACES, since the pre-flight's key screen asks and the answer is
    #  not a page: it is summed into `total_bytes`, which the repository card renders, and the whole
    #  `files` list is written into manifest.json INSIDE THE FOUNDER'S OWN REPOSITORY — a file on
    #  disk that outlives any page, which is the form of surfacing W490 asked for.
    _on_disk = []
    for _p in sorted(root.rglob("*")):
        if _p.is_file() and ".git" not in _p.parts and _p.name != "manifest.json":
            _on_disk.append({"path": _p.relative_to(root).as_posix(),
                             "bytes": _p.stat().st_size})
    _history = _manifest_history(vsb_id)                       # W289 — never silently overwritten
    #  W937 (P5.4) - every file on disk, with the part it is
    _template937 = _body_served_by(vsb) == "template"
    _parts = [{"path": x["path"], **_repo_part(x["path"], _generated, _template937, _board937.get("version"))}
              for x in _on_disk]
    manifest = {
        "vsb_id": vsb_id, "name": vsb.get("name"), "slug": _repo_slug(vsb.get("name") or vsb_id),
        "domain": vsb.get("domain"), "realm": vsb.get("realm"),
        # W574 (M1 R2.2) — counted from DISK, so every generated surface file is included
        "repo_root": str(root), "file_count": len(_on_disk),
        "total_bytes": sum(x["bytes"] for x in _on_disk),
        "tree": sorted(x["path"] for x in _on_disk), "files": _on_disk,
        # (a `written_this_call` count was added here and removed again in the same round: the
        # pre-flight's key screen found it reaching no surface, and a number nothing renders cannot
        # qualify anything. The difference it would have explained is explained by count_basis.)
        "count_basis": ("every file on disk under the repository root except .git and this manifest "
                        "— the manifest describes a tree it is itself in, so counting it would make "
                        "these totals stale by its own size each time it is written"),
        # W450 — labelled by what is actually on disk: a generated surface is never re-labelled scaffold
        "integrated_surfaces": {
            "website": "web/ (generated — index · about · solution)" if _generated["website"] else "web/index.html (scaffold)",
            "webapp": "webapp/ (generated)" if _generated["webapp"] else "webapp/ (scaffold)",
            "mobile": "mobile/ (generated PWA)" if _generated["mobile"] else "mobile/ (scaffold)"},
        "quality_assurance": qa, "posture": "in-house-first",
        # §13 (W289) — genuine version control + manifest lineage
        #  W936 (P5.4) - the version, what it compared, and what changed since the last one
        "version": _ver["version"], "version_moved": _ver["moved"], "version_basis": _VERSION_BASIS,
        "changes": {k: _ver[k] for k in ("added", "changed", "removed")}, "digests": _digests,
        #  W937 (P5.4) - which part each file is, and the board pack the repository carries
        "parts": _parts, "board_pack": _board937,
        "parts_basis": ("every file on disk except .git and manifest.json, each with the part it is: the entity's own, "
                        "the platform's layout or template filled from its record, a generated surface, a scaffold, "
                        "the board pack, a record of this generation, or not known"),
        "manifest_history": _history,
        #  G116 (P18.10) - the reproducible bytes, the tests and what the repository depends on
        "build": {"digest": _build116["digest"], "sums_file": _er116.SUMS, "file_count": _build116["file_count"],
                  "records_left_out": _build116["records_left_out"], "basis": _build116["basis"],
                  "tests": {"files": list(_er116.TEST_FILES), "command": _er116.TEST_COMMAND,
                            "node": _er116.NODE_MAJOR + ".x"},
                  "dependencies": {"components": 0, "hosts": 0, "sbom": "sbom.json"},
                  "deploy": "DEPLOY.md: " + _er116.NOT_HOSTED, "isolation": (
                      "every file was scanned before it was written and again before the commit: no other entity's "
                      "id, no folder of the platform's own, no home folder, email or network address other than "
                      "loopback, and no register of the platform's own")},
        #  W2411 (G14; P11.19 clause 3): the tokens this generation drew from. A repository already established keeps
        #  its files until its founder next generates it: nothing re-renders one by migration
        "design_tokens_version": _dt2411.version(),
        "design_accent": {s: {k: v for k, v in d.items() if k in ("accent", "own", "why")}
                          for s, d in _dt2411.accent_check(_entity_accent(vsb)).items()},
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        # §13 (W574, M1 R2.1/R2.4) — THE SURFACE CLAUSE IS COMPUTED, from the same `_generated` map
        # that `integrated_surfaces` above is built from. It was a CONSTANT calling web/webapp/mobile
        # "scaffolds" in the very response whose computed field said "(generated PWA)" — two
        # statements about the same three directories, in one payload, one key apart.
        # THE OTHER HALF WAS TRUE AND IS KEPT: generated source is still not a built, compiled or
        # running app, and a founder reading "generated" could reasonably assume otherwise. Dropping
        # that sentence to resolve the contradiction would have removed the true statement and left
        # the overclaim.
        "note": ("VSB IDBO entity repository — real files generated in-house from the "
                 "entity's own data, on the platform's standard layout. "
                 + (("Generated from this entity's data: "
                     + ", ".join(k for k in ("website", "webapp", "mobile") if _generated[k]) + ". ")
                    if any(_generated.values()) else "")
                 + (("Still a scaffold for a later increment: "
                     + ", ".join(k for k in ("website", "webapp", "mobile") if not _generated[k])
                     + ". ") if not all(_generated.values()) else "")
                 + "None of the three is a built, compiled or running app — they are source."),
    }
    #  W936 (P5.4) - THE COMMIT CARRIES THE MANIFEST THAT DESCRIBES IT: written first, then committed. A commit's id
    #  cannot be written inside the commit it names, so the platform's copy records it and this copy says so.
    if _cl1735:
        manifest["changelog_not_written"] = _cl1735      # W1735 (FU-1995) - the generation says so
    manifest["version_control_basis"] = ("the commit that carries this manifest is the repository's HEAD; a commit's "
                                         "id cannot be written inside that commit, so the platform's copy of this "
                                         "manifest records it (version_control)")
    #  G116 (FU-3198) - the repository's copy names no folder of the platform's own (repo_root stays in the platform's
    #  copy), and the whole tree is scanned once more before it is committed
    _carried116 = json.dumps({k: v for k, v in manifest.items() if k != "repo_root"}, indent=2)
    _refuse_foreign116(vsb_id, _er116.tree_texts(root, {"manifest.json": _carried116}),
                       "nothing was committed and the platform's record of the repository was not updated")
    (root / "manifest.json").write_bytes(_carried116.encode("utf-8"))
    manifest["version_control"] = _version_control_commit(root, vsb_id, "repo", qa)   # W289 — a real commit per generation
    _REPO_STORE.mkdir(parents=True, exist_ok=True)
    atomic_write_json(_REPO_STORE / f"{vsb_id}.manifest.json", manifest)   # W1517 (FU-1916) - written whole by replace
    try:
        biobus.fire_signal("motor", "vsb.repo.generate", f"{vsb.get('name')}: {len(written)} files", 0.6)
    except Exception:
        pass
    return manifest


def _repo_declared_files(vsb_id: str) -> tuple[dict, "Path"]:
    """The manifest and the resolved repo root — or a 404 that distinguishes the two ways there is none.

    P3.7 clause (4) begins here: "no repository generated" and "a repository whose files are gone" are
    different facts, and a reader who sees one message for both cannot tell which. Neither is reported as
    an empty tree.
    """
    p = _REPO_STORE / f"{vsb_id}.manifest.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail=(
            f"No repository has been generated for VSB {vsb_id}. This entity HAS NO REPO - it is not an "
            f"empty one. Generate it with POST /api/v1/vsb/{vsb_id}/repo."))
    manifest = json.loads(p.read_text(encoding="utf-8"))
    root = (_REPO_STORE / vsb_id).resolve()
    if not root.is_dir():
        raise HTTPException(status_code=404, detail=(
            f"VSB {vsb_id} has a repo MANIFEST but its files are not on disk at {root.name}/. That is a "
            f"different fact from having no repo, and neither is an empty tree."))
    return manifest, root


def _repo_resolved_path(vsb_id: str, rel: str) -> "Path":
    """Resolve one repo-relative path, refusing anything the manifest does not declare.

    TWO INDEPENDENT RULES, because either alone is a single point of failure. The manifest's own `tree` is
    the allow-list - the same discipline as the website route's "known pages only" beside it, with the
    repo's declared tree in place of four hardcoded names - AND the resolved path is checked for
    containment regardless, so a symlink or an unexpected spelling that satisfied the first rule still
    cannot reach outside the root.
    """
    manifest, root = _repo_declared_files(vsb_id)
    declared = {str(x) for x in (manifest.get("tree") or [])}
    want = (rel or "").strip().lstrip("/")
    if want not in declared:
        raise HTTPException(status_code=404, detail=(
            f"{want!r} is not a file this repo declares. The manifest's tree is the allow-list: a file "
            f"on disk that the manifest does not list is not part of the repo as recorded. "
            f"{len(declared)} file(s) are declared."))
    fp = (root / want).resolve()
    #  the containment test runs even though the manifest already matched
    if root != fp and root not in fp.parents:
        raise HTTPException(status_code=400, detail=(
            f"{want!r} resolves outside this repo's root, so it is refused regardless of the manifest."))
    if not fp.is_file():
        raise HTTPException(status_code=404, detail=(
            f"{want!r} is declared by the manifest and is NOT on disk. The manifest and the tree "
            f"disagree, which is a fact about this repo rather than a missing file."))
    return fp


@router.get("/{vsb_id}/repo/file")
async def get_vsb_repo_file(vsb_id: str, path: str,
                            user: dict | None = Depends(get_current_user)):
    """§13 — serve ONE file of an entity's repo, as the bytes that are on disk.

    P3.7 clause (1). Owner-scoped like every other repo read. The response carries the path it served and
    the byte count in headers so a caller can check it got what it asked for, and the content type is
    guessed from the suffix with a text default rather than forcing a download.
    """
    _require_vsb_access(vsb_id, user)
    fp = _repo_resolved_path(vsb_id, path)
    data = fp.read_bytes()
    _suffix = fp.suffix.lower()
    _media = {".md": "text/markdown", ".json": "application/json", ".py": "text/x-python",
              ".txt": "text/plain", ".html": "text/html", ".css": "text/css",
              ".js": "text/javascript", ".yml": "text/yaml", ".yaml": "text/yaml",
              ".toml": "text/plain", ".cfg": "text/plain", ".sh": "text/x-shellscript"}.get(
                  _suffix, "application/octet-stream")
    from fastapi.responses import Response as _Resp
    return _Resp(content=data, media_type=_media, headers={
        "X-Repo-Path": fp.name,
        "X-Repo-Bytes": str(len(data)),
        "X-Repo-Basis": ("served from the entity's repo on disk; the manifest's declared tree is the "
                         "allow-list and the resolved path is contained in the repo root"),
    })


@router.get("/{vsb_id}/repo/zip")
async def get_vsb_repo_zip(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """§13 — serve the entity's whole repo as a zip of exactly the files its manifest declares.

    P3.7 clause (1). Built in memory: these repos are a handful of small files, so there is no temporary
    file to clean up and a READ writes nothing to disk. A file the manifest declares but that is missing
    on disk is REPORTED in a header rather than silently omitted - a short archive that looked complete
    would be the quieter defect.
    """
    _require_vsb_access(vsb_id, user)
    #  W650 (FU-687) - a body shipped BEFORE the entity's text changed and its screen failed is still on disk.
    #  Producing a new one is refused; handing out the old one is the same thing leaving by another door.
    _refuse_if_screen_failed(vsb_id, "repository download")
    import io as _io
    import zipfile as _zf
    manifest, root = _repo_declared_files(vsb_id)
    declared = [str(x) for x in (manifest.get("tree") or [])]
    buf, missing, written = _io.BytesIO(), [], 0
    with _zf.ZipFile(buf, "w", _zf.ZIP_DEFLATED) as z:
        for rel in declared:
            fp = (root / rel).resolve()
            if root != fp and root not in fp.parents:
                missing.append(f"{rel} (outside the root)")
                continue
            if not fp.is_file():
                missing.append(rel)
                continue
            z.write(fp, arcname=rel)
            written += 1
    buf.seek(0)
    from fastapi.responses import Response as _Resp
    _slug = str(manifest.get("slug") or vsb_id)
    return _Resp(content=buf.getvalue(), media_type="application/zip", headers={
        "Content-Disposition": f'attachment; filename="{_slug}-repo.zip"',
        "X-Repo-Files": str(written),
        "X-Repo-Declared": str(len(declared)),
        "X-Repo-Missing": ", ".join(missing) if missing else "none",
        "X-Repo-Basis": ("exactly the files the manifest declares, zipped from disk. A declared file that "
                         "is not on disk is named in X-Repo-Missing rather than silently omitted"),
    })


@router.get("/{vsb_id}/repo")
async def get_vsb_repo(vsb_id: str, user: dict | None = Depends(get_current_user)):
    _require_vsb_access(vsb_id, user)   # W295 - owner-scoped read
    """Retrieve the generated repo manifest (tree + per-file bytes + quality record) for a VSB."""
    p = _REPO_STORE / f"{vsb_id}.manifest.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"No repository generated for VSB {vsb_id} yet.")
    m = _manifest_read(p)               # W2704 review 1 - the cockpit's read of the repository names no folder either
    # §13 (W319) — staleness is SURFACED wherever the repo is read (the flag was write-only):
    # the reader always learns whether the shipped body still tracks the living record, and why not.
    sp = _REPO_STORE / f"{vsb_id}.ship.json"
    if sp.exists():
        try:
            s = json.loads(sp.read_text(encoding="utf-8"))
            m["ship_status"] = {"stale": bool(s.get("stale")), "stale_reason": s.get("stale_reason"),
                                "stale_since": s.get("stale_since"), "shipped_at": s.get("shipped_at")}
        except Exception:
            pass
    return m


# ── §13 D1 increment 2 — integrated Website generator (real multi-page static HTML/CSS) ──────────
def _esc(s) -> str:
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


#  W627 (FU-522) - the cross-surface links the web app and phone app carry (relative: siblings in the repo)
#  W655 (FU-635) - THE SURFACES LINK TO EACH OTHER WITH RELATIVE PATHS, right inside a downloaded body and 404 in
#  the platform's own preview. The served copy is rewritten for the preview; the file on disk is not touched.
_PREVIEW_SURFACES = {"../web/index.html": "website", "../webapp/index.html": "webapp", "../mobile/index.html": "mobile"}


def _preview_links(text: str, vsb_id: str, media: str) -> str:
    if media != "text/html":
        return text
    for rel, surface in _PREVIEW_SURFACES.items():
        text = text.replace(f'href="{rel}"', f'href="/api/v1/vsb/{vsb_id}/{surface}/page/index"')
    return text


def _preview_base(text: str, request: "Request", vsb_id: str, surface: str, media: str) -> str:
    """W657 (ledger v15) - served HTML says where its own relative links live. The Genesis page opens a preview
    as a BLOB document, which has no base address: without this, app.js / styles.css / data.json never load
    and the app opens blank. Absolute, because a relative base would resolve against the blob itself."""
    if media != "text/html" or "<base " in text:
        return text
    _base = f'<base href="{str(request.base_url).rstrip("/")}/api/v1/vsb/{vsb_id}/{surface}/page/">'
    _i = text.lower().find("<head>")
    return (text[:_i + 6] + _base + text[_i + 6:]) if _i >= 0 else text


def _preview_name(name: str) -> str:
    """'index.html' is what a relative link and a service worker ask for; the routes knew only 'index'.
    Only the suffix of a known page is dropped - anything else is refused by the caller's allow-list."""
    return name[:-5] if name in ("index.html", "about.html", "solution.html") else name


_SURFACE_LINKS_WEBAPP = ('<nav class="surfaces" data-surfaces="webapp"><a href="../web/index.html">Website</a> · '
                         '<a href="../mobile/index.html">Phone app</a></nav>')
_SURFACE_LINKS_MOBILE = ('<nav class="surfaces" data-surfaces="mobile"><a href="../web/index.html">Website</a> · '
                         '<a href="../webapp/index.html">Web app</a></nav>')


def _website_page(title: str, active: str, body: str, note: str = "") -> str:
    nav = "".join(
        f'<a href="{href}" class="{ "active" if active == key else "" }">{label}</a>'
        for key, href, label in (("index", "index.html", "Home"), ("about", "about.html", "About"),
                                  ("solution", "solution.html", "Solution"),
                                  #  W627 (FU-522) - the three surfaces were unconnected folders labelled
                                  #  'integrated'; each now links the other two (siblings in the repo)
                                  ("webapp", "../webapp/index.html", "Web app"),
                                  ("mobile", "../mobile/index.html", "Phone app")))
    return (f"<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{_esc(title)}</title><link rel=\"stylesheet\" href=\"styles.css\"></head><body>"
            f"<header class=\"nav\"><nav>{nav}</nav></header><main>{body}</main>"
            #  W633 (FU-561) - the footer no longer says 'Living': it ships on bodies that are pending and entities
            #  that do not operate, and the entity's own record carries its status
            f"<footer>VSB IDBO enterprise · generated in-house on Workstation's own AI fabric · "
            f"quality record and compliance screen in the entity repository (compliance/QUALITY.md)."
            #  W670 (ledger v16 R2.8) - what the words on this page are, computed where the copy was chosen
            + (f" {_esc(note)}" if note else "") + "</footer></body></html>")


from agentic_core import design_tokens as _dt2411      # W2411 (G14; P11.19) - the one token source
from agentic_core import facts as _facts1830           # W1830 (G14; P5.10 clause 3) - one source per fact


def _entity_accent(vsb: dict) -> Any:
    """W2411 - the accent the entity's owner set on its record (design.accent), or None."""
    d = vsb.get("design") if isinstance(vsb, dict) else None
    return d.get("accent") if isinstance(d, dict) else None


def _entity_css(vsb: dict) -> str:
    """W2411 - the CSS block a generated surface opens with: the platform's tokens in both schemes, with the
    entity's accent only where it clears its floors (design_tokens.accent_check says why when it does not)."""
    return _dt2411.css_block(_entity_accent(vsb))[0]


def _dt2411_accent(vsb: dict) -> str:
    """W2411 - the light scheme's accent, for the phone app's theme colour and icon (one value only)."""
    return _dt2411.accent_check(_entity_accent(vsb))["light"]["accent"]


def _build_website_files(vsb: dict, copy: dict) -> dict:
    """Build a real, multi-page static website (path -> content) from REAL entity data + in-house copy."""
    name = vsb.get("name") or vsb.get("vsb_id")
    challenge = vsb.get("challenge", "")
    domain, realm = vsb.get("domain", "enterprise"), vsb.get("realm", "enterprise")
    bp = _blueprint(vsb)                     # W301 - canonical accessor (both shapes)
    concept, design, commercial = bp["concept"], bp["design"], bp["commercialisation"]
    hero, about, solution = copy.get("hero", ""), copy.get("about", ""), copy.get("solution", "")
    _note670 = str(copy.get("_template_note") or "")        # W670 (R2.8) - set by the route, empty for any other caller
    challenge = str(challenge or "")
    #  G116 landing (W3467) - the website leaves out what the entity's apps leave out of the record, whoever wrote it
    #  (kits.omit_left_out, the kit's rule as G115b's reviews and G116 review 2 apply it to the pages and data.json):
    #  children named in an adults-only courses entity, clinical content in a care-type one. Text with no such
    #  sentence is unchanged.
    from agentic_core.vbs import kits as _kits116
    challenge, concept, design, commercial, hero, about, solution = (
        _kits116.omit_left_out(vsb, str(t or "")) for t in (challenge, concept, design, commercial, hero, about, solution))
    f: dict = {}
    #  W2411 (G14; P11.19 clause 1): the colours come from the platform's tokens, both schemes, with the entity's accent
    #  where it clears its floors (agentic_core/design_tokens.py); the rules below name no colour
    f["web/styles.css"] = (
        _entity_css(vsb) +
        "*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;"
        "color:var(--ink);background:var(--bg);line-height:1.6}"
        ".nav{border-bottom:1px solid var(--line);padding:14px 24px}.nav nav{display:flex;gap:18px;max-width:980px;margin:0 auto}"
        ".nav a{color:var(--mut);text-decoration:none;font-weight:600;font-size:14px}.nav a.active{color:var(--accent)}"
        "main{max-width:980px;margin:0 auto;padding:32px 24px}"
        ".hero{background:var(--raised);border-radius:18px;padding:48px 32px;margin-bottom:28px}"
        ".hero h1{font-size:34px;margin:0 0 8px}.hero p.tag{font-size:18px;color:var(--accent);font-weight:700;margin:0 0 12px}"
        ".meta{color:var(--mut);font-size:13px}h2{margin-top:28px}section p{color:var(--ink)}"
        ".cta{display:inline-block;margin-top:18px;background:var(--accent);color:var(--accent-ink);padding:10px 18px;border-radius:10px;"
        "text-decoration:none;font-weight:700}footer{max-width:980px;margin:24px auto;padding:16px 24px;color:var(--mut);"
        "font-size:12px;border-top:1px solid var(--line)}")
    f["web/index.html"] = _website_page(name, "index",
        f"<div class=\"hero\"><p class=\"tag\">{_esc(hero) or 'A living, intelligently autonomous enterprise'}</p>"
        f"<h1>{_esc(name)}</h1><p>{_esc(challenge)}</p>"
        f"<p class=\"meta\">Domain: {_esc(domain)} · Realm: {_esc(realm)}</p>"
        f"<a class=\"cta\" href=\"solution.html\">See the solution →</a></div>"
        #  W2704 review 2 (an adviser demo) - the website's sections end a sentence whole, as the plan does: the seeded
        #  site's "What we do" ended "...nothing is baked that ha" (a cut at 600 characters)
        f"<section><h2>What we do</h2><p>{_esc(cut_whole(about or concept or challenge, 600))}</p></section>",
        note=_note670)
    f["web/about.html"] = _website_page(f"About — {name}", "about",
        f"<h1>About {_esc(name)}</h1>"
        #  W670 (ledger v16 R2.6) - A HEADING IS PRINTED OVER TEXT, NEVER OVER NOTHING. The problem statement was
        #  printed under "Concept" when no concept existed, and two headings stood over empty paragraphs.
        + (f"<section><h2>Concept</h2><p>{_esc(cut_whole(concept, 900))}</p></section>" if concept.strip() else
           f"<section><h2>The problem</h2><p>{_esc(cut_whole(challenge, 900))}</p></section>" if challenge.strip() else "")
        + (f"<section><h2>Our approach</h2><p>{_esc(cut_whole(about, 900))}</p></section>" if about.strip() else "")
        + (f"<section><h2>Commercialisation</h2><p>{_esc(cut_whole(commercial, 600))}</p></section>"
           if commercial.strip() else ""),
        note=_note670)
    f["web/solution.html"] = _website_page(f"Solution — {name}", "solution",
        f"<h1>The Solution</h1>"
        f"<section><h2>Overview</h2><p>{_esc(cut_whole(solution, 900))}</p></section>"
        + (f"<section><h2>Design &amp; delivery</h2><p>{_esc(cut_whole(design, 900))}</p></section>" if design.strip() else "")
        + _website_offer(vsb)
        + f"<a class=\"cta\" href=\"index.html\">← Back home</a>",
        note=_note670)
    return f


def _website_offer(vsb: dict) -> str:
    """G114 (FU-3181) - the website states the business's own offer as its apps do: read ONLY through kits.offer_for
    (the owner's own record read again under today's rules: a price only where the owner approved it, no testimonial
    or claimed figure, no payment), never from the offer record directly. Nothing is shown before the owner records
    an offer."""
    from agentic_core.vbs import kits as _k
    o = _k.offer_for(vsb)
    if not o.get("recorded") or not (o.get("items") or o.get("terms")):
        return ""
    rows = "".join(
        f"<li><strong>{_esc(i['name'])}</strong>"
        + (f" - {_esc(i['description'])}" if i.get("description") else "")
        + (f" <span class=\"meta\">{_esc(i['terms'])}</span>" if i.get("terms") else "")
        + f"<br><span class=\"meta\">{_esc(i['price'] or i['price_note'])}</span></li>" for i in o.get("items") or [])
    return ("<section><h2>What we offer</h2>" + (f"<ul>{rows}</ul>" if rows else "")
            + (f"<p>{_esc(cut_whole(o['terms'], 600))}</p>" if o.get("terms") else "")
            + f"<p class=\"meta\">{_esc(o.get('payment') or _k.PAYMENT_NONE)}</p></section>")


def _prose_clean(text: str, one_line: bool = False) -> str:
    """§13 (W315) — shipped PUBLIC copy is prose: the native floor's scaffold artifacts
    (provenance markers, markdown headings, code fences, engine labels) are filtered before copy
    lands on a public surface. Honest: only formatting scaffold is removed, never content.
    W331 CI fix: the provenance marker `_[…]_` can also appear INLINE at the end of a content
    line (line-start filtering alone let it leak onto a shipped page on CI) — inline markers
    are stripped too."""
    import re as _re
    lines = []
    for line in (text or "").splitlines():
        # strip inline provenance markers FIRST so a content line that merely CARRIES a marker
        # keeps its prose (dropping the whole line would lose real copy). W331 CI round 2: the
        # marker can arrive TRUNCATED (no closing bracket — a memory excerpt cut mid-marker),
        # so the closing "]" is optional.
        s = _re.sub(r"_\[[^\]\n]*\]?_?", "", line.strip()).strip()
        low = s.lower()
        if (not s or s.startswith(("#", "```", ">"))
                or "native structured engine" in low or low.startswith("[engine")):
            continue
        s = s.lstrip("-*• ").strip("*_").strip()
        if s:
            lines.append(s)
    if one_line:
        return (lines[0] if lines else "")[:160]
    return "\n\n".join(lines)


# §13 (W355) — the native floor emits a STRUCTURED FRAME, not marketing prose: its narration
# lines ('The request concerns:', 'Workstation composes a structured response…', 'Route richer
# generation…', 'Iterate via the orchestrator's cascade…', 'Validate the structured outputs…')
# are legitimate structured output but must NEVER ship as a public page's copy. The W315/W331
# scrubs only removed markers/headings; these plain-prose narration lines passed straight through.
_FLOOR_NARRATION = (
    "the request concerns", "workstation composes a structured response",
    "route richer generation", "iterate via the orchestrator", "validate the structured outputs",
    "native approach", "process-intelligence and knowledge for the agent", "record outcomes to",
    "plain-prose paragraphs", "the stated domain", "no headings", "no markdown",
    #  W1731 (FU-1950) - the floor's next steps, reworded for a person, are still the floor's narration
    "check the outline above against", "ask again when a model is serving", "record what you decide for",
)


def _looks_like_floor(text: str) -> bool:
    low = (text or "").lower()
    return any(m in low for m in _FLOOR_NARRATION)


def _is_grounded(text: str, source: str, need: int = 2) -> bool:
    """§13 (W356) — cheap groundedness check: the shipped copy must share real terms with the
    entity's OWN challenge/concept, so a fluent-but-unrelated hallucination (the live model wrote
    domain-registration copy for a pharmacy-stock venture) is caught. Token overlap ≥ need."""
    import re as _re
    stop = {"the", "and", "for", "with", "that", "this", "from", "your", "have", "will",
            "our", "we", "a", "an", "to", "of", "in", "is", "it", "on", "as", "at", "by"}
    def toks(t):
        return {w for w in _re.findall(r"[a-z]{4,}", (t or "").lower()) if w not in stop}
    src = toks(source)
    if not src:
        return True   # nothing to ground against — don't reject
    return len(toks(text) & src) >= min(need, len(src))


def _cut_at_word(text, limit):
    """P3.30 (ledger v13 R2[7]) - the longest prefix of `text` that ends at a word and is no longer than
    `limit`, marked as cut. The website tagline was `subject[:120]`: a public page whose headline stopped
    in the middle of a word with nothing to show the sentence went on. A text that fits is returned as it
    is; a single word longer than the limit is cut hard, because there is no word boundary to cut at."""
    t = str(text or "")
    if len(t) <= limit:
        return t
    head = t[:limit + 1]
    spaces = [i for i, ch in enumerate(head) if ch.isspace()]
    cut = head[:spaces[-1]] if spaces else t[:limit]
    return cut.rstrip(" ,;:—-") + "…"


def cut_whole(text, limit):
    """W2704 (an adviser demo) - the longest prefix of `text` no longer than `limit` that ENDS A SENTENCE (a full stop,
    question or exclamation mark before a space or the end). The plan's opening and the website cut a text at a count
    of characters ("...no rea.", "A demo exam"); a sentence now ends whole. With no sentence end inside the limit, the
    cut is _cut_at_word's (at a word, marked with an ellipsis); a text that fits is returned as it is."""
    import re as _re
    t = str(text or "").strip()
    if len(t) <= limit:
        return t
    ends = [m.end() for m in _re.finditer(r"[.!?](?=\s)", t[:limit + 1])]
    return t[:ends[-1]] if ends else _cut_at_word(t, limit)


def ended(text) -> str:
    """W2704 - `text` closed with a full stop unless it already ends a sentence (or is marked as cut)."""
    t = str(text or "").rstrip()
    return t if not t or t.endswith((".", "!", "?", "…")) else t + "."


def _as_idea(subj: str) -> str:
    """W2704 - an idea quoted mid-sentence: its first word lower-cased when it is an article ("A home bakery" reads
    "a home bakery" after "one idea:"); any other first word (a name, an acronym) is kept as written."""
    for art in ("A ", "An ", "The "):
        if subj.startswith(art):
            return art.lower() + subj[len(art):]
    return subj


def _entity_fallback_copy(name: str, challenge: str, concept: str, kind: str) -> str:
    """§13 (W355/W356) — deterministic, TRUTHFUL public copy built from the entity's own data,
    used whenever the model can't be trusted for a public page (floor-served, ungrounded, or
    narration-laden). Honest and on-topic by construction — never fabricated, never off-subject."""
    subj = (challenge or concept or f"{name}'s mission").strip().rstrip(".")
    if kind == "hero":
        return f"{name} — {_cut_at_word(subj, 120)}"
    if kind == "about":
        #  W2704 - the idea read as one ("addressing A home bakery" read as a typo), each sentence ended whole
        base = f"{name} is built on one idea: {_as_idea(subj)}."
        return base + (f" Its approach: {ended(cut_whole(concept, 400))}" if concept.strip() else "")
    return (f"{name} exists for one idea: {_as_idea(subj)}. "
            + (ended(cut_whole(concept, 400)) if concept.strip()
               #  W630 (FU-549) - with no concept recorded nothing was designed; this claimed delivery
               else "content pending the owned model — this enterprise has not yet composed its own solution."))


def _rescreen_after_founder_text(vsb_id: str) -> dict:
    """W735 (FU-938) - the founder's text is SCREENED when it is saved. It was saved and the repository marked
    stale, and the screen ran only on the heartbeat's rotation, so ship, website and archive could leave on a
    verdict that predated the text. The same writer the rotation and the first screen use runs here; the ship
    doors read its verdict. A screen may refuse and never clears: a verdict that is not 'fail' says nothing more."""
    try:
        from agentic_core.organism.heartbeat import screen_living_vsb
        _s = screen_living_vsb(vsb_id)
    except Exception as _exc:                       # noqa: BLE001 - said, never swallowed
        return {"screened": False, "overall": None,
                "basis": f"NOT SCREENED: the screen could not run ({_exc.__class__.__name__}); the ship doors "
                         f"read the last verdict on record"}
    if _s is None:
        return {"screened": False, "overall": None,
                "basis": "NOT SCREENED: the entity is not on the living roster, so there is no history to record "
                         "a verdict in"}
    if _s.get("history_unavailable"):
        return {"screened": False, "overall": None,
                "basis": f"NOT RECORDED: the compliance history could not be read whole ({_s['history_unavailable'][:120]}), "
                         f"so the ship doors refuse until it can"}
    return {"screened": True, "overall": _s.get("overall"), "regression": bool(_s.get("regression")),
            "basis": (f"screened on saving: {_s.get('overall')}" + (" - the ship, the website, the web app and the "
                      "phone app now refuse until the text no longer fails" if _s.get("overall") == "fail" else
                      " (a word-list screen: it can refuse; it has not assessed the enterprise)"))}


def _refuse_if_screen_failed(vsb_id: str, what: str) -> None:
    """Owner ruling 2026-10-10 (FU-687) - NOTHING THE §11 SCREEN FAILS LEAVES THE PLATFORM UNREAD.

    The doors that create an entity register it and HOLD its economy when its screen fails (that stays, by the
    same ruling). A held entity could still be given a website, a web app and a phone app, and be shipped: the
    audit shipped an online casino's repository with compliance 'fail' on four surfaces. Ship and the three
    public surfaces now refuse while the entity's LATEST screen is 'fail'.

    WHAT THIS IS AND IS NOT: the screen is a word list. It can refuse; it has not assessed the enterprise, and
    the refusal says so. A screen that is 'review' or absent refuses nothing here. A history that cannot be
    READ is a different case and does stop the ship (503, standing unknown). It clears when the entity's own text changes
    and the next screen (the heartbeat's rotation, or any writer that re-screens) no longer fails.
    """
    from agentic_core.config import StoreUnavailable
    try:
        from agentic_core.economy import living_vsbs as _lv
        _h = (_lv._history().get(vsb_id) or {})
    except StoreUnavailable as _su:
        #  AN UNREADABLE HISTORY IS NOT A CLEAN ONE (W472: a history read as {} once lifted every FAIL hold).
        #  The entity's standing is unknown, so nothing leaves until the record can be read.
        raise HTTPException(status_code=503, detail={
            "error": "compliance_standing_unknown", "refused": what,
            "note": (f"NOT DONE: the compliance history could not be read ({str(_su)[:120]}), so whether this "
                     f"entity's latest §11 screen failed is unknown and its {what} is not produced. Nothing "
                     f"was cleared and nothing was refused on a verdict.")})
    if _h.get("overall") != "fail":
        return
    _failed = [str(v.get("framework")) for v in (_h.get("verdicts") or [])
               if isinstance(v, dict) and v.get("status") == "fail"]
    raise HTTPException(status_code=409, detail={
        "error": "compliance_fail_hold",
        "refused": what,
        "failed_frameworks": _failed,
        "screened_at": _h.get("last_at") or _h.get("screened_at"),
        "note": (f"NOT DONE: this entity's latest §11 screen is 'fail', so its {what} is refused (Owner ruling "
                 f"2026-10-10). The screen is a word list: it matched a term it refuses and has not assessed "
                 f"the enterprise. Change the entity's own text so the screen no longer fails, or take it to "
                 f"the Owner. The entity stays registered and its economy stays held."),
    })


@router.post("/{vsb_id}/website")
async def generate_vsb_website(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """§13 (D1 increment 2) — generate the VSB's integrated WEBSITE: a real, multi-page static HTML/CSS
    site built from the entity's data + in-house copy, written into the repo's `web/` dir, QMS-gated +
    compliance-screened + document-controlled. HONEST: a static info/marketing site (real HTML/CSS) — NOT
    a running web app (increment 3) and not deployed/hosted."""
    vsb = _require_vsb_access(vsb_id, user)
    _refuse_if_screen_failed(vsb_id, "website")      # W650 (FU-687, Owner ruling 2026-10-10)
    _refuse_pending_name(vsb)   # W450 — no public surface under a pending working name
    _refuse_gated(vsb, "website")   # W452 (refuter F3) — the ship's parts honour the gate as the ship does
    name, challenge, domain = vsb.get("name"), vsb.get("challenge", ""), vsb.get("domain", "enterprise")
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this entity's website", "vsb_copy", ("the entity's name", name),
                           ("the problem its founder stated", challenge))
    concept = _blueprint(vsb)["concept"]     # W301 - canonical accessor (both shapes)
    prov: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}
    #  W670 (ledger v16 R2.8) - WHICH PATH EACH BLOCK OF COPY TOOK: "composed" (a model's text, accepted) or
    #  "frame" (the entity's own problem statement in a fixed sentence). It was decided below and recorded nowhere.
    copy_basis: dict = {}

    # §13 (W355/W356) — public copy is GROUNDED and FLOOR-SAFE: every prompt carries the entity's
    # real challenge + concept, and generated text is accepted for a public page ONLY when it was
    # model-served, carries no floor narration, and genuinely overlaps the entity's own subject.
    # Otherwise it falls back to deterministic entity-data copy (truthful + on-topic by
    # construction) — the audit found the floor's structured frame AND a live hallucination (an
    # unrelated business) shipping on public pages with qms_gate_passed=true.
    _ground_src = f"{challenge} {concept}"

    async def _public_copy(prompt: str, kind: str, one_line: bool = False) -> str:
        # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
        _owner_id = user.get("username") if isinstance(user, dict) else None
        #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the entity's public copy, of its domain
        from agentic_core.ai import data_class as _dc1754
        with _dc1754.by_rule([domain], prompt):
            m = await gateway.query_meta(prompt, agent="vsb-website", augment=False, owner_id=_owner_id,   # W332 — no cross-request recall
                                         user_text=(challenge or None))   # W651 (FU-675) - what the founder wrote
        sb = m.get("served_by", "native")
        prov["served_by"][sb] = prov["served_by"].get(sb, 0) + 1
        prov["any_external"] = prov["any_external"] or bool(m.get("is_external"))
        cleaned = _prose_clean((m.get("output", "") or "").strip(), one_line=one_line)
        trustworthy = (sb != "native" and cleaned and not _looks_like_floor(cleaned)
                       and _is_grounded(cleaned, _ground_src))
        copy_basis[kind] = "composed" if trustworthy else "frame"
        if trustworthy:
            return cleaned
        return _entity_fallback_copy(name, challenge, concept, kind)

    copy = {
        "hero": await _public_copy(
            f"Write ONE compelling website hero tagline (max 16 words, no quotes, one line) for "
            f"'{name}', a {domain}-sector venture solving: {challenge}. Concept: {concept[:300]}.",
            "hero", one_line=True),
        "about": await _public_copy(
            f"Write 2 short plain-prose paragraphs of website 'About' copy for '{name}', a "
            f"{domain}-sector venture solving: {challenge}. Concept: {concept[:500]}. "
            f"Ground every sentence in that mission. No headings, no markdown.", "about"),
        "solution": await _public_copy(
            f"Write 2 short plain-prose paragraphs of website 'Solution' copy for '{name}' "
            f"addressing: {challenge}. Concept: {concept[:400]}. No headings, no markdown.",
            "solution"),
    }
    _framed670 = sorted(k for k, v in copy_basis.items() if v == "frame")
    _composed670 = sorted(k for k, v in copy_basis.items() if v == "composed")
    copy["_template_note"] = (
        "This site uses the platform's standard three-page layout, the same for every entity. "
        + ("Its wording is the problem statement recorded on this entity, set in a fixed sentence frame; "
           "no copy was written for it."
           if not _composed670 else
           "Copy was written in-house for: " + ", ".join(_composed670)
           + ("; the recorded problem statement in a fixed sentence frame for: " + ", ".join(_framed670) + "."
              if _framed670 else ".")))
    files = _build_website_files(vsb, copy)
    # §13 (W331) — the no-scaffold invariant is enforced AT THE SURFACE, whatever field a marker
    # leaks through (CI caught a truncated `_[…` fragment arriving via a memory excerpt inside
    # floor copy — a path no per-field cleaning anticipates): no shipped public page ever carries
    # provenance markers or the engine label. Only scaffold artifacts are removed, never content.
    import re as _re2
    for _p in list(files):
        if _p.endswith(".html"):
            _h = _re2.sub(r"_\[[^\]\n]*\]?_?", "",
                          files[_p]).replace("Native Structured Engine", "")
            # W355 — drop any floor-narration sentence that reached a page through any builder
            for _m in _FLOOR_NARRATION:
                _h = _re2.sub(r"[^<>.]*" + _re2.escape(_m) + r"[^<>]*\.?", "", _h, flags=_re2.I)
            # W434 — this sweep and `_public_prose` were two DIVERGENT scrubbers for one problem,
            # and the website got the weaker one. Measured on a live entity's published pages:
            # `_Acting as: IDBO Design & Development engine._` appeared 3x on /about and 2x on
            # /solution, alongside raw `## INKASHAF` cascade headings — none of which this sweep
            # matches. A founder's PUBLIC website was showing visitors the engine's internal
            # scaffold. Run the stronger scrubber too rather than teaching this one the same
            # patterns a second time; two scrubbers that must be kept in sync will drift again.
            _h = _public_prose(_h)
            # W434 — and the raw cascade headings. `_public_prose` deliberately leaves markdown
            # alone because the app-data path renders it, but on a PUBLIC HTML page a literal
            # "## INKASHAF" is scaffold, not content. Measured on live pages: 10 such headings on
            # /about, 6 on /solution. Strip the marker, keep the words after it — the heading text
            # is often a real section name the visitor should see.
            _h = _re2.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", _h)
            files[_p] = _h
    from agentic_core.vbs.quality import assure_delivery
    combined = "\n".join(c for p, c in files.items() if p.endswith(".html"))
    qa = await assure_delivery(combined, ["About", "Solution", "What we do"], label="vsb_website",
                               served_by=prov["served_by"])

    root = _REPO_STORE / vsb_id
    written = []
    for path, content in files.items():
        fp = root / path
        fp.parent.mkdir(parents=True, exist_ok=True)
        #  W656 (ledger v15 R2.6) - THE BYTES COUNTED ARE THE BYTES WRITTEN. write_text turned each newline into
        #  CR LF on Windows, so the file was larger than the figure recorded for it one line below.
        _data = content.encode("utf-8")
        fp.write_bytes(_data)
        written.append({"path": path, "bytes": len(_data)})
    manifest = {
        "vsb_id": vsb_id, "name": name, "kind": "static_website",
        "pages": [w for w in written if w["path"].endswith(".html")],
        "assets": [w for w in written if not w["path"].endswith(".html")],
        "page_count": sum(1 for w in written if w["path"].endswith(".html")),
        "file_count": len(written),        # W627 (FU-522) - the ship manifest read page_count as files
        "total_bytes": sum(w["bytes"] for w in written),
        "nav": [{"label": "Home", "href": "index.html"}, {"label": "About", "href": "about.html"},
                {"label": "Solution", "href": "solution.html"}],
        "entry": "web/index.html", "preview": f"/api/v1/vsb/{vsb_id}/website/page/index",
        "repo_root": str(root), "quality_assurance": qa, "ai_provenance": prov, "posture": "in-house-first",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": ("Static website (real HTML/CSS) on the platform's standard layout, filled in-house from the VSB entity, written "
                 "into the repo's web/ dir. Static info site — NOT a running web app (increment 3), not "
                 "deployed/hosted."),
        "copy_basis": dict(copy_basis), "template_note": copy["_template_note"],     # W670 (R2.8) - new fields
    }
    #  G116 (FU-3198) - the repository's copy names no folder of the platform's own: repo_root stays in the platform's
    #  copy and the response
    atomic_write_json(root / "web" / "site.json", {k: v for k, v in manifest.items() if k != "repo_root"})   # W1517 (FU-1916) - written whole by replace
    _REPO_STORE.mkdir(parents=True, exist_ok=True)
    manifest["version_control"] = _version_control_commit(root, vsb_id, "website", qa)   # W289
    manifest["manifest_history"] = _manifest_history(vsb_id, "website")
    atomic_write_json(_REPO_STORE / f"{vsb_id}.website.json", manifest)   # W1517 (FU-1916) - written whole by replace
    try:
        biobus.fire_signal("motor", "vsb.website.generate", f"{name}: {manifest['page_count']} pages", 0.6)
    except Exception:
        pass
    return manifest


#  W2704 (an adviser demo) - A READ OF A MANIFEST NAMES NO FOLDER OF THE MACHINE. The kept manifest records repo_root,
#  the entity repository's absolute folder (its writers and the ship read it from the record on disk); the page's read
#  of the website, the web app and the phone app returned it too, a full local path in a browser. It is left out of
#  those three answers; the record on disk is unchanged
MACHINE_PATH_KEYS = ("repo_root",)


def _manifest_read(p) -> dict:
    """W2704 - a kept manifest as a page reads it: every field but the machine's own folder."""
    m = json.loads(p.read_text(encoding="utf-8"))
    return {k: v for k, v in m.items() if k not in MACHINE_PATH_KEYS} if isinstance(m, dict) else m


@router.get("/{vsb_id}/website")
async def get_vsb_website(vsb_id: str, user: dict | None = Depends(get_current_user)):
    _require_vsb_access(vsb_id, user)   # W295 - owner-scoped read
    """Retrieve the generated website manifest (pages · nav · quality record · preview link)."""
    p = _REPO_STORE / f"{vsb_id}.website.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"No website generated for VSB {vsb_id} yet.")
    return _manifest_read(p)


@router.get("/{vsb_id}/website/page/{name}", response_class=HTMLResponse)
async def get_vsb_website_page(vsb_id: str, name: str, request: Request,
                               user: dict | None = Depends(get_current_user)):
    _require_vsb_access(vsb_id, user)   # W295 - owner-scoped read
    """Serve a generated website page (real HTML) for preview. Known pages only (no path traversal)."""
    #  the page links its stylesheet as "styles.css"; this route knew it only as "styles" (W655 - READ AT APPLY:
    #  drive the preview and confirm the stylesheet request was a 404 before this, and say so in the commit)
    name = "styles" if name == "styles.css" else _preview_name(name)
    if name not in {"index", "about", "solution", "styles"}:
        raise HTTPException(status_code=404, detail="Unknown page.")
    fname = "styles.css" if name == "styles" else f"{name}.html"
    fp = _REPO_STORE / vsb_id / "web" / fname
    if not fp.exists():
        raise HTTPException(status_code=404, detail=f"Website not generated for VSB {vsb_id} yet.")
    media = "text/css" if name == "styles" else "text/html"
    return HTMLResponse(_preview_base(_preview_links(fp.read_text(encoding="utf-8"), vsb_id, media),
                                      request, vsb_id, "website", media), media_type=media)


# ── §13 D1 increment 3 — interactive Web app generator (real client-side vanilla JS) ─────────────
# A genuine, data-driven, client-side interactive app (HTML + CSS + vanilla JS + data.json) — runs
# directly in a browser, no build step. HONEST: a client-side app, NOT a server/backend app, not deployed.
_WEBAPP_APP_JS = r"""(async function () {
  const app = document.getElementById('app');
  let d = {};
  try { d = await (await fetch('data.json')).json(); } catch (e) { app.innerHTML = '<p>Could not load data.</p>'; return; }
  const tabs = [
    { id: 'overview', label: 'Overview' },
    { id: 'plan', label: 'Business Plan' },
    { id: 'org', label: 'Organisation' },
    { id: 'resources', label: 'Resources' },
  ];
  let active = 'overview', filter = '';
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const title = (k) => k.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
  function section(id) {
    if (id === 'overview') return '<p class="muted" id="template-note">' + esc(d.template_note || '') + '</p><h2>' + esc(d.name) + '</h2><p class="muted">' + esc(d.domain) + ' · ' + esc(d.realm || '') + '</p><p>' + esc(d.challenge) + '</p><p>' + esc(d.concept || '') + '</p>';
    if (id === 'plan') { const bp = d.business_plan || {}; return '<h2>Business Plan</h2>' + ['executive_summary', 'concept', 'problem_statement', 'vision', 'mission', 'strategy'].map((k) => bp[k] ? '<h3>' + title(k) + '</h3><p>' + esc(bp[k]) + '</p>' : '').join(''); }
    if (id === 'org') return '<h2>Organisation</h2><p>Chief → Board → AI CEO → C-Suite → Centres of Excellence → Build-to-Order</p><h3>AI CEO</h3><p class="muted" id="ceo-basis">' + esc((d.organisation || {}).ceo_basis || '') + '</p><pre>' + esc(JSON.stringify((d.organisation || {}).ceo || {}, null, 2)) + '</pre>';
    if (id === 'resources') { const list = (d.resources || []).filter((r) => String(r).toLowerCase().includes(filter.toLowerCase())); return '<h2>Resources</h2><input id="rfilter" placeholder="Filter resources…" value="' + esc(filter) + '"><ul>' + (list.map((r) => '<li>' + esc(r) + '</li>').join('') || '<li class="muted">No resources.</li>') + '</ul>'; }
    return '';
  }
  function render() {
    app.innerHTML = '<header><h1>' + esc(d.name) + '</h1><nav>' + tabs.map((t) => '<button data-tab="' + t.id + '" class="' + (t.id === active ? 'active' : '') + '">' + t.label + '</button>').join('') + '</nav></header><div class="content">' + section(active) + '</div><footer>' + esc(d.footer_note || 'Standard app template, generated in-house · quality record and compliance screen in the entity repository.') + '</footer>';
    app.querySelectorAll('nav button').forEach((b) => b.onclick = () => { active = b.dataset.tab; render(); });
    const rf = document.getElementById('rfilter');
    if (rf) rf.oninput = () => { filter = rf.value; const pos = rf.selectionStart; render(); const nf = document.getElementById('rfilter'); if (nf) { nf.focus(); nf.setSelectionRange(pos, pos); } };
  }
  render();
})();
"""


def _public_prose(text: str) -> str:
    """§13 (W376) — make entity prose fit for a SHIPPED surface.

    The website's builder scrubs its own HTML (W355/W356), but the Web app and Phone app render
    prose from `data.json`, which came straight from the stored blueprint. Result: a VSB's public
    web app displayed the engine's internal scaffolding to end users — the provenance marker, an
    "_Acting as: <role>._" line, and floor sentences like
    "Native structured content for 'X', grounded in: <challenge> (domain: <d>)."
    Found by opening a generated app and LOOKING at it: every automated check passed, because the
    files served 200 with real bytes.

    Strips those markers and floor sentences and collapses the whitespace they leave. Prose that is
    genuinely the entity's own survives untouched.
    """
    import re as _re
    if not text:
        return ""
    out = _re.sub(r"_\[[^\]\n]*\]?_?", " ", text)            # _[provenance marker]_
    #  W650 (FU-626) - both openings of the engine's role line, old and new, read from the engine's own tuple
    from agentic_core.ai.native.engine import ROLE_LEAD_OPENINGS as _role_openings
    out = _re.sub(r"(?:" + "|".join(_re.escape(o) for o in _role_openings) + r")[^_\n]*_", " ", out)
    # consume the WHOLE floor sentence, not just its opening clause — removing only the first half
    # left a dangling "grounded in: …", which still reads as machine scaffolding on a public page
    # Generalised rather than enumerated: the floor emits several sibling phrasings — "Native
    # structured content for 'X', grounded in: …", "Native structured synthesis grounded in the
    # input's salient terms: …" — and matching them one at a time is whack-a-mole that loses to the
    # next variant. Any sentence that opens with "Native structured …" is engine narration.
    out = _re.sub(r"Native structured[^.\n]*\.?", " ", out, flags=_re.I)
    out = _re.sub(r"(?m)^\s*grounded in:[^.\n]*\.?", " ", out, flags=_re.I)
    out = out.replace("Native Structured Engine", " ")
    for _m in _FLOOR_NARRATION:
        out = _re.sub(r"[^.\n]*" + _re.escape(_m) + r"[^.\n]*\.?", " ", out, flags=_re.I)
    out = _re.sub(r"[ \t]{2,}", " ", out)
    out = _re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def _entity_appdata(vsb: dict) -> dict:
    """The entity's data shaped as the client-app data source (shared by the Web app + Phone app)."""
    name = vsb.get("name") or vsb.get("vsb_id")
    domain, realm = vsb.get("domain", "enterprise"), vsb.get("realm", "enterprise")
    challenge = vsb.get("challenge", "")
    concept = _blueprint(vsb)["concept"]     # W301 - canonical accessor (both shapes)
    ns = vsb.get("native_swarm") or {}
    roles = []
    if isinstance(ns, dict):
        for s in (ns.get("stages") or []):
            if isinstance(s, dict) and s.get("role"):
                roles.append(s["role"])
        roles += [str(o) for o in (ns.get("org") or []) if o]
    if not roles:
        roles = ["AI CEO", "C-Suite", "Centres of Excellence", "Build-to-Order", "Cognitive Cascade", "Genesis"]
    # W376 — scrub BEFORE truncating: these strings are rendered verbatim by the Web app and the
    # Phone app, which are public surfaces exactly like the website.
    concept = _public_prose(concept)
    challenge = _public_prose(challenge)
    out = {
        "name": name, "domain": domain, "realm": realm, "challenge": challenge,
        "concept": concept[:1500],
        #  W615 (FU-486) — vision / mission only when the Owner wrote them; the problem statement is named as one
        "business_plan": {"executive_summary": (concept or challenge)[:600], "concept": concept[:800],
                          "problem_statement": challenge,
                          **{k: _public_prose(v)[:300] for k, v in _owner_written(vsb).items() if not k.startswith("_")}},
        #  ledger v17 R2.1 - what the CEO is handed NOW, with the sentence saying what it is (never the marker)
        "organisation": {"ceo": _ceo_handed(vsb)["value"] or {}, "ceo_kind": _ceo_handed(vsb)["kind"],
                         "ceo_basis": _ceo_handed(vsb)["note"].strip("_"), "board": vsb.get("board") or {}},
        "resources": roles[:24],
        #  W618 (FU-484, M2 v8 R2.4) — the web and phone apps are ONE fixed template, byte-identical across
        #  entities apart from this data file, and they display the entity's own plan record; none of the
        #  solution is delivered through them. The app now says so on its first screen.
        "template_note": ("This app is the platform's standard template: it displays this entity's plan record "
                          "(overview, plan, organisation, resources) and is the same app for every entity. It "
                          "does not deliver the solution itself."),
        #  ledger v17 R2.2 - the footer called every entity a "Living VSB IDBO web app" (on the phone app too),
        #  beside a record saying it is not yet operating. The entity's DERIVED status is printed instead, as it
        #  stood when this file was generated, and the footer names no kind of app.
        "entity_status": _autonomy_phrase(vsb),
        "footer_note": (f"Entity status when this app was generated — {_autonomy_phrase(vsb)}. Standard app "
                        f"template, generated in-house · quality record and compliance screen in the entity "
                        f"repository."),
        **_kit_appdata(vsb),
    }
    #  G116 review 2 - data.json is served beside the kit's page, so it leaves out what the page leaves out of the
    #  record whoever wrote it: children named in an adults-only courses app, clinical content in a care-type app
    from agentic_core.vbs import kits as _kits
    return _kits.omit_left_out(vsb, out)


def _kit_appdata(vsb: dict) -> dict:
    """G115a (FU-3155..FU-3158) - the entity's archetype and, for a built kit, its modules from the entity's own
    record (agentic_core/vbs/kits.py). A built kit's app is the business's own, so it no longer calls itself the
    standard template; any other archetype's app still does, and its coverage record says what is missing."""
    from agentic_core.vbs import kits as _kits
    kit = _kits.kit_for(vsb)
    out: dict = {"kit": kit}
    if kit["built"]:
        out["template_note"] = (f"This app is {vsb.get('name') or vsb.get('vsb_id')}'s own: its "
                                f"{kit['archetype']['value'].replace('_', ' ')} modules, filled from the business's "
                                f"own record (a sentence its owner has not approved is marked as a draft). "
                                + kit["archetype_note"] + " " + _kits.STORE_STATEMENT)
        out["footer_note"] = (f"Entity status when this app was generated — {_autonomy_phrase(vsb)}. Generated "
                              f"in-house from this business's record · its coverage record is in the entity "
                              f"repository.")
    return out


def _kit_files(vsb: dict, folder: str, appdata: dict, head: str, links: str, phone: bool) -> dict:
    """G115a - a built kit's page and script for one surface folder (the same generator, the kit's runtime)."""
    from agentic_core.vbs import kits as _kits
    return {f"{folder}/index.html": _kits.kit_index(head, appdata, links, phone), f"{folder}/kit.js": _kits.KIT_JS}


def _kit_written(vsb: dict, vsb_id: str, root, surface: str) -> dict:
    """G115a (FU-3159) - coverage measured from the bytes just written, kept beside the app and in the platform's
    per-entity record (written whole by replace)."""
    from agentic_core.vbs import kits as _kits
    cov = _kits.measure(root, surface, vsb)
    cov["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    atomic_write_json(root / surface / "coverage.json", cov)
    _p = _REPO_STORE / f"{vsb_id}.app_coverage.json"
    try:
        _all = json.loads(_p.read_text(encoding="utf-8")) if _p.exists() else {}
    except (OSError, ValueError):
        _all = {}
    if not isinstance(_all, dict):
        _all = {}
    _all = {k: v for k, v in _all.items() if k in ("webapp", "mobile")}
    _all[surface] = cov
    _REPO_STORE.mkdir(parents=True, exist_ok=True)
    atomic_write_json(_p, _all)
    return cov


def _kit_qa_coverage(manifest: dict) -> None:
    """G115b (FU-3180) - the app's quality record carries its workflow coverage as measured from the written page: it
    passes only when every module its archetype requires exists in the page. Said, never assumed: the content gate's
    own score is not changed by it."""
    cov = manifest.get("coverage") or {}
    qa = manifest.get("quality_assurance")
    if isinstance(qa, dict) and cov:
        qa["workflow_coverage"] = {"covered": cov.get("covered"), "missing": list(cov.get("missing") or []),
                                   "passed": bool(cov.get("required")) and not cov.get("missing"),
                                   "archetype": cov.get("archetype"), "measured_by": cov.get("measured_by"),
                                   "basis": ("measured from the bytes written (agentic_core/vbs/kits.py measure); "
                                             "an archetype with no kit, or a kit missing a module, does not pass")}
        #  G136b (FU-3183) - and the coverage gates the content score: a required module missing holds the gate
        from agentic_core.vbs.quality import gate_on_workflow_coverage
        gate_on_workflow_coverage(qa, cov)


def _refuse_kit_outbound(files: dict) -> None:
    from agentic_core.vbs import kits as _kits
    try:
        _kits.refuse_outbound(files)
    except _kits.Refused as _r:
        raise HTTPException(status_code=_r.status, detail=_r.detail)


def _build_webapp_files(vsb: dict) -> dict:
    """Build a real client-side interactive web app (HTML + CSS + vanilla JS + data.json) from entity data."""
    name = vsb.get("name") or vsb.get("vsb_id")
    appdata = _entity_appdata(vsb)
    f: dict = {}
    if appdata["kit"]["built"]:                  # G115a - the business's own kit, through the same generator
        f.update(_kit_files(vsb, "webapp", appdata,
                            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
                            f"<title>{_esc(name)} — Web app</title><link rel=\"stylesheet\" href=\"styles.css\">",
                            _SURFACE_LINKS_WEBAPP, False))
    else:
        f["webapp/index.html"] = (
            "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{_esc(name)} — Web app</title><link rel=\"stylesheet\" href=\"styles.css\"></head>"
            "<body><div id=\"app\"></div>" + _SURFACE_LINKS_WEBAPP + "<script src=\"app.js\"></script></body></html>")
        f["webapp/app.js"] = _WEBAPP_APP_JS
    f["webapp/data.json"] = json.dumps(appdata, indent=2)
    f["webapp/styles.css"] = (                    # W2411 (G14): the platform's tokens, both schemes
        _entity_css(vsb) +
        "*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;"
        "color:var(--ink);background:var(--bg);line-height:1.6}#app{max-width:900px;margin:0 auto;background:var(--card);"
        "min-height:100vh}header{padding:20px 24px;border-bottom:1px solid var(--line)}header h1{margin:0 0 10px;font-size:24px}"
        "nav{display:flex;gap:8px;flex-wrap:wrap}nav button{border:1px solid var(--line);background:var(--card);color:var(--mut);"
        "font-weight:700;font-size:13px;padding:7px 14px;border-radius:9px;cursor:pointer}nav button.active{background:var(--accent);"
        "color:var(--accent-ink);border-color:var(--accent)}.content{padding:24px}.content h2{margin-top:0}.muted{color:var(--mut)}"
        "input{width:100%;padding:9px 12px;border:1px solid var(--line);border-radius:9px;margin-bottom:10px;font-size:14px;"
        "background:var(--card);color:var(--ink)}"
        "ul{padding-left:18px}pre{background:var(--raised);padding:12px;border-radius:9px;overflow:auto;font-size:12px}"
        "footer{padding:16px 24px;color:var(--mut);font-size:12px;border-top:1px solid var(--line)}"
        + (_kits_css() if appdata["kit"]["built"] else ""))
    return f


def _kits_css() -> str:
    from agentic_core.vbs import kits as _kits
    return _kits.KIT_CSS


_WEBAPP_SERVE = {"index": ("index.html", "text/html"), "app.js": ("app.js", "text/javascript"),
                 "styles.css": ("styles.css", "text/css"), "data.json": ("data.json", "application/json"),
                 "kit.js": ("kit.js", "text/javascript")}            # G115a - a built kit's runtime


@router.post("/{vsb_id}/webapp")
async def generate_vsb_webapp(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """§13 (D1 increment 3) — generate the VSB's interactive WEB APP: a real client-side app (HTML + CSS +
    vanilla JS + data.json) data-driven from the entity, written into the repo's `webapp/` dir, QMS-gated +
    compliance-screened + document-controlled. HONEST: a client-side interactive app that runs directly in
    a browser (no build) — NOT a server/backend app, not deployed/hosted."""
    vsb = _require_vsb_access(vsb_id, user)
    _refuse_if_screen_failed(vsb_id, "web app")      # W650 (FU-687, Owner ruling 2026-10-10)
    _refuse_pending_name(vsb)   # W450 — no public surface under a pending working name
    _refuse_gated(vsb, "web app")   # W452 (refuter F3) — the ship's parts honour the gate as the ship does
    files = _build_webapp_files(vsb)
    _refuse_kit_outbound(files)          # G115a (FU-3158) - a kit carrying a network call is refused, nothing written
    from agentic_core.vbs.quality import assure_delivery
    # Gate the app's CONTENT (entity data + section structure), not the raw JS source — the JS legitimately
    # contains an input `placeholder` attribute, which is not a content stub.
    combined = (f"{vsb.get('name')} — interactive web app. Sections: Overview · Business Plan · "
                f"Organisation · Resources.\n{vsb.get('challenge', '')}\n" + files["webapp/data.json"])
    qa = await assure_delivery(combined, ["Overview", "Business Plan", "Organisation", "Resources"],
                               label="vsb_webapp",
                               sections_by_construction=("the required sections are headings this generator writes into every "
                               "entity's web app whatever its content, so coverage is 1.0 by construction "
                               "and cannot say whether the web app is designed for this entity"),

                               served_by=_body_served_by(vsb))
    root = _REPO_STORE / vsb_id
    written = []
    for path, content in files.items():
        fp = root / path
        fp.parent.mkdir(parents=True, exist_ok=True)
        #  W656 (ledger v15 R2.6) - THE BYTES COUNTED ARE THE BYTES WRITTEN. write_text turned each newline into
        #  CR LF on Windows, so the file was larger than the figure recorded for it one line below.
        _data = content.encode("utf-8")
        fp.write_bytes(_data)
        written.append({"path": path, "bytes": len(_data)})
    manifest = {
        "vsb_id": vsb_id, "name": vsb.get("name"), "kind": "client_web_app", "interactive": True,
        "files": written, "file_count": len(written), "total_bytes": sum(w["bytes"] for w in written),
        "features": ["tabbed navigation (Overview · Business Plan · Organisation · Resources)",
                     "live resource filter", "entity-driven data.json"],
        "entry": "webapp/index.html", "preview": f"/api/v1/vsb/{vsb_id}/webapp/page/index",
        "repo_root": str(root), "quality_assurance": qa, "posture": "in-house-first",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": ("Client-side interactive web app (vanilla HTML/CSS/JS): the platform's STANDARD TEMPLATE, the "
                 "same viewer for every entity, showing this entity's data. It is the same app as the phone "
                 "app's. No build step; it loads data.json, so it needs to be served rather than opened as a "
                 "file. NOT a server/backend app, not deployed/hosted."),
    }
    #  G115a (FU-3155, FU-3159) - the archetype, the kit and the coverage measured from the bytes just written
    _kit = json.loads(files["webapp/data.json"]).get("kit") or {}
    manifest["archetype"] = (_kit.get("archetype") or {}).get("value")
    manifest["kit"] = _kit.get("kit")
    manifest["coverage"] = _kit_written(vsb, vsb_id, root, "webapp")
    _kit_qa_coverage(manifest)            # G115b (FU-3180) - the quality record carries the coverage measured
    if _kit.get("built"):
        manifest["features"] = [f"{(_kit['modules'][m] or {}).get('label', m)} module" for m in _kit["modules"]] + [
            "kept on this device, with export and import", "no network call (connect-src 'none')"] + (
            ["installable web app (web manifest + service worker); not a store app"] if "webapp" == "mobile" else [])
        manifest["note"] = ("This business's own web app: the " + str(_kit.get("kit")).replace("_", " ") + " kit's modules, filled "
                            "from its own record, generated client-side (vanilla HTML/CSS/JS, no build). An installable "
                            "web app, not a store app; not deployed or hosted by the platform.")
    #  G116 (FU-3198) - the repository's copy names no folder of the platform's own: repo_root stays in the platform's
    #  copy and the response
    atomic_write_json(root / "webapp" / "app.json", {k: v for k, v in manifest.items() if k != "repo_root"})   # W1517 (FU-1916) - written whole by replace
    _REPO_STORE.mkdir(parents=True, exist_ok=True)
    manifest["version_control"] = _version_control_commit(root, vsb_id, "webapp", qa)   # W289
    manifest["manifest_history"] = _manifest_history(vsb_id, "webapp")
    atomic_write_json(_REPO_STORE / f"{vsb_id}.webapp.json", manifest)   # W1517 (FU-1916) - written whole by replace
    try:
        biobus.fire_signal("motor", "vsb.webapp.generate", f"{vsb.get('name')}: {len(written)} files", 0.6)
    except Exception:
        pass
    return manifest


@router.get("/{vsb_id}/webapp")
async def get_vsb_webapp(vsb_id: str, user: dict | None = Depends(get_current_user)):
    _require_vsb_access(vsb_id, user)   # W295 - owner-scoped read
    """Retrieve the generated web-app manifest (files · features · quality record · preview link)."""
    p = _REPO_STORE / f"{vsb_id}.webapp.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"No web app generated for VSB {vsb_id} yet.")
    return _manifest_read(p)              # W2704 - no folder of the machine


@router.get("/{vsb_id}/webapp/page/{name}", response_class=HTMLResponse)
async def get_vsb_webapp_file(vsb_id: str, name: str, request: Request,
                              user: dict | None = Depends(get_current_user)):
    _require_vsb_access(vsb_id, user)   # W295 - owner-scoped read
    """Serve a generated web-app file (index/app.js/styles.css/data.json) so it runs in-browser. Known
    files only (no path traversal)."""
    name = _preview_name(name)
    if name not in _WEBAPP_SERVE:
        raise HTTPException(status_code=404, detail="Unknown file.")
    fname, media = _WEBAPP_SERVE[name]
    fp = _REPO_STORE / vsb_id / "webapp" / fname
    if not fp.exists():
        raise HTTPException(status_code=404, detail=f"Web app not generated for VSB {vsb_id} yet.")
    return HTMLResponse(_preview_base(_preview_links(fp.read_text(encoding="utf-8"), vsb_id, media),
                                      request, vsb_id, "webapp", media), media_type=media)


# ── §13 D1 increment 4 — Phone app generator (real installable PWA) ──────────────────────────────
# An installable, offline-capable Progressive Web App (manifest + service worker + icon + the same
# data-driven interactive app, mobile-first). HONEST: a PWA — NOT a compiled native iOS/Android app.
#  W735 (FU-945) - THE CACHE FOLLOWS THE CONTENT. It was one fixed name for every entity and every generation,
#  served cache-first, so a hosted copy kept showing the first-shipped body after every re-ship. The name now
#  carries the entity and a hash of what was generated (so a re-ship installs a new worker), and activate deletes
#  this app's older caches.
_MOBILE_SW_JS = r"""const CACHE = 'vsb-pwa-__CACHE_KEY__';
const ASSETS = ['./', 'index.html', 'app.js', 'styles.css', 'data.json', 'manifest.webmanifest'];
self.addEventListener('install', (e) => { e.waitUntil(caches.open(CACHE).then((c) => Promise.all(ASSETS.map((a) => c.add(a).catch(() => {}))))); self.skipWaiting(); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith('vsb-pwa-') && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => { e.respondWith(caches.match(e.request).then((r) => r || fetch(e.request).catch(() => caches.match('index.html')))); });
"""


def _build_mobile_files(vsb: dict) -> dict:
    """Build a real installable PWA (mobile-first HTML + CSS + vanilla JS + data.json + manifest + service
    worker + icon) from entity data."""
    name = vsb.get("name") or vsb.get("vsb_id")
    short = (str(name)[:12]) or "VSB"
    appdata = _entity_appdata(vsb)
    initial = (str(name).strip()[:1] or "V").upper()
    f: dict = {}
    _head = ("<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,viewport-fit=cover\">"
             f"<meta name=\"theme-color\" content=\"{_dt2411_accent(vsb)}\"><meta name=\"mobile-web-app-capable\" content=\"yes\">"
             f"<link rel=\"manifest\" href=\"manifest.webmanifest\"><link rel=\"icon\" href=\"icon.svg\">"
             f"<link rel=\"stylesheet\" href=\"styles.css\"><title>{_esc(name)}</title>")
    if appdata["kit"]["built"]:                  # G115a - the business's own kit, installable as a web app
        f.update(_kit_files(vsb, "mobile", appdata, _head, _SURFACE_LINKS_MOBILE, True))
    else:
        f["mobile/index.html"] = (
            "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">" + _head + "</head>"
            "<body><div id=\"app\"></div>" + _SURFACE_LINKS_MOBILE + "<script src=\"app.js\"></script>"
            "<script>if('serviceWorker' in navigator){navigator.serviceWorker.register('sw.js').catch(function(){});}</script>"
            "</body></html>")
        f["mobile/app.js"] = _WEBAPP_APP_JS
    f["mobile/data.json"] = json.dumps(appdata, indent=2)
    f["mobile/manifest.webmanifest"] = json.dumps({
        "name": name, "short_name": short, "start_url": "./", "scope": "./", "display": "standalone",
        "orientation": "portrait", "background_color": _dt2411.resolve("canvas", "light"), "theme_color": _dt2411_accent(vsb),
        "description": vsb.get("challenge", "")[:160],
        #  G115a - an installable web app's manifest, scoped to its own folder; it names no store
        **({"categories": ["business"], "prefer_related_applications": False} if appdata["kit"]["built"] else {}),
        "icons": [{"src": "icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}],
    }, indent=2)
    import hashlib as _h735
    _key735 = _h735.sha256("\x00".join(f[k] for k in sorted(f)).encode("utf-8")).hexdigest()[:12]
    f["mobile/sw.js"] = _MOBILE_SW_JS.replace("__CACHE_KEY__", f"{str(vsb.get('vsb_id') or 'app')}-{_key735}")
    if appdata["kit"]["built"]:                  # G115a - the kit's page loads kit.js, not the template's app.js
        f["mobile/sw.js"] = f["mobile/sw.js"].replace("'index.html', 'app.js',", "'index.html', 'kit.js',")
    f["mobile/icon.svg"] = (
        "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 512 512\">"
        f"<rect width=\"512\" height=\"512\" rx=\"96\" fill=\"{_dt2411_accent(vsb)}\"/>"
        f"<text x=\"256\" y=\"330\" font-family=\"system-ui,sans-serif\" font-size=\"260\" font-weight=\"800\" "
        f"fill=\"{_dt2411.resolve('accent-ink', 'light', 'text')}\" text-anchor=\"middle\">{_esc(initial)}</text></svg>")
    f["mobile/styles.css"] = (                    # W2411 (G14): the platform's tokens, both schemes
        _entity_css(vsb) +
        "*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;"
        "color:var(--ink);background:var(--bg);line-height:1.6}#app{max-width:480px;margin:0 auto;background:var(--card);"
        "min-height:100vh;display:flex;flex-direction:column}header{padding:18px 18px 10px}header h1{margin:0 0 12px;font-size:21px}"
        "nav{display:flex;gap:6px;overflow-x:auto}nav button{flex:0 0 auto;border:1px solid var(--line);background:var(--card);"
        "color:var(--mut);font-weight:700;font-size:13px;padding:9px 14px;border-radius:999px;cursor:pointer}"
        "nav button.active{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}"
        ".content{padding:18px;flex:1}.content h2{margin-top:0}.muted{color:var(--mut)}"
        "input{width:100%;padding:11px 14px;border:1px solid var(--line);border-radius:12px;margin-bottom:10px;font-size:15px;"
        "background:var(--card);color:var(--ink)}"
        "ul{padding-left:18px}pre{background:var(--raised);padding:12px;border-radius:10px;overflow:auto;font-size:12px}"
        "footer{padding:14px 18px;color:var(--mut);font-size:11px;border-top:1px solid var(--line);text-align:center}"
        + (_kits_css() if appdata["kit"]["built"] else ""))
    return f


_MOBILE_SERVE = {
    "index": ("index.html", "text/html"), "app.js": ("app.js", "text/javascript"),
    "styles.css": ("styles.css", "text/css"), "data.json": ("data.json", "application/json"),
    "manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "sw.js": ("sw.js", "text/javascript"), "icon.svg": ("icon.svg", "image/svg+xml"),
    "kit.js": ("kit.js", "text/javascript"),                         # G115a - a built kit's runtime
}


@router.post("/{vsb_id}/mobile")
async def generate_vsb_mobile(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """§13 (D1 increment 4) — generate the VSB's PHONE APP: a real installable PWA (mobile-first HTML/CSS +
    vanilla JS + data.json + web manifest + service worker + icon) data-driven from the entity, written
    into the repo's `mobile/` dir, QMS-gated + compliance-screened + document-controlled. HONEST: a PWA
    (installable + offline-capable when hosted) — NOT a compiled native iOS/Android app, not deployed."""
    vsb = _require_vsb_access(vsb_id, user)
    _refuse_if_screen_failed(vsb_id, "phone app")      # W650 (FU-687, Owner ruling 2026-10-10)
    _refuse_pending_name(vsb)   # W450 — no public surface under a pending working name
    _refuse_gated(vsb, "phone app")   # W452 (refuter F3) — the ship's parts honour the gate as the ship does
    files = _build_mobile_files(vsb)
    _refuse_kit_outbound(files)          # G115a (FU-3158) - a kit carrying a network call is refused, nothing written
    from agentic_core.vbs.quality import assure_delivery
    # gate the CONTENT (entity data + sections), not the raw JS — avoid the `placeholder`-attribute false-fail
    combined = (f"{vsb.get('name')} — installable PWA phone app. Sections: Overview · Business Plan · "
                f"Organisation · Resources.\n{vsb.get('challenge', '')}\n" + files["mobile/data.json"])
    qa = await assure_delivery(combined, ["Overview", "Business Plan", "Organisation", "Resources"],
                               label="vsb_mobile",
                               sections_by_construction=("the required sections are headings this generator writes into every "
                               "entity's phone app whatever its content, so coverage is 1.0 by construction "
                               "and cannot say whether the phone app is designed for this entity"),

                               served_by=_body_served_by(vsb))
    root = _REPO_STORE / vsb_id
    written = []
    for path, content in files.items():
        fp = root / path
        fp.parent.mkdir(parents=True, exist_ok=True)
        #  W656 (ledger v15 R2.6) - THE BYTES COUNTED ARE THE BYTES WRITTEN. write_text turned each newline into
        #  CR LF on Windows, so the file was larger than the figure recorded for it one line below.
        _data = content.encode("utf-8")
        fp.write_bytes(_data)
        written.append({"path": path, "bytes": len(_data)})
    manifest = {
        "vsb_id": vsb_id, "name": vsb.get("name"), "kind": "installable_pwa", "installable": True,
        "offline_capable": True, "files": written, "file_count": len(written),
        "total_bytes": sum(w["bytes"] for w in written),
        "features": ["installable (web manifest + icon)", "offline (service worker cache)",
                     "mobile-first interactive app (tabs + live filter)"],
        "entry": "mobile/index.html", "preview": f"/api/v1/vsb/{vsb_id}/mobile/page/index",
        "repo_root": str(root), "quality_assurance": qa, "posture": "in-house-first",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": ("Installable PWA (real web manifest + service worker + icon) around the platform's STANDARD "
                 "TEMPLATE app, the same viewer as the web app's, showing this entity's data. Installable + "
                 "offline-capable when hosted. NOT a compiled native iOS/Android app, not deployed/hosted."),
    }
    #  G115a (FU-3155, FU-3159) - the archetype, the kit and the coverage measured from the bytes just written
    _kit = json.loads(files["mobile/data.json"]).get("kit") or {}
    manifest["archetype"] = (_kit.get("archetype") or {}).get("value")
    manifest["kit"] = _kit.get("kit")
    manifest["coverage"] = _kit_written(vsb, vsb_id, root, "mobile")
    _kit_qa_coverage(manifest)            # G115b (FU-3180) - the quality record carries the coverage measured
    if _kit.get("built"):
        manifest["features"] = [f"{(_kit['modules'][m] or {}).get('label', m)} module" for m in _kit["modules"]] + [
            "kept on this device, with export and import", "no network call (connect-src 'none')"] + (
            ["installable web app (web manifest + service worker); not a store app"] if "mobile" == "mobile" else [])
        manifest["note"] = ("This business's own phone app: the " + str(_kit.get("kit")).replace("_", " ") + " kit's modules, filled "
                            "from its own record, generated client-side (vanilla HTML/CSS/JS, no build). An installable "
                            "web app, not a store app; not deployed or hosted by the platform.")
    #  G116 (FU-3198) - the repository's copy names no folder of the platform's own: repo_root stays in the platform's
    #  copy and the response
    atomic_write_json(root / "mobile" / "app.json", {k: v for k, v in manifest.items() if k != "repo_root"})   # W1517 (FU-1916) - written whole by replace
    _REPO_STORE.mkdir(parents=True, exist_ok=True)
    manifest["version_control"] = _version_control_commit(root, vsb_id, "mobile", qa)   # W289
    manifest["manifest_history"] = _manifest_history(vsb_id, "mobile")
    atomic_write_json(_REPO_STORE / f"{vsb_id}.mobile.json", manifest)   # W1517 (FU-1916) - written whole by replace
    try:
        biobus.fire_signal("motor", "vsb.mobile.generate", f"{vsb.get('name')}: {len(written)} files", 0.6)
    except Exception:
        pass
    return manifest


@router.get("/{vsb_id}/mobile")
async def get_vsb_mobile(vsb_id: str, user: dict | None = Depends(get_current_user)):
    _require_vsb_access(vsb_id, user)   # W295 - owner-scoped read
    """Retrieve the generated phone-app (PWA) manifest (files · features · quality record · preview link)."""
    p = _REPO_STORE / f"{vsb_id}.mobile.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"No phone app generated for VSB {vsb_id} yet.")
    return _manifest_read(p)              # W2704 - no folder of the machine


#  W735 (FU-738) - the manifest's start_url and the worker's pre-cache are './', which under this preview resolves
#  to /mobile/page/ - an address with no handler, so installing from the preview or loading it offline failed. The
#  same handler answers it with the app's index.
@router.get("/{vsb_id}/mobile/page/", response_class=HTMLResponse)
@router.get("/{vsb_id}/mobile/page/{name}", response_class=HTMLResponse)
async def get_vsb_mobile_file(vsb_id: str, request: Request, name: str = "index",
                              user: dict | None = Depends(get_current_user)):
    _require_vsb_access(vsb_id, user)   # W295 - owner-scoped read
    """Serve a generated PWA file (index/app.js/styles.css/data.json/manifest.webmanifest/sw.js/icon.svg)
    with correct content-types so the PWA runs in-browser. Known files only (no path traversal)."""
    name = _preview_name(name)
    if name not in _MOBILE_SERVE:
        raise HTTPException(status_code=404, detail="Unknown file.")
    fname, media = _MOBILE_SERVE[name]
    fp = _REPO_STORE / vsb_id / "mobile" / fname
    if not fp.exists():
        raise HTTPException(status_code=404, detail=f"Phone app not generated for VSB {vsb_id} yet.")
    return HTMLResponse(_preview_base(_preview_links(fp.read_text(encoding="utf-8"), vsb_id, media),
                                      request, vsb_id, "mobile", media), media_type=media)


# ── §17.3 — Living Business System: the on-demand BOARD PACK (assembled fresh from live data, DCS-
# registered). Completes the 4-layer LBS (Constitutional · Strategic · Action Plan · Board Pack). The
# pack is built FRESH each call from the VSB's live entity data + an in-house AI-CEO narrative, then
# QMS-gated + §11-compliance-screened + DOCUMENT-CONTROLLED (DCS-registered) via the QMS-owned DCMS.
_BOARDPACK_STORE = data_path("vsb_board_packs")
def _recorded_concept(vsb: dict, bp: dict) -> str:
    """W471 — what the enterprise has recorded to ground a pack on: the Genesis blueprint's concept, else the
    founder's challenge / problem statement (a spawned entity carries no blueprint; a bare birth carries only its
    problem). A concept PENDING the owned model (W450's marker) is a recorded, honest state: the pack assembles
    with a pending narrative, as the rest of the body ships. The pack SAYS which of the two grounded it."""
    return (bp.get("concept") or "").strip() or str(vsb.get("challenge") or "").strip()


def _concept_source(vsb: dict, bp: dict) -> str:
    if (bp.get("concept") or "").strip():
        return "blueprint"
    return "challenge" if str(vsb.get("challenge") or "").strip() else ""


def _no_concept_reason(vsb: dict) -> str:
    return (f"no concept recorded — pack not assembled: the enterprise {vsb.get('vsb_id')} has no concept in its "
            f"blueprint and no challenge; record the founder's concept at POST /api/v1/vsb/{vsb.get('vsb_id')}/concept "
            "before a board pack is assembled")


def _refuse_empty_blueprint(vsb: dict, bp: dict) -> None:
    """W471 (P1.14, ledger R3.6) — a board pack assembled over an empty blueprint was grounded in nothing
    ('Concept: . Commercialisation: .') and still DCS-registered with green chips. No concept recorded, no pack."""
    if not _recorded_concept(vsb, bp):
        raise HTTPException(status_code=409, detail=_no_concept_reason(vsb))


_CEO_FOUNDER_SOURCES = ("founder_input", "pending", "absent")


def _ceo_handed(vsb: dict) -> dict:
    """ledger v17 R2.1 - WHAT THE AI CEO IS HANDED, DERIVED WHEN READ. {kind, value, note}.

    `ceo_specification` is written once, at establishment, as the commercialisation (or concept) text of the
    request - on a floor-served journey that is the platform's own pending marker. ORGANISATION.md and the
    generated apps then printed the marker under the words "the founder's commercialisation text", and went on
    doing so after the founder wrote one. The label is decided here from the entity as it stands now:
      founder_commercialisation / founder_concept   the founder's own current text
      pending                                       the field holds the pending marker and no founder text exists
      absent                                        nothing was recorded at all
      specification                                 a specification a model composed (the spawn door)"""
    from agentic_core.api.business_plan import _is_unset as _unset
    spec = vsb.get("ceo_specification")
    src = vsb.get("ceo_specification_source")
    if isinstance(spec, dict) and spec:
        return {"kind": "specification", "value": spec,
                "note": f"_The AI CEO specification recorded on this entity (source: {src or 'not recorded'})._"}
    text = spec if isinstance(spec, str) else ""
    bp = _blueprint(vsb)
    founder = next(((k, bp[k]) for k in ("commercialisation", "concept") if not _unset(bp[k])), None)
    if _unset(text) or src in _CEO_FOUNDER_SOURCES or (
            founder and text.strip() in (bp["commercialisation"].strip()[:2000], bp["concept"].strip()[:2000])):
        if founder:
            return {"kind": f"founder_{founder[0]}", "value": founder[1][:2000],
                    "note": (f"_AI CEO charter pending the owned model. Recorded instead: the founder's own "
                             f"{founder[0]} text, which the AI CEO is handed._")}
        if text.strip():
            return {"kind": "pending", "value": None,
                    "note": ("_AI CEO charter pending the owned model. Nothing is recorded in its place yet: the "
                             "field holds the platform's pending marker, which nobody wrote, and no "
                             "commercialisation or concept text has been recorded for this entity._")}
        return {"kind": "absent", "value": None,
                "note": ("_AI CEO charter pending the owned model. Nothing is recorded in its place: no "
                         "commercialisation or concept text was given at establishment or since._")}
    return {"kind": "specification", "value": text,
            "note": f"_The AI CEO specification recorded on this entity (source: {src or 'not recorded'})._"}


def _tell_plan_founder_wrote(vsb: dict, section: str, text: str, source: str = "founder") -> dict:
    """ledger v17 R2.1 - THE ENTITY'S PLAN RECORD IS TOLD. W644 made a concept written on the PLAN reach the
    entity; nothing went the other way, so the plan kept "content pending the owned model" as its concept and
    listed every section as pending after the founder had written them on the entity. A concept the plan has
    NOT got is taken (never over one already there), and a section the founder has written leaves the plan's
    pending list. Best-effort and SAID: the answer states what was done or why it was not. W1767 (M31) - a section
    composed at the founder's click (source "model") leaves the pending list too; the plan's concept is taken only from
    the founder's own words."""
    try:
        from agentic_core.api import business_plan as _bpm
        _scope = vsb.get("business_plan_scope") or vsb.get("vsb_id")
        if not _scope or not _bpm._path(_scope).exists():
            return {"updated": False, "basis": "this entity has no business plan record, so there was nothing to tell"}
        plan = _bpm._load(_scope)
        _did = []
        prov = plan.get("provenance") if isinstance(plan.get("provenance"), dict) else None
        if source == "founder" and section == "concept" and _bpm._is_unset(plan.get("concept")):
            _ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            plan["concept"] = text[:2000]
            plan.setdefault("owner_edits", {})["concept"] = _ts
            plan.setdefault("owner_edits_by", {})["concept"] = vsb.get("owner_id") or plan.get("owner")
            if prov is not None:
                prov["field_sources"] = dict(prov.get("field_sources") or {}, concept="owner_supplied")
                _bpm._note_opening(prov)
            _did.append("the plan's concept was unset and now holds the founder's concept")
        if prov is not None:
            _ent_pending = vsb.get("body_pending") if isinstance(vsb.get("body_pending"), dict) else {}
            _before = [f for f in (prov.get("body_pending") or []) if isinstance(f, str)]
            _after = [f for f in _bpm._pending_fields(plan) if _ent_pending.get(f) is not False]
            if _after != _before:
                prov["body_pending"] = _after
                _did.append(f"the plan's pending list is now {_after or 'empty'}")
        if not _did:
            return {"updated": False, "basis": "the plan record already agreed with the entity on this section"}
        _bpm._save(plan)
        return {"updated": True, "basis": "; ".join(_did)}
    except Exception as _exc:                      # noqa: BLE001 - said, never swallowed
        return {"updated": False, "error": f"{_exc.__class__.__name__}: {_exc}",
                "basis": "the plan record could NOT be updated; it may still show this section as pending"}


def founder_wrote_section(vsb: dict, section: str, text: str, source: str = "founder") -> dict:
    """W644 (FU-628, ledger v14 R2) - EVERY WRITER OF A BODY SECTION UPDATES WHAT THE ENTITY SAYS ABOUT IT.

    The entity's `body_pending` map and its genome's copy of the concept were written once, at birth. A founder
    who then recorded the concept in their own words was still told, on the entity record and in the shipped
    repository, that the concept "still awaits the owned model", and the genome still carried the pending
    marker. One function now does what each writer owed: the section is no longer pending, the genome's copy is
    the founder's text where the genome holds that section, and the status and stage are derived again from
    the facts as they now stand. Mutates and returns `vsb`; the caller saves it. W1767 (M31) - `source` is who wrote
    it: "founder", or "model" for a section composed at the founder's click (the CEO specification follows only the
    founder's own words)."""
    pending = vsb.get("body_pending")
    if isinstance(pending, dict) and section in pending:
        pending[section] = False
    #  W655 - AND IT IS NO LONGER ABSENT. `body_absent` is the other map the stage is derived from: a section
    #  the founder left empty at birth is absent, not pending, and stayed "was never provided" after they wrote it.
    absent = vsb.get("body_absent")
    if isinstance(absent, dict) and section in absent:
        absent[section] = False
    spec = vsb.get("genome_spec")
    if isinstance(spec, dict) and section in spec:
        spec[section] = text[:1000]
    sources = vsb.setdefault("body_sources", {})
    if isinstance(sources, dict):
        sources[section] = source
    #  ledger v17 R2.1 - the field Genesis filled once with "(commercialisation or concept)" follows the
    #  founder's text. A specification a model composed (any other source) is never overwritten.
    if source == "founder" and section in ("commercialisation", "concept") and (
            vsb.get("ceo_specification_source") in _CEO_FOUNDER_SOURCES
            or not str(vsb.get("ceo_specification") or "").strip()):
        _handed = _ceo_handed(dict(vsb, ceo_specification="", ceo_specification_source="absent"))
        if _handed["kind"].startswith("founder_"):
            vsb["ceo_specification"] = _handed["value"]
            vsb["ceo_specification_source"] = "founder_input"
    return _rederive(vsb)


class ConceptRequest(BaseModel):
    concept: str


@router.post("/{vsb_id}/concept")
async def record_vsb_concept(vsb_id: str, req: ConceptRequest, user: dict | None = Depends(get_current_user)):
    """W471 — the founder records the enterprise's concept in its own words (the way out of 'no concept recorded'
    for an entity born without a blueprint). Never the floor's marker; the blueprint's other phases are kept."""
    vsb = _require_vsb_access(vsb_id, user)
    concept = (req.concept or "").strip()
    low = concept.lower()
    if len(concept) < 10 or len(concept) > 2000 or "native structured engine" in low or low.startswith("content pending"):
        raise HTTPException(status_code=422, detail="concept must be 10–2000 characters of the founder's own words")
    bp = vsb.get("genesis_blueprint") if isinstance(vsb.get("genesis_blueprint"), dict) else {}
    bp = dict(bp, concept=concept)
    vsb["genesis_blueprint"] = bp
    vsb["concept_source"] = "founder"
    founder_wrote_section(vsb, "concept", concept)        # W644 (FU-628)
    _save_vsb(vsb)
    #  a shipped body now disagrees with the record; it is marked stale with the reason, never left to pass
    mark_repo_stale(vsb_id, "the founder recorded the concept after this body was shipped")
    _screen735 = _rescreen_after_founder_text(vsb_id)                    # W735 (FU-938)
    _plan_note = _tell_plan_founder_wrote(vsb, "concept", concept)        # ledger v17 R2.1
    return {"vsb_id": vsb_id, "concept": concept, "concept_source": "founder", "blueprint": _blueprint(vsb),
            "screen": _screen735,
            "status": vsb.get("status"), "status_basis": vsb.get("status_basis"),
            "stage": vsb.get("stage"), "stage_basis": vsb.get("stage_basis"),
            "plan_record": _plan_note}


class BodySectionRequest(BaseModel):
    text: str


#  where each founder-writable section lives on the entity (the concept has its own route, above)
_FOUNDER_SECTIONS = {"design": "genesis_blueprint", "commercialisation": "genesis_blueprint",
                     "operations": "genesis_journey"}


@router.post("/{vsb_id}/body/{section}")
async def record_vsb_body_section(vsb_id: str, section: str, req: BodySectionRequest,
                                  user: dict | None = Depends(get_current_user)):
    """W655 (FU-679) - the founder records a body section in their own words. An entity born on the floor lists
    its sections as awaiting the owned model; only the concept could be supplied, so its status could never
    pass 'body pending' whatever the founder did. Same rules as the concept route: the founder's own text,
    never the floor's marker; the status and stage are derived again; a shipped body is marked stale."""
    vsb = _require_vsb_access(vsb_id, user)
    if section not in _FOUNDER_SECTIONS:
        raise HTTPException(status_code=404, detail=(
            f"no founder-writable body section '{section}': the sections are "
            f"{', '.join(sorted(_FOUNDER_SECTIONS))} here, and the concept at POST /api/v1/vsb/{vsb_id}/concept"))
    text = (req.text or "").strip()
    low = text.lower()
    if len(text) < 10 or len(text) > 4000 or "native structured engine" in low or low.startswith("content pending"):
        raise HTTPException(status_code=422, detail=f"{section} must be 10–4000 characters of the founder's own words")
    _holder_key = _FOUNDER_SECTIONS[section]
    _holder = vsb.get(_holder_key) if isinstance(vsb.get(_holder_key), dict) else {}
    vsb[_holder_key] = dict(_holder, **{section: text})
    founder_wrote_section(vsb, section, text)
    _save_vsb(vsb)
    mark_repo_stale(vsb_id, f"the founder recorded the {section} after this body was shipped")
    _screen735 = _rescreen_after_founder_text(vsb_id)                    # W735 (FU-938)
    _plan_note = _tell_plan_founder_wrote(vsb, section, text)             # ledger v17 R2.1
    return {"vsb_id": vsb_id, "section": section, "text": text, "source": "founder", "screen": _screen735,
            "body_pending": vsb.get("body_pending"), "body_absent": vsb.get("body_absent"),
            "status": vsb.get("status"), "status_basis": vsb.get("status_basis"),
            "stage": vsb.get("stage"), "stage_basis": vsb.get("stage_basis"),
            "plan_record": _plan_note}


# ═══ G115b (P18.9 part 2; FU-3176, FU-3178) - THE OWNER CONFIRMS THE APP'S ARCHETYPE AND RECORDS THE REAL OFFER ═════
#  agentic_core/vbs/kits.py proposes an archetype by stated rules; only the entity's owner, a person at their own
#  session, confirms it or chooses another. The offer the app shows is the one the owner recorded here: a price only
#  where they approved it; never the platform's pricing; no payment, no checkout. A machine (an issued key, a loop, a
#  service identity, an AI tester) is refused 403 once the entity is reached; anyone else is answered as for no
#  entity (404). The record is written whole by the one entity writer; a shipped app is marked stale. Nothing is
#  generated, published or sent here.
from pydantic import ConfigDict as _CD115b, Field as _F115b      # noqa: E402
from typing import List as _L115b, Optional as _O115b           # noqa: E402


class AppArchetypeRequest(BaseModel):
    model_config = _CD115b(extra="forbid")
    archetype: str = _F115b(..., min_length=1, max_length=40)


class OfferItem(BaseModel):
    model_config = _CD115b(extra="forbid")
    name: str = _F115b(..., min_length=1, max_length=120)
    kind: str = "service"
    description: str = _F115b("", max_length=600)
    price: str = _F115b("", max_length=60)
    price_approved: bool = False
    terms: str = _F115b("", max_length=400)


class OfferRequest(BaseModel):
    model_config = _CD115b(extra="forbid")
    items: _L115b[OfferItem] = _F115b(default_factory=list, max_length=40)
    terms: str = _F115b("", max_length=1200)


def _app_kit_owner(vsb_id: str, user) -> tuple:
    """The entity, for its owner acting in person; 404 as for no entity for anyone else, 403 for a machine."""
    from agentic_core.api import people
    from agentic_core.org import design
    u = user if isinstance(user, dict) else None
    vsb = entity_for_caller(str(vsb_id)[:120], u)
    if not isinstance(vsb, dict):
        raise HTTPException(status_code=404, detail=f"VSB {str(vsb_id)[:80]} not found.")
    if design.is_machine(u):
        raise HTTPException(status_code=403, detail=(
            "A machine, a loop principal or an entity's service identity never confirms an app's archetype or "
            "records its offer: the entity's owner does. Nothing was written."))
    try:
        people._owner_only(vsb, u)
    except HTTPException:
        raise HTTPException(status_code=404, detail=f"VSB {str(vsb_id)[:80]} not found.")
    from agentic_core.auth.owner_ids import account_id_of
    return vsb, (account_id_of(u) or "the operator of this single-user deployment")


def _app_kit_view(vsb: dict) -> dict:
    from agentic_core.vbs import kits as _kits
    a = _kits.archetype(vsb)
    return {"vsb_id": vsb.get("vsb_id"), "archetype": a, "proposed": _kits.proposed(vsb),
            "confirmation": _kits.confirmation(vsb), "kit_built": a["value"] in _kits.KITS_BUILT,
            "archetypes": {k: list(v) for k, v in _kits.ARCHETYPES.items()},
            "rules": [{"archetype": k, "rule": r} for k, r in _kits.ARCHETYPE_RULES],
            "offer_recorded": vsb.get("offer") if isinstance(vsb.get("offer"), dict) else None,
            "offer_shown": _kits.offer_for(vsb), "proposes_only": _kits.PROPOSES_ONLY,
            "level": "L1: the owner's record, read; the app shows it when next generated"}


@router.get("/{vsb_id}/app-kit")
async def vsb_app_kit(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G115b - the app's archetype (proposed, and confirmed if the owner has), the kits, and the offer the owner
    recorded with what the app shows of it. Reads only."""
    return _app_kit_view(_require_vsb_access(vsb_id, user))


@router.post("/{vsb_id}/app-archetype")
async def confirm_vsb_app_archetype(vsb_id: str, req: AppArchetypeRequest,
                                    user: dict | None = Depends(get_current_user)):
    """G115b (FU-3176) - the owner confirms the archetype the rules proposed, or chooses another. A person's act."""
    from agentic_core.vbs import kits as _kits
    vsb, by = _app_kit_owner(vsb_id, user)
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        vsb["app_archetype"] = _kits.confirmation_record(vsb, req.archetype, by, at)
    except _kits.Refused as _r:
        raise HTTPException(status_code=_r.status, detail=_r.detail)
    _save_vsb(vsb)
    mark_repo_stale(str(vsb["vsb_id"]), "the owner confirmed the app's archetype after this body was shipped")
    return dict(_app_kit_view(vsb), confirmed=True,
                note="Confirmed. The web app and the phone app follow it when they are next generated.")


@router.post("/{vsb_id}/offer")
async def record_vsb_offer(vsb_id: str, req: OfferRequest, user: dict | None = Depends(get_current_user)):
    """G115b (FU-3178) - the owner records the business's real offer: its products, services and courses, a price
    only where they approve it, and its terms. Replaces the offer whole; the earlier one is kept as history."""
    from agentic_core.vbs import kits as _kits
    vsb, by = _app_kit_owner(vsb_id, user)
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        vsb["offer"] = _kits.offer_record(vsb, [i.model_dump() for i in req.items], req.terms, by, at)
    except _kits.Refused as _r:
        raise HTTPException(status_code=_r.status, detail=_r.detail)
    _save_vsb(vsb)
    mark_repo_stale(str(vsb["vsb_id"]), "the owner recorded the offer after this body was shipped")
    return dict(_app_kit_view(vsb), recorded=True,
                note=("Recorded. No payment is taken and nothing is published: the apps show it when they are next "
                      "generated."))


# ═══ W1767 AND W1768 (merged round M31, P5.1) - THE ENTITY COCKPIT: PENDING SECTIONS, THE DOMAINS TAB ═════════════════
#  W1767 (FU by title: "No route composes an established entity's pending sections once a model serves; only the
#  founder can write them"). An entity established while every stage was floor-served keeps only the founder's own
#  words, its body pending (W1242b). POST /{vsb_id}/body/{section}/compose composes ONE pending section, at the
#  founder's click (decision 17 of the Retry 9 assessment: the AI CEO never acts without it), with the model that
#  serves, declared by the one rule over the entity's recorded domain (data_class.by_rule, as W1753 did for the
#  organs): a religion or care entity's call never leaves the platform (the Owner's ruling 4 of 2026-11-27), so only the
#  platform's own model composes it. Refused 409, with nothing written, when only the floor would serve (before any
#  call, and again when the call came back from the floor: the floor never fills a section), for a section the founder
#  wrote (compose never replaces their words), for a section that is not pending, and for a reply that still carries
#  Arabic script after the gateway's rule (W738: the rule withholds it from every completion; this route saves none).
#  The section is saved with its provenance (who served, the class declared, the founder's click) and the body's
#  pending map follows (founder_wrote_section, with the source "model"). GET /{vsb_id}/body/compose says, for each
#  section, its state, what it waits on and what the founder may do: compose (only when a model serves it, the server
#  says) and write (the existing door); never "run again".
#  W1768 (FU by title: "The entity's Cockpit reaches no Domain, Law, agreements, GMP or Instrument Cell surface").
#  GET /{vsb_id}/domains: every Domain (taxonomy.DOMAINS) and the Quran platform, each as the price catalogue's
#  free_always says (its own sentence, never typed here), each Domain's tools with the tier of review each has reached
#  (review_options: the x-review-tool each route declares, review_statement), and the records that concern this entity
#  (the caller's own agreements and assets whose concerns_entity names it, W1751). It writes nothing.
#  HELD FROM THE PUBLIC under one hold of docs/HOLDS_REGISTER.json (its id is the register's next free id, written here
#  at apply time): with sign-in on, the three routes answer only the Owner's review accounts (agentic_core/holds.py
#  is_open); every other account is answered 423 with the hold's sentence. With sign-in off (the Owner's own install)
#  they answer the Owner. Another person's entity is answered exactly as an id that names no entity (404), first.
COCKPIT_HOLD = "H33"
COCKPIT_HELD = ("Held from the public: composing an entity's pending sections and the Cockpit's Domains tab are built "
                "and ON for the Owner's review accounts only (hold H33 of the holds register); nothing here "
                "is released to the public, and this account is not one of those.")
COMPOSABLE_SECTIONS = ("concept", "design", "commercialisation", "operations")
_SECTION_HOLDER = {"concept": "genesis_blueprint", **_FOUNDER_SECTIONS}
FOUNDERS_WORDS_KEPT = "written by the founder; compose never replaces it"
FLOOR_NEVER_COMPOSES = ("Nothing was composed, and nothing was written: only the deterministic floor would serve this "
                        "section, and the floor never writes an entity's section. ")
PLATFORM_MODEL = "the platform's own model (a local model on this server)"
OUTSIDE_MODEL = "an outside model, by the Owner's external-AI switch"
COMPOSE_BASIS = ("Composing is the founder's act: nothing here runs on its own (decision 17 of the Retry 9 assessment). "
                 "A pending section is composed only by a model that serves it, chosen by the one per-domain rule "
                 "(agentic_core/ai/data_class.py): religion and care stay on the platform's own model even with the "
                 "external switch on (the Owner's ruling 4 of 2026-11-27). The floor never fills a section, and a "
                 "section the founder wrote is never replaced.")


def _cockpit_entity1767(vsb_id: str, user) -> dict:
    """W1767/W1768 - the entity, if this caller's (404 exactly as for an id that names no entity), then the hold."""
    if user is not None and not isinstance(user, dict):
        user = None
    vsb = entity_for_caller(vsb_id, user)
    if not isinstance(vsb, dict):
        raise HTTPException(status_code=404, detail=f"VSB {vsb_id} not found.")
    from agentic_core.auth.core import auth_enabled as _auth_on1767
    from agentic_core import holds as _holds
    if _auth_on1767() and not _holds.is_open("H33", user):
        raise HTTPException(status_code=423, detail=COCKPIT_HELD)
    return vsb


def _compose_texts1767(vsb: dict) -> tuple:
    """What a compose call sends beside its prompt's frame: the founder's own words, the entity's name and domain."""
    return tuple(str(vsb.get(k) or "") for k in ("name", "challenge", "domain"))


def _founder_texts1767(vsb: dict) -> tuple:
    """Review 2 of M31 - each section the founder wrote, as a compose prompt carries it."""
    return tuple(str(((vsb.get(_SECTION_HOLDER[k]) or {}) if isinstance(vsb.get(_SECTION_HOLDER[k]), dict) else {}).get(k)
                     or "") for k in COMPOSABLE_SECTIONS if _founder_wrote1767(vsb, k))


def composer1767(vsb: dict) -> dict:
    """W1767 - which model would compose this entity's sections now, read by the one rule over its recorded domain:
    {serves, who, data_class, kept_in, said}. The platform's own model serves whenever it runs; an outside one only with
    the Owner's switch on, a provider's key set, and a class the rule lets leave. Otherwise only the floor would."""
    import os as _os1767
    from agentic_core.ai import data_class as _dc1767
    from agentic_core.ai.native import model_resource as _mr1767
    #  review 2 of M31: the founder's own written sections are read too, as every compose prompt sends them, so the
    #  offer never says a model serves a section whose call the rule then keeps on the platform (a 409 after the call)
    cls = _dc1767.entity_class([_dc1767.entity_domain(vsb.get("vsb_id"))], *_compose_texts1767(vsb),
                               *_founder_texts1767(vsb))
    local = bool(_mr1767.ollama_up())
    keyed = bool(_os1767.getenv("ANTHROPIC_API_KEY") or _os1767.getenv("OPENAI_API_KEY"))
    switch = bool(_mr1767.external_allowed())
    outside = switch and keyed and cls["data_class"] is not None
    if local:
        who, said = PLATFORM_MODEL, f"A pending section would be composed by {PLATFORM_MODEL}."
    elif outside:
        who, said = OUTSIDE_MODEL, (f"A pending section would be composed by {OUTSIDE_MODEL}: this entity's material "
                                    f"may leave the platform by the one rule (declared {cls['data_class']}), for a "
                                    "press you tick as OK to send.")     # OWNER RULING 2026-12-27 (FU-3771)
    else:
        who = None
        why = ("no model is running on this server" + (
            ", and " + str(cls["kept_in"]) if cls["kept_in"] and switch else
            ", and no outside model is set up (the Owner's external-AI switch is off)" if not switch else
            ", and no outside provider's key is set"))
        said = FLOOR_NEVER_COMPOSES + "It waits on a model: " + why + "."
    return {"serves": who is not None, "who": who, "data_class": cls["data_class"], "kept_in": cls["kept_in"],
            "said": said}


def _unticked181(comp: dict) -> str:
    """OWNER RULING 2026-12-27 - why the outside model that was offered was not asked, or gave nothing, and what the
    founder can do: tick the press when the tick is what is missing; write the section in every case."""
    from agentic_core.ai import persons_mark
    write = "you can write this section yourself"
    if comp["who"] != OUTSIDE_MODEL:
        return f" You can try again later, or {write}."
    why = persons_mark.missing()
    if why in (persons_mark.NO_TICK, persons_mark.USED):
        return (f" The outside model was not asked: {why}. To have it composed, tick the box that says it is OK to send this "
                f"request, then press Compose again. Or {write}.")
    why = why or persons_mark.why_stayed()
    return (f" The outside model was not asked: {why}. " if why else " The outside model gave no answer. ") + f"Instead, {write}."


def _founder_wrote1767(vsb: dict, section: str) -> bool:
    src = vsb.get("body_sources") if isinstance(vsb.get("body_sources"), dict) else {}
    return src.get(section) == "founder" or (section == "concept" and vsb.get("concept_source") == "founder")


def _section_row1767(vsb: dict, section: str, comp: dict) -> dict:
    pend = vsb.get("body_pending") if isinstance(vsb.get("body_pending"), dict) else {}
    absent = vsb.get("body_absent") if isinstance(vsb.get("body_absent"), dict) else {}
    prov = (vsb.get("body_provenance") or {}).get(section) if isinstance(vsb.get("body_provenance"), dict) else None
    if _founder_wrote1767(vsb, section):
        return {"section": section, "state": "founder", "said": f"This section is {FOUNDERS_WORDS_KEPT}.",
                "offers": [], "waits_on": None}
    if isinstance(prov, dict) and pend.get(section) is False:
        return {"section": section, "state": "composed",
                "said": f"Composed by {prov.get('who')} at the founder's click ({prov.get('composed_at')}).",
                "offers": [], "waits_on": None}
    if pend.get(section):
        return {"section": section, "state": "pending",
                "said": "Pending: the floor served this section at establishment, so nothing of it was kept.",
                "offers": (["compose", "write"] if comp["serves"] else ["write"]),
                "waits_on": (f"Your click: {comp['said']} Or write it yourself." if comp["serves"] else
                             f"{comp['said']} You can write it yourself now.")}
    if absent.get(section):
        return {"section": section, "state": "absent",
                "said": "Not provided at establishment: nothing was supplied, so no model was asked to write it.",
                "offers": ["write"], "waits_on": "Your own words."}
    return {"section": section, "state": "written", "said": "Written: the entity's record holds this section.",
            "offers": [], "waits_on": None}


@router.get("/{vsb_id}/body/compose")
async def body_compose_offer(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W1767 - each body section's state, what it waits on, and what the founder may do (compose only when a model
    serves it; write; never run again). Reads only."""
    if user is not None and not isinstance(user, dict):
        user = None
    vsb = _cockpit_entity1767(vsb_id, user)
    comp = composer1767(vsb)
    return {"vsb_id": vsb_id, "composer": comp, "basis": COMPOSE_BASIS,
            "sections": [_section_row1767(vsb, s, comp) for s in COMPOSABLE_SECTIONS]}


def _compose_prompt1767(vsb: dict, section: str) -> str:
    what = {"operations": "operational intelligence"}.get(section, section)
    own = [f"{k}: {str(((vsb.get(_SECTION_HOLDER[k]) or {}) if isinstance(vsb.get(_SECTION_HOLDER[k]), dict) else {}).get(k) or '')[:800]}"
           for k in COMPOSABLE_SECTIONS if k != section and _founder_wrote1767(vsb, k)]
    return (f"Compose the {what} section of the enterprise '{str(vsb.get('name') or '')[:120]}' in plain prose, from "
            f"the founder's own words below. Write only the section's text, in under 500 words, and claim nothing "
            f"the founder did not say.\n\nThe founder's problem statement: {str(vsb.get('challenge') or '')[:1500]}\n"
            f"Domain: {str(vsb.get('domain') or '')[:80]}\n"
            + ("\nWhat the founder wrote of the other sections:\n" + "\n".join(own) if own else ""))


@router.post("/{vsb_id}/body/{section}/compose")
async def compose_body_section(vsb_id: str, section: str, user: dict | None = Depends(get_current_user)):
    """W1767 - the founder's click composes one pending section with the model that serves it, by the one rule; see
    the block above. Nothing is written on any refusal."""
    if user is not None and not isinstance(user, dict):
        user = None
    vsb = _cockpit_entity1767(vsb_id, user)
    if section not in COMPOSABLE_SECTIONS:
        raise HTTPException(status_code=404, detail=(
            f"no body section '{section}' is composed here: the sections are {', '.join(COMPOSABLE_SECTIONS)}"))
    if _founder_wrote1767(vsb, section):
        raise HTTPException(status_code=409, detail=f"{section}: {FOUNDERS_WORDS_KEPT}. Nothing was composed.")
    if not ((vsb.get("body_pending") or {}) if isinstance(vsb.get("body_pending"), dict) else {}).get(section):
        raise HTTPException(status_code=409, detail=(
            f"{section} is not pending on this entity, so there is nothing to compose. Nothing was written."))
    #  W1744's screen at this door (FU-1906 part b), before anything is composed or written: the words the call sends
    from agentic_core.legal import specialist as _sp1767
    _sp1767.refuse_at_door(f"this entity's {section}", "vsb_compose", ("the entity's name", vsb.get("name")),
                           ("the problem its founder stated", vsb.get("challenge")),
                           *[(f"the founder's {k}", ((vsb.get(_SECTION_HOLDER[k]) or {}) if isinstance(
                               vsb.get(_SECTION_HOLDER[k]), dict) else {}).get(k))
                             for k in COMPOSABLE_SECTIONS if k != section and _founder_wrote1767(vsb, k)],
                           act="composed", kept="composed or written")
    comp = composer1767(vsb)
    if not comp["serves"]:
        raise HTTPException(status_code=409, detail=comp["said"])
    from agentic_core.ai import data_class as _dc1767
    prompt = _compose_prompt1767(vsb, section)
    _owner = user.get("username") if isinstance(user, dict) else None
    with _dc1767.by_rule([_dc1767.entity_domain(vsb_id)], prompt, *_compose_texts1767(vsb)) as _cls1767:
        meta = await gateway.query_meta(prompt, agent="vsb_body_compose", augment=False, owner_id=_owner,
                                        user_text=(str(vsb.get("challenge") or "") or None))
    served = meta.get("served_by")
    if gateway._is_floor(served):
        raise HTTPException(status_code=409, detail=FLOOR_NEVER_COMPOSES + (
            "No model answered the call, so the floor did." + (f" {_cls1767['kept_in']}." if _cls1767["kept_in"] else
                                                               _unticked181(comp))))
    #  review 1 of M31: the second line reads every block of Arabic script after NFKC folding (composed_text's
    #  holds_arabic_script, VOICE_ARABIC_RANGES), wider than the gateway's ARABIC_SCRIPT_RE: Arabic Extended-B and -C
    #  and the mathematical Arabic letters pass the gateway's rule, and none of them is saved either
    from agentic_core.religious_domain.composed_text import holds_arabic_script as _ar1767
    text = _public_prose(str(meta.get("output") or "")).strip()[:4000]
    #  review 2 of M31: Arabic spelled as HTML character references (&#1576; or &#x628;) passes both lines as plain
    #  ASCII, is saved, and renders as Arabic script where the section is shown as Markdown (the shipped repository's
    #  BUSINESS_PLAN.md): the reply is read again with its references resolved (nested ones too), and refused alike
    import html as _html1767
    _resolved1767 = text
    for _i1767 in range(4):
        _resolved1767 = _html1767.unescape(_resolved1767)
    if _ar1767(text) or _ar1767(_resolved1767):
        raise HTTPException(status_code=409, detail=(
            "The reply still carries Arabic script after the gateway's rule, so nothing was written: composed "
            "Arabic is never saved (W738)."))
    if len(text) < 10:
        raise HTTPException(status_code=409, detail="The model's reply held no text to save, so nothing was written.")
    #  review 1 of M31: the entity is read AGAIN after the call, with no await between this read and the save. A section
    #  the founder wrote while the model was composing is kept (never replaced), one another compose filled meanwhile
    #  is not pending, and a compose of another section that landed meanwhile is kept, not overwritten by a stale copy
    _now1767 = entity_for_caller(vsb_id, user)
    if not isinstance(_now1767, dict):
        raise HTTPException(status_code=404, detail=f"VSB {vsb_id} not found.")
    if _founder_wrote1767(_now1767, section):
        raise HTTPException(status_code=409, detail=f"{section}: {FOUNDERS_WORDS_KEPT}. Nothing was composed.")
    if not ((_now1767.get("body_pending") or {}) if isinstance(_now1767.get("body_pending"), dict) else {}).get(section):
        raise HTTPException(status_code=409, detail=(
            f"{section} is not pending on this entity now (it was composed while this call was out), so nothing was written."))
    vsb = _now1767
    holder_key = _SECTION_HOLDER[section]
    holder = vsb.get(holder_key) if isinstance(vsb.get(holder_key), dict) else {}
    vsb[holder_key] = dict(holder, **{section: text})
    if section == "concept":
        vsb["concept_source"] = "model"
    _at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _prov = {"who": (PLATFORM_MODEL if not meta.get("is_external") else OUTSIDE_MODEL), "served_by": served,
             "is_external": bool(meta.get("is_external")), "data_class": _cls1767["data_class"],
             "kept_in": _cls1767["kept_in"], "arabic": meta.get("arabic"), "composed_at": _at,
             "by": "the founder's click (POST /api/v1/vsb/{vsb_id}/body/{section}/compose)",
             **_reply_evidence(served)}
    _bp1767 = vsb.get("body_provenance") if isinstance(vsb.get("body_provenance"), dict) else {}
    vsb["body_provenance"] = dict(_bp1767, **{section: _prov})
    founder_wrote_section(vsb, section, text, source="model")
    _save_vsb(vsb)
    mark_repo_stale(vsb_id, f"the {section} was composed after this body was shipped")
    _screen1767 = _rescreen_after_founder_text(vsb_id)
    _plan1767 = _tell_plan_founder_wrote(vsb, section, text, source="model")
    return {"vsb_id": vsb_id, "section": section, "text": text, "source": "model", "provenance": _prov,
            "screen": _screen1767, "plan_record": _plan1767, "body_pending": vsb.get("body_pending"), "body_absent": vsb.get("body_absent"),
            "status": vsb.get("status"), "status_basis": vsb.get("status_basis"),
            "stage": vsb.get("stage"), "stage_basis": vsb.get("stage_basis"),
            "ai_provenance": {"served_by": {served: 1}, "any_external": bool(meta.get("is_external")),
                              **_reply_evidence(served)}}


DOMAINS_BASIS = ("Read when asked, and nothing is written: each Domain from the taxonomy (agentic_core/taxonomy.py), "
                 "what it costs from the price catalogue's free_always (agentic_core/economy/price_catalogue.json), "
                 "each tool's tier of review from the review register (the x-review-tool its route declares), and the "
                 "records that concern this entity from your own agreement, asset and GMP records whose concerns_entity "
                 "names it.")
#  F03 (W1972; the row W1767 found) - a GMP record may now name the entity it concerns (science/gmp_signoff.py), so the
#  caller's own GMP records naming this entity are listed (id, kind, QA state; never a body) and are no longer said to
#  be unlistable. With sign-in off the records kept without an owner are the one person's, so they are listed too.
GMP_SAID = ("GMP records: your own records whose concerns_entity names this entity, each with its QA state; a record's "
            "body is shown only where QA released it, on the record itself.")
RECORDS_OFF_SAID = ("agreement and asset records are kept only for a signed-in person, and sign-in is off, so none is "
                    "listed; GMP records that name this entity are listed")
NOT_LISTED_LAW = ("Law matters are not listed: the matter clerk keeps the Owner's own matter on this install, and it "
                  "names no entity.")


@router.get("/{vsb_id}/domains")
async def entity_domains(vsb_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """W1768 - every Domain and the Quran platform as the catalogue prices them, each Domain's tools with their tier of
    review, and the records that concern this entity. Reads only."""
    if user is not None and not isinstance(user, dict):
        user = None
    vsb = _cockpit_entity1767(vsb_id, user)
    from agentic_core.economy import price_catalogue as _pc1768
    try:
        cat = _pc1768.load()
    except _pc1768.CatalogueRefused as e:
        raise HTTPException(status_code=503, detail=("the price catalogue was refused, so nothing is said of what a "
                                                     "Domain costs: " + "; ".join(e.reasons)))
    fa, listed = cat["free_always"], cat["expanded"]["domains"]
    from agentic_core.taxonomy import DOMAINS as _D1768, DOMAIN_LABELS as _L1768
    from agentic_core.api import review_options as _ro1768
    from agentic_core.api._review_tier import review_statement as _rs1768
    from fastapi.routing import APIRoute as _AR1768
    tools: dict = {}
    for r in request.app.routes:
        if isinstance(r, _AR1768) and "POST" in (r.methods or set()):
            t = (r.openapi_extra or {}).get(_ro1768.TOOL_KEY)
            d = _ro1768.discipline_of(r.path)
            if t and d:
                st = _rs1768(str(t))
                tools.setdefault(d, []).append({"tool": str(t), "endpoint": r.path, "tier": st.get("tier"),
                                                "tier_label": st.get("label"), "tier_basis": st.get("basis")})
    domains = [{"domain": d, "label": _L1768.get(d, d), "page": f"/{d}", "free_always": d in listed,
                "price_said": fa.get("basis") if d in listed else None,
                "tools": sorted(tools.get(d, []), key=lambda x: x["endpoint"])} for d in _D1768]
    qep = {"name": "qep", "label": "the Quran platform (QEP)", "page": "/qep", "free_always": fa.get("qep") is True,
           "price_said": fa.get("basis") if fa.get("qep") is True else None}
    from agentic_core.auth.core import auth_enabled as _auth_on1768
    me = user.get("username") if (_auth_on1768() and isinstance(user, dict)) else None
    records: dict = {"agreements": [], "assets": []}
    from agentic_core.science import gmp_signoff as _gmp1972
    try:
        records["gmp"] = _gmp1972.concerning(vsb_id, me)                    # F03 (W1972) - the caller's own
        records["gmp_said"] = GMP_SAID
    except Exception as _e1972:                                             # the store could not be read whole: said
        records["gmp"] = []
        records["gmp_said"] = ("GMP records are not listed: the GMP store could not be read whole "
                               f"({type(_e1972).__name__}).")
    if me:
        from agentic_core.api import agreements as _ag1768, assets as _as1768
        parties, ags = _ag1768._read(_ag1768.PARTIES), _ag1768._read(_ag1768.AGREEMENTS)
        records["agreements"] = [_ag1768._summary(a, parties) for a in ags      # W2707 review 1 - by the id
                                 if _ag1768._yours(user, a) and a.get("concerns_entity") == vsb_id]
        records["assets"] = [_as1768._public(a, parties, ags) for a in _as1768._read(_as1768.ASSETS)
                             if _ag1768._yours(user, a) and a.get("concerns_entity") == vsb_id]   # W2707 r1
        records["said"] = "your own records whose concerns_entity names this entity"
    else:
        records["said"] = RECORDS_OFF_SAID                                 # F03 (W1972)
    from agentic_core.api import law as _law1768
    not_listed = [NOT_LISTED_LAW] if _law1768.matter_served_here() else []      # F03 (W1972) - GMP records are listed
    return {"vsb_id": vsb_id, "domains": domains, "qep": qep, "records": records, "not_listed": not_listed,
            "catalogue_version": cat.get("unrecorded_reads_as"), "basis": DOMAINS_BASIS, "wrote": False}


def _pack_content_hash(layers: dict, economy: dict, narrative: str, name: str = "") -> str:
    """W471 — the hash of what the pack CARRIES (layers · economy · narrative), so 'unchanged' means the pack
    is unchanged. The DCS seal covers only the narrative and its verdict, and a floor narrative is one constant
    string, so an identical seal meant an identical narrative, not an unchanged pack."""
    import hashlib as _h
    return _h.sha3_256(json.dumps({"name": name, "layers": layers, "economy": economy, "narrative": narrative},
                                  sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _pack_version(vsb_id: str, content_hash: str, ts: str) -> tuple[int, str, bool]:
    """(version, unchanged_since, unchanged): the version moves only when the content hash does; three assemblies
    of an unchanged VSB show ONE version, unchanged since the first of them. `unchanged` is decided by the hash,
    never by the clock (two assemblies in one second are still the same pack)."""
    p = _BOARDPACK_STORE / vsb_id / "latest.json"
    if p.exists():
        try:
            prev = json.loads(p.read_text(encoding="utf-8"))
            if prev.get("content_hash") == content_hash:
                return (int(prev.get("version") or 1),
                        str(prev.get("unchanged_since") or prev.get("generated_at") or ts), True)
            return int(prev.get("version") or 1) + 1, ts, False
        except (json.JSONDecodeError, OSError, ValueError):
            pass
    return 1, ts, False


@router.post("/{vsb_id}/board-pack")
async def generate_vsb_board_pack(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """Assemble a fresh Board Pack for the VSB from its live data (Constitutional · Strategic · Action ·
    Operational), with an in-house AI-CEO narrative — QMS-gated + compliance-screened + DCS-registered
    (document-controlled via the QMS-owned DCMS). The on-demand layer of the §17.3 Living Business System."""
    vsb = _require_vsb_access(vsb_id, user)
    _refuse_pending_name(vsb)   # W450 — no public surface under a pending working name
    _refuse_gated(vsb, "board pack")   # W452 (refuter F3) — the ship's parts honour the gate as the ship does
    name, challenge = vsb.get("name"), vsb.get("challenge", "")
    bp = _blueprint(vsb)                     # W301 - canonical accessor (both shapes)
    _refuse_empty_blueprint(vsb, bp)          # W471 — no concept recorded, no pack
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this entity's board pack", "vsb_copy", ("the entity's name", name),
                           ("the problem its founder stated", challenge))
    concept, commercial = _recorded_concept(vsb, bp), bp["commercialisation"]
    concept_source = _concept_source(vsb, bp)
    concept_label = "Concept" if concept_source == "blueprint" else "Founder's problem statement (no concept recorded yet)"

    # §17.3 (W496, FU-104) - THE CONSTITUTIONAL LAYER IS DERIVED, NOT AUTHORED. The mission was the
    # founder's problem with "Deliver: " in front of it, the vision was the problem verbatim, and the
    # values line is one constant string shared by every VSB this platform has ever made. The narrative
    # then called all four layers "live data". Each field now says where it came from, so a reader can
    # tell a derived line from something the founder or the Board actually wrote.
    #  P3.3 clause (4), W585 — THE VALUES ARE THE ENTITY'S OWN, OR THE FIELD SAYS THERE ARE NONE.
    #  W496 made the disclosure honest: `values_source` said "the platform's standing values line,
    #  identical for every VSB - this entity has not declared its own". But the clause contrasts
    #  disclosing with SHOWING - "an entity with none says so RATHER THAN showing the platform's" - and a
    #  reader skims the values, not the source beside them. So the platform's line is no longer put in
    #  the entity's values position at all. `values_source` is kept either way, because it is true
    #  either way, and it now names the entity's own declaration when there is one.
    _own_values = vsb.get("values") or (vsb.get("constitution") or {}).get("values")
    if isinstance(_own_values, (list, tuple)):
        _own_values = " · ".join(str(v).strip() for v in _own_values if str(v).strip()) or None
    _own_values = str(_own_values).strip() if _own_values else None
    #  W615 (FU-488) — the Owner's recorded mission and vision come first; the derivation is the named fallback
    _ow615 = _owner_written(vsb)
    _why615 = (f" (the business plan could not be read: {_ow615['_unreadable']})" if _ow615.get("_unreadable")
               else "; the business plan holds no Owner-written {}")
    constitutional = {"mission": (_ow615.get("mission") or f"Deliver: {challenge}")[:280],
                      "vision": (_ow615.get("vision") or challenge)[:280],
                      "values": _own_values if _own_values else
                                "NOT DECLARED - this entity has declared no values of its own",
                      "values_declared": bool(_own_values),
                      "mission_source": ("written by the Owner in the business plan" if _ow615.get("mission") else
                                         "derived from the founder's problem statement - not authored"
                                         + _why615.replace("{}", "mission")),
                      "vision_source": ("written by the Owner in the business plan" if _ow615.get("vision") else
                                        "the founder's problem statement, verbatim - not authored"
                                        + _why615.replace("{}", "vision")),
                      "values_source": (("declared by this entity itself" if _own_values else
                                         "this entity has declared no values of its own, and the "
                                         "platform's standing values line is NOT shown in their place - "
                                         "it is identical for every VSB and would read as this entity's")),
                      "genome_present": bool(vsb.get("genome_spec")), "entity": vsb_id}
    # §4 (W573, M1 R2.1) - the pack carries the stage's BASIS beside it, as it does the status's
    #  `stage_basis` only. A `stage_label` was added here too and the pre-flight's key screen caught
    #  it reaching NO surface: nothing renders the pack's operational fields individually, so a
    #  presentation helper here qualifies nothing. The label belongs where something prints it (the
    #  shipped README), and the BASIS belongs here, beside the null it explains.
    operational = {"stage": vsb.get("stage"), "stage_basis": vsb.get("stage_basis"),
                   "status": vsb.get("status"),
                   "generation": vsb.get("generation", 0), "domain": vsb.get("domain"),
                   "realm": vsb.get("realm"), "governance": (vsb.get("governance") or {}).get("status")}

    prov: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}
    # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what
    # they asked for is stored where even they cannot recall it.
    _owner_id = user.get("username") if isinstance(user, dict) else None
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the entity's board pack, of its domain
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([vsb.get("domain") or ""], name, concept, commercial, vsb.get("challenge")):
        meta = await gateway.query_meta(
            f"You are the AI CEO assembling a fresh Board Pack for the VSB '{name}'. Live data — stage: "
            f"{operational['stage']}; generation: {operational['generation']}; domain: {operational['domain']}; "
            f"governance: {operational['governance']}. {concept_label}: {concept[:500]}. Commercialisation: "
            f"{commercial[:400]}.\n\nProduce a concise board pack:\n## Executive Summary\n## Strategic Position\n"
            "## Action Priorities (this period)\n## Key Risks\n## Recommendation" + NO_FIGURES,
            agent="vsb-board-pack", augment=False,   # W332 — persisted board pack: no cross-request recall
            owner_id=_owner_id, user_text=(str(vsb.get("challenge") or "") or None))   # W651 (FU-675)
    sb = meta.get("served_by", "native")
    prov["served_by"][sb] = prov["served_by"].get(sb, 0) + 1
    prov["any_external"] = bool(meta.get("is_external"))
    # W450 (P1.2) — on the floor the "narrative" was the engine's marker, role line and headings
    # frame, stored raw as the Board's reading. A floor-served narrative is an honest pending
    # state; a model-served one is scrubbed of any provenance marker before it is filed.
    # §17.3 (W496, FU-104) - this said the constitutional layer and the strategic specification "are
    # live data". The constitutional layer is DERIVED from the founder's problem plus a constant values
    # line, and the strategic layer is empty whenever no CEO specification was composed - which is the
    # same condition that makes this narrative pending in the first place.
    #  W624 (FU-523, M1 v9 R3.0) — THE PENDING NARRATIVE IS COMPOSED FROM THE LAYERS IT INTRODUCES. It was a literal
    #  written before W585 and W615 and never updated, so it told the reader the constitutional layer came from
    #  "the platform's standing values line" (which W585 stopped showing) beside a values field reading NOT
    #  DECLARED, and from the founder's problem when the Owner had written a mission. It now reads each source.
    _c = constitutional
    narrative = (("narrative pending the owned model — this board pack has not been composed. The operational "
                  "snapshot below is live. Constitutional layer: mission " + str(_c.get("mission_source"))
                  + "; vision " + str(_c.get("vision_source")) + "; values "
                  + ("declared by this entity" if _c.get("values_declared") else
                     "NOT DECLARED - this entity has declared none and no platform line stands in for them")
                  + ". The strategic and action-plan layers each state their own source below: a CEO "
                    "specification, or the latest §17.3 cadence refresh, which is DERIVED from the plan's own "
                    "state and is not an analysis.")
                 if sb == "native" else _public_prose(meta.get("output", "") or "").strip())

    from agentic_core.vbs.quality import assure_delivery
    # W471 — the required sections are measured against the NARRATIVE alone. The 'Sections: …' preamble
    # used to be inside the measured text, so every pack read coverage 1.0 whatever the narrative held.
    qa = await assure_delivery(narrative, ["Executive Summary", "Strategic Position", "Action Priorities",
                                           "Recommendation"], label="board_pack",
                               served_by=prov["served_by"])
    # W485 (ledger v5 R2.3) — WHAT THE §11 SCREEN ACTUALLY READ. When the narrative is pending, the
    # screen read the pending-state SENTENCE, not the enterprise: a pack whose narrative had not been
    # composed came back compliance 'review' with compliant true, while the entity's own latest screen
    # was FAIL. The verdict now says whose text it is, a pending pack reports the pack's compliance as
    # not assessable, and the ENTITY's latest §11 verdict travels on the pack beside it.
    _pending_narrative = (sb == "native")
    _comp = ((qa.get("quality") or {}).get("compliance") or {})
    if _comp:
        _comp["screened_subject"] = ("the pending-state sentence — the narrative has not been composed, "
                                     "so this verdict is about a placeholder and says nothing about the "
                                     "enterprise" if _pending_narrative else
                                     "the board pack's composed narrative")
        if _pending_narrative:
            # W485 (refutation) — `assessable: False` beside an untouched `overall` had NO READER: the
            # chip, the DCS-sealed record and every consumer still read 'review' as the PACK's verdict.
            # The field they read is the one that has to tell the truth, so the pack's overall is None
            # and the screen's verdict about the placeholder is kept, named as what it is.
            _comp["assessable"] = False
            _comp["overall_of_screened_text"] = _comp.get("overall")
            _comp["overall"] = None
            _comp["compliant"] = None
            _comp["sealed_note"] = ("the QMS record sealed below covers the pending-state sentence, "
                                    "which is what was delivered when it was sealed")
    # W485 (refutation) — THREE STATES, never two. "We could not ask" was being reported as the
    # positive claim "this entity has never been screened": an unreadable history, and any exception
    # in the lookup itself, both fell into the same None as a genuinely unscreened entity. `known`
    # separates them — False means the question could not be answered, and the reader is told which.
    _entity_screen, _lookup_failed, HISTORY_UNREADABLE = None, None, "unreadable"
    try:
        from agentic_core.economy.living_vsbs import _latest_screen, HISTORY_UNREADABLE
        _entity_screen = _latest_screen(vsb_id)
    except Exception as _exc:
        _lookup_failed = str(_exc)[:160] or _exc.__class__.__name__
    _unreadable = (_entity_screen == HISTORY_UNREADABLE)
    _entity_compliance = {
        "verdict": (None if (_unreadable or _lookup_failed) else _entity_screen),
        "known": not (_unreadable or _lookup_failed),
        "never_screened": bool(not _unreadable and not _lookup_failed and _entity_screen is None),
        "basis": ("the compliance history could not be read" if _unreadable else
                  f"the compliance history could not be consulted: {_lookup_failed}" if _lookup_failed else
                  "this entity has never been screened" if _entity_screen is None else
                  "the entity's latest §11 screen, from the per-VSB compliance history"),
    }
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    # §17.3 (W496, FU-104) - the strategic layer was `{"ceo": {}}` on every entity whose CEO
    # specification had not been composed, and the action layer is the standing board roster rather
    # than a plan. The page showed a chip listing all four layer names as PRESENT. Each layer now
    # carries whether it holds anything and what it is.
    _ceo_spec = vsb.get("ceo_specification") or {}
    _board = vsb.get("board") or {}
    # §17.3 (W573, M1 R3.1) - `present` WAS TRUTHINESS, so the placeholder string "content pending the
    # owned model ..." counted as a composed strategic layer and the basis then asserted "the AI CEO
    # specification recorded on this entity". `holds` is the measurement and `present` is derived from
    # it, so no reader has to know the difference between a field existing and a layer holding
    # something. FOUR states, because three were not enough: the board roster is neither a placeholder
    # nor empty - it is real content that is not an action plan, and its own basis has always said so.
    #  P3.3 clause (3), W585 — the refreshes for THIS entity's plan scope, read once and handed to the
    #  two layers that §17.3 says are assembled from them.
    _strat_refresh = _cadence_latest(vsb_id, "strategic")
    _act_refresh = _cadence_latest(vsb_id, "action_plan")
    layers = {
        "constitutional": constitutional,                                  # derived (see the sources above)
        "strategic": _strategic_layer(_ceo_spec, _strat_refresh,
                                      founder_texts=(_blueprint(vsb)["concept"], _blueprint(vsb)["commercialisation"]),
                                      source=vsb.get("ceo_specification_source")),
        "action_plan": _action_plan_layer(_board, _act_refresh),
        "operational": operational,                                         # live snapshot
    }
    #  W661 (ledger v15 FU-705, FU-710) - WHAT THE OWNER WROTE IS IN THE PACK, AND THE COUNTS ARE OF NOW. The two
    #  layers above are assembled from the last APPLIED refresh; once the Owner edits a field the cadence only
    #  proposes, so the derived sentence stays as it was before the edit. The plan is read here, once.
    try:
        from agentic_core.api import business_plan as _bp661
        _plan661 = _bp661._load(vsb_id)
        _oe661 = _plan661.get("owner_edits") if isinstance(_plan661.get("owner_edits"), dict) else {}
        _objs661 = [o for o in (_plan661.get("objectives") or []) if isinstance(o, dict)]
        _open661 = [o for o in _objs661 if str(o.get("status") or "") != "done"]
        _written661 = {f: {"text": _plan661.get(f), "edited_at": _oe661.get(f)}
                       for f in ("strategy", "concept", "vision", "mission", "executive_summary")
                       if _oe661.get(f) and str(_plan661.get(f) or "").strip()}
        _s661, _a661 = layers["strategic"], layers["action_plan"]
        _s661["objectives_on_plan_now"] = len(_objs661)
        _a661["open_objectives_now"] = len(_open661)
        _a661["objectives_now_basis"] = (f"the plan holds {len(_open661)} open objective(s) as this pack was "
                                         f"assembled; the sentence above is of the time it is dated")
        if _written661:
            _s661["owner_written"] = _written661
            _ra661 = str(_s661.get("refresh_at") or "")
            #  >= : the stamps are to the second, and an edit made in the same second as a refresh is not in it
            _newer661 = sorted(f for f, v in _written661.items() if str(v["edited_at"]) >= _ra661)
            _s661["holds"], _s661["present"] = "content", True
            _s661["basis"] = (
                f"THE OWNER WROTE {', '.join(sorted(_written661))} on this entity's plan; those words are in "
                f"owner_written and are this layer's content. "
                + ((f"The derived sentence beside them was composed at {_ra661 or 'an unrecorded time'}, BEFORE "
                    f"the Owner's edit of {', '.join(_newer661)}; it is kept and is not the current position. ")
                   if _newer661 else "")
                + f"The plan holds {len(_objs661)} objective(s) now. " + str(_s661.get("basis") or ""))
    except Exception as _e661:                    # noqa: BLE001 - the pack is still assembled, and says so
        layers["strategic"]["owner_written_error"] = (
            f"the entity's plan could not be read ({type(_e661).__name__}), so this layer does not show what "
            f"the Owner wrote or the plan's current counts")
    # constitutional and operational are derived fresh from the entity on every pack, so they always
    # hold something - but they say so here rather than being present by KEY NAME, which is what the
    # old membership test did and what made the count unfalsifiable for two of the four.
    for _k in ("constitutional", "operational"):
        layers[_k].setdefault("holds", "content")
        #  W639 (ledger v14 R3.1) — BACK INSIDE THE LOOP. W635 inserted the vision-note block below after the
        #  loop's first line, and these two lines, keeping their indentation, fell inside its `if`: they ran
        #  only when the note fired and only for the last layer, so a layer that holds content was counted
        #  as empty.
        layers[_k].setdefault("present", True)
        layers[_k].setdefault("basis", "derived fresh from this entity when the pack was assembled; "
                                       "each field above carries its own source")
    #  W635 (FU-584) - ONE VISION PER PACK, or the difference is named. The strategic refresh quotes the plan's
    #  vision field, which may be the platform's template; the constitutional layer uses only an Owner-written one.
    _sc584 = str((layers.get("strategic") or {}).get("content") or "")
    _cv584 = str(constitutional.get("vision") or "")
    #  W638 (FU-590) — COMPARED WITH THE VISION THE REFRESH QUOTED, NOT WITH THE PARAGRAPH. The strategic text
    #  also quotes the mission, which carries the founder's problem statement, and the constitutional vision
    #  IS that statement: searching the whole paragraph therefore always found it and this note never fired.
    #  The segment is cut on the refresh's own delimiters (cadence._compose).
    _qv638 = _sc584.partition("vision on record: ")[2]
    for _stop638 in ("; mission on record:", "; no mission is on record"):
        _qv638 = _qv638.partition(_stop638)[0]
    _qv638 = _qv638.strip().rstrip(".")
    if _qv638 and _cv584 and _qv638[:60] != _cv584.strip()[:60]:
        layers["strategic"]["vision_note"] = (
            "the vision quoted in this strategic refresh is the business plan's vision FIELD, which is not "
            "Owner-written here (a platform template); the pack's vision is the constitutional layer's: "
            + str(constitutional.get("vision_source")))
    layers_present = sorted(k for k, v in layers.items() if v.get("present"))
    # EVERY LAYER'S STATE, REACHABLE. The page could only reach a basis through the "N empty" chip,
    # which renders only when a layer is absent - so with all four counted present, no basis could be
    # read at all, including action_plan's admission that it is not a plan. The pack now carries the
    # whole map so a reader never depends on something being wrong in order to see what is wrong.
    layers_state = {_k: {"holds": _v.get("holds"), "basis": _v.get("basis")}
                    for _k, _v in layers.items()}
    economy = vsb.get("economy") or {}
    # W485 (refutation) — the entity verdict is ON the pack, so it is part of what the pack SAYS:
    # excluded from the hash, a pack whose entity verdict had flipped to FAIL still reported itself
    # "unchanged since" the version that said review.
    # W493 (refutation) - the pack's hash covered the entity's `generation`, which a FILING cycle no
    # longer advances, so an evolve stopped producing a new pack version. What genuinely changed is
    # material for a board: a cycle ran and proposals are awaiting the Owner's approval. The stamp
    # carries that, so the pack versions on the fact that actually moved.
    _evo_stamp = ("§8-evolution:cycles=" + str(int(vsb.get("evolution_cycles_run", 0)))
                  + "/gen=" + str(int(vsb.get("generation", 0)))
                  + "/pending=" + str(vsb.get("evolution_pending_cca") or "none")
                  + "/proposals=" + str(len(vsb.get("evolution_proposals") or [])))
    _entity_stamp = ("§11-entity:" + str(_entity_compliance.get("verdict"))
                     + "/" + str(_entity_compliance.get("known")) + _evo_stamp)
    content_hash = _pack_content_hash(layers, economy, narrative + _entity_stamp, str(name or ""))
    version, unchanged_since, unchanged = _pack_version(vsb_id, content_hash, ts)
    #  W656 (ledger v15 R3.1) - REGISTER THE PACK, NOT ITS NARRATIVE. `dcs_hash` was the narrative's quality-record
    #  hash, and a floor narrative is one constant text: different packs, of different entities, shared it.
    _pack_dcs, _pack_dcs_why = None, None
    try:
        if unchanged:
            #  the same content is the same controlled document: reuse the hash its version was registered with
            _prev656 = json.loads((_BOARDPACK_STORE / vsb_id / "latest.json").read_text(encoding="utf-8"))
            if _prev656.get("content_hash") == content_hash and _prev656.get("dcs_scope") == "pack":
                _pack_dcs = _prev656.get("dcs_hash")
        if not _pack_dcs:
            from agentic_core.vbs.registry import qms as _qms656
            _pack_dcs = await _qms656.control_document(
                f"vsb_board_pack:{vsb_id}:v{version}",
                {"vsb_id": vsb_id, "version": version, "content_hash": content_hash}, "AI CEO")
    except Exception as _exc656:
        _pack_dcs, _pack_dcs_why = None, f"{type(_exc656).__name__}: {str(_exc656)[:120]}"
    pack = {
        "vsb_id": vsb_id, "name": name, "kind": "board_pack", "generated_at": ts,
        "owner_id": vsb.get("owner_id"),       # W838 (FU-746) - who owns the record: the entity's owner, stamped on it
        "layers": layers,
        # W496 (FU-104) - the page chipped all four names as present; this is the measured list
        "layers_present": layers_present,
        # W573 (M1 R3.1) - and what each layer HOLDS, so a basis is reachable for every layer
        # rather than only for the ones that are missing
        "layers_state": layers_state,
        "economy": economy,
        "narrative": narrative,
        "ai_provenance": prov,
        "quality_assurance": qa,
        # W485 — the ENTITY's own latest §11 verdict, beside the pack's. They are different questions
        # and were being read as one: a pack screened green while its enterprise stood at FAIL.
        "entity_compliance": _entity_compliance,
        # W471 — what the pack carries, versioned: the same content is the same version, said as unchanged since
        "content_hash": content_hash,
        "concept_source": concept_source,        # blueprint | challenge — what grounded the pack, said plainly
        "concept_note": ("" if concept_source == "blueprint" else
                         "no concept recorded yet — this pack is grounded in the founder's problem statement; record a "
                         f"concept at POST /api/v1/vsb/{vsb_id}/concept"),
        "version": version,
        "unchanged_since": unchanged_since,
        "unchanged": unchanged,
        # DCS registration: the document-control hash from the QMS-owned DCMS (ISO 9001 §7.5)
        "dcs_registered": bool(_pack_dcs),
        "dcs_hash": _pack_dcs,
        "dcs_scope": "pack",
        "dcs_covers": (f"this pack: version {version} of entity {vsb_id}, content hash {content_hash[:16]}… "
                       f"(layers, economy, narrative and the entity's verdict)" if _pack_dcs else
                       f"NOT REGISTERED - the pack could not be placed under document control ({_pack_dcs_why})"),
        #  the narrative's own quality record, under its own name: it never covered the pack
        "narrative_record_hash": qa.get("quality", {}).get("quality_record_hash"),
        "note": ("Living Business System — on-demand Board Pack, assembled fresh from live data"
                 + (", registered under document control as this version." if _pack_dcs else
                    "; NOT registered under document control.")),
    }
    root = _BOARDPACK_STORE / vsb_id
    root.mkdir(parents=True, exist_ok=True)
    # W471 — one file per ASSEMBLY: named by the second alone, two assemblies in one second overwrote each other
    # and the history under-counted (three assemblies read as two)
    atomic_write_json(root / f"{ts.replace(':', '-')}-{uuid.uuid4().hex[:6]}.json", pack)   # W1517 (FU-1916) - written whole by replace
    atomic_write_json(root / "latest.json", pack)   # W1517 (FU-1916) - written whole by replace
    try:
        biobus.fire_signal("cognitive", "vsb.board_pack", f"{name}: board pack assembled", 0.6)
    except Exception:
        pass
    return pack


@router.get("/{vsb_id}/board-pack")
async def get_vsb_board_pack(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """Retrieve the latest Board Pack for a VSB (assembled fresh on each POST)."""
    # W364 — a board pack carries the VSB's financial + strategic content; the POST that generates
    # it was scoped but these READS were not, so another tenant could fetch it. 404-never-403.
    _require_vsb_access(vsb_id, user)
    p = _BOARDPACK_STORE / vsb_id / "latest.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"No board pack assembled for VSB {vsb_id} yet.")
    return json.loads(p.read_text(encoding="utf-8"))


@router.get("/{vsb_id}/board-packs")
async def list_vsb_board_packs(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """List the VSB's Board Pack history (each is a fresh, DCS-registered point-in-time pack)."""
    _require_vsb_access(vsb_id, user)   # W364 — same scoping as the pack itself
    root = _BOARDPACK_STORE / vsb_id
    packs = []
    if root.exists():
        for fp in sorted(root.glob("*.json"), reverse=True):
            if fp.name == "latest.json":
                continue
            try:
                d = json.loads(fp.read_text(encoding="utf-8"))
                packs.append({"generated_at": d.get("generated_at"), "dcs_hash": d.get("dcs_hash"),
                              "dcs_registered": d.get("dcs_registered"),
                              "version": d.get("version"), "content_hash": d.get("content_hash"),
                              "unchanged_since": d.get("unchanged_since")})
            except (json.JSONDecodeError, OSError):
                pass
    versions = len({p.get("content_hash") for p in packs if p.get("content_hash")})
    return {"vsb_id": vsb_id, "board_packs": packs, "total": len(packs),
            "versions": versions,                      # W471 — distinct packs, not assemblies
            "note": "each assembly is filed; the version moves only when what the pack carries changes"}


# ── §17.4 Mode 3 — optional human review gates at any Concept→Commercialisation stage (set in the VSB
# genome). Configurable per-VSB; each gate config + human decision is append-only DCS-audited (§17.5).
_LIFECYCLE_STAGE_IDS = [s[0] for s in _CONCEPT_TO_COMMERCIALISE_STAGES]


def _lifecycle_meta() -> list[dict]:
    return [{"id": sid, "name": nm, "description": desc} for sid, nm, desc in _CONCEPT_TO_COMMERCIALISE_STAGES]


def _gate_status(rg: dict, stage: str) -> dict:
    gated = stage in (rg.get("stages") or [])
    dec = (rg.get("decisions") or {}).get(stage)
    if not gated:
        status = "not_gated"
    elif dec:
        status = "approved" if dec.get("decision") == "approve" else "rejected"
    else:
        status = "pending"
    return {"stage": stage, "gated": gated, "status": status, "decision": dec,
            "blocks_progress": gated and (not dec or dec.get("decision") == "reject")}


def _gates_blocking(vsb: dict) -> list:
    """W452 (P1.4, ledger 1.4 / R2.2 R3.1) — the gated stages whose human review is PENDING or
    REJECTED. `blocks_progress` had exactly one reader — its own GET endpoint, whose docstring
    promised it was 'used by the lifecycle to honour Mode 3' — and a rejected design gate stopped
    nothing (measured: ship, evolve, cascade, orchestrate, swarm run and establish all 200, byte for
    byte the same with the gate rejected, pending, approved or absent)."""
    rg = vsb.get("review_gates") if isinstance(vsb.get("review_gates"), dict) else {"stages": [], "decisions": {}}
    return [st for st in (_gate_status(rg, s) for s in (rg.get("stages") or [])) if st.get("blocks_progress")]


def _gate_block_reason(vsb: dict) -> str | None:
    """One line for the non-raising callers (the heartbeat's held actions, apply_approved_evolution's
    honest no-op): why this entity may not move, or None."""
    blk = _gates_blocking(vsb)
    if not blk:
        return None
    return "review gate blocks progress (Mode 3): " + ", ".join(f"{b['stage']} {b['status']}" for b in blk)


#  W593 (FU-425) — THE OPERATING TERM, exported so a counter elsewhere reads it rather than
#  retyping it. Retyped vocabularies are how this figure broke twice: W438 counted "active"
#  when the writer wrote "operational", and after W496 derived the status the Organism page
#  still counted "operational"/"active" while this function returned "operating".
OPERATING_STATUS = "operating"


def _rederive(vsb: dict) -> dict:
    """W614 (FU-482, M1 v8 R2.2) — RE-DERIVE THE STATUS AND STAGE WHEREVER THE FACTS THEY ARE READ FROM CHANGE.

    _derived_status ran once, at birth. A gate approved afterwards, and a body shipped after that, left the
    entity reading "held — a review gate blocks progress: design pending", and the shipped README repeated it.
    A status derived from facts is only as current as the last time it was derived, so every writer of those
    facts (the gate configuration, a gate decision, the ship) derives it again. Mutates and returns `vsb`.
    """
    #  ledger v17 R2.1 - Genesis stamps `ceo_specification_source: founder_input` on whatever its request
    #  carried, the platform's pending marker and an empty string included. The source is derived here, with
    #  the status, in the two words the spawn door already uses for the same facts.
    if vsb.get("ceo_specification_source") == "founder_input":
        _spec21 = vsb.get("ceo_specification")
        if not str(_spec21 or "").strip():
            vsb["ceo_specification_source"] = "absent"
        elif isinstance(_spec21, str) and _spec21.strip().startswith("content pending the owned model"):
            vsb["ceo_specification_source"] = "pending"
    _st, _st_basis = _derived_status(vsb)
    _sg, _sg_basis = _derived_stage(vsb)
    vsb.update(status=_st, status_basis=_st_basis, stage=_sg, stage_basis=_sg_basis,
               body_provided=_body_provided(vsb),          # W670 (R2.6) - a NEW field; status keeps its meaning
               status_derived_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    return vsb


#  P3.30 r6 (ledger v16 R2.12) - WHAT "OPERATING" MEANS, SAID BESIDE THE WORD. The status is true: the
#  heartbeat is tending the entity. What a founder reads into it - an enterprise with customers - is not
#  what it measures, and nothing on the page said so. The sentence lists the heartbeat steps that are
#  switched on NOW (read from the heartbeat, not typed), and then says what no beat contains.
_BEAT_STEPS_R6 = (("auto_economy", "runs a paced economy cycle on its books, in virtual WST"),
                  ("auto_compliance", "re-screens it against the compliance word lists"),
                  ("auto_evolve", "runs an evolution cycle that files proposals for it"))


def _operating_means(vsb: dict):
    """None unless the entity's status is 'operating'; then one sentence, built from the heartbeat's levers."""
    if vsb.get("status") != OPERATING_STATUS:
        return None
    try:
        from agentic_core.organism.heartbeat import heartbeat as _hb
        _on = [w for a, w in _BEAT_STEPS_R6 if bool(getattr(_hb, a, False))]
    except Exception:                           # noqa: BLE001 - said, never guessed
        _on = None
    _did = ("which of its steps are switched on could not be read" if _on is None else
            "no step that touches this entity is switched on" if not _on else "; ".join(_on))
    return ("'Operating' means the organism is tending this entity on the heartbeat. On a beat it: " + _did
            + ". It does not mean customers are being served: no order, no delivery to a customer and no "
            "satisfaction reading is part of a beat.")


#  W753 (FU-1048) - the Owner's own words for a record made before new records were stamped with their identity
OWNER_STAMP_PREDATES = "made before owner stamping"


def owner_stamp_view(record) -> dict:
    """W753 (FU-1048; the Owner's ruling of 2026-10-14) - how this record's owner was decided, for every reader:
    {"stamped_at_creation", "label", "basis"}. A record made since carries `owner_stamped`. One made before does
    not and is NEVER rewritten: an old record under the single-user label is labelled HERE, at the read, and the
    label is not stored. Total: whatever it is handed, it answers."""
    from agentic_core.config import SINGLE_USER_LABEL
    rec = record if isinstance(record, dict) else {}
    if rec.get("owner_stamped") is True:
        return {"stamped_at_creation": True, "label": None,
                "basis": str(rec.get("owner_stamp_basis") or "stamped when the record was made")}
    if rec.get("owner_id") == SINGLE_USER_LABEL:
        return {"stamped_at_creation": False, "label": OWNER_STAMP_PREDATES,
                "basis": (f"made before new records were stamped with the configured owner, so it carries the "
                          f"single-user label '{SINGLE_USER_LABEL}' it was made with. The record is not rewritten: "
                          f"this label is given at the read and is not stored on it.")}
    return {"stamped_at_creation": False, "label": None,
            "basis": ("made before owner stamping; the owner shown is the one its creating request carried, and the "
                      "record is not rewritten" if rec.get("owner_id") else
                      "made before owner stamping and names no owner; none is invented for it")}


def _read_view(vsb: dict) -> dict:
    """W668 (ledger v16 R2.2) - WHAT A READER IS GIVEN: the status, the stage and the living statement as they
    are NOW. They were derived when a gate, a body section or the ship changed, and never when the heartbeat
    did - so an entity went on reading "operating - the heartbeat is tending this entity" after the heartbeat
    was stopped, beside a roster saying Self-run was off. The stored record is not rewritten by a read; this
    is a copy, and `status_derived_at` on it is the moment of the read."""
    v = dict(vsb)
    v["owner_stamp"] = owner_stamp_view(vsb)        # W753 (FU-1048) - given at this read, never stored
    from agentic_core.economy.entities import NO_COMPANY_FORMED as _ncf1757
    v["no_company_formed"] = _ncf1757               # W1757 (M19) - given at this read, never stored
    try:
        _rederive(v)
        if isinstance(v.get("living"), dict) and v["living"].get("registered") is not False:
            from agentic_core.economy.living_vsbs import living_statement
            v["living"] = {**living_statement(), "read_at": v.get("status_derived_at")}
        v["operating_means"] = _operating_means(v)     # P3.30 r6 - from the status derived just above
        #  W735 (FU-832) - THE RULE, stated: which sections a founder may write in their own words, and where
        _vid735 = str(v.get("vsb_id") or "")
        v["founder_writable_sections"] = {"concept": f"POST /api/v1/vsb/{_vid735}/concept",
                                          **{s: f"POST /api/v1/vsb/{_vid735}/body/{s}" for s in sorted(_FOUNDER_SECTIONS)}}
        #  W735 (FU-853) - which door established this entity, as its record says; not recorded is said, never guessed
        if not v.get("established_through"):
            _gs735 = v.get("genome_spec") if isinstance(v.get("genome_spec"), dict) else {}
            _origin735 = str(_gs735.get("origin") or "")
            if _origin735 == "genesis_journey":
                #  made by Genesis before the field existed: its genome records that origin (genesis.py genome_spec)
                v["established_through"] = "genesis_journey"
                v["established_through_basis"] = ("read from this entity's genome, whose origin the Genesis journey "
                                                  "records when it establishes an entity; the record itself predates "
                                                  "the field")
            else:
                v["established_through"] = None
                v["established_through_basis"] = (
                    "not recorded on this entity: it predates the field and its genome names no origin" if not _origin735
                    else f"not recorded as a door: its genome's origin is '{_origin735}', which no establishing door writes")
    except Exception as _exc668:                # noqa: BLE001 - the stored view is returned, and says so
        v["read_view_error"] = f"{type(_exc668).__name__}: the status below is the STORED one, not derived now"
    return v


SCREEN_HELD_STATUS = "held - screen failed"


def _screen_hold(vsb: dict):
    """W663 (ledger v15 FU-690) - is this entity's LATEST section-11 screen a FAIL? Returns the failed frameworks
    (a list, possibly empty when the record names none), None when the latest screen did not fail or there is
    none, and the string "unknown" when the history could not be read - which is NOT a hold: a status must not
    say an entity is held on a record nobody could read (the ship route answers that case with its own 503)."""
    _id = str(vsb.get("vsb_id") or vsb.get("entity_id") or "")
    if not _id:
        return None
    try:
        from agentic_core.economy import living_vsbs as _lv663
        _h = (_lv663._history().get(_id) or {})
    except Exception:                          # noqa: BLE001 - unknown, said as unknown
        return "unknown"
    if _h.get("overall") != "fail":
        return None
    return [str(v.get("framework")) for v in (_h.get("verdicts") or [])
            if isinstance(v, dict) and v.get("status") == "fail"]


#  W670 (ledger v16 R2.5) - WHAT THE HOLD REFUSES, AND WHAT IT DOES NOT, IN ONE PLACE. The basis named two
#  groups of doors in a phrase; the entity's repository could still be generated, read a file at a time and
#  re-run, and the entity could still file evolution proposals. Each name in SCREEN_REFUSES is the `what` a
#  route hands to _refuse_if_screen_failed; each name in SCREEN_LEAVES_OPEN is a door that does not call it.
#  A guard drives every door and compares it with these two tuples, so the sentence cannot drift from the code.
SCREEN_REFUSES = ("repository ship", "repository download", "website", "web app", "phone app", "repository generation", "repository cascade")
SCREEN_LEAVES_OPEN = ("repository file read", "evolution proposals")


def _screen_hold_basis(frameworks) -> str:
    return ("its latest section-11 screen FAILED"
            + (f" ({', '.join(frameworks)})" if frameworks else "")
            + ": its economy is held and these are refused until the screen no longer fails: "
            + ", ".join(SCREEN_REFUSES)
            + ". Not refused by the screen: " + ", ".join(SCREEN_LEAVES_OPEN)
            + ". The screen is a word list - it matched a term it refuses and has not assessed the enterprise")


def _derived_status(vsb: dict) -> tuple:
    """§3.3 (W496, FU-100) — THE STATUS IS DERIVED FROM FACTS, NEVER WRITTEN AS A LITERAL.

    Every establish path stored `status: "operational"` and `stage: <the requested scope>` whatever the
    entity's real state, so an entity with four body sections pending, a FAILED first compliance screen,
    a held first cycle and Self-run off was served, badged and shipped as "operational · governance
    allowed". The facts that decide it already existed and were read by nobody: the review gates
    (`_gates_blocking`), the body's pending sections (`body_pending`), and whether the heartbeat is
    actually tending the entity (the living roster's `autonomous_cycles`).

    Returns (status, basis). The status is one of: `held` (a review gate blocks progress), `body pending`
    (a section still awaits the owned model), `registered — not operating` (nothing tends it), or
    `operating`.
    """
    #  W663 (FU-690) - THE SCREEN FIRST. A failed screen holds the economy and refuses the ship whatever the
    #  gates and the body say, and this status said none of it.
    _sh663 = _screen_hold(vsb)
    if isinstance(_sh663, list):
        return (SCREEN_HELD_STATUS, _screen_hold_basis(_sh663))
    blk = _gates_blocking(vsb)
    if blk:
        return ("held", "a review gate blocks progress (Mode 3): "
                + ", ".join(f"{b['stage']} {b['status']}" for b in blk))
    pend = [k for k, v in (vsb.get("body_pending") or {}).items() if v]
    if pend:
        #  W701 - the sections NOBODY PROVIDED were said only beside `operating`. An entity that is waiting,
        #  or not operating, has the same absent sections and its basis said nothing of them.
        return ("body pending", f"{len(pend)} body section(s) still await the owned model: "
                                + ", ".join(sorted(pend)) + _absent_clause(vsb))
    try:
        from agentic_core.economy.living_vsbs import living_statement
        _live = living_statement()
        if not _live.get("autonomous_cycles"):
            return ("registered - not operating", str(_live.get("autonomous_operation")
                                                     or "autonomous economy cycles are off")
                    + _absent_clause(vsb))
    except Exception as e:
        return ("registered - operation unknown",
                f"the living roster could not be read, so whether anything tends this entity is not "
                f"known ({type(e).__name__})")
    return (OPERATING_STATUS, "review gates clear, no body section pending, and the heartbeat is tending "
                         "this entity on the circadian beat" + _absent_clause(vsb))


#  §4 (W573, M1 R2.1 / FU-377) — THE §4 LIFECYCLE ORDER. A section is only reached once the ones
#  before it are composed, so the order is part of the measurement and not a display preference.
_BODY_STAGE_ORDER = ("concept", "design", "operations", "commercialisation")


def _absent_clause(vsb: dict) -> str:
    """W670 (ledger v16 R2.6) - the sections NOBODY PROVIDED, said beside a status that does not read them.
    `operating` is decided by the screen, the gates, the pending map and the heartbeat; an entity with no
    concept, design or commercialisation reads `operating` like any other. The value keeps its meaning for
    its readers (widening it would empty the operating count - see genesis._resolve_body_fields); the basis
    carries the other fact. Empty when no section is recorded absent."""
    absent = vsb.get("body_absent")
    names = [k for k in _BODY_STAGE_ORDER if isinstance(absent, dict) and absent.get(k)]
    if not names:
        return ""
    return ((". None of its body was ever provided" if len(names) == len(_BODY_STAGE_ORDER) else
             f". {len(names)} of its {len(_BODY_STAGE_ORDER)} body sections were never provided")
            + f" ({', '.join(names)}); this status is read from the review gates, the pending map and the "
              "heartbeat, and does not read whether a section was provided")


def _body_provided(vsb: dict):
    """W670 (R2.6) - the body sections that hold something a person or a model provided: named by a map and
    neither absent nor pending. None when neither map names a section - not known, which is not 'none'."""
    pend, absent = vsb.get("body_pending"), vsb.get("body_absent")
    pend = pend if isinstance(pend, dict) else {}
    absent = absent if isinstance(absent, dict) else {}
    known = [k for k in _BODY_STAGE_ORDER if k in pend or k in absent]
    if not known:
        return None
    return [k for k in known if not absent.get(k) and not pend.get(k)]


def _derived_stage(vsb: dict) -> tuple:
    """§4 (W573, M1 R2.1) — THE STAGE REACHED, DERIVED. The sibling `_derived_status` never fixed.

    Read that function's own docstring: it says every establish path stored `status: "operational"`
    AND `stage: <the requested scope>` whatever the entity's real state. W496 derived the status and
    left the stage, so `stage: "commercialise"` went on being written as a constant at birth — and
    printed by three readers (the cockpit badge, the shipped README, the Board Pack's operational
    layer) directly beside a status of "body pending" and a basis naming four sections that still
    await the owned model. The entity said in one field that it had commercialised and in the next
    that it had not composed its concept.

    THE STAGE IS THE FURTHEST SECTION COMPOSED WITHOUT A GAP, which is stricter than "the last one
    composed": a commercialisation written while the concept is still pending does not carry the
    entity past the concept, and reporting it would reproduce the defect one section along. Sections
    composed out of order are counted and named in the basis rather than silently ignored.

    Returns (stage, basis). THE STAGE IS None WHEN NOTHING IS REACHED OR NOTHING IS KNOWN, and those
    are different: the basis says which. `scope` is untouched — that is the ambition the founder
    asked for, and it is legitimately "commercialise" on an entity that has reached nothing.
    """
    pend = vsb.get("body_pending")
    #  W593 (FU-423, M1 R2.1) — AND THE SECTIONS NOBODY PROVIDED. This read `body_pending` alone, which
    #  records only "the floor composed this and a real model is awaited" - so a section the founder left
    #  EMPTY came back False, no gap was found, and this sentence said "every §4 section on this entity is
    #  composed" about an entity that had composed none. `body_absent` is the other half, kept as its own
    #  map because `body_pending` drives the entity STATUS and widening it would make every entity
    #  body-pending forever. A section is not composed if either map claims it, and the basis says WHICH:
    #  an absent section and a floor-composed one are different states.
    absent = vsb.get("body_absent")
    absent = absent if isinstance(absent, dict) else {}
    if not isinstance(pend, dict) or not pend:
        return (None, "no body-pending map is recorded on this entity, so which §4 sections it has "
                      "composed is NOT KNOWN - which is not the same as having composed none, and "
                      "not the same as having composed them all")
    known = [k for k in _BODY_STAGE_ORDER if k in pend or k in absent]
    if not known:
        return (None, "the body-pending map names no §4 lifecycle section (it holds "
                      + ", ".join(sorted(map(str, pend))) + "), so the stage reached is NOT KNOWN")

    def _blocked(k):
        """(is it not composed, why) - the two reasons are reported, never merged."""
        if absent.get(k):
            return True, "was never provided"
        if pend.get(k):
            return True, "still awaits the owned model"
        return False, ""

    reached, blocked_at, blocked_why = None, None, ""
    for k in known:
        _b, _why = _blocked(k)
        if _b:
            blocked_at, blocked_why = k, _why
            break
        reached = k
    _after = known[known.index(reached) + 1:] if reached else known
    ahead = [k for k in _after if not _blocked(k)[0]]
    _ooo = (f", and {len(ahead)} later section(s) are composed out of order ({', '.join(ahead)}) - a "
            f"later section does not carry this entity past an earlier one" if ahead else "")
    if reached is None:
        return (None, f"no §4 lifecycle stage is reached: the first section ({blocked_at}) "
                      f"{blocked_why}{_ooo}")
    return (reached, f"the furthest §4 section composed with no gap before it: {reached}"
                     + (f"; {blocked_at} {blocked_why}" if blocked_at
                        else " (every §4 section on this entity is composed)") + _ooo)


#  §17.3 (W573, M1 R3.1) — WHAT A LAYER HOLDS. Pure, and lifted out of the Board Pack handler on
#  purpose: a guard can drive these, and a guard that can only read the handler's source cannot tell
#  a derived `present` from one that merely looks derived.
#
#  FOUR STATES, because three could not say what is true of the action layer:
#    content      — holds what this layer is for
#    placeholder  — holds only the platform's own pending-body text; the field is not empty and there
#                   is still nothing to read
#    other        — holds something real that is NOT what this layer is for (the board roster)
#    empty        — holds nothing
def _cadence_latest(scope: str, layer: str):
    """The latest §17.3 refresh for one layer of one entity's plan, or None.

    Never raises into the pack: a plan that cannot be read whole means the pack reports no refresh for
    that layer, which is exactly what it reported before refreshes existed — it must not mean the pack
    fails, and it must not mean an invented refresh.
    """
    try:
        from agentic_core.organism import cadence as _cad
        return _cad.latest(scope, layer)
    except Exception:
        return None


def _strategic_layer(ceo_spec, refresh=None, founder_texts=(), source=None) -> dict:
    """§17.3 strategic layer. `present` was `bool(ceo_specification)`, and at birth that field is the
    string "content pending the owned model - ...", which is truthy: a placeholder counted as a
    composed strategic layer and the basis then asserted "the AI CEO specification recorded on this
    entity"."""
    from agentic_core.api.business_plan import _is_unset as _layer_unset
    text = ceo_spec if isinstance(ceo_spec, str) else ""
    if isinstance(ceo_spec, dict) and ceo_spec:
        text = " ".join(str(v) for v in ceo_spec.values())
    if not ceo_spec:
        holds, basis = "empty", ("EMPTY - no CEO specification was composed for this entity, so "
                                 "there is no strategic layer to read")
    elif _layer_unset(text):
        holds, basis = "placeholder", ("PLACEHOLDER - the CEO specification on this entity is the "
                                       "platform's pending-body text, not a specification anyone "
                                       "composed; it is stored, so the field is not empty, but there "
                                       "is nothing here to read as strategy")
    elif source == "founder_input" or (text.strip() and any(
            text.strip() == str(t or "").strip()[:2000] for t in founder_texts if str(t or "").strip())):
        #  W670 (ledger v16 R3.0) - Genesis stores the founder's commercialisation or concept text in this
        #  field. It is real and it is not a strategy an AI CEO composed, so it is counted as the board roster
        #  is: OTHER. The equality test covers entities established before the source was recorded.
        holds, basis = "other", ("OTHER - the founder's own concept or commercialisation text, stored in the "
                                 "ceo_specification field at establishment; no AI CEO composed it, so this "
                                 "layer holds something real that is not a strategy")
    else:
        holds, basis = "content", "the AI CEO specification recorded on this entity"
    out = {"ceo": ceo_spec, "holds": holds, "present": holds == "content", "basis": basis}
    #  P3.3 clause (3), W585 — ASSEMBLED FROM THE REFRESH when one exists. The refresh_id travels into
    #  the pack so a guard can change a refresh and assert the pack changed; similar prose would not be
    #  traceable, and a pack that read elsewhere would look identical whatever the refreshes said.
    if refresh:
        out.update({
            "holds": "content", "present": True,
            "refresh_id": refresh.get("id"), "refresh_at": refresh.get("at"),
            "refresh_trigger": refresh.get("trigger"), "refresh_reason": refresh.get("reason"),
            "content": refresh.get("content"),
            "served_by": refresh.get("served_by"), "is_external": refresh.get("is_external"),
            "basis": (f"assembled from the §17.3 strategic refresh {refresh.get('id')} of "
                      f"{refresh.get('at')}, which fired on {refresh.get('trigger')}. The CEO-"
                      f"specification reading above is superseded and kept: " + basis),
        })
    else:
        out["refresh_id"] = None
        out["refresh_basis"] = ("no §17.3 strategic refresh exists for this entity's plan, so this layer "
                                "is whatever the CEO specification is - which is what the basis says")
    return out


def _action_plan_layer(board, refresh=None) -> dict:
    """§17.3 action layer. A ROSTER IS NOT A PLAN OF ACTION — this layer's own basis has said exactly
    that since W496, while the same dict counted it present. The pack contradicted itself one key
    apart, and `layers_present` carried the half that was wrong."""
    if not board:
        out = {"board": board, "holds": "empty", "present": False,
               "basis": "EMPTY - no board is attached to this entity"}
    else:
        out = {"board": board, "holds": "other", "present": False,
               "basis": ("OTHER - the entity's standing board roster, which is who would act and not "
                         "what is to be done; no action items are recorded here, so this layer holds "
                         "something real that is not an action plan")}
    #  P3.3 clause (3), W585 — a refresh makes this a real action layer. Until one exists the roster
    #  statement above stands unchanged, because it is true: a roster is still not a plan of action.
    if refresh:
        out.update({
            "holds": "content", "present": True,
            "refresh_id": refresh.get("id"), "refresh_at": refresh.get("at"),
            "refresh_trigger": refresh.get("trigger"), "refresh_reason": refresh.get("reason"),
            "content": refresh.get("content"),
            "served_by": refresh.get("served_by"), "is_external": refresh.get("is_external"),
            "basis": (f"assembled from the §17.3 action-plan refresh {refresh.get('id')} of "
                      f"{refresh.get('at')}, which fired on {refresh.get('trigger')}. The roster "
                      f"reading above is superseded and kept: " + out["basis"]),
        })
    else:
        out["refresh_id"] = None
        out["refresh_basis"] = ("no §17.3 action-plan refresh exists for this entity's plan, so this "
                                 "layer is whatever the board roster is - which is what the basis says")
    return out


def _stage_label(vsb: dict) -> str:
    """What a surface PRINTS for the stage. A derived stage of None is a fact, not an empty string:
    a reader who sees nothing cannot tell a missing stage from a missing field."""
    return str(vsb.get("stage") or "no stage reached")


#  T2B (row 1) - WHAT THE MJM STEP RETURNED, AS A VALUE OR AS A STATED ABSENCE. The spawn pipeline wrote
#  str(...) of the step's `result`, which has been None since W538, so the feed and the genome record both
#  carried the four letters "None" - and the genome's default wrote "optimised" when the step had raised.
#  One reader for both writers: a missing value stays None, and the reason travels beside it.
def _mjm_result_said(mjm_result) -> tuple:
    """(value or None, basis). The basis is the step's own `result_basis` when it gave one."""
    if not isinstance(mjm_result, dict):
        return None, f"the MJM step returned no record (it returned {type(mjm_result).__name__})"
    if mjm_result.get("error"):
        return None, ("the MJM step did not run, so there is no result: " + str(mjm_result["error"]))[:400]
    _v = mjm_result.get("result")
    if _v is None:
        return None, ("the MJM step returned no result: "
                      + str(mjm_result.get("result_basis") or "it gave no reason"))[:400]
    return _v, "the result the MJM step returned"


#  P3.30 (ledger v14 R3[7]) - WHAT A REVIEW GATE HOLDS, IN ONE PLACE. Each name is the `mover` a route hands to
#  _refuse_gated (here and in business_plan.py, economy.py, resource_fabric.py and swarm.py). The gate panel
#  listed five of them from memory and left out the board pack and the public surfaces. A guard collects the
#  names from the call sites and compares them with this tuple, so the list cannot drift from the code.
GATE_HOLDS = ("ship", "repo", "website", "web app", "phone app", "board pack", "repo cascade", "evolve",
              "evolution apply", "cascade", "swarm run", "orchestrate", "contract delivery")
#  ...and what it does not: the economy cycle reads the lifecycle and the compliance holds, never the gates
#  (Owner: a review gate holds the ship, the board pack and the public surfaces, not the economy).
GATE_DOES_NOT_HOLD = ("economy cycle",)


def _gate_scope() -> dict:
    """What a pending or rejected gate holds for an entity, for the two responses the gate panel renders."""
    return {"holds": list(GATE_HOLDS), "not_held": list(GATE_DOES_NOT_HOLD),
            "holds_basis": ("The heartbeat's own re-ship, evolve and evolution auto-apply are held as well. "
                            "NOT held: the entity's economy cycle - a gate holds the ship, the board pack "
                            "and the public surfaces, not the economy.")}


def _refuse_gated(vsb: dict, mover: str) -> None:
    """The shared Mode 3 guard: a lifecycle mover refuses while any gated stage awaits or failed its
    human review. 409 with the gate, its status and the way out — never a silent pass, never a bare
    string. BM-10 (W3111, G38): a restricted customer business refuses every mover first (RESTRICTED_SAID)."""
    refuse_restricted(vsb, mover)
    blk = _gates_blocking(vsb)
    if blk:
        first = blk[0]
        raise HTTPException(status_code=409, detail={
            "error": f"review gate blocks progress — a human review is {first['status']} (Mode 3); {mover} refused",
            "mover": mover, "gate": first["stage"], "status": first["status"], "blocks_progress": True,
            "blocking": [{"stage": b["stage"], "status": b["status"]} for b in blk],
            "clear_by": f"POST /api/v1/vsb/{vsb.get('vsb_id')}/review-gates/{first['stage']}/decision "
                        "{\"decision\": \"approve\"} — or ungate the stage",
        })


class NameRequest(BaseModel):
    name: str


@router.post("/{vsb_id}/name")
async def name_vsb(vsb_id: str, req: NameRequest, user: dict | None = Depends(get_current_user)):
    """W450 (P1.2) — the founder names the enterprise. A floor establishment carries a neutral slug
    marked pending; nothing ships under it. Naming records the founder as the source, updates the
    living register and the plan's opening line, ships the body that establishment deferred, and
    marks an already-shipped body stale (its every page wears the name)."""
    vsb = _require_vsb_access(vsb_id, user)
    name = (req.name or "").strip()
    low = name.lower()
    if len(name) < 2 or len(name) > 60 or "native structured engine" in low or name.startswith(("_[", "#")):
        raise HTTPException(status_code=422, detail="name must be 2–60 characters of the founder's choosing")
    old = vsb.get("name")
    vsb["name"] = name
    vsb["name_source"] = "founder"
    vsb["name_pending"] = False
    if isinstance(vsb.get("swarm_config"), dict):
        vsb["swarm_config"]["CEO"] = f"AI CEO — {name}"
    # refuter F4 — the delivery swarm ships in resources/cascades.json under the entity's name
    if isinstance(vsb.get("native_swarm"), dict):
        vsb["native_swarm"]["name"] = f"{name} — delivery swarm"
        try:
            from agentic_core.api import resource_fabric as _rf
            _rows = _rf._load_swarms()
            for _r in _rows:
                if _r.get("id") == vsb["native_swarm"].get("cascade_id"):
                    _r["name"] = f"{name} — delivery swarm"
                    _r["context"] = str(_r.get("context") or "").replace(f"VSB: {old}", f"VSB: {name}", 1)
            _rf._save_swarms(_rows)
        except Exception:
            pass
    _save_vsb(vsb)
    try:
        from agentic_core.economy import living_vsbs as _lv
        from agentic_core.config import store_lock as _lock
        with _lock(_lv._STORE):
            _d = _lv._load()
            if vsb_id in _d:
                _d[vsb_id]["name"] = name
                _lv._save(_d)
    except Exception:
        pass
    try:
        from agentic_core.api import business_plan as _bp
        _plan = _bp._load(vsb_id)
        if old and (_plan.get("executive_summary") or "").startswith(str(old)):
            _plan["executive_summary"] = name + _plan["executive_summary"][len(str(old)):]
        _plan.setdefault("provenance", {})["name_source"] = "founder"   # refuter F6 — unconditional
        _bp._save(_plan)
    except Exception:
        pass
    shipped = None
    ship_json = _REPO_STORE / f"{vsb_id}.ship.json"
    if ship_json.exists():
        mark_repo_stale(vsb_id, f"renamed by the founder: {name}")
        shipped = {"shipped": False, "marked_stale": True}
    elif vsb.get("ship_requested"):
        try:
            _s = await ship_vsb_repo(vsb_id, user=user)
            shipped = {"shipped": True, "coherent_whole": _s.get("coherent_whole"),
                       "surfaces": sorted((_s.get("surfaces") or {}).keys()),
                       **_commit_said(_s.get("version_control"))}
        except HTTPException as exc:
            # W452 — a gate refusal is a deferral with the gate named, not an "error"
            shipped = ({"shipped": False, "deferred": "review gate", **exc.detail}
                       if exc.status_code == 409 and isinstance(exc.detail, dict) else
                       {"shipped": False, "error": str(exc.detail)[:160]})
        except Exception as exc:
            shipped = {"shipped": False, "error": str(exc)[:160]}
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "vsb.named", "vsb_id": vsb_id, "name": name, "previous": old})
    except Exception:
        pass
    return {"vsb_id": vsb_id, "name": name, "name_source": "founder", "name_pending": False,
            "previous": old, "ship": shipped}


#  W1205 (FU-1845) - A GATE CHANGE OR A DECISION IS SAVED ONLY WITH ITS SEALED RECORD (§17.5, append-only
#  DCS-audited). Both routes seal before they save. The DCMS ledger now refuses a commit it cannot keep
#  (StoreUnavailable) and lets a failed write raise, which answered 500 with nothing saved and no word why: each
#  route now refuses with 503 and the reason, and nothing is saved.
def _seal_refused1205(lead: str, exc: Exception) -> HTTPException:
    from agentic_core.vbs.dcms import AppendNotUndone
    _kept = (" Its sealed record may still be in the ledger: it was not confirmed durable."
             if isinstance(exc, AppendNotUndone) else "")
    return HTTPException(status_code=503, detail=(
        f"{lead}: the document-control ledger could not keep its record ({type(exc).__name__}: {exc}), and this "
        "route saves a change only with its sealed record. Nothing was saved; send it again once the ledger "
        "can be written." + _kept))


def _save_after_seal1735(vsb: dict, artifact_id: str, dcs_hash: str, lead: str) -> None:
    """W1735 (FU-1965) - SAVE A SEALED CHANGE, OR SAY ITS SEAL IS MARKED NOT SAVED. The routes seal, then save; a save
    that raised after the seal left a sealed record of a change that was never saved, and nothing marked it. Now the
    ledger is appended a line marking that sealed version not saved (append only: the sealed line is never removed),
    and the route answers 503 with W1205's sentence and says the seal is marked not saved, or that the mark itself
    could not be appended."""
    try:
        _rederive(vsb)
        _save_vsb(vsb)
        return
    except Exception as exc:                  # noqa: BLE001 - every failure of the save is said, never a bare 500
        from agentic_core.vbs.registry import qms
        _ver = len(qms.dcms.registry.get(artifact_id, []))
        try:
            qms.dcms.mark_not_saved(artifact_id, _ver, dcs_hash, f"{type(exc).__name__}: {str(exc)[:200]}")
            _mark = (f" Its sealed record (version {_ver} of {artifact_id}) is in the document-control ledger and is "
                     "marked there as not saved.")
        except Exception as _m:                # noqa: BLE001
            _mark = (f" Its sealed record (version {_ver} of {artifact_id}) is in the document-control ledger, and it "
                     f"could NOT be marked not saved ({type(_m).__name__}: {str(_m)[:120]}): the ledger holds a "
                     "sealed record of a change that was not saved, and says nothing of it.")
        raise HTTPException(status_code=503, detail=(
            f"{lead}: it was sealed, and saving it then failed ({type(exc).__name__}: {str(exc)[:160]}). This route "
            "saves a change only with its sealed record. Nothing was saved; send it again once the entity can be "
            "written." + _mark)) from exc


def _sealed_not_saved1735(vsb_id: str) -> dict:
    """W1735 (FU-1965) - this entity's sealed versions marked not saved, as the ledger holds them."""
    from agentic_core.vbs.registry import qms
    try:
        marks = qms.dcms.not_saved_marks([f"vsb_review_gates:{vsb_id}"], (f"vsb_review_decision:{vsb_id}:",))
    except Exception as e:                    # noqa: BLE001 - an unreadable ledger is said, never read as none
        return {"sealed_not_saved": None, "sealed_not_saved_basis": (
            f"the document-control ledger could not be read whole ({type(e).__name__}), so whether a sealed change "
            "of this entity was not saved is not known")}
    return {"sealed_not_saved": marks, "sealed_not_saved_basis": (
        "each is a version of this entity's review gates or a review decision that was sealed in the "
        "document-control ledger and then not saved; the sealed line is kept, and a line after it marks it")}


class ReviewGatesRequest(BaseModel):
    stages: list[str] = []


#  W2411 (merged round G14; P11.19 clause 2, P11.20) - THE ENTITY'S OWN ACCENT, an owner-edited field on the entity
#  record (design.accent). Taken only where it clears its floors on both surfaces of its scheme; otherwise the platform's
#  accent is used and the answer says why. Who set it and when are kept with it. Its generated repository is re-rendered
#  only when its founder next generates it: nothing here writes into the repository.
from typing import Any as _Any2411     # noqa: E402


class DesignRequest(BaseModel):
    model_config = {"extra": "forbid"}     # W1796 (G14): an edit refuses a field it does not take, by name
    accent: _Any2411 = None                # '#rrggbb', {'light': ..., 'dark': ...}, or null to take it back


@router.get("/{vsb_id}/design")
async def get_entity_design(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W2411 (G14; P11.20 clause 1): what the identity chip draws - the entity's name, its mark (its initial) and its
    accent as decided, scheme by scheme, with the reason; another person's entity is answered as an unknown id."""
    vsb = _require_vsb_access(vsb_id, user)
    d = vsb.get("design") if isinstance(vsb.get("design"), dict) else {}
    decided = _dt2411.accent_check(d.get("accent"))
    name = str(vsb.get("name") or vsb_id)
    return {"vsb_id": vsb_id, "name": name, "mark": (name.strip()[:1] or "V").upper(),
            "accent": {s: {k: v for k, v in x.items() if k in ("accent", "own", "why")} for s, x in decided.items()},
            "set_by": d.get("set_by"), "set_at": d.get("set_at"), "tokens_version": _dt2411.version(),
            "basis": ("the accent marks the entity's identity chip only; every state the platform draws (danger, warning, "
                      "simulated, held, unavailable, permission) uses the platform's own tokens whatever the accent")}


@router.put("/{vsb_id}/design")
async def set_entity_design(vsb_id: str, req: DesignRequest, user: dict | None = Depends(get_current_user)):
    vsb = _require_vsb_access(vsb_id, user)
    from agentic_core.auth.core import auth_enabled, is_reviewer, request_owner_id
    from agentic_core.config import store_lock
    if isinstance(user, dict) and is_reviewer(user):
        raise HTTPException(status_code=403, detail="A review account reads an entity's design and does not set it.")
    given = req.accent
    if given is not None and not (isinstance(given, str) or (isinstance(given, dict) and set(given) <= {"light", "dark"})):
        raise HTTPException(status_code=422, detail="accent is '#rrggbb', or {'light': '#rrggbb', 'dark': '#rrggbb'}, or null.")
    decided = _dt2411.accent_check(given)
    who = (request_owner_id(user, None) if (auth_enabled() and isinstance(user, dict)) else
           "not identified (single-user mode: sign-in is off)")
    with store_lock(_vsb_path(vsb_id)):
        vsb = _load_vsb(vsb_id) or vsb
        vsb["design"] = {"accent": given, "set_by": who, "set_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                         "tokens_version": _dt2411.version()}
        _save_vsb(vsb)
    return {"vsb_id": vsb_id, "design": vsb["design"],
            "accent": {s: {k: v for k, v in d.items() if k in ("accent", "own", "why", "ratios")} for s, d in decided.items()},
            "repository": ("the entity's generated repository keeps its files until its founder next generates it; "
                           "nothing here writes into it"),
            "states": ("a warning, a permission, a governance state and a 'simulated' label are drawn from the "
                       "platform's own tokens whatever the accent")}


#  review 1 of G14 (W1798): what an AI acting is told when it tries to decide a review gate
AI_NEVER_DECIDES_A_GATE = ("A review gate is decided only by a person: an AI (the loop's principals, an AI tester's "
                           "account) never approves or rejects one. Nothing was recorded.")


class GateDecisionRequest(BaseModel):
    #  W661 (ledger v15 FU-711) - STRICT: a `reviewer` sent with a decision used to be dropped without a word.
    #  Who decided is stamped by the server from the principal, never taken from the request.
    model_config = {"extra": "forbid"}
    decision: str          # approve | reject
    note: str = ""


@router.get("/{vsb_id}/review-gates")
async def get_review_gates(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The VSB's Mode-3 human review-gate configuration (which lifecycle stages require human review)."""
    vsb = _require_vsb_access(vsb_id, user)
    rg = vsb.get("review_gates") or {"stages": [], "decisions": {}}
    return {"vsb_id": vsb_id, "mode": "Mode 3 — optional human review gates (set in the VSB genome)",
            "stages": rg.get("stages", []), "lifecycle": _lifecycle_meta(),
            "statuses": [_gate_status(rg, s[0]) for s in _CONCEPT_TO_COMMERCIALISE_STAGES],
            "gated_count": len(rg.get("stages", [])),
            **_sealed_not_saved1735(vsb_id),                   # W1735 (FU-1965) - the entity's ledger view
            **_gate_scope(),                                   # P3.30 (ledger v14 R3[7])
            #  W633 (FU-564) - these stages are NOT the Genesis journey's: said, so no reader takes them for one lifecycle
            "lifecycle_basis": (f"these {len(_CONCEPT_TO_COMMERCIALISE_STAGES)} stages are the entity's GOVERNANCE "
                                "lifecycle, a separate list from the Genesis journey's own stages (GET "
                                #  T2B (row 4) - this listed three movers; the gate holds every name in
                                #  GATE_HOLDS (the same answer returns the tuple as `holds`)
                                "/api/v1/genesis/status). A gate here pauses the entity's lifecycle movers ("
                                + ", ".join(GATE_HOLDS) + "), not a journey stage; it does not hold "
                                + ", ".join("the " + _m for _m in GATE_DOES_NOT_HOLD)
                                + "; and every gate is OFF until the founder sets one")}


@router.post("/{vsb_id}/review-gates")
async def set_review_gates(vsb_id: str, req: ReviewGatesRequest, user: dict | None = Depends(get_current_user)):
    """Set which Concept→Commercialisation stages require human review (genome config). Append-only
    DCS-audited (§17.5). Decisions for stages no longer gated are cleared."""
    vsb = _require_vsb_access(vsb_id, user)
    unknown = [s for s in req.stages if s not in _LIFECYCLE_STAGE_IDS]
    if unknown:
        raise HTTPException(status_code=400,
                            detail=f"Unknown lifecycle stages: {unknown}. Valid: {_LIFECYCLE_STAGE_IDS}")
    rg = vsb.get("review_gates") or {"stages": [], "decisions": {}}
    rg["stages"] = list(dict.fromkeys(req.stages))                      # dedupe, preserve order
    rg["decisions"] = {k: v for k, v in (rg.get("decisions") or {}).items() if k in rg["stages"]}
    vsb["review_gates"] = rg
    from agentic_core.vbs.registry import qms
    from agentic_core.config import StoreUnavailable as _SU1205
    try:
        dcs_hash = await qms.control_document(f"vsb_review_gates:{vsb_id}", {"stages": rg["stages"]}, "Owner")
    except (_SU1205, OSError) as _exc1205:     # W1205 (FU-1845) - refused and said, nothing saved
        raise _seal_refused1205("The review gates were NOT changed", _exc1205) from _exc1205
    #  W614 — the gates changed, so the status read from them is derived again; W1735 - saved, or the seal marked
    _save_after_seal1735(vsb, f"vsb_review_gates:{vsb_id}", dcs_hash, "The review gates were NOT changed")
    try:
        biobus.fire_signal("cognitive", "vsb.review_gates", f"{vsb.get('name')}: {len(rg['stages'])} gated", 0.5)
    except Exception:
        pass
    return {"vsb_id": vsb_id, "mode": "Mode 3 — optional human review gates (set in the VSB genome)",
            "stages": rg["stages"], "lifecycle": _lifecycle_meta(),
            "statuses": [_gate_status(rg, s[0]) for s in _CONCEPT_TO_COMMERCIALISE_STAGES],
            **_gate_scope(),                                   # P3.30 - this response replaces the panel's state
            "dcs_hash": dcs_hash}


@router.get("/{vsb_id}/review-gates/{stage}")
async def get_review_gate_status(vsb_id: str, stage: str, user: dict | None = Depends(get_current_user)):
    """Whether a given stage gates for this VSB + its current status (used by the lifecycle to honour Mode 3)."""
    vsb = _require_vsb_access(vsb_id, user)
    if stage not in _LIFECYCLE_STAGE_IDS:
        raise HTTPException(status_code=404, detail=f"Unknown lifecycle stage '{stage}'.")
    rg = vsb.get("review_gates") or {"stages": [], "decisions": {}}
    return {"vsb_id": vsb_id, **_gate_status(rg, stage)}


@router.post("/{vsb_id}/review-gates/{stage}/decision")
async def decide_review_gate(vsb_id: str, stage: str, req: GateDecisionRequest, user: dict | None = Depends(get_current_user)):
    """Record a human review decision (approve|reject) for a gated stage. Append-only DCS-audited (§17.5)."""
    vsb = _require_vsb_access(vsb_id, user)
    if stage not in _LIFECYCLE_STAGE_IDS:
        raise HTTPException(status_code=404, detail=f"Unknown lifecycle stage '{stage}'.")
    if req.decision not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="decision must be 'approve' or 'reject'.")
    rg = vsb.get("review_gates") or {"stages": [], "decisions": {}}
    if stage not in (rg.get("stages") or []):
        raise HTTPException(status_code=400, detail=f"Stage '{stage}' is not gated for this VSB.")
    #  review 1 of G14 (W1798): a gate decision is a person's own. An AI acting (one of the loop's principals, an AI
    #  tester's synthetic account, or a caller marked as an AI) never approves or rejects a gate: refused before anything
    #  is recorded. Probed: a synthetic tester's account approved its own entity's gate, "the authenticated principal"
    from agentic_core.org.meetings import is_ai as _is_ai_g14r1
    if _is_ai_g14r1(user):
        raise HTTPException(status_code=403, detail=AI_NEVER_DECIDES_A_GATE)
    #  W661 (ledger v15 FU-711) - WHO DECIDED. The record carried no reviewer and the controlled document named
    #  its author 'human-reviewer' whoever - or whatever - had called. The principal is stamped when there is
    #  one; when there is none the record says so, and does not claim a human it cannot identify.
    from agentic_core.auth.core import auth_enabled as _auth_on661
    _principal661 = (user or {}).get("username") if isinstance(user, dict) else None
    _decided_by = (_principal661 if (_auth_on661() and _principal661) else
                   "not identified (single-user mode: authentication is off, so there is no principal to stamp)")
    rec = {"decision": req.decision, "note": req.note,
           "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "decided_by": _decided_by,
           "decided_by_source": ("the authenticated principal" if (_auth_on661() and _principal661) else
                                 "none - the caller was not identified, and is not assumed to be a person")}
    rg.setdefault("decisions", {})[stage] = rec
    #  FU-2581 (W1798, merged round G14): a decision is a person's record and is never overwritten: every decision on a
    #  stage is appended here, the newest (decisions[stage], above) read as the stage's state
    rg.setdefault("decision_history", {}).setdefault(stage, []).append(rec)
    vsb["review_gates"] = rg
    from agentic_core.vbs.registry import qms
    from agentic_core.config import StoreUnavailable as _SU1205
    try:
        dcs_hash = await qms.control_document(f"vsb_review_decision:{vsb_id}:{stage}", rec,
                                              _principal661 if (_auth_on661() and _principal661) else
                                              "unidentified-caller")
    except (_SU1205, OSError) as _exc1205:     # W1205 (FU-1845) - refused and said, nothing saved
        raise _seal_refused1205("The review decision was NOT recorded", _exc1205) from _exc1205
    rec["seal"] = dcs_hash                   # FU-2581 (G14): each kept decision carries its own seal
    #  W614 — a decision moves the gate, so the status read from it is derived again; W1735 - saved, or the seal marked
    _save_after_seal1735(vsb, f"vsb_review_decision:{vsb_id}:{stage}", dcs_hash, "The review decision was NOT recorded")
    return {"vsb_id": vsb_id, **_gate_status(rg, stage), "dcs_hash": dcs_hash,
            "entity_status": vsb.get("status"), "entity_status_basis": vsb.get("status_basis")}


def _listed_status668(v: dict) -> dict:
    try:
        return {"status": _derived_status(v)[0], "stage": _derived_stage(v)[0] or ""}
    except Exception:                           # noqa: BLE001
        return {"status": v.get("status", ""), "stage": v.get("stage", "")}


def _listed_mtime(p) -> float:
    """PR 471 - a record listed and then removed (or replaced) before its time is read is sorted last, not a
    FileNotFoundError for the whole list; its read below passes over it. The writer's temporary files
    (".<name>.<random>.tmp") never match "*.json", so a listing never sees one."""
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def _list_vsbs() -> list[dict]:
    result = []
    for p in sorted(_VSB_STORE.glob("*.json"), key=_listed_mtime, reverse=True):
        try:
            v = json.loads(p.read_text())
            result.append({
                "vsb_id": v["vsb_id"],
                "name": v.get("name", ""),
                "domain": v.get("domain", ""),
                #  W668 (ledger v16 R2.2) - derived from the whole record at this read, for every reader
                #  of the list; a record the derivation cannot read keeps its stored words
                **_listed_status668(v),
                "owner_id": v.get("owner_id"),   # §17.5 — the owner's name, for display (W2703)
                "owner_account_id": v.get("owner_account_id"),   # W2703 - the owner scoping key: the account's id
                "created_at": v.get("created_at", ""),
                # org flags — surface which VSBs are fully-established living organisations
                "has_board": bool(v.get("board")),
                "entity_type": (v.get("economy") or {}).get("entity_type"),
                "business_plan_scope": v.get("business_plan_scope"),
                "has_native_swarm": bool(v.get("native_swarm")),
                #  W2704 - whether a website is kept for it, so a page links the rendered site only where one exists
                #  (and asks no route that would answer 404)
                "has_website": (_REPO_STORE / f"{v['vsb_id']}.website.json").is_file(),
            })
        except Exception:
            pass
    return result


@router.get("")
async def list_vsbs(user: dict | None = Depends(get_current_user)):
    # §17.5 user isolation — with auth enabled, a user sees only their own VSBs (admins see all;
    # legacy unowned entities are admin-only). Single-user mode is unchanged.
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
    entities = [{k: x for k, x in e.items() if k != _oi2703.ENTITY_ACCOUNT}       # the list says no account id
                for e in _list_vsbs() if _oi2703.may(user, e)]
    return {"entities": entities, "total": len(entities)}


@router.get("/{vsb_id}")
async def get_vsb(vsb_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
    vsb = _load_vsb(vsb_id)
    # 404 (not 403) when scoped out — never confirm another tenant's VSB exists
    if not vsb or not _oi2703.may(user, vsb):
        raise HTTPException(status_code=404, detail=f"VSB {vsb_id} not found.")
    #  V07 (W2815, P13.12) - the entity's profile and its own evidence, read through this route only, after the owner
    #  check above: another entity's is answered exactly as an unknown id
    from agentic_core.assurance import entity as _ae2815
    return {**_read_view(vsb), "assurance": _ae2815.view(vsb)}


@router.get("/{vsb_id}/vitals")
async def get_vsb_vitals(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G147 (FU-3210; P18.11's statement names this address) - the entity's vital signs, exactly as GET
    /api/v1/org/{vsb_id}/vitals answers them: its one gate (404 for whoever does not reach the entity) and its one
    reading (agentic_core/organism/vitals.py). Reads; writes nothing."""
    from agentic_core.api.org import organisation_vitals
    return await organisation_vitals(vsb_id, user)


@router.get("/{vsb_id}/genome")
async def get_vsb_genome(vsb_id: str, user: dict | None = Depends(get_current_user)):
    vsb = _require_vsb_access(vsb_id, user)
    return {
        "vsb_id": vsb_id,
        "genome_spec": vsb.get("genome_spec", {}),
        "epigenetic_traits": vsb.get("epigenetic_traits", {}),
        "generation": vsb.get("generation", 0),
    }


#  W1714 (FU-1859, P4.2; the Owner's ruling of 2026-11-22) - A FOUNDER INSTRUCTS THEIR OWN ENTITY'S CHIEF. The board
#  router is the administrator's (require_admin); this route is the entity's own: the entity is read through
#  _require_vsb_access (404, never 403, for an entity the caller may not see), the record's owner is the entity's
#  owner_id and instructed_by the signed-in person. The request names no owner and no scope (STRICT: either answers
#  422), and scope "workstation" is not an entity (404). The cascade to the AI CEO runs only because the founder asked
#  in this call (decision 16): nothing starts later on its own.
class EntityChiefInstruction(BaseModel):
    model_config = {"extra": "forbid"}
    instruction: str
    cascade_to_ceo: bool = True


def _caller_named(user) -> str:
    """W1714 - who acted: the signed-in person, or the configured single-user owner with sign-in off."""
    from agentic_core.auth.core import auth_enabled
    from agentic_core.config import single_user_owner
    if auth_enabled() and isinstance(user, dict) and user.get("username"):
        return str(user["username"])
    return str(single_user_owner()["owner_id"])


@router.post("/{vsb_id}/chief/instruct")
async def instruct_entity_chief(vsb_id: str, req: EntityChiefInstruction,
                                user: dict | None = Depends(get_current_user)):
    user = user if isinstance(user, dict) else None          # W1714 - the signed-in person, read as such
    if vsb_id == "workstation":                              # the platform's scope is the apex route's, not an entity
        raise HTTPException(status_code=404, detail=f"VSB {vsb_id} not found.")
    vsb = _require_vsb_access(vsb_id, user)
    refuse_restricted(vsb, "chief instruction")             # BM-10 (W3111, G38) - a cascade action
    from agentic_core.api import board as _board1714
    from agentic_core.config import single_user_owner
    owner = str(vsb.get("owner_id") or single_user_owner()["owner_id"])
    by = _caller_named(user)
    ask = _board1714.ChiefInstruction(instruction=req.instruction, owner=owner, cascade_to_ceo=req.cascade_to_ceo,
                                      scope=vsb_id)
    return await _board1714.instruct_chief(ask, user, entity=vsb, stamp={
        "owner": owner,
        "owner_source": ("the entity record's owner (the entity's own route takes no owner from the request)"
                         if vsb.get("owner_id") else
                         "the configured single-user owner (the entity record names no owner)"),
        "owner_as_requested": None,
        "instructed_by": by,
        "instructed_by_source": ("the signed-in person who sent this instruction" if user is not None and
                                 by == str(user.get("username")) else
                                 "the configured single-user owner (sign-in is off)"),
        "instruction_source": "supplied directly by the entity's founder, through the entity's own route"})


#  W1715 (FU-1860, P4.2) - A FOUNDER READS THEIR OWN ENTITY'S BOARD AND ITS OWN WORK-BUDGET FIGURE. Both read the
#  entity through _require_vsb_access (another person's entity answers as an id that names none). The apex reads
#  (GET /api/v1/board/status) stay the administrator's.
@router.get("/{vsb_id}/board")
async def get_entity_board(vsb_id: str, user: dict | None = Depends(get_current_user)):
    user = user if isinstance(user, dict) else None
    vsb = _require_vsb_access(vsb_id, user)
    from agentic_core.api.board import entity_board
    eb = entity_board(vsb, vsb_id)
    if eb is None:
        raise HTTPException(status_code=404, detail=f"No board found for VSB {vsb_id}.")
    return {**eb, "live_left_out": (
        "the platform's live immune snapshot is the platform's, not this entity's, so it is left out of the "
        "founder's read; the administrator's Board read carries it")}


@router.get("/{vsb_id}/work-budget")
async def get_entity_work_budget(vsb_id: str, user: dict | None = Depends(get_current_user)):
    user = user if isinstance(user, dict) else None
    vsb = _require_vsb_access(vsb_id, user)
    from agentic_core.config import single_user_owner
    from agentic_core.molecular import work_budget as _wb1715
    st = _wb1715.entity_state(str(vsb.get("owner_id") or single_user_owner()["owner_id"]), vsb_id)
    return {**st, "vsb_id": vsb_id,
            "levels": [{**r, "platform_wide": r.get("level") == "platform"} for r in st.get("levels") or []],
            **_wb1715.entity_gate(),          # W1765 - enforced, and its note, computed on this read
            "platform_wide": {
                "figures": ["the platform level: the seconds every person's runs spent this window",
                            "the count of owners measured this window, which divides the capacity into each "
                            "owner's share (named in capacity_basis)"],
                "basis": ("declared platform-wide, as W1694 declares platform totals: each is a sum or a count over "
                          "every person's runs, which names no one, and the least headroom on this entity's chain "
                          "is read against it; no other owner's or entity's own figure is in this answer")}}


class TendingRequest(BaseModel):
    model_config = {"extra": "forbid"}
    auto_economy: bool | None = None
    auto_compliance: bool | None = None


#  W1715 (FU-1971, P4.1) - THE FOUNDER DECIDES WHETHER THEIR ENTITY IS TENDED. Here, beside the Board read (an
#  entity-scoped route through _require_vsb_access), and not in api/economy.py beside the life-cycle route, because
#  that file is another round's and this one is entity-scoped like the reads beside it. The owner, or an
#  administrator, sets auto_economy on the entity's living-roster record (living_vsbs.set_tending: the roster's own
#  lock, a strict read). Turning auto_compliance off answers 409 with the section 11 sentence and writes nothing. No
#  organism lever is read for writing or changed.
@router.post("/{vsb_id}/tending")
async def set_entity_tending(vsb_id: str, req: TendingRequest, user: dict | None = Depends(get_current_user)):
    user = user if isinstance(user, dict) else None
    refuse_restricted(_require_vsb_access(vsb_id, user), "tending")   # BM-10 (W3111, G38) - a cascade action
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy import living_vsbs as _lv1715
    if req.auto_compliance is False:
        raise HTTPException(status_code=409, detail=_lv1715.RESCREEN_NOT_OPTIONAL)
    if req.auto_economy is None:
        raise HTTPException(status_code=422, detail=(
            "Nothing to set: name auto_economy (true or false). auto_compliance is not a choice: "
            + _lv1715.RESCREEN_NOT_OPTIONAL))
    try:
        res = _lv1715.set_tending(vsb_id, req.auto_economy, by=_caller_named(user))
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=(
            f"The living roster could not be read whole ({e}), so the tending flag was NOT changed and the roster was "
            "not written.")) from e
    except OSError as e:          # review 1 - the roster's write failed: atomic_write_json leaves it as it was
        raise HTTPException(status_code=503, detail=(
            f"The living roster could not be written ({type(e).__name__}), so the tending flag was NOT changed: the "
            "roster is as it was.")) from e
    if res["refused"]:
        raise HTTPException(status_code=409, detail=res["basis"])
    return {"vsb_id": vsb_id, "changed": True, "flags": res["flags"], "basis": res["basis"],
            "rescreen": "the section 11 re-screen reads no entity flag: " + _lv1715.RESCREEN_NOT_OPTIONAL.split(
                " Nothing")[0]}


def roster_had(vsb_id: str) -> bool:
    """G62b - whether the id was on the living roster before a door registered it (True when the roster cannot be
    read, so a roster that could not be read is never answered by taking a row off it)."""
    try:
        from agentic_core.economy import living_vsbs as _lv62b
        return bool(_lv62b.is_registered(vsb_id))
    except Exception:                        # noqa: BLE001 - could not tell: keep whatever is there
        return True


def roster_undone_unsaved(vsb_id: str, was_registered: bool, saved: bool) -> None:
    """G62b (FU-2089's pattern on the other doors, P5.1) - A GENERATION THAT DOES NOT SAVE ITS ENTITY LEAVES NOTHING ON
    THE LIVING ROSTER. enrich_vsb_entity registers the newborn on the roster before the door saves the entity (the
    stream of /vsb/spawn yields, derives the status and only then saves; the Studio's /vsb/spawn derives the status
    first; the Studio's cascade saves after it). A raise, a lost client or a closed stream between the two left a
    roster entry naming an id with no entity, which the heartbeat then tended: FU-2089's defect, fixed for Genesis by
    G62. Each door calls this when it ends, however it ends: an id that was not on the roster before the door
    registered it, and whose entity was not saved, is taken off (living_vsbs.deregister removes the roster row only;
    there is no entity to delete). An id saved, or on the roster before, is left exactly as it is. Never raises: a
    roster that cannot be written keeps the row, as before, and the heartbeat's own screen reads it."""
    if saved or was_registered or not vsb_id:
        return
    try:
        from agentic_core.economy import living_vsbs as _lv62b
        if _lv62b.is_registered(vsb_id):
            _lv62b.deregister(vsb_id)
    except Exception:                        # noqa: BLE001 - see the docstring
        pass


def enrich_vsb_entity(entity: dict, *, owner_id: str = "default", problem: str = "",
                      domain: str = "enterprise", entity_type: str = "waqf_ltd_hybrid",
                      parent_vsb: str = "", first_screen: bool = True) -> dict:
    """§3.3 invariant (Living Plan) — EVERY generated VSB carries its own Board + a Chief that is the
    digital twin of its owner, a living economic metabolism in its selected legal/economic form,
    registration as a living entity the organism autonomously tends (heartbeat-paced virtual economy),
    and a seeded living business plan. Shared by ALL generation paths (Genesis /establish keeps its
    richer inline seeding; the SSE /vsb/spawn cascade and the Studio spawn call this) so no path can
    produce a governance-orphaned entity. Each enrichment is best-effort — never blocks generation."""
    vsb_id = entity.get("vsb_id") or entity.get("entity_id") or f"vsb-{uuid.uuid4().hex[:10]}"
    name = entity.get("name") or entity.get("solution_name") or f"VSB {vsb_id}"
    problem = str(problem or entity.get("challenge") or name)
    # Board of Directors chaired by the Chief — the digital twin of THIS VSB's owner
    try:
        from agentic_core.api import board as board_mod
        #  P3.11 clause (4) — the same reach fix. `domain` is already this function's own parameter, so the
        #  entity's board is composed for the domain the entity was generated in rather than for none.
        entity["board"] = board_mod.board_for_owner(owner_id, f"Commercialise: {problem[:120]}",
                                                   domain=domain or "")
    except Exception:
        pass
    # Living economic metabolism in the selected legal/economic form (virtual WST only)
    try:
        from agentic_core.economy.metabolism import EconomicMetabolism
        _metab = EconomicMetabolism(vsb_id, entity_type, owner_id)
        entity["economy"] = {
            "entity_type": entity_type,
            "entity_name": _metab.template["name"],
            "waterfall": _metab.waterfall,
            "capital_preserved": _metab.template["capital_preserved"],
            "currency": "WST (virtual)",
        }
    except Exception:
        pass
    # Registered as a LIVING entity the organism autonomously tends
    try:
        from agentic_core.economy.living_vsbs import register as _register_living
        _register_living(vsb_id, name, entity_type, domain, owner_id, parent_vsb=parent_vsb)
        # W475 (refutation, ledger v4 R2.0) — the shared enrichment path (SSE establishment, /vsb/spawn, the Studio)
        # says the lever's truth too; one statement for every writer
        from agentic_core.economy.living_vsbs import living_statement
        entity["living"] = living_statement()
    except Exception as _exc:
        # W472 (refutation) — a refused registration is SAID on the entity, never silently dropped
        entity["living"] = {"registered": False, "reason": f"{_exc.__class__.__name__}: {str(_exc)[:160]}",
                            "note": _facts1830.NOT_ON_ROSTER_NOTE}             # W1830 (G14)
    # Seeded living business plan (Chief/Board own it) — only if none exists for this VSB yet
    try:
        from agentic_core.api import business_plan as bp_mod
        plan = bp_mod._load(vsb_id)
        if not plan.get("executive_summary"):
            plan["owner"] = owner_id
            plan["executive_summary"] = ended(f"{name} is a VSB IDBO established to solve: {cut_whole(problem, 200)}")[:1200]   # W656 (R2.4); W2704 - whole sentences
            plan["vision"] = f"A {entity_type} VSB IDBO to commercialise this solution beneficently."
            plan["mission"] = f"Deliver: {problem[:160]}"
            plan["strategy"] = _facts1830.PLAN_STRATEGY                  # W1830 (G14): one source per fact
            #  W638 (FU-591) — THE SECOND WRITER STAMPS WHAT IT WROTE. Genesis records which opening fields
            #  are code templates; this function seeds the same four and recorded nothing, so a plan born by
            #  spawn, Synthesis Studio or a child spawn came back with no provenance and the page headed a
            #  template with the Chief's name. Same keys, same meanings as genesis. `concept` is not written
            #  here, so nothing is claimed about it.
            _tpl638 = ["executive_summary", "vision", "mission", "strategy"]
            plan["provenance"] = {**_reply_evidence(), 
                "served_by": (entity.get("ai_provenance") or {}).get("served_by") or None,
                "body_pending": [k for k, v in (entity.get("body_pending") or {}).items() if v],
                "name_source": entity.get("name_source"),
                "field_sources": {f: "establish_template" for f in _tpl638},
                "templated_fields": _tpl638,
                "opening_written_by": (
                    "code templates filled from the request that created this entity — not the Chief, and "
                    "not a model. Edit any field to replace it with your own; a model or the Chief has "
                    "composed nothing here."),
            }
            plan.setdefault("objectives", [])
            if not plan["objectives"]:
                for _title in _facts1830.SEEDED_OBJECTIVES:                   # W1830 (G14)
                    plan["objectives"].append({
                        "id": f"obj-{uuid.uuid4().hex[:8]}", "title": _title, "kpi": "", "timeline": "",
                        "owner_role": "AI CEO", "progress_pct": 0, "status": "planned", "reviews": [],
                        "draft": True, "source": bp_mod.SEEDED_DRAFT_SOURCE,   # W695: a draft does not gate
                        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    })
            bp_mod._save(plan)
        entity["business_plan_scope"] = vsb_id
    except Exception:
        pass
    #  W647 (FU-630, ledger v14 R2) - EVERY DOOR RUNS THE FIRST §11 SCREEN. /genesis/establish screens its
    #  newborn at birth, and a failed screen then holds the entity's economy. The spawn route and the Studio's
    #  doors - the three callers of this function that are not Genesis - registered an entity and never
    #  screened it: the roster read `never_screened` and nothing was held, so a subject the journey vetoes
    #  operated as an ordinary enterprise. The screen is the same function the heartbeat rotates. It runs
    #  after registration (it reads the roster) and its result rides the entity record; a screen that cannot
    #  run is recorded as that, never as a clean reading. Genesis passes first_screen=False because it runs
    #  its own a few lines later, with the birth vitals.
    if first_screen:
        try:
            from agentic_core.organism.heartbeat import screen_living_vsb
            #  `vsb_id` is this function's own resolution of the id (the Studio's entities carry it as
            #  entity_id): the first cut read entity["vsb_id"], found nothing for a Studio entity, and
            #  recorded "not on the roster" for an entity that was - caught when the guard's Studio leg was
            #  made to assert instead of skip
            _fs = screen_living_vsb(str(vsb_id))
            entity["first_screen"] = _fs if _fs is not None else {
                "not_screened": "the entity is not on the living roster, so there was nothing to screen"}
            #  W663 (FU-690) - APPLIED HERE, from the screen just run, so no door's literal ("active", on the
            #  Studio's two) survives a failed first screen. Doors that derive their status afterwards reach
            #  the same value through _derived_status.
            if isinstance(_fs, dict) and _fs.get("overall") == "fail":
                entity["status"] = SCREEN_HELD_STATUS
                entity["status_basis"] = _screen_hold_basis(
                    [str(v.get("framework")) for v in (_fs.get("verdicts") or [])
                     if isinstance(v, dict) and v.get("status") == "fail"])
        except Exception as _exc:
            entity["first_screen"] = {"error": f"{_exc.__class__.__name__}: {str(_exc)[:140]}"}
    return entity


#  P3.30 (ledger v16 R2.14) - THE TWO FIGURES THE CASCADE CARRIES THAT NO ENGINE COMPUTED. The alignment and
#  anomaly engines return a fixed figure whatever they are handed (P3.12; the cascade calls them with the plan
#  and no metrics), and the spawn door wrote the whole cascade report onto the entity record: a new
#  enterprise's own file then held an alignment score and a threat score nobody assessed. (section, figure).
_CASCADE_FIXED_FIGURES = (("alignment", "alignment"), ("alerts", "threat_score"))


def _stored_cascade_record(cascade_result):
    """What the entity record keeps of the cascade: everything it reported, with each fixed figure replaced by
    None and a basis - the shape MJM's own compliance field already has. Only a figure that is PRESENT and
    numeric is withheld, and the record names which were; a cascade that returned none (it raised, or an
    engine refused) is stored as it came and says nothing was withheld. The live report the stream and the
    governance gate read is not touched: this is a copy for the record."""
    if not isinstance(cascade_result, dict):
        return cascade_result
    out = dict(cascade_result)
    withheld = []
    for _section, _figure in _CASCADE_FIXED_FIGURES:
        _sub = out.get(_section)
        _val = _sub.get(_figure) if isinstance(_sub, dict) else None
        if isinstance(_val, (int, float)) and not isinstance(_val, bool):
            out[_section] = {
                **_sub, _figure: None,
                f"{_figure}_basis": ("NOT ASSESSED: this engine returns one fixed figure whatever it is "
                                     "given and read nothing of this enterprise, so the figure is not "
                                     "kept on the record (P3.12)"),
                "status_basis": ("the engine's status word is its fixed return too: it reports that the "
                                 "call completed, not that anything was found aligned or safe")}
            withheld.append(f"{_section}.{_figure}")
    out["figures_withheld"] = withheld
    out["figures_withheld_basis"] = (
        (f"{len(withheld)} figure(s) the cascade returned are not kept ({', '.join(withheld)}): each is an "
         f"engine's fixed marker, not an assessment of this enterprise") if withheld else
        "the cascade returned no fixed engine figure, so nothing was withheld from this record")
    return out


class SpawnRequest(BaseModel):
    challenge: str
    #  P3.26 clause (1) — the lineage a caller may state. "" means NO PARENT. An id that does not
    #  resolve is REFUSED in the OUTER handler, before StreamingResponse is built: this route streams,
    #  so by the time the inner generator runs status 200 has been sent and no 4xx is possible.
    parent_vsb: str = ""
    name: str = ""            # W450 — the founder's name; a floor slug is PENDING and publishes nothing
    domain: str = "enterprise"
    realm: str = "enterprise"
    scope: str = "build"     # concept | build | commercialise
    owner_id: str = "default"
    entity_type: str = "waqf_ltd_hybrid"   # legal/economic form (see GET /api/v1/economy/entity-types)


#  W695 (OWNER RULING 2026-10-13) - THE SPAWN ROUTE IS RETIRED BEHIND A SWITCH, AND ITS CODE IS KEPT.
#  It was kept in 2026-10-11 as a test and API door, labelled, to be decided after the mid-way audit. No control
#  on any page calls it, and it creates a registered entity with none of what the Genesis journey asks for. The
#  retirement is this one constant: while it is True the route answers 410 in the outer handler - before the
#  stream opens, so the refusal can be received - and nothing is composed, registered or stored. Setting it to
#  False restores the door exactly as it was. The test suite turns it off for its own process, because the
#  tests that create entities through this door are what guard the kept code.
SPAWN_ROUTE_RETIRED = True
SPAWN_ROUTE_RETIRED_REASON = (
    "This route is retired (Owner ruling 2026-10-13): an enterprise is established through Genesis. Nothing "
    "was created. Use the Genesis page (/genesis), or POST /api/v1/genesis/establish. The route's code is "
    "kept and the retirement is reversible.")


@router.post("/spawn")
async def spawn_vsb(req: SpawnRequest, user: dict | None = Depends(get_current_user), request: Request = None):
    """
    Full VSB spawn as SSE stream. Each stage emits a progress event.
    The cognitive cascade, MJM, GaaS gate, and genome encoding happen
    before the AI synthesis cascade begins.
    """
    #  W1744 (M18) - retired: if this route is ever restored, the reserved screen (refuse_at_door) comes first
    if SPAWN_ROUTE_RETIRED:            # read at call time, and before the stream: a 410 after status 200 is lost
        raise HTTPException(status_code=410, detail=SPAWN_ROUTE_RETIRED_REASON)
    # §17.5 user isolation — with auth enabled the owner is ALWAYS the authenticated user
    # (server-side stamp; a client cannot claim another owner). W753 (FU-1048) - with it off, a request that
    # names no owner (the Spawn Studio page sends the old label) carries the configured single-user owner.
    from agentic_core.auth.core import entity_owner_stamp
    _own753 = entity_owner_stamp(user, req.owner_id)
    req.owner_id = _own753["owner_id"]

    #  P3.26 clause (1) — THE REFUSAL SITS HERE, IN THE OUTER HANDLER, and it has to.
    #  This route returns a StreamingResponse: by the time `_stream()` below executes, status 200 has
    #  already been sent and an HTTPException cannot become a 409 — the caller would get a 200 whose
    #  event stream merely stops. Stacked with the other trap, a refusal has two places it must NOT
    #  go: not inside register() (an `except Exception: pass` eats it) and not inside the generator.
    from agentic_core.economy.living_vsbs import resolve_parent as _rp, PARENT_UNRESOLVED as _PU
    _lin_chk = _rp(getattr(req, "parent_vsb", "") or "")
    #  W1075 - another person's entity as the parent is answered as a parent that does not exist (the route is
    #  retired behind a switch; its code is kept, and kept to the same rule as establishment)
    if _lin_chk["state"] != _PU and names_anothers_entity(getattr(req, "parent_vsb", "") or "", user):
        from agentic_core.economy.living_vsbs import parent_unresolved as _pun1075
        _lin_chk = _pun1075(str(getattr(req, "parent_vsb", "") or "").strip())
    if _lin_chk["state"] == _PU:
        raise HTTPException(status_code=409, detail={
            "message": (f"Not spawned: the stated parent {req.parent_vsb!r} is not on the living "
                        f"roster, so this entity would claim a parent that never existed."),
            "stated_parent": req.parent_vsb,
            "basis": _lin_chk["basis"],
        })

    async def _stream():
        vsb_id = f"vsb-{uuid.uuid4().hex[:10]}"
        started = time.perf_counter()

        def _event(stage: str, label: str, content: str, data: dict = None) -> str:
            payload = {"stage": stage, "label": label, "content": content}
            if data:
                payload["data"] = data
            return f"data: {json.dumps(payload)}\n\n"

        biobus.fire_signal("sensory", "vsb.spawn", f"VSB spawn initiated: {req.challenge[:80]}", 0.9)
        yield _event("init", "VSB Spawn Initiated", f"Spawning VSB for challenge: {req.challenge[:120]}", {"vsb_id": vsb_id})

        # ── Stage 1: Cognitive Cascade ────────────────────────────────────────
        # W489 (sweep S2.0, C3) — the feed claimed a nine-engine cascade and reported its
        # literal "computed"/"fully_integrated" as a result. Six engines exist and run; the three meta
        # engines are PLANNED (P3.13) and have no module. None of the six reads its input — each
        # returns a fixed marker — so the feed names the frame rather than implying an analysis.
        yield _event("cognitive", "Six Cognitive Engines (fixed responses)",
                     "Running the cascade: inkashaf, samajh, soch, aqal, hoshiyari, iman. Each returns a "
                     "fixed marker rather than reading the challenge; three further meta engines are "
                     "planned (P3.13) and do not run.")
        try:
            cascade_result = await _cascade.execute_cascade({
                "problem": req.challenge,
                "domain": req.domain,
                "scope": req.scope,
            })
            cascade_summary = str(cascade_result.get("plan", cascade_result))[:400]
            _cascade_ran = True
        except Exception as e:
            cascade_result = {"error": str(e)}
            cascade_summary = f"Cascade encountered: {e}"
            _cascade_ran = False
        # W489 (refutation) — engines_run NAMES THE ENGINES THAT RAN, so on the failure path it is 0.
        # The first cut emitted a hard-coded 6 and "the six engines returned their fixed markers"
        # unconditionally: on an exception the feed reported six engines and a status of "done" for a
        # cascade that raised before any of them. That is this round's own defect class — a constant
        # presented as a count of what happened — committed inside the fix for it.
        biobus.fire_signal("cognitive", "vsb.cascade",
                           (f"Six engines complete: {vsb_id}" if _cascade_ran
                            else f"Cascade FAILED, no engines ran: {vsb_id}"), 0.7)
        yield _event("cognitive_complete",
                     "Cascade Complete (fixed markers)" if _cascade_ran else "Cascade FAILED — no engines ran",
                     (f"The six engines returned their fixed markers: {cascade_summary}" if _cascade_ran
                      else f"The cascade raised before any engine ran, so nothing was analysed: {cascade_summary}"),
                     {"status": cascade_result.get("status", "failed" if not _cascade_ran else "done"),
                      "ran": _cascade_ran,
                      "engines_run": 6 if _cascade_ran else 0, "engines_computed": False,
                      "basis": ("each engine returns a literal; nothing here was derived from the challenge"
                                if _cascade_ran else "the cascade raised; no engine was reached")})

        # ── Stage 2: MJM Evaluation ───────────────────────────────────────────
        yield _event("mjm", "MJM Orchestrator", "Mushahida-Jaiza-Muaina evaluation...")
        try:
            mjm_result = await _mjm.run_lifecycle({"challenge": req.challenge, "cascade": cascade_result})
            _mjm_ran = True
            mjm_summary = ""
        except Exception as e:
            mjm_result = {"error": str(e)}
            mjm_summary = f"MJM note: {e}"
            _mjm_ran = False
        #  T2B (row 1) - the value or the stated absence, read once for the event and for the genome record
        _mjm_value, _mjm_value_basis = _mjm_result_said(mjm_result)
        if _mjm_ran:
            mjm_summary = (str(_mjm_value) if _mjm_value is not None else _mjm_value_basis)[:300]
        # W489 — MJM re-runs the SAME six engines, so it is not a second, independent judgement of the
        # challenge. (refutation) And when it raises, the row says it did not run rather than
        # describing markers nobody produced.
        # W538 — the rest of this note was CORRECTED rather than left standing. It said MJM returns
        # literals, naming the two values; it no longer does. mushahida now measures the Shannon
        # entropy of the signal it was given, and muaina reports its compliance and result as NOT
        # ASSESSED with a basis instead of as a perfect score and a claimed optimisation. What remains
        # true is the sentence above: the same six engines, so no independent second judgement.
        yield _event("mjm_complete",
                     "MJM Evaluation Complete (fixed markers)" if _mjm_ran else "MJM FAILED — it did not run",
                     mjm_summary,
                     {"computed": False, "ran": _mjm_ran,
                      "result": (None if _mjm_value is None else str(_mjm_value)[:300]),      # T2B (row 1)
                      "result_basis": _mjm_value_basis,
                      "basis": ("MJM re-runs the same six fixed-response engines, so this is not an independent second judgement; since W538 its own figures are measured or declared NOT ASSESSED"
                                if _mjm_ran else "MJM raised; no evaluation was produced")})

        # ── Stage 3: GaaS Constitutional Gate ────────────────────────────────
        yield _event("gaas", "Constitutional Gate", "GaaS validation — purpose and ethics alignment...")
        # W460 (refuter) — this started True, so a gate that never ran (no genome/legal paths configured,
        # or a validator that raised) was recorded and signalled as PASSED. None = not evaluated.
        gaas_passed = None
        if _gaas is not None:
            try:
                gaas_result = await _gaas.validate_intent(
                    intent={"type": "vsb_spawn", "domain": req.domain, "challenge": req.challenge[:200]},
                    context={"cascade_status": cascade_result.get("status", "unknown")}
                )
                # W460 (second refutation) — the validator's OWN verdict decides: passed=False with no
                # violations (below the genome's confidence threshold) used to be recorded as PASSED.
                _violations = gaas_result.get("violations", []) or []
                gaas_passed = bool(gaas_result.get("passed")) and not _violations
                gaas_message = ("Constitutional alignment confirmed." if gaas_passed
                                else f"GaaS: {_violations}" if _violations
                                else "GaaS: the intent fell below the genome's confidence threshold.")
            except Exception as e:
                gaas_message = f"GaaS gate NOT evaluated — the validator raised: {e}"
        else:
            gaas_message = ("Constitutional gate NOT evaluated — no genome/legal model is configured "
                            "(GAAS_GENOME_PATH + GAAS_LEGAL_PATH); nothing was checked.")
        biobus.fire_signal(
            "reflex" if gaas_passed is False else "motor",
            "vsb.gaas",
            f"Constitutional gate: {'PASSED' if gaas_passed else 'BLOCKED' if gaas_passed is False else 'NOT EVALUATED'}",
            0.9 if gaas_passed is False else 0.5,
        )
        yield _event("gaas_complete", "GaaS Gate Complete", gaas_message,
                     {"passed": gaas_passed, "evaluated": gaas_passed is not None})

        # ── Stage 4: CEO Strategy ─────────────────────────────────────────────
        yield _event("ceo_strategy", "AI CEO Strategy", "CEO generating VSB strategy and specification...")
        ceo_prompt = (
            f"You are the AI CEO of Workstation IDBO, spawning a new VSB.\n\n"
            f"Challenge: {req.challenge}\n"
            f"Domain: {req.domain} | Realm: {req.realm} | Scope: {req.scope}\n"
            f"Cognitive analysis: {str(cascade_result.get('plan', ''))[:300]}\n\n"
            f"Generate a complete VSB specification including:\n"
            f"1. VSB name and purpose statement\n"
            f"2. Agent team configuration (CEO + C-Suite + CoE)\n"
            f"3. Key products and deliverables\n"
            f"4. Success metrics and milestones\n"
            f"5. Critical resources and constraints\n\n"
            f"Format as a structured business entity specification."
        )
        # W450 (P1.2, refuter F1) — this seam stored the floor's marker/headings frame as the CEO
        # specification and shipped it in ORGANISATION.md, the app's Org tab and the board pack. The
        # same rule as Genesis establish: a floor-served field is an honest pending state.
        _spawn_prov: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}
        try:
            # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
            _owner_id = user.get("username") if isinstance(user, dict) else None
            #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the entity being spawned, of the domain it names
            from agentic_core.ai import data_class as _dc1754
            with _dc1754.by_rule([req.domain], ceo_prompt):
                _cm = await gateway.query_meta(ceo_prompt, agent="vsb_ceo", augment=False, owner_id=_owner_id,   # W332 — no cross-request recall
                                               user_text=(req.challenge or None))   # W651 (FU-675)
            _csb = _cm.get("served_by", "native")
            _spawn_prov["served_by"][_csb] = 1
            _spawn_prov["served_by_agent"] = {"vsb_ceo": _csb}
            _spawn_prov["any_external"] = bool(_cm.get("is_external"))
            ceo_spec = ((_cm.get("output", "") or "") if _csb != "native" else
                        "content pending the owned model — this enterprise has not yet composed its own CEO specification")
        except Exception as e:
            ceo_spec = f"CEO specification pending: {e}"
        _spawn_body_pending = {"ceo_specification": ceo_spec.startswith("content pending the owned model")}
        #  W670 (ledger v16 R2.7) - whether a model composed it travels WITH the event, so the page can tick
        #  the row when that is true and only then. served_by_agent is set only when the call returned.
        _ceo_composed670 = bool((_spawn_prov.get("served_by_agent") or {}).get("vsb_ceo")
                                and not _spawn_body_pending["ceo_specification"] and ceo_spec.strip())
        yield _event("ceo_complete", ("CEO Strategy Pending" if _spawn_body_pending["ceo_specification"]
                                      else "CEO Strategy Complete"), ceo_spec[:500],
                     {"composed": _ceo_composed670})

        # ── Stage 5: Genome Encoding ──────────────────────────────────────────
        yield _event("genome", "Genome Encoding", "Encoding VSB DNA into epigenetic registry...")
        genome_spec = {
            "vsb_id": vsb_id,
            "challenge": req.challenge,
            "domain": req.domain,
            "realm": req.realm,
            "scope": req.scope,
            "cascade_analysis": cascade_result.get("status", "complete"),
            #  T2B (row 1) - None stays None (it was the text "None", and "optimised" when the step raised)
            "mjm_result": (None if _mjm_value is None else str(_mjm_value)[:100]),
            "mjm_result_basis": _mjm_value_basis,
            "constitutional_alignment": gaas_passed,
        }
        try:
            _genome_registry.store_epigenetic_pattern(
                pattern_id=vsb_id,
                data=genome_spec,
                layer=1  # long-term layer
            )
            _written = _genome_registry.commit_mutation(
                acquired_traits={
                    f"vsb_{vsb_id}_domain": req.domain,
                    f"vsb_{vsb_id}_spawned": time.time(),
                },
                zkp_proof=f"spawn_{vsb_id}"
            )
            #  W1158 - encoded only when the ledger was written: the stream said encoded whatever the write did, and
            #  "stored locally" when it raised, which stored nothing
            genome_encoded = _written is True
        except Exception as e:
            genome_encoded = False
        yield _event("genome_complete", "Genome Encoded" if genome_encoded else "Genome Not Written",
                     ("VSB genome encoded in epigenetic registry." if genome_encoded else
                      "VSB genome not written: the genome ledger could not be written."),
                     {"encoded": genome_encoded})          # W670 (R2.7) - the page ticks this row from the flag

        # ── Stage 6: Agent Swarm Config ───────────────────────────────────────
        yield _event("swarm", "Agent Swarm Config", "Designing this entity's organisation from its own record...")
        #  G109 (P18.3; FU-3144, FU-3145) - THE ORGANISATION IS DESIGNED FOR THIS ENTITY, from what its record states
        #  (agentic_core/org/design.py, no model): which roles are active, latent or pooled, each with its reason, and
        #  the swarm_config derived from it. W617 (FU-498) said honestly that this step was a fixed template with the
        #  domain substituted; it is no longer one. A design that cannot be made falls back to that template, and says so.
        _design109 = None
        try:
            from agentic_core.org import design as _org_design109
            _design109 = _org_design109.design({"challenge": req.challenge, "domain": req.domain, "realm": req.realm})
            swarm_config = _org_design109.swarm_config(_design109, (req.name or "").strip() or req.domain)
        except Exception:                                   # noqa: BLE001 - the fallback is said in the event below
            swarm_config = {
                "CEO":  f"AI CEO — strategic direction for {req.domain} challenge",
                "CFO":  _facts1830.C_SUITE_REMITS["CFO"],                       # W1830 (G14): one source per fact
                "CTO":  _facts1830.C_SUITE_REMITS["CTO"],
                "CMO":  f"Marketing strategy for {req.domain} solution",
                "CLO":  _facts1830.C_SUITE_REMITS["CLO"],
                #  G107 review - the centres it was born with, and the catalogue's others LATENT (swarm.entity_coe_template)
                **_entity_coe107(_facts1830.COE_UNITS),
            }
        if _design109 is not None:
            _act109 = [r["title"] for r in _design109["roles"] if r["tier"] == "csuite" and r["state"] == "active"]
            yield _event("swarm_complete", "Organisation Designed (for this entity)",
                         f"Designed from this entity's own record, with no model: {len(_act109)} officer(s) active "
                         f"({', '.join(_act109) or 'none'}); the others latent or pooled, each with its reason. "
                         "A person activates a role; nothing becomes active by itself.",
                         {"swarm": swarm_config, "swarm_is_template": False, "design_digest": _design109["digest"]})
        else:
            # W617 (FU-498, M2 v8 R4.5) — the fallback is a FIXED TEMPLATE with the domain name substituted, and
            # the event says so, as the cascade's "(fixed markers)" event beside it already does.
            yield _event("swarm_complete", "Swarm Configured (fixed template)",
                         f"A fixed CEO + C-Suite + CoE template, with the {req.domain} domain named in two roles - "
                         f"nothing was designed for this entity at this step.",
                         {"swarm": swarm_config, "swarm_is_template": True})

        # ── Persist VSB Entity ────────────────────────────────────────────────
        # W450 (refuter F1) — never `VSB — {challenge[:60]}`: the founder's name, else a pending slug
        from agentic_core.api.genesis import _slug_name as _slug
        _spawn_name = (req.name or "").strip()
        _spawn_source = "founder" if _spawn_name else "slug"
        _spawn_name = _spawn_name or _slug(req.challenge)
        vsb_entity = {
            "vsb_id": vsb_id,
            "name": _spawn_name,
            "name_source": _spawn_source, "name_pending": _spawn_source == "slug",
            "body_pending": _spawn_body_pending, "ai_provenance": _spawn_prov,
            "challenge": req.challenge,
            "domain": req.domain,
            "realm": req.realm,
            "scope": req.scope,
            "owner_id": req.owner_id,
            "owner_stamped": True, "owner_stamp_basis": _own753["owner_stamp_basis"],   # W753 (FU-1048)
            # §3.3 (W496, FU-100) - a literal here is a claim about a state nobody checked. The
            # record keeps the field (every reader depends on it) and it is DERIVED below, after the
            # gates and the body-pending map are known, by _apply_derived_status().
            "status": "pending derivation",
            "stage": req.scope,
            "genome_spec": genome_spec,
            "epigenetic_traits": {"domain": req.domain, "constitutional_alignment": gaas_passed},
            "generation": 0,
            "ceo_specification": ceo_spec[:2000],
            #  W670 (ledger v16 R3.0) - where that text came from on THIS door, which does ask a model
            "ceo_specification_source": (
                "pending" if _spawn_body_pending["ceo_specification"] else
                ("model:" + str(_spawn_prov["served_by_agent"]["vsb_ceo"]))
                if (_spawn_prov.get("served_by_agent") or {}).get("vsb_ceo") else "not recorded"),
            "swarm_config": swarm_config,
            **({"organisation_design": _design109} if _design109 is not None else {}),   # G109 (FU-3144)
            #  W672 (OWNER RULING 2026-10-11) - WHICH DOOR MADE THIS ENTITY, on its own record. This route is
            #  kept as a test and API door: no page calls it, and it asks for none of what Genesis asks for.
            "established_through": "spawn_route",
            "established_through_basis": (
                "created by POST /api/v1/vsb/spawn, a test and API door that is retired behind a switch and "
                "answers 410 while the switch is on. It skips what the "
                "Genesis journey requires: no journey record, no evidence, no review gates before the "
                "entity exists. An enterprise a person establishes comes through Genesis."),
            "cascade_analysis": _stored_cascade_record(cascade_result),     # P3.30 (R2.14)
            "mjm_result": mjm_result,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "elapsed_seconds": round(time.perf_counter() - started, 2),
        }
        # §3.3 invariant — every generated VSB carries its own Board + Chief (the Owner's standing
        # charter, not a trained twin — W492/FU-188),
        # a living economy in its selected legal form, living-entity registration, and a seeded plan.
        #  G62b (FU-2089's pattern) - the roster entry enrich makes is undone if the entity is not saved, however
        #  the stream ends between the two (a raise, or the client gone at the yield below)
        _had62b, _saved62b = roster_had(vsb_id), False
        try:
            enrich_vsb_entity(vsb_entity, owner_id=req.owner_id, problem=req.challenge,
                              domain=req.domain, entity_type=req.entity_type,
                              parent_vsb=getattr(req, 'parent_vsb', '') or '')
            yield _event("governance", "Board + Living Economy Attached",
                         #  W593 (FU-429, M1 R5/d) - this said "the owner's Chief twin". No twin model is
                         #  trained; the comment six lines above already says so, and this event contradicted
                         #  it. §17.4 Mode 2 is P3.4's subject, not a shipped capability.
                         f"Board chaired by the Chief (the owner's standing charter and instructions - no twin "
                         f"model is trained); {req.entity_type} economy initialised; "
                         "registered as a living entity; business plan seeded.",
                         {"has_board": "board" in vsb_entity, "entity_type": req.entity_type,
                          "living": "living" in vsb_entity})
            # §3.3 (W496, FU-100) - the status is decided here, after the gates, the body-pending map and
            # the living registration exist, and it carries the facts it was decided on.
            _st, _st_basis = _derived_status(vsb_entity)
            vsb_entity["status"] = _st
            # §4 (W573, M1 R2.1) - the stage is derived wherever the status is
            _sg, _sg_basis = _derived_stage(vsb_entity)
            vsb_entity["stage"] = _sg
            vsb_entity["stage_basis"] = _sg_basis
            vsb_entity["status_basis"] = _st_basis
            vsb_entity["status_derived_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            _save_vsb(vsb_entity)
            _saved62b = True
        finally:
            roster_undone_unsaved(vsb_id, _had62b, _saved62b)
        biobus.record_operation("vsb_spawn", "vsb.spawn", success=True, payload=f"{vsb_id} [{req.domain}]")
        biobus.fire_signal("motor", "vsb.launch", f"VSB launched: {vsb_id} — {req.challenge[:60]}", 0.9)

        #  W593 (FU-424, M1 R2.2) - this announced a hardcoded "VSB Operational" seven lines below
        #  `_derived_status`, which had already decided what this entity IS and why. On a body-pending
        #  entity the founder was told it was operational while its own record said otherwise: the mark
        #  written beside the state instead of FROM it. The event now carries both.
        yield _event("complete", f"VSB {_st}", f"VSB {vsb_id}: {_st_basis}", {
            "status": _st, "status_basis": _st_basis,
            "vsb_id": vsb_id, "name": _spawn_name,
            "name_source": _spawn_source, "name_pending": _spawn_source == "slug",   # W450
            "dashboard": f"/api/v1/vsb/{vsb_id}",
            "elapsed_seconds": vsb_entity["elapsed_seconds"],
        })

    return agui_respond(request, _stream(), route="/api/v1/vsb/spawn", user=user)


class EvolveRequest(BaseModel):
    trigger: str = "manual"
    context: str = ""
    # §13 (W290) — "continually-developing": when a shipped repo exists, a successful evolution
    # re-ships it by default so the living body tracks the life; opt out to mark it stale instead
    # (honest — never silently outdated).
    refresh_repo: bool = True


@router.post("/{vsb_id}/repo/ship")
async def ship_vsb_repo(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """§13 (W290) — ship the entity repository as ONE COHERENT WHOLE: regenerate the repo body +
    website + web-app + mobile surfaces + board pack from the entity's CURRENT living data (the
    existing generators — no duplicated build logic), under a single unified manifest with one
    repo-level compliance verdict and one version-control commit. This is the §13 canonical output
    produced in one deliberate act, not four disconnected calls."""
    vsb = _require_vsb_access(vsb_id, user)
    _refuse_if_screen_failed(vsb_id, "repository ship")      # W650 (FU-687, Owner ruling 2026-10-10)
    _refuse_pending_name(vsb)   # W450 — no public surface under a pending working name
    _refuse_gated(vsb, "ship")  # W452 — Mode 3: a pending/rejected human review gate blocks the ship
    #  W614 (FU-482) — the README and manifest print the status, so it is derived from the facts AS SHIPPED
    _save_vsb(_rederive(vsb))
    surfaces: Dict[str, Any] = {}
    #  W593 (FU-422, M1 R2.0) - "repo" MOVED TO LAST. generate_vsb_repo writes manifest.json first,
    #  so running it first wrote a manifest against a disk holding 13 of the eventual 29 files, with
    #  `_generated` still all False - and the Cockpit read that manifest as the repository's own account
    #  of itself, under-reporting its files and calling the generated Website, Web app and Phone app
    #  absent. Written last, the manifest describes the finished disk. The board_pack guard below is
    #  keyed on the NAME, so the order does not affect it.
    for name, gen in (("website", generate_vsb_website), ("webapp", generate_vsb_webapp),
                      ("mobile", generate_vsb_mobile), ("board_pack", generate_vsb_board_pack),
                      ("repo", generate_vsb_repo)):
        if name == "board_pack" and not _recorded_concept(vsb, _blueprint(vsb)):
            # W471 — no concept recorded: the pack is deferred and says why; the ship is not a coherent whole
            surfaces[name] = {"deferred": _no_concept_reason(vsb)}
            continue
        try:
            m = await gen(vsb_id, user=user)   # W295 - authorised context flows through
            q = ((m.get("quality_assurance") or {}).get("quality") or {})
            surfaces[name] = {"qms_gate_passed": q.get("qms_gate_passed"),
                              "compliance_overall": (q.get("compliance") or {}).get("overall"),
                              "file_count": m.get("file_count") or m.get("page_count")}
        except Exception as exc:                     # a surface failure is honest, never silent
            surfaces[name] = {"error": str(exc)[:160]}
    root = _REPO_STORE / vsb_id
    # §13 (W319) — the ship-level version-control record is HONEST: it aggregates the surfaces'
    # REAL gate results (previously qa=None rendered a fabricated 'QMS fail · compliance None'
    # message even when every surface passed).
    _ok = [s for s in surfaces.values() if "error" not in s and "deferred" not in s]
    _overalls = [s.get("compliance_overall") for s in _ok if s.get("compliance_overall")]
    _vals = [s.get("qms_gate_passed") for s in _ok]
    # W449 — three states aggregate honestly: any FAIL → False; else any not-assessable → None;
    # else True (only when every surface genuinely passed).
    _agg_qa = {"quality": {
        "qms_gate_passed": (False if any(v is False for v in _vals)
                            else None if any(v is None for v in _vals) else bool(_ok)),
        "compliance": {"overall": ("fail" if "fail" in _overalls else
                                   "review" if "review" in _overalls else
                                   "pass") if _overalls else None},
    }}
    unified = {
        "vsb_id": vsb_id, "name": vsb.get("name"), "shipped": True,
        "surfaces": surfaces,
        "coherent_whole": all("error" not in s and "deferred" not in s for s in surfaces.values()),
        #  W631 (FU-553) - 'coherent whole' means every surface was WRITTEN; said beside the gates it did not pass
        "coherent_whole_basis": (
            f"every surface was WRITTEN; {sum(1 for v in _vals if v is None)} of {len(_vals)} surface quality gate(s) "
            f"were not assessable and compliance is {_agg_qa['quality']['compliance']['overall'] or 'not screened'} "
            f"- written, not verified" if any(v is None for v in _vals) or
            (_agg_qa['quality']['compliance']['overall'] or 'pass') != 'pass' else
            "every surface was written and every surface's quality gate passed"),
        "surfaces_shipped": sorted(k for k, s in surfaces.items() if "error" not in s and "deferred" not in s),
        "surfaces_refused": {k: (s.get("error") or s.get("deferred")) for k, s in surfaces.items()
                             if "error" in s or "deferred" in s},
        "version_control": _version_control_commit(root, vsb_id, "ship", _agg_qa),
        "stale": False,
        "shipped_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    atomic_write_json(_REPO_STORE / f"{vsb_id}.ship.json", unified)   # W1517 (FU-1916) - written whole by replace
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "vsb.repo.ship", "vsb_id": vsb_id,
                         "surfaces": {k: v.get("compliance_overall") or v.get("error", "?")
                                      for k, v in surfaces.items()},
                         "coherent_whole": unified["coherent_whole"]})
    except Exception:
        pass
    try:
        biobus.fire_signal("motor", "vsb.repo.ship",
                           f"{vsb.get('name')}: {len(surfaces)} surfaces shipped as one whole", 0.7)
    except Exception:
        pass
    return unified


def mark_repo_stale(vsb_id: str, reason: str) -> bool:
    """§13 (W309) — autonomous drift honesty: when the entity's living record moves WITHOUT a
    re-ship (an operating cycle, a compliance regression), an existing shipped repo is marked
    STALE with the reason — never silently outdated. No-op when nothing was ever shipped."""
    p = _REPO_STORE / f"{vsb_id}.ship.json"
    if not p.exists():
        return False
    try:
        ship = json.loads(p.read_text(encoding="utf-8"))
        if ship.get("stale"):
            return True     # already honest
        ship["stale"] = True
        ship["stale_since"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        ship["stale_reason"] = str(reason)[:200]
        atomic_write_json(p, ship)   # W1517 (FU-1916) - written whole by replace
        # §13 (W319) — the stale mark is a recorded organism event, never a silent write-only flag.
        try:
            from agentic_core.gaas.v5 import UEGLogger
            UEGLogger().log({"type": "vsb.repo.stale", "vsb_id": vsb_id, "reason": str(reason)[:200]})
        except Exception:
            pass
        try:
            biobus.fire_signal("reflex", "vsb.repo.stale", f"{vsb_id}: shipped repo stale — {reason}", 0.5)
        except Exception:
            pass
        return True
    except Exception:
        return False


class RepoCascadeRequest(BaseModel):
    mission: str = ""
    objective_id: str | None = None


def _tier_text(v: Any, limit: int = 1500) -> Any:
    """A tier's output as kept in the repo's run file: text trimmed, a per-role dict trimmed per role."""
    if isinstance(v, dict):
        return {str(k): _tier_text(x, 600) for k, x in list(v.items())[:12]}
    if isinstance(v, list):
        return [_tier_text(x, 600) for x in v[:12]]
    return str(v if v is not None else "")[:limit]


@router.post("/{vsb_id}/repo/cascade")
async def run_repo_cascade(vsb_id: str, req: RepoCascadeRequest, user: dict | None = Depends(get_current_user)):
    """§13 (W291) — the repo's AI-swarm cascades are RE-RUNNABLE: execute the entity's stored
    cascade configuration through the REAL §5 org cascade, SCOPED to this VSB (the Chief/CEO tiers
    ground in ITS living plan — W280), and bind the run's summary back INTO the repo
    (resources/runs/<run_id>.json + a version-control commit) — the repo stops being a snapshot
    and becomes an operating surface. Honest 404 when no repo exists."""
    vsb = _require_vsb_access(vsb_id, user)
    _refuse_if_screen_failed(vsb_id, "repository cascade")      # W670 (ledger v16 R2.5)
    _refuse_gated(vsb, "repo cascade")   # W452 — Mode 3 gates gate
    root = _REPO_STORE / vsb_id
    casc_path = root / "resources" / "cascades.json"
    if not casc_path.exists():
        raise HTTPException(status_code=404,
                            detail=f"No generated repo for {vsb_id} — POST /repo (or /repo/ship) first.")
    try:
        stored = json.loads(casc_path.read_text(encoding="utf-8"))
    except Exception:
        stored = {}
    from agentic_core.api.swarm import CascadeRequest, cascade_orchestration, _AGENTS, cascade_for as _for1752
    # §13 (W319) — the STORED cascade configuration is genuinely EXECUTED, not discarded: the
    # entity's own swarm design (its specialist C-Suite + CoE specialisms from cascades.json)
    # shapes the org cascade that re-runs — 'reconfigurable, re-runnable' is true on the re-run leg.
    _sc = (stored.get("swarm_config") or {}) if isinstance(stored, dict) else {}
    _csuite = [k for k in _sc if k in _AGENTS and k != "CEO"]
    _coe = [str(x) for x in (_sc.get("CoE") or []) if isinstance(x, str)][:8]
    #  W628 (FU-520) - the founder's problem travels with the run (the W434 lesson): the default mission named
    #  only the enterprise, so 23 floor calls reasoned about a sentence and not about bees
    _problem = str(vsb.get("challenge") or vsb.get("problem") or "").strip()
    with _for1752(user):          # W1752 (FU-2044) - the ledger's event is the signed-in person's
        run = await cascade_orchestration(CascadeRequest(
            mission=req.mission or (f"Operate and advance {vsb.get('name')} per its living plan"
                                    + (f" — for the problem it was founded on: {_problem[:400]}" if _problem else "")),
            domain=vsb.get("domain", "enterprise"),
            csuite_roles=_csuite, coe_specialisms=_coe,
            scope=vsb_id, objective_id=req.objective_id))
    summary = {**_reply_evidence((run.get('ai_provenance') or {}).get('served_by')), 
        "run_id": run.get("run_id"), "mission": run.get("mission"),
        "stored_config_applied": {"csuite_roles": _csuite, "coe_specialisms": _coe,
                                  "note": "empty = balanced default (no stored swarm design)"},
        "quality": run.get("quality"), "plan_binding": run.get("plan_binding"),
        # W491 (FU-159) - a persisted list of ids cannot say whether those resources ran; carry the kind
        "fabric_requisitions": [{"resource": f.get("resource"), "kind": f.get("kind")}
                                for f in (run.get("fabric_requisitions") or [])],
        "served_by": (run.get("ai_provenance") or {}).get("served_by"),
        "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        #  W628 (FU-520) - what each tier PRODUCED is kept in the commit; the run file held none of it
        "tier_outputs": {k: _tier_text(run.get(k)) for k in sorted(run) if k.startswith("level_")},
    }
    runs_dir = root / "resources" / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(runs_dir / f"{summary['run_id']}.json", summary)   # W1517 (FU-1916) - written whole by replace
    vc = _version_control_commit(root, vsb_id, f"cascade:{summary['run_id']}",
                                 {"quality": run.get("quality") or {}})
    return {"vsb_id": vsb_id, "repo_run": summary, "version_control": vc,
            "run": {k: run.get(k) for k in ("run_id", "business_plan_scope", "plan_binding",
                                            "homeostasis_adaptation")}}


@router.get("/{vsb_id}/repo/ship")
async def get_shipped_repo(vsb_id: str, user: dict | None = Depends(get_current_user)):
    _require_vsb_access(vsb_id, user)   # W295 - owner-scoped read
    """The unified ship manifest (per-surface QA · staleness · version control)."""
    p = _REPO_STORE / f"{vsb_id}.ship.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"No shipped repo for {vsb_id} — POST /repo/ship first.")
    return json.loads(p.read_text(encoding="utf-8"))


@router.post("/{vsb_id}/evolve")
async def evolve_vsb(vsb_id: str, req: EvolveRequest, user: dict | None = Depends(get_current_user)):
    """
    Trigger an evolution cycle for a VSB — runs MJM analysis on current state
    and generates genome mutations to improve performance.
    """
    vsb = _require_vsb_access(vsb_id, user)
    _refuse_gated(vsb, "evolve")   # W452 — Mode 3 gates gate
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this entity's evolution", "vsb_evolve", ("the trigger", req.trigger),
                           ("the context", req.context))

    # §8 (W310) — the genome is EXPRESSED here: the entity's genome spec, epigenetic traits and
    # previously-APPLIED mutations genuinely shape the next evolution (a real read, not decoration).
    _gs = vsb.get("genome_spec") or {}
    _traits = vsb.get("epigenetic_traits") or {}
    _applied = vsb.get("applied_mutations") or []
    _genome_lines = ""
    if _gs or _traits or _applied:
        _genome_lines = (
            "Genome expression (evolve WITH the grain of this genome):\n"
            + (f"  concept: {str(_gs.get('concept'))[:200]}\n" if _gs.get("concept") else "")
            + (f"  epigenetic traits: {_traits}\n" if _traits else "")
            + (f"  applied mutations so far: "
               f"{[m.get('trait') for m in _applied[-5:]]}\n" if _applied else "")
        )
    prompt = (
        f"You are performing an evolution cycle for VSB: {vsb['name']}\n"
        f"Domain: {vsb['domain']} | Stage: {vsb['stage']}\n"
        f"Current challenge: {vsb['challenge']}\n"
        f"Trigger: {req.trigger}\n"
        + (f"Context: {req.context}\n" if req.context else "")
        + _genome_lines
        + "\nGenerate 3 specific evolution proposals to improve this VSB's performance, "
        "output quality, or value delivery. For each, format as:\n"
        "EVOLVE | trait | proposed_change | expected_impact\n"
        "Output ONLY the EVOLVE lines."
    )

    # W493 (refutation) - this announced "gen N+1" at the START of a cycle that only FILES proposals;
    # the generation advances on apply. The signal names the cycle, not a generation.
    biobus.fire_signal("cognitive", "vsb.evolve",
                       f"Evolution cycle {int(vsb.get('evolution_cycles_run', 0)) + 1} for {vsb_id} "
                       f"(generation stays {int(vsb.get('generation', 0))} until an apply lands)", 0.7)
    # W506 (P2.2) - what proposed these mutations is recorded. augment=False stays: W332 established that
    # this output drives PERSISTED mutations, so it must carry no cross-request recall.
    # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
    _owner_id = user.get("username") if isinstance(user, dict) else None
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the entity's evolution, of its domain
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([vsb.get("domain") or ""], prompt):
        _vr = await gateway.query_meta(prompt, agent=f"vsb_evolution_{vsb_id}", augment=False, owner_id=_owner_id,
                                       user_text=(req.context or None))   # W651 (FU-675) - only the context is typed here
    raw = _vr.get("output", "")
    _evo_served, _evo_ext = _vr.get("served_by"), bool(_vr.get("is_external"))
    proposals = []
    for line in raw.splitlines():
        if line.upper().startswith("EVOLVE"):
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 4:
                proposals.append({
                    "trait": parts[1],
                    "proposed_change": parts[2],
                    "expected_impact": parts[3],
                })

    # §8 (W310) — HONEST fallback when the model output carries no parseable EVOLVE lines (the
    # owned structured engine, e.g.): propose from the entity's REAL measured state — unverified
    # journey stages and a non-pass §11 posture — each naming its evidence basis. Never invented;
    # with no evidence, proposals stay empty and that is recorded truthfully.
    if not proposals:
        _gj2 = vsb.get("genesis_journey") if isinstance(vsb.get("genesis_journey"), dict) else {}
        for _stage, _v in list((_gj2.get("stage_verifications") or {}).items()):
            # W436 — propose ONLY on a MEASURED failure (verified is False). `verified: None` means
            # not assessable (floor-served: the check cannot fail there, so nothing is known). The
            # old `not _v.get("verified")` truthiness collapsed the two, which would have generated
            # "strengthen this stage" proposals from a verification that never ran — an
            # evidence-based proposal whose evidence did not exist.
            if isinstance(_v, dict) and _v.get("verified") is False and len(proposals) < 2:
                proposals.append({
                    "trait": f"{_stage}_strength",
                    "proposed_change": (f"strengthen the {_stage} stage to a verified state "
                                        f"(measured score {_v.get('score')})"),
                    "expected_impact": "stage verification passes; §10 bar coverage rises",
                    "basis": "measured stage verification (evidence-based, owned)"})
        try:
            from agentic_core.economy.living_vsbs import _latest_screen
            _scr = _latest_screen(vsb_id)
            if _scr and _scr not in ("pass", "unreadable") and len(proposals) < 3:   # W472 — 'unreadable' is no posture
                #  W615 (FU-481, M1 v8 R2.1) — THE PROPOSAL SAYS WHAT APPLYING IT DOES. It promised to "remediate
                #  the §11 posture across the plan and registration text" with the impact "the screen returns to
                #  pass", and applying it sets ONE TRAIT STRING: no plan or registration text is edited and no
                #  screen is re-run. Nor can the promised impact happen for this subject — every §11 framework is a
                #  keyword screen, which can refuse a subject but never clear one, so "pass" is unreachable. The
                #  claim is removed rather than built (ACCEPT 4): the trait records the Owner's intent to remediate,
                #  and the text says that is all it is.
                proposals.append({
                    "trait": "compliance_posture",
                    "proposed_change": (f"record the intent to remediate the §11 screen posture (currently "
                                        f"'{_scr}'). Applying this sets this trait only: the plan and "
                                        "registration text are NOT edited and the screen is NOT re-run"),
                    "expected_impact": ("none measurable from applying it: the screen changes only when the "
                                        "entity's text is edited and screened again, and a keyword screen can "
                                        "refuse a subject but not clear it, so it cannot return 'pass' here"),
                    "basis": "latest §11 compliance screen (evidence-based, owned)"})
        except Exception:
            pass

    # W493 (FU-165, sweep S1.21, C4) - `generation` was incremented HERE, when proposals are merely
    # FILED. The genome mutates only in apply_approved_evolution(), after the Owner approves the CCA,
    # so an entity read "Generation 1" with nothing evolved and nothing applied. The generation now
    # advances on APPLY; this path counts the cycles it actually ran, which is a different fact.
    vsb["evolution_cycles_run"] = int(vsb.get("evolution_cycles_run", 0)) + 1
    vsb["last_evolution_cycle"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    vsb["evolution_proposals"] = proposals
    # W493 (refutation) - the pending pointer was only ever written INSIDE `if proposals:`, so a later
    # cycle that produced nothing left an EARLIER cycle's CCA in place and then reported it as its own
    # filing ("N proposal(s) filed as cca-...", outcome proposals_filed_pending_approval) - and
    # `no_proposals` was unreachable. The pointer this cycle inherited is recorded separately.
    _inherited_cca = vsb.get("evolution_pending_cca") if not proposals else None

    # §8 (W310) — evolution proposals are CONSEQUENTIAL: they route to the arms-length Change
    # Control Agency (vsb_evolution → MEDIUM tier, never auto-approved — the Owner keeps the gate)
    # and MUTATE the entity's genome only on approval (POST /{vsb_id}/evolution/apply).
    if proposals:
        try:
            from agentic_core.api.change_control import SubmitChangeRequest, submit_change
            _sub = await submit_change(SubmitChangeRequest(
                title=(f"Evolution proposals for {vsb['name']} "
                       f"(cycle {vsb['evolution_cycles_run']}; would become generation "
                       f"{int(vsb.get('generation', 0)) + 1} if approved)"),
                change_type="vsb_evolution",
                description="; ".join(f"{p['trait']}: {p['proposed_change'][:120]}" for p in proposals),
                rationale=f"Evolution cycle trigger: {req.trigger}. Mutations apply ONLY on approval.",
                affected_systems=["vsb", vsb_id, "genome"],
                submitted_by=f"vsb_evolution_{vsb_id}", vsb_id=vsb_id))
            vsb["evolution_pending_cca"] = _sub.get("cca_id")
        except Exception:
            vsb["evolution_pending_cca"] = None
    _save_vsb(vsb)

    # §13 (W290) — the generated repo TRACKS the life: on evolution, an existing shipped repo is
    # re-shipped (default) or honestly marked STALE (opt-out) — never silently outdated.
    repo_refresh = None
    _ship_p = _REPO_STORE / f"{vsb_id}.ship.json"
    if _ship_p.exists():
        if req.refresh_repo:
            try:
                _re = await ship_vsb_repo(vsb_id, user=user)
                repo_refresh = {"action": "re_shipped",
                                **_commit_said(_re.get("version_control")),
                                "coherent_whole": _re.get("coherent_whole")}
            except Exception as exc:
                repo_refresh = {"action": "refresh_failed", "error": str(exc)[:160]}
        else:
            try:
                _ship = json.loads(_ship_p.read_text(encoding="utf-8"))
                _ship["stale"] = True
                # W493 (FU-165) - the repo went stale because a CYCLE ran, not because a generation
                # was applied; `last_evolved` now means "last APPLIED", and reading it here raised.
                _ship["stale_since"] = vsb["last_evolution_cycle"]
                _ship["stale_reason"] = (f"evolution cycle {vsb['evolution_cycles_run']} filed proposals "
                                         f"(refresh_repo=false; generation stays "
                                         f"{int(vsb.get('generation', 0))} until an apply lands)")
                atomic_write_json(_ship_p, _ship)   # W1517 (FU-1916) - written whole by replace
                repo_refresh = {"action": "marked_stale"}
            except Exception as exc:
                repo_refresh = {"action": "stale_mark_failed", "error": str(exc)[:160]}

    # W493 (FU-165) - the response said "generation N" for a cycle that applied nothing. It reports the
    # generation the entity IS at, the cycle this run was, and what is still required for a generation.
    _pending = vsb.get("evolution_pending_cca")
    return {
        "vsb_id": vsb_id,
        "generation": int(vsb.get("generation", 0)),
        "generation_basis": ("the number of evolutions APPLIED to this entity's traits; a filed cycle "
                             "does not advance it"),
        "evolution_cycles_run": vsb["evolution_cycles_run"],
        "applied": False,
        "proposals": proposals,
        "evolution_pending_cca": _pending,   # §8 (W310) — awaiting review
        # W493 (refutation) — `outcome` keyed off `_pending`, which a cycle can INHERIT from an
        # earlier one, so a cycle that proposed nothing reported "filed as cca-..." and
        # `no_proposals` could never be reached. It keys off what THIS cycle produced.
        "pending_cca_is_from_an_earlier_cycle": bool(_inherited_cca),
        "outcome": ("proposals_filed_pending_approval" if (proposals and _pending) else
                    "proposals_not_filed" if proposals else
                    "no_proposals_pending_earlier_cycle" if _inherited_cca else
                    "no_proposals"),
        "outcome_basis": (f"{len(proposals)} proposal(s) filed as {_pending}; the genome mutates only on "
                          f"POST /api/v1/vsb/{vsb_id}/evolution/apply after the Owner approves"
                          if (proposals and _pending) else
                          "proposals were produced but could not be filed for review, so none can be applied"
                          if proposals else
                          f"this cycle proposed nothing; {_inherited_cca} is still pending from an "
                          f"EARLIER cycle and is not this cycle's filing"
                          if _inherited_cca else
                          "this cycle found nothing to propose, so nothing was filed and nothing changed"),
        "trigger": req.trigger,
        "repo_refresh": repo_refresh,
    }


#  P3.2 clause (5) (FU-466, W603) — THE PER-INSTANCE LIVING-PLAN PILLAR, re-scored only on evolution.
#  Measured W600: every `pillar` in agentic_core/ was PLATFORM-level, so the clause's subject did not exist and
#  a "no re-score at generation 0" guard would have been green at every generation. The pillar this instance
#  answers for is the plan's own "living Enterprise IDBO" pillar, and what makes an instance LIVING in that
#  sense is that it has evolved. So the score is a record of MEASURED facts about this instance's evolution,
#  never a graded number: the status is met only because an applied generation exists, and says so.
LIVING_PILLAR = "Generate a living Enterprise IDBO (VSB) for the user"
#  every answer carries these keys, so a refusal is never read as a missing field (P2.21 clause (2))
_PILLAR_KEYS = ("rescored", "refused", "pillar", "generation", "scored_at_generation", "score", "basis")


def rescore_living_pillar(vsb: Dict[str, Any], now: str | None = None) -> Dict[str, Any]:
    """Re-score this instance's living-plan pillar, or REFUSE and say why. Mutates `vsb` only on a re-score.

    GATED ON vsb["generation"], which counts APPLIED EVOLUTIONS (one writer: the approved-apply path) and
    NEVER on the living roster's lineage_generation — a child established from a parent has lineage depth 1
    and has evolved nothing (FU-465). A refusal is RETURNED, never swallowed, because an absent re-score and
    a refused one are different facts and the clause's caller must be able to receive the second.
    """
    out: Dict[str, Any] = {k: None for k in _PILLAR_KEYS}
    out.update(rescored=False, pillar=LIVING_PILLAR)
    _prev = vsb.get("living_pillar") if isinstance(vsb.get("living_pillar"), dict) else {}
    out["scored_at_generation"] = _prev.get("scored_at_generation")
    _g = vsb.get("generation", 0)
    if isinstance(_g, bool) or not isinstance(_g, int):
        out.update(refused="generation_unreadable",
                   basis=(f"this instance's applied-evolution count is {_g!r}, not a whole number, so whether it "
                          f"has evolved is NOT KNOWN - and a pillar re-scored on an unknown would be the defect "
                          f"this gate exists to prevent"))
        return out
    out["generation"] = _g
    if _g < 1:
        out.update(refused="not_evolved",
                   basis=("REFUSED: this instance has applied 0 evolutions, and the living-plan pillar is "
                          "re-scored only once an instance has evolved at least one generation. Nothing about "
                          "it has changed that the pillar measures, so a re-score would restate the founding "
                          "plan as though it had been re-assessed"))
        return out
    if _prev.get("scored_at_generation") == _g:
        out.update(refused="already_scored_at_this_generation", score=_prev,
                   basis=(f"REFUSED: the pillar was already scored at generation {_g}, and nothing has evolved "
                          f"since - re-scoring it again would count one evolution twice"))
        return out
    _traits = vsb.get("epigenetic_traits") if isinstance(vsb.get("epigenetic_traits"), dict) else {}
    _muts = vsb.get("applied_mutations") if isinstance(vsb.get("applied_mutations"), list) else []
    score = {
        "pillar": LIVING_PILLAR, "status": "met", "scored_at_generation": _g,
        "scored_at": now or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "applied_evolutions": _g, "applied_mutations": len(_muts), "traits": len(_traits),
        "last_evolved": vsb.get("last_evolved"),
        "basis": (f"met for THIS instance because it has applied {_g} approved evolution(s) - "
                  f"{len(_muts)} mutation(s) across {len(_traits)} trait(s) - which is what makes it living "
                  f"rather than generated once. These are counts of what happened, not a grade; the "
                  f"platform-level pillar status in /plan is a different, aggregate judgement"),
    }
    vsb["living_pillar"] = score
    out.update(rescored=True, score=score, scored_at_generation=_g,
               basis=f"re-scored at generation {_g}, the first score since this instance last evolved")
    return out


def apply_approved_evolution(vsb_id: str) -> Dict[str, Any]:
    """§8 (W310) — the genome MUTATES on approval, and only on approval: when the entity's pending
    vsb_evolution change request has been APPROVED by the arms-length CCA, fold the proposals into
    the entity's epigenetic traits as traceable applied mutations, refresh the genome registry
    pattern, mark the CCA implemented, and mark the shipped repo stale (drift honesty). Honest
    no-ops: nothing pending / not yet approved / already applied."""
    # W493 (self-check lead) - every no-op return carries the same keys, so a caller indexing cca_id or
    # generation never gets undefined from one branch and a value from another.
    vsb = _load_vsb(vsb_id)
    if not vsb:
        return {"applied": False, "reason": "vsb_not_found", "cca_id": None, "generation": None}
    # W452 (refuter F2) — the heartbeat's evolution_auto_apply lever reaches this function directly,
    # so the Mode 3 hold lives HERE, not only on the HTTP wrapper: a gated genome does not mutate.
    _gate_hold = _gate_block_reason(vsb)
    if _gate_hold:
        return {"applied": False, "reason": "review_gate_blocks", "detail": _gate_hold,
                "cca_id": vsb.get("evolution_pending_cca"),
                "generation": int(vsb.get("generation", 0))}
    cca_id = vsb.get("evolution_pending_cca")
    if not cca_id:
        return {"applied": False, "reason": "no_pending_evolution", "cca_id": None,
                "generation": int(vsb.get("generation", 0))}
    from agentic_core.api.change_control import _load_change, _update_change
    change = _load_change(cca_id)
    if not change:
        return {"applied": False, "reason": "cca_not_found", "cca_id": cca_id,
                "generation": int(vsb.get("generation", 0))}
    def _stranded(rec: dict) -> Dict[str, Any] | None:
        """The apply claimed this approval (record implemented BY the apply) but no applied mutation
        carries its id: an earlier apply failed after claiming it. Named, never reported as done."""
        by_apply = any(e.get("event") == "implemented" and e.get("by") == "vsb_evolution_apply"
                       for e in (rec.get("audit_trail") or []))
        if (rec.get("status") == "implemented" and by_apply
                and not any(m.get("cca_id") == cca_id for m in (vsb.get("applied_mutations") or []))):
            return {"applied": False, "reason": "claim_stranded", "cca_id": cca_id,
                    "note": ("the change record says this evolution was applied, but no applied mutation "
                             "carries its id — an earlier apply failed after claiming it; an admin must "
                             "re-approve or re-apply"),
                                     "generation": int(vsb.get("generation", 0))}
        return None

    if change.get("status") != "approved":
        return _stranded(change) or {"applied": False, "reason": f"cca_status_{change.get('status')}",
                                     "cca_id": cca_id,
                                     "generation": int(vsb.get("generation", 0))}
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    # W503 (FU-019) — this apply's own claim identity, so the release can name its target
    _apply_nonce = uuid.uuid4().hex
    proposals = vsb.get("evolution_proposals") or []
    planned = sum(1 for p in proposals if str(p.get("trait") or "").strip())
    # W459 (refuter) — CLAIM the approval first, under the record's lock, and mutate the genome only
    # if this caller won the claim. The first version marked the record after mutating: a lock
    # timeout then left a mutated genome, a cleared pending pointer and a record stuck at
    # "approved", and two appliers in different processes both applied and both reported it.
    claim = {"won": False, "status": None, "record": None}

    def _claim(fresh: dict) -> None:
        claim["status"] = fresh.get("status")
        claim["record"] = dict(fresh)
        if fresh.get("status") != "approved":
            return
        # W464 (FU-012) — an approval still waiting for Board ratification is not acted on (the same rule /implement
        # applies; checked under the record's lock so a ratification cannot race it)
        from agentic_core.api.change_control import awaiting_board_ratification
        if awaiting_board_ratification(fresh):
            claim["status"] = "awaiting_board_ratification"
            return
        fresh["status"] = "implemented"
        fresh["implemented_at"] = now
        # W503 (FU-019) — the claim carries a NONCE. The release used to flip any `implemented` record
        # back to `approved`, which is the status-only compare-and-set W463 removed from the economy's
        # approval restore: there, a re-discovered target let one action hand back an approval a DIFFERENT
        # action had spent. Not reachable here today (two concurrent applies of one record are prevented
        # upstream), so this closes the SHAPE before it becomes reachable.
        fresh["apply_claim"] = _apply_nonce
        fresh.setdefault("audit_trail", []).append(
            {"event": "implemented", "ts": now, "by": "vsb_evolution_apply", "by_verified": False,
             "apply_claim": _apply_nonce, "mutations_applied": planned})
        claim["won"] = True
    try:
        _update_change(cca_id, _claim)
    except HTTPException as e:   # busy or vanished — nothing has been mutated; the next beat retries
        return {"applied": False, "reason": ("cca_busy" if e.status_code == 503 else "cca_not_found"),
                "cca_id": cca_id, "detail": e.detail,
                        "generation": int(vsb.get("generation", 0))}
    if not claim["won"]:
        return (_stranded(claim["record"] or {}) or
                {"applied": False, "reason": f"cca_status_{claim['status']}", "cca_id": cca_id,
                 "generation": int(vsb.get("generation", 0))})
    applied = []
    traits = vsb.get("epigenetic_traits") or {}
    for p in proposals:
        t = str(p.get("trait") or "").strip()
        if not t:
            continue
        traits[t] = str(p.get("proposed_change") or "")[:300]
        applied.append({"trait": t, "proposed_change": p.get("proposed_change"),
                        "expected_impact": p.get("expected_impact"),
                        "cca_id": cca_id, "applied_at": now})
    vsb["epigenetic_traits"] = traits
    vsb["applied_mutations"] = (vsb.get("applied_mutations") or []) + applied
    vsb["evolution_pending_cca"] = None
    # W493 (FU-165) — a generation happens where the traits change. W493 (refutation): this advanced
    # it UNCONDITIONALLY once the CCA claim was won, and claimed "the traits actually changed" even
    # when `applied` was empty — reachable whenever a later cycle proposes nothing and leaves an
    # earlier cycle's CCA pending, which is then approved. That is this round's own rule broken: a
    # counter advanced before the thing happened. It advances only when a mutation actually landed.
    if applied:
        vsb["generation"] = int(vsb.get("generation", 0)) + 1
        vsb["last_evolved"] = now
    #  P3.2 clause (5) — AFTER the generation moves and BEFORE the save, so a re-score lands in the same
    #  write as the evolution it answers for, and an apply that landed nothing gets the refusal back
    _pillar = rescore_living_pillar(vsb, now)
    try:
        _save_vsb(vsb)
    except Exception:
        # the claim was won but the genome was not saved: release it, audibly, so the approval is
        # not consumed by an apply that never landed
        def _release(fresh: dict) -> None:
            # W503 (FU-019) — ONLY THIS CALLER'S OWN CLAIM. A status-only check would hand back an
            # implemented state some other apply had taken; the nonce makes the release name its target.
            if fresh.get("status") != "implemented":
                return
            if fresh.get("apply_claim") != _apply_nonce:
                fresh.setdefault("audit_trail", []).append(
                    {"event": "apply_release_declined_not_my_claim", "ts": now,
                     "by": "vsb_evolution_apply", "by_verified": False,
                     "held_by": str(fresh.get("apply_claim") or "unrecorded")})
                return
            fresh["status"] = "approved"
            fresh.pop("implemented_at", None)
            fresh.pop("apply_claim", None)
            fresh.setdefault("audit_trail", []).append(
                {"event": "apply_failed_claim_released", "ts": now, "by": "vsb_evolution_apply",
                 "by_verified": False, "apply_claim": _apply_nonce})
        try:
            _update_change(cca_id, _release)
        except Exception as rel_err:
            import logging
            logging.getLogger("vsb").error("evolution claim release failed for %s: %s", cca_id, rel_err)
            try:
                from agentic_core.gaas.v5 import UEGLogger
                UEGLogger().log({"type": "vsb.evolution.claim_release_failed", "vsb_id": vsb_id,
                                 "cca_id": cca_id, "error": str(getattr(rel_err, "detail", None) or rel_err)[:200]})
            except Exception:
                pass
        raise
    try:   # the genome registry tracks the mutated pattern (layer 2 = applied epigenetics)
        _genome_registry.store_epigenetic_pattern(
            pattern_id=vsb_id, data={"applied_mutations": vsb["applied_mutations"][-10:],
                                     "epigenetic_traits": traits}, layer=2)
    except Exception:
        pass
    mark_repo_stale(vsb_id, f"approved evolution mutations applied (cca {cca_id})")
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "vsb.evolution.applied", "vsb_id": vsb_id, "cca_id": cca_id,
                         "mutations": [a["trait"] for a in applied]})
    except Exception:
        pass
    try:
        biobus.fire_signal("motor", "vsb.evolution.apply",
                           f"{vsb.get('name')}: {len(applied)} approved mutations applied", 0.7)
    except Exception:
        pass
    # W493 (FU-165) — the apply is where a generation happens, so it reports the one it produced.
    # W493 (refutation) — and when zero mutations landed it says so rather than claiming a change.
    # (The self-check also flagged this return for omitting `reason`; that is a false positive — a
    #  reason belongs to a no-op, not to a success.)
    return {"applied": True, "vsb_id": vsb_id, "cca_id": cca_id,
            "generation": int(vsb.get("generation", 0)),
            "generation_advanced": bool(applied),
            "generation_basis": ("advanced by this apply, because the traits actually changed"
                                 if applied else
                                 "NOT advanced: the approval was consumed but no mutation was "
                                 "applicable, so the traits are unchanged"),
            "mutations_applied": len(applied), "applied_mutations": applied,
            "living_pillar_rescore": _pillar}


@router.post("/{vsb_id}/evolution/apply")
async def apply_evolution_endpoint(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """§8 (W310) — apply the entity's CCA-APPROVED evolution proposals as genome mutations.
    Refuses honestly while the change request is still awaiting review."""
    _refuse_gated(_require_vsb_access(vsb_id, user), "evolution apply")   # W452 — Mode 3 gates gate
    return apply_approved_evolution(vsb_id)


def _entity_coe107(units) -> dict:
    """G107 review: a new entity's centres - the active ones its template gave it, the catalogue's others latent."""
    from agentic_core.api.swarm import entity_coe_template
    return entity_coe_template(units)
