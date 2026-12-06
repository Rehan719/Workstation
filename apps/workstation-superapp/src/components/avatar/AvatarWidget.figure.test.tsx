// W1976f (F06, part 6) - on the Quran platform's pages the companion's figure draws no microphone and says why (W1972),
// mounted on the real hook (useAvatarSession) against what the figure's reads answered on a fresh store with no model
// installed (AvatarWidget.figure.fixture.json, captured by w1976f_avatar_capture.py: the entity list and the avatar's
// status). Anywhere else the voice button is drawn; on /qep the figure is shown, it is not a voice button, and the
// reason is the hook's own sentence.
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './AvatarWidget.figure.fixture.json';
import { AvatarWidget } from './AvatarWidget';
import { useAvatarSession, VOICE_OFF_HERE } from '../../hooks/useAvatarSession';

type Answer = { status: number; body: any };
const answers = captured.answers as unknown as Record<string, Answer>;

function serve() {
  const asked: string[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    asked.push(url);
    const a = answers[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    throw Object.assign(new Error('not served'), { isAxiosError: true, response: { status: 404, data: { detail: `not served here: ${url}` } } });
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const a = answers[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return asked;
}
function Figure() {
  return <AvatarWidget avatar={useAvatarSession()} />;
}

describe('AvatarWidget: no microphone on the Quran pages (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('on the Quran platform the figure is shown with the reason no microphone is drawn, and no voice button', async () => {
    const asked = serve();
    render(<MemoryRouter initialEntries={['/qep']}><Figure /></MemoryRouter>);
    await waitFor(() => expect(asked).toContain('/api/v1/avatar/status'));
    await waitFor(() => expect(screen.getByTestId('avatar-voice-off').textContent).toBe(VOICE_OFF_HERE));
    expect(screen.getByTestId('avatar-figure-no-voice')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Start voice message to avatar' })).toBeNull();
  });

  it('elsewhere the voice button is drawn and no reason is said', async () => {
    const asked = serve();
    render(<MemoryRouter initialEntries={['/dashboard']}><Figure /></MemoryRouter>);
    await waitFor(() => expect(asked).toContain('/api/v1/avatar/status'));
    expect(await screen.findByRole('button', { name: 'Start voice message to avatar' })).toBeTruthy();
    expect(screen.queryByTestId('avatar-voice-off')).toBeNull();
  });
});
