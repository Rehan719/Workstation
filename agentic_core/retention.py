"""W1716 and W1717 (merged round M12; FU-1862, FU-1974, FU-1863, FU-1959; P4.2) - THE RETENTION REGISTER'S WALK, THE
CANARY READ AND ONE MADE-UP PERSON'S ERASURE.

The Owner's ruling of 2026-11-22 (P4.2): a round builds the deletion drill now, on made-up accounts, with a retention
register listing each store as "not decided: the Owner's"; the Owner sets the periods once the solicitor's engagement
(FU-1817) answers. Decision 19 of 2026-11-27: what a person's erasure does to a living entity they own goes to the
solicitor, and meanwhile the drill removes nothing from an entity record.

THE WALK (enumerate_stores): an AST walk of agentic_core naming every store the tree writes under the data root:
every literal data_path name; every data_path call whose name is computed, by file and function; every join onto
store_paths.DATA_DIR or os.getenv("DATA_DIR"); every file kept beside another store (.with_name("x"), or a module
constant naming a file that is joined onto a folder); store_paths.py's constants; and the roots an environment variable
can move (movable_roots), each with its variable. docs/RETENTION_REGISTER.json has one entry for each, and the guard
test_w1716_ holds the two sets equal: a round that adds a store adds its entry.

THE CANARY READ (canary_reach): every file under the roots given whose bytes hold a made-up person's canary, with where
it is: the JSON paths (a JSON document or a JSON-lines file), "sqlite pages" (a SQLite file: free pages included, since
the bytes are read, not the rows), or "bytes". Run by the guards on a fresh root in a process of its own
(integration_tests/retention_drive.py), never on the real data root.

THE PROCESS'S OWN MEMORY (process_stores, PROCESS_MEMORY): module-level state that outlives a request, found by a walk
(an empty list, dict, set, deque or counter bound at module level, or a module-level instance of a class of the same
module whose __init__ binds one), each named in PROCESS_MEMORY with whether a person's data can reach it and how it is
scoped. It is one list, read by the register (W1716) and by the isolation census (W1719, route_inventory): a restart
empties all of it, and none of it is on the data disk, so an erasure does not reach it and need not.

THE ERASURE (erase): run store by store, in ERASE_ORDER, by the key the register names (the account's name for an
owner_id store, its account id for the sign-in days), each store read whole first; a store that cannot be read whole
stops the erasure there, and the report says which stores were done. Matching is by the exact key, never by a part of
it. The interaction log's rows are deleted under PRAGMA secure_delete=ON and the file VACUUMed (a plain DELETE leaves
the bytes in free pages). Kept, each with its reason: the ledger postings, the UEG chain and the native AI log (hash
chains), every entity record the person owns, whole (decision 19), and the records the rules keep. The account itself
goes last, through remove_account's own function, which records the removed name (W1711): it is refused to anyone else.
The report holds counts and reasons, never the person's name or texts, and says EXTERNAL_BEYOND_REACH.

Run over SSH as `python -m agentic_core.auth.erase_person NAME` (an administrator's command; never on a real person
before the Owner's instruction, after the solicitor answers). No person's own deletion route exists (P4.2: self-serve
comes after the invited stage).
"""
from __future__ import annotations

import ast
import json
import os
import pathlib
import sqlite3

from agentic_core import person_rows

PACKAGE = pathlib.Path(__file__).resolve().parent
REGISTER_FILE = PACKAGE.parent / "docs" / "RETENTION_REGISTER.json"

RULING_2026_11_22 = ("OWNER RULING 2026-11-22 (P4.2): a round builds the deletion drill now, on made-up accounts, as a "
                     "pre-flight of the invited stage, with a retention register listing each store as \"not decided: "
                     "the Owner's\"; the Owner sets the periods once FU-1817 answers.")
DECISION_19 = ("OWNER RULING 2026-11-27 (W1501, decision 19): what a person's erasure does to a living entity they own "
               "goes to the solicitor (FU-1817); meanwhile the erasure drill reports and removes nothing from an entity "
               "record.")
NOT_DECIDED = "not decided: the Owner's"
PERIOD_QUESTION = ("How long is what this store holds of a person kept? Not decided: the Owner's, after the solicitor's "
                   "engagement (FU-1817) answers.")
ENTITY_KEPT = "kept: not decided: the Owner's (decision 19; to the solicitor, FU-1817)"
#  FU-1959 - said in the erasure's report and beside what the workspace's and the profile's DELETE cleared
EXTERNAL_BEYOND_REACH = ("A prompt this platform sent to an external provider is beyond its reach: nothing here can "
                         "remove it, and nothing is claimed about how long the provider keeps it.")
#  M12 review 2 - what the erasure does not reach, said in its report: the register's entries that name neither an
#  erasure nor a reason they are kept. F04 (W1974) - a person's Quran progress and points, their agreements, law
#  artefacts, Genesis journeys and the rest of the row's stores are erased now, and every religious store (RELIGIOUS)
#  names an erasure or a reason it is kept, so the sentence names the religious stores left (none, said so)
NOT_REACHED_SAID = ("{n} stores the retention register names have neither an erasure nor a reason they are kept, so this "
                    "erasure did not reach them; {religious}")
#  F04 (W1974) - the register's religious stores (a person's practice, a learner's record, the Quran text and its
#  review): each names an erasure or a reason it is kept, so none is among the stores the erasure did not reach
RELIGIOUS = ("hifz_progress", "qep_", "quran_", "scholar_", "children_practice", "recitation_", "child_consent",
             "computed:agentic_core/religious_domain/", "computed:agentic_core/api/qep_")
#  review 2 of W1974 - a store is religious by its writer too: a store whose name says nothing (the Owner's release of the
#  children's tools, the Owner's release record) is written by the religious domain, and was left out by its name alone
RELIGIOUS_WRITERS = ("agentic_core/religious_domain/", "agentic_core/api/qep_", "agentic_core/api/scholar_review.py",
                     "agentic_core/reactor/religion/", "agentic_core/ai/quran_arabic_gate.py",
                     "agentic_core/auth/child_accounts.py",
                     #  G56 (W1921) - QEP's own ledger: a gift through the Zakat channel says something of the giver's faith
                     "agentic_core/economy/qep_trust.py")
#  FU-1974 - an entity record's fields that carry its founder's words, each kept whole by the erasure
ENTITY_FIELDS = ("challenge", "genesis_journey", "genesis_blueprint", "ceo_specification", "body_sources", "owner_id",
                 "owner_account_id",     # W2703 - the account id the record's owner is bound to (owner_id: the name)
                 "owner_edits", "deliverables", "specialists", "the debate record", "GMP bodies", "agreements",
                 "assets")

#  the walk's own exclusions: the walk names stores that WRITE a person's or the platform's records under the data
#  root; these modules hold only the walk itself
_NOT_A_WRITER = {"retention.py"}


# ── the walk ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _modules(root: pathlib.Path = PACKAGE):
    for f in sorted(root.rglob("*.py")):
        if "__pycache__" in f.parts or f.name in _NOT_A_WRITER and f.parent == root:
            continue
        try:
            yield f, ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue


def _name(fn):
    return fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None


def _lit(n):
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


def _functions(tree):
    """Each node's enclosing function (or <module>), so a computed site is named by file and function."""
    where = {}

    def visit(node, fn):
        for ch in ast.iter_child_nodes(node):
            f2 = ch.name if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
            where[id(ch)] = f2
            visit(ch, f2)
    visit(tree, "<module>")
    return where


_FILE_SUFFIXES = (".json", ".jsonl", ".db", ".log", ".key", ".sqlite")
_ROOT_VARS = ("DATA_DIR", "WORKSTATION_DATA_DIR")
_TRACKED = ("docs/", "config/")          # files in the repository, read by the platform: not stores


def _is_data_root(n) -> bool:
    """store_paths.DATA_DIR (bare or as an attribute) or os.getenv("DATA_DIR", ...) wrapped in Path(...)."""
    if isinstance(n, ast.Name) and n.id == "DATA_DIR" or isinstance(n, ast.Attribute) and n.attr == "DATA_DIR":
        return True
    if isinstance(n, ast.Call) and _name(n.func) == "Path" and n.args:
        n = n.args[0]
    return isinstance(n, ast.Call) and _name(n.func) in ("getenv", "get") and bool(n.args) and \
        _lit(n.args[0]) in _ROOT_VARS


def enumerate_stores(root: pathlib.Path = PACKAGE) -> dict:
    """Every store the walk finds: {key: {"kind", "sites": ["file:function", ...]}}. A literal store's key is its
    path under the data root; a computed one's is "computed:<file>:<function>"; a movable root's "root:<VARIABLE>"."""
    out: dict = {}
    base = root.parent

    def add(key, kind, f, fn):
        e = out.setdefault(key, {"kind": kind, "sites": []})
        site = f"{f.relative_to(base).as_posix()}:{fn}"
        if site not in e["sites"]:
            e["sites"].append(site)
    for f, tree in _modules(root):
        where = _functions(tree)
        consts = {}
        beside = {t.id: _lit(n.value.args[0]) for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
                  if isinstance(t, ast.Name) and isinstance(n.value, ast.Call) and _name(n.value.func) == "data_path"
                  and len(n.value.args) == 1 and _lit(n.value.args[0])}
        for n in tree.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and \
                    (_lit(n.value) or "").endswith(_FILE_SUFFIXES):
                consts[n.targets[0].id] = n.value.value
        for n in ast.walk(tree):
            fn = where.get(id(n), "<module>")
            if isinstance(n, ast.Call) and _name(n.func) == "data_path" and n.args:
                parts = [_lit(a) for a in n.args]
                if all(parts):
                    add("/".join(parts), "data_path", f, fn)
                elif not (len(n.args) == 1 and isinstance(n.args[0], ast.Name) and n.args[0].id in consts):
                    add(f"computed:{f.relative_to(base).as_posix()}:{fn}", "computed", f, fn)
                else:
                    add(consts[n.args[0].id], "data_path", f, fn)
            elif isinstance(n, ast.Call) and _name(n.func) == "data_path" and not n.args:
                continue                                       # the data root itself (a containment check)
            elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and _is_data_root(n.left):
                lit = _lit(n.right)
                if lit:
                    add(lit, "data_root_join", f, fn)
                elif isinstance(n.right, ast.Name) and n.right.id in consts:
                    add(consts[n.right.id], "data_root_join", f, fn)
                else:
                    add(f"computed:{f.relative_to(base).as_posix()}:{fn}", "computed", f, fn)
            #  FU-3821 - a folder beside another store's (Path(... data_path("projects") ...).parent / "realms")
            elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and _lit(n.right) and isinstance(
                    n.left, ast.Attribute) and n.left.attr == "parent" and any(
                    isinstance(x, ast.Call) and _name(x.func) == "data_path" for x in ast.walk(n.left)):
                add(_lit(n.right), "beside_a_store", f, fn)
            #  FU-3821 - a file named from its store's (_STORE.with_name(_STORE.stem + "_created.json"))
            elif isinstance(n, ast.Call) and _name(n.func) == "with_name" and n.args and isinstance(n.args[0], ast.BinOp) \
                    and isinstance(n.args[0].left, ast.Attribute) and n.args[0].left.attr == "stem" \
                    and getattr(n.args[0].left.value, "id", None) in beside and _lit(n.args[0].right):
                add(pathlib.PurePosixPath(beside[n.args[0].left.value.id]).stem + _lit(n.args[0].right), "beside_a_store", f, fn)
            elif isinstance(n, ast.Call) and _name(n.func) == "with_name" and n.args and not any(
                    isinstance(x, ast.Name) and x.id == "__file__" for x in ast.walk(n.func)):
                lit = _lit(n.args[0]) or (consts.get(n.args[0].id) if isinstance(n.args[0], ast.Name) else None)
                if lit and lit.endswith(_FILE_SUFFIXES) and not lit.startswith(_TRACKED):
                    add(lit, "beside_a_store", f, fn)
            elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and isinstance(n.right, ast.Name) and \
                    n.right.id in consts and not _is_data_root(n.left) and not consts[n.right.id].startswith(_TRACKED):
                add(consts[n.right.id], "beside_a_store", f, fn)
            elif isinstance(n, ast.Call) and _name(n.func) in ("getenv", "get") and n.args and \
                    isinstance(n.func, ast.Attribute):
                var = _lit(n.args[0])
                if var and var not in _ROOT_VARS and (var.endswith("_DIR") or var == "WORKSTATION_UEG_PATH"):
                    add(f"root:{var}", "movable_root", f, fn)
    sp = PACKAGE / "store_paths.py"
    for n in ast.parse(sp.read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            v = n.value
            if isinstance(v, ast.Call) and _name(v.func) == "str" and v.args:
                v = v.args[0]
            if isinstance(v, ast.BinOp) and isinstance(v.op, ast.Div) and _is_data_root(v.left) and _lit(v.right):
                add(_lit(v.right), "store_paths", sp, n.targets[0].id)
            elif n.targets[0].id == "LOG_DIR":
                add("logs", "store_paths", sp, "LOG_DIR")
    return out


#  where each movable root lives when its variable is unset: under the data root (the drive points each there)
MOVABLE_DEFAULTS = {"PROJECTS_DIR": "projects", "SYNTHESIS_OUTPUT_DIR": "synthesis_outputs", "PROPOSALS_DIR":
                    "proposals", "LISTINGS_DIR": "marketplace", "ACH_MESSAGES_DIR": "agent_messages",
                    "ACH_REGISTRY_DIR": "agent_registry", "ACH_HANDOFFS_DIR": "handoffs",
                    "WORKSTATION_UEG_PATH": "meta/gaas_v5_ueg.json"}


def movable_roots(stores: dict | None = None) -> dict:
    """{VARIABLE: [file:function, ...]} for every root an environment variable can move."""
    stores = enumerate_stores() if stores is None else stores
    return {k.split(":", 1)[1]: v["sites"] for k, v in stores.items() if k.startswith("root:")}


# ── the process's own memory (one list: the register's and the isolation census's) ──────────────────────────────────
_EMPTY = {"deque", "defaultdict", "OrderedDict", "Counter"}


def _empty_container(v) -> bool:
    if isinstance(v, (ast.List, ast.Set)) and not v.elts or isinstance(v, ast.Dict) and not v.keys:
        return True
    if isinstance(v, ast.Call):
        nm = _name(v.func)
        return nm in _EMPTY or nm in ("set", "dict", "list") and not v.args and not v.keywords
    return False


def process_stores(root: pathlib.Path = PACKAGE) -> list:
    """Module-level state that outlives a request: ["<module file>:<name>", ...], sorted."""
    found = set()
    base = root.parent
    for f, tree in _modules(root):
        rel = f.relative_to(base).as_posix()
        holders = set()
        for n in tree.body:
            if isinstance(n, ast.ClassDef):
                for m in ast.walk(n):
                    tgts = m.targets if isinstance(m, ast.Assign) else [m.target] if isinstance(m, ast.AnnAssign) \
                        and m.value is not None else []
                    if tgts and _empty_container(m.value) and any(
                            isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self"
                            for t in tgts):
                        holders.add(n.name)
        for n in tree.body:
            tgt = n.targets[0] if isinstance(n, ast.Assign) and len(n.targets) == 1 else \
                n.target if isinstance(n, ast.AnnAssign) and n.value is not None else None
            if not isinstance(tgt, ast.Name):
                continue
            if _empty_container(n.value) or isinstance(n.value, ast.Call) and _name(n.value.func) in holders:
                found.add(f"{rel}:{tgt.id}")
    return sorted(found)


def _pm(person: bool, scope: str) -> dict:
    return {"holds_a_person": person, "scope": scope}


_COUNTS = "counts or flags only, no person's words"
_PLATFORM = "the platform's own state, read by every account by design"
#  every name process_stores finds, with whether a person's data can reach it and how it is scoped (W1716 item 1,
#  W1719 item 4): the guards hold this list equal to the walk, and a new module-level store holding a person's data
#  with no scope fails them
PROCESS_MEMORY = {
    #  G185 (FU-3514; review 1) - the door for a barrier reported with no account: each sender's own times, to bound it
    "agentic_core/api/accessibility.py:_from": _pm(True, "per account signed in, or per network of a person who is not, named only by a "
                                                         "digest under a key made at each start: the instants of its "
                                                         "reports in the last 24 hours, dropped as they pass it; never "
                                                         "written, never beside a report"),
    "agentic_core/accessibility_page.py:FINDINGS_SAID": _pm(False, "the open findings of the accessibility checks and "
                                                                   "the words the page has for each; no person's words"),
    #  W2703 (F07; FU-2209) - the partnership applications, each with its maker
    "agentic_core/api/partnerships.py:_APPLICATIONS": _pm(True, "per account (W2703, FU-2209): each partnership "
                                                               "application (the entity's name it was made for, its "
                                                               "tier) carries its maker's account id; the status read "
                                                               "answers another account's id as an unknown one, an "
                                                               "administrator reads all, and with sign-in off the one "
                                                               "person's"),
    #  G96 (FU-3042) - the pull gate's driver slot: a registered driver factory per kind (none in this tree)
    "agentic_core/adapters/pull.py:_DRIVERS": _pm(False, "the pull gate's registered driver factories, one per "
                                                         "kind (none registered in this tree; a test's stand-in "
                                                         "only); no person's data"),
    "agentic_core/ai/answer_figures.py:_LATELY": _pm(True, "G195 - per account: the figures marked as made up within the "
                                                           "hour, each a digest of the account's name, the figure and the "
                                                           "four words before it; no words kept, and no route serves it"),
    "agentic_core/migration/sources/remote.py:_PULLING": _pm(True, "G195 - per scope (the mandate): the source its representative is "
                                                                   "pulling now, by name, only while it is read; no "
                                                                   "route serves it"),
    "agentic_core/ai/ceo/autonomy_pipelines.py:autonomy_pipelines": _pm(False, "the platform's autonomy pipelines' "
                                                                              "introspection; no person's words"),
    "agentic_core/ai/ceo/memory_v01.py:meeting_log": _pm(True, "per owner and per scope (W1713: each entry carries "
                                                               "its owner and scope; capped per scope)"),
    "agentic_core/ai/gateway.py:_LIVE_TOKENS": _pm(False, "W2909 - the opaque tokens of the orchestrator runs the "
                                                          "gateway admitted, each held only while its run is; no "
                                                          "person's words"),
    #  FU-3771 (the Owner's ruling of 27 December 2026) - the ticks this process has read, so that each counts once
    "agentic_core/ai/persons_mark.py:_SEEN": _pm(True, "per account: the digest of each tick a person gave on one "
                                                       "request -> their username, the outside provider it was sent to "
                                                       "or why it stayed; no word of the request; the latest 20,000; "
                                                       "read back to the person who gave it and to nobody else"),
    "agentic_core/ai/gateway.py:gateway": _pm(False, "the gateway's configuration cache; no person's words"),
    #  W3302 (AP-03; merged round G13) - the listener's rate: per listed outside caller, its last minute's requests
    "agentic_core/interop/peer_auth.py:_RATE": _pm(False, "per listed outside caller (a server-made peer id), the "
                                                          "instants of its requests in the last minute; " + _COUNTS),
    #  G95 (P14.10) - the ports of the remote MCP listeners serving now (off by default, so none)
    "agentic_core/mcp/remote.py:LIVE": _pm(False, "the port numbers of the remote MCP listeners this process serves "
                                                  "now; no person's data"),
    #  W2917 (MCP-B04; merged round G34) - a person's proof at the terminal, spent by one grant or gone in five minutes
    "agentic_core/mcp/grants.py:_PROOFS": _pm(True, "per account (W2917): one single-use proof (a random token) -> that "
                                                    "account's id and the instant it was proved, spent by one grant "
                                                    "or dropped after five minutes; held in the terminal's process "
                                                    "only, never written"),
    "agentic_core/ai/improvement_engine.py:improvement_engine": _pm(False, _PLATFORM),
    #  G83 (FU-2231) - the former model aliases, empty since they are refused
    "agentic_core/ai/model_roles.py:ALIASES": _pm(False, "empty: the former model-setting aliases, refused (FU-2231)"),
    "agentic_core/ai/native/model_resource.py:_LAST_SIZES": _pm(False, "G161 - each local runtime's own list of its "
                                                                       "models' sizes, as last read; no person's data"),
    "agentic_core/ai/native/orchestrator.py:LOCAL_REQUEST_OPTIONS": _pm(False, "the local model's request options"),
    "agentic_core/ai/native/coverage.py:_FILE_DIGESTS": _pm(False, "G138 review 2 - the sha256 of an engine's model "
                                                         "file, keyed by its path, size and time; no person's data"),
    #  W2001 (P7.4) - the registers' last reading per file, keyed on what the file is (path, inode, size, mtime, ctime)
    "agentic_core/ai/use_register.py:_CACHE": _pm(False, "the permitted-use and provider-feature registers' last "
                                                          "reading; the platform's own files, no person's data"),
    #  W2110 (P8.9; merged round G59) - the typed recovery actions' declarations: the platform's own
    "agentic_core/ops/actions.py:TYPED": _pm(False, "the typed recovery actions' declarations (targets, checks, "
                                                    "rollbacks); the platform's own, no person's data"),
    #  W2111 (P8.10) - ATS's registry of action kinds and the circuits this process holds open: the platform's own
    "agentic_core/ops/approvals.py:ACTIONS": _pm(False, "ATS's registered action kinds (ids, tiers, rollbacks); the "
                                                        "platform's own, no person's data"),
    "agentic_core/ops/approvals.py:_KNOWN": _pm(False, "the paths of ATS's approvals record this process has seen "
                                                        "exist (W2111 review 2: a record missing after that refuses); "
                                                        "the platform's own, no person's data"),
    "agentic_core/ops/approvals.py:_OPEN": _pm(False, "the circuits of the retry-storm breaker open in this process "
                                                      "(an action id, a target id, instants and a count); " + _COUNTS),
    #  W2103 (P8.4) - the route groups' answers since the last observation: counts and durations, no path, no person
    "agentic_core/ops/observations.py:_WINDOW": _pm(False, "per route group, the answers since the last observation: "
                                                           "count, durations and refusal counts; " + _COUNTS),
    #  W2107 (merged round G06) - the incidents' intake queue: the events the real writers queued since the last drain
    "agentic_core/ops/intake.py:_QUEUE": _pm(False, "per event queued for the next drain: its source, a service id, a "
                                                    "failure class, a record's id or a route group and the request's id; "
                                                    "bounded (1000), " + _COUNTS),
    #  W2003 (P7.3) - the price table's last reading, and the ledgers this process has recovered: no person's data
    "agentic_core/ai/spend_ledger.py:_PRICE_CACHE": _pm(False, "the provider price table's last reading, keyed on what "
                                                               "the file is; the platform's own file, no person's data"),
    "agentic_core/ai/spend_ledger.py:_RECOVERED": _pm(False, "which ledger paths this process has recovered since it "
                                                             "started; paths only, no person's data"),
    #  W2204 (P9.4) - the open channel streams: each holds its account and a queue of messages not yet sent to it
    "agentic_core/api/comms.py:_STREAMS": _pm(True, "per account: each open channel stream holds its account, its "
                                                     "entity and the messages stored but not yet sent to it (W2204), "
                                                     "lost at a restart; never written"),
    #  W2204 review 2 - the frames each open stream's connection took, by channel and account, until their readers'
    #  own "delivered up to" is written (one write per channel at a time); and which channels are being written now
    "agentic_core/api/comms.py:_TAKEN": _pm(True, "per account, within an entity and a channel: the sequence numbers "
                                                   "of the frames that account's open stream took, until its own 'delivered "
                                                   "up to' is written (W2204), lost at a restart; never "
                                                   "a message's words"),
    "agentic_core/api/comms.py:_WRITING": _pm(False, "the entity and channel ids whose readers' markers are being "
                                                     "written now (W2204); no person's words or ids"),
    #  W2213 (merged round G17; P9.8, seam 22) - the live core's rooms: who has joined (by account id, shown only as
    #  opaque peer ids), the signals queued for each peer, and the connectivity counts; and its empty ICE server list
    "agentic_core/live/rooms.py:_ROOMS": _pm(True, "per account, within a room (a meeting's key): the account ids "
                                                    "of the people in it, each peer's queued signals (session "
                                                    "descriptions and host candidates, no media and no words) and the "
                                                    "connectivity counts (W2213), lost at a restart; never written; "
                                                    "the erasure's hook row \"org_g17\" takes a person out of every "
                                                    "open room"),
    #  merged round G52 (W1916, W1917; FU-2718) - the room's own parts, each ending with its room; an erasure takes the
    #  person's own part of each out (rooms.forget's on_forget hooks)
    "agentic_core/live/rooms.py:_ON_CLOSE": _pm(False, "the room parts' close hooks (functions); no person's data"),
    "agentic_core/live/rooms.py:_ON_LEAVE": _pm(False, "the room parts' leave hooks (functions); no person's data"),
    "agentic_core/live/rooms.py:_ON_FORGET": _pm(False, "the room parts' erasure hooks (functions); no person's data"),
    "agentic_core/live/screen.py:_SHARING": _pm(True, "per account, within a room (a scope): the opaque peer id of the one person sharing a screen "
                                                      "now (W1917); no pixels ever reach the process; ends with the "
                                                      "share, the sharer's leaving or the room"),
    "agentic_core/live/whiteboard.py:_BOARDS": _pm(True, "per account, within a room (a scope): the whiteboard's strokes and one-line notes and "
                                                         "the shared materials' references, each with the opaque peer "
                                                         "id of who made it (W1917); ends with the room; the erasure "
                                                         "takes the person's own items out"),
    "agentic_core/live/captions.py:_LINES": _pm(True, "per account, within a room (a scope): the last chat lines and captions typed by people, "
                                                      "each with the opaque peer id of who typed it (W1916, W1917); "
                                                      "ends with the room; the erasure takes the person's own lines "
                                                      "out"),
    "agentic_core/live/breakout.py:_SPLITS": _pm(True, "per account, within a room (a scope): the breakouts' groups as opaque peer ids and the "
                                                       "room's scope (W1917); ends with the split or the room"),
    "agentic_core/live/rooms.py:ICE_SERVERS": _pm(False, "always empty: no STUN or TURN server is given to a browser "
                                                         "(W2213, MQ15); no person's data"),
    #  W3313 (merged round G21; P17.14) - the AG-UI runs this process is producing: run id -> its task, owner folder
    #  (a digest, never an account id) and reader count; what a run streams is kept in its owner's log on disk only
    "agentic_core/interop/agui/adapter.py:_LIVE": _pm(False, "per owner (W3313): each live run's id, its producing "
                                                             "task, its owner's log folder (a digest of the account "
                                                             "id) and how many readers it has; " + _COUNTS),
    #  G86 (FU-2999) - a coding agent's turns a person delegated and no job has run yet: repository text, dropped when the
    #  job runs or its delegation expires (an hour at most from ask(); at most 50 held)
    "agentic_core/interop/acp_client/cascade.py:_PENDING": _pm(
        True, "per scope (a scope: one person's single-use delegation, G86; no route reads it): one admitted turn's "
              "prompt to a coding agent (repository text), its commission and delegation ids; ends when its job runs or "
              "its delegation expires"),
    #  G149 (FU-3067) - the turns asked on the commission trace and not started yet: at most 50, an hour each
    "agentic_core/interop/acp_client/cascade.py:_ASKED": _pm(
        True, "per scope (a scope: one platform commission, shown to an administrator only, G149): one asked turn's prompt "
              "to a coding agent (repository text) and its approval's id; ends when it is started or its hour is past"),
    "agentic_core/interop/acp_client/cascade.py:_OPENERS": _pm(False, _PLATFORM),
    #  G149 (FU-3074) - how many lines each of the ledger's two append-only records last had, and the last one's hash
    "agentic_core/interop/witness.py:_SEEN": _pm(False, _COUNTS),
    "agentic_core/api/agent_hub.py:_SSE_CLIENTS": _pm(False, "open stream connections per account (W1703); "
                                                             "no record"),
    "agentic_core/api/agent_hub.py:_HANDOFFS_INDEX": _pm(False, "per file: its owner stamp and channel (W1703); "
                                                                "no words"),
    "agentic_core/api/agent_hub.py:_MESSAGES_INDEX": _pm(False, "per file: its owner stamp and channel (W1703); "
                                                                "no words"),
    #  W2005 (P7.6) - the protected-path register's last reading, keyed on what the file is (path, inode, size, mtime, ctime)
    "agentic_core/api/change_control.py:_PROTECTED_CACHE": _pm(False, "the protected-path register's last reading; "
                                                                       "the platform's own file, no person's data"),
    "agentic_core/api/data_complaints.py:_AWAY": _pm(False, "how many times the complaints page turned somebody away since "
        "this server started, and when last: a number and a time, never who or what was typed"),
    #  G83 (FU-2994) - the plan register's read, kept per the digest of the plan files, and the reads running now
    "agentic_core/api/living_plan.py:_READ_CACHE": _pm(False, "the follow-up register's read and the plan's counts, "
                                                              "the platform's own files; no person's data"),
    "agentic_core/api/living_plan.py:_READ_LOCKS": _pm(False, "the computation running per plan-file digest, while it runs; "
                                                              "no person's data"),
    #  G136b (FU-3131) - the register's scores kept for one read, by the weights, the tracked files and a row's scored
    #  fields; and the weights' fingerprints (the platform's own plan files: no person's data)
    "agentic_core/plan_priority.py:_SCORE_MEMO": _pm(False, "the register's row scores, the platform's own files; no "
                                                            "person's data"),
    "agentic_core/plan_priority.py:_CFG_FP": _pm(False, "the priority weights' fingerprints; no person's data"),
    "agentic_core/api/native_ai.py:_BLOCKS_COUNTED": _pm(False, _COUNTS),
    "agentic_core/api/native_ai.py:_LEVEL_STATED": _pm(False, _COUNTS),
    "agentic_core/api/native_ai.py:_RIGOR_BY_ACCOUNT": _pm(False, "per account: a rigour setting, no words"),
    "agentic_core/api/sole_trader_pages.py:FIGURES": _pm(False, "published figures read once; no person"),
    "agentic_core/api/swarm.py:_CENSUS_READ": _pm(False, "the capability census's ids, read again when its file changes; no person"),
    "agentic_core/api/ueg.py:_STAMPED": _pm(False, "per account: where its stamped lines begin; no words"),
    "agentic_core/api/v250/treaties.py:DRAFTS": _pm(True, "per owner: a treaty draft's text, read and signed only by "
                                                          "its maker or an administrator (W1974); emptied by a "
                                                          "restart; the erasure removes a person's drafts"),
    "agentic_core/api/v310/governance.py:PROPOSALS": _pm(False, "nothing appends to it: no route proposes, so it stays "
                                                                "empty (W408)"),
    #  G58 (FU-2582) - what each writer of an entity record read, for the three-way merge under the entity's lock
    "agentic_core/api/vsb.py:_READ_AS": _pm(True, "per owner (per writer): the copy of an entity record a request "
                                                  "read through _load_vsb, kept beside that record object only for its "
                                                  "own write's "
                                                  "merge (FU-2582); answered by no route; the last 512, then dropped"),
    "agentic_core/app_mvp.py:_ws": _pm(False, "open sockets and their held sign-in claims (W1712); no record"),
    "agentic_core/auth/child_accounts.py:SEAMS": _pm(False, "the child mode's named seams, fixed at import"),
    "agentic_core/auth/child_accounts.py:SEAM_STATUS": _pm(False, "each filled seam's status reader, fixed at import (W1953, G53)"),
    "agentic_core/auth/core.py:_ATTEMPTS": _pm(True, "per name: sign-in attempt times (the rate limit); a name, no "
                                                     "words; emptied by a restart"),
    "agentic_core/auth/sign_in_days.py:_SAID": _pm(False, _COUNTS),
    "agentic_core/avatars/api.py:_sessions": _pm(True, "per account: an avatar session's turns, read only by its "
                                                       "owner (W1075); emptied by a restart"),
    "agentic_core/biomimicry/geospheric/drad.py:drad_instance": _pm(False, _PLATFORM),
    #  W3100 review 2 - the event loops with a spool sweep pending (at most one each, gone when it runs): no request's data
    "agentic_core/body_cap.py:_sweep_pending": _pm(False, "the event loops with one garbage collection pending after a "
                                                          "cut upload (W3100); loop objects only, no person's data"),
    "agentic_core/config.py:_STORE_HANDOFF": _pm(False, "per store lock path contended in the last 0.25 s: until when "
                                                       "this process lets a waiting process take the lock first, and "
                                                       "the random token it held; spent entries are dropped at each "
                                                       "hand-over; no person's data"),
    "agentic_core/config.py:_STORE_THREAD_LOCKS": _pm(False, "one lock per store path, with the OS lock this process "
                                                            "holds on it (fd, depth, random token); no person's data"),
    "agentic_core/economy/governance.py:_LEDGER_UNAVAILABLE_SAID": _pm(False, _COUNTS),
    "agentic_core/economy/living_vsbs.py:_FINISHED_VISITS": _pm(False, "per entity: visit markers"),
    "agentic_core/economy/living_vsbs.py:_LEDGER_READS": _pm(False, _COUNTS),
    "agentic_core/economy/price_catalogue.py:_cache": _pm(False, "the price catalogue as last read (W1781), keyed by its path, size and time; the platform's terms, no person"),
    "agentic_core/economy/transfers.py:_RECONCILE_FAILURES_LOGGED": _pm(False, _COUNTS),
    "agentic_core/evolution/economic_pipeline.py:economic_engine": _pm(False, _PLATFORM),
    "agentic_core/governance/industry_adaptive.py:span_of_control": _pm(False, _PLATFORM),
    "agentic_core/horizon/membrane.py:_counts": _pm(False, _COUNTS),
    "agentic_core/horizon/membrane.py:_errors": _pm(False, _COUNTS),
    "agentic_core/layers/l11_civilisation/civilisation.py:mycelial_stack": _pm(False, _PLATFORM),
    "agentic_core/layers/ueg.py:ueg": _pm(False, "the layer's own events; no person's words"),
    "agentic_core/molecular/work_budget.py:_CONSUMERS": _pm(False, "per owner: work-budget consumers, no words"),
    "agentic_core/network/interstellar.py:interstellar_link": _pm(False, _PLATFORM),
    "agentic_core/network/planetary.py:global_event_bus": _pm(False, _PLATFORM),
    "agentic_core/orchestration/dispatcher.py:orchestrator_dispatcher": _pm(False, _PLATFORM),
    #  W2006 (P7.7) - and its job switches, its last job step, the worker tasks running a job, and the last stop made
    #  through its route: an administrator's account id and the time (never a name), read by administrators only
    "agentic_core/organism/heartbeat.py:heartbeat": _pm(False, "the heartbeat's last step failures, its job switches "
                                                               "and last job step, and the last stop made through its "
                                                               "route (an administrator's account id and the time, no "
                                                               "name; read by administrators only); no person's words"),
    "agentic_core/organism/immune.py:immune": _pm(False, "error events' times and kinds; no person's words"),
    "agentic_core/organism/nervous.py:nervous": _pm(False, "the platform's signals and totals"),
    "agentic_core/organism/self_healing.py:self_healer": _pm(False, "circuit states and healing events"),
    "agentic_core/religious_domain/api.py:_ASKING": _pm(False, "the addresses of published texts being fetched now"),
    "agentic_core/religious_domain/api.py:_NO_TEXT_SINCE": _pm(False, "the addresses of published texts not given, and when"),
    "agentic_core/religious_domain/api.py:_SURAH_NAMES_CACHE": _pm(False, "a published catalogue's names"),
    "agentic_core/religious_domain/subject_screen.py:_SINGLE_TERMS_1720R2": _pm(False, "a screen's fixed terms"),
    "agentic_core/request_guard.py:_SAID_OFF": _pm(False, _COUNTS),
    "agentic_core/request_guard.py:_STATE_CACHE": _pm(False, "the release switches' state"),
    "agentic_core/simulation/engine.py:simulation_engine": _pm(False, _PLATFORM),
    "agentic_core/synthesis/api.py:synthesis_manager": _pm(True, "per owner: each synthesis row carries its owner_id "
                                                                 "and is listed to its owner only (W887); emptied by a "
                                                                 "restart"),
    #  W3400 (G01; P6.21) - the Owner's local preview's outbound block: what it refused (a host or port, never a person's
    #  words), and the ports of the loopback proxies it refuses; this process only, for as long as it runs
    "agentic_core/preview/guard.py:TRIED": _pm(False, "the outbound attempts preview refused: hosts and ports only"),
    "agentic_core/preview/guard.py:_PROXY_PORTS": _pm(False, "the ports of this machine's proxies, read at preview on"),
    "agentic_core/site_hosts.py:_CACHE": _pm(False, "the site's host names"),
    "agentic_core/site_hosts.py:_SAID": _pm(False, _COUNTS),
    #  W2304 (merged round SC03) - the scholarly gate's per-provider token buckets and circuit breakers: figures only
    "agentic_core/science/egress.py:_BUCKETS": _pm(False, "per scholarly provider (W2304): the token bucket's tokens "
                                                         "and next time, counts only, no person's words"),
    "agentic_core/science/egress.py:_CIRCUITS": _pm(False, "per scholarly provider (W2304): its circuit breaker's "
                                                          "failure counts and state, no person's words"),
    #  W2318 (merged round G15) - the tree's code revision, read once per process for every run's manifest
    "agentic_core/science/runs.py:_CODE_REVISION": _pm(False, "the tree's own code revision (git describe), read once "
                                                              "per process; no person's words"),
    #  G15 review 1 - the one temporary folder (a link to agentic_core/) the runs' contained children import from
    "agentic_core/science/runs.py:_LIB": _pm(False, "the path of this process's temporary folder holding a link to the "
                                                    "package's code for the runs' children; no person's words"),
}


# ── the canary read ────────────────────────────────────────────────────────────────────────────────────────────────
def _json_paths(doc, canary, at="$"):
    if isinstance(doc, dict):
        for k, v in doc.items():
            if canary in str(k):
                yield f"{at}[key]"
            #  a key that is an id or a name (not a field's name) is read as "*", so a field is named alike every run
            yield from _json_paths(v, canary, f"{at}.{k if _FIELD.fullmatch(str(k)) else '*'}")
    elif isinstance(doc, list):
        for v in doc:
            yield from _json_paths(v, canary, f"{at}[*]")
    elif isinstance(doc, str) and canary in doc:
        yield at


_FIELD = __import__("re").compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _where(path: pathlib.Path, raw: bytes, canary: str) -> list:
    if raw[:16] == b"SQLite format 3\x00":
        return ["sqlite pages"]
    text = raw.decode("utf-8", errors="replace")
    try:
        found = sorted(set(_json_paths(json.loads(text), canary)))
        return found or ["bytes"]
    except ValueError:
        pass
    found = set()
    for line in text.splitlines():
        if canary in line:
            try:
                doc = json.loads(line)
            except ValueError:
                return ["bytes"]
            found.update(_json_paths(doc, canary, "$line"))
    return sorted(found) or ["bytes"]


def canary_reach(roots, canary: str, cap: int = 64 * 1024 * 1024) -> dict:
    """{"<file under its root>": [where the canary is]}, for every file under the roots given (a path, or a list of
    paths) whose bytes hold the canary: binary files read as bytes too (a SQLite file's free pages included). A file
    larger than the cap is read up to the cap and said so. Keys are relative to the first root that holds the file."""
    roots = [pathlib.Path(roots)] if isinstance(roots, (str, os.PathLike)) else [pathlib.Path(r) for r in roots]
    needle = canary.encode("utf-8")
    out = {}
    for r in roots:
        if r.is_file():
            files, base = [r], r.parent
        else:
            files, base = sorted(p for p in r.rglob("*") if p.is_file()), r
        for p in files:
            key = p.relative_to(base).as_posix()
            if key in out:
                continue
            try:
                with open(p, "rb") as fh:
                    raw = fh.read(cap + 1)
            except OSError:
                continue
            if needle in raw:
                out[key] = _where(p, raw[:cap], canary) + (["read up to the cap"] if len(raw) > cap else [])
    return out


# ── the register ───────────────────────────────────────────────────────────────────────────────────────────────────
def load_register(path: pathlib.Path = REGISTER_FILE) -> dict:
    """The register, read whole (an unreadable register is never taken as empty)."""
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def entry_for(relpath: str, register: dict | None = None):
    """The register's entries whose `lives` patterns match a file under the data root ([] when none does). G44a: a
    computed store's {vsb_id}, {channel_id} or {account_id} is read as any one name (it was matched letter for letter, so
    no file of the organisation's stores was ever named, and every snapshot and every bundle left them out). FU-3821: so is
    a <32 hex>, for the same reason."""
    import fnmatch
    import re
    register = load_register() if register is None else register
    return [e["store"] for e in register["stores"]
            if any(fnmatch.fnmatchcase(relpath, re.sub(r"\{[a-z_]+\}|<[^>]+>", "*", pat)) for pat in e.get("lives") or ())]


# ── the erasure ────────────────────────────────────────────────────────────────────────────────────────────────────
class Refused(Exception):
    """A store that could not be read whole, or an account the erasure does not take: nothing more is changed."""


def _root() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path())


def _strict(path, missing, expect=None):
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        return read_json_strict(path, missing, expect)
    except StoreUnavailable as exc:
        #  review 1: an OS error's text carries the file's path, and a workspace file is named for the account, so
        #  the report would hold the name (cut at 80 characters, perhaps a part of it): only the error's kind is said
        problem = exc.problem
        if "/" in problem or "\\" in problem or "'" in problem:
            problem = problem.split(":", 1)[0]
        raise Refused(f"it could not be read whole ({problem})") from None


def _filter_list(path, keep, expect=list):
    """Rows a store holds of the person taken out, under the store's own lock, from a strict read. Returns the count."""
    from agentic_core.config import atomic_write_json, store_lock
    path = pathlib.Path(path)
    if not path.exists():
        return 0
    with store_lock(path):
        rows = _strict(path, [], expect)
        kept = [r for r in rows if keep(r)]
        if len(kept) != len(rows):
            atomic_write_json(path, kept)
        return len(rows) - len(kept)


def _owned(field):
    return lambda name: (lambda r: not (isinstance(r, dict) and r.get(field) == name))


BY_ID = "the account's id (owner_account_id: the record's binding, or the migration's rule for one not yet bound)"


def _theirs(name, acct, field="owner_id", path=None):
    """W2707 - whether a record of a store a person owns is theirs, BY THEIR ACCOUNT'S ID (auth/owner_ids.py): the id
    the record is bound to, or for a record not yet bound the migration's rule (the account that held its owner's name
    when it was made) - never the name alone, so a later holder's record under the same name is not this person's, and
    this person's is reached whatever name it shows. A call that hands no account is read by the id the users store
    (or the names' history) holds for the name; with neither, by the name as before."""
    from agentic_core.auth import owner_ids as _oi2707
    uid = _oi2707.person_id(name, acct)
    if not uid:
        return lambda r: isinstance(r, dict) and r.get(field) == name
    return lambda r: isinstance(r, dict) and _oi2707.owned_by(r, field, path) == uid


def _erase_workspace(name, acct):
    from agentic_core.api import user_workspace as uw
    from agentic_core.config import store_lock
    try:
        p = pathlib.Path(uw._path_for(name))          # review 2 of W2707 - the account's own file, never an earlier one's
    except Exception:                               # noqa: BLE001 - its 503: the stores not read whole
        raise Refused("whose workspace file it is could not be decided (the users store or the names' history could "
                      "not be read whole)") from None
    if not p.exists():
        return 0
    #  M12 review 2 - under the workspace's own lock, as its writers take it (PUT, DELETE, the profile): a save that
    #  had read the file before the erasure would otherwise write it back after the unlink
    with store_lock(p):
        if not p.exists():
            return 0
        doc = _strict(p, {}, dict)
        if doc.get("owner_id") != name:               # a stem two names share: never the other person's file
            return 0
        p.unlink()
    return 1


def _erase_projects(name, acct):
    from agentic_core.projects import api as pa
    from agentic_core.config import store_lock
    n = 0
    with store_lock(pa._STORE):                                # FU-3826 - a run that is writing one waits
        for p in sorted(pathlib.Path(pa._STORE).glob("*.json")):
            doc = _strict(p, {}, dict)
            if _theirs(name, acct, "owner_id", p)(doc):        # W2707 - by the account id
                p.unlink()
                n += 1
    return n


def _erase_owned_files(where):
    """G186 step 4 (FU-3824) - a one-file-a-record store's records the person owns, by their account's id. One that names the
    business it founded (established_vsb) is that business's founding record and is kept with it (decision 19)."""
    def run(name, acct):
        from agentic_core.auth import owner_ids as oi
        from agentic_core.config import store_lock
        n = 0
        root = oi._store_path(next(s[2] for s in oi.STORES if s[0] == where))
        if root is None or not root.is_dir():
            return 0
        with store_lock(root):                                 # FU-3826 - the lock its writer takes: one writing waits
            for p in sorted(root.glob("*.json")):
                doc = _strict(p, {}, dict)
                if _theirs(name, acct, "owner_id", p)(doc) and not doc.get("established_vsb"):
                    p.unlink()
                    n += 1
        return n
    return run


def _erase_documents(name, acct):
    """G186 step 4 (FU-3824) - the text of each document the platform wrote for the person, and of one composed for somebody
    else from a file this person sent; the records that say whose they are go after them (made_files)."""
    from agentic_core import made_files
    from agentic_core.auth import owner_ids as oi
    from agentic_core.synthesis.api import synthesis_manager
    try:
        n = made_files.erase_texts(lambda r, p: _theirs(name, acct, "owner_id", p)(r), oi.person_id(name, acct))
    except made_files.Unread as exc:
        raise Refused(str(exc)) from None
    mine = _theirs(name, acct)
    synthesis_manager.history[:] = [r for r in synthesis_manager.history if not mine(r)]
    return n


def _erase_uploads(name, acct):
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.ingestion import api as ia
    m = ia.ingestion_manager
    path = pathlib.Path(m.registry_path)
    if not path.exists():
        return 0
    mine = _theirs(name, acct, "owner_id", path)                  # W2707 - by the account id
    with store_lock(path):
        rows = _strict(path, [], list)
        gone = [r for r in rows if mine(r)]
        if not gone:
            return 0
        kept = [r for r in rows if r not in gone]
        for r in gone:
            if r.get("file_id") and r.get("stored_name"):           # W3100 - stored as <uuid><ext>
                f = ia.stored_path(r)
                if f is not None and f.exists():
                    f.unlink()
            for f in pathlib.Path(m.upload_dir).glob(f"{r.get('file_id')}_*"):
                if r.get("file_id") and f.name.startswith(f"{r['file_id']}_"):
                    f.unlink()
        atomic_write_json(path, kept)
        m.registry = [r for r in m.registry if not mine(r)]
        return len(gone)


def _erase_memory(name, acct):
    from agentic_core.store_paths import MEMORY_FILE
    return _filter_list(MEMORY_FILE, lambda r: not (isinstance(r, dict) and isinstance(r.get("metadata"), dict)
                                                    and r["metadata"].get("owner_id") == name))


def _erase_interactions(name, acct):
    """DELETE by owner_id under PRAGMA secure_delete=ON, then VACUUM: a plain DELETE leaves the bytes in free pages."""
    from agentic_core.ai.logger import erase_owner
    return erase_owner(name)


def _erase_sign_in_days(name, acct):
    from agentic_core.auth import sign_in_days as sd
    from agentic_core.config import atomic_write_json, store_lock
    path, uid = pathlib.Path(sd._path()), (acct or {}).get("user_id")
    if not uid or not path.exists():
        return 0
    with store_lock(path):
        days = _strict(path, {}, dict)
        if uid not in days:
            return 0
        del days[uid]
        atomic_write_json(path, days)
        return 1


def _erase_work_budget(name, acct):
    from agentic_core.config import atomic_write_json, data_path, store_lock
    path = pathlib.Path(data_path("work_budget.json"))
    if not path.exists():
        return 0
    with store_lock(path):
        doc = _strict(path, {}, dict)
        owners = doc.get("owners") if isinstance(doc.get("owners"), dict) else {}
        if name not in owners:
            return 0
        del owners[name]
        atomic_write_json(path, doc)
        return 1


def _erase_care_holds(name, acct):
    from agentic_core.care import hold
    from agentic_core.auth import owner_ids as _oi2707           # W2707 - by the account id
    n = hold.erase_owner(name, _oi2707.person_id(name, acct))
    return n + _denamed_holds_reviewer(name, acct)            # W3102 review 2 - the reviewer named on another's hold


#  W3102 review 2 (FU-2423) - THE NAMES W3102 KEEPS BESIDE AN ACCOUNT ID, DE-NAMED. W3102 stamped the person's account
#  id beside their name on an allocation and its request (requested_by), a change (submitted_by), a GMP record (owner_id),
#  a clinical and a scholars' roster entry (account_id) and on another person's hold that names them as its reviewer
#  (reviewer_account_id), and no eraser reached them. A record kept by rule (a past ledger record is never repriced or
#  removed; a change is the record of what was decided; a GMP record the entity's quality record; a hold its requester's
#  own) is KEPT: the person's name in that field becomes ERASED and the id beside it is taken out, as the admin actions
#  history and the price-terms choices do. Their place on the clinical roster is taken out (it opens nothing to anyone
#  once the account is gone); the scholars' roster is kept by rule (W1974: a scholar is retired by the administrator's
#  command), so only the id is taken out of their entry. Whose a field is: the id it carries, or for one written before
#  W3102 the migration's rule over the name and the time the record states (owner_ids.STATED_ONLY: one that states no
#  time is no one's), never the name alone. Each store is read whole under its own lock; one that cannot be read stops
#  the erasure here, said; nothing is deleted from a kept record.
ERASED = "an erased account"


def _whose(name, acct):
    """W3102 review 2 - (the person's account id or None, a test: whether a name kept with or without an id is theirs)."""
    from agentic_core.auth import owner_ids as _oi
    uid = _oi.person_id(name, acct)

    def theirs(who, entry, id_key, made_at):
        if not isinstance(who, str) or not who:
            return False
        if not uid:
            return who == name
        view = {"owner_id": who, "made_at": made_at}
        if isinstance(entry, dict) and id_key in entry:
            view[_oi.ENTITY_ACCOUNT] = entry.get(id_key)
        return _oi.owned_by(view, "owner_id", _oi.STATED_ONLY) == uid
    return uid, theirs


def _denamed(doc, theirs, fields, skip=()) -> int:
    """Every mapping in DOC whose name field (FIELDS) is the person's: the name becomes ERASED and the binding beside it
    is taken out. The values under SKIP (a change's decided body) are never walked: a digest binds them."""
    from agentic_core.auth import owner_ids as _oi
    n = 0
    if isinstance(doc, dict):
        f = next((f for f in fields if f in doc), None)       # the field its binding is for: the first it carries
        if f and theirs(doc.get(f), doc, _oi.ENTITY_ACCOUNT, _oi.made_at_any(doc, _oi.STATED_ONLY)):
            doc[f] = ERASED
            for k in _oi.KEYS:
                doc.pop(k, None)
            n += 1
        for k, v in doc.items():
            if k not in skip:
                n += _denamed(v, theirs, fields, skip)
    elif isinstance(doc, list):
        for v in doc:
            n += _denamed(v, theirs, fields, skip)
    return n


def _denamed_file(path, theirs, fields, expect=None, skip=()) -> int:
    from agentic_core.config import atomic_write_json, store_lock
    path = pathlib.Path(path)
    if not path.exists():
        return 0
    with store_lock(path):
        doc = _strict(path, None, expect)
        n = _denamed(doc, theirs, fields, skip)
        if n:
            atomic_write_json(path, doc)
        return n


def _denamed_holds_reviewer(name, acct):
    """The person named as the reviewer of another's hold: the hold is kept (its requester's), the reviewer (and who
    reviewed it, when that was them) becomes ERASED and the reviewer's id is taken out. A hold still held for them then
    waits for no one: its requester asks again, naming another reviewer."""
    from agentic_core.care import hold
    from agentic_core.config import atomic_write_json, store_lock
    _uid, theirs = _whose(name, acct)
    p = pathlib.Path(hold._holds_path())
    if not p.exists():
        return 0
    with store_lock(p):
        rows = _strict(p, [], list)
        n = 0
        for r in rows:
            if isinstance(r, dict) and theirs(r.get("reviewer"), r, hold.REVIEWER_ID, r.get("made_at")):
                was = r.get("reviewer")
                r["reviewer"] = ERASED
                r.pop(hold.REVIEWER_ID, None)
                if r.get("reviewed_by") in (was, name):
                    r["reviewed_by"] = ERASED
                n += 1
        if n:
            atomic_write_json(p, rows)
        return n


def _erase_care_roster(name, acct):
    """The person's place on the roster of clinical reviewers (care/reviewers.json) taken out, by the entry's account
    id (one engaged before W3102 by the migration's rule over its added_at)."""
    from agentic_core.care import hold
    from agentic_core.config import atomic_write_json, store_lock
    _uid, theirs = _whose(name, acct)
    p = pathlib.Path(hold._roster_path())
    if not p.exists():
        return 0
    with store_lock(p):
        r = _strict(p, {}, dict)
        gone = [k for k, e in r.items() if isinstance(e, dict) and theirs(k, e, "account_id", e.get("added_at"))]
        for k in gone:
            del r[k]
        if gone:
            atomic_write_json(p, r)
        return len(gone)


def _erase_scholar_roster_id(name, acct):
    """The scholars' roster is kept by rule (W1974): the account id W3102 stamped on the person's entry is taken out."""
    from agentic_core.api import scholar_review
    from agentic_core.config import atomic_write_json, store_lock
    _uid, theirs = _whose(name, acct)
    p = pathlib.Path(scholar_review._roster_path())
    if not p.exists():
        return 0
    with store_lock(p):
        r = _strict(p, {}, dict)
        n = 0
        for k, e in r.items():
            if isinstance(e, dict) and "account_id" in e and theirs(k, e, "account_id", e.get("added_at")):
                e.pop("account_id", None)
                n += 1
        if n:
            atomic_write_json(p, r)
        return n


def _erase_fund_asker(name, acct):
    """The capital fund (capital_fund.json): every allocation and request the person asked for is kept (a past ledger
    record is never repriced or removed); requested_by becomes ERASED and the id beside it is taken out."""
    from agentic_core.api import capital_fund
    return _denamed_file(capital_fund._FUND_STORE, _whose(name, acct)[1], ("requested_by",), dict)


def _erase_change_submitter(name, acct):
    """Change control (change_control/*.json): every change the person submitted, and every fund request a change
    carries for them, is kept (the record of what was decided); submitted_by and requested_by become ERASED and the
    ids beside them are taken out. Each record under its own lock (the lock its deciders take)."""
    from agentic_core.api import change_control
    theirs = _whose(name, acct)[1]
    folder = pathlib.Path(change_control._CCA_STORE)
    skip = change_control.BODY_FIELDS1763 + change_control.LOOP_BODY_FIELDS2005
    return sum(_denamed_file(p, theirs, ("submitted_by", "requested_by"), None, skip)
               for p in sorted(folder.glob("*.json"))) if folder.exists() else 0


def _erase_gmp_maker(name, acct):
    """The GMP records (science/gmp_records.json): every record the person made is kept (the entity's quality record);
    its maker (owner_id) becomes ERASED, the id beside it is taken out, and the record is kept under that label instead
    of the person's name (the key a maker's record is kept under: gmp_signoff.record_key). The QA roster is kept whole
    as before (SC02)."""
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.science import gmp_signoff as gs
    _uid, theirs = _whose(name, acct)
    p = pathlib.Path(gs._p("records"))
    if not p.exists():
        return 0
    with store_lock(p):
        recs = _strict(p, {}, dict)
        n = 0
        for key in list(recs):
            r = recs[key]
            if not (isinstance(r, dict) and r.get("owner_id")
                    and theirs(r.get("owner_id"), r, _oi.ENTITY_ACCOUNT, r.get("submitted_at"))):
                continue
            rid, label, k = str(r.get("record_id") or key), ERASED, 1
            while gs.record_key(rid, label) in recs:
                k += 1
                label = f"{ERASED} ({k})"
            del recs[key]
            r["owner_id"] = label
            for b in _oi.KEYS:
                r.pop(b, None)
            recs[gs.record_key(rid, label)] = r
            n += 1
        if n:
            atomic_write_json(p, recs)
        return n


def _erase_wellbeing(name, acct):
    """W1802 (M18) - a person's record of their week: their entries, and every share to them, taken out."""
    from agentic_core.api import wellbeing
    return wellbeing.erase_person(name)


def _erase_ops_alerts(name, acct):
    """W2104 (merged round A03) - ATS's alerts (ops_alerts.json): the person's account id taken out of every
    acknowledgement and suppression ("an erased account"). A store that cannot be read whole stops the erasure, said."""
    from agentic_core.ops import alerts
    try:
        return alerts.erase((acct or {}).get("user_id"))
    except alerts.Refused as exc:
        raise Refused(exc.detail) from None


def _erase_notices(name, acct):
    """W2205 (merged round R04) - a person's notices and notice settings (notifications/{account_id}.json): the file
    emptied. A file that cannot be read whole stops the erasure here, said."""
    from agentic_core.config import StoreUnavailable
    from agentic_core import notifications
    try:
        return notifications.erase((acct or {}).get("user_id"))
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_meetings(name, acct):
    """W2205 (merged round R04; the brief W2207) - an entity's meetings (org/{vsb_id}/meetings.json): the person's
    account id taken out of every meeting and the notes they typed blanked."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import meetings
    try:
        return meetings.erase((acct or {}).get("user_id"))
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_channels(name, acct):
    """W2204 (merged round R03) - an entity's channels (org/{vsb_id}/channels.json): the person's account id taken out of
    every channel's members, posters and maker, by that exact id. Each store is read whole first; one that cannot be
    read stops the erasure here, said."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import comms
    try:
        return comms.erase_channels((acct or {}).get("user_id"))
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_messages(name, acct):
    """W2204 (merged round R03) - a person's messages (org/{vsb_id}/messages/{channel_id}.json): every body and version
    they wrote is blanked and their account id and label taken out, leaving "removed: erased" where each stood so the
    thread keeps its shape; their acknowledgements and their own markers are taken out."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import comms
    try:
        return comms.erase_messages((acct or {}).get("user_id"))
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_circle(name, acct):
    """W1778 (merged round M33) - the teaching circle's records of the person, and their shared recordings' bytes."""
    from agentic_core.religious_domain import circle
    return circle.erase_person(name)


def _erase_plan_imports(name, acct):
    """W1908 (review 2) - the person's imported portion plan (qep_plan_imports), by their learner key and owner_id."""
    from agentic_core.religious_domain.memorisation_extras import plans
    return plans.erase_person(name)


def _erase_memory_palace(name, acct):
    """W1918 - the person's memory palace (immersive/palaces.json), by their learner key and owner_id."""
    from agentic_core.religious_domain.immersive import palace
    try:
        return palace.erase_person(name)
    except palace.Unreadable as exc:            # review 1 (W1918) - stopped and said, never a silent 0
        raise Refused(str(exc)) from None


def _erase_lesson_author(name, acct):
    """W1905 - the person's naming as a lesson author (qep_lesson_authors.json): 1 when it was removed."""
    from agentic_core.religious_domain.authored_lessons import store
    return 1 if store.unname_author(name) else 0


def _erase_authored_lessons(name, acct):
    """W1905 - the person's lessons as an author (qep_authored_lessons): every version no scholar approved removed,
    an approved one kept with its author shown as a former author."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.religious_domain.authored_lessons import store
    try:
        return store.erase_person(name)
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_explanation_requests(name, acct):
    """W1905 - the learner's explanation requests (qep_explanation_requests), by their learner key and owner_id."""
    from agentic_core.religious_domain.authored_lessons import explanations
    return explanations.erase_person(name)


def _erase_lesson_completions(name, acct):
    """W1906 - the learner's lesson completions and records of completion (qep_lesson_completions), by their learner
    key and owner_id."""
    from agentic_core.religious_domain.authored_lessons import completion
    return completion.erase_person(name)


def _erase_children_practice(name, acct):
    """Review 1 of M36 - the adult's children's record (children_practice/, one file named by a digest of their
    account): their numbered children's practice, their written feedback and their children's circle, removed
    whole under the store's own lock. Returns 1 when a file was removed, else 0; says nothing of the name."""
    from agentic_core.api import qep_children as qc
    from agentic_core.config import store_lock
    p = pathlib.Path(qc._record_path(name))
    if not p.exists():
        return 0
    with store_lock(p):
        if not p.exists():
            return 0
        p.unlink()
    return 1


def _erase_price_choices(name, acct):
    """W1783 (merged round M30) - an entity owner's recorded choices of price terms (pricing_choices.json): the name
    of who chose becomes "an erased account"; each choice is kept (an entity's terms: a past record is never repriced)."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy import price_choices
    try:
        return price_choices.erase_person(name)
    except StoreUnavailable as exc:              # review 1 of M30: stopped and said, as every store here, never a 500
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_model_usage(name, acct):
    """W1784 (merged round M34) - the month's tally of model work (model_usage_tally.json): the account's name, which its
    runs were booked under, becomes "an erased account", the figures merged there and kept (an entity's month's figure
    is its allowance's measure; no amount is charged or billed from it)."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy import usage
    try:
        return usage.erase(name)["erased"]
    except StoreUnavailable as exc:              # stopped and said, as every store here, never a 500
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_kept_terms(name, acct):
    """W1786 (merged round M38) - an entity's first price terms, kept when it left the roster (pricing_terms_kept.json):
    it names an entity and a version, never a person, so nothing is erased (0); a store that cannot be read whole is
    said, as every store here, never passed over."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy import price_choices
    try:
        return price_choices.erase_kept(name)
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_seats(name, acct):
    """M11's seats (people/seats.json): a fill that names the erased account's id is taken
    out, by that exact id; the seat then shows what its roster says fills it. A tree without the store erases none.
    W2202 (merged round R02) - a seat keeps its ended fills as history (its "past"): every one naming the account's id
    is taken out too, so the person's label and account id leave every membership, past and present. A seat whose
    current fill was the person's keeps the other people's past fills (a record of kind "none"), else nothing; the
    dated facts on a fill name a role (owner, holder), never a person."""
    from agentic_core.config import atomic_write_json, data_path, store_lock
    path, uid = pathlib.Path(data_path("people", "seats.json")), (acct or {}).get("user_id")
    if not uid or not path.exists():
        return 0
    with store_lock(path):
        doc = _strict(path, {}, dict)
        n = 0
        for vsb_id, fills in [(k, v) for k, v in doc.items() if isinstance(v, dict)]:
            for seat, f in [(k, f) for k, f in fills.items() if isinstance(f, dict)]:
                past = [p for p in f.get("past") or [] if isinstance(p, dict)]
                kept = [p for p in past if p.get("account_id") != uid]
                n += len(past) - len(kept)
                if f.get("account_id") == uid:
                    n += 1
                    if kept:
                        fills[seat] = {"kind": "none", "past": kept}
                    else:
                        del fills[seat]
                elif len(kept) != len(past):
                    f["past"] = kept
            if not fills:                              # review 1: as M11's own writer leaves it (no empty entity)
                doc.pop(vsb_id, None)
        if n:
            atomic_write_json(path, doc)
    return n + person_rows.erase_seat_owners(name, acct)


def realms_of(acct) -> list:
    """The realms the person made: (its file, its record, whether it goes whole) each. One that says it has other members
    does not. One that cannot be read stops this, said."""
    from agentic_core.api.v290 import realms as rl
    uid = (acct or {}).get("user_id")
    docs = [(p, _strict(p, {}, dict)) for p in sorted(pathlib.Path(rl._REALMS_DIR).glob("*.json"))] if uid else []
    return [(p, d, d.get("member_count") in (None, 0, 1)) for p, d in docs if d.get(rl.MAKER) == uid]


def _erase_realms(name, acct):
    """FU-3821 - the realms the person made (realms/, one file each, its maker by account id since W2703), each removed whole.
    One that says it has other members is theirs too, as a business is: it stays, and its maker's name and id are taken out.
    Review 2: and their words with them. The number of members is only what the maker typed (nobody can join a realm, or see
    another's), so a typed 2 kept an erased person's name for it, description and rules, and the id they chose, which is in
    the file's name too. The kept record says "[erased]" in their place, under a name made from the old one, so a replay
    of the erasure makes the same record and no second one."""
    import hashlib
    from agentic_core.config import atomic_write_json
    from agentic_core.api.v290 import realms as rl
    mine = realms_of(acct)
    for p, doc, whole in mine:
        if not whole:
            rid = "erased-" + hashlib.sha256(p.name.encode("utf-8")).hexdigest()[:16]
            rules = doc.get("governance") if isinstance(doc.get("governance"), dict) else {}
            atomic_write_json(p.with_name(rid + ".json"), {
                **doc, "id": rid, rl.MAKER: None, "creator_id": ERASED, "name": "[erased]", "description": "[erased]",
                "template": "general", "ai_assistant_id": None,
                "governance": {k: v for k, v in rl.GovernanceRules().model_dump().items() if k in rules}})
        p.unlink()
    #  what a restore of one of these files left beside it: its lock, whose name holds the id the person chose, and the live
    #  copy it kept, which holds their words
    gone = {p.name + ".lock" for p, _, _ in mine}
    for q in sorted(pathlib.Path(rl._REALMS_DIR).glob("*.json.*")) if (acct or {}).get("user_id") else ():
        if q.name in gone or ".before-restore-" in q.name and _strict(q, {}, dict).get(rl.MAKER) == acct["user_id"]:
            q.unlink()
    return len(mine)


def _erase_twins(name, acct):
    """F03 (W1972) - the person's digital twins (digital_twins/, one file per twin, owner_id since W1972): each twin they
    made is removed whole, with its scenarios. A twin the transformation cascade wrote for an entity (it names the entity
    in entity_scope) is that entity's record and is kept with it (decision 19); a twin with no owner is nobody's to
    erase and is kept. Every file is read whole first: one that cannot be read stops the erasure here, said."""
    from agentic_core.api import digital_twin as dt
    from agentic_core.config import store_lock
    n = 0
    with store_lock(dt._TWIN_STORE):                           # FU-3826 - the lock its writer takes
        for p in sorted(pathlib.Path(dt._TWIN_STORE).glob("*.json")):
            doc = _strict(p, {}, dict)
            if _theirs(name, acct, "owner_id", p)(doc) and not doc.get("entity_scope"):      # W2707 - by the account id
                p.unlink()
                n += 1
    return n


def _erase_practice(part):
    """F04 (W1974) - a person's memorisation record (hifz_progress/) or award record (qep_gamification/), one file per
    learner key, removed by the exact key their account's records are kept under (religious_domain.api.erase_person)."""
    def run(name, acct):
        from agentic_core.religious_domain import api as rd
        from agentic_core.auth import owner_ids as _oi
        return rd.erase_person(name, part, _oi.person_id(name, acct))          # W3102 - and the account's own key
    return run


def _erase_qep_production(name, acct):
    """F04 (W1974) - the QEP flagship's per-user record (qep_production.json "users"), by the account's name and its
    learner key exactly: the entry is removed; the competitions, swarms and certificates lists name no account and are
    kept. A store that cannot be read whole stops the erasure here, said."""
    from agentic_core.config import atomic_write_json, data_path, store_lock
    from agentic_core.religious_domain.api import learner_key_for
    path = pathlib.Path(data_path("qep_production.json"))
    if not path.exists():
        return 0
    with store_lock(path):
        doc = _strict(path, {}, dict)
        users = doc.get("users") if isinstance(doc.get("users"), dict) else {}
        gone = [k for k in {name, learner_key_for(name)} if k in users]
        for k in gone:
            del users[k]
        if gone:
            atomic_write_json(path, doc)
        return len(gone)


def _erase_journeys(name, acct):
    """F04 (W1974) - the person's Genesis journeys (genesis_journeys/, one file per journey, owner_id since W1736): each
    journey they ran that established no entity is removed whole. A journey that established an entity (established_vsb)
    is that entity's founding record and is kept with it (decision 19); one with no owner is nobody's to erase."""
    from agentic_core.api import genesis
    n = 0
    for p in sorted(pathlib.Path(genesis._journey_store()).glob("*.json")):
        doc = _strict(p, {}, dict)
        if doc.get("owner_id") and _theirs(name, acct, "owner_id", p)(doc) and not doc.get("established_vsb"):  # W2707
            p.unlink()
            n += 1
    return n


def _erase_agreements(name, acct):
    """F04 (W1974) - the person's agreements, parties and assets (agreements.json, agreement_parties.json, assets.json;
    owner, W1084-W1751), by their exact name: an agreement or asset that concerns one of their entities
    (concerns_entity) is that entity's record and is kept with it (decision 19), with every party it names and every
    asset held under it; a party or an asset of theirs that a kept record names is kept too. Each store is read whole
    under its lock first; one that cannot be read stops the erasure here, said."""
    from agentic_core.api import agreements as ag
    from agentic_core.api.assets import ASSETS
    from agentic_core.config import atomic_write_json, store_lock
    paths = {k: pathlib.Path(ag._path(k)) for k in (ag.AGREEMENTS, ag.PARTIES, ASSETS)}
    rows = {k: (_strict(p, [], list) if p.exists() else []) for k, p in paths.items()}

    _mine2707 = _theirs(name, acct, "owner")                     # W2707 - by the account id

    def mine(r):
        return _mine2707(r)
    kept_agr = [r for r in rows[ag.AGREEMENTS] if not mine(r) or r.get("concerns_entity")]
    kept_ids = {r.get("id") for r in kept_agr}
    kept_ast = [r for r in rows[ASSETS] if not mine(r) or r.get("concerns_entity") or (
        r.get("agreement_id") in kept_ids and any(a.get("id") == r.get("agreement_id") and a.get("concerns_entity")
                                                   for a in kept_agr))]
    named = {pt.get("party_id") for a in kept_agr for pt in (a.get("parties") or []) if isinstance(pt, dict)}
    named |= {x for r in kept_ast for x in (r.get("owned_by"), r.get("possessed_by"))}
    kept_pty = [r for r in rows[ag.PARTIES] if not mine(r) or r.get("id") in named]
    n = 0
    for k, keep in ((ag.AGREEMENTS, kept_agr), (ag.PARTIES, kept_pty), (ASSETS, kept_ast)):
        if len(keep) != len(rows[k]):
            with store_lock(paths[k]):
                now = _strict(paths[k], [], list)
                ids = {r.get("id") for r in keep}
                left = [r for r in now if not mine(r) or r.get("id") in ids]
                atomic_write_json(paths[k], left)
                n += len(now) - len(left)
    return n


def _erase_law_artefacts(name, acct):
    """F04 (W1974) - the law artefacts the person assembled (legal/artefacts.json, owner_id since W1974)."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.legal import specialist
    try:
        return specialist.erase_person(name)
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_forge_runs(name, acct):
    """F04 (W1974) - the person's forge runs (forge_runs.json, owner_id since W1974)."""
    from agentic_core.api import forge
    from agentic_core.config import StoreUnavailable
    from agentic_core.auth import owner_ids as _oi2707           # W2707 - by the account id
    try:
        return forge.erase_person(name, _oi2707.person_id(name, acct))
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_forecasts(name, acct):
    """F04 (W1974) - the portfolio forecast the person composed (forecasts_cache.json, by_owner since W1974)."""
    from agentic_core.api import products
    from agentic_core.config import StoreUnavailable
    from agentic_core.auth import owner_ids as _oi                # review 2 of W2707 - by the account's id
    try:
        return products.erase_forecasts(name, _oi.person_id(name, acct))
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None
    except _oi.Unread:
        raise Refused("whose kept forecast it is could not be decided (the users store or the names' history could "
                      "not be read whole)") from None


def _erase_treaty_drafts(name, acct):
    """F04 (W1974) - the treaty drafts the person made, held in this process's memory (treaties.DRAFTS)."""
    from agentic_core.api.v250 import treaties
    return treaties.erase_person(name)


def _erase_second_factor(name, acct):
    """W1900 - the account's second factor (second_factor.json beside the users store), by its account id."""
    from agentic_core.auth import second_factor as sf
    try:
        return sf.erase((acct or {}).get("user_id"))
    except sf.Unread:
        raise Refused("it could not be read whole") from None


def _erase_admin_actions(name, acct):
    """W1900 - the admin actions history (admin_actions.jsonl beside the users store) is kept by rule as the record of
    administrators' acts on accounts: the erased person's name becomes "an erased account" in every line, each act and
    its date kept."""
    from agentic_core.api import qep_admin
    return qep_admin.erase_person(name)


def _erase_evidence(name, acct):
    """W2302 (SC02, P10.3 cl 5) - the person's evidence file whole (science/evidence/<the digest of the account id>.json):
    every source, retrieval, cited span and the text kept of it, claim and link (W2303), by the account's id, read whole
    under its lock first; one that cannot be read stops the erasure here, said. The single-user file names no account
    and is kept."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.science import evidence
    try:
        return evidence.erase_owner((acct or {}).get("user_id"))
    except StoreUnavailable as exc:
        problem = exc.problem
        if "/" in problem or "\\" in problem or "'" in problem:
            problem = problem.split(":", 1)[0]
        raise Refused(f"it could not be read whole ({problem})") from None


def _erase_rows(store, field, prefix=""):
    def run(name, acct):
        from agentic_core.config import data_path
        return _filter_list(data_path(store), lambda r: not (isinstance(r, dict) and r.get(field) == prefix + name))
    return run


def _erase_rows_by_id(store, field):
    """W2707 - a list store's rows the person owns, found by their account's id (_theirs)."""
    def run(name, acct):
        from agentic_core.config import data_path
        mine = _theirs(name, acct, field, data_path(store))
        return _filter_list(data_path(store), lambda r: not mine(r))
    return run


def _erase_vsb_assurance(name, acct):
    """W2815 (V07, P13.12 ACCEPT 3) - an entity's assurance files (vsb_assurance/, one per entity): the person's account id
    on each evidence entry they made becomes "an erased account"; every profile and entry is kept with the entity
    (decision 19), and no entity is deleted. Each file is read whole under its lock first; one that cannot be read stops
    the erasure here, said."""
    from agentic_core.assurance import entity as _ae
    from agentic_core.config import StoreUnavailable
    try:
        return _ae.erase_person((acct or {}).get("user_id"))
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


def _erase_mcp_grants(name, acct):
    """W2903 (MCP-A03, P14.3) - the one grant ledger (mcp/grants.json): every grant of the person's account is revoked
    (if it was not) and its account id becomes "an erased account"; no grant is removed. Read whole under its lock
    first; a ledger that cannot be read stops the erasure here, said."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.mcp import grants as _g
    try:
        return _g.erase_person((acct or {}).get("user_id"))
    except StoreUnavailable as exc:
        raise Refused(f"it could not be read whole ({exc.problem})") from None


#  review 2 of W2707 - the two stores keyed by the name itself that the erasure reaches, by the account's id
WORKSPACE_KEY = ("the account's own file: the one under its name when its account made it (auth/owner_ids.py's "
                 "rule over the name and the file's last write), else the one beside it under its account id's "
                 "digest (review 2 of W2707); an earlier account's file under a name since given to this person "
                 "is not theirs and is kept")
FORECAST_KEY = ("the account's id: the forecast under its name when its account composed it (auth/owner_ids.py's "
                "rule over the name and generated_at), and the one under its account id's digest (review 2 of "
                "W2707); an earlier account's under a name since given to this person is kept")
#  W3102 review 2 - a roster entry or a hold's reviewer: the name kept with the account id it was given for
REVIEWER_KEY = ("the account's id (account_id or reviewer_account_id beside the name; an entry written before W3102 by "
                "the migration's rule over the name and the time it states)")
#  each erasable store's method, in the order the erasure runs it (the register's entries name the same keys)
ERASERS = {
    "user_workspace": ("the workspace and the profile (one file per account)", WORKSPACE_KEY, _erase_workspace),
    "projects": ("the person's projects", BY_ID, _erase_projects),
    #  G186 step 4 (FU-3824) - what the platform wrote of a project, in the studio and on a journey
    "synthesis_outputs": ("the documents the platform wrote for the person, of their projects and in the studio, and the text "
                          "of any composed for somebody else from a file they sent (G186)", BY_ID, _erase_documents),
    "made_files": ("the records that say whose each such document is (G186)", BY_ID, _erase_owned_files("made_files")),
    "proposals": ("the proposals to move the person's projects to their next stage (G186)", BY_ID,
                  _erase_owned_files("proposals")),
    "journey_artefacts": ("the bills of materials of the person's Genesis journeys that established no entity (G186); one of "
                          "a journey that did is that entity's founding record and is kept with it (decision 19)", BY_ID,
                          _erase_owned_files("journey_artefacts")),
    "support_tickets.json": ("support tickets", "the account's name (user_id)", _erase_rows("support_tickets.json",
                                                                                            "user_id")),
    "user_satisfaction.json": ("support ratings", "the account's name (given_by)",
                               _erase_rows("user_satisfaction.json", "given_by", "user:")),
    "support_claims.json": ("support claims", "the account's name (raised_by)", _erase_rows("support_claims.json",
                                                                                            "raised_by")),
    "feedback.json": ("feedback notes", BY_ID, _erase_rows_by_id("feedback.json", "owner_id")),
    "ingestion_registry.json": ("uploads: registry rows and their bytes", BY_ID, _erase_uploads),
    "memory.json": ("the AI memory store", "the account's name (metadata.owner_id)", _erase_memory),
    "interactions.db": ("the interaction log (deleted under secure_delete, then VACUUM)", "the account's name "
                        "(owner_id)", _erase_interactions),
    "sign_in_days.json": ("sign-in days", "the account's id", _erase_sign_in_days),
    "work_budget.json": ("the work budget's per-owner figure", "the account's name", _erase_work_budget),
    "care/holds.json": ("held care scores (W1718); on another's hold that names the person as its reviewer, the "
                        "reviewer becomes \"an erased account\" and the id beside it is taken out (W3102 review 2)",
                        BY_ID, _erase_care_holds),
    #  W3102 review 2 (FU-2423) - the names W3102 keeps beside an account id
    "care/reviewers.json": ("the person's place on the roster of clinical reviewers (W1718, W3102 review 2)",
                            REVIEWER_KEY, _erase_care_roster),
    #  review 2 (records), W2202 - the erasure takes the person from a seat's history too
    "people/seats.json": ("a seat's person fill and the ended fills its history keeps (M11's store); on another person's seat, "
                          "who entered it and the owner's name become \"an erased account\" (FU-3826)", BY_ID, _erase_seats),
    #  W2204 (merged round R03) - an entity's channels and a person's messages (held: hold H44)
    "computed:agentic_core/org/comms.py:_channels_path": (
        "an entity's channels: the person's account id taken out of every channel's members, posters and maker (W2204, "
        "held: hold H44)", "the account's id", _erase_channels),
    "computed:agentic_core/org/comms.py:_messages_path": (
        "a person's messages: each body and every version blanked and the author taken out, \"removed: erased\" left "
        "where each stood; their acknowledgements and their own read and delivered markers taken out (W2204, held: "
        "hold H44)", "the account's id (author; acks; marks)", _erase_messages),
    #  W2205 (merged round R04) - a person's notices; an entity's meetings (each held)
    #  W2104 (merged round A03) - ATS's alerts: who acknowledged or suppressed one (an administrator's account id)
    "ops_alerts.json": ("ATS's alerts: the account id of an administrator who acknowledged or suppressed one taken out "
                        "(W2104)", "the account's id", _erase_ops_alerts),
    "computed:agentic_core/notifications.py:_path": (
        "a person's notices and their notice settings: the file emptied (W2205, held: the notification centre's hold)",
        "the account's id", _erase_notices),
    "computed:agentic_core/org/meetings.py:_path": (
        "an entity's meetings: the person's account id taken out of every meeting (organiser, invitee, note-taker, their "
        "own answer and \"I joined\", a note's, a decision's and an adoption's author) and the notes they typed blanked "
        "(W2207, held with the organisation's channels and messages)", "the account's id", _erase_meetings),
    "wellbeing/entries.json": ("a person's record of their week and every share to them (W1802, held: hold H07)",
                               "the account's name (owner; shared_with)", _erase_wellbeing),
    "qep_circle.json": ("the teaching circle: a person's notes, assignments, shares and shared recordings, their place "
                        "in a circle, and a named educator's record and circle (W1777, W1778, held: hold H28)",
                        "the account's name (learner; account; educator)", _erase_circle),
    "qep_plan_imports": ("the learner's imported portion plan (W1908, held: the memorisation extras' hold)",
                         "the account's name (the learner key derived from it; owner_id)", _erase_plan_imports),
    "immersive/palaces.json": ("the learner's memory palace whole: its places and the passages placed there, by id "
                               "(W1918, held: hold H16)", "the account's name (the learner key derived from it; "
                               "owner_id)", _erase_memory_palace),
    "qep_lesson_authors.json": ("the person's naming as a lesson author (W1905)", "the account's name",
                                _erase_lesson_author),
    "qep_authored_lessons": ("the lessons a named author wrote: every version no scholar approved (W1905); a version "
                             "a scholar approved is kept, its author shown as a former author",
                             "the account's name (author)", _erase_authored_lessons),
    "qep_explanation_requests": ("a learner's requests for an explanation of a passage (W1905, held: the lessons' "
                                 "hold)", "the account's name (the learner key derived from it; owner_id)",
                                 _erase_explanation_requests),
    "qep_lesson_completions": ("a learner's lesson completions (facts, never marks) and records of completion "
                               "(W1906, held: the tracks' hold)",
                               "the account's name (the learner key derived from it; owner_id)",
                               _erase_lesson_completions),
    "children_practice": ("the children's record an adult keeps: their numbered children's practice, their written "
                          "feedback and their children's circle (W943-W947, W1814, W1815; held: holds H01-H03)",
                          "the account's name (the file is named by its digest)", _erase_children_practice),
    "pricing_choices.json": ("who chose an entity's price terms (W1783, held: the price-terms choice's hold); each "
                             "choice is kept, its chooser's name replaced", "the account's name (by)",
                             _erase_price_choices),
    "model_usage_tally.json": ("the month's tally of model work booked under the account's name (W1784, held: the "
                               "pricing surfaces' hold); each figure is kept, the name replaced",
                               "the account's name (the owner key)", _erase_model_usage),
    "pricing_terms_kept.json": ("nothing: an entity's first price terms, kept when it left the roster (W1786), name an "
                                "entity and a version and no person", "none (it names no person)", _erase_kept_terms),
    "second_factor.json": ("the account's second factor: its encrypted secret, its enrolment's id, its recovery codes' "
                           "salt and hashes and the last time step used (W1900)", "the account's id", _erase_second_factor),
    "admin_actions.jsonl": ("the admin actions history (W1900): each act kept, the person's name replaced by \"an "
                            "erased account\"", "the account's name (on; by)", _erase_admin_actions),
    "realms": ("the person's realms, each whole (FU-3821); one that says it has other members stays, its maker and their words "
               "taken out; one that names no maker is nobody's to erase and is kept",
               "the account's id", _erase_realms),
    "digital_twins": ("the person's digital twins, each whole with its scenarios (W1972); a twin the transformation "
                      "cascade wrote for an entity is kept with that entity's records", BY_ID,
                      _erase_twins),
    #  F04 (W1974) - the stores the retention drive did not drive, each by its exact key
    "hifz_progress": ("the person's memorisation record: each verse's schedule and every review session (W1974)",
                      "the account's name (the learner key derived from it)", _erase_practice("hifz")),
    "qep_gamification": ("the person's award record: points, achievements and award days (W1974)",
                         "the account's name (the learner key derived from it)", _erase_practice("points")),
    "qep_production.json": ("the QEP flagship's per-user record: progress, memorisation, settings (W1974)",
                            "the account's name and its learner key (the users map's key)", _erase_qep_production),
    "genesis_journeys": ("the person's Genesis journeys that established no entity (W1974); a journey that established "
                         "one is kept with that entity's records", BY_ID, _erase_journeys),
    "computed:agentic_core/api/agreements.py:_path": (
        "the person's agreements, parties and assets (W1974); an agreement or asset that concerns one of their "
        "entities is kept with that entity's records, with the parties and assets it names",
        BY_ID, _erase_agreements),
    "legal/artefacts.json": ("the law artefacts the person assembled (W1974)", "the account's name (owner_id)",
                             _erase_law_artefacts),
    "forge_runs.json": ("the person's forge runs (W1974)", BY_ID, _erase_forge_runs),
    #  G186 review 1 - a run's mission and a delegation's task are the asker's words. A run for a business bears no asker:
    #  it is the business's record and is kept with it
    "org_cascade_runs.json": ("the runs of the AI organisation the person asked for, for no business (G186)", BY_ID,
                              _erase_rows_by_id("org_cascade_runs.json", "owner_id")),
    "proposed_catalogue.json": ("the offerings such a run proposed (G186)", BY_ID,
                                lambda name, acct: _erase_rows_by_id("proposed_catalogue.json", "owner_id")(name, acct)
                                + person_rows.erase_catalogue_acts(name, acct)),
    "swarm_runs.json": ("the person's delegations to the AI organisation (W1094)", BY_ID,
                        _erase_rows_by_id("swarm_runs.json", "owner_id")),
    "qep_intel": ("the patterns the person asked to have adapted (qep_intel/adaptation_registry.json, G186)", BY_ID,
                  _erase_rows_by_id("qep_intel/adaptation_registry.json", "owner_id")),
    "forecasts_cache.json": ("the portfolio forecast the person composed (W1974)", FORECAST_KEY, _erase_forecasts),
    "agentic_core/api/v250/treaties.py:DRAFTS": ("the treaty drafts the person made, held in this process's memory "
                                                 "(W1974)", "the account's name (owner_id)", _erase_treaty_drafts),
    #  review 1 of W1974 - a node twin's registration holds the label its maker typed (owner_id since then)
    "federation_twins.json": ("the node twins the person registered: each label they typed (review 1 of W1974)",
                              BY_ID, _erase_rows_by_id("federation_twins.json", "owner_id")),
    #  W2302 (SC02) - the evidence store: a person's sources, spans, claims and links, one file per account
    "computed:agentic_core/science/evidence.py:_path": (
        "the person's evidence file whole: sources, retrievals, cited spans and the text kept of them, claims and links "
        "(W2302, W2303)", "the account's id (the file is named by its digest)", _erase_evidence),
    #  W3102 review 2 (FU-2423) - kept records: the person's name and the account id beside it replaced
    "capital_fund.json": ("the asker of an allocation or a request (W3102 review 2): each kept, a past record never "
                          "repriced or removed; requested_by becomes \"an erased account\" and the id beside it is "
                          "taken out", BY_ID, _erase_fund_asker),
    "change_control": ("the submitter of a change and the asker of a fund request a change carries (W3102 review 2): "
                       "each change kept, the record of what was decided; submitted_by and requested_by become \"an "
                       "erased account\" and the id beside each is taken out; the decided body is untouched", BY_ID,
                       _erase_change_submitter),
    "computed:agentic_core/science/gmp_signoff.py:_p": (
        "the maker of a GMP record (W3102 review 2): each record kept, the entity's quality record; its owner_id (and "
        "the key it is kept under) becomes \"an erased account\" and the id beside it is taken out; the QA roster is "
        "kept whole (SC02)", BY_ID, _erase_gmp_maker),
    "scholar_roster.json": ("the account id W3102 kept on the person's scholars' roster entry taken out (W3102 review "
                            "2); the roster itself is kept by rule (W1974)", REVIEWER_KEY, _erase_scholar_roster_id),
    #  G186 step 5 (FU-3826) - the stores no erasure reached: whose rule and what stays are person_rows.py's two tables
    **{k: (row[-1], BY_ID, person_rows.run(k)) for k, row in {**person_rows.TAKEN, **person_rows.DENAMED}.items()},
    "evolution_proposals.json": ("the proposals composed from the person's own context; one an administrator has decided stays as "
                                 "that fact, its words and its maker taken out, and the change filed from it loses the same words",
                                 BY_ID, person_rows.erase_proposals),
    "integration": ("the person's activity and preferences files; a security report they sent stays as the record that one was "
                    "received, without their words or name", BY_ID, person_rows.erase_integration),
    "marketplace": ("the person's listings: one sold, or a business's own, stays for the receipts and the books that name it, with "
                    "its maker taken out", BY_ID, person_rows.erase_listings),
    "token_ledger_snapshot.json": ("the person's wallet, its virtual balance with it, and their open sales; a business's half of a "
                                   "sale that could not be settled stays, naming nobody", BY_ID, person_rows.erase_wallet),
    "quarantine": ("the person's rows in every store an Owner's script set aside (quarantine/*, _pruned_*), by the rules of the "
                   "store each was taken from", BY_ID, person_rows.erase_set_aside),
}
ERASE_ORDER = tuple(ERASERS)
#  what the erasure keeps, with its reason (the register's entries say the same)
KEPT = {
    "entity records": ("every entity record the person owns, whole: vsb_entities, business_plans, deliverables, "
                       "living_vsbs, the board packs and the cascades (with the structural twin a cascade wrote for "
                       "its entity, W1972), " + ENTITY_KEPT),
    "ledger postings": ("the economy's postings and the Capital Fund: a past record is never repriced or removed (the "
                        "asker's name on an allocation or a request is replaced, W3102 review 2)"),
    "the UEG chain": "a hash chain: an entry removed breaks it (verify_chain still verifies; its count does not fall)",
    "the native AI log": "ueg_native_ai.log is a hash chain too: a line removed breaks it",
    "the access grant log": ("access_grant_log.jsonl is a hash chain: the account's opaque id stays on its lines as a "
                             "pseudonymous id and the chain is not re-sealed (the Owner's ruling of 2026-12-13, "
                             "FU-2643); it holds no name, email or words of the person"),
    "change control": ("a change request is the platform's record of what was decided, sealed in the UEG chain (its "
                       "submitter's name is replaced, W3102 review 2; the title, reasons and plan they typed stay, but "
                       "for a change filed from their own evolution proposal; how long is not decided: the Owner's, "
                       "FU-3830; who reviewed and decided it is kept)"),
    "GMP records": ("a GMP record is a quality record of the entity it was made for (FU-1974: GMP bodies); with them "
                    "the QA roster, which keeps the name an administrator typed for each signatory and, for each "
                    "binding it replaced, that name again (SC02); the maker's name on a GMP record is replaced "
                    "(W3102 review 2)"),
    #  W2302 (SC02, review 2) - the single-user evidence file: written with sign-in off, it names no account
    "the single-user evidence file": ("science/evidence/_single.json, written with sign-in off, names no account, so "
                                      "no account's erasure can tell whose it is; with sign-in on only an "
                                      "administrator reaches it (W2302)"),
    "M11's pay runs": ("people/pay_runs.json: a pay run is a ledger posting's record of the "
                       "entity it was composed for, kept with who composed it: a past record is never repriced or "
                       "removed, so its lines keep the display label each seat's holder had when it was composed (a "
                       "line names no account id)"),
    "older rows that name nobody": ("a run's label (in the operations record, and in Horizon's record of the runs and the addresses it "
                                    "watched), a transformation run, a security report, a method record and an example listing written "
                                    "before G186 do not say whose they are, so no erasure can tell: they stay, and may hold words this "
                                    "person typed. Each store's entry in the register says so. A row that states no time, under a "
                                    "name an earlier account also held, stays too (FU-3826)"),
    "approved lesson versions": ("a version of a lesson or an explanation a scholar on the roster approved is kept "
                                 "with its author shown as a former author: the record of what learners were "
                                 "shown (A.12.3; W1905)"),
    "the names' history": "the removed name stays refused to anyone else (W1711): the records the rules keep still "
                          "carry it",
    "the child accounts' records": ("a child's consent record and any \"tell someone\" message are kept as safeguarding "
                                    "records, after a guardian's withdrawal too (W1958)"),
}


def older_copies_said() -> str:
    """FU-3821 review 2 - what on this disk may still hold the person once the erasure is done: said, for no erasure reaches a
    snapshot, an older copy a restore kept, or a file set aside by an Owner's command that is not JSON."""
    from agentic_core.ops import snapshots as SN
    try:
        n = SN.outlive_an_erasure()
    except (OSError, SN.Refused) as exc:
        return f"whether an older copy on this disk still holds this person could not be told ({type(exc).__name__})"
    if not any(n.values()):
        return "no local snapshot and no older copy of a store is on this disk; a backup taken off it is not looked for"
    return (f"{n['snapshots']} local snapshot(s) were taken before this and may hold this person: no erasure reaches one. Each "
            f"is removed {SN.KEEP_DAYS} days after it was taken, at the server's start or while its heartbeat runs (never while it is off). A "
            f"store restored from one is erased of this person again. {n['beside']} older copies beside a store (.before-restore- "
            f"or .from-backup- in the name) may hold them too, and nothing deletes those by itself: read each, then delete it. Of "
            f"{n['aside']} folders set aside (_pruned_ or quarantine) an erasure takes the person's rows out of every JSON file; "
            f"{n['unread']} file(s) there are of another kind, which it cannot read by row: read each, then delete it")


def before_said(acct) -> str:
    """What a person reads before they type the name again: the realms that go and those that stay, and the older copies."""
    try:
        mine = realms_of(acct)
        realms = (f"{sum(1 for r in mine if r[2])} realm(s) they made go whole; {sum(1 for r in mine if not r[2])} that say they have "
                  "other members stay, with their maker and the maker's words taken out")
    except Refused as exc:
        realms = f"their realms cannot be counted: one is not readable ({exc}), and the erasure stops at it"
    return f"Realms: {realms}. Older copies: {older_copies_said()}."


def _account(name):
    from agentic_core.auth import names
    from agentic_core.config import data_path
    users = _strict(data_path("users.json"), None, dict)
    if users is None:
        raise Refused("there is no users store on the data disk")
    if name == "admin" or isinstance(users.get(name), dict) and users[name].get("role") == "admin":
        raise Refused("an administrator's account is never erased")
    if isinstance(users.get(name), dict):
        return users[name], False
    try:
        held = names.removed_record(name)
    except Exception:                                  # the history could not be read whole: refused, said
        raise Refused("the names' history beside the users store could not be read whole") from None
    if isinstance(held, dict):
        return {"user_id": held.get("user_id")}, True
    raise Refused("no account holds that name, and the names' history does not hold it as removed")


def _external(name):
    """What the stores say of this person's external calls, read before they are erased: never guessed."""
    from agentic_core.store_paths import MEMORY_FILE
    rows = _strict(MEMORY_FILE, [], list) if pathlib.Path(MEMORY_FILE).exists() else []
    mine = [r for r in rows if isinstance(r, dict) and isinstance(r.get("metadata"), dict)
            and r["metadata"].get("owner_id") == name]
    ext = sum(1 for r in mine if r["metadata"].get("is_external") is True)
    return (f"{ext} of this person's {len(mine)} rows in the AI memory store say a call was external; the interaction "
            "log records no such field, and the outcome rows record no person" if mine else
            "no row of this person's in the AI memory store says a call was external; the interaction log records no "
            "such field, and the outcome rows record no person")


def _entities(name, acct=None):
    """The person's entities, found by their account's id (W2703 review 2): the id the record is bound to, or a record
    not yet bound read by the migration's rule (auth/owner_ids.py), never the name - a later holder's entity under the
    same name is not this person's, and this person's are reached whatever name the record shows."""
    from agentic_core.auth import owner_ids as _oi2703
    from agentic_core.config import data_path
    uid = _oi2703.key_of(acct, name)
    out = []
    if not uid:
        return out
    for p in sorted(pathlib.Path(data_path("vsb_entities")).glob("*.json")):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and _oi2703.bound(doc) == uid:
            out.append({"entity": p.stem, "fields": [f for f in ENTITY_FIELDS], "kept": ENTITY_KEPT})
    return out


def _unnamed(text: str, name: str) -> str:
    """review 1: no part of the person's name in a stop's words (the name, its file stem, each part of it)."""
    from agentic_core.api.user_workspace import _safe_owner
    for s in sorted({name, _safe_owner(name), *__import__("re").split(r"[^\w]+|_", name)}, key=len, reverse=True):
        if len(s) >= 3:
            text = text.replace(s, "that name")
    return text


def religious_not_reached(reg: dict | None = None) -> list:
    """F04 (W1974) - the register's religious stores (RELIGIOUS) that name neither an erasure nor a reason kept."""
    reg = load_register() if reg is None else reg
    return sorted(e["store"] for e in reg.get("stores") or [] if isinstance(e, dict) and not e.get("erasure")
                  and not e.get("kept") and is_religious(e))


def is_religious(entry: dict) -> bool:
    """Review 2 of W1974 - a register entry is a religious store by its name (RELIGIOUS) or by a writer in the
    religious domain (RELIGIOUS_WRITERS), so a store whose name says nothing is not left out of the sentence."""
    return str(entry.get("store", "")).startswith(RELIGIOUS) or any(
        str(w).startswith(RELIGIOUS_WRITERS) for w in entry.get("writer") or [])


#  G186 (FU-3517; merged round) - THE ROWS KEPT UNDER NOBODY'S NAME. Since G186 the gateway reads whose words a call
#  carries once, at its own logging point, and with sign-in on keeps no words nobody owns. What an earlier version kept
#  with no name stays, and no erasure by name reaches it: it is AGED OUT by the retention rule, by the one figure the
#  register holds for it (the interactions.db and memory.json entries' unowned_days). That figure is the Owner's, as
#  every period is (RULING_2026_11_22): while it is null nothing is aged out, and the erasure's report says so.
UNOWNED_STORES = ("interactions.db", "memory.json")
_SWEPT = {"at": 0.0}


def unowned_days(store: str, reg: dict | None = None):
    """The days a record of this store under nobody's name is kept, or None while the Owner has not decided."""
    e = next((x for x in (load_register() if reg is None else reg).get("stores") or [] if isinstance(x, dict)
              and x.get("store") == store), {})
    n = e.get("unowned_days")
    return n if type(n) is int and n > 0 else None


def _signed_off(md) -> bool:
    from agentic_core.ai.words_owner import SIGN_IN_OFF
    return md.get("owner_id") == "unattributed" and md.get("owner_basis") == SIGN_IN_OFF


def _nobodys(r) -> bool:
    md = r.get("metadata") if isinstance(r, dict) else None
    if isinstance(md, dict) and _signed_off(md):
        return False                                       # kept with sign-in off: the one person's, as in the log
    return isinstance(md, dict) and (md.get("owner_id") == "unattributed" or
                                     md.get("owner_id") == "platform" and bool(md.get("agent")))


def unowned() -> dict:
    """{store: how many records are under nobody's name}, each store read whole (Refused when it cannot be)."""
    from agentic_core.ai import logger as _log
    from agentic_core.store_paths import MEMORY_FILE
    try:
        log = _log.unowned_rows()
    except _log.LogUnreadable as exc:
        raise Refused(str(exc)) from None
    rows = _strict(MEMORY_FILE, [], list) if pathlib.Path(MEMORY_FILE).exists() else []
    return {"interactions.db": log["rows"], "memory.json": sum(1 for r in rows if _nobodys(r)),
            "platform_rows": log["platform"], "older_rows": log["older"]}


def age_out_unowned(now=None, reg: dict | None = None) -> dict:
    """The records under nobody's name older than their store's unowned_days removed: {store: removed, or why not}. With
    sign-in off nothing is: every record is the one person's. An undated memory entry (kept before entries carried their
    time) is dated by the first run that meets it, and ages from there."""
    import datetime
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return {s: "sign-in is off: every record is the one person's" for s in UNOWNED_STORES}
    reg = load_register() if reg is None else reg
    now, out = now or datetime.datetime.now(), {}
    days = unowned_days("interactions.db", reg)
    if days is None:
        out["interactions.db"] = NOT_DECIDED
    else:
        from agentic_core.ai.logger import delete_unowned
        out["interactions.db"] = delete_unowned((now - datetime.timedelta(days=days)).isoformat())
    days = unowned_days("memory.json", reg)
    if days is None:
        out["memory.json"] = NOT_DECIDED
        return out
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.store_paths import MEMORY_FILE
    cut, today = ((now - datetime.timedelta(days=d)).strftime("%Y-%m-%dT%H:%M:%SZ") for d in (days, 0))
    if not pathlib.Path(MEMORY_FILE).exists():
        return {**out, "memory.json": 0}
    with store_lock(MEMORY_FILE):
        rows = _strict(MEMORY_FILE, [], list)
        keep = [r for r in rows if not (_nobodys(r) and str(r["metadata"].get("made_at") or today) < cut)]
        undated = [r for r in keep if _nobodys(r) and not r["metadata"].get("made_at")]
        for r in undated:
            r["metadata"]["made_at"] = today
        if undated or len(keep) != len(rows):
            atomic_write_json(MEMORY_FILE, keep)
    return {**out, "memory.json": len(rows) - len(keep)}


def sweep_unowned(every: float = 3600.0) -> None:
    """age_out_unowned, at most once an hour in this process, as the gateway keeps a call. Never fails the call."""
    import logging
    import time
    at = time.monotonic()
    if _SWEPT["at"] and at - _SWEPT["at"] < every:
        return
    _SWEPT["at"] = at
    try:
        age_out_unowned()
    except Exception as exc:                           # noqa: BLE001 - said; the next hour tries again
        logging.getLogger(__name__).warning("the records under nobody's name were not aged out (%s)", type(exc).__name__)


def _unowned_said() -> str:
    """What an erasure by name could not reach in the two stores that keep a call's words."""
    from agentic_core.ai import logger as _log
    from agentic_core.auth.core import auth_enabled
    from agentic_core.store_paths import MEMORY_FILE
    n, reg = unowned(), load_register()
    try:
        off = _log.signed_off_rows()
    except _log.LogUnreadable as exc:
        raise Refused(str(exc)) from None
    rows = _strict(MEMORY_FILE, [], list) if pathlib.Path(MEMORY_FILE).exists() else []
    off_m = sum(1 for r in rows if isinstance(r, dict) and isinstance(r.get("metadata"), dict) and _signed_off(r["metadata"]))
    #  each store by its own figure, and as age_out_unowned acts: with sign-in off nothing is aged out
    by = {s: unowned_days(s, reg) for s in UNOWNED_STORES}
    undecided = "how long they are kept is " + NOT_DECIDED + ", and until it is decided nothing ages them out"
    if not auth_enabled():
        rule = "while sign-in is off nothing ages them out"
    elif not any(by.values()):
        rule = undecided
    else:
        rule = "; ".join(f"{said}: " + (f"aged out {by[s]} days after they were kept" if by[s] else undecided)
                         for s, said in zip(UNOWNED_STORES, ("those of the log", "those of the memory store")))
    unsaid = n["interactions.db"] - n["platform_rows"]
    if unsaid or n["memory.json"]:                       # said before a period is set: it would take these with the rest
        rule += (f". {unsaid} of those rows and {n['memory.json']} of those entries do not say whether sign-in was on when "
                 "they were kept: any kept while it was off is the one person's own of that time, and a period, once "
                 "decided, takes it with the rest")
    if off or off_m:
        rule += (f". {off} more row(s) of the log and {off_m} of the memory store were kept while sign-in was off, with no "
                 "name: they are the one person's of that time, and this erasure does not reach them and nothing ages them out")
    return (f"{n['interactions.db']} row(s) of the interaction log and {n['memory.json']} of the AI memory store are under "
            f"nobody's name ({n['platform_rows']} of them the platform's own work), so an erasure by name does not reach "
            f"them and cannot tell whether any holds this person's words; {rule}. What another person was answered about this "
            "person's business or record is kept without its words; one kept before that rule is under the asker's "
            "name and is not erased with this person. "
            f"{n['older_rows']} older row(s) under other names were kept before a row said whose words it holds: one of "
            "them may hold this person's words (a colleague's draft, an administrator's report); they are not looked "
            "into, nothing ages them out, and each goes only when its own asker's records are erased. So not all of "
            "this person's words are known to be erased")


def _not_reached() -> str:
    reg = load_register()
    n = sum(1 for e in reg.get("stores") or [] if isinstance(e, dict) and not e.get("erasure") and not e.get("kept"))
    rel = religious_not_reached(reg)
    return NOT_REACHED_SAID.format(n=n, religious=(
        "none of them is a religious store: a person's practice, points and children's records are each erased or "
        "kept by a stated reason" if not rel else "among them the religious stores " + ", ".join(rel)))


def _end_access(name, acct):
    """M12 review 2 - the account's access ends BEFORE any store is erased (revoke_access.revoke: every sign-in
    ended, every token and API key refused, under the users store's lock), so a live session cannot write the person's
    records back into a store already erased while the erasure runs. Returns the sentence the report gives."""
    from agentic_core.auth import revoke_access as _rv
    acct2, ended, why = _rv.revoke(name, shown=acct)
    if why:
        raise Refused("the account's access could not be ended first: " + _unnamed(str(why), name))
    if ended is None:
        return "its access was already revoked: no sign-in or key of it admits"
    return (f"its access ended before any store was erased: {ended.get('sign_ins_ended', 0)} sign-ins ended, "
            f"{ended.get('api_keys_revoked', 0)} API keys revoked; every token issued before is refused")


def erase(name: str, journal: bool = True) -> dict:
    """Erase one made-up person, store by store; returns the report (counts and reasons, no part of the name).
    W2114 (merged round G06) - then the hook table's rows (agentic_core/auth/erase_person.py HOOKS: the ONE table later
    rounds add their erase steps to, integration I7), and a completed erasure is one line of the erasure journal, which
    any restore replays before serving (journal=False only for that replay, which records its own line)."""
    report = {"done": [], "kept": [{"what": k, "why": v} for k, v in KEPT.items()], "stopped": None,
              "external": EXTERNAL_BEYOND_REACH, "periods": f"every period is {NOT_DECIDED}: {RULING_2026_11_22}",
              "entities": [], "account": None}
    try:
        acct, already = _account(name)
        report["external_calls"] = _external(name)
        report["entities"] = _entities(name, acct)
        #  W2707 - the person's records of the other stores bound by account id, found by that id (counts per store)
        from agentic_core.auth import owner_ids as _oi2707
        report["records_by_account_id"] = _oi2707.records_of(_oi2707.person_id(name, acct))
        report["not_reached"] = _not_reached()
        try:                                                   # G186 (FU-3517) - counted before anything is erased
            report["unowned"] = _unowned_said()
        except Refused as exc:                                 # its own store stops the erasure at its own step, below
            report["unowned"] = f"the records under nobody's name could not be counted: {exc}"
        report["older_copies"] = older_copies_said()
        report["access"] = (None if already else _end_access(name, acct))
        #  G186 step 4 (FU-3824) - before a project or a journey goes: what it made takes its owner from it, and what an
        #  earlier erasure left behind is counted
        from agentic_core import made_files as _mf186
        try:
            report["left_behind"] = _mf186.left_said()
        except (_mf186.Unread, OSError) as exc:
            raise Refused(f"whose each document is could not be read: {exc if isinstance(exc, _mf186.Unread) else type(exc).__name__}"
                          ) from None
    except Refused as exc:
        report["stopped"] = {"store": "the users store", "why": str(exc)}
        return report
    for key in ERASE_ORDER:
        what, by, run = ERASERS[key]
        try:
            n = run(name, acct)
        except Refused as exc:
            report["stopped"] = {"store": key, "why": _unnamed(f"{exc}, so the erasure stopped here", name)}
            return report
        except OSError as exc:                         # an unlink refused partway: stopped and said, never raised
            report["stopped"] = {"store": key, "why": f"the store could not be changed ({exc.__class__.__name__}), so "
                                                      "the erasure stopped here; running it again takes up where "
                                                      "it stopped"}
            return report
        report["done"].append({"store": key, "what": what, "by": by, "removed": n})
    from agentic_core.auth import erase_person as _ep2114
    for key, (what, by, target) in _ep2114.HOOKS.items():
        try:
            n = _ep2114.run_hook(target, name, acct)
        except (Refused, OSError) as exc:
            report["stopped"] = {"store": key, "why": _unnamed(f"{exc}, so the erasure stopped here", name)}
            return report
        report.setdefault("hooks", []).append({"store": key, "what": what, "by": by, "removed": n})
    if already:
        report["account"] = "already removed before this erasure: its name is in the names' history as removed"
        _sweep(report, name, acct)
        return _journalled(report, name, acct, journal)
    from agentic_core.auth import remove_account
    removed, why = remove_account.remove(name)
    if removed is None:
        report["stopped"] = {"store": "users.json", "why": "the account could not be removed: " +
                             _unnamed(str(why), name)}
        return report
    _sweep(report, name, acct)                               # FU-3826 - a lock's file is named as its store was
    report["account"] = ("removed from the users store with its API keys; its tokens are refused from their next "
                         "request; " + remove_account.RULE)
    return _journalled(report, name, acct, journal)


def _sweep(report: dict, name: str, acct) -> None:
    report["locks"] = person_rows.sweep_locks(name, acct)
    left = person_rows.locks_left(name, acct)
    if left:
        report["locks_left"] = person_rows.LOCKS_LEFT.format(n=left)


def _journalled(report: dict, name: str, acct, journal: bool) -> dict:
    """W2114 - a completed erasure's line in the erasure journal (its key and counts): what a restore replays. A
    journal that could not be appended is said in the report (the erasure itself is done)."""
    if not journal:
        report["journal"] = "not journalled again: this erasure is a replay of the journal's own line"
        return report
    from agentic_core.auth import erase_person as _ep2114
    try:
        j = _ep2114.journal_erased(name, acct, report)
        report["journal"] = ("journalled (" + ", ".join(j["written"]) + ")" +
                             (f"; not written to: {', '.join(j['failed'])}" if j["failed"] else "") +
                             ": a restore replays it before serving")
    except (OSError, ValueError) as exc:
        report["journal"] = (f"NOT journalled ({type(exc).__name__}): a restore of a snapshot taken before this "
                             "erasure would not replay it; run the erasure again after any restore")
    return report


#  merged round G37 (BM-17, W3118; P16.32) - A DATA SUBJECT'S ERASURE IN IMPORTED RECORDS. A customer's data subject (an
#  employee or a client of the business) has no account here, so erase(name) cannot find them; erase_subject finds them
#  through the mandate's identity crosswalk and erases them through the ONE erasure journal's data-subject rows
#  (agentic_core/auth/erase_person.py SUBJECT_HOOKS, via staging.erase_subject): in every staging zone and crosswalk
#  entry naming them the personal fields become a tombstone {erased_at, journal_id, reason} and the row is kept; their
#  member digests join the mandate's erased set; the mandate's key is kept (every other subject stays linkable) and the
#  fidelity ledgers' counts are unchanged. The access grant log names no subject (ids only), so it holds nothing of
#  theirs to tombstone. Journalled by ids, never a value; replayed after any restore or bundle restore. Assimilated
#  records (BM-11, G38) follow decision 19 and, for a subject with an account, erase() above, unchanged.
SUBJECT_REASONS = ("the data subject's request", "the representative's instruction", "the Owner's erasure drill")


def erase_subject(mandate_id: str, subject_ref: str, *, by, reason: str = SUBJECT_REASONS[0]) -> dict:
    """One data subject of a mandate, named by their Workstation id (the crosswalk's ws id), erased by a PERSON: the
    mandate's representative acting on the subject's request, or the Owner's erasure drill (never a model, a loop
    principal, the biobus or an MCP client). The reason is one of SUBJECT_REASONS (a fixed vocabulary: a free text
    could carry the subject's name into every tombstone). Returns counts and the journal's line, never a value."""
    from agentic_core.migration import crosswalk as XW, mandate as M, staging as ST
    from agentic_core.migration.spec import person_refusal
    why = person_refusal(by)
    if why:
        raise Refused(why)
    if reason not in SUBJECT_REASONS:
        raise Refused("the reason is one of: " + "; ".join(SUBJECT_REASONS))
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate")
    if not isinstance(subject_ref, str) or not subject_ref.startswith("ws-"):
        raise Refused("a data subject is named by their Workstation id (ws-...)")
    refs = sorted({e["source_id"] for e in XW.entries(mandate_id, checked=True)
                   if e.get("ws_id") == subject_ref and e.get("source_id") != XW.ERASED})
    if not refs:
        raise Refused("no such data subject in this mandate's crosswalk")
    out = ST.erase_subject(mandate_id, refs, by=by, reason=reason)
    return {"mandate_id": mandate_id, "subject": subject_ref, "source_refs": len(refs),
            "records": out.get("records"), "files": out.get("files"), "crosswalk": out.get("crosswalk"),
            "journal": out.get("journal"), "key": "kept: every other subject's digests stay recomputable",
            "ledgers": "counts unchanged; the subject's member digests joined the mandate's erased set"}


def report_text(report: dict) -> str:
    """The erasure's report as lines a person reads (counts and reasons only)."""
    lines = []
    for d in report["done"] + (report.get("hooks") or []):                      # W2114 - the hook table's rows too
        lines.append(f"  erased  {d['store']}: {d['removed']} ({d['what']}; by {d['by']})")
    for k in report["kept"]:
        lines.append(f"  kept    {k['what']}: {k['why']}")
    for e in report.get("entities") or []:
        lines.append(f"  kept    entity {e['entity']} whole: {', '.join(e['fields'])}: {e['kept']}")
    for k, n in sorted((report.get("records_by_account_id") or {}).items()):     # W2707
        lines.append(f"  found   {k}: {n} record(s) owned by the account's id, before the erasure")
    if report.get("stopped"):
        lines.append(f"  STOPPED at {report['stopped']['store']}: {report['stopped']['why']}")
    if report.get("account"):
        lines.append(f"  account: {report['account']}")
    if report.get("access"):
        lines.append(f"  access: {report['access']}")
    if report.get("not_reached"):
        lines.append(f"  NOT REACHED  {report['not_reached']}")
    if report.get("unowned"):                                                    # G186 (FU-3517)
        lines.append(f"  NOT REACHED  {report['unowned']}")
    if report.get("left_behind"):                                                # G186 step 4 (FU-3824)
        lines.append(f"  NOT REACHED  {report['left_behind']}")
    if report.get("older_copies"):
        lines.append(f"  OLDER COPIES  {report['older_copies']}")
    if report.get("external_calls"):
        lines.append(f"  external calls: {report['external_calls']}")
    if report.get("journal"):                                                    # W2114
        lines.append(f"  journal: {report['journal']}")
    lines.append(f"  {report['external']}")
    lines.append(f"  {report['periods']}")
    return "\n".join(lines)
