"""G183 (with G159's bundle, P16.21) - THE STORES A BUNDLE LEAVES OUT ARE NEVER READ BY IT.

agentic_core/migration/bundle.py names every store it does not carry in one table, LEFT_OUT, so that a store added later is
seen. Guards elsewhere hold that a store's name stands in no other module (the Quran text's cache, the children's release
record, the Owner's wording and sign-off records). Two parts:

  only_left_out(REL, NAME)  what those guards ask. It rests on
  beside_the_table(NAME)   why the module names the store anywhere but in that table, [] when it does not: read from the
                           parsed code, so a read of the same store anywhere else is seen, and so is the table itself being
                           used by anything but the two functions that list it.
  main                     THE DRIVE, run by test_g159_bundle.py in a process of its own on a fresh root: the three stores and
                           the children's are given rows that name each person and each business in turn; an adult, a
                           learner who did not opt in, a guardian and two businesses take their files over the served routes;
                           every byte is read for the rows' mark, and every file the module opens is written down. Then one
                           store at a time is moved from the table into what is carried, which must be seen.

    python integration_tests/bundle_left_out.py OUT.json"""
from __future__ import annotations

import ast
import json
import os
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUNDLE = "agentic_core/migration/bundle.py"
TABLE, LISTED_BY = "LEFT_OUT", {"census", "person_said"}
MARK = "zqleftoutzq"
#  the stores the guards name, each with the places of it a row is put
MOVED = ("quran_cache/*.json", "horizon/intent.json", "horizon/lessons.json", "owner_release_manifests.json",
         "owner_external_documents.json", "owner_instrument_clearances.json", "owner_release_records.json", "owner_qep_wording_records.json",
         "owner_qep_privacy_signoff_records.json", "child_consent.json", "child_facts.json", "child_codes.json")


def beside_the_table(name: str, src: str | None = None, carried: bool = False) -> list:
    """NAME (a pattern) as the module's code holds it anywhere but in LEFT_OUT, and any use of LEFT_OUT that is not a list of
    what is left out. Comments and docstrings are not code. CARRIED: the name may stand in ENTITY_STORES too, the table of what
    a business's own file holds (such a store is read; the guard asking says why that is allowed)."""
    tree = ast.parse(src if src is not None else (ROOT / BUNDLE).read_text(encoding="utf-8"))
    out, tables = [], [n for n in tree.body if isinstance(n, ast.Assign) and [getattr(t, "id", None) for t in n.targets] == [TABLE]]
    if len(tables) != 1:
        return [f"{len(tables)} tables named {TABLE}"]
    try:
        ast.literal_eval(ast.Tuple([row.elts[3] for row in tables[0].value.values], ast.Load()))
    except (ValueError, AttributeError, IndexError):
        out.append(f"{TABLE} names its stores by more than their names")
    for top in tree.body:
        for n in ast.walk(top):
            if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(n):
                n.body = n.body[1:] or [ast.Pass()]
        if carried and isinstance(top, ast.Assign) and [getattr(t, "id", None) for t in top.targets] == ["ENTITY_STORES"]:
            continue
        if top is tables[0] or isinstance(top, ast.Expr) and isinstance(top.value, ast.Constant):
            continue
        out += [f"line {n.lineno}: {n.value[:80]}" for n in ast.walk(top)
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.search(name, n.value)]
        #  a computed name, or the words of an f-string or a joined one, written whole
        if re.search(name, re.sub(r"['\"]\s*\+?\s*f?['\"]", "", ast.unparse(top))) and not out:
            out.append(f"line {top.lineno}: a name joined from parts")
        uses = [n for n in ast.walk(top) if isinstance(n, ast.Name) and n.id == TABLE
                or isinstance(n, ast.Constant) and n.value == TABLE]
        if uses and getattr(top, "name", None) not in LISTED_BY:
            out.append(f"line {uses[0].lineno}: {TABLE} is used by something that does not only list it")
        if getattr(top, "name", None) in LISTED_BY and re.search(r"\b(?:_load|_lines|_files|_rows_holding|_sqlite_rows|open|read_text"
                                                                 r"|read_bytes)\(", ast.unparse(top)):
            out.append(f"line {top.lineno}: {top.name} opens a file")
    return out


def only_left_out(rel: str, name: str) -> bool:
    """For a guard that reads every module for a store's name (a pattern): whether this module is the bundle and names it in
    its table alone. False for every other module, and for the bundle once the name stands anywhere else in it."""
    return rel == BUNDLE and beside_the_table(name) == []


def _plant(data, d):
    """In each store, a row of each person and of each business as its own rule would read it, and the mark in every one."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())             # after each account was made
    for pat in MOVED:
        who = {p: d.names[p] for p in d.names}
        rows = {n: {"owner_id": n, "made_at": now, "words": f"{MARK} {n}"} for n in who.values()}
        rows.update({v: {"vsb_id": v, "made_at": now, "words": f"{MARK} {v}"} for v in (d.biz["alice"], d.biz["bobby"])})
        if "*" in pat:
            for i, row in enumerate(rows.values()):
                p = data / pat.replace("*", f"made-up-{i}")
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(row), encoding="utf-8")
            continue
        p = data / pat
        held = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        assert isinstance(held, dict), pat
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({**held, **rows}), encoding="utf-8")


def _opened(into):
    """Every file agentic_core/migration/bundle.py opens itself (a snapshot copies every store whole: that is not a bundle)."""
    def hook(event, args):
        if event not in ("open", "sqlite3.connect") or not into["on"]:
            return
        f = sys._getframe(1)
        while f is not None:
            name = f.f_code.co_filename.replace("\\", "/")
            if name.endswith("/ops/snapshots.py"):
                return
            if name.endswith(BUNDLE):
                into["files"].add(str(args[0]).replace("\\", "/"))
                return
            f = f.f_back
    sys.addaudithook(hook)


def main(to):
    import fnmatch
    import bundle_marks_drive as MD
    data = pathlib.Path(os.environ["DATA_DIR"])
    d = MD.start(data)
    MD.world(d, data)
    from agentic_core.api import qep_children as QC
    from agentic_core.migration import bundle as B
    out = {"kept": {}, "files": {}}
    #  THE LEARNER WHO DID NOT OPT IN (bobby): each keeping route of the Quran platform refuses, and nothing is kept
    n = d.names["bobby"]
    for path, body in (("hifz/schedule", {"uid": n, "surah_number": 1, "ayaat_range": [1, 2]}),
                       ("hifz/review", {"uid": n, "ayah_ref": "1:1", "quality": 4}),
                       ("hifz/portion", {"uid": n, "track": "new_lesson", "unit": "page", "start": 3, "end": 3, "set_by": "learner"})):
        out["kept"][path] = d.ask("bobby", "POST", f"/api/v1/qep/{path}", json=body)[0]
    #  what an adult and a guardian each keep of their own numbered children, through the store's own writer
    for who, words in (("alice", "zqalicezq a made-up note"), ("paren", "zqparenzq a made-up note")):
        p = QC._record_path(d.names[who])
        p.parent.mkdir(parents=True, exist_ok=True)
        QC._keep(p, {"children": {"1": [{"surah": 1, "from_ayah": 1, "to_ayah": 2, "on": "2026-12-20"}]},
                     "feedback": {"1": [{"text": words, "on": "2026-12-20"}]}})
    _plant(data, d)
    #  a business's own assets, which its owner's file carries: read, and never changed or erased by it (test_g132_review2_)
    assets = data / "entity_assets.json"
    held = json.loads(assets.read_text(encoding="utf-8")) if assets.exists() else {}
    held[d.biz["alice"]] = {"vsb_id": d.biz["alice"], "words": "zqassetzq"}
    assets.write_text(json.dumps(held), encoding="utf-8")
    before = assets.read_bytes()
    seen = {"on": False, "files": set()}
    _opened(seen)

    def take(tag):
        got = {}
        for who, vid in (("alice", None), ("bobby", None), ("paren", None), ("alice", d.biz["alice"]), ("bobby", d.biz["bobby"])):
            seen.update(on=True, files=set())
            places = MD.read(*MD.bundle(d, who, vid))
            seen["on"] = False
            opened = {pat for f in seen["files"] for pat in MOVED if fnmatch.fnmatchcase(f, "*/" + pat)}     # by name, never a count
            rows = [json.loads(x) for k, v in places.items() if k.startswith(("data.jsonl", "organisation.jsonl")) for x in v.splitlines()]
            got[f"{who} {'business' if vid else 'own'}"] = {
                "marked": sorted(k for k, v in places.items() if MARK in v and k != "<raw>"), "opened": sorted(opened),
                "read": len(seen["files"]), "stores": sorted({r["store"].split("/")[0] for r in rows if r.get("store")}),
                "others": sorted(k for k, v in places.items() if any(
                    MD.MARK[p] + " a made-up note" in v for p in ("alice", "paren") if p != who)),
                "assets": any("zqassetzq" in v for k, v in places.items() if k != "<raw>"),
                "own note": any(MD.MARK[who] + " a made-up note" in v for v in places.values())}
        out["files"][tag] = got
    take("as it is")
    out["assets as they were"] = assets.read_bytes() == before
    MD.bundle(d, "kiddo", code=403)                                 # a child has no such door
    #  the Owner's records are kept out twice: a bundle reads a snapshot, and a snapshot never copies them. Seen as they are,
    #  then with that second keeping-out taken away too, so that the first is what is tried
    from agentic_core.ops import snapshots as SN
    out["never copied"] = [p for p in MOVED if SN.OWNER_RECORDS.match(p)]
    SN.OWNER_RECORDS = re.compile(r"(?!)")
    take("copied too")
    person, entity = B.PERSON_STORES, B.ENTITY_STORES
    for pat in MOVED:                                               # one store at a time moved into what is carried
        B.PERSON_STORES = person + ((pat, None, ("owner_id",) if "*" in pat else (B.KEY,), B.ALL),)
        B.ENTITY_STORES = tuple(entity) + (pat,)
        take(pat)
        B.PERSON_STORES, B.ENTITY_STORES = person, entity
    pathlib.Path(to).write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)                                                     # nothing of its threads is waited for


if __name__ == "__main__":
    main(sys.argv[1])
