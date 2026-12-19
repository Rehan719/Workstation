"""W3313 (AP-14, P17.14; merged round G21) - a person's own AG-UI runs on the platform's app: read again from
Last-Event-ID, stopped, re-checked after an interrupt (a person's decision only). The routes are the adapter's
(agentic_core/interop/agui/adapter.py router): each answers the caller's own run log only, and another owner's run,
another entity's and an id that names nothing are one 404. The remote AG-UI endpoint for an outside frontend is the
listener's (interop/agui/remote.py), never mounted in the platform's app."""
from agentic_core.interop.agui.adapter import router

__all__ = ["router"]
