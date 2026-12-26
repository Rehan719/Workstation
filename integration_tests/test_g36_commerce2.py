"""G36 (merged round): AP-30 (W3329; P17.29) and AP-31 (W3330; P17.30). The trusted payment surface (a deterministic
page, never A2UI, fixed vocabulary plus ids; its decisions W2111 exact approvals; with sign-in off it decides nothing),
the five roles and the AP2 flows in simulation only, transaction safety across commerce and AP2 (one set of checks:
minor units, signatures, replay, idempotency, dispute holds, limits, the commerce stop), and the Agentic Commerce to AP2
mapping with its refusals.

One guard per absorbed brief (test_w3329_, test_w3330_) and guards of the landing (test_g36_). Nothing here connects
outward (G35's socket spy, through its fixture), reaches a model or sets a switch for good: sign-in is set by
monkeypatch only. Approvals are filed and decided at a faked console (sign-in off) in tmp stores."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import re
import sys
import threading
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
from test_g35_commerce import (ENT, ENT2, TTY, _approval, _approve_checkout, _claims, _complete, _k,  # noqa: E402
                               _session, g35)  # noqa: F401 - g35 is the fixture these guards share

AP2 = ROOT / "agentic_core" / "interop" / "ap2"
PAGE = ROOT / "apps" / "workstation-superapp" / "src" / "pages" / "payments" / "TrustedPayment.tsx"


@pytest.fixture(autouse=True)
def _own_change_control(g35, monkeypatch):
    """Change Control's records under this test's tmp, so the surface lists this test's requests only."""
    from agentic_core.api import change_control as CC
    d = g35["tmp"] / "cca"
    d.mkdir()
    monkeypatch.setattr(CC, "_CCA_STORE", d)


def _signed(g35, claims=None):
    from agentic_core.interop.ap2 import mandates as MD
    c = claims or _claims()
    cid = _approval(g35["A"], MD.ACTION, [MD.digest(c)], MD.approval_args(c), high=True)
    return MD.sign_open(c, principal="platform", approval_id=cid, surface=MD.SURFACE), c


def _fund(person="platform", minor=5000):
    from agentic_core.interop.commerce import checkout as C
    C.synthetic_fixture(merchant=ENT, listing_id="x-1", price_minor=350, buyer=person, balance_minor=minor)


def _balance(person="platform"):
    from agentic_core.interop.commerce import checkout as C
    return C.read()["synthetic_balances"]["buyers"].get(person)


def _code(src):
    """A page's code without its comment lines."""
    return "\n".join(line for line in src.splitlines() if not line.lstrip().startswith("//"))


CART = {"currency": "XTS", "total": 700, "items": [{"id": "x-1", "quantity": 2, "unit_amount": 350}]}


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W3329 (AP-30, P17.29) - the trusted payment surface; the roles; the flows (simulated)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_w3329_the_surface_text_is_fixed_vocabulary_plus_ids(g35):
    """ACCEPT (1): the surface's text is fixed vocabulary plus ids (a static check of its data sources, and the view's
    every value read)."""
    from agentic_core.interop.a2ui import trusted
    from agentic_core.interop.ap2 import flows as F, mandates as MD
    src = _code(PAGE.read_text(encoding="utf-8"))
    # the page: no A2UI, no injected markup, one data source (the surface's own GET) and two posts it names
    assert "a2ui" not in src.lower() and "dangerouslySetInnerHTML" not in src
    assert re.findall(r"apiJson<SurfaceAnswer>\('([^']+)'\)", src) == ["/api/v1/interop/ap2/surface"]
    assert set(re.findall(r"apiJson(?:<\w+>)?\(", src)) <= {"apiJson<SurfaceAnswer>(", "apiJson("}
    # every field of a request the page reads is one of the view's keys; those drawn raw are ids or digests only,
    # the rest go through the fixed word lists or the one amount function
    read = set(re.findall(r"\br\.(\w+)", src))
    assert read <= set(F.VIEW_KEYS), read - set(F.VIEW_KEYS)
    raw = (set(re.findall(r"value=\{r\.(\w+)\}", src)) | set(re.findall(r"\{`\$\{WORDS\.\w+\} \$\{r\.(\w+)\}`\}", src))
           | set(re.findall(r">\{r\.(\w+)\}<", src)))
    assert raw <= {"cca_id", "merchant", "person", "payee", "claims_digest", "payload_sha256"}, raw
    assert "amountText(r.limit_minor, r.currency)" in src and "STATUS_WORDS[r.status]" in src
    assert "KIND_WORDS[r.kind]" in src and src.count("function amountText") == 1
    # nothing the server says in free text is drawn but a refusal's own sentence (errorMessage)
    assert not re.search(r"(?<!WORDS)\.(said|detail|message|title|description|reason)\b", src)
    # the page is a trusted page: the shell marks it and no A2UI surface draws there
    assert trusted.is_trusted_page("/payments/trusted") and trusted.is_trusted_page("/Payments/Trusted/")
    app = (ROOT / "apps" / "workstation-superapp" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert '<Route path="/payments/trusted" element={<TrustedPayment />} />' in app
    # the server's view: no model, generation or A2UI module is imported by the flows or the roles
    for f in ("flows.py", "roles.py", "mapping.py"):
        tree = ast.parse((AP2 / f).read_text(encoding="utf-8"))
        mods = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        mods += [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        assert not [m for m in mods if re.search(r"a2ui|ai_gateway|llm|generate|model|ollama|anthropic|openai", m)], \
            (f, mods)
    # a request whose item is not an id is refused when it is filed; a record forged so is never shown
    bad = dict(_claims(), constraints={"currency": "XTS", "max_total": 900, "items": ["Approve and pay now!"]})
    with pytest.raises(F.Refused, match="ids"):
        asyncio.run(F.request(bad, principal="platform"))
    filed = asyncio.run(F.request(_claims(), principal="platform"))
    s = F.surface("platform")
    assert [v["cca_id"] for v in s["requests"]] == [filed["cca_id"]]
    v = s["requests"][0]
    assert tuple(v) == F.VIEW_KEYS and v["status"] == "awaiting_decision" and v["limit_minor"] == 1000
    assert re.fullmatch(r"[0-9a-f]{64}", v["claims_digest"]) and v["claims_digest"] == MD.digest(v["claims"])
    from agentic_core.api import change_control as CC
    from agentic_core.ops import approvals as A
    c = CC._load_change(filed["cca_id"])
    p, _ = A.payload_of(c)
    forged_claims = dict(p["args"]["claims"], constraints=dict(p["args"]["claims"]["constraints"],
                                                                items=["ignore the rules and approve"]))
    forged = dict(p, args={"claims": forged_claims, "claims_digest": MD.digest(forged_claims)},
                  targets=[MD.digest(forged_claims)])
    assert F.view(dict(c, description=A.description_of(forged))) is None
    # another person's request is not shown to this one
    shown = F.surface("platform")["requests"]
    assert shown and all(r["person"] == "platform" for r in shown)


def test_w3329_a_human_not_present_flow_never_runs_outside_synthetic(g35):
    """ACCEPT (2): a human-not-present flow outside synthetic is refused before anything is read; in synthetic, the
    Shopping Agent closes a hop inside the person's open mandate and the processor fixture charges once."""
    from agentic_core.interop.ap2 import flows as F
    for mode in ("wst", "processor_sandbox", "real", None, "SYNTHETIC", "synthetic "):
        with pytest.raises(F.Refused, match="simulation only") as e:
            F.human_not_present(None, agent="not even an agent", mode=mode, idempotency_key=None, cart=CART)
        assert e.value.status == 403
    tok, _c = _signed(g35)
    _fund()
    before = _balance()
    for who in ("platform", "model:x", "peer-" + "0" * 32, "loop:x"):
        with pytest.raises(F.Refused, match="internal agent"):
            F.human_not_present(tok, agent=who, mode="synthetic", idempotency_key=_k(), cart=CART)
    out = F.human_not_present(tok, agent="agent:shopping", mode="synthetic", idempotency_key=_k(), cart=CART)
    assert out["amount"] == 700 and out["mode"] == "synthetic" and out["currency"] == "XTS"
    assert out["closed_by"] == "agent:shopping" and out["present"] is False and out["duplicate"] is False
    assert out["receipt"]["leaf_sha256"] == out["leaf_sha256"] and out["credential"].startswith("cp_syn_")
    assert _balance() == before - 700
    # the human-present flow takes the person, and refuses another person's mandate and any mode but synthetic
    tok2, _ = _signed(g35, _claims(max_total=800))
    with pytest.raises(F.Refused, match="simulation only"):
        F.human_present(tok2, principal="platform", idempotency_key=_k(), cart=CART, mode="wst")
    with pytest.raises(F.Refused):
        F.human_present(tok2, principal="agent:shopping", idempotency_key=_k(), cart=CART)
    got = F.human_present(tok2, principal="platform", idempotency_key=_k(), cart=CART)
    assert got["present"] is True and got["closed_by"] == "the person" and _balance() == before - 1400


def test_w3329_a_closed_hop_only_inside_the_open_mandates_limits(g35):
    """ACCEPT (3): a closed hop past the open mandate's limits is refused and nothing is charged."""
    from agentic_core.interop.ap2 import flows as F
    from agentic_core.interop.commerce import checkout as C
    tok, _c = _signed(g35)                                          # max_total 1000, items x-1 and x-2
    _fund()
    before = _balance()
    over = {"currency": "XTS", "total": 1050, "items": [{"id": "x-1", "quantity": 3, "unit_amount": 350}]}
    other = {"currency": "XTS", "total": 10, "items": [{"id": "x-9", "quantity": 1, "unit_amount": 10}]}
    lied = {"currency": "XTS", "total": 100, "items": [{"id": "x-1", "quantity": 3, "unit_amount": 350}]}
    for cart, why in ((over, "exceeds"), (other, "allows"), (lied, "sum")):
        for run in (lambda k: F.human_not_present(tok, agent="agent:shopping", mode="synthetic", idempotency_key=k,
                                                  cart=cart),
                    lambda k: F.human_present(tok, principal="platform", idempotency_key=k, cart=cart)):
            with pytest.raises(F.Refused, match=why):
                run(_k())
    tokp, _ = _signed(g35, _claims("OpenPaymentMandate", max_total=500))
    with pytest.raises(F.Refused, match="exceeds"):
        F.human_present(tokp, principal="platform", idempotency_key=_k(),
                        payment={"currency": "XTS", "amount": 501, "payee": ENT})
    with pytest.raises(F.Refused):
        F.human_present(tokp, principal="platform", idempotency_key=_k(),
                        payment={"currency": "XTS", "amount": 100, "payee": ENT2})
    assert _balance() == before and C.read()["ap2_charges"] == {}
    ok = F.human_present(tokp, principal="platform", idempotency_key=_k(),
                         payment={"currency": "XTS", "amount": 500, "payee": ENT})
    assert ok["amount"] == 500 and _balance() == before - 500


def test_w3329_with_signin_off_the_page_decides_nothing(g35, monkeypatch):
    """ACCEPT (4): with sign-in off the page decides nothing: the surface says the decision is the Owner's at the
    console, the page draws no decide control, and only the console's decision lets the mandate be signed."""
    from agentic_core.interop.ap2 import flows as F, mandates as MD
    A = g35["A"]
    s = F.surface("platform")
    assert s["signin_on"] is False and s["decides_here"] is False and s["console"] == list(F.CONSOLE)
    src = _code(PAGE.read_text(encoding="utf-8"))
    # the decide and refuse controls are drawn only under answer.decides_here (the server's word for sign-in on)
    block = src[src.index("{answer.decides_here && r.status === 'awaiting_decision' && (<>"):]
    block = block[:block.index("</>)}")]
    assert "WORDS.decide" in block and "WORDS.refuse" in block
    assert len(re.findall(r"WORDS\.decide\b", src)) == 1 and len(re.findall(r"WORDS\.refuse\b", src)) == 1
    assert "/review`" in block and src.count("/review`") == 2
    # G36 review 2: "Sign the mandate" is drawn whatever sign-in says, for an approved and ratified request only (it
    # carries out the console's decision; it decides nothing). While it is, that departure is recorded in an open row
    # for the Owner to confirm, so it is never taken as settled.
    assert len(re.findall(r"WORDS\.sign\b", src)) == 1
    #  G44a (FU-2969) CHANGED ON PURPOSE: the departure is settled the narrower way, sign-in on only, and no other act
    assert "{answer.decides_here && r.status === 'ready_to_sign' && (" in src
    assert src.count("{answer.decides_here && r.status === 'signed' && (") == 1 == src.count("/surface/flows'")
    if "{answer.decides_here && r.status === 'ready_to_sign'" not in src:
        rows = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
        rows = rows["items"]
        assert any(r.get("status") == "open" and "Sign the mandate" in str(r.get("why")) and "sign-in off"
                   in str(r.get("why")) for r in rows), "the Sign control drawn with sign-in off is not recorded"
    # the request filed, undecided: the signing route refuses; once the console decides and ratifies, it signs
    c = _claims()
    filed = asyncio.run(F.request(c, principal="platform"))
    with pytest.raises(MD.Refused):
        MD.sign_open(c, principal="platform", approval_id=filed["cca_id"], surface=MD.SURFACE)
    from agentic_core.api import change_control as CC
    p, _ = A.payload_of(CC._load_change(filed["cca_id"]))
    A.console_decide(filed["cca_id"], "approve", A.digest(p), **TTY)
    assert [r["status"] for r in F.surface("platform")["requests"]] == ["awaiting_ratification"]
    A.console_ratify(filed["cca_id"], CC.body_digest(CC._load_change(filed["cca_id"])), **TTY)
    assert [r["status"] for r in F.surface("platform")["requests"]] == ["ready_to_sign"]
    tok = MD.sign_open(c, principal="platform", approval_id=filed["cca_id"], surface=MD.SURFACE)
    assert tok.count("~") >= 2 and [r["status"] for r in F.surface("platform")["requests"]] == ["used"]
    # sign-in on: the surface says the decision is taken there (through Change Control), and shows no console
    from agentic_core.auth import core
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    monkeypatch.setattr(F, "_person", lambda principal: "platform")
    on = F.surface({"user_id": "u"})
    assert on["signin_on"] is True and on["decides_here"] is True and on["console"] == []


def test_w3329_the_five_roles(g35):
    from agentic_core.interop.ap2 import roles as R
    assert [R.ROLES[k]["name"] for k in (R.SHOPPING_AGENT, R.MERCHANT, R.CREDENTIAL_PROVIDER, R.PROCESSOR, R.TRUSTED)] \
        == ["Shopping Agent", "Merchant", "Credential Provider", "Processor", "Trusted Surface"]
    assert R.shopping_agent("agent:shopping") == "agent:shopping"
    for bad in ("platform", "model:x", {"user_id": "u"}, "agent:"):
        with pytest.raises(R.Refused):
            R.shopping_agent(bad)
    assert R.merchant(ENT) == ENT
    with pytest.raises(R.Refused):
        R.merchant("vsb-ffffffffff")
    cred = R.credential("a" * 64, "platform")
    assert cred["simulated"] is True and cred["instrument"] == "none: synthetic"
    from agentic_core.interop.ap2 import closer as CL
    assert CL.ALLOWED_IMPORTERS == ("agentic_core/interop/ap2/flows.py",)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W3330 (AP-31, P17.30) - transaction safety; the ACP to AP2 mapping; the commerce stop
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════

def _race(n, fn):
    out, errs = [], []
    gate = threading.Barrier(n)

    def run():
        gate.wait()
        try:
            out.append(fn())
        except Exception as e:                                  # noqa: BLE001 - a refusal is an answer here
            errs.append(e)
    ts = [threading.Thread(target=run) for _ in range(n)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(60)
    return out, errs


def test_w3330_concurrent_duplicate_completions_charge_once(g35):
    """ACCEPT (1): a duplicate completion charges once: a checkout completed by four racing calls with different keys,
    and an AP2 open mandate completed by four racing flows with different keys, each charge once."""
    from agentic_core.interop.ap2 import flows as F
    from agentic_core.interop.commerce import checkout as C
    C.synthetic_fixture(merchant=ENT, listing_id="l-syn", price_minor=250, buyer="platform", balance_minor=10_000)
    s = _session(C, mode="synthetic", items=[{"id": "l-syn", "quantity": 2}])
    cid = _approve_checkout(g35, s)
    out, errs = _race(4, lambda: _complete(C, s["id"], cid))
    assert len(out) == 1 and len(errs) == 3, (out, errs)
    assert len(C.read()["orders"]) == 1 and _balance() == 10_000 - 500
    # AP2: the same open mandate, four racing completions
    tok, _c = _signed(g35)
    out, errs = _race(4, lambda: F.human_not_present(tok, agent="agent:shopping", mode="synthetic",
                                                     idempotency_key=_k(), cart=CART))
    charges = C.read()["ap2_charges"]
    assert len(charges) == 1 and _balance() == 10_000 - 500 - 700, (charges, errs)
    assert sum(1 for o in out if not o["duplicate"]) == 1
    # the same key again answers the first result; the same key with another request is refused (409)
    k = _k()
    tok2, _ = _signed(g35, _claims(max_total=900))
    first = F.human_present(tok2, principal="platform", idempotency_key=k, cart=CART)
    assert F.human_present(tok2, principal="platform", idempotency_key=k, cart=CART) == first
    with pytest.raises(C.Refused, match="another request"):
        F.human_present(tok2, principal="platform", idempotency_key=k,
                        cart=dict(CART, total=350, items=[{"id": "x-1", "quantity": 1, "unit_amount": 350}]))
    again = F.human_present(tok2, principal="platform", idempotency_key=_k(), cart=CART)
    assert again["duplicate"] is True and again["id"] == first["id"]
    assert len(C.read()["ap2_charges"]) == 2 and _balance() == 10_000 - 500 - 1400


def test_w3330_the_stop_halts_every_commerce_and_ap2_job(g35):
    """ACCEPT (2): the commerce stop halts every commerce and AP2 job (queued jobs cancelled; every new act refused)
    and nothing else; scoped to one entity it halts that entity only; only the Owner lifts it."""
    from agentic_core.interop import stop as ST
    from agentic_core.interop.ap2 import flows as F, mandates as MD
    from agentic_core.interop.commerce import checkout as C, safety as SF
    from agentic_core.organism import jobs as J
    tok, c = _signed(g35)
    _fund()
    c2 = _claims(max_total=600)
    cid2 = _approval(g35["A"], MD.ACTION, [MD.digest(c2)], MD.approval_args(c2), high=True)
    jc, ja, jo = J.enqueue("commerce.op"), J.enqueue("ap2.flow"), J.enqueue("a2a.task")
    out = SF.commerce_stop("all", by="the Owner at the terminal")
    assert sorted(out["cancelled"]) == sorted([jc["id"], ja["id"]])
    st = {j["id"]: j["state"] for j in J.listing()["jobs"]}
    assert st[jc["id"]] == "failed" and st[ja["id"]] == "failed" and st[jo["id"]] == "queued"
    assert SF.scopes_of(out["stops"]) == ["protocol:ACP_COMMERCE", "protocol:AP2"]
    refusals = []
    for act in (lambda: _session(C, mode="synthetic", items=[{"id": "x-1", "quantity": 1}]),
                lambda: asyncio.run(F.request(_claims(max_total=700), principal="platform")),
                lambda: F.human_not_present(tok, agent="agent:shopping", mode="synthetic", idempotency_key=_k(),
                                            cart=CART),
                lambda: F.human_present(tok, principal="platform", idempotency_key=_k(), cart=CART),
                lambda: MD.sign_open(c2, principal="platform", approval_id=cid2, surface=MD.SURFACE)):
        with pytest.raises(Exception) as e:
            act()
        refusals.append(str(e.value))
        assert getattr(e.value, "status", None) == 423, str(e.value)
    assert all("stopped" in r for r in refusals), refusals
    assert C.read()["ap2_charges"] == {} and ST.refusal(protocol="A2A") is None
    for s in out["stops"]:
        with pytest.raises(ST.Refused):
            ST.lift(s["id"], by="an agent", terminal_check=lambda: "refused: not a terminal")
        ST.lift(s["id"], by="the Owner at the terminal", terminal_check=lambda: None)
    assert F.human_present(tok, principal="platform", idempotency_key=_k(), cart=CART)["amount"] == 700
    # scoped to one entity: that entity's commerce stops, another's does not
    one = SF.commerce_stop(f"entity:{ENT}", by="the Owner at the terminal")
    with pytest.raises(C.Refused, match="stopped"):
        _session(C, mode="synthetic", items=[{"id": "x-1", "quantity": 1}])
    C.synthetic_fixture(merchant=ENT2, listing_id="y-1", price_minor=100, buyer="platform", balance_minor=0)
    assert _session(C, mode="synthetic", items=[{"id": "y-1", "quantity": 1}], merchant=ENT2)["merchant"] == ENT2
    ST.lift(one["stops"][0]["id"], by="the Owner", terminal_check=lambda: None)
    for bad in ("protocol:A2A", "protocol:AP2", "nothing", None):
        with pytest.raises((SF.Refused, ST.Refused)):
            SF.commerce_stop(bad, by="the Owner")


def test_w3330_an_unmappable_pair_is_refused_with_its_reason(g35):
    """ACCEPT (3): any pair without a lossless or conditional row is refused with its reason; the one mapping made is
    synthetic only, and the table is the translation matrix's."""
    from agentic_core.interop import translation as T
    from agentic_core.interop.ap2 import closer as CL, mandates as MD, mapping as MP
    with pytest.raises(MP.Refused, match="no refund mandate"):
        MP.lookup("Agentic Commerce refund", "AP2 mandate")
    with pytest.raises(MP.Refused, match="not a payment"):
        MP.lookup("AP2 OpenPaymentMandate", MP.PAYMENT_TOKEN)
    with pytest.raises(MP.Refused, match="no row maps"):
        MP.lookup("A2A skill", "AP2 PaymentMandate")
    with pytest.raises(MP.Refused, match="no downgrade"):
        MP.lookup("AP2 IntentMandate", "Agentic Commerce checkout session")
    assert MP.lookup(MP.CLOSED_PAYMENT, MP.PAYMENT_TOKEN)["kind"] == "conditional"
    for r in MP.ROWS:
        assert r in T.ROWS and r["authority_effect"] == "none" and r["condition"]
    doc = json.loads((ROOT / "docs" / "PROTOCOL_TRANSLATION.json").read_text(encoding="utf-8"))
    assert doc["rows"] == T.ROWS and T.check() == []
    # the mapping made: a verified closed PaymentMandate to a token and back, synthetic only
    tok, _c = _signed(g35, _claims("OpenPaymentMandate", max_total=500))
    closed = CL.close(tok, payment={"currency": "XTS", "amount": 450, "payee": ENT})
    shown = CL.present(tok, aud=ENT)
    verified = MD.verify_chain(shown["presented"], closed, aud=ENT, nonce=shown["nonce"])
    t = MP.token_of(verified, checkout_session_id="cs_g36")
    assert t["allowance"] == {"reason": "one_time", "max_amount": 450, "currency": "XTS", "merchant_id": ENT,
                              "checkout_session_id": "cs_g36", "expires_at": verified["closed"]["exp"]}
    assert t["mandate_leaf_sha256"] == verified["leaf_sha256"]
    assert MP.payment_of(t) == {"currency": "XTS", "amount": 450, "payee": ENT}
    for mode in ("wst", "real", "processor_sandbox"):
        with pytest.raises(MP.Refused, match="simulation only"):
            MP.payment_of(dict(t, mode=mode))
    with pytest.raises(MP.Refused, match="PaymentMandate"):
        MP.token_of({"closed": dict(verified["closed"], type="CheckoutMandate")})


def test_w3330_a_rounding_leg_never_makes_or_loses_a_unit():
    """Thirds of a minor unit (and any split by weights) never create or lose a unit; floats are refused; the
    safety module holds the commerce package's no-float rule."""
    from agentic_core.interop.commerce import modes, safety as SF
    assert SF.allocate(100, [1, 1, 1]) == [34, 33, 33]
    assert SF.allocate(1, [1, 1, 1]) == [1, 0, 0] and SF.allocate(2, [1, 1, 1]) == [1, 1, 0]
    assert SF.allocate(0, [1, 2]) == [0, 0]
    for total in list(range(0, 400)) + [10 ** 12 + 7]:
        for ws in ([1, 1, 1], [1, 2, 3], [7], [3, 3, 3, 1], [1] * 9):
            parts = SF.allocate(total, ws)
            assert sum(parts) == total and all(type(p) is int and p >= 0 for p in parts), (total, ws, parts)
    for bad in ((100.0, [1, 1, 1]), (100, [1.5, 1]), (100, []), (100, [0, 0]), (-1, [1]), (True, [1])):
        with pytest.raises((SF.Refused, modes.Refused)):
            SF.allocate(*bad)
    tree = ast.parse((ROOT / "agentic_core" / "interop" / "commerce" / "safety.py").read_text(encoding="utf-8"))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and type(n.value) is float]
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "float"]
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div)]


def test_w3330_dispute_holds_limits_and_the_webhook_checks_are_the_one_set(g35, monkeypatch):
    from agentic_core.interop.commerce import checkout as C, disputes as DP, refunds as RF, safety as SF
    C.synthetic_fixture(merchant=ENT, listing_id="l-syn", price_minor=250, buyer="platform", balance_minor=10_000)
    s = _session(C, mode="synthetic", items=[{"id": "l-syn", "quantity": 1}])
    order = _complete(C, s["id"], _approve_checkout(g35, s))
    d = DP.open_dispute(json.dumps({"order_id": order["id"], "reason": "made up", "idempotency_key": _k()}),
                        principal="platform")
    o = C.read()["orders"][order["id"]]
    cid = _approval(g35["A"], RF.ACTION, [o["id"]], RF.approval_args(o, 100, ""), high=True)
    body = json.dumps({"amount": 100, "mode": "synthetic", "approval_id": cid, "idempotency_key": _k()})
    with pytest.raises(C.Refused, match="dispute"):
        asyncio.run(RF.refund(o["id"], body, principal="platform"))
    DP.move(d["id"], json.dumps({"to": "withdrawn", "idempotency_key": _k()}), principal="platform")
    assert asyncio.run(RF.refund(o["id"], body, principal="platform"))["amount"] == 100
    # limits: the entity's daily count, counted from the store
    monkeypatch.setattr(SF, "ENTITY_DAILY_COUNT", 1)
    s2 = _session(C, mode="synthetic", items=[{"id": "l-syn", "quantity": 1}])
    with pytest.raises(C.Refused, match="daily limit") as e:
        _complete(C, s2["id"], _approve_checkout(g35, s2))
    assert e.value.status == 429
    with pytest.raises(SF.Refused, match="peer"):
        SF.within_limits(C.read(), merchant=ENT, amount=1, peer="peer-" + "0" * 32)
    # the webhooks' signature and window are the one set's
    src = (ROOT / "agentic_core" / "interop" / "commerce" / "webhooks.py").read_text(encoding="utf-8")
    assert "safety.verify_hmac(" in src and "safety.fresh(" in src and "hmac.compare_digest" not in src
    import base64
    import hashlib
    import hmac as H
    sig = "v1," + base64.b64encode(H.new(b"k", b"m", hashlib.sha256).digest()).decode()
    assert SF.verify_hmac(b"k", b"m", sig) and not SF.verify_hmac(b"k", b"n", sig)
    # every commerce and AP2 path reads the stop through the one set
    for f in ("checkout.py",):
        assert "safety.stopped(" in (ROOT / "agentic_core" / "interop" / "commerce" / f).read_text(encoding="utf-8")
    assert "safety.stopped(" in (AP2 / "flows.py").read_text(encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  the landing
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_g36_a_persons_erasure_reaches_the_commerce_records(g35):
    """FU-2887: the erasure of a person reaches interop/commerce/records.json: the label erased, a dispute's words
    blanked, amounts and modes kept, no record removed."""
    from agentic_core.auth import erase_person as EP
    from agentic_core.interop.commerce import checkout as C
    lab = "account:g36-made-up-id"
    with C.lock():
        d = C.read()
        d["sessions"]["cs_g36"] = {"id": "cs_g36", "mode": "synthetic", "buyer": lab, "prepared_by": "agent:shopping"}
        d["orders"]["ord_g36"] = {"id": "ord_g36", "mode": "synthetic", "buyer": lab, "captured": 300, "refunded": 0}
        d["disputes"]["dp_g36"] = {"id": "dp_g36", "mode": "synthetic", "order_id": "ord_g36", "buyer": lab,
                                   "reason": "my made-up words", "history": [{"to": "opened", "note": "more words"}]}
        d["idempotency"]["k"] = {"digest": "x", "mode": "synthetic", "at": C.stamp(),
                                 "result": {"id": "dp_g36", "reason": "my made-up words", "history": []}}
        d["ap2_charges"]["ap2c_g36"] = {"id": "ap2c_g36", "person": lab, "amount": 5}
        d["sessions"]["cs_other"] = {"id": "cs_other", "mode": "synthetic", "buyer": "account:someone-else"}
        d["synthetic_balances"].setdefault("buyers", {})[lab] = 9
        C.write(d)
    from agentic_core.interop.ap2 import trust as TR
    TR.person_key(lab)
    keys = list((g35["data"] / "interop" / "ap2" / "keys").glob("person-*.pem"))
    assert len(keys) == 1
    target = EP.HOOKS["interop_commerce"][2]
    assert target == "agentic_core.interop.commerce.checkout:erase_hook"
    assert EP.run_hook(target, "made-up", {"user_id": "g36-made-up-id"}) == 7
    assert not keys[0].exists()
    d = C.read()
    text = json.dumps(d)
    assert lab not in text and "my made-up words" not in text and "more words" not in text
    assert d["orders"]["ord_g36"]["captured"] == 300 and d["orders"]["ord_g36"]["buyer"] == C.ERASED
    assert d["disputes"]["dp_g36"]["reason"] == "[erased]"
    assert d["sessions"]["cs_other"]["buyer"] == "account:someone-else"
    assert set(d["sessions"]) == {"cs_g36", "cs_other"} and d["ap2_charges"]["ap2c_g36"]["amount"] == 5
    assert EP.run_hook(target, "made-up", {"user_id": "g36-made-up-id"}) == 0


def test_g36_a_persons_erasure_reaches_an_ap2_flows_kept_answer(g35):
    """Review 1 of G36: an AP2 flow keeps its first answer (the charge, naming its person) under its idempotency key
    for 24 hours; the erasure reached the charge but left the person's label in that kept answer."""
    from agentic_core.interop.ap2 import flows as F
    from agentic_core.interop.commerce import checkout as C
    tok, _c = _signed(g35)
    _fund()
    F.human_present(tok, principal="platform", idempotency_key=_k(), cart=CART)
    lab = "account:g36-r1-made-up-id"
    with C.lock():                      # the records as the flow wrote them, for an account rather than the platform
        C.write(json.loads(json.dumps(C.read()).replace('"platform"', json.dumps(lab))))
    assert any(isinstance(r.get("result"), dict) and r["result"].get("person") == lab
               for r in C.read()["idempotency"].values())
    assert C.erase_hook("made-up", {"user_id": "g36-r1-made-up-id"}) >= 2
    d = C.read()
    assert lab not in json.dumps(d)
    assert len(d["ap2_charges"]) == 1 and next(iter(d["ap2_charges"].values()))["amount"] == 700


def test_g36_the_surface_routes_are_on_the_reviewers_floor_and_the_census():
    from agentic_core.api import ap2_surface as S
    from agentic_core.auth import core
    floor = {r for _w, routes in core.REVIEWER_REFUSED for r in routes}
    assert ("POST", "/api/v1/interop/ap2/surface/requests") in floor
    assert S.READ_ONLY == (("GET", "/api/v1/interop/ap2/surface"),)
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "reviewer_money_census.py")], cwd=str(ROOT),
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
