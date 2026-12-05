// W2701 (an adviser demo; the Owner, 5 Dec 2026) - the floor's answer, drawn by the one renderer, shows no note the floor
// writes for its own records: its provenance marker and the orchestrator's served-by label are taken out, the sections
// are drawn as headings and lists, and plainAnswer says an answer as one line of plain words. The answers here are
// written in the floor's own shape (agentic_core/ai/native/engine.py: the marker line, then "## " sections;
// orchestrator.py's "[model · served by x]:" label); every word in them is made up.
import { render } from '@testing-library/react';
import React from 'react';
import { describe, expect, it } from 'vitest';

import { FLOOR_MARKER, RichText, cleanAnswer, plainAnswer } from './RichText';

const FLOOR = `_${FLOOR_MARKER}_\n\n## Understanding\nThe request concerns: a made-up bakery cooperative (domain: food).\n\n`
  + '## Next steps\n- Validate the frame against the **objective**.\n- Name the _first_ customer.';
const CARRIED = `[w2701-made-up-model · served by native]:\n## Concept\nA made-up concept line · _${FLOOR_MARKER}_ · kept.`;

describe('W2701 - a floor answer is drawn clean', () => {
  it('takes out the marker and draws the sections as headings and a list, with nothing where the marker stood', () => {
    const { container } = render(<div><RichText text={FLOOR} /></div>);
    const text = container.textContent ?? '';
    expect(text).not.toContain('Workstation native structured engine');
    expect(text).not.toContain('##');
    expect([...container.querySelectorAll('h4')].map(h => h.textContent)).toEqual(['Understanding', 'Next steps']);
    expect([...container.querySelectorAll('li')].map(li => li.textContent))
      .toEqual(['•Validate the frame against the objective.', '•Name the first customer.']);
    expect(container.querySelector('strong')?.textContent).toBe('objective');
    expect(container.firstElementChild?.firstElementChild?.tagName).toBe('H4');
  });

  it('takes out the served-by label and a marker carried mid-line, and keeps every other word as it came', () => {
    expect(cleanAnswer(CARRIED)).toBe('\n## Concept\nA made-up concept line ·  · kept.');
    expect(cleanAnswer('A line that names [a source] and is kept.')).toBe('A line that names [a source] and is kept.');
    //  review 1 - a label is taken out only when it is the whole line: words written after one are kept
    expect(cleanAnswer('[Note · served by a made-up courier]: the parcel came.'))
      .toBe('[Note · served by a made-up courier]: the parcel came.');
    expect(cleanAnswer(undefined)).toBe('');
    expect(cleanAnswer(7)).toBe('7');
    const { container } = render(<div><RichText text={CARRIED} /></div>);
    expect(container.textContent).not.toContain('served by');
    expect(container.textContent).not.toContain('Workstation native structured engine');
  });

  it('says an answer as one plain line for a place that shows a line', () => {
    expect(plainAnswer(FLOOR)).toBe('Understanding: The request concerns: a made-up bakery cooperative (domain: food). '
      + 'Next steps: Validate the frame against the objective. Name the first customer.');
    expect(plainAnswer(CARRIED)).toBe('Concept: A made-up concept line ·  · kept.');
    expect(plainAnswer('Spawning the made-up entity for its challenge.')).toBe('Spawning the made-up entity for its challenge.');
    expect(plainAnswer(null)).toBe('');
  });
});
