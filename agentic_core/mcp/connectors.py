"""W2914 (MCP-E01, P14.13; merged round G23) - THE CONNECTOR KIT, against local reference servers only. A connector is
an outside service's MCP server, admitted one at a time only by the Owner (P14.17: a PERMITTED_USE row with the
Owner's dated decision, and the hold "MCP connectors" released). The round makes no account, uses no terms, no
credential and no outside host; it admits nothing. What the kit holds:

  * THE TEMPLATE: docs/MCP_SERVERS.json's connector_template, a row's shape for a connector (trust_class outside,
    proposed, a module under agentic_core.mcp.ref, credential_ref a NAME only), filled by from_template() and read by
    servers.check like any row.
  * THE SHAPES (shape_class): a tool's class by the verb that starts its name. A read (get, list, read, search, find,
    count, lookup, fetch, show) is S0. A create, update or send on an outside service (create, add, new, update, edit,
    set, change, move, rename, send, post, reply, forward, share, invite, publish, upload, delete, remove, archive,
    pay, book, cancel, submit, write) is S4: owner-reserved and REFUSED at every call (perimeter.call reads at_least()
    after the pinned class, so a connector's send pinned lower is still S4), and servers.check refuses such a tool
    appraised below S4.
  * A FIRST CONTACT QUARANTINES THE ROW (first_contact): a proposed row's server is listed once (client.list_tools:
    contained, the network none, nothing called) after the HEAD and the admission steps before the row's own appraisal
    (the switch, the PERMITTED_USE row and the Owner's dated decision; an outside row also the hold); the live tools'
    digests are returned for a person to appraise, and the row is QUARANTINED (lifecycle.quarantine) until a person
    writes its pinned descriptions and reinstates it at the terminal. A server's own words are digested, never read.
    first_contact_recorded() does the same from a recording of the one recorded-fixture kit (integration I12:
    agentic_core/adapters/recorded.py load and Replay; no second recording format or replay).
  * CREDENTIALS BY NAME (credential_scan): credential_ref is an environment variable's NAME, read on the Owner's
    machine at launch, never a value in the tree; the scan reads the texts of every tracked file the kit owns
    (SCANNED; the guard lists and hands them) for a key's shape.
Nothing here connects outward or reaches a model; an answer is data (material.py fences it)."""
from __future__ import annotations

import copy
import pathlib
import re
from typing import Any, Dict, Iterable, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
READ_VERBS = ("get", "list", "read", "search", "find", "count", "lookup", "fetch", "show")
WRITE_VERBS = ("create", "add", "new", "update", "edit", "set", "change", "move", "rename", "send", "post", "reply",
               "forward", "share", "invite", "publish", "upload", "delete", "remove", "archive", "pay", "book",
               "cancel", "submit", "write")
OWNER_RESERVED = "S4"
CLASS_ORDER = ("S0", "S1", "S2", "S3", "S4", "S5")
#  the tracked files the credential scan reads (the kit's own)
SCANNED = ("docs/MCP_SERVERS.json", "agentic_core/mcp/", "integration_tests/fixtures/mcp_ref/")
FIRST_CONTACT = "first contact: quarantined until a person writes its pinned descriptions and reinstates it"


class Refused(ValueError):
    """Nothing was launched or changed."""


def _words(tool_name: Any) -> List[str]:
    """The name's words: NFKC-folded, split at every non-alphanumeric and at each lower-to-upper case change."""
    import unicodedata
    name = unicodedata.normalize("NFKC", str(tool_name or ""))
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return [w for w in re.split(r"[^0-9a-z]+", name.casefold()) if w]


def shape_class(tool_name: Any) -> Optional[str]:
    """S4 for a tool shaped as a create, update or send; S0 for a read; None when its verb is neither (the person's
    pinned class stands). review 1 of G23 - a write's verb ANYWHERE in the name is S4 (a namespaced
    "mail_send_message", a verb-last "messages_send", "sendMessage"): only the first word was read, so those were
    appraisable below S4. Fail closed: a noun spelled as a write verb ("get_book") is S4 too."""
    words = _words(tool_name)
    if any(w in WRITE_VERBS for w in words):
        return OWNER_RESERVED
    if words and words[0] in READ_VERBS:
        return "S0"
    return None


def at_least(cls: Any, tool_name: Any) -> Any:
    """The class a call is read at: the pinned class, raised to S4 for a write's shape (never lowered)."""
    if shape_class(tool_name) == OWNER_RESERVED and (cls not in CLASS_ORDER or CLASS_ORDER.index(cls) < 4):
        return OWNER_RESERVED
    return cls


def template() -> Dict[str, Any]:
    """docs/MCP_SERVERS.json's connector_template (read whole: the file must read as servers.read does)."""
    import json
    doc = json.loads((ROOT / "docs" / "MCP_SERVERS.json").read_text(encoding="utf-8"))
    t = doc.get("connector_template")
    if not isinstance(t, dict):
        raise Refused("docs/MCP_SERVERS.json holds no connector_template")
    return t


def from_template(row_id: str, module: str, tools: Iterable[Dict[str, Any]], *, credential_ref: Optional[str] = None,
                  publisher: str, licence: str, credential: bool = False) -> Dict[str, Any]:
    """A connector row from the template: outside, proposed, each tool unappraised (null pins), checked by servers.check
    exactly as the file's rows are. merged round G85 (FU-3022): credential=True fills credential_ref with the one name
    the launch hands from, contain.credential_name(row_id) (WS_MCP_CREDENTIAL_<ROW ID>); a credential_ref given by
    hand must be that name, or servers.check refuses the row."""
    from agentic_core.mcp import servers
    from agentic_core.sandbox import contain
    if credential:
        credential_ref = contain.credential_name(row_id)
    t = copy.deepcopy(template())
    row = {k: t[k] for k in servers.ROW_KEYS if k in t}
    row.update(id=row_id, module=module, publisher=publisher, licence=licence, credential_ref=credential_ref,
               tools=[{"name": x["name"], "input_schema": x["input_schema"], "pinned_description": None,
                       "side_effect_class": None, "live_digest": None} for x in tools])
    servers.check({"changed_by": "the connector kit (a draft a person appraises)", "rows": [row]})
    return row


def _row(row_id: Any) -> Dict[str, Any]:
    from agentic_core.mcp import servers
    read = servers.read()
    row = (read.get("rows") or {}).get(row_id) if read.get("ok") and isinstance(row_id, str) else None
    if row is None:
        raise Refused("no MCP_SERVERS.json row by that id is read (or the file is not read whole)")
    return row


def _contact_admission(row_id: str) -> Dict[str, Any]:
    """The HEAD, then the admission steps before the row's own appraisal (a proposed row may be listed once); an
    outside row also needs the hold released. Returns the row; Refused naming the step."""
    from agentic_core.mcp import perimeter
    head = perimeter.head_refusal(agent="mcp_client", protocol="MCP")
    if head is not None:
        raise Refused(f"{head.step}: {head.why}")
    adm = perimeter.admission(row_id)
    row = adm.get("row") or _row(row_id)
    if not adm["admitted"] and not (adm["step"] == "row_admitted" and row.get("lifecycle") == "proposed"):
        raise Refused(f"{adm['step']}: {adm['why']}")
    if row.get("trust_class") == "outside" and not perimeter._hold_released():
        raise Refused(f"hold: the hold \"{perimeter.HOLD_WHAT}\" is not released by the Owner")
    return row


def resume_note(row: Dict[str, Any]) -> str:
    """G85 (FU-3022) - the Owner's note for resuming a quarantined row: what a person writes, and, for a row that
    names a credential, the ONE machine variable to set on the Owner's machine before reinstating it (its value never
    in the tree, never typed here)."""
    said = ("listed once; quarantined until a person writes each tool's pinned description, pins its class "
            "(a write's shape is S4) and its live digest, and reinstates the row at the terminal")
    if row.get("credential_ref"):
        said += (f"; before reinstating, set the machine variable {row['credential_ref']} on the Owner's machine "
                 "(its value is never written into the tree)")
    return said


def _quarantined(row_id: str, tools: Dict[str, str], how: str, row: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from agentic_core.mcp import lifecycle
    lifecycle.quarantine(row_id, FIRST_CONTACT + f" ({how})")
    return {"row": row_id, "quarantined": True, "live_digests": dict(sorted(tools.items())),
            "shapes": {n: shape_class(n) for n in sorted(tools)},
            "said": resume_note(row or {})}


def first_contact(row_id: Any) -> Dict[str, Any]:
    """A first contact with a row's server: listed once, contained, nothing called; the row quarantined."""
    from agentic_core.mcp import ceilings, client
    from agentic_core.mcp import lifecycle
    row = _contact_admission(row_id)
    #  review 1 of G23 - A FIRST CONTACT ALWAYS QUARANTINES: an end other than the listing's own (a slot refused, a
    #  launch or read that raised) quarantines the row before the error goes on
    try:
        with ceilings.child(client.new_token()):
            got = client.list_tools(row, seconds=ceilings.call_seconds(row), result_cap=ceilings.result_bytes(row))
    except BaseException:
        lifecycle.quarantine(row["id"], FIRST_CONTACT + " (its listing ended in an error)")
        raise
    if not got["ok"]:
        lifecycle.quarantine(row["id"], FIRST_CONTACT + " (its listing could not be read)")
        return {"row": row["id"], "quarantined": True, "live_digests": {}, "why": got["why"]}
    return _quarantined(row["id"], got["tools"], "listed by its contained server", row)


def first_contact_recorded(row_id: Any, recording_path: Any) -> Dict[str, Any]:
    """A first contact read from a recording of the one recorded-fixture kit (recorded.load, recorded.Replay): the
    recorded tools/list answer, digested; nothing launched; the row quarantined. An unrecorded listing is refused."""
    from agentic_core.adapters import recorded
    from agentic_core.mcp import client
    row = _row(row_id)
    rec = recorded.load(recording_path)
    status, body = recorded.Replay(rec).request("POST", "/tools/list")
    tools = (body or {}).get("tools") if status == 200 and isinstance(body, dict) else None
    if not isinstance(tools, list) or not all(isinstance(t, dict) and isinstance(t.get("name"), str) for t in tools):
        raise Refused("the recording's tools/list answer is not a list of tools")
    return _quarantined(row["id"], {t["name"]: client.tool_digest(t) for t in tools}, "read from its recording", row)


def recorded_answer(recording_path: Any, tool: str, arguments: Dict[str, Any]) -> List[str]:
    """A connector's answer replayed from its recording (recorded.Replay, matched on the tool and the arguments' pairs
    in order of name), screened by the kit's made-up-data screen (recorded.synthetic_refusal): text items only."""
    from agentic_core.adapters import recorded
    rec = recorded.load(recording_path)
    status, body = recorded.Replay(rec).request("POST", f"/tools/{tool}",
                                                [[k, str(v)] for k, v in sorted(arguments.items())])
    if status != 200 or not isinstance(body, dict) or not isinstance(body.get("content"), list):
        raise Refused("the recording's answer is not a tool result")
    why = recorded.synthetic_refusal(body)
    if why:
        raise Refused(f"a recorded answer holds what may be a person's record ({why})")
    return [str(c.get("text")) for c in body["content"] if isinstance(c, dict) and c.get("type") == "text"]


#  review 1 of G23 - the common shapes the first pattern missed: a prefixed key with more dashes ("sk-...-..."), a
#  fine-grained GitHub token, a Slack token's dashed parts, a Google API key, a JWT, a bearer header, and an unquoted
#  "key: value" / KEY=value assignment
_KEY_SHAPE = re.compile(r"\b(?:sk|rk|pk|ghp|gho|ghs|ghu|ghr|glpat|xox[abeoprs]|AKIA|ASIA)[-_]?[A-Za-z0-9]{12,}"
                        r"|\b(?:sk|rk|pk)-[A-Za-z0-9]{2,12}-[A-Za-z0-9_-]{16,}"
                        r"|\bgithub_pat_[A-Za-z0-9_]{20,}"
                        r"|\bxox[abeoprs]-(?:[A-Za-z0-9]+-){1,4}[A-Za-z0-9]{6,}"
                        r"|\bAIza[0-9A-Za-z_-]{30,}"
                        r"|\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"
                        r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
                        r"|(?i:\bbearer\s+[A-Za-z0-9._~+/-]{20,}=*)"
                        r"|(?i:(?:api[_-]?key|secret|token|password|passwd|credential)[\"']?\s*[:=]\s*"
                        r"(?:[\"'][^\"'\s]{12,}[\"']|(?=[A-Za-z0-9_+/.~-]*[0-9])(?=[A-Za-z0-9_+/.~-]*[A-Za-z])"
                        r"[A-Za-z0-9_+/.~-]{16,}(?![A-Za-z0-9_(.\[])))")


def credential_scan(texts: Dict[str, str]) -> List[Dict[str, Any]]:
    """Each text given ({path: text}: the guard hands it every tracked file under SCANNED) read for a credential's
    VALUE: [{path, line}], never the text found. credential_ref names a variable; a value is never in the tree. It
    reads no file itself (the guard lists and reads them)."""
    found = []
    for rel, text in texts.items():
        for i, line in enumerate(str(text).splitlines(), 1):
            if _KEY_SHAPE.search(line):
                found.append({"path": rel, "line": i})
    return found
