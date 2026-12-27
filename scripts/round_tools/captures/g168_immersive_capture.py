"""G168 (FU-2171) - capture the answers the immersive views and the loop control are drawn from: to a learner while the
hold is closed, and to a made-up review account while it is open to that account alone. A TEST, copied into a copy's
integration_tests/ and run there by -k test_g168_capture_immersive with CAPTURE_OUT naming a folder; skipped without it.
The hold is read as open by monkeypatch, in the test's own process; no hold is released, no address is opened, no letter
is typed (each glyph is a code point the page builds) and no approval is recorded."""
import json
import os
import pathlib

import pytest

try:
    from test_mvp_spine import client  # noqa: F401
except ImportError:                       # appended to the spine itself: it is already here
    pass

REL = "apps/workstation-superapp/src/seen/Immersive.g168.fixture.json"


def test_g168_capture_immersive(client, monkeypatch, tmp_path):
    if not os.environ.get("CAPTURE_OUT"):
        pytest.skip("a capture: run only with CAPTURE_OUT naming a folder")
    from agentic_core import holds
    from agentic_core.api import scholar_review
    from agentic_core.auth import core as signed_in
    from agentic_core.religious_domain import api as q
    reviewer = "w-g168-made-up-reviewer"
    monkeypatch.setattr(q, "_auth_on", lambda: True)
    monkeypatch.setattr(scholar_review, "_review_path", lambda: tmp_path / "scholar_review.json")
    monkeypatch.setattr(scholar_review, "_roster_path", lambda: tmp_path / "scholar_roster.json")
    who = {"username": "w-g168-made-up-learner", "user_id": "id-w-g168-learner", "role": "user"}
    getattr(client, "app").dependency_overrides[signed_in.get_current_user] = lambda: dict(who)
    paths = {"immersive": "/api/v1/qep/immersive", "articulation": "/api/v1/qep/immersive/articulation",
             "extras": "/api/v1/qep/memorisation/extras"}
    kept = lambda r: {"status": r.status_code, "body": r.json()}  # noqa: E731
    monkeypatch.setattr(holds, "is_open", lambda hold, u: isinstance(u, dict) and u.get("username") == reviewer)
    try:
        out = {"held": {k: kept(client.get(p)) for k, p in paths.items()}}
        who["username"] = reviewer
        out["open"] = {k: kept(client.get(p)) for k, p in paths.items()}
    finally:
        getattr(client, "app").dependency_overrides.pop(signed_in.get_current_user, None)
    #  two letters are enough for the page's rendered test; the list's own length is said beside them
    letters = out["open"]["articulation"]["body"]["letters"]
    out["letters_listed"] = len(letters)
    #  a draft no scholar has approved is not copied into a tracked file: the withheld letter is what is captured
    out["open"]["articulation"]["body"]["letters"] = [{k: v for k, v in x.items() if k != "draft"} for x in letters[:2]]
    p = pathlib.Path(os.environ["CAPTURE_OUT"]) / REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")
