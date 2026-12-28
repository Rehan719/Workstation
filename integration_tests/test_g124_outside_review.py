"""G124 (P18.16, P13.18) - THE OUTSIDE-REVIEW MINIMISER: the narrowest outside questions, the packs (P13.18's dossier
generator, built once), and the states prepared -> sent -> answered -> recorded, where sent, answered and recorded are
the Owner's acts only and nothing leaves before the product is complete.

FU-3241 the questions: one for each of the 17 regulatory rows that name a professional (the fee row kept in-house), one
for each hold whose condition names a professional, G128's IP questions; what IVVA has established stated by class; no
question answered by an AI; a question restating an E2+ fact flagged (ACCEPT 2). FU-3242 the packs: per professional
kind, the solicitor first and the only one before launch, headed DRAFT, "fee: to be quoted", the IP pack in the
solicitor's; no claim word (ACCEPT 3), no name, e-mail or host (ACCEPT 4), counts never costs (ACCEPT 5); bound to an
exact commit. FU-3243 the states: sent, answered and recorded only by the Owner's command, refused to IVVA (ACCEPT 1),
sent refused before the product is complete, recorded holding the Owner's summary only. FU-3244 there is no send.

Blinds (S/plan/G124.blinds.md): an AI-answered question; a pack shown as sent; a professional's name stored; a pound
figure in a pack - each seen red.
"""
from __future__ import annotations

import ast
import copy
import json
import pathlib
import re
import subprocess
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TODAY = time.strftime("%Y-%m-%d", time.gmtime())
ATTEST = {k: {"answer": "yes", "on": TODAY} for k in ("the_owners_own_act", "no_word_names_a_person")}
IVVA_ACCT = {"account_kind": "service_identity", "vsb_id": "platform", "user_id": "u-g124-ivva"}


@pytest.fixture
def O():
    from agentic_core.ivva import outside_review
    return outside_review


@pytest.fixture
def doc(O):
    return O.build()


@pytest.fixture
def store(O, monkeypatch, tmp_path):
    p = tmp_path / "g124_states.json"
    monkeypatch.setattr(O, "store_path", lambda: p)
    return p


# ── FU-3241: the narrowest questions ─────────────────────────────────────────────────────────────────────────────
def test_g124_fu3241_every_row_and_hold_naming_a_professional_has_one_narrow_question(O, doc):
    reg = json.loads((ROOT / "docs/REGULATORY_APPLICABILITY.json").read_text(encoding="utf-8"))["rows"]
    asked = {r for q in doc["questions"] if q["kind"] == "regulatory row" for r in q["unblocks"]["rows"]}
    named = [r["id"] for r in reg if O.row_professionals(r)]
    #  CHANGED ON PURPOSE (G178, FU-3485): six rows more, each naming a professional (was 17)
    assert len(named) == 23 and asked == set(named)
    assert [x["row"] for x in doc["in_house"]] == ["uk-dp-fee"]          # the Owner's own reading: kept in-house
    hr = json.loads((ROOT / "docs/HOLD_READINESS.json").read_text(encoding="utf-8"))["holds"]
    from agentic_core.ivva import readiness as RD
    for p in hr:
        pros = {w["who"] for w in RD.who_of(str(p["condition"] or "")) if w["who"] in O.ROLES}
        got = {q["role"] for q in doc["questions"] if q["kind"] == "hold condition" and q["unblocks"]["holds"] == [p["id"]]}
        assert got == (set() if p["id"] == "H25" else pros), p["id"]
    for q in doc["questions"]:
        assert q["state"] == "prepared" and q["role"] in O.ROLES and q["register"].startswith("docs/")
        assert q["established"] and all(e["class"] in RD.H_CLASSES for e in q["established"]), q["id"]
        assert q["asks"] and q["not_asked"] and not q["flags"]
    #  the narrowest: a hold's question quotes only the part of its condition that names that professional
    h01 = {q["role"]: q["clause"] for q in doc["questions"] if q["id"].startswith("Q-H01-")}
    assert "scholar" in h01["a roster scholar"] and "safeguarding" not in h01["a roster scholar"]
    assert [q for q in doc["questions"] if q["kind"] == "IP and licence"]
    assert O.problems(doc) == []


def test_g124_fu3241_no_question_is_answered_by_an_ai(O, doc):
    """Blind 1: an AI-answered question."""
    bad = copy.deepcopy(doc)
    bad["questions"][0]["answer"] = "yes, it applies"
    assert any("carries an answer" in p for p in O.problems(bad))
    with pytest.raises(ValueError):
        O.outputs(bad, ROOT / "g124_nowhere")
    bad = copy.deepcopy(doc)
    bad["questions"][1]["state"] = "answered"
    assert O.problems(bad)


def test_g124_fu3241_a_question_restating_an_e2_fact_is_flagged(O, doc):
    q = copy.deepcopy(doc["questions"][0])
    fact = "the hold's guard keeps it off for every account"
    q["established"].append({"class": "E2", "pointer": "integration_tests/test_x.py#g", "says": fact})
    assert O.restates(q) == []
    q["asks"] = f"Is it true that {fact}?"
    assert O.restates(q) and "E2" in O.restates(q)[0]
    q["established"][-1]["class"] = "E1"                    # below E2: a professional may be asked to look at it
    assert O.restates(q) == []
    bad = copy.deepcopy(doc)
    bad["questions"][0]["asks"] = f"Is it true that {fact}?"
    bad["questions"][0]["established"].append({"class": "E3", "pointer": "a run", "says": fact})
    assert any("restates" in p for p in O.problems(bad))


# ── FU-3242: the packs ───────────────────────────────────────────────────────────────────────────────────────────
def test_g124_fu3242_the_solicitor_first_and_alone_before_launch_with_the_ip_pack(O, doc):
    ps = doc["packs"]
    assert ps[0]["role"] == "a solicitor" and ps[0]["before_launch"] is True
    assert [p["id"] for p in ps if p["before_launch"]] == ["pack-solicitor"]
    roles = [p["role"] for p in ps]
    assert roles.index("a roster scholar") < roles.index("the safeguarding lead") < roles.index("a QA signatory")
    for p in ps:
        assert p["heading"] == "DRAFT - not advice, not a professional's view" and p["fee"] == "to be quoted"
        assert p["state"] == "prepared" and p["questions"]
        md = (ROOT / O.PACKS_DIR / f"{p['id']}.md").read_text(encoding="utf-8")
        assert md.startswith("# DRAFT - not advice, not a professional's view")
    sol = ps[0]
    assert {"docs/IP_LICENCE_PACK.json", "docs/IP_LICENCE_PACK.md"} <= set(sol["includes"])
    assert any(q.startswith("Q-IP-") for q in sol["questions"])
    assert all(len(p["digest"]) == 64 for p in O.rendered()["packs"])      # each pack's own digest, for "sent"
    sch = next(p for p in ps if p["role"] == "a roster scholar")
    assert len([i for i in sch["includes"] if "/scholar/SR" in i]) == 24


def test_g124_fu3242_a_claim_a_name_or_a_host_in_a_draft_is_red(O, doc):
    for where, words in (("asks", "The platform is compliant."), ("not_asked", "it is exempt"),
                         ("asks", "a licence is not required"), ("not_asked", "it is certified"),
                         ("asks", "this was approved"), ("asks", "write to Ms Smith"),
                         ("asks", "write to someone at counsel.example.com"), ("not_asked", "a.person@firm.co.uk"),
                         ("asks", "Harper Solicitors Limited")):
        bad = copy.deepcopy(doc)
        bad["questions"][0][where] = words
        assert O.problems(bad), words
    ok = copy.deepcopy(doc)                                 # a quoted register clause is the register's, not a claim
    ok["questions"][0]["clause"] = "the current pack approved by a roster scholar"
    assert O.problems(ok) == []


def test_g124_fu3242_the_measure_is_counts_never_costs_and_a_pound_figure_is_red(O, doc):
    """Blind 4: a pound figure in a pack."""
    def walk(x, key=""):
        if isinstance(x, dict):
            for k, v in x.items():
                assert not any(w in k for w in ("cost", "fee", "price", "pound")), k
                walk(v, k)
        elif isinstance(x, list):
            for v in x:
                walk(v, key)
        else:
            assert isinstance(x, (int, str)) and not isinstance(x, bool) or x is None, (key, x)
    walk(doc["measure"])
    for p in doc["packs"]:
        walk(p["measure"])
    for words in ("about \u00a3400", "a fixed fee of 400 pounds", "1,200 GBP"):
        bad = copy.deepcopy(doc)
        bad["packs"][0]["requested_work"] = words
        assert any("pound" in p for p in O.problems(bad)), words


def test_g124_fu3242_the_render_is_current_and_the_generator_reaches_nothing_outside():
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "dossier.py"), "check"], capture_output=True,
                          text=True, timeout=240)
    assert done.returncode == 0, done.stdout[-600:] + done.stderr[-600:]
    for f in ("agentic_core/ivva/outside_review.py", "scripts/dossier.py"):
        tree = ast.parse((ROOT / f).read_text(encoding="utf-8"))
        mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
               {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        for m in mods:
            assert not m.split(".")[0] in ("socket", "http", "urllib", "requests", "httpx", "smtplib", "aiohttp"), m
            assert m not in ("agentic_core.owner_records", "agentic_core.plan_rows"), (f, m)


def test_g124_fu3242_a_pack_is_bound_to_an_exact_commit_by_its_files_digests(O):
    sys.path.insert(0, str(ROOT / "scripts"))
    import dossier
    b = dossier.bound("pack-solicitor", "a" * 40)
    assert b["commit"] == "a" * 40 and b["questions"] and b["rendered_current"] is True
    assert {c["file"] for c in b["cites"]} >= {"docs/IP_LICENCE_PACK.json", "docs/REGULATORY_APPLICABILITY.json"}
    assert all(len(c["sha256"] or "") == 64 for c in b["cites"])
    assert dossier.main(["pack", "pack-solicitor", "--commit", "0" * 40]) == 2    # not the checked-out commit


# ── FU-3243: the states, the Owner's acts only ───────────────────────────────────────────────────────────────────
def test_g124_fu3243_sent_is_refused_before_the_product_is_complete_and_to_ivva(O, doc, store):
    from agentic_core import owner_records as W
    from agentic_core.auth import entity_service as es
    #  CHANGED ON PURPOSE (W3549): every Phase 18 item is marked, so the plan is read with one mark taken off
    assert O.product_complete() == (True, [])
    text, n = re.subn(r"(?m)^( P18\.19 )✅ DONE W\d+ ", r"\1",
                      (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8"))
    not_yet = O.product_complete(text)
    assert n == 1 and not_yet == (False, ["P18.19"]) and O.product_complete("")[0] is False
    sol = json.loads((ROOT / O.RENDER).read_text(encoding="utf-8"))["packs"][0]
    sent = {"state": "sent", "pack": sol["id"], "pack_digest": sol["digest"]}
    with pytest.MonkeyPatch.context() as m:
        m.setattr(O, "product_complete", lambda *a: not_yet)
        with pytest.raises(W.Refused) as e:
            W.record("outside-review", "release", ATTEST, fields=dict(sent))
        assert "nothing leaves" in str(e.value) and "P18.19" in str(e.value)
    #  and with the product complete, IVVA is refused still
    with es.running_as(IVVA_ACCT):                          # ACCEPT 1: IVVA writing "sent" is refused
        with pytest.raises(W.Refused) as e:
            W.record("outside-review", "release", ATTEST, fields=dict(sent))
    assert e.value.args[0] == es.DECIDE_REFUSAL
    assert not store.exists()


def test_g124_fu3243_the_owners_states_and_the_summary_only(O, store, monkeypatch, tmp_path):
    """Blind 3: a professional's name stored."""
    from agentic_core import owner_records as W
    from agentic_core.auth import entity_service as es
    monkeypatch.setattr(O, "product_complete", lambda *a: (True, []))
    d = O.rendered()
    sol = d["packs"][0]
    with pytest.raises(W.Refused):                          # the pack as prepared now, or nothing
        W.record("outside-review", "release", ATTEST, fields={"state": "sent", "pack": sol["id"],
                                                               "pack_digest": "0" * 64})
    with pytest.raises(W.Refused):                          # answered before sent
        W.record("outside-review", "release", ATTEST, fields={"state": "answered", "pack": sol["id"],
                                                               "document_digest": "1" * 64})
    W.record("outside-review", "release", ATTEST, fields={"state": "sent", "pack": sol["id"],
                                                           "pack_digest": sol["digest"]})
    with pytest.raises(W.Refused):                          # once
        W.record("outside-review", "release", ATTEST, fields={"state": "sent", "pack": sol["id"],
                                                               "pack_digest": sol["digest"]})
    W.record("outside-review", "release", ATTEST, fields={"state": "answered", "pack": sol["id"],
                                                           "document_digest": "1" * 64})
    q = "Q-uk-dp-dpia"
    for fields in ({"state": "recorded", "request": q, "outcome": "resolved-by-professional",
                    "summary": "a short look found the draft DPIA sound", "professional": "Jane Smith"},
                   {"state": "recorded", "request": q, "outcome": "resolved-by-professional",
                    "summary": "Ms Smith found the draft DPIA sound"},
                   {"state": "recorded", "request": q, "outcome": "resolved-by-professional",
                    "summary": "the firm, Harper Solicitors Limited, found it sound"},
                   {"state": "recorded", "request": q, "outcome": "resolved-by-professional",
                    "summary": "write to them at someone@firm.co.uk"},
                   {"state": "recorded", "request": q, "outcome": "resolved-by-professional",
                    "summary": "they said: \"the processing described is within the lawful bases stated and the "
                               "assessment is proportionate\""},
                   {"state": "recorded", "request": q, "outcome": "applies", "summary": "my summary"}):
        with pytest.raises(W.Refused):
            W.record("outside-review", "release", ATTEST, fields=fields)
    with es.running_as(IVVA_ACCT):
        with pytest.raises(W.Refused):
            W.record("outside-review", "release", ATTEST, fields={"state": "recorded", "request": q,
                                                                   "outcome": "unresolved", "summary": "x"})
    rec = W.record("outside-review", "release", ATTEST, fields={
        "state": "recorded", "request": q, "outcome": "resolved-by-professional",
        "summary": "the professional read the DPIA draft and found no further assessment asked before launch"})
    kept = store.read_text(encoding="utf-8")
    assert "Smith" not in kept and "Harper" not in kept and "@" not in kept
    assert set(rec) == {"kind", "action", "state", "request", "outcome", "summary", "state_digest",
                        "attestations", "at", "by"}
    st = O.states()
    assert st["packs"][sol["id"]] == "answered" and st["questions"][q] == "recorded"
    assert all(v == "prepared" for k, v in st["packs"].items() if k != sol["id"])
    nxt = O.next_owner_path(q)
    assert "owner_record" in nxt["moves"] and "1" * 64 in nxt["moves"] and nxt["written_here"] == "nothing"
    #  the register is not touched: the row moves only by the existing owner path
    reg = json.loads((ROOT / "docs/REGULATORY_APPLICABILITY.json").read_text(encoding="utf-8"))
    assert next(r for r in reg["rows"] if r["id"] == "uk-dp-dpia")["status"] == "unresolved"
    #  a withdrawal by its fingerprint, and the store read back whole
    W.record("outside-review", "withdraw", fields={"state_digest": rec["state_digest"]})
    assert O.states()["questions"][q] == "answered"


def test_g124_fu3243_the_command_refuses_an_ai_session(O, store, monkeypatch, capsys):
    from agentic_core import owner_records as W
    monkeypatch.setenv("CLAUDECODE", "1")
    rc = W.main(["outside-review", "release", "--state", "sent", "--pack", "pack-solicitor", "--pack-digest",
                 "0" * 64, "--attest", f"the_owners_own_act=yes:{TODAY}"])
    assert rc == 2 and "Refused" in capsys.readouterr().out and not store.exists()


# ── FU-3244: there is no send ────────────────────────────────────────────────────────────────────────────────────
def test_g124_fu3244_nothing_is_sent_a_send_is_refused_and_a_pack_shown_sent_is_red(O, doc):
    """Blind 2: a pack sent."""
    with pytest.raises(PermissionError):
        O.send("pack-solicitor")
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "dossier.py"), "send", "pack-solicitor"],
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 2 and "sends nothing" in done.stderr
    for change in (lambda p: p.update(state="sent"), lambda p: p.update(sent_to="a solicitor"),
                   lambda p: p.update(sent_on=TODAY)):
        bad = copy.deepcopy(doc)
        change(bad["packs"][0])
        assert any("shown as sent" in p for p in O.problems(bad))


def test_g124_fu3244_the_preparer_seat_plays_one_registered_check():
    from agentic_core.ivva import checks as C
    c = C.CHECKS["outside_review"]
    assert c["seat"] == "ivva_outside_review_preparer" and c["class"] == "E1"
    assert c["script"] == ("scripts/dossier.py", ("check",))


def test_g124_review_a_bare_name_or_the_professionals_voice_is_never_kept_in_a_summary(O, store, monkeypatch):
    """G124 review: a summary naming the professional bare ("Jane Smith", "Smith & Partners", "J Smith") or copying
    their text in their own voice ("it is our view") was stored; the register's proper words still pass."""
    from agentic_core import owner_records as W
    monkeypatch.setattr(O, "product_complete", lambda *a: (True, []))
    sol = O.rendered()["packs"][0]
    W.record("outside-review", "release", ATTEST, fields={"state": "sent", "pack": sol["id"],
                                                           "pack_digest": sol["digest"]})
    W.record("outside-review", "release", ATTEST, fields={"state": "answered", "pack": sol["id"],
                                                           "document_digest": "2" * 64})
    q = "Q-uk-dp-dpia"
    for words in ("Jane Smith found the draft DPIA sound", "the solicitor, Jane Smith of Smith & Partners, agreed",
                  "advised by J Smith", "From: Jane Smith", "Jane advised it applies",
                  "It is our view that the obligation applies and registration is needed",
                  "we advise that no further assessment is asked"):
        with pytest.raises(W.Refused):
            W.record("outside-review", "release", ATTEST, fields={"state": "recorded", "request": q,
                                                                   "outcome": "resolved-by-professional",
                                                                   "summary": words})
    assert not store.exists() or "Smith" not in store.read_text(encoding="utf-8")
    W.record("outside-review", "release", ATTEST, fields={
        "state": "recorded", "request": q, "outcome": "resolved-by-professional",
        "summary": "Yes. The DPIA draft is sound and the ICO's guidance read in-house is enough before launch"})


def test_g124_review_the_solicitors_pack_states_fu3161s_two_licence_commits(O, doc):
    """G124 review, FU-3161 (G146): the product's history holds two commits that changed LICENSE. The IP and licence pack
    the solicitor's pack includes reports both, each with its date; a pack read at a commit whose history holds one of
    them says so as a known gap, naming both, and no other professional's pack carries it."""
    ip = json.loads((ROOT / "docs" / "IP_LICENCE_PACK.json").read_text(encoding="utf-8"))
    read = {c["commit"][:8]: c["date"] for c in ip["licence_boundary"]["changes"]}
    assert read == O.MAIN_LICENCE_CHANGES == {"30b00b38": "2026-11-28", "6c3080b0": "2026-11-28"}, read
    page = (ROOT / O.IP_MD).read_text(encoding="utf-8")
    assert all(c["commit"] in page for c in ip["licence_boundary"]["changes"])
    sol = next(p for p in doc["packs"] if p["id"] == "pack-solicitor")
    assert O.IP_MD in sol["includes"] and all(not p["known_gaps"] for p in doc["packs"])
    one = {"licence_boundary": {"changes": ip["licence_boundary"]["changes"][:1]}}
    gap = O.ip_gaps(one)
    assert len(gap) == 1 and all(f"{c} (dated {d})" in gap[0] for c, d in read.items()) and "holds 1 commit(s)" in gap[0]
