"""W2903 (MCP-A03, P14.3) - THE GRANT: who may read what through the platform's read-only stdio server.

THE ONE GRANT AND DELEGATION LEDGER (integration I6 of the merged plan, rounds_v2): data_path("mcp", "grants.json"),
one list of records, each with a `kind`. MCP-A03 makes the first kind, KIND_MCP; the later rounds ADD KINDS here and
make no ledger of their own (AP-03 peers and AP-04 delegations, merged round G19; MCP-B04's per-owner grants and
person scope, and MCP-C01's agreements between entities, merged round G34). A record is never deleted: revoking it, or
an erasure, marks it.

A GRANT (KIND_MCP) is made only at the platform machine's own terminal:
    python -m agentic_core.mcp grant --scope platform | entity:<vsb_id> | person --days N [--account NAME]
  * the scope is the platform, ONE entity, or (MCP-B04, W2917, merged round G34) ONE PERSON'S OWN RECORDS: the scope
    "person", always the granting account's own (it names no other person: "person:<anything>" is refused). Any other
    scope is refused;
  * A PERSON SCOPE (W2917) needs sign-in on, and the person's own proof at the terminal: prove_person(name, password)
    checks the account's own password (the users store's hash, one verification whatever the name) and hands back a
    single-use proof for five minutes that make() takes and spends. An administrator's account, name or password never
    makes another person's scope (P14.10 clause 6): only that person's own password does. The grant is the same
    terminal-made record. G95 (MCP-B03): while remote access is on, that person may let a listed client read under it:
    a token (KIND_TOKEN, remote_auth.py) names this grant, never makes, widens or outlives one, and ends with it;
  * N is 1 to MAX_DAYS (30);
  * an ENTITY scope only when owner_ids.is_owner(the granting account, the entity): an administrator is refused another
    account's entity (B3). Never may(), which lets an administrator through;
  * PER-OWNER GRANTS (W2917): of_owner(account) lists one owner's own grants and the agreements naming an entity they
    own, and revoke_own(id, account) revokes only that owner's own grant; the terminal's revoke (the Owner) still
    revokes any. A person's scope never reaches another owner's data: every entity it reads is re-checked with
    is_owner at every call;
  * a PLATFORM scope only when the granting account is an administrator with sign-in on, or sign-in is off (the one
    person);
  * refused unless stdin, stdout and stderr are one terminal; refused inside an agent session (AGENT_MARKERS: names of
    environment variables only, kept equal to O03's agent environments, agentic_core/capability_lifecycle.py
    AGENT_MARKERS where that module is present);
  * the scope is typed again.
  The record: {id, kind, scope, account_id, signin_mode, data_root, made_at, expires_at, projections,
  made_at_terminal: true, revoked_at}. data_root is a digest of the data root's path, never the path. HONEST LIMIT
  (docs/DEPLOYMENT.md): a terminal check cannot prove a person; it is the standing of the Owner's other terminal
  records.

AT EVERY CALL (call_allowed): the grant is current (not revoked, not expired), its sign-in mode and data root are
this process's, and its account is re-checked: is_owner for an entity scope, the administrator role for a platform
scope, the account itself (there now, not a child's, a loop's, revoked or suspended) for a person scope; never may().

AGREEMENTS BETWEEN ENTITIES (MCP-C01, W2912, merged round G34) are records of KIND_AGREEMENT in this same ledger, made,
decided and revoked by agentic_core/mcp/federation.py (its own fields; its ids "agr-...", never this module's
"grant-...").

Nothing here listens, connects, launches or reaches a model. Admission is docs/PERMITTED_USE.json's row only
(mcp_host_owner_machine, admission false): a grant is not admission, and the server refuses to start without both."""
from __future__ import annotations

import datetime
import hashlib
import os
import pathlib
import re
import secrets
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

KIND_MCP = "mcp_grant"
#  W3104 (merged round G08, P16.33) - an administrator's access grant to a customer business's records, made and read by
#  agentic_core/auth/access_grants.py (its own fields; its ids "access-...", never this module's "grant-...")
KIND_CUSTOMER_ACCESS = "customer_access"
#  W3302 (AP-03, P17.3; merged round G13) - THE ONE LIST OF APPROVED OUTSIDE CALLERS (OD-P2b, decision C8): each caller
#  is a record of this kind, made, keyed and revoked by agentic_core/interop/peers.py at the Owner's terminal (its own
#  fields; its ids "peer-...", never this module's "grant-..."). Only public keys are kept
KIND_PEER = "protocol_peer"
#  W3303 (AP-04, P17.4; merged round G19) - A DELEGATION: one person's exact approval (protocol.delegate) for one exact
#  act, and its attenuated children, made and checked by agentic_core/interop/delegation.py (its own fields; its ids
#  "dlg-...", never this module's "grant-..."). Never deleted: revoking stamps it
KIND_DELEGATION = "protocol_delegation"
#  W3304 (AP-05, P17.5; merged round G19) - A SCOPED STOP (one peer, one protocol, one entity or all) and the
#  revocation epoch, made by agentic_core/interop/stop.py and delegation.py (their own fields; ids "stop-..." and
#  "epoch"); a stop is lifted only by the Owner and never deleted
KIND_STOP = "protocol_stop"
KIND_EPOCH = "protocol_epoch"
#  W2912 (MCP-C01, P14.11; merged round G34) - AN AGREEMENT BETWEEN TWO ENTITIES: one entity's S0 reads opened to
#  another, depth one, never transitive, each side's owner's own decision (a person), made and revoked by
#  agentic_core/mcp/federation.py (its own fields; its ids "agr-..."). Never deleted: revoking stamps it
KIND_AGREEMENT = "mcp_agreement"
#  G95 (FU-2325, P14.10; MCP-B03) - A REMOTE CLIENT'S TOKEN: its sha256 only, bound to one person, that person's own
#  grant, one listed client and one resource, made and checked by agentic_core/mcp/remote_auth.py (its own fields; its
#  ids "mtok-..."). Never deleted: revoking stamps it, and so does the person's erasure
KIND_TOKEN = "mcp_token"
#  I6 - the ledger's kinds; a later round adds its kind here, with its own fields, and no other ledger
KINDS = (KIND_MCP, KIND_CUSTOMER_ACCESS, KIND_PEER, KIND_DELEGATION, KIND_STOP, KIND_EPOCH, KIND_TOKEN,
         KIND_AGREEMENT)
LEDGER = ("mcp", "grants.json")
MAX_DAYS = 30
PLATFORM = "platform"
#  W2917 (MCP-B04, P14.10 person scope; merged round G34): a person's own records, always the granting account's own
PERSON = "person"
#  a person's proof at the terminal (prove_person) is spent by one make() within this many seconds
PROOF_SECONDS = 300
ENTITY_SCOPE = re.compile(r"^entity:(vsb-[0-9a-f]{10})\Z")
GRANT_ID = re.compile(r"^grant-[0-9a-f]{16}\Z")
ERASED = "an erased account"
#  O03's agent environments: the names of environment variables an agent session sets (never a model's name)
AGENT_MARKERS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED",
                 "AIDER_SESSION", "OPENHANDS_SESSION", "GEMINI_CLI", "CURSOR_AGENT", "WS_AGENT_SESSION")
#  the fields a served grant must still carry in the ledger at every call (call_allowed)
SERVED_FIELDS = ("kind", "scope", "account_id", "signin_mode", "data_root", "made_at", "expires_at", "projections")
PLATFORM_PROJECTIONS = ("resources.list", "resources.contract", "resources.availability", "compositions.propose",
                        "plan.status")
#  W2917 - a person scope: the entities the person owns now (each re-checked with is_owner at every read), their own
#  grants and agreements (ids, scopes, dates and state words), and the platform's non-excluded resources. Never a
#  person's words: the MCP host carries the two metadata classes only (docs/PERMITTED_USE.json mcp_host_owner_machine)
PERSON_PROJECTIONS = ("person.entities", "person.grants", "entity.overview", "entity.cascades", "resources.list",
                      "resources.contract", "resources.availability")


class Refused(ValueError):
    """A grant refused; the message is a fixed sentence naming why, never a name or a path."""


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def ledger_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("mcp")) / "grants.json"          # LEDGER


def signin_mode() -> str:
    from agentic_core.auth.core import auth_enabled
    return "on" if auth_enabled() else "off"


def data_root() -> str:
    """A digest of the data root this process reads (its resolved path), never the path itself."""
    from agentic_core.config import settings                        # the root data_path joins onto
    root = str(pathlib.Path(settings.data_dir).resolve())
    return "sha256:" + hashlib.sha256(root.encode("utf-8")).hexdigest()


def parse_scope(text: Any) -> Tuple[str, Optional[str]]:
    """("platform", None), ("entity", vsb_id) or ("person", None) - the granting account's own records (W2917); anything
    else - another person's scope ("person:<anyone>") among it - is refused."""
    if text == PLATFORM:
        return PLATFORM, None
    if text == PERSON:
        return PERSON, None
    m = ENTITY_SCOPE.match(text) if isinstance(text, str) else None
    if m:
        return "entity", m.group(1)
    raise Refused("refused: a scope is platform, entity:<vsb_id> or person (the granting account's own records); "
                  "no other scope is offered")


def read() -> List[Dict[str, Any]]:
    """The ledger read whole (StoreUnavailable when it cannot be); [] when there is none."""
    #  G99 (FU-3056): with every end, stop and held state its append-only record keeps (interop/ledger_ends.py)
    from agentic_core.interop import ledger_ends
    rows = ledger_ends.load(ledger_path())
    return [r for r in rows if isinstance(r, dict)]


def _entity(vsb_id: str) -> Optional[Dict[str, Any]]:
    """The entity record, its id checked first; None for none or one not read whole."""
    from agentic_core.assurance.entity import valid_id
    if not valid_id(vsb_id):
        return None
    from agentic_core.config import StoreUnavailable, data_path, read_json_strict
    try:                                                   # the entity store's own folder (api/vsb.py _VSB_STORE)
        rec = read_json_strict(pathlib.Path(data_path("vsb_entities")) / f"{vsb_id}.json", None, expect=dict)
    except (OSError, StoreUnavailable):
        return None
    return rec if isinstance(rec, dict) and rec.get("vsb_id") == vsb_id else None


def account_named(name: Any) -> Optional[Dict[str, Any]]:
    """The users store's account under this name (with its name), or None."""
    from agentic_core.auth import owner_ids
    if not isinstance(name, str) or not name:
        return None
    try:
        acct = owner_ids._users().get(name)
    except owner_ids.Unread:
        return None
    return {**acct, "username": name} if isinstance(acct, dict) else None


def _account_by_id(account_id: Any) -> Optional[Dict[str, Any]]:
    from agentic_core.auth import owner_ids
    acct = owner_ids.account_by_id(account_id)
    return dict(acct) if isinstance(acct, dict) else None


def scope_allowed(kind: str, vsb_id: Optional[str], account: Optional[Dict[str, Any]]) -> Optional[str]:
    """Why this account may not hold this scope now, or None. is_owner for an entity, never may()."""
    from agentic_core.auth import owner_ids
    on = signin_mode() == "on"
    if on and not isinstance(account, dict):
        return "refused: no account (with sign-in on, a grant names the account it is made for)"
    if kind == "entity":
        ent = _entity(vsb_id or "")
        if ent is None or not owner_ids.is_owner(account, ent):
            return "refused: an entity scope is granted only by the entity's owner"
        return None
    if kind == PLATFORM:
        if on and account.get("role") != "admin":
            return "refused: a platform scope is granted only by an administrator (or the one person, sign-in off)"
        return None
    if kind == PERSON:
        return person_refusal(account)
    return "refused: not a scope offered"


# ── W2917 (MCP-B04): person scope, the person's own proof, per-owner grants ─────────────────────────────────────────
PERSON_ONLY = ("refused: a person scope is a signed-in person's own records: sign-in is on, and the account is a "
               "person's own (there now, not a child's, a loop's, revoked or suspended)")
NOT_PROVEN = ("refused: a person scope is made only with that person's own proof at the terminal (their password); "
              "an administrator never grants another person's scope")
_PROOFS: Dict[str, Tuple[str, float]] = {}


def person_refusal(account: Any) -> Optional[str]:
    """Why this account may not hold a person scope now, or None: sign-in on, the account re-read by its id, never a
    child's, a loop principal's, a revoked or a suspended account."""
    from agentic_core.auth import core, loop_principals, owner_ids
    if signin_mode() != "on" or not isinstance(account, dict):
        return PERSON_ONLY
    acct = owner_ids.account_by_id(owner_ids.account_id_of(account))
    if not isinstance(acct, dict):
        return PERSON_ONLY
    try:
        if core.is_child_account(acct) or loop_principals.is_loop_principal(acct) or core.access_revoked(acct) \
                or core.is_suspended(acct):
            return PERSON_ONLY
    except Exception:                                      # noqa: BLE001 - an account not read whole holds nothing
        return PERSON_ONLY
    return None


def prove_person(name: Any, password: Any) -> str:
    """The person's own proof at the terminal: their password checked against the users store's hash (one
    verification whatever the name: an unknown name verifies against nothing). Returns a single-use proof for
    PROOF_SECONDS, spent by make(); Refused otherwise (one fixed sentence whatever failed)."""
    import time
    from agentic_core.auth import core, owner_ids
    acct = account_named(name)
    held = acct.get("hashed_password") if isinstance(acct, dict) else None
    ctx = getattr(core, "_pwd_ctx", None)
    ok = bool(ctx is not None and isinstance(password, str) and password
              and ctx.verify(password, held if isinstance(held, str) else None))
    if not ok or person_refusal(acct) is not None:
        raise Refused(NOT_PROVEN)
    token = secrets.token_hex(16)
    now = time.monotonic()
    for k in [k for k, (_, t) in _PROOFS.items() if now - t > PROOF_SECONDS]:
        _PROOFS.pop(k, None)
    _PROOFS[token] = (str(owner_ids.account_id_of(acct)), now)
    return token


def _spend_proof(proof: Any, account: Any) -> bool:
    """Spend a proof for this account: True only for an unspent proof of this very account within PROOF_SECONDS."""
    import time
    from agentic_core.auth import owner_ids
    got = _PROOFS.pop(proof, None) if isinstance(proof, str) else None
    if got is None:
        return False
    uid, t = got
    return time.monotonic() - t <= PROOF_SECONDS and uid == owner_ids.account_id_of(account)


def state_word(r: Dict[str, Any], now: Optional[datetime.datetime] = None) -> str:
    """A record's state in one word: revoked, expired or current (never a score)."""
    if r.get("revoked_at"):
        return "revoked"
    exp = _parse(r.get("expires_at"))
    return "current" if exp is not None and exp > (now or _now()) else "expired"


def of_owner(account: Any) -> Dict[str, Any]:
    """PER-OWNER GRANTS: this owner's own MCP grants, and the agreements naming an entity this owner owns now, as ids,
    scopes, dates and state words only. With sign-in off, the one person's (every grant). Nothing of another owner's."""
    from agentic_core.auth import owner_ids
    on = signin_mode() == "on"
    uid = owner_ids.account_id_of(account) if on else None
    if on and not uid:
        return {"grants": [], "agreements": []}
    rows = read()
    gs = [{"id": r.get("id"), "scope": r.get("scope"), "made_at": r.get("made_at"), "expires_at": r.get("expires_at"),
           "state": state_word(r)} for r in rows
          if r.get("kind") == KIND_MCP and (not on or r.get("account_id") == uid)]
    ags = []
    for r in rows:
        if r.get("kind") != KIND_AGREEMENT:
            continue
        mine = [v for v in (r.get("provider"), r.get("consumer")) if isinstance(v, str)
                and (_entity(v) is not None and owner_ids.is_owner(account, _entity(v)))]
        if mine:
            from agentic_core.mcp import federation
            ags.append({"id": r.get("id"), "provider": r.get("provider"), "consumer": r.get("consumer"),
                        "tools": list(r.get("tools") or []), "expires_at": r.get("expires_at"),
                        "state": federation.state_of(r)})
    return {"grants": gs, "agreements": ags}


def revoke_own(grant_id: Any, account: Any) -> bool:
    """An owner revokes their own grant (never another owner's); with sign-in off, the one person's. Marked, never
    deleted. False when it is not this owner's current grant."""
    from agentic_core.auth import owner_ids
    if not isinstance(grant_id, str) or not GRANT_ID.match(grant_id):
        return False
    rec = next((r for r in read() if r.get("id") == grant_id and r.get("kind") == KIND_MCP), None)
    if rec is None:
        return False
    if signin_mode() == "on" and (not owner_ids.account_id_of(account)
                                  or rec.get("account_id") != owner_ids.account_id_of(account)):
        return False
    return revoke(grant_id)


def terminal_refusal(env: Optional[Mapping[str, str]] = None,
                     isatty: Optional[Callable[[int], bool]] = None,
                     ttyname: Optional[Callable[[int], str]] = None) -> Optional[str]:
    """Why a grant may not be made here, or None: an agent session; stdin, stdout and stderr not all one terminal."""
    e = os.environ if env is None else env
    try:
        from agentic_core import capability_lifecycle as _cl       # O03's list, where it is present (merged G04)
        markers = tuple(getattr(_cl, "AGENT_MARKERS", ())) or AGENT_MARKERS
    except ImportError:
        markers = AGENT_MARKERS
    if any(str(e.get(m) or "").strip() for m in markers):
        return "refused: a grant is never made inside an agent session"
    tty = isatty or os.isatty
    if not all(tty(fd) for fd in (0, 1, 2)):
        return "refused: a grant is made at a terminal: stdin, stdout and stderr must all be one terminal"
    name = ttyname if ttyname is not None else getattr(os, "ttyname", None)
    if name is not None:
        try:
            if len({name(fd) for fd in (0, 1, 2)}) != 1:
                return "refused: a grant is made at a terminal: stdin, stdout and stderr must all be one terminal"
        except OSError:
            return "refused: a grant is made at a terminal: stdin, stdout and stderr must all be one terminal"
    return None


#  W3121 (BM-20, merged round G41) - an entity scope also reads its migration's status: ids, counts and states only
ENTITY_EXTRA = ("migration.status",)


def projections_for(kind: str) -> List[str]:
    from agentic_core.assurance.entity import MCP_PROJECTIONS_ALLOWED
    if kind == PERSON:
        return list(PERSON_PROJECTIONS)
    return list(PLATFORM_PROJECTIONS if kind == PLATFORM else MCP_PROJECTIONS_ALLOWED + ENTITY_EXTRA)


def make(scope: str, days: int, account: Optional[Dict[str, Any]], proof: Any = None) -> Dict[str, Any]:
    """Append a grant (the terminal's checks are the caller's: __main__ grant). Refused: a scope not offered, days out
    of 1..MAX_DAYS, an account that may not hold the scope, and for a person scope a proof that is not this very
    person's own (prove_person; spent here). Returns the record."""
    from agentic_core.auth import owner_ids
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    kind, vid = parse_scope(scope)
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= MAX_DAYS:
        raise Refused(f"refused: a grant lasts 1 to {MAX_DAYS} days")
    why = scope_allowed(kind, vid, account)
    if why:
        raise Refused(why)
    if kind == PERSON and not _spend_proof(proof, account):
        raise Refused(NOT_PROVEN)
    now = _now()
    rec = {"id": "grant-" + secrets.token_hex(8), "kind": KIND_MCP, "scope": scope,
           "account_id": owner_ids.account_id_of(account) if signin_mode() == "on" else None,
           "signin_mode": signin_mode(), "data_root": data_root(), "made_at": _stamp(now),
           "expires_at": _stamp(now + datetime.timedelta(days=days)), "projections": projections_for(kind),
           "made_at_terminal": True, "revoked_at": None}
    p = ledger_path()
    with store_lock(p):
        rows = ledger_ends.load(p)
        rows.append(rec)
        ledger_ends.save(p, rows)
    return rec


def revoke(grant_id: Any) -> bool:
    """Mark the grant revoked (never deleted). False when no such grant, or already revoked."""
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    if not isinstance(grant_id, str) or not GRANT_ID.match(grant_id):
        return False
    p = ledger_path()
    with store_lock(p):
        rows = ledger_ends.load(p)
        hit = [r for r in rows if isinstance(r, dict) and r.get("id") == grant_id and not r.get("revoked_at")]
        for r in hit:
            r["revoked_at"] = _stamp(_now())
        if hit:
            ledger_ends.save(p, rows)
    return bool(hit)


def current(grant_id: Any) -> Optional[Dict[str, Any]]:
    """The grant by its id when it is an MCP grant, not revoked and not expired; else None. Its id is checked before
    the ledger is read."""
    if not isinstance(grant_id, str) or not GRANT_ID.match(grant_id):
        return None
    try:
        rows = read()
    except Exception:                                      # noqa: BLE001 - a ledger not read whole grants nothing
        return None
    for r in rows:
        if r.get("id") == grant_id and r.get("kind") == KIND_MCP and not r.get("revoked_at"):
            exp = _parse(r.get("expires_at"))
            return r if exp is not None and exp > _now() else None
    return None


def start_mismatch(grant: Dict[str, Any]) -> Optional[str]:
    """S6 - the grant's sign-in mode and data root against this process's: the fixed sentence for a mismatch."""
    if grant.get("signin_mode") != signin_mode():
        return "mcp: refused: the grant was made with sign-in in another mode than this process's"
    if grant.get("data_root") != data_root():
        return "mcp: refused: the grant was made for another data root than this process's"
    return None


def call_allowed(grant: Dict[str, Any]) -> bool:
    """At every call: the grant still current and still this process's, and its account re-checked (is_owner for an
    entity scope, the administrator role for a platform scope; never may())."""
    from agentic_core.auth import owner_ids
    g = current(grant.get("id"))
    if g is None or start_mismatch(g) is not None:
        return False
    #  review 2 of G03 - the ledger's record is the one served: a record changed under the same id since the session
    #  started (its scope, account, projections or expiry) is not this grant, so nothing is widened in place
    if any(g.get(k) != grant.get(k) for k in SERVED_FIELDS):
        return False
    try:
        kind, vid = parse_scope(g.get("scope"))
    except Refused:
        return False
    if signin_mode() == "on":
        acct = _account_by_id(g.get("account_id"))
        if acct is None:
            return False
    else:
        acct = None
    if kind == "entity":
        ent = _entity(vid or "")
        return ent is not None and owner_ids.is_owner(acct, ent)
    if kind == PERSON:                                     # W2917 - the person themselves, re-read now
        return person_refusal(acct) is None
    return signin_mode() == "off" or (isinstance(acct, dict) and acct.get("role") == "admin")


def person_owns(grant: Dict[str, Any], vsb_id: Any) -> bool:
    """W2917 - for a person scope, at every read: the entity (its id checked first) is owned NOW by the grant's
    account. Never may(): an administrator's person scope reaches only the entities that administrator owns."""
    from agentic_core.assurance.entity import valid_id
    from agentic_core.auth import owner_ids
    if grant.get("scope") != PERSON or not valid_id(vsb_id) or signin_mode() != "on":
        return False
    acct = _account_by_id(grant.get("account_id"))
    ent = _entity(str(vsb_id))
    return acct is not None and ent is not None and owner_ids.is_owner(acct, ent)


#  FU-2643 (G37): the people a grant names besides its grantee - the consenting owner, the Board reviewer and the
#  revoker - are account ids too, replaced by the erased marker with that person's erasure (the grant is kept, and is
#  not revoked for it: only the grantee's own grants are)
NAMED_BY_ID = ("consented_by", "reviewed_by", "revoked_by",
               #  W3303/W3305 (G19): the person whose approval made a delegation or approved a peer
               "approved_by")


def erase_person(account_id: Any) -> int:
    """The erasure's step (the hook table's row HOOKS["mcp"], run by agentic_core.retention.erase): every grant of
    this account is revoked (if it was not) and its account id becomes "an erased account"; on every other grant
    that names this account as its consenter, reviewer or revoker (NAMED_BY_ID) that id becomes the same marker.
    No record is removed. Returns the records changed."""
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    if not isinstance(account_id, str) or not account_id:
        return 0
    p = ledger_path()
    if not p.exists():
        return 0
    with store_lock(p):
        rows = ledger_ends.load(p)
        n = 0
        for r in rows:
            if not isinstance(r, dict):
                continue
            hit = False
            if r.get("account_id") == account_id:
                r["account_id"] = ERASED
                r["revoked_at"] = r.get("revoked_at") or _stamp(_now())
                hit = True
            #  W2912 (G34): an agreement's decisions name each side's person by id; that person's erasure ends the
            #  agreement (a side no longer decided by a person) and the id becomes the marker. Nothing is removed
            for d in (r.get("decisions") or {}).values() if isinstance(r.get("decisions"), dict) else ():
                if isinstance(d, dict) and d.get("account_id") == account_id:
                    d["account_id"] = ERASED
                    r["revoked_at"] = r.get("revoked_at") or _stamp(_now())
                    r["revoked_by_side"] = r.get("revoked_by_side") or "erasure"
                    hit = True
            #  review 2 of G19: a delegation's principal names its person as "account:<id>" (interop/delegation.py)
            if r.get("principal") == "account:" + account_id:
                r["principal"] = ERASED
                hit = True
            for f in NAMED_BY_ID:
                if r.get(f) == account_id:
                    r[f] = ERASED
                    hit = True
            n += hit
        if n:
            #  G94: a peer this erasure revokes stays revoked whatever is put back over this file (revocations.py)
            from agentic_core.interop import revocations
            if not revocations.damaged():        # G99 fix run: a damaged record stops no erasure; the ledger's mark
                revocations.keep(rows)           # is appended at its next write after the Owner's repair
            ledger_ends.save(p, rows)
    return n
