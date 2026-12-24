r"""W2400 (P11.1) - THE APPEARANCE CENSUS: every colour, size and direction class the tree draws, counted from source.

    python scripts/appearance_census.py                 # measure, print the totals, compare with the tracked file
    python scripts/appearance_census.py --write         # write docs/APPEARANCE_CENSUS.json (never edit it by hand)
    python scripts/appearance_census.py --app-source X  # read the page list from another copy of App.tsx

Standard library only. It reads source files as text and boots nothing: the page list comes from
scripts/audit_surface_census.py's own App.tsx parse (parse_pages and page_files, imported from that file, never
re-implemented), so the appearance census and the fidelity audit share one page denominator.

THE PARSE RULES (each is a way this instrument could report a count it does not have):
  - FILES: every routed page file (App.tsx's <Route path element> table, through audit_surface_census), every .tsx
    under src/components and packages/ui/src, and every other file Tailwind's content globs scan (index.html,
    src/**/*.{js,ts,jsx,tsx}, packages/ui/src/**/*.{ts,tsx}) as kind "other", so a colour drawn from App.tsx, a page's
    own part or a lib file is counted too. Test files (*.test.*, *.spec.*) are not counted: they draw nothing.
  - A CLASS is a token that starts the text or follows white space, a quote, a backtick, `{`, `(` or `,`; it may carry
    variant prefixes (`hover:`, `md:`, `group-hover:`) and `!`. A colour class is ROLE-NAME[/ALPHA]: ROLE one of text,
    bg, border(-x/y/t/r/b/l/s/e), ring(-offset), divide, outline (role group "border"), from/via/to ("gradient"),
    fill/stroke ("fill_stroke"), placeholder/shadow/decoration/caret/accent ("other"); NAME a Tailwind palette name
    (slate-800 ...), white, black, a name tailwind.config.js defines, or a semantic utility DESIGN_TOKENS.json defines.
  - ARBITRARY colour: ROLE-[#...], ROLE-[rgb(...)], ROLE-[hsl(...)], ROLE-[color:...]. HEX: every #rgb, #rgba,
    #rrggbb or #rrggbbaa literal in the file's text (an arbitrary hex class counts in both). SMALL: text-[Npx], N < 12.
  - SIDES: physical ml/mr/pl/pr/left/right-*, logical ms/me/ps/pe/start/end-* (negatives included).
  - UNRESOLVED: a class built at run time (ROLE-${...}, ROLE-PALETTE-${...}, 'ROLE-' + x) cannot be counted; each such
    site is listed by line as UNRESOLVED, never skipped.
  - PAIRS (for scripts/contrast_census.py): a class list is one quoted string or one template literal; every text
    colour and background colour written in it without a variant prefix is a pair. G79 (FU-2237): a template's
    branches are told apart (drawn_lists: its static text with one string of each ${...}, or none), so a pair one
    branch alone never draws is not listed; an interpolation that joins strings is read whole with the static text,
    as before: the census over-reports rather than misses.
  - PINNED: a line of integration_tests/*.py where a one-line string literal holding a colour class or a small size
    is followed by ` in ` (a positive membership assert), inside a test that names the file; listed under the file
    whose text holds that literal (exactly, or with white space collapsed), with the test's name and the line.
  - RATCHET: totals.raw_hex, totals.arbitrary_colour and totals.names_outside_tokens may fall and never rise above
    the tracked file's values (the guard compares); a fall is written by the next --write.
"""
from __future__ import annotations

import argparse
import ast
import collections
import importlib.util
import itertools
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = "apps/workstation-superapp"
UI = "packages/ui/src"
OUT = "docs/APPEARANCE_CENSUS.json"
TOKENS = "docs/DESIGN_TOKENS.json"
RATCHET_KEYS = ("raw_hex", "arbitrary_colour", "names_outside_tokens")

PALETTE = ("slate", "gray", "zinc", "neutral", "stone", "red", "orange", "amber", "yellow", "lime", "green", "emerald",
           "teal", "cyan", "sky", "blue", "indigo", "violet", "purple", "fuchsia", "pink", "rose")
SHADES = ("50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950")
BASE_NAMES = ("white", "black")
ROLE_GROUP = {"text": "text", "bg": "bg", "divide": "border", "outline": "border", "from": "gradient",
              "via": "gradient", "to": "gradient", "fill": "fill_stroke", "stroke": "fill_stroke",
              "placeholder": "other", "shadow": "other", "decoration": "other", "caret": "other", "accent": "other"}
ROLE_RE = r"text|bg|border(?:-[xytrblse])?|ring(?:-offset)?|divide|outline|from|via|to|fill|stroke|placeholder|shadow|decoration|caret|accent"
#  a class token starts the text or follows white space, a quote, a backtick, `{`, `(` or `,`
_START = r"(?<![^\s'\"`{(,])"
_VARIANTS = r"(?P<var>(?:[^\s'\"`:]+:)*)!?"


def role_group(role: str) -> str:
    if role.startswith("border") or role.startswith("ring"):
        return "border"
    return ROLE_GROUP[role]


def _load_surface_census():
    """audit_surface_census.py's own App.tsx parse, imported from the file (it boots nothing at import)."""
    spec = importlib.util.spec_from_file_location("_w2400_audit_surface_census", ROOT / "scripts/audit_surface_census.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


#  the colour names tailwind.config.js adds beside the palette: the base's five brand names, and `border` (the base's
#  rgba, now the semantic border-subtle; a use of it is a name outside the token set)
CONFIG_NAMES = ("aura", "border", "highlight", "sovereign", "surface", "vital")


def semantic_classes(tokens: dict) -> dict[str, str]:
    """{class: semantic name} for every semantic utility the token file defines (text-ink, bg-canvas, border-subtle)."""
    out = {}
    colour_names = set(BASE_NAMES) | set(CONFIG_NAMES)
    for name, spec in (tokens.get("semantic") or {}).items():
        if name in colour_names or re.fullmatch(r"(?:" + "|".join(PALETTE) + r")-\d+", name):
            continue   # a semantic name that is itself a colour name (surface) is counted once, as that name
        for role in spec.get("roles") or []:
            if role == "border":
                out["border-" + (name[len("border-"):] if name.startswith("border-") else name)] = name
            elif role in ("text", "bg"):
                out[f"{role}-{name}"] = name
            elif role in ("ring", "outline"):
                out[f"{role}-{name}"] = name
    return out


def _rx(tokens: dict):
    names = [f"{p}-{s}" for p in PALETTE for s in SHADES] + list(BASE_NAMES) + list(CONFIG_NAMES)
    alt = "|".join(sorted((re.escape(n) for n in names), key=len, reverse=True))
    colour = re.compile(_START + _VARIANTS + rf"(?P<role>{ROLE_RE})-(?P<name>{alt})"
                        r"(?:/(?P<alpha>\d+|\[[^\]\s]+\]))?(?![\w-])")
    sem = semantic_classes(tokens)
    semantic = None
    if sem:
        salt = "|".join(sorted((re.escape(c) for c in sem), key=len, reverse=True))
        semantic = re.compile(_START + _VARIANTS + rf"(?P<cls>{salt})(?:/(?P<alpha>\d+|\[[^\]\s]+\]))?(?![\w-])")
    return colour, semantic, sem


ARBITRARY = re.compile(_START + r"(?:[^\s'\"`:]+:)*!?(?:" + ROLE_RE + r")-\[(?:#|rgba?\(|hsla?\(|color:)[^\]\s]*\]")
HEX = re.compile(r"(?<![\w&#])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w])")
SMALL = re.compile(_START + r"(?:[^\s'\"`:]+:)*!?text-\[(\d+(?:\.\d+)?)px\]")
UPPER = re.compile(_START + r"(?:[^\s'\"`:]+:)*!?uppercase(?![\w-])")
BLACK = re.compile(_START + r"(?:[^\s'\"`:]+:)*!?font-black(?![\w-])")
ANIMATE = re.compile(_START + r"(?:[^\s'\"`:]+:)*!?animate-[a-z0-9-]+")
_SIDE_VALUE = r"-(?:\d+(?:\.\d+)?(?:/\d+)?|px|auto|full|\[[^\]\s]+\])(?![\w-])"
PHYSICAL = re.compile(_START + r"(?:[^\s'\"`:]+:)*!?-?(?:ml|mr|pl|pr|left|right)" + _SIDE_VALUE)
LOGICAL = re.compile(_START + r"(?:[^\s'\"`:]+:)*!?-?(?:ms|me|ps|pe|start|end)" + _SIDE_VALUE)
UNRESOLVED = re.compile(r"(?<![\w-])(?:" + ROLE_RE + r")-(?:(?:" + "|".join(PALETTE) + r")-)?\$\{"
                        r"|['\"](?:" + ROLE_RE + r")-['\"]\s*\+")
LITERAL = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"|`[^`]*`")
LARGE = re.compile(r"(?<![\w-])text-(?:[2-9]xl)(?![\w-])")
LARGE_BOLD = re.compile(r"(?<![\w-])text-xl(?![\w-])")
BOLD = re.compile(r"(?<![\w-])font-(?:bold|extrabold|black)(?![\w-])")


def _is_test(p: pathlib.Path) -> bool:
    return ".test." in p.name or ".spec." in p.name


def _norm_alpha(a: str | None) -> str | None:
    if a is None:
        return None
    if a.startswith("["):
        v = a[1:-1]
        try:
            f = float(v[:-1]) / 100 if v.endswith("%") else float(v)
        except ValueError:
            return a
        return str(round(f * 100, 2)).rstrip("0").rstrip(".")
    return a


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def file_set(root: pathlib.Path, app_source: pathlib.Path | None = None, overrides: dict | None = None):
    """(pages, files): the routed pages through audit_surface_census's parse, and every file the census reads with
    its kind (page, component, ui, other), in a fixed order."""
    asc = _load_surface_census()
    src_dir = root / APP / "src"
    app_text = (app_source.read_text(encoding="utf-8") if app_source is not None
                else (src_dir / "App.tsx").read_text(encoding="utf-8"))
    pgs, redirects, unparsed, declared = asc.parse_pages(app_text)
    imports = asc.page_files(app_text)
    files: dict[str, dict] = {}
    pages = []
    for p in pgs:
        imp = imports.get(p["component"])
        rel = None
        if imp:
            for ext in (".tsx", ".ts", "/index.tsx", "/index.ts"):
                cand = src_dir / (imp[2:] + ext)
                if cand.is_file():
                    rel = cand.relative_to(root).as_posix()
                    break
        pages.append({"path": p["path"], "component": p["component"], "file": rel})
        if rel:
            files.setdefault(rel, {"kind": "page", "routes": []})["routes"].append(p["path"])
    for base, kind, pats in ((src_dir / "components", "component", ("*.tsx",)),
                             (root / UI, "ui", ("*.tsx",)),
                             (src_dir, "other", ("*.tsx", "*.ts", "*.jsx", "*.js")),
                             (root / UI, "other", ("*.ts",))):
        found = sorted({q for pat in pats for q in base.rglob(pat) if q.is_file() and not _is_test(q)})
        for q in found:
            files.setdefault(q.relative_to(root).as_posix(), {"kind": kind})
    if (root / APP / "index.html").is_file():
        files.setdefault(f"{APP}/index.html", {"kind": "other"})
    for rel in sorted(overrides or {}):
        if rel not in files:
            kind = ("component" if rel.startswith(f"{APP}/src/components/") else
                    "ui" if rel.startswith(f"{UI}/") else "other")
            files[rel] = {"kind": kind}
    head = {"pages": len(pages), "page_files": sum(1 for f in files.values() if f["kind"] == "page"),
            "redirects": len(redirects), "unparsed": len(unparsed), "route_tags_declared": declared}
    return pages, files, head


_QUOTED = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"")
_BRANCHES_CAP = 64


def drawn_lists(lit: str) -> list[str]:
    """G79 (FU-2237) - the class lists one literal can draw. A quoted string is one list. A template literal is its
    static text with, from each ${...}, one of the strings quoted in it (or none): the branches of a ternary or an
    `&&` are told apart, so a pair one branch alone never draws is not listed. An interpolation that joins strings
    (+, a comma, an array, a nested template) is read whole, with the static text, as before; so is a template with
    more than 64 combinations. Every class list a branch can draw is still read: the census never misses a pair."""
    if not lit.startswith("`"):
        return [lit]
    body, static, alts, i = lit[1:-1], [], [], 0
    while i < len(body):
        j = body.find("${", i)
        if j < 0:
            static.append(body[i:])
            break
        static.append(body[i:j])
        depth, k = 1, j + 2
        while k < len(body) and depth:
            depth += {"{": 1, "}": -1}.get(body[k], 0)
            k += 1
        expr = body[j + 2:k - 1]
        blank = _QUOTED.sub("''", expr)
        if re.search(r"[+,\[\]`]", blank):
            static.append(" " + expr + " ")
        else:
            alts.append([q.group(0)[1:-1] for q in _QUOTED.finditer(expr)] + [""])
        i = k
    combos = 1
    for a in alts:
        combos *= len(a)
    if combos > _BRANCHES_CAP:
        return [lit]
    base = " ".join(static)
    return [base + " " + " ".join(choice) for choice in itertools.product(*alts)] if alts else [base]


def measure_file(text: str, tokens: dict, rx=None) -> dict:
    colour, semantic, sem = rx or _rx(tokens)
    names: dict[str, collections.Counter] = {}
    text_colours = collections.Counter()
    for m in colour.finditer(text):
        names.setdefault(m.group("name"), collections.Counter())[role_group(m.group("role"))] += 1
        if m.group("role") == "text":
            text_colours[m.group("name") + (f"/{_norm_alpha(m.group('alpha'))}" if m.group("alpha") else "")] += 1
    if semantic is not None:
        for m in semantic.finditer(text):
            cls = m.group("cls")
            role = "bg" if cls.startswith("bg-") else "border" if cls.startswith("border-") else (
                "text" if cls.startswith("text-") else "border")
            names.setdefault(sem[cls], collections.Counter())[role] += 1
            if role == "text":
                text_colours[sem[cls] + (f"/{_norm_alpha(m.group('alpha'))}" if m.group("alpha") else "")] += 1
    pairs = collections.Counter()
    for lit in LITERAL.finditer(text):
        whole = lit.group(0)
        if "text-" not in whole or "bg-" not in whole:
            continue
        found: set = set()
        for chunk in drawn_lists(whole):
            fg, bg = set(), set()
            for m in colour.finditer(chunk):
                if m.group("var"):
                    continue
                key = m.group("name") + (f"/{_norm_alpha(m.group('alpha'))}" if m.group("alpha") else "")
                if m.group("role") == "text":
                    fg.add(key)
                elif m.group("role") == "bg":
                    bg.add(key)
            if semantic is not None:
                for m in semantic.finditer(chunk):
                    if m.group("var"):
                        continue
                    key = sem[m.group("cls")] + (f"/{_norm_alpha(m.group('alpha'))}" if m.group("alpha") else "")
                    (fg if m.group("cls").startswith("text-") else bg if m.group("cls").startswith("bg-") else set()).add(key)
            large = bool(LARGE.search(chunk) or (LARGE_BOLD.search(chunk) and BOLD.search(chunk)))
            found |= {(f, b, large) for f, b in itertools.product(sorted(fg), sorted(bg))}
        for key in sorted(found):
            pairs[key] += 1
    small = [float(n) for n in SMALL.findall(text)]
    return {
        "names": {n: dict(sorted(c.items())) for n, c in sorted(names.items())},
        "arbitrary_colour": [m.group(0).strip() for m in ARBITRARY.finditer(text)],
        "raw_hex": len(HEX.findall(text)),
        "small_sizes": sum(1 for n in small if n < 12),
        "uppercase": len(UPPER.findall(text)),
        "font_black": len(BLACK.findall(text)),
        "animate": len(ANIMATE.findall(text)),
        "physical_sides": len(PHYSICAL.findall(text)),
        "logical_sides": len(LOGICAL.findall(text)),
        "unresolved": [{"line": _line_of(text, m.start()), "site": text[m.start(): m.start() + 40].split("\n")[0]}
                       for m in UNRESOLVED.finditer(text)],
        "text_colours": dict(sorted(text_colours.items())),
        "pairs": [[f, b, large, n] for (f, b, large), n in sorted(pairs.items())],
    }


_PIN_LIT = re.compile(r"""(?<![\w])([rbuf]{0,2})("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')(\s*\)?\s+in\s)?""")
_PIN_CLASS = re.compile(r"(?<![\w-])(?:" + ROLE_RE + r")-(?:(?:" + "|".join(PALETTE) + r")-(?:" + "|".join(SHADES)
                        + r")|white|black|aura|highlight|vital|sovereign|surface|\[(?:#|rgba?\(|hsla?\()[^\]\s]*\])"
                        r"(?![\w-])|(?<![\w-])text-\[\d+(?:\.\d+)?px\]")
_TEST_DEF = re.compile(r"^(?:async )?def (test_\w+)\(", re.M)
_FILE_NAME = re.compile(r"[\w.-]+\.(?:tsx|ts|html)\b")


def pinned_lines(root: pathlib.Path, file_texts: dict[str, str]) -> tuple[dict[str, list], list]:
    """{census file: [{test, line, file_of_test}]} and the pins no named file holds (listed, never dropped)."""
    by_base = collections.defaultdict(list)
    for rel in file_texts:
        by_base[rel.rsplit("/", 1)[-1]].append(rel)
    flat = {rel: " ".join(t.split()) for rel, t in file_texts.items()}
    out: dict[str, list] = collections.defaultdict(list)
    loose = []
    for tf in sorted((root / "integration_tests").glob("*.py")):
        text = tf.read_text(encoding="utf-8")
        defs = [(m.start(), m.group(1)) for m in _TEST_DEF.finditer(text)]
        for i, (start, name) in enumerate(defs):
            body = text[start: defs[i + 1][0] if i + 1 < len(defs) else len(text)]
            named = sorted({rel for fn in _FILE_NAME.findall(body) for rel in by_base.get(fn, [])})
            first = _line_of(text, start)
            for j, line in enumerate(body.split("\n")):
                for m in _PIN_LIT.finditer(line):
                    if "f" in m.group(1).lower() or not _PIN_CLASS.search(m.group(2)):
                        continue
                    asserted_in = bool(m.group(3)) and not re.search(r"\bnot\s*$", line[: m.start()])
                    try:
                        lit = ast.literal_eval(m.group(1) + m.group(2))
                    except (ValueError, SyntaxError):
                        continue
                    if not isinstance(lit, str):
                        continue
                    pin = {"test": name, "line": first + j, "in": tf.relative_to(root).as_posix()}
                    holders = [rel for rel in named if lit in file_texts[rel] or " ".join(lit.split()) in flat[rel]]
                    for rel in holders:
                        out[rel].append(pin)
                    if not holders and asserted_in:
                        loose.append(dict(pin, literal=lit[:80]))
    return out, loose


def load_tokens(root: pathlib.Path) -> dict:
    p = root / TOKENS
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def measure(root: pathlib.Path = ROOT, app_source: pathlib.Path | None = None, tokens: dict | None = None,
            overrides: dict | None = None, pinned: bool = True) -> dict:
    """The census of the tree at root. overrides {repo-relative posix path: text} stands a file's text in (a planted
    class in a fixture page) without writing the tree."""
    tokens = load_tokens(root) if tokens is None else tokens
    rx = _rx(tokens)
    pages, files, denom = file_set(root, app_source, overrides)
    texts = {}
    for rel in files:
        if overrides and rel in overrides:
            texts[rel] = overrides[rel]
        else:
            texts[rel] = (root / rel).read_text(encoding="utf-8")
    token_names = set(tokens.get("names") or {}) | set(tokens.get("semantic") or {})
    per_file = []
    names = collections.Counter()
    by_role = collections.Counter()
    totals = collections.Counter()
    kinds = collections.Counter()
    unresolved = []
    for rel, meta in files.items():
        m = measure_file(texts[rel], tokens, rx)
        kinds[meta["kind"]] += 1
        for n, roles in m["names"].items():
            for r, c in roles.items():
                names[n] += c
                by_role[r] += c
        for k in ("raw_hex", "small_sizes", "uppercase", "font_black", "animate", "physical_sides", "logical_sides"):
            totals[k] += m[k]
        totals["arbitrary_colour"] += len(m["arbitrary_colour"])
        unresolved += [dict(u, file=rel) for u in m["unresolved"]]
        per_file.append(dict({"path": rel}, **meta, **m))
    pins, loose = pinned_lines(root, texts) if pinned else ({}, [])
    for f in per_file:
        f["pinned"] = pins.get(f["path"], [])
    outside = sorted(n for n in names if n not in token_names)
    totals = {"files": len(files), "files_by_kind": dict(sorted(kinds.items())), "names": len(names),
              "uses": sum(names.values()), "uses_by_role": dict(sorted(by_role.items())), **dict(sorted(totals.items())),
              "names_outside_tokens": len(outside), "unresolved_templates": len(unresolved),
              "pinned_lines": len({(p["in"], p["line"]) for v in pins.values() for p in v})}
    return {
        "about": ("W2400 (P11.1) - written by scripts/appearance_census.py --write, never by hand. Counts are the parse "
                  "rules' own (the script's docstring states each); nothing here is a visual judgement."),
        "denominator": denom,
        "pages": pages,
        "totals": totals,
        "ratchet": {k: totals[k] for k in RATCHET_KEYS},
        "names": dict(sorted(names.items(), key=lambda kv: (-kv[1], kv[0]))),
        "outside_tokens": outside,
        "unresolved": unresolved,
        "pinned_unattributed": loose,
        "files": per_file,
    }


def ratchet_rises(fresh: dict, tracked: dict) -> list[str]:
    """Each ratchet total that rose above the tracked file's value (a fall is fine: the next --write records it)."""
    out = []
    for k in RATCHET_KEYS:
        was = (tracked.get("ratchet") or {}).get(k)
        now = fresh["ratchet"][k]
        if was is None or now > was:
            out.append(f"{k}: {was} -> {now}")
    return out


def dump(doc: dict) -> str:
    """The census as JSON: one line per page and per file, so a diff shows which file moved."""
    rows = {k: doc[k] for k in ("pages", "files")}
    head = json.dumps({k: v for k, v in doc.items() if k not in rows}, indent=1, ensure_ascii=False)
    tail = ",\n".join(f' "{k}": [\n' + ",\n".join("  " + json.dumps(r, ensure_ascii=False, sort_keys=False)
                                                     for r in v) + "\n ]" for k, v in rows.items())
    return head[:-2] + ",\n" + tail + "\n}\n"


def _head(root: pathlib.Path) -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short=8", "HEAD"], cwd=str(root), capture_output=True,
                              text=True, timeout=20).stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--app-source", type=pathlib.Path, default=None)
    a = ap.parse_args(argv)
    fresh = measure(ROOT, a.app_source)
    t = fresh["totals"]
    if not fresh["pages"] or not t["files"] or not t["uses"]:
        #  an App.tsx parse that found no route, or a tree with no file drawing a colour, is not a census
        print(f"REFUSED: the appearance census examined nothing ({len(fresh['pages'])} pages, {t['files']} files, "
              f"{t['uses']} colour uses); nothing written", file=sys.stderr)
        return 2
    print(f"pages {fresh['denominator']['pages']} ({t['files_by_kind']}); {t['names']} names, {t['uses']} uses; "
          f"{t['arbitrary_colour']} arbitrary; {t['raw_hex']} hex; {t['small_sizes']} small; {t['uppercase']} uppercase;"
          f" {t['physical_sides']} physical / {t['logical_sides']} logical; {t['unresolved_templates']} unresolved; "
          f"{t['pinned_lines']} pinned lines; outside the tokens: {fresh['outside_tokens'] or 'none'}")
    if a.write:
        doc = {"about": fresh.pop("about"), "head": _head(ROOT), **fresh}
        with open(ROOT / OUT, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(dump(doc))
        print("wrote", OUT)
        return 0
    tracked_p = ROOT / OUT
    if not tracked_p.is_file():
        print("no tracked census: run with --write", file=sys.stderr)
        return 1
    rises = ratchet_rises(fresh, json.loads(tracked_p.read_text(encoding="utf-8")))
    for r in rises:
        print("RATCHET ROSE:", r, file=sys.stderr)
    if fresh["outside_tokens"]:
        print("names outside docs/DESIGN_TOKENS.json:", fresh["outside_tokens"], file=sys.stderr)
    return 1 if rises or fresh["outside_tokens"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
