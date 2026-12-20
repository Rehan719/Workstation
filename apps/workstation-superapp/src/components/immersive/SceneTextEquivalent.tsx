import React, { useRef } from 'react';
import type { SceneDescription } from './Scene';

//  W1918 (P6.9 clause 1) - A SCENE'S TEXT EQUIVALENT: every object of the scene, in the scene's own order (its camera
//  stops first, then any object no stop names), as an ordered list the keyboard walks. Each item is a button, so Tab
//  reaches every one; the arrow keys move to the next or the previous item (Home and End to the first and the last);
//  Enter or Space chooses it, and the scene's views follow. The chosen item is said in a polite live region. Nothing
//  here moves: it is the same list with reduced motion or without it.
//  W1919 (P6.9 clause 2; merged round G53) - after the list, the scene's narrative (when the server served one as a
//  scholar approved it), paragraph by paragraph, each followed by its source; or, when it is withheld, the server's
//  sentence saying why. The narrative is never composed here.
export const SceneTextEquivalent: React.FC<{
  scene: SceneDescription; selected: string | null; onSelect: (id: string) => void;
}> = ({ scene, selected, onSelect }) => {
  const list = useRef<HTMLOListElement>(null);
  const order = sceneOrder(scene);
  const move = (e: React.KeyboardEvent<HTMLButtonElement>, i: number) => {
    const items = Array.from(list.current?.querySelectorAll<HTMLButtonElement>('button[data-scene-item]') ?? []);
    let next = -1;
    if (e.key === 'ArrowDown' || e.key === 'ArrowRight') next = Math.min(items.length - 1, i + 1);
    else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') next = Math.max(0, i - 1);
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = items.length - 1;
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(order[i].id); return; }
    if (next >= 0) { e.preventDefault(); items[next]?.focus(); }
  };
  const chosen = order.find(o => o.id === selected);
  return (
    <div data-testid="scene-text-equivalent" className="space-y-1">
      <p className="text-[9px] text-slate-500">Text equivalent: {order.length} item(s). Tab or the arrow keys move between them; Enter chooses one.</p>
      <ol ref={list} aria-label={`${scene.title}: text equivalent`} className="space-y-0.5">
        {order.map((o, i) => (
          <li key={o.id}>
            <button type="button" data-testid="scene-item" data-scene-item={o.id} aria-current={o.id === selected ? 'true' : undefined}
              onKeyDown={e => move(e, i)} onClick={() => onSelect(o.id)}
              className={`text-left text-[10px] underline-offset-2 hover:underline ${o.id === selected ? 'text-amber-300 font-bold' : 'text-slate-300'}`}>
              {i + 1}. {o.label}{o.says ? `: ${o.says}` : ''}
            </button>
          </li>
        ))}
      </ol>
      <p data-testid="scene-chosen" aria-live="polite" className="text-[10px] text-slate-400">
        {chosen ? `Chosen: ${chosen.label}${chosen.says ? `. ${chosen.says}` : ''}` : 'Nothing chosen yet.'}
      </p>
      {scene.narrative && scene.narrative.length > 0 && (
        <section data-testid="scene-narrative" aria-label={`${scene.title}: narrative`} className="space-y-1">
          {scene.narrative.map((n, i) => (
            <div key={`${n.source}-${i}`} data-testid="scene-narrative-paragraph">
              <p className="text-[10px] text-slate-200">{n.text}</p>
              <p data-testid="scene-narrative-source" className="text-[9px] text-slate-500">Source: {n.source}, {n.at}</p>
            </div>
          ))}
        </section>
      )}
      {(!scene.narrative || scene.narrative.length === 0) && scene.narrativeWithheld && (
        <p data-testid="scene-narrative-withheld" className="text-[10px] text-slate-400">{scene.narrativeWithheld}</p>
      )}
    </div>
  );
};

/** The scene's objects in its own order: each camera stop's object first, then any object no stop names. */
export function sceneOrder(scene: SceneDescription) {
  const byId = new Map(scene.objects.map(o => [o.id, o] as const));
  const first = scene.stops.map(s => byId.get(s)).filter((o): o is NonNullable<typeof o> => !!o);
  return [...first, ...scene.objects.filter(o => !scene.stops.includes(o.id))];
}

export default SceneTextEquivalent;
