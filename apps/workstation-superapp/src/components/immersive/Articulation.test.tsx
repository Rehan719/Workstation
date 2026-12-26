// W1918 (P6.9 clauses 2 and 3) - the articulation view, rendered against made-up answers in the route's shape: held, only
// the server's sentence; open, the 28 letters' glyphs built from code points (aria-hidden, the name beside each); a letter
// a scholar approved shows its text, its figure as a scene with the placeholder label; a letter not approved is withheld,
// and a review account sees its draft banded; nothing is asked before the compact view is opened; review 2: the view
// closes while a recording is made or a take is held, or a score is shown.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Articulation, CLOSED_SAID } from './Articulation';
import { HearYourself } from '../HearYourself';
import { markListening, useMarkListening } from '../../lib/listening';

const hearBusy = (busy: boolean) => markListening('test-hear-yourself', busy);   // as the studio passes it

const FIG = {
  id: 'fig-made-up', points: [{ id: 'p1', name: 'a made-up point', flat: { x: 30, y: 90 }, at: [2.8, -0.4, 0] }],
  groups: [{ id: 'lips', name: 'the lips', flat: { cx: 31, cy: 92, rx: 8, ry: 10 }, at: [2.8, -0.5, 0] }],
};
const TEACH = (text: string) => ({ letter_id: 'ba', version: 1, text, point: { id: 'p1', name: 'a made-up point', group: 'lips' }, also: [], figure: FIG });
const ANSWER = {
  said: 'This view teaches where a letter is said (made-up).', review_view: true, drafts_band: 'draft, not approved by a scholar',
  figure: { placeholder: true, said: 'placeholder figure (made-up)', row: 'made-up-row' },
  letters: [
    { letter_id: 'ba', code_point: 0x628, name: 'ba', version: 1, teaching: TEACH('A made-up approved text.'), approved: 'Approved by a made-up scholar.' },
    { letter_id: 'ta', code_point: 0x62a, name: 'ta', version: 1, teaching: null, withheld: 'Withheld (made-up).',
      draft: { ...TEACH('A made-up draft text.'), letter_id: 'ta', band: 'draft, not approved by a scholar', drafted_by: 'a made-up AI build session', for_the_scholar: 'A made-up question.' } },
  ],
};

function serve(fixed: Record<string, { status: number; body: object }>) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const a = fixed[url] ?? { status: 404, body: { detail: `not served: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}

describe('Articulation: teaches where a letter is said, only as a scholar approved it (W1918)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('asks nothing until opened, then draws only the held sentence when held', async () => {
    const asked = serve({ '/api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: false, said: 'held (made-up)' } } });
    render(<Articulation compact />);
    expect(asked).toEqual([]);
    fireEvent.click(screen.getByTestId('articulation-open'));
    await waitFor(() => expect(screen.getByTestId('articulation-held').textContent).toBe('held (made-up)'));
    expect(asked).toEqual(['/api/v1/qep/immersive']);
    expect(screen.queryByTestId('articulation-letter')).toBeNull();
  });

  it('shows an approved text with its figure, withholds one not approved, and bands the draft for a review account', async () => {
    serve({
      '/api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: true, said: 'Review access (made-up)' } },
      '/api/v1/qep/immersive/articulation': { status: 200, body: ANSWER },
    });
    render(<Articulation />);
    await waitFor(() => expect(screen.getAllByTestId('articulation-letter').length).toBe(2));
    const [ba, ta] = screen.getAllByTestId('articulation-letter');
    const glyph = ba.querySelector('[lang="ar"]');
    expect(glyph?.textContent).toBe(String.fromCodePoint(0x628));
    expect(glyph?.getAttribute('aria-hidden')).toBe('true');
    expect(ba.textContent).toContain('ba');
    fireEvent.click(ba);
    await waitFor(() => expect(screen.getByTestId('articulation-approved-text').textContent).toBe('A made-up approved text.'));
    expect(screen.getByTestId('scene-placeholder-label').textContent).toBe('placeholder figure (made-up)');
    expect(screen.getByTestId('scene-flat')).toBeTruthy();
    expect(screen.getAllByTestId('scene-item').map(i => i.textContent)).toEqual([
      '1. a made-up point: A made-up approved text.', '2. The group: the lips']);
    expect(screen.queryByTestId('articulation-draft')).toBeNull();
    fireEvent.click(ta);
    await waitFor(() => expect(screen.getByTestId('articulation-withheld').textContent).toBe('Withheld (made-up).'));
    expect(screen.getByTestId('articulation-draft-band').textContent).toBe('draft, not approved by a scholar');
    expect(screen.getByTestId('articulation-draft-text').textContent).toBe('A made-up draft text.');
    //  review 2 - the draft says it is an AI build session's, and the question it leaves to the scholar
    expect(screen.getByTestId('articulation-draft-by').textContent).toBe('Drafted by a made-up AI build session');
    expect(screen.getByTestId('articulation-draft-question').textContent).toBe('For the scholar: A made-up question.');
    expect(screen.queryByTestId('articulation-approved-text')).toBeNull();
    expect(document.body.textContent).not.toMatch(/score|correct|well done|your result|accuracy/i);
  });

  it('adds no teaching words of its own: another point of the figure says only its approved name (review 1)', async () => {
    const nasal = { id: 'p2', name: 'a made-up second point', flat: { x: 72, y: 56 }, at: [1.1, 1.0, 0] };
    const two = { ...TEACH('A made-up approved text.'), figure: { ...FIG, points: [...FIG.points, nasal] } };
    serve({
      '/api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: true, said: 'open (made-up)' } },
      '/api/v1/qep/immersive/articulation': { status: 200, body: { ...ANSWER, letters: [{ ...ANSWER.letters[0], teaching: two }] } },
    });
    render(<Articulation />);
    await waitFor(() => expect(screen.getAllByTestId('articulation-letter').length).toBe(1));
    fireEvent.click(screen.getByTestId('articulation-letter'));
    await waitFor(() => expect(screen.getAllByTestId('scene-item').map(i => i.textContent)).toEqual([
      '1. a made-up point: A made-up approved text.', '2. a made-up second point', '3. The group: the lips']));
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('articulation-approved').textContent).toBe('Approved by a made-up scholar.'));
  });

  it('never shows a draft outside a review view', async () => {
    serve({
      '/api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: true, said: 'open (made-up)' } },
      '/api/v1/qep/immersive/articulation': { status: 200, body: { ...ANSWER, review_view: false } },
    });
    render(<Articulation />);
    await waitFor(() => expect(screen.getAllByTestId('articulation-letter').length).toBe(2));
    fireEvent.click(screen.getAllByTestId('articulation-letter')[1]);
    await waitFor(() => expect(screen.getByTestId('articulation-withheld')).toBeTruthy());
    expect(screen.queryByTestId('articulation-draft')).toBeNull();
  });

  it('closes while a recording is made or a take is held, and while a score is shown, then opens again (review 2)', async () => {
    serve({
      '/api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: true, said: 'open (made-up)' } },
      '/api/v1/qep/immersive/articulation': { status: 200, body: ANSWER },
    });
    const Scorer: React.FC<{ shown: boolean }> = ({ shown }) => { useMarkListening(shown); return null; };
    const { rerender } = render(<><Articulation /><Scorer shown={false} /></>);
    await waitFor(() => expect(screen.getAllByTestId('articulation-letter').length).toBe(2));
    fireEvent.click(screen.getAllByTestId('articulation-letter')[0]);
    await waitFor(() => expect(screen.getByTestId('articulation-approved-text')).toBeTruthy());
    rerender(<><Articulation /><Scorer shown /></>);
    await waitFor(() => expect(screen.getByTestId('articulation-closed').textContent).toBe(CLOSED_SAID));
    expect(screen.queryByTestId('articulation-approved-text')).toBeNull();
    expect(screen.queryByTestId('articulation-letter')).toBeNull();
    expect(screen.queryByTestId('scene')).toBeNull();
    rerender(<><Articulation /><Scorer shown={false} /></>);
    await waitFor(() => expect(screen.getByTestId('articulation-approved-text').textContent).toBe('A made-up approved text.'));

    //  the real recorder, with stand-ins for the microphone and the recorder (no device is opened)
    class StandInRecorder {
      state = 'inactive'; mimeType = 'audio/webm';
      ondataavailable: ((e: { data: Blob }) => void) | null = null; onstop: (() => void) | null = null;
      start() { this.state = 'recording'; }
      stop() { this.state = 'inactive'; this.ondataavailable?.({ data: new Blob(['made-up'], { type: 'audio/webm' }) }); this.onstop?.(); }
    }
    const track = { stop: vi.fn() };
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: vi.fn(() => Promise.resolve({ getTracks: () => [track] })) } });
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    URL.createObjectURL = vi.fn(() => 'blob:review2-take');
    URL.revokeObjectURL = vi.fn();
    rerender(<><Articulation /><HearYourself said="made-up sentence" onBusy={hearBusy} /></>);
    await waitFor(() => expect(screen.getByTestId('articulation-approved-text')).toBeTruthy());
    fireEvent.click(screen.getByTestId('hear-yourself-start'));
    await waitFor(() => expect(screen.getByTestId('articulation-closed')).toBeTruthy());
    expect(screen.queryByTestId('articulation-approved-text')).toBeNull();
    await act(async () => { fireEvent.click(screen.getByTestId('hear-yourself-stop')); });
    await waitFor(() => expect(screen.getByTestId('hear-yourself-replay')).toBeTruthy());
    expect(screen.getByTestId('articulation-closed')).toBeTruthy();        // a take held: still closed
    fireEvent.click(screen.getByTestId('hear-yourself-discard'));
    await waitFor(() => expect(screen.getByTestId('articulation-approved-text')).toBeTruthy());
    expect(screen.queryByTestId('articulation-closed')).toBeNull();
  });
});
