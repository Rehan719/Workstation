"""W1911's blinds: each reverts one fix (or plants the defect the brief names) and shows the guard goes red.
Run from the repo root: python .lane/blinds_w1911.py [name ...]. Each blind is applied, the guards run
(-k test_w1911_ on an isolated data dir), and the file is restored byte for byte whatever happens."""
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SS = "agentic_core/religious_domain/sourced_search.py"
BLINDS = {
    #  L1: a result paraphrased (the source's words put in another order)
    "paraphrase": (SS, "            hit.update(text_arabic=shown, basmala_basis=basis)",
                   "            hit.update(text_arabic=\" \".join(reversed(shown.split())), basmala_basis=basis)"),
    #  L2: a ruling question answered with passages
    "ruling_answered": (SS, "    if is_ruling(q):\n        routed = ask_a_scholar()\n        out.update(ruling=routed, said=routed[\"said\"])\n        return out\n    edition",
                        "    edition"),
    #  L3: a model call for a summary of the results
    "model_summary": (SS, "    out.update(passages=hits, matched=matched,",
                      "    from agentic_core.ai import gateway as _gw\n"
                      "    await _gw.gateway.query_meta(\"Summarise these passages\", agent=\"sourced_search\")\n"
                      "    out.update(passages=hits, matched=matched,"),
    #  L5: a tone from the question's words
    "tone_from_words": (SS, "    out: Dict[str, Any] = {\"appearance\": dict(APPEARANCE), \"ruling\": None, \"links\": links(user),",
                        "    out: Dict[str, Any] = {\"appearance\": dict(APPEARANCE, expression=(\"concerned\" if \"sad\" in "
                        "doc[\"question\"] else \"calm\")), \"ruling\": None, \"links\": links(user),"),
}


def run(name):
    rel, old, new = BLINDS[name]
    p = ROOT / rel
    raw = p.read_bytes()
    text = raw.decode("utf-8")
    assert text.count(old) == 1, (name, "the blind's anchor is not in the file once")
    try:
        p.write_bytes(text.replace(old, new).encode("utf-8"))
        d = tempfile.mkdtemp()
        env = dict(os.environ, DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=f"{d}/ueg.json",
                   PROJECTS_DIR=f"{d}/projects", AI_DISABLE_LOCAL="1")
        r = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p",
                            "no:warnings", "-x", "-k", "test_w1911_"], cwd=ROOT, env=env, capture_output=True,
                           text=True, timeout=1200)
        red = r.returncode != 0
        print(f"{name}: {'RED (as it should be)' if red else 'GREEN - the guard did not catch it'}")
        print("   ", (r.stdout.strip().splitlines() or [""])[-1])
        return red
    finally:
        p.write_bytes(raw)


if __name__ == "__main__":
    names = sys.argv[1:] or list(BLINDS)
    ok = all([run(n) for n in names])
    sys.exit(0 if ok else 1)
