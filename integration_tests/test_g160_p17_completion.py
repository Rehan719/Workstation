"""Merged round G160 (P17.16 and P17.36): what was left of the two items that would hold the final audit.

Held here:
  FU-3064   the pages' own form of a streamed answer writes nothing, wherever it could; every page of the app that starts
            a run asks for AG-UI and tells the person the run is kept, for the server's own number of days; the row dropped
            on the decision and P17.16 marked
  FU-3450   each difference of our AP2 mandates from the published v0.2 is recorded with its reason, the same words in the
            module and the register, and covers every member the official SDK missed; a mandate that names no version is
            refused for that; nothing hands a mandate out, and an open row holds the outside step
  FU-2869, FU-3449, FU-3450   the two releases declared file by file: pending by name and never refused, the bundle still
            handed out, the rest never; the vendor command takes exactly the declared bytes, all or none, at the Owner's
            terminal alone, by review 1's one rule for a made-up person's examples; the Owner's commands are the ones the register needs
  P17.36    its ACCEPT read against the tree: neither clause names a vendored file

The published files themselves are not in this tree, so the release's whole drive is on stand-ins in a copy. Blinds:
S/plan/G160.blinds.md. Nothing here listens, connects outward or sets a switch."""
from __future__ import annotations

import ast
import asyncio
import hashlib
import importlib.util
import json
import logging
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "integration_tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from integration_tests.test_g21_agui import g21  # noqa: E402,F401

APP = "apps/workstation-superapp/src"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _json(rel: str):
    return json.loads(_read(rel))


def _script(name: str):
    spec = importlib.util.spec_from_file_location("g160_" + name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows():
    return {r["id"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}


# ══ FU-3064, P17.16 - what a streamed answer keeps ════════════════════════════════════════════════════════════════════
_WATCH = {"on": False, "seen": []}


def _hook(event, args):
    """Every file opened to write, moved or made, every process and connection, while the watch is on (an audit hook sees
    each one, by whatever name it was called; it cannot be removed, so it is inert outside the watch)."""
    if not _WATCH["on"]:
        return
    if event == "open":
        mode, flags = args[1], args[2] or 0
        if (isinstance(mode, str) and set(mode) & set("wax+")) or (mode is None and flags & 3):
            _WATCH["seen"].append((event, str(args[0])))
    elif event in ("os.mkdir", "os.rename", "os.link", "os.symlink", "socket.connect", "socket.sendto", "subprocess.Popen",
                   "sqlite3.connect"):
        _WATCH["seen"].append((event, str(args)[:200]))


sys.addaudithook(_hook)
MARK = "g160 made-up words of a person"


class _Asks:
    def __init__(self, header=None):
        self.headers = {} if header is None else {"x-ws-stream": header}


def test_g160_fu3064_the_pages_form_writes_nothing_no_log_no_store_no_trace(g21, caplog, capfd):  # noqa: F811
    """F1 the form driven to its end, by a reader that leaves and by a route that fails, over text, a stage, a comment and a
    frame that is not JSON, as a run and as a feed: no file is opened to write, nothing is made, moved, started or sent,
    no log line at any level and nothing printed holds the words, and no run is live; F2 the watch sees the same frames
    kept when AG-UI is asked for (it can fail); F3 the form and what it reads through call nothing that keeps."""
    AA, L = g21["AA"], g21["L"]
    caplog.set_level(logging.DEBUG)

    async def frames(fail=False):
        yield 'data: {"token": "%s"}\n\n' % MARK
        yield ": keep-alive\n\n"
        yield 'data: {"stage": "one", "content": "%s"}\n\n' % MARK
        yield "data: %s not json\n\n" % MARK
        if fail:
            raise RuntimeError("the route failed")

    async def read(header=None, feed=False, most=None, fail=False):
        got = []
        body = AA.respond(_Asks(header), frames(fail), route="/g160", user=None, feed=feed).body_iterator
        try:
            async for piece in body:
                got.append(piece)
                if most and len(got) >= most:
                    break
        except RuntimeError:
            pass
        finally:
            await body.aclose()
        return "".join(got)

    async def watched(**k):
        _WATCH["seen"] = []
        _WATCH["on"] = True
        try:
            return await read(**k)
        finally:
            _WATCH["on"] = False
    for k in ({}, {"feed": True}, {"most": 1}, {"fail": True}, {"header": "something-else"}):
        before = len(caplog.records)
        out = asyncio.run(watched(**k))
        assert MARK in out or k.get("most"), k
        assert _WATCH["seen"] == [], ("F1", k, _WATCH["seen"])
        assert not [r for r in caplog.records[before:] if MARK in r.getMessage() or MARK in str(r.exc_text or "")], ("F1", k)
        assert AA._LIVE == {}, "F1"
    said = capfd.readouterr()
    assert MARK not in said.out + said.err, "F1"
    assert MARK in asyncio.run(watched(header="ag-ui")) and _WATCH["seen"], "F2"
    assert any(MARK in p.read_text(encoding="utf-8") for p in g21["tmp"].rglob("*.jsonl")), "F2"
    tree = ast.parse(_read("agentic_core/interop/agui/adapter.py"))
    called = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name in ("_pages_form", "blocks", "_chunks", "_block"):
            called[fn.name] = {ast.unparse(c.func).rsplit(".", 1)[-1] for c in ast.walk(fn) if isinstance(c, ast.Call)}
    assert set(called) == {"_pages_form", "blocks", "_chunks", "_block"}, "F3"
    keeps = {x for x in set().union(*called.values()) if re.search(
        r"open|write|append_row|log|info|debug|warning|error|print|save|store|record|trace|emit|span|dump", x)}
    assert keeps == set() and L.KEEP_DAYS == 30, ("F3", keeps)


def test_g160_fu3064_every_page_that_starts_a_run_asks_for_ag_ui_and_says_its_run_is_kept():
    """W1 every file of the app that starts a run (calls aguiPost) draws the one sentence, exactly once, and it is one of the
    census's readers; W2 the two live feeds keep no run and draw none; W3 the sentence gives the server's own number of
    days and what removes the run; W4 the census is the tree's: every reader yes, no file no, and aguiPost sends the
    header that asks for AG-UI."""
    AC = _script("agui_census")
    starts, draws, feeds = set(), {}, set()
    for f in sorted((ROOT / APP).rglob("*.tsx")):
        rel = f.relative_to(ROOT).as_posix()
        if ".test." in rel:
            continue
        code = AC.code_only(f.read_text(encoding="utf-8"))
        if re.search(r"\baguiPost\s*(?:<[^(]*>)?\(", code):
            starts.add(rel)
        elif re.search(r"\baguiFeed\s*(?:<[^(]*>)?\(", code):
            feeds.add(rel)
        if "<RunKept" in code and not rel.endswith("/RunKept.tsx"):
            draws[rel] = code.count("<RunKept")
    assert len(starts) == 11 and len(feeds) == 2 and starts | feeds == set(AC.READERS), ("W1", starts ^ set(AC.READERS))
    assert draws == {r: 1 for r in starts}, ("W1, W2", starts ^ set(draws), draws)
    from agentic_core.interop.agui import log as L
    said = _read(f"{APP}/components/RunKept.tsx")
    assert f"export const KEPT_DAYS = {L.KEEP_DAYS};" in said and "up to ${KEPT_DAYS} days" in said, "W3"
    assert "kept in your own run log" in said and "Erasing your account removes it." in said, "W3"
    assert "agui_runs" in _read("agentic_core/auth/erase_person.py"), "W3"
    got = AC.measure()
    assert got == _json("docs/AGUI_CENSUS.json") and got["totals"]["no"] == 0, "W4"
    assert {r["agui"] for r in got["readers"]} == {"yes"} and len(got["readers"]) == 13, "W4"
    client = _read(f"{APP}/lib/agui.ts")
    post = client[client.index("export async function aguiPost"):]
    assert "[STREAM_HEADER]: STREAM_VALUE" in post[post.index("fetch(url"):][:300], "W4"


def test_g160_fu3064_the_decision_is_recorded_with_its_reason_and_the_item_is_marked():
    row = _rows()["FU-3064"]
    assert row["status"] == "dropped" and "DECIDED, not retired" in row["note"] and "keeps nothing" in row["note"]
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    item = fable[fable.index("\n P17.16 "):fable.index("\n P17.17 ")]
    assert re.match(r"\n P17\.16 ✅ DONE W\d+ AG-UI ACROSS EVERY WORKSPACE\.", item) and "test_g160_fu3064_" in item
    assert "dropped on that decision" in " ".join(item.split())


# ══ FU-3450 - our AP2 mandates and the published ones ═════════════════════════════════════════════════════════════════
def test_g160_fu8652_each_difference_is_recorded_with_its_reason_in_the_module_and_the_register():
    """D1 the register's list is the module's, word for word, each with a difference and a reason; D2 every member the
    official SDK missed or refused in our four kinds, and the typ it met in our chain, is in one of them (read from the
    kept run); D3 our open claims and closed hop still differ as said (a difference aligned is taken off the list);
    D4 the item that would first use a real party waits for them, by an open row, in the register and the plan; D5 no module
    outside the ap2 package and its own surface, flows and mapping hands a mandate anywhere."""
    from agentic_core.interop import versions as V
    from agentic_core.interop.ap2 import mandates as MD
    row = V.rows()["AP2"]
    assert [(d["name"], d["difference"], d["reason"]) for d in row["deviations"]] == list(MD.DEVIATIONS), "D1"
    assert all(len(d) > 40 and len(w) > 40 for _n, d, w in MD.DEVIATIONS), "D1"
    words = " ".join(d for _n, d, _w in MD.DEVIATIONS)
    said = _json("docs/ci_live_runs_2026-12-26.json")["kept"]["ap2"]["said"]
    missed = {m for x in said if " as the SDK's type: differs: " in x
              for m in re.findall(r"(\w+) (?:missing|list_type)", x)}
    assert len(missed) >= 7 and {m for m in missed if f"`{m}`" not in words} == set(), ("D2", missed)
    assert "`dc+sd-jwt`" in words and "`kb+sd-jwt`" in words and "`vct`" in words, "D2"
    #  G160's review: each line of the run that differs is one of these, the SDK's own first hop read here among them
    names = {"as the SDK's type": "constraints", "our chain as the SDK's chain": "chain", "the SDK's open mandate read here": "chain",
             "the SDK's chain as this platform's": "kind"}
    differ = [x for x in said if ": differs: " in x]
    assert len(differ) == 7 and all(any(k in x for k in names) for x in differ) and set(names.values()) <= {
        n for n, _d, _w in MD.DEVIATIONS}, "D2"
    chain = next(d for n, d, _w in MD.DEVIATIONS if n == "chain")
    assert "the first is not typed `dc+sd-jwt`" in chain and "`delegate_payload`" in chain, "D2"
    own = next(d for n, d, _w in MD.DEVIATIONS if n == "our own members")
    assert "`mode` and `merchant` are in every mandate" in own, "D2"
    src = _read("agentic_core/interop/ap2/mandates.py")
    code = src[src.index("class Refused"):]
    assert not re.search(r"vct|checkout_jwt|sd_hash|transaction_id|payment_instrument", code), "D3"
    assert '"approved_digest"' in code and 'isinstance(k, dict)' in code, "D3"
    carry = _rows()["FU-3482"]
    assert carry["status"] == "open" and carry["slot"] == "P17.38" and "P17.44" in carry["why"], "D4"
    assert "FU-3482" in row["activation_item"] and row["activation_item"].startswith("P17.44, which waits"), "D4"
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    item = " ".join(fable[fable.index("\n P17.44 "):fable.index("\n P17.45 ")].split())
    assert "WAITS ALSO (merged round G160" in item and "FU-3482" in item, "D4"
    users = {f.relative_to(ROOT).as_posix() for f in (ROOT / "agentic_core").rglob("*.py")
             if re.search(r"interop\.ap2(?:\.\w+)? import|import agentic_core\.interop\.ap2", f.read_text(encoding="utf-8"))}
    assert users == AP2_USERS, ("D5", users ^ AP2_USERS)
    for u in users:
        assert not re.search(r"\bhttpx\b|\brequests\.|urllib\.request|PeerSender|http\.client", _read(u)), ("D5", u)


#  the package, its surface's route, the checkout that reads a verified chain, and the translation table's rows
AP2_USERS = {"agentic_core/interop/translation.py", "agentic_core/interop/commerce/checkout.py", "agentic_core/api/ap2_surface.py",
             *(f"agentic_core/interop/ap2/{m}.py" for m in ("flows", "mandates", "trust", "closer"))}


def test_g160_fu8652_a_mandate_that_names_no_version_is_refused_for_that_and_nothing_is_loosened():
    """V1 no ap2_version (the published shape) is refused as naming none, never as v0.1; V2 v0.1 by its types or its
    version is refused as v0.1; V3 any other version is refused as another; V4 0.2 alone passes; V5 who may sign is as it
    was: a token of the published shape is refused before any key is read, and the surface's rule stands."""
    from agentic_core.interop.ap2 import mandates as MD, sdjwt as SJ
    no = {"vct": "mandate.checkout.1", "checkout_jwt": "e30.e30.e30", "checkout_hash": "x"}
    with pytest.raises(MD.Refused) as e:
        MD.check_version(no)
    assert "names no ap2_version" in str(e.value) and "v0.1" not in str(e.value) and e.value.status == 422, "V1"
    token = SJ.b64u(b'{"alg":"ES256","typ":"dc+sd-jwt"}') + "." + SJ.b64u(json.dumps(no).encode()) + ".AAAA~"
    with pytest.raises(MD.Refused, match="names no ap2_version"):
        MD.verify_chain(token, token, aud="a", nonce="n-" + "a" * 20)
    for bad in ({"type": "IntentMandate"}, {"type": "CartMandate", "ap2_version": "0.2"}, {"ap2_version": "0.1"},
                {"ap2_version": "0.1.0"}):
        with pytest.raises(MD.Refused, match="v0.1's"):
            MD.check_version(bad)
    for bad in ("0.3", "0.2.0", "0.10", "0.1\n", "", None, 0.2, ["0.2"], {"v": 1}):
        with pytest.raises(MD.Refused, match="another ap2_version"):
            MD.check_version({"type": "CheckoutMandate", "ap2_version": bad})
    assert MD.check_version({"type": "CheckoutMandate", "ap2_version": "0.2"}) is None, "V4"
    for surface in (None, object(), MD._Surface()):
        with pytest.raises(MD.Refused, match="trusted surface"):
            MD.sign_open({}, principal="platform", approval_id="x", surface=surface)
    #  the words of who may sign are the module's before this round, byte for byte (its sha256, comments and all)
    src = _read("agentic_core/interop/ap2/mandates.py")
    body = src[src.index("def sign_open("):src.index("def _unverified_payload(")]
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == SIGN_OPEN, "V5"


SIGN_OPEN = "f1599657f0452a11228f38da430f21ed4c690fb32b677e2165373cd639a89c08"


# ══ FU-2869, FU-3449, FU-3450 - the two releases, declared file by file ═══════════════════════════════════════════════
COMMERCE = {"schema.json": "agentic_checkout", **{f"schema.{n}.json": n for n in (
    "cart", "delegate_authentication", "delegate_payment", "discount", "extension", "feed")}}
AP2_SIX = {"open_checkout_mandate.json", "checkout_mandate.json", "open_payment_mandate.json", "payment_mandate.json",
           "checkout_receipt.json", "payment_receipt.json"}


def test_g160_the_two_releases_are_declared_whole_pending_by_name_and_the_bundle_is_not_refused():
    """R1 the commerce release's seven and AP2's six (with the seven shared types they refer to) are each declared with the
    published path, one commit, a licence and a sha256; R2 the check passes, and pending names exactly the files not yet
    vendored as declared, each once; R3 the checkout bundle is handed out by itself, and no other file of a pending
    release is; R4 the Collaboration Centre, the licence pack and the lab say pending, never pinned or whole.
    Read as the tree is, before the Owner's act or after it."""
    from agentic_core.interop import centre, versions as V
    PR = _script("protocol_register")
    rows = V.rows()
    acp, ap2 = (rows[n]["schema_release"] for n in ("ACP_COMMERCE", "AP2"))
    assert {f["name"]: f["source_path"] for f in acp["declared"]["files"]} == {
        k: f"spec/2026-04-17/json-schema/schema.{v}.json" for k, v in COMMERCE.items()}, "R1"
    names = {f["name"] for f in ap2["declared"]["files"]}
    assert AP2_SIX < names and len(names) == 13 and all(n.startswith("types/") for n in names - AP2_SIX), "R1"
    assert all(f["source_path"] == "code/sdk/schemas/ap2/" + f["name"] for f in ap2["declared"]["files"]), "R1"
    assert acp["declared"]["commit"].startswith("17adf494") and ap2["declared"]["commit"] in rows["AP2"]["sdk"]["packages"][0]
    assert all(r["declared"]["licence"].startswith("Apache-2.0") for r in (acp, ap2)), "R1"
    assert {f["name"] for f in acp["declared"]["files"] if f["rule"] != "personal_examples_removed/1"} == {
        "schema.extension.json", "schema.feed.json"} and {f["rule"] for f in ap2["declared"]["files"]} == {None}, "R1"
    assert {f["name"] for r in (acp, ap2) for f in r["declared"]["files"] if f["stands_alone"]} == {"schema.json"}, "R1"
    assert PR.problems() == [], "R2"
    for ns, rel in (("ACP_COMMERCE", acp), ("AP2", ap2)):
        held = {f["path"]: f for f in rows[ns]["schema_files"]}
        want = {rel["folder"] + f["name"] for f in rel["declared"]["files"]
                if not (h := held.get(rel["folder"] + f["name"])) or f["rule"] and "derived_from" not in h}
        got = [p.split(" (", 1)[0] for n, p in V.pending() if n == ns]
        assert sorted(got) == sorted(want), ("R2", ns)
        state = V.release_state(ns)
        assert state["state"] == ("pending" if want else "whole"), ("R2", state)
        proved = centre.namespace_states(rows[ns], None, {})["states"]["verified"]
        assert (proved["value"] is True) is (not want), ("R4", proved)
        for i in range(len(rows[ns]["schema_files"]) + 1):
            own = ns == "ACP_COMMERCE" and i == 0
            if own or (not want and i < len(rows[ns]["schema_files"])):
                assert V.schema(ns, None, i).is_file(), ("R3", ns, i)
            else:
                with pytest.raises(V.Refused, match="pending" if want else "no schema file"):
                    V.schema(ns, None, i)
    from agentic_core.interop import protocol_lab as PL
    assert "AP2" in {n["namespace"] for n in PL.revisions("same")["not_run"]}, "R4"
    left = {p.split(" (", 1)[0] for _n, p in V.pending() if "declared, not vendored" in p}
    assert {f["path"] for f in _json("docs/IP_LICENCE_PACK.json")["vendored"]["pending"]} == left, "R4"


def _published(i: int) -> bytes:
    """A stand-in for a published file whose examples write a made-up person, a card's holder and a device's address, beside
    an example of none, a property and a definition CALLED example, and a date in prose."""
    ex = {"name": "Made Upname", "email": "made.up@" + "example.com", "phone": "+44 0000 000000"}
    card = {"type": "card", "number": "0000000000000000", "exp_month": "01", "name": "Made Upname"}
    return json.dumps({"title": f"part {i}", "$defs": {
        "example": {"type": "string"}, "Card": {"type": "object", "examples": [card, {"type": "card"}]},
        "Device": {"type": "object", "example": {"via": {"ip_address": "192.0." + "2.1"}}},
        "Buyer": {"type": "object", "example": ex, "properties": {
            "example": {"type": "string"}, "kind": {"enum": ["a", "b"], "default": "a", "example": "a"},
            "phone": {"type": "string", "description": "E.164 (for instance +440000000000), since 2026-01-27"}}}}},
        indent=2).encode()


def _copy(tmp_path, monkeypatch, plant=None):
    """A root whose ACP_COMMERCE is a declared release of stand-ins, its bundle already stored as published, and AP2's."""
    from agentic_core import config
    from agentic_core.interop import versions as V
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    root, checkout = tmp_path / "root", tmp_path / "checkout"
    reg = _json(V.REGISTER_REL)
    (root / "docs").mkdir(parents=True)
    reg["rows"] = [r for r in reg["rows"] if r["namespace"] in ("ACP_COMMERCE", "AP2")]
    n = 0
    for r in reg["rows"]:
        d = r["schema_release"]["declared"]
        r["schema_files"] = []
        for f in d["files"]:
            body = _published(n) if f["rule"] else json.dumps({"title": f"part {n}"}).encode()
            n += 1
            f["sha256"] = hashlib.sha256(body).hexdigest()
            p = checkout / f["source_path"]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body.replace(b"\n", b"\r\n"))     # as a Windows checkout may write it
            if f["name"] == "schema.json":
                r["schema_files"].append({"path": r["schema_release"]["folder"] + f["name"], "source_repo": r["schema_release"][
                    "source_repo"], "source_path": f["source_path"], "commit": d["commit"], "sha256": f["sha256"],
                    "read_on": "2026-12-23"})
                q = root / r["schema_release"]["folder"] / f["name"]
                q.parent.mkdir(parents=True, exist_ok=True)
                q.write_bytes(body)
    if plant:
        plant({r["namespace"]: r for r in reg["rows"]})
    (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
    return root, checkout


def test_g160_the_owners_one_command_vendors_a_release_whole_with_no_example_of_a_person_left(tmp_path, monkeypatch):
    """O1 in this session the command is refused and writes nothing; O2 before it, the bundle is handed out and each other
    file is refused as pending; O3 one file missing or of another byte: refused, nothing written; O4 at the terminal every
    pending file is stored, the bundle again without its examples, the release is whole, run twice it does nothing, and
    the check re-derives each from the published file; O5 no person, card, address or number is left, while an example of
    none, a property, a definition, an enum, a default and a date stay; O6 one file by itself (--add) takes the declared bytes alone."""
    from agentic_core.interop import versions as V
    PR = _script("protocol_register")
    ok = lambda: None  # noqa: E731
    root, checkout = _copy(tmp_path, monkeypatch)
    state = lambda: {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}  # noqa: E731
    before = state()
    with pytest.raises(SystemExit, match="Owner's act|terminal"):
        PR.vendor_release("ACP_COMMERCE", checkout, root=root)
    assert state() == before and V.verify(root) == [], "O1"
    assert V.release_state("ACP_COMMERCE", root)["state"] == "pending" and V.schema("ACP_COMMERCE", root).is_file(), "O2"
    for ns, i in (("ACP_COMMERCE", 1), ("AP2", 0)):
        with pytest.raises(V.Refused, match="pending"):
            V.schema(ns, root, i)
    last = checkout / "spec/2026-04-17/json-schema/schema.feed.json"
    good = last.read_bytes()
    last.write_bytes(good.replace(b"part", b"Part"))
    with pytest.raises(SystemExit, match="sha256"):
        PR.vendor_release("ACP_COMMERCE", checkout, root=root, terminal_check=ok)
    last.unlink()
    with pytest.raises(SystemExit, match="could not be read"):
        PR.vendor_release("ACP_COMMERCE", checkout, root=root, terminal_check=ok)
    assert state() == before, "O3"
    last.write_bytes(good)
    assert len(PR.vendor_release("ACP_COMMERCE", checkout, root=root, terminal_check=ok)) == 7, "O4"
    assert len(PR.vendor_release("AP2", checkout, root=root, terminal_check=ok)) == 13, "O4"
    after = state()
    assert PR.vendor_release("ACP_COMMERCE", checkout, root=root, terminal_check=ok) == [] and state() == after, "O4"
    files = V.rows(root)["ACP_COMMERCE"]["schema_files"]
    derived = {f["path"].rsplit("/", 1)[1] for f in files if "derived_from" in f}
    assert derived == set(COMMERCE) - {"schema.extension.json", "schema.feed.json"}, "O4"
    published = [checkout / f["source_path"] for f in files if "derived_from" in f]
    assert V.pending(root) == [] and V.verify(root, published) == [], "O4"
    assert files[0]["path"].endswith("/schema.json") and files[0]["derived_from"]["upstream_sha256"] != files[0]["sha256"], "O4"
    for i, f in enumerate(files):
        text = V.schema("ACP_COMMERCE", root, i).read_text(encoding="utf-8")
        if "derived_from" not in f:
            continue
        assert not re.search(r"Upname|@|\+44|0000|192\.0", text), "O5"
        d = json.loads(text)["$defs"]
        assert d["example"] == {"type": "string"} and d["Buyer"]["properties"]["example"] == {"type": "string"}, "O5"
        assert d["Buyer"]["properties"]["kind"] == {"enum": ["a", "b"], "default": "a", "example": "a"}, "O5"
        assert "example" not in d["Buyer"] and "example" not in d["Device"] and d["Card"]["examples"] == [{"type": "card"}], "O5"
        assert d["Buyer"]["properties"]["phone"]["description"] == "E.164 (for instance [example removed]), since 2026-01-27", "O5"
    root2, checkout2 = _copy(tmp_path / "two", monkeypatch)
    f = next(x for x in V.rows(root2)["AP2"]["schema_release"]["declared"]["files"] if x["name"] == "payment_mandate.json")
    c = V.rows(root2)["AP2"]["schema_release"]["declared"]["commit"]
    other = checkout2 / "other.json"
    other.write_bytes(b"{}")
    for args in ((other, hashlib.sha256(b"{}").hexdigest(), c, f["source_path"]),
                 (checkout2 / f["source_path"], f["sha256"], "d" * 40, f["source_path"]),
                 (checkout2 / f["source_path"], f["sha256"], c, "code/other.json")):
        with pytest.raises(SystemExit, match="declares"):
            PR.vendor("AP2", *args, root=root2, terminal_check=ok, add=f["name"])
    PR.vendor("AP2", checkout2 / f["source_path"], f["sha256"], c, f["source_path"], root=root2, terminal_check=ok, add=f["name"])
    assert len([1 for n, _p in V.pending(root2) if n == "AP2"]) == 12 and V.verify(root2) == [], "O6"
    with pytest.raises(V.Refused, match="pending"):
        V.schema("AP2", root2)                               # vendored, and still not handed out: its release is not whole
    with pytest.raises(SystemExit, match="file by file"):
        PR.vendor("ACP_COMMERCE", other, hashlib.sha256(b"{}").hexdigest(), c, "x.json", root=root2, terminal_check=ok)


@pytest.mark.parametrize("why, plant", [
    ("every file it expects", lambda r: r["AP2"]["schema_release"]["declared"]["files"].pop()),
    ("exactly name", lambda r: r["AP2"]["schema_release"]["declared"]["files"][0].update(rule="another/1")),
    ("exactly name", lambda r: r["AP2"]["schema_release"]["declared"]["files"][0].update(sha256=None)),
    ("exactly name", lambda r: r["AP2"]["schema_release"]["declared"]["files"][0].update(source_path="../x.json")),
    ("licence", lambda r: r["AP2"]["schema_release"]["declared"].update(licence=" ")),
    ("40-digit", lambda r: r["AP2"]["schema_release"]["declared"].update(commit="b4587ac1")),
    ("exactly commit", lambda r: r["AP2"]["schema_release"]["declared"].pop("ruling")),
    ("one it declares", lambda r: r["ACP_COMMERCE"]["schema_files"][0].update(
        path=r["ACP_COMMERCE"]["schema_release"]["folder"] + "other.json")),
    ("published file, commit and path", lambda r: r["ACP_COMMERCE"]["schema_files"][0].update(sha256="a" * 64)),
])
def test_g160_a_declaration_that_is_not_whole_or_a_file_that_is_not_the_declared_one_is_refused(tmp_path, monkeypatch, why, plant):
    from agentic_core.interop import versions as V
    root, _c = _copy(tmp_path, monkeypatch, plant)
    with pytest.raises(V.Refused, match=re.escape(why)):
        V.read_register(root)


def test_g160_a_file_said_to_stand_alone_reads_nothing_outside_itself(tmp_path, monkeypatch):
    """The one file handed out before its release is whole: a $ref to another file is a problem of the check."""
    from agentic_core.interop import versions as V
    root, _c = _copy(tmp_path, monkeypatch)
    reg = _json_at(root / V.REGISTER_REL)
    row = next(r for r in reg["rows"] if r["namespace"] == "ACP_COMMERCE")
    body = b'{"$ref": "schema.cart.json#/$defs/Cart"}'
    (root / row["schema_files"][0]["path"]).write_bytes(body)
    sha = hashlib.sha256(body).hexdigest()
    row["schema_files"][0]["sha256"] = row["schema_release"]["declared"]["files"][0]["sha256"] = sha
    (root / V.REGISTER_REL).write_text(json.dumps(reg), encoding="utf-8")
    assert [p for p in V.verify(root) if "stand alone" in p], V.verify(root)


def _json_at(p: pathlib.Path):
    return json.loads(p.read_text(encoding="utf-8"))


def test_g160_nothing_in_the_product_reads_a_file_that_is_not_here():
    """No module names one of the pending files or AP2's folder, and the one reader of ACP_COMMERCE's schema asks for the
    bundle (no index): the half not vendored has no reader, before the Owner's act or after it."""
    reads = {}
    for f in (ROOT / "agentic_core").rglob("*.py"):
        rel, t = f.relative_to(ROOT).as_posix(), f.read_text(encoding="utf-8")
        assert not re.search(r"interop/schemas/ap2\b|schema\.(?:cart|delegate_\w+|discount|extension|feed)\.json", t), rel
        for m in re.finditer(r"\bschema\(\s*(NAMESPACE|\"(?:AP2|ACP_COMMERCE)\")([^)]*)\)", t):
            if m.group(1) != "NAMESPACE" or "/commerce/" in rel or "/ap2/" in rel:
                reads[rel] = m.group(2)
    assert reads == {"agentic_core/interop/commerce/types.py": ""}, reads


def _the_block() -> str:
    """The Owner's one PowerShell block, as docs/OWNER_SITTINGS.md holds it now."""
    doc = _read("docs/OWNER_SITTINGS.md")
    part = doc[doc.index("### The published schemas, one act"):].split("\n## ", 1)[0]
    return re.search(r"^```powershell\n(.*?)^```", part, re.M | re.S).group(1)


def test_g160_the_owners_commands_are_the_registers_own():
    """One block of docs/OWNER_SITTINGS.md: it fetches each declared repository at the declared commit, runs vendor-release
    for every release declared and pending in form, then the check with every published file whose stored copy is derived;
    each python command is one the script has, and it ends by deleting the folder."""
    from agentic_core.interop import versions as V
    PR = _script("protocol_register")
    doc = _read("docs/OWNER_SITTINGS.md")
    part = doc[doc.index("### The published schemas, one act"):]
    blocks = re.findall(r"^```powershell\n(.*?)^```", part.split("\n## ", 1)[0], re.M | re.S)
    assert len(blocks) == 1, "one block"
    b = _the_block()
    assert b == blocks[0] and b.isascii(), "Windows PowerShell 5.1 reads a file without a mark in the machine's own code page"
    declared = {n: r["schema_release"] for n, r in V.rows().items() if "declared" in (r.get("schema_release") or {})}
    assert set(re.findall(r"vendor-release (\w+) ", b)) == set(declared) == {"ACP_COMMERCE", "AP2"}
    for rel in declared.values():
        assert f'"{rel["source_repo"]}" "{rel["declared"]["commit"]}"' in b, rel["source_repo"]
    named = next(ln for ln in b.splitlines() if "$up = " in ln)
    assert set(re.findall(r'"(\w+)"(?=,| \|)', named)) == {COMMERCE[f["name"]] for f in declared["ACP_COMMERCE"]["declared"][
        "files"] if f["rule"]} and "acp/spec/2026-04-17/json-schema/schema.$_.json" in named
    assert "check @up" in b and '"--upstream"; Join-Path' in b and "finally {" in b.splitlines()[-2] and "Remove-Item" in b.splitlines()[-2]
    #  pasted into a window, each line runs whatever the one before did: the whole is one script block, so a stop stops it
    assert b.startswith("& {\n") and b.endswith("}\n") and all(
        re.search(r'; ok "[^"]+\."( }| \)|)$|; \$bad \+= \$LASTEXITCODE$', ln) for ln in b.splitlines()
        if re.match(r"\s*(?:\$\w+ = )?(?:python|git) ", ln)), "a step's failure is read, and said in a sentence"
    assert set(re.findall(r"protocol_register\.py ([a-z-]+)", b)) == {"vendor-release", "check"}
    #  G160's review: a folder that is not the clone, or a python that is not its venv's, stops it before anything is fetched;
    #  a git status that failed is not read as "nothing changed"; and the words say the commit still has to be pushed
    first = b.index('    get-at "acp"')
    assert b.index('Test-Path "docs/PROTOCOL_REGISTER.json"') < first and b.index("import agentic_core") < first
    assert "$changed = git status --porcelain -- $mine; ok" in b and "if (git " not in b
    #  the coordinator's order after the review: it pushes its own commit itself, once and by no other form, from a branch of the
    #  Owner's own with nothing uncommitted and nothing unpushed, and a stop puts back exactly what it changed
    assert re.findall(r"^\s*(git push.*?);", b, re.M) == ["git push -q"]
    assert b.index("$edited -or $added") < b.index("$start -ne $there") < first < b.index("git push -q") < b.index("git reset -q --soft $start")
    said = " ".join(part.split("\n## ", 1)[0].split())
    assert "pushed" in said and "Set-ExecutionPolicy -Scope Process" in said
    assert callable(PR.vendor_release) and not re.search(r"--force|--no-verify|--hard", b)


# ── the Owner's block, run (on Windows only) ──────────────────────────────────────────────────────────────────────────
#  Nobody could run PowerShell where the block was written, so it proves itself on the Windows run after it lands. The block
#  is read from the document, never copied here. Everything around it is made up: a repository, its bare remote, the two
#  publishers' repositories, and a stand-in for the register's command that only holds bytes to digests (the real command has
#  its own guards above, and refuses outside the Owner's terminal). git may use local files only (GIT_ALLOW_PROTOCOL), and a
#  git.cmd first on the PATH answers the two downloads from the made-up publishers.
ON_WINDOWS = pytest.mark.skipif(os.name != "nt", reason="the Owner's block is PowerShell for Windows: it is run on Windows only")
SHELLS = ("powershell", "pwsh")
COMMERCE_FILES = [f"spec/2026-04-17/json-schema/schema.{n}.json" for n in (
    "agentic_checkout", "cart", "delegate_authentication", "delegate_payment", "discount", "extension", "feed")]
STAND_IN_COMMAND = '''\
import hashlib, json, pathlib, sys
REG = pathlib.Path("docs/PROTOCOL_REGISTER.json")
reg = json.loads(REG.read_text())
if sys.argv[1] == "vendor-release":
    ns, src = sys.argv[2], pathlib.Path(sys.argv[3])
    got = {rel: (src / rel).read_bytes() for rel in reg[ns]["files"]}
    if any(hashlib.sha256(got[rel]).hexdigest() != sha for rel, sha in reg[ns]["files"].items()):
        sys.exit("refused: its sha256 is not the declared one")
    for rel, body in got.items():
        to = pathlib.Path("agentic_core/interop/schemas") / ns.lower() / rel.rsplit("/", 1)[-1]
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_bytes(body)
    reg[ns]["pending"] = False
    REG.write_text(json.dumps(reg))
elif sys.argv[1] == "check":
    ups = [pathlib.Path(b) for a, b in zip(sys.argv[2::2], sys.argv[3::2]) if a == "--upstream"]
    if len(set(ups)) != 5 or not all(p.is_file() for p in ups) or any(r["pending"] for r in reg.values()):
        sys.exit("refused: the check")
else:
    sys.exit("refused: no such command")
'''
STAND_IN_GIT = '''\
import json, os, pathlib, subprocess, sys
at = json.loads((pathlib.Path(__file__).parent / "stand.json").read_text())
args = sys.argv[1:]
out = [i for i, a in enumerate(args) if "://" in a]
if out:
    i = out[0]
    name = args[i].removeprefix("https://github.com/")
    if "fetch" not in args or at["mode"] == "no download" or name not in at["repos"]:
        sys.exit(128)
    with open(at["asked"], "a") as f:
        f.write(name + " " + args[i + 1] + chr(10))
    args[i:i + 2] = [pathlib.Path(at["repos"][name]).as_uri(), "HEAD"]
sys.exit(subprocess.run([at["git"], *args]).returncode)
'''


def _close(text: str) -> str:
    """A text without its white space: a console wraps a long line where it likes."""
    return "".join(text.split())


class _Sitting:
    """A made-up clone on a branch of the Owner's own, its bare remote, and the publishers' made-up repositories."""

    def __init__(self, at: pathlib.Path):
        self.real = shutil.which("git")
        self.clone, self.remote, self.bin, self.temp = at / "a clone", at / "remote.git", at / "bin", at / "temp"
        for d in (self.clone, self.bin, self.temp):
            d.mkdir(parents=True)
        (at / "gitconfig").write_text("[user]\n\tname = Made Up\n\temail = made-up@example.invalid\n[core]\n\tautocrlf = false\n"
                                      "[init]\n\tdefaultBranch = main\n[safe]\n\tdirectory = *\n", encoding="utf-8")
        drop = ("PYTHONPATH", "PSMODULEPATH", "PYTHONSAFEPATH")      # PowerShell 7's own module folders stop 5.1 from starting whole
        self.env = {k: v for k, v in os.environ.items() if k.upper() not in drop and not k.upper().startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=str(at / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
                        GIT_TERMINAL_PROMPT="0", TEMP=str(self.temp), TMP=str(self.temp), PYTHONDONTWRITEBYTECODE="1",
                        PATH=os.pathsep.join([str(self.bin), str(pathlib.Path(sys.executable).parent), os.environ["PATH"]]))
        self.asked, self.repos, files = at / "asked.txt", {}, {}
        for ns, repo, rels in (("ACP_COMMERCE", "agentic-commerce-protocol/agentic-commerce-protocol", COMMERCE_FILES),
                               ("AP2", "google-agentic-commerce/AP2", ["code/a.json", "code/b.json"])):
            pub = self.repos[repo] = at / "publishers" / ns
            for rel in rels:
                (pub / rel).parent.mkdir(parents=True, exist_ok=True)
                (pub / rel).write_bytes(json.dumps({"made up": rel}).encode())
            self.git("init", "-q", cwd=pub)
            self.commit(pub)
            files[ns] = {"pending": True, "files": {r: hashlib.sha256((pub / r).read_bytes()).hexdigest() for r in rels}}
        for rel, text in (("docs/PROTOCOL_REGISTER.json", json.dumps(files)), ("scripts/protocol_register.py", STAND_IN_COMMAND),
                          ("agentic_core/__init__.py", ""), ("agentic_core/interop/__init__.py", ""),
                          ("agentic_core/interop/versions.py", ""), ("agentic_core/interop/schemas/mcp/schema.json", "{}"),
                          ("README.md", "made up")):
            (self.clone / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.clone / rel).write_bytes(text.encode())
        self.git("init", "-q", "--bare", str(self.remote), cwd=at)
        self.git("init", "-q")
        self.commit(self.clone)
        self.git("checkout", "-q", "-b", "the-owners-own")
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "-q", "-u", "origin", "main", "the-owners-own")
        (self.bin / "git_stand_in.py").write_text(STAND_IN_GIT, encoding="utf-8")
        (self.bin / "git.cmd").write_bytes(f'@"{sys.executable}" "%~dp0git_stand_in.py" %*\r\n@exit /b %ERRORLEVEL%\r\n'.encode())
        self.mode("")

    def mode(self, m: str) -> None:
        (self.bin / "stand.json").write_text(json.dumps({"mode": m, "git": self.real, "asked": str(self.asked),
                                                         "repos": {k: str(v) for k, v in self.repos.items()}}), encoding="utf-8")

    def git(self, *a, cwd=None) -> str:
        r = subprocess.run([self.real, *a], cwd=cwd or self.clone, env=self.env, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, (a, r.stderr)
        return r.stdout.strip()

    def commit(self, at: pathlib.Path, said: str = "made up") -> None:
        self.git("add", "-A", cwd=at)
        self.git("commit", "-q", "-m", said, cwd=at)

    def state(self):
        """Everything a stop may not change: each file's bytes, the branch, its commit, the index, and the remote."""
        held = {f.relative_to(self.clone).as_posix(): f.read_bytes() for f in self.clone.rglob("*")
                if f.is_file() and ".git" not in f.relative_to(self.clone).parts}
        return held, self.git("rev-parse", "HEAD"), self.git("rev-parse", "--abbrev-ref", "HEAD"), \
            self.git("status", "--porcelain"), self.git("for-each-ref", cwd=self.remote)

    def paste(self, shell: str, cwd=None) -> str:
        """The document's block, with the line ends Windows gives it, run by this PowerShell; what it printed."""
        exe = shutil.which(shell)
        if exe is None and shell == "pwsh" and not os.environ.get("CI"):
            pytest.skip("PowerShell 7 is not on this machine; Windows PowerShell 5.1 is, and has its own case")
        assert exe, f"{shell} is not on this machine"
        script = self.temp.parent / "block.ps1"
        script.write_bytes(_the_block().replace("\n", "\r\n").encode("ascii"))
        r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                           cwd=cwd or self.clone, env=self.env, capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
        self.err = r.stderr.decode("utf-8", "replace")
        assert list(self.temp.glob("schemas-*")) == [], "the downloads were left behind"
        return _close(r.stdout.decode("utf-8", "replace"))


@ON_WINDOWS
@pytest.mark.parametrize("shell", SHELLS)
def test_g160_on_windows_the_owners_block_is_whole_powershell(tmp_path, shell):
    exe = shutil.which(shell)
    if exe is None and shell == "pwsh" and not os.environ.get("CI"):
        pytest.skip("PowerShell 7 is not on this machine; Windows PowerShell 5.1 is, and has its own case")
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    (tmp_path / "parse.ps1").write_text(
        "param($p)\n$t = $null; $e = $null\n"
        "[void][System.Management.Automation.Language.Parser]::ParseFile($p, [ref]$t, [ref]$e)\n"
        "foreach ($x in $e) { [Console]::Out.WriteLine($x.Message) }\n"
        "[Console]::Out.WriteLine(\"tokens \" + $t.Count + \" errors \" + $e.Count + \" version \" + $PSVersionTable.PSVersion.Major)\n",
        encoding="ascii")

    def errors(text: str):
        (tmp_path / "block.ps1").write_bytes(text.replace("\n", "\r\n").encode("ascii"))
        r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(tmp_path / "parse.ps1"),
                            str(tmp_path / "block.ps1")], env=env, capture_output=True, text=True, timeout=120)
        m = re.search(r"tokens (\d+) errors (\d+) version (\d+)", r.stdout)
        assert m and int(m.group(1)) > 100, r.stdout + r.stderr
        assert (int(m.group(3)) == 5) == (shell == "powershell"), "the wrong PowerShell answered"
        return int(m.group(2)), r.stdout
    n, said = errors(_the_block())
    assert n == 0, said
    assert errors(_the_block().rstrip()[:-1])[0] > 0             # and the parser does see a block that is not whole


@ON_WINDOWS
@pytest.mark.parametrize("shell", SHELLS)
def test_g160_on_windows_the_owners_block_ends_with_the_files_committed_and_pushed(tmp_path, shell):
    s = _Sitting(tmp_path)
    (s.clone / "a note of the Owner.txt").write_text("not git's", encoding="utf-8")      # an untracked file elsewhere stops nothing
    before = s.git("rev-parse", "HEAD")
    said = s.paste(shell)
    assert said.endswith(_close("done: the files are committed and pushed to the-owners-own.")) and "stopped:" not in said, (said, s.err)
    assert s.git("rev-parse", "HEAD~1") == before and s.git("status", "--porcelain", "--untracked-files=no") == ""
    assert s.git("rev-parse", "the-owners-own", cwd=s.remote) == s.git("rev-parse", "HEAD")
    assert s.git("rev-parse", "main", cwd=s.remote) == before
    want = {"docs/PROTOCOL_REGISTER.json", "agentic_core/interop/schemas/ap2/a.json", "agentic_core/interop/schemas/ap2/b.json",
            *("agentic_core/interop/schemas/acp_commerce/" + f.rsplit("/", 1)[1] for f in COMMERCE_FILES)}
    assert set(s.git("diff", "--name-only", "HEAD~1", "HEAD").splitlines()) == want
    asked = [ln.split() for ln in s.asked.read_text().splitlines()]
    assert sorted(a[0] for a in asked) == sorted(s.repos) and all(f'"{r}" "{c}"' in _the_block() for r, c in asked)
    #  run again: nothing to do, and said
    again = s.state()
    said = s.paste(shell)
    assert "nothingtocommit" in said and "stopped:" not in said and s.state() == again, (said, s.err)


@ON_WINDOWS
@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize("case, words", [
    ("folder", "this is not the clone's own folder"), ("venv", "the clone's venv is not active"),
    ("branch", "the branch here is main, not your own"), ("dirty", "there are changes here that are not committed"),
    ("stray", "there are changes here that are not committed"), ("behind", "this branch and its copy on GitHub differ"),
    ("digest", "the AP2 files were refused"), ("download", "the download from github.com/agentic-commerce-protocol/"),
    ("push", "GitHub refused the push")])
def test_g160_on_windows_the_owners_block_stops_with_a_sentence_and_changes_nothing(tmp_path, shell, case, words):
    s = _Sitting(tmp_path)
    cwd = None
    if case == "folder":
        cwd = s.clone / "docs"
    elif case == "venv":
        (s.clone / "agentic_core/interop/versions.py").write_text("import a_module_of_the_venv_only\n", encoding="utf-8")
        s.commit(s.clone)
        s.git("push", "-q")
    elif case == "branch":
        s.git("checkout", "-q", "main")
    elif case == "dirty":
        (s.clone / "README.md").write_text("the Owner's own edit", encoding="utf-8")
    elif case == "stray":
        (s.clone / "agentic_core/interop/schemas/mine.json").write_text("{}", encoding="utf-8")
    elif case == "behind":
        s.git("commit", "-q", "--allow-empty", "-m", "made up")
        s.git("push", "-q")
        s.git("reset", "-q", "--hard", "HEAD~1")
    elif case == "digest":                                       # the second release, once the first is already written
        pub = s.repos["google-agentic-commerce/AP2"]
        (pub / "code/b.json").write_text("{}", encoding="utf-8")
        s.commit(pub)
    elif case == "download":
        s.mode("no download")
    elif case == "push":
        hook = s.remote / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_bytes(b"#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
    before = s.state()
    said = s.paste(shell, cwd)
    assert _close(f"stopped: {words}") in said and said.endswith("Nothingwaschanged.") and "done:" not in said, (said, s.err)
    assert s.state() == before


# ══ P17.36, clause by clause ══════════════════════════════════════════════════════════════════════════════════════════
def test_g160_p1736_neither_clause_of_its_accept_names_a_vendored_file_and_what_holds_it_is_said():
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    item = " ".join(fable[fable.index("\n P17.36 "):fable.index("\n P17.37 ")].split())
    assert "ACCEPT: (1) every attack row names its guard; (2) P17.1-P17.36 before P5.22." in item
    accept = item[item.index("ACCEPT:"):item.index("DEPENDS:")] + item[item.index("STATEMENT:"):item.index("ACCEPT:")]
    assert not re.search(r"vendor|schema file|terminal|the Owner", accept)
    assert "JUDGED (merged round G160" in item and "P17.35" in item[item.index("JUDGED"):]
    rows = _rows()
    for i in ("FU-2869", "FU-3449", "FU-3450"):         # what is left of each is the Owner's one act, so it is the Owner's row
        assert "G160" in str(rows[i].get("note")) and (rows[i]["slot"] == "OWNER" or rows[i]["status"] == "done"), i
