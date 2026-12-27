// W985 (FU-399 part 17) — the Constitution page, rendered against its routes' own answers.
//
// The page says what governs the platform: the articles and what each records, whether the ledger's hash chain
// verifies, and the constitutional engine's live status. This mounts the real page against the answers its four routes
// gave on a fresh store (ConstitutionalUI.fixture.json, captured by w985_capture.py), and has the server refuse each
// read. An unread constitution must never be shown as an empty one.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ConstitutionalUI.fixture.json';
import { ConstitutionalUI } from './ConstitutionalUI';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const refused = (status: number, detail: string): Reply => ({ status, body: { detail } });

function serve(over: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = {
    '/api/v1/gaas/ueg/verify': ok(captured.verify),
    '/api/v154/constitution/articles': ok(captured.articles),
    '/api/v1/gaas/status': ok(captured.status),
    '/api/v1/gaas/ueg/events?limit=40': ok(captured.events),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = (url in over ? over[url] : base[url]) ?? refused(404, `not served in this test: ${url}`);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

function mount() {
  return render(
    <MemoryRouter>
      <ConstitutionalUI />
    </MemoryRouter>,
  );
}

const failures = async () => (await screen.findAllByTestId('read-failure')).map(p => p.textContent);

//  W1705 - the ledger trail is on the history tab, shown once the articles tab has finished leaving
async function openTrail() {
  fireEvent.click(screen.getByRole('button', { name: 'history' }));
  await screen.findByTestId('ueg-trail-count', {}, { timeout: 4000 });
}
const trailCount = () => screen.getByTestId('ueg-trail-count').textContent;
//  W1705 - the answer GET /api/v1/gaas/ueg/events gives a signed-in person (test_w1705 holds these keys on the route):
//  their own events, each with its basis, counted over the same set (events_total) beside the whole ledger's summary
const NARROWED_BASIS = 'the events that name an entity of yours, and those the server stamped as asked for by you; the count is of all of these, and the summary counts the whole ledger';
const EVENT_BASIS = 'you asked for it, as the server stamped your account';
const narrowed = (own: number, listed: typeof captured.events.events) => ({
  ...captured.events,
  events: listed.map(e => ({ ...e, event_basis: EVENT_BASIS })),
  summary: { ...captured.events.summary, total_events: 61 },
  events_total: own,
  events_basis: NARROWED_BASIS,
});

describe('ConstitutionalUI, rendered against its routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('the articles are the route\'s own: their count, and each one by its number', async () => {
    serve();
    mount();
    const arts = captured.articles.articles;
    expect(await screen.findByText(`${arts.length} articles ·`, { exact: false })).toBeTruthy();
    for (const a of [arts[0], arts[arts.length - 1]]) {
      expect(screen.getByText(`Article ${a.id}`)).toBeTruthy();
      expect(screen.getAllByText(a.title, { exact: false }).length).toBeGreaterThan(0);
    }
    expect(screen.queryByTestId('articles-unread')).toBeNull();
  });

  it('the ledger\'s verdict is the route\'s', async () => {
    serve();
    mount();
    const v = captured.verify;
    expect(v.valid && v.anchor_checked).toBe(true);
    await waitFor(() => expect(screen.getByTestId('ledger-integrity-verdict').textContent).toBe('VERIFIED'));
  });

  it('an unread constitution is said, never shown as an empty one', async () => {
    serve({ '/api/v154/constitution/articles': refused(503, 'the canon could not be read') });
    mount();
    await waitFor(() => expect(screen.getByTestId('articles-unread').textContent).toContain(
      'The constitution\'s articles could not be read, so none is shown. This is not an empty constitution.'));
    expect(await failures()).toContain(
      'Could not read the constitution\'s articles — Failed (HTTP 503): the canon could not be read');
    expect(screen.queryByText('articles ·', { exact: false })).toBeNull();
  });

  it('a failed integrity check is said with the server\'s reason, and claims no verdict', async () => {
    serve({ '/api/v1/gaas/ueg/verify': refused(503, 'the ledger could not be opened') });
    mount();
    expect(await failures()).toContain(
      'Could not read the ledger\'s integrity check — Failed (HTTP 503): the ledger could not be opened');
    expect(screen.getByTestId('ledger-integrity-verdict').textContent).toBe('—');
  });

  it('the engine\'s status is the route\'s, and a refusal of it says the server\'s reason', async () => {
    serve();
    const a = mount();
    const s = captured.status;
    await waitFor(() => expect(screen.getByTestId('gaas-breaker-badge').textContent?.trim()).toBe(
      s.circuit_breaker.tripped ? 'BREAKER OPEN' : `${s.circuit_breaker_node ?? 'node'} BREAKER CLOSED`));
    a.unmount();

    serve({ '/api/v1/gaas/status': refused(503, 'the engine is restarting') });
    mount();
    expect(await failures()).toContain(
      'Could not read the constitutional engine\'s status — Failed (HTTP 503): the engine is restarting');
    expect(screen.getByTestId('gaas-breaker-badge').textContent?.trim()).toBe('UNAVAILABLE');
  });

  it('with sign-in off the trail counts the one ledger, and says no basis (the route\'s own answer)', async () => {
    serve();
    mount();
    const ev = captured.events;
    await openTrail();
    await waitFor(() => expect(trailCount()).toBe(`latest ${ev.events.length} of ${ev.summary.total_events} events`));
    expect(screen.queryByTestId('ueg-trail-basis')).toBeNull();
    expect(screen.queryAllByTestId('ueg-event-basis')).toEqual([]);
  });

  it('a person\'s narrowed answer counts N and M over their own events, says whose, and each event\'s basis', async () => {
    serve({ '/api/v1/gaas/ueg/events?limit=40': ok(narrowed(3, captured.events.events)) });
    mount();
    await openTrail();
    await waitFor(() => expect(trailCount()).toBe(`latest ${captured.events.events.length} of 3 events`));
    expect(screen.getByTestId('ueg-trail-basis').textContent?.trim()).toBe(NARROWED_BASIS);
    expect(screen.getAllByTestId('ueg-event-basis').map(p => p.textContent)).toEqual(
      captured.events.events.map(() => EVENT_BASIS));
  });

  it('a person with none of their own is told the ledger holds events, never that none is logged', async () => {
    serve({ '/api/v1/gaas/ueg/events?limit=40': ok(narrowed(0, [])) });
    mount();
    await openTrail();
    await waitFor(() => expect(screen.getByTestId('ueg-trail-empty').textContent?.trim()).toBe(
      'The ledger holds 61 events, and none is listed here: the list holds only the events said above.'));
    expect(trailCount()).toBe('latest 0 of 0 events');
    expect(screen.queryByText('No constitutional events logged yet.', { exact: false })).toBeNull();
  });

  it('G168 the ledger\'s figures are the check\'s own, and a check that read nothing claims no count', async () => {
    serve();
    const first = mount();
    const v = captured.verify as { events: number; root_hash: string };
    await waitFor(() => expect(screen.getByTestId('ledger-integrity-figures').textContent).toBe(
      `${v.events.toLocaleString()} events · root ${v.root_hash.slice(0, 12)}…`));
    first.unmount();
    serve({ '/api/v1/gaas/ueg/verify': ok({ valid: false, outcome: 'unreadable', reason: 'made-up: the ledger is torn' }) });
    mount();
    await waitFor(() => expect(screen.getByTestId('ledger-integrity-figures').textContent).not.toBe(''));
    const none = screen.getByTestId('ledger-integrity-figures').textContent;
    expect(none).not.toContain(`${v.events.toLocaleString()} events`);
    expect(none).not.toContain('undefined');
  });

  it('G168 with no constitution document, says so and what governs instead; a ledger not read whole claims no count', async () => {
    serve({ '/api/v154/constitution/articles': ok({ ...captured.articles, articles: [], canon_present: false, canon_basis: 'made-up: the document is not in this build',
      what_governs_instead: ['made-up: the refusal rules'] }),
      '/api/v1/gaas/ueg/events?limit=40': ok({ ...captured.events, events: [], events_total: null, summary: { ...captured.events.summary, outcome: 'unreadable', unreadable: 'made-up torn line' } }) });
    mount();
    await waitFor(() => expect(screen.getByTestId('canon-absent').textContent).toContain('No constitution document is present'));
    const canon = screen.getByTestId('canon-absent').textContent;
    expect(canon).toContain('No constitution document is present');
    expect(canon).toContain('made-up: the document is not in this build');
    expect(canon).toContain('made-up: the refusal rules');
    fireEvent.click(screen.getByRole('button', { name: 'history' }));
    await waitFor(() => expect(screen.getByTestId('ueg-unreadable').textContent).toContain('so no events are shown and no count is claimed'));
  });
});
