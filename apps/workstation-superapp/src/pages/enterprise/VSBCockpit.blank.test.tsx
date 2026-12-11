// W1976g (F06, part 7) - the cockpit's cascade editor says before any request that a blank stage cannot be saved, and
// Save stays off (W508). The real cockpit is mounted on its organisation tab against what each route answered for two
// entities established through Genesis on a fresh store with no model installed (VSBCockpit.org.fixture.json, captured
// by w1056_capture.py); the editor reads the entity's own cascade, and one stage's instruction is cleared, as a person
// clears it.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBCockpit.org.fixture.json';
import { VSBCockpit } from './VSBCockpit';

type Answer = { status: number; body: unknown };
type Swarm = { cascade_id: string; name: string };
type Stage = { role: string; instruction: string };
const answers = captured.answers as Record<string, Answer>;
const VID = captured.vsb_id;
const OTHER = captured.other_id;
const NOT_HELD = 'swarm-w1056-not-held';
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });
const swarmOf = (id: string) => (answers[`/api/v1/vsb/${id}`].body as { native_swarm: Swarm }).native_swarm;
const stagesOf = (cid: string) => (answers[`/api/v1/resources/swarm/${cid}`].body as { stages: Stage[] }).stages;

//  each read as its route answered it, the opened entity's record the one after a save once one is answered (re-said
//  here, when asked, as naming a cascade the store does not hold); the section route and the cascade route as they
//  answered, a save that reached no server when asked. What was put to the cascade route is kept.
function serve(o: { notHeld?: boolean; save?: 'answered' | 'unreachable' } = {}) {
  let after: Answer | null = null;
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: { params?: unknown; validateStatus?: unknown }) => {
    const key = config?.params ? `${url}?${new URLSearchParams(config.params as Record<string, string>).toString()}` : url;
    let a = key === `/api/v1/vsb/${VID}` && after ? after : answers[key] ?? { status: 404, body: { detail: `not served here: ${key}` } };
    if (key === `/api/v1/vsb/${VID}` && o.notHeld) {
      //  written here: the record re-said as naming a cascade the store does not hold
      const body = a.body as { native_swarm: Swarm };
      a = { ...a, body: { ...body, native_swarm: { ...body.native_swarm, cascade_id: NOT_HELD } } };
    }
    if (a.status >= 400 && !config?.validateStatus) throw axiosRefusal(a.status, a.body);
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    if (url === `/api/v1/vsb/${VID}/body/design`) { after = captured.after_body; return { status: captured.body_saved.status, data: captured.body_saved.body }; }
    if (url === `/api/v1/vsb/${VID}/body/operations`) throw axiosRefusal(captured.body_refused.status, captured.body_refused.body);
    throw axiosRefusal(404, { detail: `not served here: ${url}` });
  });
  const puts: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    const answer = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });
    if (init?.method === 'PUT') {
      puts.push({ url, body: JSON.parse(String(init.body)) });
      if (o.save === 'unreachable') throw new TypeError('Failed to fetch');
      after = captured.after_save;
      return answer(captured.saved);
    }
    if (url === `/api/v1/resources/swarm/${NOT_HELD}`) return answer(captured.read_refused);
    return answer(answers[url] ?? { status: 404, body: { detail: `not served here: ${url}` } });
  }));
  return { puts };
}

const mount = () => render(<MemoryRouter initialEntries={['/cockpit']}><VSBCockpit /></MemoryRouter>);
const open = (id: string) => fireEvent.change(screen.getByLabelText('Select VSB'), { target: { value: id } });
const instructions = () => screen.getAllByPlaceholderText('instruction') as HTMLInputElement[];
const editFirst = (value: string) => fireEvent.change(instructions()[0], { target: { value } });

describe('VSBCockpit: a blank stage is refused before anything is sent (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('a stage left without an instruction is said before any request, Save is off, and nothing is put', async () => {
    const { puts } = serve({ save: 'answered' });
    mount();
    fireEvent.click(await screen.findByTestId('cascade-edit-open'));
    await waitFor(() => expect(instructions()[0].value).toBe(stagesOf(captured.cascade_id)[0].instruction));
    expect(screen.queryByTestId('cascade-edit-blank')).toBeNull();
    editFirst('   ');
    await waitFor(() => expect(screen.getByTestId('cascade-edit-blank').textContent?.trim()).toBe(
      'every stage needs a role and an instruction — a cascade cannot be saved with a blank one'));
    expect((screen.getByTestId('cascade-edit-save') as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByTestId('cascade-edit-save'));
    expect(puts).toEqual([]);
  });
});
