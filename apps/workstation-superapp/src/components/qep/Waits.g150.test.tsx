// G150 (FU-2933, FU-2961) - a post that waits for a person, as its author and its moderator see it, and share-alike
// text with and without its credit. The answers are written here in their routes' shape, not captured: the board and
// the queue need sign-in on and their holds open (integration_tests/test_g150_words.py drives the routes themselves),
// and no route answers share-alike text today. Every sentence expected is read from the answer.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ShareAlikeText } from '../ShareAlikeText';
import { Boards } from './Boards';
import { ModerationQueue } from './ModerationQueue';

const WAITS = 'made-up: it waits; a named moderator reads it before anyone else does';
const POST = { id: 'bp-1', kind: 'question', title: 'A made-up question', text: 'made-up words that may ask', passages: [], author: 'g150-made-up',
  author_role: 'a member', yours: true, label: 'typed by a member; not verified', on: '2026-12-26', taken_down: false,
  reactions: { thanks: 0 }, mine: [], report: { kind: 'board_post', ref: 'bp-1' }, helpful: null, helpful_said: null, replies: [], waits: WAITS as string | null };

function serve(table: Record<string, unknown>) {
  const sent: { method: string; url: string; body?: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    sent.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const b = table[`${method} ${url}`];
    return { ok: b !== undefined, status: b === undefined ? 404 : 200, statusText: '', json: async () => b ?? { detail: 'none' } } as unknown as Response;
  }));
  return sent;
}
const board = (p: typeof POST) => ({
  'GET /api/v1/qep/community/boards': { boards: [{ board: 'topic.general', scope: 'topic', name: 'General' }], reactions: ['thanks'], legal: null },
  'GET /api/v1/qep/community/boards/topic.general/posts': { posts: [p] },
  'POST /api/v1/qep/community/boards/topic.general/posts': { post: p },
});

describe('a post that waits for a person (G150)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('its author is told that it waits, in the server\'s words, and is offered no reply, share or reaction on it', async () => {
    serve(board(POST));
    render(<Boards signedIn />);
    await waitFor(() => expect(screen.getByTestId('board-post-waits').textContent).toBe(WAITS));
    expect(screen.getByText(POST.text)).toBeTruthy();
    for (const name of ['Post the reply', 'Share', 'Report', /^thanks/]) expect(screen.queryByRole('button', { name })).toBeNull();
  });

  it('a post on the board says nothing of waiting and takes replies', async () => {
    serve(board({ ...POST, waits: null }));
    render(<Boards signedIn />);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Post the reply' })).toBeTruthy());
    expect(screen.queryByTestId('board-post-waits')).toBeNull();
  });

  const queue = (the_post: unknown) => ({
    'GET /api/v1/qep/admin/moderation': { you_moderate: true, moderation: { moderators: [{ account: 'admin', named_on: '', ended_on: null }],
      open_cases: 1, open_appeals: 0, waiting_unassigned: 0, takedowns_standing: 0, command: '' } },
    'GET /api/v1/qep/moderation/queue': { moderator: 'admin', cases: [{ id: 'mc-1', kind: 'board_post', ref: 'bp-1', reason: 'other', opened_by: 'words',
      opened_on: '2026-12-26', flag: { said: 'made-up: it may ask for a ruling' }, the_post }], appeals: [], waiting_unassigned: 0,
      outcomes: ['no_action', 'takedown'], appeal_outcomes: [] },
    'POST /api/v1/qep/moderation/cases/mc-1/decision': { decision: {} },
  });

  it('its moderator reads the post, is told that a ruling is a scholar\'s, and nothing is decided until they give a reason', async () => {
    const sent = serve(queue({ title: POST.title, text: POST.text, author: POST.author, on: POST.on }));
    render(<ModerationQueue />);
    await waitFor(() => expect(screen.getByTestId('case-waiting-post').textContent).toBe(`${POST.author}, ${POST.on}: ${POST.title}. ${POST.text}`));
    expect(screen.getByTestId('case-mc-1').textContent).toContain('a ruling is a scholar\'s');
    expect(screen.getByTestId('case-mc-1').textContent).not.toContain('Reported by');
    const go = screen.getByRole('button', { name: /no action/ }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Reasons for mc-1'), { target: { value: 'an ordinary question' } });
    fireEvent.click(go);
    await waitFor(() => expect(sent.filter(s => s.method === 'POST').map(s => s.body)).toEqual([{ outcome: 'no_action', words: 'an ordinary question' }]));
  });

  it('a waiting post that could not be read is said so to its moderator', async () => {
    serve(queue(null));
    render(<ModerationQueue />);
    await waitFor(() => expect(screen.getByTestId('case-waiting-post-unread').textContent).toBe('The post could not be read, so it still waits.'));
  });
});

describe('share-alike text (FU-2961)', () => {
  const block = { kind: 'share_alike_text' as const, text: 'A made-up passage.', title: 'Made-up article', link: 'https://example.com/wiki/Made-up_article',
    licence: 'CC BY-SA 4.0', said: 'made-up: kept apart' };

  it('is drawn in a block of its own with a link to the article and its licence', () => {
    render(<ShareAlikeText block={block} />);
    expect(screen.getByTestId('share-alike-text').querySelector('blockquote')!.textContent).toBe(block.text);
    expect(screen.getByRole('link', { name: block.title }).getAttribute('href')).toBe(block.link);
    expect(screen.getByTestId('share-alike-credit').textContent).toContain(block.licence);
  });

  it('is not drawn at all without its title, its link or its licence, and says why', () => {
    for (const bad of [{ title: '' }, { link: '' }, { link: 'http://example.com/wiki/X' }, { link: 'https://example.com' }, { licence: ' ' }]) {
      const r = render(<ShareAlikeText block={{ ...block, ...bad }} />);
      expect(screen.getByTestId('share-alike-refused').textContent).toContain('its credit did not come with it');
      expect(document.body.textContent).not.toContain(block.text);
      r.unmount();
    }
  });
});
