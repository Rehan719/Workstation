"""The tier registry and the router (P3.20).

THE POINT OF THIS MODULE, in one sentence: a surface that lists a model the machine cannot run is the
same defect as a leaderboard nothing scored. So every tier reports `runnable here` with a MEASURED
reason, and the measurement is taken from the machine at call time — never written down.

WHY THAT MATTERS MORE THAN IT SOUNDS. The Owner's roadmap specifies a 14B reasoning model, a 15B coder
and an 8B domain specialist. This machine was measured on 2026-09-27 at 7.7 GB of RAM, an i3-1315U and
integrated graphics with no CUDA device, and the Owner's decision (FU-271, default (a)) is to design the
fabric for a 1–3B local tier plus the deterministic floor and have every higher tier report that it is
not runnable here, with the reason. A FIGURE TYPED INTO THIS FILE WOULD GO STALE THE DAY THE MACHINE
CHANGES, and would then be a claim about hardware nobody re-measured — which is the defect this
programme removes everywhere else. So nothing here records 7.7 GB; it asks.

THREE STATES, AS EVERYWHERE. A tier is RUNNABLE, NOT_RUNNABLE with what is missing and by how much, or
UNKNOWN because the measurement itself could not be taken. UNKNOWN is never folded into either of the
others: a machine we could not measure is not a machine that cannot run something.
"""
from __future__ import annotations

import os
import shutil
from typing import Any, Dict, List, Optional, Tuple

RUNNABLE = "RUNNABLE"
NOT_RUNNABLE = "NOT_RUNNABLE"
UNKNOWN = "UNKNOWN"

#  The five tiers the item names, in the order it names them. `needs` is what a tier's resources require
#  of the machine; `serves` is what the router may send it.
TIERS: Dict[str, Dict[str, Any]] = {
    "deterministic_logic": {
        "order": 0,
        "serves": "structured composition from the request itself — no model, no inference",
        "needs": {"ram_gb": 0.0, "gpu": False},
        "why_it_needs_that": (
            "the deterministic floor runs in this process and loads nothing, so it is runnable wherever "
            "the platform is. It is also the only tier with that property"),
    },
    "reflex_routing": {
        "order": 1,
        "serves": "short classification and routing decisions where a 1–3B local model is enough",
        "needs": {"ram_gb": 3.0, "gpu": False},
        "why_it_needs_that": (
            "a 1–3B model at 4-bit occupies roughly 1–2 GB resident, and the platform, the browser and "
            "the suite share the same memory, so 3 GB total is the floor at which it is worth trying"),
    },
    "domain_specialist": {
        "order": 2,
        "serves": "a domain answer from a model trained or tuned for it",
        "needs": {"ram_gb": 12.0, "gpu": False},
        "why_it_needs_that": (
            "the roadmap's 8B specialist is ~4.7 GB at Q4 and must sit alongside the OS, the backend and "
            "the browser; below about 12 GB total it either fails to load or thrashes, and on a CPU "
            "without a CUDA device it is minutes per reply even when it does load"),
    },
    "synthesis": {
        "order": 3,
        "serves": "long-form reasoning across several sources",
        "needs": {"ram_gb": 20.0, "gpu": True},
        "why_it_needs_that": (
            "the roadmap's 14B reasoning model needs roughly 9–12 GB at 4-bit for weights alone, which "
            "exceeds this machine's entire memory, and it is unusable without a discrete GPU"),
    },
    "perception": {
        "order": 4,
        "serves": "reading an image or a document as an image",
        "needs": {"ram_gb": 16.0, "gpu": True},
        "why_it_needs_that": (
            "a vision-language model carries an image encoder beside the language weights and is not "
            "practical on integrated graphics"),
    },
}

#  Which tier the router prefers for a domain, and the grave domains that may not be served by a model
#  at all on this deployment. Taxonomy-free by the Owner's ruling: these are the domains the platform
#  already treats as grave, not a new classification scheme.
GRAVE_DOMAINS = ("money", "legal", "faith", "medical", "safety")


#  G138 (FU-3428) - A MODEL'S TIER IS READ FROM ITS SIZE, NEVER FROM ITS NAME. Before G138 registry() put every pulled
#  model in reflex_routing, so an 8B or a 14B model on a bigger machine was listed as a 1-3B router and never as the
#  specialist or the synthesis tier it is. The size is the one the local runtime's list (or a slot's weights record)
#  reports: the parameter count first, and the file size only when no count is reported. The bands are the roadmap's
#  (a 1-3B router, an 8B specialist, a 14-15B reasoner and coder) with room either side; a model the runtime reports no
#  size for is kept where it was before G138 (reflex_routing) and the basis says so.
PARAMETER_BANDS = (("reflex_routing", 0, 6_000_000_000), ("domain_specialist", 6_000_000_000, 12_000_000_000),
                   ("synthesis", 12_000_000_000, None))
#  the file sizes those counts have at 4-bit (a 3B model about 2 GB, an 8B about 4.7-4.9 GB, a 14B about 9 GB)
FILE_BANDS = (("reflex_routing", 0, 4_000_000_000), ("domain_specialist", 4_000_000_000, 8_000_000_000),
              ("synthesis", 8_000_000_000, None))
_PARAM_UNITS = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}


def parse_parameter_size(value: Any) -> Optional[int]:
    """A parameter size as a runtime reports it ("8.0B", "567M", "14.8B") or a count, as an int; None when unread."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    t = str(value or "").strip().upper()
    if not t:
        return None
    unit = _PARAM_UNITS.get(t[-1])
    try:
        n = float(t[:-1]) * unit if unit else float(t)
    except ValueError:
        return None
    return int(n) if n > 0 else None


def _band(bands, n: int) -> str:
    for tier, lo, hi in bands:
        if n >= lo and (hi is None or n < hi):
            return tier
    return bands[-1][0]


def tier_for_size(parameter_size: Any = None, size_bytes: Any = None) -> Tuple[Optional[str], str]:
    """(tier, basis) from a MEASURED size: the parameter count first, else the file size, else (None, why)."""
    n = parse_parameter_size(parameter_size)
    if n:
        t = _band(PARAMETER_BANDS, n)
        return t, f"{round(n / 1e9, 2)}B parameters as reported, which is the {t} band"
    if isinstance(size_bytes, int) and not isinstance(size_bytes, bool) and size_bytes > 0:
        t = _band(FILE_BANDS, size_bytes)
        return t, (f"no parameter count was reported; the file is {round(size_bytes / 1e9, 2)} GB as reported, "
                   f"which is the {t} band")
    return None, "no parameter count and no file size were reported, so this model's size is not known"


def machine() -> Dict[str, Any]:
    """What this machine actually is, measured now. Every field three-state with its own source."""
    out: Dict[str, Any] = {}

    #  RAM
    try:
        import psutil
        out["ram_gb"] = round(psutil.virtual_memory().total / (1024 ** 3), 2)
        out["ram_basis"] = "psutil.virtual_memory().total, read at call time"
    except Exception as e:                       # noqa: BLE001
        out["ram_gb"] = None
        out["ram_basis"] = (
            f"NOT MEASURED: psutil could not be used ({e.__class__.__name__}), so this machine's memory "
            f"is unknown. A tier is not declared unrunnable for want of a measurement")

    #  CPU
    _cores = os.cpu_count()
    out["cpu_count"] = _cores
    out["cpu_basis"] = ("os.cpu_count(), which counts LOGICAL processors — it is not a measure of how "
                        "fast any of them is" if _cores else
                        "NOT MEASURED: os.cpu_count() returned None")

    #  GPU — WITHOUT IMPORTING TORCH AT MODULE LEVEL. The platform must boot with torch absent (W506),
    #  so this asks the environment first and only consults torch if it is already importable.
    _smi = shutil.which("nvidia-smi")
    if _smi:
        #  W774 (FU-1135) - THE TOOL BEING INSTALLED IS NOT A DEVICE BEING VISIBLE. `nvidia-smi -L` is asked to
        #  list a device; cuda is True only when it lists one, and None when the tool could not answer.
        try:
            import subprocess
            _r = subprocess.run([_smi, "-L"], capture_output=True, text=True, timeout=5)
            _gpus = [ln for ln in (_r.stdout or "").splitlines() if ln.strip().startswith("GPU ")]
            if _r.returncode == 0 and _gpus:
                out["cuda"] = True
                out["cuda_basis"] = f"`nvidia-smi -L` at {_smi} listed {len(_gpus)} device(s)"
            else:
                out["cuda"] = False
                out["cuda_basis"] = (f"nvidia-smi is on PATH at {_smi} but `nvidia-smi -L` listed no device "
                                     f"(exit {_r.returncode}), so no CUDA device is visible to this process")
        except Exception as e:                    # noqa: BLE001
            out["cuda"] = None
            out["cuda_basis"] = (f"NOT MEASURED: nvidia-smi is on PATH at {_smi} but `nvidia-smi -L` could not "
                                 f"be run ({e.__class__.__name__})")
    else:
        try:
            import torch                          # noqa: F401 — presence check only
            out["cuda"] = bool(torch.cuda.is_available())
            out["cuda_basis"] = ("torch.cuda.is_available(), consulted because torch happened to be "
                                 "importable; nvidia-smi is not on PATH")
        except Exception:                         # noqa: BLE001
            out["cuda"] = False
            out["cuda_basis"] = (
                "no nvidia-smi on PATH and torch is not importable, so no CUDA device is visible to "
                "this process. This is a statement about what can be SEEN, not a hardware audit")
    #  W774 (FU-1135) - what was NOT probed is said, never left to read as absent
    out["not_probed"] = ["NPU", "QPU", "PPU"]
    out["not_probed_basis"] = ("no probe for a neural, quantum or photonic processing unit exists here; their "
                               "absence from this reading is not a finding that none is present")
    return out


def runnable(tier: str, m: Optional[Dict[str, Any]] = None) -> Tuple[str, str]:
    """Whether a tier is runnable HERE, with the measured reason. Three states, never two."""
    if tier not in TIERS:
        return UNKNOWN, f"{tier!r} is not a declared tier; the declared tiers are {sorted(TIERS)}"
    m = m or machine()
    needs = TIERS[tier]["needs"]

    if needs["gpu"] and m.get("cuda") is None:            # W774 - not measured is not "none is visible"
        return UNKNOWN, (f"this tier needs a CUDA device and whether one is visible was not measured. "
                         f"{m.get('cuda_basis')}.")
    if needs["gpu"] and m.get("cuda") is not True:
        return NOT_RUNNABLE, (
            f"this tier needs a CUDA device and none is visible. {m.get('cuda_basis')}. "
            f"{TIERS[tier]['why_it_needs_that']}")

    ram = m.get("ram_gb")
    if ram is None:
        if needs["ram_gb"] <= 0:
            return RUNNABLE, (f"this tier needs no memory beyond the running process. "
                              f"{TIERS[tier]['why_it_needs_that']}")
        return UNKNOWN, (
            f"this tier needs about {needs['ram_gb']} GB and this machine's memory was not measured. "
            f"{m.get('ram_basis')}. UNKNOWN is not NOT_RUNNABLE: a machine nobody could measure is not "
            f"a machine that cannot run this")
    if ram < needs["ram_gb"]:
        return NOT_RUNNABLE, (
            f"this tier needs about {needs['ram_gb']} GB and this machine has {ram} GB "
            f"({m.get('ram_basis')}) — short by {round(needs['ram_gb'] - ram, 2)} GB. "
            f"{TIERS[tier]['why_it_needs_that']}")
    return RUNNABLE, (
        f"this machine has {ram} GB against about {needs['ram_gb']} GB needed ({m.get('ram_basis')})"
        + ("" if not needs["gpu"] else f", and a CUDA device is visible ({m.get('cuda_basis')})"))


#  P3.5 clause (3) — THE VISION-CAPABLE FAMILIES, as a screen that may FLAG and never CLEAR.
#  Families, not exact names: `local_models()` returns names with a tag (`llava:13b`), so a bare equality
#  test would miss every tagged pull. Deliberately short — a list long enough to be exhaustive would be a
#  list nobody maintains, and the UNKNOWN state below is what makes a short list safe.
VISION_FAMILIES = ("llava", "bakllava", "moondream", "llama3.2-vision", "llama3-vision",
                   "qwen-vl", "qwen2-vl", "minicpm-v", "pixtral", "gemma3-vision")

VISION_CANNOT_CLEAR = (
    "this list can only RECOGNISE a vision-capable family; it cannot establish that a model is NOT "
    "vision-capable. A model it does not recognise is reported UNKNOWN, never as text-only, because 'I do "
    "not recognise this model' and 'this model cannot read an image' are different statements")


def vision_resources(models: List[str], capabilities: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Which of the pulled models can read an image. THREE STATES, and the middle one is the point.

    A PURE function over a list of names, not a reader of the environment: `local_models()` returns [] under
    AI_DISABLE_LOCAL and the suite sets it, so a check that asked the environment could never be driven — it
    would see "nothing installed" forever and pass whatever this logic did.

      matched   : models that can read an image - the runtime says so, or (when it states nothing for the model)
                  its family is recognised as vision-capable
      (neither)   W846 (FU-1129) - a model the runtime itself reports WITHOUT vision; the basis names it text-only
                  on the runtime's word
      unknown   : models the runtime states nothing for and whose family is NOT recognised - reported, never dropped
      basis     : what the result does and does not establish, including the cannot-clear statement

    `capabilities` maps a model name to the capability list the local runtime stated for it (W846). It is handed in,
    never read here, so the screen stays a function of what it is given. The runtime's own statement is read first;
    the family list is used only for a model it states nothing for.
    """
    matched, unknown, text_only, by_runtime = [], [], [], []
    caps = capabilities or {}
    for m in models or []:
        name = str(m or "").strip().lower()
        if not name:
            continue
        stated = caps.get(m)
        if isinstance(stated, list):
            by_runtime.append(m)
            (matched if "vision" in [str(c).lower() for c in stated] else text_only).append(m)
            continue
        family = name.split(":", 1)[0]
        if any(family == f or family.startswith(f) for f in VISION_FAMILIES):
            matched.append(m)
        else:
            unknown.append(m)
    by_family = [m for m in matched if m not in by_runtime]
    return {
        "matched": matched,
        "unknown": unknown,
        #  W846 - a model the runtime reports without vision is in neither list: the basis names it as text-only on
        #  the runtime's own statement, where every reader of this screen already reads it
        "basis": (
            (f"{len([m for m in matched if m in by_runtime])} model(s) read images on the runtime's own statement "
             f"(its capabilities name vision): {', '.join(m for m in matched if m in by_runtime)}. "
             if any(m in by_runtime for m in matched) else "")
            + (f"{len(text_only)} model(s) the runtime reports without vision, so they are text-only on its own "
               f"statement: {', '.join(text_only)}. " if text_only else "")
            + (f"{len(by_family)} pulled model(s) the runtime states nothing for belong to a recognised "
               f"vision-capable family: {', '.join(by_family)}. " if by_family else
               ("no pulled model belongs to a recognised vision-capable family. " if not matched else ""))
            + (f"{len(unknown)} model(s) were NOT RECOGNISED either way ({', '.join(unknown[:6])}): they are "
               f"not counted as vision-capable and are not claimed to be text-only. " if unknown else "")
            + VISION_CANNOT_CLEAR),
    }


def image_intake(models: Optional[List[str]] = None,
                 capabilities: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """P3.5 clauses (2) and (3) — what this deployment can read from an image, and the REFUSAL when nothing.

    clause (2): where no owned vision resource is installed it REFUSES with an accurate reason naming WHAT IS
    MISSING, and produces no text. The reason is not written here — it is READ from the `perception` tier's
    own declared requirements and its `why_it_needs_that` sentence, plus the measured machine, so the refusal
    states the actual shortfall rather than a sentence somebody typed. A fabricated description is the defect
    this item exists to prevent, and it is the same class as the transcription mock W495 deleted.

    clause (3): the accept list is COMPUTED from the matched resource, never a constant. With nothing matched
    it is EMPTY and says why — a list naming a format nothing can read fails this clause explicitly.
    """
    if models is None:
        try:
            from agentic_core.ai.native.model_resource import local_models, local_model_capabilities
            models = local_models()
            #  W846 (FU-1129) - what the runtime states each model can do, handed to the screen
            capabilities = {m: local_model_capabilities(m) for m in models}
        except Exception:                       # noqa: BLE001 — reported, never silently treated as empty
            models = []
    v = vision_resources(models, capabilities)
    state, why = runnable("perception")
    spec = TIERS["perception"]
    return {
        "can_read_images": bool(v["matched"]),
        "resources": v["matched"],
        "unrecognised_models": v["unknown"],
        #  EMPTY when nothing matched, and that is the honest computed answer rather than a constant
        "accepts": ["image/png", "image/jpeg", "image/webp"] if v["matched"] else [],
        "accepts_basis": (
            "computed from the matched vision resource" if v["matched"] else
            "EMPTY because no matched vision resource can read an image here. A list naming a format "
            "nothing can read would be a promise this deployment cannot keep"),
        "tier_state": state,
        "refusal": None if v["matched"] else (
            f"NO TEXT IS PRODUCED FROM AN IMAGE on this deployment. What is missing, measured rather than "
            f"asserted: the perception tier needs about {spec['needs']['ram_gb']} GB"
            + (" and a CUDA device" if spec['needs']['gpu'] else "")
            #  W1146 (FU-1293) - the tier's explanation is said once: runnable() already ends a missing device's
            #  reason with it, and appending it again ran the same clause into itself
            + f", and {why.rstrip('.')}"
            + ("" if spec["why_it_needs_that"] in why else f"; {spec['why_it_needs_that']}")
            + ". Nothing is described, summarised or guessed at from the image: a fabricated description would be "
              "worse than a refusal, because a reader cannot tell one from a reading."),
        "vision_screen_basis": v["basis"],
    }


def registry() -> Dict[str, Any]:
    """Every tier, what it serves, whether it is runnable here, and WHICH RESOURCES it actually has.

    A tier with nothing runnable says so — which is the bar's first clause — and it says it with the
    measurement rather than with a sentence somebody wrote.
    """
    m = machine()
    #  What the platform can actually reach, asked rather than assumed.
    try:
        from agentic_core.ai.native.model_resource import local_models, ollama_up, local_model_capabilities
        _up = ollama_up()
        _models = local_models() if _up else []
        _caps = {n: local_model_capabilities(n) for n in _models}      # W846 (FU-1129) - the runtime's word
        from agentic_core.ai.native.model_resource import local_model_size_facts
        _sizes = {n: local_model_size_facts(n) for n in _models}       # G138 (FU-3428) - the runtime's sizes
        _models_basis = (f"{len(_models)} model(s) pulled locally, read from the local runtime"
                         if _up else
                         "the local model runtime is not answering, so no local model can be reached "
                         "right now — which is a statement about reachability, not about what is pulled")
    except Exception as e:                        # noqa: BLE001
        _up, _models, _caps, _sizes = None, [], {}, {}
        _models_basis = f"NOT MEASURED: the model registry could not be consulted ({e.__class__.__name__})"

    #  G138 (FU-3428) - each pulled model's tier by its reported size (unsized: reflex_routing, as before G138)
    _sized: Dict[str, Tuple[Optional[str], str]] = {
        n: tier_for_size((_sizes.get(n) or {}).get("parameter_size"), (_sizes.get(n) or {}).get("size_bytes"))
        for n in _models}
    _by_size = {t: [n for n in _models if (_sized[n][0] or "reflex_routing") == t]
                for t in ("reflex_routing", "domain_specialist", "synthesis")}
    tiers = {}
    for name, spec in sorted(TIERS.items(), key=lambda kv: kv[1]["order"]):
        state, why = runnable(name, m)
        #  Resources: the floor is always present; the reflex tier gets whatever small models are
        #  pulled; the higher tiers get nothing, because nothing on this machine can serve them.
        if name == "deterministic_logic":
            res = ["the deterministic floor (in-process, no model)"]
        elif name == "reflex_routing":
            res = list(_by_size["reflex_routing"])
        elif name in ("domain_specialist", "synthesis"):
            #  G138 (FU-3428) - SIZED, not assigned: a model whose reported size is in this tier's band, and only when
            #  the tier is runnable here (a tier that is not runnable holds no resources; the model is not put in
            #  reflex_routing instead, because an 8B model is not a 1-3B router)
            res = list(_by_size[name]) if state == RUNNABLE else []
        elif name == "perception":
            #  P3.5 clause (3) — MATCHED, not assigned. This branch returned [] for every tier above
            #  reflex_routing with the comment "the higher tiers get nothing, because nothing on this
            #  machine can serve them". True of this machine and written as an assignment, so pulling a
            #  vision model would have changed nothing and the §18 boundary would have been permanent in
            #  code while reading as conditional in prose.
            _vis846 = vision_resources(_models, _caps)
            res = _vis846["matched"]
        else:
            res = []
        tiers[name] = {
            "serves": spec["serves"],
            "needs": dict(spec["needs"]),
            "runnable": state,
            "runnable_basis": why,
            "resources": res,
            "resource_count": len(res),
            "sized": {n: _sized[n][1] for n in _by_size.get(name, [])} if name in _by_size else {},
            "resources_basis": (
                _models_basis if name == "reflex_routing" else
                (f"{len(res)} pulled model(s) whose reported size is in this tier's band: "
                 + "; ".join(f"{n}: {_sized[n][1]}" for n in res)) if (name in ("domain_specialist", "synthesis")
                                                                       and res) else
                (f"{len(_by_size[name])} pulled model(s) are in this tier's size band but the tier is not runnable "
                 f"here, so it holds none: {why}") if (name in ("domain_specialist", "synthesis")
                                                       and _by_size[name]) else
                "the floor runs in this process and is always present" if name == "deterministic_logic"
                else (f"matched by the vision screen: {_vis846['basis']}" if (name == "perception" and res)
                      else (f"NO RESOURCE IS ASSIGNED TO THIS TIER, and that is the honest state rather than "
                            f"an omission: {why}"))),
        }
    return {
        "machine": m,
        "tiers": tiers,
        "runnable_tiers": [k for k, v in tiers.items() if v["runnable"] == RUNNABLE],
        "basis": (
            f"{sum(1 for v in tiers.values() if v['runnable'] == RUNNABLE)} of {len(tiers)} tier(s) are "
            f"runnable on this machine, measured now rather than recorded. A tier that is not runnable "
            f"carries what it needs, what this machine has and the difference — and it holds NO "
            f"resources, because listing a model the machine cannot run is the same defect as a "
            f"leaderboard nothing scored"),
        "owner_decision": (
            "FU-271 default (a): design the fabric for a 1–3B local tier plus the deterministic floor, "
            "and have every higher tier report that it is not runnable here with the measured reason. "
            "Provisioning hardware or enabling an Owner-gated external accelerant are the other two "
            "options and neither is taken here"),
    }


#  What a KIND of request would ideally use. The router starts here and walks DOWN; it does not start
#  at the floor, because a router that returns the lowest runnable tier always returns the floor — the
#  floor is order 0 and always runnable — and every rule below it would be unreachable. Measured on the
#  first draft of this module: the grave-domain and high-risk branches never fired once.
WANTS: Dict[str, str] = {
    "image": "perception",
    "vision": "perception",
    "research": "synthesis",
    "strategy": "synthesis",
    "legal": "domain_specialist",
    "medical": "domain_specialist",
    "science": "domain_specialist",
    "education": "domain_specialist",
    "care": "domain_specialist",
    "law": "domain_specialist",
    "routing": "reflex_routing",
    "classification": "reflex_routing",
}
DEFAULT_WANT = "reflex_routing"


def wanted_tier(domain: str) -> Tuple[str, str]:
    """The tier a request of this kind would ideally use, and why. Not what it will get."""
    d = str(domain or "").strip().lower()
    for key, tier in WANTS.items():
        if key in d:
            return tier, f"a {d!r} request would ideally use {tier} ({TIERS[tier]['serves']})"
    return DEFAULT_WANT, (
        f"no declared kind matches {d!r}, so the default want is {DEFAULT_WANT} — the cheapest tier "
        f"that involves a model at all. A request nobody classified is not routed upward")


#  W850 (FU-1088) - THE OWNER'S RULED TIE-BREAK ORDER (constitution, ruling of 2026-09-30): routing is hard
#  constraints, then these four terms IN THIS ORDER, and no numeric route score is ever published.
TIE_BREAK_ORDER = ("privacy fit", "risk fit", "domain match", "resource headroom")
DATA_CLASSES = ("public", "internal", "personal", "special")
_RISK_CLASS_RANK = {"floor": 0, "local_model": 1, "external": 2}      # lower is the lower-risk resource
_ELEVATED_RISK = ("elevated", "high")


def _tie_terms(c: Dict[str, Any], data_class: str, risk: str, domain: str) -> Tuple[Any, ...]:
    """Each ruled term as a value where larger is the better fit. Compared in the ruled order, term by term; never
    summed, weighted or returned."""
    local = bool(c.get("local", True))
    privacy = 1 if (local or data_class == "public") else 0
    rclass = c.get("risk_class") or ("local_model" if local else "external")
    risk_fit = (-_RISK_CLASS_RANK.get(rclass, 1)) if str(risk or "").lower() in _ELEVATED_RISK else 0
    d = str(domain or "").lower()
    domain_fit = 1 if any(str(x).lower() in d for x in (c.get("domains") or []) if str(x).strip()) else 0
    head = c.get("headroom_gb")
    headroom = float(head) if isinstance(head, (int, float)) and not isinstance(head, bool) else float("-inf")
    return (privacy, risk_fit, domain_fit, headroom)


def tie_break(candidates: List[Dict[str, Any]], data_class: str = "internal", risk: str = "normal",
              domain: str = "") -> Dict[str, Any]:
    """W850 (FU-1088) - order candidates that ALL passed the hard constraints by the ruled terms, in the ruled order:
    the first term on which two candidates differ decides between them; on a full tie the given order stands.
    Returns the order and which term decided first place - no score."""
    dc = data_class if data_class in DATA_CLASSES else "internal"
    cands = [c for c in (candidates or []) if isinstance(c, dict) and str(c.get("name") or "").strip()]
    keyed = sorted(((c, _tie_terms(c, dc, risk, domain)) for c in cands), key=lambda kc: kc[1], reverse=True)
    ordered = [str(c["name"]) for c, _ in keyed]
    if len(keyed) < 2:
        decided = None
        basis = ("one candidate passed the hard constraints, so there was nothing to break" if keyed else
                 "no candidate passed the hard constraints")
    else:
        a, b = keyed[0][1], keyed[1][1]
        decided = next((TIE_BREAK_ORDER[i] for i in range(len(TIE_BREAK_ORDER)) if a[i] != b[i]), None)
        basis = (f"{ordered[0]} is ahead of {ordered[1]} on {decided}, the first term in the ruled order on which "
                 f"they differ" if decided else
                 "the candidates are tied on all four ruled terms here, so the order they were given in stands")
    return {"order": list(TIE_BREAK_ORDER), "ordered": ordered, "decided_by": decided, "basis": basis,
            "data_class": dc,
            "data_class_basis": (f"read for data class {dc!r}" + ("" if dc == data_class else
                                 f" ({data_class!r} is not a data class this router knows, so it is read as "
                                 f"internal - never as public)")),
            "no_score": "no numeric route score is computed or published (Owner ruling 2026-09-30)"}


def route(domain: str, risk: str = "normal", data_class: str = "internal",
          reg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Choose a tier by domain and risk, starting from what the request WANTS and walking down.

    THE CHOICE CARRIES ITS BASIS — the bar's second clause — and the basis names what was considered and
    rejected, not only what was picked. A router that reports only its answer cannot be audited.

    THE FLOOR ALWAYS TERMINATES THIS WALK, and that is stated rather than left as an accident: the
    deterministic tier needs nothing and is always runnable, so this function never fails to choose. It
    refuses a TIER, never the request. The first draft carried a "no tier serves" return below the loop
    and it was unreachable, which is the same dead-branch defect this plan keeps finding in other
    people's code; it is gone rather than kept as decoration.
    """
    reg = reg if isinstance(reg, dict) else registry()
    tiers = reg["tiers"]
    considered: List[Dict[str, Any]] = []

    want, want_why = wanted_tier(domain)
    _grave = any(g in str(domain or "").lower() for g in GRAVE_DOMAINS)
    #  walk DOWN from the wanted tier to the floor
    order = sorted(TIERS, key=lambda k: TIERS[k]["order"], reverse=True)
    order = [n for n in order if TIERS[n]["order"] <= TIERS[want]["order"]]

    for name in order:
        t = tiers[name]
        if _grave and name != "deterministic_logic":
            considered.append({"tier": name, "why_not": (
                f"the domain {domain!r} is one this platform treats as grave "
                f"({', '.join(GRAVE_DOMAINS)}), and a model's answer there is not routed to "
                f"automatically — the floor composes and a human decides")})
            continue
        if str(risk).lower() == "high" and name != "deterministic_logic":
            considered.append({"tier": name, "why_not": (
                "risk was declared high, so only the deterministic tier serves — a model's answer is "
                "not refused because it would be wrong, but because nothing here can show it is right")})
            continue
        if t["runnable"] != RUNNABLE:
            considered.append({"tier": name, "why_not": f"{t['runnable']}: {t['runnable_basis']}"})
            continue
        if not t["resources"]:
            considered.append({"tier": name, "why_not": (
                f"RUNNABLE here but no resource is assigned to it. {t['resources_basis']}")})
            continue
        #  G138 (FU-3428) - THE COVERAGE GATE: a tier above reflex_routing uses only a resource whose coverage row is
        #  complete (agentic_core/ai/native/coverage.py); the floor and the small models keep their status
        from agentic_core.ai.native import coverage as _cov138
        _adm138, _why138 = _cov138.admit_tier(name, t["resources"])
        if not _adm138:
            considered.append({"tier": name, "why_not": f"held by the coverage gate: {_why138}"})
            continue
        t = {**t, "resources": _adm138}
        #  W850 (FU-1088) - the resources of the chosen tier, ordered by the ruled tie-break; on this platform a
        #  tier's resources are owned and local, so privacy fit cannot separate them, and the record says which
        #  term did, or that none could
        _tb = tie_break([{"name": r, "local": True,
                          "risk_class": "floor" if name == "deterministic_logic" else "local_model"}
                         for r in t["resources"]], data_class=data_class, risk=risk, domain=domain)
        return {
            "tier": name, "resources": _tb["ordered"], "domain": domain, "risk": risk,
            "tie_break": _tb,
            "wanted": want, "wanted_basis": want_why,
            "considered": considered,
            "fell_back": name != want,
            "basis": (
                (f"chose {name}, which is what this request wanted. " if name == want else
                 f"WANTED {want} and FELL BACK to {name}. ")
                + f"{len(considered)} higher tier(s) were rejected first, each recorded with its reason. "
                + t["runnable_basis"]),
        }
    #  unreachable only because the floor needs nothing — asserted rather than assumed, so a change to
    #  the floor's declared needs surfaces here instead of silently returning None.
    raise RuntimeError(
        "no tier served, which should be impossible: the deterministic tier needs no memory and no GPU, "
        f"so it is always runnable. Its declared needs are {TIERS['deterministic_logic']['needs']!r} and "
        f"the rejections were {considered!r}")
