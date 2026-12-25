"""G122 (P18.15; G125 merged in) - IVVA'S HOLD-RELEASE PREPARATION: per-hold readiness packs, the scholar items as
review packs bound to a digest, the Board's and the Chief's report, and the release manifest DRAFT for an exact commit.

FU-3219 per hold: what its release asks, the evidence by class, the gaps and who acts (roles only); ready_for_owner never
while an item is open (ACCEPT 1). FU-3220 the generated packs assert no approval, compliance, sign-off or release (ACCEPT
2). FU-3221 the 24 scholar packs, each bound to its exact text's sha256, awaiting a roster scholar. FU-3222 the report
offers no act (ACCEPT 3). FU-3223 the manifest draft: nameable and refused holds with reasons, fields checked by the
Owner's writer's own check, nothing signed or recorded, no writer imported (ACCEPT 4); H25, H39, H40 and H69 never
nameable. FU-3225 the checks and registers. (FU-3224, the preview's readiness, is G136a's: test_g136a_wave4_close.py.)

Blinds (S/plan/G122.blinds.md): a pack claiming release; a manifest marking a hold released; a pack naming a person; H25
shown as releasable; an open item left out of ready_for_owner - each seen red.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
sys.path.insert(0, str(ROOT / "scripts"))

from test_mvp_spine import client  # noqa: E402,F401

COMMIT = "0123456789abcdef0123456789abcdef01234567"
NEVER = {"H25": "never in this phase", "H39": "never to the public", "H40": "never to the public",
         "H69": "restricted"}


@pytest.fixture
def R():
    from agentic_core.ivva import readiness
    return readiness


def _signed(R, keep_open=()):
    """The real tables with every list item signed off, but those whose `what` is in keep_open."""
    t = copy.deepcopy(R.read_tables())
    for i in t["scholar"] + t["other"]:
        i["status"] = "awaiting scholar" if i["what"] in keep_open and i in t["scholar"] else \
            ("open" if i["what"] in keep_open else "signed off")
    return t


def _gate_reads(monkeypatch, R, t):
    """The gate's own refusal, asked of the planted lists (holds.hold_release_refusals over them)."""
    from agentic_core import holds as H
    real = H.hold_release_refusals

    def over(ids):
        saved = (H.rows, H._items, H.matrix_rows)
        H.rows, H.matrix_rows = (lambda: t["table"]), (lambda: t["matrix"])
        H._items = lambda p: t["scholar"] if p == H.SCHOLAR_LIST else t["other"]
        try:
            return real(ids)
        finally:
            H.rows, H._items, H.matrix_rows = saved
    monkeypatch.setattr(H, "hold_release_refusals", over)
    return over


# ── FU-3219: per hold, readiness; never ready while an item is open (ACCEPT 1) ─────────────────────────────────
def test_g122_fu3219_every_hold_has_a_pack_with_evidence_gaps_and_roles_and_none_is_ready_now(R):
    from agentic_core import holds as H
    doc = R.build()
    assert [p["id"] for p in doc["holds"]] == list(H.rows()) and len(doc["holds"]) == 69
    for p in doc["holds"]:
        assert p["ready_for_owner"] is False, p["id"]          # every hold has an open item today
        assert p["evidence"][0]["class"] == "E0" and all(e["class"] in R.H_CLASSES for e in p["evidence"])
        assert p["gaps"] and all(set(g["who"]) <= set(R.ROLES) for g in p["gaps"])
        assert any(g["kind"] == "the Owner's dated release" for g in p["gaps"])
        #  G136a (FU-3246): requests carries the outside-review question ids that unblock the hold (held in
        #  test_g136a_wave4_close.py); the state is still held
        assert p["state"] == "held" and isinstance(p["requests"], list)
    assert doc["released"] == [] and doc["counts"]["ready_for_owner"] == 0
    assert R.release_claims(doc) == [] and R.person_problems(doc) == []
    shown = R.build(commit=COMMIT)                               # `show`: each piece of evidence at the exact commit
    assert all(e["commit"] == COMMIT for p in shown["holds"] for e in p["evidence"])


def test_g122_fu3219_an_open_item_means_never_ready_for_owner(R, monkeypatch):
    t = _signed(R)
    _gate_reads(monkeypatch, R, t)
    doc = R.build(tables=t)
    ready = {p["id"] for p in doc["holds"] if p["ready_for_owner"]}
    assert "H08" in ready and "H41" in ready                    # only the Owner's own records remain for them
    assert not ready & set(NEVER)                               # H25, H39, H40, H69: never
    #  H08's only item asks the Owner's sign-off alone: open, it still means never ready
    t2 = _signed(R, keep_open={"production listening"})
    _gate_reads(monkeypatch, R, t2)
    h08 = next(p for p in R.build(tables=t2)["holds"] if p["id"] == "H08")
    assert h08["ready_for_owner"] is False and h08["open_items"]["this hold"] == 1
    #  an item open on every hold: no hold is ready
    t3 = _signed(R, keep_open={"a critical advisory open on the npm package vitest"})
    _gate_reads(monkeypatch, R, t3)
    assert not any(p["ready_for_owner"] for p in R.build(tables=t3)["holds"])


def test_g122_fu3219_who_acts_is_a_role_never_a_person(R, monkeypatch):
    assert R.person_problems({"gaps": [{"who": ["the Owner", "a solicitor"]}]}) == []
    assert R.person_problems({"gaps": [{"who": ["Jane Example"]}]})
    assert R.person_problems({"x": "write to someone" + "@" + "example.org"})
    assert R.person_problems({"x": "at 10.1." + "2.3"})
    monkeypatch.setattr(R, "_professional", lambda row: "Jane Example")
    with pytest.raises(ValueError):
        R.build()                                               # a pack naming a person is never rendered


# ── FU-3220: the generated packs, current and asserting nothing (ACCEPT 2) ─────────────────────────────────────
def test_g122_fu3220_the_render_is_current_and_its_own_words_assert_no_release(R):
    import hold_readiness as S
    assert S.main(["check"]) == 0
    files = S.outputs(R.build(index=S._index()))
    for path in files:
        if path.suffix == ".md":
            assert R.own_words(path.read_text(encoding="utf-8")) == [], path.name
    for word in ("This hold is approved.", "It is compliant.", "H41 is safe to release.", "H41 is released.",
                 "Signed off by IVVA."):
        assert R.own_words(word), word
    assert R.own_words("> quoted: the pack approved by a roster scholar") == []


def test_g122_fu3220_a_pack_claiming_release_is_never_written(R, monkeypatch):
    import hold_readiness as S
    real = S.hold_md
    monkeypatch.setattr(S, "hold_md", lambda p: real(p) + "\nThis hold is released to the public on 2027-01-01.\n")
    with pytest.raises(ValueError):
        S.outputs(R.build())
    for bad in ({"released": ["H41"]}, {"holds": [{"id": "H41", "state": "released"}]},
                {"holds": [{"id": "H41", "approved": True}]}):
        assert R.release_claims(bad), bad


# ── FU-3221: the scholar items as review packs bound to a digest ───────────────────────────────────────────────
def test_g122_fu3221_the_24_scholar_packs_are_bound_to_their_exact_text(R):
    from agentic_core import holds as H
    items = H._items(H.SCHOLAR_LIST)
    doc = R.build()
    assert len(doc["scholar_packs"]) == len(items) == 24
    for s, i in zip(doc["scholar_packs"], items):
        assert json.loads(s["text"]) == {k: i.get(k) for k in R.SCHOLAR_KEYS}
        assert s["digest"] == hashlib.sha256(s["text"].encode("utf-8")).hexdigest()
        assert s["status"] == "awaiting scholar" and s["who"] == ["a roster scholar"]
        md = (ROOT / "docs" / "assurance" / "packs" / "scholar" / f"{s['id']}.md").read_text(encoding="utf-8")
        assert s["digest"] in md and "No AI" in md


# ── FU-3222: the Board's and the Chief's report offers no act (ACCEPT 3) ───────────────────────────────────────
def test_g122_fu3222_the_report_is_information_only_and_offers_no_act(client):
    r = client.get("/api/v1/ivva/readiness")
    assert r.status_code == 200, r.text[:300]
    rep = r.json()
    assert rep["information_only"] is True and rep["acts"] == [] and rep["released"] == []
    assert rep["addressed_to"] == ["the Owner", "the Board", "the Chief Verification Officer"]
    assert len(rep["holds"]) == 69 and not any(h["ready_for_owner"] for h in rep["holds"])
    blob = json.dumps(rep).lower()
    assert "href" not in blob and "/api/" not in blob.replace("/api/v1/ivva/readiness", "")
    assert client.post("/api/v1/ivva/readiness", json={}).status_code in (404, 405)


# ── FU-3223: the manifest draft for an exact commit (ACCEPT 4) ─────────────────────────────────────────────────
def test_g122_fu3223_the_draft_now_refuses_every_hold_with_reasons_and_releases_nothing(R):
    d = R.manifest_draft(COMMIT)
    assert d["draft"] is True and d["released"] == [] and d["signs"] == "nothing" and d["records"] == "nothing"
    assert d["nameable"] == [] and d["fields"] is None and len(d["refused"]) == 69
    assert all(x["why"] for x in d["refused"])
    for hid, phase in NEVER.items():
        assert next(x for x in d["refused"] if x["hold"] == hid)["why"][0].startswith(phase)
    assert "owner_records release-manifest release" in d["owner_command"] and COMMIT in d["owner_command"]
    with pytest.raises(ValueError):
        R.manifest_draft("HEAD")


def test_g122_fu3223_a_nameable_draft_validates_under_the_owners_writer_and_never_names_h25(R, monkeypatch, tmp_path):
    from agentic_core import holds as H
    t = _signed(R)
    _gate_reads(monkeypatch, R, t)
    d = R.manifest_draft(COMMIT, tables=t)
    names = [x["hold"] for x in d["nameable"]]
    assert names and not set(names) & set(NEVER), names          # H25 never shown as releasable
    assert d["released"] == [] and R.release_claims(d) == []
    assert d["fields_valid"] is True and H.manifest_fields(d["fields"]) == d["fields"]
    from agentic_core import owner_records
    monkeypatch.setattr(H, "manifest_path", lambda: tmp_path / "m.json")
    monkeypatch.setattr(H, "document_path", lambda: tmp_path / "d.json")
    subject = owner_records._manifest_subject("release", copy.deepcopy(d["fields"]))
    assert subject["manifest_hash"] == H.manifest_hash(d["fields"])
    for hid in NEVER:
        assert R.release_claims({"nameable": [{"hold": hid, "waits_for": ["the Owner's dated release"]}]})


def test_g122_review1_a_hold_with_no_census_facts_is_never_nameable_in_the_draft(R, monkeypatch):
    """G122 review 1: every item signed off, the gate no longer reads a hold's census, so a hold without census facts
    passed the gate and the draft named it with data_classes short of what it touches. The draft refuses it."""
    t = _signed(R)
    _gate_reads(monkeypatch, R, t)
    bare = next(x["hold"] for x in R.manifest_draft(COMMIT, tables=t)["nameable"])
    t["table"][bare].pop("census", None)
    d = R.manifest_draft(COMMIT, tables=t)
    assert bare not in [x["hold"] for x in d["nameable"]], bare
    assert R.CENSUS_MISSING in next(x for x in d["refused"] if x["hold"] == bare)["why"]
    assert bare not in (d["fields"] or {}).get("holds", []) and d["released"] == []


def test_g122_fu3223_the_preparation_imports_no_writer_and_the_gate_is_unchanged():
    for rel in ("agentic_core/ivva/readiness.py", "scripts/hold_readiness.py"):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | \
               {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
               {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        assert not {m for m in mods if any(w in m for w in ("owner_records", "owner_signing", "followups",
                                                             "review_accounts"))}, (rel, mods)
    from agentic_core import holds as H
    assert all(H.released(h) is False for h in H.rows())
    assert H.release_gate()["refused"] is True
    assert H.configuration_fingerprint() == H.configuration_fingerprint(None)


# ── FU-3225: the checks and the registers ──────────────────────────────────────────────────────────────────────
def test_g122_fu3225_the_release_readiness_seat_plays_two_registered_checks():
    from agentic_core.ivva import checks as C
    for cid, arg in (("hold_readiness", "check"), ("holds_below_e1", "below-e1")):
        assert C.registered(cid) and C.CHECKS[cid]["seat"] == "ivva_release_readiness"
        assert C.CHECKS[cid]["class"] == "E1" and C.CHECKS[cid]["script"] == ("scripts/hold_readiness.py", (arg,))
    import hold_readiness as S
    assert S.main(["below-e1"]) == 1                            # every hold is below E2 today: one finding
    prot = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    globs = {p["glob"] for p in prot["paths"]}
    assert {"scripts/hold_readiness.py", "docs/HOLD_READINESS.json"} <= globs


# ── G122 review 2 ──────────────────────────────────────────────────────────────────────────────────────────────
def test_g122_review2_every_pack_quotes_its_holds_condition_whole_and_classes_are_the_index_words(R):
    """Each pack quotes the register's exact condition wherever it quotes it (H53's gap subject was cut at 400
    characters), and the evidence classes are IVVA's evidence words, the evidence index's own, not a retyped list."""
    import evidence_index as ei
    import hold_readiness as S
    from agentic_core import holds as H
    from agentic_core.ivva import evidence as E
    table = H.rows()
    for p in R.build()["holds"]:
        cond = table[p["id"]].get("opens_to_the_public_when")
        own = next(g for g in p["gaps"] if g["kind"] == "the hold's own condition")
        assert p["condition"] == cond and own["for"] == cond, p["id"]
        md = (ROOT / "docs" / "assurance" / "packs" / f"{p['id']}.md").read_text(encoding="utf-8")
        assert md.count(S._q(cond)) >= 2, p["id"]
    assert R.H_CLASSES is E.CLASSES and set(R.H_CLASSES) == set(ei.CLASSES)


def test_g122_review2_the_draft_is_only_for_the_exact_clean_commit(monkeypatch, capsys):
    """`draft` names the commit the tree is at, clean: another commit, or a changed tracked file, is refused."""
    import hold_readiness as S
    head = "ab" * 20
    monkeypatch.setattr(S, "_commit", lambda: (head, ""))
    assert S.main(["draft", "--commit", "cd" * 20]) == 2
    monkeypatch.setattr(S, "_commit", lambda: (head, " M agentic_core/holds.py"))
    assert S.main(["draft", "--commit", head]) == 2
    assert "REFUSED" in capsys.readouterr().err
    monkeypatch.setattr(S, "_commit", lambda: (head, ""))
    assert S.main(["draft", "--commit", head.upper()]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["commit"] == head and head in d["owner_command"] and d["released"] == []
