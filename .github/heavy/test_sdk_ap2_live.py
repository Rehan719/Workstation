"""G44b (review 2; FU-2886) - THE OFFICIAL AP2 v0.2.0 SDK AS THE ORACLE of this platform's mandates, on a GitHub runner,
in a network namespace that holds nothing. Run only by .github/workflows/heavy_tools_live.yml:

    python -m pytest -q -s -p no:cacheprovider .github/heavy/test_sdk_ap2_live.py

An issued chain compared BOTH WAYS: this platform's open mandate (signed on the trusted surface with a person's exact
approval, test_g35_commerce's own helpers), its key-bound presentation and its closed hop are read by the SDK; the SDK's
own chain is read by this platform's verifier. Two layers are told apart, each result said as it is ("ap2: ..."):
- the SD-JWT itself (signature, disclosures, key binding, tampering): the two must agree, or the run fails;
- the mandates' types and the way a chain is joined: what differs is said as "differs: ...", never as a pass. A
  difference is recorded with its reason in docs/interop/PROTOCOLS_GUIDE.md; the run fails if one is not a refusal."""
import json
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from integration_tests import test_g35_commerce as G                                            # noqa: E402
from integration_tests.test_g35_commerce import g35                                             # noqa: E402,F401

CHILD = pathlib.Path(__file__).with_name("ap2_sdk_child.py")
AUD, NONCE = "vsb-0123456789", "n-" + "a" * 20


def sdk(mode, asked):
    env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": os.environ["SDK_AP2_SOURCE"], "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.run([os.environ["SDK_AP2_PYTHON"], "-s", str(CHILD), mode], input=json.dumps(asked), env=env,
                       capture_output=True, text=True, timeout=120, cwd="/")
    assert p.returncode == 0, "the SDK's process ended: " + (p.stderr.strip().splitlines() or ["nothing said"])[-1][:300]
    return json.loads(p.stdout)


def say(case, result):
    print(f"ap2: {case}: {result}", flush=True)
    return result


def test_an_issued_chain_is_compared_both_ways(g35):                                            # noqa: F811
    from agentic_core.interop.ap2 import closer as CL, mandates as MD, sdjwt as SJ, trust as T
    tok, claims = G._signed(g35)
    cart = {"currency": "XTS", "total": 700, "items": [{"id": "x-1", "quantity": 2, "unit_amount": 350}]}
    closed, shown = CL.close(tok, cart=cart), CL.present(tok, aud=AUD)
    pay, pay_claims = G._signed(g35, G._claims("OpenPaymentMandate", max_total=500))
    paid = CL.close(pay, payment={"currency": "XTS", "amount": 500, "payee": G.ENT})
    person, closer = SJ.public_jwk(T.person_key("platform")), T.closer_jwk()
    jws, first, *rest = tok.split("~")
    raw = json.loads(SJ.unb64u(first))
    raw[2] = 1
    forged = "~".join([jws, SJ.b64u(json.dumps(raw).encode()), *rest])
    payloads = {n: SJ.verify(t, k, typ=MD.TYP, now=int(time.time()), **kw) for n, t, k, kw in (
        ("OpenCheckoutMandate", tok, SJ.key_of_jwk(person), {"as_holder": closer}),
        ("CheckoutMandate", closed, SJ.key_of_jwk(closer), {}),
        ("OpenPaymentMandate", pay, SJ.key_of_jwk(person), {"as_holder": closer}),
        ("PaymentMandate", paid, SJ.key_of_jwk(closer), {}))}
    got = sdk("read", {
        "tokens": {"OpenCheckoutMandate": {"token": tok, "key": person}, "CheckoutMandate": {"token": closed, "key": closer},
                   "OpenPaymentMandate": {"token": pay, "key": person}, "PaymentMandate": {"token": paid, "key": closer},
                   "presented": {"token": shown["presented"], "key": person, "aud": AUD, "nonce": shown["nonce"]},
                   "another audience": {"token": shown["presented"], "key": person, "aud": "x", "nonce": shown["nonce"]},
                   "another key": {"token": tok, "key": closer}, "tampered": {"token": forged, "key": person}},
        "claims": payloads, "chain": {"open": tok, "closed": closed, "key": person, "aud": AUD, "nonce": NONCE}})
    bad = []
    for n, p in payloads.items():                       # the same claims, member for member
        same = got[n]["ok"] and got[n]["value"] == p
        bad += [n] if say(f"our {n} read by the SDK's SD-JWT layer", "passed" if same else
                          "failed: " + got[n].get("why", "other claims")) != "passed" else []
    same = got["presented"]["ok"] and got["presented"]["value"] == payloads["OpenCheckoutMandate"]
    bad += [] if say("our key-bound presentation read by the SDK", "passed" if same else "failed: " + got["presented"].get(
        "why", "other claims")) == "passed" else ["presented"]
    for n in ("another audience", "another key"):
        bad += [] if say(f"{n}: the SDK refuses too", "passed" if not got[n]["ok"] else "failed: read") == "passed" else [n]
    #  a changed disclosure: this platform refuses the token; the library leaves the claim out. Neither reads it as signed
    lost = not got["tampered"]["ok"] or got["tampered"]["value"].get(raw[1]) is None
    bad += [] if say("a tampered disclosure is never read as signed", "passed" if lost else "failed: read") == "passed" \
        else ["tampered"]
    theirs = sdk("issue", {"aud": AUD, "nonce": NONCE, "typ": MD.TYP})
    now, root = int(time.time()), SJ.key_of_jwk(theirs["key"])
    bad += [] if say("the SDK reads its own chain (the control)", "passed" if theirs["own"] == {"ok": True, "value": 2}
                     else "failed: " + str(theirs["own"])) == "passed" else ["control"]
    try:
        v = SJ.verify(theirs["library"], root, typ=MD.TYP, now=now, require_kb=True, aud=AUD, nonce=NONCE,
                      seen=lambda _a, _n: False)
        r = "passed" if v["constraints"] == {"max_total": 7} and v["cnf"] == {"jwk": theirs["holder"]} else "failed: claims"
    except SJ.Refused as e:
        r = f"failed: {e}"
    bad += [] if say("an SD-JWT of the SDK's library in our profile read here", r) == "passed" else ["library"]
    #  the mandates themselves: what differs is said, and each difference is a refusal on the side that meets it
    for n in MD.OPEN | dict.fromkeys(MD.CLOSED):
        say(f"our {n} as the SDK's type", "passed" if got["type " + n]["ok"] else "differs: " + got["type " + n]["why"])
    say("our chain as the SDK's chain", "passed" if got["chain"]["ok"] else "differs: " + got["chain"]["why"])
    try:
        SJ.verify(theirs["open"], root, typ=MD.TYP, now=now, as_holder=theirs["holder"])
        r = "passed"
    except SJ.Refused as e:
        r = f"differs: {e}"
    say("the SDK's open mandate read here", r)
    try:
        MD.verify_chain(theirs["open"], theirs["closed"], aud=AUD, nonce=NONCE)
        bad.append("the SDK's chain was accepted as this platform's")
    except MD.Refused as e:
        say("the SDK's chain as this platform's", f"differs: {e}")
    assert bad == [], bad
