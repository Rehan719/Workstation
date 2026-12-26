// G167 review 2 - an entrant's own practice answer: the page draws the server's sentence on what was assessed,
// and never says that nothing was found of a rule that was not. Made-up answers in the route's shape.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { describe, expect, it, vi } from 'vitest';

const answer = vi.hoisted(() => ({ body: {} as Record<string, unknown> }));
vi.mock('../../lib/deviceHold', () => ({ HELD: { open: false, said: '' }, readDeviceHold: async () => ({ open: true, said: '' }) }));
vi.mock('../../lib/recitationScoring', async (real) => ({
  ...(await real<typeof import('../../lib/recitationScoring')>()),
  readScoringHold: async () => ({ hold: 'H00', open: true, said: 'made-up open' }),
  sendPracticeTake: async () => answer.body,
}));
vi.mock('../HearYourself', () => ({ HearYourself: ({ onTake }: { onTake: (b: Blob) => void }) => <button data-testid="made-up-take" onClick={() => onTake(new Blob(['x']))}>take</button> }));
import { PracticeTake } from './PracticeTake';
import { NOT_SAID } from '../../lib/recitationScoring';

const LABEL = { label: 'made-up label', spot_check: '', never: '', scope: { version: 1, assessed: [], not_assessed_said: '' },
  confidence: { said: '', rules: [] }, sources: [{ id: 'x', said: 'x' }] };

describe('PracticeTake', () => {
  it('says not assessed, never no finding, when no rule was assessed', async () => {
    for (const said of ['Not assessed: made-up reason.', undefined]) {
      answer.body = { verse: '2:7', rules: [], findings: [], not_assessed_said: 'n', kept_said: 'k', ai_label: LABEL, assessed_said: said };
      const { unmount } = render(<PracticeTake eventId="e1" label={LABEL as never} />);
      fireEvent.change(await screen.findByTestId('qep-practice-verse'), { target: { value: '2:7' } });
      fireEvent.click(screen.getByTestId('made-up-take'));
      fireEvent.click(screen.getByTestId('qep-practice-send'));
      await waitFor(() => expect(screen.getByTestId('qep-practice-assessed').textContent).toBe(said ?? NOT_SAID));
      expect(screen.getByTestId('qep-practice-result').textContent).not.toMatch(/no finding|nothing was found/i);
      unmount();
    }
  });
});
