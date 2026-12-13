"""Capture StatutePanel.provision.fixture.json from the app's own route, on a fresh isolated store (usage:
g12_statute_capture.py TREE OUT).

G12 (F06's last part, FU-2171): the statute panel's provision as the route answers it, for W724's and W1970's scans. The
publisher is never reached: as test_w724_ and test_w1970_ do, the statute module's HTTP client is replaced in this
process by one that answers with the made-up provision in the publisher's shape (integration_tests/fixtures/
statute_sample_a.xml, which says it is not law and quotes none), and the law route's model call is replaced by one that
fails, so a model is never asked. Three answers are kept for GET /api/v1/law/statute/ukpga/2099/1/section/7: the
sample as it is, the sample with closing words after its limbs, and the sample with a list before a part's words (the
replacements test_w1970_ makes). No model installed; sign-in off (no switch is given a value)."""
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="g12statute_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), LISTINGS_DIR=os.path.join(d, "listings"),
                  AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
import httpx                                           # noqa: E402
from fastapi.testclient import TestClient              # noqa: E402
import agentic_core.api.law as _law                    # noqa: E402
from agentic_core.app_mvp import app                   # noqa: E402
from agentic_core.legal import statute as _st          # noqa: E402

sample = open(os.path.join(TREE, "integration_tests/fixtures/statute_sample_a.xml"), encoding="utf-8").read()
assert "It is not law and quotes none" in sample
limb = "</P3>\n              </P2para>"
SHAPES = {
    "provision": sample,
    "closing": sample.replace(limb, "</P3><Text>G12-CLOSING words.</Text>\n              </P2para>"),
    "listed": sample.replace("<P2para><Text>WORDS-ONE", "<P2para><UnorderedList><ListItem><Para><Text>G12-LISTED one"
                             "</Text></Para></ListItem><ListItem><Para><Text>G12-LISTED two</Text></Para></ListItem>"
                             "</UnorderedList><Text>WORDS-ONE"),
}
assert all(v != sample for k, v in SHAPES.items() if k != "provision")


class _Resp:
    #  answered from the address the statute module builds itself (its publisher's own), so the host check passes
    def __init__(self, text):
        self.status_code, self.text, self.url = 200, text, httpx.URL(_st.address("ukpga", "2099", "1", "7"))


class _Client:
    answer = None

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def get(self, url):
        return type(self).answer


async def _no_model(*a, **k):
    raise AssertionError("a model was called to show a provision")


_st.httpx.AsyncClient = _Client
_law.ai_text = _no_model
URL = "/api/v1/law/statute/ukpga/2099/1/section/7"
out = {"ask": {"kind": "ukpga", "year": "2099", "number": "1", "section": "7"}, "url": URL, "answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    for name, text in SHAPES.items():
        _Client.answer = _Resp(text)
        r = c.get(URL)
        out["answers"][name] = {"status": r.status_code, "body": r.json()}
for name, a in out["answers"].items():
    assert a["status"] == 200 and a["body"]["fidelity"]["matches"] is True, (name, a)
closing = out["answers"]["closing"]["body"]["parts"][-1]
assert closing.get("after_its_parts") is True and closing["number"] == "", closing
listed = out["answers"]["listed"]["body"]["parts"][1]
assert listed.get("set_out_as") == ["a list"], listed
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print({k: len(v["body"]["parts"]) for k, v in out["answers"].items()})
