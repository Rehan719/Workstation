"""THE MIGRATION MANDATE'S ROUTES (W3129, merged round G08 BM-01; P16.1, P16.2). Versioned envelope
{"api": "migrations/1", ...}; every answer carries the fixed sentence (agentic_core/migration SENTENCE).

  POST /api/v1/migrations                     make a mandate (the caller is its representative)
  GET  /api/v1/migrations/{id}                its versions and events
  POST /api/v1/migrations/{id}/amend          a new version
  POST /api/v1/migrations/{id}/revoke         revocation (queued steps stop at their next check)
  POST /api/v1/migrations/{id}/files/ticket   a one-time upload ticket (15 minutes, the representative's account)
  POST /api/v1/migrations/{id}/files          a body above 1 MB only with a live ticket (agentic_core/body_cap.py);
                                              G16 (BM-04, BM-05): the body lands in the mandate's quarantine zone,
                                              counted, is screened (migration/screens.py) and, when the screens pass
                                              it, read into the raw zone by its reader (migration/staging.py)
  GET  /api/v1/migrations/{id}/staging        G16 (BM-05): counts per zone, each upload's verdict and every object's
                                              inspection (never "empty" for an object not inspected)
  POST /api/v1/migrations/bundles/entity/{vsb_id}       G37 (BM-18, P16.21): the entity's bundle (A08's snapshot
                                              format, one zip), to its owner, or to an administrator under a current
                                              grant on a customer business (logged to the customer)
  POST /api/v1/migrations/bundles/me          G37 (BM-18): the signed-in person's own bundle (access and portability)
  POST /api/v1/migrations/bundles/entity/{vsb_id}/exit  G37 (BM-19, P16.22): the owner's exit: the bundle, then an
                                              appended "exited" state; every record kept; nothing deleted
  POST /api/v1/migrations/bundles/entity/{vsb_id}/reopen  review 1 of G37: an exited business reopened by the current
                                              representative of a current mandate made for it, with a reason
                                              ({mandate_id, reason}); until then a second exit, a new bundle, a restore
                                              into it and new migration work are refused (409)
Each bundle is handed to the person who asked, in the answer, and the server's copy is removed once sent: nothing is
sent anywhere else. A restore is never a route: migration/restore.py, run on the machine into a fresh data root.

ANOTHER PERSON'S MANDATE answers exactly as an unknown id: the same 404, the same body (NOT_FOUND). The id is checked
against ^[0-9a-f-]{36}$ before any path is joined. A platform administrator who is not the representative reaches a
mandate only as a customer entity's records are reached (owner_ids.admin_reach: a current grant of P16.33, logged)."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/migrations", tags=["Migration (P16)"])
NOT_FOUND = "No such mandate."
NAME_HEADER = "x-file-name"


def _missing() -> HTTPException:
    return HTTPException(status_code=404, detail=NOT_FOUND)


def _refused(e: Exception, user: Any = None, mandate_id: Any = None) -> HTTPException:
    from agentic_core.migration import mandate as M
    status = getattr(e, "status", 422)
    if status == 404:
        return _missing()
    #  review 1 of G08 - a rewritten record is said only to its own representative; anyone else meets the unknown id
    if isinstance(e, M.VersionRewritten) and mandate_id is not None and not M.rewritten_is_theirs(user, mandate_id):
        return _missing()
    return HTTPException(status_code=status, detail=str(e))


def _readable(user: Any, mandate_id: str, op: str) -> Dict[str, Any]:
    """The mandate when the caller is its representative, or an administrator a current grant lets in; else the 404 an
    unknown id gets."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import mandate as M
    if not M.valid_id(mandate_id):
        raise _missing()
    try:
        rec = M.current(mandate_id)
    except M.VersionRewritten as e:
        raise _refused(e, user, mandate_id) from None
    if rec is None:
        raise _missing()
    if M.is_representative(user, rec):
        return rec
    ent = M.entity_of(rec)
    if ent and owner_ids.customer_entity_of(ent) and owner_ids.admin_reach(user, ent, "migration_mandate", op):
        return rec
    raise _missing()


def _bundle_answer(made: Dict[str, Any], tasks: BackgroundTasks,
                   extra: Optional[Dict[str, Any]] = None) -> FileResponse:
    """The bundle to the person who asked: the zip in the answer, its id and digest in headers; the server's copy is
    removed once sent (a background task), so no bundle is held past its download."""
    import os
    path = str(made["path"])

    def _gone() -> None:
        try:
            os.unlink(path)
        except OSError:
            pass
    b = made["manifest"]["bundle"]
    headers = {"x-bundle-id": str(made["bundle_id"]), "x-bundle-digest": str(b["manifest_digest"]),
               "x-bundle-format": str(made["manifest"]["format"])}
    if extra:
        headers.update({k: str(v) for k, v in extra.items()})
    tasks.add_task(_gone)
    return FileResponse(path, media_type="application/zip", filename=f"{made['bundle_id']}.zip", headers=headers)


def _bundle_refused(e: Exception) -> HTTPException:
    status = getattr(e, "status", 422)
    if status == 404:
        return HTTPException(status_code=404, detail="No such entity.")
    return HTTPException(status_code=status, detail=str(e))


@router.post("/bundles/me")
async def my_bundle(tasks: BackgroundTasks, user: dict | None = Depends(get_current_user)) -> FileResponse:
    """G37 (BM-18, P16.21): the signed-in person's own bundle: every record bound to their account id or name, found
    by walking the retention register, so it reaches everything erasure reaches."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import bundle as B
    why = owner_ids.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    try:
        made = B.export({"person": owner_ids.account_id_of(user) if isinstance(user, dict) else None}, by=user)
    except B.Refused as e:
        raise _bundle_refused(e) from None
    return _bundle_answer(made, tasks)


@router.post("/bundles/entity/{vsb_id}")
async def entity_bundle(vsb_id: str, tasks: BackgroundTasks,
                        user: dict | None = Depends(get_current_user)) -> FileResponse:
    """G37 (BM-18, P16.21): an entity's bundle, to its owner, or to an administrator under a current grant on a
    customer business (owner_ids.admin_reach: read, logged to the customer); anyone else meets 404."""
    from agentic_core.migration import bundle as B
    try:
        made = B.export({"entity": vsb_id}, by=user)
    except B.Refused as e:
        raise _bundle_refused(e) from None
    return _bundle_answer(made, tasks)


@router.post("/bundles/entity/{vsb_id}/exit")
async def exit_entity(vsb_id: str, tasks: BackgroundTasks,
                      user: dict | None = Depends(get_current_user)) -> FileResponse:
    """G37 (BM-19, P16.22): the owner leaves: the bundle, then an appended "exited" state; every record stays
    (decision 19), personal data is erased only on the erasure drill's path, and no entity is deleted."""
    from agentic_core.migration import bundle as B
    try:
        out = B.exit_entity(vsb_id, by=user)
    except B.Refused as e:
        raise _bundle_refused(e) from None
    return _bundle_answer(out, tasks, {"x-entity-state": out["state"]["state"]})


@router.post("/bundles/entity/{vsb_id}/reopen")
async def reopen_entity(vsb_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """Review 1 of G37: an exited business is reopened only by a person with authority under its mandate (the current
    representative of a current mandate made for it), with a reason: an appended "reopened" state, nothing removed.
    Anyone else, and a mandate of another business, meet the unknown id's 404."""
    from agentic_core.migration import mandate as M
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="the body is {mandate_id, reason}")
    try:
        state = M.reopen(vsb_id, by=user, mandate_id=body.get("mandate_id"), reason=body.get("reason"))
    except M.Refused as e:
        if getattr(e, "status", 422) == 404:
            raise HTTPException(status_code=404, detail="No such entity.") from None
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    from agentic_core.migration import SENTENCE
    return {"api": M.API, "vsb_id": vsb_id, "state": state, "sentence": SENTENCE}


@router.post("")
async def make_mandate(body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.migration import mandate as M
    try:
        rec = M.make(body, by=user)
    except M.Refused as e:
        raise _refused(e) from None
    return M.answer(rec)


@router.get("/{mandate_id}")
async def read_mandate(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.migration import mandate as M
    return M.answer(_readable(user, mandate_id, "read"))


@router.post("/{mandate_id}/amend")
async def amend_mandate(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.migration import mandate as M
    if not M.valid_id(mandate_id):
        raise _missing()
    try:
        rec = M.amend(mandate_id, body, by=user)
    except M.Refused as e:
        raise _refused(e, user, mandate_id) from None
    return M.answer(rec)


@router.post("/{mandate_id}/revoke")
async def revoke_mandate(mandate_id: str, body: Optional[Dict[str, Any]] = None,
                         user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.migration import mandate as M
    if not M.valid_id(mandate_id):
        raise _missing()
    try:
        rec = M.revoke(mandate_id, by=user, reason=str((body or {}).get("reason") or ""))
    except M.Refused as e:
        raise _refused(e, user, mandate_id) from None
    return M.answer(rec)


@router.post("/{mandate_id}/files/ticket")
async def upload_ticket(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.auth import owner_ids
    from agentic_core.migration import SENTENCE, mandate as M, tickets
    if not M.valid_id(mandate_id):
        raise _missing()
    why = owner_ids.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    try:
        rec = M.current(mandate_id)
    except M.VersionRewritten as e:
        raise _refused(e, user, mandate_id) from None
    if rec is None or not M.is_representative(user, rec):
        raise _missing()
    out = tickets.issue(mandate_id, owner_ids.account_id_of(user) if isinstance(user, dict) else None)
    return {"api": M.API, **out, "sentence": SENTENCE}


@router.post("/{mandate_id}/files")
async def upload_file(mandate_id: str, request: Request, user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.auth import owner_ids
    from agentic_core.migration import SENTENCE, mandate as M, tickets
    if not M.valid_id(mandate_id):
        raise _missing()
    try:
        rec = M.current(mandate_id)
    except M.VersionRewritten as e:
        raise _refused(e, user, mandate_id) from None
    if rec is None or not M.is_representative(user, rec):
        raise _missing()
    ticket = request.headers.get(tickets.HEADER)
    if ticket is not None:
        why = tickets.consume(ticket, mandate_id, owner_ids.account_id_of(user) if isinstance(user, dict) else None)
        if why:
            raise HTTPException(status_code=403, detail=why)
    from agentic_core.migration import staging
    try:
        item_id, path = staging.new_upload(mandate_id)
    except staging.Refused as e:
        raise _refused(e, user, mandate_id) from None
    n = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "wb") as f:                     # counted as it lands; never more than the upload cap
            async for chunk in request.stream():
                n += len(chunk)
                if n > tickets.MIGRATION_UPLOAD_CAP:
                    f.truncate(0)
                    raise HTTPException(status_code=413, detail="the upload is larger than the migration upload cap")
                f.write(chunk)
    except BaseException:
        #  review 2 of G16: a body refused or cut off mid-stream leaves no part-written file in quarantine
        try:
            path.unlink()
        except OSError:
            pass
        raise
    try:
        item = staging.land(mandate_id, item_id, request.headers.get(NAME_HEADER) or "", by=user)
    except staging.Refused as e:
        raise _refused(e, user, mandate_id) from None
    return {"api": M.API, "mandate_id": mandate_id, "received_bytes": n, "kept": True, "item": item,
            "ticket_used": ticket is not None, "sentence": SENTENCE}


@router.get("/{mandate_id}/staging")
async def read_staging(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """The mandate's zones, reached only as a customer entity's records are (P16.7, P16.4)."""
    from agentic_core.migration import SENTENCE, mandate as M, staging
    _readable(user, mandate_id, "read")
    return {"api": M.API, "mandate_id": mandate_id, **staging.summary(mandate_id), "sentence": SENTENCE}
