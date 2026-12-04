// W1811 (P5.18 clause 6) — the equipment panel, rendered against the agreement and asset routes' own answers.
//
// The panel draws an equipment arrangement as the route keeps it (agentic_core/api/agreements.py): each term as a
// person entered it from the document, against its clause, with who and when; a term not entered said as not
// entered; the supplier's label drawn as a label beside the kind the document states; the accounting treatment as the
// route's hand-off to the entity's money item, with the reporting regime as stated and the review's row as read; and
// the asset record it names. This mounts the real panel against what each route answered on a scratch store
// (EquipmentPanel.fixture.json, captured by the lane's capture script): an agreement with no arrangement, a term
// refused for its missing clause, a treatment refused, the arrangement entered with its label, regime and asset, a
// change made from its hash and a change from an old hash refused. Every party, asset and text is made up, and
// nothing is legal, tax or accounting advice. The last two tests mount the agreements panel and the assets panel.
// Capture (W1769): EquipmentPanel.fixture.json - its capture script is not kept; how it was captured: W1811: the
// agreement and asset routes' own answers (GET and POST /api/v1/economy/contracts and the asset routes) on made-up
// parties, on a scratch store, as the fixture's own 'about' says; the lane's capture script was not kept in the build
// folder.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EquipmentPanel.fixture.json';
import EquipmentPanel from './EquipmentPanel';
import AgreementsPanel from '../AgreementsPanel';
import AssetsPanel from '../AssetsPanel';

const C: any = captured;
type Answer = { status: number; body: any };
const BASE = '/api/v1/agreements';
const AID = C.draft.body.id;
const ENTERED = C.entered.body.equipment;
const ARR = ENTERED.arrangements[0];
const ASSET = C.asset_read.body;
const failed = (a: Answer) => `Failed (HTTP ${a.status}): ${a.body.detail}`;

//  each route as it answered, in order; what was sent is kept
function serve(answers: Record<string, Answer[]>) {
  const lists: Record<string, Answer[]> = Object.fromEntries(Object.entries(answers).map(([k, v]) => [k, [...v]]));
  const sent: { url: string; method: string; body?: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    sent.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const l = lists[`${method} ${url}`];
    const a: Answer = l && l.length ? (l.length > 1 ? l.shift()! : l[0]) : { status: 404, body: { detail: `not served: ${method} ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe('EquipmentPanel, rendered against the routes\' own answers (made-up parties)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('draws each term with its words and clause, a term not entered as not entered, and the label as a label', async () => {
    serve({ 'GET /api/v1/assets': [C.assets_after] });
    render(<EquipmentPanel agreementId={AID} equipment={ENTERED} ended={false} onRecorded={() => undefined} />);
    const t = ARR.terms;
    expect(screen.getAllByTestId('equipment-term').map(li => li.textContent)).toEqual(
      ['kind', 'owns', 'possesses', 'maintains', 'insures', 'returned'].map(k =>
        `${ENTERED.names[k]}: ${t[k].as_stated} (${t[k].clause}), entered by ${t[k].entered_by} at ${t[k].entered_at}.`));
    expect(t.kind.as_stated).toBe('hire-purchase');
    expect(screen.getAllByTestId('equipment-not-entered').map(li => li.textContent)).toEqual(
      [`${ENTERED.names.returned_when}: ${ARR.not_entered_said}`]);
    expect(screen.getByTestId('equipment-label').textContent).toBe(
      `The supplier's label: lease (the cover page). ${ARR.supplier_label.basis}`);
    expect(screen.getByTestId('equipment-asset').textContent).toBe(
      `It names the asset record ${ARR.asset.what} (${ARR.asset.asset_id}).`);
    expect(screen.getByTestId('equipment-basis').textContent).toBe(ENTERED.basis);
    await waitFor(() => expect(screen.getByRole('option', { name: ASSET.what })).toBeTruthy());
  });

  it('draws the treatment as the route\'s hand-off, the regime as stated and the review\'s row as read', () => {
    render(<EquipmentPanel agreementId={AID} equipment={ENTERED} ended onRecorded={() => undefined} />);
    const h = ARR.hand_off;
    expect(screen.getByTestId('equipment-treatment').textContent).toBe(
      'Accounting treatment: not inferred: handed to the entity\'s money item (P5.9); declared, not assessed.');
    expect(screen.getByTestId('equipment-regime').textContent).toBe(
      `Reporting regime, as stated by ${h.reporting_regime.entered_by} at ${h.reporting_regime.entered_at}: ${h.reporting_regime.as_stated}.`);
    expect(screen.getByTestId('equipment-hand-off-basis').textContent).toBe(h.basis);
    const src = screen.getAllByTestId('equipment-source');
    expect(src).toHaveLength(1);
    expect(src[0].textContent).toContain(`read on ${h.rows[0].read_on} at ${h.rows[0].page}`);
    expect(src[0].textContent).toContain(h.rows[0].not_read);
    expect(screen.queryByTestId('equipment-form')).toBeNull();
  });

  it('says no arrangement by the route\'s sentence, and a term refused for its missing clause under its button', async () => {
    const sent = serve({ 'GET /api/v1/assets': [C.assets_before], [`POST ${BASE}/${AID}/equipment`]: [C.no_clause] });
    const recorded = vi.fn();
    render(<EquipmentPanel agreementId={AID} equipment={C.read_none.body.equipment} ended={false} onRecorded={recorded} />);
    expect(screen.getByTestId('equipment-none').textContent).toBe(C.read_none.body.equipment.said);
    type('Who owns it, as the document states it', 'the supplier, until the last instalment is paid');
    fireEvent.click(screen.getByRole('button', { name: 'Record this arrangement' }));
    await waitFor(() => expect(screen.getByTestId('equipment-error').textContent).toBe(`Not recorded: ${failed(C.no_clause)}`));
    expect(sent.find(s => s.method === 'POST')?.body).toEqual({ owns: { as_stated: 'the supplier, until the last instalment is paid', clause: '' } });
    expect(recorded).not.toHaveBeenCalled();
    expect(C.treatment_refused.status).toBe(400);
    expect(C.treatment_refused.body.detail).toContain('handed to the entity\'s money item (P5.9)');
  });

  it('enters an arrangement with its terms, the label, the regime and the asset chosen from the person\'s own', async () => {
    const sent = serve({ 'GET /api/v1/assets': [C.assets_before], [`POST ${BASE}/${AID}/equipment`]: [C.entered] });
    const recorded = vi.fn();
    render(<EquipmentPanel agreementId={AID} equipment={C.read_none.body.equipment} ended={false} onRecorded={recorded} />);
    fireEvent.change(screen.getByLabelText('The kind, as the document states it'), { target: { value: 'hire-purchase' } });
    type('The clause for the kind', 'clause 1');
    type("The supplier's label", 'lease');
    type("The clause for the supplier's label", 'the cover page');
    type('The reporting regime, as you state it', 'FRS 102, as the entity\'s own accounts are prepared (made-up)');
    await waitFor(() => expect(screen.getByRole('option', { name: ASSET.what })).toBeTruthy());
    fireEvent.change(screen.getByLabelText('The asset record it names'), { target: { value: ASSET.id } });
    fireEvent.click(screen.getByRole('button', { name: 'Record this arrangement' }));
    await waitFor(() => expect(recorded).toHaveBeenCalledWith(C.entered.body));
    expect(sent.find(s => s.method === 'POST')?.body).toEqual({
      kind: { as_stated: 'hire-purchase', clause: 'clause 1' }, supplier_label: { as_stated: 'lease', clause: 'the cover page' },
      reporting_regime: 'FRS 102, as the entity\'s own accounts are prepared (made-up)', asset_id: ASSET.id });
  });

  it('sends a change to one arrangement from its hash, and says a change from an old hash refused', async () => {
    const url = `${BASE}/${AID}/equipment/${ARR.id}`;
    const sent = serve({ 'GET /api/v1/assets': [C.assets_after], [`PUT ${url}`]: [C.changed, C.stale] });
    const recorded = vi.fn();
    render(<EquipmentPanel agreementId={AID} equipment={ENTERED} ended={false} onRecorded={recorded} />);
    fireEvent.change(screen.getByLabelText('Which arrangement'), { target: { value: ARR.id } });
    type('When it is returned, as the document states it', 'within 14 days of termination');
    type('The clause for when it is returned', 'clause 12.1');
    fireEvent.click(screen.getByRole('button', { name: `Save ${ARR.id} as version 2` }));
    await waitFor(() => expect(recorded).toHaveBeenCalledWith(C.changed.body));
    expect(sent.find(s => s.method === 'PUT')).toEqual({ url, method: 'PUT', body: {
      from_hash: ARR.hash, returned_when: { as_stated: 'within 14 days of termination', clause: 'clause 12.1' } } });
    type('Who maintains it, as the document states it', 'made-up');
    type('The clause for who maintains it', 'clause 8');
    fireEvent.click(screen.getByRole('button', { name: `Save ${ARR.id} as version 2` }));
    await waitFor(() => expect(screen.getByTestId('equipment-error').textContent).toBe(`Not recorded: ${failed(C.stale)}`));
  });

  it('is drawn beside the premises in the Law page\'s agreements area when a record is opened', async () => {
    serve({ [`GET ${BASE}`]: [C.list_after], [`GET ${BASE}/parties`]: [C.parties_two], [`GET ${BASE}/${AID}`]: [C.changed],
      'GET /api/v1/assets': [C.assets_after] });
    render(<AgreementsPanel />);
    fireEvent.click(await screen.findByRole('button', { name: /^W1811 made-up equipment agreement - version 1/ }));
    const v2 = C.changed.body.equipment.arrangements[0];
    await waitFor(() => expect(screen.getByTestId('equipment-version').textContent).toBe(
      `Arrangement ${v2.id}, version 2 (${v2.hash}). 1 earlier version(s) kept.`));
    expect(screen.getByTestId('premises-panel')).toBeTruthy();
    const panels = screen.getAllByTestId(/^(premises|equipment)-panel$/).map(x => x.getAttribute('data-testid'));
    expect(panels).toEqual(['premises-panel', 'equipment-panel']);
  });

  it('is named on the asset\'s page, whose six facts it does not change', async () => {
    serve({ 'GET /api/v1/assets': [C.assets_after], [`GET ${BASE}/parties`]: [C.parties_two], [`GET ${BASE}`]: [C.list_after],
      [`GET /api/v1/assets/${ASSET.id}`]: [C.asset_read] });
    render(<AssetsPanel />);
    fireEvent.click(await screen.findByRole('button', { name: new RegExp(`^${ASSET.what.replace(/[()]/g, '\\$&')} - held under`) }));
    await waitFor(() => expect(screen.getByTestId('asset-arrangement').textContent).toBe(
      `Named by the equipment arrangement ${ARR.id} on ${C.draft.body.title}, as the document states it: hire-purchase.`));
    expect(ASSET.facts.every((f: any) => f.evidence.length === 0)).toBe(true);
    expect(screen.getAllByTestId('asset-fact')).toHaveLength(6);
  });
});
