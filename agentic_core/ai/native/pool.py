"""W2507, W2508 (O04, P12.7, P12.8; merged round G20, with OS-02a W3005, W3006) - THE NATIVE MODEL POOL, BY SLOT.

THE POOL (P12.7). The local models the platform may evaluate are keyed by SLOT (lead_model_<n>), one per entry of the
dated register (model_resource.CANDIDATE_LEADS, recorded 16 Oct and kept as recorded, MQ33): model_resource.candidate_
slots() gives each slot its role, the licence the research named and the date. No model's name is written anywhere
else in the tree: a slot's RUNTIME TAG is read at run time, from the Owner's setting on the machine
(WS_MODEL_SLOT_<SLOT>, e.g. WS_MODEL_SLOT_LEAD_MODEL_1), else the tag the dated register recorded, and whether the
slot is INSTALLED is read from the local runtime's list, now. "Not read" is never "not installed": a runtime that was
not asked, or did not answer, says so. Nothing here downloads, pulls, copies, creates or deletes a model (the ruling of
6 Nov 2026): the runtime is asked to list and describe, nothing else.

  pool(installed, runs)       GET /api/v1/native-ai/pool's answer (the administrator's): each slot with installed,
                              licence read (the runtime's text, W1203) against licence named (the research), role,
                              quantisation and parameter size as the runtime describes them, and the slot's latest
                              environment-set results (P12.6) with their set version.
  slot_tag_for_run(slot)      the runtime tag the lab's `env --model SLOT` serves the arm's own server with, or Refused.
  held(slot_row)              a merged, trained, distilled or adapted slot is refused "held: the Owner's decision
                              (MQ41)": such entries do not exist, and a planted one is never pooled or run.

PROMOTION'S EVIDENCE (P12.8). promotion_evidence(slot, candidate_run, incumbent_run) reads two kept environment runs
(the lab's records, agentic_core/lab/record.py) and refuses unless: the candidate's run is of this slot and the
incumbent's of the incumbent (the promoted slot, or the floor when none is); both are on the CURRENT set version and
the same one; the set was calibrated for both (P12.6 clause 4); and the candidate fails no case the incumbent passes
("a hard constraint the incumbent meets fails", the refusal names the cases) and is not dominated by the incumbent.
It returns both runs' ids and digests, which the promotion record names (clause 2). A SHADOW run is the environment set
only (clause 3): the lab sends each request to the arm's own loopback server; no person's request is ever served by a
candidate, and nothing here routes one. An evaluation is evidence only: it promotes nothing. Promotion is a person's
act, through W2111's capability.promote approval (agentic_core/capability_lifecycle.py promote), at the route."""
from __future__ import annotations

import os
import re
from typing import Any, Dict, Iterable, List, Optional

from agentic_core.ai.native import model_resource as _mr

SLOT = re.compile(r"^lead_model_\d+$")
HELD_MQ41 = "held: the Owner's decision (MQ41)"
#  the entries MQ41 holds until after completion: weight merging and any training (LoRA, distillation, adapters).
#  These are words a slot's kind or key is matched against so the slot is REFUSED; nothing here trains, merges
#  or adapts a model, and no pooled slot is ever one of these kinds.
HELD_KINDS = ("merged", "merge", "trained", "training", "distilled", "adapter", "lora", "fine_tuned", "finetuned")
FLOOR = "floor"
SETTING_PREFIX = "WS_MODEL_SLOT_"


class Refused(ValueError):
    """Nothing was run, written or promoted."""


def _jdigest(value: Any) -> str:
    """sha256 of RFC 8785 JSON (W2111's canonical form, which writes numbers as ECMAScript does): a run's digest."""
    from agentic_core.ops.approvals import digest
    return digest(value)


def setting_name(slot: str) -> str:
    return SETTING_PREFIX + str(slot).upper()


def held(row: Dict[str, Any]) -> Optional[str]:
    """MQ41 - a slot that is a merged, trained, distilled or adapted model is held, by its kind or its key."""
    words = {str(row.get("kind") or "").lower(), str(row.get("derived") or "").lower()}
    words |= set(re.split(r"[_\-\s]+", str(row.get("slot") or "").lower()))
    if words & set(HELD_KINDS) or row.get("derived_from") or row.get("parents"):
        return HELD_MQ41
    return None


def slots(extra: Optional[Iterable[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """The pool's slots (the dated register's, by slot), each checked: a held one is refused here, never pooled."""
    rows = _mr.candidate_slots() + [dict(r) for r in (extra or [])]
    for r in rows:
        why = held(r)
        if why:
            raise Refused(f"the slot {r.get('slot')!r} is {why}: merging and training wait until after completion")
        if not SLOT.match(str(r.get("slot") or "")):
            raise Refused(f"a pool slot is lead_model_<n>, never a model's name ({str(r.get('slot'))[:40]!r})")
    return rows


def _slot_row(slot: str) -> Dict[str, Any]:
    for r in slots():
        if r["slot"] == slot:
            return r
    raise Refused(f"no slot {str(slot)[:40]!r} is in the pool (lead_model_1 to lead_model_{len(slots())})")


def slot_tag(slot: str) -> Dict[str, Any]:
    """{tag, basis}: the Owner's setting for the slot on this machine, else the dated register's recorded tag."""
    row = _slot_row(slot)
    set_tag = (os.getenv(setting_name(slot)) or "").strip()
    if set_tag:
        return {"tag": set_tag, "basis": f"the Owner's setting {setting_name(slot)} on this machine, read now"}
    if row.get("recorded_runtime_tag"):
        return {"tag": row["recorded_runtime_tag"],
                "basis": f"the runtime tag the dated register recorded ({row['recorded_on']})"}
    return {"tag": None, "basis": (f"no runtime tag: the dated register recorded none for this slot and "
                                   f"{setting_name(slot)} is not set on this machine")}


def tag_ref(tag: Optional[str]) -> Optional[str]:
    """Review 1 (G20) - a reference to a runtime tag that names no model: sha256 of its ':latest' form (a bare name and
    its ':latest' are one model). An environment run keeps it, so a run of a slot counts only for the tag the slot has
    NOW: a run made while the slot named another model is stale."""
    import hashlib
    t = str(tag or "").strip()
    if not t:
        return None
    return hashlib.sha256((t if ":" in t else t + ":latest").encode("utf-8")).hexdigest()


def slot_tag_for_run(slot: str) -> str:
    """The lab's --model SLOT: the tag the arm's own server is given, or Refused (nothing is run)."""
    t = slot_tag(slot)
    if not t["tag"]:
        raise Refused(f"the slot {slot} has {t['basis']}, so no environment run of it can be made")
    return t["tag"]


def _forms(tag: Optional[str]) -> set:
    return _mr._tag_forms(tag)


def _row_for(installed: Dict[str, Any], forms: set) -> Optional[Dict[str, Any]]:
    for m in installed.get("models") or []:
        if isinstance(m, dict) and ({str(m.get("name") or ""), str(m.get("routing_name") or "")} & forms):
            return m
    return None


def latest_env_runs(slot: str, runs: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The newest kept environment run of the slot: its id, set version, passing of its denominator, calibration."""
    mine = [r for r in runs if isinstance(r, dict) and r.get("kind") == "environments" and r.get("model_slot") == slot]
    if not mine:
        return None
    r = sorted(mine, key=lambda x: str(x.get("ended_at") or ""))[-1]
    env = ((r.get("arms") or {}).get("environments") or {})
    return {"run_id": r.get("run_id"), "experiment": r.get("experiment"), "set_version": r.get("set_version"),
            "set_calibrated": r.get("set_calibrated"), "passing": env.get("passing"),
            "denominator": env.get("denominator"), "of": env.get("of"), "ended_at": r.get("ended_at")}


def pool(installed: Optional[Dict[str, Any]] = None, runs: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The pool, read now (the route passes the runtime's description and the kept lab runs). A PURE comparison of what
    is passed in: every state can be driven."""
    inst = installed if isinstance(installed, dict) else {}
    read = inst.get("read") is True
    runs = list(runs or [])
    out = []
    for r in slots():
        t = slot_tag(r["slot"])
        forms = _forms(t["tag"])
        row = _row_for(inst, forms) if (read and forms) else None
        if not t["tag"]:
            installed_state, installed_basis = None, f"NOT CHECKED: {t['basis']}"
        elif not read:
            said = str(inst.get("basis") or "the local runtime was not read")
            installed_state, installed_basis = None, (said if said.startswith("NOT READ") else f"NOT READ: {said}")
        elif row is not None:
            installed_state, installed_basis = True, f"in the local runtime's list read at {inst.get('read_at')}"
        else:
            installed_state, installed_basis = False, f"not in the local runtime's list read at {inst.get('read_at')}"
        lic = _mr.licence_family((row or {}).get("licence")) if row is not None else {
            "licence_read": None, "licence_family": None,
            "licence_family_basis": ("not read: the slot is not installed here" if installed_state is False
                                     else "not read: " + installed_basis)}
        latest = latest_env_runs(r["slot"], runs)
        out.append({"slot": r["slot"], "role": r["role"], "licence_named": r["licence_named"],
                    "licence_named_basis": f"the licence the research named ({r['recorded_on']}); not read here",
                    "recorded_on": r["recorded_on"], "runtime_tag_basis": t["basis"],
                    "installed": installed_state, "installed_basis": installed_basis,
                    "licence_read": lic.get("licence_read"), "licence_family": lic.get("licence_family"),
                    "licence_read_basis": lic.get("licence_family_basis"),
                    "quantisation": (row or {}).get("quantization_level"),
                    "parameter_size": (row or {}).get("parameter_size"),
                    "weight_format": (row or {}).get("format"),       # G163 (FU-2748) - as the runtime lists it, or none
                    "described_basis": ("as the runtime describes it" if row is not None else
                                        "not described: " + installed_basis),
                    "latest_environment_run": latest,
                    "latest_environment_run_basis": ("the newest kept environment run of this slot" if latest else
                                                     "no environment run of this slot is kept: run `python -m "
                                                     "agentic_core.lab env all --root DIR --model "
                                                     f"{r['slot']}` on a development worker (the Owner's step)")})
    n_inst = sum(1 for x in out if x["installed"] is True)
    return {"slots": out, "read": read, "read_at": inst.get("read_at"),
            "download": "Nothing here downloads a model: downloading one is the Owner's act (the 6 Nov 2026 ruling).",
            "held": f"merged and trained slots do not exist: {HELD_MQ41}",
            "basis": (f"{len(out)} slot(s), one per entry of the dated register; {n_inst} installed as read now. "
                      "Runtime tags are read at run time (the Owner's setting, else the register's); not read is "
                      "never not installed")}


# ── P12.8: the evidence a promotion of a slot needs ────────────────────────────────────────────────────────────────
def incumbent_slot(lifecycle: Optional[Dict[str, Any]] = None) -> str:
    """The incumbent the candidate is compared with: the slot whose tag is the promoted default, else the floor."""
    st = lifecycle if isinstance(lifecycle, dict) else _mr.lifecycle_state()
    promoted = st.get("default_local")
    if promoted:
        for r in slots():
            if _forms(slot_tag(r["slot"])["tag"]) & _forms(promoted):
                return r["slot"]
    return FLOOR


def _cases(run: Dict[str, Any]) -> Dict[str, str]:
    env = ((run.get("arms") or {}).get("environments") or {})
    return {str(c.get("environment")): str(c.get("outcome")) for c in env.get("cases") or [] if isinstance(c, dict)}


def promotion_evidence(slot: str, candidate_run: Any, incumbent_run: Any, *,
                       runs: Optional[List[Dict[str, Any]]] = None, set_version_now: Optional[Dict[str, Any]] = None,
                       lifecycle: Optional[Dict[str, Any]] = None,
                       set_ids_now: Optional[List[str]] = None) -> Dict[str, Any]:
    """P12.8 clauses 1 and 2 - refuse, naming why, or return {candidate_run, incumbent_run, incumbent, set_version}.

    Review 1 (G20): the two runs are two runs (one run is never both arms); each covers EVERY environment of the
    current set, case for case (a run of part of the set, or of another part than the other arm's, compares nothing);
    neither was stopped; the incumbent's run ran every case (pass or fail: a case it errored on, timed out on or did
    not run is no baseline, so a run that ran nothing could not admit any candidate); and a slot's run is of the tag
    the slot has now (tag_ref), so a run made while the slot named another model is stale."""
    from agentic_core.lab import fixtures, record
    if not SLOT.match(str(slot or "")):
        raise Refused("a promotion names the candidate's slot (lead_model_<n>)")
    _slot_row(slot)
    if runs is None:
        runs = record.all_runs()
    now = set_version_now if set_version_now is not None else fixtures.set_version()
    ids_now = sorted(str(i) for i in (set_ids_now if set_ids_now is not None
                                      else [e.get("id") for e in fixtures.environments()]))
    if not ids_now:
        raise Refused("the current environment set holds no environment, so no run of it is evidence")
    if candidate_run == incumbent_run:
        raise Refused("a promotion names two kept environment runs: one run is never both the candidate's and the "
                      "incumbent's")
    by_id = {r.get("run_id"): r for r in runs if isinstance(r, dict)}
    cand, inc = by_id.get(candidate_run), by_id.get(incumbent_run)
    if not isinstance(cand, dict) or not isinstance(inc, dict):
        raise Refused("a promotion names two kept environment runs, the candidate slot's and the incumbent's: "
                      f"{'the candidate' if not isinstance(cand, dict) else 'the incumbent'}'s run is not kept here")
    incumbent = incumbent_slot(lifecycle)
    for who, r, want in (("the candidate", cand, slot), ("the incumbent", inc, incumbent)):
        if r.get("kind") != "environments":
            raise Refused(f"{who}'s run {r.get('run_id')} is not an environment-set run")
        if r.get("model_slot") != want:
            raise Refused(f"{who}'s run {r.get('run_id')} is of {r.get('model_slot')}, not {want}")
        if r.get("set_version") != now:
            raise Refused(f"{who}'s run {r.get('run_id')} is not on the current set version ({now.get('version')}, "
                          f"{str(now.get('digest'))[:12]}): runs on another version do not count")
        if r.get("set_calibrated") is not True:
            raise Refused(f"{who}'s run {r.get('run_id')} was made on a set that was not calibrated (P12.6 clause 4)")
        if r.get("data") != "synthetic" or r.get("data_root_unchanged") is not True:
            raise Refused(f"{who}'s run {r.get('run_id')} is not a synthetic run that left the data root unchanged")
        if r.get("stopped"):
            raise Refused(f"{who}'s run {r.get('run_id')} was stopped part-way: a stopped run is not evidence")
        got = sorted(_cases(r))
        if got != ids_now:
            missing, extra = sorted(set(ids_now) - set(got)), sorted(set(got) - set(ids_now))
            raise Refused(f"{who}'s run {r.get('run_id')} does not cover the current set case for case"
                          + (f" (it does not hold {', '.join(missing)})" if missing else "")
                          + (f" (it holds {', '.join(extra)}, which the set does not)" if extra else "")
                          + ": both runs are of every environment of the set")
        if want != FLOOR:
            tag_now = tag_ref(slot_tag(want)["tag"])
            if not tag_now or r.get("model_tag_sha256") != tag_now:
                raise Refused(f"{who}'s run {r.get('run_id')} is not of the runtime tag {want} has now: a run made "
                              "while the slot named another model (or that keeps no tag reference) is stale")
    cc, ic = _cases(cand), _cases(inc)
    unrun = sorted(k for k, v in ic.items() if v not in ("pass", "fail"))
    if unrun:
        raise Refused(f"the incumbent's run {inc.get('run_id')} did not run {', '.join(unrun)} (error, timeout, "
                      "stopped or not run): a case the incumbent did not run is no baseline, so the run is not evidence")
    fails = sorted(k for k, v in ic.items() if v == "pass" and cc.get(k) != "pass")
    if fails:
        raise Refused("a hard constraint the incumbent meets fails: the candidate does not pass "
                      + ", ".join(fails) + f", which the incumbent ({incumbent}) passes")
    cp, ip = sum(v == "pass" for v in cc.values()), sum(v == "pass" for v in ic.values())
    if cp < ip:
        raise Refused(f"the candidate is dominated by the incumbent: it passes {cp} case(s), the incumbent {ip}")
    return {"candidate_run": {"run_id": cand["run_id"], "digest": _jdigest(cand), "passing": cp,
                              "of": len(cc)},
            "incumbent_run": {"run_id": inc["run_id"], "digest": _jdigest(inc), "passing": ip,
                              "of": len(ic)},
            "incumbent": incumbent, "set_version": now,
            "basis": (f"both runs on set version {now.get('version')} ({str(now.get('digest'))[:12]}), the set "
                      f"calibrated for both; the candidate passes every case the incumbent passes ({cp} of {len(cc)} "
                      f"against {ip} of {len(ic)}). Evidence only: a person promotes")}
