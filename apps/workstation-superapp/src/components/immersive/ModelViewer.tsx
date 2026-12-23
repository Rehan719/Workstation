import React, { useEffect, useRef, useState } from 'react';
import { Scene, SceneDescription, webglAvailable } from './Scene';
import { checkBytes, checkRow, MANIFEST, ModelRow } from './modelGuard';

//  W2212 (merged round G28 (R07); P9.12) - A 3D VIEWER FOR EQUIPMENT AND PROCEDURES, a neutral component (QEP's W1918
//  may reuse it). It draws only a model docs/MODELS.json lists (modelGuard.ts checks the row and, for a file, its bytes:
//  local, licensed or authored, a SOURCES.json row, bounded, self-contained; a model is parsed as data, never run), with
//  annotations each linked to an SOP record. No model is supplied (FU-2217; the Owner's E10: the labelled placeholder
//  stays), so the placeholder - simple shapes authored here, row equipment-placeholder-model - is drawn through the scene
//  module (a 3D view where WebGL is, the flat view and the text equivalent always). Where WebGL is absent, the 2D
//  fallback shows the SOP text of each annotation. The scene is labelled "simulated, not training certification". A VR
//  control is shown only where navigator.xr says an immersive session is supported; there is no AR overlay on a real
//  procedure. Nothing is fetched from outside the platform. Semantic tokens only: reads in light and in dark.
export interface Annotation { id: string; label: string; sop_record_id: string | null; sop_title: string; sop_text?: string }

export const SIMULATED = 'simulated, not training certification';
export const VR_SAID = 'VR entry is offered on this device. Drawing the scene in VR waits for a supplied model (FU-2217); nothing was entered.';

const manifest = MANIFEST;   // docs/MODELS.json, read by modelGuard.ts
const small = 'text-xs text-ink-muted leading-relaxed';
//  W959's rule: a silence is named with its reason. A browser that cannot say whether it supports an immersive
//  session is read as not supporting one: no VR control is drawn, and the 3D view is unchanged
const xrNotKnown = (): undefined => undefined;

/** The placeholder, authored in code: a bench, a machine and its controls, one object per annotation. */
export function placeholderScene(row: ModelRow, notes: Annotation[]): SceneDescription {
  const objects = notes.map((n, i) => ({
    id: n.id, label: n.label, says: n.sop_record_id ? `SOP: ${n.sop_title}` : 'no SOP record linked',
    kind: (i === 0 ? 'room' : 'point') as 'room' | 'point', emphasis: i > 0,
    flat: i === 0 ? { x: 20, y: 60, w: 160, h: 60 } : { x: 30 + ((i * 37) % 150), y: 50 + ((i * 23) % 60) },
    at: [((i % 4) - 1.5) * 1.6, 0, Math.floor(i / 4) * -1.2] as [number, number, number],
  }));
  return { id: `model-${row.id}`, title: 'Equipment and procedures', summary: `${row.label ?? row.id}. Each part names its SOP record.`,
    objects, stops: objects.map(o => o.id), viewBox: '0 0 200 160', label: row.label ?? null };
}

const GlbView: React.FC<{ row: ModelRow }> = ({ row }) => {
  const host = useRef<HTMLDivElement>(null);
  const [said, setSaid] = useState('');
  useEffect(() => {
    let gone = false;
    let stop = () => undefined as void;
    (async () => {
      const res = await fetch(row.path as string, { credentials: 'same-origin' });
      if (!res.ok) throw new Error(`the platform answered ${res.status}`);
      const buf = await res.arrayBuffer();
      const v = checkBytes(buf, manifest.max_bytes);
      if (!v.ok) { setSaid(v.why); return; }
      const T = await import('three');
      const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js');
      const el = host.current;
      if (gone || !el) return;
      new GLTFLoader().parse(buf, '', gltf => {
        if (gone) return;
        const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setSize(Math.max(240, el.clientWidth || 320), 220);
        renderer.domElement.setAttribute('aria-hidden', 'true');
        el.appendChild(renderer.domElement);
        const world = new T.Scene();
        world.add(new T.AmbientLight(0xffffff, 1));
        world.add(gltf.scene);
        const camera = new T.PerspectiveCamera(45, renderer.domElement.width / 220, 0.1, 100);
        camera.position.set(0, 1.5, 5);
        camera.lookAt(0, 0, 0);
        renderer.render(world, camera);
        stop = () => { renderer.dispose(); if (renderer.domElement.parentNode === el) el.removeChild(renderer.domElement); };
      }, () => setSaid('refused: the file could not be read as a model'));
    })().catch(e => { if (!gone) setSaid(`The model could not be read (${String((e as Error)?.message ?? e)}).`); });
    return () => { gone = true; stop(); };
  }, [row]);
  return <div data-testid="model-glb"><div ref={host} />{said && <p role="status" className={small}>{said}</p>}</div>;
};

export const ModelViewer: React.FC<{ modelId: string; annotations: Annotation[] }> = ({ modelId, annotations }) => {
  const verdict = checkRow(manifest, modelId);
  const [gl] = useState(webglAvailable);
  const [xr, setXr] = useState(false);
  const [xrSaid, setXrSaid] = useState('');
  useEffect(() => {
    let gone = false;
    const nav = (typeof navigator !== 'undefined' ? navigator : undefined) as (Navigator & { xr?: { isSessionSupported?: (m: string) => Promise<boolean> } }) | undefined;
    const ask = nav?.xr?.isSessionSupported;
    if (typeof ask === 'function') {
      ask.call(nav!.xr, 'immersive-vr').then(ok => { if (!gone) setXr(ok === true); }).catch(xrNotKnown);
    }
    return () => { gone = true; };
  }, []);
  if (!verdict.ok) return <p role="alert" data-testid="model-refused" className="text-xs text-danger">{verdict.why}</p>;
  const row = verdict.row;
  return (
    <section data-testid="model-viewer" aria-label="Equipment and procedures" className="space-y-2">
      <p data-testid="model-simulated" className="text-xs font-bold text-highlight">This scene is {SIMULATED}.</p>
      {xr && (
        <button type="button" data-testid="model-enter-vr" className="text-xs font-bold text-accent underline"
          onClick={() => setXrSaid(VR_SAID)}>Enter VR ({SIMULATED})</button>
      )}
      {xrSaid && <p role="status" className={small}>{xrSaid}</p>}
      {row.kind === 'glb' && gl ? <GlbView row={row} /> : null}
      {row.kind === 'placeholder' && <Scene scene={placeholderScene(row, annotations)} />}
      {!gl && (
        <div data-testid="model-fallback" className="space-y-1">
          <p className={small}>This browser offers no 3D view (WebGL): each part and its SOP, as text.</p>
          <ol className="space-y-1">
            {annotations.map(a => (
              <li key={a.id} className="text-xs text-ink">{a.label}: {a.sop_record_id ? a.sop_title : 'no SOP record linked'}
                {a.sop_text ? <span className="block text-ink-muted">{a.sop_text}</span> : null}</li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
};

export default ModelViewer;
