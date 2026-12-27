"""G44b (review 2; FU-2886) - THE OFFICIAL AP2 v0.2.0 SDK's OWN SIDE of the oracle comparison, in its own environment
(.github/heavy/ap2.requirements.txt) with the repository's code/sdk/python at commit b4587ac1 on PYTHONPATH, started by
.github/heavy/test_sdk_ap2_live.py on a GitHub runner only. Never imported by the product; it imports nothing of it.

    python ap2_sdk_child.py read < ours.json      # the SDK reads the tokens and claims this platform made
    python ap2_sdk_child.py issue < asked.json    # the SDK issues a chain, verifies it itself, and hands it over

One JSON object on stdout. Every key is a throwaway made for the run; no record, no network."""
import hashlib
import json
import sys
import time

from ap2.sdk.generated.checkout_mandate import CheckoutMandate
from ap2.sdk.generated.open_checkout_mandate import OpenCheckoutMandate
from ap2.sdk.generated.open_payment_mandate import OpenPaymentMandate
from ap2.sdk.generated.payment_mandate import PaymentMandate
from ap2.sdk.mandate import MandateClient
from ap2.sdk.sdjwt import sd_jwt
from ap2.sdk.utils import b64url_encode
from jwcrypto.jwk import JWK
from sd_jwt.common import SDObj
from sd_jwt.holder import SDJWTHolder
from sd_jwt.issuer import SDJWTIssuer

MODELS = {"OpenCheckoutMandate": OpenCheckoutMandate, "CheckoutMandate": CheckoutMandate,
          "OpenPaymentMandate": OpenPaymentMandate, "PaymentMandate": PaymentMandate}


def tried(act):
    try:
        return {"ok": True, "value": act()}
    except Exception as e:                               # noqa: BLE001 - what the SDK refuses is the answer
        n = getattr(e, "error_count", None)
        why = "; ".join(sorted({"/".join(map(str, x["loc"][:2])) + " " + x["type"] for x in e.errors()})) if n else str(e)
        return {"ok": False, "why": f"{type(e).__name__}: {why[:300]}"}


def read(q):
    out = {}
    for name, t in q["tokens"].items():
        key = JWK(**t["key"])
        out[name] = tried(lambda: sd_jwt.verify(t["token"], key, expected_aud=t.get("aud"), expected_nonce=t.get("nonce")))
    for name, claims in q["claims"].items():
        out["type " + name] = tried(lambda: MODELS[name].model_validate(claims) and True)
    c = q["chain"]
    out["chain"] = tried(lambda: MandateClient().verify(c["open"][:-1] + "~~" + c["closed"], lambda _t: JWK(**c["key"]),
                                                        expected_aud=c["aud"], expected_nonce=c["nonce"]) and True)
    return out


def issue(q):
    root, holder, now = JWK.generate(kty="EC", crv="P-256"), JWK.generate(kty="EC", crv="P-256"), int(time.time())
    pub = {k: holder.export_public(as_dict=True)[k] for k in ("kty", "crv", "x", "y")}
    m = MandateClient()
    want = OpenCheckoutMandate(constraints=[{"type": "checkout.line_items", "items": [{
        "id": "l-1", "quantity": 2, "acceptable_items": [{"id": "x-1", "title": "Made-up item"}]}]}],
        cnf={"jwk": pub}, iat=now, exp=now + 3600)
    opened = m.create([want], root)
    jwt = "e30.e30.e30"
    closed = CheckoutMandate(checkout_jwt=jwt, checkout_hash=b64url_encode(hashlib.sha256(jwt.encode()).digest()), iat=now,
                             exp=now + 3600)
    chain = m.present(holder, opened, [closed], aud=q["aud"], nonce=q["nonce"])
    own = tried(lambda: len(m.verify(chain, lambda _t: root, expected_aud=q["aud"], expected_nonce=q["nonce"])))
    #  the SD-JWT library the SDK stands on, issuing in this platform's own profile (typ, iat, exp, a bound key)
    lib = SDJWTIssuer({"type": "OpenCheckoutMandate", "iat": now, "exp": now + 3600, SDObj("constraints"): {"max_total": 7}},
                      root, holder, extra_header_parameters={"typ": q["typ"]})
    h = SDJWTHolder(lib.sd_jwt_issuance)
    h.create_presentation({"constraints": True}, q["nonce"], q["aud"], holder)
    root_pub = {k: root.export_public(as_dict=True)[k] for k in ("kty", "crv", "x", "y")}
    return {"open": opened, "closed": chain.rsplit("~~", 1)[1], "own": own, "key": root_pub, "holder": pub,
            "library": h.sd_jwt_presentation}


if __name__ == "__main__":
    print(json.dumps({"read": read, "issue": issue}[sys.argv[1]](json.load(sys.stdin))))
