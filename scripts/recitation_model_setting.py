"""W1952 (the Owner's answer to OQ19, 4 Dec 2026: one open-licensed speech model, its licence read first, installed on
the development machine only) - THE OWNER'S COMMAND THAT WRITES RECITATION SCORING'S MODEL ENTRY ON THEIR MACHINE.

    python scripts/recitation_model_setting.py write --name TEXT --licence-page URL --permits TEXT
                                                     --weights PATH --format {safetensors,pytorch_pickle}
                                                     --manifest PATH
    python scripts/recitation_model_setting.py show

write records, in the data folder's register entry (model.REGISTER_FILE, never a tracked file), what the Owner has done
on this machine: the model's name and licence page as the Owner read them, what the licence permits, the weights
file's path and SHA-256, the manifest's (the model's files' SHA-256 list, "<sha256>  <name>" lines) path and SHA-256,
and the weights' format. The model's files must lie outside the repository (review 1: the manifest is required, and
model.load refuses an entry whose files, or a file the manifest lists, resolve inside the repository or are named by a
relative path). A PyTorch pickle is recorded with the rule
its runtime must keep: torch.load(weights_only=True), or a one-time conversion to safetensors; nothing here unpickles
or loads anything. Nothing is downloaded or installed by this command. show prints what the slot says now: NOT_NAMED,
DIGEST_MISMATCH, NO_RUNTIME or (G167) that the coverage gate holds the model. The runtime (acoustic_runtime.py) opens
safetensors only, on Linux only, and needs the model's config.json and vocab.json beside the weights and in the manifest.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentic_core.religious_domain.recitation_scoring import model  # noqa: E402

SAFE_LOADING = {"safetensors": "safetensors (no pickle)",
                "pytorch_pickle": "torch.load(weights_only=True) only, or a one-time conversion to safetensors; never "
                                  "an arbitrary unpickle"}


def write(a) -> int:
    paths = [pathlib.Path(a.weights).resolve(), pathlib.Path(a.manifest).resolve()]
    for p in paths:
        #  review 2: through any link (a symlinked parent included) and by the folders' identity (a filesystem that
        #  ignores letter case cannot hide the repository under another spelling)
        if model.inside_the_tree(p):
            print("NOT WRITTEN: the model's files stay outside the repository (choose their place elsewhere)")
            return 2
        #  review 2: a regular file (never a pipe or a device, which would hang the hashing)
        if model._hash_regular(p) is None:
            print(f"NOT WRITTEN: {p.as_posix()} is not a regular file on this machine of a model's size")
            return 2
    if not (a.permits.strip() and a.licence_page.strip() and a.name.strip()):
        print("NOT WRITTEN: the model's name, its licence page and what the licence permits are each needed")
        return 2
    entry = {"name": a.name, "licence_page": a.licence_page, "permits": a.permits, "licence_read_by": "owner",
             "licence_read_on": datetime.date.today().isoformat(), "weights": paths[0].as_posix(),
             "weights_sha256": model._sha256(paths[0]), "format": a.format, "safe_loading": SAFE_LOADING[a.format],
             "manifest": paths[1].as_posix(), "manifest_sha256": model._sha256(paths[1])}
    out = model._register_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_bytes((json.dumps(entry, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    os.replace(tmp, out)
    m, why = model.load()
    print(f"written {out.as_posix()} (weights SHA-256 {entry['weights_sha256']}); the slot now says: {why}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="the Owner's register entry for recitation scoring's speech model")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("--name", required=True)
    w.add_argument("--licence-page", required=True)
    w.add_argument("--permits", required=True)
    w.add_argument("--weights", required=True)
    w.add_argument("--manifest", required=True)
    w.add_argument("--format", required=True, choices=sorted(SAFE_LOADING))
    sub.add_parser("show")
    a = ap.parse_args(argv)
    if a.cmd == "write":
        return write(a)
    s = model.said()
    print(f"{'installed' if s['installed'] else 'not installed'}: {s['said']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
