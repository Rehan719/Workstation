"""G136a (wave 4 closing round) - THE RELEASE GATE, THE REGULATORY CENSUS AND THE HOLDS: what could still be closed.

FU-3109 every hold the touch census puts on uk-osa-user-to-user names the row in its own condition, and the lists' and
the navigation registry's quotes move with it. FU-3110 / FU-3111 the list's supply-chain items carry the dependency
audit's words (one source, scripts/touch_census.py). FU-3132 a non-UK row's jurisdiction exit and FU-3133 the activation
items' configuration exit: each opens ONLY on the exact evidence of the Owner's current signed manifest for this build,
and the gate is otherwise the same for all 69 holds and for the core. FU-3224 the preview shows each hold's readiness,
read-only. FU-3246 each readiness pack names its outside-review question ids, with no cycle between the renders.
FU-3248 the Owner's summary refuses a person's name typed in lower case; ordinary prose passes. FU-3160 (narrowed) an
asset's free text refuses a name after a title or a person-cue, never a make or model.

Blinds (S/plan/G136a.blinds.md): each guard below was seen red with its defect put back by hand.
"""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NN = {"names_no_person": True}     # G146: the person entering a text states that it names no person
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
sys.path.insert(0, str(ROOT / "scripts"))

from test_mvp_spine import client  # noqa: E402,F401

OSA = "uk-osa-user-to-user"
#  CHANGED ON PURPOSE (G178, FU-3485): the EU data protection and online platforms row is a third
EU_ROWS = ("eu-ai-act", "eu-cyber-resilience", "eu-dp-and-online-platforms")


@pytest.fixture
def H():
    from agentic_core import holds
    return holds


def _manifest(H, monkeypatch, *, jurisdictions=("UK",), configurations=None, readable=True, this_build=True,
              audience="public", current=True):
    cur = {"manifest_hash": "0" * 64, "at": "2026-12-25T00:00:00Z", "commit": "a" * 40,
           "configurations": list(configurations if configurations is not None else [H.configuration_fingerprint()]),
           "holds": ["core"], "audience": audience, "jurisdictions": list(jurisdictions), "integrations": [],
           "data_classes": [], "documents": []}
    st = {"readable": readable, "current": cur if current else None, "this_build": this_build, "allows": [],
          "named": [], "suspended": {}, "data_refusals": []}       # G182: a short data list opens no exit (test_g182_)
    monkeypatch.setattr(H, "manifest_state", lambda: st)
    return cur


def _eu_lines(H) -> set:
    m = H.matrix_rows()
    items = {m[r]["release_item"] for r in EU_ROWS}
    return {f"an item that names no hold is not signed off: {w}" for w in items}


def _act_lines(H) -> set:
    return {f"an item that names no hold is not signed off: {w}" for w in H.ACTIVATION_ITEMS}


# ── FU-3109 ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g136a_fu3109_every_hold_on_the_online_safety_row_names_it_in_its_condition(H):
    row = H.matrix_rows()[OSA]
    assert len(row["holds"]) >= 26
    table = H.rows()
    bare = [h for h in row["holds"] if OSA not in table[h]["opens_to_the_public_when"]]
    assert bare == [], f"holds the census puts on {OSA} whose condition does not name it: {bare}"
    items = {i["what"]: i for i in H._items(H.RELEASE_LIST) + H._items(H.SCHOLAR_LIST)}
    for h in row["holds"]:
        i = items.get(table[h]["what"])
        if i is None:
            continue
        said = i.get("condition") if "condition" in i else i.get("review")
        assert said is None or OSA in said, (h, "its list item still quotes the old condition")
    nav = (ROOT / "apps/workstation-superapp/src/lib/navRegistry.ts").read_text(encoding="utf-8")
    for h in ("H44", "H45"):
        assert f'opensWhen: "{table[h]["opens_to_the_public_when"]}"' in nav, (h, "the navigation registry's quote")


# ── FU-3110 / FU-3111 ───────────────────────────────────────────────────────────────────────────────────────────
def test_g136a_fu3110_fu3111_the_release_list_reads_the_dependency_audit():
    import touch_census as TC
    bpr = json.loads((ROOT / "docs/BEFORE_PUBLIC_RELEASE.json").read_text(encoding="utf-8"))
    audit = {e["package"]: e for e in json.loads((ROOT / "docs/DEPENDENCY_AUDIT.json").read_text(
        encoding="utf-8"))["entries"]}
    for pkg in ("tinypool", "vitest"):
        it = next(i for i in bpr["items"] if i["what"] == f"a critical advisory open on the npm package {pkg}")
        want = TC.audit_words(audit[pkg])
        assert {k: it.get(k) for k in TC.AUDIT_WORDS} == want, pkg
        assert it["audit_status"] == "fixed" and "vitest@5" not in it["fix"] and it["status"] == "open", pkg
    assert TC.findings(bpr) == []
    stale = json.loads(json.dumps(bpr))
    next(i for i in stale["items"] if i["what"].endswith("package vitest"))["fix"] = "only through vitest@5.1.2"
    assert [f["what"] for f in TC.findings(stale)] == ["a critical advisory open on the npm package vitest"]


# ── FU-3132 / FU-3133: the exits open only on the exact manifest evidence ───────────────────────────────────────
def test_g136a_fu3132_a_uk_only_manifest_answers_the_eu_rows_and_nothing_else(H, monkeypatch):
    monkeypatch.delenv(H.EXTERNAL_AI, raising=False)
    holds = sorted(H.rows())
    before = {h: H.hold_release_refusals([h]) for h in holds}
    core_before = H.core_release_refusals()
    assert all(_eu_lines(H) <= set(v) for v in before.values())
    #  the Owner's current signed manifest for this build, UK only, its one configuration NOT the running one (so
    #  only the jurisdiction exit can open)
    _manifest(H, monkeypatch, jurisdictions=("UK", "England and Wales"), configurations=["cfg-" + "1" * 64])
    for h in holds:
        after = H.hold_release_refusals([h])
        assert set(before[h]) - set(after) == _eu_lines(H) and set(after) <= set(before[h]), h
    gone = set(core_before) - set(H.core_release_refusals())
    assert gone and all(g.split(":")[0] in EU_ROWS for g in gone), gone
    assert not any(g.startswith("uk-") for g in gone)


@pytest.mark.parametrize("kw", [dict(jurisdictions=("UK", "EU")), dict(jurisdictions=("UK", "France")),
                                dict(jurisdictions=("worldwide",)), dict(jurisdictions=()),
                                dict(readable=False), dict(this_build=False), dict(current=False),
                                dict(audience="reviewers")])
def test_g136a_fu3132_fu3133_no_exit_without_the_exact_evidence(H, monkeypatch, kw):
    monkeypatch.delenv(H.EXTERNAL_AI, raising=False)
    base = {h: H.hold_release_refusals([h]) for h in ("H44", "H01", "H25")}
    core = H.core_release_refusals()
    _manifest(H, monkeypatch, **kw)
    exp_act = not set(kw) - {"jurisdictions"}          # a whole manifest for this build still answers activation
    for h, v in base.items():
        got = set(H.hold_release_refusals([h]))
        assert _eu_lines(H) <= got, (kw, h, "an EU row stopped refusing")
        assert set(v) - got == (_act_lines(H) if exp_act else set()), (kw, h)
    assert set(core) - set(H.core_release_refusals()) == set(), kw


def test_g136a_fu3133_the_activation_items_stop_gating_only_with_external_ai_off_in_the_image(H, monkeypatch):
    monkeypatch.delenv(H.EXTERNAL_AI, raising=False)
    before = H.hold_release_refusals(["H44"])
    assert _act_lines(H) <= set(before)
    _manifest(H, monkeypatch, jurisdictions=("EU",))           # the configuration exit only
    after = H.hold_release_refusals(["H44"])
    assert set(before) - set(after) == _act_lines(H)
    assert H.gate_exits()["activation"] is True and H.gate_exits()["rows"] == []
    #  a manifest naming another configuration beside the running one covers one the image cannot vouch for
    _manifest(H, monkeypatch, jurisdictions=("EU",), configurations=[H.configuration_fingerprint(), "cfg-" + "2" * 64])
    assert _act_lines(H) <= set(H.hold_release_refusals(["H44"]))
    #  external AI on in the image: refused, though the manifest names the running configuration exactly
    monkeypatch.setenv(H.EXTERNAL_AI, "true")
    _manifest(H, monkeypatch, jurisdictions=("EU",))
    assert _act_lines(H) <= set(H.hold_release_refusals(["H44"]))
    for on in ("1", "yes", "on", " TRUE "):
        monkeypatch.setenv(H.EXTERNAL_AI, on)
        assert H.external_ai_off() is False, on


def test_g136a_fu3132_never_a_uk_row_or_the_childrens_code(H):
    m = {"uk-childrens-code": {"jurisdiction": "EU", "release_item": "x"},
         "uk-dp-fee": {"jurisdiction": "UK", "release_item": "y"},
         "eu-ai-act": {"jurisdiction": "EU", "release_item": "z"},
         "zz-other": {"jurisdiction": "UK", "release_item": "w"}}
    assert H.jurisdiction_exits(m, {"jurisdictions": ["UK"]}) == {"eu-ai-act"}
    assert H.jurisdiction_exits(m, {"jurisdictions": ["uk", "Scotland"]}) == {"eu-ai-act"}
    assert H.jurisdiction_exits(m, {"jurisdictions": ["UK", "Ireland"]}) == set()
    assert H.jurisdiction_exits(m, None) == set()


# ── FU-3224 ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g136a_fu3224_the_preview_shows_each_holds_readiness_and_changes_no_answer(H, monkeypatch, tmp_path):
    ready = {p["id"]: p for p in json.loads((ROOT / "docs/HOLD_READINESS.json").read_text(encoding="utf-8"))["holds"]}
    released = {h: H.released(h) for h in H.rows()}
    view = H.preview_view()
    assert len(view["rows"]) == 69
    for r in view["rows"]:
        p = ready[r["id"]]
        assert r["ready_for_owner"] is p["ready_for_owner"], r["id"]
        assert r["who_acts"] and set(r["who_acts"]) == {w for g in p["gaps"] if g["blocks"] for w in g["who"]}
        assert "the Owner" in r["who_acts"]
    assert {h: H.released(h) for h in H.rows()} == released
    bad = tmp_path / "r.json"
    bad.write_text("{", encoding="utf-8")
    monkeypatch.setattr(H, "READINESS", bad)
    v2 = H.preview_view()
    assert all(r["readiness"] == "not read" and r["ready_for_owner"] is None for r in v2["rows"])
    assert v2["readiness_said"] == H.READINESS_UNREAD
    assert [{k: v for k, v in r.items() if k not in ("ready_for_owner", "who_acts", "readiness")} for r in v2["rows"]] \
        == [{k: v for k, v in r.items() if k not in ("ready_for_owner", "who_acts", "readiness")} for r in view["rows"]]


# ── FU-3246 ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g136a_fu3246_each_pack_names_the_questions_that_unblock_it_with_no_cycle(monkeypatch):
    from agentic_core.ivva import outside_review as OR
    from agentic_core.ivva import readiness as RD
    rq = json.loads((ROOT / "docs/assurance/REVIEW_REQUESTS.json").read_text(encoding="utf-8"))
    rd = json.loads((ROOT / "docs/HOLD_READINESS.json").read_text(encoding="utf-8"))
    every = [p["id"] for p in rd["holds"]]
    want = {}
    for q in rq["questions"]:
        hs = q["unblocks"]["holds"]
        for h in (every if hs == "every" else hs):
            want.setdefault(h, set()).add(q["id"])
    for p in rd["holds"]:
        assert set(p["requests"]) == want.get(p["id"], set()), p["id"]
        md = (ROOT / f"docs/assurance/packs/{p['id']}.md").read_text(encoding="utf-8")
        assert all(f"- {q}" in md for q in p["requests"]), p["id"]
    assert "Q-uk-osa-user-to-user" in next(p for p in rd["holds"] if p["id"] == "H44")["requests"]

    def no(*a, **k):
        raise AssertionError("the readiness render read a rendered outside-review file")
    monkeypatch.setattr(OR, "rendered", no)
    monkeypatch.setattr(OR, "read_inputs", no)
    monkeypatch.setattr(OR, "_read", no)
    doc = RD.build()
    assert [p["requests"] for p in doc["holds"]] == [p["requests"] for p in rd["holds"]]


# ── FU-3248 / FU-3160 ───────────────────────────────────────────────────────────────────────────────────────────
LOWER_NAMES = ("jane smith says the row applies", "jane smith.", "- jane smith, agreed", "spoke to jane smith: fine",
               "according to jane smith the row applies", "jane's view: it applies", "answered by jane smith",
               "jane says it applies")
PROSE = ("the solicitor says the row applies and a risk assessment is needed before launch",
         "the answer was clear: no licence is needed for this activity, though they advised caution",
         "fine as drafted, nothing further needed", "agreed with the reading; a minor wording tweak suggested",
         "the regulator would expect a written policy kept up to date yearly", "yes, with caution",
         "it applies; the solicitor's view is that a DPIA is needed", "approved subject to minor edits",
         "the professional confirms it applies", "applies from launch, reviewed yearly", "it applies; caution advised.")


def test_g136a_fu3248_a_lower_case_name_in_the_owners_summary_is_refused_prose_passes():
    from agentic_core.ivva import outside_review as O
    doc = O.build()
    for t in LOWER_NAMES:
        assert any("a person's or a firm's name is never kept" in w for w in O.summary_problems(t, doc)), t
    for t in PROSE:
        assert O.summary_problems(t, doc) == [], (t, O.summary_problems(t, doc))


def test_g136a_review2_fu3248_a_lower_case_name_after_the_cues_the_screen_names_is_refused():
    #  review 2: rule (3) named "per", "from" and "asked" as cues but did not read them, and a summary's usual "said",
    #  "told", "checked with" and "a call with" let a lower-case name through; a professional's kind still passes
    from agentic_core.ivva import outside_review as O
    doc = O.build()
    for t in ("i checked with jane smith and it applies", "the row applies per jane smith", "asked jane smith; applies",
              "call with jane smith on monday: applies", "a dpia is needed, said jane smith",
              "advice from jane smith: applies", "told jane smith it applies"):
        assert any("a person's or a firm's name is never kept" in w for w in O.summary_problems(t, doc)), t
    for t in ("applies from launch, reviewed yearly", "the answer from the solicitor was clear",
              "checked with the regulator's guidance: applies", "per the guidance, applies",
              "discussed with counsel, it applies", "the solicitor said it applies", "asked the solicitor; applies",
              "agreed with the reading", "consulted the solicitor; it applies", "checked with a solicitor, fine"):
        assert O.summary_problems(t, doc) == [], (t, O.summary_problems(t, doc))


def test_g136a_fu3248_the_record_is_refused_before_anything_is_written(monkeypatch, tmp_path):
    from agentic_core import owner_records as W
    from agentic_core.ivva import outside_review as O
    import time
    p = tmp_path / "s.json"
    monkeypatch.setattr(O, "store_path", lambda: p)
    monkeypatch.setattr(O, "product_complete", lambda *a: (True, []))
    att = {k: {"answer": "yes", "on": time.strftime("%Y-%m-%d", time.gmtime())}
           for k in ("the_owners_own_act", "no_word_names_a_person")}
    sol = O.rendered()["packs"][0]
    W.record("outside-review", "release", att, fields={"state": "sent", "pack": sol["id"], "pack_digest": sol["digest"]})
    W.record("outside-review", "release", att, fields={"state": "answered", "pack": sol["id"],
                                                        "document_digest": "2" * 64})
    before = p.read_text(encoding="utf-8")
    with pytest.raises(W.Refused):
        W.record("outside-review", "release", att, fields={"state": "recorded", "request": "Q-uk-dp-dpia",
                                                            "outcome": "resolved-by-professional",
                                                            "summary": "jane smith says it applies"})
    assert p.read_text(encoding="utf-8") == before


def test_g136a_fu3160_an_assets_text_refuses_a_titled_or_cued_name_never_a_make(client, monkeypatch, tmp_path):
    from test_g132_people_assets import _done, _world
    W = _world(client, monkeypatch, tmp_path, "g136a")
    A = f"/api/v1/assets/entities/{W['ea']}"
    try:
        for ok in ("Bosch Serie 4 washing machine", "a Ford Transit van", "Miele dishwasher, serviced by Miele Services",
                   "serviced by a named person"):            # G146: an unlisted make is stated (test_g146_fu3160_)
            r = client.post(A, headers=W["H"]["ann"], json={**NN, "what": ok, "kind": "computers", "held": "owned"})
            assert r.status_code == 200, (ok, r.text[:200])
        aid = r.json()["asset_id"]
        before = W["store"].read_text(encoding="utf-8")
        for text in ("serviced by Jo Bloggs", "the laptop Mr Bloggs uses", "spoke to Jo Bloggs about it"):
            r = client.post(A, headers=W["H"]["ann"], json={**NN, "what": text, "kind": "computers", "held": "owned"})
            assert r.status_code == 422 and "person's name" in r.text and "Bloggs" not in r.text, (text, r.text[:200])
            r = client.post(f"{A}/{aid}/records", headers=W["H"]["ann"],
                            json={"kind": "maintenance", "on": "2026-12-01", **NN, "note": text})
            assert r.status_code == 422, (text, r.text[:200])
        assert W["store"].read_text(encoding="utf-8") == before
    finally:
        _done(W)


# ── FU-3135: the Owner's own accounts by the Owner's dated record ──────────────────────────────────────────────
def test_g136a_fu3135_the_owners_record_names_the_owners_accounts_and_another_name_is_refused(client, monkeypatch,
                                                                                               tmp_path):
    import time
    from agentic_core import holds as H
    from agentic_core import owner_records as W
    from agentic_core.auth import owner_accounts as OA
    from test_g123_gate_matrix import PW, _accounts
    store = tmp_path / "own.json"
    monkeypatch.setattr(OA, "store_path", lambda: store)
    ac, adm = _accounts(client, monkeypatch, tmp_path)
    att = {"each_account_is_the_owners_own": {"answer": "yes", "on": time.strftime("%Y-%m-%d", time.gmtime())}}
    #  no record and no configured name: the Owner's second account is refused like anyone's
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g136a-own", "password": PW})
    assert r.status_code == 403, r.status_code
    rec = W.record("owner-own-accounts", "release", att,
                   fields={"accounts": [{"username": "g136a-own", "user_id": ""},
                                        {"username": "g136a-adm", "user_id": "g136a-adm-id-0001"}]})
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g136a-own", "password": PW})
    assert r.status_code == 200, r.text[:200]
    for other in ("g136a-other", "G136a-own", "g136a-own ", "g136a-adm"):
        r = client.post("/api/v1/auth/register", headers=adm, json={"username": other, "password": PW})
        assert r.status_code in (403, 422), (other, r.status_code)
        assert other not in ac._load_users()
    #  an existing account is the Owner's only by its account id
    made = ac._load_users()["g136a-own"]["user_id"]
    assert ac.is_owners_own_name("g136a-own", user_id=made) is False      # recorded with no id: a name is not enough
    assert ac.is_owners_own_name("g136a-adm", user_id="g136a-adm-id-0001") is True
    assert ac.is_owners_own_name("g136a-adm", user_id="another-id-00001") is False
    #  withdrawn: no account is the Owner's by it again
    W.record("owner-own-accounts", "withdraw", fields={OA.FINGERPRINT: rec[OA.FINGERPRINT]})
    assert ac.is_owners_own_name("g136a-adm", user_id="g136a-adm-id-0001") is False
    #  a record written by hand that is not whole names no account (fail closed)
    rows = json.loads(store.read_text(encoding="utf-8"))
    rows.append({**rows[0], "accounts": [{"username": "g136a-x", "user_id": ""}]})
    store.write_text(json.dumps(rows), encoding="utf-8")
    assert OA.is_owners_own("g136a-x") is False
    with pytest.raises(W.Refused):
        W.record("owner-own-accounts", "release", att, fields={"accounts": [{"username": "a b", "user_id": ""}]})


@pytest.mark.parametrize("words", ["UK and EU", "EU, UK", "EU/UK", "EU + United Kingdom", "the EU and Great Britain",
                                   "EU; England and Wales", "uk & eu", ["EU", "UK"], "EU and Northern Ireland"])
def test_g136a_landing_a_row_whose_jurisdiction_mixes_the_uk_with_another_place_never_exits(H, words):
    """Batch H landing (security review): the jurisdiction exit FAILS CLOSED for a row whose jurisdiction names the UK
    as well as another place - a mixed UK+EU row is never answered by a manifest naming no EU audience. A plain EU row
    still is."""
    m = {"eu-mixed": {"jurisdiction": words, "release_item": "m"},
         "eu-ai-act": {"jurisdiction": "EU", "release_item": "z"}}
    assert H.jurisdiction_exits(m, {"jurisdictions": ["UK"]}) == {"eu-ai-act"}
    assert "m" not in H.exited_items(m, {"jurisdictions": ["UK"]})
