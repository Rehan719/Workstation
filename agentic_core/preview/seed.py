"""W3400 (G01; P6.21) - THE PREVIEW STORE: its own folder, seeded with made-up people only.

The store (PREVIEW_STORE, else .workstation_preview in the home folder) is never the Owner's real data: the launcher
refuses a folder that is, holds or sits inside a real store (guard.store_refusal) and a folder that already holds
something but is not marked as a preview store (MARKER), so a real folder is never taken for one. Every data root of
the preview process points inside it (folders()), so whatever is written in preview stays there.

`seed` writes the marker and the made-up people (agentic_core.preview.PEOPLE: the Owner as administrator, an adult
learner, and a made-up child under 13 with the Owner as guardian). No account is made in any users store: the people
are a list the preview reads. `seed --fresh` renames the store in use aside beside itself with the date (never deleted)
and seeds a new one.
"""
from __future__ import annotations

import json
import os
import pathlib
import time
from typing import Any, Dict

from agentic_core import preview as _pv

MARKER = "PREVIEW_STORE.json"
PEOPLE_FILE = "preview_people.json"
SUBS = ("data", "projects", "proposals", "synth", "listings", "legal_bundle_empty")
ASIDE = ".set-aside-"
MADE_UP = "Made up for the Owner's local preview: no real person, child, school or account."


class SeedStop(RuntimeError):
    """The store was not seeded, and why (nothing of it was changed)."""


def default_store() -> pathlib.Path:
    return pathlib.Path(os.environ.get("PREVIEW_STORE") or (pathlib.Path.home() / ".workstation_preview")).expanduser()


def folders(store: Any) -> Dict[str, str]:
    """The settings the preview process points at its own store (the data roots; never one of the Owner's switches)."""
    s = pathlib.Path(os.path.realpath(os.path.expanduser(str(store))))
    return {"DATA_DIR": str(s / "data"), "WORKSTATION_DATA_DIR": str(s / "data"),
            "WORKSTATION_UEG_PATH": str(s / "data" / "ueg.json"), "PROJECTS_DIR": str(s / "projects"),
            "PROPOSALS_DIR": str(s / "proposals"), "SYNTHESIS_OUTPUT_DIR": str(s / "synth"),
            "LISTINGS_DIR": str(s / "listings"), "LEGAL_BUNDLE_DIR": str(s / "legal_bundle_empty"),
            "ACH_MESSAGES_DIR": str(s / "data" / "agent_messages"),
            "ACH_REGISTRY_DIR": str(s / "data" / "agent_registry"), "ACH_HANDOFFS_DIR": str(s / "data" / "handoffs")}


def is_preview_store(store: Any) -> bool:
    try:
        d = json.loads((pathlib.Path(store) / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(d, dict) and d.get(_pv.MARK) is True


def unmarked_refusal(store: Any) -> str:
    """'' when the folder is missing, empty or a marked preview store; else why it is not taken for one."""
    p = pathlib.Path(store)
    if not p.exists():
        return ""
    if not p.is_dir():
        return "the preview store's path is a file, not a folder"
    if is_preview_store(p) or not any(p.iterdir()):
        return ""
    return (f"the folder already holds files and is not marked as a preview store ({MARKER}); name an empty folder "
            f"or a preview store")


def set_aside(store: Any) -> str:
    """`seed --fresh`: the store in use renamed aside with the date (never deleted). Returns its new name, or ''."""
    p = pathlib.Path(store)
    if not p.exists():
        return ""
    why = unmarked_refusal(p)
    if why:
        raise SeedStop(why)
    day = time.strftime("%Y-%m-%d", time.gmtime())
    n, dst = 0, p.with_name(p.name + ASIDE + day)
    while dst.exists():
        n += 1
        dst = p.with_name(f"{p.name}{ASIDE}{day}-{n}")
    os.replace(p, dst)
    return dst.name


def people() -> list:
    """The made-up people the preview store holds (no account: a list)."""
    out = []
    for kind in ("owner", "adult", "child"):
        p = dict(_pv.PEOPLE[kind])
        out.append({**p, "said": _pv.VIEW_SAID[kind], "made_up": MADE_UP})
    return out


def seed(store: Any, fresh: bool = False) -> Dict[str, Any]:
    """The preview store made (or kept) with the marker and the made-up people; nothing outside it is written."""
    p = pathlib.Path(store)
    aside = set_aside(p) if fresh else ""
    why = unmarked_refusal(p)
    if why:
        raise SeedStop(why)
    for sub in SUBS:
        (p / sub).mkdir(parents=True, exist_ok=True)
    added = []
    if not is_preview_store(p):
        (p / MARKER).write_text(json.dumps({_pv.MARK: True, "what": "the Owner's local preview store",
                                            "made_up_only": MADE_UP,
                                            "made": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=1),
                                encoding="utf-8")
        added.append("the marker")
    f = p / "data" / PEOPLE_FILE
    if not f.exists():
        f.write_text(json.dumps({"people": people()}, indent=1, ensure_ascii=False), encoding="utf-8")
        added.append("the made-up people")
    return {"store": str(p), "added": added, "set_aside": aside}
