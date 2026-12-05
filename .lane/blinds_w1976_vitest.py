"""W1976 (F06) vitest blinds: a render's claim string changed in the test goes red (run with the lane's vblinds runner:
APP_DIR=apps/workstation-superapp, one file per vitest run, --no-cache)."""
BLINDS = [
    ("the protected entities' refusal sentence", "src/pages/Settings.test.tsx",
     "toBe(`Failed (HTTP ${captured.protected_refused.status}): ${captured.protected_refused.body.detail}`));",
     "toBe(`Failed (HTTP ${captured.protected_refused.status}): w1976 ${captured.protected_refused.body.detail}`));"),
    ("the composite's unmeasured share", "src/pages/DashboardNew.test.tsx",
     "% is not measured`));", "% is measured`));"),
    ("the fund's capital basis", "src/pages/enterprise/CapitalDashboard.test.tsx",
     "await waitFor(() => expect(screen.getByTestId('fund-capital-basis').textContent).toBe(f.capital_basis));",
     "await waitFor(() => expect(screen.getByTestId('fund-capital-basis').textContent).toBe(f.capital_basis + ' w1976'));"),
    ("the Science draft line", "src/pages/domains/ScienceHub.test.tsx",
     "`${got.what_this_is} Sources retrieved: 0.`));", "`${got.what_this_is} Sources retrieved: 1.`));"),
    ("the plan's no-projection sentence", "src/pages/TransformationDashboard.held.test.tsx",
     "toMatch(/^No projection: the backlog is not shrinking/));", "toMatch(/^No projection: the backlog is shrinking/));"),
    #  part 2
    ("part 2: the router's tie-break order", "src/pages/developers/NativeAI.test.tsx",
     "`Tie-break, in the ruled order ${r.tie_break.order.join(' → ')}: ${r.tie_break.basis}.`);",
     "`Tie-break, in the ruled order ${r.tie_break.order.join(', ')}: ${r.tie_break.basis}.`);"),
    ("part 2: a cycle that did not record its predecessor", "src/pages/evolution/SovereignEvolution.test.tsx",
     "'This cycle did not record what the previous one did: it ran before a cycle read its predecessor.'));",
     "'This cycle recorded what the previous one did.'));"),
    ("part 2: no school listed", "src/pages/domains/ReligionHub.test.tsx",
     "      'No school of jurisprudence is listed.'));", "      'No schools are listed yet.'));"),
]
TESTS = {name: [path] for name, path, _o, _n in BLINDS}
