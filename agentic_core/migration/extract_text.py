"""DOCUMENT TEXT EXTRACTION AS A SEPARATE SERVICE, SWITCH OFF (BM-24, W3125; merged round G60; P16.35).

A Java text-extraction service (the Apache Tika server) is run by the Owner as a separate service, offline, on the
Owner's own machine, never in the product's image, venv or lock (clause 1). The platform reaches it only through the
separate-service kit (agentic_core/adapters/service.py HEAVY_SERVICES["tika"]): plain HTTP to a loopback literal,
recorded fixtures by default, live only while SERVICE_TIKA is exactly "true" (a protected setting, among
contain.SWITCHES, off; clause 3). Installing Java and starting the service is the Owner's act at a Sitting.

A FILE REACHES THE SERVICE ONLY AFTER P16.6'S SCREENS (clause 2). extract() takes a mandate's upload by its id and sends
its bytes only when, read now:
  * the mandate is current and names "read", and the caller is its representative, a person;
  * the upload is in the raw zone: it passed the screens (verdict "pass"), or a person released it (migration.release);
    one held in quarantine, refused by a limit, or erased is never sent;
  * its bytes are the bytes that landed and were screened (their sha256 is the item's);
  * it is one of EXTRACT_KINDS (a document the product's own readers also read).
Only that one file is sent, as a PUT of its bytes to the one named send endpoint; the service is never asked to fetch,
unpack or keep anything (those paths are refused). The text answered is returned, bounded (TEXT_MOST); it passes the
kit's synthetic screen. It is made-up data only (the mandate's synthetic sources). KEPT ONLY WITH ITS UPLOAD (G44a,
FU-2980): keep() writes it in the upload's own folder of the raw zone (raw/files/<item>/extracted.txt), with its count
and digest on the upload's own staging record, so whatever erases the upload erases the text; it is kept nowhere else.

Nothing here calls a model, sets a switch, deletes anything or reaches anything but a loopback literal."""
from __future__ import annotations

import hashlib
import pathlib
from typing import Any, Dict, Optional

from agentic_core.adapters import recorded as R
from agentic_core.adapters import service as SV
from agentic_core.migration import mandate as M

SERVICE = "tika"
SEND = ("PUT", "/rmeta/text")
EXTRACT_KINDS = (".pdf", ".docx")
TEXT_MOST = 1_000_000
#  G151 (FU-2977; read live in CI, 26 Dec 2026): the field the server's release 4.3.0 gives a part's text in. The name from
#  memory ("X-TIKA:content") was not in its answer, and the text read back empty with nothing said
CONTENT = "tk:content"
ROOT = pathlib.Path(__file__).resolve().parents[2]


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def client(*, live: bool = False, host: str = "127.0.0.1", recording: Optional[Dict[str, Any]] = None) -> SV.Client:
    svc = SV.HEAVY_SERVICES[SERVICE]
    if live:
        return SV.Client(svc, live=True, host=host)
    return SV.Client(svc, recording=recording if recording is not None else R.load(ROOT / svc.recording))


def screened_refusal(mandate_id: str, item_id: Any) -> Optional[str]:
    """Why this upload may not be sent to the service now, or None (clause 2)."""
    from agentic_core.migration import staging as ST
    it = ST._read(mandate_id)["items"].get(item_id) if isinstance(item_id, str) else None
    if not isinstance(it, dict):
        return "no such upload"
    if it.get("erased"):
        return "the upload is erased"
    if it.get("zone") != "raw":
        return "the upload is not past the screens: one held in quarantine is never sent (a person's release first)"
    if it.get("verdict") != "pass" and not isinstance(it.get("release"), dict):
        return "the upload neither passed the screens nor was released by a person"
    if str(it.get("ext") or "").lower() not in EXTRACT_KINDS:
        return f"only {', '.join(EXTRACT_KINDS)} uploads are sent for their text"
    p = M.zone_path(mandate_id, "raw", "files", item_id, it["file"])
    if not p.is_file() or ST._sha256(p) != it.get("sha256"):
        return "the upload's bytes are not the bytes that landed and were screened (sha256)"
    return None


def extract(mandate_id: str, item_id: str, cl: SV.Client, *, by: Any) -> Dict[str, Any]:
    """One screened upload's text, from the service (recorded, or live on the Owner's switch)."""
    from agentic_core.migration import staging as ST
    from agentic_core.migration.spec import person_refusal
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    chk = M.check(mandate_id, "read")
    if not chk["allowed"]:
        raise Refused(f"the mandate does not allow this now: {chk['why']}", 409)
    if not isinstance(cl, SV.Client) or cl.svc.name != SERVICE:
        raise Refused("the text is asked only of the text-extraction service's client")
    why = screened_refusal(mandate_id, item_id)
    if why:
        raise Refused(why, 409)
    it = ST._read(mandate_id)["items"][item_id]
    data = M.zone_path(mandate_id, "raw", "files", item_id, it["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != it.get("sha256"):          # read again: what is sent is what was screened
        raise Refused("the upload's bytes changed after the screens", 409)
    try:
        ans = cl.send(SEND[0], SEND[1], raw=data)
    except R.Unrecorded:
        raise Refused("no text was answered for this file: nothing is guessed", 404) from None
    if not isinstance(ans, list) or not all(isinstance(x, dict) for x in ans):
        raise Refused("the service's answer is not a list of parts", 502)
    if not any(CONTENT in x for x in ans):                      # G151: never an empty text for an answer not understood
        raise Refused(f"the service's answer names no text ({CONTENT}): nothing was read", 502)
    text = "\n".join(str(x.get(CONTENT) or "") for x in ans)
    return {"item": item_id, "parts": len(ans), "chars": len(text), "text": text[:TEXT_MOST],
            "cut": len(text) > TEXT_MOST, "data_class": SV.DATA_CLASS}


KEPT_NAME = "extracted.txt"


def keep(mandate_id: str, got: Dict[str, Any], *, by: Any) -> Dict[str, Any]:
    """G44a (FU-2980): an extraction's text kept as a record of the upload's own zone. The upload is read again under
    the staging lock: one erased or moved since is refused, and nothing is kept."""
    import os
    from agentic_core.migration import staging as ST
    item_id = got["item"]
    with ST._lock(mandate_id):
        why = screened_refusal(mandate_id, item_id)
        if why:
            raise Refused(why, 409)
        doc = ST._read(mandate_id)
        folder = M.zone_path(mandate_id, "raw", "files", item_id)
        part = folder / (KEPT_NAME + ".part")
        part.write_bytes(got["text"].encode("utf-8"))
        os.replace(part, folder / KEPT_NAME)            # the whole file, replaced (w1517)
        doc["items"][item_id]["extracted"] = {
            "at": ST._now(), "by": ST._person_of(by), "chars": got["chars"], "cut": got["cut"], "parts": got["parts"],
            "sha256": hashlib.sha256(got["text"].encode("utf-8")).hexdigest()}
        ST._write(mandate_id, doc)
    return {"kept": f"raw/files/{item_id}/{KEPT_NAME}", "sha256": doc["items"][item_id]["extracted"]["sha256"]}
