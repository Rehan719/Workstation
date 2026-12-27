// G168 (FU-3445) - A PRESS THE SERVER REFUSES IS SAID IN ITS WORDS, WHERE IT WAS PRESSED, and a part of an answer that
// could not be read is said in its place. Each panel is rendered against the answers of its routes: a captured answer
// where one is kept (named by its import), and otherwise made-up data in the route's shape. No name, address or key here
// is anyone's.
// Capture (W1769): OpsEntitySupport.fixture.json - its capture script is not kept; how it was captured: W2116 + W2117
// (merged round G18, P8.15): OpsEntitySupport.fixture.json is GET /api/v1/support/entity/{vsb_id}'s answer
// (agentic_core/api/support.py support_entity) on a fresh made-up data root with sign-in off: one made-up entity, one
// ticket naming it, two incidents of its compliance screen, a consent for one with the one read logged under it, and a
// fix offered; "empty" is the same answer with nothing recorded. The module's own functions were called and the
// route's answer dumped; its capture script is not kept in the tree.
// Capture (W1769): EquipmentPanel.fixture.json - its capture script is not kept; how it was captured: W1811: the
// agreement and asset routes' own answers (GET and POST /api/v1/economy/contracts and the asset routes) on made-up
// parties, on a scratch store, as the fixture's own 'about' says; the lane's capture script was not kept in the build
// folder.
// Capture (W1769): PremisesPanel.fixture.json - its capture script is not kept; how it was captured: W1810: the
// agreement routes' own answers (GET and POST /api/v1/economy/contracts) on made-up parties, on a scratch store, as
// the fixture's own 'about' says; the lane's capture script was not kept in the build folder.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { OutsideSignInLink, OutsideSignInStart } from '../components/OutsideSignIn';
import { ReviewChecklist } from '../components/ReviewChecklist';
import SecurityPanel from '../components/SecurityPanel';
import books from '../components/enterprise/EntityBooksView.fixture.json';
import { ObligationsPanel } from '../components/enterprise/ObligationsPanel';
import support from '../components/enterprise/OpsEntitySupport.fixture.json';
import { OpsEntitySupport, entitySupport } from '../components/enterprise/OpsEntitySupport';
import trace from '../components/governance/CommissionTrace.fixture.json';
import { COMMISSIONS, CommissionTrace, traceUrl, turnsUrl } from '../components/governance/CommissionTrace';
import { Articulation } from '../components/immersive/Articulation';
import { HistoricalSettings } from '../components/immersive/HistoricalSettings';
import { Scene, type SceneDescription } from '../components/immersive/Scene';
import hired from '../components/law/EquipmentPanel.fixture.json';
import EquipmentPanel from '../components/law/EquipmentPanel';
import let_ from '../components/law/PremisesPanel.fixture.json';
import PremisesPanel from '../components/law/PremisesPanel';
import { markListening } from '../lib/listening';
import { Messages } from '../pages/Messages';
import channels from '../pages/Messages.fixture.json';
import { OWNER, UNREAD, WHY, no, ok, serve } from './__tests__/answers';

const press = (id: string) => fireEvent.click(screen.getByTestId(id));

describe('G168 a refused press and a part not read are said where a person looks', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); markListening('g168', false); });

  it('G168 an outside sign-in that could not start, and a link that could not be made', async () => {
    serve({ 'GET /api/v1/auth/outside/status': ok({ held: false }), 'GET /api/v1/auth/outside/start': no('made-up: the outside sign-in did not answer', 502),
      'POST /api/v1/auth/outside/link': no('made-up: this account is linked already') });
    render(<><OutsideSignInStart back="/" /><OutsideSignInLink /></>);
    fireEvent.click(await screen.findByText('Sign in with your outside account'));
    await waitFor(() => expect(screen.getByTestId('outside-signin-failed').textContent).toBe('Failed (HTTP 502): made-up: the outside sign-in did not answer'));
    fireEvent.click(await screen.findByText('Link an outside sign-in'));
    await waitFor(() => expect(screen.getByTestId('outside-signin-said').textContent).toBe('Failed (HTTP 409): made-up: this account is linked already'));
  });

  it('G168 the review checklist says what is not open and why, what the public waits for, and a feature it could not read', async () => {
    const index = { said: 'made-up said', own_data: 'made-up own data', features: [{ id: 'made-up-feature', title: 'A made-up feature' }],
      rows: [{ id: 'HX', what: 'a made-up hold', opens_for_you: false, try: 'made-up try', why_not: 'made-up: not in your list', page: '/x', public_waits_for: 'a made-up sign-off' }] };
    serve({}, ok(index));
    const { container } = render(<ReviewChecklist />);
    const d = container.querySelector('details')!;
    d.open = true;
    fireEvent(d, new Event('toggle'));
    const holds = await screen.findByTestId('review-checklist-holds');
    expect(holds.textContent).toContain('not open to you (made-up: not in your list)');
    await waitFor(() => expect(screen.getByTestId('review-checklist-row').textContent).toContain('the public waits for: a made-up sign-off'));
    serve({}, UNREAD);
    press('review-checklist-feature');
    await waitFor(() => expect(screen.getByTestId('review-checklist-err').textContent).toContain(WHY));
  });

  it('G168 a second factor that could not be started is said, and no code is drawn', async () => {
    serve({ ...OWNER, 'GET /api/v1/auth/second-factor/status': ok({ said: 'made-up', enrolled: false, required: true, auth_enabled: true }),
      'POST /api/v1/auth/second-factor/enrol': UNREAD });
    render(<SecurityPanel />);
    fireEvent.click(await screen.findByTestId('enrol-start'));
    await waitFor(() => expect(screen.getByTestId('security-error').textContent).toContain(WHY));
    expect(screen.queryByTestId('enrol-secret')).toBeNull();
  });

  it('G168 a fix that could not be accepted, and bills that could not be read, are said in their panels', async () => {
    const V = support.panel.vsb_id;
    serve({ [`GET ${entitySupport(V)}`]: ok(support.panel) }, UNREAD);
    const first = render(<OpsEntitySupport vsbId={V} />);
    fireEvent.click(await screen.findByTestId('entity-support-accept'));
    await waitFor(() => expect(screen.getByTestId('entity-support-refused').textContent).toContain(WHY));
    first.unmount();
    serve({}, ok({ ...books.obligations, bills: [], bills_read: false, bills_not_read: 'made-up: the bills could not be read, so none is listed' }));
    render(<ObligationsPanel vsbId={books.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('obligations-bills-unread').textContent).toBe('made-up: the bills could not be read, so none is listed'));
  });

  it('G168 a commission\'s chain that could not be read, and a turn that was not asked, each say why', async () => {
    const id = trace.trace.trace.commission_id;
    serve({ 'GET /api/v1/auth/me': ok({ auth_enabled: false }), [`GET ${COMMISSIONS}`]: ok(trace.list), [`GET ${traceUrl(id)}`]: UNREAD });
    const first = render(<CommissionTrace />);
    fireEvent.click(await screen.findByTestId(`commission-trace-open-${id}`));
    await waitFor(() => expect(screen.getByTestId('commission-trace-refused').textContent).toContain(WHY));
    first.unmount();
    serve({ 'GET /api/v1/auth/me': ok({ auth_enabled: false }), [`GET ${COMMISSIONS}`]: ok(trace.list), [`GET ${traceUrl(id)}`]: ok({ ...trace.trace, trace: { ...trace.trace.trace, state: { value: 'in_progress', label: 'measured' } } }),
      [`GET ${turnsUrl(id)}`]: ok({ agents: [{ name: 'made-up', product: 'Made-up agent', cannot: [] }], turns: [], said: 'made-up' }),
      [`POST ${turnsUrl(id)}`]: UNREAD });
    render(<CommissionTrace />);
    fireEvent.click(await screen.findByTestId(`commission-trace-open-${id}`));
    fireEvent.change(await screen.findByTestId('agent-turns-agent'), { target: { value: 'made-up' } });
    fireEvent.change(screen.getByTestId('agent-turns-prompt'), { target: { value: 'made-up words' } });
    press('agent-turns-ask');
    await waitFor(() => expect(screen.getByTestId('agent-turns-said').textContent).toContain(WHY));
  });

  it('G168 the letters and the settings say why they could not be read, and the settings close while a take is held', async () => {
    serve({ 'GET /api/v1/qep/immersive': ok({ hold: 'H16', open: true, said: 'made-up band', settings_open: true }) }, UNREAD);
    const page = render(<><Articulation /><HistoricalSettings /></>);
    await waitFor(() => expect(screen.getByTestId('articulation-err').textContent).toContain(WHY));
    press('settings-open');
    await waitFor(() => expect(screen.getByTestId('settings-err').textContent).toContain(WHY));
    markListening('g168', true);
    page.rerender(<><Articulation /><HistoricalSettings /></>);
    await waitFor(() => expect(screen.getByTestId('settings-closed').textContent).toMatch(/closed|record/i));
    expect(screen.queryByTestId('historical-settings')).toBeNull();
  });

  it('G168 a 3D view that could not be drawn says so, with the flat view and the text still there', async () => {
    const scene: SceneDescription = { id: 'g168-made-up', title: 'A made-up scene', summary: 'One made-up object.', viewBox: '0 0 200 160',
      objects: [{ id: 'a', label: 'Made-up point A', kind: 'point', flat: { x: 20, y: 20 }, at: [0, 0, 0] }], stops: ['a'], label: null };
    vi.stubGlobal('WebGLRenderingContext', function WebGLRenderingContext() { /* made-up */ });
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation((() => ({})) as never);
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    render(<Scene scene={scene} />);
    press('scene-show-3d');
    await waitFor(() => expect(screen.getByTestId('scene-3d-failed').textContent).toContain(
      'the flat view and the text equivalent below show the same scene'), { timeout: 8000 });
    expect(screen.getByTestId('scene-flat')).toBeTruthy();
  });

  it('G168 the equipment and premises records say which source or list could not be read', async () => {
    const e: any = hired.entered.body.equipment;
    const [arr, ...more] = e.arrangements;
    const torn = 'made-up: the sources register could not be read';
    serve({}, UNREAD);
    render(<EquipmentPanel agreementId={hired.draft.body.id} ended={false} onRecorded={() => undefined}
      equipment={{ ...e, arrangements: [{ ...arr, hand_off: { ...arr.hand_off, rows: [], said: torn } }, ...more] }} />);
    expect((await screen.findAllByTestId('equipment-source-unread'))[0].textContent).toBe(torn);
    await waitFor(() => expect(screen.getByTestId('equipment-assets-unread').textContent).toContain(WHY));
    const p: any = let_.entered.body.premises;
    render(<PremisesPanel agreementId={let_.draft.body.id} ended={false} onRecorded={() => undefined}
      premises={{ ...p, renewal: { ...p.renewal, rows: [], said: torn } }} />);
    await waitFor(() => expect(screen.getByTestId('premises-renewal-unread').textContent).toBe(torn));
  });

  it('G168 a member of no channel is told so', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    const V = channels.vsb_id;
    serve({ [`GET /api/v1/org/${V}/channels`]: ok({ ...channels.channels, channels: [] }) });
    render(<MemoryRouter initialEntries={[`/messages?entity=${V}`]}><Messages /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('messages-no-channels').textContent).toBe('You are in no channel of this entity yet.'));
  });
});
