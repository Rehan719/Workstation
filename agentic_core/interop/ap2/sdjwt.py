"""W3328 (AP-29, P17.28; merged round G35) - SD-JWT, ISSUED AND VERIFIED STRICTLY (ES256 only).

The compact form: <issuer JWS>~<disclosure>~...~<key-binding JWT or nothing>. Built here on the cryptography library
already in the lock (no JWT or SD-JWT package is added; the package index's "ap2" is refused, and the AP2 SDK is an
oracle in its own environment only, never imported by the product).

ISSUE (issue): the issuer JWS's header is exactly {alg: ES256, typ}; its payload carries the always-visible claims,
_sd (the sha-256 digests, base64url, of each disclosure, sorted), _sd_alg "sha-256", iat and exp (integers), and cnf
{jwk} when a holder's key is bound. Each disclosure is base64url(JSON [salt, name, value]) with a 128-bit salt.
PRESENT (present): the holder appends a key-binding JWT, header {alg: ES256, typ: "kb+jwt"}, payload {iat, aud, nonce,
sd_hash} where sd_hash is base64url(sha-256) of everything before it, signed by the key cnf names.

VERIFY (verify), the first failure answering (Refused, nothing kept):
  * the form: exactly one JWS, then disclosures, then a KB-JWT or the empty string; at most 16 KiB in all;
  * the header: alg in ALGS (ES256 only: "none", HS*, RS* and every other name refused), typ exactly the one expected,
    no other header member (no jku, jwk, x5u, x5c, crit, kid: a key is never taken from the token itself);
  * the signature: ES256 under the issuer key the CALLER names (never one the token carries), raw r||s, 64 bytes;
  * the claims: iat and exp integers, iat not more than 60 s ahead of this machine's clock, exp after it; _sd_alg
    "sha-256"; no claim name reserved (_sd, _sd_alg, cnf ...) disclosed;
  * every disclosure well formed, its digest in _sd, none twice, its name not already a visible claim: A TAMPERED
    DISCLOSURE (any changed byte) has another digest and is refused;
  * key binding: when cnf is present, a KB-JWT is REQUIRED (require_kb) and must verify under cnf.jwk, with typ kb+jwt,
    alg ES256, aud and nonce exactly the caller's, iat within 5 minutes, and sd_hash over the presented token; and THE
    NONCE IS SPENT (seen()): a nonce presented twice is refused (replay).
Nothing here reads a switch, a setting or the network."""
from __future__ import annotations

import base64
import datetime
import hashlib
import json
import re
import secrets
from typing import Any, Callable, Dict, List, Optional, Tuple

ALGS = ("ES256",)
SD_ALG = "sha-256"
KB_TYP = "kb+jwt"
MAX_TOKEN = 16 * 1024
SKEW = 60
KB_WINDOW = 300
RESERVED = ("_sd", "_sd_alg", "cnf", "iat", "exp", "nbf", "iss", "sub", "aud", "nonce", "...")
B64 = re.compile(r"^[A-Za-z0-9_-]*\Z")


class Refused(ValueError):
    """A fixed sentence; nothing was kept."""


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def unb64u(s: str) -> bytes:
    if not isinstance(s, str) or not B64.match(s) or len(s) % 4 == 1:
        raise Refused("refused: not base64url")
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _nofloat(_t: str):
    raise Refused("refused: a float or a non-finite number is not a claim value here")


def _once(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out = dict(pairs)
    if len(out) != len(pairs):                      # G44b's review 1: two readers would each check another aud or exp
        raise Refused("refused: a token's object names one member twice")
    return out


def _json(b: bytes) -> Any:
    try:
        return json.loads(b.decode("utf-8"), parse_float=_nofloat, parse_constant=_nofloat,
                          object_pairs_hook=_once)
    except Refused:
        raise
    except (UnicodeDecodeError, ValueError):
        raise Refused("refused: not JSON") from None


def _dump(v: Any) -> bytes:
    return json.dumps(v, separators=(",", ":"), sort_keys=True, ensure_ascii=True, allow_nan=False).encode("ascii")


# ── keys ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def new_key():
    from cryptography.hazmat.primitives.asymmetric import ec
    return ec.generate_private_key(ec.SECP256R1())


def public_jwk(key) -> Dict[str, str]:
    pub = key.public_key() if hasattr(key, "public_key") else key
    n = pub.public_numbers()
    return {"kty": "EC", "crv": "P-256", "x": b64u(n.x.to_bytes(32, "big")), "y": b64u(n.y.to_bytes(32, "big"))}


def key_of_jwk(jwk: Any):
    from cryptography.hazmat.primitives.asymmetric import ec
    if not isinstance(jwk, dict) or set(jwk) != {"kty", "crv", "x", "y"} or jwk.get("kty") != "EC" \
            or jwk.get("crv") != "P-256":
        raise Refused("refused: a key is a P-256 public JWK {kty, crv, x, y}")
    x, y = unb64u(jwk["x"]), unb64u(jwk["y"])
    if len(x) != 32 or len(y) != 32:
        raise Refused("refused: a P-256 key's coordinates are 32 bytes each")
    try:
        return ec.EllipticCurvePublicNumbers(int.from_bytes(x, "big"), int.from_bytes(y, "big"),
                                             ec.SECP256R1()).public_key()
    except ValueError:
        raise Refused("refused: the key is not a point on P-256") from None


def thumbprint(jwk: Dict[str, str]) -> str:
    """RFC 7638's thumbprint of a P-256 public JWK."""
    return b64u(hashlib.sha256(_dump({"crv": jwk["crv"], "kty": jwk["kty"], "x": jwk["x"], "y": jwk["y"]})).digest())


def _sign(key, signing_input: bytes) -> str:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    r, s = decode_dss_signature(key.sign(signing_input, ec.ECDSA(hashes.SHA256())))
    return b64u(r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def _verify_sig(pub, signing_input: bytes, sig_b64: str) -> None:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
    raw = unb64u(sig_b64)
    if len(raw) != 64:
        raise Refused("refused: an ES256 signature is 64 bytes")
    try:
        pub.verify(encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")),
                   signing_input, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise Refused("refused: the signature does not verify") from None


def jws(key, header: Dict[str, Any], payload: Dict[str, Any]) -> str:
    si = b64u(_dump(header)) + "." + b64u(_dump(payload))
    return si + "." + _sign(key, si.encode("ascii"))


def read_jws(token: str, pub, typ: str) -> Dict[str, Any]:
    """A JWS verified strictly under the key the caller names: header exactly {alg ES256, typ}, then the signature."""
    parts = token.split(".") if isinstance(token, str) else []
    if len(parts) != 3:
        raise Refused("refused: a JWS has three parts")
    header = _json(unb64u(parts[0]))
    if not isinstance(header, dict):
        raise Refused("refused: a JWS header is an object")
    alg = header.get("alg")
    if alg not in ALGS:
        raise Refused(f"refused: the algorithm {str(alg)[:20]!r} is not allowed (ES256 only; never none)")
    if set(header) != {"alg", "typ"}:
        raise Refused("refused: a header carries alg and typ only (a key is never taken from the token)")
    if header.get("typ") != typ:
        raise Refused(f"refused: the token's typ is not {typ}")
    _verify_sig(pub, (parts[0] + "." + parts[1]).encode("ascii"), parts[2])
    payload = _json(unb64u(parts[1]))
    if not isinstance(payload, dict):
        raise Refused("refused: a JWS payload is an object")
    return payload


# ── issue and present ──────────────────────────────────────────────────────────────────────────────────────────────

def disclosure(name: str, value: Any) -> Tuple[str, str]:
    d = b64u(_dump([b64u(secrets.token_bytes(16)), name, value]))
    return d, b64u(hashlib.sha256(d.encode("ascii")).digest())


def issue(key, *, typ: str, claims: Dict[str, Any], disclose: Dict[str, Any], iat: int, exp: int,
          cnf_jwk: Optional[Dict[str, str]] = None) -> str:
    if any(k in RESERVED for k in disclose) or set(disclose) & set(claims):
        raise Refused("refused: a reserved or visible claim is never also disclosed")
    if any(k in ("_sd", "_sd_alg", "cnf") for k in claims):
        raise Refused("refused: _sd, _sd_alg and cnf are the issuer's own")
    ds = [disclosure(k, v) for k, v in disclose.items()]
    payload = {**claims, "_sd": sorted(h for _d, h in ds), "_sd_alg": SD_ALG, "iat": int(iat), "exp": int(exp)}
    if cnf_jwk is not None:
        payload["cnf"] = {"jwk": cnf_jwk}
    return jws(key, {"alg": "ES256", "typ": typ}, payload) + "~" + "".join(d + "~" for d, _h in ds)


def present(token: str, holder_key, *, aud: str, nonce: str, iat: int) -> str:
    if not token.endswith("~"):
        raise Refused("refused: a token is presented once")
    sd_hash = b64u(hashlib.sha256(token.encode("ascii")).digest())
    return token + jws(holder_key, {"alg": "ES256", "typ": KB_TYP},
                       {"iat": int(iat), "aud": aud, "nonce": nonce, "sd_hash": sd_hash})


def issuer_part(token: str) -> str:
    """The token without its key binding (what a closed hop's parent digest and a receipt bind)."""
    return token[: token.rindex("~") + 1] if "~" in token else token


# ── verify ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def verify(token: Any, issuer_pub, *, typ: str, now: int, require_kb: bool = False, aud: Optional[str] = None,
           nonce: Optional[str] = None, seen: Optional[Callable[[str, str], bool]] = None,
           as_holder: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """The token's claims, disclosed and checked (see the module's VERIFY), or Refused. as_holder: the verifier IS the
    holder cnf names (it passes that key's public JWK): no key binding is presented to oneself, so none is read."""
    if not isinstance(token, str) or not token or len(token) > MAX_TOKEN or token.count("~") < 1:
        raise Refused("refused: an SD-JWT is <JWS>~<disclosures>~<key binding or nothing>, at most 16 KiB")
    parts = token.split("~")
    jwt_s, discs, kb = parts[0], parts[1:-1], parts[-1]
    payload = read_jws(jwt_s, issuer_pub, typ)
    iat, exp = payload.get("iat"), payload.get("exp")
    if type(iat) is not int or type(exp) is not int:
        raise Refused("refused: iat and exp are integers")
    if iat > now + SKEW:
        raise Refused("refused: the token was issued in the future")
    if exp <= now:
        raise Refused("refused: the token has expired")
    if payload.get("_sd_alg") != SD_ALG:
        raise Refused("refused: _sd_alg is sha-256")
    sd = payload.get("_sd")
    if not isinstance(sd, list) or not all(isinstance(x, str) for x in sd) or len(set(sd)) != len(sd):
        raise Refused("refused: _sd is a list of distinct digests")
    out = {k: v for k, v in payload.items() if k not in ("_sd", "_sd_alg")}
    used: List[str] = []
    for d in discs:
        h = b64u(hashlib.sha256(d.encode("ascii")).digest())
        if h not in sd:
            raise Refused("refused: a disclosure is not one the issuer signed (tampered, or added)")
        if h in used:
            raise Refused("refused: a disclosure is given twice")
        used.append(h)
        arr = _json(unb64u(d))
        if not (isinstance(arr, list) and len(arr) == 3 and isinstance(arr[0], str) and isinstance(arr[1], str)):
            raise Refused("refused: a disclosure is [salt, name, value]")
        if arr[1] in RESERVED or arr[1] in out:
            raise Refused("refused: a disclosure names a reserved or visible claim")
        out[arr[1]] = arr[2]
    cnf = payload.get("cnf")
    if as_holder is not None:
        if require_kb or kb or not isinstance(cnf, dict) or set(cnf) != {"jwk"} \
                or thumbprint(as_holder) != thumbprint(cnf["jwk"]):
            raise Refused("refused: the verifier is not the holder this token's cnf names")
    elif cnf is not None or require_kb:
        if not kb:
            raise Refused("refused: this token is bound to a holder's key, so a key-binding JWT is required")
        if not isinstance(cnf, dict) or set(cnf) != {"jwk"}:
            raise Refused("refused: a key-binding JWT needs the token's cnf {jwk}")
        kbp = read_jws(kb, key_of_jwk(cnf["jwk"]), KB_TYP)
        if set(kbp) != {"iat", "aud", "nonce", "sd_hash"}:
            raise Refused("refused: a key-binding JWT carries iat, aud, nonce and sd_hash only")
        if type(kbp["iat"]) is not int or abs(now - kbp["iat"]) > KB_WINDOW:
            raise Refused("refused: the key binding was not made within the last 5 minutes")
        if aud is None or kbp["aud"] != aud:
            raise Refused("refused: the key binding names another audience")
        if nonce is None or kbp["nonce"] != nonce:
            raise Refused("refused: the key binding carries another nonce")
        if kbp["sd_hash"] != b64u(hashlib.sha256(token[: len(token) - len(kb)].encode("ascii")).digest()):
            raise Refused("refused: the key binding is over another presentation")
        if seen is None or seen(aud, nonce):
            raise Refused("refused: this nonce was presented already (a replay)")
    elif kb:
        raise Refused("refused: a key-binding JWT on a token bound to no key")
    return out
