// W1256 - the Synthesis Studio says what to do first, never "Offline" while its server answers, and takes a short
// pasted text as a source.
//
// On the live site the studio read "STUDIO OFFLINE" with its server up, and GENERATE stayed disabled with nothing saying
// why: a newcomer has nothing to generate from until a file is added. The empty output area now says the step that is
// missing, in the order a person meets them, and so does a line beside Generate while it cannot start. The route
// that generates reads files the knowledge base holds (content_ids), and the upload route reads a plain-text file in
// full, so a short pasted text is added as one, through that route. Web addresses are not offered as a first step:
// the URL route answers that this deployment fetches none. This mounts the real studio against an empty knowledge
// base, the knowledge base as W1021 captured it (SynthesisStudio.fixture.json), and the upload route's own answer
// for a pasted text (SynthesisStudio.paste.fixture.json, captured by w1256's capture_paste.py).
// Capture (W1769): SynthesisStudio.paste.fixture.json - its capture script is not kept; how it was captured: W1256:
// the ingestion router's answer to a pasted text sent as a plain-text file, and the listing after it, on a fresh
// temporary data root (the fixture's _captured_by); the script was not kept. G183 drove the same two
// requests again and entered the one field added since (reader_fell_back, null).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import captured from './SynthesisStudio.fixture.json';
import pasted from './SynthesisStudio.paste.fixture.json';
import { SynthesisStudio } from './SynthesisStudio';

const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve(files: unknown[]) {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url === '/api/v1/ingest/list') return { status: 200, data: files } as never;
    throw axiosRefusal(404, { detail: `not served here: ${url}` });
  });
  const post = vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    if (url === '/api/v1/ingest/') return { status: pasted.ingest.status, data: pasted.ingest.body } as never;
    throw axiosRefusal(404, { detail: `not served here: ${url}` });
  });
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, body: null, json: async () => ({}) })));
  return post;
}

function mount() {
  return render(<MemoryRouter><SynthesisStudio /></MemoryRouter>);
}

const step = () => screen.getByTestId('studio-first-step').textContent;
const why = () => screen.queryByTestId('studio-generate-why')?.textContent ?? null;
const generate = () => screen.getByRole('button', { name: /^Generate/ }) as HTMLButtonElement;

//  what a File holds, read as the browser reads it
const textOf = (file: Blob) => new Promise<string>(resolve => {
  const r = new FileReader();
  r.onload = () => resolve(String(r.result));
  r.readAsText(file);
});

describe('SynthesisStudio, the first step said and a pasted text as a source', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('with nothing to generate from, says to add a file or paste some text, and never says Offline', async () => {
    serve([]);
    mount();
    await waitFor(() => expect(step()).toBe('Nothing to generate from yet'
      + 'Add a file to generate from: upload one, or paste some text, with the buttons below. Then choose what to make and press Generate.'));
    expect(why()).toBe('Add a file or paste some text to generate from.');
    expect(generate().disabled).toBe(true);
    expect(document.body.textContent).not.toMatch(/offline/i);
  });

  it('while the knowledge base is still being read, says so and never that there is nothing to generate from', async () => {
    vi.spyOn(axios, 'get').mockImplementation(() => new Promise(() => undefined) as never);   // never answers
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, body: null, json: async () => ({}) })));
    mount();
    expect(step()).toBe('Reading the knowledge base'
      + 'The studio is checking which files the knowledge base holds. What to do first is said here once it knows.');
    expect(why()).toBe('Wait a moment: the knowledge base is still being read.');
    expect(screen.getByText('Reading the knowledge base…')).toBeTruthy();
    expect(generate().disabled).toBe(true);
    expect(document.body.textContent).not.toContain('Nothing to generate from yet');
    expect(screen.queryByText(/No file has been added yet/)).toBeNull();
  });

  it('with a knowledge base it could not read, says so first and never that there is nothing to generate from', async () => {
    vi.spyOn(axios, 'get').mockRejectedValue(axiosRefusal(503, { detail: 'W1256 made up: the registry could not be read whole' }));
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, body: null, json: async () => ({}) })));
    mount();
    await waitFor(() => expect(step()).toBe('The knowledge base could not be read'
      + 'So whether it holds a file is not known; the reason is said below. You can still add a file or paste some text to generate from.'));
    expect(screen.getByTestId('studio-files-unread').textContent).toContain('W1256 made up: the registry could not be read whole');
    expect(why()).toBe('Add a file or paste some text to generate from.');
    expect(document.body.textContent).not.toContain('Nothing to generate from yet');
    expect(screen.queryByText(/No file has been added yet/)).toBeNull();
  });

  it('with files and none chosen, says to choose one; with one chosen, is ready', async () => {
    serve(captured.files);
    mount();
    const file = captured.files[0];
    await waitFor(() => expect(step()).toBe('Choose what to generate from'
      + 'Click a file in the knowledge base below to select it, choose what to make, then press Generate.'));
    expect(why()).toBe('Select a file in the knowledge base to generate from.');
    fireEvent.click(screen.getByText(file.filename));
    await waitFor(() => expect(step()).toBe('Ready to generatePress Generate to make one output from the selected file.'));
    expect(why()).toBeNull();
    expect(generate().disabled).toBe(false);
    expect(document.body.textContent).not.toMatch(/offline/i);
  });

  it('adds a pasted text through the upload route as a plain-text file, selects it, and is ready to generate', async () => {
    const post = serve([]);
    mount();
    await waitFor(() => expect(step()).toContain('Nothing to generate from yet'));
    fireEvent.click(screen.getByRole('button', { name: /Paste text/ }));
    const box = screen.getByLabelText('Text to generate from') as HTMLTextAreaElement;
    expect(box.maxLength).toBe(1000);
    expect(screen.getByTestId('studio-paste-limit').textContent).toBe('0 of 1,000 characters. The studio reads the first '
      + '1,000 characters of any file, so a longer text is cut here. The text is kept in the knowledge base, as an '
      + 'uploaded file is.');
    fireEvent.change(box, { target: { value: pasted.pasted_text } });
    fireEvent.click(screen.getByRole('button', { name: 'Add to knowledge base' }));

    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    const [url, body] = post.mock.calls[0] as [string, FormData];
    expect(url).toBe('/api/v1/ingest/');
    const sent = body.get('file') as File;
    expect(sent.name).toMatch(/^pasted-text-\d{12}\.txt$/);
    expect(sent.type).toBe('text/plain');
    expect(await textOf(sent)).toBe(pasted.pasted_text);

    await waitFor(() => expect(screen.getByText(pasted.ingest.body.filename).textContent).toBe(pasted.ingest.body.filename));
    await waitFor(() => expect(step()).toBe('Ready to generatePress Generate to make one output from the selected file.'));
    expect(generate().disabled).toBe(false);
    expect(screen.queryByLabelText('Text to generate from')).toBeNull();
  });

  it('says a pasted text the upload route refused, by its reason', async () => {
    serve([]);
    vi.spyOn(axios, 'post').mockRejectedValue(axiosRefusal(500, { detail: 'W1256 made up: the upload could not be stored' }));
    mount();
    fireEvent.click(screen.getByRole('button', { name: /Paste text/ }));
    fireEvent.change(screen.getByLabelText('Text to generate from'), { target: { value: pasted.pasted_text } });
    fireEvent.click(screen.getByRole('button', { name: 'Add to knowledge base' }));
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain(
      'The pasted text was not added: Failed (HTTP 500): W1256 made up: the upload could not be stored'));
    expect(step()).toContain('Nothing to generate from yet');
  });
});
