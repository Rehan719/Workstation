import React, { useState } from 'react';
import { ChildrenToolScreen, Screened, useTool } from './ChildrenToolScreen';

// W1813 (P5.21 clause 4) - private written reflection, its screen held behind the gate. Open, it draws one prompt at a
// time in the exact words a scholar approved, as the route gave them, the route's own wording, and a space to write
// in. What is written stays in this page: nothing here sends it, and no route takes it.
interface Prompts extends Screened {
  prompts: { content_key: string; text: string }[]; not_shown: number; not_shown_basis: string;
}

export const PrivateReflection: React.FC = () => {
  const [read] = useTool<Prompts>('/api/v1/qep/children/reflection/prompts');
  const [at, setAt] = useState(0);
  const [written, setWritten] = useState('');
  return (
    <ChildrenToolScreen read={read}>
      {(p) => {
        const w = p.screen.wording;
        const prompt = p.prompts[at % Math.max(p.prompts.length, 1)];
        return (<>
          {prompt
            ? <p data-testid="reflection-prompt" className="text-sm text-ink">{prompt.text}</p>
            : <p data-testid="reflection-none" className="text-xs text-ink-muted">{p.not_shown_basis}</p>}
          <p className="text-xs text-ink-secondary">{w[0]}</p>
          <textarea aria-label={w[0]} value={written} onChange={e => setWritten(e.target.value)} rows={4}
            className="w-full bg-overlay border border-subtle rounded-lg px-3 py-2 text-xs text-ink" />
          <p className="text-xs text-ink-muted">{w[1]}</p>
          {p.prompts.length > 1 && (
            <button type="button" aria-label={`${at % p.prompts.length + 2} / ${p.prompts.length}`}
              onClick={() => { setAt(a => a + 1); setWritten(''); }} className="text-xs text-accent font-bold">→</button>
          )}
        </>);
      }}
    </ChildrenToolScreen>
  );
};
