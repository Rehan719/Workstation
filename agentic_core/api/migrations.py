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

ANOTHER PERSON'S MANDATE answers exactly as an unknown id: the same 404, the same body (NOT_FOUND). The id is checked
against ^[0-9a-f-]{36}$ before any path is joined. A platform administrator who is not the representative reaches a
mandate only as a customer entity's records are reached (owner_ids.admin_reach: a current grant of P16.33, logged)."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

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
