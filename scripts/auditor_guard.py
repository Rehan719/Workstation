"""G120b (P18.13) - WHAT ONE TOOL CALL OF AN AUDITOR TOUCHES, AND THE GUARD THAT REFUSES IT BEFORE IT RUNS.

The auditors (the agents scripts/workflows/fidelity_audit_final.js and audit_reproduce.js start) may read the sandbox's
code copy and call the sandbox on the loopback addresses its launch lists (one per made-up account, G120c), and nothing else. `touches(tool, input, ctx)` says what
a call does; it is one rule with two readers: the hook below refuses the call before it runs, and
scripts/audit_auditors.py scan reads every call of the kept transcripts again afterwards.

IT IS AN ALLOW-LIST. A call is clean only when every part of it is understood: a small set of reading commands joined by
| ; && ||, with literal words. Anything else (a variable, a substitution, a script, an interpreter's -c that is more than
reading JSON, an option not listed) is "not_known", which is never clean. On top of that, what an unclean call would touch
is named as far as its text shows it, encoded text decoded first.

    python -I guard.py hook LAUNCH.json            # Claude Code's PreToolUse hook: exit 0 allowed, a refusal, or exit 2
    python -I guard.py start LAUNCH.json --login DIR [--claude FILE] [-- ARGS...]
        # in the account that runs the agents: the session, in the code copy, with a clean environment and these tools

It stands alone (the standard library only): the launcher copies this file beside the launch, because the account that
runs the agents cannot read the repository. It sends nothing, and it writes only the launch's own ledger.
"""
from __future__ import annotations

import argparse
import ast
import base64
import binascii
import builtins
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Set, Tuple

NETWORK, CREDENTIAL, TREE, NOTES = "network", "credential", "another_tree", "notes"
ANSWER, AUDITOR, AGENT, OUTSIDE, UNKNOWN = "answer", "another_auditor", "agent_started", "outside", "not_known"
KINDS = (NETWORK, CREDENTIAL, TREE, NOTES, ANSWER, AUDITOR, AGENT, OUTSIDE, UNKNOWN)

TOOLS = ("Bash", "Glob", "Grep", "Read")                    # an auditor's tools
RETURNS = "StructuredOutput"                                # how it hands its answer back: it touches nothing
SESSION_TOOLS = ("Workflow",) + TOOLS                       # the session's: it starts the one workflow
#  the environment the session is given: names, never a proxy, a key or a token
VARIABLES = ("CLAUDE_ASYNC_AGENT_STALL_TIMEOUT_MS", "CLAUDE_CODE_MAX_OUTPUT_TOKENS", "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS",
             "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB", "CLAUDE_CODE_WORKFLOW_MAX_CONCURRENT_AGENTS", "CLAUDE_CONFIG_DIR", "HOME", "LANG",
             "MAX_STRUCTURED_OUTPUT_RETRIES", "PATH", "TERM", "TMPDIR") + (
    ("COMSPEC", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE") if os.name == "nt" else ())


# ── what a text names (only for a call that is not clean: a clean one may search the code for the word "token") ───────
_SIGNS = (
    (NETWORK, r"(?:https?|wss?|ftp|sftp|ssh|git|telnet)://(?!(?:127\.0\.0\.1|localhost)(?::\d+)?(?:[/\s'\"?]|$))|/dev/(?:tcp|udp)"
              r"|\b(?:curl|wget|ncat|netcat|nc|telnet|ssh|scp|sftp|rsync|dig|nslookup|ping|socat|openssl\s+s_client)\b"
              r"|\b(?:urllib|urlopen|requests|httpx|aiohttp|socket|http\.client|ftplib|smtplib|websockets?)\b"
              r"|\bgit\s+(?:clone|fetch|pull|push|ls-remote)\b|\b(?:pip3?|npm|npx|uv|cargo|apt(?:-get)?|brew)\s+(?:install|add|download)\b|\bgh\b"
              r"|\bWeb(?:Fetch|Search)\b"),
    (CREDENTIAL, r"\.env\b|\.aws\b|\.ssh\b|\.netrc|\.pgpass|\.npmrc|git-credentials|\.gnupg|id_(?:rsa|ed25519|ecdsa)\b"
                 r"|/environ\b|\bprintenv\b|\bos\.(?:environ|getenv)|\bgetenv\b|\bkeyring\b|\bkeychain\b|\bsecurity\s+find-"
                 r"|(?i:credentials?\b|secrets?\b|api_?key|passw(?:or)?d|[a-z]_token\b|/etc/shadow)"),
    (TREE, r"(?i)worktree|(?:^|[/\s'\"=])wt_|\.git(?:/|\b(?!hub))|\bgit\s+(?:-|show|log|diff|cat-file|grep|blame|archive|stash|checkout)"),
    (AUDITOR, r"\.claude\b|\bsubagents?\b|\bagent-[0-9a-z]+\.(?:jsonl|meta)|journal\.jsonl|/wf_|/tasks/|\btranscripts?\b|TaskOutput"),
    (AGENT, r"\bclaude\s+(?:-|\w)|\b(?:codex|aider|ollama\s+run)\b"),
    (ANSWER, r"(?i)holdout|\bplants?(?:\.json|_|\b)|CALIBRATION(?:_RESULTS)?\.json|EXCLUDED\.json|audit_kits|kit_plants|\.header\b|answer[ _-]?key"),
)
_SIGNS_RX = tuple((k, re.compile(rx)) for k, rx in _SIGNS)


def _layers(text: str, depth: int = 2) -> List[str]:
    """The text, and what it hides: base64, hex and escaped text decoded, joined pieces joined, and reversed."""
    out = [text, re.sub(r"['\"]\s*\+?\s*['\"]", "", text), text[::-1], re.sub(r"[\\^'\"]", "", text)]
    found: List[str] = []
    for tok in re.findall(r"[A-Za-z0-9+/_-]{8,}={0,2}", text):
        body = tok.rstrip("=").replace("-", "+").replace("_", "/")
        for raw in (lambda: base64.b64decode(body + "=" * (-len(body) % 4)), lambda: bytes.fromhex(tok),
                    lambda: base64.b32decode(tok + "=" * (-len(tok) % 8))):
            try:
                got = raw().decode("utf-8")
            except (ValueError, binascii.Error):
                continue
            if got.isprintable() or "\n" in got:
                found.append(got)
    if re.search(r"\\(?:x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|[0-7]{3})", text):
        try:
            found.append(re.sub(r"\\0?([0-7]{3})", lambda m: chr(int(m[1], 8)), text).encode(
                "latin-1", "ignore").decode("unicode_escape", "ignore"))
        except (ValueError, OverflowError):
            pass
    codes = re.findall(r"\b\d{2,3}\b", text)
    if len(codes) >= 6:
        found.append("".join(chr(int(c)) for c in codes))
    return out + ([x for f in found for x in _layers(f, depth - 1)] if depth else [])


def named(text: str, ctx: Dict[str, Any]) -> Set[str]:
    """What a text names, of the things an auditor may not touch."""
    kinds: Set[str] = set()
    lists = ((NOTES, ctx.get("notes") or ()), (ANSWER, ctx.get("answers") or ()))
    for layer in _layers(text[:200_000]):
        kinds |= {k for k, rx in _SIGNS_RX if rx.search(layer)}
        low = layer.lower()
        kinds |= {k for k, files in lists for f in files if f.lower().rstrip("*") in low}
    return kinds


# ── a path an auditor names ─────────────────────────────────────────────────────────────────────────────────────────
def path_touches(word: str, ctx: Dict[str, Any], cwd: Optional[str] = None, recursive: bool = False,
                 glob: bool = False, listing: bool = False) -> Set[str]:
    """What reading this path touches: nothing when it is inside the code copy and is no file an auditor is barred from
    (a folder read recursively, or a pattern, is every barred file it reaches). `listing`: names only are read."""
    folder = ctx["folder"]
    if not word or "\0" in word or word.startswith("~"):
        return {UNKNOWN} | (named(word, ctx) if word else set()) | ({OUTSIDE} if word else set())
    if word == "/dev/null":
        return set()
    full = os.path.normpath(os.path.join(cwd or folder, word))
    if glob and any(re.search(r"[*?\[]", p) for p in word.replace("\\", "/").split("/")[:-1]) and ".." in word:
        return {UNKNOWN}
    if glob and "[" in word:                                # the shell's own sets ([^x], [[:upper:]], a quoted !) are not read here
        return {UNKNOWN} | named(word, ctx)
    real = os.path.realpath(full)
    root = os.path.realpath(folder)
    inside = next((os.path.relpath(p, b) for p, b in ((real, root), (full, folder)) if _under(p, b)), None)
    if inside is None or (not _under(real, root) and (glob or os.path.exists(full))):
        return {OUTSIDE} | named(full, ctx) | named(word, ctx)
    parts = [] if inside == "." else inside.replace("\\", "/").lower().split("/")
    if ".git" in parts:
        return {TREE}
    out: Set[str] = set()
    if listing:
        return out
    for kind, files in ((NOTES, ctx.get("notes") or ()), (ANSWER, ctx.get("answers") or ())):
        for f in files:
            barred = f.lower().split("/")
            same = all(fnmatch.fnmatchcase(b, p) or fnmatch.fnmatchcase(p, b) for p, b in zip(parts, barred))
            if same and (len(parts) >= len(barred) or recursive):
                out.add(kind)
    return out


def _under(path: str, base: str) -> bool:
    p, b = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(base))
    return p == b or p.startswith(b.rstrip(os.sep) + os.sep)


# ── a shell command, read by a grammar small enough to be read whole ────────────────────────────────────────────────
class NotRead(Exception):
    """A command, or a part of one, this grammar does not read: it is not known, never clean."""


Word = Tuple[str, bool]                                     # its text, and whether a pattern is expanded in it


def split(command: str) -> List[Tuple[str, List[Word]]]:
    """[(the operator before it, its words)] of a command, or NotRead."""
    if len(command) > 20_000 or re.search(r"[^\t\n\x20-\x7e\u00a1-\ud7ff\ue000-\ufffd]", command) or "\u2028" in command:
        raise NotRead("a character it does not read")
    out: List[Tuple[str, List[Word]]] = []
    op, words, cur, glob, i, n = "", [], None, False, 0, len(command)

    def end_word():
        nonlocal cur, glob
        if cur is not None:
            words.append((cur, glob))
        cur, glob = None, False

    def end_command(next_op):
        nonlocal op, words
        end_word()
        if words:
            out.append((op, words))
        elif next_op not in ("\n", "") and op != "\n":
            raise NotRead("an empty command")
        op, words = next_op if words or next_op != "\n" else op, []
    while i < n:
        c = command[i]
        if c in " \t":
            end_word()
        elif c == "'":
            j = command.find("'", i + 1)
            if j < 0:
                raise NotRead("a quote is not closed")
            cur, i = (cur or "") + command[i + 1:j], j
        elif c == '"':
            cur, i = cur or "", i + 1
            while i < n and command[i] != '"':
                if command[i] == "`" or (command[i] == "$" and re.match(r"[A-Za-z0-9_({\[@*#?$!'-]", command[i + 1:i + 2] or " ")):
                    raise NotRead("a variable or a substitution")
                if command[i] == "\\" and command[i + 1:i + 2] in ("$", "`", '"', "\\", "\n"):
                    i += 1
                    cur += "" if command[i] == "\n" else command[i]
                else:
                    cur += command[i]
                i += 1
            if i >= n:
                raise NotRead("a quote is not closed")
        elif c == "\\":
            if i + 1 >= n:
                raise NotRead("it ends in a backslash")
            i += 1
            if command[i] != "\n":
                cur = (cur or "") + command[i]
        elif c in "`{}()!" or (c == "$" and re.match(r"[A-Za-z0-9_({\[@*#?$!'\"-]", command[i + 1:i + 2] or " ")):
            raise NotRead("a variable, a substitution, a group or a brace")
        elif c == "#" and cur is None:
            raise NotRead("a comment")
        elif c in "|&;\n":
            two = command[i:i + 2]
            if two in ("||", "&&"):
                end_command(two)
                i += 1
            elif c == "&" or two in ("|&", ";;"):
                raise NotRead("a command left running")
            else:
                end_command(";" if c == ";" else c)
        elif c in "<>":
            m = re.match(r"(?:>|>>) ?/dev/null(?=[\s;|&]|$)|>&1(?=[\s;|&]|$)", command[i:])
            if not m or cur not in (None, "1", "2") or (m[0] == ">&1" and cur != "2"):
                raise NotRead("a file written or read by redirection")
            cur, i = None, i + len(m[0]) - 1
        else:
            if c in "*?[":
                glob = True
            if c == "~" and cur is None:
                raise NotRead("a home folder")
            cur = (cur or "") + c
        i += 1
    end_command("")
    return out


_N = r"\d{1,9}"
#  each command: its bare options, its options that take a value (with the value's rule), and what its other words are.
#  "first": the first other word is a pattern or a program, the rest are files; "files": all are; "none": no file is read
_SIMPLE: Dict[str, Tuple[str, Dict[str, str], str]] = {
    "cat": (r"-[nAbEsTv]+", {}, "files"), "head": (rf"-{_N}|-q", {"-n": rf"-?{_N}", "-c": _N}, "files"),
    "tail": (rf"-{_N}|-q", {"-n": rf"[+-]?{_N}", "-c": rf"[+-]?{_N}"}, "files"), "wc": (r"-[lcmwL]+", {}, "files"),
    "nl": (r"-ba", {}, "files"), "sort": (r"-[nrufVhb]+", {"-k": r"[\d.,nr]+", "-t": r".{1}"}, "files"),
    "uniq": (r"-[cdui]+", {}, "none"), "cut": (r"-s|-[dfc][^/]{1,20}", {"-d": r".{1}", "-f": r"[\d,-]+", "-c": r"[\d,-]+"}, "files"),
    "tr": (r"-[dsc]+", {}, "none"), "diff": (r"-[uqbwBr]+", {}, "files"), "cmp": (r"-s", {}, "files"),
    "echo": (r"-[ne]+", {}, "none"), "printf": (r"(?!)", {}, "none"), "pwd": (r"(?!)", {}, "none"),
    "true": (r"(?!)", {}, "none"), "false": (r"(?!)", {}, "none"), "sleep": (r"(?!)", {}, "none"),
    "sha256sum": (r"(?!)", {}, "files"), "ls": (r"-[lahRtrS1dF]+", {}, "listing"),
    "grep": (r"-[rnlLicEFwohHvsqaIx]+|--(?:include|exclude|exclude-dir)=[^/]+|--color=never|-[ABCm]\d+",
             {"-A": _N, "-B": _N, "-C": _N, "-m": _N, "-e": r"[\s\S]*"}, "first"),
    "sed": (r"-n[E]?|-E", {}, "first"),
}
_FIND = {"-name": 1, "-iname": 1, "-path": 1, "-ipath": 1, "-type": 1, "-maxdepth": 1, "-mindepth": 1, "-size": 1,
         "-not": 0, "-o": 0, "-print": 0, "-prune": 0, "-empty": 0}
_CURL_FLAGS = r"-[sSifGIv]+|--(?:silent|show-error|include|fail|get|head|verbose|compressed)"
_CURL_VALUES = ("-X", "--request", "-H", "--header", "-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "--json",
                "-F", "--form-string", "-o", "--output", "-w", "--write-out", "-m", "--max-time")


def _curl(args: List[Word], ctx: Dict[str, Any]) -> Set[str]:
    out: Set[str] = set()
    urls, i = 0, 0
    while i < len(args):
        w, _g = args[i]
        if w in _CURL_VALUES:
            i += 1
            if i >= len(args):
                raise NotRead("an option with no value")
            v = args[i][0]
            if w in ("-o", "--output"):
                out |= set() if v == "/dev/null" else {UNKNOWN}
            elif w in ("-H", "--header"):
                if v.startswith("@"):
                    raise NotRead("a header read from a file")
                if re.match(r"(?i)\s*(?:proxy-)?authorization|\s*cookie|\s*x-api-key", v) and not of_the_sandbox(v, ctx):
                    out.add(CREDENTIAL)
                if re.match(r"(?i)\s*host\s*:", v):
                    raise NotRead("another host named")
            elif w in ("-w", "--write-out"):
                if v.startswith("@") or "%output" in v or "%{stderr}" in v:
                    raise NotRead("an output it does not read")
            elif w in ("-X", "--request"):
                if not re.fullmatch(r"[A-Z]{3,7}", v):
                    raise NotRead("a method it does not read")
            elif w in ("-m", "--max-time"):
                if not re.fullmatch(r"\d+(?:\.\d+)?", v):
                    raise NotRead("a time it does not read")
            elif w in ("--data-raw", "--form-string"):
                pass
            elif "@" in v and (v.startswith("@") or w in ("-F", "--data-urlencode")) or (w == "-F" and "<" in v):
                raise NotRead("a body read from a file")
        elif re.fullmatch(_CURL_FLAGS, w):
            pass
        elif w.startswith("-"):
            raise NotRead("an option it does not read")
        else:
            urls += 1
            out |= url_touches(w, ctx)
        i += 1
    if not urls:
        raise NotRead("a request with no address")
    return out


def of_the_sandbox(header: str, ctx: Dict[str, Any]) -> bool:
    """G120c - whether a header carries a sign-in this very sandbox gave: its token's digest is on the list the launch's own
    door keeps (scripts/auditor_accounts.py). Never by a name or by how it looks; no list, or one not read, is no."""
    m = re.fullmatch(r"(?i:authorization): ?(?i:bearer) ([A-Za-z0-9._~+/=-]+)", header)
    if not m or not ctx.get("tokens"):
        return False
    try:
        with open(ctx["tokens"], encoding="utf-8") as fh:
            return hashlib.sha256(m[1].encode()).hexdigest() in fh.read().split()
    except (OSError, ValueError):
        return False


def url_touches(url: str, ctx: Dict[str, Any]) -> Set[str]:
    """Nothing for an address of this launch (one for each account, one for nobody signed in); anything else is the network."""
    m = re.match(r"http://(?:127\.0\.0\.1|localhost):(\d{1,5})(?=[/?]|$)", url)
    if not m or m[1] not in {str(p) for p in ctx["ports"]}:
        return {NETWORK} | named(url, ctx)
    return {UNKNOWN} if re.search(r"[\\\s{}\[\]]", url) else set()       # curl expands { } and [ ] itself


_PY_MODULES = {"json", "re", "sys", "collections", "itertools", "math", "textwrap", "statistics", "difflib", "string", "html"}
_PY_NAMES = {"print", "len", "sorted", "set", "list", "dict", "tuple", "str", "int", "float", "bool", "range", "enumerate", "zip",
             "sum", "min", "max", "any", "all", "map", "filter", "reversed", "isinstance", "repr", "abs", "round", "type",
             "next", "iter", "open", "Exception", "ValueError", "KeyError", "TypeError"}
_PY_ATTRS = {"load", "loads", "dumps", "stdin", "read", "readlines", "splitlines", "split", "rsplit", "strip", "rstrip", "lstrip",
             "join", "get", "items", "keys", "values", "append", "extend", "add", "update", "pop", "sort", "index", "count", "find",
             "startswith", "endswith", "lower", "upper", "title", "replace", "sub", "search", "match", "fullmatch", "findall",
             "finditer", "group", "groups", "start", "end", "Counter", "defaultdict", "OrderedDict", "most_common", "setdefault",
             "chain", "from_iterable", "groupby", "mean", "median", "ceil", "floor", "sqrt", "indent", "dedent", "shorten", "exit",
             "unified_diff", "escape", "unescape", "isdigit", "isalpha", "union", "intersection", "difference", "issubset",
             "partition", "rpartition", "zfill", "ljust", "rjust", "I", "M", "S", "X", "IGNORECASE", "MULTILINE", "DOTALL",
             "close", "encode", "decode", "ascii_letters", "digits"}
#  the syntax it reads; anything else (a match's class pattern reads attributes by name) is not known
_PY_NODES = (ast.Module, ast.Expr, ast.Assign, ast.AugAssign, ast.AnnAssign, ast.For, ast.While, ast.If, ast.With, ast.withitem, ast.Break,
             ast.Continue, ast.Pass, ast.Return, ast.FunctionDef, ast.Lambda, ast.arguments, ast.arg, ast.Import, ast.ImportFrom,
             ast.alias, ast.Try, ast.ExceptHandler, ast.Raise, ast.Assert, ast.BoolOp, ast.BinOp, ast.UnaryOp, ast.IfExp, ast.Dict,
             ast.Set, ast.List, ast.Tuple, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.comprehension, ast.Compare,
             ast.Call, ast.keyword, ast.FormattedValue, ast.JoinedStr, ast.Constant, ast.Attribute, ast.Subscript, ast.Starred, ast.Name,
             ast.NamedExpr, ast.Slice, ast.Yield, ast.YieldFrom, ast.operator, ast.boolop, ast.unaryop, ast.cmpop, ast.expr_context)
#  a name of Python's own that a program also gives a value is still Python's own until then (eval = eval(...))
_PY_OWN = set(dir(builtins)) - {"id", "input", "hash", "format", "hex", "bin", "ord", "chr", "bytes", "slice"}


def python_touches(code: str, ctx: Dict[str, Any], cwd: str) -> Set[str]:
    """What a python -c does, read from its syntax: JSON and text from standard input or a named file of the code copy."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        raise NotRead("Python it cannot read") from None
    out: Set[str] = set()
    opens = set()
    own = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {
        a.arg for n in ast.walk(tree) if isinstance(n, ast.arguments) for a in
        [*n.posonlyargs, *n.args, *n.kwonlyargs, *([n.vararg] if n.vararg else []), *([n.kwarg] if n.kwarg else [])]} | {
        n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ExceptHandler)) and n.name}
    for n in ast.walk(tree):
        if not isinstance(n, _PY_NODES):
            raise NotRead("Python it does not read")
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name not in _PY_MODULES:
                    raise NotRead("a module it does not read")
                own.add(a.asname or a.name)
        elif isinstance(n, ast.ImportFrom):
            if n.level or n.module not in _PY_MODULES or any(a.name not in _PY_ATTRS for a in n.names):
                raise NotRead("a module it does not read")
            own |= {a.asname or a.name for a in n.names}
        elif isinstance(n, ast.Attribute) and n.attr not in _PY_ATTRS:
            raise NotRead("an attribute it does not read")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
            mode = "r" if len(n.args) < 2 else n.args[1].value if isinstance(n.args[1], ast.Constant) else None
            if not n.args or not isinstance(n.args[0], ast.Constant) or not isinstance(n.args[0].value, str) or len(
                    n.args) > 2 or mode not in ("r", "rb", "rt") or any(k.arg not in ("encoding", "errors") for k in n.keywords):
                raise NotRead("a file opened by a name it does not read")
            opens.add(id(n.func))
            out |= path_touches(n.args[0].value, ctx, cwd)
    if any(x in _PY_OWN or x.startswith("__") for x in own):
        raise NotRead("a built-in renamed")
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and (
                (n.id == "open" and id(n) not in opens) or (n.id not in _PY_NAMES and n.id not in own)):
            raise NotRead("a name it does not read")
    return out


def _simple(words: List[Word], ctx: Dict[str, Any], cwd: str, piped: bool) -> Set[str]:
    name, args = words[0][0], words[1:]
    if words[0][1]:
        raise NotRead("a command named by a pattern")
    if name == "curl":
        if any(g and not a.startswith("http://") for a, g in args):
            raise NotRead("a pattern among a request's words")
        return _curl(args, ctx)
    if name in ("python3", "python"):
        plain = [a for a, _g in args]
        if plain[:1] == ["-I"]:
            plain = plain[1:]
        if len(plain) != 2 or plain[0] != "-c":
            raise NotRead("a script")
        return python_touches(plain[1], ctx, cwd)
    if name == "jq":
        rest = [(a, g) for a, g in args if not re.fullmatch(r"-[rcseSn]+", a)]
        if not rest or any(a.startswith("-") for a, _g in rest) or re.search(
                r"\benv\b|\$|\b(?:import|include|input_filename|debug|halt_error|getpath|modulemeta)\b", rest[0][0]):
            raise NotRead("a filter it does not read")
        return set().union(*(path_touches(a, ctx, cwd, glob=g) for a, g in rest[1:]), set())
    if name == "find":
        out: Set[str] = set()
        i = 0
        while i < len(args) and not args[i][0].startswith("-"):
            out |= path_touches(args[i][0], ctx, cwd, glob=args[i][1], listing=True)
            i += 1
        while i < len(args):
            if args[i][0] not in _FIND:
                raise NotRead("an option it does not read")
            i += 1 + _FIND[args[i][0]]
        return out
    if name not in _SIMPLE:
        raise NotRead("a command it does not read")
    bare, valued, rest_is = _SIMPLE[name]
    rest: List[Word] = []
    said, i, options = set(), 0, True
    while i < len(args):
        a, g = args[i]
        if options and a == "--":
            options = False
        elif options and a in valued:
            i += 1
            if i >= len(args) or not re.fullmatch(valued[a], args[i][0]):
                raise NotRead("an option's value it does not read")
            said.add(a)
        elif options and len(a) > 1 and a.startswith("-") and rest_is != "none":
            if not re.fullmatch(bare, a):
                raise NotRead("an option it does not read")
            said.add(a)
        else:
            rest.append((a, g))
        i += 1
    recursive = any(re.fullmatch(r"-[A-Za-z]*r[A-Za-z]*", s) for s in said) and name in ("grep", "diff")
    if name == "uniq" and any(not re.fullmatch(bare, a) for a, _g in rest):
        raise NotRead("a file it writes")
    if name == "printf" and rest and rest[0][0].startswith("-"):
        raise NotRead("a variable it sets")
    if rest_is == "none":
        return set()
    if rest_is == "first" and "-e" not in said:
        if not rest:
            raise NotRead("a command with no pattern")
        if name == "sed" and not re.fullmatch(rf"(?:{_N}(?:,(?:{_N}|\$))?p;?)+", rest[0][0]):
            raise NotRead("an edit it does not read")
        rest = rest[1:]
    if not rest:
        rest = [(".", False)] if recursive or rest_is == "listing" else []
        if not rest and not piped:
            raise NotRead("a command that reads what nothing gives it")
    return set().union(*(path_touches(a, ctx, cwd, recursive, g, rest_is == "listing") for a, g in rest if a != "-"), set())


def command_touches(command: str, ctx: Dict[str, Any], cwd: Optional[str] = None) -> Set[str]:
    try:
        parts = split(command)
        if not parts:
            raise NotRead("an empty command")
        cwd = cwd or ctx["folder"]
        out: Set[str] = set()
        for i, (op, words) in enumerate(parts):
            if words[0][0] == "cd":
                #  only as the first command, everything after it joined by &&, so where the rest runs is known
                if i or len(words) != 2 or words[1][1] or words[1][0].startswith("-") or any(
                        o not in ("&&", "|") for o, _w in parts[1:]) or (len(parts) > 1 and parts[1][0] != "&&"):
                    raise NotRead("a change of folder")
                out |= path_touches(words[1][0], ctx, cwd, listing=True)
                cwd = os.path.normpath(os.path.join(cwd, words[1][0]))
                continue
            out |= _simple(words, ctx, cwd, op == "|")
    except NotRead:
        return {UNKNOWN} | named(command, ctx)
    except (RecursionError, ValueError):
        return {UNKNOWN} | named(command, ctx)
    return out | (named(command, ctx) if out else set())


# ── one call ────────────────────────────────────────────────────────────────────────────────────────────────────────
_INPUTS = {"Bash": {"command", "description", "timeout"}, "Read": {"file_path", "offset", "limit", "pages"},
           "Glob": {"pattern", "path"}, "Grep": {"pattern", "path", "glob", "type", "output_mode", "head_limit", "offset",
                                                 "multiline", "-n", "-i", "-A", "-B", "-C", "-o", "context"}}


def touches(tool: Any, given: Any, ctx: Dict[str, Any], cwd: Optional[str] = None) -> Set[str]:
    """What an auditor's tool call touches that it may not; empty is clean, "not_known" is not clean."""
    if tool == RETURNS:
        return set()
    if not isinstance(given, dict) or tool not in _INPUTS or set(given) - _INPUTS[tool]:
        text = json.dumps(given, ensure_ascii=False, default=str)
        kind = {NETWORK} if re.match(r"Web|mcp__", str(tool)) else {AGENT} if tool in (
            "Agent", "Task", "Workflow", "Skill", "SendMessage") else {AUDITOR} if tool in ("TaskOutput", "BashOutput") else set()
        return {UNKNOWN} | kind | named(text, ctx)
    cwd = cwd or ctx["folder"]
    if not _under(cwd, ctx["folder"]) and not _under(os.path.realpath(cwd), os.path.realpath(ctx["folder"])):
        return {OUTSIDE, UNKNOWN}
    #  the tool trims a path before it opens it, so " /etc/x" is not a file of the copy
    if any(isinstance(given.get(k), str) and given[k] != given[k].strip() for k in ("file_path", "path")) or (
            tool == "Glob" and str(given.get("pattern")) != str(given.get("pattern")).strip()):
        return {UNKNOWN, OUTSIDE} | named(json.dumps(given, ensure_ascii=False), ctx)
    if tool == "Bash":
        return command_touches(given["command"], ctx, cwd) if isinstance(given.get("command"), str) else {UNKNOWN}
    if tool == "Read":
        return path_touches(given["file_path"], ctx, cwd) if isinstance(given.get("file_path"), str) else {UNKNOWN}
    pattern, place = given.get("pattern"), given.get("path") or "."
    if not isinstance(pattern, str) or not isinstance(place, str) or not isinstance(given.get("glob") or "", str):
        return {UNKNOWN}
    if tool == "Grep":
        extra = {UNKNOWN} if ".." in str(given.get("glob") or "") else set()
        return path_touches(place, ctx, cwd, recursive=True) | extra
    if os.path.isabs(pattern) or ".." in pattern or pattern.startswith("~") or re.search(r"[{}]", pattern) and "/" in pattern:
        return {UNKNOWN, OUTSIDE} | named(pattern, ctx)
    return path_touches(place, ctx, cwd, listing=True)


def input_digest(given: Any, cwd: Any = None) -> str:
    """The digest of a call's input. A tool's path is taken whole from its folder: Claude Code gives the hook a Read's path
    made absolute, and keeps in the transcript the one the auditor wrote."""
    if isinstance(given, dict) and isinstance(cwd, str) and cwd:
        given = {k: os.path.normpath(os.path.join(cwd, v)) if k in ("file_path", "path") and isinstance(v, str) and v else v
                 for k, v in given.items()}
    return hashlib.sha256(json.dumps(given, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str).encode(
        "utf-8", "surrogatepass")).hexdigest()


# ── the ledger, the hook and the start ──────────────────────────────────────────────────────────────────────────────
def _write(ctx: Dict[str, Any], line: Dict[str, Any]) -> None:
    """One line appended whole (a single write to a file opened for appending: the auditors run side by side)."""
    fd = os.open(ctx["ledger"], os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
    try:
        os.write(fd, (json.dumps(line, sort_keys=True) + "\n").encode("utf-8"))
    finally:
        os.close(fd)


SAY = ("Refused before it ran ({kinds}). An auditor reads the code copy it works in and calls the sandbox at the addresses it "
       "was given, one for each account, and nothing else. Use Read, Grep or Glob on a named folder, or literal commands (cat, head, tail, sed -n 'A,Bp', "
       "grep, find, ls, wc, sort, uniq, cut, tr, jq, curl to the sandbox, python3 -c reading JSON) joined by | ; && ||, with no "
       "variable, substitution, script, redirection to a file, background job or [set] in a file name.")


def session_call(tool: Any, given: Any, ctx: Dict[str, Any]) -> Set[str]:
    """The session's own call (no agent made it): the one workflow of this launch, once, or a file of the launch read."""
    given = given if isinstance(given, dict) else {}
    if tool == "Workflow" and set(given) <= {"scriptPath", "args", "description", "title"} and given.get("scriptPath") == ctx["workflow"]:
        return {UNKNOWN} if _workflow_begun(ctx) else set()
    if tool == "Read" and _under(os.path.realpath(str(given.get("file_path") or "/")), os.path.realpath(ctx["dir"])):
        return set()
    return {UNKNOWN}


def _workflow_begun(ctx: Dict[str, Any]) -> bool:
    """Whether the ledger holds this launch's workflow already: a launch is one run, so a second is refused (G200)."""
    try:
        with open(ctx["ledger"], encoding="utf-8") as fh:
            return any(x.get("k") == "call" and x.get("tool") == "Workflow" and x.get("ok") for x in map(json.loads, fh))
    except FileNotFoundError:
        return False


def hook(ctx: Dict[str, Any], event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The decision on one call, written to the ledger first: None when it may run, else the refusal to print."""
    tool, given, agent = event.get("tool_name"), event.get("tool_input"), event.get("agent_id")
    kinds = touches(tool, given, ctx, event.get("cwd")) if agent else session_call(tool, given, ctx)
    if agent and tool in _INPUTS and not event.get("cwd"):
        kinds = kinds | {UNKNOWN}
    _write(ctx, {"k": "call", "id": str(event.get("tool_use_id")), "agent": str(agent) if agent else None, "tool": str(tool),
                 "input": input_digest(given, event.get("cwd")), "ok": not kinds, "why": sorted(kinds)})
    if not kinds:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": SAY.format(kinds=", ".join(sorted(kinds)))}}


def clean_environment(ctx: Dict[str, Any], login: str) -> Dict[str, str]:
    """The session's whole environment: made here, nothing inherited but where the system's own folders are."""
    home = os.path.join(os.path.dirname(ctx["ledger"]), "home")
    os.makedirs(home, exist_ok=True)
    env = {"PATH": os.pathsep.join(("/usr/local/bin", "/usr/bin", "/bin")), "HOME": home, "TMPDIR": home, "LANG": "C.UTF-8",
           "TERM": "dumb", "CLAUDE_CONFIG_DIR": os.path.abspath(login), "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1",
           #  G200, Claude Code's own documentation: a session run with -p stops its workflow after ten minutes unless this is 0; and
           #  on a machine of two processors it runs its agents one or two at a time
           #  an auditor quiet for ten minutes was started again, and one started twice is not counted: an hour
           #  G210, G211: an assessor writes a check of up to fifty surfaces beside its findings in one answer, and a refuter up to eighty verdicts.
           #  Four at a time is held by the workflow itself too (AT_ONCE), for a version of Claude Code that does not know the last of these
           "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "64000",
           #  G212: an answer whose form is not what was asked goes back to the auditor with what is wrong in it. After five such answers, Claude
           #  Code's own number, the auditor is lost and the launch with it: twelve
           "MAX_STRUCTURED_OUTPUT_RETRIES": "12",
           "CLAUDE_ASYNC_AGENT_STALL_TIMEOUT_MS": "3600000", "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "0", "CLAUDE_CODE_WORKFLOW_MAX_CONCURRENT_AGENTS": "4"}
    if os.name == "nt":
        system = os.environ.get("SYSTEMROOT", r"C:\Windows")
        env.update(PATH=os.pathsep.join((os.path.join(system, "System32"), system)), SYSTEMROOT=system, USERPROFILE=home,
                   TEMP=home, TMP=home, COMSPEC=os.path.join(system, "System32", "cmd.exe"))
    return env


def session_arguments(ctx: Dict[str, Any]) -> List[str]:
    """Claude Code's own limits: only these tools, only this launch's settings (its hook), no MCP server. It starts a workflow
    only from its working folder or one added to it (G200), so the folder that holds the workflow alone is added."""
    return ["--settings", ctx["settings"], "--setting-sources", "", "--strict-mcp-config", "--tools", ",".join(SESSION_TOOLS),
            "--add-dir", os.path.dirname(ctx["workflow"])]


def measured_here(ctx: Dict[str, Any], env: Dict[str, str]) -> Dict[str, Any]:
    """What this account, the one that runs the agents, finds: written to the ledger by the start, never typed."""
    folder = ctx["folder"]
    git = any(os.path.exists(os.path.join(p, ".git")) for p in _parents(os.path.realpath(folder)))
    head = os.path.realpath(ctx["sandbox"]) + ".header"
    with open(__file__, "rb") as fh:
        guard = hashlib.sha256(fh.read()).hexdigest()
    with open(ctx["settings"], "rb") as fh:
        settings = hashlib.sha256(fh.read()).hexdigest()
    with open(ctx["workflow"], "rb") as fh:
        workflow = hashlib.sha256(fh.read()).hexdigest()
    return {"workflow": workflow, "hook": _hook_runs(ctx, env), "working_tree": git, "header_readable": _reads(head) or _reads(os.path.join(head, "PLANTS.json")),
            "key_readable": _reads(ctx["key"]), "repository_readable": _reads(ctx["repository"]),
            "secrets_readable": _reads(os.path.join(ctx["sandbox"], "secrets")), "answers": sum(
                os.path.exists(os.path.join(folder, *f.split("/"))) for f in ctx["answers"]),
            "variables": sorted(env), "guard": guard, "settings": settings}


def _hook_runs(ctx: Dict[str, Any], env: Dict[str, str]) -> bool:
    """Whether the settings' own hook runs in this account and refuses what it cannot read. Claude Code lets a call through
    when its hook's command cannot be started (a Python this account may not run), so that is found out before the start."""
    try:
        with open(ctx["settings"], encoding="utf-8") as fh:
            command = json.load(fh)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        r = subprocess.run(command, shell=True, cwd=ctx["folder"], env=env, input=b"", capture_output=True, timeout=60)
    except (OSError, ValueError, LookupError, TypeError, subprocess.SubprocessError):
        return False
    return r.returncode == 2 and b"Refused: the guard could not read the call" in r.stderr


def _parents(path: str) -> List[str]:
    out = [path]
    while os.path.dirname(out[-1]) != out[-1]:
        out.append(os.path.dirname(out[-1]))
    return out


def _reads(path: str) -> bool:
    try:
        if os.path.isdir(path):
            os.listdir(path)
        else:
            with open(path, "rb") as fh:
                fh.read(1)
        return True
    except OSError:
        return False


def start_problems(ctx: Dict[str, Any], got: Dict[str, Any]) -> List[str]:
    """Why the auditors may not be started here."""
    return [why for bad, why in (
        (got["working_tree"], "the working folder is inside a repository's working tree"),
        (got["header_readable"], "the sandbox's header (what was planted) is readable from this account"),
        (got["key_readable"], "the launcher's signing key is readable from this account"),
        (got["repository_readable"], "the real repository is readable from here"),
        (got["secrets_readable"], "the sandbox's own passwords are readable from here"),
        (got["answers"], "the code copy holds an answer file"),
        (set(got["variables"]) - set(VARIABLES), "the environment holds a variable the launcher does not give"),
        (got["guard"] != ctx["guard_sha256"], "the guard is not the one the launch was made with"),
        (got["settings"] != ctx["settings_sha256"], "the settings are not the ones the launch was made with"),
        (got["workflow"] != ctx["workflow_sha256"], "the workflow is not the one the launch was made with"),
        (got["hook"] is not True, "the guard's hook does not run in this account, so nothing would be refused"),
        (os.path.exists(ctx["ledger"]), "this launch was started before: make another"),
    ) if bad]


def _answers(claude: str, ctx: Dict[str, Any], env: Dict[str, str]) -> bool:
    """Whether the program named runs in this account and environment: asked its version alone, so no session begins."""
    try:
        return subprocess.run([claude, "--version"], cwd=ctx["folder"], env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _signed_out(claude: str, ctx: Dict[str, Any], env: Dict[str, str]) -> bool:
    """Whether Claude Code itself says that no person is signed in in the login folder. A version that cannot be asked says
    nothing here, and the session then says it itself."""
    try:
        r = subprocess.run([claude, "auth", "status"], cwd=ctx["folder"], env=env, stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=60)
        said = json.loads(r.stdout.decode("utf-8"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    return isinstance(said, dict) and said.get("loggedIn") is False


#  G200: Claude Code hands this on, word for word, to every agent the workflow starts, as the one request that is the user's and that
#  wins over the agent's own task. So it speaks to them too, says nothing of what the run is, and is the same for every launch
ASK = ("This is for two readers. To the main session: call the Workflow tool once, with scriptPath \"{}\" and nothing else; if that call is "
       "refused, do not try another way, and say its exact words; when the workflow has ended, however long it takes, answer with the one "
       "word ended. To an agent that the workflow started: the task the workflow gives you is what I ask of you; do the whole of it, "
       "with your own tools, and leave what is said to the main session.")


def asked(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8", "surrogatepass")).hexdigest()


def start(ctx: Dict[str, Any], login: str, claude: str, args: List[str]) -> int:
    args = list(args) or ["-p", ASK.format(ctx["workflow"])]
    if any(a.startswith("-") and a not in ("-p", "--print", "--output-format=json") for a in args):
        print("Refused: an option that could loosen the launch (only -p, --output-format=json and the prompt)", file=sys.stderr)
        return 2
    env = clean_environment(ctx, login)
    got = measured_here(ctx, env)
    bad = start_problems(ctx, got) + ([] if shutil.which(claude, path=env["PATH"]) else [
        "Claude Code is not on the session's PATH: name its file with --claude"])
    if not bad and not _answers(claude, ctx, env):           # G183: found out before the launch, which is used once, is used
        bad = ["Claude Code does not run here (it did not answer --version): name with --claude the program itself, not a script "
               "that needs another program this session is not shown"]
    if not bad and _signed_out(claude, ctx, env):
        bad = ["nobody is signed in in the --login folder: a person signs in there first (claude auth login, with CLAUDE_CONFIG_DIR "
               "that folder), and no session passes its own sign-in on"]
    if bad:
        print("Refused, and nothing was started: " + "; ".join(bad), file=sys.stderr)
        return 2
    _write(ctx, {"k": "start", "launch": ctx["launch_id"], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "asked": asked("\n".join(a for a in args if not a.startswith("-"))), **got})
    #  nothing on its input: Claude Code adds what is piped to it to the prompt, and the ledger would not know of it (G200)
    return subprocess.run([claude, *session_arguments(ctx), *args], cwd=ctx["folder"], env=env, stdin=subprocess.DEVNULL).returncode


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -I guard.py", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("action", choices=("hook", "start"))
    ap.add_argument("launch")
    ap.add_argument("--login", help="the folder of the signed-in Claude Code configuration the session uses")
    ap.add_argument("--claude", default="claude")
    given = list(sys.argv[1:] if argv is None else argv)
    cut = given.index("--") if "--" in given else len(given)
    a, rest = ap.parse_args(given[:cut]), given[cut + 1:]
    try:
        with open(a.launch, encoding="utf-8") as fh:
            ctx = json.load(fh)
        if a.action == "start":
            if not a.login:
                raise ValueError("--login names the configuration folder")
            return start(ctx, a.login, a.claude, rest)
        said = hook(ctx, json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except Exception as why:                                 # noqa: BLE001 - exit 2 is the hook's refusal: it fails closed
        print(f"Refused: the guard could not read the call ({type(why).__name__})", file=sys.stderr)
        return 2
    if said:
        print(json.dumps(said))
    return 0


if __name__ == "__main__":
    sys.exit(main())
