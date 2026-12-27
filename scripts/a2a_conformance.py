"""W3312 (AP-13, P17.13; merged round G32) - A2A CONFORMANCE: the record, and the SDK legs' runner.

    python scripts/a2a_conformance.py render   # write docs/A2A_CONFORMANCE.json from this script's record
    python scripts/a2a_conformance.py check    # the file is the record, whole, and every case has a result or a reason
    python scripts/a2a_conformance.py run      # says where the SDK legs run (see below); it runs nothing here

THE MINIMUM (P17.13): the official SDK's sample client against this platform's server, and this platform's client
against the SDK's sample server, each passing send, stream, get, list and cancel; any further TCK case passed or a
recorded deviation with its reason; nothing outbound.

THE SDK LEGS (W3498, FU-2874; review 2 of G44's second half). The official a2a-sdk 1.4.1 runs in its own environment, on
GitHub's runner, never here and never in the product: the job heavy-a2a of .github/workflows/heavy_tools_live.yml
(started by hand), in a network namespace that holds the loopback alone. What it said is kept in
docs/ci_live_runs_2026-12-26.json, and sdk_leg() reads each leg from those lines: "passed" only where the run's own line
says so, else "not recorded". Nobody types a pass. The SDK's client is create_client over the SDK's own transport, driven
by .github/heavy/a2a_sdk_client.py (the project's samples/cli.py asks a person for each message and cannot sign); its
server is the project's samples/hello_world_agent.py at the release's tag, unchanged. The TCK fetches what it runs, and
signs no request, so it is "not run: needs the network". Beside them, each case has a STAND-IN leg: a hand-written
stand-in for the SDK's samples (integration_tests/fixtures/a2a_ref/, clearly labelled, NOT the SDK), driven in-process by
the guard test_w3312_ (integration_tests/test_g32_a2a.py), which runs both directions and fails unless every stand-in
result recorded here is what it observes. A stand-in pass is not an SDK pass.

THE SCHEMA LEGS (W3498, FU-2852; the second half of merged round G44): each case has a third leg, "schema": this
platform's own side of it (its server's answer; its client's request) read against BOTH vendored files, the published
bundle (a2a.json) and the schema the pinned generator makes from the vendored a2a.proto (a2a_from_proto.json, which
marks what the proto requires). schema_problem() is that reading; test_g44b_ drives every case through it. It is not an
SDK pass either: the SDK reads with its own code.

Nothing here connects, listens or installs anything; no SDK is imported."""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any, Dict, List

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "A2A_CONFORMANCE.json"
LOCK = ROOT / "locks" / "worker" / "a2a.txt"
RUNS = ROOT / "docs" / "ci_live_runs_2026-12-26.json"
SDK_JOB = "heavy-a2a"
NOT_RECORDED = "not recorded"
TCK_NOT_RUN = "not run: needs the network"
TCK_WHY = ("the A2A TCK fetches what it runs, and it signs no request, so this platform's server would answer each of its "
           "cases 401; nothing here reaches the network")
CASES = ("send", "stream", "get", "list", "cancel")
FURTHER = ("resubscribe",)
GUARD = "integration_tests/test_g32_a2a.py::test_w3312_both_directions_pass_the_minimum_on_the_stand_in_and_nothing_" \
        "leaves"
#  W3498 (FU-2852) - the schema legs: what this platform puts on the wire, read against both vendored files
SCHEMA_GUARD = "integration_tests/test_g44b_audit_ready.py::test_g44b_fu2852_every_answer_and_request_holds_in_both_" \
               "vendored_a2a_files"
SCHEMA_WHAT = ("this platform's own side of the case (its server's answer, its client's request) read against both "
               "vendored files: the published bundle a2a.json and the schema made from the vendored a2a.proto, which marks "
               "what the proto requires. Not an SDK pass")
#  {operation: (the request's definition, the answer's, whether the answer is a stream)}
SHAPES = {"SendMessage": ("SendMessageRequest", "SendMessageResponse", False),
          "SendStreamingMessage": ("SendMessageRequest", "StreamResponse", True),
          "GetTask": ("GetTaskRequest", "Task", False), "ListTasks": ("ListTasksRequest", "ListTasksResponse", False),
          "CancelTask": ("CancelTaskRequest", "Task", False),
          "SubscribeToTask": ("SubscribeToTaskRequest", "StreamResponse", True),
          "CreateTaskPushNotificationConfig": ("TaskPushNotificationConfig", "TaskPushNotificationConfig", False)}
STAND_IN = ("a hand-written stand-in for the a2a-sdk samples (integration_tests/fixtures/a2a_ref/), NOT the SDK; "
            "driven in-process by the guard")
DIRECTIONS = (
    ("sdk_client_against_our_server", "the SDK's sample client against this platform's A2A server (on the listener, "
                                      "A2A_LISTEN on in the test only)"),
    ("our_client_against_sdk_server", "this platform's A2A client (through G19's PeerSender, to the loopback only "
                                      "through the tests' constructor) against the SDK's sample server"))
#  the readings of the 1.0 shapes; reconciled with both vendored files (G93; W3498) and with the SDK (W3498: FU-2852)
DEVIATIONS = (
    ("method names", "The wire uses A2A 1.0's JSON-RPC names (SendMessage, SendStreamingMessage, GetTask, ListTasks, "
                     "CancelTask, SubscribeToTask, CreateTaskPushNotificationConfig); message/send and the rest are this "
                     "platform's operation names (a peer's methods, its trust and a delegation's scope)."),
    ("refusal code", "A refusal by the one admission order answers -32050 (JSON-RPC's implementation-defined range) "
                     "with the HTTP status (401, 403, 409, 429, 503): A2A names no code for it."),
    ("tasks wait for a person", "Every task a peer sends waits for a person's decision (decision C6), so send answers a "
                                "SUBMITTED task and a stream ends at the log's end; a sample that expects work done at "
                                "once reads this as a deviation, by design."),
    ("stream events", "Each server-sent event carries an id; a stream's events are {task}, {statusUpdate} and "
                      "{artifactUpdate}; resubscribe reads the SSE Last-Event-ID header and answers the events after "
                      "it."),
    ("push configuration", "CreateTaskPushNotificationConfig is read and answered in the vendored schema's flat shape "
                           "{taskId, url} (the 0.3 form, the url nested, is refused: G93); the key is made by this "
                           "platform and answered once as authentication {scheme ws-hmac-sha256, "
                           "credentials}; a URL other than the peer row's own loopback endpoint is refused; the read, "
                           "list and delete methods are not served (UnsupportedOperation)."),
    ("client signature", "This platform's client does not sign its requests (the instance key is AP-12's); its server "
                         "requires the peer signature of every caller (G13), so an unsigned sample client is "
                         "refused 401 there."),
    ("resuming a stream", "The SDK's server gives its events no id (W3498's run), so a stream cut from it is resumed by "
                          "subscribing to the task again, never after a Last-Event-ID; this platform's own server gives "
                          "ids and the SDK's client resumes after one."),
    ("the card's address", "This platform's card names its paths and no host (P17.43 publishes one), so the SDK's client is "
                           "given the address beside the card; the card itself is read whole by the SDK's own type."),
    ("redirects", "Every redirect a peer answers is refused, on the peer row's own endpoint or off it (FU-2842)."),
)


def sdk_state() -> str:
    """'pending' while the a2a-sdk worker environment is not written (locks/worker/a2a.txt), else 'present'."""
    try:
        text = LOCK.read_text(encoding="utf-8")
    except OSError:
        return "pending"
    return "pending" if "status: pending" in text else "present"


def schema_problem(defname: str, value: Any, root: Any = None) -> str:
    """"" when `value` is a `defname` of BOTH vendored A2A files (the published bundle, every member it names and no other;
    the schema made from the vendored proto, whose required members it marks), else which file refused it and where. A
    file pending, missing or changed is a refusal. Nothing is fetched."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import jsonschema
    from agentic_core.interop import versions
    from agentic_core.interop.a2a import types as T
    try:
        sch, key, registry = T._bundle(versions.schema("A2A", root).read_bytes())
        made = json.loads(versions.schema("A2A", root, 2).read_text(encoding="utf-8"))["$defs"]
    except (OSError, ValueError, KeyError) as e:
        return str(e) or "refused: a vendored A2A file could not be read"
    names = [k for k in sch[key] if k.replace(" ", "") == defname]
    if len(names) != 1 or defname not in made:
        return f"refused: a vendored A2A file names no {defname}"
    for said, checker in (
            ("a2a.json", jsonschema.Draft202012Validator({"$ref": f"#/{key}/{names[0].replace(' ', '%20')}", key: sch[key]},
                                                         registry=registry)),
            ("a2a_from_proto.json", jsonschema.Draft202012Validator({"$ref": f"#/$defs/{defname}", "$defs": made}))):
        first = next(iter(sorted(checker.iter_errors(value), key=lambda e: [str(p) for p in e.absolute_path])), None)
        if first is not None:
            return f"{said}: not a {defname} at /{'/'.join(str(p) for p in first.absolute_path)} ({first.validator})"
    return ""


def kept() -> Dict[str, Any]:
    """The kept SDK run ({run, said}), only when its job ended in success; {} otherwise."""
    try:
        doc = json.loads(RUNS.read_text(encoding="utf-8"))
        k = doc["kept"]["a2a"]
        job = next(r for r in doc["runs"] if r["run"] == k["run"])["jobs"][SDK_JOB]
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        return {}
    return k if job.get("result") == "success" else {}


def sdk_leg(direction: str, case: str) -> str:
    """A leg as the kept run's own line says it: "passed", or not recorded (a line saying anything else is no pass)."""
    return "passed" if f"a2a: {direction}: {case}: passed" in (kept().get("said") or []) else NOT_RECORDED


def record() -> Dict[str, Any]:
    directions: List[Dict[str, Any]] = []
    for did, what in DIRECTIONS:
        cases = [{"case": c, "minimum": c in CASES, "sdk": sdk_leg(did, c), "stand_in": "passed", "held_by": GUARD,
                  "schema": "passed", "schema_held_by": SCHEMA_GUARD} for c in CASES + FURTHER]
        directions.append({"id": did, "what": what, "cases": cases})
    return {
        "about": "A2A 1.0 conformance (W3312, AP-13, P17.13; merged round G32), written by scripts/a2a_conformance.py "
                 "render. The SDK legs are read from the kept run of the official a2a-sdk in its own environment on "
                 "GitHub's runner (docs/ci_live_runs_2026-12-26.json; FU-2874); one with no passing line there reads \""
                 + NOT_RECORDED + "\". The stand-in legs are " + STAND_IN
                 + ". A stand-in pass is not an SDK pass. The schema legs are " + SCHEMA_WHAT + ".",
        "protocol": "A2A",
        "version": "1.0",
        "sdk": {"package": "a2a-sdk==1.4.1", "environment": "locks/worker/a2a.txt", "state": sdk_state(),
                "installed_in_the_product": False, "run": kept().get("run"), "job": SDK_JOB},
        "tck": {"result": TCK_NOT_RUN, "why": TCK_WHY},
        "nothing_outbound": "every leg runs in-process or on the loopback literals; the guard's socket spy fails any "
                            "connection",
        "directions": directions,
        "deviations": [{"what": w, "reason": r} for w, r in DEVIATIONS],
    }


def problems(doc: Any) -> List[str]:
    out: List[str] = []
    if not isinstance(doc, dict):
        return ["the file is not an object"]
    if doc != record():
        out.append("docs/A2A_CONFORMANCE.json is not this script's record: run render")
    for d in doc.get("directions") or []:
        got = {c.get("case") for c in d.get("cases") or []}
        if not set(CASES) <= got:
            out.append(f"{d.get('id')}: the minimum's cases are not all recorded")
        for c in d.get("cases") or []:
            for leg in ("sdk", "stand_in", "schema"):
                v = c.get(leg)
                if not isinstance(v, str) or not (v == "passed" or v == NOT_RECORDED or v.startswith("deviation: ")):
                    out.append(f"{d.get('id')}/{c.get('case')}: {leg} has no result or reasoned deviation")
    for dv in doc.get("deviations") or []:
        if not (isinstance(dv, dict) and dv.get("what") and dv.get("reason")):
            out.append("a deviation names what and its reason")
    if sdk_state() == "pending" and any(c.get("sdk") != NOT_RECORDED for d in doc.get("directions") or []
                                        for c in d.get("cases") or []):
        out.append("an SDK leg is recorded while the SDK environment is pending")
    return out


def main(argv: List[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "check"
    if cmd == "render":
        DOC.write_bytes((json.dumps(record(), indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
        print("written:", DOC.relative_to(ROOT).as_posix())
        return 0
    if cmd == "check":
        try:
            doc = json.loads(DOC.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print("docs/A2A_CONFORMANCE.json could not be read")
            return 1
        p = problems(doc)
        for x in p:
            print(x)
        print("ok" if not p else f"{len(p)} problem(s)")
        return 0 if not p else 1
    if cmd == "run":
        print("the SDK legs run on GitHub's runner only: the job heavy-a2a of .github/workflows/heavy_tools_live.yml, started "
              "by hand; its lines are kept in docs/ci_live_runs_2026-12-26.json. Nothing was run here")
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
