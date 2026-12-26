"""python -m agentic_core.lab - the Owner's lab commands on a development worker (W2503, W2505, W2506; merged round G09).

    run EXP --root DIR          run one experiment of docs/LAB_EXPERIMENTS.json, one tester sandbox per arm under DIR
    env SET --root DIR [--model SLOT] [--wait S]   run a set of agent environments (core, refusals, isolation, rules,
                                all, or one environment's id); --wait waits S seconds for a case to measure it: past its
                                own cap it is still "timeout", with the seconds it took (G153)
    calibrate                   read every environment's verifier against its plants and its clean reference
    stop                        write the stop file: a running experiment ends at its next trial
    compare EXP                 the comparison of the latest kept run of EXP (reads records, runs nothing)
    sign-digest                 G84 (FU-2924): the digest of the set version's requests, for the Owner to sign on
                                their laptop (python -m agentic_core.owner_signing sign --digest HEX)
    signature                   G84 (FU-2924): the signature typed back at the Owner's own terminal, verified against
                                the pinned key before it is kept; refused in an AI agent's session and off a terminal
    overhead                    the latest kept run of E6, one row per protocol beside native, or "not measured"
    revision NS FILE --version V   a revision's schema (a file you copied) read against the vendored one; adopts nothing
    harness [SUBJECT] [--root DIR] [--model SLOT]   the evaluation harness (off): with no SUBJECT, what it is now; else
                                calibration, env:<set> or review:<discipline>, judged in its own environment

Each refuses on the release machine and off a worker, and runs nothing outside the sandboxes it makes."""
from __future__ import annotations

import argparse
import json
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m agentic_core.lab")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("experiment")
    r.add_argument("--root", required=True)
    e = sub.add_parser("env")
    e.add_argument("set")
    e.add_argument("--root", required=True)
    e.add_argument("--model", default=None)
    e.add_argument("--wait", type=float, default=None)
    sub.add_parser("calibrate")
    sub.add_parser("stop")
    c = sub.add_parser("compare")
    c.add_argument("experiment")
    sub.add_parser("sign-digest")
    sub.add_parser("signature")
    sub.add_parser("overhead")
    v = sub.add_parser("revision")
    v.add_argument("namespace")
    v.add_argument("file")
    v.add_argument("--version", required=True)
    h = sub.add_parser("harness")
    h.add_argument("subject", nargs="?", default=None)
    h.add_argument("--root", default=None)
    h.add_argument("--model", default=None)
    a = ap.parse_args(argv)
    from agentic_core.interop import protocol_lab
    from agentic_core.lab import fixtures, record, runner
    try:
        if a.cmd == "run":
            out = runner.run_experiment(a.experiment, a.root)
            said = {k: out[k] for k in ("run_id", "data_root_unchanged", "stopped", "calibrated", "calibrated_why")}
            said["arms"] = {k: {"passing": v["passing"], "denominator": v["denominator"]} for k, v in out["arms"].items()}
        elif a.cmd == "env":
            out = runner.run_environments(a.set, a.root, model=a.model,
                                          **({"wait_seconds": a.wait} if a.wait is not None else {}))
            said = {"run_id": out["run_id"], **{k: out["arms"]["environments"][k] for k in ("passing", "denominator",
                                                                                              "of")},
                    "not_finished": {c["environment"]: c["why"] for c in out["arms"]["environments"]["cases"]
                                     if c["outcome"] == "timeout"}}
        elif a.cmd == "calibrate":
            out = fixtures.calibrate()
            said = {k: out[k] for k in ("calibrated", "plants", "plants_failed", "references_passed", "basis")}
        elif a.cmd == "stop":
            said = {"stop_file": str(runner.request_stop())}
        elif a.cmd in ("sign-digest", "signature"):
            said = _signature(a.cmd)
        elif a.cmd == "overhead":
            kept = sorted(record.runs_for(None, "E6"), key=lambda x: str(x.get("ended_at") or ""))
            said = protocol_lab.overhead(kept[-1] if kept else None)
        elif a.cmd == "revision":
            said = protocol_lab.revision_file(a.namespace, a.file, a.version)
        elif a.cmd == "harness":
            from agentic_core.lab import harness
            if a.subject is None:
                said = harness.standing()
            else:
                out = harness.run(a.subject, a.root, model=a.model)
                said = {k: out[k] for k in ("run_id", "calibrated", "calibrated_why", "agreement", "standing")}
        else:
            defn = record.experiment(a.experiment)
            said = record.compare(defn, record.arms_of(record.runs_for(None, a.experiment)))
    except (record.Refused, protocol_lab.Refused, ValueError) as x:
        print(json.dumps({"refused": str(x)}))
        return 2
    print(json.dumps(said, indent=1))
    return 0


def _signature(cmd: str) -> dict:
    """G84 (FU-2924) - the Owner's signing of the lab's requests: the digest shown, or the signature typed back and
    verified against the pinned key before it is kept. The signature is the Owner's act at their own terminal."""
    from agentic_core import owner_signing, owners_terminal as ot
    from agentic_core.lab import fixtures, signing
    envs, version = fixtures.environments(), fixtures.set_version()["version"]
    if cmd == "sign-digest":
        return {"set_version": version, "environments": len(envs),
                "digest": owner_signing.signing_digest(signing.subject(envs, version))}
    if ot.in_an_ai_session():
        raise signing.Refused(ot.IN_AN_AI_SESSION)
    if not ot.typed_at_a_terminal():
        raise signing.Refused("the signature is typed at the Owner's own terminal: stdin is not a terminal, so nothing "
                              "was kept")
    rec = signing.keep(envs, version, input("The signature `sign` printed: "))
    return {"kept": True, "set_version": rec["set_version"], "environments": len(rec["requests"])}


if __name__ == "__main__":
    sys.exit(main())
