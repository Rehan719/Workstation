// M17 (W1752; FU-2038) — the Horizon page's list of requests with sign-in on, rendered against the horizon routes' own
// answers to a person who has made none.
//
// With sign-in on GET /api/v1/horizon/records lists a person the requests stamped with their account (W1694) and says so
// (records_basis). The page said an empty list as "No request has been recorded yet", over a store holding other
// accounts' requests and the observing seam's. This mounts the real page against what the records, the consumption
// listing and the archive answered such a person (HorizonCompanion.requests.fixture.json, captured by w1751_capture.py:
// made-up accounts, no token kept): the empty list is said as the reader's own, in the route's words.
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './HorizonCompanion.requests.fixture.json';
import { HorizonCompanion } from './HorizonCompanion';

type Answer = { status: number; body: unknown };

function serve(a: { records: Answer; consumption: Answer; archive: Answer }) {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    const r = url === '/api/v1/horizon/records?limit=25' ? a.records
      : url === '/api/v1/horizon/consumption?limit=100' ? a.consumption
      : url === '/api/v1/horizon/archive' ? a.archive
      : { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { status: r.status, data: r.body } as never;
  });
}

describe('HorizonCompanion\'s list of requests with sign-in on', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('says an empty list of requests as the reader\'s own, in the route\'s words, never as none recorded', async () => {
    serve({ records: captured.records_person, consumption: captured.consumption_person, archive: captured.archive_person });
    render(<HorizonCompanion />);
    const body = captured.records_person.body as { records: unknown[]; records_basis: string };
    expect(body.records).toHaveLength(0);
    await waitFor(() => expect(screen.getByTestId('companion-records-withheld').textContent).toBe(
      `None of the requests listed for you: ${body.records_basis}. Other accounts' requests are not shown to you, so this does not say that none were recorded.`));
    expect(screen.queryByText(/No request has been recorded yet/)).toBeNull();
  });
});
