"""W2317 (merged round G05; P10.19 clause 1, seam 28) - THE RESTRICTED EXPRESSION GRAMMAR, one module shared with the
vision's simulation (W1925 adopts it).

An expression is parsed by Python's own parser (ast.parse, mode "eval"; never eval, exec, compile-to-code or
a computer-algebra parse of text, which evaluates) and accepted only when every node is in the grammar:
  numbers (int or float literals), names (declared symbols; never a dunder), + - * / ** and unary + -, and the closed
  list of FUNCTIONS applied to one argument (a grammar word; nothing is called in Python).
Refused by name: any other call (a function outside FUNCTIONS, a call of a call, keywords, starred), an attribute,
a subscript, a comparison, a boolean, a lambda, a comprehension, a string, a container, an f-string, a walrus or any
other node; an expression longer than MAX_CHARS or deeper than MAX_DEPTH.
walk() folds an accepted tree for a caller (the dimension check and the numeric evaluation in
agentic_core/science/model.py); differentiate(), simplify() and solve_linear() are the symbolic steps, done on the
grammar's own trees: SymPy is a dependency the Owner ruled removed (FU-604), so it is not imported.
"""
from __future__ import annotations

import ast
import math
from typing import Any, Callable, Dict, Iterable, Optional

FUNCTIONS = ("exp", "log", "sqrt", "sin", "cos", "tan", "tanh", "abs")
MAX_CHARS = 2000
MAX_DEPTH = 60
_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)
_UNARY = (ast.UAdd, ast.USub)


class GrammarError(ValueError):
    pass


def _depth(node: ast.AST, d: int = 0) -> int:
    """Review 1 (G05): iterative, so a long chain ("1+1+...", "-----1") is refused by MAX_DEPTH, never a RecursionError."""
    deepest, todo = d, [(node, d)]
    while todo:
        n, at = todo.pop()
        deepest = max(deepest, at)
        todo.extend((k, at + 1) for k in ast.iter_child_nodes(n))
    return deepest


def _check(node: ast.AST, names: Optional[Iterable[str]]) -> None:
    allowed = set(names) if names is not None else None
    for n in ast.walk(node):
        if isinstance(n, (ast.Expression, ast.Load)) or isinstance(n, _BINOPS) or isinstance(n, _UNARY):
            continue
        if isinstance(n, ast.BinOp):
            if not isinstance(n.op, _BINOPS):
                raise GrammarError(f"the operator {type(n.op).__name__} is not in the grammar")
            continue
        if isinstance(n, ast.UnaryOp):
            if not isinstance(n.op, _UNARY):
                raise GrammarError(f"the operator {type(n.op).__name__} is not in the grammar")
            continue
        if isinstance(n, ast.Constant):
            if isinstance(n.value, bool) or not isinstance(n.value, (int, float)):
                raise GrammarError("only numbers are literals in the grammar")
            try:                                               # review 1 (G05): 1e309 reads as infinity
                finite = math.isfinite(float(n.value))
            except OverflowError:
                finite = False
            if not finite:
                raise GrammarError("a number literal is finite")
            continue
        if isinstance(n, ast.Name):
            if n.id.startswith("_"):
                raise GrammarError("a name may not start with an underscore")
            if n.id in FUNCTIONS:
                continue
            if allowed is not None and n.id not in allowed:
                raise GrammarError(f"the name {n.id} is not declared")
            continue
        if isinstance(n, ast.Call):
            if not isinstance(n.func, ast.Name) or n.func.id not in FUNCTIONS:
                raise GrammarError("a call is not in the grammar (only " + ", ".join(FUNCTIONS) + " of one argument)")
            if len(n.args) != 1 or n.keywords or any(isinstance(a, ast.Starred) for a in n.args):
                raise GrammarError(f"{n.func.id} takes exactly one argument")
            continue
        raise GrammarError(f"{type(n).__name__} is not in the grammar")
    #  a function word used as a value (not applied) is refused
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and n.id in FUNCTIONS:
            parent_ok = any(isinstance(p, ast.Call) and p.func is n for p in ast.walk(node))
            if not parent_ok:
                raise GrammarError(f"{n.id} is a function word and is applied to one argument")


def parse(text: Any, names: Optional[Iterable[str]] = None) -> ast.Expression:
    """The accepted tree, or GrammarError with the reason. names: the declared symbols (None: any plain name)."""
    if not isinstance(text, str) or not text.strip():
        raise GrammarError("an expression is non-empty text")
    if len(text) > MAX_CHARS:
        raise GrammarError(f"an expression is at most {MAX_CHARS} characters")
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except (SyntaxError, RecursionError, MemoryError, OverflowError, ValueError):   # review 1 (G05): never a crash
        raise GrammarError("the expression does not parse") from None
    if _depth(tree) > MAX_DEPTH:
        raise GrammarError(f"the expression nests deeper than {MAX_DEPTH}")
    _check(tree, names)
    return tree


def walk(tree: ast.AST, *, number: Callable, name: Callable, binop: Callable, unary: Callable, func: Callable) -> Any:
    """A fold over an accepted tree."""
    def go(n):
        if isinstance(n, ast.Expression):
            return go(n.body)
        if isinstance(n, ast.Constant):
            return number(n.value)
        if isinstance(n, ast.Name):
            return name(n.id)
        if isinstance(n, ast.BinOp):
            return binop(type(n.op).__name__, go(n.left), go(n.right), n)
        if isinstance(n, ast.UnaryOp):
            return unary(type(n.op).__name__, go(n.operand))
        if isinstance(n, ast.Call):
            return func(n.func.id, go(n.args[0]))
        raise GrammarError(f"{type(n).__name__} is not in the grammar")
    return go(tree)


# ── symbolic steps on the grammar's own trees (no computer-algebra library: SymPy is a dependency the Owner ruled
#    removed, FU-604, so live code does not import it) ──────────────────────────────────────────────────────────────
def _num(v) -> ast.Constant:
    v = float(v)
    return ast.Constant(int(v) if v.is_integer() else v)


def _is(n: ast.AST, v: float) -> bool:
    return isinstance(n, ast.Constant) and not isinstance(n.value, bool) and float(n.value) == v


def _bin(op: ast.operator, a: ast.AST, b: ast.AST) -> ast.AST:
    return simplify(ast.BinOp(left=a, op=op, right=b))


def simplify(n: ast.AST) -> ast.AST:
    """Constant folding and the identities x+0, x-0, 0-x, x*1, x*0, x/1, 0/x, x**1, x**0, --x; nothing else (said as
    such wherever it is offered: it is not a computer-algebra simplification)."""
    if isinstance(n, ast.Expression):
        return ast.Expression(body=simplify(n.body))
    if isinstance(n, ast.UnaryOp):
        a = simplify(n.operand)
        if isinstance(n.op, ast.UAdd):
            return a
        if isinstance(a, ast.Constant):
            return _num(-float(a.value))
        if isinstance(a, ast.UnaryOp) and isinstance(a.op, ast.USub):
            return a.operand
        return ast.UnaryOp(op=ast.USub(), operand=a)
    if isinstance(n, ast.Call):
        return ast.Call(func=n.func, args=[simplify(n.args[0])], keywords=[])
    if not isinstance(n, ast.BinOp):
        return n
    a, b, op = simplify(n.left), simplify(n.right), n.op
    if isinstance(a, ast.Constant) and isinstance(b, ast.Constant):
        x, y = float(a.value), float(b.value)
        try:
            return _num({ast.Add: x + y, ast.Sub: x - y, ast.Mult: x * y,
                         ast.Div: x / y if y else None, ast.Pow: x ** y}[type(op)])
        except (TypeError, OverflowError, ZeroDivisionError, ValueError):
            pass
    if isinstance(op, ast.Add):
        if _is(a, 0):
            return b
        if _is(b, 0):
            return a
    elif isinstance(op, ast.Sub):
        if _is(b, 0):
            return a
        if _is(a, 0):
            return simplify(ast.UnaryOp(op=ast.USub(), operand=b))
    elif isinstance(op, ast.Mult):
        if _is(a, 0) or _is(b, 0):
            return _num(0)
        if _is(a, 1):
            return b
        if _is(b, 1):
            return a
        if _is(a, -1):
            return simplify(ast.UnaryOp(op=ast.USub(), operand=b))
        if isinstance(a, ast.UnaryOp) and isinstance(a.op, ast.USub):
            return simplify(ast.UnaryOp(op=ast.USub(), operand=ast.BinOp(left=a.operand, op=op, right=b)))
    elif isinstance(op, ast.Div):
        if _is(a, 0):
            return _num(0)
        if _is(b, 1):
            return a
    elif isinstance(op, ast.Pow):
        if _is(b, 1):
            return a
        if _is(b, 0):
            return _num(1)
    return ast.BinOp(left=a, op=op, right=b)


def differentiate(tree: ast.AST, wrt: str) -> ast.AST:
    """d(tree)/d(wrt) by the sum, product, quotient, power and chain rules, simplified as simplify() says."""
    def d(n):
        if isinstance(n, ast.Expression):
            return d(n.body)
        if isinstance(n, ast.Constant):
            return _num(0)
        if isinstance(n, ast.Name):
            return _num(1 if n.id == wrt else 0)
        if isinstance(n, ast.UnaryOp):
            return simplify(ast.UnaryOp(op=n.op, operand=d(n.operand)))
        if isinstance(n, ast.BinOp):
            u, v, du, dv = n.left, n.right, d(n.left), d(n.right)
            if isinstance(n.op, (ast.Add, ast.Sub)):
                return _bin(n.op, du, dv)
            if isinstance(n.op, ast.Mult):
                return _bin(ast.Add(), _bin(ast.Mult(), du, v), _bin(ast.Mult(), u, dv))
            if isinstance(n.op, ast.Div):
                return _bin(ast.Div(), _bin(ast.Sub(), _bin(ast.Mult(), du, v), _bin(ast.Mult(), u, dv)),
                            _bin(ast.Pow(), v, _num(2)))
            if isinstance(n.op, ast.Pow):
                if _is(simplify(dv), 0):           # u**c
                    return _bin(ast.Mult(), _bin(ast.Mult(), v, _bin(ast.Pow(), u, _bin(ast.Sub(), v, _num(1)))), du)
                #  u**v = exp(v*log(u)): (u**v) * (dv*log(u) + v*du/u)
                return _bin(ast.Mult(), n, _bin(ast.Add(), _bin(ast.Mult(), dv, _call("log", u)),
                                                  _bin(ast.Div(), _bin(ast.Mult(), v, du), u)))
        if isinstance(n, ast.Call):
            f, u = n.func.id, n.args[0]
            du = d(u)
            outer = {"exp": lambda: _call("exp", u), "log": lambda: _bin(ast.Div(), _num(1), u),
                     "sqrt": lambda: _bin(ast.Div(), _num(1), _bin(ast.Mult(), _num(2), _call("sqrt", u))),
                     "sin": lambda: _call("cos", u),
                     "cos": lambda: simplify(ast.UnaryOp(op=ast.USub(), operand=_call("sin", u))),
                     "tan": lambda: _bin(ast.Div(), _num(1), _bin(ast.Pow(), _call("cos", u), _num(2))),
                     "tanh": lambda: _bin(ast.Sub(), _num(1), _bin(ast.Pow(), _call("tanh", u), _num(2))),
                     "abs": lambda: _bin(ast.Div(), u, _call("abs", u))}[f]()
            return _bin(ast.Mult(), outer, du)
        raise GrammarError(f"{type(n).__name__} is not in the grammar")
    return d(tree)


def _call(f: str, a: ast.AST) -> ast.Call:
    return ast.Call(func=ast.Name(id=f, ctx=ast.Load()), args=[a], keywords=[])


def text(n: ast.AST) -> str:
    """The expression as text in the grammar (ast.unparse; parsing it again gives the same tree)."""
    return ast.unparse(ast.fix_missing_locations(n.body if isinstance(n, ast.Expression) else n))


def names(n: ast.AST) -> set:
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name) and x.id not in FUNCTIONS}


def solve_linear(tree: ast.AST, target: str, wrt: str) -> ast.AST:
    """For target = tree, the expression of wrt when tree is LINEAR in wrt (its derivative does not hold wrt):
    wrt = (target - tree|wrt=0) / (d tree / d wrt). Anything else is refused: no general solver is offered."""
    slope = differentiate(tree, wrt)
    if wrt in names(slope) or _is(slope, 0):
        raise GrammarError(f"the equation is not linear in {wrt}: only a linear solve is offered")

    def at0(n):
        if isinstance(n, ast.Expression):
            return at0(n.body)
        if isinstance(n, ast.Name) and n.id == wrt:
            return _num(0)
        if isinstance(n, ast.BinOp):
            return ast.BinOp(left=at0(n.left), op=n.op, right=at0(n.right))
        if isinstance(n, ast.UnaryOp):
            return ast.UnaryOp(op=n.op, operand=at0(n.operand))
        if isinstance(n, ast.Call):
            return _call(n.func.id, at0(n.args[0]))
        return n
    return _bin(ast.Div(), _bin(ast.Sub(), ast.Name(id=target, ctx=ast.Load()), simplify(at0(tree))), slope)
