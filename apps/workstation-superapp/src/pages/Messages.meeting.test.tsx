// FU-2279 (merged round G59; P9.7 clause 8) - a meeting's chat channel names its meeting in the channel header (its
// title, start and state, sent by the server only to a reader of that meeting) and opens it in the entity's
// Organisation tab; a channel the server names no meeting for says nothing of one. Rendered against made-up answers in
// the channel routes' own shape (agentic_core/api/comms.py channels_list).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Messages } from './Messages';

const vsb = 'vsb-g59madeup';
const base = `/api/v1/org/${vsb}/channels`;
const row = (id: string, title: string, meeting?: Record<string, string>) => ({
  channel_id: id, kind: 'group', title, members: ['the owner', 'a member (Finance)'], archived: false, may_post: true,
  last_seq: 0, yours: { read_up_to: 0, delivered_up_to: 0 }, ...(meeting ? { meeting } : {}),
});
const channels = {
  vsb_id: vsb, not_encrypted: 'not end-to-end encrypted', who_reads: 'the members',
  channels: [row('ch-g59meeting01', 'meeting: Made-up review',
                 { meeting_id: 'mt-g59madeup0001', title: 'Made-up review', starts_at: '2026-12-20T10:00Z', state: 'scheduled' }),
             row('ch-g59plain0001', 'made-up group')],
};

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${(init && init.method) || 'GET'} ${url.split('?')[0]}`;
    const body = key === `GET ${base}` ? channels
      : key.endsWith('/messages') ? { channel_id: 'x', messages: [], last_seq: 0, more: false }
      : { detail: `not served: ${key}` };
    const status = key === `GET ${base}` || key.endsWith('/messages') ? 200 : 404;
    return { ok: status < 400, status, statusText: '', body: null, json: async () => body } as unknown as Response;
  }));
}

describe("Messages names a meeting's channel's meeting", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('says the meeting a channel was made with and links to it in the Organisation tab', async () => {
    serve();
    render(<MemoryRouter initialEntries={[`/messages?entity=${vsb}`]}><Messages /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('channel-ch-g59meeting01')).toBeTruthy());
    fireEvent.click(screen.getByTestId('channel-ch-g59meeting01'));
    await waitFor(() => expect(screen.getByTestId('messages-channel-meeting').textContent)
      .toContain('This is the chat of the meeting Made-up review'));
    const said = screen.getByTestId('messages-channel-meeting').textContent || '';
    expect(said).toContain('2026-12-20T10:00Z');
    expect(said).toContain('(scheduled)');
    expect(screen.getByTestId('messages-open-meeting').getAttribute('href'))
      .toBe(`/vsb-cockpit?vsb=${vsb}&tab=org&meeting=mt-g59madeup0001`);
  });

  it('says nothing of a meeting for a channel the server names none for', async () => {
    serve();
    render(<MemoryRouter initialEntries={[`/messages?entity=${vsb}`]}><Messages /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('channel-ch-g59plain0001')).toBeTruthy());
    fireEvent.click(screen.getByTestId('channel-ch-g59plain0001'));
    await waitFor(() => expect(screen.getByRole('heading', { name: 'made-up group' })).toBeTruthy());
    expect(screen.queryByTestId('messages-channel-meeting')).toBeNull();
    expect(screen.queryByTestId('messages-open-meeting')).toBeNull();
  });
});
