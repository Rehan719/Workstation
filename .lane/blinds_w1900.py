"""W1900 blinds: each reverts one fix and shows its guard goes red. Run from the repository root:

    python .lane/blinds_w1900.py            # every blind
    python .lane/blinds_w1900.py 3 7        # only blinds 3 and 7
    python .lane/blinds_w1900.py --dry      # only check each blind's text is in the tree once

Each blind replaces one exact text in one file (asserted to occur once), runs the named guard in a fresh data dir, and
restores the file byte for byte (also on Ctrl-C). A blind PASSES when the guard FAILS with the change in place.
"""
from __future__ import annotations

import os
import pathlib
import signal
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
MAIN = "test_w1900_a_second_factor_guards_sign_in"
TESTERS = "test_w1900_a_testers_records_are_said_ai_simulated"
SIGN_OUT = "test_w1900_settings_offers_sign_out_everywhere"
CORE = "agentic_core/auth/core.py"
SF = "agentic_core/auth/second_factor.py"
QA = "agentic_core/api/qep_admin.py"

BLINDS = [
    ("L1 issue the pair before the code", MAIN, [
        (CORE, "        if _enrolled1900:\n            return _sf1900.needed_answer(held)\n",
         "        if False:\n            return _sf1900.needed_answer(held)\n")]),
    ("L1 accept a code twice in its step", MAIN, [
        (SF, "and step > last_step and found is None", "and step >= last_step and found is None")]),
    ("L2 accept a recovery code twice", MAIN, [
        (SF, "want) and not r.get(\"used_at\"):", "want):")]),
    ("L2 return the codes from a later GET", MAIN, [
        (SF, '"recovery": [{"sha256": _recovery_hash(c), "used_at": None} for c in codes]}',
         '"recovery": [{"sha256": _recovery_hash(c), "used_at": None} for c in codes], "plain": codes}'),
        (SF, '"enrolled_at": (e or {}).get("enrolled_at") if on else None, "recovery_codes_left": left,',
         '"enrolled_at": (e or {}).get("enrolled_at") if on else None, "recovery_codes_left": left, '
         '"codes": (e or {}).get("plain"),')]),
    ("L3 let an unenrolled admin reach /api/v1/auth/users", MAIN, [
        (CORE, "    if not held:\n        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_sf1900.ENROL_FIRST",
         "    if False:\n        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_sf1900.ENROL_FIRST")]),
    ("L3 create an API key without a verified factor", MAIN, [
        (CORE, "    if _guarded1900 and getattr(", "    if False and getattr(")]),
    ("L4 reset an admin's factor over HTTP", MAIN, [
        (QA, "        if acct.get(\"role\") == \"admin\":\n            raise HTTPException(status_code=409, detail=(\n"
             "                \"Nobody resets",
         "        if False:\n            raise HTTPException(status_code=409, detail=(\n                \"Nobody resets")]),
    ("L6 a suspension that deletes the account's workspace file", MAIN, [
        (QA, "        acct.update({core.SUSPENDED: True, \"suspended_by\": by, \"suspended_at\": stamp})\n",
         "        acct.update({core.SUSPENDED: True, \"suspended_by\": by, \"suspended_at\": stamp})\n"
         "        __import__('agentic_core.api.user_workspace', fromlist=['x'])._path_for(acct['username'])"
         ".unlink(missing_ok=True)\n")]),
    ("L8 a suspension with no entry in admin_actions.jsonl", MAIN, [
        (QA, "            line = record(by, username, act, before, after)",
         "            line = None if act == \"suspended\" else record(by, username, act, before, after)")]),
    ("L5 a reviewer's suspend succeeding", MAIN, [
        (CORE, "        (\"POST\", \"/api/v1/qep/admin/accounts/{username}/suspend\"),\n", ""),
        (QA, "async def console_suspend(username: str, admin: dict = Depends(require_admin))",
         "async def console_suspend(username: str, admin: dict = Depends(get_current_user))"),
        (QA, "            or admin.get(\"role\") != \"admin\":", "            or admin.get(\"role\") == \"user\":")]),
    ("L5 a reviewer reads the console's accounts", MAIN, [
        (QA, "    if core.is_reviewer(user):\n        raise HTTPException(status_code=403, detail=REVIEWER_READS_NOT)\n"
             "    if not isinstance(user, dict) or user.get(\"role\") != \"admin\":",
         "    if not isinstance(user, dict) or user.get(\"role\") == \"user\":")]),
    ("L7 a settings key named AUTH_ENABLED accepted", MAIN, [
        (QA, "SETTINGS = {\n", "SETTINGS = {\n    \"AUTH_ENABLED\": {\"kind\": \"text\", \"max\": 10, \"says\": \"a switch\"},\n")]),
    ("L1 the secret in the enrolment confirmation's body", MAIN, [
        (SF, "    return {\"recovery_codes\": codes}\n",
         "    return {\"recovery_codes\": codes, \"echo\": base64.b32encode(_open(e[\"secret\"])).decode().rstrip(\"=\")}\n"),
        (SF, "        return {\"enrolled\": True, \"recovery_codes\": out[\"recovery_codes\"],",
         "        return {\"enrolled\": True, \"secret\": out[\"echo\"], \"recovery_codes\": out[\"recovery_codes\"],")]),
    ("rider (testers): no list says a tester's record is one", TESTERS, [
        (CORE, "        if not tester:\n            out.append(None)", "        if True:\n            out.append(None)")]),
    ("rider (testers): a tester whose account is gone is taken for a person", TESTERS, [
        (CORE, "        if not accts:                              # its account is not held now",
         "        if False:                                  # its account is not held now")]),
    ("rider (sign-out): Settings does not mount the security panel", SIGN_OUT, [
        ("apps/workstation-superapp/src/pages/Settings.tsx", "      <SecurityPanel />\n", "")]),
    ("rider (sign-out): the panel signs out without asking", SIGN_OUT, [
        ("apps/workstation-superapp/src/components/SecurityPanel.tsx", "onClick={() => setAsking(true)}",
         "onClick={signOutEverywhere}")]),
]


def run_guard(k: str) -> tuple[int, str]:
    d = tempfile.mkdtemp(prefix="w1900blind")
    env = {**os.environ, "DATA_DIR": d, "WORKSTATION_DATA_DIR": d, "WORKSTATION_UEG_PATH": f"{d}/ueg.json",
           "PROJECTS_DIR": f"{d}/projects", "AI_DISABLE_LOCAL": "1"}
    p = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p", "no:warnings",
                        "-x", "-k", k], cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    return p.returncode, (p.stdout + p.stderr)


def dry() -> int:
    """Each blind's texts occur exactly once in the tree as it is (nothing is written)."""
    bad = 0
    for i, (what, _g, edits) in enumerate(BLINDS, 1):
        for rel, old, _new in edits:
            text = (ROOT / rel).read_bytes().decode("utf-8")
            n = text.count(old.replace("\n", "\r\n") if "\r\n" in text else old)
            if n != 1:
                bad += 1
                print(f"{i:2d} {what}: {rel} holds the text {n} times")
    print("every blind's text is in the tree once" if not bad else f"{bad} text(s) not found once")
    return 1 if bad else 0


def main(argv) -> int:
    if argv == ["--dry"]:
        return dry()
    pick = {int(a) for a in argv} if argv else set(range(1, len(BLINDS) + 1))
    bad = 0
    for i, (what, guard, edits) in enumerate(BLINDS, 1):
        if i not in pick:
            continue
        saved = {}
        old_int = signal.getsignal(signal.SIGINT)
        try:
            for rel, old, new in edits:
                p = ROOT / rel
                raw = saved.setdefault(rel, p.read_bytes())
                text = p.read_bytes().decode("utf-8")
                if "\r\n" in text:                     # a CRLF file stays CRLF: the blind's text is written with \n
                    old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
                assert text.count(old) == 1, (what, rel, old[:60], text.count(old))
                p.write_bytes(text.replace(old, new).encode("utf-8"))
            signal.signal(signal.SIGINT, signal.default_int_handler)
            rc, out = run_guard(guard)
        finally:
            for rel, raw in saved.items():
                (ROOT / rel).write_bytes(raw)
            signal.signal(signal.SIGINT, old_int)
        red = rc != 0 and (" failed" in out or "Error" in out)
        bad += 0 if red else 1
        print(f"{i:2d} {'RED  (blind holds)' if red else 'GREEN (BLIND FAILS)'}  {what}  [{guard}]", flush=True)
        why = next((ln.strip() for ln in out.splitlines() if ln.startswith("E  ")), "")
        print(f"      {why[:220]}", flush=True)
    print("every blind turned its guard red" if not bad else f"{bad} blind(s) left the guard green")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
