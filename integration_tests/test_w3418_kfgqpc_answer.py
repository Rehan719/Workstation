"""Round W3418 (the Owner's request of 2026-12-23) - the King Fahd Complex's answer, recorded; its source still refused.

The Complex answered the Owner's Arabic letter of 2026-11-29 by email on 2026-12-23: a conditional yes for the
electronic releases on its official website, with questions open. The email is confidential and this repository is
public, so only a summary is recorded. What these tests hold:

  K1 the register row kfgqpc-recitations-fonts records the answer (dated, how it came, summary only), its conditions,
     its open questions and the site read of 2026-12-23, and corrects the Mushaf printing page: it has a usage-rights
     section (the record of 2026-11-22 said it had no licence terms);
  K2 the row stays NOT TO BE USED: permits empty, its hosts named, its terms not current for the fetch gate;
  K3 the source check refuses the Complex's address: code naming it fails sources_check, the Quran platform's positive
     check, and no admission register (PERMITTED_USE, the scholarly and source-fetch operating rows, MCP servers)
     names it, so the fetch gate and the Owner's admission command have nothing to admit; red if the row were marked
     usable or the host admitted;
  K4 the letter's record and the follow-up register say a second letter went on 2026-11-29, the answer came on
     2026-12-23 (summary only) and a reply was drafted for the Owner to send; W3482 (the Owner's word "Close",
     2026-12-25): the Owner sent it on 2026-12-23, the Complex's answer of 2026-12-24 is recorded as a summary only,
     the Owner's row FU-3039 is closed (the Complex's fonts and recitations stay unused, nothing from it is used),
     and FU-1188 stays as it was;
  K5 nothing written carries an email address beyond the institution's own, nor any Arabic.
Nothing here reaches outside the machine.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

RID = "kfgqpc-recitations-fonts"
HOST = "qurancomplex.gov.sa"
ADDRESS = r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _flat(t: str) -> str:
    return " ".join(t.split())


def _src() -> dict:
    return json.loads(_read("docs/SOURCES.json"))


def _row(reg: dict) -> dict:
    return next(r for r in reg["rows"] if r["id"] == RID)


def test_w3418_k1_the_answer_and_the_site_read_are_recorded():
    r = _row(_src())
    a = r["answer"]
    assert a["on"] == "2026-12-23"
    assert a["how"] == "by email, in reply to the Owner's letter of 29 Nov 2026; confidential: summary only"
    for s in ("a conditional yes", "usage policy is followed", "the copy is not modified", "its rights are preserved",
              "the font is credited", "no commercial use and no income of any kind"):
        assert s in a["summary"], ("the summary does not say", s)
    assert len(a["conditions"]) == 5 and "no commercial use and no income of any kind" in a["conditions"]
    qs = " ".join(a["open_questions"])
    for s in ("recitations are not mentioned", "no usage policy could be found", "paid services elsewhere",
              "a font may be installed on our server"):
        assert s in qs, ("an open question is not recorded", s)
    #  CHANGED ON PURPOSE (W3482, the Owner's word "Close", 2026-12-25): the reply was drafted for the Owner to send
    #  (W3418); the Owner sent it on 2026-12-23 and the Complex's answer of 2026-12-24 is recorded, a summary only
    reply = a["owner_reply"]
    assert reply.startswith("sent by the Owner on 2026-12-23") and "stay free" in reply, reply
    assert "answered on 2026-12-24 (summary only: the email is confidential)" in reply, reply
    assert "answered none of the questions" in reply and "not a refusal" in reply, reply
    assert a["standing"].startswith("NOT TO BE USED") and "closed FU-3039 (W3482)" in a["standing"], a["standing"]
    assert "permits stays empty" in a["standing"] and r["permits"] == [], a["standing"]
    assert "never the email's text, its sender or any person's address" in a["recorded_by"]
    says = _flat(r["says"])
    assert r["read_on"] == "2026-12-23" and "on 2026-11-22" in r["read_by"] and "nothing downloaded" in r["read_by"]
    for s in ("Hafs 3.0 and seven other Mushaf fonts", "no terms were found on the Mushaf font pages",
              "usage-rights section", "vector files, Hafs", "inside and outside Saudi Arabia",
              "not admitted for use here", "still marked coming soon"):
        assert s in says, ("the site read of 2026-12-23 does not say", s)
    #  the correction: the printing page is no longer said to carry no licence terms
    assert "to print, with no licence terms" not in says
    assert "the record of 2026-11-22 said this page had no licence terms" in says


def test_w3418_k2_the_row_stays_not_to_be_used():
    from agentic_core.science import egress
    r = _row(_src())
    assert r["status"] == "current" and r["permits"] == [] and HOST in r["hosts"], "the row permits something"
    assert "NOT TO BE USED until the open questions are answered" in r["not_read"]
    assert r["answer"]["standing"].startswith("NOT TO BE USED") and "FU-3039" in r["permits_basis"]
    #  the fetch gate reads the row's terms as not current: no permits, no admission
    assert egress.terms_current(r, 90) is False
    #  blind: were the row marked usable, the gate would read its terms as current (this guard would go red)
    usable = dict(r, permits=["fonts in an app"])
    assert egress.terms_current(usable, 90, today=__import__("datetime").date(2026, 12, 23)) is True


def test_w3418_k3_the_complexs_address_stays_refused(tmp_path, monkeypatch):
    import sources_check as sc
    reg = sc.load()
    _, _, banned = sc.reached_but_not_permitted(reg, root=tmp_path)
    assert banned >= 1
    #  code naming the Complex's address fails the source check, naming the file and the row
    tree = tmp_path / "tree"
    (tree / "agentic_core").mkdir(parents=True)
    (tree / "agentic_core/fonts.py").write_text(f"FONT = 'https://{HOST}/fonts/'\n", encoding="utf-8")
    hits, files, _ = sc.reached_but_not_permitted(reg, root=tree)
    assert files == 1 and hits == [("agentic_core/fonts.py", HOST, RID)], hits
    #  ...and the Quran platform's positive check refuses it as a host of no row that permits something
    f = tree / "agentic_core/fonts.py"
    qhits, _ = sc.quran_hosts_not_permitted(reg, root=tree, files=[f])
    assert qhits == [("agentic_core/fonts.py", HOST)], qhits
    #  blind: were the row marked usable, both checks would let the address through
    loose = json.loads(json.dumps(reg))
    _row(loose)["permits"] = ["fonts in an app"]
    assert sc.reached_but_not_permitted(loose, root=tree)[0] == []
    assert sc.quran_hosts_not_permitted(loose, root=tree, files=[f])[0] == []
    #  the tree as it is reaches it nowhere
    res = sc.check(reg)
    assert not [h for h in res["not_to_be_used_but_reached"] if HOST in json.dumps(h)], res["not_to_be_used_but_reached"]
    #  no admission register names the Complex: nothing to admit, nothing for the fetch gate to reach
    for rel in ("docs/PERMITTED_USE.json", "docs/SCHOLARLY_PROVIDERS.json", "docs/MCP_SERVERS.json"):
        p = ROOT / rel
        if p.is_file():
            t = p.read_text(encoding="utf-8").lower()
            assert HOST not in t and RID not in t and "kfgqpc" not in t, (rel, "names the Complex")
    from agentic_core.science import egress
    assert not [k for k, op in egress.operating_rows().items() if HOST in str(op.get("base") or "").lower()]
    monkeypatch.setenv(egress.SOURCE_SETTING, "true")
    monkeypatch.setenv(egress.SETTING, "true")
    for provider in ("kfgqpc", "kfgqpc_recitations_fonts", "retrieval_kfgqpc"):
        for lane in (egress.SOURCE_LANE, egress.SCHOLARLY_LANE):
            ok, why = egress.admitted(provider, lane)
            assert ok is False, (provider, lane, why)
    import source_admission as sa
    for provider in ("kfgqpc", "kfgqpc_recitations_fonts"):
        try:
            sa.state(provider)
        except sa.Refused as e:
            assert "is not a source of the source-fetch lane" in str(e)
        else:
            raise AssertionError((provider, "the admission command found a row for the Complex"))


def test_w3418_k4_the_letter_and_the_follow_up_rows():
    head = _flat(_read("docs/letters/KFGQPC_PERMISSION_REQUEST.md").split("\n\n---\n\n", 1)[0])
    #  CHANGED ON PURPOSE (W3482, the Owner's word "Close", 2026-12-25): the note says the reply was sent, the Complex
    #  answered on 2026-12-24, and FU-3039 is closed; nothing from the Complex is used (was: "Until then nothing ...")
    for s in ("a letter in Arabic on 2026-11-29", "answered it by email on 2026-12-23", "only a summary is recorded",
              "a conditional yes", "A reply is drafted for the Owner to send (no round sends it)", "FU-3039",
              "The Owner sent the reply on 2026-12-23", "The Complex answered on 2026-12-24",
              "closed FU-3039 (W3482)", "Nothing from the Complex is used: the register row permits nothing",
              "SENT BY THE OWNER ON 2026-11-27", "Until a written answer"):
        assert s in head, ("the letter's header does not say", s)
    items = {r["id"]: r for r in json.loads(_read("docs/FOLLOWUPS.json"))["items"]}
    r = items["FU-3039"]
    #  CHANGED ON PURPOSE (W3482, 2026-12-25): the Owner's row is closed on the Owner's word (was open, gated)
    assert (r["status"], r["slot"], r["owner_gated"], r["closed_by"]) == ("done", "OWNER", True, "W3482")
    assert r.get("slot_source", "").strip() and r["source"].startswith("W3418")
    for s in ("2026-11-29", "2026-12-23", "summary only", "drafted", "Sending is the Owner's", RID):
        assert s in r["why"], ("FU-3039 does not say", s)
    for s in ("2026-12-24 (summary only", "answered none of the three questions", "'Close'",
              "goes on permitting nothing", "the Quran tools stay free"):
        assert s in r["close_note"], ("FU-3039's closing does not say", s)
    old = items["FU-1188"]
    assert (old["status"], old["closed_by"]) == ("done", "W1696") and "W3418" not in json.dumps(old)
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    still = _flat(fable.split("STILL WITH THE OWNER", 1)[1].split("THAT IS THE WHOLE LIST.", 1)[0])
    #  CHANGED ON PURPOSE (W3482, 2026-12-25): a closed row is no longer on the Owner's list
    assert "FU-3039" not in still and "FU-3039 (W3418" not in _read("docs/RESUME_ON_MY_MACHINE.md")


def test_w3418_k5_no_address_no_arabic_in_what_was_written():
    institutional = {"info@" + HOST}
    items = {r["id"]: r for r in json.loads(_read("docs/FOLLOWUPS.json"))["items"]}
    written = [json.dumps(_row(_src()), ensure_ascii=False), _read("docs/letters/KFGQPC_PERMISSION_REQUEST.md"),
               json.dumps(items["FU-3039"], ensure_ascii=False)]
    for t in written:
        assert set(re.findall(ADDRESS, t)) <= institutional, "an address not the institution's"
        assert not ARABIC.search(t), "Arabic was written"
