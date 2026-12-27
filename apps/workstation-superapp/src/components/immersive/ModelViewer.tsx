import React, { useEffect, useRef, useState } from 'react';
import { Scene, SceneDescription, webglAvailable } from './Scene';
import { checkBytes, checkRow, MANIFEST, ModelRow } from './modelGuard';
import { enterVr, tone, VrModel, VrPart, VrSystem } from './vrEntry';

//  W2212 (merged round G28 (R07); P9.12) - A 3D VIEWER FOR EQUIPMENT AND PROCEDURES, a neutral component (QEP's W1918
//  may reuse it). It draws only a model docs/MODELS.json lists (modelGuard.ts checks the row and, for a file, its bytes:
//  local, licensed or authored, a SOURCES.json row, bounded, self-contained; a model is parsed as data, never run), with
//  annotations each linked to an SOP record. No model of real equipment is supplied (FU-2217, the Owner's), so it draws
//  the practice model this project makes itself (scripts/make_practice_model.py), labelled as made up, or the placeholder
//  - simple shapes authored here, row equipment-placeholder-model - through the scene module (a 3D view where WebGL is,
//  the flat view and the text equivalent always). A model's parts are ALWAYS listed as text beside it, each with its SOP
//  and its mark on the model; where WebGL is absent, the list is the 2D fallback. The scene is labelled "simulated, not
//  training certification". A VR control is shown only where navigator.xr says an immersive session is supported: it
//  starts a session drawing the model (vrEntry.ts), and the person ends it, here or in the headset; there is no AR
//  overlay on a real procedure. Nothing is fetched from outside the platform. Semantic tokens only: reads in light and
//  in dark.
export interface Annotation { id: string; label: string; sop_record_id: string | null; sop_title: string; sop_text?: string }

export const SIMULATED = 'simulated, not training certification';
export const VR_NO_FILE = 'This placeholder is drawn in code and has no model file, so there is nothing to draw in VR; nothing was entered.';
export const VR_ON = 'The VR session is running on your headset. End it here, or with the headset\u2019s own menu.';
export const VR_OVER = 'The VR session has ended.';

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

/** A listed model, read from the platform and checked before anything parses it. Throws the reason it was refused. */
async function readModel(row: ModelRow): Promise<VrModel> {
  const res = await fetch(row.path as string, { credentials: 'same-origin' });
  if (!res.ok) throw new Error(`the platform answered ${res.status}`);
  const buf = await res.arrayBuffer();
  const v = checkBytes(buf, manifest.max_bytes);
  if (!v.ok) throw new Error(v.why);
  const T = await import('three');
  const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js');
  return new Promise((done, no) => new GLTFLoader().parse(buf, '', gltf => done({ T, gltf }),
    () => no(new Error('refused: the file could not be read as a model'))));
}

const reason = (e: unknown) => String((e as Error)?.message ?? e);

const GlbView: React.FC<{ row: ModelRow; parts: number; chosen: number }> = ({ row, parts, chosen }) => {
  const host = useRef<HTMLDivElement>(null);
  const mark = useRef<(i: number) => void>(() => undefined);
  const [said, setSaid] = useState('');
  useEffect(() => {
    let gone = false;
    let stop = () => undefined as void;
    readModel(row).then(({ T, gltf }) => {
      const el = host.current;
      if (gone || !el) return;
      const w = Math.max(240, el.clientWidth || 320);
      const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
      renderer.setSize(w, 220);
      renderer.domElement.setAttribute('aria-hidden', 'true');
      el.appendChild(renderer.domElement);
      const world = new T.Scene();
      const sun = new T.DirectionalLight(0xffffff, 2);
      sun.position.set(1, 3, 2);
      world.add(new T.AmbientLight(0xffffff, 1.2), sun, gltf.scene);
      gltf.scene.updateMatrixWorld(true);
      const box = new T.Box3().setFromObject(gltf.scene);
      const mid = box.getCenter(new T.Vector3());
      const far = Math.max(0.1, box.getSize(new T.Vector3()).length());
      const camera = new T.PerspectiveCamera(45, w / 220, far / 100, far * 10);
      camera.position.set(mid.x, mid.y + far * 0.45, mid.z + far * 1.05);
      camera.lookAt(mid);
      const dim = new T.Color(tone('text-ink', 'color') || 'black');
      const strong = new T.Color(tone('text-accent', 'color') || 'red');
      const marks: import('three').Mesh[] = [];
      for (let i = 0; i < parts; i += 1) {              // a mark over each part the list names, where the model has it
        const node = gltf.scene.getObjectByName(`part-${i}`);
        if (!node) continue;
        const b = new T.Box3().setFromObject(node);
        const m = new T.Mesh(new T.SphereGeometry(far * 0.014, 12, 8), new T.MeshBasicMaterial());
        m.position.set((b.min.x + b.max.x) / 2, b.max.y + far * 0.03, b.max.z);
        m.userData.part = i;
        world.add(m);
        marks.push(m);
      }
      mark.current = (at: number) => {
        marks.forEach(m => {
          (m.material as import('three').MeshBasicMaterial).color = m.userData.part === at ? strong : dim;
          m.scale.setScalar(m.userData.part === at ? 2 : 1);
        });
        renderer.render(world, camera);
      };
      mark.current(-1);
      stop = () => { renderer.dispose(); if (renderer.domElement.parentNode === el) el.removeChild(renderer.domElement); };
    }).catch(e => { if (!gone) setSaid(`The model could not be read (${reason(e)}). Its parts are listed below.`); });
    return () => { gone = true; stop(); mark.current = () => undefined; };
  }, [row, parts]);
  useEffect(() => { mark.current(chosen); }, [chosen]);
  return <div data-testid="model-glb"><div ref={host} />{said && <p role="status" className={small}>{said}</p>}</div>;
};

const sopOf = (a: Annotation) => (a.sop_record_id ? a.sop_title : 'no SOP record linked');

export const ModelViewer: React.FC<{ modelId: string; annotations: Annotation[] }> = ({ modelId, annotations }) => {
  const verdict = checkRow(manifest, modelId);
  const [gl] = useState(webglAvailable);
  const [xr, setXr] = useState(false);
  const [xrSaid, setXrSaid] = useState('');
  const [inVr, setInVr] = useState<'no' | 'starting' | 'yes'>('no');
  const [chosen, setChosen] = useState(-1);
  const leave = useRef<() => Promise<void>>(async () => undefined);
  const gone = useRef(false);
  const xrSystem = () => (typeof navigator !== 'undefined' ? (navigator as unknown as { xr?: VrSystem }).xr : undefined);
  useEffect(() => {
    gone.current = false;
    const sys = xrSystem();
    if (typeof sys?.isSessionSupported === 'function') {
      sys.isSessionSupported('immersive-vr').then(ok => { if (!gone.current) setXr(ok === true); }).catch(xrNotKnown);
    }
    return () => { gone.current = true; leave.current().catch(xrNotKnown); };   // leaving the page ends the session
  }, []);
  if (!verdict.ok) return <p role="alert" data-testid="model-refused" className="text-xs text-danger">{verdict.why}</p>;
  const row = verdict.row;
  const enter = async () => {
    const sys = xrSystem();
    if (row.kind !== 'glb') { setXrSaid(VR_NO_FILE); return; }
    if (!sys || inVr !== 'no') return;
    setInVr('starting');
    setXrSaid('');
    let over = false;
    const parts: VrPart[] = annotations.map(a => ({ label: a.label, sop: sopOf(a) }));
    try {
      const end = await enterVr(sys, () => readModel(row), parts, SIMULATED, () => {
        over = true;
        leave.current = async () => undefined;
        if (!gone.current) { setInVr('no'); setXrSaid(VR_OVER); }
      }, row.label ?? '');
      if (over) return;
      if (gone.current) { await end(); return; }
      leave.current = end;
      setInVr('yes');
      setXrSaid(VR_ON);
    } catch (e) {
      if (!gone.current) { setInVr('no'); setXrSaid(`VR was not entered (${reason(e)}).`); }
    }
  };
  const exit = () => { leave.current().catch(e => setXrSaid(`The VR session could not be ended here (${reason(e)}); end it with the headset\u2019s own menu.`)); };
  return (
    <section data-testid="model-viewer" aria-label="Equipment and procedures" className="space-y-2">
      <p data-testid="model-simulated" className="text-xs font-bold text-accent-2">This scene is {SIMULATED}.</p>
      {row.kind === 'glb' && row.label && <p data-testid="model-label" className={small}>{row.label}</p>}
      {xr && inVr !== 'yes' && (
        <button type="button" data-testid="model-enter-vr" className="text-xs font-bold text-accent underline"
          disabled={inVr === 'starting'} onClick={enter}>Enter VR ({SIMULATED})</button>
      )}
      {inVr === 'yes' && (
        <button type="button" data-testid="model-exit-vr" className="text-xs font-bold text-accent underline" onClick={exit}>End VR</button>
      )}
      {xrSaid && <p role="status" data-testid="model-vr-said" className={small}>{xrSaid}</p>}
      {row.kind === 'glb' && gl ? <GlbView row={row} parts={annotations.length} chosen={chosen} /> : null}
      {row.kind === 'placeholder' && <Scene scene={placeholderScene(row, annotations)} />}
      {row.kind === 'glb' && gl && (
        <ol data-testid="model-parts" aria-label="The model’s parts and their SOPs" className="space-y-1">
          {annotations.map((a, i) => (
            <li key={a.id} className="text-xs text-ink">
              <button type="button" aria-pressed={chosen === i} className={`text-left underline ${chosen === i ? 'text-accent font-bold' : 'text-ink'}`}
                onClick={() => setChosen(c => (c === i ? -1 : i))}>{i + 1}. {a.label}: {sopOf(a)}</button>
              {a.sop_text ? <span className="block text-ink-muted">{a.sop_text}</span> : null}
            </li>
          ))}
        </ol>
      )}
      {!gl && (
        <div data-testid="model-fallback" className="space-y-1">
          <p className={small}>This browser offers no 3D view (WebGL): each part and its SOP, as text.</p>
          <ol className="space-y-1">
            {annotations.map(a => (
              <li key={a.id} className="text-xs text-ink">{a.label}: {sopOf(a)}
                {a.sop_text ? <span className="block text-ink-muted">{a.sop_text}</span> : null}</li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
};

export default ModelViewer;
