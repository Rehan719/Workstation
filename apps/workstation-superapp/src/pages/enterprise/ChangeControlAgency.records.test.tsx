// W1976f (F06, part 6) - the Change Control Agency's records, rendered against the change routes' own answers on a
// fresh store with no model installed (ChangeControlAgency.records.fixture.json, captured by w1976f_cca_capture.py: a
// made-up MEDIUM change; and a made-up LOW change with a rationale, its affected systems and a promise of two rounds
// with the submitter's declared confidence, decided by the install's one person with sign-in off and implemented).
// The promise and the outcome against it are drawn on the card (W581); a MEDIUM record, opened, says why it carries
// no pre-validation verdict, in the record's own words (W707). Every answer is the route's.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ChangeControlAgency.records.fixture.json';
import { ChangeControlAgency } from './ChangeControlAgency';

type Answer = { status: number; body: any };
const c = captured as unknown as Record<string, any>;
const records = c.records as Record<string, Answer>;
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve() {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    const a: Answer | undefined = url === '/api/v1/cca' ? c.queue : records[url.replace('/api/v1/cca/', '')];
    if (!a) throw axiosRefusal(404, { detail: `not served here: ${url}` });
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => { throw axiosRefusal(404, { detail: `not served here: ${url}` }); });
}
const card = async (title: string) => (await screen.findByText(title)).closest('div.cursor-pointer') as HTMLElement;

describe('ChangeControlAgency: a promise and its outcome, and why a record carries no pre-validation (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('a change made with a promise shows the promise and, once implemented, the outcome against it', async () => {
    serve();
    render(<ChangeControlAgency />);
    const row = c.queue.body.changes.find((x: any) => x.cca_id === c.promised.body.cca_id);
    const k = row.commitment;
    const v = row.variance;
    const el = await card(c.promised.request.title);
    await waitFor(() => expect(within(el).getByTestId('cca-commitment').textContent).toBe(
      `${k.committed_rounds}r promised · ${Math.round(k.confidence * 100)}% declared`));
    expect(k.confidence_is_declared).toBe(true);
    expect(within(el).getByTestId('cca-commitment').getAttribute('title')).toContain(k.basis);
    expect(within(el).getByTestId('cca-variance').textContent).toBe(`${v.rounds_equivalent}r actual`);
    expect(within(el).getByTestId('cca-variance').getAttribute('title')).toBe(v.derivation);
    expect(v.within_commitment).toBe(true);
  });

  it('G168 review: a change whose details could not be read says so and why, and is not left loading or called empty', async () => {
    serve();
    const read = vi.mocked(axios.get).getMockImplementation()!;
    const id = c.medium.body.cca_id;
    vi.mocked(axios.get).mockImplementation(async (url: string) => {
      if (url === `/api/v1/cca/${id}`) throw axiosRefusal(503, { detail: 'made-up: the change store is torn' });
      return read(url);
    });
    const { container } = render(<ChangeControlAgency />);
    fireEvent.click(await card(c.medium.request.title));
    await waitFor(() => expect(container.textContent).toMatch(/the change's details.*made-up: the change store is torn/));
    expect(container.textContent).not.toContain('Loading details');
    expect(container.textContent).not.toContain('No description recorded.');
  });

  it('a MEDIUM change, opened, says why it carries no pre-validation verdict, in its record\'s words', async () => {
    serve();
    render(<ChangeControlAgency />);
    const id = c.medium.body.cca_id;
    fireEvent.click(await card(c.medium.request.title));
    const why = records[id].body.prevalidation_basis;
    await waitFor(() => expect(screen.getByTestId('cca-prevalidation-basis').textContent).toBe(`§17.5 pre-validation: ${why}`));
    expect(why.startsWith('not run:')).toBe(true);
    expect(screen.queryByTestId('cca-twin-line')).toBeNull();
  });
});
