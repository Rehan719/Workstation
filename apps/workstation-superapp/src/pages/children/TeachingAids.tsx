import React from 'react';
import { useSearchParams } from 'react-router-dom';
import { ChildrenToolScreen, Screened, useTool } from './ChildrenToolScreen';
import { PinnedTextNote } from '../../components/qep/PinnedTextNote';
import { passageWords } from '../../components/qep/ArabicLabel';   // F02 (W1971) - the passage named by its numbers
import { ScreenFontNote } from '../../components/qep/ScreenFontNote';   // G184
import { VerseText } from '../../components/qep/VerseText';

// W1813 (P5.21 clause 4) - a teacher's sheet, its screen held behind the gate. Open, it draws the route's own sentences,
// each verse as the route fetched it (or its first word only, for recall practice), a verse that could not be fetched
// named as missing, and the edition the route names. The portion is the teacher's choice, in the address
// (?surah=&from=&to=&first_words=1).
// F02 (W1971; the row W1809 found) - each verse is aria-hidden, so a screen reader's synthesised voice never reads the
// Arabic; just before it a label names the passage by its numbers, and says, in the pack's words (the sheet's last
// sentence, which the scholar and the safeguarding review read and sign off with the pack), that no recitation is offered.
interface Sheet extends Screened {
  first_words: boolean; source: string; edition: string; credit?: string; edition_note?: string; missing: string[];
  verses: { ref: string; text?: string; shown?: string; hidden_words?: number }[];
}

export const TeachingAids: React.FC = () => {
  const [q] = useSearchParams();
  const surah = Number(q.get('surah') || 1);
  const from = Number(q.get('from') || 1);
  const to = Number(q.get('to') || from);
  const first = q.get('first_words') === '1';
  const [read] = useTool<Sheet>(
    `/api/v1/qep/children/teaching/sheet/${surah}?from_ayah=${from}&to_ayah=${to}&first_words=${first}`);
  return (
    <ChildrenToolScreen read={read}>
      {(s) => {
        const said = s.screen.sentences || [];
        return (<>
          <p data-testid="sheet-portion" className="text-sm text-ink">{said[0]}</p>
          <p data-testid="sheet-source" className="text-xs text-ink-muted">{said[1]} {s.source} ({s.edition})</p>
          <PinnedTextNote answer={s} credit link={false} />{/* G184 */}
          <ScreenFontNote />
          {s.first_words && <p className="text-xs text-ink-secondary">{said[2]}</p>}
          <ol className="space-y-1">
            {s.verses.map(v => (
              <li key={v.ref} data-testid="sheet-verse" className="text-xs text-ink-muted">
                {v.ref} <span className="sr-only" data-testid="arabic-label">{`${passageWords(v.ref)}: ${said[4]}`}</span>
                <span aria-hidden="true" lang="ar" dir="rtl" className="text-lg text-white leading-verse font-arabic verse-text"><VerseText text={v.text ?? v.shown} /></span>
              </li>
            ))}
          </ol>
          {s.missing.length > 0 && <p data-testid="sheet-missing" className="text-xs text-warn">{said[3]} {s.missing.join(', ')}</p>}
        </>);
      }}
    </ChildrenToolScreen>
  );
};
