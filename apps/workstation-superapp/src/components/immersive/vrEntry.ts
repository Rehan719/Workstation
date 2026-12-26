// G158 (FU-2733; P9.12 clause 3) - THE VR ENTRY: an immersive session that draws one listed model, started and ended by
// the person. The viewer (ModelViewer.tsx) offers it only where navigator.xr says a session is supported, and hands it a
// model already checked by modelGuard.ts; nothing is read or fetched here. In the headset the person sees the model, a
// numbered mark on each annotated part, the parts and their SOP titles as text, and the label "simulated, not training
// certification" with the model's own label (made up, review 1), which stays in the scene for as long as the session lasts. Nothing moves by itself. It is a scene of
// its own and never an overlay on a real procedure: the only session asked for is 'immersive-vr', no camera or
// passthrough feature is asked for, and nothing about the person is read or kept.
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';

type Three = typeof import('three');
export interface VrSession { end: () => Promise<void>; addEventListener: (type: 'end', done: () => void) => void; enabledFeatures?: readonly string[] }
export interface VrSystem {
  isSessionSupported?: (mode: string) => Promise<boolean>;
  requestSession?: (mode: string, init?: { optionalFeatures?: string[] }) => Promise<VrSession>;
}
export interface VrPart { label: string; sop: string }
export interface VrModel { T: Three; gltf: GLTF }

/** What the headset draws beside the model: each part numbered, with the SOP record it is linked to. */
export function partLines(parts: VrPart[]): string[] {
  return parts.map((p, i) => `${i + 1}. ${p.label}: ${p.sop}`);
}

/** A colour of the app's own palette, read from one of its classes. */
export function tone(cls: string, part: 'color' | 'backgroundColor'): string {
  const s = document.createElement('span');
  s.className = cls;
  document.body.appendChild(s);
  const c = getComputedStyle(s)[part];
  document.body.removeChild(s);
  return c;
}

/** Lines of text on a flat plate; the plate's name is its words, so what is drawn can be read from the scene. */
function plate(T: Three, lines: string[], wide: number): import('three').Mesh {
  const c = document.createElement('canvas');
  const line = 44;
  c.width = 1024;
  c.height = line * (lines.length + 1);
  const g = c.getContext('2d');
  if (g) {
    g.fillStyle = tone('bg-surface', 'backgroundColor') || 'black';
    g.fillRect(0, 0, c.width, c.height);
    g.fillStyle = tone('text-ink', 'color') || 'white';
    g.font = '32px sans-serif';
    g.textBaseline = 'middle';
    lines.forEach((t, i) => g.fillText(t, 24, line * (i + 1), c.width - 48));
  }
  const m = new T.Mesh(new T.PlaneGeometry(wide, (wide * c.height) / c.width), new T.MeshBasicMaterial({ map: new T.CanvasTexture(c) }));
  m.name = lines.join('\n');
  return m;
}

/** The scene a headset draws: the model before the person at its own size, its label, its parts and their marks. */
export function vrWorld({ T, gltf }: VrModel, parts: VrPart[], label: string, floor: boolean, made = ''): import('three').Scene {
  const world = new T.Scene();
  const all = new T.Group();
  all.position.set(0, floor ? 0 : -1.6, -1.8);        // without a floor to stand on, the origin is at the eyes
  const sun = new T.DirectionalLight(0xffffff, 2);
  sun.position.set(1, 3, 2);
  world.add(new T.AmbientLight(0xffffff, 1.2), sun, all);
  all.add(gltf.scene);
  gltf.scene.updateMatrixWorld(true);
  const words = plate(T, [`This scene is ${label}.`], 1.6);
  words.position.set(0, 1.9, -0.4);
  if (made) {
    const whose = plate(T, made.split('; '), 1.6);
    whose.position.set(0, 1.7, -0.4);
    all.add(whose);
  }
  const list = plate(T, partLines(parts), 1.2);
  list.position.set(1.7, 1.3, 0.2);
  list.rotation.y = -0.6;
  all.add(words, list);
  parts.forEach((_, i) => {
    const node = gltf.scene.getObjectByName(`part-${i}`);
    if (!node) return;
    const box = new T.Box3().setFromObject(node);
    const mark = plate(T, [String(i + 1)], 0.5);
    mark.scale.setScalar(0.4);
    mark.position.set((box.min.x + box.max.x) / 2, box.max.y + 0.06, box.max.z).sub(all.position);
    all.add(mark);
  });
  return world;
}

/** Starts the session on the person's act (a click), draws until it ends, and says when it has ended, however it ended. */
export async function enterVr(xr: VrSystem, read: () => Promise<VrModel>, parts: VrPart[], label: string,
  ended: () => void, made = ''): Promise<() => Promise<void>> {
  if (typeof xr.requestSession !== 'function') throw new Error('this browser cannot start a VR session');
  const session = await xr.requestSession('immersive-vr', { optionalFeatures: ['local-floor'] });
  let over = false;
  let stop = () => undefined as void;
  session.addEventListener('end', () => { over = true; stop(); ended(); });
  const end = async () => { if (!over) await session.end(); };
  try {
    const model = await read();
    if (over) return end;
    const { T } = model;
    const floor = (session.enabledFeatures ?? []).includes('local-floor');
    const world = vrWorld(model, parts, label, floor, made);
    const camera = new T.PerspectiveCamera(70, 1, 0.05, 50);
    const renderer = new T.WebGLRenderer({ antialias: true });
    stop = () => { renderer.setAnimationLoop(null); renderer.xr.enabled = false; renderer.dispose(); };
    renderer.xr.enabled = true;
    renderer.xr.setReferenceSpaceType(floor ? 'local-floor' : 'local');
    await renderer.xr.setSession(session as unknown as Parameters<typeof renderer.xr.setSession>[0]);
    if (!over) renderer.setAnimationLoop(() => renderer.render(world, camera));
    return end;
  } catch (e) {
    await end();                                       // nothing to draw: the person is not left in an empty session
    throw e;
  }
}
