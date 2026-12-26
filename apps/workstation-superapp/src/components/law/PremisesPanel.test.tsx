// W1810 (P5.18 clause 5) — the premises panel, rendered against the agreement routes' own answers.
//
// The panel draws a premises record as the route keeps it (agentic_core/api/agreements.py): each term as a person
// entered it from the document, against its clause, with who and when; a term not entered said as not entered; the
// kind "not stated" drawn as the document states it; the statute's row and the review's row as the register holds
// them, beside the route's sentence that no renewal right is stated. This mounts the real panel against what each
// route answered on a scratch store (PremisesPanel.fixture.json, captured by the lane's capture script): sign-in off,
// an agreement with no premises record, a term refused for its missing clause, the record entered, an approval, a
// change made from the record's hash that ends it, a change from an old hash refused, and a record whose kind is not
// stated. Every party and text is made up, and nothing is legal advice. The last test mounts the agreements panel and
// opens a record, so the Law page's agreements area is seen drawing this panel.
// Capture (W1769): PremisesPanel.fixture.json - its capture script is not kept; how it was captured: W1810: the
// agreement routes' own answers (GET and POST /api/v1/economy/contracts) on made-up parties, on a scratch store, as
// the fixture's own 'about' says; the lane's capture script was not kept in the build folder.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './PremisesPanel.fixture.json';
import PremisesPanel from './PremisesPanel';
import AgreementsPanel from '../AgreementsPanel';

const C: any = captured;
type Answer = { status: number; body: any };
const BASE = '/api/v1/agreements';
const AID = C.draft.body.id;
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
const terms = () => screen.getAllByTestId('premises-term').map(li => li.textContent);

describe('PremisesPanel, rendered against the agreement routes\' own answers (made-up parties)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('draws each term with the words entered and the clause it was read from, and a term not entered as not entered', async () => {
    const p = C.entered.body.premises;
    render(<PremisesPanel agreementId={AID} premises={p} ended={false} onRecorded={() => undefined} />);
    const t = p.terms;
    expect(terms()).toEqual(['kind', 'term', 'break', 'repair', 'insurance', 'consent_for_use'].map(k =>
      `${p.names[k]}: ${t[k].as_stated} (${t[k].clause}), entered by ${t[k].entered_by} at ${t[k].entered_at}.`));
    expect(screen.getAllByTestId('premises-not-entered').map(li => li.textContent)).toEqual(
      [`${p.names.consent_for_alteration}: ${p.not_entered_said}`]);
    expect(screen.getByTestId('premises-basis').textContent).toBe(p.basis);
    expect(screen.getByTestId('premises-version').textContent).toBe(`The premises record as it stands is version 1 (${p.hash}).`);
    //  G168 (FU-3445)
    expect(screen.getAllByTestId('premises-source-not-read').map(e => e.textContent)).toContain(
      'the 1954 Act itself; the consultation papers, the interim statement and the responses it links.');
  });

  it('draws the statute\'s row and the review\'s row as the register holds them, and says no renewal right is stated', () => {
    const p = C.entered.body.premises;
    render(<PremisesPanel agreementId={AID} premises={p} ended={false} onRecorded={() => undefined} />);
    expect(screen.getByTestId('premises-renewal-basis').textContent).toBe(p.renewal.basis);
    const rows = screen.getAllByTestId('premises-source');
    expect(rows).toHaveLength(2);
    p.renewal.rows.forEach((r: any, i: number) => {
      expect(rows[i].textContent).toContain(`${r.names.join('; ')}: read on ${r.read_on} at ${r.page}`);
      expect(rows[i].textContent).toContain(r.not_read);
    });
    expect(p.renewal.rows[0].not_read).toContain('read by heading');
  });

  it('draws a kind the document does not state as "not stated", against where it was looked for', () => {
    const p = C.not_stated.body.premises;
    render(<PremisesPanel agreementId={C.not_stated.body.id} premises={p} ended={false} onRecorded={() => undefined} />);
    expect(terms()[0]).toBe(`${p.names.kind}: not stated (the whole document read), entered by ${p.terms.kind.entered_by} at ${p.terms.kind.entered_at}.`);
    expect(screen.getAllByTestId('premises-not-entered')).toHaveLength(5);
  });

  it('says no premises record by the route\'s own sentence, and says a term refused for its missing clause under its button', async () => {
    const p = C.read_none.body.premises;
    const sent = serve({ [`POST ${BASE}/${AID}/premises`]: [C.no_clause] });
    const recorded = vi.fn();
    render(<PremisesPanel agreementId={AID} premises={p} ended={false} onRecorded={recorded} />);
    expect(screen.getByTestId('premises-none').textContent).toBe(p.said);
    type('The term, as the document states it', 'five years from 1 March 2026');
    fireEvent.click(screen.getByRole('button', { name: 'Record the premises' }));
    await waitFor(() => expect(screen.getByTestId('premises-error').textContent).toBe(`Not recorded: ${failed(C.no_clause)}`));
    expect(sent[0]).toEqual({ url: `${BASE}/${AID}/premises`, method: 'POST', body: {
      term: { as_stated: 'five years from 1 March 2026', clause: '' } } });
    expect(recorded).not.toHaveBeenCalled();
  });

  it('enters the record with each term and its clause, and hands the agreement\'s answer back', async () => {
    const sent = serve({ [`POST ${BASE}/${AID}/premises`]: [C.entered] });
    const recorded = vi.fn();
    render(<PremisesPanel agreementId={AID} premises={C.read_none.body.premises} ended={false} onRecorded={recorded} />);
    fireEvent.change(screen.getByLabelText('Licence or lease, as the document states it'), { target: { value: 'lease' } });
    type('The clause for licence or lease', 'clause 1.1');
    type('Repair, as the document states it', 'the occupier keeps the inside in repair');
    type('The clause for repair', 'clause 5.2');
    fireEvent.click(screen.getByRole('button', { name: 'Record the premises' }));
    await waitFor(() => expect(recorded).toHaveBeenCalledWith(C.entered.body));
    expect(sent[0].body).toEqual({ kind: { as_stated: 'lease', clause: 'clause 1.1' },
      repair: { as_stated: 'the occupier keeps the inside in repair', clause: 'clause 5.2' } });
  });

  it('sends a change from the record\'s hash with only the terms changed, and says a change from an old hash refused', async () => {
    const p = C.approve.body.premises;
    const sent = serve({ [`PUT ${BASE}/${AID}/premises`]: [C.changed, C.stale] });
    const recorded = vi.fn();
    render(<PremisesPanel agreementId={AID} premises={p} ended={false} onRecorded={recorded} />);
    type('Repair, as the document states it', 'the grantor keeps the structure in repair');
    type('The clause for repair', 'clause 5.1');
    fireEvent.click(screen.getByRole('button', { name: 'Save the premises as version 2' }));
    await waitFor(() => expect(recorded).toHaveBeenCalledWith(C.changed.body));
    expect(sent[0]).toEqual({ url: `${BASE}/${AID}/premises`, method: 'PUT', body: {
      from_hash: p.hash, repair: { as_stated: 'the grantor keeps the structure in repair', clause: 'clause 5.1' } } });
    //  the change ended the approval, as the route recorded it
    const ended = C.changed.body.facts[2];
    expect(ended.recorded).toBe(false);
    expect(ended.ended_approvals[0].ended_because).toContain('the premises record changed');
    type('Insurance, as the document states it', 'made-up');
    type('The clause for insurance', 'clause 6');
    fireEvent.click(screen.getByRole('button', { name: 'Save the premises as version 2' }));
    await waitFor(() => expect(screen.getByTestId('premises-error').textContent).toBe(`Not recorded: ${failed(C.stale)}`));
  });

  it('offers no form once the agreement\'s end is recorded', () => {
    render(<PremisesPanel agreementId={AID} premises={C.entered.body.premises} ended onRecorded={() => undefined} />);
    expect(screen.queryByTestId('premises-form')).toBeNull();
    expect(screen.getAllByTestId('premises-term')).toHaveLength(6);
  });

  it('is drawn in the Law page\'s agreements area when a record is opened', async () => {
    serve({ [`GET ${BASE}`]: [C.list_one], [`GET ${BASE}/parties`]: [C.parties_two], [`GET ${BASE}/${AID}`]: [C.changed] });
    render(<AgreementsPanel />);
    fireEvent.click(await screen.findByRole('button', { name: /^W1810 made-up occupation agreement - version 1/ }));
    await waitFor(() => expect(screen.getByTestId('premises-version').textContent).toBe(
      `The premises record as it stands is version 2 (${C.changed.body.premises.hash}). 1 earlier version(s) kept.`));
    expect(screen.getByTestId('premises-renewal-basis').textContent).toBe(C.changed.body.premises.renewal.basis);
    expect(screen.getAllByTestId('agreement-approval-ended').map(x => x.textContent).join(' ')).toContain('the premises record changed');
  });
});
