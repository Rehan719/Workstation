"""W1952 (P6.16 clause 3) - RECITATION SCORING'S CALIBRATION REPORT, GENERATED AND CHECKED; never typed.

    python scripts/recitation_calibration.py generate [--audio-dir DIR] [--out PATH] [--made-up]
    python scripts/recitation_calibration.py check [--file PATH]
    python scripts/recitation_calibration.py export --reciter P..
    python scripts/recitation_calibration.py withdraw --reciter P.. [--audio-dir DIR]

Review 2: the set the Owner supplies and the report generated from it live in the DATA FOLDER only
(recitation_calibration_set.json, recitation_calibration.json; never tracked, so no reciter's, consent record's or
recording's id enters git history); the tree tracks the schema and the MADE-UP report (docs/RECITATION_CALIBRATION.json)
only. generate writes the made-up report to docs/ when no set is supplied (or with --made-up), and the report from a
supplied set to the data folder (an --out inside the repository is refused for it). When the Owner has supplied the set
marked by qualified teachers (ids only; its recordings' audio in --audio-dir, outside the tree, each a regular file
checked against its digest), every recording is scored on this machine by the pipeline with the acoustic model the
register and the Owner's setting name, and the report holds the pipeline's verdict on each instance (no audio) and the
figures calibration.compute() gives. With no model on this machine the report is still generated and honest: no
verdict, so no rule calibrated, and the model's own sentence (NOT_NAMED or NO_RUNTIME) said. Until the set is supplied
the report is made on MADE-UP audio (fixtures.take's tones from made-up words built with chr(), never a verse) and
made-up marks, with the made-up model, and it says so: a made-up report calibrates nothing whatever its figures.
check generates the made-up report again and compares it byte for byte, and, where a set is supplied, checks the set's
digest and computes every figure again from the set and the verdicts, as the server does before it believes a flag.
export prints what the set holds of one reciter (their recordings and the marks on them); withdraw, when a reciter
withdraws consent, takes their recordings and the marks on them out of the set, deletes the report generated from it
(no rule is calibrated until generate runs again) and, given --audio-dir, deletes their audio files.
Nothing is downloaded, nothing reaches the network, and no audio or name is written anywhere.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentic_core.religious_domain.recitation_scoring import calibration as cal  # noqa: E402
from agentic_core.religious_domain.recitation_scoring import phonemes, pipeline  # noqa: E402

#  the made-up passage: nine made-up words of single letters and marks, by code point (never a verse; W1951's guard's)
F, D, K, SH, SK = 0x064E, 0x064F, 0x0650, 0x0651, 0x0652
MADE_UP_WORDS = [[0x0642, F, 0x0627, 0x0644, F], [0x0645, K, 0x0646, SK, 0x062A, D], [0x0628, F, 0x0642, SK, 0x0631, F],
                 [0x062C, F, 0x0627, 0x0621, F], [0x0641, K, 0x064A], [0x0623, F, 0x0645, SH, F],
                 [0x062F, F, 0x0627, 0x0644, SH, F], [0x0645, K, 0x0646, SK], [0x064A, F, 0x0642, D, 0x0644, D]]
MADE_UP_TAKES = 40
AUDIO_CAP = 64 * 1024 * 1024          # review 2: no take is larger (a verse's recording is a few megabytes)
_RECITER = re.compile(r"P[0-9]{2,6}")
MADE_UP_TEACHERS = ("T01", "T02", "T03")


def _passage(words, from_dataset=False):
    return phonemes.derive(" ".join("".join(chr(c) for c in w) for w in words), from_dataset=from_dataset)


def _verdicts(passage, samples, model) -> list:
    got: list = []
    with cal.measuring():
        pipeline.run(passage, samples, model, instances_out=got)
    return got


def made_up():
    """(the made-up set, its verdicts): made-up takes with planted faults, three made-up teachers marking what was
    planted (two of them missing a few, so they disagree), a review_mark and a mark by no listed teacher (both kept
    and counted for nothing), scored by the made-up model."""
    import numpy as np
    from agentic_core.religious_domain.recitation_scoring import fixtures
    p = _passage(MADE_UP_WORDS)
    model = fixtures.StandIn()
    teachers = [{"id": t, "qualification": "made-up teacher (no person): the calibration's arithmetic only",
                 "entered_by": "owner", cal.INDEPENDENT: True} for t in MADE_UP_TEACHERS]
    recordings, marks, verdicts = [], [], {}
    for i in range(1, MADE_UP_TAKES + 1):
        rid = f"R{i:03d}"
        rng = np.random.default_rng(1952 + i)
        counts, denasal, no_release, planted = {}, [], [], set()
        nth: dict = {}
        keys = []
        for ui in p.instances:
            u = p.units[ui]
            nth[(u.rule, u.word)] = nth.get((u.rule, u.word), 0) + 1
            k = (u.rule, u.word, nth[(u.rule, u.word)])
            keys.append(k)
            if rng.random() < 0.35:
                planted.add(k)
                if u.rule.startswith("madd"):
                    counts[ui] = 1.0 if u.rule == "madd_natural" else 2.0
                elif u.rule.startswith("ghunnah"):
                    denasal.append(ui)
                else:
                    no_release.append(ui)
        verdicts[rid] = _verdicts(p, fixtures.take(p, counts=counts, denasal=denasal, no_release=no_release,
                                                     seed=1952 + i), model)
        recordings.append({"id": rid, "reciter": f"P{i:03d}", "consent_record": f"C{i:03d}",
                           "consent_covers": ["calibration"], "made_up_words": MADE_UP_WORDS})
        for j, k in enumerate(keys):
            truth = k in planted
            for t in MADE_UP_TEACHERS:
                miss = (t == "T02" and (i + j) % 11 == 0) or (t == "T03" and (i + j) % 13 == 5)
                marks.append({"recording": rid, "rule": k[0], "word": k[1], "nth": k[2], "by": t, "role": "teacher",
                              "verdict": "error" if truth != miss else "as_written"})
        k = keys[0]
        marks.append({"recording": rid, "rule": k[0], "word": k[1], "nth": k[2], "by": "owner", "role": "review_mark",
                      "verdict": "error"})
        marks.append({"recording": rid, "rule": k[0], "word": k[1], "nth": k[2], "by": "T90", "role": "teacher",
                      "verdict": "error"})
    doc = {"about": "made up by scripts/recitation_calibration.py: no recording, reciter or teacher is real",
           "schema": cal.SCHEMA, "version": 1, "made_up": True, "teachers": teachers, "recordings": recordings,
           "marks": marks}
    problems = cal.check_set(doc)
    if problems:
        raise SystemExit("the made-up set is not in its shape: " + "; ".join(problems[:3]))
    return doc, verdicts


def _made_up_report() -> str:
    from agentic_core.religious_domain.recitation_scoring import model as _model
    doc, verdicts = made_up()
    return cal.dumps(cal.build_report(doc, None, None, verdicts, {
        "row": _model.ROW, "installed": False,
        "said": "made-up run: scored by the made-up model (fixtures.StandIn), never an acoustic model"}))


def _supplied_report(set_path: pathlib.Path, audio_dir) -> str:
    from fastapi import HTTPException
    from agentic_core.religious_domain import recitation_scoring as rs
    from agentic_core.religious_domain.recitation_scoring import audio, model as _model
    raw = set_path.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    problems = cal.check_set(doc)
    if not problems and not (doc.get("recordings") and doc.get("marks")):
        raise SystemExit("examined nothing: the set holds no recording or no mark, so no report was written")
    if problems or doc.get("made_up") is not False:
        raise SystemExit("NOT GENERATED: the set is not in its stated shape or says it is made up: "
                         + "; ".join(problems[:5]))
    #  review 1: the recordings' audio stays outside the tree (never a fixture or a made-up tone from the repository)
    if audio_dir is not None:
        #  review 2: through any link, and on a filesystem that ignores letter case (the same folder by identity)
        if _model.inside_the_tree(pathlib.Path(audio_dir)):
            raise SystemExit("NOT GENERATED: the recordings' folder lies inside the repository; their audio stays "
                             "outside it")
    m, why = _model.load(measure=True)     # G167 - the calibration's own command measures what the coverage gate still holds
    verdicts, not_read = {}, []
    for r in doc["recordings"]:
        if m is None:
            not_read.append({"recording": r["id"], "why": why})
            continue
        if audio_dir is None:
            not_read.append({"recording": r["id"], "why": "no folder of recordings was given (--audio-dir)"})
            continue
        f = pathlib.Path(audio_dir).resolve() / r["audio"]
        if _model.inside_the_tree(f):
            not_read.append({"recording": r["id"], "why": "its audio resolves inside the repository, through a link"})
            continue
        #  review 2: a regular file only, read through the descriptor it was checked on (never a pipe or a device,
        #  which would hang the run), and no larger than a take can be
        wav = _model.read_regular(f, AUDIO_CAP)
        if wav is None:
            not_read.append({"recording": r["id"], "why": "its audio is not a regular file of a take's size in the "
                                                          "audio folder given"})
            continue
        if cal.sha256(wav) != r["audio_sha256"]:
            not_read.append({"recording": r["id"], "why": "its audio file is not the one the set's digest names"})
            continue
        s, a = (int(x) for x in r["verse"].split(":"))
        try:
            text = asyncio.run(rs._verse_text(s, a))
            p = phonemes.derive(text, from_dataset=True)
            verdicts[r["id"]] = _verdicts(p, audio.read_wav(wav), m)
        except (HTTPException, phonemes.NotReadable, audio.NotATake, ValueError) as e:
            not_read.append({"recording": r["id"], "why": str(getattr(e, "detail", e))[:300]})
    return cal.dumps(cal.build_report(doc, cal.SET, cal.sha256(raw), verdicts, _model.said(measure=True), tuple(not_read)))


def _atomic(out: pathlib.Path, text: str) -> None:
    tmp = out.with_name(out.name + ".w1952tmp")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, out)


def generate(out, audio_dir=None, made_up_only=False) -> int:
    from agentic_core.religious_domain.recitation_scoring import model as _model
    set_path = cal._set_path()
    supplied = set_path.exists() and not made_up_only
    out = pathlib.Path(out) if out else (cal._report_path() if supplied else ROOT / cal.REPORT)
    if supplied and _model.inside_the_tree(out):
        #  review 2: a report from the teachers' set holds its recordings' ids: never written into the tree
        print("NOT GENERATED: a report from the teachers' set lives in the data folder, never in the repository")
        return 2
    text = _supplied_report(set_path, audio_dir) if supplied else _made_up_report()
    out.parent.mkdir(parents=True, exist_ok=True)
    _atomic(out, text)
    d = json.loads(text)
    done = [r["rule"] for r in d["rules"] if r["calibrated"]]
    print(f"generated {out.as_posix()}: {'MADE-UP audio and marks, ' if d['made_up'] else ''}{len(done)} of "
          f"{len(d['rules'])} "
          f"rules calibrated{(' (' + ', '.join(done) + ')') if done else ''}")
    return 0


def check(path=None) -> int:
    """With --file, that report; otherwise the tracked (made-up) report, and the data folder's report where a set or
    a report is there."""
    if path is not None:
        return _check(pathlib.Path(path))
    rc = _check(ROOT / cal.REPORT)
    if rc == 0 and (cal._set_path().exists() or cal._report_path().exists()):
        rc = _check(cal._report_path())
    return rc


def _check(path: pathlib.Path) -> int:
    try:
        raw = path.read_bytes().decode("utf-8")
        d = json.loads(raw)
    except (OSError, ValueError) as e:
        print(f"PROBLEM: {path.as_posix()} could not be read ({type(e).__name__})")
        return 2
    if not d.get("rules"):
        print(f"examined nothing: {path.as_posix()} holds no rule's figures")
        return 1
    if d.get("generated_by") != cal.GENERATED_BY:
        print(f"PROBLEM: {path.as_posix()} was not generated by {cal.GENERATED_BY}")
        return 1
    if d.get("made_up") is not False:
        if raw != _made_up_report():
            print(f"PROBLEM: {path.as_posix()} is not the made-up report this script generates (changed by hand?)")
            return 1
        print(f"ok: {path.as_posix()} is the made-up report, generated again byte for byte; it calibrates no rule")
        return 0
    from agentic_core.religious_domain.recitation_scoring import model as _model
    if _model.inside_the_tree(path):
        print(f"PROBLEM: {path.as_posix()} is a report from the teachers' set inside the repository: it lives in the "
              "data folder only (its recordings' ids would stay in git history)")
        return 1
    st = cal._state(path, cal._set_path())
    if st["said"] in (cal.NOT_ITS_SET, cal.SET_CHANGED, cal.SET_WRONG, cal.NOT_GENERATED, cal.NO_REPORT):
        print(f"PROBLEM: {st['said']}")
        return 1
    print(f"ok: {path.as_posix()} is what its set and verdicts give; calibrated: {sorted(st['calibrated']) or 'no rule'}")
    return 0


def _the_set():
    sp = cal._set_path()
    try:
        return sp, json.loads(sp.read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return sp, None


def export(reciter: str) -> int:
    """What the set holds of one reciter: their recordings and the marks on them (ids, verse numbers, verdicts)."""
    if not _RECITER.fullmatch(reciter or ""):
        print("NOT EXPORTED: a reciter is named by id (P and digits)")
        return 2
    sp, doc = _the_set()
    if not isinstance(doc, dict) or not isinstance(doc.get("recordings"), list):
        print(f"examined nothing: no calibration set in the data folder ({sp.name})")
        return 1
    recs = [r for r in doc["recordings"] if isinstance(r, dict) and r.get("reciter") == reciter]
    ids = {r.get("id") for r in recs}
    marks = [m for m in doc.get("marks") or [] if isinstance(m, dict) and m.get("recording") in ids]
    print(json.dumps({"reciter": reciter, "recordings": recs, "marks": marks}, indent=1, ensure_ascii=False))
    return 0


def withdraw(reciter: str, audio_dir=None) -> int:
    """A reciter withdraws consent: their recordings and the marks on them out of the set, the report generated from
    it deleted (nothing is calibrated until generate runs again), and their audio deleted from --audio-dir."""
    from agentic_core.religious_domain.recitation_scoring import model as _model
    if not _RECITER.fullmatch(reciter or ""):
        print("NOT WITHDRAWN: a reciter is named by id (P and digits)")
        return 2
    sp, doc = _the_set()
    if not isinstance(doc, dict) or not isinstance(doc.get("recordings"), list) or not isinstance(doc.get("marks"), list):
        print(f"examined nothing: no calibration set in the data folder ({sp.name})")
        return 1
    gone = [r for r in doc["recordings"] if isinstance(r, dict) and r.get("reciter") == reciter]
    if not gone:
        print(f"examined nothing: the set holds no recording of {reciter}")
        return 1
    ids = {r.get("id") for r in gone}
    kept_marks = [m for m in doc["marks"] if not (isinstance(m, dict) and m.get("recording") in ids)]
    removed = len(doc["marks"]) - len(kept_marks)
    doc = {**doc, "recordings": [r for r in doc["recordings"] if r not in gone], "marks": kept_marks}
    _atomic(sp, json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    rp = cal._report_path()
    had_report = rp.exists()
    rp.unlink(missing_ok=True)
    deleted, left = 0, []
    for r in gone:
        name = r.get("audio")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}\.wav", name):
            continue
        f = pathlib.Path(audio_dir).resolve() / name if audio_dir else None
        if f is not None and not _model.inside_the_tree(f) and f.is_file() and not f.is_symlink():
            f.unlink()
            deleted += 1
        else:
            left.append(name)
    print(f"withdrawn: {len(gone)} recording(s) of {reciter} and {removed} mark(s) on them taken out of the set; "
          f"{'the report generated from it deleted (generate it again); ' if had_report else ''}"
          f"{deleted} audio file(s) deleted"
          + (f"; delete these from the recordings' folder yourself: {', '.join(sorted(left))}" if left else ""))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="recitation scoring's calibration report, generated and checked")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--out", default=None)
    g.add_argument("--audio-dir", default=None, help="the folder (outside the tree) holding the set's recordings")
    g.add_argument("--made-up", action="store_true", help="the made-up report (docs/), even where a set is supplied")
    c = sub.add_parser("check")
    c.add_argument("--file", default=None)
    for name in ("export", "withdraw"):
        x = sub.add_parser(name)
        x.add_argument("--reciter", required=True)
        if name == "withdraw":
            x.add_argument("--audio-dir", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "generate":
        return generate(a.out, a.audio_dir, a.made_up)
    if a.cmd == "export":
        return export(a.reciter)
    if a.cmd == "withdraw":
        return withdraw(a.reciter, a.audio_dir)
    return check(a.file)


if __name__ == "__main__":
    sys.exit(main())
