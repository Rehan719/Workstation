// W2212 (merged round G28; P9.12) - the 3D viewer: with WebGL absent the 2D fallback (the SOP text) renders; without XR
// support no VR control is shown, with it one is; a model with no row (or no SOURCES row, or not local, or too large, or
// pointing at another file) is refused at load; the scene says it is simulated, not training certification.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ModelViewer, SIMULATED } from './ModelViewer';
import { checkBytes, checkRow, ModelManifest } from './modelGuard';

const NOTES = [
  { id: 'bench', label: 'Made-up bench', sop_record_id: 'kr-aaaaaaaaaaaa', sop_title: 'Made-up opening SOP', sop_text: 'Made-up step one.' },
  { id: 'switch', label: 'Made-up switch', sop_record_id: null, sop_title: '' },
];
const M: ModelManifest = { max_bytes: 1000, outside_hosts: [], accepted: { licences: ['authored', 'CC0-1.0'], path_prefix: '/models/' },
  rows: [
    { id: 'ok', kind: 'glb', path: '/models/ok.glb', bytes: 500, licence: 'CC0-1.0', sources_row: 'r-ok' },
    { id: 'far', kind: 'glb', path: 'https://elsewhere.invalid/x.glb', bytes: 500, licence: 'CC0-1.0', sources_row: 'r-far' },
    { id: 'up', kind: 'glb', path: '/models/../secret.glb', bytes: 500, licence: 'CC0-1.0', sources_row: 'r-up' },
    { id: 'big', kind: 'glb', path: '/models/big.glb', bytes: 5000, licence: 'CC0-1.0', sources_row: 'r-big' },
    { id: 'nosrc', kind: 'glb', path: '/models/n.glb', bytes: 500, licence: 'CC0-1.0', sources_row: '' },
    { id: 'lic', kind: 'glb', path: '/models/l.glb', bytes: 500, licence: 'all rights reserved', sources_row: 'r-lic' },
  ] };

function glb(json: object, total?: number): ArrayBuffer {
  let text = JSON.stringify(json);
  while (text.length % 4) text += ' ';
  const body = new TextEncoder().encode(text);
  const buf = new ArrayBuffer(total ?? 20 + body.length);
  const v = new DataView(buf);
  v.setUint32(0, 0x46546c67, true); v.setUint32(4, 2, true); v.setUint32(8, buf.byteLength, true);
  v.setUint32(12, body.length, true); v.setUint32(16, 0x4e4f534a, true);
  new Uint8Array(buf, 20, body.length).set(body);
  return buf;
}

describe('the 3D viewer (W2212)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2212 with WebGL absent the 2D fallback shows each part and its SOP text; the scene is labelled simulated', () => {
    render(<ModelViewer modelId="equipment-placeholder" annotations={NOTES} />);
    expect(screen.getByTestId('model-simulated').textContent).toContain(SIMULATED);
    const fb = screen.getByTestId('model-fallback');
    expect(fb.textContent).toContain('Made-up opening SOP');
    expect(fb.textContent).toContain('Made-up step one.');
    expect(fb.textContent).toContain('no SOP record linked');
    expect(screen.getByTestId('scene-placeholder-label').textContent).toMatch(/placeholder model/);
  });

  it('W2212 shows no VR control without XR support, and one where navigator.xr supports a session', async () => {
    render(<ModelViewer modelId="equipment-placeholder" annotations={NOTES} />);
    expect(screen.queryByTestId('model-enter-vr')).toBeNull();
    vi.stubGlobal('navigator', { ...navigator, xr: { isSessionSupported: async () => true } });
    render(<ModelViewer modelId="equipment-placeholder" annotations={NOTES} />);
    await waitFor(() => expect(screen.getByTestId('model-enter-vr').textContent).toContain(SIMULATED));
  });

  it('W2212 a model with no row is refused at load', () => {
    render(<ModelViewer modelId="not-listed" annotations={NOTES} />);
    expect(screen.getByTestId('model-refused').textContent).toMatch(/not a row of docs\/MODELS.json/);
    expect(screen.queryByTestId('model-viewer')).toBeNull();
  });

  it('W2212 the guard refuses a host, "..", a size over the cap, no SOURCES row and no accepted licence', () => {
    expect(checkRow(M, 'ok', new Set(['r-ok'])).ok).toBe(true);
    expect(checkRow(M, 'ok', new Set(['other'])).ok).toBe(false);
    for (const id of ['far', 'up', 'big', 'nosrc', 'lic', 'missing']) expect(checkRow(M, id).ok, id).toBe(false);
  });

  it('W2212 the bytes are checked: a URI, another magic, a false length or too many bytes are refused', () => {
    expect(checkBytes(glb({ asset: { version: '2.0' } }), 1000).ok).toBe(true);
    expect(checkBytes(glb({ asset: { version: '2.0' }, buffers: [{ uri: 'https://elsewhere.invalid/b.bin', byteLength: 4 }] }), 1000).ok).toBe(false);
    expect(checkBytes(glb({ asset: { version: '2.0' }, images: [{ uri: 'x.png' }] }), 1000).ok).toBe(false);
    expect(checkBytes(glb({ asset: { version: '2.0' } }), 10).ok).toBe(false);
    const bad = glb({ asset: { version: '2.0' } });
    new DataView(bad).setUint32(0, 0x12345678, true);
    expect(checkBytes(bad, 1000).ok).toBe(false);
    const short = glb({ asset: { version: '2.0' } });
    new DataView(short).setUint32(8, 4, true);
    expect(checkBytes(short, 1000).ok).toBe(false);
  });

  it('G28 review 1: a second JSON chunk (the one the loader would read) or a chunk past the end is refused', () => {
    const first = glb({ asset: { version: '2.0' } });
    const evil = new TextEncoder().encode(JSON.stringify({ asset: { version: '2.0' }, images: [{ uri: 'https://elsewhere.invalid/i.png' }] }).padEnd(80, ' '));
    const two = new ArrayBuffer(first.byteLength + 8 + evil.length);
    new Uint8Array(two).set(new Uint8Array(first));
    const v = new DataView(two);
    v.setUint32(8, two.byteLength, true);
    v.setUint32(first.byteLength, evil.length, true); v.setUint32(first.byteLength + 4, 0x4e4f534a, true);
    new Uint8Array(two, first.byteLength + 8).set(evil);
    const r = checkBytes(two, 1000);
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.why).toMatch(/more than one description/);
    const over = new ArrayBuffer(first.byteLength + 8);
    new Uint8Array(over).set(new Uint8Array(first));
    const o = new DataView(over);
    o.setUint32(8, over.byteLength, true); o.setUint32(first.byteLength, 400, true); o.setUint32(first.byteLength + 4, 0x004e4942, true);
    expect(checkBytes(over, 1000).ok).toBe(false);
    const bin = new ArrayBuffer(first.byteLength + 12);
    new Uint8Array(bin).set(new Uint8Array(first));
    const b = new DataView(bin);
    b.setUint32(8, bin.byteLength, true); b.setUint32(first.byteLength, 4, true); b.setUint32(first.byteLength + 4, 0x004e4942, true);
    expect(checkBytes(bin, 1000).ok).toBe(true);
  });
});
