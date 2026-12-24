"""W2002 (P7.2; merged round N02, 2026-12-05) - THE OUTSIDE MODEL IS NAMED BY THE OWNER'S SETTING, PER ROLE, AND NEVER
BY A TRACKED FILE.

No file in the tree names an outside model. A role says what a model is for; the Owner's server-side setting names
the model that serves it, in the process's environment, read at every call (never captured at import):

  WS_MODEL_<ROLE>             the model for the role on the first provider of the order (the release script sets
                              WS_MODEL_RUNTIME_SMALL from the machine's metadata key ai-model-runtime-small; on the
                              development worker the Owner sets WS_MODEL_DEVELOPMENT_PRINCIPAL)
  WS_MODEL_<ROLE>_<PROVIDER>  the model for the role on that provider (a second provider in the order needs its own:
                              one provider's model name is never sent to another)
  WS_PROVIDER_ORDER           "anthropic", "openai", or both, comma-separated, in the order to try. Unset: the one
                              provider whose key is set; with no key, none; with both keys set and no order named,
                              NONE IS TRIED ("two providers' keys and no order named"): this platform never falls back
                              from one paid provider to another unless the Owner names both (s.17 of the input)
  WS_EFFORT_<ROLE>            the effort level, one of the provider's levels (low, medium, high, xhigh, max: the
                              verified claims of 2026-12-04, row 1c); unset, "medium" is stated, the default those
                              claims read (not checked for the model the Owner names), and nothing is sent, so the
                              model's own default applies. An unknown level refuses the role. The runtime call sends no
                              effort parameter: whether the Owner's runtime model takes one is not checked here

model_for(role) is None when the setting is unset or empty: there is NO DEFAULT. With the Owner's switch on
(AI_ALLOW_EXTERNAL, read here and never set) and a key set, a call whose role has no model named is a SKIP, as the
hourly cap's is: nothing is sent, the floor serves, and the call's evidence says "no outside model is named for this
role".

CLAUDE_MODEL (the runtime model on the Anthropic provider) and DEFAULT_MODEL (the runtime model) were read for one
release (W2002) as aliases of WS_MODEL_RUNTIME_SMALL. G83 (FU-2231) refuses them, now that the Owner's machines name the
model by WS_MODEL_RUNTIME_SMALL (the Owner's word of 23 Dec 2026): ALIASES is empty, neither names a model, and the boot
log says a refusal for each that is set (never its value).

The census that no tracked file names a model is the guard's (test_w2002_ in integration_tests/test_mvp_spine.py):
nothing here reads the tree or runs a program."""
from __future__ import annotations

import contextvars
import logging
import os
import re
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional

ROLES: Dict[str, str] = {
    "runtime_small": ("the outside model that answers a person's request at runtime, when the Owner's switch is on and "
                      "no in-house model is reachable: a small model from the provider the gateway supports (the "
                      "Owner's ruling of 2026-11-27, 3), named by the machine's setting"),
    "development_principal": ("the outside model the development worker uses for review and build, named by the "
                              "Owner on that worker; no runtime path of the product calls it"),
}
PROVIDERS = ("anthropic", "openai")
KEY_VARS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
#  the effort levels the provider documents (S/api_claims_verified.md, 1c, read 2026-12-04); the second provider's are
#  not checked, so an effort named for it refuses the role
EFFORT_LEVELS: Dict[str, tuple] = {"anthropic": ("low", "medium", "high", "xhigh", "max")}
DEFAULT_EFFORT = "medium"
ORDER_VAR = "WS_PROVIDER_ORDER"
RUNTIME_SMALL_SETTING = "WS_MODEL_RUNTIME_SMALL"     # the setting deploy/gcp/startup.sh passes (W1755's list names it)
#  W2002 read these for one release as aliases (variable, the provider it named a model of, or None for the first of the
#  order); G83 (FU-2231) refuses them: ALIASES is empty, and REFUSED_ALIASES names what the boot log refuses
ALIASES: Dict[str, tuple] = {}
REFUSED_ALIASES: Dict[str, tuple] = {"runtime_small": ("CLAUDE_MODEL", "DEFAULT_MODEL")}
NO_MODEL = "no outside model is named for this role"
TWO_KEYS = "two providers' keys and no order named"
_NAME = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._:/@-]{0,127}\Z")

_log = logging.getLogger("workstation.boot")


def _setting(var: str) -> str:
    return (os.environ.get(var) or "").strip()


def setting_name(role: str, provider: Optional[str] = None) -> str:
    return "WS_MODEL_" + role.upper() + (("_" + provider.upper()) if provider else "")


def provider_order(keyed: Optional[List[str]] = None) -> Dict[str, Any]:
    """The providers to try, in order, read now. ok False means none is tried, and why says so. `keyed` names the
    providers whose key the caller holds (the gateway keeps its own); None reads the keys' variables now."""
    raw = _setting(ORDER_VAR)
    keyed = [p for p in PROVIDERS if _setting(KEY_VARS[p])] if keyed is None else [p for p in PROVIDERS if p in keyed]
    if raw:
        names = [p.strip().lower() for p in raw.split(",")]
        if any(n not in PROVIDERS for n in names) or len(set(names)) != len(names):
            return {"ok": False, "order": [], "why": (f"{ORDER_VAR} is not one provider or both, comma-separated, "
                                                      f"each once ({', '.join(PROVIDERS)}), so no provider is tried")}
        return {"ok": True, "order": names, "why": f"the order {ORDER_VAR} names"}
    if len(keyed) > 1:
        return {"ok": False, "order": [], "why": TWO_KEYS + (": neither is tried, since this platform never falls back "
                                                             "from one paid provider to another unless the Owner "
                                                             f"names both in {ORDER_VAR}")}
    if keyed:
        return {"ok": True, "order": keyed, "why": f"the one provider whose key is set ({keyed[0]}); no order is named"}
    return {"ok": True, "order": [], "why": "no provider's key is set"}


def _alias(role: str, provider: Optional[str], first: bool) -> Optional[tuple]:
    for var, named in ALIASES.get(role, ()):
        v = _setting(var)
        if v and ((named is None and first) or named == provider):
            return var, v
    return None


def model_for(role: str, provider: Optional[str] = None, keyed: Optional[List[str]] = None) -> Optional[str]:
    """The model the Owner's setting names for `role` (on `provider`, when given), read now; None when unset, empty or
    not a model's name. Never a default."""
    return resolve(role, provider, keyed)["model"]


def resolve(role: str, provider: Optional[str] = None, keyed: Optional[List[str]] = None) -> Dict[str, Any]:
    """The model for `role` on `provider` and where it was read. A provider other than the first of the order is given
    only its own setting (WS_MODEL_<ROLE>_<PROVIDER>)."""
    if role not in ROLES:
        return {"model": None, "setting": None, "why": f"{role!r} is not a role this platform names"}
    order = provider_order(keyed)["order"]
    first = provider is None or (bool(order) and order[0] == provider)
    tries = ([setting_name(role, provider)] if provider else []) + ([setting_name(role)] if first else [])
    for var in tries:
        v = _setting(var)
        if v:
            if not _NAME.match(v):
                return {"model": None, "setting": var, "why": f"{var} is set to something that is not a model's name"}
            return {"model": v, "setting": var, "why": f"named by {var}"}
    al = _alias(role, provider, first)
    if al and _NAME.match(al[1]):
        return {"model": al[1], "setting": al[0],
                "why": f"named by {al[0]}, read for one release as {setting_name(role)}; it is deprecated"}
    return {"model": None, "setting": tries[0] if tries else setting_name(role),
            "why": NO_MODEL + f" ({' or '.join(tries) or setting_name(role)} is not set)"}


def named(role: str, provider: Optional[str] = None, keyed: Optional[List[str]] = None) -> Dict[str, Any]:
    """W2015 (N08, P7.15 clause 2) - whether a model is named for `role` and by which setting, for the pre-flight
    (scripts/organism_preflight.py): PRESENCE ONLY. The model's name is never returned, so nothing that prints this
    prints a model; a deprecated alias is said as such."""
    r = resolve(role, provider, keyed)
    return {"role": role, "named": bool(r["model"]), "setting": r["setting"],
            "deprecated_alias": bool(r["model"]) and r["setting"] in {v for al in ALIASES.values() for v, _ in al},
            "why": NO_MODEL if not r["model"] else f"named by {r['setting']}"}


def effort_for(role: str, provider: str = "anthropic") -> Dict[str, Any]:
    var = "WS_EFFORT_" + role.upper()
    v = _setting(var).lower()
    levels = EFFORT_LEVELS.get(provider)
    if not v:
        return {"ok": True, "effort": DEFAULT_EFFORT if levels else None, "sent": False,
                "why": (f"{var} is not set, so no effort is sent and the model's own default applies; {DEFAULT_EFFORT} "
                        "is stated, the default the claims of 2026-12-04 read (row 1c), not checked for the model the "
                        "Owner names"
                        if levels else f"{var} is not set, and {provider}'s effort levels are not checked here")}
    if not levels:
        return {"ok": False, "effort": None, "sent": False,
                "why": f"{var} names an effort, and {provider}'s effort levels are not checked here, so the role is refused"}
    if v not in levels:
        return {"ok": False, "effort": None, "sent": False,
                "why": f"{var} is {v!r}, which is not one of {provider}'s levels ({', '.join(levels)}), so the role is refused"}
    return {"ok": True, "effort": v, "sent": False,
            "why": f"{var} names {v}; the runtime call sends no effort parameter"}


def admit_provider(role: str, provider: str, keyed: Optional[List[str]] = None) -> Dict[str, Any]:
    """Whether `provider` may be called for `role` now: in the order, with a model named and a known effort. Fails
    closed. send False is a skip, never a provider's failure."""
    out: Dict[str, Any] = {"role": role, "provider": provider, "send": False, "model_named": False, "setting": None,
                           "effort": None}
    order = provider_order(keyed)
    if not order["ok"]:
        return {**out, "why": order["why"]}
    if provider not in order["order"]:
        return {**out, "why": f"{provider} is not in the provider order ({order['why']})"}
    r = resolve(role, provider, keyed)
    out["setting"] = r["setting"]
    if not r["model"]:
        return {**out, "why": NO_MODEL + f": {r['why']}"}
    eff = effort_for(role, provider)
    out.update(model_named=True, effort=eff["effort"], effort_basis=eff["why"])
    if not eff["ok"]:
        return {**out, "why": eff["why"]}
    return {**out, "send": True, "model": r["model"], "why": r["why"]}


#  each outside provider one call considered, collected for that call's evidence (orchestrator.complete opens it)
_CALLS: "contextvars.ContextVar[Optional[list]]" = contextvars.ContextVar("w2002_outside_calls", default=None)


@contextmanager
def collecting() -> Iterator[list]:
    calls: list = []
    token = _CALLS.set(calls)
    try:
        yield calls
    finally:
        _CALLS.reset(token)


def note(evidence: Dict[str, Any]) -> None:
    calls = _CALLS.get()
    if calls is not None:
        calls.append(evidence)


def deprecated_aliases() -> List[str]:
    """G83 (FU-2231) - the boot log's REFUSAL lines: one for each refused alias that is set (never its value). The
    name is kept so the boot's one call stands."""
    return [f"{var} is refused: it names no model (read for one release as {setting_name(role)} until G83); set "
            f"{setting_name(role)} instead" for role, vs in REFUSED_ALIASES.items() for var in vs if _setting(var)]


def log_deprecated_aliases() -> List[str]:
    lines = deprecated_aliases()
    for ln in lines:
        _log.warning("FU-2231: %s", ln)
    return lines
