"""Each interface locale's coverage, stated (G48: W1904, P6.2 clause 5; decision 24).

Reads the interface's dictionaries (apps/workstation-superapp/src/lib/i18n.tsx's `const <code>: Dict = {...}` blocks,
and each flat dictionary file apps/workstation-superapp/src/locales/<code>.json that i18n.tsx loads) and writes
docs/LOCALE_COVERAGE.json: the English source strings (the translator workflow's source, agentic_core/religious_domain/
translations.py) and, for each locale, how many of the English keys its dictionary holds.

    python scripts/locale_coverage.py            # write the register
    python scripts/locale_coverage.py --check    # exit 1 when the register is not what the sources give

Nothing here calls a model or translates anything: it counts.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
I18N = ROOT / "apps/workstation-superapp/src/lib/i18n.tsx"
LOCALES_DIR = ROOT / "apps/workstation-superapp/src/locales"
OUT = ROOT / "docs/LOCALE_COVERAGE.json"
FILE_LOCALES = {"ms": "Bahasa Melayu"}           # the dictionaries kept as files, filled by the translator workflow
NAMES = {"en": "English", "ar": "Arabic", "fr": "French", "es": "Spanish", "ur": "Urdu", **FILE_LOCALES}
_BLOCK = re.compile(r"^const (\w+): Dict = \{\n(.*?)^\};", re.S | re.M)
_PAIR = re.compile(r"'((?:[^'\\]|\\.)+)'\s*:\s*'((?:[^'\\]|\\.)*)'")


def _blocks() -> dict:
    src = I18N.read_text(encoding="utf-8")
    out = {}
    for code, body in _BLOCK.findall(src):
        body = "\n".join(line for line in body.splitlines() if not line.strip().startswith("//"))
        out[code] = {k: v.replace("\\'", "'") for k, v in _PAIR.findall(body)}
    return out


def build() -> dict:
    dicts = _blocks()
    for code in FILE_LOCALES:
        p = LOCALES_DIR / f"{code}.json"
        held = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        dicts[code] = {k: v for k, v in held.items() if isinstance(v, str)}
    en = dicts.get("en", {})
    of = len(en)
    locales = {}
    for code, d in sorted(dicts.items()):
        if code == "en":
            continue
        n = len(set(d) & set(en))
        pct = round(100 * n / of, 1) if of else 0.0
        locales[code] = {"name": NAMES.get(code, code), "keys": n, "of": of, "percent": pct,
                         "kept_in": (f"apps/workstation-superapp/src/locales/{code}.json" if code in FILE_LOCALES
                                     else "apps/workstation-superapp/src/lib/i18n.tsx"),
                         "said": (f"{n} of the interface's {of} English strings ({pct}%); every other string is "
                                  "shown in English"),
                         **({"workflow": "the volunteer translator workflow, each string reviewed by a named "
                                         "person (translations.py)"} if code in FILE_LOCALES else {})}
    return {"about": ("Each interface locale's coverage, stated (W1904, P6.2 clause 5; decision 24). Written by "
                      "scripts/locale_coverage.py from the interface's dictionaries; --check keeps it true. 'source' "
                      "is the English the translator workflow translates from. No sacred text is in it or enters "
                      "the workflow (X10), and no model translates anything."),
            "source_locale": "en", "source": dict(sorted(en.items())), "locales": locales}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    got = build()
    text = json.dumps(got, ensure_ascii=False, indent=1) + "\n"
    if "--check" in argv:
        held = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if held != text:
            print("docs/LOCALE_COVERAGE.json is not what the dictionaries give: run python scripts/locale_coverage.py")
            return 1
        print("docs/LOCALE_COVERAGE.json is current")
        return 0
    OUT.write_bytes(text.encode("utf-8"))           # LF on every machine (W1189)
    for code, r in got["locales"].items():
        print(f"{code}: {r['said']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
