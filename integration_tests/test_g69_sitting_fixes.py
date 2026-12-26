"""G69 (the fixes of the Owner's laptop sitting of 2026-12-21; FU-2884, FU-2845): the first page of Hisn al-Muslim's
entries fits its operation's own size cap and the probe prints a FAIL line for any step the gate refuses; the Twenty
load's made-up companies carry https domains under example.com and the loader says a 4xx's field names only; act 8's
steps as the Owner ran them.

Guards: the per-operation cap (test_g69_cap_), the probe's FAIL lines (test_g69_probe_), the made-up web addresses
(test_g69_urls_), the 4xx's detail (test_g69_error_), the demo records' message (test_g69_demo_) and act 8 and the rows
(test_g69_census_). NOTHING CONNECTS OUTWARD: every source and service is a stand-in on 127.0.0.1; no real dua text,
Arabic or English, is in this file (the placeholder bodies are the letter x); every key is made up per run."""
from __future__ import annotations

import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

import test_g65_hisn_duas as G65  # noqa: E402
import test_g67_hisn_chapters as G67  # noqa: E402
import test_g68_service_live as G68  # noqa: E402

PROVIDER = "retrieval_sunnah_hisn"
_off = G68._off                         # every service switch and credential unset for each test (autouse)


def _big_entries(monkeypatch, body_bytes):
    """The stand-in's entries, each with a placeholder body of body_bytes letters x (no text of any source)."""
    plain = G65.entry_item

    def entry(e, n):
        h = plain(e, n)
        for i in h["hadith"]:
            i["body"] = "x" * body_bytes
        return h
    monkeypatch.setattr(G65, "entry_item", entry)


# ── the per-operation size cap ───────────────────────────────────────────────────────────────────────────────────────
def test_g69_cap_the_entries_operation_has_its_own_bounded_cap_and_every_other_keeps_the_rows(monkeypatch):
    """C1 hisn_book_entries carries max_bytes 2000000; the row keeps 200000 and no other operation of any row carries
    its own. C2 the gate's response_cap takes an operation's own cap only as a whole number from 1 to the ceiling (4 MB);
    a bool, a text, 0 or a larger figure leaves the row's cap standing (never widens it)."""
    from agentic_core.science import egress
    rows = egress.operating_rows()
    row = rows[PROVIDER]
    ops = row["operations"]
    assert row["max_bytes"] == 200000 and ops["hisn_book_entries"]["max_bytes"] == 2000000
    assert ops["hisn_book_entries"]["fixed"] == {"limit": "100"} and ops["hisn_book_entries"]["daily"] == 7
    own = sorted((rid, op) for rid, r in rows.items() for op, spec in (r.get("operations") or {}).items()
                 if isinstance(spec, dict) and "max_bytes" in spec)
    assert own == [(PROVIDER, "hisn_book_entries")], own
    assert egress.response_cap(row, ops["hisn_book_entries"]) == 2000000
    for op in ("hisn_books", "hisn_topics", "hisn_entry"):
        assert egress.response_cap(row, ops[op]) == 200000, op
    assert egress.OP_MAX_BYTES_CEILING == 4_000_000
    for bad in (True, "2000000", 0, -1, 4_000_001, 50_000_000, 2.5e6, None):
        assert egress.response_cap(row, dict(ops["hisn_book_entries"], max_bytes=bad)) == 200000, bad
    assert egress.response_cap({}, {}) == 2_000_000 and egress.response_cap(row, None) == 200000


# ── the probe through the real gate ──────────────────────────────────────────────────────────────────────────────────
def test_g69_probe_a_full_entries_page_passes_and_a_refused_step_prints_its_own_fail_line(monkeypatch, tmp_path,
                                                                                         capsys):
    """P1 a first page of 100 entries of about 7 KB each (about 700 KB: over the row's 200000, under the operation's
    2000000), through the real gate against the stand-in on 127.0.0.1: every check PASSES (exit 0), no body is printed.
    P2 a page over 2000000 is refused by the gate (cut): the probe prints a FAIL line naming the entries step with the
    gate's sentence (exit 2), beside the PASS lines of the steps before it; nothing is written. P3 a refused list of
    books or chapters' page is a FAIL line of its own too."""
    from agentic_core.religious_domain.worship import hisn, hisn_fetch
    _big_entries(monkeypatch, 3500)
    egress, stand, p, store, _rows = G67._world(monkeypatch, tmp_path)
    wrote = []
    monkeypatch.setattr(hisn, "write_selection", lambda *a, **k: wrote.append("selection"))
    monkeypatch.setattr(hisn_fetch, "run", lambda *a, **k: wrote.append("fetch"))
    try:
        sel = G67._mod("hisn_select")
        before = p.read_bytes()
        #  P1
        assert sel.main(["--probe", "--as", "g69-owner"]) == 0
        out = capsys.readouterr().out
        assert out.count("PASS:") == 5 and "FAIL:" not in out, out
        assert "x" * 50 not in out and G65.KEY not in out
        entries_page = stand.seen[-1][0]
        assert entries_page == "/v1/collections/hisn/books/1/hadiths?limit=100&page=1", stand.seen
        #  P2
        _big_entries(monkeypatch, 12000)                      # 100 x 2 x 12000 letters: over 2000000
        assert sel.main(["--probe", "--as", "g69-owner"]) == 2
        out = capsys.readouterr().out
        assert out.splitlines()[0] == egress.CUT, out
        assert out.count("PASS:") == 3, out
        line = [ln for ln in out.splitlines() if "FAIL:" in ln]
        assert len(line) == 1 and sel.STEP_ENTRIES in line[0] and egress.CUT in line[0], out
        assert "x" * 50 not in out and G65.KEY not in out
        assert p.read_bytes() == before and wrote == [] and not store.exists()
    finally:
        stand.close()
    #  P3
    chapters = [G65.chapter_item(n, t) for n, t, _i in G65.TOPIC_INDEX]
    for answers, step, passes in (({}, sel.STEP_BOOKS, 0),
                                  ({"hisn_books": lambda q: G65.BOOKS}, sel.STEP_CHAPTERS, 1),
                                  ({"hisn_books": lambda q: G65.BOOKS,
                                    "hisn_topics": lambda q: G67._paged(chapters, q["page"])}, sel.STEP_ENTRIES, 3)):
        sel, asked, p = G67._fake_gate(monkeypatch, tmp_path, answers)
        assert sel.main(["--probe", "--as", "g69-owner"]) == 2
        out = capsys.readouterr().out
        assert out.count("PASS:") == passes and re.search(r"FAIL: " + re.escape(step) + r" \(REFUSED: made-up: not "
                                                          r"answered\)", out), out


# ── the made-up companies' web addresses ─────────────────────────────────────────────────────────────────────────────
class _StrictTwenty(G68._Twenty):
    """The CRM stand-in, with a URL check on a company's domain like a field validator's: https and a dotted name."""

    def post(self, path, body):
        if path == "/rest/companies":
            url = ((body.get("domainName") or {}).get("primaryLinkUrl")) or ""
            if not re.fullmatch(r"https://[a-z0-9-]+(\.[a-z0-9-]+)+/?", url) or url.endswith(".invalid"):
                return 400, {"statusCode": 400, "error": "BadRequestException",
                             "messages": ["domainName.primaryLinkUrl must be a valid URL"]}
        return super().post(path, body)


def test_g69_urls_the_companies_domains_are_https_under_example_com_and_any_other_web_address_is_refused(
        monkeypatch, tmp_path):
    """U1 the maker's Twenty load: each company's domain an https URL under example.com (as make.py makes it), every
    person's address still at example.invalid. U2 a CRM stand-in that checks the URL loads all 9 records. U3 a body
    with a bare domain, an http URL, an https URL off example.com/example.org, or a URL with a user part is refused
    before anything is sent."""
    from agentic_core.adapters import recorded as R, service as SV, service_load as L
    sys.path.insert(0, str(ROOT / "integration_tests/fixtures/migration"))
    import make as MK
    made = MK.everything()
    p = G68.SERVICES_FX / "load" / "twenty.json"
    assert p.read_bytes().replace(b"\r\n", b"\n") == made["services/load/twenty.json"]
    doc = L.load_file("twenty")
    urls = [w["body"]["domainName"]["primaryLinkUrl"] for w in doc["writes"] if w["path"] == "/rest/companies"]
    assert len(urls) == 3 and len(set(urls)) == 3
    assert all(re.fullmatch(r"https://[a-z]+\.example\.com", u) for u in urls), urls
    assert all(d.endswith(".invalid") for d in R.EMAIL.findall(p.read_text(encoding="utf-8")))
    #  U2
    tw = SV.SERVICES["twenty"]
    monkeypatch.setenv(tw.switch, "true")
    monkeypatch.setenv(tw.credential_env, G68._key())
    crm = _StrictTwenty()
    srv, h, port = G68._serve(store=crm)
    try:
        out = L.load("twenty", "127.0.0.1", port)
        assert out["state"] == "loaded" and out["written"] == 9 and len(crm.companies) == 3
    finally:
        G68._stop(srv)
    #  U3
    body = doc["writes"][0]["body"]
    for url in ("samplewood.invalid", "samplewood.example.com", "http://samplewood.example.com",
                "https://samplewood.invalid", "https://example.net.evil.test", "https://samplewood.example.co",
                "https://user@samplewood.example.com", "ftp://samplewood.example.org"):
        bad = json.loads(json.dumps(body))
        bad["domainName"]["primaryLinkUrl"] = url
        assert L.body_refusal(tw, bad) is not None, url
    for url in ("https://samplewood.example.com", "https://example.org", "https://a.b.example.org/"):
        good = json.loads(json.dumps(body))
        good["domainName"]["primaryLinkUrl"] = url
        assert L.body_refusal(tw, good) is None, url


# ── a 4xx's detail ───────────────────────────────────────────────────────────────────────────────────────────────────
class _Refusing(G68._Twenty):
    def __init__(self, answer):
        super().__init__()
        self.answer = answer

    def post(self, path, body):
        return 400, self.answer


def test_g69_error_a_4xx_prints_the_answers_field_names_and_only_messages_holding_no_record_value(
        monkeypatch, tmp_path, capsys):
    """E1 a 400 to the first write: the command prints REFUSED with the status, 0 writes, the error answer's field
    names, its codes and messages that hold no value of the record; a message holding a record's value (a company
    word, an address, the domain) or any part of the credential is withheld and counted, never printed. E2 an answer
    that is not JSON says so. E3 a 5xx says no detail (status only)."""
    from agentic_core.adapters import service as SV
    tw = SV.SERVICES["twenty"]
    key = G68._key()
    monkeypatch.setenv(tw.switch, "true")
    monkeypatch.setenv(tw.credential_env, key)
    answer = {"statusCode": 400, "error": "BadRequestException",
              "messages": ["domainName.primaryLinkUrl must be a valid URL",
                           "Samplewood Joinery Ltd is not allowed",
                           "duplicate https://samplewood.example.com",
                           f"bad token {key.split('.')[1][:12]}"],
              "details": {"field": "domainName", "value": "samplewood"}}
    srv, h, port = G68._serve(store=_Refusing(answer))
    loader = G67._mod("service_load")
    try:
        assert loader.main(["load", "twenty", "--port", str(port)]) == 2
        out = capsys.readouterr().out
    finally:
        G68._stop(srv)
    assert out.startswith("twenty: REFUSED - the service answered 400 to POST /rest/companies: the load stopped "
                          "after 0 write(s); the error answer's fields: [details, error, field, messages, statusCode, "
                          "value]"), out
    assert "error BadRequestException" in out and "statusCode 400" in out, out
    assert "messages: domainName.primaryLinkUrl must be a valid URL" in out, out
    assert "3 message(s) withheld" in out, out
    for never in ("Samplewood", "samplewood", "Joinery", "example.com", key, key.split(".")[1][:12]):
        assert never not in out, (never, out)
    #  E2, E3
    from agentic_core.adapters import service_load as L
    assert L.error_detail(tw, None, {}) == "the error answer is not JSON (no detail)"

    class _Five(G68._Twenty):
        def post(self, path, body):
            return 503, {"messages": ["made-up outage"]}
    srv, h, port = G68._serve(store=_Five())
    try:
        assert loader.main(["load", "twenty", "--port", str(port)]) == 2
        out = capsys.readouterr().out
    finally:
        G68._stop(srv)
    assert "answered 503" in out and "fields" not in out and "made-up outage" not in out, out



def test_g69_review1_field_names_partial_credential_and_odd_hosts_are_never_said_or_written(monkeypatch):
    """Review 1 of G69. R1 an error answer keyed by a record's value, or by part of the credential, has that field name
    withheld and counted, never said. R2 a message holding a 6-character run of the credential inside a longer word is
    withheld. R3 a web address whose host holds a backslash or a %-escape, a "//host" address, an upper-case scheme,
    and a bare domain with a path are refused before anything is sent."""
    from agentic_core.adapters import service as SV, service_load as L
    tw = SV.SERVICES["twenty"]
    key = "Rk" + uuid.uuid4().hex + "Zq"
    monkeypatch.setenv(tw.credential_env, key)
    body = json.loads(json.dumps(L.load_file("twenty")["writes"][0]["body"]))
    word = body["name"].split()[0]
    part = key[:10]                      # a field name starts with a letter
    out = L.error_detail(tw, {"errors": {word: "bad", part: 1, "field": "x"}}, body)
    assert word not in out and word.lower() not in out.lower() and part not in out, out
    assert "[errors, field]" in out and "2 field name(s) withheld" in out, out
    out = L.error_detail(tw, {"message": f"token xx{key[4:14]}"}, body)
    assert key[4:14] not in out and "1 message(s) withheld" in out, out
    for url in ("https://evil.test\\.example.com", "https://evil.test%2f.example.com", "//evil.test",
                "HTTPS://samplewood.example.com", "evil.test/path", "samplewood.example.com/x"):
        bad = json.loads(json.dumps(body))
        bad["domainName"]["primaryLinkUrl"] = url
        assert L.body_refusal(tw, bad) is not None, url


# ── the workspace's demo records ─────────────────────────────────────────────────────────────────────────────────────
def test_g69_demo_the_check_refusing_a_new_workspaces_demo_records_says_to_remove_them_first(monkeypatch, capsys):
    """D1 a CRM holding a demo person (a name off the fixture list): the check is refused by the synthetic screen and
    says to remove or soft-delete the demo records first (act 8), naming no value. D2 a demo company only (its name
    not the maker's): refused with the same hint. D3 after they are removed: empty."""
    from agentic_core.adapters import service as SV
    tw = SV.SERVICES["twenty"]
    monkeypatch.setenv(tw.switch, "true")
    monkeypatch.setenv(tw.credential_env, G68._key())
    crm = G68._Twenty()
    demo_first = "Zq" + uuid.uuid4().hex[:6]
    crm.people.append({"id": "d1", "name": {"firstName": demo_first, "lastName": "Zqdemo"},
                       "emails": {"primaryEmail": "", "additionalEmails": []}})
    srv, h, port = G68._serve(store=crm)
    loader = G67._mod("service_load")
    try:
        assert loader.main(["check", "twenty", "--port", str(port)]) == 2
        out = capsys.readouterr().out
        assert "synthetic data only" in out and "demo people, companies and opportunities" in out, out
        assert "soft-delete" in out and "act 8" in out and demo_first not in out, out
        crm.people.clear()
        crm.companies.append({"id": "d2", "name": "Zqdemo Corp"})
        assert loader.main(["check", "twenty", "--port", str(port)]) == 2
        out = capsys.readouterr().out
        assert "demo people, companies and opportunities" in out, out
        assert "Zqdemo" not in out
        crm.companies.clear()
        assert loader.main(["check", "twenty", "--port", str(port)]) == 0
        assert capsys.readouterr().out.strip() == "twenty: empty"
        assert not [s for s in h.seen if s[0] == "POST"]
    finally:
        G68._stop(srv)


# ── act 8 and the rows ───────────────────────────────────────────────────────────────────────────────────────────────
def test_g69_census_act_8_follows_the_owners_sitting_and_the_rows_record_it():
    """A1 act 8: the twenty/v tags (not an sdk/ tag), ENCRYPTION_KEY (APP_SECRET legacy) with every secret made and
    counted without printing, up -d --wait with a longer timeout or one re-run, the demo records removed before the
    check, the ERP admin password from the terminal as ${ERP_ADMIN_PASSWORD:?...}, the ERP's disk and memory needs
    and FU-2962; no web host but the loopback literal. A2 FU-2884 and FU-2845 record the sitting and G69, open;
    FU-2962 open, the Owner's."""
    sit = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    sec = sit[sit.index("### Act 8, step by step"):]
    sec = sec[:sec.index("\n## ")]
    step = {int(m.group(1)): m.group(2) for m in re.finditer(r"(?ms)^(\d+)\. (.*?)(?=^\d+\. |\Z)", sec)}
    assert "`twenty/v" in step[1] and "sdk/v" in step[1]
    assert "ENCRYPTION_KEY" in step[2] and "APP_SECRET" in step[2] and "legacy" in step[2]
    assert "RandomNumberGenerator" in step[2] and ".Count" in step[2] and "Get-Random" not in step[2]
    assert "Write-Host" not in step[2] and "Get-Content .env)" in step[2]
    assert "up -d --wait --wait-timeout" in step[5] and "once more" in step[5]
    assert "demo people, companies and opportunities" in step[6] and "step 9" in step[6]
    assert "${ERP_ADMIN_PASSWORD:?" in step[15] and "Read-Host -AsSecureString" in step[15]
    assert "Env:ERP_ADMIN_PASSWORD" in step[24]
    erp = sec[sec.index("The ERP (ERPNext"):]
    assert "25 GB" in erp[:400] and "8 GB" in erp[:400] and "FU-2962" in erp[:400]
    assert "example.com" in step[9] and "field names" in step[9]
    hosts = re.findall(r"https?://([^/\s:`]+)", sec)
    assert set(hosts) <= {"127.0.0.1"}, hosts
    fu = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    for i in ("FU-2884", "FU-2845"):
        #  CHANGED ON PURPOSE (G101, W3426): FU-2884 closed on the Owner's ruling of 23 Dec 2026 (sheet A18): its run
        #  is done; its note keeps the sitting's record
        #  CHANGED ON PURPOSE (G151, W3491): FU-2845 and FU-2962 closed on act 8's run in CI; their notes are kept
        shut = (i, fu[i]["status"], fu[i].get("closed_by")) in (("FU-2884", "done", "W3426"), ("FU-2845", "done", "W3491"))
        assert (fu[i]["status"] == "open" or shut) and "2026-12-21" in fu[i]["note"] and "G69" in fu[i]["note"], i
    assert "2000000" in fu["FU-2884"]["note"] and "example.com" in fu["FU-2845"]["note"]
    assert (fu["FU-2962"]["status"], fu["FU-2962"].get("closed_by")) in (("open", None), ("done", "W3491")) \
        and fu["FU-2962"]["owner_gated"] is True and fu["FU-2962"]["slot"] == "OWNER"
