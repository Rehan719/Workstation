// G185 (FU-3512), at the join with G168 (FU-3445): where a browser can hear, Settings says beside the language where the voice
// may go and where dictation is not offered. The browser's recogniser is a stand-in, there before the page is read.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.hoisted(() => { (globalThis as any).webkitSpeechRecognition = class { start() {} stop() {} }; });

import { HEARD_ELSEWHERE } from '../lib/browserSpeech';
import { Settings } from './Settings';

describe('Settings, where the browser can hear', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('says where the voice may go, and on which pages it is not offered', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, statusText: '', json: async () => ({ detail: 'not served here' }) })));
    render(<MemoryRouter><Settings /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('settings-voice-where').textContent).toContain(HEARD_ELSEWHERE));
    expect(screen.getByTestId('settings-voice-where').textContent).toContain('not offered on the pages of faith, children, care or law');
  });
});
