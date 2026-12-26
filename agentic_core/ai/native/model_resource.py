"""
Model Resource Registry — the native AI fabric's catalogue of usable model resources.

Honest, in-house-first enumeration:
  - native  (always)         : Workstation's own structured engine (the floor).
  - ollama  (local/self-hosted): used when a local Ollama server is reachable — OWNED capability.
  - anthropic / openai (external): OPTIONAL accelerants, available ONLY when a key is present AND
                                   AI_ALLOW_EXTERNAL=true. Never a dependency.

The registry never makes Workstation depend on an external provider: with no key / flag off and no
local model, the `native` resource still serves. `select()` returns resources in-house-first.
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

_OLLAMA_CACHE = {"at": 0.0, "up": False}
_OLLAMA_TTL = 30.0
#  F03 (W1972; found on the Owner's machine, 4 Dec 2026) - HOW LONG THE LOCAL RUNTIME'S MODEL LIST MAY TAKE BEFORE IT IS
#  READ AS NOT ANSWERING. One second was too short: on a CPU-only machine, right after a long generation, /api/tags
#  answered in 1.7 to 3.1 s, so the model read as down for the next 30 s (the cache) and cases fell to the floor (the
#  Care calibration run was refused three times for it). Five seconds; and a call about to be served by the floor
#  because the CACHED state says down asks once more, fresh (ollama_recheck), first. Nothing is reported up that did not
#  answer with a model.
UP_CHECK_TIMEOUT_S = 5.0


def external_allowed() -> bool:
    """External providers are opt-in accelerants only."""
    return os.getenv("AI_ALLOW_EXTERNAL", "false").lower() == "true"


def _ollama_base() -> str:
    url = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
    return url.rsplit("/api/", 1)[0] if "/api/" in url else url


def local_runtime_version() -> Optional[str]:
    """W844 (FU-1091) - the version the local runtime reports (its /api/version), or None when it cannot be read.
    Its defaults are what a request that sends no options runs under, so a record names them by this."""
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return None
    try:
        import httpx
        r = httpx.get(f"{_ollama_base()}/api/version", timeout=1.0)
        v = r.json().get("version") if r.status_code == 200 else None
        return str(v) if v else None
    except Exception:
        return None


def ollama_up() -> bool:
    """Probe the local Ollama server (cached). Owned/self-hosted, no external dependency.

    Set AI_DISABLE_LOCAL=1 to skip the local model entirely and resolve straight to the native
    floor — used under the test suite so it doesn't wait on real local inference (and available
    to any deployment that wants the deterministic native path)."""
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return False
    now = time.monotonic()
    if now - _OLLAMA_CACHE["at"] < _OLLAMA_TTL:
        return _OLLAMA_CACHE["up"]
    return _probe_up()


def _probe_up() -> bool:
    """One read of the runtime's model list now (UP_CHECK_TIMEOUT_S), written to the cache (and to the model list's:
    _take_tags)."""
    _take_tags(time.monotonic())
    return bool(_OLLAMA_CACHE["up"])


def _take_tags(now: float) -> None:
    """F03 (W1972, review 2) - ONE READ OF THE MODEL LIST, FOR BOTH CACHES. The up-check (_OLLAMA_CACHE) and the model
    list (_MODELS_CACHE) each read /api/tags on their own, and an up reading after a down one emptied the list's cache,
    so one registry.select (local_models, ollama_up, then the list again) read it three times, each on the caller's
    thread: the event loop, from a route. Measured with a made-up stand-in runtime whose list answers in 3 s, the loop
    was held 9.4 s (2.4 s before this round's longer timeout); with one that hangs, 10.4 s. Each read now writes both
    caches, stamped when it started, so a select holds its caller for one read at most (the list's own time, never past
    UP_CHECK_TIMEOUT_S)."""
    up, waited = False, False
    models: List[str] = []
    digests: Dict[str, str] = {}
    caps: Dict[str, List[str]] = {}
    sizes: Dict[str, int] = {}                   # fix481e - each model's size on disk, as the list reports it
    params: Dict[str, str] = {}                  # G138 (FU-3428) - each model's parameter size, as the list reports it
    #  W854 - whether this read of the runtime succeeded: an empty list from a runtime that did not answer
    #  is not a runtime that holds nothing
    _read926, _why926 = False, "no answer"
    try:
        import httpx
        r = httpx.get(f"{_ollama_base()}/api/tags", timeout=UP_CHECK_TIMEOUT_S)
        _why926 = f"HTTP {r.status_code}"
        _rows = (r.json().get("models") or []) if r.status_code == 200 else []
        # A server that merely responds is not enough — it must have a model pulled, or it
        # cannot serve a completion. Requiring a model avoids burning the per-call read
        # timeout on a server that will only fail, keeping the in-house path snappy.
        up = r.status_code == 200 and bool(_rows)
        if r.status_code == 200:
            _read926 = True
            models = [m.get("name", "").split(":")[0] if ":latest" in m.get("name", "") else m.get("name", "")
                      for m in _rows]
            models = sorted({m for m in models if m})
            #  W841 - the build each name is, read from the same list (a name is not a build)
            for m in _rows:
                n = str(m.get("name") or "")
                short = n.split(":")[0] if ":latest" in n else n
                if short and m.get("digest"):
                    digests[short] = str(m.get("digest"))
                #  W846 - the capabilities the runtime states for each model, from the same row
                if short and isinstance(m.get("capabilities"), list):
                    caps[short] = [str(c) for c in m["capabilities"]]
                #  fix481e - the size the runtime reports (the installed fallback's rule reads it; never typed)
                if short and isinstance(m.get("size"), int) and not isinstance(m.get("size"), bool):
                    sizes[short] = int(m["size"])
                #  G138 (FU-3428) - the parameter size the runtime reports in the row's details (the tier's rule)
                _det = m.get("details") if isinstance(m.get("details"), dict) else {}
                if short and isinstance(_det.get("parameter_size"), str) and _det["parameter_size"].strip():
                    params[short] = _det["parameter_size"].strip()
    except Exception as e:                       # noqa: BLE001 - not answering with a model is down
        models, digests, caps, sizes, params = [], {}, {}, {}, {}
        _read926, _why926 = False, e.__class__.__name__
        #  review 1 - a read that ran out of time (the runtime hung, or answered past UP_CHECK_TIMEOUT_S) is not read
        #  again by ollama_recheck before the cache's own time is up: each such read holds the caller for the whole
        #  timeout, on the event loop when the caller is a route
        waited = "Timeout" in type(e).__name__
    waited = waited or time.monotonic() - now >= UP_CHECK_TIMEOUT_S
    if _read926:                                 # G161 - each size as the runtime last listed it, kept by its address
        _LAST_SIZES[_ollama_base()] = {n: {"parameter_size": params.get(n), "size_bytes": sizes.get(n)} for n in models}
    _OLLAMA_CACHE.update(at=now, up=up, waited=waited)
    _MODELS_CACHE.update(at=now, models=models, digests=digests, capabilities=caps, sizes=sizes, read=_read926,
                         why=_why926, params=params)


#  W2708 (an adviser demo's laptop dry run, 6 Dec 2026) - WHEN THE LOCAL MODEL WAS THERE BUT DID NOT ANSWER IN TIME. On a
#  small machine a busy model ran out of time, or its runtime was too busy to list its models within UP_CHECK_TIMEOUT_S,
#  and Genesis said "No AI model is connected": false. The orchestrator notes a local call that ran out of time; the
#  up-check's own timed-out reading is the other sign.
_LOCAL_UNANSWERED = {"at": -1.0}


def note_local_unanswered() -> None:
    """W2708 - a call to the local model ran out of time (the orchestrator says so)."""
    _LOCAL_UNANSWERED["at"] = time.monotonic()


def local_slow_since(t0: float) -> bool:
    """W2708 - whether, since t0 (time.monotonic()), the local model was there but did not answer in time: a call to it
    ran out of time, or the reading of its model list in force then ran out of time. False with local models off."""
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return False
    if _LOCAL_UNANSWERED["at"] >= t0:
        return True
    return bool(_OLLAMA_CACHE.get("waited")) and float(_OLLAMA_CACHE.get("at") or 0.0) >= t0 - _OLLAMA_TTL


def ollama_recheck() -> bool:
    """F03 (W1972) - ONE FRESH CHECK before a call falls to the floor because the CACHED state says the local runtime is
    down: the model list is read now and the cache takes the answer. Up only when the runtime answered with a model; a
    runtime that is down is still down (a refused connection is read at once). Not asked again when the down reading
    is not the cache's (made under RECHECK_AFTER_S ago, by this very call), when there is no reading, or when the
    up-check is not this module's own (a caller that replaced ollama_up has given its answer)."""
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return False
    if globals().get("ollama_up") is not _OWN_UP or not _OLLAMA_CACHE.get("at") or _OLLAMA_CACHE.get("up"):
        return False
    #  review 1 - the down reading ran out of time: a fresh read would most likely hold the caller as long again, and
    #  with nothing to space them every call bound for the floor would (the reading is stamped when it starts, so a
    #  timed-out one is already older than RECHECK_AFTER_S); it stands until the cache's own time is up
    if _OLLAMA_CACHE.get("waited"):
        return False
    if time.monotonic() - _OLLAMA_CACHE["at"] < RECHECK_AFTER_S:
        return False
    return _probe_up()


_OWN_UP = ollama_up
#  a down reading younger than this was made by the call now asking: it is not read again at once
RECHECK_AFTER_S = 1.0


_MODELS_CACHE = {"at": 0.0, "models": [], "digests": {},      # W841 (FU-1087) - each build's digest, same fetch
                 "capabilities": {},                            # W846 (FU-1129) - what the runtime says each can do
                 "sizes": {}}                                   # fix481e - each model's size, same fetch


#  G161 - what each runtime (by its address) last listed as its models' sizes, whole, in this process only
_LAST_SIZES: Dict[str, Dict[str, Dict[str, Any]]] = {}


def local_models() -> List[str]:
    """Discover the local models actually pulled into the Ollama server (cached). Each is an OWNED, composable
    model resource the user can route to by name. Empty under AI_DISABLE_LOCAL or when Ollama is unreachable."""
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return []
    now = time.monotonic()
    if now - _MODELS_CACHE["at"] < _OLLAMA_TTL:
        return list(_MODELS_CACHE["models"])
    _take_tags(now)                    # F03 (W1972, review 2) - the one read, for both caches
    return list(_MODELS_CACHE["models"])


def local_estate_reading() -> Dict[str, Any]:
    """W854 (FU-926) - what is known of the installed local models, from the read discovery makes: switched off on
    this process, not read (the runtime did not answer), read and empty, or read with models. "None is installed" is
    said only when the runtime answered with an empty list."""
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return {"state": "switched_off", "models": [],
                "sentence": ("local models are switched off on this process (AI_DISABLE_LOCAL is set), so whether "
                             "any is installed was not read")}
    models = local_models()
    if not _MODELS_CACHE.get("read"):
        return {"state": "not_read", "models": [],
                "sentence": (f"the local runtime at {_ollama_base()} did not give its model list "
                             f"({_MODELS_CACHE.get('why') or 'no answer'}), so whether any model is installed "
                             f"was not read")}
    if not models:
        return {"state": "none_installed", "models": [],
                "sentence": "the local runtime answered and holds no model, so none is installed"}
    return {"state": "installed", "models": list(models),
            "sentence": f"the local runtime holds {', '.join(models)}"}


def local_model_capabilities(name: str) -> Optional[List[str]]:
    """W846 (FU-1129) - the capabilities the local runtime states for a discovered name (for example completion,
    tools, vision), or None when its model list states none for it. Read from the same cached list, never guessed."""
    local_models()
    got = (_MODELS_CACHE.get("capabilities") or {}).get(name)
    return list(got) if isinstance(got, list) else None


def local_model_size_facts(name: str) -> Dict[str, Any]:
    """G138 (FU-3428) - a discovered model's size as the local runtime's list reports it: {parameter_size, size_bytes},
    each None when the list states none. Read from the same cached list, never typed; the tier registry sizes a model
    from these (agentic_core/ai/native/tiers.py tier_for_size), never from its name.

    G161 - when the list could not be read just now (a runtime busy after a long answer lists nothing within
    UP_CHECK_TIMEOUT_S), the size is the one this same runtime last listed: a working small model was held by the
    coverage gate as "of unknown size" until the next read. A list that was read and does not name the model gives none."""
    local_models()
    if not _MODELS_CACHE.get("read"):
        return dict((_LAST_SIZES.get(_ollama_base()) or {}).get(name) or {"parameter_size": None, "size_bytes": None})
    return {"parameter_size": (_MODELS_CACHE.get("params") or {}).get(name),
            "size_bytes": (_MODELS_CACHE.get("sizes") or {}).get(name)}


def local_model_digest(name: str) -> Optional[str]:
    """W841 (FU-1087) - the build digest the local runtime reports for a discovered name, or None. Read from the same
    cached list discovery reads, never guessed."""
    local_models()
    return (_MODELS_CACHE.get("digests") or {}).get(name)


_EXTERNAL_SERVERS = ("anthropic", "claude", "openai")      # the names the gateway gives an external answer


def _running_models() -> Optional[List[Dict[str, Any]]]:
    """W842 (FU-1092) - the models the local runtime reports as LOADED now (its /api/ps), or None when it cannot be
    read. Read when an answer is labelled, not cached: the row is what is loaded at that moment."""
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return None
    try:
        import httpx
        r = httpx.get(f"{_ollama_base()}/api/ps", timeout=1.0)
        return list(r.json().get("models") or []) if r.status_code == 200 else None
    except Exception:
        return None


#  W1195c - `rows`, when the caller has read the loaded models already, so one answer is matched in one read
def _running_row(name: str, rows: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """The runtime's own row for a loaded model, matched by its name with or without the ':latest' tag."""
    want = {name, name[:-len(":latest")] if name.endswith(":latest") else f"{name}:latest"}
    for m in (rows if rows is not None else _running_models()) or []:
        if str(m.get("name") or m.get("model") or "") in want:
            return m
    return None


def _processor_of(row: Dict[str, Any]) -> Optional[str]:
    """Where a loaded model runs, from the sizes the runtime reports (the split its own `ps` prints), or None."""
    size, vram = row.get("size"), row.get("size_vram")
    if not isinstance(size, (int, float)) or not isinstance(vram, (int, float)) or size <= 0:
        return None
    if vram <= 0:
        return "100% CPU"
    if vram >= size:
        return "100% GPU"
    gpu = round(100 * vram / size)
    return f"{100 - gpu}%/{gpu}% CPU/GPU"


def context_given(served_by: Any) -> Dict[str, Any]:
    """W1195c (FU-1831) - THE CONTEXT THE LOCAL RUNTIME GIVES A MODEL, in tokens, as the runtime reports it: the
    context_length of the model's own row in its list of loaded models (/api/ps). The model is loaded first by the
    runtime's own load request, a generation request naming it with no prompt and the options a generation sends
    (LOCAL_REQUEST_OPTIONS), so the row read is the one a generation with those options runs on; nothing is generated.
    Never raises: context_length is None, with why, when the local runtime is switched off here, does not load the
    model, or reports no context for it."""
    sb = str(served_by or "")
    if sb != "ollama" and not sb.startswith("ollama:"):
        return {"model": None, "context_length": None,
                "basis": f"{sb or 'no server'} is not the local runtime, so no context is read for it"}
    #  the same resolution the orchestrator's _run_model makes for the bare runtime name
    name = (sb.split(":", 1)[1].strip() if ":" in sb else (effective_default_local() or configured_default_local()))
    if not name:
        return {"model": None, "context_length": None,
                "basis": "the local runtime was named and no local model is its default, so no context is read"}
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return {"model": name, "context_length": None,
                "basis": ("the local runtime is switched off on this process (AI_DISABLE_LOCAL is set), so it was not "
                          f"asked what context it gives {name}")}
    version = local_runtime_version()

    def _said(n, basis):
        return {"model": name, "context_length": n, "runtime_version": version, "basis": basis}
    try:
        import httpx
        from agentic_core.ai.native.orchestrator import LOCAL_REQUEST_OPTIONS
    except Exception as e:                           # noqa: BLE001 - said, never read as a context
        return _said(None, f"the local runtime could not be asked ({type(e).__name__}), so the context is not known")
    try:
        r = httpx.post(f"{_ollama_base()}/api/generate",
                       json={"model": name, "stream": False,
                             **({"options": dict(LOCAL_REQUEST_OPTIONS)} if LOCAL_REQUEST_OPTIONS else {})},
                       timeout=180.0)
    except (httpx.ConnectError, httpx.ConnectTimeout) as e:
        return _said(None, (f"the local runtime at {_ollama_base()} could not be reached ({type(e).__name__}), so it "
                            f"was not asked to load {name} and the context it gives the model is not known"))
    except Exception as e:                           # noqa: BLE001 - said, never read as a context
        return _said(None, (f"the local runtime did not load {name} ({type(e).__name__}: {str(e)[:80]}), so the "
                            "context it gives the model is not known"))
    if r.status_code != 200:
        try:
            err = (r.json() or {}).get("error")
        except Exception:                            # noqa: BLE001 - a body that is not JSON says nothing more
            err = None
        return _said(None, (f"the local runtime refused to load {name} (HTTP {r.status_code}"
                            + (f": {str(err)[:160]}" if err else "") + "), so the context it gives the model is not known"))
    #  one read of the loaded models: the row is matched in what was read, never in a second read
    loaded = _running_models()
    if loaded is None:
        return _said(None, (f"the local runtime loaded {name}, and its list of loaded models could not be read, so the "
                            "context it gives the model is not known"))
    row = _running_row(name, loaded)
    got = row.get("context_length") if row else None
    if not isinstance(got, int) or isinstance(got, bool) or got <= 0:
        return _said(None, (f"the local runtime loaded {name} and "
                            + ("does not list it as loaded" if not row else
                               "reports no context for it in its list of loaded models (an older runtime does not "
                               "report one; a recent one does, so update it)")
                            + ", so the context it gives the model is not known"))
    return _said(got, f"the context the local runtime reports for {name} in its list of loaded models, once loaded")


def served_identity(served_by: Any) -> Dict[str, Any]:
    """W842 (FU-1092) - WHICH MODEL AND WHICH BUILD answered, and where it ran, as the local runtime reports them,
    beside the server name an answer already carries. A name is not a build: a tag can be pulled again to a
    different one. The loaded model's own row is read first; the installed list only when it is not loaded."""
    sb = str(served_by or "")
    if sb == "ollama" or sb.startswith("ollama:"):
        #  the same resolution the orchestrator's _run_model makes for the bare runtime name
        name = (sb.split(":", 1)[1].strip() if ":" in sb
                else (effective_default_local() or configured_default_local()))
        if not name:
            return {"model": None, "build_digest": None, "processor": None,
                    "basis": "the local runtime was named and no local model is its default, so which model answered "
                             "is not known"}
        run = _running_row(name)
        if run and run.get("digest"):
            dg, src = str(run["digest"]), "the runtime's list of loaded models"
        else:
            dg = local_model_digest(name) or (local_model_digest(name[:-len(":latest")])
                                              if name.endswith(":latest") else None)
            src = "the runtime's list of installed models"
        proc = _processor_of(run) if run else None
        return {"model": name, "build_digest": dg, "processor": proc,
                #  W1766 (FU-1954) - served by configuration and not promoted is said on the answer's provenance
                "served_by_configuration": serving_by_configuration(name),
                "basis": ((f"the model the answer was routed to, and the build digest {src} reports for it now"
                           if dg else
                           "the model the answer was routed to; the runtime reports no digest for it, so which build "
                           "answered is not known")
                          + "; " + (f"it ran on {proc}, as the runtime reports the loaded model" if proc else
                                    "where it ran (the processor) is not known: the runtime did not report the model "
                                    "as loaded with its sizes"))}
    if sb == "constitutional_policy_gate":
        return {"model": None, "build_digest": None, "processor": None,
                "basis": "refused by the platform's own rule before any model ran"}
    if not sb or sb == "native":
        return {"model": None, "build_digest": None, "processor": None,
                "basis": "the deterministic floor answered: no model ran"}
    if sb in _EXTERNAL_SERVERS:
        return {"model": sb, "build_digest": None, "processor": None,
                "basis": "an external provider answered; this platform reads no model build or device from it"}
    return {"model": None, "build_digest": None, "processor": None,
            "basis": f"the server name {sb!r} is not one this platform resolves to a model, so which model answered "
                     "is not known"}


def promoted_default_state() -> Dict[str, Any]:
    """W841 (FU-1087) - whether the promoted serving default is still the build that was measured and promoted."""
    st = lifecycle_state()
    name, then = st.get("default_local"), st.get("default_local_digest")
    if not name:
        return {"promoted": None, "digest_then": None, "digest_now": None, "holds": None,
                "basis": "no model is promoted"}
    now = local_model_digest(name)
    if not then:
        return {"promoted": name, "digest_then": None, "digest_now": now, "holds": None,
                "basis": ("promoted before a promotion recorded the build it promoted: no evaluation ties this default "
                          "to a build, so whether the installed build is the one that was chosen is not known")}
    holds = bool(now) and now == then
    return {"promoted": name, "digest_then": then, "digest_now": now, "holds": holds,
            "evaluated_at": st.get("default_local_evaluated_at"),
            "basis": ("the runtime reports the build that was measured and promoted" if holds else
                      "the runtime reports another build under this name, or none: the promoted default was measured "
                      "on a build that is not the one installed now, so it is not served as the default until this "
                      "build is evaluated and promoted again")}


# ── Owned-model LIFECYCLE (W276) — the registry is a managed estate, not a static enumeration:
# the Owner can EVALUATE a discovered local model, PROMOTE one to be the serving default (persisted,
# not env-only), and RETIRE/REINSTATE models. State is a small persisted document; every transition
# is UEG-logged at the API layer. Honest: promotion requires the model to be genuinely discovered.
def _lifecycle_path():
    from agentic_core.config import data_path
    return data_path("model_lifecycle.json")


#  FU-894 (W745) - THE CAP ON KEPT EVALUATIONS HAS A NAME, SO A READER CAN STATE IT. `save_lifecycle` keeps the
#  newest this many and drops older ones; GET /api/v1/native-ai/lifecycle says how many the record holds against
#  it. (The baseline store keeps every run: a baseline is the evidence record; an evaluation is a smoke check.)
#  Read at each call, so the figure in a basis is this constant and never a number typed beside it.
EVALUATIONS_KEPT = 50


def evaluations_held_basis(held: int, incomplete: Optional[str] = None) -> str:
    """How many evaluations the record holds against the cap, in one sentence computed from the two numbers. A
    record that could not be read whole says so first: its count is only what was read (W577)."""
    cap = EVALUATIONS_KEPT
    if incomplete:
        return (f"the lifecycle record could not be read whole ({str(incomplete)[:120]}), so {held} evaluation(s) "
                f"were read and others may be missing; the store keeps at most {cap}")
    if held >= cap:
        return (f"the record holds {held} evaluation(s), which reaches the cap of {cap}: the store keeps the newest "
                f"{cap} and drops the oldest when one is added, so older evaluations may have been dropped. A "
                f"dropped evaluation is not in this record and is not counted here")
    return (f"every evaluation recorded is held: {held}, under the cap of {cap} beyond which the oldest are "
            f"dropped")


def lifecycle_state(strict: bool = False) -> Dict:
    """The model lifecycle record. `strict=True` REFUSES an unreadable store, for a writer.

    W577 (FU-395) — the four lifecycle writers (evaluate · promote · retire · reinstate) each took
    this value and handed it to `save_lifecycle`. A tolerant read recovers the store's first complete
    JSON value and discards the rest, so any of them could persist a prefix and silently drop the
    retired list and the evaluation history — on the very record whose purpose is to say which models
    were retired and why. A writer reads strictly and refuses; readers stay tolerant.
    """
    from agentic_core.config import StoreUnavailable, read_json_reported, read_json_strict
    if strict:
        st = read_json_strict(_lifecycle_path(), {}, expect=dict) or {}
        _why = None
    else:
        st, _why = read_json_reported(_lifecycle_path(), {})
        st = st if isinstance(st, dict) else {}
    st.setdefault("default_local", None)     # promoted default (None → the OLLAMA_MODEL env default)
    st.setdefault("retired", [])
    st.setdefault("evaluations", [])
    #  G04 (W3001, critique F3) - THE MODEL COLUMN IS APPEND-ONLY: promote, retire and reinstate each append an event
    #  here beside the legacy fields (kept for readers), and the evaluation a promotion cites is pinned outside the
    #  EVALUATIONS_KEPT cap, so neither the history nor the evidence can age out (save_lifecycle refuses a fall)
    st.setdefault("events", [])
    st.setdefault("pinned_evaluations", [])
    # W577 (FU-298) — a reader that prints "no models retired" must be able to tell that from
    # "the record of retirements could not be read". The reason rides on the record itself.
    st["store_incomplete"] = _why
    return st


APPEND_ONLY = ("events", "pinned_evaluations")


class LifecycleFell(RuntimeError):
    """G04 (W3001) - a write that would remove or rewrite an appended event or a pinned evaluation."""


def save_lifecycle(st: Dict) -> None:
    from agentic_core.config import atomic_write_json, read_json_strict
    from agentic_core.capability_lifecycle import count_guard
    st["evaluations"] = (st.get("evaluations") or [])[-EVALUATIONS_KEPT:]
    #  G04 (W3001, P15.1 ACCEPT 4) - no transition removes a row: the events and the pinned evaluations on disk are a
    #  prefix of what is written, or nothing is written
    try:
        on_disk = read_json_strict(_lifecycle_path(), {}, expect=dict) or {}
    except Exception:                                   # noqa: BLE001 - the writers read strictly first (W577)
        on_disk = {}
    fell = count_guard(on_disk, st, APPEND_ONLY)
    if fell:
        raise LifecycleFell("the model lifecycle record was not written: " + "; ".join(fell))
    # W577 — `store_incomplete` describes THIS READ, not the record. Persisting it would store a
    # transient fact about one request as if it were part of the lifecycle, and the next reader would
    # take a stale reason for a live one. Popped here, at the single write point, so none of the four
    # writers has to remember to.
    st.pop("store_incomplete", None)
    atomic_write_json(_lifecycle_path(), st)


def effective_default_local() -> Optional[str]:
    """The local model the 'ollama' resource would serve with: the PROMOTED default when set (and not
    retired), else the OLLAMA_MODEL env name IF that model is actually present, else (fix481e) the installed model
    the platform chose (configured_default_local: unpromoted, unevaluated, and said so).

    W492 (FU-183) — this returned the env fallback string unconditionally, so with no model installed
    at all it answered the configured fallback name and /lifecycle published that as `effective_default`. The
    Native-AI page then said "Serving default: <that name> (env default)" beside its own "Deterministic floor
    active" — a name for something serving nothing. A default that is not present is not a default:
    None means the floor serves, and the caller must say so. `configured_default_local()` below still
    exposes the env NAME for surfaces that want to show what is configured but absent."""
    # W492 (refutation) - the round's first fix presence-checked only the ENV branch, so a PROMOTED
    # model that had since been uninstalled was still returned as what serves, and /lifecycle asserted
    # "<model> is installed and serves local calls" about a model that is gone. Presence is the same
    # requirement for both branches.
    st = lifecycle_state()
    _present = set(active_local_models())
    promoted = st.get("default_local")
    if promoted and promoted not in set(st.get("retired") or []) and promoted in _present:
        #  W841 (FU-1087) - a promotion that recorded its build holds only while that build is installed
        _then = st.get("default_local_digest")
        if not _then or local_model_digest(promoted) == _then:
            return promoted
    env_name = configured_default_local()
    return env_name if env_name and env_name in _present else None


def configured_default_local() -> Optional[str]:
    """The model NAME configured by OLLAMA_MODEL, whether or not it is installed. Naming what is
    configured is honest; presenting it as what serves is not.

    W2507 (O04, P12.7 clause 1; merged round G20) - THE DEFAULT LOCAL NAME LEFT CODE (as MQ3): no model name is typed
    in code. The Owner names the local model on the machine; a promoted default (GET /api/v1/native-ai/lifecycle)
    serves before it.

    fix481e (the regression G20 made: on a plain machine with a model installed and nothing set, every step fell to
    the floor) - with OLLAMA_MODEL unset, the configured local model is the one the platform CHOOSES FROM WHAT THE
    LOCAL RUNTIME LISTS NOW (installed_fallback_local: the smallest by the size the runtime reports, retired ones
    left out), as W1766 had it before G20: configured, unpromoted and unevaluated, and said so (INSTALLED_UNPROMOTED).
    With nothing installed, or the runtime not read, nothing is configured and this is None. It never counts as
    promoted and never fills a slot: promotion stays a person's act."""
    return _env_model() or installed_fallback_local()


def _env_model() -> Optional[str]:
    """The name OLLAMA_MODEL sets, or None."""
    return (os.getenv("OLLAMA_MODEL") or "").strip() or None


def choose_installed(rows: Any) -> Optional[str]:
    """fix481e - THE ONE RULE FOR WHICH INSTALLED MODEL SERVES WHEN NONE IS NAMED, shared with scripts/demo_backend.py
    so the two cannot drift: of the rows a local runtime lists ({"name", "size"}: its /api/tags rows, or names alone),
    the SMALLEST BY THE SIZE THE RUNTIME REPORTS (a laptop's CPU answers a small model in time, W2708); a row with no
    size comes after every row with one, and ties go by name. No model name is typed here: the answer is always one
    of the names given, or None when none is."""
    got = []
    for r in rows or []:
        name = str((r.get("name") or r.get("model") or "") if isinstance(r, dict) else (r or "")).strip()
        if not name:
            continue
        size = r.get("size") if isinstance(r, dict) else None
        known = isinstance(size, (int, float)) and not isinstance(size, bool) and size >= 0
        got.append((0 if known else 1, size if known else 0, name))
    return min(got)[2] if got else None


def installed_fallback_local() -> Optional[str]:
    """fix481e - the local model chosen from the models the local runtime lists now (choose_installed), retired ones
    left out; None with local models switched off (AI_DISABLE_LOCAL), the runtime not answering, or none installed.
    Read from the same cached list discovery reads (local_models): it adds no read of the runtime."""
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return None
    names = active_local_models()
    sizes = _MODELS_CACHE.get("sizes") or {}
    return choose_installed([{"name": n, "size": sizes.get(n)} for n in names])


def configured_default_source() -> Optional[str]:
    """fix481e - where the configured local name comes from: "OLLAMA_MODEL" (the Owner's setting), "installed" (the
    platform chose it from the installed models, OLLAMA_MODEL unset), or None (nothing is configured)."""
    if _env_model():
        return "OLLAMA_MODEL"
    return "installed" if installed_fallback_local() else None


#  W1766 (merged round M19; FU-1954, P3.32; decision 10 of the assessment, accepted 2026-11-27) - SERVING BY THE
#  CONFIGURED NAME IS SAID AS CONFIGURED AND UNPROMOTED. When nothing is promoted (or the promotion no longer holds),
#  the local model served is the one OLLAMA_MODEL names, and no evaluation of that build is recorded: every provenance
#  block that names it (served_identity) and GET /lifecycle say so, with whether the licence text was read. A name set
#  by configuration stands in for promotion only. A licence family is read from the licence text the runtime holds
#  (LICENCE_FAMILIES: each entry cites what it matched), else "licence text not read" and no family; the runtime's
#  "family" tag is the model family (its architecture), never a licence. Revisited when a local model is installed.
CONFIGURED_UNPROMOTED = "served by configuration (OLLAMA_MODEL), not promoted: no evaluation of this build"
#  fix481e - OLLAMA_MODEL unset: the platform chose the model from those installed (configured_default_local)
INSTALLED_UNPROMOTED = ("served as the installed model the platform chose (OLLAMA_MODEL is unset and none is promoted: "
                        "the smallest the local runtime lists), not promoted: no evaluation of this build")
CONFIGURATION_COVERS = ("a model named by configuration stands in for promotion only: it is not an evaluation of the "
                        "build, and not a reading of its licence")
LICENCE_NOT_READ = "licence text not read"
MODEL_FAMILY_IS_NOT_A_LICENCE = ("the runtime's family tag names the model family (its architecture), not a licence")
LICENCE_FAMILIES = (
    (r"^\s*apache license\b", "Apache License", "the licence text's first line begins 'Apache License'"),
    (r"^\s*mit license\b", "MIT License", "the licence text's first line begins 'MIT License'"),
    (r"^\s*llama 3\.2 community license", "Llama 3.2 Community License",
     "the licence text's first line begins 'LLAMA 3.2 COMMUNITY LICENSE'"),
)


def licence_family(licence: Any) -> Dict[str, Any]:
    """W1766 - the licence family read from the licence text the runtime holds (a described row's "licence": its
    first line), or none: {"licence_read", "licence_family", "licence_family_basis"}. Never from the family tag."""
    import re as _re
    first = licence.get("first_line") if isinstance(licence, dict) else None
    if not isinstance(first, str) or not first.strip():
        return {"licence_read": False, "licence_family": None, "licence_family_basis": LICENCE_NOT_READ}
    for pat, fam, cite in LICENCE_FAMILIES:
        if _re.search(pat, first, _re.I):
            return {"licence_read": True, "licence_family": fam,
                    "licence_family_basis": f"read from the licence text the runtime holds: {cite}"}
    return {"licence_read": True, "licence_family": None,
            "licence_family_basis": ("the licence text the runtime holds was read, and its first line matches no "
                                     "family this platform knows, so no family is named")}


def serving_by_configuration(name: Optional[str], described: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """W1766 - is the local model `name` served by configuration, not promoted? {"served_by_configuration", "basis",
    "covers", "licence_read", "licence_family", "licence_family_basis", "licence_basis"}. When it is, the licence is
    read from the runtime's description of it (`described`, or one /api/show call); when it is not (a promoted
    default, another model named, or nothing served), basis is None and nothing is described."""
    n = str(name or "")
    n = n[:-len(":latest")] if n.endswith(":latest") else n
    conf = configured_default_local()
    st = lifecycle_state()
    promoted = st.get("default_local")
    if not n or n != conf or (promoted and effective_default_local() == promoted):
        return {"served_by_configuration": False, "basis": None, "covers": None, "licence_read": None,
                "licence_family": None, "licence_family_basis": None,
                "licence_basis": ("not served by configuration: a promoted default, another model named, or none "
                                  "served")}
    one = described if isinstance(described, dict) else describe_installed_one(n)
    basis = CONFIGURED_UNPROMOTED if _env_model() else INSTALLED_UNPROMOTED
    return {"served_by_configuration": True, "basis": basis, "covers": CONFIGURATION_COVERS,
            **licence_family(one.get("licence")),
            "licence_basis": (one.get("show_basis") or "the runtime's description of the model, read now")}


def active_local_models() -> List[str]:
    """Discovered local models MINUS retired ones — what default orchestration may draw on.
    (Explicit ollama:<name> routing remains the user's explicit choice, retired or not.)"""
    retired = set(lifecycle_state().get("retired") or [])
    return [m for m in local_models() if m not in retired]


# -- P3.32 (W745) - THE INSTALLED MODELS, DESCRIBED BY THE RUNTIME THAT HOLDS THEM ------------------------------
#  Name, digest, size, parameter size, quantisation, family and format come from the runtime's list (GET
#  /api/tags); the licence text, the parameter count and the capabilities from its description of each model
#  (POST /api/show). NOTHING HERE IS TYPED: a field the runtime does not report is None and is named under
#  `not_reported`, never filled in from what a model of that name usually is. Read at each call and cached
#  nowhere, because a tag can be pulled again to a different build. The runtime is asked to list and to describe;
#  nothing here asks it to pull, push, copy, create or delete a model.
#  Timeouts: 10 s to list and 20 s per description. Measured live on the Owner's machine while this was prepared,
#  a cold list took 4.9 s and a cold description 9.2 s; at 2 s and 5 s the first read came back NOT READ.
_LISTED_FIELDS = ("digest", "size_bytes", "parameter_size", "quantization_level", "family", "format")
_DESCRIBED_FIELDS = ("parameter_count", "capabilities", "licence")


def describe_installed(show: bool = True) -> Dict:
    """The local models as the local runtime describes them, read now. Three outcomes, never folded together:
    READ (each model with the runtime's own fields; an empty list means the runtime holds none), NOT READ because
    the local runtime is disabled here, and NOT READ because it did not answer. Not read is not nothing installed.
    `show=False` lists without describing each model (the candidate register needs only the names)."""
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    base = _ollama_base()
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return {"read": False, "read_at": at, "read_from": None, "models": [],
                "basis": ("NOT READ: AI_DISABLE_LOCAL is set, so the local runtime is not asked. This says "
                          "nothing about what is installed on this machine")}
    try:
        import httpx
        r = httpx.get(f"{base}/api/tags", timeout=10.0)
        if r.status_code != 200:
            raise ValueError(f"HTTP {r.status_code}")
        listed = (r.json() or {}).get("models")
        if not isinstance(listed, list):
            raise ValueError("the answer holds no model list")
    except Exception as e:                                   # noqa: BLE001 - said, never read as an empty list
        return {"read": False, "read_at": at, "read_from": f"{base}/api/tags", "models": [],
                "basis": (f"NOT READ: the local runtime at {base} did not give its model list "
                          f"({e.__class__.__name__}: {str(e)[:80]}). This says nothing about what is installed")}
    models: List[Dict] = []
    for m in listed:
        if not isinstance(m, dict) or not str(m.get("name") or m.get("model") or ""):
            continue
        name = str(m.get("name") or m.get("model"))
        det = m.get("details") if isinstance(m.get("details"), dict) else {}
        size = m.get("size")
        row = {"name": name,
               #  the name this platform routes by: `local_models()` drops a ":latest" tag the same way
               "routing_name": name.split(":")[0] if ":latest" in name else name,
               "digest": m.get("digest") or None,
               "size_bytes": size if isinstance(size, int) and not isinstance(size, bool) else None,
               "parameter_size": det.get("parameter_size") or None,
               "quantization_level": det.get("quantization_level") or None,
               "family": det.get("family") or None,
               "family_is": MODEL_FAMILY_IS_NOT_A_LICENCE,      # W1766 - the tag is the model family, never a licence
               "format": det.get("format") or None,
               "modified_at": m.get("modified_at") or None,
               "parameter_count": None, "capabilities": None, "licence": None,
               "show_read": False,
               "show_basis": None if show else "not asked: this read lists the models and describes none of them"}
        if show:
            row.update(_described(base, name))               # W1203 - the one parse of a description
        row.update(licence_family(row.get("licence")))       # W1766 - from the licence text, never the family tag
        _asked = _LISTED_FIELDS + _DESCRIBED_FIELDS if row["show_read"] else _LISTED_FIELDS
        row["not_reported"] = [f for f in _asked if row.get(f) is None]
        models.append(row)
    return {"read": True, "read_at": at,
            "read_from": f"{base}/api/tags" + (f" and {base}/api/show for each model" if show else ""),
            "models": models,
            "basis": (f"{len(models)} model(s), as the local runtime at {base} "
                      f"{'listed and described' if show else 'listed'} them at {at}. Every field is the runtime's "
                      f"own; a field it did not report is null and named under not_reported, never filled in"
                      + ("" if models else ". The runtime answered and lists no model"))}


#  W1203 (review) - THE MOST OF A DESCRIPTION THIS READS. The runtime is local, but a description is parsed and its
#  licence hashed whole: one over this many bytes is said as not read (never as no licence).
_DESCRIPTION_MAX_BYTES = 32 * 1024 * 1024


def _described(base: str, name: str) -> Dict[str, Any]:
    """W1203 (FU-1852) - ONE model as the local runtime describes it: one /api/show call, parsed into the described
    fields (parameter_count, capabilities, licence) with show_read and show_basis. describe_installed takes each
    model's description from here and describe_installed_one asks for one, so the licence a promotion reads is the
    one the installed list shows. A description that could not be read is said on show_basis: it is not 'no licence'."""
    import hashlib
    row: Dict[str, Any] = {"parameter_count": None, "capabilities": None, "licence": None,
                           "show_read": False, "show_basis": None}
    try:
        import httpx
        s = httpx.post(f"{base}/api/show", json={"model": name}, timeout=20.0)
        if s.status_code != 200:
            raise ValueError(f"HTTP {s.status_code}")
        _body = getattr(s, "content", None)
        if isinstance(_body, (bytes, bytearray)) and len(_body) > _DESCRIPTION_MAX_BYTES:
            raise ValueError(f"the description is {len(_body)} bytes, over the {_DESCRIPTION_MAX_BYTES} this reads")
        sj = s.json() or {}
        info = sj.get("model_info") if isinstance(sj.get("model_info"), dict) else {}
        pc = info.get("general.parameter_count")
        row["parameter_count"] = pc if isinstance(pc, int) and not isinstance(pc, bool) else None
        caps = sj.get("capabilities")
        row["capabilities"] = [str(c) for c in caps] if isinstance(caps, list) and caps else None
        lic = sj.get("license")
        if isinstance(lic, list):                            # W1203 review: text only if every item is text
            lic = "\n".join(lic) if lic and all(isinstance(x, str) for x in lic) else None
        if isinstance(lic, str) and lic.strip():
            row["licence"] = {
                "first_line": next(ln.strip() for ln in lic.splitlines() if ln.strip())[:200],
                "chars": len(lic), "sha256": hashlib.sha256(lic.encode("utf-8")).hexdigest(),
                "basis": ("the licence text the runtime holds for this model: its first line, its length "
                          "and its hash. It is not a reading of what the licence permits")}
        row["show_read"] = True
    except Exception as e:                                   # noqa: BLE001 - said on the row
        row["show_basis"] = (f"the runtime's description of {name} could not be read "
                             f"({e.__class__.__name__}: {str(e)[:80]}), so its licence, parameter count "
                             f"and capabilities are not known")
    return row


def describe_installed_one(name: str) -> Dict[str, Any]:
    """W1203 (FU-1852) - one installed model's description, read now: ONE /api/show call, without describing every
    model. It answers the described fields describe_installed gives that model (licence, parameter_count,
    capabilities, show_read, show_basis), with the name, when it was read and from where. It lists nothing, so the
    listed fields (digest, size and the rest) are not in it. show_read False means the description was not read,
    which says nothing about whether the runtime holds licence text."""
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    base = _ollama_base()
    if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
        return {"name": name, "read_at": at, "read_from": None, "parameter_count": None, "capabilities": None,
                "licence": None, "show_read": False,
                "show_basis": (f"NOT READ: AI_DISABLE_LOCAL is set, so the local runtime is not asked for its "
                               f"description of {name}")}
    return {"name": name, "read_at": at, "read_from": f"{base}/api/show", **_described(base, name)}


# -- P3.32 (W745) - CANDIDATES ARE REGISTERED, NOT DOWNLOADED ---------------------------------------------------
#  Research leads, each with the licence the research named. They live HERE, beside the lifecycle record, and
#  not in that record's file: the file is per machine and untracked, and a lead is a fact the code must carry
#  everywhere. What IS per machine - whether a lead is downloaded and whether it was evaluated - is never written
#  on a lead: `candidate_register` reads both from the runtime's list and the stored records each time it is asked,
#  and whether a lead is the configured default from the configured model name. Registering a lead downloads
#  nothing. Downloading one is the Owner's decision.
CANDIDATE_LEADS_RECORDED = "2026-10-16"
CANDIDATE_LEADS = (
    {"id": "qwen3.5-4b", "name": "Qwen3.5-4B", "licence": "Apache-2.0", "runtime_tag": "qwen3.5:4b-q4_K_M",
     "notes": "multimodal; the runtime library lists its 4-bit build (qwen3.5:4b-q4_K_M) at 3.3 GB"},
    {"id": "qwen3.5-2b", "name": "Qwen3.5-2B", "licence": "Apache-2.0", "runtime_tag": None,
     "notes": "multimodal; about 2B parameters by its name; no file size and no runtime tag were recorded for it"},
    {"id": "qwen3.5-0.8b", "name": "Qwen3.5-0.8B", "licence": "Apache-2.0", "runtime_tag": None,
     "notes": "multimodal; about 0.8B parameters by its name; no file size and no runtime tag were recorded for it"},
    {"id": "qwen3-4b-instruct-2507", "name": "Qwen3-4B-Instruct-2507", "licence": "Apache-2.0", "runtime_tag": None,
     "notes": "about 4B parameters by its name; no file size and no runtime tag were recorded for it"},
    {"id": "phi-4-mini-instruct", "name": "Phi-4-mini-instruct", "licence": "MIT", "runtime_tag": None,
     "notes": "its published model code is custom and needs trust_remote_code to load"},
    {"id": "gemma-4-e2b-it", "name": "Gemma-4-E2B-it", "licence": "Apache-2.0", "runtime_tag": None,
     "notes": ("10.2 GB as published, in one file, with 5.1B parameters in total: a file that size may not fit in "
               "a small machine's memory, so compare it with this machine's memory (GET /api/v1/native-ai/inventory "
               "measures it) before any download")},
    {"id": "qwen2.5-coder-3b", "name": "Qwen2.5-Coder-3B", "licence": "a research-only licence", "runtime_tag": None,
     "notes": "NOT for commercial use: its licence is for research only"},
    {"id": "llama-3.2", "name": "Llama 3.2", "licence": "Llama 3.2 Community License", "runtime_tag": "llama3.2",
     "notes": ("the licence carries attribution and naming duties. An installed build's own licence text is read "
               "from the runtime: GET /api/v1/native-ai/lifecycle/installed")},
)


#  W2507 (O04, P12.7 clause 1; merged round G20) - THE LOCAL MODEL POOL IS KEYED BY SLOT. Each slot is the dated
#  register's entry at the same position (slot n is entry n, as recorded on CANDIDATE_LEADS_RECORDED), with the role the
#  pool gives it and the licence the research named; the slot is the key everywhere a model is named in the tracked tree
#  (the lab's --model, a lead row of the capability register, a promotion's approval), and the names stay in the dated
#  register only (MQ33: no name is added). A slot's runtime tag is read at run time (agentic_core/ai/native/pool.py):
#  the Owner's setting on the machine, else the tag the register recorded, and whether it is installed from the local
#  runtime's list, read then. Registering a slot downloads nothing.
CANDIDATE_SLOT_ROLES = ("local_general", "local_small", "local_tiny", "local_general", "local_general",
                        "local_small", "local_code", "local_general")


def candidate_slots() -> List[Dict[str, Any]]:
    """The pool's slots, one per dated entry, in the register's order: {slot, role, licence_named, recorded_on, entry,
    recorded_runtime_tag}. `entry` is the dated entry's own id (the register's words, never written elsewhere)."""
    if len(CANDIDATE_SLOT_ROLES) != len(CANDIDATE_LEADS):
        raise RuntimeError("every dated entry has one slot role (W2507): the two tuples differ in length")
    return [{"slot": f"lead_model_{i + 1}", "role": role, "licence_named": lead.get("licence"),
             "recorded_on": CANDIDATE_LEADS_RECORDED, "entry": lead.get("id"),
             "recorded_runtime_tag": lead.get("runtime_tag")}
            for i, (lead, role) in enumerate(zip(CANDIDATE_LEADS, CANDIDATE_SLOT_ROLES))]


def _tag_forms(tag) -> set:
    """The names one runtime tag can appear under: a bare name and its ':latest' are the same model."""
    t = str(tag or "").strip()
    if not t:
        return set()
    if t.endswith(":latest"):
        return {t, t[: -len(":latest")]}
    return {t} if ":" in t else {t, f"{t}:latest"}


def candidate_register(installed: Dict, evaluations: List, baselines: List,
                       evaluations_incomplete: Optional[str] = None,
                       baselines_incomplete: Optional[str] = None,
                       configured: Optional[str] = None) -> Dict:
    """Each lead, with DOWNLOADED and EVALUATED read from what is passed in: the runtime's list (from
    `describe_installed`) and the stored evaluation and baseline records; and whether it is the CONFIGURED DEFAULT,
    from the configured model name passed in. Three states each - True, False, or None with the reason it cannot
    be told. A PURE function: the route reads the runtime, the stores and the configuration, and this only
    compares, so every state can be driven."""
    inst = installed if isinstance(installed, dict) else {}
    read = inst.get("read") is True
    present = set()
    for m in inst.get("models") or []:
        if isinstance(m, dict):
            present |= {str(m.get("name") or ""), str(m.get("routing_name") or "")}
    present.discard("")
    evs = [e for e in (evaluations or []) if isinstance(e, dict)]
    bls = [b for b in (baselines or []) if isinstance(b, dict)]
    capped = len(evs) >= EVALUATIONS_KEPT
    cfg_forms = _tag_forms(configured)
    leads = []
    #  G04 (W3001, P15.1) - the three facts are capability_lifecycle's one derivation (model_facts), which derive()
    #  reads too; this register's output is byte-identical to what it was (a guard holds the digest of its cases)
    from agentic_core.capability_lifecycle import model_facts
    for lead in CANDIDATE_LEADS:
        tag = lead.get("runtime_tag")
        forms = _tag_forms(tag)
        named_e = [e for e in evs if str(e.get("model") or "") in forms] if forms else []
        named_b = [b for b in bls if str(b.get("tier") or "") in {f"ollama:{f}" for f in forms}] if forms else []
        f3 = model_facts(forms=forms, tag=tag, read=read, present_names=present, read_at=inst.get("read_at"),
                         read_basis=inst.get("basis"), named_e=named_e, named_b=named_b,
                         incomplete=evaluations_incomplete or baselines_incomplete, capped=capped,
                         cap=EVALUATIONS_KEPT, cfg_forms=cfg_forms, configured=configured)
        (dl, dl_why), (ev, ev_why), (cd, cd_why) = f3["downloaded"], f3["evaluated"], f3["configured_default"]
        dl_word = {True: "downloaded", False: "not downloaded", None: "not known whether downloaded"}[dl]
        ev_word = {True: "evaluated", False: "not evaluated", None: "not known whether evaluated"}[ev]
        leads.append({**lead, "downloaded": dl, "downloaded_basis": dl_why, "evaluated": ev,
                      "evaluated_basis": ev_why, "state": f"{dl_word}, {ev_word}",
                      "configured_default": cd, "configured_default_basis": cd_why,
                      "licence_basis": (f"the licence the research named when the lead was recorded "
                                        f"({CANDIDATE_LEADS_RECORDED}); this platform has not read its text")})
    counts = {"downloaded": sum(1 for x in leads if x["downloaded"] is True),
              "not_downloaded": sum(1 for x in leads if x["downloaded"] is False),
              "not_checked": sum(1 for x in leads if x["downloaded"] is None),
              "evaluated": sum(1 for x in leads if x["evaluated"] is True)}
    return {"leads": leads, "counts": counts, "recorded_on": CANDIDATE_LEADS_RECORDED,
            "download_decision": "Registering a lead downloads nothing. Downloading one is the Owner's decision.",
            "basis": (f"{len(leads)} research lead(s) recorded {CANDIDATE_LEADS_RECORDED}, each with the licence the "
                      f"research named: {counts['downloaded']} downloaded, {counts['not_downloaded']} not "
                      f"downloaded, {counts['not_checked']} not checked; {counts['evaluated']} evaluated. Downloaded "
                      f"is read from the local runtime's list, evaluated from the stored records and the configured "
                      f"default from the configured model name at this call; none of them is written on a lead")}


def _role_model2002(provider: str) -> Dict[str, Any]:
    """W2002 (P7.2) - the runtime role's model on `provider` as the Owner's setting names it now, and where it was read."""
    from agentic_core.ai.model_roles import resolve
    r = resolve("runtime_small", provider)
    return {"model": r["model"], "role": "runtime_small", "model_basis": r["why"]}


class ModelResourceRegistry:
    """Catalogue + in-house-first selection of model resources."""

    def available(self) -> List[Dict]:
        ext = external_allowed()
        discovered = local_models()
        st = lifecycle_state()
        rows = [
            {"name": "native", "kind": "native", "available": True, "is_external": False,
             "note": "Workstation's own structured engine — always available, owned."},
            {"name": "ollama", "kind": "local", "available": ollama_up(), "is_external": False,
             # W492 (FU-183) — `model` is what SERVES (null when nothing is installed);
             # `configured_model` is the name that would be tried. Reporting the second as the first
             # named a model that served nothing while the floor answered every call.
             "model": effective_default_local(), "configured_model": configured_default_local(),
             "local_models": discovered,
             "promoted_default": st.get("default_local"), "retired": st.get("retired") or [],
             "note": "Self-hosted local model(s) — owned capability when running. Route to a specific one "
                     "with model='ollama:<name>'."},
            #  W2002 (P7.2) - the model is the Owner's setting for the runtime role, read now; null when none is named
            #  (then a call is a skip and the floor serves). No model is named in this file.
            {"name": "anthropic", "kind": "external", "available": bool(os.getenv("ANTHROPIC_API_KEY")) and ext,
             "is_external": True, **_role_model2002("anthropic"),
             "note": "Optional accelerant — only with a key AND AI_ALLOW_EXTERNAL=true."},
            {"name": "openai", "kind": "external", "available": bool(os.getenv("OPENAI_API_KEY")) and ext,
             "is_external": True, **_role_model2002("openai"),
             "note": "Optional accelerant — only with a key AND AI_ALLOW_EXTERNAL=true."},
        ]
        return rows

    def select(self, prefer_external: bool = False) -> List[str]:
        """Return resource names to try, IN-HOUSE FIRST (local owned model → native floor →
        external accelerants only if allowed). External is never tried unless explicitly allowed.

        W1507 - A CALLER'S ASK NEVER PUTS AN EXTERNAL AHEAD OF THE OWNED LOCAL MODEL. A caller that asks
        (prefer_external) has the allowed externals after the local model, when it is up, and before the floor; one
        that does not has them after the floor, as before. Until W1507 an ask put them first (`order = externals +
        order`), ahead of a running local model, on the query path."""
        avail = {r["name"]: r for r in self.available()}
        order: List[str] = []
        #  F03 (W1972) - the cached state says down: one fresh check before the call is left to the floor
        if avail["ollama"]["available"] or ollama_recheck():
            order.append("ollama")            # owned, self-hosted, real model — preferred
        # external accelerants only if allowed; placed AFTER owned local always, and before the floor only when asked
        externals = [n for n in ("anthropic", "openai") if avail[n]["available"]]
        #  W2002 (P7.2) - in the Owner's order (WS_PROVIDER_ORDER); one outside it is still listed, and its call is a
        #  skip that says why (model_roles.admit_provider)
        from agentic_core.ai.model_roles import provider_order as _po2002
        _ord2002 = _po2002()["order"]
        externals.sort(key=lambda n: _ord2002.index(n) if n in _ord2002 else len(_ord2002))
        if prefer_external:
            order += externals                # W1507 - after the owned local model, before the floor
        order.append("native")                # the always-available owned floor
        if not prefer_external:
            order += externals                # accelerants last (only if allowed)
        # de-dupe, keep order
        seen, final = set(), []
        for n in order:
            if n not in seen:
                seen.add(n); final.append(n)
        return final


registry = ModelResourceRegistry()
