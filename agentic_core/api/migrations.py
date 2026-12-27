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
  POST /api/v1/migrations/{id}/blueprint      G38 (BM-10, P16.13): a new version of the blueprint (its digest binds its
                                              approvals; a change voids them), by the representative
  POST /api/v1/migrations/{id}/blueprint/approve  G38 (BM-10): a person's approval of exactly the current digest
                                              ({digest}, typed back); any other digest is refused (409)
  POST /api/v1/migrations/{id}/assimilate     G38 (BM-11, P16.14): validated records of one object type written into
                                              the restricted customer entity through each store's own writer
                                              ({object_type, source_refs, vsb_id?}), by the representative
  GET  /api/v1/migrations/{id}/views          G38 (BM-11): the three views (as is, verified current, proposed to be)
  GET  /api/v1/migrations/centre              G41 (BM-20, P16.23): the one Centre page's Migration tab: the mandates the
                                              caller represents, each with its entry choice (new or established)
  GET  /api/v1/migrations/{id}/centre         G41 (BM-20): the Command Centre's computed state (migration/centre.py):
                                              the ten steps and the five levels three-valued with their basis, the
                                              panels, imported identifiers fenced; no percentage or single score.
                                              Both are held (H66, the one Centre page) for the review accounts
  G87 (P16.23; FU-2640, FU-2713, FU-2730, FU-2743, FU-2973): the representative's acts and views on the Command
  Centre, every one held with the page (H66) and entered through _g87_enter (a person; the hold; the mandate's reach,
  another's id the unknown id's 404; an act the current representative's, an administrator under a grant reads only):
  GET  /{id}/approvals, POST /{id}/approvals/{cca_id}/decide   Change Control's waiting migration approvals; a MEDIUM
                                              step decided by the representative, the payload's digest typed back
  POST /{id}/approvals/{cca_id}/take-back     G194 (FU-3581): the representative's own yes taken back before the act
  POST /{id}/release, /{id}/crosswalk/decide, /{id}/spec/accept, /{id}/spec/run
  GET  /{id}/authority, /{id}/fidelity, /{id}/fidelity/{ledger_id}/lineage, /{id}/equivalence (never ordered by a
                                              measure); POST /{id}/authority/{register|plan|advance|revert},
                                              /{id}/fidelity/account, /{id}/fidelity/reconcile,
                                              /{id}/equivalence/{propose|decide}, /{id}/sources/sql/resume
  G99 (P16.23; W3446): POST /{id}/approvals (FU-3040: the representative files their own step's or upload's approval
                                              request, its kind and arguments read from the mandate's own record; nothing
                                              is decided by filing), /{id}/files/charset (FU-3041: the charset of an
                                              upload read under a guess, stated by a person), /{id}/sources/resume
                                              (FU-3044: a paused source, by the id the page was given)
  G195 (FU-3530): POST /{id}/sources/pull     (one source the mandate names, read by its representative; off with the pull switch)
  G44a (P16.23, P16.25): GET /{id}/finance, POST /{id}/finance/{read|import|reconcile|propose|decide|review} (FU-2749);
  GET  /{id}/products, POST /{id}/products/{run|roundtrip}, GET /{id}/products/{run_id}/table (FU-2849);
  GET  /{id}/readers, POST /{id}/readers/{person|record} (FU-2815: a person names who reads what was imported);
  POST /{id}/crosswalk/confirm (P16.25: a person checked one imported record against its source);
  GET  /{id}/tools, POST /{id}/tools/{changes|text|process|profile} (FU-2980: each behind its own switch, off)
  GET  /bundles/terms                         the fixed sentences the page shows beside export, exit and a person's own
                                              bundle (each bundle's answer carries its statement and omissions)
Each bundle is handed to the person who asked, in the answer, and the server's copy is removed once sent: nothing is
sent anywhere else. A restore is never a route: migration/restore.py, run on the machine into a fresh data root.

ANOTHER PERSON'S MANDATE answers exactly as an unknown id: the same 404, the same body (NOT_FOUND). The id is checked
against ^[0-9a-f-]{36}$ before any path is joined. A platform administrator who is not the representative reaches a
mandate only as a customer entity's records are reached (owner_ids.admin_reach: a current grant of P16.33, logged)."""
from __future__ import annotations

import contextlib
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
               "x-bundle-format": str(made["manifest"]["format"]),
               #  G87 (FU-2743): the page shows the fixed statement and every omission with its reason (ASCII JSON)
               "x-bundle-statement": str(b.get("statement") or ""),
               "x-bundle-omitted": _omitted_header(made["manifest"].get("omitted") or [])}
    if extra:
        headers.update({k: str(v) for k, v in extra.items()})
    tasks.add_task(_gone)
    return FileResponse(path, media_type="application/zip", filename=f"{made['bundle_id']}.zip", headers=headers)


OMITTED_ROWS_MOST = 40


def _omitted_header(rows: Any) -> str:
    """G87 (FU-2743): a bundle's omissions for the page, as ASCII JSON ({path, why, count} each, the first
    OMITTED_ROWS_MOST, and how many more): the manifest in the zip holds them all."""
    import json
    rows = [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
    shown = [{"path": str(r.get("path"))[:120], "why": str(r.get("why"))[:300], "count": r.get("count")}
             for r in rows[:OMITTED_ROWS_MOST]]
    return json.dumps({"rows": shown, "more": max(0, len(rows) - len(shown))}, ensure_ascii=True)


def _bundle_refused(e: Exception) -> HTTPException:
    status = getattr(e, "status", 422)
    if status == 404:
        return HTTPException(status_code=404, detail="No such entity.")
    return HTTPException(status_code=status, detail=str(e))


@router.post("/bundles/me")
async def my_bundle(tasks: BackgroundTasks, user: dict | None = Depends(get_current_user)) -> FileResponse:
    """G37 (BM-18, P16.21): the signed-in person's own bundle: from each store a rule names, the rows and the fields that
    are theirs (FU-3515); every other kind of record is said in its manifest, with why and how to ask for it."""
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


# ── merged round G41 (BM-20 W3121; P16.23): the Command Centre's reads, held for the review accounts (H66) ─────
CENTRE_HOLD = "H66"
CENTRE_HELD = ("held: the one Centre page is shown to the review accounts only while its hold stands "
               "(docs/HOLDS_REGISTER.json)")


def _centre_hold(user: Any) -> None:
    from agentic_core import holds
    if not holds.is_open("H66", user):              # CENTRE_HOLD
        raise HTTPException(status_code=423, detail=CENTRE_HELD)


@router.get("/centre")
async def centre_mine(user: dict | None = Depends(get_current_user)) -> dict:
    """BM-20: the mandates the caller represents (ids, entry choice, state); a machine is refused."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import centre as CC
    why = owner_ids.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    _centre_hold(user)
    return CC.mine(user)


@router.get("/{mandate_id}/centre")
async def centre_status(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """BM-20: one mandate's computed state, to its representative (or an administrator under a current grant,
    logged); anyone else meets the unknown id's 404."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import centre as CC, crosswalk as XW
    why = owner_ids.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    _centre_hold(user)                               # before any id is read: a shut hold answers every id alike
    if not _valid_mandate_id(mandate_id):
        raise _missing()
    try:
        return CC.status(mandate_id, user)
    except XW.Refused as e:
        raise _g38_refused(e, user, mandate_id) from None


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


# ── merged round G38 (BM-10 W3111, BM-11 W3112; P16.13, P16.14) ─────────────────────────────────────────────────────

def _g38_refused(e: Exception, user: Any, mandate_id: str) -> HTTPException:
    status = getattr(e, "status", 422)
    if status == 404:
        return _missing()
    return HTTPException(status_code=status, detail=str(e))


@router.post("/{mandate_id}/blueprint")
async def propose_blueprint(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)
                            ) -> dict:
    """BM-10: a new version of the blueprint, by the mandate's representative (a person); every approval of an earlier
    digest is voided. Anyone else meets the unknown id."""
    from agentic_core.migration import SENTENCE, blueprint as BP
    try:
        out = BP.propose(mandate_id, body, by=user)
    except (BP.Refused, BP.M.Refused) as e:
        raise _g38_refused(e, user, mandate_id) from None
    return {**out, "mandate_id": mandate_id, "sentence": SENTENCE}


@router.post("/{mandate_id}/blueprint/approve")
async def approve_blueprint(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)
                            ) -> dict:
    """BM-10: a person approves exactly the current digest ({digest}, typed back)."""
    from agentic_core.migration import SENTENCE, blueprint as BP
    try:
        out = BP.approve(mandate_id, (body or {}).get("digest") if isinstance(body, dict) else None, by=user)
    except (BP.Refused, BP.M.Refused) as e:
        raise _g38_refused(e, user, mandate_id) from None
    return {**out, "mandate_id": mandate_id, "sentence": SENTENCE}


@router.post("/{mandate_id}/assimilate")
async def assimilate_records(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)
                             ) -> dict:
    """BM-11: validated records of one object type assimilated into the restricted customer entity, by the mandate's
    representative (a person), each through its store's own writer; a refused record is listed with its reason."""
    from agentic_core.migration import assimilate as AS
    b = body if isinstance(body, dict) else {}
    extra = sorted(set(b) - {"object_type", "source_refs", "vsb_id"})
    if extra:
        raise HTTPException(status_code=422, detail="the body is {object_type, source_refs, vsb_id?}")
    try:
        return AS.batch(mandate_id, b.get("object_type"), b.get("source_refs"), by=user, vsb_id=b.get("vsb_id"))
    except AS.Refused as e:
        raise _g38_refused(e, user, mandate_id) from None


@router.get("/{mandate_id}/views")
async def assimilation_views(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """BM-11: the three views, to the representative (or an administrator under a current grant, logged)."""
    from agentic_core.migration import SENTENCE, assimilate as AS, blueprint as BP, crosswalk as XW
    if not _valid_mandate_id(mandate_id):
        raise _missing()
    try:
        out = AS.views(mandate_id, user)
    except (XW.Refused, AS.Refused) as e:
        raise _g38_refused(e, user, mandate_id) from None
    return {**out, "blueprint": BP.view(mandate_id), "sentence": SENTENCE}


def _valid_mandate_id(mandate_id: Any) -> bool:
    from agentic_core.migration import mandate as M
    return M.valid_id(mandate_id)



# ── merged round G87 (FU-2640, FU-2713, FU-2730, FU-2973; P16.23): the representative's acts on the Command Centre ───
#  Each route below is the Command Centre's (the one Centre page, held: H66) and so stays behind its hold. An ACT is the
#  mandate's current representative's, a person (spec.person_refusal: never a model, a loop principal, the biobus, an
#  MCP client or a key): another person, and an administrator without a current grant, meet the unknown id's 404 (as
#  crosswalk.reach answers); an administrator under a grant reads, and is refused an act (403). A VIEW is reached as
#  crosswalk.reach allows. The library functions each route calls check the person and the mandate again themselves.
REP_ONLY = "the mandate's representative acts here; an administrator under a grant reads only"


def _g87_refused(e: Exception) -> HTTPException:
    status = getattr(e, "status", 422)
    if status == 404:
        return _missing()
    return HTTPException(status_code=status, detail=str(e))


def _g87_enter(user: Any, mandate_id: str, act: bool) -> Dict[str, Any]:
    """A person (403 otherwise), the hold (423), a well-formed id, then the mandate's reach (404 as unknown); for an act,
    the current representative (403 for an administrator under a grant)."""
    from agentic_core.migration import crosswalk as XW, mandate as M, spec as S
    why = S.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    _centre_hold(user)
    if not _valid_mandate_id(mandate_id):
        raise _missing()
    try:
        rec = XW.reach(mandate_id, user, "write" if act else "read", kind="migration_mandate")
    except XW.Refused as e:
        raise _g87_refused(e) from None
    if act and not M.is_representative(user, rec):
        raise HTTPException(status_code=403, detail=REP_ONLY)
    return rec


@contextlib.contextmanager
def _kept_or_said():
    """G180 review 2 - a full disk or a store that is not read whole, said. Each act under it makes one write, whole or not at
    all, as its last step, so a failure of it changed nothing; the person was told only that "the cause is not established"
    and could not know whether a join that cannot be undone had been made."""
    from agentic_core.config import StoreUnavailable
    try:
        yield
    except (OSError, StoreUnavailable):
        raise HTTPException(status_code=503, detail=(
            "The record could not be read or written whole, so nothing was changed and no agreement was used up. Try "
            "again; if this is said again, tell the platform's administrator.")) from None


def _body(body: Any, allowed: set, required: set) -> Dict[str, Any]:
    b = body if isinstance(body, dict) else {}
    extra = sorted(set(b) - allowed)
    missing = sorted(required - set(b))
    if extra or missing:
        raise HTTPException(status_code=422, detail=f"the body is {{{', '.join(sorted(allowed))}}}; "
                                                    f"{', '.join(sorted(required))} required")
    return b


def _said(mandate_id: str, out: Any, key: str = "result") -> dict:
    from agentic_core.migration import SENTENCE, mandate as M
    return {"api": M.API, "mandate_id": mandate_id, key: out, "sentence": SENTENCE}


# FU-2640 and FU-2973 - the approvals waiting in Change Control, and the representative's own MEDIUM decision
@router.get("/{mandate_id}/approvals")
async def mandate_approvals(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """The Change Control migration approvals bound to this mandate and not yet decided (ids, kind, tier, digest)."""
    from agentic_core.migration import centre as CC
    _g87_enter(user, mandate_id, act=False)
    return _said(mandate_id, CC.pending(mandate_id, user), "approvals")


@router.post("/{mandate_id}/approvals")
async def file_approval(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """G99 (FU-3040): the representative files the approval REQUEST of one of their own mandate's acts, from a signed-in
    session: {step_id} an A2 step of the plan (its own kind, MEDIUM or HIGH, bound to its digest), or {item_id} an upload
    held in quarantine (migration.release, bound to its sha256); G164 (FU-3454): {function, direction} one function's
    cutover, forward or revert, bound to its object types' fences now, or {vsb_id} a restricted business's activation,
    bound to its approved blueprint's digest. The kind and the arguments are read from the mandate's
    record, never typed. Filing decides nothing: a MEDIUM step is then decided with its digest typed back; a cutover or an
    activation by them AND the Board (the Owner's ruling of 26 Dec 2026, "Both must agree"); a step that puts right a
    sensitive record, or {exception_id, ws_id} a person's record joined to an existing one, is theirs to file only where one
    administrator alone could confirm it (G180: whoever files it decides neither side otherwise). The same request waiting already is answered as it stands, never filed twice."""
    import datetime
    from agentic_core.api import change_control as CCA
    from agentic_core.auth.core import auth_enabled, request_owner_id
    from agentic_core.migration import authority as AU, crosswalk as XW, execute as X, mandate as M, staging as ST
    from agentic_core.ops import approvals as A
    b = _body(body, {"step_id", "item_id", "function", "direction", "vsb_id", "exception_id", "ws_id"}, set())
    if set(b) not in ({"step_id"}, {"item_id"}, {"function", "direction"}, {"vsb_id"}, {"exception_id", "ws_id"}):
        raise HTTPException(status_code=422, detail="the body is {step_id}, {item_id}, {function, direction}, {vsb_id} or "
                                                    "{exception_id, ws_id}, one of them")
    rec = _g87_enter(user, mandate_id, act=True)
    if not auth_enabled() or not isinstance(user, dict):
        raise HTTPException(status_code=403, detail="a representative files a request at a signed-in session")
    gone = M.lapsed(rec)
    if gone:
        raise HTTPException(status_code=409, detail=f"{gone}: nothing is filed for it")
    if "step_id" in b:
        st = (X.state(mandate_id).get("steps") or {}).get(b["step_id"]) if isinstance(b["step_id"], str) else None
        if not isinstance(st, dict) or st.get("autonomy") != "A2":
            raise HTTPException(status_code=404, detail="No such step waiting on an approval.")
        if st.get("state") not in ("planned", "blocked", "stopped_by_authority"):
            raise HTTPException(status_code=409, detail=f"the step is {st.get('state')}: it waits on no approval")
        kind, args = st["kind"], X.execution_args(mandate_id, st)
    elif "exception_id" in b:                               # review 1 of G180: asked for here where one administrator is
        x = XW.to_put_right(mandate_id, XW.merge_args(b["exception_id"], b["ws_id"]), user)
        if x is None:
            raise HTTPException(status_code=404, detail="No such open exception with that existing record.")
        if x["join"].get("object_type") not in XW.PEOPLE:
            raise HTTPException(status_code=409, detail="only a person's record needs an approval to be joined; decide this "
                                                        "one yourself")
        kind, args = X.FILED_APART[0], XW.merge_args(b["exception_id"], b["ws_id"])
    elif "item_id" not in b:                                # G164 (FU-3454)
        try:
            kind, args = (X.ACTIVATE_KIND, X.activation_request(mandate_id, b["vsb_id"])) if "vsb_id" in b else (
                AU.CUTOVER_KIND, AU.cutover_request(mandate_id, b["function"], b["direction"]))
        except (X.Refused, AU.Refused) as e:
            raise HTTPException(status_code=e.status, detail=str(e)) from None
    else:
        it = ST.item_view(mandate_id, b["item_id"]) if isinstance(b["item_id"], str) else {}
        if it.get("zone") != "quarantine" or it.get("erased") or it.get("verdict") == "refused":
            raise HTTPException(status_code=404, detail="No such upload held for a release.")
        kind, args = ST.RELEASE_KIND, ST.release_args(mandate_id, b["item_id"])
    #  review 2: a request past its own expiry waits on nothing (deciding it approves nothing), so it is asked again
    now = datetime.datetime.now(datetime.timezone.utc).timestamp()
    waiting = [r for r in CCA.migration_pending(mandate_id) if r["kind"] == kind and r["args"] == args
               and (A.expiry_of(r["cca_id"]) or 0) > now
               #  review 1 of G180: one that only its own filer could confirm waits for nobody, so it is asked again
               and not (kind in X.FILED_APART and X.board_besides(X.representative_id(mandate_id)) == {r["filed_by"]})]
    if waiting:
        r = waiting[0]
        return _said(mandate_id, {"cca_id": r["cca_id"], "kind": kind, "tier": r["tier"], "filed": False,
                                  "payload_sha256": r["payload_sha256"]}, "request")
    why = X.cannot_be_agreed(kind, [mandate_id], X.representative_id(mandate_id))     # G180 (FU-3497), review 1
    if why:
        raise HTTPException(status_code=409, detail=f"not filed by the representative, whose yes it needs: {why}")
    at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=A.EXACT_MAX_HOURS)
    try:
        p = A.payload_for(kind, [mandate_id], environment=A.machine_environment()[0],
                          expires_at=(at - datetime.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), args=args)
        out = await A.file_approval(p, request_owner_id(user), rationale="the mandate's representative asks for it")
    except A.Refused as e:
        raise _g87_refused(e) from None
    return _said(mandate_id, {"cca_id": out["cca_id"], "kind": kind, "tier": A.action(kind)["tier"], "filed": True,
                              "payload_sha256": out["payload_sha256"]}, "request")


@router.post("/{mandate_id}/files/charset")
async def state_charset(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """G99 (FU-3041): the representative states the charset of an upload read under a guess ({item_id, charset}); its
    held records are read again under it (staging.state_charset) and stay in raw for the spec."""
    from agentic_core.migration import staging as ST
    b = _body(body, {"item_id", "charset"}, {"item_id", "charset"})
    _g87_enter(user, mandate_id, act=True)
    try:
        return _said(mandate_id, ST.state_charset(mandate_id, b["item_id"], b["charset"], by=user), "item")
    except ST.Refused as e:
        #  an upload no record of this mandate names is said so; the mandate's own 404 was answered on entry
        raise HTTPException(status_code=e.status, detail=str(e)) from None


@router.post("/{mandate_id}/approvals/{cca_id}/decide")
async def decide_approval(mandate_id: str, cca_id: str, body: Dict[str, Any],
                          user: dict | None = Depends(get_current_user)) -> dict:
    """FU-2640: the representative decides their own mandate's MEDIUM step, or (G164, FU-3454) says yes or no for the
    customer to a cutover or an activation, which then waits for the Board ({decision, payload_sha256} typed back),
    recorded on the Change Control record as their decision (api/change_control.representative_decision)."""
    from agentic_core.api import change_control as CCA
    b = _body(body, {"decision", "payload_sha256"}, {"decision", "payload_sha256"})
    _g87_enter(user, mandate_id, act=True)
    with _kept_or_said():
        done = CCA.representative_decision(cca_id, b["decision"], b["payload_sha256"], user, mandate_id)
    return _said(mandate_id, done, "decision")


@router.post("/{mandate_id}/approvals/{cca_id}/take-back")
async def take_back_a_yes(mandate_id: str, cca_id: str, body: Dict[str, Any],
                          user: dict | None = Depends(get_current_user)) -> dict:
    """G194 (FU-3581): the representative takes back their own yes to a cutover, an activation or a sensitive record put
    right, while it is not carried out ({payload_sha256}, the request the page showed)."""
    from agentic_core.api import change_control as CCA
    b = _body(body, {"payload_sha256"}, {"payload_sha256"})
    _g87_enter(user, mandate_id, act=True)
    with _kept_or_said():
        done = CCA.representative_takes_back(cca_id, b["payload_sha256"], user, mandate_id)
    return _said(mandate_id, done, "taken_back")


# FU-2713 - release, a crosswalk exception decided, a spec line accepted, a spec run over the zones
@router.post("/{mandate_id}/release")
async def release_upload(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """A quarantined upload released on a person's migration.release approval ({item_id, approval_id})."""
    from agentic_core.migration import staging as ST
    b = _body(body, {"item_id", "approval_id"}, {"item_id", "approval_id"})
    _g87_enter(user, mandate_id, act=True)
    try:
        return _said(mandate_id, ST.release(mandate_id, str(b["item_id"]), str(b["approval_id"])), "item")
    except ST.Refused as e:
        raise _g87_refused(e) from None


@router.post("/{mandate_id}/crosswalk/decide")
async def decide_exception(mandate_id: str, body: Dict[str, Any],
                           user: dict | None = Depends(get_current_user)) -> dict:
    """A crosswalk exception decided by the representative ({exception_id, ws_id (a candidate, or null for a new id),
    approval_id?}: joining a person's record needs the HIGH migration.remediate_sensitive, which this representative and the Board both
    agree to; neither filed it, unless one administrator alone could confirm it and the representative asked: G180)."""
    from agentic_core.migration import crosswalk as XW
    b = _body(body, {"exception_id", "ws_id", "approval_id"}, {"exception_id", "ws_id"})
    _g87_enter(user, mandate_id, act=True)
    try:
        with _kept_or_said():
            done = XW.decide(mandate_id, str(b["exception_id"]), b["ws_id"], by=user, approval_id=b.get("approval_id"))
    except XW.Refused as e:
        raise _g87_refused(e) from None
    return _said(mandate_id, done, "entry")


@router.post("/{mandate_id}/crosswalk/confirm")
async def confirm_record(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """G44a (P16.25, level 3): the representative says they checked one assimilated record against its source ({ws_id,
    why}, why typed): its crosswalk entry is superseded by a person's, the same id kept (crosswalk.supersede:
    human-confirmed, chained, nothing rewritten). One record an act: nothing is confirmed in bulk or by a machine."""
    from agentic_core.migration import crosswalk as XW, execute as X
    b = _body(body, {"ws_id", "why"}, {"ws_id", "why"})
    _g87_enter(user, mandate_id, act=True)
    if not isinstance(b["why"], str) or not b["why"].strip():
        raise HTTPException(status_code=422, detail="a person types how the record was checked")

    def go() -> Any:
        rows = XW.entries(mandate_id, user, checked=True)
        gone = {e.get("supersedes") for e in rows if e.get("supersedes")}
        e = next((e for e in rows if e.get("source") == X.CROSSWALK_SOURCE and e.get("ws_id") == b["ws_id"]
                  and e.get("entry_id") not in gone), None)
        if e is None:
            raise XW.Refused("no such imported record", 409)
        if e.get("evidence_state") == "human-confirmed":
            raise XW.Refused("this record was confirmed by a person already", 409)
        return XW.supersede(mandate_id, e["entry_id"], e["ws_id"], by=user, why=b["why"].strip())
    return _run_act(mandate_id, "entry", go)


@router.post("/{mandate_id}/spec/accept")
async def accept_spec_line(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)
                           ) -> dict:
    """A proposed spec line accepted by a person ({spec, line_id}): the spec's next version, sealed."""
    from agentic_core.migration import spec as S
    b = _body(body, {"spec", "line_id"}, {"spec", "line_id"})
    _g87_enter(user, mandate_id, act=True)
    try:
        return _said(mandate_id, S.accept_line(b["spec"], str(b["line_id"]), by=user), "spec")
    except S.Refused as e:
        raise _g87_refused(e) from None


@router.post("/{mandate_id}/spec/run")
async def run_spec(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """A sealed spec run over the zones ({spec, object?}): raw to normalised, then normalised to validated; a record a
    line cannot map, or a rule fails, stays with its reason as an exception for a person."""
    from agentic_core.migration import spec as S, staging as ST
    b = _body(body, {"spec", "object"}, {"spec"})
    _g87_enter(user, mandate_id, act=True)
    obj = b.get("object")
    try:
        n = ST.normalise(mandate_id, b["spec"], object_name=obj)
        v = ST.validate(mandate_id, b["spec"], object_name=obj)
    except (ST.Refused, S.Refused) as e:
        raise _g87_refused(e) from None
    return _said(mandate_id, {"normalised": n, "validated": v}, "run")


# FU-2730 - the authority register, the fidelity ledger, the equivalence matrix and a paused SQLite source
@router.get("/{mandate_id}/authority")
async def authority_view(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.migration import authority as AU, crosswalk as XW
    _g87_enter(user, mandate_id, act=False)
    try:
        return _said(mandate_id, {**AU.view(mandate_id, user), "export": AU.export_list(mandate_id, user)},
                     "authority")
    except (AU.Refused, XW.Refused) as e:
        raise _g87_refused(e) from None


@router.post("/{mandate_id}/authority/{act}")
async def authority_act(mandate_id: str, act: str, body: Dict[str, Any],
                        user: dict | None = Depends(get_current_user)) -> dict:
    """register {object_type, system_of_record?}; plan {function, object_types}; advance {function, to, approval_id?};
    revert {function, approval_id}: each a person's act (authorised and revert on a person's migration.cutover)."""
    from agentic_core.migration import authority as AU
    shapes = {"register": ({"object_type", "system_of_record"}, {"object_type"}),
              "plan": ({"function", "object_types"}, {"function", "object_types"}),
              "advance": ({"function", "to", "approval_id"}, {"function", "to"}),
              "revert": ({"function", "approval_id"}, {"function", "approval_id"})}
    if act not in shapes:
        raise HTTPException(status_code=404, detail="Not Found")
    b = _body(body, *shapes[act])
    _g87_enter(user, mandate_id, act=True)
    try:
        with _kept_or_said():
            if act == "register":
                out = AU.register(mandate_id, b["object_type"], b.get("system_of_record") or "source", by=user)
            elif act == "plan":
                out = AU.plan_function(mandate_id, b["function"], b["object_types"], by=user)
            elif act == "advance":
                out = AU.advance(mandate_id, b["function"], b["to"], by=user, approval_id=b.get("approval_id"))
            else:
                out = AU.revert(mandate_id, b["function"], b["approval_id"], by=user)
    except AU.Refused as e:
        raise _g87_refused(e) from None
    return _said(mandate_id, out, "authority")


@router.get("/{mandate_id}/fidelity")
async def fidelity_view(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.migration import crosswalk as XW, fidelity as FI
    _g87_enter(user, mandate_id, act=False)
    try:
        return _said(mandate_id, FI.ledgers(mandate_id, user), "ledgers")
    except (FI.Refused, XW.Refused) as e:
        raise _g87_refused(e) from None


@router.get("/{mandate_id}/fidelity/{ledger_id}/lineage")
async def fidelity_lineage(mandate_id: str, ledger_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.migration import crosswalk as XW, fidelity as FI
    _g87_enter(user, mandate_id, act=False)
    try:
        return _said(mandate_id, FI.lineage(mandate_id, ledger_id, user), "lineage")
    except (FI.Refused, XW.Refused) as e:
        raise _g87_refused(e) from None


@router.post("/{mandate_id}/fidelity/account")
async def fidelity_account(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)
                           ) -> dict:
    """One snapshot's ledger by the representative ({source, snapshot, source_refs, dispositions, approval_id?}: an
    approved exclusion on a person's migration.exclude)."""
    from agentic_core.migration import fidelity as FI
    b = _body(body, {"source", "snapshot", "source_refs", "dispositions", "approval_id"},
              {"source", "snapshot", "source_refs", "dispositions"})
    _g87_enter(user, mandate_id, act=True)
    try:
        return _said(mandate_id, FI.account(mandate_id, b["source"], b["snapshot"], b["source_refs"],
                                            b["dispositions"], by=user, approval_id=b.get("approval_id")), "ledger")
    except FI.Refused as e:
        raise _g87_refused(e) from None


@router.post("/{mandate_id}/fidelity/reconcile")
async def fidelity_reconcile(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)
                             ) -> dict:
    """Source against target by identity ({source_rows, target_rows, numeric_fields, sample?}); nothing is written."""
    from agentic_core.migration import fidelity as FI
    b = _body(body, {"source_rows", "target_rows", "numeric_fields", "sample"},
              {"source_rows", "target_rows", "numeric_fields"})
    _g87_enter(user, mandate_id, act=False)
    if not (isinstance(b["source_rows"], list) and isinstance(b["target_rows"], list)
            and isinstance(b["numeric_fields"], list)):
        raise HTTPException(status_code=422, detail="source_rows, target_rows and numeric_fields are lists")
    try:
        return _said(mandate_id, FI.reconcile(mandate_id, b["source_rows"], b["target_rows"], b["numeric_fields"],
                                              sample=b.get("sample")), "reconciliation")
    except FI.Refused as e:
        raise _g87_refused(e) from None


@router.get("/{mandate_id}/equivalence")
async def equivalence_view(mandate_id: str, request: Request, user: dict | None = Depends(get_current_user)) -> dict:
    """The matrix in its fixed function order; any order, sort or rank asked is refused (never ordered by a measure)."""
    from agentic_core.migration import crosswalk as XW, equivalence as EQ
    _g87_enter(user, mandate_id, act=False)
    try:
        return _said(mandate_id, EQ.matrix(mandate_id, user, **dict(request.query_params)), "matrix")
    except (EQ.Refused, XW.Refused) as e:
        raise _g87_refused(e) from None


@router.post("/{mandate_id}/equivalence/{act}")
async def equivalence_act(mandate_id: str, act: str, body: Dict[str, Any],
                          user: dict | None = Depends(get_current_user)) -> dict:
    """propose {function, disposition, capability?, evidence?, note?, suggested_by?} (kept proposed); decide {function,
    disposition, capability?, evidence?, note?}: the representative's, a person's."""
    from agentic_core.migration import equivalence as EQ
    base = {"function", "disposition", "capability", "evidence", "note"}
    if act not in ("propose", "decide"):
        raise HTTPException(status_code=404, detail="Not Found")
    b = _body(body, base | ({"suggested_by"} if act == "propose" else set()), {"function", "disposition"})
    _g87_enter(user, mandate_id, act=True)
    kw = {k: b.get(k) for k in ("capability", "evidence", "note")}
    try:
        if act == "propose":
            out = EQ.propose(mandate_id, b["function"], b["disposition"], **kw, by=user,
                             suggested_by=b.get("suggested_by"))
        else:
            out = EQ.decide(mandate_id, b["function"], b["disposition"], **kw, by=user)
    except EQ.Refused as e:
        raise _g87_refused(e) from None
    return _said(mandate_id, out, "row")


@router.post("/{mandate_id}/sources/sql/resume")
async def sql_resume(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """A paused SQLite source resumed by the representative ({source, table, reason}); its checkpoint is kept."""
    from agentic_core.migration.sources import sql as SQ
    b = _body(body, {"source", "table", "reason"}, {"source", "table", "reason"})
    _g87_enter(user, mandate_id, act=True)
    try:
        return _said(mandate_id, SQ.resume(mandate_id, str(b["source"]), str(b["table"]), by=user,
                                           reason=str(b["reason"])), "source")
    except SQ.Refused as e:
        raise _g87_refused(e) from None


@router.post("/{mandate_id}/sources/resume")
async def source_resume(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """G99 (FU-3044): a paused source, pulled or SQLite, resumed by the representative ({paused_id, reason}, the reason
    typed); its checkpoint is kept."""
    from agentic_core.migration.sources import remote as RS
    b = _body(body, {"paused_id", "reason"}, {"paused_id", "reason"})
    _g87_enter(user, mandate_id, act=True)
    if not isinstance(b["reason"], str) or not b["reason"].strip():
        raise HTTPException(status_code=422, detail="a person types why the source is resumed")
    try:
        return _said(mandate_id, RS.resume_paused(mandate_id, b["paused_id"], by=user, reason=b["reason"].strip()),
                     "source")
    except RS.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None


@router.post("/{mandate_id}/sources/pull")
async def source_pull(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """G195 (FU-3530): the representative reads one source their mandate names ({source_id, kind, config, object}), through the
    one pull gate, which is off until the Owner's word. A credential is named, never given. To anyone else the id names
    nothing."""
    from agentic_core import off_loop
    from agentic_core.migration.sources import remote as RS
    b = _body(body, {"source_id", "kind", "config", "object"}, {"source_id", "kind", "config"})
    _centre_hold(user)
    try:
        return _said(mandate_id, await off_loop.source_pull(lambda: RS.pull_now(
            mandate_id, b["source_id"], b["kind"], b["config"], b.get("object"), by=user)), "pull")
    except RS.Refused as e:
        raise _g87_refused(e) from None


# FU-2743 - export and exit offered on the page: the fixed sentences it shows before anything is made
RESTORE_SAID = ("a restore is never a route or a page act: it is a command run on the machine into a fresh data root "
                "(scripts/backup_stores.py restore-bundle)")


@router.get("/bundles/terms")
async def bundle_terms(user: dict | None = Depends(get_current_user)) -> dict:
    """The fixed sentences the Command Centre shows beside export, exit and a person's own bundle: the statement, each
    omission's reason, what exit keeps, and that restore stays a machine command. Words only; nothing is made."""
    from agentic_core.migration import SENTENCE, bundle as B, mandate as M, spec as S
    why = S.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    _centre_hold(user)
    return {"api": M.API, "statement": B.STATEMENT,
            "omissions": [B.CREDENTIAL_FIELD_SAID, B.OTHER_BUSINESS_SAID, B.OTHERS_IN_YOURS_SAID,
                          B.ERASED_SAID.replace("{date}", "its date")],
            "exit": "kept: every record of the entity stays (decision 19); nothing is deleted",
            "restore": RESTORE_SAID, "sentence": SENTENCE}


# ── G44a (P16.23: FU-2749, FU-2815, FU-2849; P16.25: FU-2980) - the representative's finance, named products, readers
#    and heavy tools, each entered through _g87_enter as the acts above ─────────────────────────────────────────────

def _run_act(mandate_id: str, key: str, fn: Any) -> dict:
    """A library act of the four groups below: its own Refused said with its status (404 the unknown mandate's only when
    the library says "no such mandate"; any other thing not found is said as it is)."""
    from agentic_core.config import StoreUnavailable
    try:
        return _said(mandate_id, fn(), key)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"Not done: {e}.") from None
    except HTTPException:
        raise
    except ValueError as e:
        status = getattr(e, "status", 422)
        if status == 404 and str(e).startswith("no such mandate"):
            raise _missing() from None
        raise HTTPException(status_code=status, detail=str(e)[:600]) from None


# FU-2749 - the finance records: read, import, reconcile, propose, decide, a professional's review recorded
FINANCE_READS = ("journal", "trial_balance", "aged", "bank")
FINANCE_KINDS = ("bank", "ageing", "vat_return", "inventory", "fixed_assets", "intercompany", "statements")
FINANCE_BODIES = {
    "read": ({"item_id", "report", "profile", "currency"}, {"item_id", "report"}),
    "import": ({"chart", "mode", "cut_off", "journals_from", "opening_from", "fx_rates", "federated", "continues"}, set()),
    "reconcile": ({"kind", "import_id", "item_id", "currency", "account", "profile", "as_of", "ledger", "given"}, {"kind"}),
    "propose": ({"import_id", "item_id", "currency", "account"}, {"import_id", "item_id", "account"}),
    "decide": ({"proposal_id", "decision", "note"}, {"proposal_id", "decision"}),
    "review": ({"subject", "name", "role", "reviewed_on"}, {"subject", "name", "role", "reviewed_on"}),
}


def _finance_read(mandate_id: str, b: Dict[str, Any]) -> Any:
    """One upload read by its report's reader (the server reads the staged upload; a figure typed in a body is never a
    journal, a trial balance, an aged report or a statement here)."""
    from agentic_core.migration import bank as BK, finance as FN, reconcile as RC
    item, prof, cur = str(b.get("item_id") or ""), str(b.get("profile") or ""), b.get("currency")
    if b.get("report") == "journal":
        return FN.journals_from_upload(mandate_id, item, prof, cur)
    if b.get("report") == "trial_balance":
        return FN.trial_balance_from_upload(mandate_id, item, prof, cur)
    if b.get("report") == "aged":
        return RC.aged_report_from_upload(mandate_id, item, prof, cur)
    if b.get("report") == "bank":
        return BK.from_upload(mandate_id, item, currency=cur)
    raise FN.Refused(f"a report is one of {', '.join(FINANCE_READS)}")


def _finance_import(mandate_id: str, b: Dict[str, Any], user: Any) -> Any:
    from agentic_core.migration import finance as FN
    for k in ("journals_from", "opening_from"):
        if b.get(k) is not None and (not isinstance(b[k], dict) or set(b[k]) != {"item_id", "profile", "currency"}):
            raise FN.Refused(f"{k} names the upload it is read from: {{item_id, profile, currency}}")
    j = _finance_read(mandate_id, {**b["journals_from"], "report": "journal"}) if b.get("journals_from") else ()
    o = _finance_read(mandate_id, {**b["opening_from"], "report": "trial_balance"}) if b.get("opening_from") else None
    return FN.import_records(mandate_id, chart=b.get("chart"), by=user, mode=b.get("mode") or FN.DEFAULT_MODE,
                             cut_off=b.get("cut_off"), journals=j, opening=o, fx_rates=b.get("fx_rates"),
                             federated=b.get("federated"), continues=b.get("continues"), from_staging=True)


def _finance_reconcile(mandate_id: str, b: Dict[str, Any], user: Any) -> Any:
    from agentic_core.migration import finance as FN, reconcile as RC
    kind, given = b["kind"], b.get("given")
    if kind not in FINANCE_KINDS:
        raise FN.Refused(f"a reconciliation's kind is one of {', '.join(FINANCE_KINDS)}")
    try:
        if kind == "bank":
            st = _finance_read(mandate_id, {**b, "report": "bank"})
            rec = FN.get(mandate_id, str(b.get("import_id") or ""))
            res = RC.bank(st, rec["journals"] + rec.get("historical", []), str(b.get("account") or ""))
        elif kind == "ageing":
            rep = _finance_read(mandate_id, {**b, "report": "aged"})
            res = RC.ageing(given, str(b.get("as_of") or ""), rep, ledger=str(b.get("ledger") or "AR"))
        elif kind in ("intercompany", "statements"):
            res = getattr(RC, kind)(given)
        else:
            if not isinstance(given, dict) or set(given) != {"records", "report"}:
                raise FN.Refused(f"{kind} compares given {{records, report}}")
            res = getattr(RC, kind)(given["records"], given["report"])
    except (KeyError, TypeError, AttributeError):
        raise FN.Refused(f"the records given are not the shape {kind} compares; nothing was kept") from None
    return RC.keep_run(mandate_id, res, by=user, subject=b.get("import_id"))


@router.get("/{mandate_id}/finance")
async def finance_view(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """The mandate's finance imports, reconciliation runs and match proposals, each view saying whether a professional
    reviewed it."""
    from agentic_core.migration import finance as FN, reconcile as RC
    _g87_enter(user, mandate_id, act=False)
    return _run_act(mandate_id, "finance", lambda: {
        "imports": [{k: r.get(k) for k in ("import_id", "mode", "made_at", "cut_off", "currencies", "trial_balance",
                                           "review", "said")} | {"journals": len(r.get("journals") or [])}
                    for r in FN.imports(mandate_id, user)],
        "runs": RC.runs(mandate_id, user), "proposals": RC.proposals(mandate_id, user), "said": FN.NOT_MONEY})


@router.post("/{mandate_id}/finance/{act}")
async def finance_act(mandate_id: str, act: str, body: Dict[str, Any],
                      user: dict | None = Depends(get_current_user)) -> dict:
    """read {item_id, report, profile?, currency?}; import {chart, mode?, cut_off?, journals_from?, opening_from?,
    fx_rates?, federated?, continues?}; reconcile {kind, ...} (kept as a run); propose {import_id, item_id, account,
    currency?}; decide {proposal_id, decision, note?}; review {subject, name, role, reviewed_on}: each the
    representative's, a person's. Records only: nothing here pays, posts to a ledger or files anything."""
    from agentic_core.migration import finance as FN, reconcile as RC
    if act not in FINANCE_BODIES:
        raise HTTPException(status_code=404, detail="Not Found")
    b = _body(body, *FINANCE_BODIES[act])
    _g87_enter(user, mandate_id, act=True)

    def go() -> Any:
        FN.representative(mandate_id, user, "import" if act == "import" else "verify")
        if act == "read":
            return _finance_read(mandate_id, b)
        if act == "import":
            return _finance_import(mandate_id, b, user)
        if act == "reconcile":
            return _finance_reconcile(mandate_id, b, user)
        if act == "propose":
            rec = FN.get(mandate_id, str(b["import_id"]))
            return RC.propose_matches(mandate_id, _finance_read(mandate_id, {**b, "report": "bank"}),
                                      rec["journals"] + rec.get("historical", []), str(b["account"]), by=user)
        if act == "decide":
            return RC.decide(mandate_id, str(b["proposal_id"]), b["decision"], by=user, note=str(b.get("note") or ""))
        return RC.record_review(mandate_id, b["subject"], {k: b[k] for k in ("name", "role", "reviewed_on")}, by=user)
    return _run_act(mandate_id, "finance", go)


# FU-2849 - the named products: a run on uploads, a round trip's record with each difference's disposition, a table
@router.get("/{mandate_id}/products")
async def products_view(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """The profiles (each with its basis, said as it is), the mandate's runs and its round trips."""
    from agentic_core.migration import products as PR
    _g87_enter(user, mandate_id, act=False)

    def go() -> Any:
        profiles = []
        for n in PR.names():
            p = PR.load(n)
            profiles.append({"profile": n, "product": p["product"], "basis": p["fixture_basis"],
                             "verified": p["verified"], "round_trip": p["source"] in PR.SERVICE_SOURCES,
                             "exports": [{"export": e["export"], "file": e["file"]} for e in p["exports"]]})
        rec = PR.record(mandate_id, user)
        return {"profiles": profiles, "runs": list(rec["runs"].values()), "roundtrips": list(rec["roundtrips"].values())}
    return _run_act(mandate_id, "products", go)


@router.post("/{mandate_id}/products/run")
async def products_run(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    """A named profile run on the representative's own uploads ({profile, uploads: {export: upload id}})."""
    from agentic_core.migration import products as PR
    b = _body(body, {"profile", "uploads"}, {"profile", "uploads"})
    _g87_enter(user, mandate_id, act=True)
    return _run_act(mandate_id, "run", lambda: PR.run_uploads(mandate_id, b["profile"], b["uploads"], by=user))


@router.post("/{mandate_id}/products/roundtrip")
async def products_roundtrip(mandate_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)
                             ) -> dict:
    """A round trip over a separate service's committed recording of made-up records ({profile}): no service is
    reached. A difference no line explains is said as the record keeps it."""
    from agentic_core.adapters import recorded as R, service as SV
    from agentic_core.adapters.service_load import ROOT as SERVICES_ROOT
    from agentic_core.migration import products as PR
    b = _body(body, {"profile"}, {"profile"})
    _g87_enter(user, mandate_id, act=True)

    def go() -> Any:
        p = PR.load(b["profile"])
        if p["source"] not in PR.SERVICE_SOURCES:
            raise PR.Refused("only a profile over a separate service has a round trip", 409)
        try:
            recording = R.load(SERVICES_ROOT / SV.get(p["source"].split(":", 1)[1]).recording)
        except (OSError, ValueError) as e:
            raise PR.Refused(f"the service's recording could not be read here ({type(e).__name__}); nothing was "
                             "imported", 409) from None
        try:
            return PR.roundtrip(mandate_id, b["profile"], recording, by=user)
        except PR.Unaccounted as e:
            return e.record
    return _run_act(mandate_id, "roundtrip", go)


@router.get("/{mandate_id}/products/{run_id}/table")
async def products_table(mandate_id: str, run_id: str, export: str, format: str = "csv",
                         user: dict | None = Depends(get_current_user)) -> Any:
    """One export of one run as an injection-safe CSV or XLSX (a cell a spreadsheet could read as a formula is written
    as text), to the representative who asked."""
    from fastapi.responses import Response
    from agentic_core.migration import products as PR
    _g87_enter(user, mandate_id, act=True)
    out: Dict[str, Any] = {}
    _run_act(mandate_id, "table", lambda: out.update(data=PR.export_table(mandate_id, run_id, export, format, user)))
    data = out["data"]
    kind = ("text/csv; charset=utf-8" if format == "csv" else
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    return Response(content=data.encode("utf-8") if isinstance(data, str) else data, media_type=kind, headers={
        "content-disposition": f'attachment; filename="imported-records.{format}"'})


# FU-2815 - who reads what was imported: a person's acts only (migration/readers.py)
@router.get("/{mandate_id}/readers")
async def readers_view(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """The imported people and records by id, the members they may be mapped to, and each act so far."""
    from agentic_core.migration import readers as RD
    _g87_enter(user, mandate_id, act=False)
    return _run_act(mandate_id, "readers", lambda: RD.view(mandate_id, user))


@router.post("/{mandate_id}/readers/{act}")
async def readers_act(mandate_id: str, act: str, body: Dict[str, Any],
                      user: dict | None = Depends(get_current_user)) -> dict:
    """person {ws_id, account_id, vsb_id?}: an imported person is this appointed member; record {ws_id, accounts,
    vsb_id?}: an imported record's readers, exactly these members. Each recorded with who and when."""
    from agentic_core.migration import readers as RD
    shapes = {"person": ({"ws_id", "account_id", "vsb_id"}, {"ws_id", "account_id"}),
              "record": ({"ws_id", "accounts", "vsb_id"}, {"ws_id", "accounts"})}
    if act not in shapes:
        raise HTTPException(status_code=404, detail="Not Found")
    b = _body(body, *shapes[act])
    _g87_enter(user, mandate_id, act=True)
    if act == "person":
        return _run_act(mandate_id, "readers", lambda: RD.map_person(mandate_id, b["ws_id"], b["account_id"], by=user,
                                                                     vsb_id=b.get("vsb_id")))
    return _run_act(mandate_id, "readers", lambda: RD.name_readers(mandate_id, b["ws_id"], b["accounts"], by=user,
                                                                   vsb_id=b.get("vsb_id")))


# FU-2980 - the heavy tools from the mandate's page: each behind its own switch, off, saying so when off
TOOL_LABEL = "made-up data: the tools read a mandate's synthetic sources only, before any real record (P16.26)"
TOOLS = ("changes", "text", "process", "profile")
#  who does what for an activation (execute.activate reads it all again): OWNER RULING 2026-12-26, "Both must agree"
#  (G164, FU-3454)
ACTIVATION_SAID = ("both must agree to an activation: the customer's representative asks for it here and says yes at their "
                   "own sign-in, the request's digest typed back, and the Board, another person, confirms it; neither is "
                   "enough alone, and no key counts. Then it is carried out here by the approval's id")
TOOL_BODIES = {"changes": ({"table"}, {"table"}), "text": ({"item_id"}, {"item_id"}), "process": (set(), set()),
               "profile": ({"item_id"}, {"item_id"})}


def _tool_off(tool: str) -> Optional[str]:
    from agentic_core.adapters import service as SV
    if tool == "profile":
        return SV.worker_refusal(SV.WORKERS["duckdb"])
    svc = SV.HEAVY_SERVICES[{"changes": "cdc", "text": "tika", "process": "pm4py"}[tool]]
    return SV.live_refusal(svc, "127.0.0.1")


@router.get("/{mandate_id}/tools")
async def tools_view(mandate_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    """Each heavy tool: on, or off and why; and why an activation would be refused now, whatever is approved."""
    from agentic_core.migration import mandate as M
    _g87_enter(user, mandate_id, act=False)
    return _said(mandate_id, {"tools": [{"tool": t, "off": _tool_off(t)} for t in TOOLS], "label": TOOL_LABEL,
                              "entities": [e["vsb_id"] for e in M.born_entities(mandate_id)],
                              "activation_waits": M.real_import_refusal(), "activation_needs": ACTIVATION_SAID},
                 "tools")


@router.post("/{mandate_id}/tools/{tool}")
async def tools_run(mandate_id: str, tool: str, body: Dict[str, Any],
                    user: dict | None = Depends(get_current_user)) -> dict:
    """changes {table}: one table's captured changes landed in staging; text {item_id}: a screened upload's text, kept
    with its upload only; process {}: the process map of a made-up event log; profile {item_id}: a staged file's
    profile by column. The representative's; 409 with the switch's own sentence while it is off, nothing read."""
    import asyncio
    from agentic_core.migration import cdc, extract_text, process_mining, profile_large
    if tool not in TOOL_BODIES:
        raise HTTPException(status_code=404, detail="Not Found")
    b = _body(body, *TOOL_BODIES[tool])
    _g87_enter(user, mandate_id, act=True)
    off = _tool_off(tool)
    if off:
        raise HTTPException(status_code=409, detail=f"off: {off}")

    def go() -> Any:
        if tool == "changes":
            out = cdc.land_changes(cdc.CdcSource(mandate_id, cdc.client(live=True), by=user), b["table"])
        elif tool == "text":
            got = extract_text.extract(mandate_id, b["item_id"], extract_text.client(live=True), by=user)
            out = {**got, **extract_text.keep(mandate_id, got, by=user)}
        elif tool == "process":
            out = process_mining.discover(process_mining.synthetic_log(), process_mining.client(live=True))
        else:
            out = profile_large.profile(mandate_id, b["item_id"], by=user)
        return {"tool": tool, "label": TOOL_LABEL, "result": out}
    return await asyncio.to_thread(_run_act, mandate_id, "tool", go)
