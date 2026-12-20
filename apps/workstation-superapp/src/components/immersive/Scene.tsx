import React, { useEffect, useRef, useState } from 'react';
import { SceneTextEquivalent, sceneOrder } from './SceneTextEquivalent';

//  W1918 (P6.9 clause 1) - THE SCENE MODULE, shared by every immersive scene (the articulation views, the memory palace;
//  W1919's historical scenes reuse it). It draws a scene description - its objects, their labels and its camera stops -
//  in three ways, and the last two are ALWAYS drawn:
//  1. a 3D view in WebGL, offered only where the browser has WebGL and drawn only when the learner asks for it (three,
//     loaded on demand); the canvas is hidden from a screen reader, which reads the text equivalent instead;
//  2. a FLAT VIEW, an SVG of the same objects, always drawn (with WebGL or without it);
//  3. a TEXT EQUIVALENT (SceneTextEquivalent): every object as an ordered list the keyboard walks (Tab, the arrow keys,
//     Enter), each with its label and what it says.
//  Choosing an item in any view moves the 3D view's camera to its stop and marks it in the flat view. A reduced-motion
//  preference is honoured: the camera moves at once and nothing animates. This module never asks for a microphone, a
//  camera or a motion sensor, and records nothing. Every colour comes from the app's own palette classes.
//  W1919 (P6.9 clause 2; merged round G53) - a scene may carry a NARRATIVE (the historical settings and the virtual
//  mosque): paragraphs read in order in the text equivalent, each with its source (the register row and where in it).
//  The page passes only a narrative the server served as a scholar approved it; a scene withheld says why instead
//  (narrativeWithheld), and no narrative is ever drawn in its place.
export type SceneObject = {
  id: string;
  label: string;                      // what the text equivalent and the flat view call it
  says?: string;                      // what it says, after its label
  kind: 'region' | 'point' | 'room' | 'locus';
  flat: { x: number; y: number; rx?: number; ry?: number; w?: number; h?: number };
  at: [number, number, number];       // where it is in the 3D view
  emphasis?: boolean;                 // drawn stronger (the letter's own point, a place holding a passage)
};
export type SceneDescription = {
  id: string;
  title: string;
  summary: string;
  objects: SceneObject[];
  stops: string[];                    // the camera stops: object ids, in the order a walk visits them
  outline?: string;                   // an SVG path drawn behind the flat view (the placeholder figure's outline)
  viewBox?: string;
  label?: string | null;              // a label the scene must carry (the placeholder figure's)
  narrative?: NarrativeParagraph[];   // W1919 - read in order, each paragraph with its source
  narrativeWithheld?: string | null;  // W1919 - why no narrative is shown (the server's words)
};
export type NarrativeParagraph = { text: string; source: string; at: string };

/** Whether this browser can draw WebGL. Never throws; false where WebGL is not defined at all. */
export function webglAvailable(): boolean {
  try {
    if (typeof window === 'undefined' || typeof (window as unknown as { WebGLRenderingContext?: unknown }).WebGLRenderingContext === 'undefined') return false;
    const c = document.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl'));
  } catch {
    return false;
  }
}

/** Whether the learner asked their system to reduce motion. */
export function prefersReducedMotion(): boolean {
  try {
    return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  } catch {
    return false;
  }
}

const FlatView: React.FC<{ scene: SceneDescription; selected: string | null; onSelect: (id: string) => void }> = ({ scene, selected, onSelect }) => (
  <svg data-testid="scene-flat" role="img" aria-label={`${scene.title}: flat view`} viewBox={scene.viewBox ?? '0 0 200 160'}
    className="w-full max-w-md h-auto border border-slate-800 rounded text-slate-600">
    <title>{`${scene.title}: flat view`}</title>
    {scene.outline && <path d={scene.outline} fill="none" stroke="currentColor" strokeWidth={1.5} aria-hidden="true" />}
    {scene.objects.map(o => {
      const on = o.id === selected;
      const tone = on ? 'text-amber-300' : o.emphasis ? 'text-amber-400' : 'text-slate-500';
      const common = { 'data-object': o.id, onClick: () => onSelect(o.id), className: tone };
      if (o.kind === 'region') {
        return (<ellipse key={o.id} {...common} cx={o.flat.x} cy={o.flat.y} rx={o.flat.rx ?? 10} ry={o.flat.ry ?? 10}
          fill="none" stroke="currentColor" strokeDasharray="3 2" strokeWidth={on ? 2 : 1}><title>{o.label}</title></ellipse>);
      }
      if (o.kind === 'room') {
        return (<rect key={o.id} {...common} x={o.flat.x} y={o.flat.y} width={o.flat.w ?? 40} height={o.flat.h ?? 40}
          fill="none" stroke="currentColor" strokeWidth={on ? 2 : 1}><title>{o.label}</title></rect>);
      }
      return (<circle key={o.id} {...common} cx={o.flat.x} cy={o.flat.y} r={on ? 5 : o.emphasis ? 4 : 3}
        fill="currentColor"><title>{o.label}</title></circle>);
    })}
  </svg>
);

type Three = typeof import('three');

//  The 3D view: the scene's objects as simple shapes (the placeholder model is authored here, in code), its colours read
//  from the app's palette classes, the camera moved to the chosen object's stop - at once when motion is reduced.
const ThreeView: React.FC<{ scene: SceneDescription; selected: string | null; reduced: boolean }> = ({ scene, selected, reduced }) => {
  const host = useRef<HTMLDivElement>(null);
  const aim = useRef<(id: string | null) => void>(() => undefined);
  const [failed, setFailed] = useState('');
  useEffect(() => {
    let gone = false;
    let stop = () => undefined as void;
    import('three').then((T: Three) => {
      const el = host.current;
      if (gone || !el) return;
      const tone = (cls: string) => {
        const s = document.createElement('span');
        s.className = cls;
        el.appendChild(s);
        const c = getComputedStyle(s).color;
        el.removeChild(s);
        return c ? new T.Color(c) : new T.Color();
      };
      const w = Math.max(240, el.clientWidth || 320);
      const h = 220;
      const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
      renderer.setSize(w, h);
      renderer.domElement.setAttribute('aria-hidden', 'true');
      el.appendChild(renderer.domElement);
      const world = new T.Scene();
      const camera = new T.PerspectiveCamera(45, w / h, 0.1, 100);
      camera.position.set(0, 2, 9);
      const dim = tone('text-slate-500');
      const strong = tone('text-amber-400');
      const chosen = tone('text-amber-300');
      const meshes = new Map<string, import('three').Mesh>();
      for (const o of scene.objects) {
        const geo = o.kind === 'room' ? new T.BoxGeometry(2.2, 1.2, 5.5)
          : o.kind === 'region' ? new T.SphereGeometry(0.9, 16, 12) : new T.SphereGeometry(o.emphasis ? 0.22 : 0.16, 16, 12);
        const mat = new T.MeshBasicMaterial({ color: o.emphasis ? strong : dim, wireframe: o.kind === 'room' || o.kind === 'region' });
        const m = new T.Mesh(geo, mat);
        m.position.set(...o.at);
        if (o.kind === 'region') m.scale.set(1.6, 0.8, 0.8);
        world.add(m);
        meshes.set(o.id, m);
      }
      const draw = () => renderer.render(world, camera);
      let frame = 0;
      aim.current = (id: string | null) => {
        meshes.forEach((m, k) => ((m.material as import('three').MeshBasicMaterial).color = k === id ? chosen
          : (scene.objects.find(o => o.id === k)?.emphasis ? strong : dim)));
        const o = scene.objects.find(x => x.id === id);
        const to = o ? new T.Vector3(o.at[0], o.at[1] + 1.2, o.at[2] + 4.5) : new T.Vector3(0, 2, 9);
        const look = o ? new T.Vector3(...o.at) : new T.Vector3(0, 0, 0);
        cancelAnimationFrame(frame);
        if (reduced) { camera.position.copy(to); camera.lookAt(look); draw(); return; }
        const from = camera.position.clone();
        const t0 = performance.now();
        const step = (t: number) => {
          const k = Math.min(1, (t - t0) / 600);
          camera.position.lerpVectors(from, to, k);
          camera.lookAt(look);
          draw();
          if (k < 1) frame = requestAnimationFrame(step);
        };
        frame = requestAnimationFrame(step);
      };
      aim.current(selected);
      stop = () => {
        cancelAnimationFrame(frame);
        meshes.forEach(m => { m.geometry.dispose(); (m.material as import('three').Material).dispose(); });
        renderer.dispose();
        if (renderer.domElement.parentNode === el) el.removeChild(renderer.domElement);
      };
    }).catch(e => { if (!gone) setFailed(String((e as Error)?.message ?? e)); });
    return () => { gone = true; stop(); aim.current = () => undefined; };
    // the view is built once per scene and motion setting; a choice only moves its camera (below)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scene, reduced]);
  useEffect(() => { aim.current(selected); }, [selected]);
  return (
    <div data-testid="scene-3d" className="rounded border border-slate-800">
      <div ref={host} />
      {failed && <p data-testid="scene-3d-failed" className="text-[10px] text-slate-400">The 3D view could not be drawn ({failed}); the flat view and the text equivalent below show the same scene.</p>}
    </div>
  );
};

export const Scene: React.FC<{
  scene: SceneDescription; selected?: string | null; onSelect?: (id: string) => void; children?: React.ReactNode;
}> = ({ scene, selected, onSelect, children }) => {
  const [own, setOwn] = useState<string | null>(null);
  const [gl] = useState(webglAvailable);
  const [reduced] = useState(prefersReducedMotion);
  const [show3d, setShow3d] = useState(false);
  const current = selected === undefined ? own : selected;
  const choose = (id: string) => { setOwn(id); onSelect?.(id); };
  const order = sceneOrder(scene);
  return (
    <section data-testid="scene" data-scene={scene.id} data-motion={reduced ? 'reduced' : 'full'} aria-label={scene.title}
      className="space-y-2 p-2 rounded border border-slate-800">
      <h5 className="text-[10px] font-bold text-slate-200">{scene.title}</h5>
      <p className="text-[10px] text-slate-400">{scene.summary}</p>
      {scene.label && <p data-testid="scene-placeholder-label" className="text-[9px] font-bold text-amber-300">{scene.label}</p>}
      {gl ? (
        <button type="button" data-testid="scene-show-3d" aria-pressed={show3d} onClick={() => setShow3d(v => !v)}
          className="text-[10px] underline text-slate-300">{show3d ? 'Hide the 3D view' : 'Show the 3D view'}</button>
      ) : (
        <p data-testid="scene-no-webgl" className="text-[9px] text-slate-500">This browser offers no 3D view (WebGL), so the flat view and the text equivalent show the scene.</p>
      )}
      {gl && show3d && <ThreeView scene={scene} selected={current} reduced={reduced} />}
      <FlatView scene={scene} selected={current} onSelect={choose} />
      <SceneTextEquivalent scene={scene} selected={current} onSelect={choose} />
      {children}
      <p className="sr-only">{order.length} item(s) in this scene.</p>
    </section>
  );
};

export default Scene;
