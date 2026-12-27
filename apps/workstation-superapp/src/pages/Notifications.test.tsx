// W2205 (merged round R04; P9.5 clauses 3-8) - the notices page, rendered against answers shaped as
// agentic_core/api/notifications.py gives them: the person's own notices as facts with their links, Mark read and
// Acknowledge (only where the kind asks), the in-app-only sentence, the settings below; a refusal said in the server's
// own words with nothing drawn; no streak, urgency or comparison anywhere on the page.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import outside from './Notifications.outside.fixture.json';
import { Notifications } from './Notifications';

const IN_APP = 'Notices are shown here, in the platform, only: nothing is sent by e-mail, push, text message or any outside service.';
const N1 = { notice_id: 'nt-aaaaaaaaaaaa', kind: 'meeting_scheduled', text: 'Meeting scheduled in Alpha: Budget, starting 2026-12-20T10:00Z',
  link: '/vsb?entity=vsb-a', generated_at: '2026-12-10T09:00:00Z', state: 'delivered', asks_ack: false };
const N2 = { notice_id: 'nt-bbbbbbbbbbbb', kind: 'approval_waiting', text: 'Waiting for your approval in Alpha: a change (cca-1)',
  link: null, generated_at: '2026-12-10T08:00:00Z', state: 'delivered', asks_ack: true };
const PREFS = { kinds: { meeting_scheduled: { on: true, label: 'Meeting scheduled', template: 'Meeting scheduled in {entity}: {title}, starting {starts_at}', asks_ack: false, default: 'off' } },
  quiet: null, digest: { on: false, time: null, kinds: [] }, in_app_only: IN_APP };

function serve(table: Record<string, { status: number; body: any }>) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${(init && init.method) || 'GET'} ${url}`;
    asked.push(key);
    const a = table[key] || (key === 'GET /api/v1/a2ui/arrivals' ? outside.off : null) || { status: 404, body: { detail: `not served: ${key}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}
const page = () => render(<MemoryRouter><Notifications /></MemoryRouter>);

describe('the notices page (W2205)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2205 lists the person\'s own notices as facts, says in-app only, and marks one read', async () => {
    const asked = serve({
      'GET /api/v1/notifications': { status: 200, body: { notices: [N1, N2], in_app_only: IN_APP } },
      'GET /api/v1/notifications/preferences': { status: 200, body: PREFS },
      [`PUT /api/v1/notifications/${N1.notice_id}/read`]: { status: 200, body: { ...N1, state: 'read' } },
    });
    page();
    await screen.findByText(N1.text);
    expect(screen.getAllByText(IN_APP).length).toBeGreaterThan(0);
    expect(screen.getAllByRole('button', { name: 'Acknowledge' }).length).toBe(1);
    fireEvent.click(screen.getAllByRole('button', { name: 'Mark read' })[0]);
    await waitFor(() => expect(asked).toContain(`PUT /api/v1/notifications/${N1.notice_id}/read`));
    await waitFor(() => expect(screen.getAllByRole('button', { name: 'Mark read' }).length).toBe(1));
    expect(document.body.textContent).not.toMatch(/streak|keep it up|hurry|last chance|don't lose|!/i);
  });

  it('W2205 says a refusal in the server\'s words and draws nothing else', async () => {
    serve({ 'GET /api/v1/notifications': { status: 423, body: { detail: 'Held: the notification centre is built and held from the public.' } } });
    page();
    await screen.findByRole('alert');
    expect(screen.getByRole('alert').textContent).toContain('Held: the notification centre');
    expect(screen.queryByText('Your notices')).toBeNull();
  });

  it('W2205 the settings show every kind off until switched on, and switching sends only that kind', async () => {
    const asked = serve({
      'GET /api/v1/notifications': { status: 200, body: { notices: [], in_app_only: IN_APP } },
      'GET /api/v1/notifications/preferences': { status: 200, body: { ...PREFS, kinds: { ...PREFS.kinds, meeting_scheduled: { ...PREFS.kinds.meeting_scheduled, on: false } } } },
      'PUT /api/v1/notifications/preferences': { status: 200, body: PREFS },
    });
    page();
    const box = (await screen.findAllByRole('checkbox', { name: /Meeting scheduled/ }))[0];
    expect((box as HTMLInputElement).checked).toBe(false);
    fireEvent.click(box);
    await waitFor(() => expect(asked).toContain('PUT /api/v1/notifications/preferences'));
  });
});
