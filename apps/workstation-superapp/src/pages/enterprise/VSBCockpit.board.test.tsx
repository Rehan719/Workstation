// W1715 (merged round M08; FU-1860, FU-1971) — the cockpit draws an entity's own Board, its own work-budget figure and
// its tending choice, rendered against its routes' own answers.
//
// With sign-in on, a founder who is not an administrator could not read their entity's Board (the board router is the
// administrator's) and no route served an entity's own work-budget figure; nor could the founder change whether their
// entity is tended after its birth. The entity's own routes now serve both reads and the choice. This mounts the real
// cockpit against what each route answered for two entities established through Genesis on a fresh store with no
// model installed (VSBCockpit.board.fixture.json, captured by S/w1713_capture.py: every read on opening, the entity's
// Board after its Chief was instructed through the entity's own route, its work-budget figure, the living roster, and
// the tending flag set off and on through the entity's tending route).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBCockpit.board.fixture.json';
import { VSBCockpit } from './VSBCockpit';

type Answer = { status: number; body: unknown };
const answers = captured.answers as Record<string, Answer>;
const VID = captured.vsb_id;
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });
type Outcome = 'off' | 'on' | 'refused';

//  each read as its route answered it (the Board read refused when asked); each press of the tending control answered
//  in turn, as the route answered it
function serve(o: { tending?: Outcome[]; boardRefused?: boolean } = {}) {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: { params?: unknown; validateStatus?: unknown }) => {
    const key = config?.params ? `${url}?${new URLSearchParams(config.params as Record<string, string>).toString()}` : url;
    const a = o.boardRefused && key === `/api/v1/vsb/${VID}/board` ? { status: 404, body: { detail: `VSB ${VID} not found.` } }
      : answers[key] ?? { status: 404, body: { detail: `not served here: ${key}` } };
    if (a.status >= 400 && !config?.validateStatus) throw axiosRefusal(a.status, a.body);
    return { status: a.status, data: a.body };
  });
  const tending = [...(o.tending ?? [])];
  const post = vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    if (url !== `/api/v1/vsb/${VID}/tending`) throw axiosRefusal(404, { detail: `not served here: ${url}` });
    const x = tending.shift();
    if (x === 'refused') throw axiosRefusal(captured.rescreen_refused.status, captured.rescreen_refused.body);
    const a = x === 'on' ? captured.tending_on : captured.tending_off;
    return { status: a.status, data: a.body };
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) })));
  return { post };
}

const mount = (tab: string) => render(<MemoryRouter initialEntries={[`/cockpit?tab=${tab}`]}><VSBCockpit /></MemoryRouter>);
const board = answers[`/api/v1/vsb/${VID}/board`].body as { board: string; recent_directives: { instruction: string }[] };
const budget = answers[`/api/v1/vsb/${VID}/work-budget`].body as { note: string; levels: { level: string; seconds_spent: number; capacity_seconds: number }[] };

describe('VSBCockpit draws its entity\'s own Board, work-budget figure and tending choice, from the routes\' own answers', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('the chief tab shows the entity\'s own Board with the directive issued to it, and its figure with the note', async () => {
    serve();
    mount('chief');
    await waitFor(() => expect(screen.getByTestId('cockpit-entity-board-name').textContent).toBe(board.board));
    await waitFor(() => expect(screen.getByTestId('cockpit-entity-board-directives').textContent).toContain(
      board.recent_directives[0].instruction));
    await waitFor(() => expect(screen.getByTestId('cockpit-entity-budget-note').textContent).toBe(budget.note));
    expect(budget.note.startsWith('reported, not enforced')).toBe(true);
    const lv = budget.levels[0];
    expect(screen.getByTestId('cockpit-entity-budget').textContent).toContain(
      `${lv.level} (platform-wide): ${lv.seconds_spent} s of ${lv.capacity_seconds} s`);
    expect(axios.get).toHaveBeenCalledWith(`/api/v1/vsb/${VID}/board`);
    expect(axios.get).toHaveBeenCalledWith(`/api/v1/vsb/${VID}/work-budget`);
  });

  it('a Board read that was refused is said in its place, and nothing of a Board is drawn', async () => {
    serve({ boardRefused: true });
    mount('chief');
    await waitFor(() => expect(screen.getByTestId('cockpit-entity-board-error').textContent).toBe(
      `This entity's Board could not be read: VSB ${VID} not found.`));
    expect(screen.queryByTestId('cockpit-entity-board-name')).toBeNull();
  });

  it('the tending control posts the entity\'s own route, and the flags then say what the route answered', async () => {
    const { post } = serve({ tending: ['off', 'refused', 'on'] });
    mount('transform');
    await waitFor(() => expect(screen.getByTestId('cockpit-tending-toggle').textContent).toBe('Turn tending off'));
    fireEvent.click(screen.getByTestId('cockpit-tending-toggle'));
    const off = captured.tending_off.body as { basis: string };
    await waitFor(() => expect(screen.getByTestId('cockpit-tending-message').textContent).toBe(off.basis));
    expect(post).toHaveBeenLastCalledWith(`/api/v1/vsb/${VID}/tending`, { auto_economy: false });
    await waitFor(() => expect(screen.getByTestId('cockpit-tending-flags').textContent).toContain('auto_economy OFF'));
    expect(screen.getByTestId('cockpit-tending-toggle').textContent).toBe('Turn tending on');
    //  a refusal is said beside the control, in the route's words, and the flags stay as they were
    fireEvent.click(screen.getByTestId('cockpit-tending-toggle'));
    const refused = captured.rescreen_refused.body as { detail: string };
    await waitFor(() => expect(screen.getByTestId('cockpit-tending-message').textContent).toBe(`Not changed: ${refused.detail}`));
    expect(screen.getByTestId('cockpit-tending-flags').textContent).toContain('auto_economy OFF');
    fireEvent.click(screen.getByTestId('cockpit-tending-toggle'));
    await waitFor(() => expect(screen.getByTestId('cockpit-tending-flags').textContent).toContain('auto_economy on'));
    expect(post).toHaveBeenLastCalledWith(`/api/v1/vsb/${VID}/tending`, { auto_economy: true });
    //  the re-screen's sentence stays beside the control
    expect(screen.getByTestId('cockpit-tending-basis').textContent).toContain('an entity may not opt out of being');
  });
});
