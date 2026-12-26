"""G101 (round W3426): the Owner's decisions of 23 Dec 2026 ("all as recommended", decision sheet A1-A30) applied.

One guard is a build: A11 (FU-2893), the counts are a dated weekly snapshot (agentic_core/religious_domain/counts.py
rule 7). The others hold the register to the ruling: each row closed, dropped or moved as its A item says, each note
quoting the ruling; P10.8 counted done as a shut gate (A1); the seven switched-off regulatory rows carry the Owner's
record and stay unresolved (A17); the duas' fetch is the Owner's act at the first deploy, nothing fetched and nothing
shown to the public (A18). Made-up accounts and stores in each test's own folder; sign-in on in this process only
(monkeypatch). Nothing connects outward, no switch is set outside monkeypatch, nothing is approved or released.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g48_administration import _counts_world  # noqa: E402

RULING = "the Owner's ruling of 23 Dec 2026: all as recommended (decision sheet {a})"


def _src(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _flat(text):
    """The words of a wrapped document, on one line."""
    return " ".join(text.split())


def _rows():
    return {r["id"]: r for r in json.loads(_src("docs/FOLLOWUPS.json"))["items"]}


DATED = ("on", "added_on", "attached_on", "done_on")


def _backdate(day="2026-12-15"):
    """The world _counts_world made is dated today (the real day): move every dated entry of the counts', circles' and
    institutions' stores to a day before the weeks these guards set, so they are settled joinings (rule 7)."""
    from agentic_core.religious_domain import circle as ci, counts as cn, institutions as ins

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in DATED and isinstance(v, str) and v:
                    x[k] = day
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        return True
    for store in (cn, ci, ins):
        store._change(walk)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  A11 (FU-2893) - THE COUNTS ARE A DATED WEEKLY SNAPSHOT
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g101_counts_are_a_dated_weekly_snapshot_so_one_person_joining_is_not_revealed_by_reading_on_two_days(
        client, monkeypatch, tmp_path):
    """A11. W1 a circle of nine counted learners reads "at least 5", with the snapshot's date; W2 one more learner
    gives permission (ten: "at least 10" if computed again) and the teacher, the institution's administrator and the
    administrator reading again that week see exactly what they saw, with the same date: one person's joining is not
    revealed; W3 the next week the snapshot is taken again and shows the joining, dated that day; W4 a withdrawal
    clears the week's snapshots, so the person is in no count from that moment; W5 who may read a group is checked
    at every reading (another's circle still 404 while its snapshot is kept); W6 the snapshot holds no name and no
    account id."""
    cn, cid, (E, X, L, K, V), users, H = _counts_world(client, monkeypatch, tmp_path, n_learners=10)
    week = {"now": "2026-12-21"}
    monkeypatch.setattr(cn, "_week", lambda: week["now"])
    monkeypatch.setattr(cn, "_today", lambda: week.get("day", week["now"]))
    _backdate()
    for w in L[6:9]:
        cn._change(lambda d, w=w: d["given"].append({"account": w, "account_id": f"id-{w}", "on": "2026-12-15"}))
    url = f"/api/qep/analytics/circle/{cid}"

    #  W1
    j1 = client.get(url, headers=H[E]).json()
    assert j1["people_counted"] == {"shown": True, "count": 5, "said": "at least 5"}, j1
    assert j1["as_of"] == "2026-12-21" and "2026-12-21" in j1["basis"] and "weekly snapshot" in j1["snapshot"], j1
    p1 = client.get("/api/v1/qep/admin/counts", headers=H["admin"]).json()["counts"]
    assert p1["as_of"] == "2026-12-21" and "2026-12-21" in p1["basis"], p1

    #  W2 - one person joins, read on another day of the same week
    week["day"] = "2026-12-24"
    cn.give_permission(users[L[9]])
    assert len(cn.countable()) == 10, "W2: the joining did not happen"
    j2 = client.get(url, headers=H[E]).json()
    assert j2 == j1, ("W2: reading on two days of one week revealed one person joining", j1, j2)
    assert client.get("/api/v1/qep/admin/counts", headers=H["admin"]).json()["counts"] == p1, "W2: the platform's"

    #  W3 - the next week
    week.update(now="2026-12-28", day="2026-12-29")
    j3 = client.get(url, headers=H[E]).json()
    assert j3["people_counted"] == {"shown": True, "count": 10, "said": "at least 10"}, j3
    assert j3["as_of"] == "2026-12-29", j3
    kept = json.loads(cn._path().read_text(encoding="utf-8"))["snapshots"]
    assert {s["week"] for s in kept} == {"2026-12-28"}, ("W3: an older week's snapshot kept", kept)

    #  W4 - a withdrawal is in no count from that moment
    cn.withdraw_permission(users[L[9]])
    assert json.loads(cn._path().read_text(encoding="utf-8"))["snapshots"] == [], "W4: the week's snapshot outlived it"
    j4 = client.get(url, headers=H[E]).json()
    assert j4["people_counted"]["count"] == 5, ("W4: a withdrawn learner still counted", j4)

    #  W5
    assert client.get(url, headers=H[X]).status_code == 404, "W5: a snapshot answered someone not its teacher"

    #  W6
    text = cn._path().read_text(encoding="utf-8")
    snaps = json.dumps(json.loads(text)["snapshots"])
    for who in L + [E, X, K, V]:
        assert who not in snaps and f"id-{who}" not in snaps, ("W6: a snapshot names someone", who)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  THE REGISTER, HELD TO THE RULING
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
CLOSED = {"FU-2910": "A6", "FU-2661": "A7", "FU-2662": "A7", "FU-2663": "A7", "FU-2664": "A7", "FU-2665": "A7",
          "FU-2660": "A8", "FU-2764": "A9", "FU-2891": "A10", "FU-2893": "A11", "FU-2861": "A12", "FU-2863": "A13",
          "FU-2738": "A15", "FU-2752": "A17", "FU-2884": "A18", "FU-2959": "A20", "FU-2958": "A21"}
AFTER_LAUNCH = {"FU-2520": "A1", "FU-2751": "A16", "FU-2892": "A22", "FU-2913": "A27", "FU-2916": "A28",
                "FU-2522": "A29", "FU-2217": "A30"}
NOTED = {"FU-2737": "A14", "FU-2992": "A18", "FU-2868": "A5", "FU-2949": "A25", "FU-2845": "A26", "FU-2962": "A26",
         "FU-2977": "A2", "FU-2763": "A3", "FU-2978": "A3", "FU-2979": "A3", "FU-1817": "A17"}


CI_RUNS = ("FU-2845", "FU-2962", "FU-2977", "FU-2763", "FU-2978", "FU-2979")


def test_g101_each_row_is_closed_dropped_or_moved_as_its_decision_says_quoting_the_ruling():
    """R1 the closed rows are done by W3426, each close note quoting the ruling with its A item; R2 FU-2960 dropped
    (A19); R3 the rows moved to after launch stay open and gated (the register's mark for a deferred row) with the
    ruling and "after launch" in their note; R4 the rows noted (moved to G100, G102 or a sitting, closing when G93
    lands) stay open with the ruling in their note; R5 no closed row is still asked of the Owner in the delivery
    prompt's list; R6 A1: P10.8 is marked done, its completion record citing the ruling, and FU-2520 stays open."""
    rows = _rows()
    for fid, a in CLOSED.items():
        r = rows[fid]
        assert (r["status"], r["closed_by"]) == ("done", "W3426"), (fid, r["status"], r.get("closed_by"))
        assert RULING.format(a=a) in r.get("close_note", ""), (fid, "R1: the ruling is not quoted")
    assert rows["FU-2960"]["status"] == "dropped" and RULING.format(a="A19") in rows["FU-2960"]["note"], "R2"
    for fid, a in AFTER_LAUNCH.items():
        r = rows[fid]
        assert r["status"] == "open" and r["slot"] == "OWNER" and r.get("owner_gated") is True, (fid, "R3")
        assert RULING.format(a=a) in r["note"] and "after launch" in r["note"], (fid, "R3")
    #  CHANGED ON PURPOSE (review of batch 3's landing, 2026-12-24): A5 said FU-2868 closes when round G93 lands the
    #  sitting's work; G93 landed as W3425 and closed it, so it is held closed by exactly that round, the ruling kept
    #  CHANGED ON PURPOSE (G151, W3491, 2026-12-26): A2, A3 and A26 moved these runs to CI, where each closes; they ran
    #  CHANGED ON PURPOSE (G174, 2026-12-26, the Owner's sitting I): A14 asked for the three pages to be read at a sitting;
    #  they were, so FU-2737 closed by that round
    LANDED_AS_RULED = {"FU-2868": "W3425", "FU-2737": "W3506", **{f: "W3491" for f in CI_RUNS}}
    for fid, a in NOTED.items():
        r = rows[fid]
        want = ("done", LANDED_AS_RULED[fid]) if fid in LANDED_AS_RULED else ("open", None)
        assert (r["status"], r.get("closed_by")) == want and RULING.format(a=a) in r["note"], (fid, "R4")
    for fid, g in (("FU-2845", "G100"), ("FU-2962", "G100"), ("FU-2977", "G102"), ("FU-2763", "G102"),
                   ("FU-2978", "G102"), ("FU-2979", "G102"), ("FU-2868", "G93"), ("FU-2949", "G93"),
                   ("FU-2768", "G85")):
        assert g in rows[fid]["note"], (fid, g, "R4")
    #  CHANGED ON PURPOSE (W3485): FU-2768 closed on the Owner's sitting H act 4 (25 Dec 2026), after G85 built A4
    assert "with A4 amended" in rows["FU-2768"]["note"] and (rows["FU-2768"]["status"], rows["FU-2768"]["closed_by"]) in (
        ("open", None), ("done", "W3485")), "R4: A4 is G85's"

    #  R5
    import re
    still = _src("docs/FABLE_DELIVERY_PROMPT.md").split("STILL WITH THE OWNER", 1)[1].split("THAT IS THE WHOLE LIST.")[0]
    for fid in [*CLOSED, "FU-2960"]:
        assert not re.search(re.escape(fid) + r"(?!\d)", still), (fid, "R5: a closed row is still asked")

    #  R6
    fable = _src("docs/FABLE_DELIVERY_PROMPT.md")
    assert " P10.8 \u2705 DONE W3426 " in fable, "R6: P10.8 is not counted done"
    p108 = _flat(fable.split(" P10.8 \u2705 DONE W3426 ", 1)[1].split("\n P10.9 ", 1)[0])
    assert RULING.format(a="A1") in p108 and "test_w2307_" in p108 and "FU-2520" in p108, "R6: its record"
    assert rows["FU-2520"]["status"] == "open", "R6: the pattern file is the Owner's, after launch"


def test_g101_the_switched_off_regulatory_rows_carry_the_owners_record_and_none_is_resolved_by_a_round():
    """A17. Q1 the seven questions whose feature stays switched off at launch carry, in their note, the Owner's dated
    record that this release opens nothing they touch; Q2 every row stays unresolved with no owner_record (only a
    professional's answer moves a status) and its release item stays open; Q3 the register's own check is whole."""
    reg = {r["id"]: r for r in json.loads(_src("docs/REGULATORY_APPLICABILITY.json"))["rows"]}
    off = ("uk-money-subscription", "uk-money-custody", "uk-money-tokenisation", "uk-money-swf",
           "uk-incorporation-trigger-1", "eu-ai-act", "eu-cyber-resilience")
    for rid, r in reg.items():
        said = RULING.format(a="A17") in r["note"] and "this release opens nothing it touches" in r["note"]
        assert said is (rid in off), (rid, "Q1")
        assert r["status"] == "unresolved" and "owner_record" not in r, (rid, "Q2")
    items = {i["what"]: i for i in json.loads(_src("docs/BEFORE_PUBLIC_RELEASE.json"))["items"]}
    for r in reg.values():
        assert items[r["release_item"]]["status"] == "open", (r["id"], "Q2: a round signed an item off")
    sys.path.insert(0, str(ROOT / "scripts"))
    import regulatory_register as rr
    assert rr.main(["--check"]) == 0, "Q3"


def test_g101_the_duas_fetch_is_the_owners_act_at_the_first_deploy_and_nothing_is_fetched_or_shown_by_this_round():
    """A18. D1 the deploy runbook lists the fetch as the Owner's dated act at the first deploy, for review accounts
    only, the public seeing nothing until a scholar approves (FU-2991, H09); D2 the tree's admission stays false as
    shipped (the admission commit not applied) and the source fetch is not switched on; D3 H09 is still held."""
    dep = _src("docs/DEPLOYMENT.md")
    sec = _flat(dep.split("## The Owner's acts at the first deploy of the finished build (G101)", 1)[1].split("\n## ", 1)[0])
    for s in ("FU-2992", "SOURCE_FETCH=true for that one run", "hisn_fetch", "Review accounts then see each entry",
              "THE PUBLIC SEES NOTHING", "FU-2991", "H09"):
        assert s in sec, ("D1", s)
    assert "the Owner's ruling of 23 Dec 2026: all as recommended, decision sheet A18" in sec, "D1"
    pu = json.loads(_src("docs/PERMITTED_USE.json"))
    rows = pu["rows"] if isinstance(pu, dict) and "rows" in pu else pu
    hisn = [r for r in (rows if isinstance(rows, list) else rows.values()) if isinstance(r, dict)
            and r.get("id") == "retrieval_sunnah_hisn"]
    assert hisn and hisn[0].get("admission") is False, "D2: the admission was applied by a round"
    assert "SOURCE_FETCH=true" not in _src("deploy/gcp/startup.sh"), "D2: the source fetch is switched on at boot"
    from agentic_core import holds
    h09 = holds.rows()["H09"]
    assert h09["released_on"] is None, "D3: H09 released"


def test_g101r1_no_one_can_clear_the_weeks_snapshot_to_reveal_a_joining(client, monkeypatch, tmp_path):
    """G101 review 1 (A11). A withdrawal clears the week's snapshots, and anyone may withdraw their own act: T1 the
    circle's teacher withdrawing and giving again their own circle's consent, in a minute, through the routes, and
    T2 a counted learner withdrawing their own permission, each made the next reading a fresh snapshot that showed
    that week's joinings (5, then 10 once two more learners gave permission). A joining (a permission given, a learner
    added) on or after the week's Monday now shows only from the next week's counts, whenever the snapshot is taken;
    T3 the next week shows it; T4 a consent given again this week counts from the next."""
    cn, cid, (E, X, L, K, V), users, H = _counts_world(client, monkeypatch, tmp_path, n_learners=11)
    week = {"now": "2026-12-21"}
    monkeypatch.setattr(cn, "_week", lambda: week["now"])
    monkeypatch.setattr(cn, "_today", lambda: week.get("day", week["now"]))
    _backdate()
    for w in L[6:9]:                                           # nine counted: "at least 5"
        cn._change(lambda d, w=w: d["given"].append({"account": w, "account_id": f"id-{w}", "on": "2026-12-15"}))
    url = f"/api/qep/analytics/circle/{cid}"
    j1 = client.get(url, headers=H[E]).json()
    assert j1["people_counted"] == {"shown": True, "count": 5, "said": "at least 5"}, j1
    week["day"] = "2026-12-24"
    for w in L[9:]:
        cn.give_permission(users[w])                            # two joinings, mid-week
    assert len(cn.countable()) == 11, "the joinings did not happen"

    #  T1 - the teacher clears the week's snapshots with their own consent
    for on in (False, True):
        r = client.post("/api/qep/analytics/permission", headers=H[E], json={"counted": on, "circle_id": cid})
        assert r.status_code == 200, r.text[:300]
    assert json.loads(cn._path().read_text(encoding="utf-8"))["snapshots"] == [], "T1: the snapshot was not cleared"
    j2 = client.get(url, headers=H[E]).json()
    assert j2["people_counted"] == j1["people_counted"], ("T1: a cleared snapshot revealed the joining", j1, j2)

    #  T2 - a counted learner withdraws and gives again their own permission
    cn.withdraw_permission(users[L[0]])                         # the learner's own act (H28 holds its route here)
    j3 = client.get(url, headers=H[E]).json()
    assert j3["people_counted"]["count"] == 5, ("T2: a cleared snapshot revealed the joinings", j3)
    p = client.get("/api/v1/qep/admin/counts", headers=H["admin"]).json()["counts"]
    assert p["people_counted"]["count"] == 5, ("T2: the platform's fresh snapshot revealed the joinings", p)

    #  T3 - the next week the joining shows (the learner who withdrew gave again this week: from the week after)
    cn.give_permission(users[L[0]])
    week.update(now="2026-12-28", day="2026-12-29")
    j4 = client.get(url, headers=H[E]).json()
    assert j4["people_counted"] == {"shown": True, "count": 10, "said": "at least 10"}, ("T3", j4)
    assert j4["as_of"] == "2026-12-29", j4

    #  T4 - a consent given again this week: the circle is in its institutions' counts from the next week
    assert not cn._settled({"on": "2026-12-28"}, "on") and cn._settled({"on": "2026-12-27"}, "on"), "T4"
