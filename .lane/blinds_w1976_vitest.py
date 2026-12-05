"""W1976 part 4: vitest blinds (driven one file per vitest run, --no-cache, restore checked, as w1686_vblinds_run.py).
Each changes the claim string a part-4 render asserts, so the render must go red."""
BLINDS = [
    ("boundary-subject sentence", "src/components/RegulatedBoundary.test.tsx",
     "`${b.subject}: regulated advice, not answered here`", "`${b.subject}: regulated advice, answered here`"),
    ("reviewer rates", "src/components/ReviewOptions.test.tsx",
     "toBe(`${r.rates.basis}.`)", "toBe(`${r.rates.basis}`)"),
    ("nothing to play", "src/pages/synthesis/PresentationPlayer.test.tsx",
     "      'This deck has no slide, so there is nothing to play.'));", "      'This deck has no slides.'));"),
    ("model provenance", "src/pages/synthesis/BusinessModelDashboard.test.tsx",
     "await waitFor(() => expect(screen.getByTestId('model-provenance').textContent).toBe(`in-house · ${answer.served_by}`));",
     "await waitFor(() => expect(screen.getByTestId('model-provenance').textContent).toBe(`external · ${answer.served_by}`));"),
    ("coach chip", "src/pages/domains/QEPReligionHub.disclosures.test.tsx",
     "await waitFor(() => expect(within(coach).getByTestId('qep-feature-chip').textContent).toBe('not offered'));",
     "await waitFor(() => expect(within(coach).getByTestId('qep-feature-chip').textContent).toBe('planned'));"),
    ("needs-input line", "src/components/DomainTool.test.tsx",
     "toContain('button works once that box has something in it');", "toContain('button works now');"),
    ("insights-how sentence", "src/pages/coe/KnowledgeHub.centres.test.tsx",
     "'The insights below are worked out from your projects each time this page opens, so there is nothing to generate here.');",
     "'The insights below are generated on request.');"),
]
TESTS = {name: [path] for name, path, _o, _n in BLINDS}
