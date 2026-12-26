"""G165 (FU-3443) - every prompt the product writes, read from its source: not a list of the known ones.

A PROMPT is a text literal in the shape of one (an order that opens it, "## " headings, "Return ONLY"), one kept under a
name that says so (a PROMPT, INSTRUCTIONS, a brief), or one handed straight to a call that asks a model. Docstrings are
not read. The whole expression it stands in is read with it, so a part joined with + counts."""
from __future__ import annotations

import ast
import pathlib
import re
from typing import Iterator, List, Tuple

ORDER = re.compile(r"\A\s*(?:You are\b|(?:As|Building on)\b[^.\n]{0,60},|(?:Generate|Draft|Write|Design|Build|Produce|Deliver|Map|"
                   r"Define|Review|Conduct|Analy[sz]e|Compare|Create|Compose|Summari[sz]e|Synthesi[sz]e|Set out|Outline|Give|"
                   r"Return|List|Propose|Estimate|Project|Explain)\b)|^## |\bReturn ONLY\b|\bOutput ONLY\b", re.M)
NAMED = re.compile(r"prompt|instruction|directive|_brief\b", re.I)
ASKS = re.compile(r"\A_?(?:query_meta|stream_meta|query|q|dq|ai_text|complete|run_admitted|ensemble|swarm|tree|ask|generate)\Z")
#  a prompt that speaks of any of these says that no figure is to be made up (forecast_rule.NO_FIGURES)
MONEY = re.compile(r"\b(?:TAM|SAM|(?i:revenues?|pricing|price|financials?|market (?:size|share)|unit economics|budgets?|funding|"
                   r"valuations?|valued|ROI|break-?even|cash|turnover|profits?|commercial(?:isation)?|costs?|"
                   r"business (?:plan|model|case)|salar(?:y|ies)|KPIs?|projections?|projected|forecast\w*|predict\w*|go-to-market))\b")
#  and none, whatever else it says, asks for one
ASKED = re.compile(r"projections?\b|\bprojected\b|\bproject (?:the|revenue|sales)\b|\bforecast\b|\b(?:ARR|MRR|EBITDA|USD)\b|\b(?:growth|revenue|EBITDA|profit) trajectory\b|"
                   r"\bexit multiple|\brevenue (?:target|potential|estimate)|\bTAM\b|"
                   r"\b(?:use|with|specific|concrete) (?:specific )?(?:numbers|figures)\b|\bconfidence %|\bestimated recovery time\b|"
                   r"\brating: 1-10\b|\bStart \| Mid \| End\b|specific with numbers|"
                   r"[\u00a3$][^\n]{0,14}\bestimates?\b|\bmarket size estimate|\"?\brevenue\"?\s*:\s*number|"
                   r"\b(?:years?|months?) 1\b[^\n]*\b(?:revenue|customers|sales|projection|quarterly|estimates?)\b|\bestimate \(total cost", re.I)


#  what a prompt says it does NOT want is no ask: "Give no probability, forecast or confidence figure"
DENIED = re.compile(r"\b(?:[Gg]ive no|[Ss]tate no|[Dd]o not (?:give|state|invent)|[Nn]ever)\b[^.\n]*"
                    #  G155's words for a line that leaves the figure to the person
                    r"|^[^\n]*(?:the person's stated figure or \"not stated\"|worked only on figures the person stated)[^\n]*", re.M)

#  the texts shaped like a prompt, or asking for an amount, that this rule leaves, each with why (file, its first words)
LEFT = {
    ("agentic_core/api/business_plan.py", "Deliver this objective: "): "the person's own objective and KPI, in their words",
    ("agentic_core/api/employment.py", "The candidate's location, salary"): "the label over the person's own words; its prompt "
        "carries the rule",
    ("agentic_core/api/intelligence.py", "List the assumptions you must fill in"): "a stage's name on a page; its prompt carries the rule",
    ("agentic_core/api/v290/ceo_generate.py", "You are a research scientist"): "retired text, read by nothing (W505)",
    ("agentic_core/api/v290/ceo_generate.py", "You are a Chief Strategy Officer"): "retired text, read by nothing (W505)",
    ("products/business_incubator/sdk/business_incubator.py", "# Co-Evolutionary"): "a page over its own run; no model",
    ("agentic_core/api/intelligence.py", "You are an intelligence router"): "picks an engine by name and writes no document",
    ("agentic_core/api/native_ai.py", "A VSB earns 100 WST"): "a test case for a model: arithmetic over figures it gives",
    ("agentic_core/api/transformation_orchestration.py", "Generate the VSB structural"): "a step's name on a page; no model",
    ("agentic_core/api/v138/ceo.py", "## Business plan"): "the entity's own plan handed over as material; no ask",
    ("agentic_core/api/vsb.py", "# "): "a page the platform writes from the entity's record; no model",
    ("agentic_core/taxonomy.py", "Write for a commercial operator"): "a house style added to a prompt that carries the rule",
    ("agentic_core/api/products.py", "You are a strategic AI advisor"): "says itself: words only, no forecast figure (G149)",
}


#  the names the rule is written under: this round's, and G155's (agentic_core/ai/figures_rule.py), whichever a prompt adds
RULES = ("NO_FIGURES", "SAID_TO_THE_MODEL")


def _name(n: ast.AST) -> str:
    return getattr(n, "attr", None) or getattr(n, "id", None) or ""


def _text(n: ast.AST) -> str:
    """The words of an expression, its literals only."""
    out: List[Tuple[int, int, str]] = []
    for x in ast.walk(n):
        if isinstance(x, ast.Constant) and isinstance(x.value, str):
            out.append((x.lineno, x.col_offset, x.value))
    return "".join(t for _l, _c, t in sorted(out, key=lambda r: r[:2]))


def prompts_in(src: str) -> Iterator[Tuple[int, str, bool]]:
    """(line, the prompt's own words, whether it carries the rule) for each prompt a module writes."""
    tree = ast.parse(src)
    up = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
    #  G165's second review - the name the rule is imported under here (G155 writes "import SAID_TO_THE_MODEL as _FIGURES")
    rule = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
            and str(n.module).rpartition(".")[2] in ("forecast_rule", "figures_rule") for a in n.names if a.name in RULES}
    #  and the tables of prompts that one line gives the rule to: "_X = {k: v + rule for k, v in _X.items()}"
    tables = {t.id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.DictComp)
              and any(isinstance(x, ast.Name) and x.id in rule for x in ast.walk(n.value.value))
              and isinstance(n.value.generators[0].iter, ast.Call) and not n.value.generators[0].ifs
              for t in n.targets if isinstance(t, ast.Name)
              and _name(getattr(n.value.generators[0].iter.func, "value", n)) == t.id}
    said, seen = set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            said.add(n.value)
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Constant) and isinstance(n.value, str)) or n in said or len(n.value) < 12:
            continue
        top = n
        while isinstance(up.get(top), (ast.BinOp, ast.JoinedStr, ast.FormattedValue, ast.IfExp)) or (
                isinstance(up.get(top), ast.Attribute) and isinstance(up.get(up[top]), ast.Call)):
            top = up[top]
            if isinstance(top, ast.Attribute):
                top = up[top]
        if top in seen:
            continue
        seen.add(top)
        at, named, asked, table = up.get(top), False, False, False
        while at is not None and not isinstance(at, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            if isinstance(at, ast.Assign):
                named = any(NAMED.search(_name(t)) for t in at.targets)
                table = any(_name(t) in tables for t in at.targets)
            elif isinstance(at, ast.AnnAssign):
                named = bool(NAMED.search(_name(at.target)))
                table = _name(at.target) in tables
            elif isinstance(at, ast.Call) and top in at.args[:1]:
                asked = asked or bool(ASKS.match(_name(at.func)))
            if isinstance(at, ast.stmt):
                break
            at = up.get(at)
        words = _text(top)
        if named or asked or ORDER.search(words):
            yield top.lineno, words, table or any(isinstance(x, ast.Name) and x.id in rule for x in ast.walk(top))


def product_files(root: pathlib.Path) -> List[pathlib.Path]:
    return [p for d in ("agentic_core", "products") for p in sorted((root / d).rglob("*.py")) if "test" not in p.name]


def left_out(rel: str, words: str) -> bool:
    return any(rel == f and words.lstrip().startswith(w) for f, w in LEFT)


def wrong(src: str, rel: str = "") -> List[Tuple[int, str, str]]:
    """The prompts that ask for a figure nobody measured, or speak of money and do not say that none is to be made up."""
    out = []
    for line, words, says in prompts_in(src):
        if left_out(rel, words):
            continue
        hit = ASKED.search(DENIED.sub("", words))
        if hit:
            out.append((line, "asks for a figure", hit.group(0)))
        elif MONEY.search(DENIED.sub("", words)) and not says:
            out.append((line, "speaks of money and does not say no figure", MONEY.search(words).group(0)))
    return out
