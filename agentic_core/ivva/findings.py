"""A CHECK'S FINDINGS BECOME ROWS AND QMS RECORDS (G119a, P18.12 clause 5; FU-3201).

Each finding is filed through the ONE row writer, `python scripts/followups.py add` (never by hand, never by writing
docs/FOLLOWUPS.json here), as an OPEN row whose text says it was found by IVVA, by which check and seat, its evidence
class (E0-E7) and the exact commit it measured, and that it is NOT INDEPENDENTLY VERIFIED unless its class is E4 or
above; then a QMS nonconformity record (agentic_core/vbs/qms.py open_ivva_finding) citing the row. The row writer runs
with WORKSTATION_IVVA_RUN set, under which it refuses every act but `add` (a close, a drop, a reopen, a reslot): IVVA
sets no status but open, and never closes its own finding or any row. The owning role closes it; IVVA re-verifies on
the fix's landing (G119b).

This module runs only in IVVA's worker (agentic_core/ivva/worker.py, the Owner's command on a development machine): the
server never runs the row writer.

A finding without its commit (40 hexadecimal characters), with a class outside E0-E7, or from a check not registered is
refused here and nothing is written. The same finding (its check and its title) found again while its row is open cites
that row and files nothing new. At most FILE_CAP findings are filed in one run; the rest are counted and said.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import Any, Dict, Optional

from agentic_core.ivva import checks as C
from agentic_core.ivva.evidence import CLASSES, COMMIT, MODEL_NONE, NOT_INDEPENDENT, verified_word  # noqa: F401
FILE_CAP = 5
RUN_ENV = "WORKSTATION_IVVA_RUN"           # the row writer refuses every act but add while this is set
ADD_SECONDS = 180
FALLBACK_SLOT = "P18.12"
#  Wave 4 batch E landing (W3469) - P18.12 is DONE, and the row writer refuses a row on a done item: a finding the
#  router names no item for rides the first of these still open (the agency's item, then its evidence item P18.13,
#  then the final audit's gate item P5.22), and with none open waits on the Owner (OWNER)
FALLBACK_SLOTS = (FALLBACK_SLOT, "P18.13", "P5.22", "OWNER")


class FindingRefused(ValueError):
    """A finding not filed, and why; nothing was written."""


def key_of(check_id: str, title: str) -> str:
    return hashlib.sha256(f"{check_id}\n{title}".encode("utf-8")).hexdigest()[:16]


def rows_root() -> pathlib.Path:
    """The repository whose register the row writer writes (WORKSTATION_FOLLOWUPS_ROOT, as the writer reads it)."""
    return pathlib.Path(os.environ.get("WORKSTATION_FOLLOWUPS_ROOT") or C.ROOT)


def _open_row_with(key: str) -> Optional[str]:
    p = rows_root() / "docs" / "FOLLOWUPS.json"
    try:
        items = json.loads(p.read_text(encoding="utf-8")).get("items") or []
    except (OSError, ValueError):
        return None
    for r in items:
        if isinstance(r, dict) and r.get("status") == "open" and f"ivva-key:{key}" in str(r.get("why") or ""):
            return str(r.get("id"))
    return None


def _add(args: list, run_id: str) -> subprocess.CompletedProcess:
    writer = C.ROOT / "scripts" / "followups.py"
    if not writer.is_file():
        raise FindingRefused("the row writer (scripts/followups.py) is not on this machine, so no row was filed")
    env = {**os.environ, RUN_ENV: run_id}
    return subprocess.run([sys.executable, str(writer), "add", *args], cwd=str(C.ROOT), env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=ADD_SECONDS)


def file_finding(run_id: str, check_id: str, finding: Dict[str, Any], commit: Any, cls: Any) -> Dict[str, Any]:
    """One finding filed: {key, row, qms, class, commit, verified, new}. Raises FindingRefused (nothing written)."""
    if not C.registered(check_id):
        raise FindingRefused(f"{check_id!r} is not a registered IVVA check; nothing was filed")
    if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise FindingRefused("a finding carries the exact commit it measured (40 hexadecimal characters); this one "
                             "carries none, so nothing was filed")
    if cls not in CLASSES:
        raise FindingRefused(f"a finding's evidence class is one of E0-E7, not {cls!r}; nothing was filed")
    title = " ".join(str((finding or {}).get("title") or "").split())[:200]
    if not title:
        raise FindingRefused("a finding says what was found; this one is empty, so nothing was filed")
    detail = " ".join(str((finding or {}).get("detail") or "").split())[:600]
    spec = C.CHECKS[check_id]
    key = key_of(check_id, title)
    said = verified_word(cls)
    row = _open_row_with(key)
    new = row is None
    if new:
        why = (f"Found by IVVA (G119a, P18.12): check {check_id} ({spec['what']}), played by the seat "
               f"{spec['seat']}, at commit {commit}. Evidence class {cls}; {said}"
               + (" (no reproduction, calibration or outside review: E4 or above)" if said == NOT_INDEPENDENT else "")
               + f". What it found: {detail or title}. {MODEL_NONE[0].upper() + MODEL_NONE[1:]}. The owning role remedies and closes this row; IVVA sets no "
                 f"status but open, never closes it, and re-verifies it on the fix's landing (G119b). "
                 f"ivva-key:{key} ivva-run:{run_id}")
        base = ["--title", f"IVVA {check_id}: {title}"[:200], "--why", why,
                "--source", f"IVVA check {check_id} (run {run_id})", "--severity", "medium", "--tier", "2"]
        done = _add(base, run_id)
        for slot in FALLBACK_SLOTS:
            if done.returncode == 0 and re.search(r"added (FU-\d+)", done.stdout or ""):
                break
            done = _add(base + ["--slot", slot, "--slot-source",
                                "found by IVVA; the router named no item for it, so it rides the agency's own item "
                                "(or, that one done, the next open item of IVVA's) until the owning role takes it"],
                        run_id)
        m = re.search(r"added (FU-\d+)", done.stdout or "")
        if done.returncode != 0 or not m:
            raise FindingRefused("the row writer refused the finding: "
                                 + ((done.stdout or "") + (done.stderr or "")).strip()[-300:])
        row = m.group(1)
    from agentic_core.vbs.registry import qms
    rec = qms.open_ivva_finding(row=row, check=check_id, seat=spec["seat"], commit=commit, evidence_class=cls,
                                title=title, run_id=run_id, verified=said, model=MODEL_NONE)
    return {"key": key, "row": row, "qms": rec.get("id"), "class": cls, "commit": commit, "verified": said,
            "new": new, "title": title, "model": MODEL_NONE}
