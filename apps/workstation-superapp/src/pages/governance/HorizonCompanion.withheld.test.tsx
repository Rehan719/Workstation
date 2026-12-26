// W1706 — the Horizon page with sign-in on, rendered against the horizon routes' own answers to each reader.
//
// With sign-in on, W1698 lists a person only the runs attributed to them on GET /api/v1/horizon/consumption (none of
// the observing seam's: records_basis says so), each without the Owner's own fields (owner_fields_basis says why),
// and an administrator every run. The page said "Not recorded" and "No ConsumptionRecord was joined to this run" on
// the card of a run whose record was only not listed for that reader. This mounts the real page against what the
// records, the consumption listing and the archive answered each reader on one store (../Withheld.fixture.json,
// captured by w1706_capture.py: a made-up run the seam recorded, attributed to no account; a made-up request the
// person made, with a run attributed to them; made-up accounts, no token kept). A run not listed for the reader is
// said as not listed for them, in the route's words; their own run's Owner fields as not shown, with the route's
// reason; an administrator's run with no record is still said as one nothing recorded.
// Capture (W1769): Withheld.fixture.json - captured again by g168_capture.py; how it was first captured: Capture
// Withheld.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve signup
// on, in this process only (usage: w1706_capture.py TREE OUT). Nothing is written into the tree but OUT. Its script
// (w1706_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../Withheld.fixture.json';
import { HorizonCompanion } from './HorizonCompanion';

type Answer = { status: number; body: unknown };
const NOT_JOINED = 'No ConsumptionRecord was joined to this run';

//  each route as it answered this reader (the page reads them through axios, taking every status)
function serve(a: { records: Answer; consumption: Answer; archive: Answer }) {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    const r = url === '/api/v1/horizon/records?limit=25' ? a.records
      : url === '/api/v1/horizon/consumption?limit=100' ? a.consumption
      : url === '/api/v1/horizon/archive' ? a.archive
      : { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { status: r.status, data: r.body } as never;
  });
}

//  the card of the request whose intent is this one
const cardOf = (intent: string) => {
  const i = captured.records_person.body.records.findIndex(r => r.intent_id === intent);
  return screen.getAllByTestId('companion-record')[i];
};

describe('HorizonCompanion with sign-in on, rendered against the answers each reader is given', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('says a run not listed for a person as not listed for them, in the route\'s words, never as one nothing recorded', async () => {
    serve({ records: captured.records_person, consumption: captured.consumption_person, archive: captured.archive_person });
    render(<HorizonCompanion />);
    const c = captured.consumption_person.body;
    const listed = new Set(c.records.map(r => r.intent_id));
    const notListed = captured.records_person.body.records.filter(r => !listed.has(r.intent_id));
    expect(c.owner_fields_filled).toBeNull();
    expect(notListed.length).toBeGreaterThan(0);
    //  the seam's run among them: the administrator's listing has its record
    expect(captured.consumption_admin.body.records.some(r => notListed.some(n => n.intent_id === r.intent_id))).toBe(true);
    await waitFor(() => expect(screen.getAllByTestId('companion-record')).toHaveLength(captured.records_person.body.records.length));
    for (const r of notListed) {
      await waitFor(() => expect(within(cardOf(r.intent_id)).getByTestId('consumption-not-listed').textContent).toBe(
        `What this run consumed is not among the runs listed for you: ${c.records_basis}. This does not say that nothing was recorded.`));
      expect(within(cardOf(r.intent_id)).getByText('Not listed for you')).toBeTruthy();
    }
    expect(screen.queryByText(NOT_JOINED, { exact: false })).toBeNull();
    expect(screen.queryByText('Not recorded')).toBeNull();
    await waitFor(() => expect(screen.getByTestId('consumption-listed').textContent).toBe(
      `Runs whose consumption is listed for you: ${c.records_basis}.`));
  });

  it('says the Owner\'s fields on a person\'s own run as not shown, with the route\'s reason', async () => {
    serve({ records: captured.records_person, consumption: captured.consumption_person, archive: captured.archive_person });
    render(<HorizonCompanion />);
    const own = captured.consumption_person.body.records[0];
    expect(own.owner_fields).toEqual([]);
    expect(own.whose_data.value).toBe('w1706-made-up-person');
    await waitFor(() => expect(within(cardOf(own.intent_id)).getByTestId('consumption-owner-not-shown').textContent).toBe(
      own.owner_fields_basis));
    expect(within(cardOf(own.intent_id)).queryAllByTestId('consumption-owner-field')).toHaveLength(0);
    expect(within(cardOf(own.intent_id)).getAllByTestId('consumption-field').length).toBe(own.computed_fields.length);
  });

  it('the administrator reads every run: a run with no record is still one nothing recorded, and the Owner\'s fields are shown', async () => {
    serve({ records: captured.records_admin, consumption: captured.consumption_admin, archive: captured.archive_admin });
    render(<HorizonCompanion />);
    const c = captured.consumption_admin.body;
    expect(typeof c.owner_fields_filled).toBe('number');
    const listed = new Set(c.records.map(r => r.intent_id));
    const none = captured.records_admin.body.records.filter(r => !listed.has(r.intent_id));
    expect(none.length).toBeGreaterThan(0);
    await waitFor(() => expect(screen.getByTestId('consumption-listed').textContent).toBe(
      `Runs whose consumption is listed for you: ${c.records_basis}.`));
    const cards = screen.getAllByTestId('companion-record');
    expect(cards).toHaveLength(captured.records_admin.body.records.length);
    expect(screen.getAllByText(NOT_JOINED, { exact: false })).toHaveLength(none.length);
    expect(screen.queryAllByTestId('consumption-not-listed')).toHaveLength(0);
    expect(screen.queryAllByTestId('consumption-owner-not-shown')).toHaveLength(0);
    expect(screen.getAllByTestId('consumption-owner-field').length).toBe(c.records.length * 2);
  });
});
