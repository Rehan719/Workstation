"""G04 (W3001, OS-01a; P15.1-P15.3; V11's licence class table, P13.22) - ONE LIFECYCLE FOR EVERY KIND, DERIVED.

Pure functions, kind-neutral (model, agent, engine, library). Nothing here reads the network, writes a file, flips a
switch or approves anything. The capability register (docs/CAPABILITY_CENSUS.json, the ONE register: its `leads`
block holds the discovery records the Owner's search writes) and the model lifecycle store are read by the callers and
passed in.

  derive(lead, ...)        the state, derived at read time from evidence and never stored as a bare word:
                           proposed, lead, screened, held, evaluated, promoted, incumbent, quarantined, superseded,
                           retired. Each fact is three-valued (True / False / None with the reason).
  screen(lead, ...)        deterministic screens over the record: licence (V11's classes, the stricter of code and
                           weights governs), data class, runtime and hardware. Only "permissive" passes; every other
                           class, and "unknown", is HELD for the Owner's use decision, never guessed.
  validate_leads(block)    the discovery record's schema (P15.2): a resolvable gap, no score-like key, recorded_by
                           set only by the script, a model row by slot, keyed tag and digest, never by a name; rows
                           never fall across writes.
  classify_licence(words)  V11's table: an SPDX id (or expression) or the licence's exact words -> a class. Words this
                           table does not hold are "unknown": a class is never guessed from a part of the words.
  model_facts(...)         the three facts the candidate register shows (downloaded, evaluated, configured default),
                           the same derivation candidate_register calls (its output byte-identical).

The model column made append-only (critique F3): the lifecycle store's `events` list (promoted, retired, reinstated)
and `pinned_evaluations` (the evaluation a promotion cites, outside the 50-entry cap) never fall; derive reads them."""
from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

KINDS = ("model", "agent", "engine", "library")
STATES = ("proposed", "lead", "screened", "held", "evaluated", "promoted", "incumbent", "quarantined", "superseded",
          "retired")
RECORDED_BY = "the Owner's run (scripts/capability_watch.py search)"
NO_SCORE_WORDS = ("score", "scores", "scored", "weight", "weights", "weighted", "total", "totals", "rank", "ranks",
                  "ranking", "ranked", "rating", "ratings", "rated")
#  the schema's own keys whose names hold one of those words and mean something else (the weights' licence and format)
_SCHEMA_KEYS_WITH_WORDS = ("weight_licence_class", "weight_format")
PYTHON_RANGE = ((3, 11), (3, 13))         # >=3.11,<3.13, as pyproject.toml declares
GAP_FORMS = (re.compile(r"^FU-\d+$"), re.compile(r"^OSEL-[A-Za-z0-9_\-]+$"),
             re.compile(r"^[a-z_]+:[^#\s]+(?:#\S+)?$"))
SLOT = re.compile(r"^lead_(?:model|agent|engine|library)_\d+$")
LEAD_ID = re.compile(r"^lead_[a-z0-9_\-]{1,72}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")

#  ── V11's LICENCE CLASS TABLE (P13.22; P15.3 adds commercial_use). One owner: OS-01a's screens and the census's
#  licence census read this table, never a copy. "permissive" is the only class that passes a screen. ─────────────
LICENCE_CLASSES: Dict[str, Dict[str, str]] = {
    "permissive": {"commercial_use": "permitted", "screen": "pass",
                   "said": "permissive: use, change and sale allowed with the notice kept"},
    "weak_copyleft": {"commercial_use": "permitted", "screen": "held",
                      "said": "weak copyleft: changes to the component itself are shared on its terms"},
    "strong_copyleft": {"commercial_use": "permitted", "screen": "held",
                        "said": "strong copyleft (GPL): evaluated only as a separate service, never imported (OS-07)"},
    "network_copyleft": {"commercial_use": "permitted", "screen": "held",
                         "said": "network copyleft (AGPL): evaluated only as a separate service, never imported "
                                 "(OS-07); use waits on the Owner's licence choice at release"},
    "source_available": {"commercial_use": "unknown", "screen": "held",
                         "said": "source-available or open-core: its terms restrict use and are read whole first"},
    "non_commercial": {"commercial_use": "not", "screen": "held",
                       "said": "non-commercial or research-only: not for a business's use"},
    "model_community": {"commercial_use": "unknown", "screen": "held",
                        "said": "a model community licence with a use policy: the Owner reads it whole and decides"},
    "hosted_proprietary": {"commercial_use": "unknown", "screen": "held",
                           "said": "a hosted, proprietary service: terms, a PERMITTED_USE row and the cap first"},
    "unknown": {"commercial_use": "unknown", "screen": "held",
                "said": "unknown: the licence was not read, or its words are not in this table; never guessed"},
}
#  the stricter governs: later in this order is stricter
STRICTNESS = ("permissive", "weak_copyleft", "strong_copyleft", "network_copyleft", "source_available",
              "model_community", "hosted_proprietary", "non_commercial", "unknown")
SPDX: Dict[str, str] = {
    **{k: "permissive" for k in (
        "MIT", "MIT-0", "BSD-2-Clause", "BSD-3-Clause", "BSD-3-Clause-Clear", "0BSD", "ISC", "Apache-2.0",
        "Unlicense", "Zlib", "PSF-2.0", "Python-2.0", "Python-2.0.1", "CC0-1.0", "BlueOak-1.0.0", "BSL-1.0",
        "X11", "HPND", "CC-BY-4.0", "CC-BY-3.0", "OFL-1.1", "WTFPL", "Unicode-DFS-2016", "Unicode-3.0", "NCSA",
        "BSD-1-Clause", "MIT-CMU", "PostgreSQL", "AFL-2.1", "OpenSSL")},
    **{k: "weak_copyleft" for k in (
        "LGPL-2.1", "LGPL-2.1-only", "LGPL-2.1-or-later", "LGPL-3.0", "LGPL-3.0-only", "LGPL-3.0-or-later",
        "MPL-2.0", "EPL-1.0", "EPL-2.0", "CDDL-1.0", "CDDL-1.1", "CC-BY-SA-4.0", "CC-BY-SA-3.0")},
    **{k: "strong_copyleft" for k in (
        "GPL-2.0", "GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0", "GPL-3.0-only", "GPL-3.0-or-later")},
    **{k: "network_copyleft" for k in ("AGPL-3.0", "AGPL-3.0-only", "AGPL-3.0-or-later")},
    **{k: "source_available" for k in ("SSPL-1.0", "BUSL-1.1", "Elastic-2.0", "Commons-Clause")},
    **{k: "non_commercial" for k in ("CC-BY-NC-4.0", "CC-BY-NC-SA-4.0", "CC-BY-NC-ND-4.0", "CC-BY-NC-3.0")},
}
_SPDX_LOWER = {k.lower(): v for k, v in SPDX.items()}     # a registry's lower-case id (the hub's license: tags)
#  exact words (case and spacing ignored) a package's metadata uses for a licence the SPDX table holds. A licence
#  whose words are not here is "unknown": no class is guessed from a part of the words ("BSD-like", "see LICENSE")
WORDS: Dict[str, str] = {
    "mit license": "MIT", "the mit license": "MIT", "mit": "MIT", "bsd license": "unknown-bsd",
    "bsd 3-clause license": "BSD-3-Clause", "bsd-3-clause license": "BSD-3-Clause", "new bsd license": "BSD-3-Clause",
    "3-clause bsd license": "BSD-3-Clause", "bsd 2-clause license": "BSD-2-Clause", "simplified bsd": "BSD-2-Clause",
    "apache license 2.0": "Apache-2.0", "apache software license": "unknown-apache", "apache 2.0": "Apache-2.0",
    "apache license, version 2.0": "Apache-2.0", "apache-2": "Apache-2.0", "apache 2": "Apache-2.0",
    "isc license": "ISC", "isc license (iscl)": "ISC", "mozilla public license 2.0 (mpl 2.0)": "MPL-2.0",
    "python software foundation license": "PSF-2.0", "psf": "PSF-2.0", "the unlicense": "Unlicense",
    "public domain": "unknown-public-domain",
    "gnu lesser general public license v3 (lgplv3)": "LGPL-3.0", "gnu general public license v3 (gplv3)": "GPL-3.0",
    "gnu affero general public license v3": "AGPL-3.0", "unlicensed": "UNLICENSED",
}
RESEARCH_ONLY_WORDS = ("research only", "research-only", "non-commercial", "noncommercial", "not for commercial use")
MODEL_COMMUNITY_WORDS = ("community license", "community licence", "acceptable use policy", "use policy")


def classify_licence(words: Any) -> Dict[str, str]:
    """{class, commercial_use, basis} for a licence as read. An SPDX id or expression the table holds is classed by
    the table ("A AND B": the stricter; "A OR B": the less strict, the licensee's choice, only when every
    alternative is in the table); the exact words of WORDS map to an SPDX id first. Words the table does not hold,
    an empty value, "UNKNOWN", "UNLICENSED" (a private package: no licence granted) and "see LICENSE" are unknown."""
    raw = "" if words is None else str(words).strip()
    if not raw or raw.lower() in ("unknown", "none", "null", "n/a", "not read"):
        return _cls("unknown", "no licence was read")
    if raw.upper() == "UNLICENSED":
        return _cls("unknown", "UNLICENSED: no licence is granted (a private package's own word)")
    phrase = re.sub(r"\s+", " ", raw.lower()).strip()
    for w in RESEARCH_ONLY_WORDS:
        if w in phrase:
            return _cls("non_commercial", f"its words say {w!r}")
    if any(w in phrase for w in MODEL_COMMUNITY_WORDS):
        return _cls("model_community", "its words name a community licence or a use policy")
    mapped = WORDS.get(phrase)
    if mapped is not None:
        if mapped.startswith("unknown") or mapped == "UNLICENSED":
            return _cls("unknown", f"the words {raw[:60]!r} do not name one licence")
        raw = mapped
    expr = raw.strip("() ")
    for op, pick in ((" AND ", max), (" OR ", min)):
        if op in expr:
            parts = [p.strip("() ") for p in expr.split(op)]
            classes = [SPDX.get(p) or _SPDX_LOWER.get(p.lower()) for p in parts]
            if any(c is None for c in classes):
                return _cls("unknown", f"the expression {raw[:80]!r} names a licence this table does not hold")
            cls = pick(classes, key=STRICTNESS.index)
            return _cls(cls, f"the expression {raw[:80]!r}: {'the stricter' if pick is max else 'the less strict'}")
    cls = SPDX.get(expr) or _SPDX_LOWER.get(expr.lower())
    if cls is None:
        return _cls("unknown", f"the words {raw[:60]!r} are not in V11's table; no class is guessed")
    return _cls(cls, f"SPDX {expr}")


def _cls(cls: str, basis: str) -> Dict[str, str]:
    return {"class": cls, "commercial_use": LICENCE_CLASSES[cls]["commercial_use"], "basis": basis}


def stricter(*classes: Optional[str]) -> str:
    """The stricter of the classes given; a missing or unlisted class is unknown."""
    cs = [c if c in LICENCE_CLASSES else "unknown" for c in classes if c is not None] or ["unknown"]
    return max(cs, key=STRICTNESS.index)


# ── the Owner's step: refused anywhere but the Owner's own machine, by the Owner ─────────────────────────────────
#  O03's agent-session markers (W2903's grant reads the same list): a variable an agent session sets in its shell
AGENT_MARKERS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED",
                 "AIDER_SESSION", "OPENHANDS_SESSION", "GEMINI_CLI", "CURSOR_AGENT", "WS_AGENT_SESSION")
RELEASE_ROLE = ("WS_MACHINE_ROLE", "release")


def owner_step_refused(online: bool, *, needs_online: bool = True, env: Optional[Dict[str, str]] = None
                       ) -> Optional[str]:
    """Why an Owner's step (the search, the watch, the pip record, an acceptance) is refused here, or None: in CI
    (CI set), on the release machine (WS_MACHINE_ROLE=release), inside an agent session (one of AGENT_MARKERS set),
    and, for a step that asks a host anything, without --online."""
    import os
    e = os.environ if env is None else env
    if str(e.get("CI") or "").strip():
        return "refused: CI is set; this is the Owner's step on the Owner's machine"
    if str(e.get(RELEASE_ROLE[0]) or "").strip().lower() == RELEASE_ROLE[1]:
        return "refused: this is the release machine; this is the Owner's step on the Owner's machine"
    hit = [m for m in AGENT_MARKERS if str(e.get(m) or "").strip()]
    if hit:
        return f"refused: an agent session ({hit[0]} is set); this is the Owner's step, run by the Owner"
    if needs_online and not online:
        return "refused: without --online nothing is asked of any host"
    return None


# ── the screens (P15.3) ───────────────────────────────────────────────────────────────────────────────────────────
PICKLE_FORMATS = ("bin", "pt", "pth", "pkl", "pickle", "ckpt")
SAFE_FORMATS = ("safetensors", "gguf", "onnx", "none", "not a model")


def _python_ok(spec: Any) -> Optional[bool]:
    """Whether a package's python requirement admits the platform's range (>=3.11,<3.13); None when not stated."""
    s = str(spec or "").replace(" ", "")
    if not s or s in ("*", "any"):
        return None
    lo, hi = PYTHON_RANGE
    for minor in range(lo[1], hi[1]):
        v = (3, minor)
        if all(_cmp(v, part) for part in s.split(",") if part):
            return True
    return False


def _cmp(v: Tuple[int, int], part: str) -> bool:
    m = re.match(r"^(>=|<=|>|<|==|!=|~=)?(\d+)(?:\.(\d+))?", part)
    if not m:
        return True
    op, b = m.group(1) or "==", (int(m.group(2)), int(m.group(3) or 0))
    return {">=": v >= b, "<=": v <= b, ">": v > b, "<": v < b, "==": v[:2] == b, "!=": v != b,
            "~=": v >= b}[op]


def screen(lead: Dict[str, Any], *, tier: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """{passed, held: [reasons], refused: [reasons], licence_class, separate_service_only, hardware}. Arithmetic over
    the record: nothing is read from outside it but the measured tier passed in."""
    held: List[str] = []
    refused: List[str] = []
    code = lead.get("code_licence_class")
    weight = lead.get("weight_licence_class") if lead.get("kind") == "model" else None
    if code not in LICENCE_CLASSES:
        code = "unknown"
    cls = stricter(code, weight) if lead.get("kind") == "model" else code
    if LICENCE_CLASSES[cls]["screen"] != "pass":
        held.append(f"licence class {cls}: held for the Owner's use decision ({LICENCE_CLASSES[cls]['said']})")
    sep = cls in ("strong_copyleft", "network_copyleft")
    req = lead.get("requires") if isinstance(lead.get("requires"), dict) else {}
    if req.get("shell") is True:
        held.append("needs a shell: evaluable only inside the shell sandbox (OS-03a)")
    if req.get("docker") is True:
        refused.append("needs the Docker socket: refused")
    fmt = str(req.get("weight_format") or "").lower().lstrip(".")
    if fmt in PICKLE_FORMATS:
        refused.append(f"weights in a pickle format ({fmt}): refused (safetensors or GGUF only)")
    elif lead.get("kind") == "model" and fmt not in SAFE_FORMATS:
        held.append(f"weight format {fmt or 'not read'}: held until it is read as safetensors or GGUF")
    if req.get("remote_code") is True:
        refused.append("needs remote code to load (trust_remote_code): refused")
    if req.get("gpu") in (True, "required"):
        held.append("needs a GPU to run: held (MQ40)")
    if req.get("first_use_download") is True:
        held.append("downloads on first use: held until the Owner pre-fetches")
    if req.get("network") is True:
        held.append("sends data outward when it runs: held for the Owner's PERMITTED_USE decision (data class)")
    py = _python_ok(req.get("python"))
    if py is False:
        refused.append(f"python {req.get('python')} is outside >=3.11,<3.13: not installable")
    hw = "not measured: no tier was passed"
    if isinstance(tier, dict) and isinstance(tier.get("ram_mb"), (int, float)):
        need = req.get("ram_mb")
        if isinstance(need, (int, float)) and need > tier["ram_mb"]:
            hw = f"NOT_RUNNABLE: needs {need} MB of memory, the measured tier has {tier['ram_mb']} MB"
            held.append(hw)
        elif isinstance(need, (int, float)):
            hw = f"RUNNABLE: needs {need} MB of memory, the measured tier has {tier['ram_mb']} MB"
        else:
            hw = "not known: the record states no memory need"
    return {"passed": not held and not refused, "held": held, "refused": refused, "licence_class": cls,
            "commercial_use": LICENCE_CLASSES[cls]["commercial_use"], "separate_service_only": sep,
            "hardware": hw}


# ── the discovery record (P15.2) ──────────────────────────────────────────────────────────────────────────────────
ROW_KEYS = {"lead_id": str, "kind": str, "function": str, "gap_ref": str, "upstream": str, "publisher": str,
            "licence_as_read": dict, "code_licence_class": str, "weight_licence_class": str, "release": dict,
            "advisories": list, "requires": dict, "disposition": str, "note": str, "recorded_by": str,
            "recorded_on": str, "decisions": list, "slot": str, "model_tag": str, "revision_digest": str,
            "file_sha256": str}
REQUIRED = ("lead_id", "kind", "function", "gap_ref", "upstream", "licence_as_read", "code_licence_class",
            "release", "advisories", "requires", "disposition", "recorded_by", "recorded_on", "decisions")
MODEL_REQUIRED = ("slot", "model_tag", "revision_digest", "weight_licence_class", "file_sha256")
MODEL_FORBIDDEN = ("name", "repo", "repo_id", "tag", "runtime_tag", "model", "model_id", "hub_id")
LICENCE_KEYS = ("words", "quote", "url", "read_on")
DISPOSITIONS = ("lead", "proposed", "withdrawn by the Owner", "kept for later")


def score_like(key: str) -> bool:
    if key in _SCHEMA_KEYS_WITH_WORDS:
        return False
    return any(tok in NO_SCORE_WORDS for tok in re.split(r"[_\-\s.]+", str(key).lower()))


def _walk_keys(obj: Any, path: str = "") -> Iterable[Tuple[str, str]]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield f"{path}.{k}" if path else str(k), str(k)
            yield from _walk_keys(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk_keys(v, f"{path}[{i}]")


def validate_row(row: Any, *, gap_ids: Optional[Iterable[str]] = None, today: Optional[str] = None) -> List[str]:
    """Every problem with one lead row, as sentences ([] when it is well formed)."""
    from agentic_core.model_tag import MODEL_ID, well_formed_tag
    if not isinstance(row, dict):
        return ["a lead row is not an object"]
    lid = str(row.get("lead_id") or "?")
    out: List[str] = []
    for full, k in _walk_keys(row):
        if score_like(k):
            out.append(f"{lid}: the key {full!r} is refused: no score, weight, total, rank or rating is kept")
    for k in row:
        if k not in ROW_KEYS and not score_like(k):
            out.append(f"{lid}: the key {k!r} is not in the record's schema")
    for k in REQUIRED:
        if k not in row:
            out.append(f"{lid}: {k} is missing")
    for k, t in ROW_KEYS.items():
        if k in row and not isinstance(row[k], t):
            out.append(f"{lid}: {k} is not a {t.__name__}")
    if not LEAD_ID.match(lid):
        out.append(f"{lid}: a lead id is lead_ and lower-case letters, digits, '-' or '_'")
    if row.get("kind") not in KINDS:
        out.append(f"{lid}: the kind {row.get('kind')!r} is not one of {', '.join(KINDS)}")
    if row.get("recorded_by") != RECORDED_BY:
        out.append(f"{lid}: recorded_by is set only by the script ({RECORDED_BY!r}); a hand-typed value is refused")
    gap = str(row.get("gap_ref") or "")
    if not any(f.match(gap) for f in GAP_FORMS):
        out.append(f"{lid}: the gap_ref {gap!r} is not a FOLLOWUPS id, an OSEL scenario id or a census id")
    elif gap_ids is not None and gap not in set(gap_ids):
        out.append(f"{lid}: the gap_ref {gap} does not resolve (no such row, scenario or census id): a lead exists "
                   "only with a named gap")
    if row.get("code_licence_class") not in LICENCE_CLASSES:
        out.append(f"{lid}: code_licence_class {row.get('code_licence_class')!r} is not a class of V11's table")
    lic = row.get("licence_as_read") if isinstance(row.get("licence_as_read"), dict) else {}
    if set(lic) - set(LICENCE_KEYS):
        out.append(f"{lid}: licence_as_read holds keys beyond {', '.join(LICENCE_KEYS)}")
    if len(str(lic.get("quote") or "")) > 200:
        out.append(f"{lid}: the licence quote is longer than 200 characters")
    if row.get("disposition") not in DISPOSITIONS:
        out.append(f"{lid}: the disposition {row.get('disposition')!r} is not one of {', '.join(DISPOSITIONS)}")
    on = str(row.get("recorded_on") or "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", on):
        out.append(f"{lid}: recorded_on is not a date")
    elif on > (today or _dt.date.today().isoformat()):
        out.append(f"{lid}: recorded_on {on} is in the future")
    if row.get("kind") == "model":
        for k in MODEL_REQUIRED:
            if k not in row:
                out.append(f"{lid}: a model row carries {k}")
        for k in MODEL_FORBIDDEN:
            if k in row:
                out.append(f"{lid}: a model row never carries {k!r}: the plain id goes to the untracked sidecar")
        if row.get("upstream") != row.get("slot") or row.get("lead_id") != row.get("slot"):
            out.append(f"{lid}: a model row's lead_id and upstream are its slot, never the model's id")
        if "slot" in row and not SLOT.match(str(row.get("slot"))):
            out.append(f"{lid}: the slot {row.get('slot')!r} is not lead_model_<n>")
        if "model_tag" in row and not well_formed_tag(row.get("model_tag")):
            out.append(f"{lid}: the model_tag is not a keyed tag (64 hex)")
        if row.get("weight_licence_class", "unknown") not in LICENCE_CLASSES:
            out.append(f"{lid}: weight_licence_class is not a class of V11's table")
    import json as _json
    found = MODEL_ID.findall(_json.dumps(row, ensure_ascii=False))
    if found:
        out.append(f"{lid}: {len(found)} string(s) with a model id's shape: a model is named by its slot and tag")
    return out


def validate_leads(block: Any, *, gap_ids: Optional[Iterable[str]] = None, previous: Any = None,
                   today: Optional[str] = None) -> List[str]:
    """The leads block of the register: {first_count, rows}. Rows never fall: below the first count or below the
    previous write's count is refused, and a lead id is never written twice."""
    if not isinstance(block, dict) or not isinstance(block.get("rows"), list):
        return ["the leads block is not {first_count, rows}"]
    gaps = set(gap_ids) if gap_ids is not None else None
    out: List[str] = []
    ids: List[str] = []
    for r in block["rows"]:
        out += validate_row(r, gap_ids=gaps, today=today)
        ids.append(str(r.get("lead_id")) if isinstance(r, dict) else "?")
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        out.append(f"a lead id is written twice: {', '.join(dup)}")
    first = block.get("first_count")
    if not isinstance(first, int) or first < 0:
        out.append("first_count is not a count")
    elif len(block["rows"]) < first:
        out.append(f"the register holds {len(block['rows'])} lead row(s), fewer than its first count {first}: "
                   "a row was removed, and no transition removes a row")
    if isinstance(previous, dict) and isinstance(previous.get("rows"), list):
        before = {str(r.get("lead_id")) for r in previous["rows"] if isinstance(r, dict)}
        gone = sorted(before - set(ids))
        if gone:
            out.append(f"lead row(s) removed since the previous write: {', '.join(gone)}")
    return out


def count_guard(before: Dict[str, Any], after: Dict[str, Any], keys: Iterable[str]) -> List[str]:
    """Rows never fall across a write: each list named in `keys` holds at least what it held, as a prefix."""
    out = []
    for k in keys:
        b, a = before.get(k) or [], after.get(k) or []
        if len(a) < len(b) or a[:len(b)] != b:
            out.append(f"{k}: {len(b)} entr(ies) before the write and {len(a)} after, or an earlier entry changed: "
                       "nothing appended is ever removed or rewritten")
    return out


# ── the derivation (P15.1) ────────────────────────────────────────────────────────────────────────────────────────
PERSON = "person"
NOT_A_PERSON = ("marker", "loop", "loop_principal", "biobus", "auto", "scheduler", "watch", "ai", "machine")


def _by_person(d: Dict[str, Any]) -> bool:
    return d.get("decided_by_kind") == PERSON and str(d.get("decided_by") or "").strip() != ""


def decided_by_a_person(d: Any) -> bool:
    """W3305 (AP-06, merged round G19) - the one test of "a person decided" that the counterparty trust lifecycle calls
    (agentic_core/interop/peers.py): decided_by_kind "person", named, and the name none of NOT_A_PERSON's."""
    return (isinstance(d, dict) and _by_person(d)
            and str(d.get("decided_by") or "").strip().lower() not in NOT_A_PERSON)


#  W3305 (AP-06, P17.6; merged round G19) - a protocol peer's states read onto this lifecycle (the design's mapping):
#  discovered and assessed are a lead with its record and screens; approved is a person's decision (promoted, here
#  protocol.peer_approve); operational is computed, as incumbent is (approved AND present); degraded and suspended are
#  quarantined (back only by a person); revoked is retired (nothing deleted)
PEER_LIFECYCLE = {"discovered": "lead", "assessed": "screened", "approved": "promoted", "operational": "incumbent",
                  "degraded": "quarantined", "suspended": "quarantined", "revoked": "retired"}


def derive(lead: Dict[str, Any], *, present: Optional[bool] = None, present_basis: str = "",
           evaluations: Optional[List[Dict[str, Any]]] = None, decisions: Optional[List[Dict[str, Any]]] = None,
           watch_rows: Optional[List[Dict[str, Any]]] = None, tier: Optional[Dict[str, Any]] = None,
           adopted: Optional[str] = None) -> Dict[str, Any]:
    """{state, basis, facts}. Each fact is {value: True|False|None, basis}. Precedence: retired, superseded,
    quarantined, incumbent, promoted, evaluated, screened/held, lead, proposed.
    - present is read by the caller (the runtime's list for models, the lock for libraries, registration for
      engines); registration alone never makes an incumbent: promoted AND present does.
    - adopted: for a row with no lead record (a declared dependency adopted before P15's process, by a lock change
      that was reviewed), the basis that makes it the incumbent; a lead never takes it.
    - decisions count only when a person decided (decided_by_kind "person", named); a marker, loop principal,
      biobus, scheduler, watch or AI is never a decision."""
    lid = str(lead.get("lead_id") or lead.get("id") or "")
    decisions = [d for d in (decisions or []) if isinstance(d, dict) and d.get("lead_id") == lid]
    evaluations = [e for e in (evaluations or []) if isinstance(e, dict) and e.get("lead_id") == lid]
    facts: Dict[str, Dict[str, Any]] = {}

    def fact(name: str, value: Optional[bool], basis: str) -> None:
        facts[name] = {"value": value, "basis": basis}

    if lead.get("disposition") == "proposed" or (lead.get("recorded_by") not in (RECORDED_BY, None)
                                                  and adopted is None):
        fact("proposed", True, "a proposal row (an AI role's or a person's), with its gap: never a decision")
        return {"state": "proposed", "basis": facts["proposed"]["basis"], "facts": facts}
    is_lead = adopted is None
    sc = screen(lead, tier=tier) if is_lead else None
    if sc is not None:
        fact("screened", sc["passed"], "every screen passes" if sc["passed"]
             else "; ".join(sc["refused"] + sc["held"]))
    persons = [d for d in decisions if _by_person(d)]
    ignored = [d for d in decisions if not _by_person(d)]
    ordered = sorted(persons, key=lambda d: str(d.get("at") or ""))
    last_retire = next((d for d in reversed(ordered) if d.get("kind") in ("retire", "reinstate")), None)
    retired = bool(last_retire and last_retire.get("kind") == "retire")
    fact("retired", retired, (f"a person's retire at {last_retire.get('at')}" if retired else
                              ("reinstated by a person at " + str(last_retire.get("at"))) if last_retire
                              else "no person's retire is recorded"))
    promote = next((d for d in reversed(ordered) if d.get("kind") == "promote"), None)
    if promote and evaluations:
        cited = set(promote.get("evidence_digests") or [])
        held_digests = {str(e.get("digest")) for e in evaluations}
        if cited and not cited <= held_digests:
            promote = None
            fact("promoted", False, "a promotion cites evidence digests no held evaluation has: refused")
    if "promoted" not in facts:
        fact("promoted", bool(promote) or (adopted is not None),
             (f"a person's capability.promote at {promote.get('at')}" if promote else
              f"adopted before P15's process: {adopted}" if adopted else
              "no person's promotion is recorded" + (f" ({len(ignored)} decision(s) not by a person ignored)"
                                                       if ignored else "")))
    sup = next((d for d in reversed(ordered) if d.get("kind") == "supersede"), None)
    fact("superseded", bool(sup), f"another lead promoted for the function at {sup.get('at')}" if sup
         else "no later promotion for the function is recorded")
    ev_ok = [e for e in evaluations if e.get("calibrated") is True and e.get("incumbent_ref")
             and e.get("set_version") and e.get("incumbent_set_version") == e.get("set_version")]
    fact("evaluated", bool(ev_ok) if evaluations else False,
         (f"{len(ev_ok)} calibrated run(s) of the lead and its incumbent on one set version" if ev_ok else
          "no calibrated run of both arms on one set version" if evaluations else "no evaluation names it"))
    fact("present", present, present_basis or ("not read" if present is None else ""))
    open_rows = [w for w in (watch_rows or []) if isinstance(w, dict) and w.get("lead_id") == lid
                 and w.get("status") == "open"]
    fact("quarantined", bool(open_rows), f"{len(open_rows)} open watch row(s) name it" if open_rows
         else "no open watch row names it")
    promoted = facts["promoted"]["value"] is True
    if retired:
        state = "retired"
    elif sup and promoted:
        state = "superseded"
    elif promoted and present is True and open_rows:
        state = "quarantined"
    elif promoted and present is True:
        state = "incumbent"
    elif promoted:
        state = "promoted"
    elif facts["evaluated"]["value"]:
        state = "evaluated"
    elif sc is not None and sc["passed"]:
        state = "screened"
    elif sc is not None:
        state = "held"
    else:
        state = "lead"
    return {"state": state, "basis": facts.get(state, facts.get("promoted", {})).get("basis", ""),
            "facts": facts, **({"screen": sc} if sc is not None else {})}


def decisions_from_events(events: Iterable[Dict[str, Any]], lead_id: str, model: str) -> List[Dict[str, Any]]:
    """The model column's events (promoted, retired, reinstated, written by the administrator's routes) as decisions
    for derive: a person decided each (the routes are the administrator's, never a loop's)."""
    kinds = {"promoted": "promote", "retired": "retire", "reinstated": "reinstate"}
    return [{"lead_id": lead_id, "kind": kinds[e["event"]], "at": e.get("at"), "decided_by_kind": PERSON,
             "decided_by": "the administrator's route", "evidence_digests": [e["evaluation_digest"]]
             if e.get("evaluation_digest") else []}
            for e in events or [] if isinstance(e, dict) and e.get("model") == model and e.get("event") in kinds]


# ── the candidate register's three facts (the same derivation candidate_register calls) ─────────────────────────
def model_facts(*, forms: set, tag: Any, read: bool, present_names: set, read_at: Any, read_basis: Any,
                named_e: List[Dict[str, Any]], named_b: List[Dict[str, Any]], incomplete: Optional[str],
                capped: bool, cap: int, cfg_forms: set, configured: Any) -> Dict[str, Tuple[Optional[bool], str]]:
    """downloaded, evaluated and configured_default, each (True|False|None, why), in candidate_register's words."""
    if not forms:
        dl = (None, "NOT CHECKED: no runtime tag is recorded for this lead, so the runtime's list cannot be matched "
                    "against it")
    elif not read:
        dl = (None, f"NOT CHECKED: {read_basis or 'the local runtime was not read'}")
    elif forms & present_names:
        dl = (True, f"{tag} is in the local runtime's list read at {read_at}")
    else:
        dl = (False, f"{tag} is not in the local runtime's list read at {read_at}")
    if not forms:
        ev = (None, "NOT CHECKED: an evaluation names a runtime model, and no runtime tag is recorded for this lead")
    else:
        served = (sum(1 for e in named_e if e.get("can_serve") is True)
                  + sum(1 for b in named_b if b.get("served_target") is True))
        if served:
            ev = (True, f"{len(named_e)} evaluation(s) and {len(named_b)} baseline run(s) name it, and it served in "
                        f"{served} of them")
        elif incomplete:
            ev = (None, f"NOT KNOWN: a store of evaluations or baselines could not be read whole "
                        f"({str(incomplete)[:160]}), so a record of it may be missing")
        elif capped:
            ev = (None, f"NOT KNOWN: no record held shows it serving, and the evaluations held reach the cap of "
                        f"{cap}, so an older one may have been dropped")
        elif named_e or named_b:
            ev = (False, f"{len(named_e) + len(named_b)} record(s) name it and in none of them did it serve, so "
                         f"nothing about it was established")
        else:
            ev = (False, "no evaluation or baseline run recorded here names it")
    if not forms:
        cd = (None, "NOT CHECKED: no runtime tag is recorded for this lead, so it cannot be matched against the "
                    "configured default model name")
    elif not cfg_forms:
        cd = (None, "NOT CHECKED: no configured default model name was read")
    elif forms & cfg_forms:
        cd = (True, f"{tag} is the configured default model name ({configured}), read at this call. Configured is "
                    f"not serving: GET /api/v1/native-ai/lifecycle says what serves")
    else:
        cd = (False, f"the configured default model name is {configured}, not {tag}")
    return {"downloaded": dl, "evaluated": ev, "configured_default": cd}


# ── W3005 (OS-02a, P15.8; merged round G20): EVALUATION AGAINST THE INCUMBENT, EVERY KIND ─────────────────────────────
#  An evaluation is EVIDENCE ONLY: it compares a lead's arm with its incumbent's arm through P12.5's comparison
#  (agentic_core/lab/record.py compare: the non-dominated set, "keep the incumbent", "not assessed"; no weighted total)
#  and records the result. It promotes, approves and swaps nothing. Its data is the lab's synthetic, held-out set
#  (the environment set, an experiment's synthetic seeds or an engine's declared case set), inside the lab: never a
#  customer's or a person's record. A lead is `evaluated` only with calibrated set runs of BOTH arms on the SAME set
#  version (P12.6 clause 4); a run on another version does not count. An engine's arm is a recorded fabric run with its
#  assumptions, units, boundary conditions, solver and limits; a text-only "result" (a model's description of a
#  simulation) is refused as evidence. A lead whose requires.shell is true is refused BEFORE any run: it is evaluated
#  only inside the shell sandbox (OS-03a), never here.
ENGINE_RUN_FIELDS = ("assumptions", "units", "boundary_conditions", "solver", "limits")
EVALUATIONS_STORE = "capability_evaluations.json"
DECISIONS_STORE = "capability_decisions.json"
PROPOSALS_STORE = "capability_proposals.json"      # W3007 (OS-02b, P15.11): the organisation chain's proposal rows
TEXT_ONLY_KEYS = ("description", "narrative", "text", "summary", "said", "output")


class Refused(ValueError):
    """Nothing was evaluated, recorded or decided."""


def _jdigest(value: Any) -> str:
    """sha256 of RFC 8785 JSON, numbers written as ECMAScript writes them (W2111's canonical form, ops/approvals.py):
    the digest of an evaluation, its arms and a decision's arguments, the same form the approval binds."""
    from agentic_core.ops.approvals import digest
    return digest(value)


def refuse_before_run(lead: Dict[str, Any]) -> Optional[str]:
    """Why a lead is never run here (W3005: a shell-requiring agent), or None."""
    req = lead.get("requires") if isinstance(lead.get("requires"), dict) else {}
    if req.get("shell") is True:
        return ("refused before any run: the lead needs a shell, so it is evaluated only inside the shell sandbox "
                "(OS-03a), never by the lab here")
    return None


def _scored(value: Any) -> List[str]:
    from agentic_core.lab.record import scored_keys
    return scored_keys(value)


def _arm_check(kind: str, who: str, arm: Any) -> Dict[str, Any]:
    if not isinstance(arm, dict) or not str(arm.get("run_id") or "").strip():
        raise Refused(f"{who}'s arm is not a kept run (no run_id): a description is not a run")
    if kind == "engine":
        missing = [f for f in ENGINE_RUN_FIELDS if not arm.get(f)]
        if arm.get("fabric_run") is not True or missing:
            raise Refused(f"{who}'s arm is not a recorded fabric run with its "
                          f"{', '.join(missing) or 'fabric record'}: a model's or an LLM's description of a "
                          "simulation is not a run")
    if not isinstance(arm.get("measures"), dict):
        texty = [k for k in TEXT_ONLY_KEYS if k in arm]
        raise Refused(f"{who}'s arm carries no measures"
                      + (f", only {', '.join(texty)}: a text-only result is not a run" if texty else ""))
    return arm


def evaluate(lead: Dict[str, Any], lead_arm: Dict[str, Any], incumbent_arm: Dict[str, Any], *,
             incumbent_ref: str, criteria: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The evaluation record of a lead against its incumbent, or Refused. Each arm: {run_id, set_version, calibrated,
    measures {criterion: number}, data} (an engine's adds ENGINE_RUN_FIELDS and fabric_run). Runs nothing."""
    from agentic_core.lab import record
    lid = str(lead.get("lead_id") or lead.get("slot") or "")
    if not LEAD_ID.match(lid):
        raise Refused(f"the lead {lid[:40]!r} is not a lead id (lead_...)")
    why = refuse_before_run(lead)
    if why:
        raise Refused(why)
    kind = str(lead.get("kind") or "")
    if kind not in KINDS:
        raise Refused(f"the kind {kind!r} is not one of {', '.join(KINDS)}")
    bad = _scored({"lead": lead_arm, "incumbent": incumbent_arm, "criteria": criteria or {}})
    if bad:
        raise Refused(f"the evaluation holds {', '.join(bad[:4])}: no weighted total, score or rank is computed, "
                      "stored or shown (P15.8)")
    la, ia = _arm_check(kind, "the lead", lead_arm), _arm_check(kind, "the incumbent", incumbent_arm)
    for who, a in (("the lead", la), ("the incumbent", ia)):
        if a.get("data") != "synthetic":
            raise Refused(f"{who}'s run is not on synthetic, held-out data: a customer's or a person's data is never "
                          "used to compare")
        if a.get("calibrated") is not True:
            raise Refused(f"{who}'s run {a['run_id']} was not on a calibrated set (P12.6 clause 4)")
    if la.get("set_version") is None or la.get("set_version") != ia.get("set_version"):
        raise Refused(f"the two runs are on different set versions ({la.get('set_version')} and "
                      f"{ia.get('set_version')}): a run on another set version does not count")
    crit = criteria or {"hard": [], "objectives": [{"name": "passing_fraction", "direction": "maximise",
                                                    "units": "fraction of cases passed"}]}
    cmp_ = record.compare({"id": f"eval:{lid}", "lead_id": lid, "incumbent_ref": incumbent_ref, "criteria": crit},
                          {"baseline": {"measures": ia["measures"]}, "candidate_1": {"measures": la["measures"]}})
    ev = {"lead_id": lid, "kind": kind, "incumbent_ref": incumbent_ref,
          "set_version": la["set_version"], "incumbent_set_version": ia["set_version"], "calibrated": True,
          "lead_run": la["run_id"], "incumbent_run": ia["run_id"],
          "evidence_digests": [_jdigest(la), _jdigest(ia)],
          "data": "synthetic",          # review 1 (G29): both arms checked above; the training-data gate reads it
          "verdict": cmp_["verdict"], "non_dominated": cmp_["non_dominated"],
          "said": "evidence only: an evaluation promotes nothing; a person decides"}
    ev["digest"] = _jdigest(ev)
    return ev


def _store(name: str):
    from agentic_core.config import data_path
    if name == EVALUATIONS_STORE:
        return data_path("capability_evaluations.json")
    if name == DECISIONS_STORE:
        return data_path("capability_decisions.json")
    if name == PROPOSALS_STORE:
        return data_path("capability_proposals.json")
    raise Refused(f"{name!r} is not one of this module's three stores")


def _read_list(name: str) -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    got = read_json_strict(_store(name), [], expect=list)
    return [x for x in got if isinstance(x, dict)]


def _append(name: str, row: Dict[str, Any]) -> Dict[str, Any]:
    """Append one row under the store's lock; the rows on disk are a prefix of what is written (count_guard)."""
    from agentic_core.config import atomic_write_json, store_lock
    p = _store(name)
    with store_lock(p):
        before = _read_list(name)
        after = before + [row]
        fell = count_guard({"rows": before}, {"rows": after}, ("rows",))
        if fell:
            raise Refused("; ".join(fell))
        atomic_write_json(p, after)
    return row


def record_evaluation(ev: Dict[str, Any]) -> Dict[str, Any]:
    """Keep an evaluation (append-only). Its digest is checked: a record changed after it was made is refused.
    W3020 (OS-08a, P15.19; merged round G29): an evaluation is a USE of data to evaluate a model, so it passes the
    training-data gate (agentic_core/training_gate.py: both arms' runs synthetic) and is recorded in the one lineage
    record type before it is kept; a refusal there keeps nothing."""
    body = {k: v for k, v in ev.items() if k != "digest"}
    if ev.get("digest") != _jdigest(body):
        raise Refused("the evaluation's digest is not its own: it was changed after it was made")
    from agentic_core import training_gate as _tg
    try:
        _tg.record_evaluation_use(ev)
    except _tg.Refused as r:
        raise Refused(str(r)) from None
    return _append(EVALUATIONS_STORE, dict(ev))


def evaluations(lead_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return [e for e in _read_list(EVALUATIONS_STORE) if lead_id is None or e.get("lead_id") == lead_id]


# ── W3006 (OS-02a, P15.9; merged round G20): PROMOTION BY A PERSON; RETIREMENT NEVER DELETES ─────────────────────────
#  promote() and retire() take a W2111 exact-kind approval and CALL ops/approvals.claim_exact, which accepts only a
#  person's decision (an administrator's verified decision with sign-in on; the Owner's console decision with it off),
#  never auto_approved, auto_approved_immune_defence, a model's marker, the health rule, the biobus or a loop
#  principal; the exact digest of {action_id, targets, args, environment}; single use; at most 24 hours; and, for
#  capability.retire (HIGH), the Board's ratification by another person. The args bind the lead, its evidence digests
#  and, for a model, the build digest: promote refuses unless the evidence digests are the lead's evidence NOW, byte
#  for byte. Nothing here is called by a scheduler, the watch or the lab (a static guard reads them): only the
#  administrator's routes call it, after a person decided. Each decision is APPENDED to data/capability_decisions.json
#  (nothing is ever removed); retire and supersede append, and reinstate exists for every kind.
def _claim(action_id: str, lead_id: str, approval_id: Any, args: Dict[str, Any], executor: Any) -> Dict[str, Any]:
    from agentic_core.ops import approvals as A
    env = A.machine_environment()[0]
    try:
        return A.claim_exact({"action_id": action_id, "targets": [lead_id], "args": args, "approval_id": approval_id,
                              "digest": A.execution_digest(action_id, [lead_id], args, env), "executor": executor})
    except A.Refused as r:
        raise Refused(f"{r.code}: {r.reason}") from None


def _decision(kind: str, lead_id: str, ok: Dict[str, Any], args: Dict[str, Any], approval_id: str) -> Dict[str, Any]:
    import datetime
    ap = ok.get("approver") or {}
    return {"lead_id": lead_id, "kind": kind, "capability_kind": args.get("kind"),
            "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "decided_by_kind": PERSON, "decided_by": ap.get("name"), "decided_by_id": ap.get("user_id"),
            "ratified_by": (ok.get("ratifier") or {}).get("name"), "approval_id": approval_id,
            "evidence_digests": list(args.get("evidence_digests") or []), "build_digest": args.get("build_digest"),
            "args_digest": _jdigest(args)}


def promote(lead_id: str, approval_id: str, *, args: Dict[str, Any], evidence_now: List[str],
            executor: Any) -> Dict[str, Any]:
    """A person's promotion of a lead (capability.promote, MEDIUM), recorded; Refused otherwise (nothing recorded)."""
    if not LEAD_ID.match(str(lead_id or "")):
        raise Refused("a promotion names a lead (lead_...)")
    if not isinstance(args, dict) or args.get("lead_id") != lead_id:
        raise Refused("the approval's arguments name another lead, or none")
    cited = list(args.get("evidence_digests") or [])
    if not cited or not evidence_now or cited != list(evidence_now):
        raise Refused("the evidence digests the approval names are not the lead's evidence now (a digest difference "
                      "is refused): evaluate again and ask a person again")
    if args.get("kind") == "model" and not str(args.get("build_digest") or "").strip():
        raise Refused("a model's promotion names the build digest the person approved")
    ok = _claim("capability.promote", lead_id, approval_id, args, executor)
    return _append(DECISIONS_STORE, _decision("promote", lead_id, ok, args, approval_id))


def retire(lead_id: str, approval_id: str, *, args: Dict[str, Any], executor: Any) -> Dict[str, Any]:
    """A person's retirement of an incumbent (capability.retire, HIGH: the Board ratifies), appended; never a delete."""
    if not LEAD_ID.match(str(lead_id or "")) or not isinstance(args, dict) or args.get("lead_id") != lead_id:
        raise Refused("a retirement names its lead, and the approval's arguments name the same one")
    ok = _claim("capability.retire", lead_id, approval_id, args, executor)
    return _append(DECISIONS_STORE, _decision("retire", lead_id, ok, args, approval_id))


def reinstate(lead_id: str, *, by: str) -> Dict[str, Any]:
    """Reinstate a retired lead (every kind): the administrator's act, appended; the retirement stays on record."""
    import datetime
    if not LEAD_ID.match(str(lead_id or "")) or not str(by or "").strip():
        raise Refused("a reinstatement names its lead and the person who made it")
    return _append(DECISIONS_STORE, {"lead_id": lead_id, "kind": "reinstate",
                                     "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                     "decided_by_kind": PERSON, "decided_by": str(by)[:120]})


def decisions(lead_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return [d for d in _read_list(DECISIONS_STORE) if lead_id is None or d.get("lead_id") == lead_id]


# ── W3007 (OS-02b, P15.11; merged round G29): THE ORGANISATION CHAIN PROPOSES; A PERSON DECIDES ───────────────────────
#  A roadmap item of Sovereign Evolution (an AI role's directive) or a commission may NAME a lead and file a PROPOSAL
#  ROW: state proposed, with its gap and the role that proposed it. A proposal is never a search, a screen passed, an
#  evaluation, a promotion or a retirement: derive() reads a proposal row as "proposed" and nothing else, and no
#  proposal is ever a decision (decisions count only when a person decided, _by_person). The rows are appended to
#  data/capability_proposals.json (store_lock; nothing appended is ever removed); the leads block of the ONE register
#  (docs/CAPABILITY_CENSUS.json) is written only by the Owner's search, and the register, this module, the worker locks
#  and the product's lock files are protected paths, so a commission's change to any of them is CRITICAL (a person
#  decides it).
PROPOSER_ROLES = ("AI CEO", "CTO", "COO", "CFO", "CLO", "CoE", "BTO", "commission", "entity founder", "administrator")
PROPOSAL_KEYS = ("lead_id", "kind", "function", "gap_ref", "proposed_by", "source", "disposition", "at", "said")
#  what a proposal never carries: a state, a screen's result, an evaluation, a decision or a licence class it assumes
PROPOSAL_REFUSED_KEYS = ("state", "screened", "screen", "passed", "evaluated", "evaluation", "promoted", "decision",
                         "decisions", "decided_by", "decided_by_kind", "approval_id", "recorded_by",
                         "code_licence_class", "weight_licence_class", "licence_as_read")


def propose(*, lead_id: str, gap_ref: str, proposed_by: str, kind: str = "model", function: str = "",
            source: Optional[Dict[str, Any]] = None, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Append one proposal row (state proposed) and return it; Refused (nothing written) without a lead id, a gap in
    one of GAP_FORMS, a proposing role, a known kind, or with any key a proposal never carries."""
    lid = str(lead_id or "")
    if not LEAD_ID.match(lid):
        raise Refused(f"a proposal names a lead (lead_...), not {lid[:40]!r}")
    if not any(f.match(str(gap_ref or "")) for f in GAP_FORMS):
        raise Refused("a proposal carries its gap (FU-<n>, OSEL-<id> or <kind>:<ref>): a lead without a gap is refused")
    if str(proposed_by or "") not in PROPOSER_ROLES:
        raise Refused(f"a proposal names the role that proposed it, one of {', '.join(PROPOSER_ROLES)}")
    if kind not in KINDS:
        raise Refused(f"the kind {kind!r} is not one of {', '.join(KINDS)}")
    bad = sorted(set(extra or {}) & set(PROPOSAL_REFUSED_KEYS)) + _scored(extra or {})
    if bad:
        raise Refused(f"a proposal never carries {', '.join(bad[:4])}: it is a proposal, never a screen, an "
                      "evaluation or a decision (a person decides)")
    import datetime
    row = {"lead_id": lid, "kind": kind, "function": str(function or "")[:80], "gap_ref": str(gap_ref),
           "proposed_by": str(proposed_by), "source": dict(source or {}), "disposition": "proposed",
           "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "said": "a proposal: never a search, a screen, an evaluation, a promotion or a retirement; a person decides"}
    return _append(PROPOSALS_STORE, row)


def proposals(lead_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return [p for p in _read_list(PROPOSALS_STORE) if lead_id is None or p.get("lead_id") == lead_id]
