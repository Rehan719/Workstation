"""W1976 (F06) blinds: each reverts one fix and the guard goes red.
    python scripts/round_tools/blinds.py .lane/blinds_w1976.py -k test_w1976"""
import json as _json
import pathlib as _p
import re as _re

_ROOT = _p.Path(__file__).resolve().parents[1]
_census = (_ROOT / "docs/PAGE_GUARD_CENSUS.json").read_text(encoding="utf-8")
_n = _json.loads(_census)["totals"]["scan_only_no_open_clause"]
_fu = (_ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8")
_title = _re.search(r'"title": "(\d+ claims about what a person sees on a page are held only by a source scan[^"]*)"', _fu).group(1)

BLINDS = [
    #  L1: one RENDERS entry removed (its scan is listed again, and the census on file no longer is the tree's)
    ("one W1976 render removed", "scripts/page_guard_census.py",
     '    ("test_t2_the_capital_fund_page_prints_the_seed_split_and_the_health_basis",\n',
     '    ("test_t2_the_capital_fund_page_prints_the_seed_split_and_the_health_basis_gone",\n'),
    #  L1: an OVERRIDES reason emptied
    ("an override's reason emptied", "scripts/page_guard_census.py",
     '"source", "W1976: it names App.tsx only as a file the image must hold (a path in the build\'s list); its seen "\n'
     '                  "marker is a Python keyword argument (AmendmentRequest(title=...)), and nothing it asserts is drawn"),',
     '"source", "W1976"),'),
    #  L1: the census's total not re-written
    ("the census total not re-written", "docs/PAGE_GUARD_CENSUS.json",
     f'"scan_only_no_open_clause": {_n},', f'"scan_only_no_open_clause": {_n + 1},'),
    #  L2: the test a render names is not in its file by that title
    ("a render's test title changed in the file", "apps/workstation-superapp/src/pages/enterprise/CapitalDashboard.test.tsx",
     "it('shows the seed split and the health basis the API states, and no chip when the store was read whole'",
     "it('shows the seed split and the health basis the API states'"),
    #  L2: a render that reads the id before the page settles (its wait taken out)
    ("a render reads before the page settles", "apps/workstation-superapp/src/pages/enterprise/CapitalDashboard.test.tsx",
     "await waitFor(() => expect(screen.getByTestId('fund-capital-basis')",
     "expect(screen.getByTestId('fund-capital-basis')"),
    #  L3: the row's count not followed
    ("the row's count not the census's", "docs/FOLLOWUPS.json",
     f'"title": "{_title}"', '"title": "' + _re.sub(r"^\d+", "325", _title) + '"'),
    #  L4: a fixture a render reads dropped from the captures INDEX
    ("a fixture dropped from the INDEX", "scripts/round_tools/captures/INDEX.json",
     '"apps/workstation-superapp/src/pages/enterprise/CapitalDashboard.fixture.json": {',
     '"apps/workstation-superapp/src/pages/enterprise/CapitalDashboard.fixture.jsonx": {'),
    #  part 2: the new capture dropped from the INDEX (L4), and a part 2 render removed (L1)
    ("part 2: the router capture dropped from the INDEX", "scripts/round_tools/captures/INDEX.json",
     '"apps/workstation-superapp/src/pages/developers/NativeAI.route.fixture.json": {',
     '"apps/workstation-superapp/src/pages/developers/NativeAI.route.fixturex.json": {'),
    ("part 2: the router render removed", "scripts/page_guard_census.py",
     '    ("test_w850_the_ruled_routing_tie_break_order_is_encoded_and_each_term_decides_a_case",\n',
     '    ("test_w850_the_ruled_routing_tie_break_order_is_encoded_and_each_term_decides_a_case_gone",\n'),
]
