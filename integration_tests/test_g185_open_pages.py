"""G185 - WHAT A BROWSER MAY SEND ON, WHAT IT KEEPS, AND WHAT IS HARD TO USE, SAID TO ANYONE (FU-9600, FU-9601, FU-9602).

  test_fu9600_  every page file that opens the browser's speech engines is on the record and says beside its control where
                the voice or the words may go; a planted one is found; nothing calls the browser's engine in-house;
  test_fu9601_  every item measured as kept in the browser has words, and the page's list is that list;
  test_fu9602_  the accessibility page's statements are the checks' own; a report asks for no account, is bounded, names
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


# ── FU-9600: the browser's speech engines ───────────────────────────────────────────────────────────────────────────
def test_fu9600_the_tree_holds_no_speech_opener_off_the_record():
    from agentic_core import privacy_facts as PF
    assert PF.speech_findings(ROOT) == []
    d = _facts()["facts"]["browser_speech"]
    assert d == PF.browser_speech(ROOT)
    assert d["named_by"] == [f"{SRC}/lib/browserSpeech.ts"] and len(d["voice_to_words"]) == len(d["words_to_voice"]) == 2
    said = d["said_beside_the_control"]
    for name in ("HEARD_ELSEWHERE", "READ_ELSEWHERE"):
        assert "may send" in said[name] and "the company that makes it, perhaps in another country" in said[name]
    assert not re.search(r"in-house|private|never leaves|on our", " ".join(said.values()), re.I)


def test_fu9600_a_planted_opener_and_a_silent_control_are_each_found(tmp_path):
    from agentic_core import privacy_facts as PF
    shutil.copytree(ROOT / SRC, tmp_path / SRC, ignore=lambda d, n: [x for x in n if ".test." in x or x.endswith(".json")])
    assert PF.speech_findings(tmp_path) == []
    new = tmp_path / SRC / "pages" / "New.tsx"
    for planted, why in (("const S = (window as any).webkitSpeechRecognition;", "names the browser's speech engine itself"),
                         ("window['speechSynthesis'].speak(u);", "names the browser's speech engine itself"),
                         ("const r = openRecogniser('en-GB', false);", "opens the browser's voice into words and is not"),
                         ("readAloud(text, { deviceOnly: false });", "opens the browser's words into voice and is not")):
        new.write_text(planted, encoding="utf-8")
        assert [f for f in PF.speech_findings(tmp_path) if "New.tsx" in f and why in f], planted
    new.unlink()
    button = tmp_path / SRC / "components/DictateButton.tsx"
    whole = button.read_text(encoding="utf-8")
    button.write_text(whole.replace("{onDevice ? HEARD_ON_DEVICE : HEARD_ELSEWHERE}", ""), encoding="utf-8")
    assert any("does not show where" in f for f in PF.speech_findings(tmp_path))
    button.write_text(whole, encoding="utf-8")
    lib = tmp_path / SRC / "lib/browserSpeech.ts"
    lib.write_text(lib.read_text(encoding="utf-8").replace("'/care', ", ""), encoding="utf-8")
    assert PF.speech_findings(tmp_path) == ["/care is not closed to the browser's recogniser"]


def test_fu9600_nothing_calls_the_browsers_engine_in_house_and_the_outside_parties_name_its_maker():
    files = [p for p in (ROOT / SRC).rglob("*.ts*") if ".test." not in p.name] + [ROOT / "agentic_core/avatars/api.py"]
    for p in files:
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"browser-native[^\n]{0,40}in-house|in-house[^\n]{0,40}browser-native|IN-HOUSE voice|"
                             r"browser's [^\n]{0,40}(?:is|as) the in-house", text), p
    assert "The maker of the person's browser" in _text("docs/compliance/PROCESSORS_AND_DPO_QUESTIONS_DRAFT.md")
    #  a closed page or subject opens neither, and the outside voice does not stand in for the browser's there
    hook = _text(f"{SRC}/hooks/useAvatarSession.ts")
    assert hook.index("if (deviceOnly) { setNotice(READ_NOT_HERE); return; }") < hook.index("axios.post('/api/v1/avatar/speak'")
    cockpit = _text(f"{SRC}/pages/enterprise/VSBCockpit.tsx")
    assert "if (!canHear || voiceClosed) return;" in cockpit and "{canHear && !voiceClosed && (" in cockpit
    for page in ("components/DomainTool.tsx", "pages/enterprise/VSBCockpit.tsx", "pages/synthesis/GenesisJourney.tsx"):
        uses = re.findall(r"<DictateButton\b[^>]*", _text(f"{SRC}/{page}"))
        assert uses and all("subject={" in u for u in uses), page


# ── FU-9601: what this browser keeps ────────────────────────────────────────────────────────────────────────────────
def test_fu9601_every_item_kept_has_words_and_the_page_draws_that_list(capsys):
    from agentic_core import kept_here as K
    facts = _facts()
    assert K.findings(facts) == [] and K.main(["--check"]) == 0
    page = _text(K.OUT)
    for kind, name in K.kept(facts):
        assert json.dumps(name) in page, (kind, name)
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


def test_fu9601_the_two_pages_are_open_and_every_sign_out_clears_the_genesis_memory():
    auth = _text(f"{SRC}/lib/auth.ts")
    assert "export const OPEN_PAGES = ['/kept-in-your-browser', '/accessibility'];" in auth
    go = auth[auth.index("export function goToSignIn"):]
    assert go.index("if (openPage(window.location.pathname)) return;") < go.index("clearToken();")
    assert "forgetGenesisAtSignOut(); clearToken(); window.location" in _text(f"{SRC}/components/layout/Sidebar.tsx")
    assert "forgetGenesisAtSignOut(); clearToken(); setWho" in _text(f"{SRC}/pages/Login.tsx")
    assert "sign-out-everywhere', { method: 'POST' })); forgetGenesisAtSignOut(); }" in _text(f"{SRC}/components/SecurityPanel.tsx")


# ── FU-9602: accessibility ──────────────────────────────────────────────────────────────────────────────────────────
def test_fu9602_the_page_says_what_the_checks_say_and_an_open_finding_cannot_go_unsaid(tmp_path):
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


def test_fu9602_a_report_needs_no_account_names_nobody_and_gives_a_dated_receipt(reports):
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


def test_fu9602_the_door_is_bounded_and_nothing_refused_is_kept(reports, monkeypatch):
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


def test_fu9602_the_module_sends_nothing_and_asks_no_model():
    import ast
    tree = ast.parse(_text("agentic_core/api/accessibility.py"))
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not {m for m in names if re.search(r"http|requests|smtp|socket|urllib|agentic_core\.ai|gateway|notif", m)}, names


def test_fu9602_the_trial_by_disabled_people_stays_the_owners():
    row = next(i for i in json.loads(_text("docs/FOLLOWUPS.json"))["items"]
               if i["title"].startswith("OWNER: arrange a trial of the platform by disabled people"))
    assert row["owner_gated"] is True and row["slot"] == "OWNER"
    if row["status"] == "open":
        for doc in ("docs/FABLE_DELIVERY_PROMPT.md", "docs/RESUME_ON_MY_MACHINE.md"):
            assert row["id"] in _text(doc), doc
