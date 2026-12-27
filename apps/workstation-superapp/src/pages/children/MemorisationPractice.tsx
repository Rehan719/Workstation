import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ChildrenToolScreen, readTool, Screened, useTool } from './ChildrenToolScreen';
import { PinnedTextNote } from '../../components/qep/PinnedTextNote';
import { passageWords } from '../../components/qep/ArabicLabel';   // F02 (W1971) - the passage named by its numbers
import { ScreenFontNote } from '../../components/qep/ScreenFontNote';   // G184
import { VerseText } from '../../components/qep/VerseText';

// W1813 (P5.21 clause 4) - memorisation practice's screen, held behind the gate (ChildrenToolScreen). Open, it draws
// the verse's first word as the route fetched it, the route's own wording and buttons, and the edition the route
// names; the next word and the whole verse only when the adult asks. The verse is chosen by the adult in the address
// (?surah=&ayah=). Nothing listens and nothing is sent about the child.
// F02 (W1971; the row W1809 found) - the verse is aria-hidden, so a screen reader's synthesised voice never reads the
// Arabic; just before it a label names the passage by its numbers, and says, in the pack's words (its last wording line,
// which the scholar and the safeguarding review read and sign off with the pack), that no recitation is offered here.
interface Practice extends Screened {
  ref: string; shown: string; hidden_words: number; text?: string; source: string; edition: string; credit?: string; edition_note?: string;
}
interface Next { word?: string | null; position?: number }

const ROUTE = '/api/v1/qep/children/memorisation';

export const MemorisationPractice: React.FC = () => {
  const [q] = useSearchParams();
  const surah = Number(q.get('surah') || 1);
  const ayah = Number(q.get('ayah') || 1);
  const [read] = useTool<Practice>(`${ROUTE}/${surah}/${ayah}`);
  const [more, setMore] = useState<string[]>([]);
  const [whole, setWhole] = useState<string | null>(null);
  const [said, setSaid] = useState('');

  const next = async (p: Practice) => {
    const shownWords = p.shown.split(/\s+/).filter(Boolean).length + more.length;
    const r = await readTool<Next>(`${ROUTE}/${surah}/${ayah}/next?after_words=${shownWords}`);
    if (r.state === 'open' && r.body.word) { setMore(m => [...m, String(r.body.word)]); setSaid(''); }
    else setSaid(r.state === 'held' || r.state === 'refused' ? r.said : '');
  };
  const reveal = async () => {
    const r = await readTool<Practice>(`${ROUTE}/${surah}/${ayah}?reveal=true`);
    if (r.state === 'open') { setWhole(r.body.text ?? null); setSaid(''); }
    else setSaid(r.state === 'held' || r.state === 'refused' ? r.said : '');
  };

  return (
    <ChildrenToolScreen read={read}>
      {(p) => {
        const w = p.screen.wording;
        return (<>
          <p data-testid="memorisation-say" className="text-sm text-ink">{w[0]}</p>
          <p className="text-xs text-ink-muted">{w[1]}</p>
          <span className="sr-only" data-testid="arabic-label">{`${passageWords(p.ref)}: ${w[5]}`}</span>
          <p data-testid="memorisation-shown" aria-hidden="true" lang="ar" dir="rtl" className="text-2xl text-white leading-verse font-arabic verse-text">
            <VerseText text={whole ?? [p.shown, ...more].join(' ')} />
          </p>
          <div className="flex gap-2">
            <button type="button" onClick={() => { void next(p); }} disabled={whole !== null}
              className="text-xs text-accent font-bold underline">{w[2]}</button>
            <button type="button" onClick={() => { void reveal(); }}
              className="text-xs text-accent font-bold underline">{w[3]}</button>
          </div>
          {said && <p role="alert" data-testid="memorisation-refused" className="text-xs text-danger">{said}</p>}
          <p data-testid="memorisation-source" className="text-xs text-ink-muted">{w[4]} {p.source} ({p.edition})</p>
          <PinnedTextNote answer={p} credit link={false} />{/* G184 */}
          <ScreenFontNote />
        </>);
      }}
    </ChildrenToolScreen>
  );
};
