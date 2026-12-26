"""Merged round G85 (FU-2866 and FU-2867; P14.14, P17.13) - THE RULES BY WHICH A STORED SCHEMA IS MADE FROM ANOTHER.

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
  personal_examples_removed/1  (G44b's review 1, FU-3449; the commerce schema of 2026-04-17). The same rule, for a published
                           file whose examples write a made-up person: an example value holding an e-mail address, a
                           person's contact member (PERSON_KEYS) or a postal address is dropped whole, and a telephone
                           number in a `description` becomes [example removed]. Refused if an e-mail address is left
                           anywhere. Both sha256 and every pointer are recorded in the same members.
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
PERSONAL_REMOVED = "personal_examples_removed/1"
REMOVED = "[example removed]"
#  FU-3449 - what makes an example a person's: an address, or a member only a person's (or a place's) record has
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
#  G160 (FU-2869): the release's other files write a card (its holder's name and number stand beside exp_month) and a
#  device's network address, so those members make an example a person's too; a date in prose is no telephone number
PERSON_KEYS = frozenset({"email", "phone", "phone_number", "first_name", "last_name", "full_name", "line_one", "exp_month",
                         "ip_address"})
_PHONE = re.compile(r"(?<![\w+])(?!\d{4}-\d\d-\d\d(?!\d))\+?\d[\d ()\-]{8,}\d(?!\w)")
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


def _models(value: Any) -> bool:
    return bool(_shapes(json.dumps(value, ensure_ascii=False)))


def _personal(value: Any) -> bool:
    if isinstance(value, dict):
        return bool(PERSON_KEYS & set(value)) or any(_personal(v) for v in value.values())
    if isinstance(value, list):
        return any(_personal(v) for v in value)
    return isinstance(value, str) and bool(EMAIL.search(value))


def _no_span(text: str) -> str:
    return _SPAN.sub(lambda m: "`" + REMOVED + "`" if _shapes(m.group(1)) else m.group(0), text)


def _walk(node: Any, path: List[str], removed: List[str], names: bool = False, drop: Any = _models,
          prose: Any = _no_span) -> Any:
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            here = path + [k]
            if names:                                   # a map of names: each value is a schema
                out[k] = _walk(v, here, removed, drop=drop, prose=prose)
                continue
            if k == "examples" and isinstance(v, list):
                kept = []
                for i, item in enumerate(v):
                    if drop(item):
                        removed.append(_ptr(here + [str(i)]))
                    else:
                        kept.append(item)
                if kept:
                    out[k] = kept
                continue
            if k == "example":
                if drop(v):
                    removed.append(_ptr(here))
                else:
                    out[k] = v
                continue
            if k in _VALUES:
                out[k] = v
                continue
            if k == "description" and isinstance(v, str):
                new = prose(v)
                if new != v:
                    removed.append(_ptr(here))
                out[k] = new
                continue
            out[k] = _walk(v, here, removed, names=k in _NAME_MAPS and isinstance(v, dict), drop=drop, prose=prose)
        return out
    if isinstance(node, list):
        return [_walk(v, path + [str(i)], removed, drop=drop, prose=prose) for i, v in enumerate(node)]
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


def remove_personal(data: bytes) -> Tuple[bytes, List[str]]:
    """personal_examples_removed/1 (see the module): (the stored file's bytes, the pointers the rule changed). DeriveRefused
    when the published file is not JSON, when nothing was removed, or when an e-mail address or a model-name shape is left."""
    try:
        doc = json.loads(data.replace(b"\r\n", b"\n").decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise DeriveRefused("refused: the published schema is not JSON (UTF-8)") from None
    removed: List[str] = []
    made = _walk(doc, [], removed, drop=_personal, prose=lambda t: _PHONE.sub(REMOVED, t))
    text = json.dumps(made, indent=4, ensure_ascii=False) + "\n"
    if EMAIL.search(text) or _shapes(text):
        raise DeriveRefused("refused: an e-mail address or a model-name shape is left outside an example; the rule is "
                            "not widened and nothing is stored")
    if not removed:
        raise DeriveRefused("refused: the published file holds no example of a person, so it is stored as it is")
    return text.encode("utf-8"), removed


#  the rules that take values out of a published file, by name: what vendor and check --upstream both run
REMOVALS = {EXAMPLES_REMOVED: remove_examples, PERSONAL_REMOVED: remove_personal}


def rule_names() -> Dict[str, str]:
    from agentic_core.interop import proto_schema
    return {EXAMPLES_REMOVED: "the published file's example values carrying model-name shapes removed",
            PERSONAL_REMOVED: "the published file's example values that write a made-up person removed",
            proto_schema.RULE: "a JSON Schema generated from the vendored proto by " + proto_schema.GENERATOR}
