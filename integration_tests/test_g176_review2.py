"""G176, review 2 - the person's journey and the words (FU-3489), and the fund's words on every page that speaks of it
(FU-3488). The routes are driven on the test's own store; every word and address is made up; nothing connects outward.

Guards (test_g176_r2_):
 a_lost_key            the page says nobody makes another key, what to do instead, and an administrator is told not to move an answer across
 the_regulator         no page says more of the regulator than the register's row holds, and none says there is no regulator for data
 danger_first          an administrator's list opens with the line to call 999, and a child reads the child's own words
 fund_not_offered      each page that reads the fund says it is offered to nobody; no page's words invite anybody's money
"""
from __future__ import annotations

import re

from test_g176_data_complaints import APP, AT, ROOT, _make, _w1905_setup, client, fresh  # noqa: F401

NOT_OFFERED = "It is not offered to anyone. No real money goes in or comes out, and no return is promised."
#  words that ask for a person's money or say what it would bring. No page has them, and there is no list of exceptions
INVITES = re.compile(r"\b(guaranteed (returns?|income|profits?)|dividends?|shareholders?|buy (a )?shares?|rate of return|"
                     r"put (your |real )?money in(to)?|grow your (money|wealth|savings)|make money|your returns?|"
                     r"returns? (on|of) (your|capital|investment)|earn (money|interest|a return|up to|\d))\b", re.I)


def test_g176_r2_a_lost_key_has_an_honest_safe_answer(client, fresh, monkeypatch, tmp_path):
    from agentic_core.api import data_complaints as api
    #  the list is an administrator's, and nobody's with sign-in off (review 1)
    _mods, _n, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    a = client.get(f"{AT}/about").json()
    for part in ("nobody can give you another", "does not show who is asking", "make a new complaint", "a new key"):
        assert part in a["lost_key"], part
    assert "You can write for someone else" in a["words_said"]
    first = " ".join(client.get(AT, headers=H["adm"]).json()["first"])
    assert "A reference does not prove who is asking" in first and "do not repeat what the old one said" in first
    #  nothing but the key opens it: no route makes another
    m = _make(client)
    routes = {r.path for r in api.router.routes}
    assert not [p for p in routes if re.search(r"key|resend|recover", p)], routes
    assert client.post(f"{AT}/read", json={"reference": m["reference"], "key": ""}).status_code == 404
    page = (APP / "pages/DataComplaint.tsx").read_text(encoding="utf-8")
    assert "{about.lost_key}" in page and "read.state === 'removed'" in page


def test_g176_r2_the_regulator_is_said_as_the_register_holds_it(client, fresh):
    from agentic_core.api import where_help
    said = client.get(f"{AT}/about").json()["regulator"]["said"]
    assert "we have not read its page about complaints" in said and "not a complaint form" in said
    assert not re.search(r"\b(right|entitled|you (may|can|must) (also )?(go|complain)|by law|within)\b", said, re.I), said
    #  the help page and the Law page said that no regulator handles complaints about this platform at all
    for text in (where_help.TO_COMPLAIN, (ROOT / "agentic_core/legal/expectations.py").read_text(encoding="utf-8")):
        assert not re.search(r"complaints about it\b", re.sub(r'"\s*\n\s*"', "", text))
    assert "/data-complaint" in where_help.TO_COMPLAIN


def test_g176_r2_danger_comes_first_for_an_administrator_and_a_child(client, fresh, monkeypatch, tmp_path):
    _mods, _n, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    from agentic_core.api import care
    from agentic_core.auth import child_accounts
    first = client.get(AT, headers=H["adm"]).json()["first"]
    assert first[0].startswith(care.RISK_URGENT) and care.childrens_route() in first[1]
    inbox = (APP / "components/DataComplaintsInbox.tsx").read_text(encoding="utf-8")
    assert 0 < inbox.index("listed.first.map") < inbox.index("listed.complaints.map")
    child = client.get(f"{AT}/about").json()["first"]["if_you_are_a_child"]
    assert all(line in child for line in child_accounts.URGENT)


def _invites(rel_text):
    out = []
    for rel, text in rel_text:
        body = re.sub(r"/\*.*?\*/", lambda x: "\n" * x.group().count("\n"), text, flags=re.S)
        for line in body.splitlines():
            line = re.sub(r"(?<!:)//.*$", "", line)
            if INVITES.search(line):
                out.append((rel, line.strip()))
    return out


def _silent(rel_text):
    """The pages that read the fund's own routes and do not say that it is offered to nobody."""
    return [rel for rel, text in rel_text if "/api/v1/fund/" in text and NOT_OFFERED not in text]


def test_g176_r2_fund_is_offered_to_nobody_on_every_page_that_reads_it():
    files = [(p.relative_to(APP).as_posix(), p.read_text(encoding="utf-8")) for p in sorted(APP.rglob("*.ts*"))
             if ".test." not in p.name]
    files += [(p.name, p.read_text(encoding="utf-8")) for p in sorted((APP / "locales").glob("*.json"))]
    reads = [rel for rel, text in files if "/api/v1/fund/" in text]
    assert {"pages/enterprise/CapitalDashboard.tsx", "pages/profile/Wallet.tsx"} <= set(reads), reads
    assert not _silent(files), _silent(files)
    assert not _invites(files), _invites(files)
    #  a new page is caught by either reader
    assert _silent([("new", "apiJson('/api/v1/fund/status')")]) == ["new"]
    for line in ("Earn 8% a year", "Put your money into the fund", "Guaranteed returns", "Buy shares today", "Dividends"):
        assert _invites([("new", f"<p>{line}</p>")]), line
