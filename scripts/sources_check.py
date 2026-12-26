"""ONE REGISTER OF SOURCES FOR EVERY DOMAIN (Owner rulings 2026-10-12: Law item 8, Care item 3).

    python scripts/sources_check.py [--json] [--today YYYY-MM-DD]

A source this platform NAMES - a statute, a guideline, a standard, a public page - is a row of docs/SOURCES.json
with the publisher's page, the date it was read, who read it, its status, and what replaced it. Three checks:

  1. A NAME WITH NO ROW. Served code and pages are scanned for names of the kinds listed in `patterns`; every
     name found must be one of some row's `names`. A row may say honestly that it was `named_not_read`.
  2. A READER OF A REPLACED SOURCE. A row whose status is `replaced` or `withdrawn` may be named only where the
     row's `named_as_replaced_in` lists that file - that is, where the code SAYS it was replaced.
     G61 (FU-2111): the patterns include regulations and orders by name and year, and S.I. and S.S.I. numbers.
  3. A ROW SHOWN AS CURRENT PAST ITS REVIEW DATE is reported as not recently checked (it fails only with
     --strict-stale, because a date passing is not a defect in the tree; the pages say it themselves).

It states how many files, names and rows it examined, and REFUSES when it examined nothing. It reads no outside
page: a row's facts are entered by whoever read the page, in a round, with the date.
"""
import datetime as _dt
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs" / "SOURCES.json"
STATUSES = ("current", "replaced", "withdrawn", "named_not_read")
#  W1918 - the only kinds a row may be "authored_here" for: a figure or model drawn in this repository. A statute, a
#  guideline, a standard, a public page or any claim about the world has a publisher, and its row names that page.
AUTHORED_KINDS = ("authored figure", "authored model")


def load(path=None):
    d = json.loads((path or REGISTER).read_text(encoding="utf-8"))
    assert isinstance(d.get("rows"), list) and d["rows"], "the register holds no rows"
    return d


def row_problems(d):
    out = []
    seen = set()
    for r in d["rows"]:
        i = r.get("id") or "?"
        if i in seen:
            out.append(f"{i}: the id is used twice")
        seen.add(i)
        if r.get("status") not in STATUSES:
            out.append(f"{i}: status {r.get('status')!r} is not one of {', '.join(STATUSES)}")
        if not r.get("names") and not r.get("used_by"):
            out.append(f"{i}: neither a name nor a user is given, so nothing points at this row")
        for u in r.get("used_by") or []:
            if not (ROOT / u).exists():
                out.append(f"{i}: says it is used by {u}, which is not in the tree")
        if r.get("status") != "named_not_read":
            page = str(r.get("page") or "")
            if r.get("authored_here") is True:
                #  W1918 - a figure authored in this repository has no publisher: its page is the tracked file it is in.
                #  Review 1 - and only that: an authored row is a figure or model (AUTHORED_KINDS), its page a relative
                #  file of the tree (not this register) that names the row's id, it names no host, and none of its
                #  names is a name of a kind the scan looks for (a statute, a guideline, a standard ...), so an
                #  unsourced claim cannot pass by calling itself authored here
                pats = [re.compile(p) for p in d.get("patterns") or []]
                bad_page = (not page or "\\" in page or ":" in page or page.startswith("/")
                            or ".." in page.split("/") or page == "docs/SOURCES.json" or not (ROOT / page).is_file())
                if bad_page:
                    out.append(f"{i}: authored here and its page is not a file in the tree")
                elif str(i) not in (ROOT / page).read_text(encoding="utf-8", errors="replace"):
                    out.append(f"{i}: authored here and its page does not name the row")
                if r.get("kind") not in AUTHORED_KINDS:
                    out.append(f"{i}: authored here is for a figure or model drawn in this repository "
                               f"({', '.join(AUTHORED_KINDS)}), not a {r.get('kind')!r}")
                if r.get("hosts") or r.get("permits"):
                    out.append(f"{i}: authored here and names hosts or terms: an outside source has a publisher")
                #  review 2 - read in any case: the scan matches a found name to a row's names ignoring case, so a
                #  lower-cased statute name ("care act 2014") must not pass here as a name of no listed kind
                if any(re.search(p.pattern, str(n), re.I) for n in r.get("names") or [] for p in pats):
                    out.append(f"{i}: authored here and one of its names is a source the register needs a publisher "
                               "for")
            elif not page.startswith("https://"):
                out.append(f"{i}: no publisher's page")
            try:
                _dt.date.fromisoformat(str(r.get("read_on")))
            except ValueError:
                out.append(f"{i}: read_on is not a date")
            if not r.get("read_by"):
                out.append(f"{i}: does not say who read it")
        elif r.get("page") or r.get("read_on"):
            out.append(f"{i}: says it was not read and carries a page or a date - it is one or the other")
        #  G61 (FU-2113) - A ROW NAMED AND NOT READ SAYS WHY. Its `not_read` says why it is not read and what reading it
        #  waits for, or its `read_by` records the attempt that failed; a row that says neither is a name with no account
        if r.get("status") == "named_not_read" and not (str(r.get("not_read") or "").strip()
                                                        or str(r.get("read_by") or "").strip()):
            out.append(f"{i}: is named and not read and says neither why nor what reading it waits for (not_read)")
        #  W948 (FU-1066) - a row that names the hosts this platform would reach says what its terms permit
        if r.get("hosts") and not isinstance(r.get("permits"), list):
            out.append(f"{i}: names hosts and does not say what its terms permit")
        if r.get("status") in ("replaced", "withdrawn") and not r.get("replaced_by") and r.get("status") == "replaced":
            out.append(f"{i}: is replaced and does not say by what")
    return out


def scan(d, root=None):
    """Every name of a listed kind in the listed places: [(rel file, line number, name)]."""
    root = root or ROOT
    pats = [re.compile(p) for p in d.get("patterns") or []]
    found, files = [], 0
    for place in d.get("scan") or []:
        base = root / place["dir"]
        for ext in place["ext"]:
            for f in sorted(base.rglob("*" + ext)):
                if any(part in ("__pycache__", "node_modules", "dist") for part in f.parts):
                    continue
                files += 1
                rel = f.relative_to(root).as_posix()
                for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    for p in pats:
                        for m in p.finditer(line):
                            found.append((rel, n, " ".join(m.group(0).split())))
    return found, files


#  W948 (FU-1066) - A SOURCE NOT TO BE USED IS NEVER REACHED. A row whose `permits` is empty is not to be used; each of
#  its hosts is searched for in the whole backend and frontend source, and any hit fails the check.
REACH_PLACES = (("agentic_core", (".py",)), ("apps/workstation-superapp/src", (".ts", ".tsx")))


def reached_but_not_permitted(d, root=None):
    root = root or ROOT
    banned = [(r["id"], h) for r in d["rows"] if r.get("permits") == [] for h in (r.get("hosts") or [])]
    hits, files = [], 0
    for place, exts in REACH_PLACES:
        for f in sorted((root / place).rglob("*")):
            if f.suffix not in exts or any(p in ("__pycache__", "node_modules", "dist") for p in f.parts):
                continue
            files += 1
            text = f.read_text(encoding="utf-8", errors="replace")
            for rid, host in banned:
                if host in text:
                    hits.append((f.relative_to(root).as_posix(), host, rid))
    return hits, files, len(banned)


#  W1723 (FU-1960, P5.17) - THE POSITIVE CHECK FOR THE QURAN PLATFORM. reached_but_not_permitted fails on a host of a
#  row not to be used; this fails on ANY outside host the Quran platform's mounted code names that is not a host of a
#  row whose terms, as read, permit something (an unregistered host, or a row with empty permits). The mounted code is
#  the routes' package, the QEP route modules and the QEP pages; the dormant connectors (QURAN_DORMANT) are named, not
#  admitted: nothing mounted imports them (test_w1698's reactor pin), so they reach nothing.
QURAN_MOUNTED = (("agentic_core/religious_domain", "*.py"), ("agentic_core/api", "qep_*.py"),
                 ("apps/workstation-superapp/src/components", "QEP*.tsx"),
                 ("apps/workstation-superapp/src/components/qep", "*.tsx"),
                 ("apps/workstation-superapp/src/components", "HifzPractice.tsx"),
                 ("apps/workstation-superapp/src/pages/domains", "QEPReligionHub.tsx"))
#  W1772 (merged round M14) - the two dormant modules are removed (the register row W1724 left), so none is named
QURAN_DORMANT = ()
_HOST = re.compile(r"https?://([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")


def quran_mounted_files(root=None):
    root = root or ROOT
    out = []
    for place, glob in QURAN_MOUNTED:
        for f in sorted((root / place).rglob(glob) if glob == "*.py" else (root / place).glob(glob)):
            if f.is_file() and "__pycache__" not in f.parts and ".test." not in f.name:
                out.append(f)
    return out


def quran_hosts_not_permitted(d, root=None, files=None):
    """([(file, host)], files read): each outside host named in the Quran platform's mounted code that is not a host of
    a register row whose `permits` names something. example.com stands for no one and is not a host here."""
    root = root or ROOT
    permitted = {h.lower() for r in d["rows"] if r.get("permits") for h in (r.get("hosts") or [])}
    hits, seen = [], 0
    for f in (quran_mounted_files(root) if files is None else files):
        seen += 1
        for m in _HOST.finditer(f.read_text(encoding="utf-8", errors="replace")):
            host = m.group(1).lower()
            if host not in permitted and host != "example.com" and not host.endswith(".example.com"):
                rel = f.relative_to(root).as_posix() if str(f).startswith(str(root)) else str(f)
                hits.append((rel, host))
    return hits, seen


#  W2304 (merged round SC03, P10.5 clause 3) - THE SCHOLARLY PROVIDERS' OPERATING ROWS. docs/SCHOLARLY_PROVIDERS.json
#  holds figures only, keyed by a "retrieval, not a model" row of docs/PERMITTED_USE.json; that row's terms name its
#  terms row here (sources_row). Each operating row's use row and terms row must exist, and its base address must be
#  https on one of the terms row's hosts. The code names no provider host (agentic_core/science/egress.py reads them from
#  the table), so a host of a row that permits nothing is caught by reached_but_not_permitted as any other.
def scholarly_problems(d, root=None):
    import urllib.parse
    root = root or ROOT
    table = root / "docs" / "SCHOLARLY_PROVIDERS.json"
    if not table.is_file():
        return []
    try:
        ops = json.loads(table.read_text(encoding="utf-8"))["rows"]
        uses = {r["id"]: r for r in json.loads((root / "docs" / "PERMITTED_USE.json").read_text(encoding="utf-8"))["rows"]}
    except (OSError, ValueError, KeyError, TypeError):
        return ["SCHOLARLY_PROVIDERS.json or PERMITTED_USE.json could not be read whole"]
    by_id = {r.get("id"): r for r in d["rows"]}
    out = []
    for op in ops:
        i = op.get("id") or "?"
        use = uses.get(i)
        if not use or use.get("type") != "retrieval, not a model":
            out.append(f"{i}: no \"retrieval, not a model\" row of PERMITTED_USE.json has this id")
            continue
        named = {t.get("sources_row") for t in use.get("terms") or [] if isinstance(t, dict) and t.get("sources_row")}
        if len(named) != 1:
            out.append(f"{i}: its PERMITTED_USE row names no single terms row (sources_row)")
            continue
        srow = by_id.get(next(iter(named)))
        if srow is None:
            out.append(f"{i}: its terms row {next(iter(named))} is not in this register")
            continue
        u = urllib.parse.urlsplit(str(op.get("base") or ""))
        if u.scheme != "https" or (u.hostname or "").lower() not in [str(h).lower() for h in srow.get("hosts") or []]:
            out.append(f"{i}: its base address is not https on a host its terms row ({srow.get('id')}) names")
    return out


#  G150 (FU-2961) - SHARE-ALIKE TEXT GOES THROUGH ITS ONE DOOR. A row with a `share_alike` entry permits showing its text
#  only credited and kept apart. Any backend or frontend source that names one of its text hosts must make its block with
#  agentic_core/share_alike.py (quoted, and kept_apart on the answer) or, on a page, draw it with ShareAlikeText; one
#  that does not fails here, before the text can be shown without its credit. Tests are not read.
#  G150's review: every place its text could come from or be drawn - the shared components, and the data and pages the
#  application serves, too - in any case, and by the publisher's API hosts as by its site
SHARE_ALIKE_PLACES = (("agentic_core", (".py", ".json", ".html", ".md", ".txt", ".js")),
                      ("apps/workstation-superapp/src", (".ts", ".tsx", ".js", ".jsx", ".json")),
                      ("apps/workstation-superapp/public", (".json", ".html", ".js", ".txt", ".md")),
                      ("packages", (".ts", ".tsx", ".js", ".jsx", ".json")))


def share_alike_problems(d, root=None):
    root = root or ROOT
    rows = [(r["id"], h, r["share_alike"].get("shown_through") or []) for r in d["rows"] if r.get("share_alike")
            for h in (r["share_alike"].get("text_hosts") or []) + (r["share_alike"].get("api_hosts") or [])]
    out = [f"{r['id']}: its share-alike entry names no text host" for r in d["rows"]
           if r.get("share_alike") is not None and not (r["share_alike"] or {}).get("text_hosts")]
    for rid, host, doors in rows:
        for door in doors:
            if not (root / door).is_file():
                out.append(f"{rid}: the door its text is shown through is gone ({door})")
        for place, exts in SHARE_ALIKE_PLACES:
            for f in sorted((root / place).rglob("*")):
                rel = f.relative_to(root).as_posix()
                if (f.suffix not in exts or ".test." in f.name or rel in doors
                        or any(p in ("__pycache__", "node_modules", "dist") for p in f.parts)):
                    continue
                text = f.read_text(encoding="utf-8", errors="replace")
                if host.lower() not in text.lower():
                    continue
                ok = ("share_alike.quoted(" in text and "share_alike.kept_apart(" in text) if f.suffix == ".py" else (
                    "<ShareAlikeText" in text)
                if not ok:
                    out.append(f"{rid}: {rel} names {host} and does not show its text through the share-alike door")
    return out


def row_standing(d, today=None):
    """W955 (P5.13 clause 1) - each row's standing now, by the one rule check() uses: a current row read more than
    review_days ago is not recently checked; a row of any other status has no 'recently checked' to say."""
    today = today or _dt.date.today()
    review = int(d.get("review_days") or 90)
    out = {}
    for r in d["rows"]:
        try:
            age = (today - _dt.date.fromisoformat(str(r.get("read_on")))).days
        except ValueError:
            age = None
        out[r.get("id")] = {"status": r.get("status"), "age_days": age,
                            "recently_checked": (None if r.get("status") != "current" or age is None
                                                 else age <= review)}
    return out


def check(d, root=None, today=None):
    today = today or _dt.date.today()
    found, files = scan(d, root)
    by_name = {}
    for r in d["rows"]:
        if r.get("authored_here") is True:
            #  review 2 (W1918) - a figure authored here is the source of no name of a listed kind: such a name has a
            #  publisher, so an authored row never covers one (by its exact name or by the ending the fallback reads)
            continue
        for nm in r.get("names") or []:
            by_name[" ".join(nm.split()).lower()] = r
    no_row, replaced_readers = [], []
    for rel, n, name in found:
        r = by_name.get(name.lower())
        if r is None:                                  # the pattern took a capitalised word before the name
            r = next((row for nm, row in by_name.items() if name.lower().endswith(" " + nm)), None)
        if r is None:
            no_row.append((rel, n, name))
        elif r.get("status") in ("replaced", "withdrawn") and rel not in (r.get("named_as_replaced_in") or []):
            replaced_readers.append((rel, n, name, r["id"]))
    review = int(d.get("review_days") or 90)
    #  W955 - the one staleness rule, shared with every reader of a row's standing (row_standing)
    stale = [(i, s["age_days"]) for i, s in row_standing(d, today).items() if s["recently_checked"] is False]
    _reached = reached_but_not_permitted(d, root)
    return {"files_examined": files, "names_found": len(found), "distinct_names": len({n.lower() for _, _, n in found}),
            "rows": len(d["rows"]), "row_problems": row_problems(d), "names_with_no_row": no_row,
            "readers_of_a_replaced_source": replaced_readers, "not_recently_checked": stale,
            "named_not_read": sorted(r["id"] for r in d["rows"] if r.get("status") == "named_not_read"),
            "not_to_be_used_but_reached": _reached[0], "files_searched_for_hosts": _reached[1],
            "hosts_not_to_be_reached": _reached[2],
            "scholarly_problems": scholarly_problems(d, root), "share_alike_problems": share_alike_problems(d, root),
            "review_days": review}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    today = _dt.date.fromisoformat(argv[argv.index("--today") + 1]) if "--today" in argv else None
    res = check(load(), today=today)
    if "--json" in argv:
        print(json.dumps(res, indent=1))
    else:
        print(f"examined {res['files_examined']} file(s), {res['names_found']} name(s) ({res['distinct_names']} distinct) "
              f"against {res['rows']} row(s)")
        for p in res["row_problems"]:
            print("  ROW PROBLEM", p)
        for rel, n, name in res["names_with_no_row"]:
            print(f"  NO ROW  {name!r}  {rel}:{n}")
        for rel, n, name, i in res["readers_of_a_replaced_source"]:
            print(f"  READS A REPLACED SOURCE  {name!r} ({i})  {rel}:{n}")
        for i, age in res["not_recently_checked"]:
            print(f"  not recently checked: {i}, read {age} days ago (a row is current for {res['review_days']})")
        for p in res["scholarly_problems"]:
            print("  SCHOLARLY PROVIDER", p)
        for p in res["share_alike_problems"]:
            print("  SHARE-ALIKE TEXT", p)
        for rel, host, i in res["not_to_be_used_but_reached"]:
            print(f"  REACHES A SOURCE NOT TO BE USED  {host!r} ({i})  {rel}")
        print(f"  {res['hosts_not_to_be_reached']} host(s) of sources not to be used, searched for in "
              f"{res['files_searched_for_hosts']} file(s)")
        if res["named_not_read"]:
            print(f"  named and not yet read at its publisher's page: {', '.join(res['named_not_read'])}")
    if not res["files_examined"] or not res["rows"]:
        print("EXAMINED NOTHING - this is not a pass.")
        return 2
    if not res["files_searched_for_hosts"]:
        print("SEARCHED NO FILE FOR THE HOSTS OF SOURCES NOT TO BE USED - this is not a pass.")
        return 2
    bad = res["row_problems"] or res["names_with_no_row"] or res["readers_of_a_replaced_source"] or res[
        "not_to_be_used_but_reached"] or res["scholarly_problems"] or res["share_alike_problems"] or (
        res["not_recently_checked"] and "--strict-stale" in argv)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
