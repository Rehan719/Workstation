"""Merged round G85 (FU-2866 and FU-2867; P14.14, P17.13) - THE TWO RULES BY WHICH A STORED SCHEMA IS MADE FROM ANOTHER.

The compatibility register (docs/PROTOCOL_REGISTER.json) stores a schema file as it was published, except where an
entry carries `derived_from`, which names the rule that made the stored file and what it was made from:

  examples_removed/1       (MCP 2026-07-28; the Owner's ruling of 23 Dec 2026, decision sheet A4, FU-2768, FU-2866).
                           The published schema's examples name AI models, and a vendored file never carries a model-
                           name shape (agentic_core/model_tag.py MODEL_ID; the rule is NOT loosened). The stored file is
                           the published one with exactly those example values removed: under an `examples` keyword each
                           item carrying a shape is dropped (and the keyword with it once empty); an `example` keyword
                           carrying one is dropped; inside a `description`, each `backtick` span carrying one becomes
                           `[example removed]` (review 1: keys of properties/$defs are names, never keywords; no other
                           string is touched). Nothing else changes; the result is written as JSON with four-space
                           indents and a final line end (each pointer names the value's place in the PUBLISHED file).
                           If ANY shape is left after the rule (in a key, in plain prose, in a default), nothing is
                           stored: refused. The entry records the published file's sha256 (upstream_sha256, pinned by
                           the ruling before the file is read), the stored file's (sha256), and the JSON pointer of
                           each value the rule changed (removed). The published file is never stored; the check
                           re-derives the stored file from it wherever the Owner hands it in (`protocol_register.py
                           check --upstream FILE`), and every check refuses a model-name shape in the stored file.
  proto_to_json_schema/1   (A2A 1.0.1). The stored a2a_from_proto.json is generated from the VENDORED a2a.proto by the
                           named, pinned generator agentic_core/interop/proto_schema.py (its sha256 pinned in the
                           entry); the check regenerates it from the vendored proto every time and compares. (G93's
                           landing: a2a.json is the published bundle the Owner vendored, not generated; FU-2867.)

This module reads bytes and returns bytes: it writes nothing and connects nowhere."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Tuple

EXAMPLES_REMOVED = "examples_removed/1"
REMOVED = "[example removed]"
_SPAN = re.compile(r"`([^`\n]{1,400})`")


class DeriveRefused(ValueError):
    """A fixed sentence: nothing was made, nothing is stored."""


def _shapes(text: str) -> List[str]:
    from agentic_core.model_tag import MODEL_ID
    return sorted({m.group(0) for m in MODEL_ID.finditer(text)})


def _ptr(path: List[str]) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in path)


#  review 1 of G85: the rule reads the schema's own structure. The keys of a map of names (properties, $defs ...) are
#  names, never keywords: a property or definition called `example` is a definition, never dropped. A value an instance
#  is held to (enum, const, default) and a kept example are copied unchanged, and a backtick span is replaced only in
#  a `description`: a shape anywhere else ($comment, title, pattern, an enum, a const, a default) is left, so the
#  whole file is refused.
_NAME_MAPS = frozenset({"properties", "patternProperties", "$defs", "definitions", "dependentSchemas", "dependencies"})
_VALUES = frozenset({"enum", "const", "default"})


def _walk(node: Any, path: List[str], removed: List[str], names: bool = False) -> Any:
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            here = path + [k]
            if names:                                   # a map of names: each value is a schema
                out[k] = _walk(v, here, removed)
                continue
            if k == "examples" and isinstance(v, list):
                kept = []
                for i, item in enumerate(v):
                    if _shapes(json.dumps(item, ensure_ascii=False)):
                        removed.append(_ptr(here + [str(i)]))
                    else:
                        kept.append(item)
                if kept:
                    out[k] = kept
                continue
            if k == "example":
                if _shapes(json.dumps(v, ensure_ascii=False)):
                    removed.append(_ptr(here))
                else:
                    out[k] = v
                continue
            if k in _VALUES:
                out[k] = v
                continue
            if k == "description" and isinstance(v, str):
                new = _SPAN.sub(lambda m: "`" + REMOVED + "`" if _shapes(m.group(1)) else m.group(0), v)
                if new != v:
                    removed.append(_ptr(here))
                out[k] = new
                continue
            out[k] = _walk(v, here, removed, names=k in _NAME_MAPS and isinstance(v, dict))
        return out
    if isinstance(node, list):
        return [_walk(v, path + [str(i)], removed) for i, v in enumerate(node)]
    return node


def remove_examples(data: bytes) -> Tuple[bytes, List[str]]:
    """examples_removed/1 (see the module): (the stored file's bytes, the pointers the rule changed). DeriveRefused when
    the published file is not JSON, or when a model-name shape is left after the rule (nothing is stored then)."""
    try:
        doc = json.loads(data.replace(b"\r\n", b"\n").decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise DeriveRefused("refused: the published schema is not JSON (UTF-8)") from None
    removed: List[str] = []
    made = _walk(doc, [], removed)
    text = json.dumps(made, indent=4, ensure_ascii=False) + "\n"
    left = _shapes(text)
    if left:
        raise DeriveRefused(f"refused: {len(left)} model-name shape(s) remain after the examples are removed (in a "
                            "key, prose outside an example, or another value); the rule is not widened and nothing "
                            "is stored")
    if any(_shapes(p) for p in removed):
        raise DeriveRefused("refused: a removed value's pointer itself carries a model-name shape; nothing is stored")
    return text.encode("utf-8"), removed


def rule_names() -> Dict[str, str]:
    from agentic_core.interop import proto_schema
    return {EXAMPLES_REMOVED: "the published file's example values carrying model-name shapes removed",
            proto_schema.RULE: "a JSON Schema generated from the vendored proto by " + proto_schema.GENERATOR}
