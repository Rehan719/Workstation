"""G57 (Q01: W1928; P6.14 clause 4) - THE PHASE 6 RECORDS, RENDERED (never typed twice).

    python scripts/render_vision_carried.py           write every rendering below
    python scripts/render_vision_carried.py --check   exit 1, naming each, when a rendering is stale (nothing written)

From docs/P6_RECORDS.json (each item's title, rounds, round guards and stated state; X1-X20; Part 0's rows; Appendix A's
fifteen features), the delivery plan's P6 block (each item's own cited guards, read from its text), docs/HOLDS_REGISTER.json
(each item's holds, by the item its row names) and docs/FOLLOWUPS.json (each item's open rows, by slot), it renders:
  * the P6 completion records and X1-X20 re-stated, as one block of docs/FABLE_DELIVERY_PROMPT.md before P6's COMPLETE
    line: each item's state, every guard it cites (each checked to exist in integration_tests), its holds and its open
    rows; an item is COMPLETE only with no open row and nothing stated not built;
  * docs/HOLDS_REGISTER.md, the holds register re-rendered (the JSON stays the register);
  * Appendix A's carried-at table re-stated (docs/WORKSTATION_IDBO_WHOLE_VISION.md A.6b, CRLF kept);
  * Part 0's carried-at table re-stated (docs/QURAN_EDUCATION_PLATFORM_VISION.md, under "Where each part is carried").
Read only but for those renderings; deterministic (no clock: the date is the records' as_of).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import textwrap

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
RECORDS = DOCS / "P6_RECORDS.json"
FABLE = DOCS / "FABLE_DELIVERY_PROMPT.md"
HOLDS = DOCS / "HOLDS_REGISTER.json"
HOLDS_MD = DOCS / "HOLDS_REGISTER.md"
FOLLOWUPS = DOCS / "FOLLOWUPS.json"
VISION = DOCS / "WORKSTATION_IDBO_WHOLE_VISION.md"
QEP = DOCS / "QURAN_EDUCATION_PLATFORM_VISION.md"
TESTS = ROOT / "integration_tests"

F_BEGIN = " P6 COMPLETION RECORDS (G57; rendered from docs/P6_RECORDS.json by scripts/render_vision_carried.py):"
F_END = " END OF THE P6 COMPLETION RECORDS."
F_ANCHOR = " COMPLETE when P6.1-P6.21 hold"
M_BEGIN = "<!-- G57: rendered by scripts/render_vision_carried.py from docs/P6_RECORDS.json; not edited by hand -->"
M_END = "<!-- G57: end of the rendering -->"
V_ANCHOR = "## A.7 Personalised guidance"
Q_ANCHOR = "### Decided by the Owner, 2026-11-22"
ITEM = re.compile(r"^ (P6\.\d+) ")
GUARD = re.compile(r"\btest_[a-z0-9]+_")


def _load(p: pathlib.Path):
    return json.loads(p.read_text(encoding="utf-8"))


def fable_items(text: str) -> dict:
    """Each P6 item's own text in the delivery plan (from its header to the next item or the COMPLETE line)."""
    out, cur = {}, None
    inside = False
    for line in text.split("\n"):
        #  G64 part 2: an item marked done carries its mark after its id (" P6.1 \u2705 DONE W3412 IDENTITY ...")
        if re.match(r" P6\.1 (?:\u2705 DONE W\d+[a-z]? )?IDENTITY", line):
            inside = True
        if not inside:
            continue
        if line.startswith(F_ANCHOR) or line.startswith(F_BEGIN):
            break
        m = ITEM.match(line)
        if m:
            cur = m.group(1)
            out[cur] = []
        if cur:
            out[cur].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def guard_exists(prefix: str, corpus: str) -> bool:
    return f"def {prefix}" in corpus or any(p.name.startswith(prefix) for p in TESTS.glob("test_*.py"))


def test_corpus() -> str:
    return "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in sorted(TESTS.glob("test_*.py")))


def facts() -> dict:
    """Everything the renderings are made of, read whole (raises when a source cannot be)."""
    rec = _load(RECORDS)
    fable = FABLE.read_text(encoding="utf-8")
    texts = fable_items(fable)
    reg = _load(HOLDS)["holds"]
    fu = _load(FOLLOWUPS)["items"]
    corpus = test_corpus()
    items = {}
    for k, r in rec["items"].items():
        cited = sorted(set(GUARD.findall(texts.get(k, ""))) | set(r.get("round_guards") or []),
                       key=lambda g: (g.rstrip("_"),))
        holds = [h["id"] for h in reg if re.search(rf"\b{re.escape(k)}\b(?!\d)", str(h.get("built_by") or ""))]
        #  G158's review 2: a row that waits on the Owner and that a clause itself needs (clause_rows) is open on its item too
        rows = sorted((x["id"] for x in fu if x.get("status") == "open"
                       and (x.get("slot") == k or x["id"] in (r.get("clause_rows") or []))),
                      key=lambda i: int(i.split("-")[1]))
        missing = [g for g in cited if not guard_exists(g, corpus)]
        not_built = r["state"].upper().startswith("NOT BUILT")
        items[k] = {**r, "guards": cited, "missing_guards": missing, "holds": holds, "open_rows": rows,
                    "complete": not rows and not not_built and not missing and bool(cited)}
    return {"rec": rec, "items": items, "reg": reg}


def _num(k: str) -> int:
    return int(k.split(".")[1])


def _wrap(line: str) -> list:
    """A plan paragraph at the plan's width: six spaces in, 120 columns."""
    return textwrap.wrap(line.strip(), width=120, initial_indent="      ", subsequent_indent="      ",
                         break_long_words=False, break_on_hyphens=False)


def fable_block(f: dict) -> str:
    rec, items = f["rec"], f["items"]
    n_done = sum(1 for v in items.values() if v["complete"])
    out = [F_BEGIN,
           f"      As of {rec['as_of']}. Each item: its state, every guard it cites (its own text's and its rounds'), the "
           f"holds its register rows name, and its open rows. COMPLETE only with no open row, nothing not built and every "
           f"guard found; {n_done} of {len(items)} are COMPLETE by that rule, so Phase 6 is not COMPLETE and P5.22's gate "
           f"stays shut. Nothing here marks an item done or releases a hold."]
    for k in sorted(items, key=_num):
        v = items[k]
        out.append(f"      {k} {v['title']}: {'COMPLETE' if v['complete'] else 'NOT COMPLETE'}. {v['state']}. "
                   f"Rounds: {', '.join(v['rounds'])}. Guards: {', '.join(v['guards']) or 'none yet'}"
                   + (f" (NOT FOUND: {', '.join(v['missing_guards'])})" if v["missing_guards"] else "")
                   + f". Holds: {', '.join(v['holds']) or 'none'}. Open rows: {', '.join(v['open_rows']) or 'none'}.")
    out.append("      X1-X20 RE-STATED (the vision census's forms, as the Owner ruled them on 2026-11-28):")
    for x in rec["forbidden_forms"]:
        where = f" ({x['item']}" + (f", {x['hold']}" if x["hold"] else "") + ")" if x["item"] else ""
        out.append(f"      {x['id']} {x['form']}: {x['decision']}{where}.")
    body = [w for line in out[1:] for w in _wrap(line)]
    return "\n".join([F_BEGIN] + body + [F_END])


def _cell(s) -> str:
    return str(s if s is not None else "").replace("|", "/").replace("\r", " ").replace("\n", " ")


def holds_md(f: dict) -> str:
    lines = ["# The holds register, rendered", "",
             "Rendered by `scripts/render_vision_carried.py` from `docs/HOLDS_REGISTER.json` (the register itself; this "
             "page is not edited by hand). A held feature is built and held from the public, on for the Owner's review "
             "accounts and shown in the Owner's local preview; none is released. H10 and H25 never open for a review "
             "account.", "",
             f"{len(f['reg'])} holds; {sum(1 for h in f['reg'] if h.get('built'))} built; "
             f"{sum(1 for h in f['reg'] if h.get('released_on'))} released.", "",
             "| Hold | What it holds | Built | Site | Opens for review accounts | Opens to the public when | Built by |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for h in f["reg"]:
        site = h.get("site")
        site = site.get("file") if isinstance(site, dict) else site
        lines.append(f"| {h['id']} | {_cell(h.get('what'))} | {'yes' if h.get('built') else 'no'} | "
                     f"{_cell(site) or 'no site yet'} | {'yes' if h.get('opens_for_review_accounts') else 'never'} | "
                     f"{_cell(h.get('opens_to_the_public_when'))} | {_cell(h.get('built_by'))} |")
    return "\n".join(lines) + "\n"


def _state(items: dict, ks: list) -> str:
    return "; ".join(f"{k} {'complete' if items[k]['complete'] else 'not complete'}"
                     + (f" (holds {', '.join(items[k]['holds'])})" if items[k]["holds"] else "") for k in ks)


def vision_block(f: dict) -> str:
    rec, items = f["rec"], f["items"]
    out = [M_BEGIN, "", f"## A.6b The fifteen features carried at, re-stated (G57, {rec['as_of']}) · **[MEASURED]**", "",
           "Where each of A.6's fifteen features is built, by Phase 6 item, with each item's state and holds from the "
           "P6 completion records (docs/FABLE_DELIVERY_PROMPT.md, P6). Built and held means built, held from the public "
           "and on for the Owner's review accounts only; nothing is released.", "",
           "| Feature | Carried at (Phase 6) | State and holds |", "| --- | --- | --- |"]
    for x in rec["appendix_a_features"]:
        out.append(f"| {x['n']}. {x['feature']} | {', '.join(x['items'])} | {_cell(_state(items, x['items']))} |")
    out += ["", M_END]
    return "\n".join(out)


def qep_block(f: dict) -> str:
    rec, items = f["rec"], f["items"]
    out = [M_BEGIN, "", f"#### Where each part is carried, re-stated (G57, {rec['as_of']})", "",
           "Each row of the table above, with the Phase 6 items that build it and their state and holds from the P6 "
           "completion records (docs/FABLE_DELIVERY_PROMPT.md, P6). Nothing is released to the public.", "",
           "| The Owner's text | Built at (Phase 6) | State and holds |", "| --- | --- | --- |"]
    for x in rec["part0"]:
        out.append(f"| {x['text']} | {', '.join(x['items'])} | {_cell(_state(items, x['items']))} |")
    out += ["", M_END]
    return "\n".join(out)


def _splice(text: str, begin: str, end: str, block: str, anchor: str, nl: str, gap: int) -> str:
    """The block between its markers replaced; the first time, put before the anchor line (gap newlines after it)."""
    blk = block.replace("\n", nl)
    i = text.find(begin)
    if i >= 0:
        j = text.index(end, i) + len(end)
        return text[:i] + blk + text[j:]
    a = text.index(nl + anchor) + len(nl)
    return text[:a] + blk + nl * gap + text[a:]


def renderings() -> dict:
    f = facts()
    fable = FABLE.read_text(encoding="utf-8")
    vis = VISION.read_bytes().decode("utf-8")
    qep = QEP.read_text(encoding="utf-8")
    vnl = "\r\n" if "\r\n" in vis else "\n"
    return {
        FABLE: _splice(fable, F_BEGIN, F_END, fable_block(f), F_ANCHOR, "\n", 1),
        HOLDS_MD: holds_md(f),
        VISION: _splice(vis, M_BEGIN, M_END, vision_block(f), V_ANCHOR, vnl, 2),
        QEP: _splice(qep, M_BEGIN, M_END, qep_block(f), Q_ANCHOR, "\n", 2),
    }


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args not in ([], ["--check"]):
        print("usage: python scripts/render_vision_carried.py [--check]", file=sys.stderr)
        return 2
    want = renderings()
    stale = []
    for p, text in want.items():
        have = p.read_bytes().decode("utf-8") if p.exists() else None
        if have != text:
            stale.append(p.relative_to(ROOT).as_posix())
            if not args:
                p.write_bytes(text.encode("utf-8"))
    if args == ["--check"]:
        for s in stale:
            print(f"STALE: {s} (run python scripts/render_vision_carried.py)")
        return 1 if stale else 0
    print("rendered: " + (", ".join(stale) or "nothing changed"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
