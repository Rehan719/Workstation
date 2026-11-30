"""THE FIX RULE'S CHECK (plan item P5.10, clause 2; the enforcer of lesson M-CORR-07) - does a fix's guard read the
whole answer?

    python scripts/fix_rule_check.py [--json]                       # the register's fix rows and the guards they name
    python scripts/fix_rule_check.py --guard <file>::<test name>    # one guard, read the way the check reads it

M-CORR-07 (the Owner's ruling of 2026-10-13): a fix reviews the whole answer its function returns, and its guard
asserts the property over the whole payload, not over the one field the finding named.

WHICH GUARDS. A row closed through `followups.py close` from W1819 on carries `closed_on`. Of those, a tier-1 or tier-2
row (a truth defect on a reached surface or an invisible shortfall: the findings the lesson came from) whose close note
names its guard ("held by test_w...", the close notes' own words) is this check's subject, and each guard named is
read from integration_tests/ (a name that is a prefix reads every test function it begins). A row
closed before W1819 carries no `closed_on` and is not held to the rule here; it is counted, never read as passing.

HOW A GUARD IS READ (its own source, parsed; nothing is run). An ANSWER is what a route returned: `<x>.json()`, or a
name bound to one. A WHOLE READ is a read of an answer entire: json.dumps / str / repr / set / sorted / list / dict of
it, an equality with it (alone or inside a tuple or list compared whole), a loop over it or over its items(), values() or keys(), or a call that walks it (a function
whose name says walk, whole or every). A response's BODY TEXT (`<x>.text` or `<x>.content`, or a name bound to one)
is read whole when it is compared (in, not in, ==, !=), looped over or passed to a call; a slice of it (`r.text[:200]`,
an assertion's message) is not a read. An answer passed whole to a test's own helper (a plain function name, not a
builtin such as len or isinstance) is a whole read: the helper reads it (review 1 of M03: the isolation guards read
the body text whole, `any(m in r.text ...)`, and were refused). A FIELD READ is `answer[...]` or `answer.get(...)`.
  WHOLE           the guard reads an answer whole at least once;
  FIELD_ONLY      it reads answers only field by field (the fields are named): REFUSED;
  NOT_ASSESSABLE  it reads no route answer, so what it asserts over a function's own return is not seen here.

WHAT IT CANNOT SEE. Whether the fix READ the whole answer before it was written (M-CORR-07's why_not_enforced still
says so); whether a whole read asserts anything useful; an answer that is not a route's. It is a screen over the guard's
text, not a proof, and it says which guards it could not find.

Exit 1 when a subject guard reads only fields or cannot be found; 2 when it examined nothing (no subject row); else 0.
"""
import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs" / "FOLLOWUPS.json"
TESTS = ROOT / "integration_tests"
GUARD_NAME = re.compile(r"\btest_w\d+[a-z]?\w*")
HELD_BY = re.compile(r"held by ((?:test_w\d+[a-z]?\w*)(?:(?:, | and | or )test_w\d+[a-z]?\w*)*)")
WHOLE_CALLS = {"dumps", "str", "repr", "set", "sorted", "list", "dict", "frozenset", "tuple"}
WALKERS = ("walk", "whole", "every")
TEXT_ATTRS = ("text", "content")
NOT_HELPERS = {"len", "isinstance", "bool", "print", "type", "id", "hasattr", "getattr", "int", "float", "callable",
               "issubclass", "vars", "dir", "hash"}
SUBJECT_TIERS = (1, 2)
SINCE = "W1819"
MAX_FUNC_LINES = 4000             # a guard longer than this is read up to here, and the reading says so


def _func_source(text, name):
    """The source of top-level `def name(` in a test file, up to the next top-level statement; None when absent."""
    m = re.search(rf"(?m)^def {re.escape(name)}\(", text)
    if not m:
        return None
    rest = text[m.start():]
    first = rest.find("\n") + 1 or len(rest)
    nxt = re.search(r"(?m)^(?:def |class |async def |@|[A-Za-z_])", rest[first:])
    body = rest[: first + nxt.start()] if nxt else rest
    return "\n".join(body.splitlines()[:MAX_FUNC_LINES])


def _is_json_call(n):
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "json"
            and not n.args and not n.keywords)


def read_guard(src):
    """WHOLE, FIELD_ONLY or NOT_ASSESSABLE for one guard's source, with what was seen."""
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return {"verdict": "NOT_ASSESSABLE", "why": f"its source could not be parsed ({exc.msg})", "fields": []}
    answers = set()
    for n in ast.walk(tree):                         # names bound to an answer, in any assignment form
        if isinstance(n, (ast.Assign, ast.AnnAssign, ast.NamedExpr)) and _is_json_call(getattr(n, "value", None)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            answers |= {t.id for t in targets if isinstance(t, ast.Name)}

    def is_answer(x):
        return _is_json_call(x) or (isinstance(x, ast.Name) and x.id in answers)

    def _is_text_attr(x):            # <response>.text / .content; never self.text (a planted fake's own field)
        return (isinstance(x, ast.Attribute) and x.attr in TEXT_ATTRS
                and not (isinstance(x.value, ast.Name) and x.value.id == "self"))
    texts = set()
    for n in ast.walk(tree):                         # names bound to a response's body text
        if isinstance(n, (ast.Assign, ast.AnnAssign, ast.NamedExpr)) and _is_text_attr(getattr(n, "value", None)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            texts |= {t.id for t in targets if isinstance(t, ast.Name)}

    def is_text(x):
        return _is_text_attr(x) or (isinstance(x, ast.Name) and x.id in texts)

    seen_answer, whole, fields = False, [], set()
    for n in ast.walk(tree):
        if is_answer(n):
            seen_answer = True
        #  a body text read whole counts as an answer seen; its slice in an assertion's message does not
        if isinstance(n, ast.Compare) and any(isinstance(o, (ast.In, ast.NotIn, ast.Eq, ast.NotEq)) for o in n.ops) \
                and any(is_text(x) for x in [n.left, *n.comparators]):
            whole.append("answer.text compared")
            seen_answer = True
        elif isinstance(n, (ast.For, ast.comprehension)) and is_text(n.iter):
            whole.append("for ... in answer.text")
            seen_answer = True
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") != "loads" and any(is_text(a) for a in n.args):
            whole.append("call(answer.text)")
            seen_answer = True
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id not in NOT_HELPERS \
                and n.func.id not in WHOLE_CALLS and any(is_answer(a) for a in n.args):
            whole.append(f"{n.func.id}(answer)")
        if isinstance(n, ast.Call):
            fname = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            if fname in WHOLE_CALLS and n.args and is_answer(n.args[0]):
                whole.append(f"{fname}(answer)")
            elif any(w in fname.lower() for w in WALKERS) and any(is_answer(a) for a in n.args):
                whole.append(f"{fname}(answer)")
            elif isinstance(n.func, ast.Attribute) and is_answer(n.func.value):
                if n.func.attr in ("items", "values", "keys"):
                    whole.append(f"answer.{n.func.attr}()")
                elif n.func.attr == "get" and n.args:
                    k = n.args[0]
                    fields.add(str(k.value) if isinstance(k, ast.Constant) else ast.unparse(k))
        elif isinstance(n, ast.Compare) and any(isinstance(o, (ast.Eq, ast.NotEq)) for o in n.ops):
            #  the answer itself, or the answer inside a tuple or list compared whole ((r.status_code, r.json()) == ...)
            if any(is_answer(x) or (isinstance(x, (ast.Tuple, ast.List)) and any(is_answer(e) for e in x.elts))
                   for x in [n.left, *n.comparators]):
                whole.append("answer == ...")
        elif isinstance(n, (ast.For, ast.comprehension)) and is_answer(n.iter):
            whole.append("for ... in answer")
        elif isinstance(n, ast.Subscript) and is_answer(n.value):
            k = n.slice
            fields.add(str(k.value) if isinstance(k, ast.Constant) else ast.unparse(k))
    if not seen_answer:
        return {"verdict": "NOT_ASSESSABLE", "fields": [],
                "why": "it reads no route answer, so what it asserts over a function's own return is not seen here"}
    if whole:
        return {"verdict": "WHOLE", "whole_reads": sorted(set(whole))[:6], "fields": sorted(fields)[:12]}
    return {"verdict": "FIELD_ONLY", "fields": sorted(fields)[:12],
            "why": ("it reads the answer only field by field (" + ", ".join(sorted(fields)[:6]) + "): M-CORR-07 asks "
                    "for the property over the whole payload")}


def _test_texts(tests):
    out = {}
    for p in sorted(pathlib.Path(tests).glob("test_*.py")):
        try:
            out[p.name] = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    return out


def find_guard(name, texts):
    for fname, text in texts.items():
        src = _func_source(text, name)
        if src is not None:
            return fname, src
    return None, None


def subjects(register):
    """The rows the rule holds (closed from W1819 on, tier 1 or 2, a guard named) and the closed rows it does not."""
    rows = [r for r in (register.get("items") or []) if isinstance(r, dict) and r.get("status") == "done"]
    held, before = [], 0
    for r in rows:
        if not r.get("closed_on"):
            before += 1
            continue
        if r.get("tier") not in SUBJECT_TIERS:
            continue
        guards = sorted({g for m in HELD_BY.findall(str(r.get("close_note") or "")) for g in GUARD_NAME.findall(m)})
        if guards:
            held.append({"id": r.get("id"), "tier": r.get("tier"), "closed_by": r.get("closed_by"), "guards": guards})
    return held, before


def check(register, tests=TESTS):
    held, before = subjects(register)
    texts = _test_texts(tests) if held else {}
    out = []
    for row in held:
        for g in row["guards"]:
            fname, src = find_guard(g, texts)
            # a close note names a guard by its prefix (test_w1819); read every test function it names
            if src is None:
                full = [m.group(1) for t in texts.values()
                        for m in re.finditer(rf"(?m)^def ({re.escape(g)}\w*)\(", t)]
                for f in full:
                    fname, src = find_guard(f, texts)
                    out.append({"row": row["id"], "guard": f, "file": fname, **read_guard(src)})
                if not full:
                    out.append({"row": row["id"], "guard": g, "file": None, "verdict": "NOT_FOUND",
                                "why": "no test function of that name is in integration_tests/"})
                continue
            out.append({"row": row["id"], "guard": g, "file": fname, **read_guard(src)})
    return {"subject_rows": len(held), "closed_before_the_rule": before, "guards": out,
            "refused": [g for g in out if g["verdict"] in ("FIELD_ONLY", "NOT_FOUND")],
            "rule": "M-CORR-07: a fix's guard asserts the property over the whole payload",
            "basis": ("a screen over each guard's own source: a route answer read whole at least once, or read only "
                      "field by field. Whether the fix read the whole answer is not seen here (M-CORR-07's "
                      "why_not_enforced); a guard reading no route answer is NOT_ASSESSABLE, never a pass by default")}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--guard" in argv:
        spec = argv[argv.index("--guard") + 1] if argv.index("--guard") + 1 < len(argv) else ""
        path, _, name = spec.partition("::")
        try:
            src = _func_source(pathlib.Path(path).read_text(encoding="utf-8"), name) if name else None
        except OSError as exc:
            print(f"REFUSING: {path} could not be read ({exc.__class__.__name__})")
            return 2
        if src is None:
            print(f"REFUSING: no test function {name or '(none named)'} in {path}: nothing was examined")
            return 2
        got = read_guard(src)
        print(json.dumps(got, indent=1) if "--json" in argv else f"{name}: {got['verdict']}"
              + (f" - {got.get('why')}" if got.get("why") else ""))
        return 1 if got["verdict"] == "FIELD_ONLY" else 0
    reg_path = pathlib.Path(argv[argv.index("--register") + 1]) if "--register" in argv else REGISTER
    tests = pathlib.Path(argv[argv.index("--tests") + 1]) if "--tests" in argv else TESTS
    try:
        register = json.loads(reg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"REFUSING: the register could not be read ({exc.__class__.__name__}), so no guard was examined")
        return 2
    got = check(register, tests)
    if "--json" in argv:
        print(json.dumps(got, indent=1))
    else:
        print(f"the fix rule (M-CORR-07): {got['subject_rows']} row(s) closed since {SINCE} at tier 1 or 2 name a "
              f"guard; {len(got['guards'])} guard(s) read; {len(got['refused'])} refused; "
              f"{got['closed_before_the_rule']} closed row(s) predate the rule and are not held to it here")
        for g in got["guards"]:
            print(f"  {g['row']:<8} {g['guard'][:70]:<70} {g['verdict']}" + (f" - {g['why']}" if g.get("why") else ""))
        print("  " + got["basis"])
    if not got["subject_rows"]:
        print(f"EXAMINED NOTHING - no row closed since {SINCE} at tier 1 or 2 names a guard yet. This is not a pass.")
        return 2
    return 1 if got["refused"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
