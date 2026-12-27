// FU-9755 (W3544) - EVERY PAGE THAT SHOWS WHAT SERVED A REQUEST SAYS WHY IT WAS NOT SENT OUTSIDE. The shell says it, from the
// replies themselves, so the census below holds what that rests on: every page's route is drawn inside the shell, the
// shell draws the one piece in both of its layouts, and no file reads the server past the two readers that hear a reply.
// Then each page that shows what served a request is walked: an answer from each door it has is said on that page.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeAll, describe, expect, it } from 'vitest';

import DOORS from '../../../../agentic_core/ai/outside_doors.json';
import { aguiPost } from '../lib/agui';
import { installAuth } from '../lib/auth';
import { setSendState } from '../lib/sendOutside';
import { plainWhy, unquoted, whysOf } from '../lib/whyStayed';
import TABLE from '../lib/whyStayed.json';
import { LEAD, WhyStayed, WhyStayedHere } from './WhyStayed';

const SRC = import.meta.glob(['../**/*.{ts,tsx}', '!../**/*.test.*'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>;
const files = Object.fromEntries(Object.entries(SRC).map(([k, v]) =>
  [k.replace(/^\.\.\//, '').replace(/^\.\//, 'components/'), v]));
const SERVED = /served_by|servedBy|provenanceBadge\(|provenanceMapBadge\(/;
const census = Object.keys(files).filter(f => /^(pages|components)\/.*\.tsx$/.test(f) && SERVED.test(files[f]));

const WHY = 'kept on the platform: what it sends speaks of a person (Zebediah)';
const PLAIN = 'it speaks of a person';
let body: unknown;
let stream = '';
beforeAll(() => {
  window.fetch = (async () => (stream
    ? new Response(stream, { headers: { 'Content-Type': 'text/event-stream' } })
    : new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } }))) as typeof window.fetch;
  axios.defaults.adapter = async cfg => ({ data: body, status: 200, statusText: '', headers: {}, config: cfg });
  installAuth();
});
const at = (path: string) => {
  window.history.pushState({}, '', path);
  return render(<MemoryRouter initialEntries={[path]}><WhyStayedHere /></MemoryRouter>);
};
const said = () => screen.queryByTestId('why-stayed')?.textContent ?? '';
const settle = () => act(async () => { await new Promise(r => { setTimeout(r, 0); }); });
afterEach(() => { act(() => setSendState(null)); stream = ''; });

describe('the census of pages that show what served a request', () => {
  it('every route is drawn inside the shell, which draws the one piece in both of its layouts', () => {
    const app = files['App.tsx'];
    const inside = app.slice(app.indexOf('<Shell>'), app.indexOf('</Shell>'));
    expect(inside.match(/<Routes>/g)).toHaveLength(1);
    expect(app.replace(inside, '')).not.toMatch(/<Routes>|<Route /);
    const mains = files['components/layout/Shell.tsx'].split('<main ').slice(1).map(m => m.split('</main>')[0]);
    expect(mains).toHaveLength(2);
    mains.forEach(m => expect(m.match(/<WhyStayedHere \/>/g)).toHaveLength(1));
  });

  it('no file asks the server past the two readers that hear a reply', () => {
    const past = Object.keys(files).filter(f => /new (XMLHttpRequest|EventSource|WebSocket)\(|axios\.create\(|\.body\??\.getReader\(|getReader\(\)/.test(files[f]));
    //  the socket carries the platform's own live events and answers no request
    expect(past.sort()).toEqual(['hooks/useResilientWebSocket.ts', 'lib/agui.ts']);
    const onSocket = census.filter(f => files[f].includes('useResilientWebSocket'));
    expect(onSocket).toEqual([]);
  });

  const doorsOf = (f: string) => Object.entries(DOORS.doors as Record<string, { tick?: string[] }>)
    .filter(([, d]) => d.tick?.includes(f)).map(([d]) => d);
  it.each(census)('%s: an answer kept here is said on it, and only while the outside switch is on', async f => {
    const path = `/made-up/${f}`;
    at(path);
    body = { output: 'Made up.', ai_provenance: { served_by: 'native', is_external: false, kept_on_platform: WHY } };
    const doors = doorsOf(f);
    for (const door of doors.length ? doors : ['POST /api/v1/made-up']) {
      const [method, url] = door.split(' ');
      const asks = [() => axios.request({ method, url }), () => window.fetch(url, { method, body: '{}' })];
      for (const ask of asks) {
        await act(async () => { await ask(); });
        await settle();
        expect(said()).toBe('');
        act(() => setSendState({ on: true }));
        await act(async () => { await ask(); });
        await waitFor(() => expect(said()).toContain(`${PLAIN}.`));
        expect(said()).not.toContain('Zebediah');
        act(() => setSendState(null));
        expect(said()).toBe('');
      }
    }
  });

  it('the census is not empty, and holds the pages FU-9755 names', () => {
    expect(census.length).toBeGreaterThan(40);
    ['pages/enterprise/BoardOfDirectors.tsx', 'components/organism/SwarmIntelligence.tsx',
      'components/conversation/ConversationView.tsx', 'components/DomainTool.tsx'].forEach(f => expect(census).toContain(f));
  });
});

describe('what is said', () => {
  const ask = (method: string, reply: unknown) => act(async () => { body = reply; await axios.request({ method, url: '/api/v1/made-up' }); });

  it('a streamed answer, each reason once, and the next answer in its place', async () => {
    at('/made-up');
    act(() => setSendState({ on: true }));
    stream = [{ stage: 1, kept_on_platform: WHY }, { stage: 2, profile_kept_in: 'your saved profile, and so on' }, { done: true, kept_on_platform: WHY }]
      .map(x => `data: ${JSON.stringify(x)}\n\n`).join('');
    const pageRead: unknown[] = [];
    await act(async () => { await aguiPost('/api/v1/made-up', {}, x => pageRead.push(x), () => undefined, () => undefined); });
    expect(pageRead).toHaveLength(3);
    expect(screen.getAllByRole('listitem').map(x => x.textContent)).toEqual([`${PLAIN}.`, `${plainWhy('your saved profile')}.`]);
    stream = '';
    await ask('POST', { kept_on_platform: 'names religious content (x)' });
    expect(screen.getAllByRole('listitem').map(x => x.textContent)).toEqual(['it names religious content, which is not sent outside.']);
    fireEvent.click(screen.getByTestId('why-stayed-close'));
    expect(said()).toBe('');
  });

  it('a read adds what one answer says and never a list of saved ones; an answer with no reason says nothing', async () => {
    at('/made-up');
    act(() => setSendState({ on: true }));
    await ask('GET', { items: [{ kept_on_platform: WHY }] });
    await ask('POST', { output: 'x', kept_on_platform: null, external_ai: { may_leave: true, said: 'may be sent' } });
    expect(said()).toBe('');
    await ask('GET', { result: { ai_provenance: { kept_on_platform: WHY } } });
    expect(said()).toContain(PLAIN);
  });

  it('an answer to a request sent from another page is not said on this one', async () => {
    act(() => setSendState({ on: true }));
    window.history.pushState({}, '', '/first');
    body = { kept_on_platform: 'names religious content (x)' };
    const late = axios.post('/api/v1/made-up', {});
    await Promise.resolve(); await Promise.resolve();                 // its page is noted as it goes
    at('/second');
    const religion = body;
    await act(async () => { await late; });
    expect(said()).toBe('');
    await ask('POST', { kept_on_platform: WHY });
    window.history.pushState({}, '', '/first');
    body = religion;
    const later = axios.post('/api/v1/made-up', {});
    await Promise.resolve(); await Promise.resolve();
    window.history.pushState({}, '', '/second');
    await act(async () => { await later; });
    expect(said()).toContain(PLAIN);                                  // and it did not take the place of this page's own
  });

  it('a sentence shown beside its answer is not said twice', async () => {
    window.history.pushState({}, '', '/made-up');
    const both = (withIt: boolean) => (
      <MemoryRouter initialEntries={['/made-up']}>
        {withIt && <WhyStayed reply={{ kept_on_platform: WHY }} testid="beside" />}<WhyStayedHere />
      </MemoryRouter>);
    const { rerender } = render(both(true));
    act(() => setSendState({ on: true }));
    await ask('POST', { kept_on_platform: WHY });
    expect(screen.getByTestId('beside').textContent).toBe(`${LEAD}${PLAIN}.`);
    expect(said()).toBe('');
    rerender(both(false));
    expect(said()).toContain(PLAIN);
  });

  it('only ever a sentence of the table, whatever the reply says', () => {
    const own = new Set([TABLE.else, ...TABLE.reasons.map(r => r.says)]);
    ['Zebediah of Leeds', 'names religious content (Zebediah)', 'its domain is Zebediah, and care or health material (Zebediah)'].forEach(r => {
      expect(own.has(plainWhy(r))).toBe(true);
      expect(plainWhy(r)).not.toContain('Zebediah');
    });
    expect(unquoted('what was sent names a child\'s stage of education (Zebediah), and it stays (always).'))
      .toBe('what was sent names a child\'s stage of education, and it stays (always).');
    expect(whysOf({ external_ai: { may_leave: false, said: 'names a child (Zebediah)' } })).toEqual([plainWhy('names a child')]);
  });
});
