// F02 (W1971; M29's microphone ruling, the row W1775 found) - the religion hub takes religious text, so nothing on it
// takes that text by voice: none of its four tools draws the dictation button. This mounts the real hub with the real
// tools against the schools route's answer (ReligionHub.fixture.json, W1027's capture), the browser's speech recognition
// a stand-in that would make the button appear; the same form outside the hub still draws it.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import { DomainTool } from '../../components/DomainTool';
import captured from './ReligionHub.fixture.json';
import { ReligionHub } from './ReligionHub';

class StandIn { start() { throw new Error('F02: the hub started listening'); } stop() {} abort() {} }

function serve() {
  vi.stubGlobal('SpeechRecognition', StandIn);
  vi.spyOn(axios, 'get').mockImplementation(async () => ({ status: 200, data: captured.schools }) as never);
  vi.spyOn(axios, 'post').mockImplementation(() => new Promise(() => undefined) as never);
  vi.stubGlobal('fetch', vi.fn(async (url: string) => (
    { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) })));
}

const TOOLS: [string, string][] = [['dialogue', 'Research question'], ['tafsir', 'Show the passage'],
  ['halal', 'Screen ingredients'], ['hadith', 'Study hadith']];

describe('ReligionHub: no tool takes religious text by voice (F02, W1971)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('draws no dictation button on any of its four tools', async () => {
    serve();
    render(<MemoryRouter initialEntries={['/religion?tab=dialogue']}><AdaptiveUIProvider><ReligionHub /></AdaptiveUIProvider></MemoryRouter>);
    const tabs: Record<string, string> = { dialogue: 'Dialogue', tafsir: 'Passages', halal: 'Halal Review', hadith: 'Hadith' };
    for (const [tab, submit] of TOOLS) {
      fireEvent.click(screen.getByRole('button', { name: tabs[tab] }));
      await waitFor(() => expect(screen.getByRole('button', { name: new RegExp(submit) })).toBeTruthy());
      expect(screen.queryByRole('button', { name: 'Dictate by voice' })).toBeNull();
      expect(screen.queryByText('Dictate')).toBeNull();
    }
  });

  it('the same form outside the hub still offers dictation (the stand-in makes the button appear)', async () => {
    serve();
    render(<MemoryRouter><DomainTool title="A made-up tool" description="made up" resultKey="text"
      endpoint="/api/v1/science/synthesise" fields={[{ name: 'question', label: 'Question', type: 'textarea' }]} /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Dictate by voice' })).toBeTruthy());
  });
});
