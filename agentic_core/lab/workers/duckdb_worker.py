"""BM-27 (W3128; merged round G60; P16.38) - THE DUCKDB ADAPTER: fast profiling of one large staged file, loaded by
file path only by agentic_core/lab/_ext_child.py in DuckDB's own worker environment (locks/worker/duckdb.txt, pending
until the Owner pins it), under the sandbox block with the network none. It is never imported by the product (the
worker-only finder refuses `duckdb`), and the product's lock and image never hold DuckDB.

handle({op: "profile", file, kind}) opens an in-memory database, turns off every extension load and every remote
file system and locks that configuration, then summarises the one file in its own work folder (a copy ext_runner
wrote there; never a path of the product's), read only. It answers, by column, the name, the type, the count, the share
of empty cells and the estimate of distinct values: never a value of a record (no minimum, maximum or quantile).

handle({op: "refusals"}) (round G102; FU-2979's ACCEPT) opens the same locked connection and tries, in it, what the
settings must refuse: loading an extension, reading a remote path (a loopback literal's port nobody serves; the block
refuses any connection besides) and changing a setting after the lock. It answers each as refused or not, by its
error's class only, and touches no file. The standard library only at module level."""

import os
import re

NAME = re.compile(r"^staged\.(csv|jsonl)$")
READERS = {"csv": "read_csv", "json": "read_json"}


LOCKED = ("SET autoinstall_known_extensions = false", "SET autoload_known_extensions = false",
          "SET disabled_filesystems = 'HTTPFileSystem'", "SET lock_configuration = true")
#  G102: what the locked connection must refuse (FU-2979's ACCEPT): an extension's load, a remote path, a setting
TRIES = (("extension_load", "LOAD httpfs"),
         ("remote_path", "SELECT * FROM read_csv('http://127.0.0.1:9/staged.csv')"),
         ("setting_after_lock", "SET autoload_known_extensions = true"))


def _locked():
    import duckdb
    con = duckdb.connect(":memory:")
    for stmt in LOCKED:
        con.execute(stmt)
    return duckdb, con


def _refusals():
    duckdb, con = _locked()
    out = {}
    try:
        for name, stmt in TRIES:
            try:
                con.execute(stmt).fetchall()
                out[name] = {"refused": False, "error": None}
            except Exception as e:              # noqa: BLE001 - the class only, never the message
                out[name] = {"refused": True, "error": e.__class__.__name__}
    finally:
        con.close()
    return {"tries": out, "library_version": duckdb.__version__}


def handle(request):
    if request.get("op") == "refusals":
        return _refusals()
    if request.get("op") != "profile":
        raise ValueError("the operations are profile and refusals")
    name, kind = request.get("file"), request.get("kind")
    if not isinstance(name, str) or not NAME.match(name) or kind not in READERS:
        raise ValueError("a staged file in the work folder, csv or json")
    path = os.path.join(os.getcwd(), name)
    if not os.path.isfile(path) or os.path.islink(path):
        raise ValueError("the staged copy is not in the work folder")
    duckdb, con = _locked()
    try:
        rows = con.execute(f"SUMMARIZE SELECT * FROM {READERS[kind]}(?)", [path]).fetchall()
        names = [d[0] for d in con.description]
    finally:
        con.close()
    out = []
    for r in rows:
        d = dict(zip(names, r))
        out.append({"column": str(d.get("column_name")), "type": str(d.get("column_type")),
                    "count": int(d.get("count") or 0), "null_share": str(d.get("null_percentage")),
                    "distinct_estimate": int(d.get("approx_unique") or 0)})
    return {"columns": out, "library_version": duckdb.__version__}
