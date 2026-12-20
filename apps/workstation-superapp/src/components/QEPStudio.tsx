import React, { useEffect, useRef, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { BookOpen, Brain, Loader2, Sparkles, Trophy, Languages, CheckCircle2 } from 'lucide-react';
import { apiJson, bodyDetail, errorMessage } from '../lib/api';
import { refusalOf } from '../lib/agui';   // W1025 - the surah list's refusal by its reason
import { whoami } from '../lib/auth';
import { HifzPractice } from './HifzPractice';
import { AskPerson } from './AskPerson';   // W968 (P5.14 clause 6)
import { ReferencePlayer } from './qep/ReferencePlayer';   // W1774 (M24) - the one player, here and on the hidden-verse card
import { HearYourself } from './HearYourself';   // W1775 (M29) - hear yourself, on this device only (hold H27)
import { useRecordingShare } from '../lib/circleRecordingShare';   // G49 (FU-2140) - a take shared with the educator
import { OfflinePackOffer } from './qep/OfflinePackOffer';   // W1776 (M29) - the offline copy (hold H27)
import { readDeviceHold, HELD, type DeviceHold } from '../lib/deviceHold';   // W1775, W1776 (M29) - the server's answer
import { MemorisationExtras } from './qep/MemorisationExtras';   // W1908 (P6.4) - the memorisation extras (held)
import { RecitationScoring } from './qep/RecitationScoring';   // W1951 (P6.16) - recitation scoring (held)
import { readScoringHold, SCORING_HELD, type ScoringHold } from '../lib/recitationScoring';   // W1951 - the server's answer
import { forgetOwnRecord } from '../lib/offlinePack';   // W1776 (M29) - a deleted record leaves no offline copy
import { queueOwnProgress, replayOwnProgressWhenOnline } from '../lib/offlinePack';   // G58 (FU-2879) - the offline queue
import { ArabicLabel, passageWords } from './qep/ArabicLabel';   // W1826 (M40) - the Arabic kept from a synthesised voice
import { CirclePanel } from './qep/CirclePanel';   // W1777, W1778 (M33) - the teaching circle (hold H28)
import { QuotedText } from './qep/QuotedText';   // W1956 (P6.18) - an AI's quote drawn from the licensed dataset's bytes
import { CircleTeaching } from './qep/CircleTeaching';   // W1828 (M44) - the note pinned to a word, the attestation (held)
import { Competitions } from './qep/Competitions';   // W1829 (M44) - competitions that rank nobody (held)
import { LessonAuthoring } from './qep/LessonAuthoring';   // W1905 (P6.3) - a named author's lessons, explanations (held)
import { TrackPage } from './qep/TrackPage';   // W1906 (P6.3) - the four tracks, the player, the next lesson (held)
import { StudyCompanion } from './qep/StudyCompanion';   // W1957 (P6.18 clause 3) - the study companion (held, H23)
import { Articulation } from './immersive/Articulation';   // W1918 (P6.9) - where each letter is said (held: H16)
import { MemoryPalace } from './immersive/MemoryPalace';   // W1918 (P6.9) - the learner's memory palace (held: H16)
import { HistoricalSettings } from './immersive/HistoricalSettings';   // W1919 (P6.9 clause 2) - the historical settings and the virtual mosque (held: H16)
import { QuranCompanion } from './QuranCompanion';   // W1911 (P6.6 cl 1-2) - the companion and the search (held, each under its own hold)
import { Reflection } from './qep/Reflection';   // G50 (W1912, P6.6 cl 3-4) - prompts, private writing, the Fitrah aid (held, H51, H13)
import { TeachingSession } from './qep/TeachingSession';   // G52 (W1916, W1917; P6.8) - live teaching sessions (held, H15)
import { Boards } from './qep/Boards';   // G51 (W1914, W1915; P6.7 cl 1-2) - boards and their events (held, H64, H65)
import { AskAScholar } from './qep/AskAScholar';   // G51 (W1915; P6.7 cl 3) - Ask a Scholar by people (held, H14)
import { Worship } from './qep/Worship';   // G50 (W1913, P6.6 cl 5-6) - prayer times on the device, the deeds log, duas and ayat, guidance (held)
import { markListening } from '../lib/listening';   // W1918 review 2 - the articulation view closes while the learner records
const hearBusy = (busy: boolean) => markListening('studio-hear-yourself', busy);   // W1918 review 2 - one stable callback

// W439 — the REAL Quran Education Platform surface (Owner directive: QEP lives in the Religion
// domain). Every capability here is a wired backend route that was AUDITED before wiring:
// authentic Qur'an text (alquran.cloud — never AI-generated, per the constitution), real SM-2
// hifz scheduling, a written-recall check that says NOTHING about pronunciation, AI lesson
// outlines with serving provenance (floor-served output is labelled an outline, not a lesson),
// translation that REFUSES when only the deterministic floor is available, and gamification from
// a persisted award store (the old surface claimed "recorded" while persisting nothing).

interface Surah { number: number; name_arabic: string; name_transliteration: string; name_english: string; ayah_count: number; revelation_type: string }
interface Ayah { number_in_surah: number; text_arabic: string }
// W671 (ledger v16 R1.5) — what the surah and ayah routes have always returned beside the text and this
// component dropped. Every value is the server's; an absent riwayah is said, never filled in.
interface CorpusProvenance {
  source?: string; edition?: string; script?: string | null; riwayah?: string | null;
  licence?: string; provenance_basis?: string; basmala?: string | null; basmala_note?: string | null;
  credit?: string; juz?: number | null; page?: number | null; juz_page_basis?: string;
}
interface HifzProgress { total_ayaat_in_schedule: number; total_ayaat_memorised: number; due_today: number; due_refs: string[]; total_sessions: number; identity_verified?: boolean; identity_basis?: string }
interface MonthCount { month: string; days_reviewed: number; awards_recorded: number }
interface OwnProgress { this_month: MonthCount; last_month: MonthCount; basis: string }
interface GamiState { xp: number; level: number; level_basis: string; achievements: string[]; days_reviewed_this_month: number; days_reviewed_basis: string; awards_recorded: number; scope: string; own_progress?: OwnProgress }
interface Recall { comparable: boolean; reason?: string; text_similarity?: number; similarity_basis?: string; exact_similarity?: number; exact_similarity_basis?: string; missing_rule_markers?: string[]; markers_basis?: string; scope?: string }

//  W852 (FU-1167) - with sign-in off every record is keyed by this id; with sign-in on the studio uses the signed-in
//  learner's own id (W848 answers any other id as not found)
const LOCAL_UID = 'local';

function Chip({ tone, children, title }: { tone: 'ok' | 'warn' | 'dim'; children: React.ReactNode; title?: string }) {
  const cls = tone === 'ok' ? 'bg-emerald-500/15 text-emerald-400' : tone === 'warn' ? 'bg-amber-500/20 text-amber-400' : 'bg-slate-800 text-slate-400';
  return <span title={title} className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${cls}`}>{children}</span>;
}

export const QEPStudio: React.FC = () => {
  const [suwar, setSuwar] = useState<Surah[] | null>(null);
  const [surahNo, setSurahNo] = useState(1);
  const [ayaat, setAyaat] = useState<Ayah[] | null>(null);
  const [surahMeta, setSurahMeta] = useState<CorpusProvenance | null>(null);
  const [readSurah, setReadSurah] = useState(0);   // W1826 - the surah the reader shows, named by its labels
  const [progress, setProgress] = useState<HifzProgress | null>(null);
  const [gami, setGami] = useState<GamiState | null>(null);
  //  W1073 - each card says its own failure: one line at the top of the studio said all seven actions' failures,
  //  away from the card that met them, and whatever was done next took it away
  const [readerErr, setReaderErr] = useState('');
  const [reviewErr, setReviewErr] = useState('');
  const [lessonErr, setLessonErr] = useState('');
  const [loadErrs, setLoadErrs] = useState<string[]>([]);
  const [uid, setUid] = useState<string | null>(null);
  const [signedIn, setSignedIn] = useState(false);
  //  W2702 - sign-in off (the Owner's own machine): the companion is drawn and the server decides (never production)
  const [authOff, setAuthOff] = useState(false);
  const [recordMsg, setRecordMsg] = useState('');
  const [askingDelete, setAskingDelete] = useState(false);   // W968 - the question before the record is deleted
  //  W1729 (M14, FU-1930) - the religious-data opt-in, read and given here once sign-in is on: nothing about the
  //  learner's practice is kept before it. Every line is the answer's own words.
  type Consent = { wording: string; wording_hash: string; wording_state: string; wording_basis: string; opted_in: boolean; opted_in_basis: string; may_opt_in: boolean };
  const [consent, setConsent] = useState<Consent | null>(null);
  const [consentMsg, setConsentMsg] = useState('');
  const [busy, setBusy] = useState('');
  //  W1775 and W1776 (merged round M29) - hold H27, the device features: open only where the server's answer for the
  //  account signed in says so (the Owner's review accounts); held, nothing of them is drawn
  const [device, setDevice] = useState<DeviceHold>(HELD);
  //  W1951 (P6.16) - recitation scoring's hold, the server's answer for the account signed in; and the take the
  //  recorder handed over (in this tab's memory, sent only at the learner's Send)
  const [scoring, setScoring] = useState<ScoringHold>(SCORING_HELD);
  const [take, setTake] = useState<Blob | null>(null);
  const shareTake = useRecordingShare();          // G49 (FU-2140) - only where the circle's answer opens the share

  const getJson = (url: string, set: (d: any) => void) =>
    fetch(url)
      .then(r => (r.ok ? r.json() : r.json().catch(() => ({})).then((b: any) =>
        Promise.reject(new Error(bodyDetail(b, '') || `${url} → HTTP ${r.status}`)))))   // W1012 - text, whatever its shape
      .then(set)
      .catch(e => setLoadErrs(errs => [...errs, errorMessage(e)]));

  // W444 — the platform's own honesty statement (per-component truth lines + the constitutional
  // constraints) and the translation availability were served but never shown to anyone.
  const [qepStatus, setQepStatus] = useState<any>(null);
  const [trStatus, setTrStatus] = useState<any>(null);
  const loadCore = () => {
    setLoadErrs([]);
    getJson(`/api/v1/qep/hifz/progress/${encodeURIComponent(uid ?? LOCAL_UID)}`, setProgress);
    getJson(`/api/v1/qep/gamification/${encodeURIComponent(uid ?? LOCAL_UID)}`, setGami);
    getJson('/api/v1/qep/status', setQepStatus);
    fetch('/api/v1/qep/translation/status')
      .then(r => (r.ok ? r.json() : Promise.reject()))
      .then(setTrStatus)
      .catch(() => setTrStatus(null));   // unknown availability is shown as unknown, never assumed
  };
  //  W1025 - why the list was not read: it said "source unreachable" for a refusal too
  const [suwarFailed, setSuwarFailed] = useState<string | false>(false);
  const loadSuwar = () => {
    setSuwarFailed(false);
    fetch('/api/v1/qep/suwar')
      .then(async r => (r.ok ? r.json() : Promise.reject(new Error(await refusalOf(r)))))
      .then(d => setSuwar(d.suwar || []))
      .catch(e => setSuwarFailed(errorMessage(e)));   // refuter catch: a failed load showed 'loading…' forever
  };
  useEffect(() => {
    loadSuwar();
    whoami().then(w => {
      const mine = w.mode === 'authenticated' && w.username;
      setSignedIn(Boolean(mine));
      setAuthOff(w.mode === 'auth-off');
      setUid(mine ? String(w.username) : LOCAL_UID);
    }).catch(() => setUid(LOCAL_UID));
  }, []);
  useEffect(() => { if (uid) loadCore(); }, [uid]);
  const loadConsent = () => {
    apiJson('/api/v1/qep/consent').then((d: any) => setConsent(d && d.needed ? d : null)).catch(e => setConsentMsg(errorMessage(e)));
  };
  useEffect(() => { if (signedIn) loadConsent(); }, [signedIn]);
  useEffect(() => { void readDeviceHold().then(setDevice); }, [signedIn]);   // W1775, W1776 (M29) - hold H27
  useEffect(() => { void readScoringHold().then(setScoring); }, [signedIn]);   // W1951 (P6.16)
  const consentAct = async (act: 'opt-in' | 'withdraw') => {
    setConsentMsg('');
    try {
      const d: any = await apiJson(`/api/v1/qep/consent/${act}`, { method: 'POST', body: act === 'opt-in' ? { wording_hash: consent?.wording_hash } : {} });
      setConsent(d);
      if (act === 'withdraw') void forgetOwnRecord();   // W1776 (M29) review 1 - a withdrawn opt-in leaves no offline copy
      setConsentMsg(String(d.opted_in_basis ?? ''));
    } catch (e) { setConsentMsg(errorMessage(e)); }
  };

  //  W852 (FU-1167) - the learner's record is theirs to keep and to remove (sign-in on)
  const exportRecord = async () => {
    setRecordMsg('');
    try {
      const rec = await apiJson(`/api/v1/qep/learner/${encodeURIComponent(uid ?? LOCAL_UID)}/export`);
      const blob = new Blob([JSON.stringify(rec, null, 2)], { type: 'application/json' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `quran-learner-record-${uid}.json`;
      a.click();
      URL.revokeObjectURL(a.href);
      setRecordMsg(String((rec as any)?.basis ?? 'exported'));
    } catch (e) { setRecordMsg(errorMessage(e)); }
  };
  const deleteRecord = async () => {
    setAskingDelete(false);
    setRecordMsg('');
    try {
      //  W1797 (G14): the route asks for the words typed back too ('delete my record'); AskPerson held the act until they were
      const out: any = await apiJson(`/api/v1/qep/learner/${encodeURIComponent(uid ?? LOCAL_UID)}?confirm=${encodeURIComponent('delete my record')}`, { method: 'DELETE' });
      setRecordMsg(`${out.basis}${(out.removed ?? []).length ? `: ${out.removed.join(', ')}` : ''}`);
      void forgetOwnRecord();   // W1776 (M29) - and the copy of it kept on this device, if any
      loadCore();
    } catch (e) { setRecordMsg(errorMessage(e)); }
  };

  const loadSurah = async (n: number) => {
    setBusy('surah'); setReaderErr(''); setAyaat(null); setSurahMeta(null);
    try {
      const d = await apiJson(`/api/v1/qep/surah/${n}`);
      setAyaat(d.ayaat || []);
      setSurahMeta(d); setReadSurah(n);
    } catch (e) { setReaderErr(`Surah ${n} was not read: ${errorMessage(e)}`); }
    setBusy('');
  };

  // ── hifz scheduling + review ──
  const [rangeStart, setRangeStart] = useState(1);
  const [rangeEnd, setRangeEnd] = useState(5);
  const schedule = async () => {
    setBusy('schedule'); setReaderErr('');
    try {
      await apiJson('/api/v1/qep/hifz/schedule', { method: 'POST', body: { uid: uid ?? LOCAL_UID, surah_number: surahNo, ayaat_range: [rangeStart, rangeEnd] } });
      loadCore();
    } catch (e) { setReaderErr(errorMessage(e)); }
    setBusy('');
  };

  const [reviewRef, setReviewRef] = useState<string | null>(null);
  //  W1073 - the reference being reviewed. A verse, its translation, a review and a recall are said only under the
  //  reference they were asked for: a verse that answered after another was opened was said under that other's
  //  reference
  const reviewing = useRef<string | null>(null);
  const [reviewAyah, setReviewAyah] = useState<({ text_arabic: string; surah_name: string } & CorpusProvenance) | null>(null);
  //  P3.9 — the route already returns the e-factor and the basis; the screen typed neither, so a
  //  learner saw an interval with no indication of what it was computed from, and the one line
  //  that matters - 'a review count, not a hifz certification' - never reached them.
  const [reviewResult, setReviewResult] = useState<{ new_interval_days: number; next_review_date: string; xp_awarded: number; new_efactor?: number; memorised_basis?: string; total_ayaat_memorised?: number } | null>(null);
  const [meaning, setMeaning] = useState<{ translation_text: string; translator: string; work: string; first_published: number; source: string; edition: string; label: string; register_note: string; licence_basis: string } | null>(null);
  const showMeaning = async () => {
    if (!reviewRef) return;
    const forRef = reviewRef;
    setBusy('meaning'); setReviewErr('');
    const [ms, ma] = forRef.split(':');
    try {
      const d = await apiJson(`/api/v1/qep/translation/${ms}/${ma}`);
      if (reviewing.current === forRef) setMeaning(d);
    } catch (e) { if (reviewing.current === forRef) setReviewErr(`No translation of ${forRef} was read: ${errorMessage(e)}`); }
    setBusy('');
  };
  //  W717 (OWNER RULING 2026-10-13) - a REFERENCE recitation to listen to, the words lighting as it plays.
  //  W1774 (M24, FU-1925) - the player is components/qep/ReferencePlayer.tsx, shared with the hidden-verse card; this
  //  card gives it the text shown and lights the word it names (it names one only when the publisher's timings are
  //  for this text, word for word)
  const [litWord, setLitWord] = useState<number | null>(null);
  const shownWords = reviewAyah ? reviewAyah.text_arabic.trim().split(/\s+/) : [];
  const openReview = async (ref: string) => {
    reviewing.current = ref;
    setReviewRef(ref); setReviewAyah(null); setReviewResult(null); setRecall(null); setRecallText(''); setMeaning(null);
    setLitWord(null); setReviewErr('');
    setRecallSaid(null);
    const [s, a] = ref.split(':');
    try {
      const d = await apiJson(`/api/v1/qep/ayah/${s}/${a}`);
      if (reviewing.current === ref) setReviewAyah(d);
    } catch (e) { if (reviewing.current === ref) setReviewErr(`The verse ${ref} could not be read: ${errorMessage(e)}`); }
  };
  const submitReview = async (quality: number) => {
    if (!reviewRef) return;
    const forRef = reviewRef;
    setBusy('review'); setReviewErr('');
    try {
      const d = await apiJson('/api/v1/qep/hifz/review', { method: 'POST', body: { uid: uid ?? LOCAL_UID, ayah_ref: forRef, quality } });
      if (reviewing.current === forRef) setReviewResult(d);
      loadCore();
    } catch (e) {
      //  G58 (FU-2879) - offline, the learner's own review is kept on this device (with the offline copy kept) and sent
      //  when the browser is back online, where the server checks it again; anything else is said as before
      const own = uid ?? LOCAL_UID;
      if (typeof navigator !== 'undefined' && navigator.onLine === false) {
        try {
          await queueOwnProgress(own, { kind: 'hifz_review', uid: own, ayah_ref: forRef, quality, made_at: new Date().toISOString().replace(/\.\d+Z$/, 'Z') });
          if (reviewing.current === forRef) setReviewErr(`You are offline: the review of ${forRef} is kept on this device and sent when you are back online, where it is checked again before it is recorded.`);
        } catch (q) {
          if (reviewing.current === forRef) setReviewErr(`The review of ${forRef} was not recorded: you are offline, and ${errorMessage(q)}.`);
        }
      } else if (reviewing.current === forRef) setReviewErr(`The review of ${forRef} was not recorded: ${errorMessage(e)}`);
    }
    setBusy('');
  };
  //  G58 (FU-2879) - back online, the queued reviews are sent, each checked again by the server, and the learner told
  const [queueSaid, setQueueSaid] = useState('');
  useEffect(() => {
    if (!uid) return undefined;
    return replayOwnProgressWhenOnline(uid, async c => {
      await apiJson('/api/v1/qep/offline/replay', { method: 'POST', body: c });
    }, r => {
      setQueueSaid(`${r.applied} review(s) made offline were checked again and recorded`
        + (r.refused.length ? `; ${r.refused.length} were refused and not recorded (${r.refused.join('; ')})` : '') + '.');
      loadCore();
    });
  }, [uid]);   // eslint-disable-line react-hooks/exhaustive-deps

  // ── written-recall check (TEXT only — never a recitation judgement) ──
  const [recallText, setRecallText] = useState('');
  const [recall, setRecall] = useState<Recall | null>(null);
  //  W1723 (FU-1960) - what the answer says beside its figures: that they are not stored, and what they measure
  const [recallSaid, setRecallSaid] = useState<{ stored_basis?: string; measures?: string } | null>(null);
  const checkRecall = async () => {
    if (!reviewAyah) return;
    const forRef = reviewRef;
    setBusy('recall'); setReviewErr('');
    try {
      // W630 (FU-545) — the server fetches the reference from surah + ayah; the page no longer supplies it
      const [rs, ra] = (forRef ?? '').split(':').map(Number);
      const d = await apiJson('/api/v1/qep/tajweed/analyse', { method: 'POST', body: { surah: rs, ayah: ra, recited_text: recallText } });
      if (reviewing.current === forRef) setRecall(d.comparison);
      if (reviewing.current === forRef) setRecallSaid({ stored_basis: d.stored_basis, measures: d.measures });
    } catch (e) { if (reviewing.current === forRef) setReviewErr(`The recollection was not compared: ${errorMessage(e)}`); }
    setBusy('');
  };

  // ── lesson plans (provenance disclosed) ──
  const [rule, setRule] = useState('idgham');
  // W613 (FU-477) — review_state / review_note / withheld_note are TYPED and RENDERED: a withheld lesson
  // showed the "outline" chip and an empty box, and never the reason nothing appeared.
  const [lesson, setLesson] = useState<{ lesson_plan: string | null; served_by: string; floor_served: boolean; floor_note?: string; disclaimer: string; review_state?: string; review_note?: string; withheld_note?: string | null;
    //  W1723 - what the door withheld, and the verses an approved lesson names, in the sourced edition's words
    arabic?: { arabic_passages_withheld: number; basis: string | null }; examples_basis?: string;
    example_passages?: { ref: string; passage_id: string; text_arabic: string | null; byte_checked: boolean; credit?: string }[];
    //  W1772 - an approved lesson's label
    approved_label?: { sources: string[]; sources_basis: string; ai_assisted: boolean; reviewer: string; version: string; approved_on: string } | null } | null>(null);
  const runLesson = async () => {
    setBusy('lesson'); setLessonErr(''); setLesson(null);
    try { setLesson(await apiJson('/api/v1/qep/tajweed/lesson', { method: 'POST', body: { rule_name: rule } })); }
    catch (e) { setLessonErr(`No lesson outline: ${errorMessage(e)}`); }
    setBusy('');
  };

  // ── translation (refuses honestly on floor-only) ──
  const [trText, setTrText] = useState('');
  const [trResult, setTrResult] = useState<{ translation: string | null; served_by: string; label: string; withheld_note?: string | null } | null>(null);
  const [trRefusal, setTrRefusal] = useState('');
  const runTranslate = async () => {
    setBusy('translate'); setTrResult(null); setTrRefusal('');
    try { setTrResult(await apiJson('/api/v1/qep/translation/translate', { method: 'POST', body: { text: trText, target_language: 'English' } })); }
    catch (e) { setTrRefusal(errorMessage(e)); }   // the 503 refusal is the honesty working
    setBusy('');
  };

  const selSurah = (suwar ?? []).find(s => s.number === surahNo);

  return (
    <div className="space-y-6">
      {loadErrs.length > 0 && (
        <p role="alert" data-testid="qep-sections-unread" className="text-amber-400 text-[10px] font-bold">{loadErrs.length} section(s) failed to load — {loadErrs.slice(0, 2).join(' · ')}</p>
      )}
      {/* W1777, W1778 (M33) - the teaching circle and the private notes: the server's answer for this account */}
      <CirclePanel signedIn={signedIn} onPractise={ref => void openReview(ref)} />
      {/* M44 (W1828, W1829) - the circle's extras, held: the server's answer for this account */}
      <CircleTeaching signedIn={signedIn} />
      <TeachingSession signedIn={signedIn} />{/* G52 (P6.8) - live teaching sessions, held (H15): the server's answer */}
      <Boards signedIn={signedIn} />{/* G51 (P6.7 cl 1-2) - boards and their events, held (H64, H65): the server's answer */}
      <AskAScholar signedIn={signedIn} />{/* G51 (P6.7 cl 3) - Ask a Scholar by people, held (H14): the server's answer */}
      {/* W2702 - delivered for review: with sign-in off the panels are drawn and the server decides */}
      <Competitions signedIn={signedIn || authOff} circleReads={signedIn} />
      <LessonAuthoring signedIn={signedIn || authOff} />
      <TrackPage signedIn={signedIn || authOff} />
      <StudyCompanion signedIn={signedIn || authOff} />
      <QuranCompanion signedIn={signedIn || authOff} onOpenSurah={n => { setSurahNo(n); void loadSurah(n); }} />{/* W1911 (P6.6) - the companion, held */}
      <Reflection signedIn={signedIn || authOff} />{/* G50 (P6.6 cl 3-4) - reflection for adults, held */}
      <Worship signedIn={signedIn || authOff} />{/* G50 (P6.6 cl 5-6) - worship tools and guidance, held */}
      <div data-testid="qep-immersive"><Articulation compact /><MemoryPalace signedIn={signedIn || authOff} /><HistoricalSettings /></div>{/* W1918 (P6.9) - immersive learning, held */}
      {/* W1776 (M29) - the offline copy, offered here only; the learner's own record only under their opt-in */}
      {device.open && (
        <OfflinePackOffer uid={uid} said={device.offline_said ?? ''} optedIn={consent ? consent.opted_in : (signedIn ? null : false)}
          progress={progress} progressUnread={!progress && loadErrs.length > 0} onCopy={rec => setProgress(rec)} />
      )}

      {/* W685 (OWNER RULING 2026-10-12) — A LEARNER SEES THEIR OWN PROGRESS, NEVER A RANK. The ranking of learners
          that stood here is retired (its route answers that it is, and its code is kept). What is shown is this
          learner's own two months, counted by the server from their own recorded history, with the server's
          sentence saying so. */}
      {gami?.own_progress && (
        <Card className="p-4" data-testid="qep-own-progress">
          <p className="text-[9px] font-black uppercase tracking-widest text-slate-600 mb-2">your progress — this month against last</p>
          <div className="grid grid-cols-2 gap-2">
            {[gami.own_progress.this_month, gami.own_progress.last_month].map((m, i) => (
              <div key={m.month} data-testid={i === 0 ? 'qep-own-this-month' : 'qep-own-last-month'} className="p-2 rounded-lg border border-slate-900">
                <p className="text-[9px] font-black uppercase tracking-widest text-slate-500">{i === 0 ? 'this month' : 'last month'} · {m.month}</p>
                <p className="text-[11px] text-white">{m.days_reviewed} day(s) reviewed · {m.awards_recorded} review(s) recorded</p>
              </div>
            ))}
          </div>
          <p data-testid="qep-own-progress-basis" className="text-[9px] text-slate-500 mt-2 leading-relaxed">{gami.own_progress.basis}</p>
        </Card>
      )}

      {/* gamification strip — REAL persisted awards only */}
      {/* W444 — the QEP ops strip: each component's honest state line, and the constraints that
          govern the whole platform, on screen instead of API-only. */}
      {qepStatus && (
        <Card className="p-4">
          <p className="text-[9px] font-black uppercase tracking-widest text-slate-600 mb-2">QEP components — honest state</p>
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(qepStatus.components || {}).map(([k, v]) => (
              <span key={k} title={String(v)}
                className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${/only|no |never|unavailable/i.test(String(v)) ? 'bg-slate-800 text-slate-400' : 'bg-emerald-500/15 text-emerald-400'}`}>
                {k}
              </span>
            ))}
          </div>
          {(qepStatus.constraints || []).length > 0 && (
            <p className="text-[9px] text-amber-400/80 italic mt-2">{(qepStatus.constraints || []).join(' · ')}</p>
          )}
        </Card>
      )}

      {gami && (
        <div className="flex items-center gap-2 flex-wrap">
          <Chip tone="ok" title={gami.level_basis}>level {gami.level}</Chip>
          <Chip tone="ok">{gami.xp} XP</Chip>
          <Chip tone="dim" title={gami.days_reviewed_basis}>{gami.days_reviewed_this_month} day(s) reviewed this month</Chip>
          <Chip tone="dim">{gami.awards_recorded} awards recorded</Chip>
          <span className="text-[9px] text-slate-600">{gami.scope}</span>
        </div>
      )}

      <div className="grid grid-cols-1 @[960px]:grid-cols-2 gap-4">
        {/* ── Qur'an reader + scheduling ── */}
        <Card className="p-5">
          <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1 flex items-center gap-2"><BookOpen size={14} /> Qur'an — authentic text</h3>
          <p className="text-[9px] text-slate-600 mb-3">Arabic text from alquran.cloud (constitutional source) — never AI-generated. Unreachable source reports 503 honestly.</p>
          <div className="flex items-center gap-2 mb-3 flex-wrap">
            {/* W1774 (M24) - every control the adult journey drives has an accessible name (scripts/qep_journey.mjs) */}
            <select aria-label="Surah to read" value={surahNo} onChange={e => setSurahNo(Number(e.target.value))}
              className="text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300 max-w-56">
              {(suwar ?? []).map(s => <option key={s.number} value={s.number}>{s.number}. {s.name_transliteration} ({s.ayah_count} ayaat)</option>)}
              {suwar === null && !suwarFailed && <option>loading surahs…</option>}
              {suwarFailed && <option>surah list not read — {suwarFailed}</option>}
            </select>
            {suwarFailed && (
              <button type="button" onClick={loadSuwar} className="text-[9px] font-black uppercase px-2 py-1 rounded border border-slate-700 text-slate-400 hover:text-white">Retry</button>
            )}
            <Button onClick={() => loadSurah(surahNo)} disabled={busy === 'surah'} className="flex items-center gap-1.5 bg-aura text-sovereign text-[10px]">
              {busy === 'surah' ? <Loader2 size={11} className="animate-spin" /> : <BookOpen size={11} />} Read
            </Button>
          </div>
          {ayaat && (
            <>
              <div className="max-h-64 overflow-y-auto p-3 rounded-xl bg-slate-950 border border-slate-900 mb-1">
                {/* W1826 (M40, P5.17 clause 6) - each node of sourced Arabic is hidden from assistive technology, whose
                    voice is synthesised, and labelled just before it with its passage and the human recitation */}
                {surahMeta?.basmala && (<>
                  <ArabicLabel passage={passageWords(String(readSurah))} what="The Basmala above" />
                  <p data-testid="reader-basmala" title={surahMeta.basmala_note || undefined} aria-hidden="true" lang="ar"
                     className="text-base text-slate-400 leading-loose font-arabic mb-2" dir="rtl">{surahMeta.basmala}</p>
                </>)}
                {ayaat.map(a => (
                  <React.Fragment key={a.number_in_surah}>
                    <ArabicLabel passage={passageWords(`${readSurah}:${a.number_in_surah}`)} />
                    <p aria-hidden="true" lang="ar" className="text-lg text-white leading-loose font-arabic mb-2" dir="rtl">
                      {a.text_arabic} <span className="text-[10px] text-aura">({a.number_in_surah})</span>
                    </p>
                  </React.Fragment>
                ))}
              </div>
              <p data-testid="reader-provenance" className="text-[9px] text-slate-500 mb-1">
                {surahMeta?.source ?? 'source not stated'} · edition {surahMeta?.edition ?? 'not stated'} · {surahMeta?.riwayah ? `riwayah ${surahMeta.riwayah}` : 'riwayah not declared'}
                {surahMeta?.basmala && surahMeta?.basmala_note ? ` · Basmala ${surahMeta.basmala_note}` : ''}
              </p>
              {surahMeta?.provenance_basis && <p data-testid="reader-provenance-basis" className="text-[9px] text-slate-600 mb-1">{surahMeta.provenance_basis}</p>}
              {surahMeta?.licence && <p data-testid="reader-licence" className="text-[9px] text-slate-600 mb-3">Licence: {surahMeta.licence}</p>}
              {/* W1725 (FU-1921) - the credit the register rows give, in the answer's words */}
              {surahMeta?.credit && <p data-testid="reader-credit" className="text-[9px] text-slate-600 mb-3">{surahMeta.credit}</p>}
            </>
          )}
          <div className="flex items-center gap-2 flex-wrap">
            {/* W957 (P5.17 clause 1) - cards are for a trouble spot the learner marks; a portion goes on the plan */}
            <span className="text-[9px] font-black uppercase text-slate-500"
                  title="Cards are for the few ayaat you keep stumbling on. A portion goes on the plan's three tracks.">mark a trouble spot: ayaat</span>
            <input type="number" aria-label="Trouble spot: first ayah" min={1} max={selSurah?.ayah_count ?? 286} value={rangeStart} onChange={e => setRangeStart(Number(e.target.value))}
              className="w-16 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-1.5 text-slate-300" />
            <span className="text-slate-600 text-[10px]">to</span>
            <input type="number" aria-label="Trouble spot: last ayah" min={1} max={selSurah?.ayah_count ?? 286} value={rangeEnd} onChange={e => setRangeEnd(Number(e.target.value))}
              className="w-16 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-1.5 text-slate-300" />
            <Button onClick={schedule} disabled={busy === 'schedule'} className="flex items-center gap-1.5 bg-slate-900 text-aura text-[10px]">
              {busy === 'schedule' ? <Loader2 size={11} className="animate-spin" /> : <Brain size={11} />} Make cards for this spot (SM-2)
            </Button>
          </div>
          {readerErr && <p role="alert" data-testid="qep-reader-error" className="text-vital text-[10px] font-bold mt-2">{readerErr}</p>}
        </Card>

        {/* ── Hifz reviews — real SM-2 ── */}
        <Card className="p-5">
          <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1 flex items-center gap-2"><Brain size={14} /> Hifz — spaced repetition (real SM-2)</h3>
          {progress && (
            <div className="flex items-center gap-2 flex-wrap mb-3">
              <Chip tone="dim">{progress.total_ayaat_in_schedule} scheduled</Chip>
              <Chip tone="ok">{progress.total_ayaat_memorised} memorised (≥1 successful review)</Chip>
              {/* W648 (FU-627, ruled) — whose record this is, in the server's words */}
              {progress.identity_verified === false && progress.identity_basis && (
                <p data-testid="hifz-identity-basis" className="basis-full text-[9px] text-amber-300/90">{progress.identity_basis}</p>
              )}
              <Chip tone={progress.due_today > 0 ? 'warn' : 'dim'}>{progress.due_today} due today</Chip>
              <Chip tone="dim">{progress.total_sessions} sessions</Chip>
              {/* W852 (FU-1167) - the learner's own record, to keep or to remove; offered once sign-in is on */}
              {signedIn ? (
                <span className="basis-full flex flex-wrap gap-1.5 items-center">
                  {consent && (
                    <span data-testid="qep-consent" className="basis-full flex flex-col gap-1 p-2 rounded border border-slate-800">
                      <span data-testid="qep-consent-wording" className="text-[9px] text-slate-300 whitespace-pre-line">{consent.wording}</span>
                      <span data-testid="qep-consent-state" className="text-[9px] text-slate-500">{consent.wording_basis} · {consent.opted_in_basis}</span>
                      <span className="flex gap-1.5">
                        {!consent.opted_in && consent.may_opt_in && (
                          <button type="button" data-testid="qep-consent-opt-in" onClick={() => void consentAct('opt-in')}
                            className="text-[9px] font-black uppercase px-2 py-0.5 rounded border border-aura/40 text-aura hover:bg-aura/10">I agree: keep my practice</button>
                        )}
                        {consent.opted_in && (
                          <button type="button" data-testid="qep-consent-withdraw" onClick={() => void consentAct('withdraw')}
                            className="text-[9px] font-black uppercase px-2 py-0.5 rounded border border-slate-700 text-slate-300 hover:text-white">withdraw my agreement</button>
                        )}
                      </span>
                      {consentMsg && <span data-testid="qep-consent-message" className="text-[9px] text-slate-400">{consentMsg}</span>}
                    </span>
                  )}
                  <button type="button" data-testid="hifz-export" onClick={exportRecord}
                    className="text-[9px] font-black uppercase px-2 py-0.5 rounded border border-slate-700 text-slate-300 hover:text-white">download my record</button>
                  <button type="button" data-testid="hifz-delete" onClick={() => setAskingDelete(true)}
                    className="text-[9px] font-black uppercase px-2 py-0.5 rounded border border-vital/40 text-vital hover:bg-vital/10">delete my record</button>
                  {recordMsg && <span data-testid="hifz-record-message" className="text-[9px] text-slate-400">{recordMsg}</span>}
                  {askingDelete && (
                    <AskPerson question="Delete your whole memorisation and award record?" kind="confirmation"
                      options={[
                        { id: 'delete', label: 'Delete my record', differs: 'every session, card and award the record holds is removed from this platform', undo: 'it cannot be undone here: a record you downloaded first is the only copy' },
                        { id: 'keep', label: 'Keep it', differs: 'nothing changes, and you can download the record first', undo: 'there is nothing to undo', recommended: true },
                      ]}
                      typeBack={{ optionId: 'delete', text: 'delete my record', label: 'Type "delete my record" to delete it' }}
                      onChoose={id => { if (id === 'delete') void deleteRecord(); else setAskingDelete(false); }} />
                  )}
                </span>
              ) : (
                <p data-testid="hifz-record-sign-in" className="basis-full text-[9px] text-slate-500">Exporting or deleting this record is offered once sign-in is on: with sign-in off it is tied to no person.</p>
              )}
            </div>
          )}
          <div className="flex flex-wrap gap-1.5 mb-3">
            {(progress?.due_refs ?? []).map(ref => (
              <button key={ref} type="button" onClick={() => openReview(ref)}
                className={`text-[10px] font-mono px-2 py-1 rounded-lg border transition-colors ${reviewRef === ref ? 'border-aura/40 text-aura bg-aura/5' : 'border-slate-800 text-slate-400 hover:text-white'}`}>{ref}</button>
            ))}
            {progress && progress.due_refs.length === 0 && <p className="text-[10px] text-slate-600 italic">nothing due — schedule ayaat on the left</p>}
            {progress && progress.due_today > progress.due_refs.length && (
              <p className="text-[9px] text-slate-600">showing the first {progress.due_refs.length} of {progress.due_today} due</p>
            )}
          </div>
          {reviewErr && <p role="alert" data-testid="qep-review-error" className="text-vital text-[10px] font-bold mb-2">{reviewErr}</p>}
          {queueSaid && <p role="status" data-testid="qep-queue-said" className="text-[10px] font-bold mb-2">{queueSaid}</p>}
          {reviewRef && reviewAyah && (
            <div className="p-3 rounded-xl bg-slate-950 border border-slate-900">
              {/* W717 - the same fetched text in both branches: split on spaces and joined with spaces, never altered */}
              {/* W1826 (M40) - the verse hidden from assistive technology; its label names the passage, and the word the
                  recitation lights by its place in the verse (the reference, never a transliteration) */}
              <ArabicLabel passage={passageWords(reviewRef) + (litWord !== null ? `, word ${litWord + 1} of ${shownWords.length}, lit as the recitation plays,` : '')} />
              <p aria-hidden="true" lang="ar" className="text-xl text-white leading-loose font-arabic mb-2" dir="rtl">
                {litWord !== null
                  ? shownWords.map((w, i) => <span key={i} data-testid={litWord === i ? 'listen-word-lit' : undefined} className={litWord === i ? 'text-aura' : undefined}>{w}{' '}</span>)
                  : reviewAyah.text_arabic}
              </p>
              <p data-testid="review-provenance" className="text-[9px] text-slate-500 mb-2" title={reviewAyah.provenance_basis || undefined}>
                {reviewAyah.source ?? 'source not stated'} · edition {reviewAyah.edition ?? 'not stated'} · {reviewAyah.riwayah ? `riwayah ${reviewAyah.riwayah}` : 'riwayah not declared'}
              </p>
              {/* W1725 (FU-1921) - the credit, and W1726 (FU-1922) - the source's juz and page with their basis, from the answer */}
              {reviewAyah.credit && <p data-testid="review-credit" className="text-[9px] text-slate-600 mb-1">{reviewAyah.credit}</p>}
              {reviewAyah.juz_page_basis && (
                <p data-testid="review-juz-page" className="text-[9px] text-slate-600 mb-2">juz {reviewAyah.juz ?? 'not given'} · page {reviewAyah.page ?? 'not given'} · {reviewAyah.juz_page_basis}</p>
              )}
              <ReferencePlayer verseRef={reviewRef} shownWords={shownWords} onLit={setLitWord} />
              {/* W1775 (M29) - beside the player only: the learner hears themselves; kept in this tab, never sent or scored */}
              {device.open && <HearYourself key={reviewRef} said={scoring.open ? (scoring.hear_yourself_said ?? '') : (device.hear_yourself_said ?? '')} words={shownWords} onTake={scoring.open ? setTake : undefined} onBusy={hearBusy} onShare={shareTake ?? undefined} />}
              {/* W1951 (P6.16) - beside the recorder, only where the server opens recitation scoring */}
              {device.open && scoring.open && <RecitationScoring key={`rs-${reviewRef}`} verseRef={reviewRef} take={take} hold={scoring} />}
              {/* W640 — a SOURCED translation of the meanings, shown only when asked for, in its own block
                  under its own label: the translator, the year, the licence basis and the server's statement
                  that it is not the Qur'an all travel with the words. Never composed by a model. */}
              {!meaning && (
                <button type="button" onClick={showMeaning} disabled={busy === 'meaning'}
                  className="text-[9px] font-bold text-sky-400 hover:text-sky-300 mb-2 underline underline-offset-2">
                  {busy === 'meaning' ? 'Fetching…' : 'Show a translation of the meanings'}
                </button>
              )}
              {meaning && (
                <div data-testid="ayah-translation" className="mb-2 p-2 rounded-lg border border-sky-500/20 bg-sky-500/5">
                  <p className="text-[11px] text-slate-200 leading-relaxed">{meaning.translation_text}</p>
                  <p className="text-[9px] text-slate-500 mt-1">
                    {meaning.translator}, {meaning.work} ({meaning.first_published}) · {meaning.source} · edition {meaning.edition}
                  </p>
                  <p className="text-[9px] text-amber-400/90 mt-1">{meaning.label}</p>
                  <p className="text-[9px] text-slate-600 mt-1">{meaning.register_note}. Licence basis: {meaning.licence_basis}</p>
                </div>
              )}
              <p className="text-[9px] text-slate-600 mb-2">{reviewRef} · recall quality (0 = blackout, 5 = perfect):</p>
              <div className="flex gap-1.5 mb-2">
                {[0, 1, 2, 3, 4, 5].map(q => (
                  <button key={q} type="button" onClick={() => submitReview(q)} disabled={busy === 'review'}
                    className={`w-8 h-8 rounded-lg text-[11px] font-black border transition-colors ${q >= 3 ? 'border-emerald-500/30 text-emerald-400 hover:bg-emerald-500/10' : 'border-amber-500/30 text-amber-400 hover:bg-amber-500/10'}`}>{q}</button>
                ))}
              </div>
              {reviewResult && (
                <>
                {/* P3.9 — the SM-2 state a learner is entitled to see: the interval AND the e-factor it
                    was computed with, so the schedule is checkable rather than asserted. */}
                <p data-testid="hifz-efactor" className="text-[10px] text-slate-400 mb-1">
                  e-factor {typeof reviewResult.new_efactor === 'number' ? reviewResult.new_efactor : '—'}
                  {' '}· the SM-2 easiness this ayah now carries, which is what the interval is computed from
                </p>
                {/* P3.9 — AND THE BASIS, which is the one line that stops a review count reading as an
                    attainment. The route has always returned it; no screen showed it. */}
                {reviewResult.memorised_basis && (
                  <p data-testid="hifz-memorised-basis" className="text-[10px] text-amber-400 mb-2 leading-relaxed">
                    {typeof reviewResult.total_ayaat_memorised === 'number'
                      ? `${reviewResult.total_ayaat_memorised} ayah/ayaat counted: ` : ''}
                    {reviewResult.memorised_basis}
                  </p>
                )}
                <p className="text-[10px] text-emerald-400 mb-2">
                  <CheckCircle2 size={10} className="inline mr-1" />next review in {reviewResult.new_interval_days} day(s) ({reviewResult.next_review_date}){reviewResult.xp_awarded > 0 && ` · +${reviewResult.xp_awarded} XP`}
                </p>
                </>
              )}
              <div className="pt-2 border-t border-slate-900">
                <p className="text-[9px] font-black uppercase text-slate-500 mb-1">written recall check — TEXT only</p>
                <textarea aria-label="Your written recall of the verse being reviewed" value={recallText} onChange={e => setRecallText(e.target.value)} rows={2} dir="rtl"
                  className="w-full text-base font-arabic bg-slate-900 border border-slate-800 rounded-lg p-2 text-white mb-1.5"
                  placeholder="اكتب الآية من الذاكرة…" />
                <Button onClick={checkRecall} disabled={busy === 'recall' || !recallText.trim()} className="bg-slate-900 text-aura text-[10px]">
                  {busy === 'recall' ? <Loader2 size={11} className="animate-spin" /> : 'Compare with the authentic text'}
                </Button>
                {recall && (recall.comparable ? (
                  <div className="mt-2">
                    {/* W617 (FU-478) — the letters figure leads, and each figure says what it compares */}
                    <p className="text-[11px] text-white" data-testid="recall-letters">letters similarity {Math.round((recall.text_similarity ?? 0) * 100)}% <span className="text-[9px] text-slate-500">(diacritics and Uthmani marks not counted)</span></p>
                    {recall.exact_similarity != null && (
                      <p className="text-[9px] text-slate-500" title={recall.exact_similarity_basis} data-testid="recall-exact">with every mark counted: {Math.round(recall.exact_similarity * 100)}% — {recall.exact_similarity_basis}</p>
                    )}
                    {(recall.missing_rule_markers ?? []).map((m, i) => <p key={i} className="text-[9px] text-amber-400">{m}</p>)}
                    {recall.markers_basis && <p className="text-[8px] text-slate-600" data-testid="recall-markers-basis">{recall.markers_basis}</p>}
                    <p className="text-[8px] text-slate-600 italic mt-1">{recall.scope}</p>
                  </div>
                ) : <p className="text-[10px] text-amber-400 mt-2">{recall.reason}</p>)}
                {/* W1723 (FU-1960) - decision 10: the figures are shown for this check and not stored, in the answer's words */}
                {recall && recallSaid?.stored_basis && <p data-testid="recall-not-stored" className="text-[8px] text-slate-500 mt-1">{recallSaid.stored_basis}</p>}
              </div>
            </div>
          )}
        </Card>
      </div>

      <div className="grid grid-cols-1 @[960px]:grid-cols-2 gap-4">
        {/* ── Tajweed lesson outlines — provenance disclosed ── */}
        <Card className="p-5">
          <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1 flex items-center gap-2"><Sparkles size={14} /> Tajweed lesson plans — AI-assisted, labelled</h3>
          <div className="flex items-center gap-2 mb-2">
            <input value={rule} onChange={e => setRule(e.target.value)}
              className="flex-1 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300" placeholder="rule, e.g. idgham, ikhfa, madd" />
            <Button onClick={runLesson} disabled={busy === 'lesson' || !rule.trim()} className="flex items-center gap-1.5 bg-aura text-sovereign text-[10px]">
              {busy === 'lesson' ? <Loader2 size={11} className="animate-spin" /> : <Sparkles size={11} />} Generate
            </Button>
          </div>
          {lessonErr && <p role="alert" data-testid="qep-lesson-error" className="text-vital text-[10px] font-bold mb-2">{lessonErr}</p>}
          {lesson && (
            <div className="p-3 rounded-xl bg-slate-950 border border-slate-900">
              <div className="flex gap-1.5 mb-1.5">
                <Chip tone={lesson.floor_served ? 'warn' : 'ok'}>served by {lesson.served_by}</Chip>
                {lesson.lesson_plan == null
                  ? <Chip tone="warn">withheld — not scholar-reviewed</Chip>
                  : lesson.floor_served && <Chip tone="warn">outline, not a lesson</Chip>}
              </div>
              {lesson.floor_note && <p className="text-[9px] text-amber-200/70 italic mb-1.5">{lesson.floor_note}</p>}
              {lesson.lesson_plan == null
                ? <p className="text-[11px] text-amber-200/80" data-testid="qep-lesson-withheld">{lesson.withheld_note || lesson.review_note || 'Withheld: this lesson has not been approved by a scholar.'}</p>
                : <QuotedText className="text-[11px] text-slate-300 whitespace-pre-wrap max-h-40 overflow-y-auto" text={lesson.lesson_plan} />}
              {/* W1772 (M14, FU-1927) - an approved lesson's label, from the answer: sources, that a model wrote it, the reviewer's role word, the version */}
              {lesson.lesson_plan != null && lesson.approved_label && (
                <p data-testid="qep-lesson-label" className="text-[9px] text-slate-500 mt-1">
                  {lesson.approved_label.ai_assisted ? 'AI-assisted' : 'not AI-assisted'} · approved by {lesson.approved_label.reviewer} on {lesson.approved_label.approved_on} · version {lesson.approved_label.version} · {lesson.approved_label.sources.length ? lesson.approved_label.sources.join(', ') : lesson.approved_label.sources_basis}
                </p>
              )}
              {/* W1723 - a verse an approved lesson names is shown in the sourced edition's words, checked byte for byte */}
              {lesson.lesson_plan != null && (lesson.example_passages ?? []).filter(p => p.byte_checked && p.text_arabic).map(p => (
                <div key={p.passage_id} data-testid="qep-lesson-passage" className="mt-1.5">
                  <ArabicLabel passage={passageWords(p.ref)} />
                  <p aria-hidden="true" dir="rtl" lang="ar" className="text-base text-white leading-loose font-arabic">{p.text_arabic}</p>
                  <p className="text-[8px] text-slate-500">{p.ref} · {p.credit}</p>
                </div>
              ))}
              {lesson.examples_basis && <p data-testid="qep-lesson-examples" className="text-[8px] text-slate-500 mt-1.5">{lesson.examples_basis}</p>}
              {lesson.arabic?.basis && <p data-testid="qep-lesson-arabic-withheld" className="text-[8px] text-amber-300/80 mt-1">{lesson.arabic.basis}</p>}
              <p className="text-[8px] text-slate-600 italic mt-1.5">{lesson.disclaimer}</p>
            </div>
          )}
        </Card>

        {/* ── Translation — refuses rather than fabricates ── */}
        <Card className="p-5">
          <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1 flex items-center gap-2"><Languages size={14} /> Educational translation — model-only</h3>
          {/* W444 — the COMPUTED availability, shown before anyone types sacred text into a box
              that will refuse; both this chip and the click-time 503 read the same model probe. */}
          <p className="mb-1">
            <Chip tone={trStatus == null ? 'dim' : trStatus.translation_available ? 'ok' : 'warn'}>
              {trStatus == null ? 'availability unknown'
                : trStatus.translation_available ? `available — ${trStatus.availability_basis || 'model discovered'}`
                : 'unavailable — the floor cannot translate; Translate will refuse'}
            </Chip>
          </p>
          <p className="text-[9px] text-slate-600 mb-2">{/* W631 (FU-546) */}Arabic / Qur'anic text is NOT translated here, by ruling, whatever model is available — a translation of the Qur'an's meanings comes only from a named, sourced edition, shown beside the verse in the review card above when you ask for it, never from this tool. This tool is for non-Arabic educational text, and even then only a model may translate; the floor refuses.{trStatus?.tajweed_note ? ` ${trStatus.tajweed_note}` : ''}</p>
          <textarea value={trText} onChange={e => setTrText(e.target.value)} rows={2}
            className="w-full text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300 mb-2" placeholder="Non-Arabic educational text…" />
          <Button onClick={runTranslate} disabled={busy === 'translate' || !trText.trim()} className="flex items-center gap-1.5 bg-slate-900 text-aura text-[10px]">
            {busy === 'translate' ? <Loader2 size={11} className="animate-spin" /> : <Languages size={11} />} Translate to English
          </Button>
          {trRefusal && <p className="text-[10px] text-amber-400 mt-2">{trRefusal}</p>}
          {trResult && (
            <div className="mt-2 p-3 rounded-xl bg-slate-950 border border-slate-900">
              <Chip tone="ok">served by {trResult.served_by}</Chip>
              {/* W692 (A.12.3) — a model's translation is shown only when a scholar approved it; otherwise the
                  server's reason is shown, never an empty box under a "served by" chip */}
              {trResult.translation
                ? <p data-testid="qep-translation-text" className="text-[11px] text-slate-300 mt-1.5 whitespace-pre-wrap">{trResult.translation}</p>
                : <p data-testid="qep-translation-withheld" className="text-[11px] text-amber-200/80 mt-1.5">{trResult.withheld_note}</p>}
              <p className="text-[8px] text-slate-600 italic mt-1">{trResult.label}</p>
            </div>
          )}
        </Card>
      </div>

      {/* W684 — memorisation practice: the plan in three tracks, the hidden verse, similar verses side by side */}
      {uid && <HifzPractice uid={uid} keepsFacts={signedIn && !!consent?.opted_in} />}
      {uid && <MemorisationExtras uid={uid} />}

      <p className="text-[9px] text-slate-600 flex items-center gap-2">
        <Trophy size={11} className="text-slate-700" />
        Recitation itself is never scored here — no phonetic model is provisioned, and a fabricated judgement about
        recitation of the Qur'an would be a false witness. Written-text tools only; verify all rules with a qualified teacher.
      </p>
    </div>
  );
};
