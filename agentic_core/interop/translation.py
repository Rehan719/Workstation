"""W3304 (AP-05, P17.5; merged round G19) - THE TRANSLATION MATRIX between the protocols and the platform's own terms.

docs/PROTOCOL_TRANSLATION.json is RENDERED from ROWS here (python -m agentic_core.interop.translation render; check
compares the file with ROWS byte for byte). Each row: {from, to, kind (lossless | conditional | unsupported), condition,
authority_effect}. authority_effect is "none" on every row and check() refuses any other value: a translation never
carries authority from one protocol to another (an A2A skill is never an MCP tool's grant; an A2A input-required is a
person's W2111 approval only when a person decides it). Authority comes only from admit()'s order: a person's
delegation, an approval, a grant of the platform's own.

Nothing here listens, connects, launches or reaches a model."""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATH = ROOT / "docs" / "PROTOCOL_TRANSLATION.json"
KINDS = ("lossless", "conditional", "unsupported")
AUTHORITY = "none"
ABOUT = ("W3304 (AP-05, P17.5; merged round G19): how a term of one protocol reads in the platform's own terms. "
         "Rendered from agentic_core/interop/translation.py ROWS; never edited by hand. authority_effect is none on "
         "every row: a translation never carries authority (a guard refuses any other value).")


def _row(frm: str, to: str, kind: str, condition: Optional[str]) -> Dict[str, Any]:
    return {"from": frm, "to": to, "kind": kind, "condition": condition, "authority_effect": AUTHORITY}


ROWS: List[Dict[str, Any]] = [
    _row("A2A task state", "N04 job state", "lossless", None),
    _row("A2A input-required", "W2111 approval", "conditional", "a person decides it; nothing else answers it"),
    _row("AG-UI interrupt", "W2111 approval", "conditional", "a person decides it; nothing else answers it"),
    _row("A2A artifact", "UEG record", "conditional", "its data class is declared; peer material stays peer material"),
    _row("A2A skill", "MCP tool", "unsupported", "a skill is never a tool's authority: a fresh grant is needed"),
    _row("ACP session/request_permission", "sandbox policy or W2111 approval", "conditional",
         "the sandbox policy answers only what it already allows; anything else is a person's approval"),
    _row("Agentic Commerce checkout", "marketplace purchase", "conditional",
         "synthetic money only (decision D4); a real payment is refused"),
    _row("A2A message", "peer_material", "conditional", "inbound content is data, fenced; never an instruction"),
    _row("A2A cancel", "N04 cancel", "lossless", None),
]
#  W3330 (AP-31, P17.30; merged round G36) - the Agentic Commerce <-> AP2 mapping table, written once in
#  agentic_core/interop/ap2/mapping.py (its lookup() refuses every pair without a lossless or conditional row, with the
#  reason) and carried here, so the matrix renders it
from agentic_core.interop.ap2 import mapping as _ap2_mapping  # noqa: E402

ROWS += [dict(r) for r in _ap2_mapping.ROWS]


def document() -> Dict[str, Any]:
    return {"about": ABOUT, "kinds": list(KINDS), "rows": ROWS}


def rendered() -> str:
    return json.dumps(document(), indent=1, ensure_ascii=True) + "\n"


def problems(doc: Any = None) -> List[str]:
    """Every way the matrix (ROWS, or a document read) breaks its rules: a kind not offered, an authority_effect other
    than "none", a conditional row with no condition."""
    rows = ROWS if doc is None else (doc.get("rows") if isinstance(doc, dict) else None)
    if not isinstance(rows, list):
        return ["the matrix holds no list of rows"]
    out = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict) or set(r) != {"from", "to", "kind", "condition", "authority_effect"}:
            out.append(f"row {i}: not a translation row")
            continue
        if r["kind"] not in KINDS:
            out.append(f"row {i}: kind {r['kind']!r} is not one of {', '.join(KINDS)}")
        if r["authority_effect"] != AUTHORITY:
            out.append(f"row {i}: authority_effect is {r['authority_effect']!r}; a translation never carries authority")
        if r["kind"] != "lossless" and not str(r.get("condition") or "").strip():
            out.append(f"row {i}: a {r['kind']} row says its condition")
    return out


def check() -> List[str]:
    out = problems()
    try:
        text = PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
    except OSError:
        return out + ["docs/PROTOCOL_TRANSLATION.json is missing: render it"]
    if text != rendered():
        out.append("docs/PROTOCOL_TRANSLATION.json is not ROWS rendered: render it")
    try:
        out += problems(json.loads(text))
    except ValueError:
        out.append("docs/PROTOCOL_TRANSLATION.json is not JSON")
    return out


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["render"]:
        bad = problems()
        if bad:
            print("\n".join(bad), file=sys.stderr)
            return 1
        PATH.write_text(rendered(), encoding="utf-8", newline="\n")
        print(f"rendered {len(ROWS)} rows")
        return 0
    if args == ["check"]:
        bad = check()
        print("\n".join(bad) if bad else f"ok: {len(ROWS)} rows, every authority_effect none")
        return 1 if bad else 0
    print("usage: python -m agentic_core.interop.translation render | check", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
