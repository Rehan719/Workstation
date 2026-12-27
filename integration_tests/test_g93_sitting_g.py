"""G93 (W3425): the Owner's sitting G of 23 Dec 2026 carried onto the tree, with its fixes. The A2A reader reads the
schema the Owner vendored (its file-style references resolved inside the file, its definitions by their real names, the
members the published shapes require enforced beside it); an agent's pin checks the program and not its archive; a coupon
or an adjustment never carries an upper-case currency; the Owner's admission command takes a scholarly source; and the
registers say what the sitting did.

Nothing here connects outward, installs, vendors, admits or switches anything: files are written in tmp only, the
Owner's terminal is faked by monkeypatch on a copy of the register, and no tracked file is changed."""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import json
import pathlib
import re
import socket
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STAMP = "2026-12-24T09:00:00Z"
MESSAGE = {"messageId": "m-1", "role": "ROLE_USER", "parts": [{"text": "Please look at this."}],
           "metadata": {"ws_entity": "vsb-0123456789"}}
ARTIFACT = {"artifactId": "a-1", "name": "Rows", "parts": [{"data": {"rows": [1, 2]}, "mediaType": "application/json"}]}
STATUS = {"state": "TASK_STATE_WORKING", "timestamp": STAMP}
TASK = {"id": "t-1", "contextId": "c-1", "status": STATUS, "artifacts": [ARTIFACT], "history": [MESSAGE]}
#  every definition the platform reads, with a whole value of it
WHOLE = {"Message": MESSAGE, "Part": {"text": "a"}, "Artifact": ARTIFACT, "Task": TASK,
         "SendMessageRequest": {"message": MESSAGE},
         "TaskStatusUpdateEvent": {"taskId": "t-1", "contextId": "c-1", "status": STATUS},
         "TaskArtifactUpdateEvent": {"taskId": "t-1", "contextId": "c-1", "artifact": ARTIFACT},
         "TaskPushNotificationConfig": {"taskId": "t-1", "id": "p-1", "url": "http://127.0.0.1:8711/push",
                                        "authentication": {"scheme": "ws-hmac-sha256", "credentials": "eA=="}}}
PINS = {"opencode": "e92f7128630d206bd32ae5a8e9adfed106b1c97082ffdc591e742ae6a396d34f",
        "codex_cli": "046cfe6da4cb02263537141873d63f8a7b457062aabc4a47d99a08c37ccec51b",
        "gemini_cli": "2e1e776ff2f706a0a4f06b53c82cdd1d073e7d72db8c48ee3c01ef42287cf830"}


def _json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _script(name):
    spec = importlib.util.spec_from_file_location("g93_" + name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("a connection or a lookup was attempted")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


# ═══ (a) the A2A reader on the vendored schema ═══════════════════════════════════════════════════════════════════════
def test_g93_a2a_every_shape_reads_whole_on_the_vendored_schema_and_an_empty_one_is_refused(no_network):
    """A Message with a part, an Artifact with a part and a Task with a status (its artifacts and history too) read
    whole, as do the other definitions and this platform's own Agent Card, on the file the Owner vendored; {} is
    refused as each of them though the schema marks no member required; each required member taken out is refused."""
    from agentic_core.interop import versions as V
    from agentic_core.interop.a2a import card, types as T
    assert V.schema("A2A").name == "a2a.json"
    whole = dict(WHOLE, AgentCard=card.build())
    assert set(whole) == set(T.DEFS)
    defs = json.loads(V.schema("A2A").read_text(encoding="utf-8"))["definitions"]
    assert not any("required" in d for d in defs.values()), "the schema marks required members now: read REQUIRED again"
    for name, v in whole.items():
        assert T.vendored_refusal(name, v) is None, name
        for bad in ({}, [], None, "x"):
            assert T.vendored_refusal(name, bad).startswith(f"refused: not a {name} "), (name, bad)
        for k in T.REQUIRED[name][0]:
            assert T.vendored_refusal(name, {m: x for m, x in v.items() if m != k}), (name, k)
        assert T.vendored_refusal(name, dict(v, no_such_member=1)), (name, "an unknown member")
    #  the definitions whose published names have spaces are found by them
    for ours, theirs in T.TITLES.items():
        assert ours not in defs and theirs in defs, theirs


def test_g93_a2a_a_nested_fault_is_refused_where_it_is_and_the_input_is_never_quoted(no_network):
    """The references are followed: a part, an artifact, a status or a message nested in another is read by its own
    definition and its own required members; a role or a state the schema takes as a number or UNSPECIFIED is refused."""
    from agentic_core.interop.a2a import types as T
    cases = [("Message", dict(MESSAGE, parts=[{"text": 5}]), "parts/0/text"),
             ("Message", dict(MESSAGE, parts=[{}]), "parts/0"),
             ("Message", dict(MESSAGE, parts=[]), "parts"),
             ("Message", dict(MESSAGE, parts=[{"text": "a", "url": "b"}]), "parts/0"),
             ("Message", dict(MESSAGE, role="ROLE_UNSPECIFIED"), "role"),
             ("Message", dict(MESSAGE, role=1), "role"),
             ("Message", dict(MESSAGE, messageId=""), "messageId"),
             ("Task", dict(TASK, status={}), "status"),
             ("Task", dict(TASK, status={"state": 2}), "status/state"),
             ("Task", dict(TASK, artifacts=[{"artifactId": "a"}]), "artifacts/0/parts"),
             ("Task", dict(TASK, history=[{}]), "history/0/messageId"),
             ("SendMessageRequest", {"message": {}}, "message"),
             ("TaskArtifactUpdateEvent", dict(WHOLE["TaskArtifactUpdateEvent"], artifact={}), "artifact"),
             #  1.0 has no "final" on a status update, and no nested push configuration
             ("TaskStatusUpdateEvent", dict(WHOLE["TaskStatusUpdateEvent"], final=True), ""),
             ("TaskPushNotificationConfig", {"taskId": "t", "pushNotificationConfig": {"url": "http://127.0.0.1/x"}}, "")]
    for name, v, at in cases:
        assert T.vendored_refusal(name, v) == f"refused: not a {name} by the vendored A2A schema (at /{at})", (name, at)
    said = T.vendored_refusal("Message", dict(MESSAGE, SECRETWORD="SECRETVALUE"))
    assert said and "SECRET" not in said


def test_g93_a2a_a_reference_that_does_not_resolve_is_a_refusal_never_an_error_or_a_fetch(no_network, monkeypatch,
                                                                                          tmp_path):
    """A definition taken out of the bundle, a reference to an address, one to a file outside it, one to a pointer that
    is not there, bytes that are no bundle: each a fixed refusal of everything, whatever the value; nothing is raised
    and nothing is fetched."""
    from agentic_core.interop import versions as V
    from agentic_core.interop.a2a import types as T
    real = V.schema("A2A").read_text(encoding="utf-8")
    p = tmp_path / "a2a.json"
    monkeypatch.setattr(V, "schema", lambda ns, root=None, index=0: p)

    def bundle(edit):
        d = json.loads(real)
        edit(d["definitions"])
        p.write_text(json.dumps(d), encoding="utf-8")
    part = {"$ref": "lf.a2a.v1.Part.jsonschema.json"}

    def point(ref):
        return lambda d: d["Message"]["properties"]["parts"].update(items={"$ref": ref})
    bundle(lambda d: None)
    assert T.vendored_refusal("Message", MESSAGE) is None
    for edit in (lambda d: d.pop("Part"), point("https://schemas.invalid/part.json"), point("lf.a2a.v1.Nope.jsonschema.json"),
                 point("../../../../docs/PROTOCOL_REGISTER.json"), point("file:///etc/hostname"),
                 point("#/definitions/Nope")):
        bundle(edit)
        assert T.vendored_refusal("Message", MESSAGE) == T.UNRESOLVED
        assert T.vendored_refusal("Task", TASK) == T.UNRESOLVED
    #  a reference that does not resolve refuses even a definition that never reaches it (the schema is read whole)
    bundle(point("https://schemas.invalid/part.json"))
    assert T.vendored_refusal("TaskPushNotificationConfig", WHOLE["TaskPushNotificationConfig"]) == T.UNRESOLVED
    #  two definitions under one file name, a definition by no name, bytes that are no bundle
    bundle(lambda d: d.update({"Pa rt": d["Part"]}))
    assert T.vendored_refusal("Message", MESSAGE).startswith("refused: ")
    bundle(lambda d: d.pop("Agent Card"))
    assert T.vendored_refusal("AgentCard", {}) == "refused: the vendored A2A schema names no AgentCard"
    for raw in (b"\xff", b"not json", b"[]", b"{}"):
        p.write_bytes(raw)
        assert T.vendored_refusal("Message", MESSAGE) == T.UNREADABLE, raw
    p.unlink()
    assert T.vendored_refusal("Message", MESSAGE) == T.UNREADABLE
    assert part["$ref"] in real


def test_g93_a2a_our_own_stream_events_and_push_answer_are_the_vendored_shapes(no_network):
    """What the server sends is read by the same schema: each stream event's payload (a task, a status update with no
    final member, an artifact update) and the push configuration read flat, the 0.3 nested form refused."""
    from agentic_core.interop.a2a import stream as ST, types as T
    rec = {"id": "t-1", "context_id": "c-1", "artifacts": [ARTIFACT]}
    evs = [{"n": 1, "kind": "task", "state": "TASK_STATE_SUBMITTED", "at": STAMP},
           {"n": 2, "kind": "artifact", "artifact_id": "a-1", "at": STAMP},
           {"n": 3, "kind": "status", "state": "TASK_STATE_COMPLETED", "at": STAMP}]
    assert ST.schema_refusal(rec, evs) is None
    assert ST.payload(rec, evs[2]) == {"statusUpdate": {"taskId": "t-1", "contextId": "c-1",
                                                        "status": {"state": "TASK_STATE_COMPLETED", "timestamp": STAMP}}}
    assert T.push_params({"taskId": "t-1", "url": "http://127.0.0.1:8711/push", "token": "x"}) == \
        {"taskId": "t-1", "url": "http://127.0.0.1:8711/push"}
    with pytest.raises(T.Invalid):
        T.push_params({"taskId": "t-1", "pushNotificationConfig": {"url": "http://127.0.0.1:8711/push"}})


# ═══ (c) the agents' pins ════════════════════════════════════════════════════════════════════════════════════════════
def test_g93_pins_the_programs_own_checksum_passes_and_the_release_files_never_does(tmp_path):
    """agents.json records both checksums; kit.pin_refusal compares the program's. The program whose sha256 is the
    pin's passes; one byte more, and the release archive itself, are refused; a pin without the program's checksum
    (a wheel, or one that records the release's only) starts nothing; Grok Build stays pending with none."""
    from agentic_core.adapters.agents import kit
    pins = kit.read_pins()
    assert {n: p["program_sha256"] for n, p in pins.items() if p["program_sha256"]} == PINS
    for n, p in pins.items():
        assert "sha256" not in p, (n, "one unnamed checksum would be read as either")
        if p["status"] == "pinned":
            assert re.fullmatch(r"[0-9a-f]{64}", p["release_sha256"]) and p["release_sha256"] != p["program_sha256"], n
    assert pins["grok_build"]["status"] == "pending" and pins["grok_build"]["release_sha256"] is None
    assert pins["openhands"]["fetched_on"] is None and pins["openhands"]["program_sha256"] is None
    #  G93 review 2: the bundle's other files are checked by nothing yet, and the pin's own words say so (FU-3055)
    rows = {r["id"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}
    if rows["FU-3055"]["status"] == "open":
        why = pins["gemini_cli"]["why"]
        assert "FU-3055" in why and "nothing checks an unpacked folder" in why and "checked before" not in why, why
    else:   # CHANGED ON PURPOSE at G99's landing (W3446): G99 built FU-3055, and the pin's words say what is checked now
        why = pins["gemini_cli"]["why"]
        assert "FU-3055" in why and "nothing checks an unpacked folder" not in why, why
        assert "every file in its folder is the release's" in why and "bundle_refusal" in why, why
    lock =(ROOT / "locks/worker/openhands.txt").read_text(encoding="utf-8")
    assert "# status: pending" in lock
    prog, archive = tmp_path / "opencode", tmp_path / "opencode.tar.gz"
    prog.write_bytes(b"a made-up program\n")
    archive.write_bytes(b"a made-up archive holding it\n")
    sha = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (prog, archive)}
    a = kit.AGENTS["opencode"]
    made = {"opencode": dict(pins["opencode"], release_sha256=sha[archive], program_sha256=sha[prog])}
    assert kit.pin_refusal(a, prog, made) is None
    assert "not the pinned release" in kit.pin_refusal(a, archive, made)
    prog.write_bytes(b"a made-up program, changed\n")
    assert "not the pinned release" in kit.pin_refusal(a, prog, made)
    #  the tree's own pins refuse any program that is not the real one
    for n in PINS:
        assert "not the pinned release" in kit.pin_refusal(kit.AGENTS[n], prog, pins), n
    #  no program's checksum: nothing starts, whatever is offered
    for pin in (pins["openhands"], {"status": "pinned", "release_sha256": sha[archive]},
                {"status": "pinned", "sha256": sha[archive]}, {"status": "pinned", "program_sha256": "x"}):
        assert "not its program's" in kit.pin_refusal(a, archive, {"opencode": pin}), pin


# ═══ (f) the commerce currency ═══════════════════════════════════════════════════════════════════════════════════════
def test_g93_commerce_a_coupon_or_an_adjustment_never_carries_an_upper_case_code():
    """What the vendored schema says of each currency field, read from the file; types.object_currency gives a coupon
    or an adjustment the lower-case code its pattern takes, or refuses it in WST mode; check_currency, which every
    session and order passes, refuses any other wherever it is nested; the facade's own currency is unchanged."""
    import jsonschema
    from agentic_core.interop import versions as V
    from agentic_core.interop.commerce import modes, types as CT
    defs = json.loads(V.schema("ACP_COMMERCE").read_text(encoding="utf-8"))["$defs"]
    held = {d: v["properties"]["currency"].get("pattern") for d, v in defs.items() if "currency" in (v.get("properties")
                                                                                                     or {})}
    assert held == {"Coupon": "^[a-z]{3}$", "Adjustment": "^[a-z]{3}$", "CheckoutSessionBase": None,
                    "CheckoutSessionCreateRequest": None}, "a currency field moved: read the schema again"
    assert set(CT.LOWER_CASE_IN.values()) == {d for d, p in held.items() if p}
    for d in ("Coupon", "Adjustment"):
        code = CT.object_currency(d, modes.SYNTHETIC)
        assert code == "xts"
        jsonschema.validate(code, defs[d]["properties"]["currency"])
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(modes.CURRENCY[modes.SYNTHETIC], defs[d]["properties"]["currency"])
        with pytest.raises(CT.Refused, match="WST mode"):
            CT.object_currency(d, modes.WST)
    with pytest.raises(CT.Refused):
        CT.object_currency("CheckoutSession", modes.SYNTHETIC)
    for where in (lambda c: {"adjustments": [{"id": "x", "currency": c}]},
                  lambda c: {"discounts": {"applied": [{"coupon": {"id": "x", "currency": c}}]}},
                  lambda c: {"order": {"adjustments": [{"id": "y"}, {"currency": c}]}}):
        s = {"mode": modes.SYNTHETIC, "currency": "XTS"}
        CT.check_currency(s)
        CT.check_currency({**s, **where("xts")})
        for bad in ("XTS", "XWS", "xws", "Xts", "xts\n", "usd", None, 1):
            with pytest.raises(CT.Refused, match="coupon's or an adjustment's"):
                CT.check_currency({**s, **where(bad)})
        for bad in ("XWS", "xws"):
            with pytest.raises(CT.Refused):
                CT.check_currency({"mode": modes.WST, "currency": "XWS", **where(bad)})
    CT.check_currency({"mode": modes.WST, "currency": "XWS"})
    with pytest.raises(CT.Refused):                       # not a whole session (test_g44b_: a whole one is serialised)
        CT.wire({"mode": modes.SYNTHETIC, "currency": "XTS"})
    src = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "agentic_core/interop/commerce").glob("*.py")
                  if p.name != "types.py")
    assert not re.search(r"[\"'](?:adjustments|coupon)[\"']", src), \
        "the facade makes a coupon or an adjustment now: its currency is types.object_currency's"


# ═══ (i) the Owner's admission command ═══════════════════════════════════════════════════════════════════════════════
def _admission(monkeypatch, tmp_path, typed, *, ai=False, tty=True):
    from agentic_core import owners_terminal as ot
    from agentic_core.ai import use_register
    adm = _script("source_admission")
    p = tmp_path / "PERMITTED_USE.json"
    p.write_bytes((ROOT / "docs/PERMITTED_USE.json").read_bytes())
    monkeypatch.setattr(use_register, "PERMITTED_USE", p)
    monkeypatch.setattr(ot, "in_an_ai_session", lambda environ=None: ai)
    monkeypatch.setattr(ot, "typed_at_a_terminal", lambda: tty)
    monkeypatch.setattr("builtins.input", lambda prompt="": typed)
    return adm, p


@pytest.mark.parametrize("provider", ["retrieval_crossref", "retrieval_europe_pmc"])
def test_g93_admission_a_scholarly_source_is_admitted_by_the_same_rules(provider, monkeypatch, tmp_path, capsys,
                                                                        no_network):
    """Refused in an AI session, off a terminal and on a mistyped name, writing nothing; typed back at the Owner's
    terminal it writes that row's two admission fields and nothing else, dated today, and says what still stands
    before anything is sent; the gate then reads the row as decided and still sends nothing; withdraw undoes it."""
    from agentic_core.ai import use_register
    from agentic_core.science import egress
    monkeypatch.delenv("SCHOLARLY_RETRIEVAL", raising=False)
    for kw, typed in (({"ai": True}, provider), ({"tty": False}, provider), ({}, "retrieval_cross")):
        adm, p = _admission(monkeypatch, tmp_path, typed, **kw)
        before = p.read_bytes()
        assert adm.main(["admit", provider]) == 2 and p.read_bytes() == before, kw
    adm, p = _admission(monkeypatch, tmp_path, provider)
    old = json.loads(p.read_text(encoding="utf-8"))
    #  CHANGED ON PURPOSE (W3485): the tree's row carries the Owner's own admission of 25 Dec 2026 (sitting H act 5);
    #  the leg starts from the row as it stood before it, so the command's write is all that is compared
    orow = next(r for r in old["rows"] if r["id"] == provider)
    orow.pop("admission_decision", None)
    orow["admission"] = False
    p.write_text(json.dumps(old, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    capsys.readouterr()
    assert adm.main(["admit", provider]) == 0
    said = capsys.readouterr().out
    assert "SCHOLARLY_RETRIEVAL" in said and "SOURCE_FETCH" not in said
    new = json.loads(p.read_text(encoding="utf-8"))
    row = next(r for r in new["rows"] if r["id"] == provider)
    today = datetime.date.today().isoformat()
    assert row.pop("admission_decision") == {"by": "the Owner", "on": today} and row["admission"] is True
    row["admission"] = False
    assert new == old                                       # nothing else changed
    reg = use_register.registers()
    assert reg["ok"] and egress.decided(reg["uses"]["rows"][provider])
    assert egress.admitted(provider) == (False, egress.OFF)
    monkeypatch.setenv("SCHOLARLY_RETRIEVAL", "true")
    ok, why = egress.admitted(provider)
    #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): its terms row now permits querying (G152), so with the
    #  setting on it is admitted while that row is current; the setting itself stays off (above)
    assert ok or why == egress.TERMS_NOT_CURRENT, why
    assert adm.main(["withdraw", provider]) == 0
    assert not egress.decided(use_register.registers()["uses"]["rows"][provider])


def test_g93_admission_other_rows_are_still_refused_and_no_admission_is_recorded_here(monkeypatch, tmp_path):
    """A scholarly service with no operating row, a model's row, an unknown id and a row of a lane the command does not
    know are refused; the tree's own rows are as shipped: the admission is the Owner's act, not this round's."""
    from agentic_core.science import egress
    uses = _json("docs/PERMITTED_USE.json")["rows"]
    model = next(r["id"] for r in uses if r["type"] != "retrieval, not a model")
    for other in ("retrieval_openalex", "retrieval_arxiv", model, "retrieval_nobody"):
        adm, p = _admission(monkeypatch, tmp_path, other)
        before = p.read_bytes()
        assert adm.main(["admit", other]) == 2 and p.read_bytes() == before, other
    adm, p = _admission(monkeypatch, tmp_path, "retrieval_crossref")
    before = p.read_bytes()
    ops = egress.operating_rows()
    monkeypatch.setattr(egress, "operating_rows", lambda: {**ops, "retrieval_crossref": {
        **ops["retrieval_crossref"], "lane": "another"}})
    assert adm.main(["admit", "retrieval_crossref"]) == 2 and p.read_bytes() == before
    #  CHANGED ON PURPOSE (W3485): the Owner admitted Crossref and Europe PMC at their own terminal on 25 Dec 2026
    #  (sitting H act 5), so those two rows carry the Owner's dated admission and FU-2297 is closed on it; every other
    #  retrieval row is as shipped
    owners = {"retrieval_crossref", "retrieval_europe_pmc"}
    for r in uses:
        if r["type"] == "retrieval, not a model" and r["id"] in owners:
            assert r["admission"] is True and r["admission_decision"] == {"by": "the Owner", "on": "2026-12-25"}, r["id"]
        elif r["type"] == "retrieval, not a model":
            assert r["admission"] is False and "admission_decision" not in r, r["id"]
    fu = {r["id"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}["FU-2297"]
    assert "admit retrieval_crossref" in fu["note"] and "admit retrieval_europe_pmc" in fu["note"]
    assert (fu["status"], fu["closed_by"]) == ("done", "W3485") and "2026-12-25" in fu["close_note"]


# ═══ (d) (e) (g) (h) what the registers say ══════════════════════════════════════════════════════════════════════════
def test_g93_register_each_sdk_state_is_its_locks_own_and_the_sittings_facts_are_recorded():
    """An SDK's state says pinned exactly when its lock is, naming the lock's version; AP2's commit is recorded and that
    it is installed in CI only; A2UI's sample.json is recorded as left out; MCP is pending, with why (and A2A's proto, G93's landing); the commerce schema's
    change under one version name is recorded; no model-name shape is in the register."""
    from agentic_core.interop import versions as V
    rows = V.rows()
    for ns, lock in (("A2A", "a2a"), ("ACP_CLIENT", "acp"), ("AG_UI", "agui")):
        text = (ROOT / f"locks/worker/{lock}.txt").read_text(encoding="utf-8")
        pkg = rows[ns]["sdk"]["packages"][0]
        assert "# status: pinned" in text and pkg + " " in text, ns
        assert rows[ns]["sdk"]["state"].startswith("pinned") and pkg.replace("==", " ") in rows[ns]["sdk"]["state"], ns
    ap2 = rows["AP2"]["sdk"]
    assert "b4587ac1d055888a73b4b21750973cffba961793" in ap2["packages"][0] and "v0.2.0" in ap2["state"]
    #  CHANGED ON PURPOSE (W3498, FU-2886): installed on GitHub's runner only, and compared; never here or in the product
    assert "run in CI only" in ap2["state"] and "never in this tree or the product" in ap2["state"]
    assert "sample.json" in rows["A2UI"]["note"] and not any("sample" in f["path"] for f in rows["A2UI"]["schema_files"])
    #  G93's landing (W3425), CHANGED ON PURPOSE (the coordinator's resolution with G85): A2A's a2a.proto and the
    #  schema G85's generator makes from it stay pending (the Owner's act, FU-2867); a2a.json, the Owner's bundle, is not
    #  CHANGED ON PURPOSE (W3485): the Owner vendored both at sitting H (25 Dec 2026, act 4): nothing is pending
    #  CHANGED ON PURPOSE (merged round G160): the two releases declared file by file (test_g160_), and nothing else
    assert {ns for ns, _p in V.pending()} <= {"ACP_COMMERCE", "AP2"}
    for fact in ("5f5440bb26a62e2cf3440b92da5a667efa03b267", "model-name shapes",
                 "ef70b61f99b6d2e5e3b46863822eab08dff6a45bedc7a08914e0e5b133f40203"):
        assert fact in rows["MCP"]["note"], fact
    assert "1 May 2026" in rows["ACP_COMMERCE"]["note"] and "^[a-z]{3}$" in rows["ACP_COMMERCE"]["note"]
    assert V.verify() == [] and V.model_names_in((ROOT / V.REGISTER_REL).read_text(encoding="utf-8")) == []


def test_g93_vendored_the_three_protocols_files_are_byte_for_byte_the_owners():
    """The sha256 of each file the Owner vendored at sitting G, as the sitting's report gave it (or, for A2UI, one
    commit and eleven files): an edit to one, with the register's own sha256 changed to match it, is still seen."""
    from agentic_core.interop import versions as V
    rows = V.rows()
    want = {"A2A": ("6298693d1b905577c9d74b23d72c413ae019c332",
                    "ba4b702b5edbdcbfe972c272484eb38e1fcd72af3c0b7eaa114b50e97455d8dd"),
            "ACP_COMMERCE": ("17adf494cf8b4bcb41967a0386188b8103316d2f",
                             "d0e4290617d66bf05d002b8ace388732be2b3eb9a92a1003db7a2daa1e0436f2")}
    for ns, (commit, sha) in want.items():
        f = rows[ns]["schema_files"][0]
        #  G44b's review 1 (FU-3449): once the Owner takes the examples of a person out, the PUBLISHED file's sha256 is still
        #  the sitting's (upstream_sha256), and the stored file's is the register's own
        assert (f["commit"], f.get("derived_from", {}).get("upstream_sha256", f["sha256"])) == (commit, sha), ns
        assert V.sha256_lf(V.schema(ns).read_bytes()) == f["sha256"], ns
    a2ui = rows["A2UI"]["schema_files"]
    assert len(a2ui) == 11 and {f["commit"] for f in a2ui} == {"64e7a9d541b549ea663b1bf57a92c2e36c04a9b1"}
    joined = "\n".join(f"{f['path'].rsplit('/', 1)[1]} {V.sha256_lf((ROOT / f['path']).read_bytes())}"
                       for f in sorted(a2ui, key=lambda f: f["path"]))
    assert hashlib.sha256(joined.encode()).hexdigest() == "d6e8f621a5aafcafa364822b1f1de0d8f544bd0d91222ffb8f559c5eb95c3050"


def test_g93_review1_the_release_files_checksum_is_never_taken_as_the_programs(tmp_path):
    """Review 1 (security), question (3): what is the program of a wheel? Not the wheel: a wheel is unpacked into an
    environment and never started, so a wheel file's sha256 proves nothing of what runs. Its program is the installed
    distribution, which the environment's own lock pins (locks/worker/<name>.txt, record-sha256: the RECORD that lists
    every installed file's sha256) and environment_refusal reads. So a pin whose program_sha256 is its release_sha256
    (the wheel's, or an archive's, copied across) starts nothing, whatever file is offered; and the openhands pin says
    so. Red before review 1: that pin passed with the wheel itself offered as the program."""
    from agentic_core.adapters.agents import kit
    wheel = tmp_path / "made_up-1.0-py3-none-any.whl"
    wheel.write_bytes(b"a made-up wheel\n")
    w = hashlib.sha256(wheel.read_bytes()).hexdigest()
    for name in ("openhands", "opencode"):
        pin = {"status": "pinned", "release_file": wheel.name, "release_sha256": w, "program_sha256": w}
        why = kit.pin_refusal(kit.AGENTS[name], wheel, {name: pin})
        assert why is not None and "release file" in why and "nothing was started" in why, (name, why)
    oh = kit.read_pins()["openhands"]
    assert oh["release_file"].endswith(".whl") and oh["program"] is None and oh["program_sha256"] is None
    assert "locks/worker/openhands.txt" in oh["why"] and "record-sha256" in oh["why"]


def test_g93_review1_the_gemini_pin_says_its_bundle_is_not_checked_when_it_starts():
    """FU-3055: only gemini.js is checked; nothing in the kit reads release_sha256, so no pin may say the bundle's other
    files are checked by it. Red before review 1: the gemini pin said they were 'checked before it is unpacked'."""
    from agentic_core.adapters.agents import kit
    code = re.sub(r'"""[\s\S]*?"""', "", (ROOT / "agentic_core/adapters/agents/kit.py").read_text(encoding="utf-8"))
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    if rows["FU-3055"]["status"] == "open":
        assert "release_sha256" not in code.replace('"release_sha256"', "")
        for n, p in kit.read_pins().items():
            assert not re.search(r"\bchecked\b", p["why"].split("release_sha256", 1)[-1]) or "not checked" in p["why"], n
        g = kit.read_pins()["gemini_cli"]["why"]
        assert "FU-3055" in g and "not checked" in g
    else:
        #  CHANGED ON PURPOSE at G99's landing (W3446): G99 built FU-3055. The kit now reads release_sha256, in
        #  bundle_refusal only (the pin's own release file compared before a folder release starts), and the gemini pin
        #  says its folder is checked whole instead of "not checked".
        body = code.split("def bundle_refusal", 1)
        assert "release_sha256" not in body[0].split("def pin_refusal", 1)[0].replace('"release_sha256"', "")
        assert 'pin.get("release_sha256")' in body[1].split("\ndef ", 1)[0]
        g = kit.read_pins()["gemini_cli"]["why"]
        assert "FU-3055" in g and "not checked" not in g and "every file in its folder is the release's" in g, g
