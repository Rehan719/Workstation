// G55 (W1923, P6.13 clause 1) - Describe in every medium, rendered against the routes' own answers
// (DescribeMedia.fixture.json, captured from POST /api/v1/describe/file and /web on a fresh store with no transcriber
// installed and the web fetch off). Every input is made up.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './DescribeMedia.fixture.json';
import { DescribeMedia, MEDIA_ACCEPT, NOTHING_TO_ADD } from './DescribeMedia';

function serve(status: number, body: unknown) {
  const f = vi.fn(async (_url: string, _init?: RequestInit) => new Response(JSON.stringify(body), { status }));
  vi.stubGlobal('fetch', f);
  return f;
}

afterEach(() => { vi.unstubAllGlobals(); });

const pick = (name: string, type: string) => {
  const input = screen.getByTestId('describe-media-input') as HTMLInputElement;
  fireEvent.change(input, { target: { files: [new File(['made up'], name, { type })] } });
};

describe('G55 Describe in every medium', () => {
  it('says a recording nothing heard is received, not read, and offers nothing to add', async () => {
    const f = serve(200, captured.audio);
    const onText = vi.fn();
    render(<DescribeMedia onText={onText} />);
    pick('note.wav', 'audio/wav');
    await waitFor(() => expect(screen.getByTestId('describe-media-state').textContent).toBe('received, not read'));
    expect(screen.getByText(/no local transcriber is installed/)).toBeTruthy();
    expect(screen.getByTestId('describe-media-nothing').textContent).toBe(NOTHING_TO_ADD);
    expect(screen.queryByText('Add what was read to the description')).toBeNull();
    expect(onText).not.toHaveBeenCalled();
    expect(f.mock.calls[0][0]).toBe('/api/v1/describe/file');
  });

  //  G143 (P6.13; ledger v16 R2.13): the answer's shape is POST /api/v1/describe/file's for a picture (test_g143_p613_)
  it('offers a picture and says it is received, not read, with nothing to add', async () => {
    expect(MEDIA_ACCEPT.split(',')).toContain('image/*');
    serve(200, { medium: 'image', kind: 'png', state: 'received, not read', text: null, facts: {}, kept: false,
      said: 'the picture was not read: no local vision engine is installed here, so nothing in it is described' });
    const onText = vi.fn();
    render(<DescribeMedia onText={onText} />);
    pick('photo.png', 'image/png');
    await waitFor(() => expect(screen.getByTestId('describe-media-state').textContent).toBe('received, not read'));
    expect(screen.getByText(/nothing in it is described/)).toBeTruthy();
    expect(screen.getByTestId('describe-media-nothing').textContent).toBe(NOTHING_TO_ADD);
    expect(onText).not.toHaveBeenCalled();
  });

  it('adds what a reader read, said with who read it', async () => {
    serve(200, captured.csv);
    const onText = vi.fn();
    render(<DescribeMedia onText={onText} />);
    pick('sales.csv', 'text/csv');
    await waitFor(() => expect(screen.getByTestId('describe-media-state').textContent).toBe('read'));
    fireEvent.click(screen.getByText('Add what was read to the description'));
    expect(onText.mock.calls[0][0]).toContain('A table of 2 row(s) and 2 column(s): name (text); amount (numbers).');
    expect(onText.mock.calls[0][0]).toContain("read by the platform's own reader");
  });

  it('says the web fetch is off, in the server\'s words', async () => {
    serve(captured.web_off.status, captured.web_off.body);
    render(<DescribeMedia onText={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("A web page's address"), { target: { value: 'https://example.org/' } });
    fireEvent.click(screen.getByText('Read the page'));
    await waitFor(() => expect(screen.getByTestId('describe-media-error').textContent).toMatch(/is off on this machine/));
    expect(screen.queryByTestId('describe-media-record')).toBeNull();
  });

  it('G168 the record says the file, whether it was read, and in what words', async () => {
    serve(200, captured.audio);
    render(<DescribeMedia onText={vi.fn()} />);
    pick('note.wav', 'audio/wav');
    await waitFor(() => expect(screen.getByTestId('describe-media-record').textContent).toMatch(/^note\.wav: received, not read.*no local transcriber is installed/));
  });
});
