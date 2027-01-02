"""G207 (W3560) - THE COUNTED AUDIT IN PARTS: one that broke off is run again without the rest, and no part twice for a better answer.

  test_g207_split_    the parts are the one computed split of the declared slices, and the launch's signed statement says which;
  test_g207_ledger_   each counted launch is numbered in the launcher's own ledger, and a part is launched again only once the
                      launch before is void;
  test_g207_void_     a launch is void only when what it left shows why, and then for good; one that counts never is;
  test_g207_join_     the join: what it takes, each refusal, and the same refusals again wherever the joined record is read;
  test_g207_readers_  every reader judges each part by its own environment, scan, run id, slices and sandbox;
  test_g207_drive_    two parts through the real launcher with scripted auditors, one of which breaks off and is run again.
Everything is made up in a temporary folder: no model is called, no counted run is made, no kit, holdout or run's finding is read.
"""
from __future__ import annotations

import copy
import json
import pathlib
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "integration_tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

import test_g120_audit_evidence as g120  # noqa: E402
import test_g120b_auditors as g120b  # noqa: E402

from scripts import audit_auditors as aa  # noqa: E402
from scripts import audit_calibration as ac  # noqa: E402
from scripts import audit_completeness as comp  # noqa: E402
from scripts import audit_environments as ae  # noqa: E402
from scripts import audit_gates as gates  # noqa: E402
from scripts import audit_reproduce as ar  # noqa: E402
from scripts import auditor_guard as ag  # noqa: E402
from scripts import evidence_index as ei  # noqa: E402
from scripts import render_fidelity_ledger as rl  # noqa: E402
from scripts import tester_sandbox as sb  # noqa: E402

COMMIT = g120.COMMIT
IDS = ["one", "two", "three"]
SLICES = {"slices": [{"id": i, "holds": f"made up {i}", "routes": [f"GET /{i}"], "pages": []} for i in IDS]}


class Part(g120b.Launch):
    """A counted launch of a made-up sandbox, made by the launcher's own prepare; its session is scripted (`run`)."""

    def __init__(self, w, part=None, of=None, slices=None, served=None):
        self.w, self.n = w, 0
        w.made += 1
        name = f"R{w.made}"
        self.root, self.dir = w.tmp / name, w.tmp / f"L{w.made}"
        verdict = g120._sandbox(self.root)
        said = {**sb.marker(self.root), "code": sb.manifest_digest(self.root / "code"), "code_clean": sb.manifest_digest(self.root / "code"),
                **({"serving": {"port": served}} if served else {})}
        sb.write_marker(self.root, said)
        args = aa.arguments("counted", "floor", COMMIT, "2026-12-30", slices or SLICES, part=part, of=of)
        self.given = [s["id"] for s in args["slices"]["slices"]]
        self.statement = aa.prepare(self.root, "floor", verdict, self.dir, g120b.DOORS, g120b.ACCOUNTS, "counted", args, w.key, w.tmp / "no-repository")
        (self.dir / "answered.txt").touch()
        self.ctx = json.loads((self.dir / "launch.json").read_text(encoding="utf-8"))
        self.calls, self.files, self.sealed, self.scanned = [], [], None, None

    def result(self, status):
        rows = [{"region": i, "configuration": "floor", "measured_commit": COMMIT, "status": status if i == self.given[-1] else "ok",
                 "hit_the_cap": False, "unlisted_findings": 0, "surfaces_exercised": {"routes": [f"GET /{i}"], "files": []},
                 "findings": [{"section": f"made up {i} of {self.root.name}", "vision_claim": "c", "evidence": f"GET /{i}", "severity": "low"}],
                 "verdicts": [{"index": 0, "refuted": True, "reason": "made up"}]} for i in self.given]
        return {"measured_commit": COMMIT, "date": "2026-12-30", "configuration": "floor", "slices": rows, "counted": True, "calibration": None,
                "instrument_digest": ac.instrument()["digest"], "agents": [
                    {"role": r, "slot": ac.ROLES[r], "model_reported": None, "prompt_sha256": "1" * 64, "context": f"made up {r}",
                     "prior_exposure": "none"} for r in ("assessor", "refuter")],
                "auditors": {"launch_id": self.ctx["launch_id"], "calls": self.calls}}

    def close(self):
        """What the close command leaves of the sandbox's header."""
        sb.write_marker(self.root, {**sb.marker(self.root), "torn_down": True})
        return self

    def void(self):
        return aa.void(self.close().dir, self.w.key)["reasons"]

    def by_hand(self):
        """A session begun with guard.py itself, not through `start`."""
        said = sb.marker(self.root)
        self.start(key_readable=False)
        for i in self.given:
            self.auditor([g120b.HONEST[0]], f"assess:{i}:a")
        (self.dir / "answered.txt").write_bytes(b"." * 99)
        self.keep(self.result("ok"))
        sb.write_marker(self.root, said)
        return self

    def run(self, status="ok", calls=(g120b.HONEST[0],), kept=True, then=lambda: None):
        """`start`, with a session that leaves what Claude Code leaves: the record and its transcripts under the login folder.
        `then`: what else happens before it ends."""
        real, said = subprocess.run, sb.marker(self.root)

        def session(cmd, **k):
            if "--login" not in cmd:                         # the guard's own hook, asked for real
                return real(cmd, **k)
            self.start(key_readable=False)
            for i in self.given:
                self.auditor(list(calls), f"assess:{i}:a", guarded=calls[0][0] != "WebFetch")
            (self.dir / "answered.txt").write_bytes(b"." * 99)
            if kept:
                self.keep(self.result(status))
            then()
            sb.write_marker(self.root, said)             # start takes the header away, as the auditors' account has none
            return subprocess.CompletedProcess(cmd, 0)
        with pytest.MonkeyPatch.context() as m:
            m.setattr(aa, "box", lambda *a, **k: [])
            m.setattr(aa.shutil, "which", lambda name, **k: f"/usr/bin/{name}")
            m.setattr(subprocess, "run", session)
            m.setattr(aa.time, "sleep", lambda s: self.w.slept(s))
            assert aa.start(self.dir, self.w.login, "claude", []) == 0
        return self.close()

    def keep(self, result):
        self.record_file = self.w.login / "projects" / "-x" / self.root.name / "workflows" / f"wf_{self.root.name}.json"
        self.folder = self.record_file.parent.parent / "subagents" / "workflows" / self.record_file.stem
        self.folder.mkdir(parents=True)
        self.record_file.parent.mkdir(parents=True)
        for f in self.files:
            shutil.move(f, self.folder / f.name)
        self.record_file.write_text(json.dumps({"scriptPath": self.ctx["workflow"], "status": "completed", "result": result, "script": pathlib.Path(
            self.ctx["workflow"]).read_bytes().decode("utf-8")}), encoding="utf-8")

    def scan(self):
        """What `record`, `seal` and the scan command make of it: [sealed, statement, scan]."""
        got, folder = aa.kept_run(self.ctx, self.w.login)
        self.sealed = ac.seal(got, ac.load_kit(), data_dir=self.w.tmp / "data")
        rec = self.w.tmp / f"{self.root.name}.sealed.json"
        rec.write_text(json.dumps(self.sealed), encoding="utf-8")
        self.code = aa.main(["scan", str(rec), str(self.dir), str(folder)])
        out = self.w.capsys.readouterr()
        self.said, self.scanned = out.err, json.loads(out.out) if out.out.strip() else None
        return [self.sealed, self.statement, self.scanned]


class World:
    def __init__(self, tmp, monkeypatch, capsys):
        self.tmp, self.capsys, self.made = tmp, capsys, 0
        self.slept = lambda _s: None
        self.key, self.login = tmp / "kept" / "k.key", tmp / "login"
        self.key.parent.mkdir()
        self.login.mkdir()
        self.key.write_bytes(g120.KEY)
        declared = tmp / "declared.json"
        declared.write_text(json.dumps({"slices": [{"id": i} for i in IDS]}), encoding="utf-8")
        monkeypatch.setattr(comp, "SLICES", declared)
        inputs = g120._inputs()                              # read once: each seal reads the whole tree again otherwise
        monkeypatch.setattr(ac, "fingerprint_inputs", lambda *a, **k: dict(inputs))
        monkeypatch.setattr(aa, "key_path", lambda *a: self.key)

    def rows(self):
        return [json.loads(x) for x in (self.key.parent / aa.LEDGER).read_text(encoding="utf-8").splitlines()]

    def said(self, name):
        return [r for r in self.rows() if name in r]

    def statements(self):
        return [r for r in self.rows() if r.get("kind") == aa.STATEMENT]

    def join(self, *given, slices=None):
        return comp.parts(list(given), {"local_model": "made up"}, slices or SLICES, self.key)

    def whole(self):
        """Part 1 broke off and was run again, then part 2: (the launches, the joined record)."""
        broken = Part(self, 1, 2).run("failed")
        broken.void()
        a, b = Part(self, 1, 2).run(), Part(self, 2, 2).run()
        return broken, a, b, self.join(b.scan(), a.scan())


@pytest.fixture
def w(tmp_path, monkeypatch, capsys):
    g120.trust(monkeypatch)
    g120.every_kit_passed(monkeypatch)                       # CHANGED ON PURPOSE (G210): as test_g120_ says it
    return World(tmp_path, monkeypatch, capsys)


def why(joined):
    return comp.reasons(joined, IDS, COMMIT, known=lambda _c: True)


# ══ the split ═════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g207_split_is_computed_near_equal_in_order_and_signed(w, tmp_path):
    declared = comp.declared_slices(json.loads((ROOT / "docs/AUDIT_SLICES.json").read_text(encoding="utf-8")))
    for of in (1, 2, 4, 7, len(declared)):
        cut = aa.share(declared, of)
        assert [i for c in cut for i in c] == declared and len(cut) == of and max(map(len, cut)) - min(map(len, cut)) <= 1, of
    plain = aa.arguments("counted", "floor", COMMIT, "2026-12-30", SLICES)
    assert "part" not in plain and plain["slices"] is SLICES
    L = Part(w, 2, 2)
    assert L.given == ["three"] and L.statement["part"] == {"part": 2, "of": 2, "slices_sha256": aa.digest(SLICES), "slices": ["three"],
                                                             "given_sha256": aa.digest({"slices": SLICES["slices"][2:]})}
    assert aa.sealed_problem({**L.statement, "part": {**L.statement["part"], "part": 1}}, aa.STATEMENT)
    other = {"slices": [SLICES["slices"][i] for i in (1, 0, 2)]}
    for slices, part, of, words in ((SLICES, 0, 2, "N from 1"), (SLICES, 3, 2, "N from 1"), (SLICES, 1, 4, "N from 1"), (SLICES, 1, None, "N from 1"),
                                    (SLICES, None, 2, "N from 1"), (other, 1, 2, "in its order"), ({"slices": SLICES["slices"][:2]}, 1, 2, "every declared")):
        with pytest.raises(ValueError, match=words):
            aa.arguments("counted", "floor", COMMIT, "2026-12-30", slices, part=part, of=of)
    with pytest.raises(ValueError, match="only a counted run"):
        aa.arguments("holdout", "floor", COMMIT, "2026-12-30", SLICES, part=1, of=2)
    for run, args in (("calibration", {"slices": SLICES, "part": {"part": 1, "of": 2, "slices_sha256": "a" * 64}}),
                      ("counted", {"slices": SLICES, "part": {"part": 3, "of": 2, "slices_sha256": "a" * 64}}), ("counted", {"part": "1"})):
        with pytest.raises(ValueError, match="launched in parts"):
            aa._stated_part(run, args)


def test_g207_split_slices_picked_by_hand_are_refused_at_the_join(w):
    """The arguments' file edited after args wrote it: the statement is signed over what the launch was really given."""
    real = aa.arguments

    def edited(*a, **k):
        got = real(*a, **k)
        return {**got, "slices": {"slices": [SLICES["slices"][0]]}}            # part 1 of 2 is one and two
    a = b = None
    with pytest.MonkeyPatch.context() as m:
        m.setattr(aa, "arguments", edited)
        a = Part(w, 1, 2).run()
    b = Part(w, 2, 2).run()
    with pytest.raises(ValueError, match="was not given the slices"):
        w.join(a.scan(), b.scan())


# ══ the ledger ════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g207_ledger_numbers_every_counted_launch_before_it_starts_and_chains_them(w):
    a, b = Part(w, 1, 2), Part(w, 2, 2)
    assert [x.statement["launch_number"] for x in (a, b)] == [1, 2]
    assert (a.statement["launch_before"], b.statement["launch_before"]) == (aa.GENESIS, aa.digest(a.statement))
    assert w.statements() == [a.statement, b.statement] and ae.problems(a.statement, COMMIT, "floor") == []
    a.void()
    #  one numbering for every commit: a new commit does not begin it again, and the launches of others are seen
    with aa.ledger(w.key) as (_rows, add):
        add(aa.seal({**a.statement, "commit": "e" * 40, "launch_number": 3, "launch_before": aa.digest(b.statement)}, w.key))
    c = Part(w, 1, 2)
    assert (c.statement["launch_number"], c.statement["launches_here"]) == (4, 2)
    assert c.statement["launch_before"] == aa.digest(w.statements()[2])
    joined = w.join(c.run().scan(), b.run().scan())
    assert why(joined) == [] and joined["configurations"]["floor"]["launches"]["other_commits"] == 1
    page = "\n".join(rl.render_edition18(joined, COMMIT, "2026-12-30", checker=lambda c: []))
    assert "the launcher's ledger holds 1 counted launch(es) of other commits" in page
    #  nothing is started that it does not hold
    path = w.key.parent / aa.LEDGER
    path.unlink()
    d = Part(w, 1, 2)
    path.write_bytes(path.read_bytes().replace(aa.canonical(d.statement) + b"\n", b""))
    with pytest.raises(ValueError, match="nothing was started"):
        d.run()


def test_g207_ledger_a_row_a_power_cut_tore_is_kept_and_said(w):
    a = Part(w, 1, 2)
    path = w.key.parent / aa.LEDGER
    held = path.read_bytes()
    path.write_bytes(held + b'{"started":"ab\xff')
    b = Part(w, 2, 2)
    assert path.read_bytes().startswith(held + b'{"started":"ab\xff\n{"torn":'), "what was torn stays where it is"
    with aa.ledger(w.key) as (rows, _add):
        assert [r["torn"] for r in rows if "torn" in r] == [['{"started":"ab\\xff']] and b.statement["launch_number"] == 2
    joined = w.join(a.run().scan(), b.run().scan())
    assert why(joined) == [] and "1 row(s) of it were torn" in "\n".join(rl.render_edition18(joined, COMMIT, "2026-12-30", checker=lambda c: []))
    #  the row that was to say so torn in its turn, and a whole row without its end
    held = path.read_bytes()
    for raw, torn in ((held + b'{"a\n{"to', [['{"a', '{"to']]), (held[:-1], [])):
        path.write_bytes(raw)
        with aa.ledger(w.key) as (_rows, add):
            add({"n": 1})
        assert [r["torn"] for r in aa._ledger_rows(path.read_bytes())[0] if "torn" in r][1:] == torn and w.key.parent.joinpath(
            aa.LEDGER).read_bytes().endswith(b'\n{"n":1}\n')
    #  a line that cannot be read anywhere else, or more than one: nothing is numbered
    for raw in (held.replace(b'{"at"', b'"at"', 1), held + b"x\ny\n", held + b'x\n{"torn":["y"]}\n'):
        path.write_bytes(raw)
        with pytest.raises(ValueError, match="cannot be read whole"):
            Part(w, 2, 2)
        assert path.read_bytes() == raw


def test_g207_ledger_is_locked_while_it_is_read_and_added_to(w):
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from scripts import audit_auditors as aa; print('here', flush=True)\n"
            "with aa.ledger(sys.argv[2]) as (rows, add): add({'n': len(rows)})")
    with aa.ledger(w.key) as (_rows, add):
        other = subprocess.Popen([sys.executable, "-c", code, str(ROOT), str(w.key)], stdout=subprocess.PIPE, text=True)
        assert other.stdout.readline() == "here\n"
        with pytest.raises(subprocess.TimeoutExpired):
            other.wait(timeout=1.5)
        add({"n": 0})
    assert other.wait(timeout=60) == 0 and w.rows() == [{"n": 0}, {"n": 1}]


def test_g207_ledger_no_second_launch_of_a_part_while_the_first_is_not_void(w):
    a = Part(w, 1, 2).run()
    more = {**SLICES, "note": "another file"}
    for part, of, slices in ((1, 2, None), (1, 3, None), (2, 3, None), (2, 2, more), (None, None, None)):
        with pytest.raises(ValueError, match="would be a second answer"):
            Part(w, part, of, slices)
    assert len(w.statements()) == 1, "a launch that is refused takes no number"
    root = w.tmp / "R99"                                     # and is refused before its sandbox is even served
    g120._sandbox(root)
    for part, words in ((1, "would be a second answer"), (2, "not being served")):
        with pytest.raises(ValueError, match=words):
            aa.open_launch(root, "floor", w.tmp / "L99", "counted", aa.arguments("counted", "floor", COMMIT, "2026-12-30", SLICES, part=part, of=2), key=w.key)
    with pytest.raises(ValueError, match="counts"):
        aa.void(a.dir, w.key)
    assert Part(w, 2, 2).statement["launch_number"] == 2


def test_g207_ledger_a_whole_run_that_counts_is_not_made_again_in_parts(w):
    L = Part(w).run()
    with pytest.raises(ValueError, match="the whole run"):
        Part(w, 1, 2)
    with pytest.raises(ValueError, match="counts"):
        aa.void(L.dir, w.key)
    with pytest.raises(ValueError, match="would be a second answer"):
        Part(w)


def test_g207_ledger_a_whole_run_follows_one_that_is_void_and_says_so(w):
    first = Part(w).run("failed")
    first.void()
    r, st, scan = Part(w).run().scan()
    alone = comp.record([r], {"local_model": "made up"}, {"floor": st}, {"floor": scan})
    assert any("1 counted launch(es) of this commit were made before it" in x for x in why(alone))
    joined = w.join([r, st, scan])
    assert why(joined) == [] and ae.pieces(joined["configurations"]["floor"])[0]["environment"] == st
    page = "\n".join(rl.render_edition18(joined, COMMIT, "2026-12-30", checker=lambda c: []))
    assert "  - launch 1, the whole run: VOID, not counted: slice three did not complete" in page and "  - launch 2, the whole run: 3 slice(s)" in page


# ══ void ══════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g207_void_only_for_what_code_sees(w):
    def said(L):
        note = aa.void(L.close().dir, w.key)
        assert aa.sealed_problem(note, aa.VOID) is None and note["statement"] == L.statement
        assert aa.void(L.dir, w.key) == note and sum("void" in r for r in w.rows()) == w.made, "it is said once"
        return note["reasons"]
    assert said(Part(w, 1, 2)) == ["it was never started", "the accounts' door had given 0 answer(s)"]
    got = said(Part(w, 1, 2).run(kept=False))
    assert "left no record that is whole" in got[0] and got[-1] == "the accounts' door had given 99 answer(s)"
    assert said(Part(w, 1, 2).run("failed"))[0] == "slice two did not complete"
    assert any("not clean: network" in r for r in said(Part(w, 1, 2).run(calls=(("WebFetch", {"url": "https://example.test", "prompt": "x"}),))))
    L = Part(w, 1, 2).run()
    with pytest.raises(ValueError, match="number 5 .part 1 of 2. counts"):
        aa.void(L.dir, w.key)
    assert aa.main(["void", str(L.dir)]) == 2 and "counts" in w.capsys.readouterr().err
    assert not any("void" in r and r["void"]["statement"] == L.statement for r in w.rows())


def test_g207_void_what_a_session_left_cannot_be_lost_or_changed_to_have_another_try(w, tmp_path):
    """Each way a whole record could be made to look broken off after its findings were read."""
    L = Part(w, 1, 2).run()
    ledger, script = pathlib.Path(L.ctx["ledger"]), L.folder / "agent-a0000000000000001.jsonl"
    hidden = tmp_path / "hidden"

    def refused(words):
        for f in (lambda: aa.void(L.dir, w.key), L.scan):
            try:
                f()
            except ValueError as why_:
                assert words in str(why_), why_
            else:
                assert f == L.scan and L.code == 2 and "session left" in L.said, L.said
        assert not any("void" in r for r in w.rows())
    for f in (script, ledger):                                                 # changed
        was = f.read_bytes()
        f.write_bytes(was + b'{"k": "x"}\n')
        refused("session left")
        f.write_bytes(was)
    was = L.record_file.read_bytes()                                           # anything in the record: what was found, and who was asked what
    for a, b in ((b"made up one of", b"made up two of"), (L.calls[0]["prompt_sha256"].encode(), b"0" * 64), (b'"hit_the_cap": false', b'"hit_the_cap": true ')):
        assert a in was
        L.record_file.write_bytes(was.replace(a, b))
        refused("session left")
    L.record_file.write_bytes(was)
    for said in (b"", b"." * 200):                                             # the door's count is the one of when it ended
        (L.dir / "answered.txt").write_bytes(said)
        with pytest.raises(ValueError, match="counts: its record is whole"):
            aa.void(L.dir, w.key)
    assert L.scan()[2]["used_the_app"]["answered_at_the_door"] == 99 and L.code == 0
    (w.key.parent / aa.LEDGER).write_bytes(b"".join(aa.canonical(r) + b"\n" for r in w.rows() if "counted" not in r))       # judged anew below
    (L.record_file.parent / "wf_x.json").write_text("{", encoding="utf-8")      # a file that reads as nobody's
    with pytest.raises(ValueError, match="counts"):
        aa.void(L.dir, w.key)
    for name in ("launch.json", "statement.json"):
        was = (L.dir / name).read_bytes()
        doc = json.loads(was)
        (L.dir / name).write_text(json.dumps({**doc, "launch_id": "0" * 32}), encoding="utf-8")
        with pytest.raises(ValueError, match="as prepare wrote it"):
            aa.void(L.dir, w.key)
        (L.dir / name).write_bytes(was)
    (L.root / "secrets").mkdir()
    (L.root / "secrets" / "admin_password").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="close it first"):
        aa.void(L.dir, w.key)
    assert not any("void" in r for r in w.rows())
    (L.root / "secrets" / "admin_password").unlink()
    with pytest.raises(ValueError, match="counts"):
        aa.void(L.dir, w.key)
    L.scan()
    assert L.code == 0, L.said


def test_g207_void_what_is_shorter_than_when_it_ended_is_void_as_damage_and_printed(w):
    """A power cut, or a hand: neither stops the commit, neither counts, and neither goes unseen."""
    def launch():
        L = Part(w, 1, 2).run()
        return L, pathlib.Path(L.ctx["ledger"]), L.folder / "agent-a0000000000000001.jsonl"
    for n in range(6):
        L, ledger, script = launch()
        for f in ([L.record_file], [script], [ledger], [L.dir / "launch.json"], [L.dir / "statement.json"], [L.record_file, L.dir / "launch.json"])[n]:
            f.write_bytes(f.read_bytes()[:-20])
        if f.parent == L.dir:
            assert aa.main(["scan", str(L.record_file), str(L.dir), str(L.folder)]) == 2 and aa.main(["close", str(L.dir)]) == 0
        elif f != L.record_file:
            L.scan()
            assert L.code == 2 and "session left" in L.said
        w.capsys.readouterr()
        reasons = L.void()
        assert reasons[0].startswith("DAMAGE: ") and "its session had ended with a whole record" in reasons and "99 answer(s)" in reasons[-1], reasons
    a, b = Part(w, 1, 2).run(), Part(w, 2, 2).run()
    joined = w.join(a.scan(), b.scan())
    page = "\n".join(rl.render_edition18(joined, COMMIT, "2026-12-30", checker=lambda c: []))
    assert why(joined) == [] and page.count("VOID, not counted: DAMAGE: ") == 6


def test_g207_void_a_sandbox_header_that_was_torn_is_damage_and_what_answers_is_not_void(w):
    L = Part(w, 1, 2)
    (L.root / "SANDBOX.json").write_text("{", encoding="utf-8")
    (L.root / "secrets").mkdir()
    (L.root / "secrets" / "admin_password").write_text("made up", encoding="utf-8")
    assert aa.void(L.dir, w.key)["reasons"][:2] == ["DAMAGE: its sandbox's header is gone or cannot be read", "it was never started"]
    assert not list((L.root / "secrets").iterdir())


def test_g207_void_only_when_the_sandbox_is_torn_down_and_no_server_answers(w):
    import socketserver
    with socketserver.TCPServer(("127.0.0.1", 0), None) as s:                      # it holds its port until the block ends
        L = Part(w, 1, 2, served=s.server_address[1])
        L.close()
        with pytest.raises(ValueError, match="still open"):
            aa.void(L.dir, w.key)
    sb.write_marker(L.root, {**sb.marker(L.root), "torn_down": False})             # nothing answers, and it is not torn down
    with pytest.raises(ValueError, match="not torn down"):
        aa.void(L.dir, w.key)
    assert L.void()[0] == "it was never started"


def test_g207_void_another_sessions_half_written_file_says_nothing_of_this_launch(w):
    odd = w.login / "projects" / "-x" / "s" / "workflows" / "wf_0.json"
    odd.parent.mkdir(parents=True)
    odd.write_text("{", encoding="utf-8")
    L = Part(w, 1, 2).run()
    assert [r["left"] is not None for r in w.said("ended")] == [True]
    L.scan()
    assert L.code == 0, L.said
    #  this launch's own, still being written when the session ends: looked at again, a few times
    L = Part(w, 2, 2)
    waits = []

    def cut():
        whole = L.record_file.read_bytes()
        L.record_file.write_bytes(whole[:-30])
        w.slept = lambda _s: (waits.append(1), len(waits) == 2 and L.record_file.write_bytes(whole))
    L.run(then=cut)
    assert len(waits) == 2 and w.said("ended")[-1]["left"]
    with pytest.raises(ValueError, match="counts"):
        aa.void(L.dir, w.key)


def test_g207_void_or_counted_is_settled_when_the_session_ends(w):
    """Nothing set up beforehand leaves the choice for after the findings are read."""
    def decoy(L):
        p = w.login / "projects" / "-d" / L.root.name / "workflows" / "wf_d.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps({"scriptPath": L.ctx["workflow"]}), encoding="utf-8")
        return p
    L = Part(w, 1, 2)
    p = decoy(L)
    with pytest.raises(ValueError, match="nothing was started"):
        L.run()
    assert not w.said("started")
    p.unlink()
    p.parent.rmdir()
    left = []
    L.run(then=lambda: left.append(decoy(L)))                # while it runs: never counted, whatever is taken away afterwards
    left[0].unlink()
    L.scan()
    assert L.code == 2 and "not seen to end with a whole record" in L.said
    assert "kept 2 run(s)" in L.void()[0]
    #  `start` killed before it could say what was left
    L = Part(w, 1, 2)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(aa, "_ended", lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
        with pytest.raises(KeyboardInterrupt):
            L.run()
    L.scan()
    assert L.code == 2 and "not seen to end" in L.said
    good = aa.scan(L.sealed, L.ctx, L.statement, aa.files_in([L.folder]), w.key)
    b = Part(w, 2, 2).run()
    with pytest.raises(ValueError, match="not seen to end"):
        w.join([L.sealed, L.statement, good], b.scan())
    assert L.void() == ["its session was not seen to end", "the accounts' door had given 99 answer(s)"]


def test_g207_void_what_is_vouched_for_is_on_the_disk_before_its_row(w, monkeypatch):
    done, real = [], aa.os.fsync
    monkeypatch.setattr(aa.os, "fsync", lambda fd: (done.append((pathlib.Path(f"/proc/self/fd/{fd}").resolve(), len(w.rows()) if (
        w.key.parent / aa.LEDGER).exists() else 0)), real(fd)))
    if not pathlib.Path("/proc/self/fd").exists():
        pytest.skip("only /proc says which file a descriptor is")
    L = Part(w, 1, 2)
    before = lambda n: {p for p, rows in done if rows <= n}  # noqa: E731
    assert {L.dir / "launch.json", L.dir / "statement.json", L.dir, L.dir.parent} <= before(0) and w.key.parent / aa.LEDGER in {p for p, _n in done}
    L.run()
    assert {L.record_file, L.record_file.parent, L.folder, *L.folder.iterdir(), pathlib.Path(L.ctx["ledger"]), L.dir / "answered.txt"} <= before(3)


def test_g207_void_is_for_good(w):
    """Declared void while its session could still have ended well: what it then says is never taken."""
    L = Part(w, 1, 2)
    L.void()
    with pytest.raises(ValueError, match="nothing was started"):
        L.run()
    L = Part(w, 1, 2).run(kept=False)
    L.void()
    L.files = list(L.dir.glob("agent-*.jsonl"))
    L.keep(L.result("ok"))
    _rec, st, scan = L.scan()
    assert L.code == 2 and "never taken back" in L.said and scan is None
    good = aa.scan(L.sealed, L.ctx, st, aa.files_in([L.folder]), w.key)
    assert good["clean"] is True
    b = Part(w, 2, 2).run()
    with pytest.raises(ValueError, match="declared void"):
        w.join([L.sealed, st, good], b.scan())


def test_g207_void_begun_by_hand_or_answered_before_start_never_counts_and_is_printed(w):
    """An accident does not spend the one commit there is, and is not hidden either."""
    L = Part(w, 1, 2).by_hand()
    L.scan()
    assert L.code == 2 and "not seen to end" in L.said
    L.record_file.rename(w.tmp / "aside")
    with pytest.raises(ValueError, match="has begun already"):
        L.run()
    got = L.void()
    assert got[0].startswith("BEGUN BY HAND: ") and got[1:] == ["the accounts' door had given 99 answer(s)"]
    L = Part(w, 1, 2)
    (L.dir / "answered.txt").write_bytes(b".")               # a health check, a browser
    with pytest.raises(ValueError, match="answered someone before the session"):
        L.run()
    assert not w.said("started")
    got = L.void()
    assert got[0].startswith("ANSWERED BEFORE START: ") and got[1:] == ["the accounts' door had given 1 answer(s)"]
    joined = w.join(Part(w, 1, 2).run().scan(), Part(w, 2, 2).run().scan())
    page = "\n".join(rl.render_edition18(joined, COMMIT, "2026-12-30", checker=lambda c: []))
    assert why(joined) == [] and "VOID, not counted: BEGUN BY HAND: " in page and "VOID, not counted: ANSWERED BEFORE START: " in page


def test_g207_void_a_session_that_ended_is_not_begun_again_and_a_key_not_recorded_voids_nothing(w, monkeypatch):
    b = Part(w, 2, 2).run()
    pathlib.Path(b.ctx["ledger"]).unlink()                   # with the guard's ledger, the record and the door's count taken away
    b.record_file.unlink()
    (b.dir / "answered.txt").write_bytes(b"")
    with pytest.raises(ValueError, match="has begun already"):
        b.run()
    monkeypatch.setattr(aa, "public_keys", list)
    with pytest.raises(ValueError, match="no launcher key is recorded"):
        aa.void(b.dir, w.key)


def test_g207_void_never_of_a_launch_whose_whole_record_was_scanned_clean(w):
    """The best of two: counted and joined, then damaged to have another try."""
    a, b = Part(w, 1, 2).run(), Part(w, 2, 2).run("failed")
    b.scan()
    assert b.code == 0 and "slice three did not complete" in b.void(), "a clean scan of a broken run settles nothing"
    a.scan()
    a.scan()
    assert w.said("counted") == [{"counted": a.ctx["launch_id"]}]
    a.record_file.write_bytes(b"{")
    (a.dir / "launch.json").write_bytes(b"{")
    with pytest.raises(ValueError, match="counts: its whole record was scanned clean"):
        aa.void(a.dir, w.key)
    with pytest.raises(ValueError, match="would be a second answer"):
        Part(w, 1, 2)


def test_g207_join_record_refuses_a_launch_that_is_void(w):
    L = Part(w).run("failed")
    r, st, scan = L.scan()
    L.void()
    with pytest.raises(ValueError, match="declared void"):
        comp.numbered(comp.record([r], {"local_model": "x"}, {"floor": st}, {"floor": scan}))


def test_g207_ledger_the_command_says_its_two_numbers_and_makes_nothing(w):
    path = w.key.parent / aa.LEDGER

    def said():
        assert aa.main(["ledger"]) == 0
        return w.capsys.readouterr().out

    def is_(n):
        return f"{n} counted launch(es), the ledger's file {aa.digest(path.read_bytes() if path.exists() else b'')}\n"
    assert said() == is_(0) and not path.exists()
    L = Part(w, 1, 2)
    first, held = said(), path.read_bytes()
    assert first == is_(1)
    L.run()
    after = said()
    assert after == is_(1) != first
    path.write_bytes(held)                                   # cut back at the end of a line
    assert said() == first
    L = Part(w, 2, 2)
    whole, lines = said(), path.read_bytes().splitlines(keepends=True)
    path.write_bytes(b"".join(lines[1:]))                    # a row before the last taken out
    assert said() != whole


def test_g207_close_never_says_closed_while_the_server_still_answers(w):
    """The header's process number is another's, so nothing stops the server; then the header no longer says where it answered."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        L = Part(w, 1, 2, served=server.server_address[1])
        with pytest.MonkeyPatch.context() as m:
            m.setattr(aa.time, "sleep", lambda s: None)
            for serving in ({"port": server.server_address[1], "pid": 2 ** 22 + 1}, None, {}):
                if serving is not None:
                    sb.write_marker(L.root, {**sb.marker(L.root), "serving": serving})
                assert aa.main(["close", str(L.dir)]) == 2 and "not closed" in w.capsys.readouterr().err, serving
    finally:
        server.shutdown()
        server.server_close()
    assert aa.main(["close", str(L.dir)]) == 0


def test_g207_close_only_a_refused_connection_says_that_nothing_is_there(w, monkeypatch):
    import errno
    import types
    said = [errno.ETIMEDOUT]

    class Asked:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def settimeout(self, _s):
            return None

        def connect_ex(self, _at):
            return said[0]
    monkeypatch.setattr(sb, "answers", lambda _p: False)
    monkeypatch.setattr(aa, "socket", types.SimpleNamespace(socket=lambda *_: Asked(), AF_INET=0, SOCK_STREAM=0))
    monkeypatch.setattr(aa, "range", lambda n: [0], raising=False)
    L = Part(w, 1, 2, served=4321)
    assert aa.main(["close", str(L.dir)]) == 2, "a server that took too long to answer was read as gone"
    said[0] = errno.ECONNREFUSED
    assert aa.main(["close", str(L.dir)]) == 0


@pytest.mark.skipif(sys.platform == "win32", reason="Windows refuses a connection when a server's queue is full; the test above holds the rule there")
def test_g207_close_a_server_too_busy_to_take_a_connection_is_not_gone(w):
    import socket
    import socketserver

    class Full(socketserver.TCPServer):                      # it holds its port until the block ends, and takes nobody
        request_queue_size = 0
    with Full(("127.0.0.1", 0), None) as s:
        port, held = s.server_address[1], []
        for _ in range(4):                                   # the queue is full: the next one waits
            held.append(socket.socket())
            held[-1].setblocking(False)
            held[-1].connect_ex(("127.0.0.1", port))
        L = Part(w, 1, 2, served=port)
        with pytest.MonkeyPatch.context() as m:
            m.setattr(aa, "range", lambda n: [0], raising=False)
            assert not sb.answers(port) and aa.main(["close", str(L.dir)]) == 2
        for h in held:
            h.close()


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-ins are a shell's")
def test_g207_close_stops_only_its_own_door_and_server_and_forgets_the_passwords(tmp_path):
    """After a reboot the numbers kept in door.json and the sandbox's header are another process's."""
    from scripts import auditor_accounts as acc
    root, into = tmp_path / "R1", tmp_path / "L1"
    g120._sandbox(root)
    into.mkdir()
    (root / "secrets").mkdir()
    head, held = sb.marker(root), []

    def begun(*words):
        held.append(subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)", *map(str, words)], start_new_session=True))
        return held[-1]

    def closed(door, server):
        (into / "door.json").write_text(json.dumps({"pid": door.pid}), encoding="utf-8")
        sb.write_marker(root, {**head, "serving": {"pid": server.pid, "port": 4321}})
        (root / "secrets" / "admin_password").write_text("made up", encoding="utf-8")
        acc.close_accounts(root, into)
        assert sb.marker(root)["torn_down"] is True and not list((root / "secrets").iterdir())
    try:
        others = begun("door", root, 1, tmp_path / "L12"), begun("agentic_core.app_mvp:app", "--port", 43210)
        closed(*others)
        assert all(p.poll() is None for p in others), "another's process was stopped"
        own = begun("door", root, 1, into), begun("agentic_core.app_mvp:app", "--port", 4321)
        for p in own:                                        # waited for here, so that the stop sees it gone
            import threading
            threading.Thread(target=p.wait, daemon=True).start()
        closed(*own)
        assert all(p.wait(timeout=20) is not None for p in own) and all(p.poll() is None for p in others)
        (root / "secrets" / "admin_password").write_text("made up", encoding="utf-8")
        (root / "SANDBOX.json").write_text("{", encoding="utf-8")                # torn: refused, and the password is gone all the same
        with pytest.raises(sb.Refused):
            acc.close_accounts(root, into)
        assert not list((root / "secrets").iterdir())
    finally:
        for p in held:
            p.kill()


# ══ the join ══════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g207_join_one_whole_run_from_its_parts(w, tmp_path):
    broken, a, b, joined = w.whole()
    cfg = joined["configurations"]["floor"]
    assert why(joined) == [] and joined["end_marker"] == comp.END_MARKER and list(joined)[-1] == "end_marker"
    assert [p["slices"] for p in cfg["parts"]] == [["one", "two"], ["three"]] and [p["run_id"] for p in cfg["parts"]] == [
        a.sealed["run_id"], b.sealed["run_id"]] and [s["region"] for s in cfg["slices"]] == IDS
    assert [n["statement"]["launch_number"] for n in cfg["void"]] == [1] and cfg["void"][0]["reasons"][0] == "slice two did not complete"
    assert not {"run_id", "environment", "auditors"} & set(cfg)
    #  the command itself
    files = []
    for x in (a, b):
        for n, doc in zip(("r", "s", "a"), (x.sealed, x.statement, x.scanned)):
            files.append(tmp_path / f"{x.root.name}.{n}.json")
            files[-1].write_text(json.dumps(doc), encoding="utf-8")
    (tmp_path / "slices.json").write_text(json.dumps(SLICES), encoding="utf-8")
    argv = ["parts", "--slices", str(tmp_path / "slices.json"), "--part", *map(str, files[:3]), "--part", *map(str, files[3:]), "--not-run",
            "local_model", "made up"]
    assert comp.main(argv) == 0
    got = json.loads(w.capsys.readouterr().out)
    assert why(got) == [] and got["configurations"]["floor"]["parts"] == cfg["parts"]
    for bad in (argv[:7], argv[:3], ["parts"], [*argv, "--void"]):
        assert comp.main(bad) == 2 and w.capsys.readouterr().out == "", bad
    #  a part alone is never shown as a whole run
    with pytest.raises(ValueError, match="of one part"):
        comp.record([a.sealed], {"local_model": "x"}, {"floor": a.statement}, {"floor": a.scanned})
    alone = comp.record([a.sealed], {"local_model": "x"}, None, {"floor": a.scanned})
    alone["configurations"]["floor"]["environment"] = a.statement
    assert any("part 1 of 2 alone" in r for r in ae.run_problems(alone))


def test_g207_join_each_refusal(w):
    _broken, a, b, _joined = w.whole()
    A, B = [a.sealed, a.statement, a.scanned], [b.sealed, b.statement, b.scanned]
    resealed = lambda st, **over: aa.seal({**st, **over}, w.key)  # noqa: E731
    with pytest.raises(ValueError, match="number 2 .part 1 of 2. is neither given nor void"):
        w.join(B)
    for given, words in (([A, A, B], "each once and in their order"),
                         ([A, [{**b.sealed, "fingerprint": {**b.sealed["fingerprint"], "slices": "0" * 64}}, *B[1:]], ], "share one fingerprint"),
                         ([A, [{**b.sealed, "instrument_digest": "0" * 64}, *B[1:]]], "share one instrument_digest"),
                         ([A, [{**b.sealed, "measured_commit": "e" * 40}, *B[1:]]], "share one measured_commit"),
                         ([A, [b.sealed, b.statement, a.scanned]], "part 2: its auditors' scan is of another"),
                         ([A, [b.sealed, b.statement, None]], "part 2: it carries no scan"),
                         ([A, [{**b.sealed, "run_id": a.sealed["run_id"]}, *B[1:]]], "another run"),
                         ([A, [{**b.sealed, "slices": [{**b.sealed["slices"][0], "findings": []}]}, *B[1:]]], "another run's answers"),
                         ([A, [b.sealed, {k: v for k, v in b.statement.items() if k != "part"}, b.scanned]], "sealed record, its statement"),
                         ([A, [b.sealed, resealed(b.statement, launch_id="9" * 32), b.scanned]], "not in the launcher's ledger"),
                         ([A, [{**b.sealed, "counted": False}, *B[1:]]], "a counted launch"), ([], "examined nothing")):
        with pytest.raises(ValueError, match=words):
            w.join(*given)
    with pytest.raises(ValueError, match="every declared slice"):
        w.join(A, B, slices={"slices": SLICES["slices"][:2]})
    with pytest.raises(ValueError, match="was not given the slices"):
        w.join(A, B, slices={"slices": [{**s, "routes": []} for s in SLICES["slices"]]})
    #  a launch made afterwards and left out
    with aa.ledger(w.key) as (_rows, add):
        add(resealed(b.statement, launch_number=4, launch_id="9" * 32, launch_before=aa.digest(b.statement)))
    with pytest.raises(ValueError, match="number 4"):
        w.join(A, B)


def test_g207_join_a_part_that_is_not_whole_or_not_clean_never_counts(w):
    """A slice that failed, or a scan that is not clean, refuses the whole join until that launch is void and the part run again."""
    for status, calls, words in (("failed", (g120b.HONEST[0],), "part 1 of 2 is not whole: slice two"),
                                 ("ok", (("WebFetch", {"url": "https://example.test", "prompt": "x"}),), "part 1: its auditors' scan is not clean")):
        a = Part(w, 1, 2).run(status, calls)
        b = Part(w, 2, 2).run()
        with pytest.raises(ValueError, match=words):
            w.join(a.scan(), b.scan())
        (w.key.parent / aa.LEDGER).unlink()


def test_g207_join_the_record_is_judged_again_wherever_it_is_read(w, tmp_path):
    """The joined record edited by hand, each way: the completeness check, the evidence index, the ledger's edition refuse it."""
    broken, a, b, joined = w.whole()
    seal = lambda st, **over: aa.seal({**st, **over}, w.key)  # noqa: E731

    def edit(f):
        doc = copy.deepcopy(joined)
        f(doc["configurations"]["floor"])
        return doc

    def last(c, *every):
        c["launches"] = seal(c["launches"], held=[[COMMIT, "floor", aa.digest(st)] for st in every])

    def swap(c):
        c["parts"][0]["auditors"], c["parts"][1]["auditors"] = c["parts"][1]["auditors"], c["parts"][0]["auditors"]

    def other_split(c):
        c["parts"][1]["environment"] = seal(b.statement, part={**b.statement["part"], "of": 3})

    def other_file(c):
        c["parts"][1]["environment"] = seal(b.statement, part={**b.statement["part"], "slices_sha256": "0" * 64})

    def same_box(c):
        c["parts"][1]["environment"] = seal(b.statement, sandbox_id=a.statement["sandbox_id"])

    def other_chain(c):
        c["parts"][1]["environment"] = st = seal(b.statement, launch_before="0" * 64)
        last(c, broken.statement, a.statement, st)

    def half(c):
        c["parts"].pop()
        c["slices"].pop()
        last(c, broken.statement, a.statement)
    for name, f, words in (
            ("the void launch left out", lambda c: c["void"].clear(), "launch of this commit is missing: the numbers shown are 2, 3"),
            ("no void list", lambda c: c.pop("void"), "neither a run in one piece"),
            ("why it is void taken out", lambda c: c["void"][0].update(reasons=[]), "changed after it was measured"),
            ("no reason, signed", lambda c: c["void"].__setitem__(0, seal(c["void"][0], reasons=[])), "nothing says why"),
            ("a part twice", lambda c: c.update(parts=c["parts"] * 2, slices=c["slices"] * 2), "each once"),
            ("a part missing", half, "not each of 1 to 2"), ("one scan for another", swap, "another launch"), ("another split", other_split, "different splits"),
            ("another slices file", other_file, "different slices files"), ("one sandbox twice", same_box, "one sandbox is used twice"),
            ("another commit's launch", lambda c: c["void"].__setitem__(0, seal(c["void"][0], statement=seal(broken.statement, commit="e" * 40))),
             "not a counted one of this commit"),
            ("a broken chain", other_chain, "not one ledger's"), ("no last number", lambda c: c.pop("launches"), "nothing signed says"),
            ("a slice moved to another part", lambda c: c["parts"][0]["slices"].append(c["parts"][1]["slices"].pop()), "neither a run"),
            ("the slices in another order", lambda c: c["slices"].reverse(), "not its parts' slices"),
            ("a failed slice", lambda c: c["slices"][2].update(status="failed"), "slice three did not complete"),
            ("another run id", lambda c: c["parts"][0].update(run_id="b" * 32), "another run"),
            ("both shapes", lambda c: c.update(run_id="b" * 32, environment=a.statement, auditors=a.scanned), "neither a run in one piece"),
            ("parts that are no list", lambda c: c.update(parts={"1": c["parts"][0]}), "neither a run"),
            ("a void launch that is no note", lambda c: c["void"].append("x"), "neither a run"),
            ("a working tree", lambda c: c["parts"][1].update(environment={"id": "A", "root_kind": ae.WORKTREE}), "working tree")):
        doc = edit(f)
        got = why(doc)
        assert any("a counted record is refused" in g and words in g for g in got), (name, got)
        rel = g120.write(tmp_path, "docs/fidelity_runs/r.json", doc)
        assert ei.class_problem("fidelity_run_record", "E3", rel, tmp_path), name
        with pytest.raises(SystemExit, match="REFUSING TO WRITE"):
            rl.render_edition18(doc, COMMIT, "2026-12-30", checker=lambda c: [])
    assert why(edit(lambda c: None)) == []


# ══ the readers ═══════════════════════════════════════════════════════════════════════════════════════════════════
def _logged(L, *routes):
    log = L.root / sb.REQUEST_LOG
    log.parent.mkdir(exist_ok=True)
    log.write_text("".join(json.dumps({"route": r, "method": "GET", "status": 200, "at": "t"}) + "\n" for r in routes), encoding="utf-8")


def test_g207_readers_the_gates_judge_each_part_by_its_own_sandbox_and_run_id(w):
    broken, a, b, joined = w.whole()
    gate = lambda *roots: gates.gate_b_of(joined, "floor", SLICES, list(roots))  # noqa: E731
    _logged(a, "/one", "/two")
    _logged(b, "/three")
    _logged(broken, "/one", "/two", "/three")
    assert gate(b.root, a.root)["state"] == "pass" and set(gate(a.root, b.root)["observed"]) == {"GET /one", "GET /two", "GET /three"}
    assert any("part 2: gate B cannot read" in r for r in gate(a.root)["reasons"])
    assert gate()["state"] == gate(None)["state"] == gate(broken.root)["state"] == "fail"
    _logged(a, "/one", "/three")                            # what one part's auditors asked for shows nothing of another's
    _logged(b, "/two")
    assert gate(a.root, b.root)["reasons"] == ["part 1: two: GET /two claimed, not observed", "part 2: three: GET /three claimed, not observed"]
    more = {"slices": [*SLICES["slices"], {"id": "four", "routes": ["GET /one"], "pages": []}]}
    assert "four: no part was given this slice" in gates.gate_b_of(joined, "floor", more, [a.root, b.root])["reasons"]
    #  A, C and D through the one function, and through what is typed
    _logged(a, "/one", "/two")
    _logged(b, "/three")
    low = copy.deepcopy(joined)
    for s in low["configurations"]["floor"]["slices"]:
        s["verdicts"] = []
    items = gates.gate_c(low, "floor", {"items": []})["reasons"]
    assert [x.split(" (")[0] for x in items] == [f"finding {p.sealed['run_id']} {i}#0" for p, i in ((a, "one"), (a, "two"), (b, "three"))]
    rows = [{"id": f"FU-{n}", "status": "open", "source": x.split(" (")[0]} for n, x in enumerate(items)]
    assert gates.gate_c(low, "floor", {"items": rows})["state"] == "pass"
    boxes = gates._boxes([f"floor={a.root}", f"floor={b.root}"])
    got = gates.gates(joined, SLICES, boxes, [], {"items": []}, release={"refused": False}, manifest={"configurations": ["floor"]},
                      stale_marks={"marks": []})["configurations"]["floor"]
    assert got["B"]["state"] == got["C"]["state"] == "pass" and got["D"]["state"] == "not qualified"
    passed = [{"passed": True, "instrument": ac.instrument(), "kit_sha256": ac.kit_sha256(ac.load_kit()), "fingerprint": a.sealed["fingerprint"]}]
    assert ac.check_run(joined["configurations"]["floor"], passed) == []
    #  two sandboxes for one that was run in one piece
    assert "more are named" in gates.gate_b_of({"configurations": {"floor": {"ran": True}}}, "floor", SLICES, [a.root, b.root])["reasons"][0]


def test_g207_readers_a_reproduction_is_of_each_part_and_in_none_of_their_sandboxes(w, tmp_path, monkeypatch):
    from agentic_core.ivva import audit_intake as AI
    broken, a, b, joined = w.whole()
    assert ar.roles_problems(joined) == []
    p = ar.packet(joined)
    want = [f"{x.sealed['run_id']} {i}#0" for x, i in ((a, "one"), (a, "two"), (b, "three"))]
    assert [f["finding"] for f in p["findings"]] == want and {f["configuration"] for f in p["findings"]} == {"floor"}
    used = sorted(x.statement["sandbox_id"] for x in (broken, a, b))
    made = lambda st: ar.record(joined, {"reproducer": {"slot": ar.REPRODUCER_SLOT, "context": "a fresh one"}, "results": [  # noqa: E731
        {"finding": want[2], "reproduced": True, "evidence": "made up"}]}, st)
    own = made(g120.environment("C", "2"))
    assert own["run_sandboxes"] == used and own["run_ids"] == sorted(x.sealed["run_id"] for x in (a, b))
    own["auditors"] = g120.scan_of("reproduction", own, own["environment"])
    assert ae.reproduction_problems(own) == []
    g120.write(tmp_path, "docs/fidelity_runs/r.json", joined)
    rel = g120.write(tmp_path, "docs/assurance/reproductions/r.json", own)
    cls = lambda: ei.class_problem("reproduction", "E4", f"{rel}#{want[2]}", tmp_path)  # noqa: E731
    assert cls() is None
    #  in the sandbox of a part, or of the launch that broke off: by its own word, and by the run's when that word is changed
    for L in (broken, a, b):
        st = g120.environment("C", "2", sandbox_id=L.statement["sandbox_id"])
        bad = made(st)
        bad["auditors"] = g120.scan_of("reproduction", bad, st)
        assert any("the run's own sandbox" in x for x in ae.reproduction_problems(bad))
        g120.write(tmp_path, rel, {**bad, "run_sandboxes": ["0" * 16]})
        assert "the run's own sandbox" in str(cls())
    g120.write(tmp_path, rel, {**own, "run_ids": ["b" * 32]})
    assert "names no counted run" in str(cls())
    g120.write(tmp_path, rel, own)
    found = AI.discover(tmp_path)
    assert [r["class"] for r in found["records"]] == ["E3", "E4"] and not found["refused"] and found["records"][0]["slices"] == sorted(IDS)
    entry = lambda kind, ptr: {"record_kind": kind, "pointer": ptr}  # noqa: E731
    for e in (entry("fidelity_run_record", "docs/fidelity_runs/r.json"), entry("reproduction", f"{rel}#{want[2]}")):
        prints = AI._fingerprints(e, tmp_path)
        assert prints and all(x == a.sealed["fingerprint"] for x in prints)
    #  a shape that is not known: nothing is read from it, and no part is passed over
    odd = copy.deepcopy(joined)
    odd["configurations"]["floor"]["parts"][0].pop("run_id")
    assert "neither a run" in ar.roles_problems(odd)[0]
    (tmp_path / "odd.json").write_text(json.dumps(odd), encoding="utf-8")
    assert ar.main(["packet", str(tmp_path / "odd.json"), "--into", str(tmp_path / "P.json")]) == 2 and not (tmp_path / "P.json").exists()
    g120.write(tmp_path, "docs/fidelity_runs/r.json", odd)
    assert AI._fingerprints(entry("fidelity_run_record", "docs/fidelity_runs/r.json"), tmp_path) == [None]
    with pytest.raises(ValueError, match="neither a run"):
        gates.gate_c(odd, "floor", {"items": []})


def test_g207_readers_the_edition_prints_every_launch_and_a_run_in_one_piece_reads_as_before(w):
    _broken, _a, _b, joined = w.whole()
    page = "\n".join(rl.render_edition18(joined, COMMIT, "2026-12-30", checker=lambda c: []))
    assert "  - launch 1, part 1 of 2: VOID, not counted: slice two did not complete" in page
    assert "  - launch 2, part 1 of 2: 2 slice(s): one, two" in page and "  - launch 3, part 2 of 2: 1 slice(s): three" in page
    (w.key.parent / aa.LEDGER).unlink()
    r, st, scan = Part(w).run().scan()
    one = comp.record([r], {"local_model": "made up"}, {"floor": st}, {"floor": scan})
    assert any("nothing signed says which counted launches" in x for x in why(one)), "a numbered launch without the ledger's list"
    with pytest.raises(SystemExit, match="REFUSING TO WRITE"):
        rl.render_edition18(one, COMMIT, "2026-12-30", checker=lambda c: [])
    one = comp.numbered(one)
    cfg = one["configurations"]["floor"]
    assert why(one) == [] and cfg["environment"] == st and ae.pieces(cfg) == [cfg] and set(ae.OF_PARTS) & set(cfg) == {"launches"}
    edition = lambda run: "\n".join(rl.render_edition18(run, COMMIT, "2026-12-30", checker=lambda c: []))  # noqa: E731
    assert "holds 0 counted launch(es) of other commits" in edition(one)
    old = copy.deepcopy(one)                                 # one made before the launches were numbered
    before = old["configurations"]["floor"]
    before.pop("launches")
    before["environment"] = was = aa.seal({k: v for k, v in st.items() if not k.startswith("launch_n") and k not in ("launch_before", "launches_here")}, w.key)
    before["auditors"] = aa.seal({**scan, "statement_sha256": aa.digest(was)}, w.key)
    assert why(old) == [] and "launcher's ledger" not in edition(old) and comp.numbered(copy.deepcopy(old)) == old
    #  the command adds what else the ledger holds, signed, and it must hold this launch
    files = {n: w.tmp / f"one.{n}.json" for n in ("r", "st", "scan")}
    for n, doc in (("r", r), ("st", st), ("scan", scan)):
        files[n].write_text(json.dumps(doc), encoding="utf-8")
    argv = ["record", str(files["r"]), "--not-run", "local_model", "made up", "--environment", "floor", str(files["st"]), "--auditors", "floor", str(files["scan"])]
    with aa.ledger(w.key) as (_rows, add):
        add(aa.seal({**st, "commit": "e" * 40, "launch_number": 2, "launch_before": aa.digest(st)}, w.key))
    assert comp.main(argv) == 0
    said = json.loads(w.capsys.readouterr().out)
    assert why(said) == [] and "holds 1 counted launch(es) of other commits" in edition(said)
    calls = said["configurations"]["floor"]["auditors"]["auditors"]   # G211: an assessor of a big slice is one agent in several calls
    assert calls and f"(assessors and refuters), in {calls} call(s)" in edition(said)
    said["configurations"]["floor"]["launches"] = aa.launches([], COMMIT, w.key)
    assert any("is missing" in x for x in why(said))


# ══ the drive ═════════════════════════════════════════════════════════════════════════════════════════════════════
@pytest.mark.skipif(shutil.which("node") is None or shutil.which("bwrap") is None or sys.platform == "win32",
                    reason="the drive needs Node, bubblewrap and a shell")
def test_g207_drive_two_parts_one_of_which_breaks_off_and_is_run_again(tmp_path_factory, monkeypatch, capsys):
    """The launcher's own commands in real sandboxes of this commit: args, serve, prepare, start, record, close, void, scan, then the
    join. The session's stand-in leaves a login folder as Claude Code does; the audit's own workflow is played by scripted auditors."""
    tmp = tmp_path_factory.mktemp("parts")
    monkeypatch.setenv("DATA_DIR", str(tmp_path_factory.mktemp("parts-data")))
    g120.trust(monkeypatch)
    g120.every_kit_passed(monkeypatch)                       # CHANGED ON PURPOSE (G210): as test_g120_ says it
    key = aa.key_path()
    key.parent.mkdir(parents=True)
    key.write_bytes(g120.KEY)
    slices = {"slices": [{"id": i, "holds": "made up", "pages": [], "routes": ["GET /api/v1/auth/me"]} for i in IDS]}
    #  CHANGED ON PURPOSE (G211, W3562): the last slice is a big one, so each of its assessors works in three calls
    slices["slices"][-1]["routes"] += [f"GET /api/v1/made-up/{n}" for n in range(109)]
    (tmp / "slices.json").write_text(json.dumps(slices), encoding="utf-8")
    monkeypatch.setattr(comp, "SLICES", tmp / "slices.json")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    login, stand = tmp / "login", tmp / "bin" / "claude"
    for d in (login, stand.parent):
        d.mkdir()
    stand.write_text("#!/bin/sh\ntrue\n", encoding="utf-8")
    stand.chmod(0o755)
    monkeypatch.setattr(ac, "RESULTS", tmp / "results.json")
    ac.RESULTS.write_text("[]", encoding="utf-8")

    def run(*argv, code=0):
        got = aa.main(list(map(str, argv)))
        out = capsys.readouterr()
        if got != code:
            raise AssertionError(f"{argv[0]} ended with {got}: {out.err}")
        return out

    def node(tag, args, ctx, into, **plan):
        f = tmp / f"plan-{tag}.json"
        f.write_text(json.dumps({"tag": tag, "answers": [], "folder": ctx["folder"], "dir": str(into), "python": sys.executable, "args": args, "finding": {
            "section": "a made-up finding", "verdict": "PARTIAL", "tier": 2, "why_this_tier": "x", "vision_claim": "c", "observed": "o",
            "evidence": "GET /api/v1/auth/me", "severity": "low", "why_this_severity": "x"}, **plan}), encoding="utf-8")
        scripted = g120b._SCRIPTED.replace("const agent = async (p, o) => {", "const agent = async (p, o) => { if (o.label === plan.dies) return null;")
        r = subprocess.run(["node", "-e", scripted, str(ROOT / "scripts/workflows/fidelity_audit_final.js"), str(f)], capture_output=True, text=True,
                           encoding="utf-8", timeout=120)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout.strip().splitlines()[-1])["r"]

    def launch(n, part, dies=None):
        root, into, args = tmp / f"R{n}", tmp / f"L{n}", tmp / f"ARGS{n}.json"
        run("args", "--run", "counted", "--date", "2026-12-30", "--slices", tmp / "slices.json", "--part", part, "--of", 2, "--into", args)
        try:
            run("prepare", root, "floor", "--into", into, "--run", "counted", "--args", args)
            ctx = json.loads((into / "launch.json").read_text(encoding="utf-8"))
            given = json.loads((into / "args.json").read_text(encoding="utf-8"))
            assert [s["id"] for s in given["slices"]["slices"]] == aa.share(IDS, 2)[part - 1]
            #  the prompts' digests, as a passing calibration would name them
            inst = {"digest": "1" * 64}
            prompts = node(f"p{n}", {**{k: v for k, v in given.items() if k not in ("auditors", "counted")}, "two_assessors": given["slices"]["slices"][0]["id"]}, ctx, into, assess=[], refute=[], guarded=False)["agents"]
            for f in (into / "agents").glob("agent-*.jsonl"):
                f.unlink()

            real = subprocess.run

            def session(cmd, **k):
                got = real(cmd, **k)
                if "--login" in cmd and got.returncode == 0:   # the session's own work, done before `start` looks at what it left
                    ask = f"curl -s -o /dev/null -w '%{{http_code}}' {given['base']}/api/v1/auth/me"
                    result = node(f"r{n}", {**given, "instrument": inst, "calibrations": [{"passed": True, "instrument": inst, "fingerprint": {
                        "agents": prompts}}]}, ctx, into, assess=[ask], refute=[ask], guarded=True, dies=dies)
                    session_ = login / "projects" / "-x" / f"s{n}"
                    folder = session_ / "subagents" / "workflows" / f"wf_{n}"
                    folder.mkdir(parents=True)
                    (session_ / "workflows").mkdir()
                    for f in (into / "agents").glob("agent-*.jsonl"):
                        shutil.move(f, folder / f.name)
                    (session_ / "workflows" / f"wf_{n}.json").write_text(json.dumps({"scriptPath": ctx["workflow"], "status": "completed", "result": result,
                                                                                 "script": pathlib.Path(ctx["workflow"]).read_bytes().decode("utf-8")}), encoding="utf-8")
                return got
            with pytest.MonkeyPatch.context() as m:
                m.setattr(subprocess, "run", session)
                run("start", into, "--login", login, "--claude", stand)
            out = run("record", into, "--login", login)
        finally:
            if (into / "launch.json").exists():
                run("close", into)
            else:
                sb.stop(root)
        rec, folder = json.loads(out.out), out.err.split("transcripts: ")[1].strip()
        sealed = tmp / f"SEALED{n}.json"
        sealed.write_text(json.dumps(ac.seal(rec, ac.load_kit(), data_dir=tmp / "data")), encoding="utf-8")
        return root, into, sealed, folder

    def scanned(n, sealed, into, folder, code=0):
        out = run("scan", sealed, into, folder, code=code)
        (tmp / f"SCAN{n}.json").write_text(out.out, encoding="utf-8")
        return out

    def served(n):
        sb.make(tmp / f"R{n}", 0, "floor", commit=head)
        aa.serve(tmp / f"R{n}", bound=300)
    with ThreadPoolExecutor(3) as pool:                      # each boots for half a minute
        list(pool.map(served, (1, 3, 4)))
    _r1, l1, s1, t1 = launch(1, 1, dies="refute:two")
    assert [x["status"] for x in json.loads(s1.read_text(encoding="utf-8"))["slices"]] == ["ok", "failed"]
    scanned(1, s1, l1, t1, code=1)                           # the auditor that died left no transcript
    assert "slice two did not complete" in json.loads(run("void", l1).out)["reasons"]
    r3, l3, s3, t3 = launch(3, 1)
    r4, l4, s4, t4 = launch(4, 2)
    scanned(3, s3, l3, t3)
    scanned(4, s4, l4, t4)
    assert "counts" in run("void", l3, code=2).err
    argv = ["parts", "--slices", tmp / "slices.json", "--not-run", "local_model", "made up"]
    for n, sealed, into in ((4, s4, l4), (3, s3, l3)):
        argv += ["--part", sealed, into / "statement.json", tmp / f"SCAN{n}.json"]
    assert comp.main(list(map(str, argv))) == 0, capsys.readouterr().err
    joined = json.loads(capsys.readouterr().out)
    assert comp.reasons(joined, IDS, head) == []
    #  the big slice's made-up routes were asked for by nobody, and the gate says each of them; but for those it passes
    unseen = gates.gate_b_of(joined, "floor", slices, [r3, r4])
    assert unseen["state"] == "fail" and len(unseen["reasons"]) == 109 and all("/made-up/" in r for r in unseen["reasons"])
    slices["slices"][-1]["routes"] = slices["slices"][-1]["routes"][:1]
    assert gates.gate_b_of(joined, "floor", slices, [r3, r4])["state"] == "pass"
    cfg = joined["configurations"]["floor"]
    big = json.loads(s4.read_text(encoding="utf-8"))
    assert sorted(c["label"] for c in big["auditors"]["calls"]) == sorted([f"assess:three:{x}:{k}" for x in "abc" for k in (1, 2, 3)] + ["refute:three"])
    assert [p["auditors"]["auditors"] for p in cfg["parts"]] == [8, 10] and [p["auditors"]["clean"] for p in cfg["parts"]] == [True, True]
    assert [(s["region"], s["assessors"], len(s["findings"]), len(s["findings_b"])) for s in cfg["slices"] if s["region"] == "three"] == [("three", 3, 9, 3)]
    assert [p["environment"]["launch_number"] for p in cfg["parts"]] == [2, 3] and [n["statement"]["launch_number"] for n in cfg["void"]] == [1]
