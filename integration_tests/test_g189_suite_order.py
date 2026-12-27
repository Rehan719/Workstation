"""G189 - a test's own patches are undone before the suite's, so nothing the suite sets for older guards outlives a test."""


def test_g189_a_test_that_sets_what_the_suite_sets_leaves_the_product_as_it_is(request, monkeypatch):
    """The three things conftest sets for older guards (the hazard screen's pin, the core gate, the second factor) are set
    before this test's monkeypatch is made, so they are undone after it. The other way round, the suite's value was put
    back when a test that set one ended, and every later test in that worker ran without the product's own."""
    from agentic_core.science import hazard
    order = request.fixturenames
    ran = [n for n in order if n in request.node.funcargs or n.startswith("_")]
    for theirs in ("_w1900_older_guards_sign_in_as_an_administrator_with_no_second_factor",
                   "_g123_older_guards_make_accounts_with_the_core_gate_off",
                   "_w2307_older_guards_run_with_a_test_only_hazard_pattern_file"):
        assert "monkeypatch" not in request._fixturemanager.getfixturedefs(theirs, request.node)[-1].argnames, theirs
        assert ran.index(theirs) < ran.index("monkeypatch"), (theirs, ran)
    #  and the teardown is driven, not only read: conftest's own check of the pin runs when this test ends
    monkeypatch.setattr(hazard, "pinned", lambda: {"sha256": "0" * 64, "version": "g189"})
