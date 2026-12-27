"""G185 (FU-3512) - WHAT A BROWSER MAY SEND ON, SAID BEFORE IT IS PRESSED: every page file that opens the browser's speech
engines is on the record and says beside its control where the voice or the words may go; a planted one is found; the
pages of faith, children, care and law open neither; nothing calls the browser's engine in-house. Nothing connects
outward."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = "apps/workstation-superapp/src"


def _text(rel):
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def _facts():
    return json.loads(_text("docs/PRIVACY_FACTS.json"))


def test_fu3512_the_tree_holds_no_speech_opener_off_the_record():
    from agentic_core import privacy_facts as PF
    assert PF.speech_findings(ROOT) == []
    d = _facts()["facts"]["browser_speech"]
    assert d == PF.browser_speech(ROOT)
    assert d["named_by"] == [f"{SRC}/lib/browserSpeech.ts"] and len(d["voice_to_words"]) == len(d["words_to_voice"]) == 2
    said = d["said_beside_the_control"]
    for name in ("HEARD_ELSEWHERE", "READ_ELSEWHERE"):
        assert "may send" in said[name] and "the company that makes it, perhaps in another country" in said[name]
    assert not re.search(r"in-house|private|never leaves|on our", " ".join(said.values()), re.I)


def test_fu3512_a_planted_opener_and_a_silent_control_are_each_found(tmp_path):
    from agentic_core import privacy_facts as PF
    shutil.copytree(ROOT / SRC, tmp_path / SRC, ignore=lambda d, n: [x for x in n if ".test." in x or x.endswith(".json")])
    assert PF.speech_findings(tmp_path) == []
    new = tmp_path / SRC / "pages" / "New.tsx"
    for planted, why in (("const S = (window as any).webkitSpeechRecognition;", "names the browser's speech engine itself"),
                         ("window['speechSynthesis'].speak(u);", "names the browser's speech engine itself"),
                         ("const r = openRecogniser('en-GB');", "opens the browser's voice into words and is not"),
                         ("import { openRecogniser as listen } from '../lib/browserSpeech';", "opens the browser's voice into words and is not"),
                         ("readAloud(text, {});", "opens the browser's words into voice and is not")):
        new.write_text(planted, encoding="utf-8")
        assert [f for f in PF.speech_findings(tmp_path) if "New.tsx" in f and why in f], planted
    new.unlink()
    button = tmp_path / SRC / "components/DictateButton.tsx"
    whole = button.read_text(encoding="utf-8")
    button.write_text(whole.replace("{HEARD_ELSEWHERE}", ""), encoding="utf-8")
    assert any("does not show where" in f for f in PF.speech_findings(tmp_path))
    button.write_text(whole, encoding="utf-8")
    lib = tmp_path / SRC / "lib/browserSpeech.ts"
    #  review 1: asking the browser whether it hears on the device closed the whole page in Chromium without that service
    held = lib.read_text(encoding="utf-8")
    lib.write_text(held + "\nexport const ask = () => recogniserClass()!.available({ langs: ['en-GB'] });\n", encoding="utf-8")
    assert any("asks the browser whether it hears on the device" in f for f in PF.speech_findings(tmp_path))
    lib.write_text(held, encoding="utf-8")
    lib.write_text(lib.read_text(encoding="utf-8").replace("'/care', ", ""), encoding="utf-8")
    assert PF.speech_findings(tmp_path) == ["/care is not closed to the browser's recogniser"]


def test_fu3512_nothing_calls_the_browsers_engine_in_house_and_the_outside_parties_name_its_maker():
    files = [p for p in (ROOT / SRC).rglob("*.ts*") if ".test." not in p.name] + [ROOT / "agentic_core/avatars/api.py"]
    for p in files:
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"browser-native[^\n]{0,40}in-house|in-house[^\n]{0,40}browser-native|IN-HOUSE voice|"
                             r"browser's [^\n]{0,40}(?:is|as) the in-house", text), p
    assert "The maker of the person's browser" in _text("docs/compliance/PROCESSORS_AND_DPO_QUESTIONS_DRAFT.md")
    #  a closed page or subject opens neither, and the outside voice does not stand in for the browser's there
    hook = _text(f"{SRC}/hooks/useAvatarSession.ts")
    #  review 1: neither voice reads there, not even one the browser marks as local, and the companion asks what is on screen
    shut = hook.index("if (readsNothing || readsNothingNow.current) { setNotice(READ_NOT_HERE); return; }")
    assert shut < hook.index("readAloud(voiceable(") < hook.index("axios.post('/api/v1/avatar/speak'")
    assert "const readsNothing = useClosedBesideThePage(location.pathname);" in hook
    cockpit = _text(f"{SRC}/pages/enterprise/VSBCockpit.tsx")
    assert "!text || voiceClosed || voiceClosedNow.current) return;" in cockpit and "detail.vsb_id !== selected" in cockpit
    assert "if (!canHear || voiceClosed) return;" in cockpit and "{canHear && !voiceClosed && (" in cockpit
    for page in ("components/DomainTool.tsx", "pages/enterprise/VSBCockpit.tsx", "pages/synthesis/GenesisJourney.tsx"):
        uses = re.findall(r"<DictateButton\b[^>]*", _text(f"{SRC}/{page}"))
        assert uses and all("subject={" in u for u in uses), page
