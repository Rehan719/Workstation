"""W2001 (P7.4; merged round N01, 2026-12-04) - THE PERMITTED-USE AND PROVIDER-FEATURE REGISTERS, read whole and strictly.

docs/PERMITTED_USE.json holds one row per intended use of an outside service (an answer for a person, development review
and build, replaying a made-up calibration set, a research summary, training data for a native model, an entity's
customer-facing work, and each scholarly provider as "retrieval, not a model"): what the use carries (W899's data
classes, and repository_text, the class N05's W2009 adds), the terms it rests on, each quoted from the page read on
2026-12-04 with its address and date or "not checked", its status and who may change it. docs/PROVIDER_FEATURES.json
holds each feature of the outside provider and each scholarly provider: its release (GA, beta with the beta's header, or
"not checked"), retention, a fee note that names no figure, and the uses it is approved for or "not approved".

"permitted" here means registered permitted in this file and nothing more: a status the Owner registered, never a
statement about the platform and a term or a law, which neither file nor anything this module serves makes.

  permitted(use_class, data_class)   True only when both files read whole and well formed, the use's row is a model
                                     use registered permitted, it carries data_class, and data_class is not one the
                                     Owner's rulings keep on the platform (data_class.BARRED)
  feature_approved(feature, use_class)  True only when both files read well formed, the feature's row is approved
                                     for use_class by name, and that use is registered permitted

A MALFORMED ROW REFUSES THE WHOLE FILE: a row with no status or an unknown one, a use or feature id given twice, a class
the data-class register does not know (or a kept class in a permitted row), a quote without its address or date, a beta
without its header, a fee note with a figure in it, an approval naming a use the other file does not hold, a scholarly
provider admitted with no dated decision, or the compliance words. The JSON itself is read strictly too (review 1):
a key given twice in one object, NaN or Infinity, a byte-order mark, anything after the document, a value of the
wrong type where a text or a list of texts is read, or a date that is no calendar day refuses the file. Then
permitted() and feature_approved() answer False for everything: admission (W2003) admits nothing. Nothing here is
called by the gateway yet (W2003 wires it).

READ ON EACH CALL, CACHED BY WHAT THE FILE IS: the cache is keyed on the path, its inode, its size and its mtime and ctime
in nanoseconds (the M30 review 2 lesson: size and mtime alone serve a replaced file's old rows), and a file that changes
while it is read is refused for that call.

GET /api/v1/organism/permitted-use serves both registers to an administrator (app_mvp mounts it behind require_admin:
every other account is refused before this module runs, with the same body for each, and no row in it)."""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter

ROOT = pathlib.Path(__file__).resolve().parents[2]
PERMITTED_USE = ROOT / "docs" / "PERMITTED_USE.json"
PROVIDER_FEATURES = ROOT / "docs" / "PROVIDER_FEATURES.json"
STATUSES = ("permitted", "barred", "held")
USE_TYPES = ("model use", "retrieval, not a model",
             #  W2901 (MCP-A01, P14.1): an MCP host on the Owner's machine, which hands what the platform's stdio server
             #  answers to its own (usually outside) model, and an MCP server the platform's client would call, which
             #  is not a model. Both rows are held with admission false; admission is the row only (mcp_admitted)
             "MCP host on the Owner's machine", "MCP server, not a model",
             #  G95 (MCP-B02, P14.10): an MCP host reached over the network, under a person's own sign-in; held the same way
             "MCP host over the network",
             #  G149 (FU-2844; P17.38): an agent of another party, reached by an open protocol (A2A and its siblings). A
             #  row describes ONE peer by its id in the one ledger, and is held until the Owner's dated decision
             "protocol peer, not a model")
MCP_HOST = "MCP host on the Owner's machine"
MCP_SERVER = "MCP server, not a model"
MCP_REMOTE = "MCP host over the network"
PROTOCOL_PEER = "protocol peer, not a model"
_PEER_ID = re.compile(r"^peer-[0-9a-f]{32}\Z")
#  the only classes an MCP host row may carry: the two non-personal ones (the design's B3)
MCP_HOST_CLASSES = ("platform_metadata", "entity_metadata")
FEATURE_TYPES = ("model provider feature", "retrieval, not a model")
RELEASES = ("GA", "beta", "not checked")
NOT_CHECKED = "not checked"
NOT_APPROVED = "not approved"
#  a class a round still to land adds to agentic_core/ai/data_class.py; it is known here by name until then
PENDING_CLASSES = {"repository_text": "repository text: the class N05's W2009 adds to agentic_core/ai/data_class.py"}
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
#  the compliance words (review 1 added meets and satisfies): no register says the platform keeps to a term or law
_CLAIM = re.compile(r"\b(?:complies|compliant|compliance with|lawful|meets|satisf(?:y|ies|ied))\b|permitted by law",
                    re.IGNORECASE)
_FIGURE = re.compile(r"[$£€%]|\b(?:USD|GBP|EUR|dollars?|pounds?|euros?|pence|cents?|per ?cent)\b", re.IGNORECASE)
REFUSED_SAID = ("refused: a register could not be read whole or is malformed, so nothing is registered permitted and "
                "no feature is approved")

router = APIRouter(prefix="/api/v1/organism", tags=["permitted-use"])
_CACHE: Dict[str, Tuple[tuple, Dict[str, Any]]] = {}
_LOCK = threading.Lock()


class Malformed(ValueError):
    pass


def _key(path: pathlib.Path) -> tuple:
    from agentic_core.config import file_identity          # G193 (FU-3570): through a descriptor
    return (str(path), *file_identity(path))


def _known_classes() -> Dict[str, str]:
    from agentic_core.ai import data_class as _dc
    return {**_dc.CLASSES, **PENDING_CLASSES}


def _barred() -> Dict[str, str]:
    from agentic_core.ai import data_class as _dc
    return dict(_dc.BARRED)


def _strict_object(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    """json's object hook: a key given twice in one object refuses the file (json.loads alone keeps the last)."""
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise Malformed(f"the key {k!r} is given twice in one object")
        out[k] = v
    return out


def _no_constant(name: str) -> Any:
    raise Malformed(f"{name} is not a value a register holds")


def _date(v: Any) -> bool:
    if not isinstance(v, str) or not _DATE.match(v):
        return False
    try:
        datetime.date.fromisoformat(v)
    except ValueError:
        return False
    return True


def _texts(v: Any, where: str) -> List[str]:
    """A list of distinct non-empty texts (an empty list is one)."""
    if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v) or len(set(v)) != len(v):
        raise Malformed(f"{where}: not a list of distinct texts")
    return v


def _text(v: Any, where: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise Malformed(f"{where}: not a non-empty text")
    return v


def _term(t: Any, where: str) -> None:
    if not isinstance(t, dict):
        raise Malformed(f"{where}: a term is not an object")
    _text(t.get("document"), f"{where}.document")
    if t.get("state") == NOT_CHECKED:
        if "quote" in t:
            raise Malformed(f"{where}: a term said not checked carries a quote")
        return
    _text(t.get("quote"), f"{where}.quote")
    if not str(t.get("url") or "").startswith("https://"):
        raise Malformed(f"{where}: a quote without the address of the page it was read from")
    if not _date(t.get("read_on")):
        raise Malformed(f"{where}: a quote without the date it was read")


def _rows(d: Any, name: str) -> List[Dict[str, Any]]:
    if not isinstance(d, dict) or not isinstance(d.get("rows"), list) or not d["rows"]:
        raise Malformed(f"{name}: no rows")
    _text(d.get("changed_by"), f"{name}.changed_by")
    if _CLAIM.search(json.dumps(d, ensure_ascii=False)):
        raise Malformed(f"{name}: it carries a word that claims the platform keeps to a term or a law, which no "
                        "register here may say")
    ids = set()
    for i, r in enumerate(d["rows"]):
        if not isinstance(r, dict):
            raise Malformed(f"{name} row {i}: not an object")
        rid = _text(r.get("id"), f"{name} row {i}.id")
        if rid in ids:
            raise Malformed(f"{name}: the id {rid} is given twice")
        ids.add(rid)
        _text(r.get("what"), f"{name} {rid}.what")
    return d["rows"]


def check_uses(d: Any) -> Dict[str, Dict[str, Any]]:
    known, barred = _known_classes(), _barred()
    out = {}
    for r in _rows(d, "PERMITTED_USE.json"):
        rid = r["id"]
        if r.get("type") not in USE_TYPES:
            raise Malformed(f"{rid}: type {r.get('type')!r} is not one of {USE_TYPES}")
        if r.get("status") not in STATUSES:
            raise Malformed(f"{rid}: status {r.get('status')!r} is not one of {STATUSES}")
        _text(r.get("changed_by"), f"{rid}.changed_by")
        carries = _texts(r.get("carries"), f"{rid}.carries")
        for c in carries:
            if c not in known:
                raise Malformed(f"{rid}: {c!r} is not a data class the register knows")
            if r["status"] == "permitted" and c in barred:
                raise Malformed(f"{rid}: a permitted row carries {c}, which the Owner's rulings keep on the platform")
        terms = r.get("terms")
        if not isinstance(terms, list) or not terms:
            raise Malformed(f"{rid}: no term, quoted or \"not checked\"")
        for j, t in enumerate(terms):
            _term(t, f"{rid}.terms[{j}]")
        if r["type"] in (MCP_HOST, MCP_REMOTE):
            for c in carries:
                if c not in MCP_HOST_CLASSES:
                    raise Malformed(f"{rid}: an MCP host row carries only {', '.join(MCP_HOST_CLASSES)}, not {c}")
        if r["type"] == MCP_SERVER and carries:
            raise Malformed(f"{rid}: an MCP server row carries no class (it is not a model)")
        if r["type"] == PROTOCOL_PEER:
            #  G149 (FU-2844) - one peer a row, named by its id and never by a label, an address or a list; the two
            #  non-personal classes only; no other row names the same peer, so one decision is one peer's (OD-M7)
            if not isinstance(r.get("peer"), str) or not _PEER_ID.match(r["peer"]):
                raise Malformed(f"{rid}: a protocol peer's row names one peer by its id")
            if any(o.get("peer") == r["peer"] for o in out.values()):
                raise Malformed(f"{rid}: another row names the same peer")
            for c in carries:
                if c not in MCP_HOST_CLASSES:
                    raise Malformed(f"{rid}: a protocol peer's row carries only {', '.join(MCP_HOST_CLASSES)}, not {c}")
        elif "peer" in r:
            raise Malformed(f"{rid}: only a protocol peer's row names a peer")
        if r["type"] in (MCP_HOST, MCP_SERVER, MCP_REMOTE, PROTOCOL_PEER):
            #  W2901 - held until the Owner's dated decision: admitted or permitted without one refuses the whole file
            if not isinstance(r.get("admission"), bool):
                raise Malformed(f"{rid}: {'a protocol peer' if r['type'] == PROTOCOL_PEER else 'an MCP'} row without its "
                                "admission")
            dec = r.get("admission_decision")
            if (r["admission"] or r["status"] == "permitted") and not (
                    isinstance(dec, dict) and dec.get("by") == "the Owner" and _date(dec.get("on"))):
                raise Malformed(f"{rid}: admitted or permitted with no dated decision of the Owner's")
        if r["type"] == "retrieval, not a model":
            if carries:
                raise Malformed(f"{rid}: a retrieval row carries no class to a model")
            if not isinstance(r.get("admission"), bool):
                raise Malformed(f"{rid}: a retrieval row without its admission")
            dec = r.get("admission_decision")
            if (r["admission"] or r["status"] == "permitted") and not (
                    isinstance(dec, dict) and dec.get("by") == "the Owner" and _date(dec.get("on"))):
                raise Malformed(f"{rid}: admitted or permitted with no dated decision of the Owner's")
        out[rid] = r
    return out


def check_features(d: Any, uses: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    out = {}
    for r in _rows(d, "PROVIDER_FEATURES.json"):
        rid = r["id"]
        if r.get("type") not in FEATURE_TYPES:
            raise Malformed(f"{rid}: type {r.get('type')!r} is not one of {FEATURE_TYPES}")
        if r.get("release") not in RELEASES:
            raise Malformed(f"{rid}: release {r.get('release')!r} is not one of {RELEASES}")
        if r["release"] == "beta":
            _text(r.get("beta_header"), f"{rid}.beta_header")
        rt = r.get("release_term")
        if not isinstance(rt, dict) or not (rt.get("state") == NOT_CHECKED or "quote" in rt):
            raise Malformed(f"{rid}: its release rests on no quoted term and is not said \"not checked\"")
        if "quote" in rt:
            _term(rt, f"{rid}.release_term")
        elif r["release"] != NOT_CHECKED:
            raise Malformed(f"{rid}: release {r['release']} is said without the quote it rests on")
        _text(r.get("retention"), f"{rid}.retention")
        if _FIGURE.search(_text(r.get("fee_note"), f"{rid}.fee_note")):
            raise Malformed(f"{rid}: the fee note names a figure (prices are W2003's table)")
        appr = r.get("approved_for")
        if appr != NOT_APPROVED:
            if not isinstance(appr, list) or not appr:
                raise Malformed(f"{rid}: approved_for is neither \"not approved\" nor a list of distinct uses")
            _texts(appr, f"{rid}.approved_for")
            for u in appr:
                if u not in uses:
                    raise Malformed(f"{rid}: approved for {u!r}, which PERMITTED_USE.json does not hold")
        if r["type"] == "retrieval, not a model":
            if not isinstance(r.get("admission"), bool):
                raise Malformed(f"{rid}: a retrieval row without its admission")
            if (r["admission"] or appr != NOT_APPROVED) and f"{rid}" not in uses:
                raise Malformed(f"{rid}: admitted or approved with no row in PERMITTED_USE.json")
        out[rid] = r
    return out


def _read(path: pathlib.Path, check: Callable[[Any], Dict[str, Dict[str, Any]]], also: tuple = ()) -> Dict[str, Any]:
    """`also`: the key of a file the check reads too (the features are checked against the uses)."""
    try:
        before = _key(path) + also
    except OSError as exc:
        return {"ok": False, "why": f"{path.name} could not be read ({exc.__class__.__name__})"}
    with _LOCK:
        hit = _CACHE.get(str(path))
        if hit and hit[0] == before:
            return hit[1]
    try:
        raw = path.read_bytes()
        after = _key(path) + also
    except OSError as exc:
        return {"ok": False, "why": f"{path.name} could not be read ({exc.__class__.__name__})"}
    if after != before:
        return {"ok": False, "why": f"{path.name} changed while it was read; it is read again on the next call"}
    try:
        #  strict JSON: a BOM and anything after the document are refused by json itself; a key given twice, NaN and
        #  Infinity by the hooks; a value of the wrong type by the checks (a TypeError there is a malformed file too)
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_object, parse_constant=_no_constant)
        rows = check(doc)
        res = {"ok": True, "doc": doc, "rows": rows}
    except (UnicodeDecodeError, ValueError, TypeError, AttributeError) as exc:   # Malformed is a ValueError
        res = {"ok": False, "why": f"{path.name} is malformed: {exc}"}
    with _LOCK:
        _CACHE[str(path)] = (before, res)
    return res


def registers() -> Dict[str, Any]:
    """Both files, each read whole (or its cached reading while it is the same file). The features are checked against
    the uses only when the uses read well formed."""
    uses = _read(PERMITTED_USE, check_uses)
    if not uses["ok"]:
        return {"ok": False, "why": uses["why"]}
    try:
        also = _key(PERMITTED_USE)
    except OSError as exc:
        return {"ok": False, "why": f"{PERMITTED_USE.name} could not be read ({exc.__class__.__name__})"}
    feats = _read(PROVIDER_FEATURES, lambda d: check_features(d, uses["rows"]), also)
    if not feats["ok"]:
        return {"ok": False, "why": feats["why"]}
    return {"ok": True, "uses": uses, "features": feats}


def permitted(use_class: str, data_class: str) -> bool:
    reg = registers()
    if not reg["ok"] or not isinstance(use_class, str) or not isinstance(data_class, str):
        return False
    row = reg["uses"]["rows"].get(use_class)
    return bool(row and row.get("type") == "model use" and row.get("status") == "permitted"
                and data_class in (row.get("carries") or []) and data_class not in _barred())


def mcp_admitted(use_id: str) -> bool:
    """W2901 (MCP-A01) - ADMISSION IS THE PERMITTED_USE ROW ONLY. True only when the register reads whole and well formed
    and the named row is an MCP row with admission true and the Owner's dated decision (check_uses refuses the file
    otherwise). No change-control record (an integration_add among them, which is LOW and auto-approved) is admission."""
    reg = registers()
    if not reg["ok"] or not isinstance(use_id, str):
        return False
    row = reg["uses"]["rows"].get(use_id)
    return bool(row and row.get("type") in (MCP_HOST, MCP_SERVER, MCP_REMOTE) and row.get("admission") is True)


def peer_row(peer_id: Any) -> Optional[Dict[str, Any]]:
    """G149 (FU-2844; P17.38) - the row that describes this one peer, or None (no row, or a register not read whole). Its
    `admission` is true only with the Owner's dated decision (check_uses refuses the file otherwise). It admits nothing by
    being read: interop/peers.permitted_use_admitted answers False for every peer until the Owner's engagement (P17.38),
    and the round that carries that out makes it read this row."""
    reg = registers()
    if not reg["ok"] or not isinstance(peer_id, str):
        return None
    return next((r for r in reg["uses"]["rows"].values() if r.get("type") == PROTOCOL_PEER and r["peer"] == peer_id), None)


def feature_approved(feature: str, use_class: str) -> bool:
    reg = registers()
    if not reg["ok"] or not isinstance(feature, str) or not isinstance(use_class, str):
        return False
    f = reg["features"]["rows"].get(feature)
    use = reg["uses"]["rows"].get(str(use_class))
    return bool(f and isinstance(f.get("approved_for"), list) and use_class in f["approved_for"]
                and use and use.get("status") == "permitted")


@router.get("/permitted-use")
async def permitted_use_register():
    """The two registers, for an administrator (mounted behind require_admin). A register that cannot be read whole or
    is malformed is answered with why, and with no row: nothing is then registered permitted."""
    reg = registers()
    if not reg["ok"]:
        return {"state": "refused", "said": REFUSED_SAID, "why": reg["why"], "permitted_use": [],
                "provider_features": []}
    pu, pf = reg["uses"]["doc"], reg["features"]["doc"]
    return {"state": "read", "said": ("both registers were read whole and are well formed; \"permitted\" means "
                                      "registered permitted here by the Owner, and no row here is a statement "
                                      "about the platform and a term or a law"),
            "status_words": pu.get("status_words"), "changed_by": pu.get("changed_by"),
            "permitted_use": pu["rows"], "provider_features": pf["rows"]}
