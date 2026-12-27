"""G82 (merged round "Organisation 3"). Rows FU-2915 (the companion's voice), FU-2987 and FU-3025 (channels), FU-3009
(the erasure over a torn channel), FU-2927 and FU-2930 (two writers of one entity), FU-2983 (the host books' funds) and
FU-2925 (no one's records, returned).

Made-up accounts, entities and words in each test's own data root; sign-in, the entity lane's switch and the holds are set
by monkeypatch in this process only. Nothing connects outward, releases a hold, moves real money or deletes an entity."""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import uuid
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g42_entities import EA, EB, EC, _in_force, _pair_rows, g42  # noqa: E402,F401
from test_mvp_spine import _w1729_sign_in, _w1905_setup, client  # noqa: E402,F401

APP = ROOT / "apps" / "workstation-superapp" / "src"
A, B = "acct-g82-a", "acct-g82-b"


# ══ FU-2915: the footer companion's voice ═════════════════════════════════════════════════════════════════════════
_DRIVE = r"""
import { readFileSync, writeFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { pathToFileURL } from 'node:url';
const [src, out, what] = process.argv.slice(2);
let js = stripTypeScriptTypes(readFileSync(src, 'utf8'));
const names = [];
js = js.replace(/^import\s+([\s\S]*?)\s+from\s+'[^']+';.*$/gm, (_m, spec) => {
  for (const n of spec.replace(/[{}]/g, ',').split(',')) if (n.trim()) names.push(n.trim());
  return '';
});
if (/^import\b/m.test(js)) throw new Error('an import was not read');
writeFileSync(out, `const { ${names.join(', ')} } = globalThis.STUBS;\n${js}`);
const did = [], notices = [];
const route = { path: what === 'quran' ? '/qep/read' : '/law' };
let held = 'one';
class Rec { constructor(s) { this.stream = s; this.mimeType = 'audio/webm'; did.push('recorder'); }
  start() { did.push('start'); } stop() { this.ondataavailable({ data: new Blob(['voice']) }); this.ended = this.onstop(); } }
globalThis.MediaRecorder = Rec;
for (const k of ['SpeechRecognition', 'webkitSpeechRecognition'])
  globalThis[k] = class { constructor() { did.push('BROWSER SPEECH SERVICE'); } start() {} };
globalThis.AudioContext = class { createMediaStreamSource() { return { connect() {} }; } createAnalyser() { return {}; } };
globalThis.window = globalThis;
Object.defineProperty(globalThis, 'navigator', { value: { mediaDevices: { getUserMedia: async () => {
  did.push('microphone'); return { getTracks: () => [{ stop: () => did.push('track stopped') }] }; } } } });
globalThis.fetch = async u => { did.push(`fetch ${u}`); return { ok: true, json: async () => ({ entities: [] }) }; };
const engines = what === 'none' ? 'not installed' : 'installed';
const axios = {
  get: async u => { did.push(`GET ${u}`); if (what === 'unread') throw new Error('no answer');
    if (what === 'moved') { route.path = '/qep/read'; api = hook(); }
    return { data: { engines: { audio: [{ reads: 'the words spoken', state: engines }] } } }; },
  post: async (u, body) => { const f = body instanceof FormData ? body.get('file') : null;
    did.push(`POST ${u}${f ? ` ${f.name} ${f.type} ${await f.text()}` : ` ${body.message}`}`);
    return { data: u.endsWith('/voice') ? { text: what === 'arabic' ? '\u0645\u0631\u062d\u0628\u0627' : 'the words heard' } : { response: 'ok', session_id: 's' } }; },
  delete: async u => { did.push(`DELETE ${u}`); } };
const refs = []; let at = 0;
const useRef = v => (refs[at] ??= { current: v }, refs[at++]);
const setter = v => { if (typeof v === 'string' && v) notices.push(v); };
globalThis.STUBS = { useCallback: f => f, useEffect: () => {}, useRef, useState: v => [v, setter],
  describeReadFailure: String, silenceIsRight: () => () => {}, useLocation: () => ({ pathname: route.path }), axios,
  axiosDetail: (e, d) => d, errorMessage: String, getPrefs: () => ({ dictationLanguage: 'en-US' }), signInNow: () => held,
  stillSignedIn: h => h === held, CONVERSATION_WORDS: '', voiceable: t => ({ text: t }), arabicDictation: l => /^ar/.test(l),
  heardArabic: t => /[\u0600-\u06ff]/.test(t), VOICE_ROUTE: '/api/v1/describe/voice',
  //  G185: whether replies are read aloud beside this page, and the browser's voice, are no part of what is driven here
  useClosedBesideThePage: () => false, browserReads: () => false, READ_NOT_HERE: '', readAloud: () => {}, stopReading: () => {},
  //  G181: which box's tick a message may carry; no box is drawn here
  fromBox: () => undefined,
  blobToWav: async b => new Blob(['WAV of ' + await b.text()], { type: 'audio/wav' }) };
const mod = await import(pathToFileURL(out).href);
const hook = () => { at = 0; return mod.useAvatarSession(false); };
let api = hook();
const rest = () => new Promise(r => setTimeout(r, 20));
if (what === 'twice') { api.toggleRecording(); api.toggleRecording(); } else api.toggleRecording();
await rest();
const rec = refs.map(r => r.current).find(x => x instanceof Rec);
if (rec) { if (what === 'signed') held = 'two'; rec.stop(); await rec.ended; await rest(); }
console.log(JSON.stringify({ did, notices, words: { none: mod.VOICE_NOT_INSTALLED, unread: mod.VOICE_UNCHECKED } }));
"""


def test_fu2915_the_companion_posts_a_wav_to_the_local_transcriber_or_does_not_listen(tmp_path):
    """V1 the hook itself, run by node with its imports stood in for: with the local transcriber installed the recording
    is made a WAV and posted to /api/v1/describe/voice, its words then sent as a message; the browser's own speech
    service is never built and the avatar's outside route never asked. V2 where no transcriber is installed, or that
    cannot be read, it says it does not listen and never asks for the microphone. V3 a second click opens no second
    microphone; Arabic heard is never sent; a Quran page asks nothing; a move there while the transcriber is asked opens
    no microphone; a sign-in changed before the recording goes sends nothing. V4 no page of the app names the outside
    transcribing route or a browser recogniser in this hook. V5 the server's route hears on this platform and says so."""
    hook = APP / "hooks" / "useAvatarSession.ts"
    src = hook.read_text(encoding="utf-8")
    code = "\n".join(x.split("//")[0] for x in src.splitlines())
    assert "avatar/transcribe" not in code and "SpeechRecognition" not in code and "VOICE_ROUTE" in code, "V4"
    for p in APP.rglob("*.ts*"):
        if ".test." not in p.name and "avatar/transcribe" in p.read_text(encoding="utf-8"):
            raise AssertionError(f"V4: {p.name} names the outside transcribing route")
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('module').stripTypeScriptTypes('let a: number = 1')"],
                                  capture_output=True).returncode:
        pytest.skip("no node that reads TypeScript here")
    (tmp_path / "drive.mjs").write_text(_DRIVE, encoding="utf-8")

    def run(what):
        r = subprocess.run([node, str(tmp_path / "drive.mjs"), str(hook), str(tmp_path / f"h_{what}.mjs"), what],
                           capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr[-1500:]
        got = json.loads(r.stdout.strip().splitlines()[-1])
        assert not [d for d in got["did"] if "BROWSER" in d or "avatar/transcribe" in d], (what, got)
        return got
    got = run("installed")
    voice = "POST /api/v1/describe/voice voice.wav audio/wav WAV of voice"
    assert got["did"][:4] == ["GET /api/v1/describe/engines", "microphone", "recorder", "start"], ("V1", got)
    assert voice in got["did"] and "POST /api/v1/avatar/chat the words heard" in got["did"], ("V1", got)
    for what in ("none", "unread"):
        got = run(what)
        assert got["did"] == ["GET /api/v1/describe/engines"] and got["notices"] == [got["words"][what]], ("V2", got)
        assert "does not listen" in got["words"][what]
    assert run("twice")["did"].count("microphone") == 1, "V3"
    got = run("arabic")
    assert voice in got["did"] and not [d for d in got["did"] if "avatar/chat" in d], ("V3", got)
    assert run("quran")["did"] == [], "V3"
    assert "microphone" not in run("moved")["did"], "V3"
    assert not [d for d in run("signed")["did"] if d.startswith("POST")], "V3"


# ══ the channels ══════════════════════════════════════════════════════════════════════════════════════════════════
def _channel(monkeypatch, tmp_path):
    from agentic_core.org import comms
    org = tmp_path / "org"
    monkeypatch.setattr(comms, "_channels_path", lambda v: org / v / "channels.json")
    monkeypatch.setattr(comms, "_messages_path", lambda v, c: org / v / "messages" / f"{c}.json")
    here = SimpleNamespace(ids={A, B}, board=set(), owner_id=A, vsb={}, label=lambda a: "a member (made-up g82)")
    c = {"channel_id": "ch-" + uuid.uuid4().hex[:12], "kind": "group", "members": [A, B]}
    v = "vsb-g82" + uuid.uuid4().hex[:6]
    (org / v).mkdir(parents=True)
    (org / v / "channels.json").write_text(json.dumps({"channels": [c]}), encoding="utf-8")
    return comms, here, c, v, org / v / "messages" / c["channel_id"]


def _left(folder, *needles):
    return [(p.name, n) for p in sorted(folder.rglob("*")) if p.is_file()
            for n in needles if n in p.read_text(encoding="utf-8", errors="replace")]


def _cut_off(comms, monkeypatch, fn):
    """fn with the disk taking every file but the head (a crash before the commit)."""
    real = comms._write

    def no_head(p, d):
        if p.name == "head.json":
            raise comms.Refused(503, "a made-up crash")
        real(p, d)
    with monkeypatch.context() as m:
        m.setattr(comms, "_write", no_head)
        with pytest.raises(comms.Refused):
            fn()


def _repairs(comms, folder):
    return json.loads((folder / comms._Log.REPAIRS).read_text(encoding="utf-8"))["repairs"]


@pytest.mark.parametrize("what", ["ids", "keys", "head", "all"])
def test_fu3009_a_torn_bucket_or_head_no_longer_refuses_the_erasure(monkeypatch, tmp_path, what):
    """B1 with an ids bucket, a keys bucket or the head torn (its bytes still holding the person's token or id), the
    channel is refused to an ordinary poster or reader, and B's erasure completes: nothing of B (id, words, tokens) is
    left in any file under the channel; A's words stay. B2 a torn bucket is whole again (ids found by their messages)
    and the channel goes on; a torn head is never invented: it holds no sequence and every ordinary read is still
    refused, never read as a fresh channel. B3 each repair is recorded with numbers and a hash only. B4 an erasure run
    again records nothing more. B5 a torn segment beside them, and a torn record of repairs, refuse nobody either."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    comms.post(v, c, A, here, "G82-A words", "a-1", None, False, [])
    comms.post(v, c, B, here, "G82-B words", "b-1", None, False, [])
    comms.mark_read(v, c, B, 2)
    log = comms.open_log(v, c["channel_id"])
    ids = {m["message_id"]: m["seq"] for m in log.all_messages(log.head())}
    tok = comms._token(B, "b-1")
    torn = {"ids": ["ids"], "keys": ["keys"], "head": ["head"], "all": ["ids", "keys", "head", "seg", "repairs"]}[what]
    files = []
    if "ids" in torn:
        files += sorted((folder / "ids").glob("*.json"))
    if "keys" in torn:
        files.append(log._bucket("keys", tok))
    if "head" in torn:
        files.append(folder / "head.json")
    if "seg" in torn:
        files.append(folder / "seg" / "000001.json")
    if "repairs" in torn:
        (folder / "repairs.json").write_text(json.dumps({"repairs": []}), encoding="utf-8")
        files.append(folder / "repairs.json")
    for p in files:
        raw = p.read_bytes().rstrip()
        p.write_bytes(raw[:-1] if raw.endswith(b"}") else raw[:-2])       # cut at its last brace: the bytes stay readable
    assert _left(folder, tok if what == "keys" else B), "nothing planted"
    with pytest.raises(comms.Refused) as e:
        comms.post(v, c, B if what == "keys" else A, here, "refused", "b-1" if what == "keys" else "a-9",
                   next(iter(ids)) if what == "ids" else None, False, [])
        comms.read_messages(v, c["channel_id"])
    assert e.value.status == 503
    comms.erase_messages(B)
    assert not _left(folder, B, "G82-B", tok), ("B1", _left(folder, B, "G82-B", tok))
    assert _left(folder, "G82-A words"), "B1: another person's words were dropped"
    if "head" in torn:
        assert "seq" not in json.loads((folder / "head.json").read_text()), "B2: a head was invented"
        with pytest.raises(comms.Refused) as e:
            comms.read_messages(v, c["channel_id"])
        assert e.value.status == 503
    else:
        h = log.head()
        assert {m: log.seq_of(m, h) for m in ids} == ids, "B2"
        assert comms.post(v, c, A, here, "G82-A goes on", "a-2", None, False, [])[0]["seq"] == 3
    rep = _repairs(comms, folder)
    assert len(rep) >= len(files) and all(len(r["lost_sha256"]) == 64 for r in rep), ("B3", rep)
    assert not [n for n in (A, B, "G82", tok, *ids) if n in json.dumps(rep)], "B3"
    comms.erase_messages(B)
    assert _repairs(comms, folder) == rep, "B4"


def test_g82r1_a_torn_key_bucket_mended_by_an_erasure_still_finds_a_post_sent_again(monkeypatch, tmp_path):
    """Review 1 of G82 (FU-3009) - a torn key bucket was emptied by an erasure, so another person's post sent again with
    its key within the day was stored twice. The erasure now writes the bucket again from the last day's rows: the retry
    finds the first, and the erased person's token is still gone."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    first, _ = comms.post(v, c, A, here, "G82-A words", "a-1", None, False, [])
    comms.post(v, c, B, here, "G82-B words", "b-1", None, False, [])
    log = comms.open_log(v, c["channel_id"])
    for p in sorted((folder / "keys").glob("*.json")):
        p.write_bytes(p.read_bytes().rstrip()[:-1])
    comms.erase_messages(B)
    again, new = comms.post(v, c, A, here, "G82-A words", "a-1", None, False, [])
    assert not new and again["seq"] == first["seq"], "a post sent again within the day was stored twice"
    assert not _left(folder, B, comms._token(B, "b-1")), "the erased person's key came back"
    assert len(log.all_messages(log.head())) == 2


def test_fu3009_the_pair_channel_and_an_imported_subject_are_covered_too(monkeypatch, tmp_path):
    """B6 two entities' own channel (erase_between, reached from erase_messages) and an imported subject's erasure pass a
    torn head and torn buckets as an entity's own channel's erasure does."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    monkeypatch.setattr(comms, "_between_root", lambda: tmp_path / "org_between")
    log = comms._between_log("vsb-" + "a" * 10, "vsb-" + "b" * 10)
    log.append([{"message_id": "msg-" + "e" * 12, "seq": 1, "author": B, "author_label": "made-up", "at": comms._now(),
                 "parts": [{"text": "G82-PAIR words"}], "idempotency_key": "p-1"}], comms._new_head())
    imp = comms.imported_channel_id("g82-ws")
    comms.append_batch(v, imp, [{"ws_id": "g82-w-1", "author_ref": "p-g82", "author_label": "made-up imported",
                                 "body": "G82-IMPORTED words", "at": "2025-01-02T03:04:05Z"}])
    for d in (log.dir, folder.parent / imp):
        for p in [d / "head.json", *d.glob("ids/*.json"), *d.glob("keys/*.json")]:
            p.write_bytes(p.read_bytes().rstrip()[:-1])
    comms.erase_messages(B)
    assert not _left(log.dir, B, "G82-PAIR", comms._token(B, "p-1")), "the pair's channel"
    assert comms.tombstone_imported(v, ["p-g82"], {"at": comms._now()}) == 1
    assert not _left(folder.parent / imp, "G82-IMPORTED", "p-g82", "made-up imported"), "the imported channel"


def test_fu3025_the_owner_repairs_a_cut_off_channel_and_it_goes_on(monkeypatch, tmp_path):
    """C1 a first post cut off before its head leaves the channel refused (503); the owner's repair without the last
    number typed back writes nothing and says what it would take; anyone who does not read it is answered as for no id
    (CHANGED ON PURPOSE, G164: a reader may repair it, the Owner's ruling of 26 Dec 2026). C2 with
    the number typed back the head is written, the post is the channel's first message, sending it again with its key
    finds it, and the channel goes on at 2. C3 nothing an erasure needs is dropped: the author's erasure after it leaves
    nothing of them. C4 it is recorded with numbers and who did it, never a word (G164). C5 a whole channel is not repaired (409). C6 a torn head and
    torn buckets are repaired by it too, every message kept; a torn segment is not (503, nothing written)."""
    comms, here, c, v, folder = _channel(monkeypatch, tmp_path)
    cid = c["channel_id"]
    _cut_off(comms, monkeypatch, lambda: comms.post(v, c, B, here, "G82-B-FIRST words", "b-1", None, False, []))

    def snap():
        return {str(p): p.read_bytes() for p in folder.rglob("*") if p.is_file() and not p.name.endswith(".lock")}
    before = snap()
    for typed in (None, 2, True):
        with pytest.raises(comms.Refused) as e:
            comms.repair_channel(v, cid, A, here, typed)
        assert e.value.status == 409 and "type back the last number, 1" in e.value.detail, ("C1", e.value.detail)
    for who, ch in (("acct-stranger", cid), (A, "ch-" + "0" * 12)):
        with pytest.raises(comms.NotYours):
            comms.repair_channel(v, ch, who, here, 1)
    assert snap() == before, "C1: a refusal wrote"
    took = comms.repair_channel(v, cid, A, here, 1)
    assert took["messages"] == 1 and took["last"] == 1, took
    assert [m["body"] for m in comms.read_messages(v, cid)["messages"]] == ["G82-B-FIRST words"], "C2"
    again, new = comms.post(v, c, B, here, "G82-B-FIRST words", "b-1", None, False, [])
    assert not new and again["seq"] == 1, "C2: the retry was stored twice"
    assert comms.post(v, c, A, here, "G82-A goes on", "a-1", again["message_id"], False, [])[0]["seq"] == 2
    rep = _repairs(comms, folder)
    assert len(rep) == 1 and rep[0]["messages"] == 1 and rep[0]["by"] == A and not [
        n for n in (B, "G82-") if n in json.dumps(rep)], "C4"
    with pytest.raises(comms.Refused) as e:
        comms.repair_channel(v, cid, A, here, 2)
    assert e.value.status == 409 and "nothing to repair" in e.value.detail, "C5"
    for p in [folder / "head.json", *folder.glob("ids/*.json"), *folder.glob("keys/*.json")]:
        p.write_bytes(p.read_bytes().rstrip()[:-1])
    comms.repair_channel(v, cid, A, here, 2)
    got = comms.read_messages(v, cid)
    assert [m["seq"] for m in got["messages"]] == [1, 2] and not comms.post(
        v, c, A, here, "G82-A goes on", "a-1", None, False, [])[1], "C6"
    assert comms.message_by_id(v, cid, again["message_id"])["seq"] == 1, "C6: a message not found by its id"
    comms.erase_messages(B)
    assert not _left(folder, B, "G82-B", comms._token(B, "b-1")), "C3"
    seg = folder / "seg" / "000001.json"
    seg.write_bytes(seg.read_bytes()[:-9])
    (folder / "head.json").unlink()
    before = snap()
    with pytest.raises(comms.Refused) as e:
        comms.repair_channel(v, cid, A, here, 2)
    assert e.value.status == 503 and snap() == before, "C6"


def _doors(client, M):
    """Each made-up person's headers, signed in at the real door."""
    run = M["names"]["a"].rsplit("-", 1)[1]
    return {k: _w1729_sign_in(client, M["names"][k], f"g42 {k}'s made-up password {run}") for k in ("a", "b", "c")}


def test_fu3025_the_repair_route_is_the_owners_behind_the_channels_gate(client, g42):  # noqa: F811
    """C7 over HTTP, sign-in on: the entity's owner repairs a channel cut off at its first post (409 with the number to
    type, then 200) and reads it; another entity's owner is answered exactly as for an id that names nothing; without the
    hold's opening 423; with no sign-in, never answered."""
    from agentic_core import holds
    from agentic_core.org import comms
    M, H = g42, _doors(client, g42)
    base = f"/api/v1/org/{EA}/channels"
    real = holds.is_open
    M["mp"].setattr(holds, "is_open", lambda h, u: True if h == "H44" else real(h, u))
    r = client.post(base, headers=H["a"], json={"kind": "announcements", "title": "made-up"})
    assert r.status_code == 200, r.text[:300]
    cid = r.json()["channel_id"]
    here = comms.Here(EA)
    c = comms.find_channel(EA, cid, here.owner_id, here)
    _cut_off(comms, M["mp"], lambda: comms.post(EA, c, here.owner_id, here, "made-up words", "k-1", None, False, []))
    assert client.get(f"{base}/{cid}/messages", headers=H["a"]).status_code == 503
    url = f"{base}/{cid}/repair"
    lost, none = client.post(url, headers=H["b"], json={"confirm_last": 1}), client.post(
        f"/api/v1/org/vsb-0000000000/channels/{cid}/repair", headers=H["b"], json={"confirm_last": 1})
    assert lost.status_code == none.status_code == 404 and lost.json() == none.json()
    r = client.post(url, headers=H["a"], json={})
    assert r.status_code == 409 and "type back the last number, 1" in r.json()["detail"]
    with M["mp"].context() as m:
        m.setattr(holds, "is_open", real)
        assert client.post(url, headers=H["a"], json={"confirm_last": 1}).status_code == 423
    assert client.post(url, json={"confirm_last": 1}).status_code == 401
    assert client.post(url, headers=H["a"], json={"confirm_last": 1}).json()["took"]["messages"] == 1
    assert [m["body"] for m in client.get(f"{base}/{cid}/messages", headers=H["a"]).json()["messages"]] == ["made-up words"]


def test_fu2987_two_entities_channel_is_served_behind_its_gates_and_tells_no_other_id_apart(client, g42):  # noqa: F811
    """P1 the gate's order for the read and the post: no sign-in 401, a child's account 403, no member of the entity 404,
    the hold H67 423. P2 a member, the hold open: another entity's real id with no agreement, an id that names nothing, no
    id at all and the entity's own id are answered the same (status, body, headers), nothing stored. P3 under an agreement
    naming a2a.message each side posts and reads it, the other side's words fenced as material and its member never
    named; the same key again is stored once; a third entity's member reads nothing. P4 the lane's switch off is said.
    P5 religious content is refused, nothing stored. P6 a person's export holds what they wrote here and nothing of the
    other side's. P7 the page's row has the route's fields. P8 the agreement ended: answered as no id again."""
    from agentic_core import holds
    from agentic_core.auth import core
    M, H = g42, _doors(client, g42)
    U = "/api/v1/org/{}/between/{}"
    msg = {"body": "hello from A", "idempotency_key": "k1"}

    def both(src, dst, h, **kw):
        return (client.get(U.format(src, dst), headers=h),
                client.post(U.format(src, dst), headers=h, json={**msg, **kw}))
    assert [r.status_code for r in both(EA, EB, {})] == [401, 401]
    assert [r.status_code for r in both(EA, EB, H["a"])] == [423, 423]
    assert "H67" in both(EA, EB, H["a"])[0].json()["detail"]
    assert [r.status_code for r in both(EA, EB, H["c"])] == [404, 404], "P1: the hold was said to no member"
    with M["mp"].context() as m:
        m.setattr(core, "is_child_account", lambda u: bool(u) and u.get("username") == M["names"]["a"])
        assert [r.status_code for r in both(EA, EB, H["a"])] == [403, 403]
    real = holds.is_open
    M["mp"].setattr(holds, "is_open", lambda h, u: True if h in ("H67", "H44") else real(h, u))
    M["mp"].setenv("A2A_ENTITIES", "true")
    seen = set()
    for other in (EB, EC, "vsb-0000000000", "nothing-at-all", EA, "vsb-%2e%2e"):
        for r in both(EA, other, H["a"]):
            heads = {k: v for k, v in r.headers.items() if k.lower() in ("content-type", "content-length", "cache-control")}
            seen.add((r.status_code, r.text, json.dumps(heads, sort_keys=True)))
    assert len(seen) == 1 and next(iter(seen))[0] == 404, ("P2", seen)
    assert not (M["tmp"] / "data" / "org_between").exists(), "P2: something was stored"
    a = _in_force(M, EB, EA, ["a2a.message"], "b", "a")
    got = both(EA, EB, H["a"])
    assert [r.status_code for r in got] == [200, 200] and got[0].json()["messages"] == [], got[1].text[:300]
    again = client.post(U.format(EA, EB), headers=H["a"], json=msg).json()
    assert again["message"]["message_id"] == got[1].json()["message"]["message_id"] and again["said"], "P3"
    client.post(U.format(EB, EA), headers=H["b"], json={"body": "thanks from B", "idempotency_key": "k2"})
    r = client.get(U.format(EB, EA), headers=H["b"]).json()
    assert [m["material"]["untrusted"] for m in r["messages"]] == ["hello from A", "thanks from B"] and not r["more"]
    first = r["messages"][0]
    assert first["author_label"] == f"a member of {EA}" and first["instruction"] is False and first["material"]["fence"]
    assert M["names"]["a"] not in json.dumps(r) and f"{M['names']['a']}-id" not in json.dumps(r), "P3"
    assert client.get(U.format(EB, EA) + "?limit=1", headers=H["b"]).json()["more"] is True
    for src, dst in ((EA, EB), (EC, EB), (EC, EA)):
        assert [x.status_code for x in both(src, dst, H["c"])] == [404, 404], "P3: a third entity's member"
    n = len(_pair_rows(M))
    M["mp"].setenv("A2A_ENTITIES", "false")
    assert {x.status_code for x in both(EA, EB, H["a"], idempotency_key="k3")} <= {403, 423}, "P4"
    M["mp"].setenv("A2A_ENTITIES", "true")
    r = client.post(U.format(EA, EB), headers=H["a"], json={
        "body": "Please share the tafsir of Surah Al-Fatiha and the hadith on recitation", "idempotency_key": "k4"})
    assert r.status_code == 403 and len(_pair_rows(M)) == n, "P5"
    r = client.post(U.format(EA, EB), headers=H["a"], json={**msg, "data_class": "public"})
    assert r.status_code == 422, "P5: the class is not the sender's to name"
    out = client.get(f"/api/v1/org/{EA}/messages/export", headers=H["a"])
    assert "hello from A" in out.text and "thanks from B" not in out.text, "P6"
    row = (APP / "components/org/BetweenChannel.tsx").read_text(encoding="utf-8").split("interface BetweenRow {", 1)[1]
    names = set(re.findall(r"(\w+)\??:", row.split("}\n", 1)[0].replace("{ untrusted: string; fence: string }", "M")))
    assert names and names <= set(first), ("P7", names - set(first))
    M["F"].revoke(a["id"], by={"decided_by_kind": "person", "decided_by": "an entity's owner at the terminal",
                               "account_id": f"{M['names']['a']}-id"}, terminal_check=lambda: None)
    assert (404, next(iter(seen))[1]) == (both(EA, EB, H["a"])[0].status_code, both(EA, EB, H["a"])[0].text), "P8"


def test_fu2987_the_page_draws_the_pair_channel_as_text_and_asks_it_apart():
    """P9 the Messages page draws the channel shared with another entity, asked apart from the entity's own channels; the
    words are drawn as text (no raw markup, no link made of them) and in the design tokens' names only."""
    page = (APP / "pages/Messages.tsx").read_text(encoding="utf-8")
    assert "{vsb && <BetweenChannel vsbId={vsb} />}" in page
    src = (APP / "components/org/BetweenChannel.tsx").read_text(encoding="utf-8")
    assert "{m.material.untrusted}</blockquote>" in src and "dangerouslySetInnerHTML" not in src and "href" not in src
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b(?!\{)|rgb\(|(?:text|bg|border)-(?:white|black|gray|slate|red|cyan)", src)


# ══ FU-2927, FU-2930: two writers of one entity ═══════════════════════════════════════════════════════════════════
@pytest.fixture
def entity(monkeypatch, tmp_path):
    from agentic_core.api import synthesis_studio as S, vsb as V
    monkeypatch.setattr(V, "_VSB_STORE", tmp_path)
    monkeypatch.setattr(S, "_vsb_path", lambda i: tmp_path / f"{i}.json")
    vid = "vsb-" + uuid.uuid4().hex[:10]
    path = tmp_path / f"{vid}.json"

    def put(**k):
        path.write_text(json.dumps({"vsb_id": vid, "entity_id": vid, "name": "made-up", "owner_id": "default", **k}))
    return SimpleNamespace(V=V, S=S, vid=vid, path=path, put=put, disk=lambda: json.loads(path.read_text()))


def test_fu2927_the_studio_writes_through_the_one_locked_merge(entity, monkeypatch):
    """S1 the studio and the entity's own door each read one record and write in turn: both changes are on disk, in both
    orders. S2 the studio's write waits for the entity file's lock. S3 a record the studio makes is written whole."""
    V, S = entity.V, entity.S
    entity.put()
    for one, two in (((V._load_vsb, V._save_vsb), (S._load_vsb, S._save_vsb)),
                     ((S._load_vsb, S._save_vsb), (V._load_vsb, V._save_vsb))):
        a, b = one[0](entity.vid), two[0](entity.vid)
        k = uuid.uuid4().hex[:6]
        b[f"b_{k}"] = "b's"
        two[1](b)
        a[f"a_{k}"] = "a's"
        one[1](a)
        assert entity.disk()[f"a_{k}"] == "a's" and entity.disk()[f"b_{k}"] == "b's", "S1"
    from agentic_core.config import store_lock
    d = S._load_vsb(entity.vid)
    d["late"] = 1
    with store_lock(entity.path):
        t = threading.Thread(target=S._save_vsb, args=(d,))
        t.start()
        t.join(0.4)
        assert t.is_alive() and "late" not in entity.disk(), "S2: written without the lock"
    t.join(20)
    assert entity.disk()["late"] == 1, "S2"
    new = {"entity_id": "vsb-" + uuid.uuid4().hex[:10], "name": "made-up", "owner_id": "default"}
    S._save_vsb(new)
    assert S._load_vsb(new["entity_id"])["name"] == "made-up", "S3"


def test_fu2930_two_writers_of_one_field_are_merged_or_the_later_is_refused(entity):
    """T1 two keys of one map, at any depth, both stay. T2 rows of a list with ids: one writer's changed row, the
    other's changed row, an added and a removed one all stand; rows without ids: what each added is there, once. T3 where
    one writer removed the map the other changed, or both rewrote a list with no common row, the later write is refused
    (409) with nothing written, and a fresh read then writes. T4 a word both changed is the later writer's. T5 a writer
    that saves twice from one read merges each time."""
    V = entity.V
    entity.put(plan={"a": 1, "deep": {"x": 1, "y": 1}}, rows=[{"id": "r1", "n": 1}, {"id": "r2", "n": 1}, {"id": "r3", "n": 1}],
               log=["one"], word="was")

    def two():
        return V._load_vsb(entity.vid), V._load_vsb(entity.vid)
    a, b = two()
    b["plan"]["deep"]["y"] = 2
    b["plan"]["b"] = 2
    b["rows"][0]["n"] = 2
    b["rows"].append({"id": "r4", "n": 2})
    b["log"].append("two")
    b["word"] = "b"
    V._save_vsb(b)
    a["plan"]["deep"]["x"] = 3
    a["plan"]["a"] = 3
    a["rows"][1]["n"] = 3
    del a["rows"][2]
    a["log"].append("three")
    a["word"] = "a"
    V._save_vsb(a)
    d = entity.disk()
    assert d["plan"] == {"a": 3, "b": 2, "deep": {"x": 3, "y": 2}}, ("T1", d["plan"])
    assert d["rows"] == [{"id": "r1", "n": 2}, {"id": "r2", "n": 3}, {"id": "r4", "n": 2}], ("T2", d["rows"])
    assert d["log"] == ["one", "two", "three"] and d["word"] == "a", ("T2, T4", d)
    a["plan"]["c"] = 4                                      # T5
    b2 = V._load_vsb(entity.vid)
    b2["plan"]["e"] = 5
    V._save_vsb(b2)
    V._save_vsb(a)
    assert entity.disk()["plan"]["c"] == 4 and entity.disk()["plan"]["e"] == 5, "T5"
    for theirs, mine, where in ((lambda x: x["plan"].update(z=1), lambda x: x.pop("plan"), "plan"),
                                (lambda x: x.update(plan="a word"), lambda x: x["plan"].update(z=2), "plan"),
                                (lambda x: x.update(log=["p"]), lambda x: x.update(log=["q"]), "log")):
        entity.put(plan={"a": 1}, log=["one"])
        a, b = two()
        theirs(b)
        V._save_vsb(b)
        before = entity.path.read_bytes()
        mine(a)
        with pytest.raises(V.WriteConflict) as e:
            V._save_vsb(a)
        assert e.value.status_code == 409 and where in e.value.detail and "nothing was written" in e.value.detail
        assert entity.path.read_bytes() == before, "T3: a refused write wrote"
        fresh = V._load_vsb(entity.vid)
        fresh["after"] = True
        V._save_vsb(fresh)
        assert entity.disk()["after"] is True


# ══ FU-2983: the host books' funds ════════════════════════════════════════════════════════════════════════════════
def test_fu2983_a_grant_draws_on_funds_from_a_stated_source_or_is_refused(client, monkeypatch, tmp_path):  # noqa: F811
    """F1 with nothing in the host books, or less than the grant, an approval is refused (409) and neither book moves. F2
    the books are funded only from a named source with the amount typed back, by the administrator, recorded in the
    administrators' history; the Capital Fund is no source and does not move. F3 a funded grant posts in both books and
    leaves the rest; a second grant above the rest is refused. F4 the ledger refuses such a grant to any caller, and an
    entity's ledger refuses the funding's source and account. F5 a funding whose record fails is answered by its contra."""
    from agentic_core.api import capital_fund, qep_admin
    from agentic_core.economy import ledger as lg, qep_movements as qm
    from test_g70_trust_money import _trust, _world
    qt = _trust(monkeypatch, tmp_path)
    monkeypatch.setattr(qep_admin, "actions_path", lambda: tmp_path / "g82_actions.jsonl")
    fund = capital_fund._FUND_STORE.read_bytes() if capital_fund._FUND_STORE.exists() else None
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    U = "/api/v1/qep/trust/movements"

    def grant(n):
        r = client.post(U, json={"kind": "grant", "purpose": "sponsor_a_student", "amount_wst": n, "what_for": "made-up"})
        assert r.status_code == 200, r.text[:300]
        return client.post(f"{U}/{r.json()['movement']['movement_id']}/approve")

    def cash():
        return qm._cash(lg.VirtualLedger(lg.QEP_HOST_ID))

    def fund_it(**k):
        return client.post(f"{U}/host-funding", json={"source": "owner_virtual_endowment", "amount_wst": 30.0,
                                                      "confirm_amount_wst": 30.0, **k})
    held = qt._read()["accounts"]
    r = grant(10.0)
    assert r.status_code == 409 and "0.0 WST" in r.text and cash() == 0 and qt._read()["accounts"] == held, ("F1", r.text)
    for bad, code in (({"source": "capital_fund"}, 422), ({"source": ""}, 422), ({"confirm_amount_wst": 29.0}, 409),
                      ({"amount_wst": -1.0, "confirm_amount_wst": -1.0}, 422), ({"memo": "x"}, 422)):
        assert fund_it(**bad).status_code == code, ("F2", bad)
    assert cash() == 0 and not (tmp_path / "g82_actions.jsonl").exists(), "F2: a refused funding posted"
    r = fund_it()
    assert r.status_code == 200 and r.json()["funding"]["cash_wst"] == 30.0 and cash() == 30.0, r.text[:300]
    last = json.loads((tmp_path / "g82_actions.jsonl").read_text().splitlines()[-1])
    assert last["act"] == "qep_host_funded" and last["after"]["source"] == "owner_virtual_endowment", "F2"
    assert qt._read()["accounts"] == held, "F2: the trust's ledger moved"
    r = grant(20.0)
    assert r.status_code == 200 and cash() == 10.0 and "10.0 WST" in r.json()["movement"]["host_said"], ("F3", r.text)
    now = qt._read()["accounts"]
    assert now != held
    assert grant(10.01).status_code == 409 and cash() == 10.0 and qt._read()["accounts"] == now, "F3"
    with pytest.raises(lg.PostingRefused):
        lg.VirtualLedger(lg.QEP_HOST_ID).post("qep_trust_grant", "cash", 10.01, memo="x", source="host_grant_to_qep")
    own = lg.VirtualLedger("vsb-g82" + uuid.uuid4().hex[:6])
    for dr, cr, s in (("cash", "host_endowment", "host_funding"), ("cash", "host_endowment", "sale"),
                      ("cash", "revenue", "host_funding")):
        with pytest.raises(lg.PostingRefused):
            own.post(dr, cr, 5.0, memo="x", source=s)
    with monkeypatch.context() as m:
        def broken(*a, **k):
            raise OSError("a made-up disk fault")
        m.setattr(qep_admin, "record", broken)
        assert fund_it().status_code == 503 and cash() == 10.0, "F5"
    assert (capital_fund._FUND_STORE.read_bytes() if capital_fund._FUND_STORE.exists() else None) == fund, "F2"
    tag = "g82p" + uuid.uuid4().hex[:6]
    H = _world(client, monkeypatch, tmp_path, plain=(tag,))
    r = client.post(f"{U}/host-funding", headers=H[tag], json={"source": "owner_virtual_endowment", "amount_wst": 1.0,
                                                               "confirm_amount_wst": 1.0})
    assert r.status_code in (403, 423) and cash() == 10.0, "F2: a plain account funded the books"


# ══ FU-2925: no one's records, returned ═══════════════════════════════════════════════════════════════════════════
def _planted(monkeypatch, tmp_path, name):
    """One record of each new store that states no time, so is no one's, kept beside `name`: {store: (id, is it theirs?)}."""
    from agentic_core.ai import logger as L
    from agentic_core.api import capital_fund as F, change_control as C, kept as K, scholar_review as S
    from agentic_core.auth import owner_ids as oi
    from agentic_core.care import hold as HD
    from agentic_core.economy import governance as gov
    from agentic_core.science import gmp_signoff as G
    j = lambda n: tmp_path / f"g82_{n}.json"                 # noqa: E731
    monkeypatch.setattr(HD, "_roster_path", lambda: j("care"))
    monkeypatch.setattr(S, "_roster_path", lambda: j("scholars"))
    monkeypatch.setattr(G, "_p", lambda n: j(f"gmp_{n}"))
    monkeypatch.setattr(F, "_FUND_STORE", j("fund"))
    (tmp_path / "cca").mkdir()
    monkeypatch.setattr(C, "_CCA_STORE", tmp_path / "cca")
    monkeypatch.setattr(L.interaction_logger, "db_path", str(tmp_path / "g82_log.db"))
    L.interaction_logger._init_db()
    from agentic_core.ai.memory import memory
    monkeypatch.setattr(memory, "storage_path", str(j("memory")))
    memory._write([{"text": "User: a made-up legal question", "metadata": {"owner_id": name, "agent": "law_researcher"}}])

    def put(p, d):
        pathlib.Path(p).write_text(json.dumps(d), encoding="utf-8")

    def get(p):
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    put(j("care"), {name: {"role": "a made-up nurse"}})
    put(j("scholars"), {name: {"role": "a made-up scholar"}})
    put(j("gmp_roster"), {"qa-1": {"account": name, "role": "QA"}})
    put(j("gmp_records"), {f"{name}|b-1": {"record_id": "b-1", "owner_id": name, "kind": "batch", "state": "submitted"},
                           "other|b-1": {"record_id": "b-1", "owner_id": "somebody-else", "kind": "batch"}})
    put(j("fund"), {"allocations": [{"allocation_id": "al-1", "requested_by": name, "requested_by_verified": True},
                                    {"allocation_id": "al-2", "requested_by": name}]})
    one, two, three = ("CCA-" + uuid.uuid4().hex[:8].upper() for _ in range(3))
    ids = [i if C._valid_cca_id(i) else i.lower() for i in (one, two, three)]
    put(C._cca_path(ids[0]), {"cca_id": ids[0], "submitted_by": name, "submitted_by_verified": True, "status": "pending"})
    put(C._cca_path(ids[1]), {"cca_id": ids[1], "vsb_id": gov.FUND_ENTITY_ID, "submitted_by": name, "fund_request": {
        "requested_by": name, "requested_by_verified": True, "domain": "science"}})
    put(C._cca_path(ids[2]), {"cca_id": ids[2], "submitted_by": name, "status": "pending"})
    L.interaction_logger.log_interaction("law_researcher", "a made-up legal question", "a made-up answer", owner_id=name)
    import sqlite3
    db = sqlite3.connect(str(tmp_path / "g82_log.db"))
    db.execute("UPDATE logs SET timestamp = 'no time'")
    db.commit()
    kid = db.execute("SELECT kept_id FROM logs").fetchone()[0]
    db.close()

    def verified(p, field, pick=lambda d: d):
        return lambda u: oi.is_mine(u, pick(get(p)), field, oi.STATED_ONLY)
    #  CHANGED ON PURPOSE (review 1 of G82): a roster entry returned is the person's record, bound by their id (their
    #  erasure finds it), never their place: N6 asks that it opens nothing
    def bound(p, k):
        return lambda u: get(p)[k].get("account_id") == u["user_id"]
    return {
        "clinical_roster": (name, bound(j("care"), name)),
        "scholar_roster": (name, bound(j("scholars"), name)),
        "qa_roster": ("qa-1", bound(j("gmp_roster"), "qa-1")),
        "gmp_records": ("b-1", verified(j("gmp_records"), "owner_id", lambda d: d[f"{name}|b-1"])),
        "fund_allocations": ("al-1", verified(j("fund"), "requested_by", lambda d: d["allocations"][0])),
        "changes": (ids[0], verified(C._cca_path(ids[0]), "submitted_by")),
        "fund_requests": (ids[1], verified(C._cca_path(ids[1]), "requested_by", lambda d: d["fund_request"])),
        "kept_questions": (kid, lambda u: len(K._theirs(L.rows_for(name, ("law_researcher",)), name, u)) == 1),
    }, {"fund_allocations": "al-2", "changes": ids[2], "fund_requests": ids[0], "kept_questions": "no-such-row"}


def test_fu2925_every_no_ones_store_is_returnable_to_the_account_that_holds_its_name(client, monkeypatch, tmp_path):  # noqa: F811
    """N1 each store whose untimed records are no one's is a row: its record is offered by the administrator with a
    reason, shown without its words, and is that person's only once they confirm with the fixed words. N2 it is offered to
    no account but the one that holds the name it is kept beside. N3 a record whose name no sign-in checked is no person's
    and is not found. N4 a confirmed record is not offered again. N5 a kept question's recall entry is bound with it."""
    from agentic_core.auth import record_returns as RR
    from agentic_core.api import qep_admin
    mods, N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    core = mods[-1]
    monkeypatch.setattr(RR, "_offers_path", lambda: tmp_path / "g82_offers.json")
    monkeypatch.setattr(qep_admin, "actions_path", lambda: tmp_path / "g82_admin.jsonl")
    planted, unnamed = _planted(monkeypatch, tmp_path, N["pub"])
    assert set(planted) | {"wellbeing_entries", "care_holds"} == set(RR.RETURNABLE), "N1: a row with no guard"
    me = core._load_users()[N["pub"]]
    url = "/api/v1/admin/record-returns"
    for store, (rid, theirs) in planted.items():
        body = {"store": store, "record_id": rid, "account": N["pub"], "reason": "made-up: kept before times were stamped"}
        assert theirs(me) is False, (store, "it was theirs already")
        r = client.post(url, headers=H["adm"], json={**body, "account": N["au"]})
        assert r.status_code == 422 and "beside a name" in r.text, ("N2", store, r.text[:200])
        if store in unnamed:
            r = client.post(url, headers=H["adm"], json={**body, "record_id": unnamed[store]})
            assert r.status_code == 404, ("N3", store, r.text[:200])
        r = client.post(url, headers=H["adm"], json=body)
        assert r.status_code == 200, ("N1", store, r.text[:300])
        oid = r.json()["id"]
        shown = client.get("/api/v1/auth/record-returns", headers=H["pub"]).json()["offers"]
        assert [o["id"] for o in shown] == [oid] and shown[0]["record"] is not None, ("N1", store, shown)
        assert "legal question" not in json.dumps(shown), "N1: the offer showed the record's words"
        c = f"/api/v1/auth/record-returns/{oid}/confirm"
        assert client.post(c, headers=H["pub"], json={"confirm": "yes"}).status_code == 409 and theirs(me) is False
        assert client.post(c, headers=H["au"], json={"confirm": RR.CONFIRM_WORDS}).status_code == 404
        r = client.post(c, headers=H["pub"], json={"confirm": RR.CONFIRM_WORDS})
        assert r.status_code == 200 and theirs(me) is True, ("N1", store, r.text[:300])
        assert client.post(url, headers=H["adm"], json=body).status_code == 409, ("N4", store)
    from agentic_core.ai.memory import memory
    from agentic_core.api import kept
    assert [kept._entry_mine(e, me) for e in memory._load_strict()] == [True], "N5"
    #  N6 (review 1 of G82) - a returned roster entry grants no authority: not a clinical reviewer, not the scholar, not
    #  the QA signatory, and a hold kept naming them is bound to no reviewer; granted afresh by whoever grants it
    from agentic_core.api import scholar_review as S
    from agentic_core.auth import owner_ids as oi
    from agentic_core.care import hold as HD
    from agentic_core.science import gmp_signoff as G
    name = N["pub"]
    assert HD.on_roster(me) is False, "N6: a returned place made them a clinical reviewer"
    assert S.scholar_account_is(me, name) is False, "N6: a returned place made them a scholar"
    recs = json.loads(G._p("records").read_text(encoding="utf-8"))
    recs[G.record_key("b-9", "a-made-up-maker")] = {"record_id": "b-9", "owner_id": "a-made-up-maker", "state": "submitted"}
    G._p("records").write_text(json.dumps(recs), encoding="utf-8")
    got = G.sign("b-9", "qa-1", True, requested_by=name, owner_id="a-made-up-maker", requested_by_id=me["user_id"])
    assert got["ok"] is False and got["reason"] == G.NOT_BOUND, ("N6: a returned place signed", got)
    assert HD.keep("someone-else", name, "a made-up tool", {}, "", None)[HD.REVIEWER_ID] is None, "N6: a hold"
    assert not oi.entry_is_mine(me, name, HD.roster()[name], "account_id", None, oi.STATED_ONLY), "N6"
    HD.engage(name, "a made-up nurse", "the administrator")
    assert HD.on_roster(me) is True, "N6: granted afresh, the place opens"
