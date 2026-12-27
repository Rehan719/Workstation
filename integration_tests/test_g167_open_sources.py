"""G167 (P6.16, P6.17, P6.18): what openly licensed sources allow. The runtime for a speech model of the kind that names a
sound for each moment, driven on a tiny MADE-UP model only (g167_stand_in.py: no voice, no download); the two published
models and two small sets as read, none in use; the Owner's Qur'an text steps, on a made-up file of the same shape."""
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "integration_tests")) if p not in sys.path]

import g167_stand_in as made_up  # noqa: E402
from agentic_core.religious_domain.recitation_scoring import _acoustic_child as child  # noqa: E402
from agentic_core.religious_domain.recitation_scoring import acoustic_runtime as rt  # noqa: E402
from agentic_core.religious_domain.recitation_scoring import fixtures, model, pipeline  # noqa: E402
from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, Passage, Unit  # noqa: E402

posix = pytest.mark.skipif(sys.platform == "win32", reason="the runtime opens on Linux only")
X = "agentic_core/religious_domain/recitation_scoring/"


def _script(name):
    spec = importlib.util.spec_from_file_location("_g167_" + name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def _json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _passage():
    """Made-up units, no verse: four words, a necessary madd in the third. Sounds the made-up model tells apart: it mixes
    up some others (a d after a gap), which is its own weakness and says nothing of a real one."""
    u = [(1, "q", "c"), (1, "a", "v"), (1, "l", "c"), (1, "a", "v"), (2, "b", "c"), (2, "i", "v"), (2, "s", "c"), (2, "a", "v"),
         (3, "n", "c"), (3, "a", "v", 6.0, "madd_necessary"), (3, "l", "c", 2.0), (3, "a", "v"), (4, "f", "c"), (4, "u", "v")]
    return Passage([Unit(*x, *(() if len(x) > 3 else (1.0,))) for x in u], 4, False)


@pytest.fixture(scope="module")
def weights():
    return made_up.safetensors(made_up.tensors())


@pytest.fixture
def set_up(tmp_path, monkeypatch, weights):
    def go(**k):
        entry = made_up.write(tmp_path / "model", **{"weights": weights, **k})
        (tmp_path / "entry.json").write_text(json.dumps(entry), encoding="utf-8")
        monkeypatch.setattr(model, "_register_path", lambda: tmp_path / "entry.json")
        return entry
    return go


#  ── the runtime ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_g167_the_network_gives_the_numbers_the_published_one_gives():
    """The numpy network against numbers the reference class gave for the same made-up weights and noise."""
    ref = _json("integration_tests/fixtures_g167_reference.json")
    rng = np.random.default_rng(167)
    t = {k: rng.normal(0, 0.5, s).astype(np.float32) for k, s in sorted(ref["shapes"].items())}
    x = np.random.default_rng(16).normal(0, 0.1, 6640).astype(np.float32)
    z = child.Net(np, t, ref["network"]).run(child.features(np, x))
    assert z.shape == (10, 43) and np.abs(z[:, :6] - np.array(ref["ref"])).max() < 0.002


@posix
def test_g167_a_named_model_is_opened_in_its_own_process_and_held_by_the_coverage_gate(set_up, tmp_path, monkeypatch):
    """Everything between the Owner's entry and the pipeline, on the made-up model: held for every route; opened only for
    the calibration's command; a planted sound is found; the take is in no file; the process has no network."""
    set_up()
    m, why = model.load()
    assert m is None and "coverage gate" in why and "not kept" in why
    m, why = model.load(measure=True)
    assert m is not None and why == ""
    from agentic_core.sandbox import contain
    seen, real = {}, contain.spawn_pipes

    def spy(argv, cwd, env, **k):
        folder = pathlib.Path(argv[-1]).parent
        seen.update(env=env, files={p.name for p in folder.rglob("*") if p.is_file()}, folder=folder,
                    request=json.loads(pathlib.Path(argv[-1]).read_text(encoding="utf-8")))
        return real(argv, cwd, env, **k)
    monkeypatch.setattr(contain, "spawn_pipes", spy)
    p = _passage()
    clean = pipeline.run(p, fixtures.take(p), m)
    assert seen["env"]["WS_SANDBOX_NET"] == "none" and not seen["folder"].exists()
    assert seen["files"] == {"request.json", "sitecustomize.py"}
    assert set(seen["request"]) == {"weights", "sha256", "network", "most"}, "the take is on no file"
    words = lambda o: {(f["rule"], f["word"]) for f in o["findings"] if f["rule"].startswith("word_")}      # noqa: E731
    changed = pipeline.run(p, fixtures.take(p, swap={4: "sh"}), m)
    assert ("word_substituted", 2) in words(changed) - words(clean), (words(clean), words(changed))
    assert {f["word"] for f in clean["findings"] if f["rule"] == "word_substituted"} == set()


@posix
def test_g167_weights_changed_after_they_were_checked_are_not_used(set_up, tmp_path, weights):
    """The process hashes the very bytes it uses: a file swapped between the check and the run gives no answer."""
    set_up()
    m, _ = model.load(measure=True)
    f = tmp_path / "model" / "model.safetensors"
    f.write_bytes(weights[:-4] + b"\0\0\0\1")
    with pytest.raises(rt.NotRun, match="SHA-256|digest"):
        m.log_posteriors(fixtures.take(_passage()))
    assert model.load(measure=True) == (None, model.DIGEST_MISMATCH)


def test_g167_a_model_it_does_not_know_is_never_guessed_at(set_up):
    """A pickle, another kind of network, a sign it does not know, a class no sign stands for, no settings file."""
    last = len(rt.SYMBOLS)                       # the snatched u: its class keeps other signs, so only the sign is odd
    odd = {rt.LEVEL: {**{k: v for k, v in made_up.VOCAB[rt.LEVEL].items() if v != last}, chr(0x41): last}}
    few = {rt.LEVEL: dict(list(made_up.VOCAB[rt.LEVEL].items())[:20])}
    for k in ({"fmt": "pytorch_pickle"}, {"config": {**made_up.CONFIG, "model_type": "another_kind"}}, {"vocab": odd},
              {"config": {**made_up.CONFIG, "adapter_act": "gelu"}},
              {"vocab": few, "config": {**made_up.CONFIG, "level_to_vocab_size": {rt.LEVEL: 20}}}):
        set_up(**k)
        assert model.load(measure=True) == (None, model.NO_RUNTIME), k
    set_up()
    entry = json.loads(model._register_path().read_text(encoding="utf-8"))
    assert rt.open_model(entry, [], measure=True) == (None, model.NO_RUNTIME)


def test_g167_not_on_a_machine_whose_memory_cannot_be_limited(set_up, monkeypatch):
    entry = set_up()
    listed = model._listed(pathlib.Path(entry["manifest"]))
    monkeypatch.setattr(rt, "RUNS_HERE", False)
    assert rt.open_model(entry, listed, measure=True) == (None, rt.NOT_HERE)


def test_g167_nothing_new_is_silence_only_where_the_take_is_quiet_and_one_take_runs_at_a_time():
    """The blank holds the last sound where there is sound, and is silence where there is none."""
    classes = [rt.HOLD, "a", "b"]
    x = np.r_[np.full(1600, 0.3), np.zeros(1600)].astype(np.float32)
    logp = np.log(np.array([[1e-6, 1 - 2e-6, 1e-6], [1 - 2e-6, 1e-6, 1e-6], [1 - 2e-6, 1e-6, 1e-6], [1 - 2e-6, 1e-6, 1e-6]]))
    got = [CLASSES[i] for i in rt.to_classes(logp, classes, x, 18).argmax(1)]
    assert got[:9] == ["a"] * 9 and got[-6:] == ["sil"] * 6, got
    m = rt.ContainedModel(pathlib.Path("none"), "0" * 64, {}, classes)
    assert rt._ONE.acquire(blocking=False)
    try:
        with pytest.raises(rt.NotRun, match="could not read a recording just now"):
            m.log_posteriors(np.zeros(16000, dtype=np.float32))
    finally:
        rt._ONE.release()


def test_g167_only_the_calibration_s_command_opens_a_model_past_the_gate():
    """measure=True is passed by scripts/recitation_calibration.py alone; and a route never waits on the event loop."""
    hits = [p.relative_to(ROOT).as_posix() for d in ("agentic_core", "scripts") for p in (ROOT / d).rglob("*.py")
            if "node_modules" not in p.parts and re.search(r"(load|said|open_model)\([^)\n]*measure=True",
                                                           p.read_text(encoding="utf-8", errors="replace"))]
    assert hits == [X + "model.py", "scripts/recitation_calibration.py"], hits      # model.said passes on what it was asked
    assert (ROOT / X / "model.py").read_text(encoding="utf-8").count("measure=True)") == 1
    init = (ROOT / X / "__init__.py").read_text(encoding="utf-8")
    assert init.count("await asyncio.to_thread(_pipeline.run,") == 2 and "= _pipeline.run(" not in init


def _ends(fn, seconds):
    """What fn raised (or None), with a limit on the wait: a call that never ends fails the guard, not the run."""
    import threading
    said = []

    def go():
        try:
            fn()
            said.append(None)
        except Exception as e:                   # noqa: BLE001 - what it said is what is checked
            said.append(e)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(seconds)
    assert said, "it never ended"
    return said[0]


@posix
def test_g167_r2_a_process_that_never_reads_is_ended_and_the_next_take_is_not_shut_out(set_up, tmp_path, monkeypatch):
    """Review 2: the take is longer than a pipe holds, so the write itself waited for ever, past the time limit."""
    set_up()
    m, _ = model.load(measure=True)
    stuck = tmp_path / "stuck.py"
    stuck.write_text('import sys, time\nprint(\'{"ready": true}\', flush=True)\ntime.sleep(60)\n', encoding="utf-8")
    monkeypatch.setattr(rt, "CHILD", stuck)
    monkeypatch.setattr(rt, "SECONDS", 2)
    e = _ends(lambda: m.log_posteriors(np.full(48000, 0.1, dtype=np.float32)), 20)
    assert isinstance(e, rt.NotRun) and not rt._ONE.locked(), e


@posix
def test_g167_r2_a_pipe_put_where_the_weights_were_is_refused_not_waited_for(tmp_path):
    os.mkfifo(tmp_path / "w")
    e = _ends(lambda: child.read_checked(str(tmp_path / "w"), "0" * 64, 100), 5)
    assert isinstance(e, child.Refuse), e


@posix
def test_g167_r2_the_settings_are_those_of_the_manifest_that_was_checked(set_up, tmp_path, monkeypatch):
    """The manifest and the vocabulary are changed together once every digest held: the signs' order would be another's."""
    set_up()
    folder, real = tmp_path / "model", model._hash_regular
    other = {rt.LEVEL: dict(zip(made_up.VOCAB[rt.LEVEL], [0, *reversed(range(1, len(rt.SYMBOLS) + 1))]))}

    def hashed(path, *a):
        got = real(path, *a)
        if path.name == "vocab.json":
            was = hashlib.sha256((folder / "vocab.json").read_bytes()).hexdigest()
            (folder / "vocab.json").write_text(json.dumps(other), encoding="utf-8")
            now = hashlib.sha256((folder / "vocab.json").read_bytes()).hexdigest()
            (folder / "manifest.txt").write_text((folder / "manifest.txt").read_text().replace(was, now))
        return got
    monkeypatch.setattr(model, "_hash_regular", hashed)
    monkeypatch.setattr(model, "_verified", {"key": None})
    assert model.load(measure=True) == (None, model.DIGEST_MISMATCH)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the limit is read from /proc")
def test_g167_r2_the_process_holding_the_take_leaves_no_copy_of_its_memory(set_up, monkeypatch):
    """Before the take is sent the process has given up its core file (1 byte: a collecting program is refused too)."""
    import resource
    import time
    from agentic_core.sandbox import contain
    set_up()
    m, _ = model.load(measure=True)
    real, seen, limits = contain.Pipes.send, [], resource.getrlimit(resource.RLIMIT_CORE)

    def send(self, line):
        for _i in range(400):                    # the process reads the weights first, then waits for the take
            text = pathlib.Path(f"/proc/{self._p.pid}/limits").read_text()
            seen.append(re.search(r"Max core file size +(\S+) +(\S+)", text).groups())
            if seen[-1] in (("1", "1"), ("0", "0")):
                break
            time.sleep(0.02)
        return real(self, line)
    monkeypatch.setattr(contain.Pipes, "send", send)
    resource.setrlimit(resource.RLIMIT_CORE, (limits[1], limits[1]))
    try:
        m.log_posteriors(fixtures.take(_passage()))
    finally:
        resource.setrlimit(resource.RLIMIT_CORE, limits)
    assert seen[-1] == (("0", "0") if limits[1] == 0 else ("1", "1")), seen[-1]


def test_g167_r2_silence_and_a_broken_take_are_said_never_scored(set_up, monkeypatch):
    """A muted microphone was answered with every word left out, at 0.98; a start that fails is said, not an error."""
    m = rt.ContainedModel(pathlib.Path("none"), "0" * 64, {}, [rt.HOLD, "a"])
    x = np.full(16000, 0.1, dtype=np.float32)
    for bad, says in ((x * 0, "no sound"), (x * 1e-3, "no sound"), (np.r_[x, np.nan].astype(np.float32), "not whole"),
                      (np.r_[np.inf, x].astype(np.float32), "not whole"), (x[:0], "too short")):
        with pytest.raises(rt.NotRun, match=says):
            m.log_posteriors(bad)
    from agentic_core.sandbox import contain
    import subprocess

    def fails(e):
        def go(*a, **k):
            raise e
        return go
    for where, name, e in ((contain, "spawn_pipes", subprocess.SubprocessError("x")), (rt.tempfile, "mkdtemp", OSError("x"))):
        with monkeypatch.context() as mp:
            mp.setattr(where, name, fails(e))
            with pytest.raises(rt.NotRun, match="just now"):
                m.log_posteriors(x)
        assert not rt._ONE.locked()


def test_g167_r2_a_child_is_told_when_the_model_goes_away_after_it_was_ready(monkeypatch):
    import asyncio
    from agentic_core.religious_domain import recitation_scoring as rs

    async def text(s, a):
        return "x"
    monkeypatch.setattr(rs._pipeline, "child_status", lambda: {"ready": True})
    monkeypatch.setattr(rs, "_verse_text", text)
    monkeypatch.setattr(rs._phonemes, "derive", lambda *a, **k: _passage())
    monkeypatch.setattr(rs._model, "load", lambda: (None, model.DIGEST_MISMATCH))
    out = asyncio.run(rs.child_score({}, rs._audio.to_wav(np.full(16000, 0.1)), "1:1"))
    assert out["scored"] is False and out["kept"] is False and out["said"] == pipeline.CHILD_NOT_READY and "tips" not in out


#  ── the sources ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_g167_the_two_models_and_two_sets_are_read_and_none_is_in_use():
    rows = {r["id"]: r for r in _json("docs/SOURCES.json")["rows"]}
    slot = rows["recitation-acoustic-model"]
    assert slot["status"] == "named_not_read" and "not in force" in slot["prepared"]["by"]
    for i in ("phoneme-model-a", "phoneme-model-b", "qdat-bench"):
        assert rows[i]["permits"] == [] and rows[i]["read_on"] == "2026-12-26" and rows[i]["not_read"], i
    for i in ("phoneme-model-a", "phoneme-model-b"):
        assert "Open: " in rows[i]["open_question"] and "does not settle the rights in" in rows[i]["permits_basis"], i
    assert "is NOT under this licence" in rows["phoneme-model-a"]["says"], "the successor's licence is told apart"
    assert "never a calibration" in rows["islamiceval-2025-subtask-1"]["permits"][0]
    for i in ("qdat-bench", "islamiceval-2025-subtask-1"):
        assert "It does not meet it" in rows[i]["against_accept"], i
    for p in (ROOT / X).glob("*.py"):
        t = p.read_text(encoding="utf-8").lower()
        named = [n.split("/")[1].lower() for i in ("phoneme-model-a", "phoneme-model-b") for n in rows[i]["names"]]
        assert len(named) == 2 and not any(n in t for n in named), p.name


def test_g167_the_owner_s_questions_are_two_sentences_each_and_open():
    rows = {r["title"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}
    asked = [r for t, r in rows.items() if r["source"] == "G167" and t.startswith("OWNER: ")]
    assert len(asked) == 3
    for r in asked:
        q = re.search(r'QUESTION FOR THE OWNER: "([^"]+)"', r["why"]).group(1)
        assert len(re.findall(r"[.?](?= |$)", q)) == 2, q
        assert r["owner_gated"] is True and r["slot"] == "OWNER"


#  ── the Qur'an text file ─────────────────────────────────────────────────────────────────────────────────────────
def _whole():
    """6,236 made-up lines of the file's shape, plain letters by code point; no word of the Qur'an."""
    out = [f"{s}|{a}|{chr(0x628 + (s + a) % 3)}{chr(0x62D)} {chr(0x62F)}" for s, a in
           ((n // 55 + 1, n % 55 + 1) for n in range(6236))]
    return ("\r\n".join(out) + "\r\n\r\n# a made-up notice where the Tanzil Project's would be\r\n").encode("utf-8")


def test_g167_the_text_command_takes_the_whole_file_unchanged_and_no_altered_one(tmp_path, monkeypatch, capsys):
    """The command the Owner runs, on a made-up file of the whole shape in a copy of the tree's two registers."""
    pin = _script("pin_quran_text")
    good = _whole()
    for rel in ("docs/SOURCES.json", pin.SCAN):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes((ROOT / rel).read_bytes())
    #  review 2: the copy pins nothing, whatever the tree pins, so the Owner's file landing does not turn this red
    src, scan = tmp_path / "docs/SOURCES.json", tmp_path / pin.SCAN
    doc = json.loads(src.read_text(encoding="utf-8"))
    next(r for r in doc["rows"] if r["id"] == pin.ROW)["dataset_pins"] = {}
    src.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    scan.write_text(re.sub(r"(?m)^DATASET_PINS: .*\n", lambda _: pin.NO_PINS, scan.read_text(encoding="utf-8")),
                    encoding="utf-8", newline="\n")
    monkeypatch.setattr(pin, "ROOT", tmp_path)
    f = tmp_path / "quran-uthmani.txt"

    def run(raw, chosen=None):
        for fn in (pin.verify, pin.place):
            fn.__defaults__ = tuple(hashlib.sha256(good if chosen is None else chosen).hexdigest()
                                    if isinstance(d, str) else d for d in fn.__defaults__)
        f.write_bytes(raw)
        code = pin.main(["--check", str(f)])
        return code, capsys.readouterr().out
    letter = good.replace(chr(0x62F).encode(), chr(0x630).encode(), 1)
    for raw, says in ((letter, "6236 different verses in 6236 lines"), (good.replace(b"\r\n", b"\n"), "line ends: plain (LF)"),
                      (good.split(b"\r\n", 1)[1], "6235 different verses"), (good.replace(b"Tanzil", b"nobody"), "notice: missing"),
                      (good.replace(b"\r\n", b"\r\n\r\n", 1), "size:"), (b"\xff" + good, "not UTF-8")):
        code, out = run(raw)
        assert code == 2 and out.startswith(pin.NOT_CHOSEN) and says in out, (says, out)
        assert not re.search("[" + chr(0x600) + "-" + chr(0x6FF) + "]", out), "no verse is printed"
    short = good.split(b"\r\n", 1)[1]
    assert run(short, chosen=short)[1].startswith(pin.NOT_SHAPED)
    bare = good.replace(b"Tanzil", b"nobody")
    assert run(bare, chosen=bare)[1].startswith(pin.NO_NOTICE)
    assert run(good) == (0, "this is the file the Owner chose, whole; nothing was written\n")
    assert not (tmp_path / pin.PLACE).exists()
    assert pin.main([str(f)]) == 0 and (tmp_path / pin.PLACE).read_bytes() == good
    from agentic_core.ai import quran_arabic_gate as qag
    assert qag.tracked_pins(tmp_path) == {pin.PLACE: hashlib.sha256(good).hexdigest()}


def test_g167_r2_git_takes_the_text_file_where_the_command_puts_it():
    """The tree ignores *.txt, so the Owner's git add was refused and the pins would have been committed without the file."""
    import shutil
    import subprocess
    if not (ROOT / ".git").exists() or not shutil.which("git"):
        pytest.skip("not a git checkout")
    got = subprocess.run(["git", "check-ignore", "-q", "--no-index", _script("pin_quran_text").PLACE], cwd=ROOT)
    assert got.returncode == 1, "git ignores the Qur'an text file"
    note = next(r for r in _json("docs/FOLLOWUPS.json")["items"] if r["id"] == "FU-2164")["note"]
    named = set(re.findall(r"test_[gw][0-9]+_[a-z0-9_]{20,}", note))
    defined = {n for p in (ROOT / "integration_tests").glob("test_*.py")
               for n in re.findall(r"(?m)^def (test_\w+)", p.read_text(encoding="utf-8"))}
    assert len(named) == 7 and named <= defined, "a test the landing round must change is named as it is written"


def test_g167_the_owner_s_steps_give_the_command_what_it_checks_and_what_stays_held():
    s = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    part = " ".join(s.split("## The Qur'an text file (P6.18", 1)[1].split("\n## ", 1)[0].split())
    pin = _script("pin_quran_text")
    for w in ("https://tanzil.net/download/", "Uthmani", "Text (with aya numbers)", "python scripts\\pin_quran_text.py --check",
              "6,236 verses", "notice", "H23", "H34", "commercial", f"{pin.CHOSEN_BYTES:,} bytes", pin.PLACE, "NOT CHECKED"):
        assert w in part, w
    holds = {h["id"]: h for h in _json("docs/HOLDS_REGISTER.json")["holds"]}
    assert all(holds[h].get("released_on") is None for h in ("H21", "H22", "H23", "H34"))
    #  CHANGED ON PURPOSE (merged round G187, FU-2164): the steps are done, and what they leave held is still held
    assert pin._gate().tracked_pins() == {pin.PLACE: pin.CHOSEN_SHA256} and pin.CHOSEN_SHA256.startswith("7f30c647")


#  ── review 1: religion and honesty ──────────────────────────────────────────────────────────────────────────────
def test_g167r1_the_text_command_works_on_a_windows_checkout(tmp_path):
    """Git for Windows writes the two registers with CRLF: the command still pins, keeps each file's own line ends, and a
    refusal puts them back as they were."""
    pin = _script("pin_quran_text")
    from agentic_core.ai import quran_arabic_gate as qag
    for ends in (b"\r\n", b"\n"):
        root = tmp_path / str(len(ends))
        for rel in ("docs/SOURCES.json", pin.SCAN):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            raw = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
            #  CHANGED ON PURPOSE (merged round G187): the tree pins the Owner's file; the copy starts with no pin
            if rel == pin.SCAN:
                raw = re.sub(r"(?m)^DATASET_PINS: .*\n", lambda _: pin.NO_PINS, raw.decode("utf-8")).encode("utf-8")
            else:
                doc = json.loads(raw)
                next(r for r in doc["rows"] if r["id"] == pin.ROW)["dataset_pins"] = {}
                raw = (json.dumps(doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
            (root / rel).write_bytes(raw.replace(b"\n", ends))
        was = {rel: (root / rel).read_bytes() for rel in ("docs/SOURCES.json", pin.SCAN)}
        good, sha = _whole(), hashlib.sha256(_whole()).hexdigest()
        bad = good.replace(b"1|2|", b"1|x|", 1)
        with pytest.raises(pin.Refused):
            pin.place(bad, root=root, chosen=hashlib.sha256(bad).hexdigest())
        assert {rel: (root / rel).read_bytes() for rel in was} == was and not (root / pin.PLACE).exists()
        assert pin.place(good, root=root, chosen=sha) == (pin.PLACE, sha)
        assert (root / pin.PLACE).read_bytes() == good and qag.tracked_pins(root) == {pin.PLACE: sha}
        for rel in was:
            now = (root / rel).read_bytes()
            assert now.count(ends) == now.count(b"\n") > 0, (rel, "one kind of line end, the checkout's own")


def test_g167r1_the_owner_s_steps_stop_where_the_page_is_not_as_written_and_check_what_git_kept():
    s = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    part = " ".join(s.split("## The Qur'an text file (P6.18", 1)[1].split("\n## ", 1)[0].split())
    for w in ("If either choice is not there under that name, or the page shows another version than 1.1, stop",
              "Never type, paste or correct any of the text", "Never edit the file to make it pass", "git status --short",
              "git switch -c quran-text-file origin/int-base", "Test-Path scripts\\pin_quran_text.py", "git hash-object --no-filters",
              "git rev-parse HEAD:docs/quran/tanzil-uthmani-v1.1.txt", "If they differ, do not push", "Do not merge it",
              "a scholar still confirms it"):
        assert w in part, w
    #  the file the Owner's laptop session found on 26 December comes first; a new download is the exception
    q = '$q = "$HOME\\.workstation\\datasets\\quran-text\\tanzil-uthmani-v1.1\\quran-uthmani.txt"'
    for w in (q, 'pin_quran_text.py --check "$q"', 'pin_quran_text.py "$q"', '--no-filters "$q"', "in your own words",
              "Nothing is guessed here", "the original stays where it is"):
        assert w in part, w
    assert "Downloads" not in part and part.index(q) < part.index("If the file is gone (the exception only)")
    assert part.index("If the file is gone (the exception only)") < part.index("https://tanzil.net/download/")
    assert part.index("git rev-parse HEAD:") < part.index("git push"), "the bytes are checked before anything is pushed"
    assert not re.search("[" + chr(0x600) + "-" + chr(0x6FF) + "]", part)


def test_g167r1_what_is_not_known_is_said_and_each_question_carries_a_recommendation():
    rows = {r["id"]: r for r in _json("docs/SOURCES.json")["rows"]}
    slot, a = rows["recitation-acoustic-model"]["prepared"], rows["phoneme-model-a"]
    assert slot["candidates"] == ["phoneme-model-a"] and slot["read_and_not_offered"] == ["phoneme-model-b"]
    assert "Tarteel ASR" in a["says"] and "wrote the words down was made from" in a["not_read"]
    items = _json("docs/FOLLOWUPS.json")["items"]
    asked = {r["title"]: r for r in items if r["source"] == "G167" and r["title"].startswith("OWNER: ")}
    lists = [" ".join((ROOT / f).read_text(encoding="utf-8").split()) for f in
             ("docs/FABLE_DELIVERY_PROMPT.md", "docs/RESUME_ON_MY_MACHINE.md")]
    for r in asked.values():
        said = re.search(r"RECOMMENDED: ([^.]+\.)", r["why"]).group(1)
        assert all("Recommended: " + said in t for t in lists), r["title"]
    rights = next(r["why"] for t, r in asked.items() if "recordings' rights" in t)
    assert "not cleared by it either" in rights and "EveryAyah" in rights and "licence line is blank" in rights
    coarse = next(r["why"] for r in items if r["source"] == "G167" and "too coarsely" in r["title"])
    assert "nobody would be told wrongly" not in coarse and "pipeline.learner_view" in coarse
    text = next(r for r in items if r["title"].startswith("The licensed Quran text dataset is not in the tree"))
    assert "Basmala" in text["note"] and "made-up letters today" in text["note"]


def test_g167r1_no_learner_can_see_a_finding_from_the_runtime(set_up):
    """Even a model named and opened by the Owner gives no route anything: the gate's calibration cell is not met."""
    from agentic_core.ai.native import coverage
    set_up()
    assert model.load()[0] is None and pipeline.child_status()["ready"] is False
    row = next(r for r in coverage.matrix()["rows"] if r["key"] == "engine:speech_acoustic")
    assert row["items"]["domain_calibration"]["met"] is False
    from agentic_core.religious_domain.recitation_scoring import calibration, scope
    assert not any(calibration.is_calibrated(r) for r in scope.RULES)


def test_g167r1_the_file_is_taken_from_a_dot_folder_left_as_it_was_and_its_folder_is_named_nowhere(tmp_path, monkeypatch, capsys):
    """The Owner's file lies under a folder whose name starts with a dot: it is read there, copied, never changed, and the
    folder is in nothing the command prints or writes, a refusal and an unreadable path included."""
    pin = _script("pin_quran_text")
    good = _whole()
    root, home = tmp_path / "clone", tmp_path / "a-made-up-home" / ".workstation" / "datasets" / "tanzil-uthmani-v1.1"
    home.mkdir(parents=True)
    for rel in ("docs/SOURCES.json", pin.SCAN):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes((ROOT / rel).read_bytes())
    #  CHANGED ON PURPOSE (merged round G187): the tree pins the Owner's file; the copy starts with no pin
    src, scan = root / "docs/SOURCES.json", root / pin.SCAN
    doc = json.loads(src.read_text(encoding="utf-8"))
    next(r for r in doc["rows"] if r["id"] == pin.ROW)["dataset_pins"] = {}
    src.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    scan.write_text(re.sub(r"(?m)^DATASET_PINS: .*\n", lambda _: pin.NO_PINS, scan.read_text(encoding="utf-8")),
                    encoding="utf-8", newline="\n")
    monkeypatch.setattr(pin, "ROOT", root)
    for fn in (pin.verify, pin.place):
        monkeypatch.setattr(fn, "__defaults__", tuple(hashlib.sha256(good).hexdigest() if isinstance(d, str) else d
                                                      for d in fn.__defaults__))
    f = home / "quran-uthmani.txt"
    f.write_bytes(good)
    was = (f.stat().st_mtime_ns, f.stat().st_ino)
    (home / "other.txt").write_bytes(good + b"x")
    codes = [pin.main(a) for a in (["--check", str(f)], ["--check", str(home / "other.txt")], ["--check", str(home / "none.txt")],
                                   ["--check", str(home)], [str(f)], [str(f)])]
    out = "".join(capsys.readouterr())
    assert codes == [0, 2, 2, 2, 0, 2], out
    assert f.read_bytes() == good and (f.stat().st_mtime_ns, f.stat().st_ino) == was
    assert sorted(p.name for p in home.iterdir()) == ["other.txt", "quran-uthmani.txt"]
    written = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert set(written) == {"docs/SOURCES.json", pin.SCAN, pin.PLACE}
    for said in (out.encode(), *written.values()):
        assert b"a-made-up-home" not in said and b"none.txt" not in said
