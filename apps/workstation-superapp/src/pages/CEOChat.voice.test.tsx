// G55 (W1923, P6.13 clause 2) - the AI CEO chat by voice, rendered against GET /api/v1/describe/engines as captured on a
// fresh store with no transcriber installed (components/DescribeMedia.fixture.json): the control says the transcriber
// is not installed, records nothing and sends nothing. The browser's own speech recognition is never reached.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../components/DescribeMedia.fixture.json';
import { CEOChat, VOICE_CONTROL } from './CEOChat';

afterEach(() => { vi.unstubAllGlobals(); });

describe('G55 the AI CEO chat by voice', () => {
  it('says the local transcriber is not installed and records nothing', async () => {
    const f = vi.fn(async (url: string) => url === '/api/v1/describe/engines'
      ? new Response(JSON.stringify(captured.engines), { status: 200 })
      : new Response(JSON.stringify({ detail: 'not served here' }), { status: 404 }));
    vi.stubGlobal('fetch', f);
    const gum = vi.fn();
    vi.stubGlobal('navigator', { ...navigator, mediaDevices: { getUserMedia: gum } });
    const sr = vi.fn();
    vi.stubGlobal('webkitSpeechRecognition', sr);
    render(<MemoryRouter><CEOChat /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('ceo-voice-said').textContent).toMatch(/Voice: not installed - no local transcriber is installed/));
    //  review 2 of G55 - the control names whom it speaks to: the AI CEO, not the Chief (FU-2918)
    expect(screen.getByTestId('ceo-voice').getAttribute('aria-label')).toBe(VOICE_CONTROL);
    expect(VOICE_CONTROL).not.toMatch(/Chief/);
    fireEvent.click(screen.getByTestId('ceo-voice'));
    expect(gum).not.toHaveBeenCalled();
    expect(sr).not.toHaveBeenCalled();
    expect(f.mock.calls.map(c => c[0])).toEqual(['/api/v1/describe/engines']);
  });
});
