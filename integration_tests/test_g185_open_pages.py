"""G185 - WHAT A BROWSER KEEPS, AND WHAT IS HARD TO USE, SAID TO ANYONE (FU-3513, FU-3514; the browser's speech engines are
test_g185_browser_speech.py's).

  test_fu3513_  every item measured as kept in the browser has words, and the page's list is that list;
  test_fu3514_  the accessibility page's statements are the checks' own; a report asks for no account, is bounded, names
                nobody, is read only by an administrator, and waits on the one list.
Made-up accounts and words. Nothing connects outward."""
from __future__ import annotations

import copy
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from integration_tests.test_mvp_spine import client  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
SRC = "apps/workstation-superapp/src"
REPORTS = "/api/v1/support/accessibility-reports"


def _text(rel):
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def _facts():
    return json.loads(_text("docs/PRIVACY_FACTS.json"))


# ── FU-3513: what this browser keeps ────────────────────────────────────────────────────────────────────────────────
def test_fu3513_every_item_kept_has_words_and_the_page_draws_that_list(capsys):
    from agentic_core import kept_here as K
    facts = _facts()
    assert K.findings(facts) == [] and K.main(["--check"]) == 0
    page = _text(K.OUT)
    for kind, name in K.kept(facts):
        #  review 2 - a worker is listed by what it is, never by its script, which lib/offlinePack.ts alone names (test_w1776)
        key = K.WORKERS[name] if kind == "service_workers" else name
        row = f'"kind": {json.dumps(kind)},\n    "key": {json.dumps(key)},\n    "name": {json.dumps(K.WORDS[(kind, name)][0])},'
        assert row in page, (kind, name)
    for part, item in (("localStorage", {"key": "made:up", "written_by": ["x"]}), ("caches", {"name": "made-up", "opened_by": ["x"]})):
        more = copy.deepcopy(facts)
        more["facts"]["kept_in_the_browser"][part].append(item)
        assert [f for f in K.findings(more) if "made" in f and "has no words" in f], part
    less = copy.deepcopy(facts)
    gone = less["facts"]["kept_in_the_browser"]["localStorage"].pop()["key"]
    assert K.findings(less) == [f"localStorage {gone}: has words and is not kept"]
    words = " ".join(" ".join(w) for w in K.WORDS.values()) + _text(f"{SRC}/pages/KeptHere.tsx")
    assert not re.search(r"\b(?:the law|legal|lawful|exempt|consent|strictly necessary|GDPR|PECR)\b", words.split("import React")[0], re.I)
    capsys.readouterr()


def test_fu3513_a_way_of_keeping_the_facts_cannot_read_is_found(tmp_path):
    """Review 1 - a key written by anything but the plain call was in no fact, so the page did not list it and no check was
    red: each such way, planted in a copy, is a finding."""
    from agentic_core import privacy_facts as PF
    assert PF.storage_findings(ROOT) == []
    shutil.copytree(ROOT / SRC, tmp_path / SRC, ignore=lambda d, n: [x for x in n if ".test." in x or x.endswith(".json")])
    (tmp_path / "packages/ui/src").mkdir(parents=True)
    assert PF.storage_findings(tmp_path) == []
    new, pack = tmp_path / SRC / "lib/newThing.ts", tmp_path / "packages/ui/src/New.tsx"
    for at, planted in ((new, "localStorage['made-up'] = '1';"), (new, "window.localStorage.madeUp = '1';"),
                        (new, "const s = sessionStorage; s.setItem('made-up', '1');"), (new, "window['localStorage'].setItem('made-up', '1');"),
                        (new, "document.cookie = 'made-up=1';"), (new, "import { persist } from 'zustand/middleware';"),
                        (new, "const d = window.indexedDB; d.open('made-up');"), (new, "const r = await navigator.storage.getDirectory();"),
                        (tmp_path / SRC / "lib/newThing.js", "localStorage.setItem('made-up', '1');"),
                        (pack, "localStorage.setItem('made-up', '1');")):
        at.write_text(planted, encoding="utf-8")
        assert [f for f in PF.storage_findings(tmp_path) if "New.tsx" in f or "newThing" in f], planted
        at.unlink()
    new.write_text("// localStorage['made-up'] in a comment\nexport const a = typeof localStorage;", encoding="utf-8")
    assert PF.storage_findings(tmp_path) == []


def test_fu3513_the_two_pages_are_open_and_every_sign_out_clears_the_genesis_memory():
    auth = _text(f"{SRC}/lib/auth.ts")
    assert "export const OPEN_PAGES = ['/kept-in-your-browser', '/accessibility'];" in auth
    go = auth[auth.index("export function goToSignIn"):]
    assert go.index("if (openPage(window.location.pathname)) return;") < go.index("clearToken();")
    assert "forgetGenesisAtSignOut(); clearToken(); window.location" in _text(f"{SRC}/components/layout/Sidebar.tsx")
    assert "forgetGenesisAtSignOut(); clearToken(); setWho" in _text(f"{SRC}/pages/Login.tsx")
    assert "sign-out-everywhere', { method: 'POST' })); forgetGenesisAtSignOut(); }" in _text(f"{SRC}/components/SecurityPanel.tsx")


# ── FU-3514: accessibility ──────────────────────────────────────────────────────────────────────────────────────────
def test_fu3514_the_page_says_what_the_checks_say_and_an_open_finding_cannot_go_unsaid(tmp_path):
    from agentic_core import accessibility_page as A
    assert A.findings(ROOT) == [] and A.main(["--check"]) == 0
    text = _text(A.OUT)
    assert not re.search(r"WCAG|complian|conform|meets the standard", text, re.I)
    for rel in {k[2] for k in A.KNOWN} | {A.SMOKE, A.AXE, A.PAGES, "docs/CONTRAST_CENSUS.json", "docs/APPEARANCE_CENSUS.json"}:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    assert A.findings(tmp_path) == []
    reg = json.loads((tmp_path / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    reg["items"].append({"id": "FU-1", "status": "open", "files": [A.SMOKE], "title": "x",
                         "why": '`appearance smoke: axe /law dark 375 "label #q"`'})
    (tmp_path / "docs/FOLLOWUPS.json").write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")
    assert A.findings(tmp_path) == ["FU-1 is an open finding of the checks and the page has no words for it"]
    smoke = (tmp_path / A.SMOKE).read_text(encoding="utf-8").replace("three presses of Tab", "every press of Tab")
    (tmp_path / A.SMOKE).write_text(smoke, encoding="utf-8")
    assert any("three presses of Tab" in f for f in A.findings(tmp_path))


@pytest.fixture
def reports(client, monkeypatch, tmp_path):  # noqa: F811
    """The reports' store in its own folder, sign-in on, an administrator and a person."""
    from agentic_core.api import accessibility as AX
    from agentic_core.auth import core
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setattr(AX, "STORE", tmp_path / "accessibility_reports.json")
    AX._from.clear()
    users = core._load_users()
    before = json.dumps(users)
    H = {}
    for k, role in (("adm", "admin"), ("one", "user")):
        users[f"g185-{k}"] = {"user_id": f"g185-{k}-id-0001", "username": f"g185-{k}", "role": role, "api_keys": [],
                              "hashed_password": core._pwd_ctx.hash("pw12345678"), "created_at": "2026-11-15T00:00:00Z"}
    core._save_users(users)
    for k in ("adm", "one"):
        r = client.post("/api/v1/auth/token", data={"username": f"g185-{k}", "password": "pw12345678"})
        assert r.status_code == 200, r.text
        H[k] = {"Authorization": "Bearer " + r.json()["access_token"]}
    yield client, H, AX
    AX._from.clear()
    core._save_users(json.loads(before))


BODY = {"about": "barrier", "words": "The made-up menu cannot be reached", "page": "/law", "reply_to": "a made-up way"}


def test_fu3514_a_report_needs_no_account_names_nobody_and_gives_a_dated_receipt(reports):
    c, H, AX = reports
    r = c.post(REPORTS, json=BODY)
    assert r.status_code == 201, r.text
    got = r.json()
    assert re.fullmatch(r"AR-[0-9A-F]{12}", got["receipt"]) and got["kept_at"][:10] == datetime.now(timezone.utc).strftime("%Y-%m-%d")
    assert "Nothing was sent anywhere" in got["said"] and got["reply_said"] == AX.REPLY_SAID
    signed = c.post(REPORTS, json={**BODY, "reply_to": ""}, headers=H["one"])
    assert signed.json()["reply_said"] == AX.NO_REPLY_SAID
    kept = json.loads(AX.STORE.read_text(encoding="utf-8"))
    assert len(kept) == 2 and set(kept[0]) == {"id", "about", "words", "page", "reply_to", "left_at", "state"}
    assert "g185" not in json.dumps(kept) and "testclient" not in json.dumps(kept)
    #  only an administrator reads or closes one; closing removes the way to reply and keeps the rest
    for h, code in (({}, 401), (H["one"], 403)):
        assert c.get(REPORTS, headers=h).status_code == code
        assert c.post(f"{REPORTS}/{got['receipt']}/answered", headers=h).status_code == code
    assert c.get(REPORTS, headers=H["adm"]).json()["waiting"] == 2
    wait = [i for i in c.get("/api/v1/waiting", headers=H["adm"]).json()["items"] if i["source"] == "accessibility"]
    assert {i["ref"] for i in wait} == {k["id"] for k in kept} and BODY["words"] not in json.dumps(wait)
    assert not [i for i in c.get("/api/v1/waiting", headers=H["one"]).json()["items"] if i["source"] == "accessibility"]
    done = c.post(f"{REPORTS}/{got['receipt']}/answered", headers=H["adm"]).json()
    assert done["state"] == AX.ANSWERED and done["reply_to"] == "" and done["words"] == BODY["words"]
    assert c.get(REPORTS, headers=H["adm"]).json()["waiting"] == 1
    assert c.post(f"{REPORTS}/AR-NONE/answered", headers=H["adm"]).status_code == 404


def test_fu3514_the_door_is_bounded_and_nothing_refused_is_kept(reports, monkeypatch):
    c, H, AX = reports
    n = lambda: len(json.loads(AX.STORE.read_text(encoding="utf-8"))) if AX.STORE.exists() else 0  # noqa: E731
    for bad in ({**BODY, "about": "advert"}, {**BODY, "words": "  \u202e "}, {**BODY, "words": "x" * (AX.WORDS_MOST + 1)},
                {**BODY, "page": "x" * (AX.PAGE_MOST + 1)}, {**BODY, "reply_to": "x" * (AX.REPLY_MOST + 1)},
                {**BODY, "file": "x"}, {"about": "barrier"}):
        assert c.post(REPORTS, json=bad).status_code == 422
    assert n() == 0
    for _ in range(AX.PER_ADDRESS):
        assert c.post(REPORTS, json=BODY).status_code == 201
    over = c.post(REPORTS, json=BODY, headers={"X-Forwarded-For": "203.0.113.9"})        # a written header buys nothing
    assert over.status_code == 429 and int(over.headers["Retry-After"]) > 0 and n() == AX.PER_ADDRESS
    #  everyone together: a day's worth, read from the store, so a restart does not open the door again
    AX._from.clear()
    row = json.loads(AX.STORE.read_text(encoding="utf-8"))[0]
    AX.STORE.write_text(json.dumps([{**row, "id": f"AR-{i}"} for i in range(AX.PER_DAY)]), encoding="utf-8")
    assert c.post(REPORTS, json=BODY).status_code == 429 and n() == AX.PER_DAY
    AX.STORE.write_text(json.dumps([{**row, "left_at": "torn"}] * AX.PER_DAY), encoding="utf-8")     # no time read: counted
    assert c.post(REPORTS, json=BODY).status_code == 429 and n() == AX.PER_DAY
    old = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    AX.STORE.write_text(json.dumps([{**row, "id": f"AR-{i}", "left_at": old} for i in range(AX.MOST_OPEN)]), encoding="utf-8")
    full = c.post(REPORTS, json=BODY)
    assert full.status_code == 503 and "Nothing was kept" in full.json()["detail"] and n() == AX.MOST_OPEN
    #  a store that cannot be read is refused and left as it is, and is never shown as empty
    AX.STORE.write_text("{torn", encoding="utf-8")
    assert c.post(REPORTS, json=BODY).status_code == 503 and AX.STORE.read_text(encoding="utf-8") == "{torn"
    assert c.get(REPORTS, headers=H["adm"]).status_code == 503


def test_fu3514_one_sender_cannot_use_up_everybodys_room(reports, monkeypatch):
    """Review 1 - 3 an hour from one address was 72 a day, and 40 closed the form for everyone. Two days of asking at every
    chance from one place leave the form open to the next person; the count holds no address and no account; and people
    signed in keep a room of their own when a crowd has used the rest."""
    from starlette.requests import Request
    c, H, AX = reports
    now = [1000.0]
    monkeypatch.setattr(AX.time, "monotonic", lambda: now[0])

    def ask(host, headers=()):
        AX.leave_a_report(AX.Report(**BODY), Request({"type": "http", "headers": list(headers), "client": (host, 1)}))

    def tried(host):
        try:
            ask(host)
            return 1
        except AX.HTTPException as e:
            assert e.status_code == 429 and AX.OTHER_WAY in e.detail and int(e.headers["Retry-After"]) > 0
            return 0
    kept = sum(tried("203.0.113.9") for hour in range(24) for _ in range(4) if now.__setitem__(0, 1000.0 + hour * 3601) or True)
    assert kept == AX.SENDER_A_DAY and AX.SENDER_A_DAY * 5 <= AX.PER_DAY - AX.FOR_SIGNED_IN
    #  one customer's whole IPv6 range is one sender for the day, however many of its networks it writes from
    assert sum(tried(f"2001:db8:1:{n:x}::1") for n in range(30)) == AX.SENDER_A_DAY
    assert tried("198.51.100.7") == 1                               # and the next person is let in
    #  review 2 - with its colon: a digest is random, and now and then holds the four figures 2001 by chance
    assert not re.search(r"203\.0|2001:|198\.51", json.dumps(AX._from)) and all(re.fullmatch(r"[0-9a-f]{32}", k) for k in AX._from)
    #  the open room full: nobody not signed in, and still somebody signed in, who has their own count
    row = json.loads(AX.STORE.read_text(encoding="utf-8"))[0]
    AX.STORE.write_text(json.dumps([{**row, "id": f"AR-{i}"} for i in range(AX.PER_DAY - AX.FOR_SIGNED_IN)]), encoding="utf-8")
    assert tried("192.0.2.44") == 0
    r = c.post(REPORTS, json=BODY, headers=H["one"])
    assert r.status_code == 201 and "g185" not in AX.STORE.read_text(encoding="utf-8") + json.dumps(AX._from)
    #  a day later the same place is let in again, and what is past is forgotten
    now[0] += AX.DAY_S + 3601 * 24
    AX.STORE.write_text("[]", encoding="utf-8")
    assert tried("203.0.113.9") == 1 and len(AX._from) == 2


def test_fu3514_what_a_report_says_of_a_person_can_be_removed_for_good_by_its_number_typed_back(reports):
    """Review 1 - a report may hold another person's details, and nothing removed them."""
    c, H, AX = reports
    n = c.post(REPORTS, json={**BODY, "words": "made-up words about another person"}).json()["receipt"]
    at = f"{REPORTS}/{n}/answered"
    assert c.post(at, json={"remove_words": n}, headers=H["one"]).status_code == 403
    assert c.post(at, json={"remove_words": "yes"}, headers=H["adm"]).status_code == 422
    assert "another person" in AX.STORE.read_text(encoding="utf-8")
    done = c.post(at, json={"remove_words": n}, headers=H["adm"]).json()
    assert (done["words"], done["page"], done["reply_to"], done["state"]) == ("", "", "", AX.ANSWERED) and done["words_removed_at"]
    assert "another person" not in AX.STORE.read_text(encoding="utf-8")


def test_fu3514_no_text_a_person_can_send_hides_the_reports_from_the_owner(reports):
    c, H, AX = reports
    for raw in ('"a \\ud800 b c"', '"<script>x</script>"', '"a \\u0000\\u2028 b c"'):
        for field in ("words", "page", "reply_to"):                      # the join: each field a person can fill
            AX._from.clear()
            n = len(c.get(REPORTS, headers=H["adm"]).json()["reports"])
            rest = "" if field == "words" else '"words": "a b c", '
            sent = c.post(REPORTS, content='{"about": "barrier", ' + rest + f'"{field}": {raw}' + '}', headers={"content-type": "application/json"})
            got = c.get(REPORTS, headers=H["adm"])
            assert sent.status_code == 201 and got.status_code == 200 and len(got.json()["reports"]) == n + 1, (raw, field)
    #  and a row kept some other way, holding half a character, hides none of them either
    rows = json.loads(AX.STORE.read_text(encoding="utf-8"))
    AX.STORE.write_text(json.dumps([*rows, {**rows[0], "id": "AR-HALF", "words": "a \ud800 b"}]), encoding="utf-8")
    got = c.get(REPORTS, headers=H["adm"])
    assert got.status_code == 200 and len(got.json()["reports"]) == len(rows) + 1


def test_fu3514_the_module_sends_nothing_and_asks_no_model():
    import ast
    tree = ast.parse(_text("agentic_core/api/accessibility.py"))
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not {m for m in names if re.search(r"http|requests|smtp|socket|urllib|agentic_core\.ai|gateway|notif", m)}, names


def test_fu3514_the_trial_by_disabled_people_stays_the_owners():
    row = next(i for i in json.loads(_text("docs/FOLLOWUPS.json"))["items"]
               if i["title"].startswith("OWNER: arrange a trial of the platform by disabled people"))
    assert row["owner_gated"] is True and row["slot"] == "OWNER"
    if row["status"] == "open":
        for doc in ("docs/FABLE_DELIVERY_PROMPT.md", "docs/RESUME_ON_MY_MACHINE.md"):
            assert row["id"] in _text(doc), doc


# ── review 2: the words, the way in, and the form ───────────────────────────────────────────────────────────────────
def test_fu3514_every_page_the_shell_draws_ends_with_the_two_open_pages_and_the_form_never_goes_dead_or_cuts_words():
    shell = _text(f"{SRC}/components/layout/Shell.tsx")
    #  the phone's shell and the wide one each end the page column with it, whoever is signed in
    #  (G194, FU-3582: the page is mounted once and stands in either tree at KeptPlace)
    assert len(re.findall(r"<KeptPlace kept=\{page\} />\n\s*<PageFoot />\n", shell)) == shell.count("<KeptPlace ") == 2
    assert shell.count("{children(activeTab)}") == 1
    foot = _text(f"{SRC}/components/layout/PageFoot.tsx")
    assert 'href="/accessibility"' in foot and 'href="/kept-in-your-browser"' in foot
    page = _text(f"{SRC}/pages/Accessibility.tsx")
    assert "maxLength=" not in page and not re.search(r"\sdisabled=\{", page)
    from agentic_core.api import accessibility as AX
    assert f"MOST = {{ words: {AX.WORDS_MOST}, page: {AX.PAGE_MOST}, reply: {AX.REPLY_MOST} }}" in page


def test_fu3514_the_page_quotes_no_count_that_goes_stale_and_says_when_it_is_not_itself_opened(tmp_path):
    from agentic_core import accessibility_page as A
    said = A.checked(ROOT)[0]
    assert not re.search(r"\b\d+ pages\b", said) and "Most of its pages are not opened by it" in said
    for rel in (A.SMOKE, A.AXE, A.PAGES, "docs/CONTRAST_CENSUS.json", "docs/APPEARANCE_CENSUS.json"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    smoke = _text(A.PAGES)
    listed = "\n  ['/accessibility'," in smoke
    assert ("This page is one of those not opened" in said) is not listed
    if not listed:
        (tmp_path / A.PAGES).write_text(smoke.replace("\nconst ROUTES = [\n", "\nconst ROUTES = [\n  ['/accessibility', ['Accessibility']],\n"),
                                        encoding="utf-8")
        assert "not opened. " not in A.checked(tmp_path)[0] and "This page" not in A.checked(tmp_path)[0]


def test_fu3514_a_short_window_scrolls_as_one_page_and_the_entitys_composer_wraps():
    """Seen in the browser (review 2): at 400% the page had 32 pixels of 256, and at 320 wide Send was past the edge."""
    css = _text(f"{SRC}/index.css")
    rule = css[css.index("@media (max-height: 560px), (max-height: 30em) {"):]    # G191 (W3535): and at large text
    assert ".ws-short-scrolls {\n    height: auto;" in rule and ".ws-short-scrolls > main {\n    flex: none;" in rule
    assert css.index("@tailwind utilities") < css.index(".ws-short-scrolls")          # after the classes it replaces
    shell = _text(f"{SRC}/components/layout/Shell.tsx")
    phone = shell[shell.index("  if (isMobile) {"):]
    assert phone.index('className="ws-short-scrolls ') < phone.index("<main ")
    #  and it opens at its top: the conversation moves its own list, never the page round it
    talk = _text(f"{SRC}/components/conversation/ConversationView.tsx")
    assert ".scrollIntoView" not in talk and "listRef.current?.scrollTo?.(" in talk
    row = _text(f"{SRC}/pages/enterprise/VSBCockpit.tsx").split('data-testid="cockpit-composer" ')[1]
    assert row.startswith('className="flex flex-wrap ') and "min-w-[12rem]" in row[:900]


def test_law_pages_buttons_are_read_while_they_wait_and_its_three_forms_wrap():
    """The join of G185 (2026-12-27): on /law, a button that waits for something was drawn at 40% of its colour, under the
    appearance check's contrast floor, and two of the three form buttons were cut off on a phone. A waiting button takes a
    colour of the theme, and the row wraps."""
    src = ROOT / "apps/workstation-superapp/src"
    names = ["StatutePanel", "TimeLimitPanel", "AgreementsPanel", "AssetsPanel", "WaitingPanel", "ChecklistsPanel", "LawKeptPanel",
             "MatterAssemblyPanel", "law/EquipmentPanel", "law/GuidancePanel", "law/JudgmentPanel", "law/PremisesPanel"]
    pages = [src / f"components/{n}.tsx" for n in names] + [src / "pages/domains/LawHub.tsx"]
    assert [p.name for p in pages if "disabled:opacity" in p.read_text(encoding="utf-8")] == []
    hub = pages[-1].read_text(encoding="utf-8")
    row = hub[hub.rindex("<div className=", 0, hub.index("setActiveTab('compliance')}")):]
    assert row.startswith('<div className="flex flex-wrap ')
