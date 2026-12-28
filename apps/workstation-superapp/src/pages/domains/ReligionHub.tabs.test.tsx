// W1256 - each tool on the Religion hub is its own form: the Dialogue tab's button is ready once its question is typed.
//
// On the live site the Dialogue tab's action ("Research question") stayed disabled with its question filled in. Its
// enabling condition is DomainTool's: not busy, and the first text box (the question) holding something. The four tool
// tabs render a DomainTool each in the same place with no key, so React kept ONE form for all four: a tafsir still
// being composed on the Tafsir tab left the tool busy, and so the Dialogue tab's button disabled, whatever was typed;
// and a lens chosen for a hadith was the madhab sent with a fiqh question. Each tool is now its own form (DomainTool
// keys its form by the route it posts to). This mounts the real hub with the real tools (ReligionHub.test.tsx stands
// the tools in with a stub) against the schools route's answer (ReligionHub.fixture.json, W1027's capture), with the
// tafsir held unanswered.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './ReligionHub.fixture.json';
import { ReligionHub } from './ReligionHub';

const FIQH = '/api/v1/religion/fatwa-research';
const TAFSIR = '/api/v1/religion/quran-tafsir';
const QUESTION = 'W1256 made up: what are the conditions for combining prayers when travelling?';

function serve() {
  vi.spyOn(axios, 'get').mockImplementation(async () => ({ status: 200, data: captured.schools }) as never);
  //  every composition is held unanswered, as a slow one is: what is read here is what the page sends and when
  const post = vi.spyOn(axios, 'post').mockImplementation(() => new Promise(() => undefined) as never);
  vi.stubGlobal('fetch', vi.fn(async (url: string) => (
    { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) })));
  return post;
}

function mount(at: string) {
  render(
    <MemoryRouter initialEntries={[at]}>
      <AdaptiveUIProvider>
        <ReligionHub />
      </AdaptiveUIProvider>
    </MemoryRouter>,
  );
}

const ask = () => screen.getByRole('button', { name: /Research question/ }) as HTMLButtonElement;

describe('ReligionHub, each tool its own form', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('the Dialogue button says what it needs, and is ready once the question is typed, with a tafsir still being composed', async () => {
    const post = serve();
    mount('/religion?tab=tafsir');
    fireEvent.click(screen.getByRole('button', { name: /Show the passage/ }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect(post.mock.calls[0][0]).toBe(TAFSIR);                     // still being composed
    fireEvent.click(screen.getByRole('button', { name: 'Dialogue' }));
    await waitFor(() => expect(ask().disabled).toBe(true));
    expect(screen.getByTestId('tool-needs-input').textContent).toBe(
      'Type in “Question” first: the “Research question” button works once that box has something in it.');
    fireEvent.change(screen.getByLabelText('Question'), { target: { value: QUESTION } });
    await waitFor(() => expect(ask().disabled).toBe(false));
    expect(screen.queryByTestId('tool-needs-input')).toBeNull();
    fireEvent.click(ask());
    await waitFor(() => expect(post).toHaveBeenCalledTimes(2));
    expect(post.mock.calls[1][0]).toBe(FIQH);
    expect(post.mock.calls[1][1]).toMatchObject({ question: QUESTION, madhab: 'hanafi' });
  });

  it('a lens chosen for a hadith is not sent with a fiqh question', async () => {
    const post = serve();
    mount('/religion?tab=hadith');
    fireEvent.change(screen.getByLabelText('Jurisprudential lens (optional)'), { target: { value: 'maliki' } });
    fireEvent.click(screen.getByRole('button', { name: 'Dialogue' }));
    await waitFor(() => expect((screen.getByLabelText('Madhab (school of jurisprudence)') as HTMLSelectElement).value).toBe('hanafi'));
    fireEvent.change(screen.getByLabelText('Question'), { target: { value: QUESTION } });
    fireEvent.click(ask());
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect(post.mock.calls[0][1]).toMatchObject({ question: QUESTION, madhab: 'hanafi' });
  });
});
