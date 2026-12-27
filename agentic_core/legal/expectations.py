"""W874 (FU-1082, plan item P5.20, clause 7) - THE REGULATOR'S FIVE EXPECTATIONS, AS ROWS.

Research the Legal Services Board published on 10 June 2026 names five things people expect of an AI legal tool: a
minimum level of accuracy, no consequential action without informed consent, some human oversight, access to redress,
and protection of personal data. The Owner's ruling of 2026-10-13 (P5.20, clause 7) asked for this platform's own
self-assessment against them, as rows. Each row says whether the platform meets the expectation, partly meets it or
does not, how, and the code that makes the statement true, named as module:symbol and resolved when the rows are read:
a symbol that has been renamed or removed is reported, and its row cannot claim more than "not met".

The five come from the register of sources (lsb-ai-consumer-expectations-2026): the publisher's page and its two reports,
read whole on 2026-12-26 (G174, FU-2106). They are the second report's own conclusion and not something its survey
measured, and its page 4 lists protection of personal information where its pages 38 and 42 have user safety.
This is a self-assessment, not a regulator's finding, and the platform is not a regulated provider.
"""
from __future__ import annotations

import importlib
from typing import Any, Dict, List, Optional

SOURCE_ID = "lsb-ai-consumer-expectations-2026"
SOURCE_BASIS = ("the five expectations as the register of sources records them from the Legal Services Board's page "
                "(published 10 June 2026), and its two reports, all read whole on 26 December 2026. The five are "
                "the second report's conclusion, not something its survey measured, and the report itself names the "
                "fifth two ways: protection of personal information, and user safety")

EXPECTATIONS: tuple = (
    {"id": "accuracy", "expectation": "a minimum level of accuracy", "state": "partly",
     "how": ("Enacted law is shown word for word from its publisher, with a fidelity check that can fail, and text "
             "that does not match its own record is not shown. A composed answer's accuracy is not measured; with no "
             "model serving nothing is researched at all, and each answer says which it was."),
     "made_true_by": ["agentic_core.legal.statute:fidelity", "agentic_core.api.law:_FLOOR_LAW"]},
    {"id": "consent", "expectation": "no consequential action without informed consent", "state": "met",
     "how": ("Nothing is filed, sent or signed. A filing-shaped document is assembled as a draft and stays one until "
             "the Owner approves it, and the clerk that assembles it serves only on the Owner's own install: a "
             "production deployment serves it to no one."),
     "made_true_by": ["agentic_core.legal.specialist:approve", "agentic_core.api.law:matter_approve",
                      "agentic_core.api.law:matter_served_here"]},      # W1742
    {"id": "oversight", "expectation": "some human oversight", "state": "not met",
     "how": ("No qualified person reviews an answer before it is shown. Each answer says its tier of review, which is "
             "unreviewed until a record says otherwise, and a question about a person's own case is routed to people "
             "instead of being answered."),
     "made_true_by": ["agentic_core.api._review_tier:review_statement", "agentic_core.legal.own_case:own_case_route"]},
    {"id": "redress", "expectation": "access to redress", "state": "partly",
     "how": ("The help list says how to complain to the Owner of this platform, and that no ombudsman or regulator "
             "handles complaints about its answers, because it is not a regulated provider."),
     "made_true_by": ["agentic_core.api.law:help_from_a_person"]},
    {"id": "personal_data", "expectation": "protection of personal data", "state": "partly",
     "how": ("While the external switch is off, no question leaves this machine; a person's words reach the model "
             "marked as data, and the matter folder is never sent anywhere. What is asked is kept on this machine: "
             "a person's workspace history can be cleared by them, and (W1745, W1758) a signed-in person sees and "
             "deletes what the record of interactions and the memory layer keep of their questions, one at a time or "
             "all, on the Law page and on the Care, Education, Science, Employment and Religion pages; a Law question "
             "is not kept for recall at all. With sign-in off nothing typed into a form is kept with its words."),
     "made_true_by": ["agentic_core.api._ai_provenance:MATERIAL_SLOT", "agentic_core.legal.bundle:status",
                      #  W1745, W1758 (M18) - the routes and the helpers they rest on
                      "agentic_core.api.law:law_kept", "agentic_core.api.law:law_kept_forget_one",
                      "agentic_core.api.law:law_kept_forget_all", "agentic_core.api.kept:kept_list",
                      "agentic_core.ai.logger:rows_for", "agentic_core.ai.logger:delete_rows",
                      "agentic_core.ai.memory:VectorMemory"]},
)


#  W1808 (P5.20 clause 7) - THE TESTS THAT DRIVE EACH ROW, by pytest id, resolved against the suite when the rows are
#  read. A test the suite does not hold reads NOT MET, and a "partly" row says what is not driven.
#  (At integration the lane's guards W1742 and W1808 are in the spine, so each is named there.)
DRIVEN_BY = {
    "accuracy": ["integration_tests/test_mvp_spine.py::test_w1170_p511_no_named_act_is_shown_in_a_law_answer_unless_it_resolves_against_a_held_source",
                 "integration_tests/test_mvp_spine.py::test_w1808_law_names_only_what_resolves_the_routed_answer_quotes_its_material_and_each_expectation_names_its_test"],
    "consent": ["integration_tests/test_mvp_spine.py::test_w610_p323_",
                "integration_tests/test_mvp_spine.py::test_w1742_the_matter_clerk_serves_on_the_owners_own_install_only_and_the_law_page_says_plainly_what_it_is"],
    "oversight": ["integration_tests/test_mvp_spine.py::test_w874_a_question_about_ones_own_case_is_routed_to_people_and_the_five_expectations_are_rows"],
    "redress": ["integration_tests/test_mvp_spine.py::test_w953_"],
    "personal_data": ["integration_tests/test_mvp_spine.py::test_w952_fu1189_nothing_a_person_types_into_a_domain_tool_is_stored_before_sign_in",
                      #  W1745, W1758 (M18) - a person's kept questions seen and deleted on the six pages
                      "integration_tests/test_mvp_spine.py::test_w1745_a_signed_in_person_sees_and_deletes_what_is_kept_of_their_law_questions",
                      "integration_tests/test_mvp_spine.py::test_w1758_a_signed_in_person_sees_and_deletes_what_is_kept_of_their_questions_on_every_domain_page"],
}
NOT_DRIVEN = {
    "accuracy": "a composed answer's accuracy is not measured by any test",
    "redress": "no test drives a complaint through to an answer from the Owner",
    "personal_data": ("the questions a person asks outside the six pages' tools (the assistant, the avatar and the other "
                      "free-text routes) have no route that clears them on request, only the erasure of the account, "
                      "so no test drives that"),
}


#  W1808 (after test_w1502) - THE IMAGE SHIPS NO TEST SUITE. Where this installation holds none, whether each row's
#  tests are in it is not checked here and is said so, and no row is read down to NOT MET for it: on the deployed
#  server every row had read NOT MET, a claim about tests that were never looked for
SUITE = "integration_tests"
SUITE_NOT_HELD = ("This installation does not hold the test suite, so whether the tests this row names are in it was "
                  "not checked here. Wherever the suite is run, the check reads it.")


def _suite_tests() -> Optional[set]:
    """Every test the suite holds, by file and name, read from integration_tests/ now; a test id given as a name's start
    (ending in "_") is held when a test of that file starts with it. None where this installation does not hold the
    suite's folder (the image ships none)."""
    import pathlib
    import re as _re
    folder = pathlib.Path(__file__).resolve().parents[2] / SUITE
    if not folder.is_dir():
        return None
    out = set()
    for f in folder.glob("test_*.py"):
        try:
            names = _re.findall(r"^def (test_\w+)\(", f.read_text(encoding="utf-8"), _re.M)
        except OSError:
            continue
        out.update(f"integration_tests/{f.name}::{n}" for n in names)
    return out


def _held(test_id: str, suite: set) -> bool:
    return test_id in suite or (test_id.endswith("_") and any(t.startswith(test_id) for t in suite))


def _resolves(ref: str) -> bool:
    mod, _, sym = ref.partition(":")
    try:
        return hasattr(importlib.import_module(mod), sym)
    except Exception:                      # noqa: BLE001 - a module that cannot be imported resolves nothing
        return False


def assessment() -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    suite = _suite_tests()
    for e in EXPECTATIONS:
        missing = [r for r in e["made_true_by"] if not _resolves(r)]
        driven = DRIVEN_BY.get(e["id"]) or []
        untested = [t for t in driven if not _held(t, suite)] if suite is not None else []
        row = {**e, "made_true_by_missing": missing, "driven_by": driven,
               "driven_by_missing": untested if suite is not None else None, "driven_by_checked": suite is not None}
        if missing:
            row["state"] = "not met"
            row["how"] = (f"{e['how']} NOT SHOWN TO HOLD: {', '.join(missing)} no longer resolves, so this row "
                          f"claims nothing more than not met.")
        #  W1808 (P5.20 clause 7) - a row no test drives, or whose test the suite does not hold, reads NOT MET
        if not driven or untested:
            row["state"] = "not met"
            row["how"] = (f"{row['how']} NOT MET: "
                          + (f"{', '.join(untested)} is not a test the suite holds" if untested else
                             "no test drives this row") + ", so it claims nothing more than not met.")
        elif row["state"] == "partly" and NOT_DRIVEN.get(e["id"]):
            row["not_driven"] = NOT_DRIVEN[e["id"]]
            row["how"] = f"{row['how']} What no test drives: {NOT_DRIVEN[e['id']]}."
        if suite is None and driven:
            row["how"] = f"{row['how']} {SUITE_NOT_HELD}"
        rows.append(row)
    return {"rows": rows, "source": SOURCE_ID, "source_basis": SOURCE_BASIS,
            "basis": ("a self-assessment by this platform against the five expectations, each row naming the code "
                      "that makes it true; not a regulator's finding"),
            "composed": False}
