// G152 (FU-3013) - a record its provider gives no permission to keep, drawn with its credit and the server's own words, and
// a notice on it said; nothing is drawn when there is none.
import { render, screen } from '@testing-library/react';
import React from 'react';
import { describe, expect, it } from 'vitest';

import { ShownNotKept } from './ScienceDiscover';

const record = {
  title: 'A made-up record', authors: ['Author 1'], venue: 'A Made-Up Venue', ids: { pmid: '91520001' },
  credit: 'from Europe PMC', said: 'shown and not kept: made-up words', status: { state: 'retracted' },
};

describe('ShownNotKept', () => {
  it('draws each record with its credit, why it is not kept and its notice', async () => {
    render(<ShownNotKept records={[record]} />);
    const box = await screen.findByTestId('science-shown-not-kept');
    for (const words of ['A made-up record', 'Author 1; A Made-Up Venue; PMID 91520001', 'from Europe PMC; shown and not kept',
      'Notice: retracted']) expect(box.textContent).toContain(words);
  });
  it('draws nothing when no record was held back', () => {
    render(<ShownNotKept records={[]} />);
    expect(screen.queryByTestId('science-shown-not-kept')).toBeNull();
  });
});
