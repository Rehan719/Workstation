"""THE SHAPE COMPARISON of a separate service's live answers against its recording (merged round G68; FU-2845, P15.18).

The Owner's live run (docs/OWNER_SITTINGS.md act 8; integration_tests/test_g39_products.py test_g39_live_owner_)
reads every endpoint the adapter calls and compares, endpoint by endpoint, what the service answered against what the
recording says it answers: the status code, the field names (dotted paths, "[]" for a list's items) and each field's
kinds of value (object, list, str, int, bool, null; a figure with a fraction is read as exact text, so "str"). The
report says "read whole" when every recorded endpoint was called, answered the recorded status and carried exactly the
recorded fields with exactly the recorded kinds; otherwise it lists each difference. It never holds a value: only
endpoints, status codes, field names and kinds. A field name that is not a plain identifier is shown as KEY_NOT_SHOWN.

THE RECORDINGS' BASIS CHANGES ONLY THROUGH A RECORDED LIVE RUN. A run that read whole may be kept (the Owner's choice,
G39_LIVE_RECORD=on in the run's terminal) as a run record in LIVE_RUNS: the service, the release the Owner ran, the
date, the report, the digest of the recording's shapes it was compared against and the report's own digest. The
fixture maker (integration_tests/fixtures/migration/make.py) reads LIVE_RUNS and only then writes the recording's basis
as "read from live-<service>-<release> on <date>"; a recording whose basis is anything but "from memory" without a
run record that matches its shapes is one the maker did not make (its check fails). Nothing here reaches the network,
sets a switch or calls a model; write_run is the one writer and the live run its one caller."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIVE_RUNS = ROOT / "integration_tests" / "fixtures" / "services" / "live_runs.json"
READ_WHOLE = "read whole"
DIFFERS = "differs"
KEY_NOT_SHOWN = "KEY_NOT_SHOWN"
PLAIN_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_ ]{0,63}")
RELEASE = re.compile(r"v?[0-9][A-Za-z0-9._-]{0,39}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
RUNS_KIT = "live-runs/1"
RUN_ABOUT = ("each entry is written only by the Owner's live run (test_g39_live_owner_, G39_LIVE_RECORD=on) after it "
             "read whole; the fixture maker reads it to write a recording's basis; never edited by hand")


class Refused(ValueError):
    pass


def _kind(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, str):
        return "str"
    if isinstance(v, dict):
        return "object"
    if isinstance(v, list):
        return "list"
    return "other"


def _key(k: Any) -> str:
    k = str(k)
    return k if PLAIN_KEY.fullmatch(k) else KEY_NOT_SHOWN


def shape_of(body: Any) -> Dict[str, List[str]]:
    """{field path: sorted kinds} for one answer: names and kinds only, never a value."""
    out: Dict[str, set] = {}

    def walk(v: Any, path: str) -> None:
        out.setdefault(path or "$", set()).add(_kind(v))
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{path}.{_key(k)}" if path else _key(k))
        elif isinstance(v, list):
            for x in v:
                walk(x, f"{path}[]" if path else "[]")
    walk(body, "")
    return {k: sorted(v) for k, v in sorted(out.items())}


def _merge(into: Dict[str, Any], status: int, shape: Dict[str, List[str]]) -> None:
    into.setdefault("statuses", set()).add(int(status))
    f = into.setdefault("fields", {})
    for k, kinds in shape.items():
        f.setdefault(k, set()).update(kinds)


def recorded_shapes(recording: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for e in recording.get("exchanges") or []:
        _merge(out.setdefault(f"{e['method']} {e['path']}", {}), e["status"], shape_of(e.get("body")))
    return out


def live_shapes(seen: List[Tuple[str, str, int, Dict[str, List[str]]]]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for method, path, status, shape in seen:
        _merge(out.setdefault(f"{method} {path}", {}), status, shape)
    return out


def _plain(d: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    return {ep: {"statuses": sorted(v["statuses"]), "fields": {k: sorted(x) for k, x in sorted(v["fields"].items())}}
            for ep, v in sorted(d.items())}


def shape_digest(recording: Dict[str, Any]) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(_plain(recorded_shapes(recording)), sort_keys=True)
                                      .encode("utf-8")).hexdigest()


def compare(service: str, recording: Dict[str, Any], seen: List[Tuple[str, str, int, Dict[str, List[str]]]]
            ) -> Dict[str, Any]:
    """The report (see the module's words): per endpoint, the statuses, the fields missing live, the fields only live,
    and the fields whose kinds differ; READ_WHOLE only when none differs and every recorded endpoint was called."""
    rec, live = _plain(recorded_shapes(recording)), _plain(live_shapes(seen))
    endpoints = []
    for ep in sorted(set(rec) | set(live)):
        r, lv = rec.get(ep), live.get(ep)
        row: Dict[str, Any] = {"endpoint": ep, "recorded_status": r["statuses"] if r else None,
                               "live_status": lv["statuses"] if lv else None}
        if r is None:
            row["said"] = "called live, not in the recording"
        elif lv is None:
            row["said"] = "in the recording, not called live (an earlier call stopped the run)"
        else:
            rf, lf = r["fields"], lv["fields"]
            row["missing_live"] = sorted(set(rf) - set(lf))
            row["only_live"] = sorted(set(lf) - set(rf))
            if row["only_live"]:                    # G151: their kinds too, so a recording is corrected from one run
                row["only_live_kinds"] = {k: lf[k] for k in row["only_live"]}
            row["kinds_differ"] = [{"field": k, "recorded": rf[k], "live": lf[k]}
                                   for k in sorted(set(rf) & set(lf)) if rf[k] != lf[k]]
        row["same"] = bool(r and lv and r["statuses"] == lv["statuses"] and not row["missing_live"]
                           and not row["only_live"] and not row["kinds_differ"])
        endpoints.append(row)
    verdict = READ_WHOLE if endpoints and all(e["same"] for e in endpoints) else DIFFERS
    return {"service": service, "verdict": verdict, "endpoints": endpoints}


def lines(report: Dict[str, Any]) -> List[str]:
    """The report as the lines the Owner reads and tells the cloud session (no value is in it)."""
    out = [f"{report['service']}: {report['verdict']}"]
    for e in report["endpoints"]:
        if e["same"]:
            out.append(f"  {e['endpoint']}: same (status {e['live_status']})")
            continue
        out.append(f"  {e['endpoint']}: status recorded {e['recorded_status']}, live {e['live_status']}"
                   + (f"; {e['said']}" if e.get("said") else ""))
        for k in e.get("missing_live") or []:
            out.append(f"    missing live: {k}")
        for k in e.get("only_live") or []:
            out.append(f"    only live: {k} ({'/'.join((e.get('only_live_kinds') or {}).get(k) or ['kind not said'])})")
        for d in e.get("kinds_differ") or []:
            out.append(f"    kinds differ: {d['field']} recorded {'/'.join(d['recorded'])}, live {'/'.join(d['live'])}")
    return out


def _report_digest(report: Dict[str, Any]) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(report, sort_keys=True).encode("utf-8")).hexdigest()


def run_record(report: Dict[str, Any], recording: Dict[str, Any], release: str, date: str) -> Dict[str, Any]:
    """The run record of a live run that read whole; refused otherwise."""
    if report.get("verdict") != READ_WHOLE:
        raise Refused("only a live run that read whole is kept as a run record")
    if report.get("service") != recording.get("service"):
        raise Refused("the report and the recording are of different services")
    if not isinstance(release, str) or not RELEASE.fullmatch(release):
        raise Refused("G39_LIVE_RELEASE is the release tag the Owner ran (for example v1.2.3)")
    if not isinstance(date, str) or not DATE.fullmatch(date):
        raise Refused("a run record's date is YYYY-MM-DD")
    return {"service": report["service"], "release": release, "date": date, "verdict": READ_WHOLE,
            "recording_shape": shape_digest(recording), "report": report, "report_sha256": _report_digest(report)}


def read_runs(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    p = pathlib.Path(path or LIVE_RUNS)
    if not p.is_file():
        return {"kit": RUNS_KIT, "about": RUN_ABOUT, "runs": {}}
    doc = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("kit") != RUNS_KIT or not isinstance(doc.get("runs"), dict):
        raise Refused("the live-run record is not the kit's own")
    return doc


def write_run(record: Dict[str, Any], path: Optional[pathlib.Path] = None) -> pathlib.Path:
    """Keep one run record (the live run's only writer). The maker then writes the recording's basis from it."""
    if run_refusal(record) is not None:
        raise Refused(run_refusal(record))
    from agentic_core.config import atomic_write_json
    p = pathlib.Path(path or LIVE_RUNS)
    doc = read_runs(p)
    doc["runs"][record["service"]] = record
    atomic_write_json(p, json.loads(json.dumps(doc, sort_keys=True)), indent=1, newline="\n", final_newline=True)
    return p


def run_refusal(record: Any, recording: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Why this run record does not back a recording's basis, or None."""
    if not isinstance(record, dict) or record.get("verdict") != READ_WHOLE:
        return "a run record is a live run that read whole"
    rep = record.get("report")
    if not isinstance(rep, dict) or rep.get("verdict") != READ_WHOLE or rep.get("service") != record.get("service") \
            or not all(isinstance(e, dict) and e.get("same") is True for e in rep.get("endpoints") or [None]):
        return "a run record's report read whole, endpoint by endpoint"
    if record.get("report_sha256") != _report_digest(rep):
        return "a run record's report is the one the run made"
    if not RELEASE.fullmatch(str(record.get("release"))) or not DATE.fullmatch(str(record.get("date"))):
        return "a run record names its release and date"
    if recording is not None and record.get("recording_shape") != shape_digest(recording):
        return "the run was compared against a recording of another shape"
    return None


def basis_for(service: str, recording: Dict[str, Any], path: Optional[pathlib.Path] = None) -> Optional[str]:
    """The basis a recording may say, from a matching run record, or None (it stays "from memory")."""
    rec = read_runs(path)["runs"].get(service)
    if rec is None or run_refusal(rec, recording) is not None:
        return None
    return f"read from live-{service}-{rec['release']} on {rec['date']}"
