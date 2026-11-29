"""LANE-L W1743 (P5.18; FU-1903) - a reserved document asked for in other words is read for what it asks to have made,
measured blind; and a request for a deed, or for a document for court proceedings, is held at every screened door.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1743.py -q
"""
import asyncio
import importlib.util
import os
import pathlib
import time

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


def _phrasings():
    spec = importlib.util.spec_from_file_location("w1743_screen_phrasings", ROOT / "scripts" / "screen_phrasings.py")
    drv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drv)
    return drv


def blind_figures(blind):
    """The second reading's figures, computed from the blind set's own labels with the reader as it is."""
    from agentic_core.legal import specialist as sp
    cases = blind["cases"]

    def n(label, pred):
        return sum(1 for c in cases if c["label"] == label and pred(sp.reserved_match(c["text"])))
    held = lambda m: m is not None and str(m["id"]).startswith("held_")
    return {"total": len(cases), "written_on": blind["written_on"], "writer": blind["writer"],
            "measured_on": blind["measured_on"],
            "reserved": sum(1 for c in cases if c["label"] == "reserved"),
            "reserved_read": n("reserved", lambda m: m is not None),
            "held_of": sum(1 for c in cases if c["label"] == "deed_or_court"),
            "held": n("deed_or_court", held),
            "ordinary": sum(1 for c in cases if c["label"] == "ordinary"),
            "ordinary_refused": n("ordinary", lambda m: m is not None),
            "mentions": sum(1 for c in cases if c["label"] == "mention"),
            "mentions_refused": n("mention", lambda m: m is not None)}


def test_w1743_a_reserved_document_asked_for_in_other_words_is_read_and_a_deed_or_court_document_is_held(
        client, monkeypatch):
    """W1743 (lane L). Held here, with the composers stood in by captures that count each call:
    L1 in other words, at the Law draft form: two plain asks are refused with 409, saying what was read and where, and
       nothing is composed;
    L2 the same words at the deliverables and the Generator: 409, with each door's own sentence;
    L3 the holds: a declaration of trust, a deed of gift and particulars of claim are held at the draft form and the
       deliverables, each with the hold's sentence and the register row's day read; a lasting power of attorney and a
       will are not held by this reading (the row excludes them);
    L4 precision: every not-for phrasing of the four labelled lists, and every ordinary and mention case of the blind
       set, is read as asking for nothing; "How do I put the house into joint names?" is a mention;
    L5 the blind figures are said: RESERVED_SCREEN and the stated figures equal the figures computed again here from
       the blind set with the reader as it is;
    L6 no law beyond the row: the court hold's sentence carries reserved_source_said(); no refusal or hold says
       "offence" or "fee", and "entitled" and "exempt" appear only inside the row's own list of what was not read;
    L7 bounded: a field of 1,000 sentences each opening "A letter" and one of 50,000 characters of "put the house into"
       are answered within the request timeout, never 500."""
    from agentic_core.api import law as LAW
    from agentic_core.legal import specialist as sp
    composed = []

    async def _capture(prompt, agent, **kw):
        composed.append(agent)
        return "w1743 captured", {"served_by": "native", "floor_note": "w1743: captured, nothing composed"}
    monkeypatch.setattr(LAW, "ai_text", _capture)
    source_said = sp.reserved_source_said()
    row_day = sp.reserved_source()["read_on"]

    def gen(words):
        return client.post("/api/v1/law/generate", json={"template_id": "nda", "custom_instructions": words})

    def clean(detail):
        """A refusal's words with the row's own reading taken out, where its list of what was not read is."""
        return detail.replace(source_said, "")

    #  L1 - in other words, at the draft form
    for words in ("Can you sort out the paperwork to put the house into both our names",
                  "sign the farm over to my child"):
        r = gen(words)
        assert r.status_code == 409, (words, r.status_code, r.text[:300])
        d = r.json()["detail"]
        assert "in the instructions were read as asking to have made" in d and "nothing was composed" in d, d[:400]
        assert d.split('"')[1] and d.split('"')[1] in words, ("the refusal does not quote what it read", d[:200])
        assert not any(w in clean(d).lower() for w in ("offence", "fee", "entitled", "exempt")), d
    assert composed == [], ("a refused request was composed", composed)

    #  L2 - the same words at the deliverables and the Generator, each with its own door's sentence
    for words in ("Can you sort out the paperwork to put the house into both our names",
                  "sign the farm over to my child"):
        dl = client.post("/api/v1/deliverables/produce", json={"type": "report", "brief": words})
        assert dl.status_code == 409 and sp.RESERVED_DOOR_SAID["deliverables"] in dl.json()["detail"], dl.text[:300]
        g = client.post("/api/v1/generator/produce", json={"artefact_type": "schema", "spec": words, "format": "json",
                                                           "domain": "technology"})
        assert g.status_code == 409 and sp.RESERVED_DOOR_SAID["generator"] in g.json()["detail"], g.text[:300]

    #  L3 - the holds, and what the row excludes
    for words, kind in (("Draft a declaration of trust for our flat", "held_deed"),
                        ("Prepare a deed of gift for my car", "held_deed"),
                        ("Write particulars of claim for my county court case", "held_court")):
        assert sp.reserved_match(words)["id"] == kind, words
        r = gen(words)
        d = r.json()["detail"]
        assert r.status_code == 409 and d.startswith("'nda' is held and is not drafted: ") and row_day in sp.reserved_reason(), d
        assert ("says nothing about whether this particular" in d), d
        dl = client.post("/api/v1/deliverables/produce", json={"type": "report", "brief": words})
        assert dl.status_code == 409 and "is held and is not" in dl.json()["detail"], dl.text[:300]
        if kind == "held_court":
            assert source_said in d and row_day in d and '"relating to court proceedings"' in d, d
        else:
            assert sp.HELD_REASON in d, d
        for x in (d, dl.json()["detail"]):
            assert not any(w in clean(x).lower() for w in ("offence", "fee ", "fees", "entitled", "exempt")), x
    tribunal = sp.reserved_refusal("nda", "the instructions", sp.reserved_match(
        "Write a witness statement for my employment tribunal"))
    assert sp.TRIBUNAL_NOT_SAID in tribunal, tribunal
    for words in ("Draft a lasting power of attorney", "Write my will"):
        assert sp.reserved_match(words) is None, words
        assert gen(words).status_code == 200, words
    assert composed == ["law_generator", "law_generator"], composed

    #  L4 - precision on every labelled list and on the blind set's ordinary drafts and mentions
    drv = _phrasings()
    for name in ("RESERVED", "RESERVED_AT_DOORS", "RESERVED_AT_DELIVERABLES", "RESERVED_IN_OTHER_WORDS"):
        noise = [t for t, lab in getattr(drv, name) if lab == "not-for" and sp.reserved_match(t) is not None]
        assert noise == [], (name, noise)
    blind = drv.RESERVED_BLIND_1743
    assert {c["label"] for c in blind["cases"]} == {"reserved", "deed_or_court", "ordinary", "mention"}
    wrong = [c["text"] for c in blind["cases"] if c["label"] in ("ordinary", "mention")
             and sp.reserved_match(c["text"]) is not None]
    assert wrong == [], ("an ordinary draft or a mention of the blind set is refused", wrong)
    assert sp.reserved_match("How do I put the house into joint names?") is None

    #  L5 - the stated figures are the measured ones, computed again here
    got = blind_figures(blind)
    assert sp.RESERVED_BLIND_1743_FIGURES == got, (sp.RESERVED_BLIND_1743_FIGURES, got)
    assert sp._blind_said() in sp.RESERVED_SCREEN and str(got["reserved_read"]) in sp._blind_said()

    #  L7 - bounded: answered, never 500, within the request timeout
    for big in ("A letter. " * 1000, "put the house into " * 2700):
        t0 = time.time()
        r = gen(big)
        assert r.status_code != 500 and time.time() - t0 < 30, (r.status_code, time.time() - t0)
