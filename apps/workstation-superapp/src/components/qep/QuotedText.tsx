import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { apiJson } from '../../lib/api';
import { holdsArabicScript } from '../../lib/arabicVoice';
import { ArabicLabel } from './ArabicLabel';
import { ScreenFontNote } from './ScreenFontNote';   // G184
import { VerseText } from './VerseText';

//  W1956 (P6.18 clause 1) - THE RENDERER: AN AI QUOTES THE QUR'AN BY REFERENCE, AND THE ARABIC SHOWN IS THE LICENSED
//  DATASET'S OWN BYTES. A model's text names a passage as {{quran:SURAH:AYAH:FIRST-LAST}}; each reference is drawn
//  with the text GET /api/v1/quran/quotes answers for it (the dataset's bytes for those words, its notice beside them),
//  never with anything the model wrote. While no licensed dataset is pinned, the route answers why each is withheld,
//  and that sentence is what is drawn. The server's gate (agentic_core/ai/quran_arabic_gate.py) has already taken every
//  Arabic run out of the model's text; as a second line, any Arabic script left in it here (and every invisible or
//  bidirectional format character) is not drawn: BLOCKED stands in its place. The drawn Arabic is aria-hidden with its
//  label just before it (W1826: no synthesised voice reads it). Nothing here writes, corrects or transliterates Arabic.
//  Built, held from the public, ON for review-access accounts: only their answers carry a reference.
export const QURAN_REFERENCE = /\{\{quran:(\d{1,3}):(\d{1,3}):(\d{1,3})-(\d{1,3})\}\}/g;
export const BLOCKED = 'Arabic withheld: it did not match the source';
export const NOT_SHOWN = 'the verified source text is not shown here';

//  G187 review 1 - drawn with every quote, whether or not the answer carries the sentence (quran_arabic_gate.NOT_CONFIRMED)
export const NOT_CONFIRMED = 'No scholar has confirmed this text for this platform yet.';

type Quote = { reference: string; surah: number; ayah: number; first_word: number; last_word: number;
  arabic: string | null; withheld: string | null };
type Answer = { quotes: Quote[]; source: { row: string; notice: string; page: string } | null; not_confirmed?: string | null;
  confirmed?: string | null };   // G184 - a scholar's dated confirmation of this file, said in place of the sentence below

const FORMAT_CHARS = /\p{Cf}/gu;

//  a text piece with any Arabic script it still holds put out of sight: each run of words holding Arabic is one BLOCKED
export function withoutArabic(text: string): string {
  const plain = String(text ?? '').replace(FORMAT_CHARS, '');
  if (!holdsArabicScript(plain)) return plain;
  const parts = plain.split(/(\s+)/);
  const out: string[] = [];
  let inRun = false;
  for (const p of parts) {
    if (/^\s+$/.test(p) || p === '') {
      if (!inRun) out.push(p);
      continue;
    }
    if (holdsArabicScript(p)) {
      if (!inRun) out.push(BLOCKED);
      inRun = true;
    } else {
      if (inRun) out.push(' ');
      inRun = false;
      out.push(p);
    }
  }
  return out.join('');
}

//  G187 review 2 - THE CREDIT THE FILE'S NOTICE ASKS FOR: its own notice lines, and A LINK to the publisher ("a link is made to
//  tanzil.net to enable users to keep track of changes"). The address was written as words, which is no link. Every word is the
//  server's; an address that is not https is drawn as words.
export const SourceCredit: React.FC<{ source: { notice: string; page: string } }> = ({ source }) => (
  <> ({source.notice.split('\n').join(' · ')}; {source.page.startsWith('https://')
    ? <a href={source.page} target="_blank" rel="noopener noreferrer" className="underline break-all">{source.page}</a> : source.page})</>
);

type Piece = { text: string } | { ref: string; s: number; a: number; w1: number; w2: number };

export function pieces(text: string): Piece[] {
  const out: Piece[] = [];
  const src = String(text ?? '');
  let at = 0;
  for (const m of src.matchAll(QURAN_REFERENCE)) {
    const i = m.index ?? 0;
    if (i > at) out.push({ text: withoutArabic(src.slice(at, i)) });
    out.push({ ref: `${m[1]}:${m[2]}:${m[3]}-${m[4]}`, s: +m[1], a: +m[2], w1: +m[3], w2: +m[4] });
    at = i + m[0].length;
  }
  if (at < src.length) out.push({ text: withoutArabic(src.slice(at)) });
  return out;
}

export const QuotedText: React.FC<{ text: string; className?: string }> = ({ text, className }) => {
  const parts = pieces(text);
  const refs = Array.from(new Set(parts.flatMap(p => ('ref' in p ? [p.ref] : []))));
  const key = refs.join(',');
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    setAnswer(null);
    setFailed(false);
    if (!key) return () => { live = false; };
    apiJson<Answer>(`/api/v1/quran/quotes?refs=${encodeURIComponent(key)}`)
      .then(a => { if (live) setAnswer(a); })
      .catch(() => { if (live) setFailed(true); });
    return () => { live = false; };
  }, [key]);
  const byRef = new Map((answer?.quotes ?? []).map(q => [q.reference, q]));
  return (
    <p className={className} data-testid="qep-quoted-text">
      <HoldMark id="H34" />
      {parts.map((p, i) => {
        if ('text' in p) return <React.Fragment key={i}>{p.text}</React.Fragment>;
        const passage = `surah ${p.s}, ayah ${p.a} (words ${p.w1} to ${p.w2})`;
        const q = byRef.get(p.ref);
        if (q && q.arabic) {
          return (
            <span key={i} data-testid="qep-quote">
              <ArabicLabel passage={passage} what="The quoted Arabic of" />
              <span lang="ar" dir="rtl" aria-hidden="true" className="text-lg leading-verse font-arabic verse-text" data-testid="qep-quote-arabic"><VerseText text={q.arabic} /></span>
              <span data-testid="qep-quote-not-confirmed" className="text-xs text-warn"> [{answer?.confirmed || answer?.not_confirmed || NOT_CONFIRMED}]</span>
              {answer?.source && <span data-testid="qep-quote-source" className="text-xs text-ink-muted"><SourceCredit source={answer.source} /></span>}
            </span>
          );
        }
        if (q && q.withheld) return <span key={i} data-testid="qep-quote-withheld">[{passage}: {q.withheld}]</span>;
        return <span key={i} data-testid="qep-quote-pending">[{passage}: {failed ? NOT_SHOWN : 'reading the verified source text'}]</span>;
      })}
      {(answer?.quotes ?? []).some(q => q.arabic) && <ScreenFontNote />}
    </p>
  );
};
