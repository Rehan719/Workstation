"""Capture OrganisationHierarchy.fixture.json (merged round G113, W3471; P18.7) from agentic_core/org/hierarchy.py's
own answers on a fresh, isolated data root: no person, no entity. Run as a pytest module so the data root is set only by
monkeypatch, in this process (usage, from inside the tree, with G113_CAPTURE_OUT naming where the file is written:
  python -m pytest scripts/round_tools/captures/g113_org_capture.py -q -p no:cacheprovider --import-mode=importlib).

OrganisationHierarchy.fixture.json (G113)
  about          what it is and where it was captured from
  tree           tree("platform"): Workstation's own organisation, Owner to the BTO, IVVA beside the Board
  role_platform  role("platform", None, "cascade_cfo"): Workstation's CFO, with its one act
  role_ivva      role("platform", None, "ivva_evidence_integrity"): an IVVA seat, read only
  coverage       coverage(): the first six rows and the IVVA row of the generated matrix, its total the whole matrix's"""
import dataclasses
import json
import os
import pathlib

ABOUT = ("G113: captured from agentic_core/org/hierarchy.py on a fresh store (no person, no entity); the coverage rows "
         "are the first six and the IVVA row of the generated matrix, its total the whole matrix")


def test_capture(monkeypatch, tmp_path):
    from agentic_core import config as _config
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setenv("DATA_DIR", str(d))
    monkeypatch.setenv("WORKSTATION_DATA_DIR", str(d))
    monkeypatch.setattr(_config, "settings", dataclasses.replace(_config.settings, data_dir=str(d)))
    from agentic_core.org import hierarchy as h
    cov = h.coverage()
    cov = dict(cov, functions=[f for f in cov["functions"] if f["n"] <= 6 or "ivva" in f["tiers"]])
    got = {"about": ABOUT, "tree": h.tree("platform"), "role_platform": h.role("platform", None, "cascade_cfo"),
           "role_ivva": h.role("platform", None, "ivva_evidence_integrity"), "coverage": cov}
    out = pathlib.Path(os.environ.get("G113_CAPTURE_OUT") or tmp_path / "out")
    out.mkdir(parents=True, exist_ok=True)
    (out / "OrganisationHierarchy.fixture.json").write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n",
                                                            encoding="utf-8")
