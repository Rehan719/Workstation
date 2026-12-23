// G62 (FU-2186, P2.41) - the website preview runs no script a model wrote and draws no generated style content.
//
// A made-up page writes a letter by each route W738's rule cannot read as text: a script that builds it from its
// number, an event attribute, a style sheet's generated content (a CSS escape), a list marker string, a nested frame
// and a javascript: address. The studio streams it as a website (the stream's own frames, played back), the person
// opens the preview, and the frame holds none of those routes: no script element, no event attribute, no generated
// content, the CSS escape withheld, a policy that runs no script as the first thing in its head, and a sandbox that
// grants nothing (no allow-scripts). The page's own words are kept.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import captured from './SynthesisStudio.fixture.json';
import { SynthesisStudio } from './SynthesisStudio';
import { inert, previewDocument, PREVIEW_POLICY, WITHHELD_MARK } from '../../lib/inertPage';

const PAGE = [
  '<!DOCTYPE html><html><head><title>G62 made-up page</title>',
  '<style>h1::before{content:"\\0627";color:#111} ol{list-style-type:"\\0628"} .k{justify-content:center}',
  '.e{font-family:"x\\0644"} @counter-style g62{system:cyclic;symbols:"\\0645"}</style>',
  '<script>document.body.append(String.fromCharCode(1575))</script></head>',
  '<body onload="document.title=String.fromCharCode(1576)"><h1>G62 made-up heading</h1>',
  '<p style="color:#222;content:\'\\0646\'">G62 made-up words</p>',
  '<img src="x" onerror="this.alt=String.fromCharCode(1577)"><a href="javascript:void(String.fromCharCode(1578))">go</a>',
  '<iframe srcdoc="&lt;script&gt;1&lt;/script&gt;"></iframe><scr<script>x</script>ipt>void 0</script>',
  '</body></html>',
].join('');

function streamOf(text: string): ReadableStream<Uint8Array> {
  const bytes = new TextEncoder().encode(text);
  return new ReadableStream({ start(c) { c.enqueue(bytes); c.close(); } });
}

//  the stream's frames for this page: the captured report's done frame, its format the website's
const done = captured.stream_report.split('\n').filter(l => l.startsWith('data: ')).map(l => JSON.parse(l.slice(6)))
  .find(ev => ev.done);
const SSE = `data: ${JSON.stringify({ token: PAGE })}\n\ndata: ${JSON.stringify({ ...done, format: 'html' })}\n\n`;

function serve() {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url === '/api/v1/ingest/list') return { status: 200, data: captured.files } as never;
    if (url === '/api/v1/synthesis/history') return { status: 200, data: [] } as never;
    throw new Error(`not served here: ${url}`);
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => { throw new Error(`not asked here: ${url}`); });
  const fetchMock = vi.fn(async (url: string, init?: { body?: string }) => {
    if (url !== '/api/v1/synthesis/stream') return { ok: false, status: 404, body: null, json: async () => ({}) };
    const type = JSON.parse(init?.body ?? '{}').output_type;
    return { ok: true, status: 200, body: streamOf(type === 'website' ? SSE : captured.stream_report), json: async () => ({}) };
  });
  vi.stubGlobal('fetch', fetchMock);
}

function routesLeft(doc: string): string[] {
  const left: string[] = [];
  if (/<\s*script\b/i.test(doc)) left.push('script element');
  if (/\son[a-z]+\s*=/i.test(doc)) left.push('event attribute');
  if (/javascript:/i.test(doc)) left.push('javascript address');
  if (/<\s*iframe\b/i.test(doc)) left.push('nested frame');
  if (/(^|[;{\s"'])content\s*:/i.test(doc)) left.push('generated content');
  if (/list-style-type\s*:\s*["']/i.test(doc)) left.push('marker string');
  if (/@counter-style/i.test(doc)) left.push('counter style');
  if (/\\0[0-9a-f]{3}/i.test(doc)) left.push('CSS escape');
  return left;
}

describe('G62 - the website preview is drawn inert', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} });
  });
  afterEach(() => vi.unstubAllGlobals());

  it('the made-up page carries every route before the transform (the test can see each)', () => {
    expect(routesLeft(PAGE)).toEqual(['script element', 'event attribute', 'javascript address', 'nested frame',
      'generated content', 'marker string', 'counter style', 'CSS escape']);
  });

  it('the preview frame holds no route that builds text by code, grants nothing and runs no script', async () => {
    serve();
    render(<MemoryRouter><SynthesisStudio /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(captured.files[0].filename)).toBeTruthy());
    fireEvent.click(screen.getByText(captured.files[0].filename));          // the knowledge base's one made-up note
    fireEvent.click(screen.getByText('Website', { selector: 'span' }));     // beside the report, chosen when it opens
    fireEvent.click(screen.getByRole('button', { name: /^Generate/ }));
    await waitFor(() => expect(screen.getByText(/Outputs? Generated/)).toBeTruthy());
    const fold = screen.queryByTestId('no-model-fold-toggle');
    if (fold && fold.getAttribute('aria-expanded') === 'false') fireEvent.click(fold);
    await waitFor(() => expect(screen.getByTitle('Preview website')).toBeTruthy());
    fireEvent.click(screen.getByTitle('Preview website'));
    const frame = await screen.findByTestId('website-preview-frame');
    expect(frame.getAttribute('sandbox')).toBe('');
    const doc = frame.getAttribute('srcdoc') ?? '';
    expect(routesLeft(doc)).toEqual([]);
    expect(doc).toContain(WITHHELD_MARK);
    // review 1, CHANGED ON PURPOSE (tighter): the policy is the document's first element, straight after its doctype
    expect(doc.indexOf(`<meta http-equiv="Content-Security-Policy" content="${PREVIEW_POLICY}">`))
      .toBe('<!DOCTYPE html>'.length);
    expect(PREVIEW_POLICY).toContain("default-src 'none'");
    expect(PREVIEW_POLICY).not.toMatch(/script-src/);
    for (const kept of ['G62 made-up heading', 'G62 made-up words', 'justify-content:center']) expect(doc).toContain(kept);
  });

  it('the transform is idempotent and wraps a page with no head', () => {
    expect(inert(inert(PAGE))).toBe(inert(PAGE));
    const bare = previewDocument('<p>plain</p><script>x()</script>');
    expect(bare.startsWith('<!DOCTYPE html><html><head><meta http-equiv="Content-Security-Policy"')).toBe(true);
    expect(routesLeft(bare)).toEqual([]);
  });

  it('review 1: no "<head>" in a comment or attribute moves the policy, and no removal joins an Arabic reference', () => {
    const meta = `<meta http-equiv="Content-Security-Policy" content="${PREVIEW_POLICY}">`;
    for (const page of ['<!-- <head> --><p>x</p>', '<p title="<head>">x</p>', '<!doctype html><p title="<head>">x</p>']) {
      const doc = previewDocument(page);
      expect(doc.indexOf(meta)).toBe(/^<!doctype html>/i.test(page) ? '<!doctype html>'.length : 0);
    }
    // a removed element joined '&#x6' and '27;' into a reference to an Arabic letter W738's rule never read
    const joined = inert('<p>&#x6<script>x</script>27;&#x6<template></template>44;&#160<base>8;</p>');
    expect(joined).not.toMatch(/&#x0*6[0-9a-f]{2};|&#1[56][0-9]{2};/i);
    // an event attribute after a slash is an attribute too
    expect(inert('<svg/onload="x()"></svg><img src="x"/onerror="y()">')).not.toMatch(/on(load|error)/i);
  });
});
