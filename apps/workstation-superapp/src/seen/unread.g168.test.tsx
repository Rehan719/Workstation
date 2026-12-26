// G168 (FU-3445) - WHAT A PAGE SAYS WHEN A READ IS REFUSED. Each panel below is rendered while the server answers its
// read with a refusal captured from a route (seen/__tests__/answers.ts UNREAD), and the refusal is read in the server's own words
// where the page says it. A page that says nothing, or draws an empty list in its place, fails here.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { EntityChip } from '../components/EntityChip';
import { MyFeedback } from '../components/MyFeedback';
import { QepGovernance } from '../components/QepGovernance';
import SecurityPanel from '../components/SecurityPanel';
import { EntityProfilePanel } from '../components/enterprise/EntityProfilePanel';
import { InvoicesPanel } from '../components/enterprise/InvoicesPanel';
import { ObligationsPanel } from '../components/enterprise/ObligationsPanel';
import { PayRunsPanel } from '../components/enterprise/PayRunsPanel';
import { PostingReversal } from '../components/enterprise/PostingReversal';
import { ServiceIdentityPanel } from '../components/enterprise/ServiceIdentityPanel';
import { CommissionTrace } from '../components/governance/CommissionTrace';
import { OrganisationHierarchy } from '../components/org/OrganisationHierarchy';
import { CircleCoursework } from '../components/qep/CircleCoursework';
import { IdentityRecords } from '../components/qep/IdentityRecords';
import { MemorisationExtras } from '../components/qep/MemorisationExtras';
import { ModerationQueue, PlatformCounts } from '../components/qep/ModerationQueue';
import { PracticeTake } from '../components/qep/PracticeTake';
import { Reflection } from '../components/qep/Reflection';
import { Worship } from '../components/qep/Worship';
import { ScienceGmp } from '../components/science/ScienceGmp';
import { FeedbackInbox } from '../pages/FeedbackInbox';
import { MyWeek } from '../pages/MyWeek';
import { UsageView } from '../pages/Pricing';
import { SoleTrader } from '../pages/SoleTrader';
import { Centre } from '../pages/centre/Centre';
import { AgentCardRead } from '../pages/centre/CentreActs';
import { ChildMode } from '../pages/children/ChildMode';
import { EconomyForAccount } from '../pages/enterprise/EconomyForAccount';
import { ImmuneDayList } from '../pages/enterprise/ImmuneDayList';
import { OpsIncidents } from '../pages/ops/OpsIncidents';
import ledger from '../pages/SoleTrader.fixture.json';
import { OWNER, PERSON, UNREAD, WHY, ok, serve } from './__tests__/answers';

const V = 'vsb-0123456789';
const at = (node: React.ReactElement, path = '/') => render(<MemoryRouter initialEntries={[path]}>{node}</MemoryRouter>);
/** The element says the server's own reason, whole. */
const says = (e: HTMLElement, first = '') => {
  expect(e.textContent).toContain(WHY);
  if (first) expect(e.textContent).toContain(first);
};

describe('G168 a read the server refuses is said in the server\'s words, never as an empty answer', () => {
  beforeEach(() => { localStorage.setItem('ws_token', 'g168-made-up'); });
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

  it('G168 the entity panels: identity, profile, invoices, calendar, pay runs, postings, service identities', async () => {
    serve(OWNER, UNREAD);
    at(<><EntityChip vsbId={V} /><EntityProfilePanel vsbId={V} /><InvoicesPanel vsbId={V} /><ObligationsPanel vsbId={V} />
      <PayRunsPanel vsbId={V} /><PostingReversal vsbId={V} /><ServiceIdentityPanel vsbId={V} /></>);
    says(await screen.findByTestId('entity-chip-unread'), "The entity's identity could not be read.");
    says(await screen.findByTestId('entity-profile-unread'), "Could not read this entity's profile");
    says(await screen.findByTestId('invoices-unread'), "Could not read this entity's invoices");
    says(await screen.findByTestId('obligations-unread'), "Could not read this entity's calendar");
    says(await screen.findByTestId('pay-runs-unread'), "Could not read this entity's pay runs");
    says(await screen.findByTestId('postings-unread'), "Could not read this entity's postings");
    says(await screen.findByTestId('service-identity-unread'), "Could not read this entity's service identities");
  });

  it('G168 the account\'s own panels: feedback, the second factor, the usage view, my week, my entities', async () => {
    serve(PERSON, UNREAD);
    at(<><MyFeedback /><SecurityPanel /><UsageView vsbId={V} /><MyWeek /><EconomyForAccount /><OrganisationHierarchy /></>);
    says(await screen.findByTestId('my-feedback-failed'), 'Your feedback could not be read:');
    says(await screen.findByTestId('security-read-failed'), 'Whether a second factor guards this account could not be read:');
    says(await screen.findByTestId('pricing-usage-unread'));
    says(await screen.findByTestId('myweek-read-failed'));
    says(await screen.findByTestId('economy-own-unread'), 'so no economy is shown');
    says(await screen.findByTestId('org-entities-unread'), 'Your entities could not be read');
  });

  it('G168 the administrator\'s reads: the inbox, the incidents, the commissions, the immune day, moderation, counts, records', async () => {
    serve(OWNER, UNREAD);
    at(<><FeedbackInbox /><OpsIncidents /><CommissionTrace /><ImmuneDayList /><ModerationQueue /><PlatformCounts /><IdentityRecords /></>);
    says(await screen.findByTestId('inbox-failed'), 'The inbox could not be read:');
    await waitFor(() => says(screen.getByTestId('ops-incidents-none'), 'No incidents to show:'));
    says(await screen.findByTestId('commission-trace-unread'), 'not available');
    says(await screen.findByTestId('cca-immune-day-unread'));
    says(await screen.findByTestId('moderation-read-failed'), 'Moderation could not be read:');
    says(await screen.findByTestId('counts-read-failed'), 'The counts could not be read:');
    says(await screen.findByTestId('identity-read-failed'), 'Teachers and institutions could not be read:');
  });

  it('G168 the learner\'s panels: governance, tips, the worship tools, writing, the circle\'s board, a practice take', async () => {
    const table = { ...PERSON, 'GET /api/v1/qep/circle/coursework': ok({ as: 'learner', circle: 'c1', lesson_assignments: [],
      announcements: [], feedback: [], feedback_basis: 'made up', basis: 'made up' }) };
    serve(table, UNREAD);
    at(<><QepGovernance /><MemorisationExtras uid="g168" /><Worship signedIn /><Reflection signedIn />
      <CircleCoursework learners={[]} shares={[]} /><PracticeTake eventId="e1" label={{} as never} /></>);
    says(await screen.findByTestId('qep-governance-held'));
    says(await screen.findByTestId('method-tips-unread'), 'Method tips could not be read:');
    says(await screen.findByTestId('worship-duas-held'));
    says(await screen.findByTestId('worship-deeds-held'));
    says(await screen.findByTestId('worship-guidance-held'));
    says(await screen.findByTestId('reflection-writing-held'));
    says(await screen.findByTestId('qep-board-held'));
    await waitFor(() => expect(screen.getByTestId('qep-practice-held').textContent).toBe('Practice could not be opened just now.'));
  });

  it('G168 a child\'s page, the GMP panel, and the sole trader\'s summary while the ledger is read', async () => {
    serve({ ...OWNER, 'GET /api/v1/sole-trader/ledger': ledger.ledger_after }, UNREAD);
    at(<><ChildMode /><ScienceGmp /><SoleTrader /></>);
    says(await screen.findByTestId('child-mode-refused'));
    says(await screen.findByTestId('science-gmp-refused'));
    says(await screen.findByTestId('sole-trader-summary-failed'), 'The summary could not be read:');
  });

  it('G168 the Centre: the bundles, one mandate\'s status, collaboration, the MCP panel and the Agent Card', async () => {
    const M = 'm-0123456789';
    serve({ ...PERSON, 'GET /api/v1/migrations/centre': ok({ mandates: [{ mandate_id: M, entry: { kind: 'new', word: 'new business' },
      state: 'current', versions: 1 }], entries: [], sentence: '', operator_sentence: '' }) }, UNREAD);
    const one = at(<Centre />);
    fireEvent.click(await screen.findByRole('button', { name: M }));
    says(await screen.findByTestId('centre-status-unread'));
    one.unmount();
    const two = at(<Centre />, '/?tab=collaboration');
    says(await screen.findByTestId('centre-collab-unread'));
    two.unmount();
    const three = at(<Centre />, '/?tab=mcp');
    says(await screen.findByTestId('centre-mcp-unread'));
    three.unmount();
    at(<AgentCardRead />);
    const card = screen.getByTestId('centre-card') as HTMLDetailsElement;
    card.open = true;
    fireEvent(card, new Event('toggle'));
    says(await screen.findByTestId('centre-card-unread'));
  });

  it('G168 nothing kept is said as nothing kept, not as a failure', async () => {
    const M = { mandates: [], entries: [], sentence: '', operator_sentence: 'made up' };
    serve({ ...OWNER, 'GET /api/v1/migrations/centre': ok(M), 'GET /api/v1/vsb': ok({ entities: [] }),
      'GET /api/v1/organism/commissions': ok({ commissions: [] }), 'GET /api/v1/cca/immune-day': ok({ day: '2026-12-26', held: [] }),
      'GET /api/v1/qep/admin/identity': ok({ teachers: [], institutions: [] }) }, UNREAD);
    const one = at(<><Centre /><ImmuneDayList /><IdentityRecords /><CommissionTrace /></>);
    await waitFor(() => expect(screen.getByTestId('centre-none').textContent).toBe('No mandate names you as its representative.'));
    says(await screen.findByTestId('centre-bundles-unread'));
    await waitFor(() => expect(screen.getByTestId('cca-immune-day-none').textContent).toBe('No immune defence is held for 2026-12-26.'));
    await waitFor(() => expect(screen.getByTestId('identity-no-teacher').textContent).toBe('No teacher is onboarded.'));
    await waitFor(() => expect(screen.getByTestId('identity-no-institution').textContent).toBe('No institution is made.'));
    await waitFor(() => expect(screen.getByTestId('commission-trace-none').textContent).toBe('No commission is recorded.'));
    one.unmount();
    serve({ ...PERSON, 'GET /api/v1/vsb': ok({ entities: [] }) }, UNREAD);
    at(<OrganisationHierarchy />);
    await waitFor(() => expect(screen.getByTestId('org-no-scope').textContent).toBe('No organisation to show: you own no entity yet.'));
  });
});
