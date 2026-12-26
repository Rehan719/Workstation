"""G75 (the Owner's laptop sitting D of 2026-12-22; FU-2845): the Twenty load as v2.74.0 takes it, the refusal's
message said only when it names a known field, and act 8's retry.

Sitting D's load of the fixture maker's made-up records into Twenty v2.74.0 was refused (400 to POST /rest/companies
after 0 writes; 1 message withheld). The Owner's laptop read the causes from the running release: the company has no
"employees" field, the person no "city" field (unknown fields are refused), and primaryPhoneCountryCode "+44" is
refused ("GB" is accepted, alone or with primaryPhoneCallingCode "+44").

Guards: the shapes (test_g75_shape_), the refusal's messages (test_g75_message_) and act 8 and the row
(test_g75_census_). NOTHING CONNECTS OUTWARD: every service is a stand-in on 127.0.0.1; every record is the fixture
maker's made-up one and every key is made up per run."""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

import test_g67_hisn_chapters as G67  # noqa: E402
import test_g68_service_live as G68  # noqa: E402

_off = G68._off                         # every service switch and credential unset for each test (autouse)

#  the fields the Owner's laptop read from Twenty v2.74.0 for the two writes (the loader sends no other)
COMPANY_OK = {"name", "domainName", "address"}
PERSON_OK = {"name", "emails", "phones", "jobTitle", "companyId"}


class _V274(G68._Twenty):
    """A stand-in CRM refusing as sitting D's release did: an unknown field, or a phone country that is not a
    two-letter code, is answered 400 with a BadRequestException naming the field."""

    def post(self, path, body):
        allowed = COMPANY_OK if path == "/rest/companies" else PERSON_OK
        for k in body:
            if k not in allowed:
                return 400, {"statusCode": 400, "error": "BadRequestException",
                             "messages": [f"Object doesn't have any \"{k}\" field."]}
        cc = (body.get("phones") or {}).get("primaryPhoneCountryCode")
        if cc is not None and not re.fullmatch(r"[A-Z]{2}", cc):
            return 400, {"statusCode": 400, "error": "BadRequestException",
                         "messages": [f"Invalid country code {cc}"]}
        return super().post(path, body)


# ── the shapes ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g75_shape_the_load_and_recording_carry_only_v274s_fields_and_a_strict_stand_in_takes_all_nine(monkeypatch):
    """S1 the maker's files are as it makes them; the load's companies carry no "employees", its people no "city", and
    each phone is "GB" with the calling code "+44"; the recording likewise. S2 a stand-in refusing as v2.74.0 did takes
    all 9 writes. S3 the adapter's export has no employees or person city, a phone's country is "GB"; the profile has
    no employees line and its digests are sealed."""
    from agentic_core.adapters import service as SV, service_load as L, twenty as TW
    from agentic_core.migration import spec as SP
    sys.path.insert(0, str(ROOT / "integration_tests/fixtures/migration"))
    import make as MK
    assert MK.main(["check"]) == 0
    doc = L.load_file("twenty")
    cos = [w["body"] for w in doc["writes"] if w["path"] == "/rest/companies"]
    ppl = [w["body"] for w in doc["writes"] if w["path"] == "/rest/people"]
    assert len(cos) == 3 and len(ppl) == 6
    assert all(set(c) <= COMPANY_OK for c in cos), cos
    assert all(set(p) <= PERSON_OK for p in ppl), ppl
    assert all(p["phones"]["primaryPhoneCountryCode"] == "GB" and p["phones"]["primaryPhoneCallingCode"] == "+44"
               for p in ppl)
    rec = G68._rec("twenty")
    people = rec["exchanges"][0]["body"]["data"]["people"]
    comps = rec["exchanges"][1]["body"]["data"]["companies"]
    assert all("employees" not in c for c in comps) and all("city" not in p for p in people)
    assert all(p["phones"]["primaryPhoneCountryCode"] == "GB" for p in people)
    #  S2
    tw = SV.SERVICES["twenty"]
    monkeypatch.setenv(tw.switch, "true")
    monkeypatch.setenv(tw.credential_env, G68._key())
    crm = _V274()
    srv, h, port = G68._serve(store=crm)
    try:
        out = L.load("twenty", "127.0.0.1", port)
    finally:
        G68._stop(srv)
    assert out["state"] == "loaded" and out["written"] == 9 and len(crm.companies) == 3 and len(crm.people) == 6
    #  S3
    got = TW.export(SV.Client(tw, recording=rec))
    assert all("employees" not in c and set(c) == set(TW.COMPANY_FIELDS) for c in got["companies"])
    assert all("city" not in p and set(p) == set(TW.PEOPLE_FIELDS) for p in got["people"])
    assert {p["phone_country"] for p in got["people"]} == {"GB"}
    prof = json.loads((ROOT / "agentic_core/migration/profiles/twenty.json").read_text(encoding="utf-8"))
    lines = [ln for e in prof["exports"] for ln in e["spec"]["lines"]]
    assert not any("employees" in (ln.get("field"), ln.get("from")) for ln in lines), lines
    assert not any("city" in (ln.get("field"), ln.get("from")) for e in prof["exports"] if e["export"] == "people"
                   for ln in e["spec"]["lines"])
    assert all(e["spec"]["digest"] == SP.digest_of(e["spec"]) for e in prof["exports"])


# ── the refusal's messages ───────────────────────────────────────────────────────────────────────────────────────────
def test_g75_message_said_only_when_it_names_a_known_field_and_holds_no_record_value(monkeypatch, capsys):
    """M1 sitting D's answer to a company sent with "employees": the message naming "employees" is said, with the
    codes. M2 a message quoting a record value (a company word, the "+44" sent, a 3-letter value) is withheld, though it
    names a field.
    M3 a plain message naming no field the loader knows is withheld. M4 a code that is not one token must name a field.
    M5 end to end: the old body's refusal prints the message through the command; the credential is never said."""
    from agentic_core.adapters import service as SV, service_load as L
    tw = SV.SERVICES["twenty"]
    key = G68._key()
    monkeypatch.setenv(tw.credential_env, key)
    doc = L.load_file("twenty")
    co = json.loads(json.dumps(doc["writes"][0]["body"]))
    old = dict(co, employees=4)
    said = {"statusCode": 400, "error": "BadRequestException",
            "messages": ["Object company doesn't have any \"employees\" field."]}
    out = L.error_detail(tw, said, old)
    assert "messages: Object company doesn't have any \"employees\" field." in out, out
    assert "statusCode 400" in out and "error BadRequestException" in out and "withheld" not in out, out
    #  M2
    word = co["name"].split()[0]
    person = json.loads(json.dumps(next(w["body"] for w in doc["writes"] if w["path"] == "/rest/people")))
    person["phones"]["primaryPhoneCountryCode"] = "+44"
    short = dict(person, jobTitle="Ops")                 # a value too short to be a "word" of the record (3 letters)
    for msg, body in ((f"name {word} is not allowed", co),
                      ("Invalid country code +44 for primaryPhoneCountryCode", person),
                      ("jobTitle Ops is not one of the titles", short)):
        out = L.error_detail(tw, {"messages": [msg]}, body)
        assert msg not in out and "1 message(s) withheld" in out, (msg, out)
        assert word not in out and "+44" not in out and "Ops" not in out, out
    #  M3, M4
    out = L.error_detail(tw, {"message": "Object doesn't have any \"color\" field."}, co)
    assert "color" not in out and "1 message(s) withheld" in out, out
    out = L.error_detail(tw, {"error": "Bad request for everything"}, co)
    assert "Bad request" not in out and "1 message(s) withheld" in out, out
    out = L.error_detail(tw, {"error": "the addressCity is not known"}, co)
    assert "error the addressCity is not known" in out, out
    #  M5
    monkeypatch.setenv(tw.switch, "true")

    class _Once(G68._Twenty):
        def post(self, path, body):
            return 400, {"statusCode": 400, "error": "BadRequestException",
                         "messages": ["address.addressCity must be a string", f"bad {key[12:30]}"]}
    srv, h, port = G68._serve(store=_Once())
    loader = G67._mod("service_load")
    try:
        assert loader.main(["load", "twenty", "--port", str(port)]) == 2
        text = capsys.readouterr().out
    finally:
        G68._stop(srv)
    assert text.startswith("twenty: REFUSED - the service answered 400 to POST /rest/companies"), text
    assert "messages: address.addressCity must be a string" in text and "1 message(s) withheld" in text, text
    assert key[12:30] not in text and key not in text


# ── act 8 and the row ────────────────────────────────────────────────────────────────────────────────────────────────
def test_g75_census_act_8_says_the_retry_and_sitting_ds_steps_and_fu_2845_records_it():
    """A1 act 8's Twenty part opens with the retry (only a new key; kept stopped, workspace empty); step 5 up to three
    runs or a longer --wait-timeout; step 6 opportunities a board view only; step 7 Settings > Developers > API and the
    15-day expiry; step 12 docker update --restart=no (restart: always) before stopping; no web host but loopback.
    A2 FU-2845 stays open, its note recording sitting D and G75."""
    sit = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    sec = sit[sit.index("### Act 8, step by step"):]
    sec = sec[:sec.index("\n## ")]
    crm = sec[sec.index("The CRM (Twenty"):sec.index("\n1. ")]
    assert "only a new key" in crm and "stopped" in crm and "empty" in crm, crm
    step = {int(m.group(1)): m.group(2) for m in re.finditer(r"(?ms)^(\d+)\. (.*?)(?=^\d+\. |\Z)", sec)}
    assert "three runs" in step[5] and "--wait-timeout" in step[5]
    assert "board view only" in step[6]
    assert "Settings > Developers > API" in step[7] and "15 days" in step[7]
    assert "docker update --restart=no" in step[12] and "restart: always" in step[12]
    assert step[12].index("docker update") < step[12].index("down --volumes")
    assert "names a field" in step[9]
    hosts = re.findall(r"https?://([^/\s:`]+)", sec)
    assert set(hosts) <= {"127.0.0.1"}, hosts
    fu = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    r = fu["FU-2845"]
    #  CHANGED ON PURPOSE (G151, W3491): the row closed on act 8's run in CI; its note keeps sitting D
    assert (r["status"], r.get("closed_by")) in (("open", None), ("done", "W3491")) and "22 Dec 2026" in r["note"] and "G75" in r["note"]
    assert "employees" in r["note"] and "retry" in r["note"]


def test_g75_message_review1_a_value_or_the_credential_split_across_words_is_withheld(monkeypatch):
    """Review 1 of G75: a message naming a known field that quotes a record value or the credential split by spaces or
    punctuation (a phone in pairs, an email's local part in threes, the company's name letter by letter, the key in
    fives) is withheld; a whole 3-character value is withheld in a code too; sitting D's message is still said."""
    from agentic_core.adapters import service as SV, service_load as L
    tw = SV.SERVICES["twenty"]
    key = G68._key()
    monkeypatch.setenv(tw.credential_env, key)
    doc = L.load_file("twenty")
    co = json.loads(json.dumps(doc["writes"][0]["body"]))
    pe = json.loads(json.dumps(next(w["body"] for w in doc["writes"] if w["path"] == "/rest/people")))
    ph = pe["phones"]["primaryPhoneNumber"]
    local = pe["emails"]["primaryEmail"].split("@")[0]

    def cut(s, n, sep=" "):
        return sep.join(s[i:i + n] for i in range(0, len(s), n))
    for msg, body in ((f"primaryPhoneNumber {cut(ph, 2)} is not valid", pe),
                      (f"primaryPhoneNumber {cut(ph, 4, '.')} is not valid", pe),
                      (f"primaryEmail {cut(local, 3)} is not valid", pe),
                      (f"name {' '.join(co['name'])} is taken", co),
                      (f"name token {cut(key, 5)}", co),
                      (f"name token {cut(key, 3)}", co)):
        out = L.error_detail(tw, {"messages": [msg]}, body)
        assert msg not in out and "1 message(s) withheld" in out, (msg, out)
    short = dict(pe, jobTitle="Ops")
    out = L.error_detail(tw, {"error": "Ops"}, short)
    assert "Ops" not in out and "1 message(s) withheld" in out, out
    old = dict(co, employees=4)
    out = L.error_detail(tw, {"statusCode": 400, "error": "BadRequestException",
                              "messages": ["Object company doesn't have any \"employees\" field."]}, old)
    assert "withheld" not in out and "\"employees\" field." in out, out


def test_g75_ci_a_record_id_whose_hex_holds_a_mobile_shape_is_no_phone_but_a_real_mobile_still_refuses():
    """PR 493 CI: a stand-in's random record id (companyId) whose last group read 07 and nine digits was refused as
    a phone. A UUID is masked before the mobile scan; a mobile beside it, or a phone field, is still refused."""
    from agentic_core.adapters import recorded as R
    rid = "3f2b9c1e-5d4a-4e7b-8c21-a07123456789"
    assert R.UK_MOBILE.search(rid), "the plant must hold the mobile shape"
    assert R.phone_refusal(rid) is None
    assert R.phone_refusal(f"companyId {rid}") is None
    assert R.phone_refusal(f"{rid} call 07123 456789") is not None
    assert R.phone_refusal("07123456789") is not None
    assert R.phone_refusal("07700 900123") is None
