"""G04 (W3002, P15.4) - the engine's local model is named on the machine, never in a tracked file.

MJM_LOCAL_MODEL (else OLLAMA_MODEL) names the local runtime's model; with neither set there is no model to ask, and
each caller's existing fall-back runs (the same as when the runtime does not answer)."""
import os


def local_model_name() -> str:
    """The local model the machine names, or "" when none is named."""
    return (os.environ.get("MJM_LOCAL_MODEL") or os.environ.get("OLLAMA_MODEL") or "").strip()


def require_model(name: str = "") -> str:
    """The model to ask: `name`, else the machine's; refused (an exception the callers already catch) when none."""
    chosen = (name or local_model_name()).strip()
    if not chosen:
        raise RuntimeError("no local model is named on this machine (MJM_LOCAL_MODEL)")
    return chosen
