"""G181 (FU-2943): the platform's own fixed sentences that ai/placed_text.py reads past, gathered from the code that writes prompts.

    python scripts/own_sentences.py write     gather them again into agentic_core/ai/own_sentences.json
    python scripts/own_sentences.py check     every sentence listed is still written in the code (a stale one is refused)
    python scripts/own_sentences.py new       the lines the code holds and the list does not: said, not refused (about 20 seconds)

A prompt is the platform's words round a person's. A fixed line of ours that holds "we" or "them" would keep every prompt that
carries it on the platform, an ordinary one too. Only a line that would otherwise keep a text in is listed; none that names
care, health, distress, a child or religion is. A line missing here keeps a text in: the safe side."""
import ast
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "agentic_core" / "ai" / "own_sentences.json"
CALLS = ("query(", "query_meta(", "ai_text(", "stream_meta(", "by_rule(", "orchestrator.", "declares_by_domain", "def build_preamble", "figures the person stated above")
#  their material is kept on the platform by its domain, or never reaches a prompt that may leave
NOT_READ = ("religious_domain", "care", "religion.py", "qep", "children", "migration", "mcp", "interop")


def _literals():
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        rel = p.relative_to(ROOT).as_posix()
        if any(x in part for part in rel.split("/") for x in NOT_READ):
            continue
        src = p.read_text(encoding="utf-8")
        if not rel.startswith("agentic_core/ai/native/") and not any(c in src for c in CALLS):
            continue
        tree = ast.parse(src)
        docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
        engine = rel == "agentic_core/ai/native/engine.py"
        #  the functions of the same file that a prompt-writing function calls write pieces of its prompt (the Chief's framing)
        defs = {t.name: ast.get_source_segment(src, t) or "" for t in tree.body if isinstance(t, (ast.FunctionDef, ast.AsyncFunctionDef))}
        reads = {n for n, said in defs.items() if "prompt" in n or any(c in said for c in CALLS)}
        reads |= {n for n, said in defs.items() if any(re.search(rf"\b{m}\(", said) for m in reads)}      # and those that call one
        for _ in range(2):
            reads |= {n for n in defs if any(re.search(rf"\b{n}\(", defs[m]) for m in reads)}
        for top in tree.body:
            #  a function that calls a model or is named for a prompt, the floor's engine (its text is fed forward), and
            #  the constants written beside them
            if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                said = ast.get_source_segment(src, top) or ""
                if not (engine or any(c in said for c in CALLS) or top.name in reads):
                    continue
            elif not isinstance(top, (ast.Assign, ast.AnnAssign)):
                continue
            for n in ast.walk(top):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                    yield n.value


def gathered_named():
    """The fixed lines, as long as gathered()'s, that name care, a child, religion or a case of one's own: the finished
    prompt's named reading (data_class._named_in_the_rest181) reads past them, or no prompt carrying one could leave."""
    from agentic_core.ai import data_class as dc
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    out, seen = set(), set()
    for text in _literals():
        for line in (ln.strip() for ln in re.split(r"\n+", text)):
            if line in seen:
                continue
            seen.add(line)
            if (len(line) < 10 if line.startswith("## ") else len(line) < 30 or len(re.findall(r"[A-Za-z]+", line)) < 5):
                continue
            if re.search(r"\\|\(\?|\.py\b|\bFU-\d|\bW\d{3,}|[{}<>|]|(?i:qwen|llama|claude|\bgpt)", line):
                continue
            if re.search(r"(?i)\bpatients?\b", line):         # a label that stands before a person's care notes is never read past
                continue
            if (dc.children_stage_named(line) or dc.care_health_named(line) or dc.own_case_named(line)
                    or screen_religious_content(line)["flagged"]):
                out.add(line)
    return sorted(out)


def gathered():
    from agentic_core.ai import data_class as dc, placed_text as pt
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    pt.OWN = ()
    out = set()
    for text in _literals():
        lines = [ln.strip() for ln in re.split(r"\n+", text)]
        #  each sentence too: the floor's text is fed forward with its first sentence taken off
        for line in lines + [x for ln in lines for x in re.split(r"(?<=[.?!])\s+", ln)]:
            #  whole lines or the pieces between two values, long enough that no person types them by chance, or a heading
            if not line.startswith("## ") and (len(line) < 30 or len(re.findall(r"[A-Za-z]+", line)) < 5) or line in out or pt.not_placed([line]) is None:
                continue
            if re.search(r"\\|\(\?|\.py\b|\bFU-\d|\bW\d{3,}|[{}<>|]|(?i:qwen|llama|claude|\bgpt)", line):       # a pattern, a path or a note is no prompt line
                continue
            if dc.care_health_named(line) or dc.children_stage_named(line) or screen_religious_content(line)["flagged"]:
                continue
            out.add(line)
    return sorted(out)


def main(argv):
    if argv == ["write"]:
        rows, named = gathered(), gathered_named()
        OUT.write_text(json.dumps({"about": __doc__.split("\n\n")[-1].replace("\n", " "), "named": named, "sentences": rows}, indent=1, ensure_ascii=False)
                       + "\n", encoding="utf-8", newline="\n")
        print(len(rows), "lines written,", len(named), "that name a kept subject")
        return 0
    if argv == ["check"]:
        kept = json.loads(OUT.read_text(encoding="utf-8"))
        gone = []
        for key, have in (("sentences", set(gathered())), ("named", set(gathered_named()))):
            gone += [s for s in kept[key] if s not in have]     # each line whole: a piece ("her") is somewhere in any code
        print("\n".join(["no longer in the code (run: python scripts/own_sentences.py write): " + s for s in gone]) or "every line is in the code")
        return 1 if gone else 0
    if argv == ["new"]:
        new = set(gathered()) - set(json.loads(OUT.read_text(encoding="utf-8"))["sentences"])
        print("\n".join(sorted(new) + [f"{len(new)} line(s) in the code are not listed, so a prompt that carries one stays on the platform"]))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
