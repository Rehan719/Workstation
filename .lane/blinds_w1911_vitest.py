"""W1911's frontend blinds: each plants the defect the brief names in the page's code, then runs the round's vitest files
(--no-cache --no-file-parallelism) and the page guard (-k test_w1911_the_page), and restores the file byte for byte.
Run from the repo root: python .lane/blinds_w1911_vitest.py [name ...]."""
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"
SPEECH = "apps/workstation-superapp/src/lib/onDeviceSpeech.ts"
COMP = "apps/workstation-superapp/src/components/QuranCompanion.tsx"
BLINDS = {
    #  L4: the browser's engine treated as on-device
    "browser_on_device": (SPEECH, "  if (hosted && hosted.kind !== 'browser' && hosted.onDevice === true) {",
                          "  if (hosted && hosted.onDevice === true) {"),
    #  L4: listening while the recorder records (the recording check dropped, and the control not disabled for it)
    "listen_while_recording": (SPEECH, "  if (listeningNow()) return { ok: false, said: NOT_NOW_RECORDING };\n", ""),
    "listen_while_recording_page": (COMP, "disabled={!engine.available || hearing || recording}",
                                    "disabled={!engine.available || hearing}"),
    #  L5: a tone from the query's words (the avatar's state follows what was typed)
    "tone_from_words_page": (COMP, "<AvatarFace size={CALM.size} state={CALM.state} amplitude={CALM.amplitude} />",
                             "<AvatarFace size={CALM.size} state={question ? 'thinking' : CALM.state} amplitude={CALM.amplitude} />"),
}
VITEST = ["src/lib/onDeviceSpeech.test.ts", "src/components/QuranCompanion.test.tsx"]


def red_vitest():
    reds = []
    for f in VITEST:
        r = subprocess.run(["npx", "vitest", "run", f, "--no-cache", "--no-file-parallelism", "--maxWorkers=1"],
                           cwd=APP, capture_output=True, text=True, timeout=600)
        reds.append(r.returncode != 0)
    return any(reds)


def red_guard():
    d = tempfile.mkdtemp()
    env = dict(os.environ, DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=f"{d}/ueg.json",
               PROJECTS_DIR=f"{d}/projects", AI_DISABLE_LOCAL="1")
    r = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p", "no:warnings",
                        "-k", "test_w1911_the_page"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    return r.returncode != 0


def run(name):
    rel, old, new = BLINDS[name]
    p = ROOT / rel
    raw = p.read_bytes()
    text = raw.decode("utf-8")
    assert text.count(old) == 1, (name, "the blind's anchor is not in the file once")
    try:
        p.write_bytes(text.replace(old, new).encode("utf-8"))
        v, g = red_vitest(), red_guard()
        print(f"{name}: vitest {'RED' if v else 'green'}, guard {'RED' if g else 'green'}")
        return v or g
    finally:
        p.write_bytes(raw)


if __name__ == "__main__":
    names = sys.argv[1:] or list(BLINDS)
    ok = all([run(n) for n in names])
    sys.exit(0 if ok else 1)
