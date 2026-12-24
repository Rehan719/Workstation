"""W3312 (AP-13, P17.13; merged round G32) - A2A CONFORMANCE: the record, and the SDK legs' runner.

    python scripts/a2a_conformance.py render   # write docs/A2A_CONFORMANCE.json from this script's record
    python scripts/a2a_conformance.py check    # the file is the record, whole, and every case has a result or a reason
    python scripts/a2a_conformance.py run      # the SDK legs: only in the a2a-sdk's own environment (see below)

THE MINIMUM (P17.13): the official SDK's sample client against this platform's server, and this platform's client
against the SDK's sample server, each passing send, stream, get, list and cancel; any further TCK case passed or a
recorded deviation with its reason; nothing outbound.

WHAT IS RECORDED NOW. The SDK is installed only in its own worker environment (locks/worker/a2a.txt), by the Owner's
sitting (1) (FU-2768): it is PENDING, so every SDK leg reads "not recorded (the Owner's step)", and `run` records
nothing until the lock is written. The TCK fetches what it runs, so it is "not run: needs the network". Beside them,
each case has a STAND-IN leg: a hand-written stand-in for the SDK's samples (integration_tests/fixtures/a2a_ref/,
clearly labelled, NOT the SDK), driven in-process by the guard test_w3312_ (integration_tests/test_g32_a2a.py), which
runs both directions and fails unless every stand-in result recorded here is what it observes. A stand-in pass is not
an SDK pass: P17.13 stays open until the SDK legs are recorded.

Nothing here connects, listens or installs anything; no SDK is imported."""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any, Dict, List

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "A2A_CONFORMANCE.json"
LOCK = ROOT / "locks" / "worker" / "a2a.txt"
NOT_RECORDED = "not recorded (the Owner's step)"
TCK_NOT_RUN = "not run: needs the network"
CASES = ("send", "stream", "get", "list", "cancel")
FURTHER = ("resubscribe",)
GUARD = "integration_tests/test_g32_a2a.py::test_w3312_both_directions_pass_the_minimum_on_the_stand_in_and_nothing_" \
        "leaves"
STAND_IN = ("a hand-written stand-in for the a2a-sdk samples (integration_tests/fixtures/a2a_ref/), NOT the SDK; "
            "driven in-process by the guard")
DIRECTIONS = (
    ("sdk_client_against_our_server", "the SDK's sample client against this platform's A2A server (on the listener, "
                                      "A2A_LISTEN on in the test only)"),
    ("our_client_against_sdk_server", "this platform's A2A client (through G19's PeerSender, to the loopback only "
                                      "through the tests' constructor) against the SDK's sample server"))
#  this round's readings of the 1.0 shapes, written without the vendored schema or the SDK (FU-2852 reconciles them)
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
    ("redirects", "Every redirect a peer answers is refused, on the peer row's own endpoint or off it (FU-2842)."),
)


def sdk_state() -> str:
    """'pending' while the a2a-sdk worker environment is not written (locks/worker/a2a.txt), else 'present'."""
    try:
        text = LOCK.read_text(encoding="utf-8")
    except OSError:
        return "pending"
    return "pending" if "status: pending" in text else "present"


def record() -> Dict[str, Any]:
    directions: List[Dict[str, Any]] = []
    for did, what in DIRECTIONS:
        cases = [{"case": c, "minimum": True, "sdk": NOT_RECORDED, "stand_in": "passed", "held_by": GUARD}
                 for c in CASES]
        cases += [{"case": c, "minimum": False, "sdk": NOT_RECORDED, "stand_in": "passed", "held_by": GUARD}
                  for c in FURTHER]
        directions.append({"id": did, "what": what, "cases": cases})
    return {
        "about": "A2A 1.0 conformance (W3312, AP-13, P17.13; merged round G32), written by scripts/a2a_conformance.py "
                 "render. The SDK legs are recorded only from the a2a-sdk's own environment, which the Owner's sitting "
                 "installs (FU-2768; pinned at Sitting 1); until a round runs them from there (FU-2874) each reads \""
                 + NOT_RECORDED + "\". The stand-in legs are " + STAND_IN
                 + ". A stand-in pass is not an SDK pass.",
        "protocol": "A2A",
        "version": "1.0",
        "sdk": {"package": "a2a-sdk==1.4.1", "environment": "locks/worker/a2a.txt", "state": sdk_state(),
                "installed_in_the_product": False},
        "tck": {"result": TCK_NOT_RUN, "why": "the A2A TCK fetches what it runs; nothing here reaches the network"},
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
            for leg in ("sdk", "stand_in"):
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
        if sdk_state() == "pending":
            print(NOT_RECORDED + ": the a2a-sdk environment (locks/worker/a2a.txt) is pending (FU-2768); nothing was "
                                 "run and nothing was recorded")
            return 0
        print("the SDK environment is present: its legs are written and recorded by the round that has it (FU-2874); "
              "nothing was run here")
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
