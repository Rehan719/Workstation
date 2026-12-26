// G158 (FU-2733; P9.12 clauses 1 and 3) - the VR entry, driven with a stubbed navigator.xr and the practice model this
// project makes itself (public/models/practice-bench.glb, the real file read from the tree): the control starts an
// immersive session drawing that model, the label and each part's SOP in the scene, and the person ends it. Only the
// WebGL renderer is stood in (this test's browser has no graphics); three's scene and its glTF reader are the real ones.
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { readFileSync } from 'fs';
import { resolve } from 'path';
import React from 'react';
import type { Object3D, Scene } from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const drawn = vi.hoisted(() => ({ worlds: [] as unknown[], sessions: [] as unknown[], loops: [] as unknown[], disposed: 0 }));
vi.mock('three', async (real) => {
  const T = await real<typeof import('three')>();
  class WebGLRenderer {
    domElement = document.createElement('canvas');
    loop: (() => void) | null = null;
    xr = { enabled: false, setReferenceSpaceType: () => undefined, setSession: async (s: unknown) => { drawn.sessions.push(s); } };
    setSize() { return undefined; }
    setAnimationLoop(f: (() => void) | null) { this.loop = f; drawn.loops.push(f); if (f) f(); }
    render(w: unknown) { drawn.worlds.push(w); }
    dispose() { drawn.disposed += 1; }
  }
  return { ...T, WebGLRenderer };
});

import { ModelViewer, SIMULATED, VR_OVER } from './ModelViewer';
import { checkBytes, checkRow, MANIFEST } from './modelGuard';

const FILE = readFileSync(resolve(__dirname, '../../../public/models/practice-bench.glb'));
const bytes = () => { const b = new ArrayBuffer(FILE.byteLength); new Uint8Array(b).set(FILE); return b; };
const NOTES = [
  { id: 'bench', label: 'Made-up bench', sop_record_id: 'kr-aaaaaaaaaaaa', sop_title: 'Made-up opening SOP', sop_text: 'Made-up step one.' },
  { id: 'switch', label: 'Made-up switch', sop_record_id: null, sop_title: '' },
];

class Session {
  ended = 0;
  enabledFeatures = ['local-floor'];
  private done: (() => void)[] = [];
  addEventListener(_t: string, f: () => void) { this.done.push(f); }
  async end() { this.ended += 1; this.done.forEach(f => f()); }
}
let session: Session;
const asked = vi.fn();
let served: () => ArrayBuffer;

const names = (w: unknown) => { const out: string[] = []; (w as Scene).traverse((o: Object3D) => { if (o.name) out.push(o.name); }); return out; };
const open = async () => {
  render(<ModelViewer modelId="practice-bench" annotations={NOTES} />);
  fireEvent.click(await screen.findByTestId('model-enter-vr'));
};

describe('the VR entry (G158, FU-2733)', () => {
  beforeEach(() => {
    session = new Session();
    drawn.worlds.length = 0; drawn.sessions.length = 0; drawn.loops.length = 0; drawn.disposed = 0;
    asked.mockReset();
    served = bytes;
    vi.stubGlobal('navigator', { ...navigator, userAgent: 'made-up', xr: { isSessionSupported: async () => true,
      requestSession: async (...a: unknown[]) => { asked(...a); return session; } } });
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, arrayBuffer: async () => served() }) as unknown as Response));
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  it('G158 the practice model is a listed row, passes the byte check and says it is made up', () => {
    const v = checkRow(MANIFEST, 'practice-bench');
    expect(v.ok && v.row.bytes).toBe(FILE.byteLength);
    expect(checkBytes(bytes(), MANIFEST.max_bytes).ok).toBe(true);
    render(<ModelViewer modelId="practice-bench" annotations={NOTES} />);
    expect(screen.getByTestId('model-label').textContent).toMatch(/made-up practice model.*not real equipment/);
  });

  it('G158 the control starts an immersive session drawing the model, its parts and SOPs, and keeps the label', async () => {
    await open();
    await waitFor(() => expect(screen.getByTestId('model-exit-vr').textContent).toBe('End VR'));
    expect(asked).toHaveBeenCalledTimes(1);
    expect(asked.mock.calls[0]).toEqual(['immersive-vr', { optionalFeatures: ['local-floor'] }]);   // never 'immersive-ar'
    expect(drawn.sessions).toEqual([session]);
    const seen = names(drawn.worlds[drawn.worlds.length - 1]);
    for (let i = 0; i < 8; i += 1) expect(seen).toContain(`part-${i}`);
    expect(seen.join('\n')).toMatch(/made-up practice model/);     // review 1: labelled made up in the headset too
    expect(seen).toContain(`This scene is ${SIMULATED}.`);
    expect(seen).toContain('1. Made-up bench: Made-up opening SOP\n2. Made-up switch: no SOP record linked');
    expect(screen.getByTestId('model-simulated').textContent).toContain(SIMULATED);
    expect(session.ended).toBe(0);
  });

  it('G158 the person ends the session here, and drawing stops', async () => {
    await open();
    fireEvent.click(await screen.findByTestId('model-exit-vr'));
    await waitFor(() => expect(screen.getByTestId('model-vr-said').textContent).toBe(VR_OVER));
    expect(session.ended).toBe(1);
    expect(drawn.loops[drawn.loops.length - 1]).toBeNull();
    expect(drawn.disposed).toBe(1);
    expect(screen.getByTestId('model-enter-vr')).toBeTruthy();
  });

  it('G158 a session ended in the headset is said as ended here', async () => {
    await open();
    await screen.findByTestId('model-exit-vr');
    await act(async () => { await session.end(); });
    expect(screen.getByTestId('model-vr-said').textContent).toBe(VR_OVER);
    expect(screen.queryByTestId('model-exit-vr')).toBeNull();
  });

  it('G158 leaving the page ends the session', async () => {
    await open();
    await screen.findByTestId('model-exit-vr');
    cleanup();
    await waitFor(() => expect(session.ended).toBe(1));
  });

  it('G158 a file the check refuses is not drawn: the session is ended and the reason said', async () => {
    served = () => { const b = bytes(); new DataView(b).setUint32(0, 0x12345678, true); return b; };
    await open();
    await waitFor(() => expect(screen.getByTestId('model-vr-said').textContent).toMatch(/VR was not entered \(refused: the file is not a binary glTF 2.0\)/));
    expect(session.ended).toBe(1);
    expect(drawn.worlds.length).toBe(0);
    expect(screen.queryByTestId('model-exit-vr')).toBeNull();
  });

  it('G158 where WebGL draws, every part is a button beside the model, reached by the keyboard, that marks it', async () => {
    vi.stubGlobal('WebGLRenderingContext', function gl() { return undefined; });
    const real = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = (() => ({})) as unknown as typeof real;
    try {
      render(<ModelViewer modelId="practice-bench" annotations={NOTES} />);
      const parts = screen.getByTestId('model-parts');
      expect(parts.textContent).toContain('1. Made-up bench: Made-up opening SOP');
      expect(parts.textContent).toContain('Made-up step one.');
      await waitFor(() => expect(drawn.worlds.length).toBeGreaterThan(0));
      const big = () => { const out: number[] = []; (drawn.worlds[0] as Scene).traverse((o: Object3D) => { if (o.userData.part !== undefined && o.scale.x > 1) out.push(o.userData.part as number); }); return out; };
      expect(big()).toEqual([]);
      const b = screen.getByRole('button', { name: /2\. Made-up switch: no SOP record linked/ });
      b.focus();
      expect(document.activeElement).toBe(b);
      fireEvent.click(b);
      expect(b.getAttribute('aria-pressed')).toBe('true');
      await waitFor(() => expect(big()).toEqual([1]));
    } finally { HTMLCanvasElement.prototype.getContext = real; }
  });
});
