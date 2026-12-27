"""THE TEACHERS' CALIBRATION (W1952, P6.16 clause 3; the Owner's ruling of 28 Nov 2026 ~20:45 UK, "carefully
calibrated validated verified"): whether a rule of SCOPE v1 is calibrated is read from ONE place, the generated report
docs/RECITATION_CALIBRATION.json, and only when that report is what its set gives.

THE SET (recitation_calibration_set.json IN THE DATA FOLDER, never in the tree; its shape in
docs/RECITATION_CALIBRATION_SET.schema.json; supplied by the Owner, not supplied today): recordings, each with its reciter's consent record (ids only, no name anywhere), and
each rule instance marked "as_written" or "error" by at least two qualified teachers, each teacher's qualification as
the Owner enters it. Only a mark whose role is "teacher" and whose author is a teacher the set lists counts: a
review_mark, the Owner's mark or a reviewer's is kept in the set and counted for nothing. Review 1: a mark's author is
an id (a teacher's T, a reviewer's V and digits, or "owner"), never a name; the Owner states for each teacher that
they are one person listed once and not the Owner, a reviewer, a tester or an AI account ("independent"); two
recordings with the same audio digest are refused (the same take never counts twice). A reciter who withdraws their
consent: their recordings and their marks are taken out of the set, their audio deleted from the Owner's folder, and
the report generated again - until then the set's digest no longer matches and no rule is calibrated
(scripts/recitation_calibration.py withdraw does the first two). Review 2: the real set and the report generated from
it live in the data folder only (recitation_calibration_set.json, recitation_calibration.json), so no reciter's,
consent record's or recording's id ever enters git history, where a withdrawal could not reach it; the tree tracks only
the schema and the MADE-UP report (docs/RECITATION_CALIBRATION.json), which calibrates nothing.

THE MEASURE, rule by rule, over the instances two or more teachers marked and the pipeline checked: Cohen's kappa of
the pipeline with each teacher and of each pair of teachers. A rule is calibrated only when the set is not made up, at
least MIN_INSTANCES instances count, the pipeline's LOWEST kappa with any teacher is at least MIN_KAPPA and is within
WITHIN of the teachers' own (their mean pairwise kappa), compared exactly (review 2: as fractions, never after
rounding, so 0.59996 is below 0.6), and the teachers' majority marks at least MIN_EACH instances an error and at least
MIN_EACH as written (review 2: with a handful of errors a kappa of 1.0 means nothing), and at least MIN_BIN of the
pipeline's findings carry a teachers' majority (so its confidence can be calibrated at all). The figures are the brief's starting figures, waiting on the
Owner's answer to question 53; none is a teacher's. The confidence is calibrated on the same set: reliability bins of
the pipeline's confidence on its findings against the teachers' majority, and, for a calibrated rule, a finding's
confidence is its bin's observed share where the bin held at least MIN_BIN marked findings, and the rule's pooled share
otherwise (review 2: one marked finding in a bin no longer sets a confidence of 0 or 1).

ONLY THE GENERATED REPORT. scripts/recitation_calibration.py writes the report (never typed; from a supplied set into
the data folder, the made-up one into docs/): the set's digest, the
pipeline's verdict on every instance (no audio), and the figures compute() gives. state() reads it and believes nothing
it says: it checks the set's digest, checks the set, computes every figure again from the set and the verdicts, and
refuses the whole report (no rule calibrated) when one figure or flag differs - a flag set by hand calibrates nothing.
A made-up report (made-up audio and marks, which the report says) calibrates nothing whatever its figures. Readings
of the verse the scholar has still to confirm (FOR_THE_SCHOLAR, tagged by phonemes.py) are left out of every count, and
a finding on one is never calibrated. Nothing here is a teacher's or a scholar's approval; nothing here is written.
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import re
from fractions import Fraction
from itertools import combinations
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[3]
#  the tracked report: the MADE-UP one only (review 2); a report from a supplied set is never tracked
REPORT = "docs/RECITATION_CALIBRATION.json"
#  review 2: the supplied set and the report generated from it, in the data folder (stores the retention walk finds)
SET_FILE = "recitation_calibration_set.json"
REPORT_FILE = "recitation_calibration.json"
SET = "data folder: " + SET_FILE           # how a report names its set (never a path in the tree)
SCHEMA = "docs/RECITATION_CALIBRATION_SET.schema.json"
GENERATED_BY = "scripts/recitation_calibration.py"
#  the brief's starting figures (question 53): not a teacher's, not the Owner's until answered
MIN_INSTANCES = 200
MIN_KAPPA = 0.6
WITHIN = 0.05
#  review 2's floors, waiting on question 53 like the figures above: each verdict (by the teachers' majority) on at
#  least MIN_EACH instances, and a reliability bin read only when it holds at least MIN_BIN marked findings
MIN_EACH = 20
MIN_BIN = 20
BINS = 10
VERDICTS = ("as_written", "error")
TEACHER_ROLE = "teacher"
ROLES = (TEACHER_ROLE, "review_mark")
THRESHOLD_SAID = (f"a rule is calibrated when, on at least {MIN_INSTANCES} of its instances marked by two or more "
                  f"qualified teachers and checked by the pipeline, the pipeline's lowest agreement (Cohen's kappa) with "
                  f"any teacher is at least {MIN_KAPPA} and within {WITHIN} of the teachers' agreement with each other "
                  f"(compared exactly, not after rounding), the teachers' majority marks at least {MIN_EACH} of them an "
                  f"error and at least {MIN_EACH} as written, and at least {MIN_BIN} of the pipeline's findings carry a "
                  "teachers' majority; these are the brief's starting figures and review 2's floors, waiting on the "
                  "Owner's answer to question 53")
#  W1951's review 2 left these readings for the scholar (question 53) and W1952: instances tagged with one are counted
#  apart and never calibrated until the scholar's reading is entered (a later round)
FOR_THE_SCHOLAR = {
    "idgham_no_shaddah": ("a noon sakinah or tanween before ya or waw starting the next word, written without shaddah: "
                          "the nasal sound is measured on the noon alone, where a reciter carries it into the ya or waw"),
    "joined_vocative": ("a long vowel on the first letter (ya or ha) of a word written joined to the hamza after it, as "
                        "the vocative ya and the ha of attention are: read here as connected madd, separated in the "
                        "books (the same four to five counts in this reading)")}
MAY_DROP = "may_drop_at_stop"         # a word's last short vowel where the reciter may stop: not a count's basis
NO_REPORT = "no rule is calibrated: the generated calibration report is not on this machine or cannot be read"
NOT_GENERATED = "no rule is calibrated: the calibration report was not written by " + GENERATED_BY
MADE_UP = ("no rule is calibrated: the calibration report was generated on made-up audio and made-up marks, because "
           "the set marked by qualified teachers has not been supplied")
SET_CHANGED = ("no rule is calibrated: the calibration set on this machine is not the one the report was generated "
               "from")
NOT_ITS_SET = ("no rule is calibrated: the report's figures or flags are not what its set and verdicts give (a report "
               "changed by hand calibrates nothing)")
SET_WRONG = "no rule is calibrated: the calibration set is not in its stated shape"
NOT_YET = ("no rule is calibrated: the calibration set is supplied on this machine, but no report has been generated "
           "from it")
TRACKED_REAL = ("no rule is calibrated: the tracked report says it was generated from a supplied set; a report from the "
                "teachers' set lives in the data folder only, never in the tree")

_ID = {"teacher": re.compile(r"T[0-9]{2,4}"), "recording": re.compile(r"R[0-9]{2,6}"),
       "reciter": re.compile(r"P[0-9]{2,6}"), "consent": re.compile(r"C[0-9]{2,8}"),
       #  review 1: a mark's author is an id too (a teacher's, a reviewer's V and digits, or "owner"), never a name
       "by": re.compile(r"T[0-9]{2,4}|V[0-9]{2,4}|owner"), "covers": re.compile(r"[a-z_]{1,40}")}
#  review 1: the Owner states, for each teacher, that the teacher is a different person from every other teacher listed
#  and is not the Owner, a reviewer, a tester or an AI account (the set cannot show it otherwise); review 2: and that the
#  teacher marked each instance on hearing it, without seeing the pipeline's verdicts or another teacher's marks (marks
#  copied from the pipeline would agree with it by construction)
INDEPENDENT = "independent"
_KEYS = {"set": {"about", "schema", "version", "made_up", "teachers", "recordings", "marks"},
         "teacher": {"id", "qualification", "entered_by", INDEPENDENT},
         "recording": {"id", "reciter", "consent_record", "consent_covers", "verse", "audio", "audio_sha256",
                       "made_up_words"},
         "mark": {"recording", "rule", "word", "nth", "by", "role", "verdict"}}


def _rules() -> List[str]:
    from agentic_core.religious_domain.recitation_scoring import scope
    return list(scope.RULES)


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _int(x, least=0) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= least


def check_set(doc: Any) -> List[str]:
    """What is wrong with a calibration set, as a list (empty when nothing is). Ids only: a key outside the stated
    shape is refused, so no name, address or free field rides in."""
    if not isinstance(doc, dict):
        return ["the set is not a document"]
    out: List[str] = []
    if set(doc) - _KEYS["set"]:
        out.append(f"the set holds keys outside its shape: {sorted(set(doc) - _KEYS['set'])}")
    if doc.get("version") != 1 or not isinstance(doc.get("made_up"), bool):
        out.append("the set is not version 1 or does not say whether it is made up")
    teachers, recordings, marks = doc.get("teachers"), doc.get("recordings"), doc.get("marks")
    if not all(isinstance(x, list) for x in (teachers, recordings, marks)):
        return out + ["the set holds no lists of teachers, recordings and marks"]
    tids = set()
    for t in teachers:
        if not isinstance(t, dict) or set(t) != _KEYS["teacher"] or not _ID["teacher"].fullmatch(str(t.get("id"))):
            out.append("a teacher is not an id (T and digits), a qualification, who entered it and the Owner's "
                       "statement that the teacher is independent")
            continue
        q = t.get("qualification")
        if not (isinstance(q, str) and 0 < len(q) <= 300 and "@" not in q and "http" not in q.lower()):
            out.append(f"{t['id']}: its qualification is not a short text as the Owner enters it")
        if t.get("entered_by") != "owner":
            out.append(f"{t['id']}: its qualification was not entered by the Owner")
        if t.get(INDEPENDENT) is not True:
            out.append(f"{t['id']}: the Owner has not stated that this teacher is one person listed once, is not "
                       "the Owner, a reviewer, a tester or an AI account, and marked without seeing the pipeline's "
                       "verdicts or another teacher's marks")
        if t["id"] in tids:
            out.append(f"{t['id']}: the teacher is listed twice")
        tids.add(t["id"])
    rids, heard = set(), set()
    for r in recordings:
        if not isinstance(r, dict) or set(r) - _KEYS["recording"] or not _ID["recording"].fullmatch(str(r.get("id"))):
            out.append("a recording is not in its shape (an id, R and digits)")
            continue
        if not (_ID["reciter"].fullmatch(str(r.get("reciter"))) and _ID["consent"].fullmatch(str(r.get("consent_record")))):
            out.append(f"{r['id']}: no reciter id and consent record id")
        if not (isinstance(r.get("consent_covers"), list) and "calibration" in r["consent_covers"]
                and all(isinstance(c, str) and _ID["covers"].fullmatch(c) for c in r["consent_covers"])):
            out.append(f"{r['id']}: its reciter's consent does not cover calibration")
        if "made_up_words" in r:
            ok = doc.get("made_up") is True and isinstance(r["made_up_words"], list) and r["made_up_words"] and all(
                isinstance(w, list) and w and all(_int(c, 1) for c in w) for w in r["made_up_words"])
            if not ok or "verse" in r or "audio" in r:
                out.append(f"{r['id']}: made-up words are code points, and only in a made-up set")
        else:
            if not (isinstance(r.get("verse"), str) and re.fullmatch(r"[0-9]{1,3}:[0-9]{1,3}", r["verse"])):
                out.append(f"{r['id']}: no verse named by its numbers")
            if not (isinstance(r.get("audio"), str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}\.wav", r["audio"])
                    and isinstance(r.get("audio_sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", r["audio_sha256"])):
                out.append(f"{r['id']}: no audio file name (outside the tree) with its digest")
            elif r["audio_sha256"] in heard:
                #  review 1: the same audio under two recording ids would count its instances twice
                out.append(f"{r['id']}: its audio is the same file as another recording's (the same digest)")
            else:
                heard.add(r["audio_sha256"])
        if r["id"] in rids:
            out.append(f"{r['id']}: the recording is listed twice")
        rids.add(r["id"])
    rules, seen = set(_rules()), set()
    for m in marks:
        if not isinstance(m, dict) or set(m) != _KEYS["mark"]:
            out.append("a mark is not in its shape")
            continue
        if m["recording"] not in rids or m["rule"] not in rules or not _int(m["word"]) or not _int(m["nth"], 1) \
                or m["role"] not in ROLES or m["verdict"] not in VERDICTS or not isinstance(m["by"], str) \
                or not _ID["by"].fullmatch(m["by"]):
            out.append(f"a mark on {m.get('recording')!r} names no recording, rule, word, role or verdict of the set")
            continue
        k = (m["recording"], m["rule"], m["word"], m["nth"], m["by"])
        if k in seen:
            out.append(f"{m['recording']}: {m['by']} marks the same instance twice")
        seen.add(k)
    return out


def counted_marks(doc: dict) -> Tuple[Dict[tuple, Dict[str, str]], Dict[str, int]]:
    """{(recording, rule, word, nth): {teacher id: verdict}} for the marks that count, and how many did not: a
    review_mark, and a mark by anyone the set does not list as a teacher (the Owner and every reviewer among them)."""
    tids = {t["id"] for t in doc["teachers"]}
    out: Dict[tuple, Dict[str, str]] = {}
    not_counted = {"review_mark": 0, "not_a_listed_teacher": 0}
    for m in doc["marks"]:
        if m["role"] != TEACHER_ROLE:
            not_counted["review_mark"] += 1
        elif m["by"] not in tids:
            not_counted["not_a_listed_teacher"] += 1
        else:
            out.setdefault((m["recording"], m["rule"], m["word"], m["nth"]), {})[m["by"]] = m["verdict"]
    return out, not_counted


def kappa_exact(pairs: List[Tuple[bool, bool]]) -> Optional[Fraction]:
    """Cohen's kappa of two raters over the same instances (True: an error), as an exact fraction; None when it
    cannot be measured. Review 2: the threshold is compared on this, never on a rounded figure."""
    n = len(pairs)
    if not n:
        return None
    a = sum(1 for x, y in pairs if x and y)
    b = sum(1 for x, y in pairs if x and not y)
    c = sum(1 for x, y in pairs if y and not x)
    d = n - a - b - c
    po = Fraction(a + d, n)
    pe = Fraction((a + b) * (a + c) + (c + d) * (b + d), n * n)
    return None if pe >= 1 else (po - pe) / (1 - pe)


def kappa(pairs: List[Tuple[bool, bool]]) -> Optional[float]:
    """kappa_exact, rounded to four places for the report (said, never compared)."""
    k = kappa_exact(pairs)
    return None if k is None else round(float(k), 4)


def _table(pairs) -> dict:
    return {"n": len(pairs), "both_error": sum(1 for x, y in pairs if x and y),
            "first_error_only": sum(1 for x, y in pairs if x and not y),
            "second_error_only": sum(1 for x, y in pairs if y and not x),
            "both_as_written": sum(1 for x, y in pairs if not x and not y), "kappa": kappa(pairs)}


def _reliability(flagged: List[Tuple[float, bool]]) -> dict:
    bins = []
    for k in range(BINS):
        lo, hi = k / BINS, (k + 1) / BINS
        inb = [(c, e) for c, e in flagged if min(int(c * BINS), BINS - 1) == k]
        bins.append({"from": lo, "to": hi, "n": len(inb),
                     "mean_confidence": round(sum(c for c, _ in inb) / len(inb), 4) if inb else None,
                     "observed_error_share": round(sum(1 for _, e in inb if e) / len(inb), 4) if inb else None})
    n = len(flagged)
    ece = round(sum(b["n"] / n * abs(b["mean_confidence"] - b["observed_error_share"]) for b in bins if b["n"]), 4) \
        if n else None
    return {"basis": ("the pipeline's confidence on each of its findings against the teachers' majority (an instance "
                      "with no majority left out), in ten equal bins; a bin with fewer than "
                      f"{MIN_BIN} findings is not read, the pooled share is used in its place"), "findings": n,
            "bins": bins, "expected_calibration_error": ece,
            "pooled_error_share": round(sum(1 for _, e in flagged if e) / n, 4) if n else None}


def compute(doc: dict, verdicts: Dict[str, List[dict]], made_up: bool) -> List[dict]:
    """Every rule's figures and its flag, from the set and the pipeline's verdicts (see the module's words)."""
    marks, _ = counted_marks(doc)
    teachers = sorted(t["id"] for t in doc["teachers"])
    pipe = {}
    for rec, items in sorted(verdicts.items()):
        for v in items:
            pipe[(rec, v["rule"], v["word"], v["nth"])] = v
    rows = []
    for rid in _rules():
        keys = sorted(k for k in marks if k[1] == rid and len(marks[k]) >= 2)
        unmatched = [k for k in keys if k not in pipe]
        scholar = [k for k in keys if k in pipe and pipe[k].get("reading") in FOR_THE_SCHOLAR]
        unchecked = [k for k in keys if k in pipe and k not in scholar and not pipe[k].get("checked")]
        use = [k for k in keys if k in pipe and k not in scholar and pipe[k].get("checked")]
        with_teacher, with_teacher_pairs = {}, {}
        for t in teachers:
            pairs = [(bool(pipe[k]["flagged"]), marks[k][t] == "error") for k in use if t in marks[k]]
            if pairs:
                with_teacher[t], with_teacher_pairs[t] = _table(pairs), pairs
        each_other, each_other_pairs = {}, {}
        for t1, t2 in combinations(teachers, 2):
            pairs = [(marks[k][t1] == "error", marks[k][t2] == "error") for k in use if t1 in marks[k] and t2 in marks[k]]
            if pairs:
                each_other[f"{t1}|{t2}"], each_other_pairs[f"{t1}|{t2}"] = _table(pairs), pairs
        #  review 2: compared exactly (fractions), said rounded
        tk = [kappa_exact(p) for p in each_other_pairs.values()]
        teachers_exact = sum(tk, Fraction(0)) / len(tk) if tk and None not in tk else None
        pk = [kappa_exact(p) for p in with_teacher_pairs.values()]
        lowest_exact = min(pk) if pk and None not in pk else None
        teachers_kappa = None if teachers_exact is None else round(float(teachers_exact), 4)
        lowest = None if lowest_exact is None else round(float(lowest_exact), 4)
        majority = [sum(1 for v in marks[k].values() if v == "error") * 2 - len(marks[k]) for k in use]
        errors, as_written = sum(1 for x in majority if x > 0), sum(1 for x in majority if x < 0)
        flagged = []
        for k in use:
            if pipe[k]["flagged"]:
                errs = sum(1 for v in marks[k].values() if v == "error")
                if errs * 2 != len(marks[k]):
                    flagged.append((float(pipe[k]["confidence"]), errs * 2 > len(marks[k])))
        reasons = []
        if made_up:
            reasons.append("made-up audio and made-up marks: these figures check the arithmetic and calibrate nothing")
        if len(use) < MIN_INSTANCES:
            reasons.append(f"{len(use)} instances marked by two or more teachers and checked by the pipeline, fewer "
                           f"than {MIN_INSTANCES}")
        if errors < MIN_EACH or as_written < MIN_EACH:
            reasons.append(f"the teachers' majority marks {errors} of these instances an error and {as_written} as "
                           f"written: fewer than {MIN_EACH} of either, too few for an agreement to mean anything")
        if teachers_kappa is None:
            reasons.append("the teachers' agreement with each other cannot be measured on these instances")
        if lowest is None:
            reasons.append("the pipeline's agreement with every teacher cannot be measured on these instances")
        elif lowest_exact < Fraction(MIN_KAPPA).limit_denominator(1000):
            reasons.append(f"the pipeline's lowest agreement with a teacher, {lowest_exact.numerator}/"
                           f"{lowest_exact.denominator} (about {lowest}), is below {MIN_KAPPA}")
        if lowest_exact is not None and teachers_exact is not None and \
                lowest_exact < teachers_exact - Fraction(WITHIN).limit_denominator(1000):
            reasons.append(f"the pipeline's lowest agreement with a teacher, about {lowest}, is not within {WITHIN} of "
                           f"the teachers' own, about {teachers_kappa} (compared exactly)")
        if len(flagged) < MIN_BIN:
            reasons.append(f"{len(flagged)} of the pipeline's findings carry a teachers' majority, fewer than {MIN_BIN}: "
                           "its confidence cannot be calibrated")
        rows.append({"rule": rid, "made_up": bool(made_up), "calibrated": not reasons,
                     "status": "calibrated" if not reasons else "uncalibrated",
                     "reasons": reasons, "instances": len(use), "majority_error": errors,
                     "majority_as_written": as_written, "for_the_scholar": len(scholar),
                     "not_checked": len(unchecked), "unmatched": len(unmatched),
                     "pipeline_with_teacher": with_teacher, "teachers_with_each_other": each_other,
                     "teachers_kappa": teachers_kappa, "pipeline_kappa_lowest": lowest,
                     "reliability": _reliability(flagged)})
    return rows


ABOUT = ("Recitation scoring's calibration against qualified teachers' marks (W1952, P6.16 clause 3), GENERATED by "
         "scripts/recitation_calibration.py and never typed: a rule's calibrated flag is read from this file only, "
         "and only after the server has computed every figure again from the set named here and the verdicts below "
         "(agentic_core/religious_domain/recitation_scoring/calibration.py); a flag or figure changed by hand "
         "calibrates nothing. The verdicts are the pipeline's on each instance (no audio is kept).")


MADE_UP_ABOUT = ("MADE-UP REPORT: every recording, reciter, teacher, mark and figure below is made up; nothing here "
                 "calibrates anything or measures any reciter or teacher. ")


def build_report(doc: dict, set_path: Optional[str], set_sha: Optional[str], verdicts: Dict[str, List[dict]],
                 model_said: dict, not_read: Tuple[dict, ...] = ()) -> dict:
    made_up = doc.get("made_up") is not False
    _, not_counted = counted_marks(doc)
    return {
        "about": (MADE_UP_ABOUT if made_up else "") + ABOUT, "generated_by": GENERATED_BY, "threshold": {
            "min_instances": MIN_INSTANCES, "min_kappa": MIN_KAPPA, "within_teachers": WITHIN, "said": THRESHOLD_SAID},
        "made_up": made_up,
        "said": (MADE_UP if made_up else "generated from the set marked by qualified teachers named below"),
        "set": {"named": set_path, "supplied": set_path is not None and not made_up, "sha256": set_sha,
                "schema": SCHEMA, "teachers": len(doc["teachers"]), "recordings": len(doc["recordings"]),
                "marks": len(doc["marks"]), "not_counted": not_counted, "recordings_not_read": list(not_read)},
        "model": model_said, "for_the_scholar": FOR_THE_SCHOLAR,
        "rules": compute(doc, verdicts, made_up), "verdicts": {k: verdicts[k] for k in sorted(verdicts)}}


def dumps(report: dict) -> str:
    return json.dumps(report, indent=1, ensure_ascii=False) + "\n"


_cache: Dict[str, Any] = {"key": None, "state": None, "measuring": False}


class measuring:
    """While the pipeline's own verdicts are measured for a report, no rule is calibrated (each finding keeps the
    measure's own confidence): a report is never generated from an earlier report's calibration."""
    def __enter__(self):
        _cache["measuring"] = True
        return self

    def __exit__(self, *exc):
        _cache["measuring"] = False
        return False


def _none(why: str) -> dict:
    return {"calibrated": {}, "said": why, "made_up": None}


def _mtime(p: pathlib.Path):
    from agentic_core.config import file_identity
    try:
        #  review 2: the file's identity and change time too (a file swapped in with the same size and time is seen);
        #  G193 (FU-3570): through a descriptor
        return file_identity(p)
    except OSError:
        return None


def _data_dir() -> pathlib.Path:
    from agentic_core.config import settings
    return pathlib.Path(settings.data_dir)


def _set_path() -> pathlib.Path:
    """Review 2: the teachers' set lives in the data folder only (never tracked)."""
    return _data_dir() / SET_FILE


def _report_path() -> pathlib.Path:
    """Review 2: the report generated from the teachers' set lives beside it (never tracked)."""
    return _data_dir() / REPORT_FILE


def state() -> dict:
    """{"calibrated": {rule id: its figures}, "said": why}: the rules the generated report calibrates, after every
    figure is computed again here (see the module's words); nothing when anything does not hold. The report from the
    teachers' set is read from the data folder; with none there, the tracked report, which is made up and calibrates
    nothing (a tracked report claiming a supplied set calibrates nothing either)."""
    if _cache["measuring"]:
        return _none("no rule is calibrated while the pipeline's verdicts are measured for a report")
    tracked, rp, sp = ROOT / REPORT, _report_path(), _set_path()
    key = (str(ROOT), str(rp), _mtime(tracked), _mtime(rp), _mtime(sp))
    if _cache["key"] == key and _cache["state"] is not None:
        return _cache["state"]
    if rp.exists():
        st = _state(rp, sp)
    else:
        st = _state(tracked, sp, tracked=True)
        if st["said"] == MADE_UP and sp.exists():
            st = _none(NOT_YET)
    _cache["key"], _cache["state"] = key, st
    return st


def _state(rp: pathlib.Path, sp: pathlib.Path, tracked: bool = False) -> dict:
    try:
        doc = json.loads(rp.read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return _none(NO_REPORT)
    if not isinstance(doc, dict) or doc.get("generated_by") != GENERATED_BY:
        return _none(NOT_GENERATED)
    if doc.get("made_up") is not False:
        return {**_none(MADE_UP), "made_up": True}
    if tracked:
        return _none(TRACKED_REAL)
    s = doc.get("set") if isinstance(doc.get("set"), dict) else {}
    if s.get("named") != SET:
        return _none(SET_CHANGED)
    try:
        raw = sp.read_bytes()
        the_set = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        return _none(SET_CHANGED)
    if sha256(raw) != s.get("sha256"):
        return _none(SET_CHANGED)
    if check_set(the_set) or the_set.get("made_up") is not False:
        return _none(SET_WRONG)
    verdicts = doc.get("verdicts")
    #  review 1: verdicts the report says no installed model gave are not the pipeline's (typed, or made up)
    if verdicts and not (isinstance(doc.get("model"), dict) and doc["model"].get("installed") is True):
        return _none(NOT_ITS_SET)
    try:
        again = compute(the_set, verdicts if isinstance(verdicts, dict) else {}, made_up=False)
    except (AttributeError, KeyError, TypeError, ValueError):
        return _none(NOT_ITS_SET)
    if not isinstance(verdicts, dict):
        return _none(NOT_ITS_SET)
    if json.dumps(again, sort_keys=True) != json.dumps(doc.get("rules"), sort_keys=True):
        return _none(NOT_ITS_SET)
    return {"calibrated": {r["rule"]: r for r in again if r["calibrated"]}, "made_up": False,
            "said": "generated from the set marked by qualified teachers; each rule says whether it met the threshold"}


def is_calibrated(rule_id: str) -> bool:
    return rule_id in state()["calibrated"]


def said_for(rule_id: str) -> Optional[str]:
    """The ending of a calibrated rule's finding: the agreement measured, published with it."""
    r = state()["calibrated"].get(rule_id)
    if r is None:
        return None
    #  review 2: "at least" is said rounded DOWN (0.6049 is "at least 0.60", 0.6951 never "at least 0.70")
    low = math.floor(r["pipeline_kappa_lowest"] * 100) / 100
    return (f"calibrated: on {r['instances']} instances marked by qualified teachers this rule's agreement (kappa) "
            f"with each teacher was at least {low:.2f}, the teachers' with each other "
            f"{r['teachers_kappa']:.2f} (the report generated from their set); the confidence is calibrated on the "
            "same set")


def confidence_for(rule_id: str, raw: float) -> float:
    """A calibrated rule's finding: its bin's observed share where the bin held at least MIN_BIN marked findings, the
    rule's pooled share otherwise (review 2; a calibrated rule has at least MIN_BIN); the measure's own when the rule
    is not calibrated."""
    r = state()["calibrated"].get(rule_id)
    if r is None:
        return raw
    b = r["reliability"]["bins"][min(int(raw * BINS), BINS - 1)]
    return float(b["observed_error_share"]) if b["n"] >= MIN_BIN else float(r["reliability"]["pooled_error_share"])


def rule_said(rule_id: str) -> str:
    """What a result's rule line says of its calibration."""
    st = state()
    if rule_id in st["calibrated"]:
        return said_for(rule_id) + "; shown to a learner when scoring is released"
    if st["calibrated"] or st["made_up"] is False:
        return "not calibrated: this rule has not met the threshold in the generated report, so a learner is not shown it"
    return st["said"] + ", so a learner is not shown this rule"


def summary() -> dict:
    st = state()
    return {"report": REPORT, "calibrated_rules": sorted(st["calibrated"]), "said": st["said"],
            "threshold_said": THRESHOLD_SAID}
