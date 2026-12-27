"""G143 (W3489; audit readiness, records pass A): the eight Phase 6 items that held the audit's code gate with no open row
saying why (P6.2, P6.10, P6.11, P6.13, P6.14, P6.15, P6.20, P6.21), each ACCEPT read clause by clause.

THE RECORDS. All eight are marked done, each with a COMPLETION RECORD of G143 citing the guard of every clause: P6.20 once
the Owner had re-worded its clause on the administrator's acts (2026-12-26; FU-3433), with test_g143_p620_ holding the new words. test_g143_records_ holds them.

THE LEGS. What a clause asked and no guard drove, or was not built: the layout worked out from what an adult states and
read by the shell (P6.2 clause 4) and the suspended account's own record (P6.2 clause 1); a picture brought to Describe and said not read (P6.13, ledger v16 R2.13); the
census of the words of a registered status over every served file, of the payment libraries over every module of the
Quran platform, and of a paid tier for a person (P6.11); every condition of the children's gate asked of a guardian who
is not a review account, and every child-mode route closed to other accounts (P6.10); X1-X20 re-stated after G54
(P6.14); the coverage rows of the Quran platform's clauses.

Sign-in is on by monkeypatch in a test's own process only; every account, gift and picture is made up; no switch is
set, nothing is released and nothing leaves the machine."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

PROMPT = ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md"
APP = ROOT / "apps" / "workstation-superapp"
HEAD = "COMPLETION RECORD (merged round G143, 2026-12-26)"
#  each item marked, the round that marks it, and the guards its record must cite (one per clause of its ACCEPT)
MARKED = {
    "P6.2": ("W1903", ("test_w1900_a_second_factor_", "test_w1902_", "test_x11_", "test_w2205_", "test_w1903_",
                       "test_w1904_", "test_g58_fu2879_", "test_g143_p62_", "test_g143_rows_")),
    "P6.10": ("W1920", ("test_w943_", "test_w1728_", "test_w1958_", "test_w1920_", "test_g143_p610_")),
    "P6.11": ("W1921", ("test_w1921_", "test_fu2921_", "test_fu2919_", "test_w600_", "test_w1786_", "test_g143_p611_")),
    "P6.13": ("W1923", ("test_w1923_", "test_w1924_", "test_fu2918_", "test_g143_p613_")),
    "P6.14": ("W1928", ("test_w1925_", "test_w1927_", "test_g57_", "test_g81_fu2967_", "test_g143_p614_")),
    "P6.15": ("W1926", ("test_w1926_", "test_g56_the_stores_", "test_w1716_", "test_w1717_", "test_fu2922_")),
    "P6.20": ("W1950", ("test_w1950_", "test_w2702_", "test_g143_p620_")),
    "P6.21": ("W3400", ("test_w3400_", "test_g57_the_checklist_", "test_g81_fu2966_")),
}
UNMET: dict = {}      # P6.20 was here until the Owner re-worded its clause on 2026-12-26


def _flat(t: str) -> str:
    return " ".join(t.split())


def _src(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# ── the records ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g143_records_every_marked_item_cites_a_held_guard_for_each_clause_and_the_unmet_one_carries_its_row():
    """L1 each marked item is done by the round named, has no open row and carries a G143 record citing the guards its
    clauses need, every one a test the suite holds (or a rendered file that exists); L2 an item found unmet (none now) is
    open, carries no G143 record and has its open row; P6.20 keeps the Owner's ruling with its old words quoted; L3 none of the eight holds the audit's gate without an open row."""
    from agentic_core import plan_followups as pf
    text = PROMPT.read_text(encoding="utf-8")
    blocks = pf._item_blocks(pf.delivery_plan_body(text))
    items = {i["slot"]: i for i in pf.plan_items(text)}
    rows = [r for r in pf.raw_items(pf.load()) if isinstance(r, dict)]
    open_on = lambda s: [r["id"] for r in rows if r.get("slot") == s and r.get("status") == "open"]  # noqa: E731
    defined = {t for f in (ROOT / "integration_tests").glob("test_*.py")
               for t in re.findall(r"(?m)^(?:async )?def (test_\w+)\(", f.read_text(encoding="utf-8"))}
    tsx = {p.name for p in (APP / "src").rglob("*.test.ts*")}
    assert {s for s, b in blocks.items() if HEAD in b} == set(MARKED)
    for slot, (by, need) in MARKED.items():
        rec = _flat(blocks[slot]).split(HEAD, 1)[1]
        assert items[slot]["done"] and items[slot]["done_by"] == by and f"Marked done {by}." in rec, slot
        assert open_on(slot) == [], slot
        cited = set(re.findall(r"\btest_[a-z0-9_]+\b(?!\.py)", rec))
        lost = [n for n in need if not any(c.startswith(n) for c in cited)]
        assert not lost, (slot, lost, "a clause's guard is not cited")
        for g in cited:
            assert any(d.startswith(g) for d in defined), (slot, g, "cited, but no such test is held")
        for f in re.findall(r"\b[\w.]+\.test\.tsx?\b", rec):
            assert f in tsx, (slot, f)
    for slot, fid in UNMET.items():
        assert not items[slot]["done"] and HEAD not in blocks[slot] and fid in open_on(slot), slot
    p20 = _flat(blocks["P6.20"])
    assert "OWNER RULING 2026-12-26" in p20 and '"reword the rule, as recommended"' in p20
    assert '"no HTTP route makes, changes or revokes a review account"' in p20
    assert "can never create one or give it more access" in p20.split("ACCEPT:", 1)[1].split("BUILT IN PART", 1)[0]
    held = {r.split(" ", 1)[0] for r in pf.audit_gate_refusals(text)} & (set(MARKED) | set(UNMET))
    assert held == set(UNMET), held


def test_g143_rows_each_clause_of_the_quran_platforms_items_has_a_coverage_row_naming_its_test():
    """The ACCEPTs of P6.2 (a row for each clause), P6.10 and P6.11 ask rows: each clause's coverage row is a journey
    whose driving test is held; the register's own check finds no problem."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("g143_cov", ROOT / "scripts/coverage_register.py")
    cov = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cov)
    d = cov.load()
    assert cov.check(d)["problems"] == []
    rows = {r["id"]: r for r in d["rows"]}
    want = {"P6.2": {"1": "qep-admin-console", "2": "qep-moderation", "3": "qep-notices", "4": "qep-stated-settings",
                     "5": "qep-interface-translation", "6": "qep-offline-shell"},
            "P6.10": {"1": "qep-guardian-link", "2": "qep-guardian-view"},
            "P6.11": {"1": "qep-giving", "2": "qep-governance", "6": "qep-open-books"}}
    for item, clauses in want.items():
        for n, rid in clauses.items():
            r = rows[rid]
            assert r["state"] == "journey" and re.search(rf"\b{re.escape(item)} clauses? [\d, -]*{n}\b", r["today"]), (item, n, rid)


# ── P6.2 clause 4: the layout ────────────────────────────────────────────────────────────────────────────────────────
def test_g143_p62_layout_is_worked_out_from_what_is_stated_and_the_shell_reads_it(tmp_path):
    """L1 the layout is worked out from the stated skill, role and preference alone, and the stated role changes it (with
    layout gone the role changed nothing); L2 the page keeps it as the person's own preference and the shell starts from
    it; V the rendered guard: folded for simple, opened by hand, never another sign-in's (Shell.stated.g143.test.tsx)."""
    from agentic_core.api import stated_settings as st
    base = dict(age_band="25-39", skill="confident", preference="step by step")
    assert st.adapt(role="learner", **base)["layout"]["value"] == "simple"
    assert st.adapt(role="teacher", **base)["layout"]["value"] == "standard"
    assert st.adapt(role="teacher", **{**base, "skill": "new to this"})["layout"]["value"] == "simple"
    assert "role (learner)" in st.adapt(role="learner", **base)["layout"]["from"]
    shell = _src("apps/workstation-superapp/src/components/layout/Shell.tsx")
    assert "layoutsOpen ? readLayout() : startLayout();" in shell
    assert "updateLayout({ dockCollapsed: next === 'simple' });" in shell
    from test_mvp_spine import _m02_vitest
    cases = _m02_vitest(ROOT, "components/layout/Shell.stated.g143.test.tsx", "", tmp_path)
    if cases is not None:
        assert len(cases) == 4 and set(cases.values()) == {"passed"}, cases


def test_g143_p62_a_suspension_removes_nothing_of_the_account_or_its_entities(client, monkeypatch, tmp_path):
    """P6.2 ACCEPT: "nothing removes an entity or an account's records (suspension only)". test_w1900_ held the files; the
    account's own record was not read. S1 a suspended account keeps every field it held (its API key and its password
    among them), its sign-ins apart, and its entity stays; S2 lifted, it signs in again with the same key held; S3 the
    console has no route that deletes."""
    from fastapi.routing import APIRoute
    from agentic_core.auth import core
    from test_g56_trust_customers import PW, _world
    tag = uuid.uuid4().hex[:6]
    who = f"g143s{tag}"
    H = _world(client, monkeypatch, tmp_path, plain=(who,), admin=True)
    e = client.post("/api/v1/genesis/establish", headers=H[who],
                    json={"problem": "g143 a made-up shop", "name": f"G143 {tag}", "ship_output": False})
    assert e.status_code == 200, e.text[:200]
    assert client.post("/api/v1/auth/api-key", headers=H[who]).status_code == 200
    before = core._load_users()[who]
    assert before["api_keys"], "no key was made, so the leg reads nothing"
    r = client.post(f"/api/v1/qep/admin/accounts/{who}/suspend", headers=H["admin"])
    assert r.status_code == 200 and r.json()["suspended"] is True, r.text[:200]
    after = core._load_users()[who]
    moved = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    assert after["api_keys"] == before["api_keys"] and after["hashed_password"] == before["hashed_password"], moved
    assert not (set(before) - set(after)), ("S1: a suspension removed", sorted(set(before) - set(after)))
    from agentic_core.api.vsb import _load_vsb
    assert _load_vsb(e.json()["vsb_id"]), "S1: a suspension removed the account's entity"
    assert client.post("/api/v1/auth/token", data={"username": who, "password": PW}).status_code >= 400
    #  S2
    assert client.post(f"/api/v1/qep/admin/accounts/{who}/unsuspend", headers=H["admin"]).status_code == 200
    assert client.post("/api/v1/auth/token", data={"username": who, "password": PW}).status_code == 200
    assert core._load_users()[who]["api_keys"] == before["api_keys"]
    #  S3
    assert not [r_.path for r_ in client.app.routes if isinstance(r_, APIRoute) and "DELETE" in r_.methods
                and r_.path.startswith("/api/v1/qep/admin")]


# ── P6.10: the gate and the routes ───────────────────────────────────────────────────────────────────────────────────
def test_g143_p610_a_guardian_who_is_no_review_account_waits_for_the_childrens_gate_and_h17s_own_release(
        client, monkeypatch, tmp_path):
    """P6.10 ACCEPT. G1 for an account that is not a review account the guardian's view opens only with the children's
    gate open (sign-in, the approved pack, the Owner's release attesting the safeguarding review, the named lead and
    the regulator's code row: test_w1728_) AND the Owner's manifest naming H17: each alone is refused; a gate opened
    for a review account opens nothing for anyone else; G2 every child-mode route answers a plain account and the
    administrator with a refusal and nothing of a child; G3 no mail or push library is in any child-mode module."""
    from fastapi.routing import APIRoute
    from agentic_core import holds
    from agentic_core.auth import child_accounts as ca
    from agentic_core.religious_domain import approval_pack as ap
    from test_g47_guardian import _family
    _pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    from agentic_core.auth import core
    plain = core._get_user(N["user"])
    with pytest.raises(ca.NotChildMode):
        ca._guardian_open(plain)
    for gate, manifest, opens in (({"open": True}, True, True), ({"open": False}, True, False),
                                  ({"open": True}, False, False), ({"open": True, "review_account": True}, True, False)):
        with monkeypatch.context() as m:
            m.setattr(ap, "children_tools_open", lambda user=None, g=gate: dict(g))
            m.setattr(holds, "manifest_allows", lambda h, v=manifest: v and h == "H17")
            if opens:
                ca._guardian_open(plain)
            else:
                with pytest.raises(ca.NotChildMode):
                    ca._guardian_open(plain)
    #  G2
    bodies = {"portions": {"surah": 1, "from_ayah": 1, "to_ayah": 2}, "limits": {"sitting_minutes": 10},
              "theme": {"theme": "dark"}, "{feature}": {"on": False}, "keep-recordings": {"on": False},
              "withdraw": {"display_name": A["c1"]["child"]["display_name"]}, "ask": {"question": "x"},
              "tell-someone": {"text": "x"}}
    asked = []
    for r in client.app.routes:
        if not (isinstance(r, APIRoute) and r.path.startswith("/api/v1/child-mode/")):
            continue
        for meth in sorted(r.methods):
            url = re.sub(r"\{[^}]+\}", "ask_a_scholar", r.path.replace("{child}", N["c1"]))
            for who in ("user", "adm"):
                got = client.request(meth, url, headers=hd[who],
                                     json=bodies.get(r.path.rsplit("/", 1)[-1], {}) if meth != "GET" else None)
                said = got.text
                #  the administrator reads the safeguarding queue (tell someone is for a person to act on: W1958)
                if who == "adm" and r.path.endswith("/safeguarding"):
                    continue
                if got.status_code == 200:
                    #  the guardian's own list, which names no child for an account that guards none
                    assert r.path.endswith("/guardian") and got.json()["children"] == [], (meth, url, who, said[:200])
                assert N["c1"] not in said and A["c1"]["child"]["display_name"] not in said, (meth, url, who)
                asked.append((meth, r.path))
    assert len(set(asked)) >= 15, sorted(set(asked))
    #  G3
    mail = re.compile(r"smtplib|aiosmtplib|sendgrid|send_?mail|webpush|pywebpush|web-push|push_notification|"
                      r"import email|from email", re.I)
    for rel in ("agentic_core/auth/child_accounts.py", "agentic_core/api/child_mode.py"):
        assert not mail.search(_src(rel)), (rel, "a child-mode module holds a mail or push sender")
    assert mail.search("import smtplib")


# ── P6.11: the censuses ──────────────────────────────────────────────────────────────────────────────────────────────
def _qep_modules():
    out = sorted((ROOT / "agentic_core/religious_domain").rglob("*.py"))
    for d in ("agentic_core/api", "agentic_core/economy"):
        out += sorted((ROOT / d).glob("qep_*.py"))
    return out


def test_g143_p611_no_served_file_claims_a_registered_status_and_the_books_answers_say_none(client, monkeypatch, tmp_path):
    """P6.11 ACCEPT: "no page, record or export says QEP is a registered trust or charity or shows a registration number (a
    census of the words)". R1 every module, page and public file of the tree, not three pages; R2 every reading route
    of the trust, driven; R3 a claim typed into a record (what a spend is for) is refused and nothing is kept."""
    from agentic_core.economy import qep_trust as qt
    from test_g56_trust_customers import _trust, ZAKAT
    #  the words' own definition, and one sentence about a registration on the tool register
    known = {("agentic_core/economy/qep_trust.py", "CLAIM_WORDS = re.compile("),
             ("agentic_core/mcp/exclusions.py", "a registration no MCP surface")}
    seen = 0
    for base, exts in (("agentic_core", (".py", ".json", ".html", ".md")),
                       ("apps/workstation-superapp/src", (".ts", ".tsx", ".json")),
                       ("apps/workstation-superapp/public", (".js", ".json", ".html", ".md", ".txt", ".webmanifest"))):
        for p in sorted((ROOT / base).rglob("*")):
            if p.suffix not in exts or not p.is_file() or ".test." in p.name:
                continue
            rel, t = p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8", errors="replace")
            seen += 1
            for f, words in known:
                if rel == f:
                    i = t.index(words)
                    t = t[:i] + t[t.index("\n\n", i):]
            m = qt.CLAIM_WORDS.search(t)
            assert m is None, (rel, m and m.group(0), "a registered status is claimed")
    assert seen > 1500, (seen, "the census read almost nothing")
    qt = _trust(monkeypatch, tmp_path)
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    assert client.post(ZAKAT, json={"vsb_id": qt.TRUST_ID, "amount_wst": 3.0}).status_code == 200
    reads = [r.path for r in client.app.routes if getattr(r, "path", "").startswith("/api/v1/qep/trust")
             and "GET" in (getattr(r, "methods", None) or ())]
    assert len(reads) >= 6, reads
    for path in reads + [f"/api/v1/qep/contribute/statement/{qt.TRUST_ID}"]:
        got = client.get(path)
        assert qt.CLAIM_WORDS.search(got.text) is None, (path, got.text[:200])
    before = qt.ledger_path().read_bytes()
    for claim in ("the registered charity's rent", "charity number 123456", "gift aid forms"):
        r = client.post("/api/v1/qep/trust/spends", json={"purpose": "zakat", "amount_wst": 1.0, "what_for": claim})
        assert r.status_code == 422 and "claims no registered status" in r.text, (claim, r.text[:200])
    assert qt.ledger_path().read_bytes() == before, "R3: a claim was kept"


def test_g143_p611_no_quran_module_reaches_a_payment_library_charges_a_person_names_a_learner_or_a_divisions_head(
        client, monkeypatch, tmp_path):
    """P6.11 ACCEPT. M1 W1786's census extended to every module of the Quran platform: none imports a payment library or
    the payments rail; the money switch is read by the held rail alone and is off; M2 no paid tier or subscription for
    an individual (X12): the price is 0, any other is refused, and no module or page of the platform offers one; M3 a
    gift names or matches no learner (X20) and the Zakat answer rules on nothing; M4 no governance body carries a
    person's title or name."""
    from agentic_core.economy import owner_payments as op, qep_pricing as qp
    from test_g56_trust_customers import _trust, SPONSOR, ZAKAT
    mods = _qep_modules()
    assert len(mods) > 60, len(mods)
    rail = {"stripe", "paypal", "braintree", "adyen", "gocardless_pro", "square"}
    switch = []
    for p in mods:
        t = ast.parse(p.read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(t) if isinstance(n, ast.Import) for a in n.names} | \
                {f"{n.module or ''}.{a.name}" for n in ast.walk(t) if isinstance(n, ast.ImportFrom) for a in n.names}
        bad = [n for n in names if n.split(".")[0] in rail or "v310.payments" in n]
        assert not bad, (p.name, bad)
        if any(n.endswith(".REAL_MONEY_ENABLED") for n in names):
            switch.append(p.relative_to(ROOT).as_posix())
    assert switch == ["agentic_core/economy/qep_trust.py"] and op.REAL_MONEY_ENABLED is False, switch
    #  M2
    assert qp.INDIVIDUAL_PRICE == 0.0 and qp.check_individual_price(0.0)[0] is True
    for price in (0.01, 1.0, 9.99):
        assert qp.check_individual_price(price)[0] is False, price
    tiers = re.compile(r"\bsubscri(?:be|ption)s?\b|\bpaid (?:tier|plan)s?\b|\bpremium\b|\bper month\b|\bupgrade to\b", re.I)
    pages = [p for p in (APP / "src").rglob("*.tsx") if ".test." not in p.name and (
        "/components/qep/" in p.as_posix() or "/pages/children/" in p.as_posix() or p.name.startswith(("QEP", "Qep", "Quran")))]
    assert len(pages) > 25, len(pages)
    for p in mods + pages:
        m = tiers.search(p.read_text(encoding="utf-8"))
        assert m is None, (p.name, m and m.group(0), "a paid tier on the Quran platform")
    assert tiers.search("our premium plan") and tiers.search("a monthly subscription")
    #  M3
    qt = _trust(monkeypatch, tmp_path)
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    z = client.post(ZAKAT, json={"vsb_id": qt.TRUST_ID, "amount_wst": 2.0}).json()
    assert z["rules_on"] == [] and "does NOT rule on whether" in z["zakat_basis"], z
    s = client.post(SPONSOR, json={"vsb_id": qt.TRUST_ID, "amount_wst": 2.0}).json()
    assert s["student_matched"] is None and "NO LEARNER IS NAMED OR MATCHED" in s["sponsorship_basis"], s
    kept = json.loads(qt.ledger_path().read_text(encoding="utf-8"))["gifts"]
    assert all(set(g) <= {"gift_id", "at", "purpose", "amount_wst", "channel", "given_by", "posting_id",
                          "redirected_from"} for g in kept), kept
    page = _src("apps/workstation-superapp/src/components/QepBooks.tsx")
    assert not re.search(r"obligat|discharg|your zakat is|fulfil", page, re.I), "the giving page rules on an obligation"
    #  M4
    person = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Prof|Professor|Sheikh|Shaykh|Imam|Mufti|Ustadh|Ustadha|Hafiz)\b\.?|"
                        r"\b(?:led|headed|chaired|directed) by\b", re.I)
    assert person.search("Executive division, led by a made-up name") and person.search("Dr Made-up")
    for b in qt.GOVERNANCE:
        assert set(b) == set(qt.GOVERNANCE_FIELDS) and not person.search(" ".join(map(str, b.values()))), b


#  -- P6.20: the Owner's ruling of 26 December 2026 on the administrator's acts over a review account -----------------
#  the only functions that write a field of a review account's reach (its kind, maker, mode, expiry and scope); the
#  command is the one that writes the first three. A new writer is read by a person and added here, or it is a defect
_REACH_WRITERS = {
    "account_kind": {"review_accounts.make", "entity_service.make", "loop_principals.make", "role_run._bd_move"},
    "review_made_by": {"review_accounts.make"},
    "review_mode": {"review_accounts.make", "qep_admin._account_row", "__init__.<module>"},
    "reviewer_access": {"review_accounts.make", "invite.invite", "core.register", "core.login", "core._given_a_record"},
}


def _reach_writers():
    """Every function of agentic_core that writes one of those keys into a dict (a literal, an item set, an update)."""
    out = {k: set() for k in _REACH_WRITERS}
    name = lambda n: (n.value if isinstance(n, ast.Constant) else n.id if isinstance(n, ast.Name)  # noqa: E731
                      else n.attr if isinstance(n, ast.Attribute) else None)

    def walk(n, mod, fn):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn = n.name
        keys = []
        if isinstance(n, ast.Dict):
            keys = [name(k) for k in n.keys if k is not None]
        elif isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store):
            keys = [name(n.slice)]
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") in ("update", "setdefault"):
            keys = [k.arg for k in n.keywords] + [name(a) for a in n.args[:1]]
        for k in keys:
            k = "reviewer_access" if k == "REVIEWER_ACCESS" else k
            if k in out:
                out[k].add(f"{mod}.{fn}")
        for c in ast.iter_child_nodes(n):
            walk(c, mod, fn)
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        walk(ast.parse(p.read_text(encoding="utf-8")), p.stem, "<module>")
    return out


def test_g143_p620_an_administrator_may_stop_or_restore_a_review_account_and_no_route_makes_or_widens_one(
        client, monkeypatch, tmp_path):
    """P6.20 ACCEPT, as the Owner re-worded it on 26 Dec 2026: an administrator may suspend, restore or cancel a review
    account, or reset its second sign-in step, but can never create one or give it more access. W0 only the command
    writes a review account's kind, maker and mode. W1 every route that acts on a named account or makes one, and a
    seat in an entity, is tried by the administrator, the administrator's key, a machine's account, the account itself
    and an ordinary user, on the four kinds of review account: none makes one, and none changes one's role, scope,
    entities, expiry or the holds it opens; no file of the tree sets one of the five switches. W2 the administrator's four acts work, and a restored account has exactly
    what it had, its expiry not moved; restored after its access was cancelled, or past its expiry, it has none."""
    from fastapi.routing import APIRoute
    from agentic_core import holds
    from agentic_core.api import people
    from agentic_core.api.vsb import _load_vsb
    from agentic_core.auth import core, entity_service as es, review_accounts as ra, second_factor as sf
    from test_g47_guardian import _family
    assert _reach_writers() == _REACH_WRITERS
    #  the five switches: no setting file gives one a value, and no code sets one (a sentence naming a value is not a setting)
    from test_mvp_spine import _m02_switches_stay_off
    kept = [p for d in ("deploy", "scripts", ".github") for p in sorted((ROOT / d).rglob("*"))
            if p.suffix in (".sh", ".yml", ".yaml", ".env")] + sorted(ROOT.glob("Dockerfile*")) + sorted(ROOT.glob("*compose*.yml"))
    assert len(kept) > 5
    _m02_switches_stay_off([p.relative_to(ROOT).as_posix() for p in kept])
    five = r"(?:AUTH_ENABLED|SELF_SERVE_SIGNUP(?:_ENABLED)?|AI_ALLOW_EXTERNAL|REAL_MONEY_ENABLED|SOLE_TRADER_PACK_ENABLED)"
    sets = re.compile(r"environ\[\s*['\"]" + five + r"['\"]\s*\]\s*=(?!=)|(?:environ\.setdefault|putenv)\(\s*['\"]" + five
                      + r"|^\s*" + five + r"\s*(?::\s*\w+\s*)?=\s*True\b", re.M)
    assert sets.search("REAL_MONEY_ENABLED = True") and sets.search('os.environ["AUTH_ENABLED"] = "true"')
    on = [p.name for p in (ROOT / "agentic_core").rglob("*.py") if sets.search(p.read_text(encoding="utf-8"))]
    assert on == [], on
    monkeypatch.setattr(sf, "required", lambda u: False)
    pw, N, hd, _A = _family(client, monkeypatch, tmp_path)
    rv, why = ra.make("g143-rv", mode=ra.ADULT, kind=ra.REVIEWER_KIND, hashed=core._pwd_ctx.hash(pw), days=5, scope=["qep"])
    assert why is None, why
    rc, why = ra.make("g143-rc", mode=ra.CHILD, guardian="g143-rv", hashed="x")
    assert why is None, why
    mine = [N["g1"], N["c1"], "g143-rv", "g143-rc"]
    #  a machine's account, holding a key it is never given (planted, so its refusal is the platform's and not a missing key)
    key = lambda: f"{core.API_KEY_MARK}{uuid.uuid4().hex}{uuid.uuid4().hex[:16]}"  # noqa: E731
    keys = {w: key() for w in ("adm", "machine", "g143-rv", N["c1"], "g143-rc")}
    users = core._load_users()
    users["g143-machine"] = {"username": "g143-machine", "user_id": str(uuid.uuid4()), "role": es.ROLE_OF[es.ENTITY_KIND],
                             "account_kind": es.ENTITY_KIND, "hashed_password": None, "api_keys": []}
    for w, k in keys.items():
        users[{"adm": "admin", "machine": "g143-machine"}.get(w, w)]["api_keys"].append(
            {"key_id": uuid.uuid4().hex[:8], "key_prefix": k[:core.API_KEY_PREFIX_LEN], "hashed_key": core._pwd_ctx.hash(k),
             "created_at": "2026-12-26T09:00:00Z"})
    core._save_users(users)
    bearer = {w: {"Authorization": f"Bearer {k}"} for w, k in keys.items()}
    itself = {N["g1"]: hd["g1"], N["c1"]: bearer[N["c1"]], "g143-rv": bearer["g143-rv"], "g143-rc": bearer["g143-rc"]}
    #  the administrator's own entity, and a seat in it
    e = client.post("/api/v1/genesis/establish", headers=hd["adm"],
                    json={"problem": "g143 a made-up shop", "name": "G143 seats", "ship_output": False})
    assert e.status_code == 200, e.text[:200]
    vid = e.json()["vsb_id"]
    seat = people.roster_seats(_load_vsb(vid))[0]["seat_id"]

    def reach(n):
        """What the account may reach: its record but for its sign-ins, the holds it opens, the entities it is in."""
        from agentic_core.org import membership
        a = core._load_users()[n]
        return ({k: a.get(k) for k in ("user_id", "role", "account_kind", "review_made_by", "review_mode", "child",
                                       core.REVIEWER_ACCESS)},
                {h for h in holds.rows() if holds.is_open(h, a)}, membership.is_member(a, vid))

    def kinds():
        return {n for n, a in core._load_users().items() if ra.is_review_account(a) or core.is_child_account(a)}
    before, made = {n: reach(n) for n in mine}, kinds()
    assert set(mine) <= made and before[N["g1"]][1] and not before[N["g1"]][2]
    #  W1 - every route that names an account in its path, and every one that makes an account
    named = sorted((m, r.path) for r in client.app.routes if isinstance(r, APIRoute) and "{username}" in r.path
                   for m in r.methods if m != "GET")
    stops = {"/api/v1/auth/users/{username}/revoke", "/api/v1/qep/admin/accounts/{username}/suspend",
             "/api/v1/qep/admin/accounts/{username}/unsuspend",
             "/api/v1/qep/admin/accounts/{username}/second-factor/reset"}
    assert {p for _m, p in named} == stops | {"/api/v1/qep/admin/accounts/{username}/role"}, named
    more = {"account_kind": "owner-review", "review_made_by": "review_accounts", "review_mode": "adult",
            "reviewer_days": 90, "reviewer_scope": ["*"], "expires_at": "2099-01-01T00:00:00Z", "scope": ["*"],
            "holds": ["H10", "H25"]}
    who = {"admin": hd["adm"], "key": bearer["adm"], "machine": bearer["machine"], "user": hd["user"]}
    for w, H in who.items():
        for i, (path, body) in enumerate((("register", {"username": f"g143-new-{w}", "password": pw, "role": "reviewer"}),
                                          ("signup", {"username": f"g143-sign-{w}", "password": pw}),
                                          ("invite", {"name": "Made Up", "email": f"g143-{w}@example.com", "role": "reviewer"}))):
            client.post(f"/api/v1/auth/{path}", headers=H, json={**body, **more})
            assert kinds() == made, (w, path, "a route made a review account")
    for n in mine:
        for w, H in {**who, "itself": itself[n]}.items():
            tries = [("POST", f"/api/v1/qep/admin/accounts/{n}/role", {"role": r, **more}) for r in ("user", "viewer", "reviewer", "admin")]
            tries += [("POST", "/api/v1/auth/register", {"username": n, "password": pw, "role": "admin", "returning_person": True, **more}),
                      ("POST", "/api/v1/auth/invite", {"name": "Made Up", "email": n, "role": "reviewer", **more}),
                      ("PUT", f"/api/v1/people/{vid}/seats/{seat}/fill",
                       {"kind": "person", "label": "Made Up", "account_id": before[n][0]["user_id"]})]
            for m, url, body in tries:
                r = client.request(m, url, headers=H, json=body)
                assert r.status_code >= 400, (w, n, url, r.status_code, r.text[:200])
                assert reach(n) == before[n] and kinds() == made, (w, n, url, "a route widened a review account")
    r = client.put(f"/api/v1/people/{vid}/seats/{seat}/fill", headers=hd["adm"], json={
        "kind": "person", "label": "Made Up", "account_id": before[N["g1"]][0]["user_id"]})
    assert (r.status_code, r.json()["detail"]) == (409, people.REVIEW_ACCOUNT_NOT_SEATED), r.text[:200]
    #  W2 - the administrator's acts, each on each kind; nobody else has them
    for w in ("machine", "user"):
        for p in stops:
            assert client.post(p.replace("{username}", N["g1"]), headers=who[w]).status_code in (401, 403), (w, p)
    act = lambda n, what: client.post(f"/api/v1/qep/admin/accounts/{n}/{what}", headers=hd["adm"])  # noqa: E731
    for n in mine:
        for what in ("suspend", "unsuspend", "second-factor/reset"):
            assert act(n, what).status_code == 200, (n, what)
            assert reach(n)[0] == before[n][0] and kinds() == made, (n, what)
            if what == "suspend":
                assert client.get("/api/v1/auth/me", headers=itself[n]).status_code >= 400, n
        assert reach(n) == before[n], (n, "a restored account has other than what it had")
    #  past its expiry, a restore moves nothing and opens nothing
    users = core._load_users()
    users["g143-rv"][core.REVIEWER_ACCESS]["expires_at"] = "2026-01-01T00:00:00Z"
    core._save_users(users)
    for what in ("suspend", "unsuspend", "second-factor/reset"):
        assert act("g143-rv", what).status_code == 200
    a = core._load_users()["g143-rv"]
    assert a[core.REVIEWER_ACCESS]["expires_at"] == "2026-01-01T00:00:00Z" and not reach("g143-rv")[1]
    assert client.get("/api/v1/auth/me", headers=bearer["g143-rv"]).status_code == 401
    #  cancelled: no act of the administrator's gives it back, and a guardian's ends the child's
    assert client.post(f"/api/v1/auth/users/{N['g1']}/revoke", headers=hd["adm"]).status_code == 200
    for n in (N["g1"], N["c1"]):
        for what in ("suspend", "unsuspend", "second-factor/reset"):
            act(n, what)
        assert not reach(n)[1] and client.get("/api/v1/auth/me", headers=itself[n]).status_code >= 400, n
    assert core.access_revoked(core._load_users()[N["g1"]])
    assert client.post("/api/v1/auth/token", data={"username": N["g1"], "password": pw}).status_code == 403


# ── P6.13: a picture ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_g143_p613_a_picture_is_taken_and_said_not_read_and_nothing_is_described(client):
    """P6.13 ACCEPT (ledger v16 R2.13: images could not be brought to a journey). I1 each picture kind, by its bytes
    and whatever its name, is "received, not read" with the reason, no text and no facts; I2 the engines say no vision
    engine is installed; I3 a table or a text that starts with a picture's letters is still read; I4 the control
    offers pictures (rendered: DescribeMedia.test.tsx)."""
    from agentic_core.describe import media
    url = "/api/v1/describe/"
    for data, name, kind in ((b"\x89PNG\r\n\x1a\n" + bytes(20), "a.png", "png"), (b"\xff\xd8\xff\xe0" + bytes(20), "a.jpg", "jpeg"),
                             (b"GIF89a" + bytes(20), "a.gif", "gif"), (b"RIFF" + bytes(4) + b"WEBPVP8 " + bytes(9), "a", "webp"),
                             (b"BM" + bytes(30), "a.bmp", "bmp"), (b"II*\x00" + bytes(20), "a.tif", "tiff"),
                             (bytes(3) + b"\x18ftypheic" + bytes(16), "a.heic", "heic"), (b"\x89PNG\r\n\x1a\n" + bytes(9), "a.csv", "png")):
        r = client.post(url + "file", files={"file": (name, data, "application/octet-stream")})
        assert r.status_code == 200, r.text[:200]
        j = r.json()
        assert (j["medium"], j["kind"], j["state"], j["text"], j["facts"], j["read_by"]) == (
            "image", kind, media.NOT_READ, None, {}, None), (name, j)
        assert j["said"] == media.IMAGE_SAID and j["never_executed"] is True and j["kept"] is False, j
    e = client.get(url + "engines").json()
    assert "image" in e["media"] and [x["state"] for x in e["engines"]["image"]] == ["not installed"], e["media"]
    for data, name in ((b"BMI,name\n" + b"22,made-up\n", "bm.csv"), (b"GIF,n\n1,2\n", "g.csv")):
        assert client.post(url + "file", files={"file": (name, data, "text/csv")}).json()["state"] == "read", name
    assert "'image/*'" in _src("apps/workstation-superapp/src/components/DescribeMedia.tsx")


# ── P6.14: the phase's closing records ───────────────────────────────────────────────────────────────────────────────
def test_g143_p614_the_phases_records_say_what_the_tree_holds_now():
    """P6.14 clause 4: X1-X20 re-stated. After the phase's last round no form is stated "to build" or waiting on a round
    that has landed; each form stated built names a hold the register holds as built; the renderings are fresh."""
    import subprocess
    rec = json.loads(_src("docs/P6_RECORDS.json"))
    holds = {h["id"]: h for h in json.loads(_src("docs/HOLDS_REGISTER.json"))["holds"]}
    for x in rec["forbidden_forms"]:
        assert "TO BUILD" not in x["decision"] and "not landed" not in x["decision"], x
        if x["decision"].startswith("BUILT"):
            assert holds[x["hold"]]["built"] is True and holds[x["hold"]]["released_on"] is None, x
    r = subprocess.run([sys.executable, str(ROOT / "scripts/render_vision_carried.py"), "--check"], capture_output=True,
                       text=True, cwd=str(ROOT))
    assert r.returncode == 0, r.stdout + r.stderr
