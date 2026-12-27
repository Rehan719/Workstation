// W2204 (merged round R03; P9.4 clause 12) - Messages, rendered against the channel routes' own answers
// (Messages.fixture.json, captured by scripts/round_tools/captures/w2204_capture.py on a fresh store with made-up
// accounts): the caller's channels, a channel's messages with a removed one said as removed and no body, the thread of
// a message, the not-encrypted sentence, a polite live region; nothing says who has seen a message, and no presence
// dot is drawn; a refusal is said in the server's own words with nothing drawn; the arrow keys move through channels.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Messages.fixture.json';
import { Messages } from './Messages';

const C: any = captured;
type Answer = { status: number; body: any; stream?: string };
//  review 2: what the page sent, each request's key and its JSON body
const sent: { key: string; body: any }[] = [];

function serve(table: Record<string, Answer>) {
  const asked: string[] = [];
  sent.length = 0;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${(init && init.method) || 'GET'} ${url.split('?')[0]}`;
    asked.push(key);
    sent.push({ key, body: init && typeof init.body === 'string' ? JSON.parse(init.body) : undefined });
    const a = table[key] || { status: 404, body: { detail: `not served: ${key}` } };
    const body = a.stream === undefined ? null : new ReadableStream({
      start(c) { c.enqueue(new TextEncoder().encode(a.stream)); c.close(); } });
    return { ok: a.status < 400, status: a.status, statusText: '', body, json: async () => a.body } as unknown as Response;
  }));
  return asked;
}

const base = `/api/v1/org/${C.vsb_id}/channels`;
const group = C.channels.channels[0];

function opened() {
  return serve({
    [`GET ${base}`]: { status: 200, body: C.channels },
    [`GET ${base}/${group.channel_id}/messages`]: { status: 200, body: C.messages },
    [`PUT ${base}/${group.channel_id}/read`]: { status: 200, body: { channel_id: group.channel_id, yours: C.messages.yours } },
  });
}

function page() {
  render(<MemoryRouter initialEntries={[`/messages?entity=${C.vsb_id}`]}><Messages /></MemoryRouter>);
}

describe("Messages, rendered against the channel routes' own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('lists the channels and says the messages are not end-to-end encrypted', async () => {
    const asked = opened();
    page();
    await waitFor(() => expect(screen.getByTestId(`channel-${group.channel_id}`).textContent).toContain(group.title));
    expect(screen.getByTestId('messages-not-encrypted').textContent).toContain('they are not end-to-end encrypted');
    expect(C.channels.not_encrypted).toContain('not end-to-end encrypted');
    expect(screen.getByTestId('messages-who-reads').textContent).toBe(C.channels.who_reads);
    expect(screen.getByTestId('messages-live').getAttribute('aria-live')).toBe('polite');
    expect(asked[0]).toBe(`GET ${base}`);
  });

  it('opens a channel: a removed message says who removed it and shows no body; nothing says who has seen it', async () => {
    opened();
    page();
    await waitFor(() => expect(screen.getByTestId(`channel-${group.channel_id}`)).toBeTruthy());
    fireEvent.click(screen.getByTestId(`channel-${group.channel_id}`));
    const gone = C.messages.messages.find((m: any) => m.removed);
    await waitFor(() => expect(screen.getByTestId(`message-${gone.seq}`).textContent).toContain(gone.removed));
    const kept = C.messages.messages.find((m: any) => m.body && !m.reply_to);
    expect(screen.getByTestId(`message-${kept.seq}`).textContent).toContain(kept.body);
    //  the page's own drawing (the server's who-reads sentence says, in words, that there are no read receipts)
    const text = ['messages-channels', 'messages-list'].map(id => screen.getByTestId(id).textContent || '').join(' ');
    expect(text).not.toMatch(/seen|read by|online|typing|last active/i);
    expect(document.querySelector('[data-testid*="presence"], [class*="presence"]')).toBeNull();
    const ack = C.messages.messages.find((m: any) => m.needs_ack);
    expect(screen.getByTestId(`message-${ack.seq}`).textContent).toContain('Acknowledge');
  });

  it('the thread pane shows a message and its replies; Escape closes it', async () => {
    opened();
    page();
    await waitFor(() => expect(screen.getByTestId(`channel-${group.channel_id}`)).toBeTruthy());
    fireEvent.click(screen.getByTestId(`channel-${group.channel_id}`));
    const first = C.messages.messages[0];
    const reply = C.messages.messages.find((m: any) => m.reply_to === first.message_id);
    await waitFor(() => expect(screen.getByTestId(`message-${first.seq}`)).toBeTruthy());
    fireEvent.click(screen.getByTestId(`message-${first.seq}`).querySelector('button')!);
    await waitFor(() => expect(screen.getByTestId('messages-thread').textContent).toContain(reply.body));
    fireEvent.keyDown(screen.getByTestId('messages-list'), { key: 'Escape' });
    await waitFor(() => expect(screen.queryByTestId('messages-thread')).toBeNull());
  });

  it('the arrow keys move through the channels', async () => {
    opened();
    page();
    await waitFor(() => expect(screen.getByTestId('messages-channels')).toBeTruthy());
    fireEvent.keyDown(screen.getByTestId('messages-channels'), { key: 'ArrowDown' });
    await waitFor(() => expect(screen.getByTestId(`channel-${group.channel_id}`).getAttribute('aria-selected')).toBe('true'));
  });

  it('marks read only the last message it drew, never the channel\'s last number (review 2)', async () => {
    const drawn = Math.max(...C.messages.messages.map((m: any) => m.seq));
    serve({
      [`GET ${base}`]: { status: 200, body: C.channels },
      //  a message stored after the page was read: the channel's last number is beyond what the page drew
      [`GET ${base}/${group.channel_id}/messages`]: { status: 200, body: { ...C.messages, last_seq: drawn + 3 } },
      [`PUT ${base}/${group.channel_id}/read`]: { status: 200, body: { channel_id: group.channel_id, yours: C.messages.yours } },
    });
    page();
    await waitFor(() => expect(screen.getByTestId(`channel-${group.channel_id}`)).toBeTruthy());
    fireEvent.click(screen.getByTestId(`channel-${group.channel_id}`));
    await waitFor(() => expect(sent.filter(s => s.key === `PUT ${base}/${group.channel_id}/read`).map(s => s.body))
      .toEqual([{ seq: drawn }]));
  });

  it('announces another member\'s new message in the live region, never the reader\'s own (review 2)', async () => {
    const other = C.messages.messages.find((m: any) => !m.yours && m.body);
    const mine = C.messages.messages.find((m: any) => m.yours && m.body);
    const frame = (m: any) => `data: ${JSON.stringify({ event: 'message', message: m })}\n\n`;
    serve({
      [`GET ${base}`]: { status: 200, body: C.channels },
      [`GET ${base}/stream`]: { status: 200, body: null, stream: frame(other) + frame(mine) },
    });
    page();
    await waitFor(() => expect(screen.getByTestId('messages-live').textContent).toBe(`New message from ${other.author_label}`));
    await new Promise(r => setTimeout(r, 50));
    expect(screen.getByTestId('messages-live').textContent).toBe(`New message from ${other.author_label}`);
  });

  it('says when the server refuses the live feed (review 2)', async () => {
    serve({
      [`GET ${base}`]: { status: 200, body: C.channels },
      [`GET ${base}/stream`]: { status: 423, body: { detail: C.held } },
    });
    page();
    await waitFor(() => expect(screen.getByTestId('messages-said').textContent).toContain(C.held));
  });

  it('a refusal is said in the server\'s own words and nothing is drawn', async () => {
    serve({ [`GET ${base}`]: { status: 404, body: { detail: C.not_member } } });
    page();
    await waitFor(() => expect(screen.getByTestId('messages-refused').textContent).toContain(C.not_member));
    expect(screen.queryByTestId('messages-channels')).toBeNull();
    vi.unstubAllGlobals();
    serve({ [`GET ${base}`]: { status: 423, body: { detail: C.held } } });
    page();
    await waitFor(() => expect(screen.getAllByTestId('messages-refused').some(e => (e.textContent || '').includes(C.held))).toBe(true));
  });

  //  FU-3068 - one channel whose record cannot be read is listed beside the others, and a person in it repairs it from here
  //  (G164: the Owner's ruling of 26 Dec 2026, "Yes, only people in it")
  const LOST = 'ch-00000000dead';
  const lostRow = (may: boolean) => ({ ...group, channel_id: LOST, title: 'made-up lost one', last_seq: null, may_post: false,
    not_read: "ch-00000000dead's messages could not be read. Nothing was written.", may_repair: may });

  it('lists the other channels beside a lost one, and a reader repairs it with the last number typed back, then reads that it was repaired', async () => {
    const url = `POST ${base}/${LOST}/repair`;
    const table: Record<string, Answer> = {
      [`GET ${base}`]: { status: 200, body: { ...C.channels, channels: [lostRow(true), group] } },
      [url]: { status: 409, body: { detail: 'Not done: type back the last number, 3 (confirm_last). Nothing was changed.' } } };
    const asked = serve(table);
    page();
    await waitFor(() => expect(screen.getByTestId(`channel-${LOST}`).textContent).toContain('cannot be read'));
    expect(screen.getByTestId(`channel-${group.channel_id}`).textContent).toContain(group.title);
    fireEvent.click(screen.getByTestId(`channel-${LOST}`));
    await waitFor(() => expect(screen.getByTestId('messages-lost').textContent).toContain('could not be read'));
    expect(asked.filter(k => k.includes(`${LOST}/messages`))).toEqual([]);
    expect(asked).not.toContain(url);                               // opening it repairs nothing
    expect(screen.queryByTestId('messages-repair-do')).toBeNull();
    fireEvent.click(screen.getByTestId('messages-repair'));
    await waitFor(() => expect(screen.getByTestId('messages-repair-said').textContent).toContain('the last number, 3'));
    const last = screen.getByTestId('messages-repair-last') as HTMLInputElement;
    const go = () => screen.getByTestId('messages-repair-do') as HTMLButtonElement;
    expect(last.value).toBe('');                                    // the page never types it for the owner
    expect(go().disabled).toBe(true);
    table[url] = { status: 200, body: { channel_id: LOST, repaired: true, took: { messages: 3, last: 3 } } };
    table[`GET ${base}`] = { status: 200, body: { ...C.channels, channels: [{ ...group, channel_id: LOST,
      repaired: { at: '2026-12-26T00:00:00Z', by: 'a made-up member', messages: 3, last: 3 } }, group] } };
    fireEvent.change(last, { target: { value: '3' } });
    fireEvent.click(go());
    await waitFor(() => expect(screen.queryByTestId('messages-lost')).toBeNull());
    await waitFor(() => expect(screen.getByTestId('messages-repaired').textContent).toContain('by a made-up member'));
    expect(sent.filter(s => s.key === url).map(s => s.body)).toEqual([{ confirm_last: null }, { confirm_last: 3 }]);
  });

  it('G164 review 2: a channel that opens and cannot be written in offers the repair beside its messages', async () => {
    const id = group.channel_id;
    const table: Record<string, Answer> = {
      [`GET ${base}`]: { status: 200, body: { ...C.channels, channels: [group] } },
      [`POST ${base}/${id}/messages`]: { status: 503, body: { detail: 'keys/3a.json could not be read. Nothing was written.' } },
      [`POST ${base}/${id}/repair`]: { status: 409, body: { detail: 'Not done: type back the last number, 1 (confirm_last).' } } };
    serve(table);
    page();
    await waitFor(() => expect(screen.getByTestId(`channel-${id}`)).toBeTruthy());
    fireEvent.click(screen.getByTestId(`channel-${id}`));
    await waitFor(() => expect(screen.getByTestId('messages-draft')).toBeTruthy());
    expect(screen.queryByTestId('messages-lost')).toBeNull();
    fireEvent.change(screen.getByTestId('messages-draft'), { target: { value: 'made-up words' } });
    fireEvent.click(screen.getByTestId('messages-send'));
    await waitFor(() => expect(screen.getByTestId('messages-lost').textContent).toContain('keys/3a.json could not be read'));
    expect((screen.getByTestId('messages-draft') as HTMLTextAreaElement).value).toBe('made-up words');    // not lost
    fireEvent.click(screen.getByTestId('messages-repair'));
    await waitFor(() => expect(screen.getByTestId('messages-repair-said').textContent).toContain('the last number, 1'));
  });

  it('offers no repair where the server does not say the reader may', async () => {
    serve({ [`GET ${base}`]: { status: 200, body: { ...C.channels, channels: [lostRow(false), group] } } });
    page();
    await waitFor(() => expect(screen.getByTestId(`channel-${LOST}`)).toBeTruthy());
    fireEvent.click(screen.getByTestId(`channel-${LOST}`));
    await waitFor(() => expect(screen.getByTestId('messages-lost').textContent).toContain("Only the people in it can repair it"));
    expect(screen.queryByTestId('messages-repair')).toBeNull();
  });
});
