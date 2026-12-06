// W1976f (F06, part 6) - the Quran studio's delivered features say the server's one plain line where a person sees
// them (W2702: delivered for review, listed for a scholar's review before public release). Each panel is mounted as
// the studio mounts it with sign-in off (signedIn || authOff) against what its routes answered on a fresh store with
// sign-in off on a machine that is not production (QEPDelivered.fixture.json, captured by w1976f_qep_capture.py: the
// session answer, the companion, the study companion, the tracks, the authored lessons and the personal challenge).
// The line drawn is the answer's own `delivered`, read once each panel has drawn it.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './QEPDelivered.fixture.json';
import { QuranCompanion } from '../QuranCompanion';
import { Competitions } from './Competitions';
import { LessonAuthoring } from './LessonAuthoring';
import { StudyCompanion } from './StudyCompanion';
import { TrackPage } from './TrackPage';

type Answer = { status: number; body: any };
const answers = captured.answers as unknown as Record<string, Answer>;
const line = (path: string) => String(answers[path].body.delivered);

function serve() {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET').toUpperCase();
    asked.push(`${method} ${url}`);
    const a = (method === 'GET' ? answers[url] : undefined) ?? { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return asked;
}

describe('the Quran studio\'s delivered features say the delivered line (captured, sign-in off)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the companion says the delivered line above what it says', async () => {
    serve();
    render(<QuranCompanion signedIn />);
    const about = answers['/api/v1/qep/quran-companion'].body;
    await waitFor(() => expect(screen.getByTestId('quran-companion-delivered').textContent).toBe(line('/api/v1/qep/quran-companion')));
    expect(line('/api/v1/qep/quran-companion')).toBe('Delivered for review: a scholar reviews this before it is released to the public.');
    expect(screen.getByTestId('quran-companion-says').textContent).toBe(about.says);
  });

  it('the study companion, the track page, the authored lessons and the personal challenge each say the delivered line', async () => {
    const asked = serve();
    render(<><StudyCompanion signedIn /><TrackPage signedIn /><LessonAuthoring signedIn /><Competitions signedIn /></>);
    await waitFor(() => expect(screen.getByTestId('study-companion-delivered').textContent).toBe(line('/api/v1/qep/study-companion')));
    await waitFor(() => expect(screen.getByTestId('track-page-delivered').textContent).toBe(line('/api/v1/qep/tracks')));
    await waitFor(() => expect(screen.getByTestId('authored-lessons-delivered').textContent).toBe(line('/api/v1/qep/authored-lessons')));
    await waitFor(() => expect(screen.getByTestId('qep-compete-delivered').textContent).toBe(line('/api/v1/qep/challenge')));
    for (const p of ['/api/v1/qep/study-companion', '/api/v1/qep/tracks', '/api/v1/qep/authored-lessons', '/api/v1/qep/challenge']) {
      expect(line(p)).toBe('Delivered for review: a scholar reviews this before it is released to the public.');
    }
    //  sign-in off: the author's page (a named author's alone) is never asked
    expect(asked).not.toContain('GET /api/v1/qep/authoring');
  });
});
