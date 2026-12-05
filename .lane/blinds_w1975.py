"""W1975's blinds: each reverts one fix in the working tree, runs its guard, expects it red, and restores the file.

Run from the repository root: python .lane/blinds_w1975.py [name ...]. Each run uses an isolated data dir."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#  (name, file, the fixed text, the reverted text, the guard's -k)
BLINDS = [
    ("seed: the offer step skipped", "scripts/tester_sandbox.py",
     '    if own:\n        status, got = _json(transport, "POST", f"{base}/api/v1/genesis/establish", {\n'
     '            "problem": f"A made-up enterprise that commissions',
     '    if False:\n        status, got = _json(transport, "POST", f"{base}/api/v1/genesis/establish", {\n'
     '            "problem": f"A made-up enterprise that commissions',
     "test_w1975_the_tester_seed"),
    ("gate: the P10.22 exception made unconditional", "agentic_core/plan_followups.py",
     'if it["slot"] == AUDIT_GATE_OWNER_ITEM and owner_word(register) is not None:',
     'if it["slot"] == AUDIT_GATE_OWNER_ITEM:',
     "test_w1975_the_tester_passes"),
    ("gate: P5.22 moved back before P6.1", "agentic_core/plan_followups.py",
     'ORDERED_AFTER = {"P5.22": "P12"}', 'ORDERED_AFTER = {}',
     "test_w1975_the_tester_passes"),
    ("reserved: the screen removed at this care plan (care.py)", "agentic_core/api/care.py",
     '_sp1975.refuse_at_door("this care plan"', '(lambda *a: None)("this care plan"', "test_w1975_a_reserved_instrument"),
    ("reserved: the screen removed at this CV (employment.py)", "agentic_core/api/employment.py",
     '_sp1975.refuse_at_door("this CV"', '(lambda *a: None)("this CV"', "test_w1975_a_reserved_instrument"),
    ("reserved: the screen removed at this hadith study (religion.py)", "agentic_core/api/religion.py",
     '_sp1975.refuse_at_door("this hadith study"', '(lambda *a: None)("this hadith study"', "test_w1975_a_reserved_instrument"),
    ("reserved: the screen removed at this quality manual (management_systems.py)", "agentic_core/api/management_systems.py",
     '_sp1975.refuse_at_door("this quality manual"', '(lambda *a: None)("this quality manual"', "test_w1975_a_reserved_instrument"),
    ("reserved: the screen removed at this simulation (digital_twin.py)", "agentic_core/api/digital_twin.py",
     '_sp1975.refuse_at_door("this simulation"', '(lambda *a: None)("this simulation"', "test_w1975_a_reserved_instrument"),
    ("reserved: the screen removed at these proposals (evolution.py)", "agentic_core/api/v191/evolution.py",
     '_sp1975.refuse_at_door("these proposals"', '(lambda *a: None)("these proposals"', "test_w1975_a_reserved_instrument"),
    ("reserved: the screen removed at this review (change_control.py)", "agentic_core/api/change_control.py",
     '_sp1975.refuse_at_door("this review"', '(lambda *a: None)("this review"', "test_w1975_a_reserved_instrument"),
    ("agreements: a stale or unnamed premises hash approved", "agentic_core/api/agreements.py",
     'if (req.premises_hash or None) != p_now:', 'if False:',
     "test_w1975_an_approval_names"),
    ("agreements: a changed arrangement leaves the approval standing", "agentic_core/api/agreements.py",
     '        _end_approval_for_arrangement(a, who, at, eid, h, first=False)   # W1975 (F05)', '        pass',
     "test_w1975_an_approval_names"),
    ("payments: the fixed outside address put back", "agentic_core/api/v310/payments.py",
     "**return_addresses(request),",
     'success_url="https://example.com/checkout/success", cancel_url="https://example.com/checkout/cancel",',
     "test_w1975_the_checkout"),
    ("evolution: a read saves the mirrored outcome again", "agentic_core/api/v191/evolution.py",
     'p["resolved_at"] = c.get("reviewed_at")\r\n', 'p["resolved_at"] = c.get("reviewed_at"); _save(proposals)\r\n',
     "test_w1975_a_read_of"),
    ("topology: the reported repair put back", "agentic_core/topology/defense.py",
     "    #  Its only caller was under _archive/. Nothing here repairs a graph; compute_persistent_homology measures one.\n",
     "    async def simplicial_repair(self, anomaly_report):\n"
     "        return {\"success\": True, \"simplices_added\": 2, \"status\": \"HEALED\"}\n",
     "test_w1975_topology"),
    ("census: the reach outward not counted for an after-fetch declaration", "scripts/read_census.py",
     "            if measured.reached and any(", "            if False and any(",
     "test_w1975_the_quran_list"),
]


def run(blind):
    name, rel, fixed, reverted, k = blind
    p = ROOT / rel
    raw = p.read_bytes()
    text = raw.decode("utf-8")
    assert text.count(fixed) == 1, (name, "the fixed text is not found exactly once")
    p.write_bytes(text.replace(fixed, reverted).encode("utf-8"))
    try:
        d = tempfile.mkdtemp()
        env = dict(os.environ, DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=f"{d}/ueg.json",
                   PROJECTS_DIR=f"{d}/projects", AI_DISABLE_LOCAL="1")
        r = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q",
                            "-p", "no:warnings", "-x", "-k", k], cwd=ROOT, env=env, capture_output=True, text=True,
                           timeout=1800)
        red = r.returncode == 1
        print(("RED (good)" if red else "GREEN (blind failed)"), "-", name, "-", (r.stdout.strip().splitlines() or [""])[-1])
        return red
    finally:
        p.write_bytes(raw)


if __name__ == "__main__":
    want = sys.argv[1:]
    results = [run(b) for b in BLINDS if not want or any(w in b[0] for w in want)]
    sys.exit(0 if all(results) else 1)
