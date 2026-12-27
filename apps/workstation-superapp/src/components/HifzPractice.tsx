import React, { useEffect, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { BookOpen, Eye, GitCompare, ListChecks, Loader2 } from 'lucide-react';
import { apiJson, errorMessage } from '../lib/api';
import { HeldStill, isHeld, PinnedTextNote, saidOf } from './qep/PinnedTextNote';
import { ArabicLabel, passageWords } from './qep/ArabicLabel';   // W1826 (M40) - the Arabic kept from a synthesised voice
import { VerseText } from './qep/VerseText';
import { ReferencePlayer } from './qep/ReferencePlayer';   // W1774 (M24) - the one player, on this card too
import { ScreenFontNote } from './qep/ScreenFontNote';   // G184

// W684 — MEMORISATION PRACTICE (the four areas, first clause; Owner rulings 2026-10-12). Three things a learner
// does for themselves: set a portion in each of three tracks, practise a verse with its words hidden, and set
// similar verses side by side. EVERY SENTENCE ABOUT WHAT THIS IS comes from the server's answer. Nothing here
// is told what the learner recalled, and nothing here shows a score, a count of mistakes or a rank.

type Portion = { unit: string; start: number | string; end: number | string; set_by: string; set_at: string } | null;
interface Portions { tracks: string[]; portions: Record<string, Portion>; tracks_set: number; defaults_basis: string; earlier_portions_kept: number; identity_verified?: boolean; identity_basis?: string;
  //  W1726 - each portion's mapping, and W1727 - who set it, in the server's words
  portion_mappings?: Record<string, { said?: string } | null>; set_by_said?: Record<string, string | null> }
interface Hidden { ref: string; shown: string; hidden_words: number; total_words: number; revealed: boolean; text?: string; basis: string; judged_basis: string; source?: string; edition?: string; riwayah?: string | null;
  //  W1725 - the credit; W1726 - the numbering, and the source's juz and page with their basis
  edition_note?: string; source_link?: string | null;      // G184
  credit?: string; correspondence?: { numbering?: { said?: string } }; juz?: number | null; page?: number | null; juz_page_basis?: string;
  //  W1773 - the verse's passage id, by which its lessons are found
  passage_id?: string }
//  W1773 (M24, FU-1936) - the lessons about the verse being practised, in the server's words (none is approved yet)
interface Lessons { passage_id: string; lessons: { lesson_id: string; version: number; objective: string; activity: string; tradition: string; decision: { scholar_id?: string; version?: number } }[]; count: number; said: string; basis: string; tracks?: string;
  drafts?: { lesson_id: string; objective: string; marked: string }[]; band?: string }
//  W1727 - the written-recall answer (the review card's route): its figures with their bases, and its own sentences
interface RecallAnswer {
  comparison: { comparable: boolean; reason?: string; text_similarity?: number; similarity_basis?: string; exact_similarity?: number; exact_similarity_basis?: string; scope?: string };
  measures?: string; stored_basis?: string;
}
interface Pair { a: string; b: string; shared_words: number; shared: string; a_continues: string | null; b_continues: string | null; whole_verse_identical: boolean }
interface Similar { pairs: Pair[]; pairs_found: number; pairs_returned: number; verses_examined: number; verses_not_available: number; complete_for_these_surahs: boolean; basis: string; scholar_reviewed_basis: string; credit?: string; edition_note?: string; source_link?: string | null }

const TRACK_LABEL: Record<string, string> = { new_lesson: 'New lesson', recent_revision: 'Recent revision', old_revision: 'Old revision' };
const inputCls = 'text-xs bg-overlay border border-subtle rounded-lg p-1.5 text-ink-secondary';
//  W1826 (M40, P5.17 clause 6) - where a similar verse continues: the sourced Arabic hidden from assistive technology and
//  labelled with its passage and the human recitation; "(ends)" where the verse ends there
const Continues: React.FC<{ text: string | null; at: string }> = ({ text, at }) => (text
  ? <><ArabicLabel passage={passageWords(at)} what="How it continues in" /><span aria-hidden="true" dir="rtl" lang="ar" className="text-sm leading-verse font-arabic verse-text text-slate-200"><VerseText text={text} /></span></>
  : <>(ends)</>);

//  W1772 (M14, FU-1928) - keepsFacts: the studio passes true only when the learner is signed in and their opt-in stands;
//  then opening and revealing a verse are kept as facts (the server says what each covers), and nothing else is
export const HifzPractice: React.FC<{ uid: string; keepsFacts?: boolean }> = ({ uid, keepsFacts = false }) => {
  //  W1071 - each card says its own failure, where its action is: one line above all three said every failure
  //  away from the action that met it, and whatever was done next took it away
  const [planErr, setPlanErr] = useState('');
  const [hiddenErr, setHiddenErr] = useState('');
  const [similarErr, setSimilarErr] = useState('');
  const [busy, setBusy] = useState('');

  // ── the plan ──
  const [plan, setPlan] = useState<Portions | null>(null);
  const [track, setTrack] = useState('new_lesson');
  const [unit, setUnit] = useState('page');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const loadPlan = () => apiJson<Portions>(`/api/v1/qep/hifz/portions/${encodeURIComponent(uid)}`).then(setPlan).catch(e => setPlanErr(errorMessage(e)));
  useEffect(() => { loadPlan(); }, [uid]);
  const savePortion = async () => {
    setBusy('portion'); setPlanErr('');
    const asValue = (v: string) => (unit === 'ayah_range' ? v.trim() : Number(v));
    try {
      //  W1727 (FU-1923) - every portion the page sets is the learner's: the teacher label is hidden, as ruled
      await apiJson('/api/v1/qep/hifz/portion', { method: 'POST', body: { uid, track, unit, start: asValue(start), end: asValue(end), set_by: 'learner' } });
      await loadPlan();
    } catch (e) { setPlanErr(errorMessage(e)); }
    setBusy('');
  };

  // ── the hidden verse ──
  const [surah, setSurah] = useState(1);
  const [ayah, setAyah] = useState(1);
  const [hidden, setHidden] = useState<Hidden | null>(null);
  const [seen, setSeen] = useState<string[]>([]);
  const [ended, setEnded] = useState(false);
  //  W1071 - the verse being practised. The next word and the whole verse are asked of it, never of whatever the
  //  Surah and Ayah boxes say when they are pressed: a box changed after Begin added another verse's word to the
  //  words shown
  const [practising, setPractising] = useState<{ surah: number; ayah: number } | null>(null);
  //  W1727 (FU-1923) - a written recall of the verse being practised
  const [recallText, setRecallText] = useState('');
  const [recall, setRecall] = useState<RecallAnswer | null>(null);
  const [factMsg, setFactMsg] = useState('');
  const [lessons, setLessons] = useState<Lessons | null>(null);
  //  W1773 (FU-1936) - from the verse being practised to the lessons about the same ayah, by its passage id
  const readLessons = async () => {
    const pid = hidden?.passage_id;
    if (!pid) return;
    setBusy('lessons'); setHiddenErr('');
    try { const r = await apiJson<Lessons>(`/api/v1/qep/lessons?passage=${encodeURIComponent(pid)}`); setLessons(r.passage_id === pid ? r : null); }
    catch (e) { setLessons(null); setHiddenErr(`The lessons about this verse were not read: ${errorMessage(e)}`); }
    setBusy('');
  };
  const keepFact = (fact: 'verse_opened' | 'verse_revealed', at: { surah: number; ayah: number }) => {
    if (!keepsFacts) return;
    apiJson('/api/v1/qep/practice/fact', { method: 'POST', body: { uid, fact, ref: `${at.surah}:${at.ayah}` } })
      .then(() => setFactMsg(''))
      .catch(e => setFactMsg(`This practice was not kept: ${errorMessage(e)}`));
  };
  const openHidden = async (reveal = false) => {
    const at = reveal && practising ? practising : { surah, ayah };
    setBusy('hidden'); setHiddenErr(''); setTextHeld(false);
    try {
      const r = await apiJson<Hidden>(`/api/v1/qep/hifz/practice/${at.surah}/${at.ayah}${reveal ? '?reveal=true' : ''}`);
      setHidden(r); setPractising(at);
      keepFact(reveal ? 'verse_revealed' : 'verse_opened', at);
      if (!reveal) { setSeen(r.shown ? [r.shown] : []); setEnded(r.hidden_words === 0); }
      if (!reveal) { setRecall(null); setRecallText(''); setLessons(null); }
    } catch (e) { setHidden(null); setPractising(null); setHiddenErr(saidOf(e)); setTextHeld(isHeld(e)); }
    setBusy('');
  };
  const nextWord = async () => {
    if (!practising) return;
    setBusy('next'); setHiddenErr('');
    try {
      const r = await apiJson<{ word: string | null; end_of_verse: boolean }>(`/api/v1/qep/hifz/practice/${practising.surah}/${practising.ayah}/next?after_words=${seen.length}`);
      if (r.word) setSeen(s => [...s, r.word as string]);
      setEnded(r.end_of_verse);
    } catch (e) { setHiddenErr(saidOf(e)); }
    setBusy('');
  };

  //  W1727 (FU-1923) - the recall is of the verse in `practising` (W1071's rule), never of what the boxes say, and goes
  //  to the route the review card uses; what comes back is shown in the server's words
  const compareRecall = async () => {
    if (!practising) return;
    const at = practising;
    setBusy('recall'); setHiddenErr(''); setRecall(null);
    try {
      setRecall(await apiJson<RecallAnswer>('/api/v1/qep/tajweed/analyse', { method: 'POST', body: { surah: at.surah, ayah: at.ayah, recited_text: recallText } }));
    } catch (e) { setHiddenErr(saidOf(e)); }
    setBusy('');
  };

  // ── similar verses ──
  const [textHeld, setTextHeld] = useState(false);      // G184 review 2
  const [surahs, setSurahs] = useState('');
  const [similar, setSimilar] = useState<Similar | null>(null);
  //  W1727 (FU-1923) - THE PAIR DRILL. The route returns where each verse of a pair continues; the page holds both back,
  //  as the hidden verse is held back, until the learner asks for that pair. Nothing is typed, judged, counted or kept.
  const [continuing, setContinuing] = useState<Record<string, boolean>>({});
  const findSimilar = async () => {
    setBusy('similar'); setSimilarErr(''); setSimilar(null); setContinuing({});
    try { setSimilar(await apiJson<Similar>(`/api/v1/qep/hifz/similar?surahs=${encodeURIComponent(surahs.trim())}`)); }
    catch (e) { setSimilarErr(saidOf(e)); }
    setBusy('');
  };

  return (
    <div className="space-y-4" data-testid="hifz-practice">

      <Card className="p-5">
        <h3 className="text-xs font-semibold text-ink-muted mb-1 flex items-center gap-2"><ListChecks size={14} /> Your plan — three tracks</h3>
        {planErr && <p role="alert" data-testid="hifz-plan-error" className="text-xs text-danger mb-2">{planErr}</p>}
        {plan && <p data-testid="hifz-plan-defaults" className="text-xs text-ink-muted mb-3 leading-relaxed">{plan.defaults_basis}</p>}
        {/* W686 (OWNER RULING 2026-10-12) — whose record this is, in the server's words: the id is typed, not a login */}
        {plan && plan.identity_verified === false && plan.identity_basis && (
          <p data-testid="hifz-plan-identity" className="text-xs text-warn mb-3 leading-relaxed">{plan.identity_basis}</p>
        )}
        <div className="grid sm:grid-cols-3 gap-2 mb-3">
          {(plan?.tracks ?? []).map(t => {
            const p = plan?.portions[t];
            return (
              <div key={t} data-testid={`hifz-track-${t}`} className="p-2 rounded-lg border border-subtle">
                <p className="text-xs font-semibold text-ink-muted">{TRACK_LABEL[t] ?? t}</p>
                {p ? <p className="text-xs text-ink">{p.unit.replace('_', ' ')} {String(p.start)}{String(p.start) !== String(p.end) ? ` to ${String(p.end)}` : ''} <span data-testid="hifz-track-set-by" className="text-xs text-ink-muted">· {plan?.set_by_said?.[t] ?? p.set_by}</span></p>
                   : <p className="text-xs text-ink-muted">not set</p>}
                {p && plan?.portion_mappings?.[t]?.said && <p data-testid="hifz-track-mapping" className="text-xs text-ink-muted leading-relaxed">{plan.portion_mappings[t]?.said}</p>}
              </div>
            );
          })}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Track" value={track} onChange={e => setTrack(e.target.value)} className={inputCls}>
            {(plan?.tracks ?? Object.keys(TRACK_LABEL)).map(t => <option key={t} value={t}>{TRACK_LABEL[t] ?? t}</option>)}
          </select>
          <select aria-label="Unit" value={unit} onChange={e => setUnit(e.target.value)} className={inputCls}>
            <option value="page">page</option><option value="juz">juz</option><option value="ayah_range">ayah range</option>
          </select>
          <input aria-label="From" value={start} onChange={e => setStart(e.target.value)} placeholder={unit === 'ayah_range' ? '2:1' : 'from'} className={`${inputCls} w-20`} />
          <input aria-label="To" value={end} onChange={e => setEnd(e.target.value)} placeholder={unit === 'ayah_range' ? '2:5' : 'to'} className={`${inputCls} w-20`} />
          <Button onClick={savePortion} disabled={busy === 'portion' || !start || !end} className="flex items-center gap-1.5 bg-surface text-accent text-xs">
            {busy === 'portion' ? <Loader2 size={11} className="animate-spin" /> : <ListChecks size={11} />} Set portion
          </Button>
        </div>
      </Card>

      <Card className="p-5">
        <h3 className="text-xs font-semibold text-ink-muted mb-1 flex items-center gap-2"><Eye size={14} /> Hidden verse</h3>
        <div className="flex flex-wrap items-center gap-2 mb-3">
          <input aria-label="Surah" type="number" min={1} max={114} value={surah} onChange={e => setSurah(Number(e.target.value))} className={`${inputCls} w-16`} />
          <input aria-label="Ayah" type="number" min={1} value={ayah} onChange={e => setAyah(Number(e.target.value))} className={`${inputCls} w-16`} />
          <Button onClick={() => openHidden(false)} disabled={busy === 'hidden'} className="flex items-center gap-1.5 bg-surface text-accent text-xs">
            {busy === 'hidden' ? <Loader2 size={11} className="animate-spin" /> : <BookOpen size={11} />} Begin
          </Button>
        </div>
        {hiddenErr && <p role="alert" data-testid="hifz-hidden-error" className="text-xs text-danger mb-2">{hiddenErr}</p>}
        {textHeld && <HeldStill />}{/* G184 review 2 */}
        {factMsg && <p data-testid="hifz-fact-message" className="text-xs text-warn mb-2">{factMsg}</p>}
        {hidden && (
          <div data-testid="hifz-hidden">
            {/* W1826 (M40, P5.17 clause 6) - hidden from assistive technology, labelled with its passage and the recitation */}
            <ArabicLabel passage={passageWords(hidden.ref)} what={hidden.revealed ? 'The Arabic of' : 'The words shown so far of'} />
            <p aria-hidden="true" dir="rtl" lang="ar" data-testid="hifz-hidden-text" className="text-xl text-white leading-verse font-arabic verse-text mb-2">
              <VerseText text={hidden.revealed && hidden.text ? hidden.text : seen.join(' ')} />{!hidden.revealed && !ended ? ' …' : ''}
            </p>
            <p data-testid="hifz-hidden-count" className="text-xs text-ink-muted mb-2">
              {hidden.ref} · {hidden.revealed ? hidden.total_words : seen.length} of {hidden.total_words} words shown
              {hidden.source ? ` · ${hidden.source}` : ''}{hidden.edition ? ` · ${hidden.edition}` : ''}{hidden.riwayah ? ` · ${hidden.riwayah}` : ''}
            </p>
            {/* W1725 (FU-1921) - the credit; W1726 (FU-1922) - the numbering and the source's juz and page, all from the answer */}
            {hidden.credit && <p data-testid="hifz-hidden-credit" className="text-xs text-ink-muted mb-1 leading-relaxed">{hidden.credit}</p>}
            <PinnedTextNote answer={hidden} />{/* G184 */}
            <ScreenFontNote />
            {hidden.correspondence?.numbering?.said && <p data-testid="hifz-hidden-numbering" className="text-xs text-ink-muted mb-1 leading-relaxed">{hidden.correspondence.numbering.said}</p>}
            {hidden.juz_page_basis && <p data-testid="hifz-hidden-juz-page" className="text-xs text-ink-muted mb-2 leading-relaxed">juz {hidden.juz ?? 'not given'} · page {hidden.page ?? 'not given'} · {hidden.juz_page_basis}</p>}
            <div className="flex flex-wrap gap-2 mb-2">
              <Button onClick={nextWord} disabled={busy === 'next' || ended || hidden.revealed} className="bg-surface text-ink-secondary text-xs">Next word</Button>
              <Button onClick={() => openHidden(true)} disabled={busy === 'hidden' || hidden.revealed} className="bg-surface text-ink-secondary text-xs">Show the whole verse</Button>
            </div>
            <p data-testid="hifz-hidden-judged" className="text-xs text-ink-muted leading-relaxed">{hidden.judged_basis}</p>
            {/* W1774 (FU-1925) - the same player as the review card; it is given no text, so listening reveals nothing */}
            {practising && <div className="pt-2 mt-2 border-t border-subtle"><ReferencePlayer verseRef={`${practising.surah}:${practising.ayah}`} /></div>}
            {/* W1773 (FU-1936) - the lessons about this verse, through the same passage catalogue; every sentence is the answer's */}
            {hidden.passage_id && (
              <div data-testid="hifz-lessons" className="pt-2 mt-2 border-t border-subtle">
                <button type="button" onClick={readLessons} disabled={busy === 'lessons'}
                  className="text-xs font-bold text-info hover:text-info underline underline-offset-2">Lessons about this verse</button>
                {lessons && (
                  <div className="mt-1 space-y-1">
                    <p data-testid="hifz-lessons-said" className="text-xs text-ink-secondary">{lessons.said}</p>
                    {lessons.lessons.map(l => (
                      <p key={l.lesson_id} data-testid="hifz-lesson" className="text-xs text-ink">{l.objective} · {l.activity} · {l.tradition} · version {l.version}, approved by {l.decision.scholar_id}</p>
                    ))}
                    {(lessons.drafts ?? []).map(d => (
                      <p key={d.lesson_id} data-testid="hifz-lesson-draft" className="text-xs text-warn">{d.objective} · {d.marked}{lessons.band ? ` · ${lessons.band}` : ''}</p>
                    ))}
                    <p data-testid="hifz-lessons-basis" className="text-xs text-ink-muted leading-relaxed">{lessons.basis}</p>
                  </div>
                )}
              </div>
            )}
            {/* W1727 (FU-1923) - written recall of the verse being practised; every sentence below is the answer's */}
            <div className="pt-2 mt-2 border-t border-subtle">
              <textarea aria-label="Your written recall of this verse" dir="rtl" lang="ar" rows={2} value={recallText} onChange={e => setRecallText(e.target.value)}
                placeholder="type the verse from memory, in Arabic" className={`${inputCls} font-arabic w-full mb-1.5`} />
              <Button onClick={compareRecall} disabled={busy === 'recall' || !recallText.trim() || !practising} className="bg-surface text-accent text-xs">
                {busy === 'recall' ? <Loader2 size={11} className="animate-spin" /> : 'Compare my written recall'}
              </Button>
              {recall && (
                <div data-testid="hifz-recall" className="mt-2 space-y-1">
                  {recall.measures && <p data-testid="hifz-recall-measures" className="text-xs text-ink-muted leading-relaxed">{recall.measures}</p>}
                  {recall.comparison.comparable ? (
                    <>
                      <p data-testid="hifz-recall-letters" className="text-xs text-ink">letters {Math.round((recall.comparison.text_similarity ?? 0) * 100)}% <span className="text-xs text-ink-muted">· {recall.comparison.similarity_basis}</span></p>
                      {recall.comparison.exact_similarity != null && (
                        <p data-testid="hifz-recall-exact" className="text-xs text-ink-muted">every mark {Math.round(recall.comparison.exact_similarity * 100)}% · {recall.comparison.exact_similarity_basis}</p>
                      )}
                      {recall.comparison.scope && <p data-testid="hifz-recall-scope" className="text-xs text-ink-muted italic">{recall.comparison.scope}</p>}
                    </>
                  ) : <p data-testid="hifz-recall-reason" className="text-xs text-warn">{recall.comparison.reason}</p>}
                  {recall.stored_basis && <p data-testid="hifz-recall-not-stored" className="text-xs text-ink-muted leading-relaxed">{recall.stored_basis}</p>}
                </div>
              )}
            </div>
          </div>
        )}
      </Card>

      <Card className="p-5">
        <h3 className="text-xs font-semibold text-ink-muted mb-1 flex items-center gap-2"><GitCompare size={14} /> Similar verses, side by side</h3>
        <div className="flex flex-wrap items-center gap-2 mb-3">
          <input aria-label="Surahs to compare" value={surahs} onChange={e => setSurahs(e.target.value)} placeholder="one to three surah numbers, e.g. 55 or 2,3" className={`${inputCls} w-72`} />
          <Button onClick={findSimilar} disabled={busy === 'similar' || !surahs.trim()} className="flex items-center gap-1.5 bg-surface text-accent text-xs">
            {busy === 'similar' ? <Loader2 size={11} className="animate-spin" /> : <GitCompare size={11} />} Compare
          </Button>
        </div>
        {similarErr && <p role="alert" data-testid="hifz-similar-error" className="text-xs text-danger mb-2">{similarErr}</p>}
        {similar && (
          <div data-testid="hifz-similar">
            <p data-testid="hifz-similar-basis" className="text-xs text-ink-muted leading-relaxed">{similar.basis}</p>
            <p data-testid="hifz-similar-scholar" className="text-xs text-warn leading-relaxed mb-2">{similar.scholar_reviewed_basis}</p>
            {!similar.complete_for_these_surahs && (
              <p data-testid="hifz-similar-incomplete" className="text-xs text-danger mb-2">{similar.verses_not_available} verse(s) could not be fetched, so this list does not cover the whole of these surahs.</p>
            )}
            <p className="text-xs text-ink-muted mb-2">{similar.pairs_returned} of {similar.pairs_found} pair(s) shown · {similar.verses_examined} verse(s) examined</p>
            {/* G184 review 2 - the words of a verse are never drawn without their source, its page and its notice */}
            {similar.pairs.length > 0 && <PinnedTextNote answer={similar} credit />}
            {similar.pairs.length > 0 && <ScreenFontNote />}
            <div className="space-y-2">
              {similar.pairs.map(p => (
                <div key={`${p.a}-${p.b}`} data-testid={`hifz-pair-${p.a}-${p.b}`} className="p-2 rounded-lg border border-subtle">
                  <p className="text-xs font-mono text-ink-muted">{p.a} and {p.b} · {p.shared_words} words shared{p.whole_verse_identical ? ' · the whole verse is the same' : ''}</p>
                  <ArabicLabel passage={`${passageWords(p.a)} and ${passageWords(p.b)}`} what="The words shared by" />
                  <p aria-hidden="true" dir="rtl" lang="ar" className="text-base text-white leading-verse font-arabic verse-text"><VerseText text={p.shared} /></p>
                  {!p.whole_verse_identical && (continuing[`${p.a}-${p.b}`] ? (
                    <p data-testid="hifz-pair-continues" className="text-xs text-ink-muted">
                      then {p.a} continues <Continues text={p.a_continues} at={p.a} /> and {p.b} continues <Continues text={p.b_continues} at={p.b} />
                    </p>
                  ) : (
                    <button type="button" aria-label={`Show where ${p.a} and ${p.b} each continue`}
                      onClick={() => setContinuing(c => ({ ...c, [`${p.a}-${p.b}`]: true }))}
                      className="text-xs font-bold text-info hover:text-info underline underline-offset-2">Show where each continues</button>
                  ))}
                </div>
              ))}
            </div>
          </div>
        )}
      </Card>
    </div>
  );
};
