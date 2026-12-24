"""G97: AP-22 (W3321, P17.21: FU-2789, FU-2909, FU-2911) and AP-28 (W3327, P17.27: FU-2794). An outside party's A2UI
through the same validator, guard and schema, drawn in a sandbox with no access to the page's session; the one A2UI
action that acts, through the one admission order; the processor sandbox on recorded fixtures.

test_w3321_ (FU-2789), test_g97_fu2909_, test_g97_fu2911_, test_w3327_ (FU-2794). NOTHING HERE CONNECTS OUTWARD OR
LISTENS: g32's fixture spies on every socket; the switches are set by monkeypatch only; approvals are decided at a faked
console. THE A2UI RELEASE USED HERE IS A MADE-UP STAND-IN written into tmp (_release), never the published files, which
are not in this tree (FU-2868): it drives the leg's mechanics, not the published schema's words."""
from __future__ import annotations

import ast
import asyncio
import copy
import html.parser
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests.test_g32_a2a import (  # noqa: E402,F401 - the fixture and its helpers, reused
    g32, _client, _decide, _in_msg, _peer, _rpc, ENT, SERVER_OPS)

A2UI = ROOT / "agentic_core" / "interop" / "a2ui"
REAL = "REAL_MONEY" + "_ENABLED"
MIME = "application/json+a2ui"


#  CHANGED ON PURPOSE at G93's landing (W3425): a message's version is the published release's const, "1.0" (it was "v1.0")
def _msgs(*nodes, model=None, ver="1.0", sid="s1"):
    from agentic_core.interop.a2ui import schema as S
    return [{"version": ver, "createSurface": {"surfaceId": sid, "catalogId": S.CATALOGUE_ID}},
            {"version": ver, "updateDataModel": {"surfaceId": sid, "path": "/", "value": model or {}}},
            {"version": ver, "updateComponents": {"surfaceId": sid, "components": list(nodes)}}]


def _col(*kids):
    return {"id": "root", "component": "Column", "children": list(kids)}


def _t(text, nid="t"):
    return {"id": nid, "component": "Text", "text": text}


def _b(action, nid="b"):
    return {"id": nid, "component": "Button", "action": action}


GOOD = [_col("t", "b", "k"), _t("Three rows are ready."), _b("open.projects"), _b("peer.acknowledge", "k")]


#  a made-up release: eleven files, the message root among them, references by $id and by name
def _release(tmp_path, monkeypatch, *, text_max=2000, ref="common.json#/$defs/Id", roots=1, write=True):
    from agentic_core.interop import versions as V
    folder = "agentic_core/interop/schemas/a2ui/1.0/"
    sid = {"type": "object", "required": ["surfaceId"], "properties": {"surfaceId": {"$ref": ref}}}
    comp = {"type": "object", "required": ["id", "component"], "properties": {"text": {
        "anyOf": [{"type": "string", "maxLength": text_max}, {"type": "object"}]}}}
    root = {"$id": "https://a2ui.example/v1/messages.json", "oneOf": [{"$ref": "#/$defs/Create"}, {"$ref": "#/$defs/Up"},
                                                                     {"$ref": "#/$defs/Data"}],
            "$defs": {"Create": {"required": ["createSurface"], "properties": {"createSurface": sid}},
                      "Data": {"required": ["updateDataModel"], "properties": {"updateDataModel": sid}},
                      "Up": {"required": ["updateComponents"], "properties": {"updateComponents": {
                          **sid, "properties": {**sid["properties"], "components": {"type": "array", "items": comp}}}}}}}
    docs = {f"messages{i or ''}.json": root if i == 0 else {k: v for k, v in root.items() if k != "$id"}
            for i in range(roots)}
    docs["common.json"] = {"$id": "https://a2ui.example/v1/common.json",
                           "$defs": {"Id": {"type": "string", "pattern": "^[a-z0-9]{1,20}$"}}}
    for i in range(11 - len(docs)):
        docs[f"part_{i}.json"] = {"title": f"stand-in {i}"}
    base = tmp_path / "release_root"
    reg = json.loads((ROOT / "docs" / "PROTOCOL_REGISTER.json").read_text(encoding="utf-8"))
    row = next(r for r in reg["rows"] if r["namespace"] == "A2UI")
    row["schema_files"] = []
    for name, d in docs.items():
        raw = json.dumps(d).encode()
        p = base / folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        if write:
            p.write_bytes(raw)
        row["schema_files"].append({"path": folder + name, "source_repo": "google/A2UI", "source_path": name,
                                    "commit": "a" * 40, "sha256": V.sha256_lf(raw), "read_on": "2026-12-24"})
    #  CHANGED ON PURPOSE at G93's landing (W3425): every other schema the Owner vendored (A2A's since sitting G) is copied beside the stand-in, so the
    #  A2A server reads its own vendored file under this root
    for r in reg["rows"]:
        for f in r["schema_files"] if r["namespace"] != "A2UI" else ():
            if f["sha256"] is not None and not V.LEGACY_FILE.match(f["path"]):
                (base / f["path"]).parent.mkdir(parents=True, exist_ok=True)
                (base / f["path"]).write_bytes((ROOT / f["path"]).read_bytes())
    (base / "docs").mkdir(parents=True, exist_ok=True)
    (base / "docs" / "PROTOCOL_REGISTER.json").write_text(json.dumps(reg), encoding="utf-8")
    monkeypatch.setattr(V, "ROOT", base)
    return base


def _codes(a):
    return sorted({r["code"] for r in a["refusals"]})


def _mcp(messages, **kw):
    from agentic_core.mcp import perimeter
    return {"untrusted": perimeter.UNTRUSTED, "outcome": "answered", "texts": [json.dumps(messages)], **kw}


def _message(messages, as_list=True):
    parts = [{"data": messages, "mediaType": MIME}] if as_list else [{"data": m, "mediaType": MIME} for m in messages]
    return {**_in_msg("m-97"), "parts": [{"text": "See the view."}, *parts]}


@pytest.fixture
def both(monkeypatch, tmp_path):
    """The two ways in, as (name, function of messages), with their switches on and a stand-in release whole."""
    from agentic_core.interop.a2ui import remote as R
    _release(tmp_path, monkeypatch)
    monkeypatch.setenv("A2A_LISTEN", "true")
    monkeypatch.setenv("MCP_APPS", "true")
    return (("a2a", lambda m: R.from_a2a(_message(m))), ("mcp", lambda m: R.from_mcp(_mcp(m))))


# ═══ FU-2789 (P17.21) ACCEPT (1): the same validator and the trusted-surface guard ════════════════════════════════

def test_w3321_an_arrival_from_mcp_or_a2a_goes_through_the_same_validator_and_trusted_surface_guard(both, monkeypatch):
    from agentic_core.interop.a2ui import remote as R, trusted as TR, validate as V
    ordinary = GOOD[:3]
    ordinary[0] = _col("t", "b")
    for name, read in both:
        ok = read(_msgs(*ordinary))
        assert ok["ok"] and ok["source"] == name, ok
        assert ok["actions"] == [{"action": "open.projects", "label": "Open projects", "acts": False, "page": "/projects"}]
        #  each rule of the one validator, from outside: its code, and nothing drawn
        for code, nodes, model in (
                ("unknown_component", [_col("t"), {"id": "t", "component": "WebFrame"}], None),
                ("forbidden_prop", [_col("t"), {**_t("x"), "href": "x"}], None),
                ("binding", [_col("t"), _t({"path": "/none"})], None),
                ("action_unmapped", [_col("b"), _b("shell.exec")], None),
                ("action_trusted", [_col("b"), _b("wallet.pay")], None),
                ("approval_vocabulary", [_col("t"), _t("Approve this")], None),
                ("approval_vocabulary", [_col("t"), _t({"path": "/w"})], {"w": "Pay now"}),
                ("unreachable", [_col(), _t("x")], None)):
            a = read(_msgs(*nodes, model=model))
            assert not a["ok"] and _codes(a) == [code] and a["sandbox"] is None and a["actions"] == [], (name, code, a)
        #  a later update is read in the composed result, not by itself
        late = _msgs(_col("t"), _t({"path": "/w"}), model={"w": "fine"})
        late.append({"version": "1.0", "updateDataModel": {"surfaceId": "s1", "path": "/w", "value": "Sign here"}})
        assert _codes(read(late)) == ["approval_vocabulary"]
        #  a refusal never carries the sender's own text
        assert "WebFrame" not in json.dumps(read(_msgs(_col("t"), {"id": "t", "component": "WebFrame"})))
    #  the verdict IS validate.validate's, with the guard: stand in for each and the arrival follows it
    seen = []
    real_v, real_g = V.validate, TR.guard
    monkeypatch.setattr(R, "validate", lambda p, **k: seen.append("validate") or real_v(p, **k))
    monkeypatch.setattr(TR, "guard", lambda p, acts=(): seen.append("guard") or real_g(p, acts))
    for _name, read in both:
        seen.clear()
        read(_msgs(*ordinary))
        assert seen == ["validate", "guard"]


def test_w3321_the_messages_are_one_surface_of_this_catalogue_and_nothing_is_dropped_silently(both):
    base = _msgs(_col("t"), _t("x"))

    def but(change):
        m = copy.deepcopy(base)
        change(m)
        return m
    cases = {
        "unknown_message": [but(lambda m: m.append({"version": "1.0", "callFunction": {"surfaceId": "s1"}})),
                            but(lambda m: m[1].update(createSurface={"surfaceId": "s1"})),
                            but(lambda m: m.append("text")), but(lambda m: m.append({"version": "1.0"}))],
        "unknown_key": [but(lambda m: m[0]["createSurface"].update(sendDataModel=True)),
                        but(lambda m: m[2]["updateComponents"].update(theme={}))],
        "catalogue": [but(lambda m: m[0]["createSurface"].update(catalogId="another"))],
        "version": [but(lambda m: m[1].update(version="v0.9")), but(lambda m: [x.update(version="v0.8") for x in m])],
        "duplicate_id": [but(lambda m: m[2]["updateComponents"]["components"].append(_t("Approve")))],
        "shape": [[], base[1:], but(lambda m: m.append(copy.deepcopy(m[0]))), base * 20,
                  but(lambda m: m[1]["updateDataModel"].update(surfaceId="s2")),
                  but(lambda m: m[1]["updateDataModel"].pop("value"))],
    }
    for name, read in both:
        for code, all_of in cases.items():
            for m in all_of:
                a = read(m)
                assert not a["ok"] and _codes(a) == [code], (name, code, a, m)
    #  the parts of an A2A message: one message a part reads alike; a part that says A2UI and is not is refused; none
    from agentic_core.interop.a2ui import remote as R
    assert R.from_a2a(_message(base, as_list=False))["ok"]
    assert R.from_a2a(_in_msg("m")) is None
    assert _codes(R.from_a2a({"parts": [{"text": "{}", "mediaType": MIME}]})) == ["unknown_message"]
    assert _codes(R.from_a2a({"parts": [{"data": 1, "metadata": {"mimeType": MIME.upper()}}]})) == ["unknown_message"]
    #  an MCP arrival is an admitted call's one answered text, read by the bounded reader
    for bad in (None, {}, _mcp(base, untrusted=None), _mcp(base, outcome="tool_error"), _mcp(base, texts=[]),
                _mcp(base, texts=["{"]), _mcp(base, texts=["[" * 60 + "]" * 60]),
                _mcp(base, texts=['{"version": "1.0", "version": "1.0"}'])):
        assert _codes(R.from_mcp(bad)) == ["shape"], bad


def test_w3321_with_a_switch_off_or_the_schema_absent_nothing_from_outside_is_drawn(monkeypatch, tmp_path):
    from agentic_core.interop.a2ui import remote as R
    from agentic_core.interop import versions as V
    msgs = _msgs(_col("t"), _t("x"))
    for v in (None, "", "True", "1", " true"):
        for name in ("A2A_LISTEN", "MCP_APPS"):
            monkeypatch.delenv(name, raising=False) if v is None else monkeypatch.setenv(name, v)
        assert _codes(R.from_a2a(_message(msgs))) == ["off"] and _codes(R.from_mcp(_mcp(msgs))) == ["off"]
    monkeypatch.setenv("A2A_LISTEN", "true")
    monkeypatch.setenv("MCP_APPS", "true")
    #  CHANGED ON PURPOSE at G93's landing (W3425): the Owner vendored the release whole at sitting G, so the tree's own release reads an outside surface
    #  (the published files, every reference inside them); the absent leg runs on a copy with A2UI put back to pending
    for a in (R.from_a2a(_message(msgs)), R.from_mcp(_mcp(msgs))):
        assert a["ok"] and a["sandbox"] is not None, a
    import test_g13_protocols as G13
    monkeypatch.setattr(V, "ROOT", G13._copy_tree(tmp_path, pending=("A2UI",)))
    for a in (R.from_a2a(_message(msgs)), R.from_mcp(_mcp(msgs))):        # the release not vendored
        assert not a["ok"] and _codes(a) == ["schema"] and "pending" in a["refusals"][0]["why"] and a["sandbox"] is None


# ═══ FU-2789 ACCEPT (2): the sandbox has no access to the page's session ══════════════════════════════════════════

class _Tags(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.attrs = set(), set()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.attrs |= {k for k, _ in attrs}


def test_w3321_the_sandbox_has_no_access_to_the_pages_session(both, monkeypatch):
    from agentic_core.interop.a2ui import remote as R, validate as V
    from agentic_core.mcp import apps
    every = [_col("h", "t", "i", "l", "c", "r", "ts", "b", "f", "x", "s", "d", "v", "g"),
             {"id": "h", "component": "Heading", "text": "1 < 2 & \"quoted\"", "level": "2"}, _t({"path": "/n"}),
             {"id": "i", "component": "Image", "dataId": "brand.mark", "alt": "The mark"},
             {"id": "l", "component": "List", "children": ["l1"]}, _t("one", "l1"),
             {"id": "c", "component": "Card", "title": "Card", "children": []}, {"id": "r", "component": "Row"},
             {"id": "ts", "component": "Tabs", "children": ["tb"]}, {"id": "tb", "component": "Tab", "title": "Tab"},
             _b("open.projects"), {"id": "f", "component": "TextField", "name": "f", "caption": "F", "value": "\" x"},
             {"id": "x", "component": "CheckBox", "name": "x", "caption": "X", "checked": True},
             {"id": "s", "component": "Select", "name": "s", "caption": "S", "options": ["a & b"]},
             {"id": "d", "component": "DateField", "name": "d", "caption": "D"}, {"id": "v", "component": "Divider"},
             {"id": "g", "component": "Chart", "title": "G", "series": {"path": "/s"}}]
    assert {n["component"] for n in every} == set(V.rules()["components"])          # every component is drawn
    monkeypatch.setenv("G97_SESSION", "a-session-secret")
    for name, read in both:
        a = read(_msgs(*every, model={"n": 3, "s": [{"label": "Mon", "value": 1.5}]}))
        assert a["ok"], a
        page = a["sandbox"]["html"]
        assert a["sandbox"]["attribute"] == "" == R.SANDBOX
        t = _Tags()
        t.feed(page)
        assert not t.tags & {"script", "iframe", "frame", "object", "embed", "link", "img", "a", "form", "base", "button",
                             "svg", "video", "audio"}, t.tags
        assert not {x for x in t.attrs if x.startswith("on") or x in ("href", "src", "srcset", "action", "style",
                                                                      "srcdoc")}, t.attrs
        assert apps.CSP.startswith("default-src 'none'") and "script" not in apps.CSP and apps.CSP in page
        assert "1 &lt; 2 &amp; &quot;quoted" in page and 'value="&quot; x"' in page and "http" not in page.replace("http-equiv", "")
        assert page.count("<input disabled") + page.count('type="checkbox" disabled') + page.count('type="date" disabled') \
            + page.count("<select disabled") == 4
        assert "a-session-secret" not in page
    #  the page is made from the surface alone: page() takes the surface and a label reader, and remote.py reads no
    #  request, account, cookie or session anywhere
    import inspect
    assert list(inspect.signature(R.page).parameters) == ["surface", "label"]
    src = (A2UI / "remote.py").read_text(encoding="utf-8")
    names = {n.id for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Name)} \
        | {n.attr for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Attribute)}
    assert not names & {"request", "cookies", "session", "headers", "user", "get_current_user", "principal", "token"}
    #  the page's side: the iframe's sandbox attribute is the empty literal, written there, and the only frame
    tsx = (ROOT / "apps/workstation-superapp/src/components/a2ui/OutsideView.tsx").read_text(encoding="utf-8")
    code = re.sub(r"//.*", "", tsx)
    assert code.count("<iframe") == 1 and re.search(r'<iframe [^>]*\bsandbox=""', code) and code.count("sandbox=") == 1
    for bad in ("allow-", "dangerouslySetInnerHTML", "innerHTML", "postMessage", "contentWindow", "localStorage", " src="):
        assert bad not in code, bad
    assert "isTrustedPage(where)" in code


# ═══ FU-2909: the vendored-schema leg ═════════════════════════════════════════════════════════════════════════════

OWN = {"version": "1.0", "surfaceId": "own", "root": "r", "dataModel": {},
       "components": [{"id": "r", "component": "Column", "children": ["root"]}, _t("A line of words", "root")]}


def test_g97_fu2909_a_surface_the_schema_refuses_is_refused_and_each_reference_stays_inside_the_release(
        monkeypatch, tmp_path):
    from agentic_core.interop import versions as V
    from agentic_core.interop.a2ui import schema as S, validate as VA
    #  CHANGED ON PURPOSE at G93's landing (W3425): this tree holds the release whole since the Owner's sitting G, and
    #  our own surface passes the published files themselves; absent (a copy with A2UI put back to pending), it stands
    #  on the catalogue rules, said not checked
    v = VA.validate(OWN)
    assert v["ok"] and v["schema"]["state"] == "whole" and v["schema"]["surface_checked"] is True, v
    import test_g13_protocols as G13
    monkeypatch.setattr(V, "ROOT", G13._copy_tree(tmp_path / "pending", pending=("A2UI",)))
    v = VA.validate(OWN)
    assert v["ok"] and v["schema"]["state"] == "pending" and v["schema"]["surface_checked"] is False
    #  whole: checked; one the catalogue rules pass and the schema refuses is refused with the code schema
    _release(tmp_path / "a", monkeypatch)
    v = VA.validate(OWN)
    assert v["ok"] and v["schema"]["surface_checked"] is True, v
    _release(tmp_path / "b", monkeypatch, text_max=5)
    v = VA.validate(OWN)
    assert not v["ok"] and [r["code"] for r in v["refusals"]] == ["schema"] and v["schema"]["surface_checked"] is True
    assert VA.update_data_model(OWN, {})["verdict"]["ok"] is False
    #  an outside one is checked as it came
    msgs = _msgs(_col("t"), _t("longer than five"))
    out = VA.validate({**OWN, "root": "root", "components": msgs[2]["updateComponents"]["components"]},
                      outside={"messages": msgs, "acts": ()})
    assert [r["code"] for r in out["refusals"]] == ["schema"]
    #  a reference outside the release, no root or two, a file missing or changed: refused, never fetched, never passed
    import socket
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("a schema was fetched"))
    monkeypatch.setattr(socket.socket, "connect", lambda *a, **k: pytest.fail("a connection was attempted"))
    for i, (kw, said) in enumerate((({"ref": "https://elsewhere.example/x.json#/$defs/Id"}, "inside its own release"),
                                    ({"ref": "../../../../../../docs/PROTOCOL_REGISTER.json"}, "inside its own release"),
                                    ({"roots": 0}, "no single message schema"), ({"roots": 2}, "no single message schema"),
                                    ({"write": False}, "not present"))):
        _release(tmp_path / f"c{i}", monkeypatch, **kw)
        v = VA.validate(OWN)
        assert not v["ok"] and v["refusals"][0]["code"] == "schema" and said in v["refusals"][0]["why"], (kw, v)
        assert v["schema"]["surface_checked"] is False
    base = _release(tmp_path / "d", monkeypatch)
    (base / "agentic_core/interop/schemas/a2ui/1.0/common.json").write_text("{}", encoding="utf-8")
    assert V.release_state("A2UI")["state"] == "refused" and VA.validate(OWN)["refusals"][0]["code"] == "schema"
    #  our own surface as messages: the root is "root", and a component that held that id takes the root's
    comps = S.messages_of(OWN)[2]["updateComponents"]["components"]
    assert [(c["id"], c.get("children")) for c in comps] == [("root", ["r"]), ("r", None)]


# ═══ FU-2911: the action that acts, through the one admission order ═══════════════════════════════════════════════

def _task(M, nodes=None, trust=SERVER_OPS + ("a2ui.act",), take=True):
    """A peer's task carrying a view, sent through the listener, decided by the Owner at the console."""
    TK = M["TK"]
    M["mp"].setenv("A2A_LISTEN", "true")
    peer = _peer(M, operational=False, trust=trust, methods=trust)
    c = _client()
    msg = _message(_msgs(*(nodes or GOOD)))
    r = _rpc(c, peer, "SendMessage", {"message": msg})
    assert r.status_code == 200 and "error" not in r.json(), r.text
    tid = r.json()["result"]["task"]["id"]
    if take:
        with TK._locked() as d:
            rec = next(t for t in d["tasks"] if t["id"] == tid)
        _decide(M["A"], rec["approval_id"])
        assert TK.take_up(tid)["delegation"]
    return peer, tid


def _press(tid, action="peer.acknowledge", user=None):
    from agentic_core.interop.a2ui import act
    return asyncio.run(act.press(tid, action, user))


def _artifacts(M, tid):
    with M["TK"]._locked() as d:
        return next(t for t in d["tasks"] if t["id"] == tid)["artifacts"]


def test_g97_fu2911_an_action_acts_only_as_admitted_by_the_one_order_on_a_persons_approval(g32, tmp_path):
    from agentic_core.interop.a2ui import act
    M = g32
    _release(tmp_path, M["mp"])
    peer, tid = _task(M)
    ops = []
    real = M["AD"].admit
    M["mp"].setattr(M["AD"], "admit", lambda op: ops.append(dict(op)) or real(op))
    #  1st press: an approval is filed and nothing is done; pressing again before a decision files no second
    one = _press(tid)
    assert one["waiting"] and not one["done"] and _artifacts(M, tid) == [] and ops == []
    two = _press(tid)
    assert two["approval_id"] == one["approval_id"] and two["waiting"] and _artifacts(M, tid) == []
    #  a person approves; the press is admitted: internal, the person the principal, the act's own operation
    _decide(M["A"], one["approval_id"])
    three = _press(tid)
    assert three["done"], three
    mine = [o for o in ops if o["operation"] == "a2ui.act"]
    assert len(mine) == 1 and mine[0]["ingress"] == "internal" and mine[0]["principal"] == "platform"
    assert mine[0]["peer_id"] == peer["id"] and mine[0]["entity"] == ENT and mine[0]["delegation_id"].startswith("dlg-")
    arts = _artifacts(M, tid)
    assert [p["text"] for a in arts for p in a["parts"]] == ["A person read this."] and len(arts) == 1
    assert _press(tid)["done"] and len(_artifacts(M, tid)) == 1                    # once only
    assert M["spy"] == [] and M["resolved"] == []                                 # nothing was sent


def test_g97_fu2911_an_unadmitted_action_is_refused_and_does_nothing(g32, tmp_path):
    from agentic_core.interop.a2ui import act, trusted, validate as V
    M = g32
    AD = M["AD"]
    _release(tmp_path, M["mp"])
    ran = []
    M["mp"].setitem(act.ACTS["peer.acknowledge"], "step", lambda task, digest: ran.append(task["id"]))
    peer, tid = _task(M)
    with M["TK"]._locked() as d:
        task = dict(next(t for t in d["tasks"] if t["id"] == tid))
    dig = act.act_digest(task, "peer.acknowledge")
    good = {"protocol": "A2A", "operation": "a2ui.act", "ingress": "internal", "principal": "platform",
            "peer_id": peer["id"], "entity": ENT, "delegation_id": "dlg-" + "0" * 32, "data_class": "platform_metadata",
            "payload_digest": dig, "client_key": "k"}
    steps = list(AD._perimeter.HEAD)
    #  no admission, a refusal, another act's admission, a forged one with no delegation in the ledger
    for adm in (None, True, {"admitted": True}, AD.Refused("stop", "x"), AD.admit(good),
                AD.Admitted(op={**good, "operation": "message/send"}, key="k", digest=dig, steps=steps),
                AD.Admitted(op={**good, "protocol": "AG_UI"}, key="k", digest=dig, steps=steps),
                AD.Admitted(op=good, key="k", digest="0" * 64, steps=steps),
                AD.Admitted(op={**good, "peer_id": "peer-" + "0" * 32}, key="k", digest=dig, steps=steps),
                AD.Admitted(op=good, key="k", digest=dig), AD.Admitted(op=good, key="k", digest=dig, steps=steps)):
        with pytest.raises(act.Refused):
            act.perform(adm, "peer.acknowledge", task, dig)
    assert ran == []
    #  a REAL admission, of another act (the task's own, which admit.run would revalidate and run), is not this act's
    other = M["TK"].admission(tid)
    assert isinstance(other, AD.Admitted) and AD.revalidate(other, presented_peer=peer["id"]) is None
    with pytest.raises(act.Refused, match="only as admitted"):
        act.perform(other, "peer.acknowledge", task, dig)
    assert ran == []
    #  a stop set after the person approved refuses the press at the order's own first step, and nothing runs
    cid = _press(tid)["approval_id"]
    _decide(M["A"], cid)
    real = AD._perimeter.head_refusal
    M["mp"].setattr(AD._perimeter, "head_refusal", lambda **k: AD._perimeter.Refused("stop", "stopped"))
    with pytest.raises(act.Refused, match="refused at stop"):
        _press(tid)
    M["mp"].setattr(AD._perimeter, "head_refusal", real)
    assert ran == []
    again = _press(tid)                                          # the approval was spent: the person is asked again
    assert again["waiting"] and again["approval_id"] != cid and ran == []
    #  the platform's own surfaces never name an acting id, and the page registry never answers one
    own = {"version": "1.0", "surfaceId": "o", "root": "b", "components": [_b("peer.acknowledge")], "dataModel": {}}
    assert [r["code"] for r in V.validate(own)["refusals"]] == ["action_unmapped"]
    assert trusted.resolve_action("peer.acknowledge")["ok"] is False
    assert not set(act.ACTS) & set(V.rules()["actions"])
    #  no acting id on an MCP arrival: a protocol delegation is never an MCP call's authority
    from agentic_core.interop.a2ui import remote as R
    M["mp"].setenv("MCP_APPS", "true")
    assert _codes(R.from_mcp(_mcp(_msgs(*GOOD)))) == ["action_unmapped"]
    #  a step is called in one place: inside admit.run, in perform
    src = ast.parse((A2UI / "act.py").read_text(encoding="utf-8"))
    uses = [n for n in ast.walk(src) if isinstance(n, ast.Constant) and n.value == "step"]
    perform = next(n for n in src.body if isinstance(n, ast.FunctionDef) and n.name == "perform")
    assert len([n for n in ast.walk(perform) if n in uses]) == 1 and len(uses) == 1 + len(act.ACTS)
    assert "AD.run(adm, lambda: step(task, digest)" in ast.unparse(perform)


def test_g97_fu2911_the_press_is_the_persons_own_and_the_peers_trust_names_it(g32, tmp_path):
    from agentic_core.interop.a2ui import act
    from agentic_core.auth import core
    from agentic_core.mcp import grants
    M = g32
    _release(tmp_path, M["mp"])
    #  a peer whose approval does not name a2ui.act never gets one
    _p, tid = _task(M, trust=SERVER_OPS)
    with pytest.raises(act.Refused, match="does not name a2ui.act"):
        _press(tid)
    with M["TK"]._locked() as d:
        assert not next(t for t in d["tasks"] if t["id"] == tid).get("a2ui_acts")        # no person was asked
    #  revoked between the approval and the press: refused, nothing done
    p, tid = _task(M)
    _decide(M["A"], _press(tid)["approval_id"])
    M["PE"].revoke(p["id"])
    with pytest.raises(act.Refused):
        _press(tid)
    assert _artifacts(M, tid) == []
    #  turned down: refused, and never filed again
    _p, tid = _task(M)
    _decide(M["A"], _press(tid)["approval_id"], "reject")
    with pytest.raises(act.Refused, match="turned this action down"):
        _press(tid)
    #  not on a task nobody approved; not an action the view does not name; not a page's id
    _p, waiting = _task(M, take=False)
    _p, plain = _task(M, nodes=[_col("t"), _t("x")])
    for t, a, want in ((waiting, "peer.acknowledge", 409), (plain, "peer.acknowledge", 409), (tid, "open.projects", 404),
                       ("task-none", "peer.acknowledge", 404)):
        with pytest.raises(act.Refused) as r:
            _press(t, a)
        assert r.value.status == want
    #  with sign-in on: nobody, another person, a reviewer or a name is answered exactly as for a task that is not there
    M["mp"].setattr(grants, "signin_mode", lambda: "on")
    from agentic_core.auth import owner_ids
    M["mp"].setattr(owner_ids, "_signed_in", lambda: True)
    people = {"u1": {"username": "one", "user_id": "u1", "role": "user"},
              "u2": {"username": "two", "user_id": "u2", "role": "admin"},
              "u3": {"username": "three", "user_id": "u3", "role": core.REVIEWER_ROLE if hasattr(core, "REVIEWER_ROLE")
                     else "reviewer"}}
    M["mp"].setattr(owner_ids, "account_by_id", lambda i: people.get(i))
    M["mp"].setattr(owner_ids, "account_id_of", lambda u: u.get("user_id") if isinstance(u, dict) else None)
    M["mp"].setattr(owner_ids, "bound", lambda e: "u1")
    task = {"entity": ENT}
    assert act.person_for(task, people["u1"])["user_id"] == "u1"
    for who in (None, "one", people["u2"], people["u3"], {"user_id": "u9"}):
        with pytest.raises(act.Refused) as r:
            act.person_for(task, who)
        assert r.value.status == 404 and str(r.value) == act.NOT_YOURS
    assert act.person_for({"entity": None}, people["u2"]) == "platform"
    with pytest.raises(act.Refused):
        act.person_for({"entity": None}, people["u1"])


def test_g97_the_routes_answer_the_person_through_the_app(g32, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.api import a2ui as API
    M = g32
    _peer_, tid = _task(M)
    app = FastAPI()
    app.include_router(API.router)
    c = TestClient(app)
    base = "/api/v1/a2ui/arrivals/"
    #  CHANGED ON PURPOSE at G93's landing (W3425): the release absent is a copy with A2UI put back to pending (the
    #  tree holds it whole since the Owner's sitting G)
    from agentic_core.interop import versions as V
    import test_g13_protocols as G13
    M["mp"].setattr(V, "ROOT", G13._copy_tree(tmp_path / "pending", pending=("A2UI",)))
    a = c.get(base + tid).json()                                    # the schema not vendored
    assert a["arrival"]["ok"] is False and a["arrival"]["refusals"][0]["code"] == "schema"
    assert c.post(base + tid + "/action", json={"action": "peer.acknowledge"}).status_code == 409
    _release(tmp_path, M["mp"])
    a = c.get(base + tid).json()["arrival"]
    assert a["ok"] and [x["action"] for x in a["actions"]] == ["open.projects", "peer.acknowledge"]
    r = c.post(base + tid + "/action", json={"action": "peer.acknowledge"})
    assert r.status_code == 200 and r.json()["waiting"] is True
    assert c.get(base + "task-none").status_code == 404
    main = (ROOT / "agentic_core" / "app_mvp.py").read_text(encoding="utf-8")
    assert "a2ui" in main


# ═══ FU-2794 (P17.27): the processor sandbox on fixtures ══════════════════════════════════════════════════════════

KEY = "sk_test_" + "standin0001"
ORDER = {"amount": 1250, "currency": "gbp", "reference": "order-0001"}


@pytest.fixture
def ps(monkeypatch):
    """The module, every socket refused, no key in the environment; the switch left as it ships (off)."""
    import socket
    from agentic_core.adapters import processor_sandbox as PS
    monkeypatch.delenv("PROCESSOR_SANDBOX", raising=False)
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
    spy = []

    def no(*a, **k):
        spy.append(a)
        raise AssertionError("a connection was attempted")
    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, no)
    monkeypatch.setattr(socket, "getaddrinfo", no)
    PS.spy = spy
    yield PS
    del PS.spy


def test_w3327_any_key_but_an_explicit_test_key_is_refused_before_any_call(ps, monkeypatch):
    monkeypatch.setenv("PROCESSOR_SANDBOX", "true")
    read = []
    real = ps._exchanges
    monkeypatch.setattr(ps, "_exchanges", lambda: read.append(1) or real())
    bad = ("sk_live_" + "x1", "rk_live_" + "x1", "", None, 7, b"sk_test_x", " " + KEY, KEY + "\n", KEY.upper(),
           "sk_test_", "sk_test_a b", "pk_test_" + "x1", "xsk_test_x1", "whsec_x1")
    for key in bad:
        with pytest.raises(ps.Refused) as r:
            ps.call("payment_intent.create", ORDER, key=key)
        assert "takes only an explicit test key" in str(r.value), key
        assert not isinstance(key, str) or len(key) < 9 or key.strip() not in str(r.value)       # never echoed
    monkeypatch.setenv("STRIPE_SECRET_KEY", KEY)                    # a key in the environment is not read
    with pytest.raises(ps.Refused):
        ps.call("payment_intent.create", ORDER, key=None)
    assert read == []
    for key in (KEY, "rk_test_" + "standin1"):
        assert ps.call("payment_intent.create", ORDER, key=key)["object"]["livemode"] is False
    assert len(read) == 2
    #  the class is W3200's own function's, never a second reading of a key here
    from agentic_core.api.v310 import payments
    monkeypatch.setattr(payments, "key_class", lambda k: "live")
    with pytest.raises(ps.Refused):
        ps.call("payment_intent.create", ORDER, key=KEY)


def test_w3327_it_answers_from_the_recording_only_and_reaches_no_network(ps, monkeypatch, tmp_path):
    monkeypatch.setenv("PROCESSOR_SANDBOX", "true")
    doc = json.loads(ps.RECORDING.read_text(encoding="utf-8"))
    assert "HAND-WRITTEN STAND-INS" in doc["about"] and "sk_" not in json.dumps(doc["exchanges"])
    assert {e["operation"] for e in doc["exchanges"]} == set(ps.OPERATIONS)
    for e in doc["exchanges"]:
        out = ps.call(e["operation"], e["request"], key=KEY)
        assert out["object"] == e["response"] and out["recorded"] is True and out["mode"] == "processor_sandbox"
        assert "no money moved" in out["said"] and KEY not in json.dumps(out)
    #  a recording that does not say its basis and that it was not verified, or that holds a person's record, is refused
    from agentic_core.adapters import recorded
    for change in ({"basis": "checked"}, {"verified": "verified"}, {"basis": None},
                   {"exchanges": [{**doc["exchanges"][0], "email": "someone@" + "mail.test.co"}]}):
        with monkeypatch.context() as m:
            m.setattr(ps, "RECORDING", tmp_path / "r.json")
            (tmp_path / "r.json").write_text(json.dumps({**doc, **change}), encoding="utf-8")
            with pytest.raises(ps.Refused, match="basis|person's record"):
                ps.call(doc["exchanges"][0]["operation"], doc["exchanges"][0]["request"], key=KEY)
    assert recorded.synthetic_refusal(doc["exchanges"]) is None
    #  a request not recorded is refused, never made up; the shapes are read strictly; amounts are whole minor units
    for op, params in (("payment_intent.create", {**ORDER, "amount": 1251}), ("payout.create", {"amount": 1}),
                       ("payment_intent.create", {**ORDER, "amount": 12.5}), ("payment_intent.create", {**ORDER, "amount": True}),
                       ("payment_intent.create", {**ORDER, "extra": "x"}), ("payment_intent.create", {"amount": 1250}),
                       ("payment_intent.create", {**ORDER, "currency": "wst"}), ("refund.create", None)):
        with pytest.raises(ps.Refused):
            ps.call(op, params, key=KEY)
    #  a recording that says live mode, or answers another amount, is refused
    for change in ({"livemode": True}, {"livemode": None}, {"amount": 9}, {"currency": "eur"}):
        row = {"operation": "payment_intent.create", "request": ORDER,
               "response": {"id": "pi_1", "livemode": False, "amount": 1250, "currency": "gbp", **change}}
        monkeypatch.setattr(ps, "_exchanges", lambda row=row: [row])
        with pytest.raises(ps.Refused):
            ps.call("payment_intent.create", ORDER, key=KEY)
    assert ps.spy == []
    #  nothing in the module could reach a network, start a process or name a host
    path = pathlib.Path(ps.__file__)
    tree = ast.parse(path.read_text(encoding="utf-8"))
    mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} \
        | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert mods == {"__future__", "json", "os", "pathlib", "typing", "agentic_core.interop.commerce",
                    "agentic_core.adapters", "agentic_core.api.v310.payments"}, mods
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module.endswith("payments")
             for a in n.names}
    assert names == {"key_class"}
    assert "://" not in path.read_text(encoding="utf-8") + ps.RECORDING.read_text(encoding="utf-8")
    assert REAL not in path.read_text(encoding="utf-8")
    #  no product code calls it
    for f in (ROOT / "agentic_core").rglob("*.py"):
        if f != path:
            assert not re.search(r"import[^\n]*\bprocessor_sandbox\b", f.read_text(encoding="utf-8")), f


def test_w3327_the_switch_is_off_by_default_and_protected_and_no_checkout_is_made_in_the_mode(ps, monkeypatch):
    from agentic_core.economy import owner_payments
    from agentic_core.interop.commerce import modes
    from agentic_core.sandbox import contain
    assert getattr(owner_payments, REAL) is False
    for v in (None, "", "1", "True", "TRUE", " true", "yes"):
        monkeypatch.delenv(ps.SWITCH, raising=False) if v is None else monkeypatch.setenv(ps.SWITCH, v)
        with pytest.raises(ps.Refused) as r:
            ps.call("payment_intent.create", ORDER, key=KEY)
        assert str(r.value) == ps.OFF, v
    settings = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))["settings"]
    assert ps.SWITCH in {s["name"] for s in settings} and ps.SWITCH in contain.SWITCHES
    from agentic_core.api import change_control as CC
    assert ps.SWITCH in str(CC.protected_named({"title": f"set {ps.SWITCH} on"}))
    monkeypatch.setenv(ps.SWITCH, "true")
    with pytest.raises(modes.Refused, match="no checkout is made"):
        modes.usable("processor_sandbox")
    assert not any(ps.SWITCH in p.read_text(encoding="utf-8", errors="replace")
                   for p in [*ROOT.glob("docker-compose*.yml"), *ROOT.glob(".env.example"), *ROOT.glob("Dockerfile*")])


def test_g97_review2_the_rounds_local_notes_are_never_committed():
    """Review 2 of G97: the round's notes and blinds under .lane/ are the lane's own and never ship."""
    import subprocess
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout: what is tracked cannot be read")
    got = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--", ".lane"], capture_output=True, text=True, check=True)
    assert got.stdout.strip() == "", f"local notes are committed: {got.stdout.split()}"
