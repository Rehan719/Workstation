"""G55 (merged round "The Workstation's own engines": W1923 (P6.13 clauses 1-2), W1924 (P6.13 clause 3), W1925 (P6.14
clause 1) and W1927 (P6.14 clause 2); rows FU-2833 and FU-2834's clauses 1-2). One guard per item (test_w1923_,
test_w1924_, test_w1925_, test_w1927_) and the round's own (test_g55_). Every input here is made up; the web page is
served on the loopback literal 127.0.0.1 by this file; no redirect is followed; nothing connects outward; no switch is
set outside monkeypatch; nothing is approved, committed, released or deleted. The native engines (a stand-in
transcriber, ffmpeg) run only in the namespace box, and a test that needs the box skips where it is not evaluable."""
from __future__ import annotations

import http.server
import io
import json
import os
import pathlib
import socket
import stat
import struct
import sys
import threading
import wave
import zipfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
D = "/api/v1/describe"


# ── made-up inputs ─────────────────────────────────────────────────────────────────────────────────────────────────
def _wav(seconds=1.0, rate=16000):
    buf = io.BytesIO()
    w = wave.open(buf, "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(rate)
    w.writeframes(b"\0\0" * int(rate * seconds))
    w.close()
    return buf.getvalue()


def _box(*parts):
    body = b"".join(parts)
    return lambda typ: struct.pack(">I", 8 + len(body)) + typ + body


def _mp4(seconds=3, scale=1000):
    ftyp = struct.pack(">I", 16) + b"ftyp" + b"isom" + struct.pack(">I", 512)
    mvhd_body = bytes(4) + struct.pack(">III", 0, 0, scale) + struct.pack(">I", seconds * scale) + bytes(80)
    mvhd = struct.pack(">I", 8 + len(mvhd_body)) + b"mvhd" + mvhd_body
    hdlr_body = bytes(8) + b"vide" + bytes(12)
    hdlr = struct.pack(">I", 8 + len(hdlr_body)) + b"hdlr" + hdlr_body
    mdia = struct.pack(">I", 8 + len(hdlr)) + b"mdia" + hdlr
    trak = struct.pack(">I", 8 + len(mdia)) + b"trak" + mdia
    moov = struct.pack(">I", 8 + len(mvhd) + len(trak)) + b"moov" + mvhd + trak
    return ftyp + moov


def _zip(**members):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, b in members.items():
            z.writestr(n.replace("__", "/"), b)
    return buf.getvalue()


def _safetensors():
    h = json.dumps({"w": {"dtype": "F32", "shape": [2, 3], "data_offsets": [0, 24]},
                    "__metadata__": {"format": "pt"}}).encode()
    return struct.pack("<Q", len(h)) + h + bytes(24)


def _gguf():
    return (b"GGUF" + struct.pack("<IQQ", 3, 0, 1) + struct.pack("<Q", 20) + b"general.architecture"
            + struct.pack("<I", 8) + struct.pack("<Q", 5) + b"llama")


def _ogg_vorbis(seconds=2, rate=44100):
    ident = b"\x01vorbis" + struct.pack("<IBI", 0, 1, rate) + bytes(30 - 16)
    page = lambda gran, pkt: (b"OggS" + bytes(2) + struct.pack("<qIII", gran, 7, 0, 0) + bytes([1, len(pkt)]) + pkt)
    return page(0, ident) + page(seconds * rate, b"\x05made-up")


def _mp3(frames=77):
    head = b"\xff\xfb\x90\x64" + bytes(32) + b"Xing" + struct.pack(">II", 1, frames)
    return head + bytes(417 - len(head))


def _pb_len(num, body):
    key, out, n = (num << 3) | 2, bytearray(), len(body)
    out.append(key)
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out) + body


def _onnx():
    node = _pb_len(1, b"x") + _pb_len(2, b"y") + _pb_len(4, b"Relu")
    graph = _pb_len(1, node) + _pb_len(1, node) + _pb_len(2, b"made-up") + _pb_len(11, b"\x0a\x01x") + _pb_len(12, b"\x0a\x01y")
    return b"\x08\x08" + _pb_len(2, b"made-up maker") + _pb_len(7, graph) + _pb_len(8, b"\x10\x11")


def _post_file(client, data, name, route="file"):
    return client.post(f"{D}/{route}", files={"file": (name, data, "application/octet-stream")})


def _box_or_skip(monkeypatch):
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    from agentic_core.sandbox import namespace
    a = namespace.availability()
    if not a["available"]:
        pytest.skip(f"the namespace box is not evaluable here: {a['why']}")


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1923 (P6.13 clause 1) - DESCRIBE IN EVERY MEDIUM: READ BY A LOCAL ENGINE, OR "RECEIVED, NOT READ"; NEVER EXECUTED
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1923_each_medium_is_read_by_a_local_engine_in_a_contained_process_or_received_not_read(client):
    """S1 a data file, a saved web page and an app or model artefact are read by the platform's own reader and the
    record says what was read; S2 audio and video have only their header read, and with no transcriber or vision engine
    installed they are "received, not read" with NO words written for them (no description fabricated); S3 the engines
    route says each medium's engine and whether it is installed, the transcriber and the vision engine "not
    installed" here; S4 the record says the input was never executed and nothing is kept."""
    r = _post_file(client, b"name,amount\nbread,2\nmilk,1\n", "sales.csv")
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    assert (j["medium"], j["state"], j["kept"], j["never_executed"]) == ("data", "read", False, True)
    assert j["text"] == "A table of 2 row(s) and 2 column(s): name (text); amount (numbers)."
    j = _post_file(client, json.dumps([{"day": 1, "visits": 3}]).encode(), "v.json").json()
    assert j["state"] == "read" and "first with key(s): day, visits" in j["text"]
    j = _post_file(client, b"<html><title>Shop</title><script>steal()</script><p>We bake bread</p>"
                           b"<a href='x'>more</a></html>", "page.html").json()
    assert j["medium"] == "web" and j["state"] == "read"
    assert "We bake bread" in j["text"] and "steal" not in j["text"]
    assert j["facts"]["links_seen_not_followed"] == 1
    j = _post_file(client, _zip(run__sh=b"#!/bin/sh\necho hi", AndroidManifest__xml=b"<m/>"), "app.apk").json()
    assert (j["medium"], j["state"]) == ("artefact", "read") and j["facts"]["what"] == "an Android app"
    assert j["facts"]["members"] == 2 and j["text"] is None
    j = _post_file(client, _safetensors(), "m.safetensors").json()
    assert j["facts"]["parameters"] == 6 and j["facts"]["format"] == "safetensors"
    j = _post_file(client, _gguf(), "m.gguf").json()
    assert j["facts"]["general.architecture"] == "llama"
    j = _post_file(client, _onnx(), "m.onnx").json()
    assert (j["state"], j["facts"]["ir_version"], j["facts"]["nodes"], j["facts"]["producer_name"]) == (
        "read", 8, 2, "made-up maker"), j
    assert j["facts"]["opsets"] == [{"domain": "ai.onnx", "version": 17}] and j["text"] is None

    #  S2 - the sound and the pictures: header facts only, "received, not read", no words
    j = _post_file(client, _wav(2.0), "note.wav").json()
    assert (j["medium"], j["state"], j["text"]) == ("audio", "received, not read", None), j
    assert j["facts"]["seconds"] == 2.0 and "no local transcriber is installed" in j["said"]
    j = _post_file(client, _mp4(3), "clip.mp4").json()
    assert (j["medium"], j["state"], j["text"]) == ("video", "received, not read", None), j
    assert j["facts"]["seconds"] == 3.0 and j["facts"]["video_tracks"] == 1
    assert j["not_read"] == ["the pictures were not read: no local vision engine is installed here"]
    j = _post_file(client, _ogg_vorbis(2), "note.ogg").json()
    assert (j["state"], j["text"], j["facts"]["codec"], j["facts"]["seconds"]) == ("received, not read", None,
                                                                                   "vorbis", 2.0), j
    j = _post_file(client, _mp3(77), "note.mp3").json()
    assert (j["state"], j["text"], j["facts"]["seconds"]) == ("received, not read", None, round(77 * 1152 / 44100, 3))

    #  S3 - the engines, read now
    e = client.get(f"{D}/engines").json()["engines"]
    assert [x["state"] for x in e["audio"]] == ["installed", "not installed"]
    assert [x["state"] for x in e["artefact"]] == ["installed", "installed"]
    assert e["video"][1]["state"] == "not installed" and e["web"][0]["state"] == "off"


def test_w1923_a_program_a_pickle_or_an_unknown_kind_is_never_opened(client, tmp_path):
    """A program (ELF, PE, Mach-O, WebAssembly, a script) and a pickle (whose loading runs code: a planted one would
    write a file), by its bytes or its name, are "received, not read", only their kind recorded; the pickle's planted
    file is never written. An unknown kind is not parsed."""
    marker = tmp_path / "pickle-ran"
    import pickle

    class Planted:
        def __reduce__(self):
            return (pathlib.Path.write_text, (marker, "ran"))
    planted = pickle.dumps(Planted(), protocol=4)
    for data, name, kind in ((b"\x7fELF\x02\x01\x01", "tool", "elf"), (b"MZ\x90\x00", "setup.exe", "pe"),
                             (b"\xcf\xfa\xed\xfe", "app", "macho"), (b"\x00asm\x01", "m.wasm", "wasm"),
                             (b"#!/bin/sh\nrm -rf ~", "go.sh", "script"), (planted, "model.pkl", "pickle"),
                             (planted, "weights.bin", "pickle"),
                             (_zip(archive__data__pkl=planted), "model.pt", "pickle"),
                             (b"\x00\x01\x02", "x.bin", "unknown")):
        j = _post_file(client, data, name).json()
        assert (j["kind"], j["state"], j["text"], j["facts"]) == (kind, "received, not read", None, {}), (name, j)
        assert j["never_executed"] is True
    assert not marker.exists()


def test_w1923_the_reader_runs_only_under_the_block_with_the_network_none_and_within_its_bounds(client, monkeypatch):
    """S1 the reader's process started without the sandbox block exits 3 and reads nothing; S2 an input past a bound
    (rows, nesting) is refused by the reader, said, and nothing is read; S3 an input larger than the route's cap is
    refused 413 before any reader runs."""
    import subprocess
    from agentic_core.describe import media
    env = {k: v for k, v in os.environ.items() if not k.startswith("WS_SANDBOX")}
    p = subprocess.run([sys.executable, "-s", "-B", str(media.CHILD), "/nonexistent.json"], env=env,
                       capture_output=True, timeout=60)
    assert p.returncode == 3 and p.stdout == b""
    monkeypatch.setitem(media.READ_LIMITS, "rows", 3)
    j = _post_file(client, b"a\n" + b"1\n" * 5, "t.csv").json()
    assert j["state"] == "received, not read" and "more than 3 rows" in j["said"]
    monkeypatch.setitem(media.READ_LIMITS, "depth", 4)
    j = _post_file(client, b"[" * 10 + b"]" * 10, "deep.json").json()
    assert j["state"] == "received, not read" and "nests deeper than 4" in j["said"]
    monkeypatch.setattr(media, "MAX_BYTES", 10)
    r = _post_file(client, b"a,b\n1,2\n3,4\n", "t.csv")
    assert r.status_code == 413 and "not read" in r.json()["detail"]


class _Page(http.server.BaseHTTPRequestHandler):
    seen: list = []

    def do_GET(self):
        _Page.seen.append(self.path)
        if self.path.startswith("/moved"):
            self.send_response(302)
            self.send_header("Location", "/secret")
            self.end_headers()
            return
        body = (b"<html><title>Made-up bakery</title><script>steal()</script><p>Fresh bread daily</p>"
                b"<a href='/elsewhere'>more</a></html>")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture()
def page_server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Page)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    _Page.seen = []
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def test_w1923_a_web_page_by_address_is_off_by_default_and_passes_the_one_order_and_never_follows_a_redirect(
        client, monkeypatch, tmp_path, page_server):
    """S1 with DESCRIBE_WEB_FETCH unset nothing is sent (the loopback server sees no request) and the refusal names the
    switch; S2 with it on (and the loopback literal allowed for this test only) the page's visible text is read, its
    script not run and its link not followed; S3 a redirect is refused and its target never fetched; S4 the Owner's
    stop of everything refuses at the perimeter's HEAD before the switch is read; S5 an address with a user, another
    scheme, an address literal, a single label or a host resolving to a private address is refused unsent."""
    from agentic_core.describe import web
    monkeypatch.delenv(web.SETTING, raising=False)
    r = client.post(f"{D}/web", json={"address": f"{page_server}/"})
    assert r.status_code == 403 and r.json()["detail"]["step"] == "switch" and r.json()["detail"]["nothing_sent"]
    assert _Page.seen == []
    monkeypatch.setenv(web.SETTING, "true")
    monkeypatch.setattr(web, "_LOOPBACK_FOR_TESTS", True)
    r = client.post(f"{D}/web", json={"address": f"{page_server}/shop"})
    assert r.status_code == 200, r.text[:400]
    j = r.json()
    assert (j["state"], j["host"], j["redirects_followed"], j["kept"]) == ("read", "127.0.0.1", 0, False)
    assert "Fresh bread daily" in j["text"] and "steal" not in j["text"] and _Page.seen == ["/shop"]
    r = client.post(f"{D}/web", json={"address": f"{page_server}/moved"})
    assert r.status_code == 422 and r.json()["detail"]["step"] == "redirect"
    assert _Page.seen == ["/shop", "/moved"]                       # the redirect's /secret never fetched

    #  S4 - the perimeter's HEAD first: the Owner's stop of everything
    from agentic_core.interop import stop
    from agentic_core.mcp import grants
    monkeypatch.setattr(grants, "ledger_path", lambda: tmp_path / "g55-grants.json")   # this test's own ledger
    stop.stop("all", by="the Owner (made-up, g55)", why="g55 guard")
    r = client.post(f"{D}/web", json={"address": f"{page_server}/shop"})
    assert r.status_code == 403 and r.json()["detail"]["step"] == "perimeter:stop", r.text[:300]
    assert _Page.seen == ["/shop", "/moved"]

    #  S5 - the address
    monkeypatch.setattr(web, "_LOOPBACK_FOR_TESTS", False)
    monkeypatch.setattr(web, "_getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.0.0.7", 443))])
    for bad in ("https://user:pw@example.org/", "ftp://example.org/", "file:///etc/hosts", f"{page_server}/",
                "http://localhost/", "https://example.org:8443/", "https://intranet.example.org/"):
        with pytest.raises(web.Refused) as e:
            web.check_address(bad) if "intranet" not in bad else web.public_address("intranet.example.org")
        assert e.value.step == "address", bad
    assert _Page.seen == ["/shop", "/moved"]


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1923 (P6.13 clause 2) - THE CHIEF BY VOICE (LOCAL ONLY, NOTHING KEPT, NOTHING ARABIC) AND THROUGH THE AVATAR
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _fake_transcriber(tmp_path, words):
    d = tmp_path / "engine"
    d.mkdir(exist_ok=True)
    exe = d / "whisper-cli"
    exe.write_text("#!/usr/bin/env python3\nimport sys\na = sys.argv\nout = a[a.index('-of') + 1]\n"
                   f"open(out + '.txt', 'w', encoding='utf-8').write({words!r})\n", encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    model = d / "made-up-model.bin"
    model.write_bytes(b"made up")
    return d, model


def test_w1923_the_chief_hears_a_voice_only_by_the_local_transcriber_and_keeps_no_recording(client, monkeypatch,
                                                                                         tmp_path):
    """S1 with no transcriber installed the voice route answers 503 saying so, and nothing is sent anywhere; S2 the old
    engine's made-up words are gone: VoiceEngine.transcribe answers "" and says why; S3 with a (stand-in) local
    transcriber in the namespace box the words come back, the recording's temporary folder is gone and nothing is
    kept; S4 words holding Arabic script are not entered; S5 a recording that is not WAV is refused; S6 the avatar's
    catalogue takes "speak to the Chief" to /ceo, the Living Organisation hub (its Board tab holds the Chief's typed
    instruction for an administrator); S7 the voice engine never voices Arabic script. Review 2: the voice control
    names the AI CEO, whose chat it fills, never the Chief (FU-2918)."""
    import asyncio
    import glob
    import tempfile
    from agentic_core.describe import media
    monkeypatch.setattr(media, "TRANSCRIBER_BINARIES", ("g55-no-such-transcriber",))
    r = _post_file(client, _wav(), "v.wav", route="voice")
    assert r.status_code == 503 and "no local transcriber is installed" in r.json()["detail"]
    from agentic_core.avatars.output.voice_engine import VoiceEngine
    v = VoiceEngine({})
    p = tmp_path / "v.wav"
    p.write_bytes(_wav())
    assert asyncio.run(v.transcribe(str(p))) == "" and "no local transcriber is installed" in v.last_said
    #  review 2 of G55 - the voice is the AI CEO chat's (pages/CEOChat.tsx posts to /api/v138/ceo/chat), not the Chief's
    #  instruction (POST /api/v1/board/chief/instruct, typed only: FU-2918), so its control names the AI CEO, and the
    #  route's refusal names no Chief
    import re as _re
    chat = (ROOT / "apps/workstation-superapp/src/pages/CEOChat.tsx").read_text(encoding="utf-8")
    ctl = _re.search(r"^export const VOICE_CONTROL = '([^']*)';$", chat, _re.M)
    assert ctl and "AI CEO" in ctl.group(1) and "Chief" not in ctl.group(1), "the voice control names whom it reaches"
    assert "aria-label={recording ? 'Stop recording' : VOICE_CONTROL}" in chat and "Speak to the Chief" not in chat
    #  CHANGED ON PURPOSE (merged round G31, AP-16 W3315, 2026-12-21): the chat posts through lib/agui.ts's aguiPost
    assert "aguiPost<any>('/api/v138/ceo/chat'" in chat and "/api/v1/board/chief/instruct'" not in chat
    from agentic_core.api import describe as _d1923
    assert "Chief" not in _d1923.NO_ARABIC_BY_VOICE

    _box_or_skip(monkeypatch)
    d, model = _fake_transcriber(tmp_path, "open the quarterly plan")
    #  CHANGED ON PURPOSE (G138, FU-3428): the transcriber is used only when its coverage row is complete; here the
    #  stand-in's row is made complete, so the path past the gate is the one this guard drives (the gate's own guards
    #  are integration_tests/test_g138_model_coverage.py)
    from agentic_core.ai.native import coverage as _cov138
    monkeypatch.setattr(_cov138, "admit", lambda key, modality, build=None: {"admitted": True,
                                                                              "why": "made complete for this guard"})
    monkeypatch.setattr(media, "TRANSCRIBER_BINARIES", ("whisper-cli",))
    monkeypatch.setenv("PATH", f"{d}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv(media.TRANSCRIBER_SETTING, str(model))
    (tmp_path / "own_tmp").mkdir()                     # its own temp folder: a parallel test's file is not read as one left here
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "own_tmp"))
    before = set(glob.glob(os.path.join(tempfile.gettempdir(), "describe-voice-*")))
    r = _post_file(client, _wav(), "v.wav", route="voice")
    assert r.status_code == 200, r.text[:400]
    j = r.json()
    assert (j["text"], j["kept"], j["sent_outside"]) == ("open the quarterly plan", False, False)
    assert set(glob.glob(os.path.join(tempfile.gettempdir(), "describe-voice-*"))) == before
    _fake_transcriber(tmp_path, "\u0628\u0633\u0645 plan")
    r = _post_file(client, _wav(), "v.wav", route="voice")
    assert r.status_code == 422 and "Arabic" in r.json()["detail"]
    r = _post_file(client, b"OggS\x00\x02" + bytes(40), "v.ogg", route="voice")
    assert r.status_code == 422 and "WAV" in r.json()["detail"]

    from agentic_core.avatars.api import _suggest_areas
    assert _suggest_areas("I want to speak to the chief")[0]["route"] == "/ceo?tab=board"   # G71 (FU-2918): on purpose
    spoken = []

    async def _mock_speak(self, text, voice_profile="default"):
        from agentic_core.religious_domain.composed_text import withhold_from_voice
        spoken.append(withhold_from_voice(text)[0])
    from agentic_core.religious_domain.composed_text import holds_arabic_script
    asyncio.run(_mock_speak(None, "plan \u0628\u0633\u0645"))
    assert not holds_arabic_script(spoken[0])


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1924 (P6.13 clause 3) - A RENDERED VIDEO WHERE A LOCAL RENDERER IS INSTALLED; PRODUCT, SERVICE, PLATFORM
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _deliverable(client, kind="product", vsb_id=None):
    r = client.post("/api/v1/deliverables/produce", json={
        "type": kind, "title": f"G55 made-up {kind}", "brief": "a made-up bakery's offer", "vsb_id": vsb_id,
        "content": "## Overview\nA made-up loaf subscription.\n\n## Features\nWeekly delivery.\n"})
    assert r.status_code == 200, r.text[:300]
    return r.json()


def test_w1924_a_video_file_is_rendered_only_where_a_local_renderer_is_installed(client, monkeypatch):
    """S1 with no renderer installed mp4 stays in the catalogue, the renderer's state says "not installed", and an mp4
    export is refused 409 with that sentence (no video claimed); S2 with ffmpeg and the box, the export is an MP4 the
    platform's own reader reads back as a video of one frame per part (the card and each section) at four seconds each;
    S3 the outputs list says what the video is."""
    from agentic_core.avatars.output import multimodal_renderer as mr
    d = _deliverable(client)
    monkeypatch.setattr(mr, "RENDERER_BINARY", "g55-no-such-renderer")
    f = client.get("/api/v1/deliverables/output-formats").json()
    assert "mp4" in f["catalogue_not_yet_produced"] and "mp4" not in f["live_ids"]
    assert f["video_renderer"]["state"] == "not installed"
    r = client.get(f"/api/v1/deliverables/{d['id']}/export?format=mp4")
    assert r.status_code == 409 and "no local video renderer is installed" in r.json()["detail"]
    monkeypatch.setattr(mr, "RENDERER_BINARY", "ffmpeg")
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is not installed here")
    _box_or_skip(monkeypatch)
    from agentic_core.api import deliverables as dl
    if not dl._PNG_OK:
        pytest.skip("Pillow is not installed here")
    f = client.get("/api/v1/deliverables/output-formats").json()
    assert "mp4" in f["live_ids"] and "mp4" not in f["catalogue_not_yet_produced"]
    assert "nothing is narrated, and no word is added" in next(x for x in f["live"] if x["id"] == "mp4")["basis"]
    r = client.get(f"/api/v1/deliverables/{d['id']}/export?format=mp4")
    assert r.status_code == 200, r.text[:300]
    assert r.headers["content-type"] == "video/mp4" and r.content[4:8] == b"ftyp"
    from agentic_core.describe import media
    j = media.describe_bytes(r.content, "x.mp4")
    assert j["medium"] == "video" and j["facts"]["video_tracks"] == 1
    assert abs(j["facts"]["seconds"] - 4 * (1 + 2)) < 0.5, j["facts"]


def test_w1924_product_service_and_platform_are_output_kinds_in_an_entitys_repository(client):
    """S1 the types list holds product, service and platform; S2 the entity repository's OUTPUTS.md lists this entity's
    own deliverables by kind, says a kind with none, and never another entity's; S3 the README names the file; S4 a
    store that cannot be read is said, never shown as none."""
    types = {t["id"] for t in client.get("/api/v1/deliverables/types").json()["types"]}
    assert {"product", "service", "platform"} <= types
    from agentic_core.api import vsb
    mine = _deliverable(client, "product", vsb_id="vsb-g55mine")
    _deliverable(client, "platform", vsb_id="vsb-g55other")
    md = vsb._outputs_md({"vsb_id": "vsb-g55mine", "name": "G55 made-up"})
    assert f"`{mine['id']}`" in md and "_No service has been produced for this entity._" in md
    assert "_No platform has been produced for this entity._" in md and "vsb-g55other" not in md
    files = vsb._build_repo_files({"vsb_id": "vsb-g55mine", "name": "G55 made-up", "challenge": "made up"})
    assert files["OUTPUTS.md"] == md and "`OUTPUTS.md`" in files["README.md"]
    from agentic_core.api import deliverables as dl
    orig = dl._load
    try:
        dl._load = lambda: (_ for _ in ()).throw(OSError("unreadable"))
        assert "could not be read (OSError)" in vsb._outputs_md({"vsb_id": "vsb-g55mine"})
    finally:
        dl._load = orig


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1925 (P6.14 clause 1) - THE STAGE-2 SIMULATION, "MODEL BEFORE COMMIT" AND TWIN PRE-VALIDATION FOR A HIGH CHANGE
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
MODEL = {"title": "made-up bakery van", "assumptions": [
    {"name": "loaves", "value": 400, "stated_by": "the made-up founder"},
    {"name": "price", "value": 2.5, "unit": "GBP", "stated_by": "the made-up price list"},
    {"name": "van", "value": 600, "unit": "GBP", "stated_by": "a made-up quote"}],
    "quantities": [{"name": "takings", "expression": "loaves * price", "unit": "GBP"},
                   {"name": "left", "expression": "takings - van", "unit": "GBP"}],
    "checks": [{"quantity": "left", "at_least": 0}]}


def test_w1925_a_stage2_simulation_over_stated_assumptions_labels_every_figure_modelled_and_commits_nothing(client):
    """S1 every figure, sensitivity row and check is labelled modelled, the record commits nothing and a person
    decides; S2 an assumption nobody stated, a grammar breach (a call), an unknown field and a model asking for more
    arithmetic than one run may take are refused before anything is worked out; S3 a figure
    that cannot be worked out is said not computable, never estimated; S4 periods give a series; S5 the twin's stage-2
    route answers the level "executable model"."""
    from agentic_core.simulation import stage2
    rec = stage2.run(MODEL)
    assert rec["figures"]["takings"]["value"] == 1000.0 and rec["figures"]["left"]["value"] == 400.0
    assert {f["label"] for f in rec["figures"].values()} == {"modelled"}
    assert {s["label"] for s in rec["sensitivity"]} == {"modelled"}
    assert rec["sensitivity"][2]["effects"]["left"] == {"down": 60.0, "up": -60.0}
    assert rec["checks"][0]["holds_in_the_model"] is True and rec["checks"][0]["label"] == "modelled"
    assert (rec["commits"], rec["decided_by"]) == ("nothing", "a person") and "MODELLED" in rec["basis"]
    for bad, why in (({**MODEL, "assumptions": [{"name": "x", "value": 1}]}, "stated_by"),
                     ({**MODEL, "quantities": [{"name": "q", "expression": "__import__('os')"}]}, "not in the grammar"),
                     ({**MODEL, "run": "now"}, "no field named"),
                     ({"assumptions": [{"name": f"a{i}", "value": 1, "stated_by": "made up"} for i in range(100)],
                       "quantities": [{"name": f"q{i}", "expression": " + ".join(f"a{j}" for j in range(20))}
                                      for i in range(20)], "periods": 600}, "more than the")):
        with pytest.raises(stage2.Refused) as e:
            stage2.run(bad)
        assert why in str(e.value)
    nc = stage2.run({**MODEL, "quantities": MODEL["quantities"] + [{"name": "per", "expression": "left / 0"}]})
    assert nc["figures"]["per"]["value"] is None and "ZeroDivisionError" in nc["figures"]["per"]["not_computable"]
    s = stage2.run({"assumptions": [{"name": "g", "value": 0.5, "stated_by": "made up"}],
                    "quantities": [{"name": "n", "expression": "10 * (1 + g) ** t"}], "periods": 3})
    assert s["figures"]["n"]["value"] == [10.0, 15.0, 22.5]
    r = client.post("/api/v1/twin/stage2", json={"model": MODEL})
    assert r.status_code == 200 and r.json()["level"] == "executable model" and not r.json()["kept_on_twin"]
    assert "MODELLED" in r.json()["summary"]


def test_w1925_the_cascade_models_before_commit_and_a_high_change_is_prevalidated_by_the_model_never_decided(client):
    """S1 the cascade with a model answers model_before_commit with the modelled record and committed False; S2 a HIGH
    change's twin pre-validation runs the model and keeps its figures beside the verdict, never as the verdict (the
    verdict is decided as before, and a check holding in the model is not a pass); S3 a MEDIUM change's model is not
    run and says why; S4 a model that cannot be read is refused 422 and nothing is kept on the change."""
    r = client.post("/api/v1/cognitive/cascade", json={"problem": "made-up: buy a van?", "include_mjm": False,
                                                        "model": MODEL})
    assert r.status_code == 200, r.text[:300]
    mbc = r.json()["model_before_commit"]
    assert mbc["committed"] is False and mbc["decided_by"] == "a person"
    assert mbc["modelled"]["figures"]["left"]["label"] == "modelled"
    assert client.post("/api/v1/cognitive/cascade", json={"problem": "x", "include_mjm": False}).json()[
        "model_before_commit"] is None
    sub = client.post("/api/v1/cca/submit", json={"title": "G55 made-up key rotation", "change_type": "security_change",
                                                  "description": "made up", "rationale": "g55 guard"}).json()
    assert sub["impact_tier"] == "HIGH"
    r = client.post(f"/api/v1/cca/{sub['cca_id']}/twin-prevalidate", json={"model": {**MODEL, "run": 1}})
    assert r.status_code == 422 and "stage2_model" not in client.get(f"/api/v1/cca/{sub['cca_id']}").json()
    r = client.post(f"/api/v1/cca/{sub['cca_id']}/twin-prevalidate", json={"model": MODEL})
    assert r.status_code == 200, r.text[:300]
    tp = r.json()["twin_prevalidation"]
    assert tp["stage2"]["run"] is True and tp["stage2"]["is_the_verdict"] is False
    assert tp["stage2"]["checks"][0]["holds_in_the_model"] is True and tp["stage2"]["label"] == "modelled"
    assert tp["source"] != "stage2" and tp["verdict"] in ("pass", "fail", "not_assessable")
    assert client.get(f"/api/v1/cca/{sub['cca_id']}").json()["stage2_model"] == MODEL
    med = client.post("/api/v1/cca/submit", json={"title": "G55 made-up config", "change_type": "config_major",
                                                  "description": "made up", "rationale": "g55 guard"}).json()
    assert med["impact_tier"] == "MEDIUM"
    tp = client.post(f"/api/v1/cca/{med['cca_id']}/twin-prevalidate", json={"model": MODEL}).json()[
        "twin_prevalidation"]
    assert tp["stage2"]["run"] is False and "HIGH or CRITICAL" in tp["stage2"]["said"]


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1927 (P6.14 clause 2) - EACH FORGE FACILITY'S PROCEDURE, INPUTS AND PROVENANCE, OR A STATEMENT THAT IT HAS NONE
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1927_each_forge_facility_says_its_procedure_inputs_and_provenance_or_that_it_has_none(client, monkeypatch,
                                                                                                tmp_path):
    """S1 every stage has exactly one register row with its inputs and provenance; the Simulator's procedure is its own
    and the others say they have none; S2 the resources route carries each row; S3 a Forge run's Simulator stage given a
    model runs its own procedure (served by stage2, no model asked, labelled modelled) and the other stages say they
    have no procedure of their own; S4 a register missing a stage is said, never guessed at."""
    from agentic_core.api import forge
    fac = forge.facilities()
    assert fac["ok"] and set(fac["rows"]) == set(forge._STAGES)
    kinds = {k: r["procedure"]["kind"] for k, r in fac["rows"].items()}
    assert kinds.pop("simulator") == "own" and set(kinds.values()) == {"none"}
    assert all(r["inputs"] and r["provenance"] for r in fac["rows"].values())
    res = client.get("/api/v1/forge/resources").json()
    assert res["facilities_register"]["ok"] and all(x["facility"]["id"] == x["id"] for x in res["resources"])
    r = client.post("/api/v1/forge/run", json={"objective": "made-up: price a loaf", "stages": [
        {"type": "petri_dish", "config": {}}, {"type": "simulator", "config": {"model": MODEL}}]})
    assert r.status_code == 200, r.text[:300]
    st = r.json()["stage_outputs"]
    assert (st[1]["kind"], st[1]["served_by"], st[1]["label"]) == ("own_procedure", "stage2", "modelled")
    assert st[1]["stage2"]["figures"]["left"]["value"] == 400.0 and "(modelled)" in st[1]["output"]
    assert st[0]["kind"] == "persona_prompt" and "no procedure of its own" in st[0]["kind_basis"]
    bad = tmp_path / "FORGE_FACILITIES.json"
    doc = json.loads(forge._FACILITIES.read_text(encoding="utf-8"))
    doc["facilities"] = [x for x in doc["facilities"] if x["id"] != "reactor"]
    bad.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(forge, "_FACILITIES", bad)
    assert forge.facilities() == {"ok": False, "why": "the facilities register does not name each Forge stage "
                                                      "exactly once"}
    res = client.get("/api/v1/forge/resources").json()
    assert res["facilities_register"]["ok"] is False and res["resources"][0]["facility"] is None


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G55 - THE ROUND'S OWN: SIGNED IN, NOTHING OUTWARD BUT THE ONE GATED FETCH, NO OUTSIDE MODEL, THE SWITCHES UNTOUCHED
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g55_every_new_route_is_a_signed_in_persons_and_nothing_here_reaches_outward_or_asks_a_model(client,
                                                                                                    monkeypatch):
    """S1 with sign-in on, each new route refuses an anonymous caller 401; S2 the describe package sends only from
    web.fetch (the one httpx call), and no module of the round names a model client or the external switch; S3 none of
    the five switches is set by the round."""
    monkeypatch.setenv("AUTH_ENABLED", "true")
    for m, p in (("get", f"{D}/engines"), ("post", f"{D}/file"), ("post", f"{D}/web"), ("post", f"{D}/voice"),
                 ("post", "/api/v1/twin/stage2")):
        r = getattr(client, m)(p, **({"json": {}} if m == "post" else {}))
        assert r.status_code == 401, (p, r.status_code, r.text[:200])
    monkeypatch.delenv("AUTH_ENABLED")
    pkg = ROOT / "agentic_core" / "describe"
    sends = {f.name: f.read_text(encoding="utf-8").count("httpx.Client(") for f in pkg.glob("*.py")}
    assert sends == {"__init__.py": 0, "media.py": 0, "web.py": 1, "_media_child.py": 0}
    for f in (*pkg.glob("*.py"), ROOT / "agentic_core" / "simulation" / "stage2.py",
              ROOT / "agentic_core" / "api" / "describe.py"):
        t = f.read_text(encoding="utf-8")
        assert "openai" not in t.lower() and "anthropic" not in t.lower() and EXTERNAL not in t, f.name
        assert "gateway" not in t, f.name
    for k in FIVE:
        assert k not in (ROOT / "agentic_core" / "api" / "describe.py").read_text(encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G55 REVIEW 1 (security) - THE STAGE-2 RUN OFF THE EVENT LOOP; THE READER'S ANSWER FITS ITS CAP; SITE-LOCAL REFUSED
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g55_review1_a_stage2_run_never_holds_the_event_loop_and_each_period_is_built_once(client, monkeypatch):
    """S1 each of the four callers (the twin's stage-2 route, the cascade's model before commit, a HIGH change's twin
    pre-validation and a Forge run's Simulator stage) works the model out OFF the event loop: a run inside MAX_WORK
    takes seconds (100 assumptions, 100 quantities, 33 periods held the loop for 6 s), and on the loop it held every
    other request; S2 a quantity's names are read once per run of it, not once per period (the per-step rebuilding of
    every period's values was work MAX_WORK did not count)."""
    import asyncio
    from agentic_core.simulation import expr, stage2
    real, seen = stage2.run, []

    def spy(model):
        try:
            asyncio.get_running_loop()
            seen.append("on the loop")
        except RuntimeError:
            seen.append("off the loop")
        return real(model)
    monkeypatch.setattr(stage2, "run", spy)
    assert client.post("/api/v1/twin/stage2", json={"model": MODEL}).status_code == 200
    assert client.post("/api/v1/cognitive/cascade", json={"problem": "made-up: a van?", "include_mjm": False,
                                                           "model": MODEL}).status_code == 200
    sub = client.post("/api/v1/cca/submit", json={"title": "G55 review made-up key rotation",
                                                  "change_type": "security_change", "description": "made up",
                                                  "rationale": "g55 review 1"}).json()
    assert client.post(f"/api/v1/cca/{sub['cca_id']}/twin-prevalidate", json={"model": MODEL}).status_code == 200
    assert client.post("/api/v1/forge/run", json={"objective": "made-up: price a loaf", "stages": [
        {"type": "simulator", "config": {"model": MODEL}}]}).status_code == 200
    assert seen == ["off the loop"] * 4, seen
    monkeypatch.setattr(stage2, "run", real)

    calls = []
    real_names = expr.names
    monkeypatch.setattr(expr, "names", lambda n: calls.append(1) or real_names(n))
    m = {"assumptions": [{"name": "a", "value": 2.0, "stated_by": "made up"}],
         "quantities": [{"name": "q", "expression": "a * t"}, {"name": "r", "expression": "q + 1"}], "periods": 50}
    rec = stage2.run(m)
    assert rec["figures"]["r"]["value"][-1] == 99.0
    assert rec["sensitivity"][0]["effects"]["r"] == {"down": -9.8, "up": 9.8}
    assert len(calls) == 2 * 3, len(calls)              # two quantities, three runs (base, down, up); not x 50 periods


def test_g55_review1_the_readers_answer_fits_its_cap_and_a_site_local_address_is_not_public(client, monkeypatch):
    """S1 a saved page of 200,000 characters outside the Basic Multilingual Plane (inside READ_LIMITS["chars"]; each
    escapes to 12 bytes) is READ, not refused as "stopped at a limit"; S2 a safetensors header of 200,000 made-up kinds
    is read with its kinds listed to 40 and counted whole; S3 a host resolving to fec0::/10 (site-local) is refused."""
    j = _post_file(client, ("<p>" + "\U0001F35E" * 200_000 + "</p>").encode("utf-8"), "bread.html").json()
    assert (j["state"], len(j["text"])) == ("read", 200_000), str(j.get("said"))[:200]
    h = json.dumps({f"t{i}": {"dtype": f"K{i:014d}", "shape": [1]} for i in range(200_000)}).encode()
    j = _post_file(client, struct.pack("<Q", len(h)) + h, "kinds.safetensors").json()
    assert j["state"] == "read", str(j.get("said"))[:200]
    assert (len(j["facts"]["dtypes"]), j["facts"]["dtype_count"], j["facts"]["tensors"]) == (40, 200_000, 200_000)
    from agentic_core.describe import web
    monkeypatch.setattr(web, "_getaddrinfo", lambda *a, **k: [(10, 1, 6, "", ("fec0::7", 443, 0, 0))])
    with pytest.raises(web.Refused) as e:
        web.public_address("site.example.org")
    assert e.value.step == "address"


def test_g55_review1_describe_uploads_at_once_are_capped_with_429_and_every_slot_is_given_back(client, monkeypatch):
    """S1 with the cap at 1 and one upload held inside the reader, a second upload (file or voice) is refused 429 with
    nothing read; S2 the held upload then finishes and its slot is given back; S3 a refused upload (not a form, or a
    reader refusal) gives its slot back too, so the cap never leaks shut."""
    from agentic_core.api import describe as api
    from agentic_core.describe import media
    assert api.UPLOADS_AT_ONCE >= 1
    monkeypatch.setattr(api, "UPLOADS_AT_ONCE", 1)
    inside, go = threading.Event(), threading.Event()
    real = media.describe_bytes

    def held(data, name):
        inside.set()
        assert go.wait(30)
        return real(data, name)

    monkeypatch.setattr(media, "describe_bytes", held)
    out = {}
    t = threading.Thread(target=lambda: out.setdefault("r", _post_file(client, b"a,b\n1,2\n", "held.csv")))
    t.start()
    try:
        assert inside.wait(30)
        assert api.uploads_busy() == 1
        r = _post_file(client, b"a,b\n3,4\n", "second.csv")
        assert r.status_code == 429, (r.status_code, r.text[:200])
        assert "nothing of this one was read" in r.json()["detail"]
        monkeypatch.setattr(media, "transcriber_state", lambda: {"state": "installed", "said": "made-up"})
        r = _post_file(client, _wav(0.1), "v.wav", route="voice")
        assert r.status_code == 429, (r.status_code, r.text[:200])
    finally:
        go.set()
        t.join(60)
    assert out["r"].status_code == 200 and out["r"].json()["kept"] is False
    assert api.uploads_busy() == 0
    monkeypatch.setattr(media, "describe_bytes", real)
    assert client.post(f"{D}/file", data={"x": "1"}).status_code == 422
    assert api.uploads_busy() == 0
    assert _post_file(client, b"a,b\n5,6\n", "after.csv").status_code == 200
    assert api.uploads_busy() == 0
