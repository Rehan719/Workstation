import KeptQuestions from '../../components/KeptQuestions';   // W1758 (M18)
import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { Card, Badge, Button } from '@workstation/ui';
import { BookOpen, Heart, Sparkles, MessageCircle, History, Info, ShieldCheck, Zap, Globe, HeartPulse, Network, Binary, Compass, Anchor, Wind, Layers, GraduationCap } from 'lucide-react';
import { useStore } from '@workstation/shared';
import { motion, AnimatePresence } from 'framer-motion';
import { QEPStudio } from '../../components/QEPStudio';
import { QEPFlagshipFeatures } from '../../components/QEPFlagshipFeatures';
import { LearnTeachModule } from '../../components/LearnTeachModule';
import { useAdaptiveUI } from '../../components/AdaptiveUIProvider';
import { DomainTool } from '../../components/DomainTool';
import { toolsFor } from '../../lib/toolRegistry';
import { useTab } from '../../lib/useTab';   // W1027 - the tab is in the address
import { errorMessage } from '../../lib/api';   // W1027 - a failed read said as what it was
import { ArabicLabel, passageWords } from '../../components/qep/ArabicLabel';   // F02 (W1971) - the Arabic kept from a synthesised voice
import { ScreenFontNote } from '../../components/qep/ScreenFontNote';   // G184
import { VerseText } from '../../components/qep/VerseText';

interface Madhab { id: string; name: string; region: string; founder: string }

// REL (Owner ruling 2026-10-11) — what a MODEL composes on these tools is withheld until a named scholar on the
// roster approves that exact text. The server says so in `review_note` (a key of its own: `floor_note` means
// the floor served) and, once approved, in `scholar_review.basis`. Both are printed as the server wrote them,
// and each is checked to be a string first, so an object never reaches React as a child.
const scholarReviewLines = (r: any) => (
  <>
    {typeof r?.review_note === 'string' && r.review_note !== '' && (
      <p data-testid="scholar-review-note" className="text-xs text-warn font-bold leading-snug">Scholar review — withheld: {r.review_note}</p>
    )}
    {r?.scholar_review?.state === 'approved' && typeof r?.scholar_review?.basis === 'string' && (
      <p data-testid="scholar-review-approved" className="text-xs text-ok font-bold leading-snug">Scholar review: {r.scholar_review.basis}</p>
    )}
  </>
);

// T2B (row 6) — the four tool blurbs described the floor's rule only. Since REL a MODEL-served answer is
// withheld as well, until a named scholar approves that exact text (the response says so in `review_note`
// and `scholar_review`, printed by scholarReviewLines above). One sentence, used by all four tabs.
const MODEL_ANSWER_RULE = 'When a model serves instead, everything it composes is withheld until a named scholar on the roster has approved that exact text: the result says so on a line headed Scholar review, and once the text is approved that line names who approved it.';
// ...and the tafsir blurb said nothing of the floor, which writes no study notes at all.
const TAFSIR_FLOOR_RULE = 'When only the deterministic floor is serving, no study notes are written: the notes, a translation and a transliteration are withheld, and the result names them.';

const RELIGION_TABS = ['wisdom', 'dialogue', 'tafsir', 'halal', 'hadith', 'qep'] as const;

//  F02 (W1971; the rows W1775 and W1809 found) - THIS HUB TAKES RELIGIOUS TEXT, SO NOTHING HERE TAKES IT BY VOICE: its four
//  tools draw no dictation button (M29's microphone ruling; DomainTool's `dictation`). And the sourced Arabic a research
//  tool shows is aria-hidden, labelled just before with its passage and where a human recitation is: the Quran studio
//  on this hub's QEP Flagship tab, which draws "Listen to a reference recitation" under the headings the label names.
const HUB_RECITATION_WHERE = " (both in the Quran Education Platform, on this hub's QEP Flagship tab)";

export const ReligionHub: React.FC = () => {
  const T = toolsFor('/religion');   // W470 — the one tool registry the front doors count from
  const navigate = useNavigate();
   const { layout, emotionalAdjustment } = useAdaptiveUI();
  const { user } = useStore();
  const [activeTab, setActiveTab] = useTab(RELIGION_TABS, 'wisdom');
  //  W1027 - null until the schools are read, so a list of none would be said as none and never as "Loading"
  const [madhabs, setMadhabs] = useState<Madhab[] | null>(null);

  //  W1027 - a failed read is said by what it was: every failure, a refusal included, read "Backend unreachable"
  const [schoolsError, setSchoolsError] = useState('');
  useEffect(() => {
    axios.get('/api/v1/religion/schools')
      .then(res => setMadhabs(res.data.madhabs ?? []))
      .catch(e => setSchoolsError(errorMessage(e)));   // W439: a failed fetch used to pulse "Loading…" forever
  }, []);

  return (
    <div className="space-y-12 pb-24">
      <header className="flex flex-col @[480px]:flex-row @[480px]:justify-between @[480px]:items-end gap-6">
        <div>
          <h1 className="text-3xl @[480px]:text-4xl @[680px]:text-6xl font-black mb-1 text-ink tracking-tighter break-words">Spire of Inquiry</h1>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
             <p className="text-accent font-black uppercase text-xs tracking-[0.3em]">Spiritual Inquiry • Ethical Guidance Channel • Religion Hub</p>
             {/* W493 (FU-154, sweep S10.5, C4) - these read "GUIDED MODE" / "ENCOURAGING TONE" as
                 though the hub adapted to them. Nothing does: only this badge reads the values.
                 No affordance is gated on the mode and no request carries the tone. They are
                 saved preferences, and the badges now say so. */}
             <Badge color="highlight" className="text-xs"
                    title="a saved preference - no affordance on this hub is gated on it yet">{layout} MODE (saved pref.)</Badge>
             <Badge color="aura" className="text-xs"
                    title="a saved preference - no request from this hub carries it yet">{emotionalAdjustment} TONE (saved pref.)</Badge>
          </div>
        </div>
        <div className="flex gap-4 flex-wrap min-w-0">
           <Button onClick={() => navigate('/projects?realm=religion&domain=content')} variant="outline"><History size={18} /> Religion projects</Button>
           <Button onClick={() => navigate('/ceo')} className="bg-accent text-accent-ink shadow-xl shadow-aura/20">
              <Sparkles size={18} /> Open the Living Organisation (AI CEO)
           </Button>
        </div>
      </header>

      <div className="grid grid-cols-1 @[440px]:grid-cols-12 gap-10">
         <div className="@[440px]:col-span-8 space-y-10 min-w-0">
            <Card className="h-[500px] flex flex-col justify-center items-center relative overflow-hidden bg-accent/5 border-accent/10 group">
               <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(100,255,218,0.03)_0%,transparent_70%)]"></div>
               <div className="absolute top-10 left-10 z-10 space-y-2">
                  <h3 className="text-3xl font-black text-ink flex items-center gap-4 uppercase tracking-tight">
                     Religion Hub
                  </h3>
                  <p data-testid="religion-banner-note" className="text-xs font-bold text-ink-muted uppercase tracking-widest">The tools are in the tabs below • this panel is decoration: nothing is connected behind it</p>
               </div>

               <div className="relative z-10 flex flex-col items-center gap-8">
                  <motion.div animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 60, ease: "linear" }}>
                     <Compass size={180} className="text-accent opacity-20" />
                  </motion.div>
                  <HeartPulse size={120} className="text-accent opacity-40 absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 animate-pulse-slow" />
               </div>

               {/* W411 — "Active Alliances 42" and "Moral Resonance 0.99" were rendered here as
                   live figures. Nothing counts alliances and nothing measures moral resonance;
                   both were literals. No real source exists for either, so neither is shown. */}
            </Card>

            <Card className="p-10 space-y-10 min-w-0">
               {/* W2407 first-impression pass (2026-12-05; the page audit's B10) - the six tabs ran past the card into the
                   next column (at 1280 px Tafsir and Halal Review, at 1600 px Halal Review and Hadith, lay under it and
                   took no click): the heading and the strip wrap, and the strip wraps its own tabs, inside the card */}
               <div className="flex flex-wrap justify-between items-center gap-4" data-testid="religion-scholarly-head">
                  <h3 className="text-2xl font-black text-ink flex items-center gap-4 uppercase tracking-tight">
                     <BookOpen size={24} className="text-accent" />
                     Scholarly Operations
                  </h3>
                  <div className="flex flex-wrap min-w-0 max-w-full gap-2 p-1 rounded-2xl bg-surface border border-subtle" data-testid="religion-scholarly-tabs">
                     <button type="button" onClick={() => setActiveTab('wisdom')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'wisdom' ? 'bg-surface-raised text-accent shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Wisdom</button>
                     <button type="button" onClick={() => setActiveTab('dialogue')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'dialogue' ? 'bg-surface-raised text-accent shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Dialogue</button>
                     <button type="button" onClick={() => setActiveTab('tafsir')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'tafsir' ? 'bg-surface-raised text-accent shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Tafsir</button>
                     <button type="button" onClick={() => setActiveTab('halal')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'halal' ? 'bg-surface-raised text-accent shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Halal Review</button>
                     <button type="button" onClick={() => setActiveTab('hadith')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'hadith' ? 'bg-surface-raised text-accent shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Hadith</button>
                     <button type="button" onClick={() => setActiveTab('qep')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'qep' ? 'bg-surface-raised text-accent shadow-lg' : 'text-ink-muted hover:text-ink'}`}>QEP Flagship</button>
                  </div>
               </div>

               {/* P3.30 (ledger v16 R5.10) — A STATED ABSENCE, NOT A MOUNT. POST /api/v1/religion/interfaith exists and
                   no screen calls it. On the deterministic floor it withholds every section. Served by a model it
                   returns each tradition's position under a disclaimer, with no named scholar's approval - and
                   religious teaching content is withheld until a named scholar approves it. So it is not offered
                   here, and the page says that rather than staying silent. */}
               <p className="text-xs text-ink-muted leading-relaxed" data-testid="religion-interfaith-absent">
                  Not on this page: interfaith comparative analysis. A route for it exists and no screen calls it.
                  It is not offered here: served by a model, its statement of each tradition's position is withheld
                  until a named scholar approves that exact text, so a screen for it would show nothing yet.
               </p>
               <div className="space-y-4">
                  {activeTab === 'qep' ? (
                    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-12">
                       {/* W439 — the Owner's directive: the REAL Quran Education Platform lives in
                           the Religion domain. QEPStudio is the wired, audited surface (authentic
                           text, real SM-2 hifz, honest written-recall, provenance-labelled AI).
                           The generic four-engine QEPDashboard filler left this tab. */}
                       <div>
                          <h3 className="text-3xl font-black text-ink flex items-center gap-4 uppercase tracking-tighter mb-6">
                             <BookOpen size={28} className="text-accent" />
                             Quran Education Platform
                          </h3>
                          <QEPStudio />
                       </div>

                       <div className="pt-12 border-t border-white/5">
                          <h3 className="text-3xl font-black text-ink flex items-center gap-4 uppercase tracking-tighter mb-10">
                             <GraduationCap size={28} className="text-accent-2" />
                             Learn-Teach Ecosystem
                          </h3>
                          <LearnTeachModule />
                       </div>

                       <div className="pt-12 border-t border-white/5">
                          <h3 className="text-3xl font-black text-ink flex items-center gap-4 uppercase tracking-tighter mb-10">
                             <Sparkles size={28} className="text-accent shadow-2xl shadow-aura/20" />
                             Roadmap — modules not yet built (honestly labelled)
                          </h3>
                          <QEPFlagshipFeatures />
                       </div>
                    </motion.div>
                  ) : activeTab === 'dialogue' ? (
                    <DomainTool
                      title={T['dialogue'].title}
                      /* W498 (FU-185, class C6) — the old copy promised research inside the chosen school. It described
                         research that does not happen on the deterministic floor: the headings came back
                         as keyword bigrams. The route now WITHHOLDS the scholarly sections and says so;
                         the copy says what the tool is and what it is not. */
                      description={<>Pose a question of Islamic jurisprudence. Workstation's <span className="text-accent">own</span> AI
                        drafts a structured research frame within your chosen madhab — in-house, and never a fatwa. When only the
                        deterministic floor is serving, the primary sources, the school's position and the legal reasoning are
                        WITHHELD rather than framed: the run says so on its face. {MODEL_ANSWER_RULE}</>}
                      endpoint="/api/v1/religion/fatwa-research"
                      resultKey="research"
                      dictation={false}
                      submitLabel="Research question"
                      renderExtra={(r: any) => (
                        <div className="space-y-2" data-testid="fiqh-extra">
                          {/* W498 (FU-185, class C6) — the route WITHHOLDS its scholarly sections when only
                              the deterministic floor served it. That has to reach the screen, or the page
                              shows a shorter answer with no word about why it is shorter. */}
                          {r.floor_note && <p className="text-xs text-warn font-bold leading-snug">{r.floor_note}</p>}
                          {scholarReviewLines(r)}
                          {Array.isArray(r.sections_withheld) && r.sections_withheld.length > 0 && (
                            <p className="text-xs text-ink-muted">{r.floor_note
                              ? <>Withheld on the floor: {r.sections_withheld.join(' · ')}</>
                              : <>Withheld pending scholar review: {r.sections_withheld.join(' · ')}</>}</p>
                          )}
                        </div>
                      )}
                      fields={[
                        { name: 'question', label: 'Question', type: 'textarea', placeholder: 'e.g. What are the conditions for combining prayers when travelling?' },
                        { name: 'madhab', label: 'Madhab (school of jurisprudence)', type: 'select', options: ['hanafi', 'maliki', 'shafi', 'hanbali', 'jafari'], default: 'hanafi' },
                        { name: 'context', label: 'Context (optional)', type: 'text', placeholder: 'geographic / circumstantial context' },
                      ]}
                    />
                  ) : activeTab === 'tafsir' ? (
                    <DomainTool
                      title={T['tafsir'].title}
                      /* W498 (FU-203, class C6) — the old copy claimed the notes were drawn from the classical
                         exegetes. That is a lineage the run does not have: its own disclaimer calls it
                         an AI study aid and not scholarship. */
                      description={<>Study an ayah. The Arabic is RETRIEVED from an authorised source and never generated;
                        Workstation's <span className="text-accent">own</span> AI then writes structured study notes
                        (classical, thematic, contemporary or linguistic) to be read <em>against</em> the classical tafasir —
                        not drawn from them, and never a substitute for a teacher. {TAFSIR_FLOOR_RULE} {MODEL_ANSWER_RULE}</>}
                      endpoint="/api/v1/religion/quran-tafsir"
                      resultKey="tafsir"
                      dictation={false}
                      submitLabel="Generate tafsir"
                      renderExtra={(r: any) => (
                        <div className="space-y-2" data-testid="tafsir-extra">
                          {/* W456 (P1.8, §11 rules 2/4/5) — the sourced Arabic, its source, the reference, the range cap and the floor note reach the screen */}
                          <p className="text-xs font-semibold text-ink-muted">{r.reference}</p>
                          {r.arabic_text ? (
                            <>
                              <ArabicLabel passage={passageWords(String(r.reference ?? ''))} where={HUB_RECITATION_WHERE} />
                              <p aria-hidden="true" dir="rtl" lang="ar" className="text-xl leading-verse font-arabic verse-text text-white bg-slate-950 border border-slate-900 rounded-xl p-4 whitespace-pre-wrap"><VerseText text={r.arabic_text} /></p>
                              <ScreenFontNote />
                            </>
                          ) : r.arabic_held ? (
                            <p data-testid="tafsir-arabic-held" className="text-xs text-warn font-bold">{r.arabic_held}</p>
                          ) : (
                            <p className="text-xs text-warn font-bold">The authoritative Arabic is not kept here and was not read from its source — the Arabic is never AI-generated, so none is shown.</p>
                          )}
                          {r.arabic_source && !r.arabic_held && <p className="text-xs text-ink-muted">Arabic: {r.arabic_source}</p>}
                          {r.range_note && <p className="text-xs text-warn font-bold">Range: {r.range_note}</p>}
                          {r.floor_note && <p className="text-xs text-warn font-bold leading-snug">{r.floor_note}</p>}
                          {scholarReviewLines(r)}
                          {Array.isArray(r.sections_withheld) && r.sections_withheld.length > 0 && (
                            <p className="text-xs text-ink-muted" data-testid="tafsir-withheld">{r.floor_note
                              ? <>Withheld on the floor: {r.sections_withheld.join(' · ')}</>
                              : <>Removed from this reply: {r.sections_withheld.join(' · ')}</>}</p>
                          )}
                          {/* W671 (ledger v16 R1.3) — where a translation of the meanings comes from. The floor note
                              already carries the same sentence, so it is shown here only when there is no floor note. */}
                          {!r.floor_note && typeof r.translation_source?.basis === 'string' && (
                            <p className="text-xs text-ink-muted" data-testid="tafsir-translation-source">No translation or transliteration is offered: {r.translation_source.basis}</p>
                          )}
                        </div>
                      )}
                      fields={[
                        { name: 'surah', label: 'Surah (1–114)', type: 'text', default: '1' },
                        { name: 'ayah_start', label: 'Ayah (start)', type: 'text', default: '1' },
                        { name: 'ayah_end', label: 'Ayah (end — 0 for a single ayah)', type: 'text', default: '0' },
                        { name: 'tafsir_approach', label: 'Approach', type: 'select', options: ['classical', 'thematic', 'contemporary', 'linguistic'], default: 'classical' },
                      ]}
                    />
                  ) : activeTab === 'halal' ? (
                    <DomainTool
                      title={T['halal'].title}
                      /* W574 (M1 R1.1) — THE BLURB PROMISED THREE THINGS AND THE SCREEN SHOWED NONE
                         OF THEM. It advertised "ingredient flags, process concerns, certification
                         guidance" while the floor WITHHOLDS the Halal Status Assessment, Critical
                         Issues and Flagged Ingredients sections — and the one real, deterministic
                         piece of work the endpoint does, the ingredient screen, was in the response
                         and never rendered, because the tool prints only `assessment`. So the page
                         promised what it withheld and hid what it had. */
                      description={<>Describe a product and this screens your declared ingredients against the terms that commonly require verification — in-house, deterministic. It <span className="text-accent">flags</span>; it never clears, and it is not certification. Where the owned model is unavailable some sections are withheld rather than guessed, and the result says which. {MODEL_ANSWER_RULE}</>}
                      endpoint="/api/v1/religion/halal-review"
                      resultKey="assessment"
                      dictation={false}
                      submitLabel="Screen ingredients"
                      renderExtra={(r: any) => {
                        const scr = r?.ingredient_screen;
                        const withheld: string[] = r?.sections_withheld ?? [];
                        if (!scr && !withheld.length) return null;
                        return (
                          <div className="mt-6 space-y-4">
                            {scr && (
                              <div data-testid="halal-ingredient-screen" className="p-4 rounded-2xl bg-overlay border border-subtle">
                                <p className="text-xs font-semibold text-accent mb-2">
                                  Ingredient screen — {scr.flagged?.length ?? 0} flagged of {scr.declared ?? 0} declared
                                </p>
                                {(scr.flagged ?? []).map((f: any, i: number) => (
                                  <p key={i} className="text-xs text-warn font-semibold leading-relaxed">
                                    <span className="font-black">{f.ingredient}</span> — {f.why}
                                  </p>
                                ))}
                                {!!(scr.unmatched ?? []).length && (
                                  <p className="text-xs text-ink-muted font-semibold leading-relaxed mt-2">
                                    Not matched by the screen: {(scr.unmatched ?? []).join(', ')} — the screen has
                                    no view on these. Not matched is not the same as acceptable.
                                  </p>
                                )}
                                <p className="text-xs text-ink-muted leading-relaxed mt-3">{scr.basis}</p>
                              </div>
                            )}
                            {scholarReviewLines(r)}
                            {!!withheld.length && (
                              <div data-testid="halal-withheld" className="p-4 rounded-2xl bg-overlay border border-subtle">
                                <p className="text-xs font-semibold text-ink-muted mb-2">
                                  {r?.floor_note ? 'Withheld on this deployment' : (typeof r?.review_note === 'string' && r.review_note !== '' ? 'Withheld until a named scholar approves' : 'Withheld')} — {withheld.length} section{withheld.length === 1 ? '' : 's'}
                                </p>
                                <p className="text-xs text-ink-muted font-semibold leading-relaxed">{withheld.join(' · ')}</p>
                                {r?.floor_note && <p className="text-xs text-ink-muted leading-relaxed mt-2">{r.floor_note}</p>}
                              </div>
                            )}
                          </div>
                        );
                      }}
                      fields={[
                        { name: 'product_name', label: 'Product name', type: 'text', placeholder: 'e.g. Fruit gummy sweets' },
                        { name: 'product_description', label: 'Product description', type: 'textarea', placeholder: 'what the product is and how it is used' },
                        { name: 'ingredients', label: 'Ingredients (one per line)', type: 'list', placeholder: 'bovine gelatin\nglucose syrup\ncitric acid' },
                        { name: 'manufacturing_process', label: 'Manufacturing process (optional)', type: 'text', placeholder: 'e.g. boiled, moulded, coated' },
                        { name: 'target_markets', label: 'Target markets (one per line)', type: 'list', placeholder: 'UK\nMalaysia' },
                      ]}
                    />
                  ) : activeTab === 'hadith' ? (
                    <DomainTool
                      title={T['hadith'].title}
                      /* W498 (FU-185, class C6) — this promised research into narration, isnad, grading
                         and sharh. On the floor none of it happened and the headings were filled with
                         keyword bigrams, so the route now withholds every one of those sections. */
                      description={<>Enter a hadith (text or reference). Workstation's <span className="text-accent">own</span> AI
                        drafts a study frame — research only, never a ruling. When only the deterministic floor is serving,
                        the identification, matn, isnad, GRADING and sharh are WITHHELD: a grade nothing verified is the one
                        error this tool must never make. Any grading must be confirmed against an authenticated collection
                        and a qualified scholar. {MODEL_ANSWER_RULE}</>}
                      endpoint="/api/v1/religion/hadith-study"
                      resultKey="study"
                      dictation={false}
                      submitLabel="Study hadith"
                      renderExtra={(r: any) => (
                        <div className="space-y-2" data-testid="hadith-extra">
                          {/* W498 (FU-185, class C6) — the route WITHHOLDS its scholarly sections when only
                              the deterministic floor served it. That has to reach the screen, or the page
                              shows a shorter answer with no word about why it is shorter. */}
                          {r.floor_note && <p className="text-xs text-warn font-bold leading-snug">{r.floor_note}</p>}
                          {scholarReviewLines(r)}
                          {Array.isArray(r.sections_withheld) && r.sections_withheld.length > 0 && (
                            <p className="text-xs text-ink-muted">{r.floor_note
                              ? <>Withheld on the floor: {r.sections_withheld.join(' · ')}</>
                              : <>Withheld pending scholar review: {r.sections_withheld.join(' · ')}</>}</p>
                          )}
                        </div>
                      )}
                      fields={[
                        { name: 'hadith', label: 'Hadith (text or reference)', type: 'textarea', placeholder: 'e.g. "Actions are but by intentions" — or Bukhari 1' },
                        { name: 'focus', label: 'Focus', type: 'select', options: ['authentication', 'explanation', 'thematic'], default: 'authentication' },
                        { name: 'madhab', label: 'Jurisprudential lens (optional)', type: 'select', options: ['', 'hanafi', 'maliki', 'shafi', 'hanbali', 'jafari'], default: '' },
                      ]}
                    />
                  ) : madhabs && madhabs.length > 0 ? madhabs.map((madhab, i) => (
                    <motion.div
                      key={madhab.id}
                      initial={{ opacity: 0, x: -20 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.05 }}
                      className="p-8 rounded-[2.5rem] bg-overlay border border-subtle flex flex-wrap gap-4 items-center justify-between group hover:border-accent/30 transition-all cursor-pointer"
                    >
                       <div className="flex items-center gap-8">
                          <div className="w-14 h-14 rounded-2xl bg-surface border border-subtle flex items-center justify-center text-accent group-hover:bg-accent group-hover:text-accent-ink transition-all">
                             <Heart size={24} />
                          </div>
                          <div>
                             <p className="text-lg font-black text-ink mb-1 uppercase tracking-widest">{madhab.name}</p>
                             <div className="flex flex-wrap items-center gap-x-4">
                                <span className="text-xs font-black text-ink-muted uppercase tracking-widest">{madhab.region}</span>
                                <span className="text-xs font-mono text-accent">{madhab.founder}</span>
                             </div>
                          </div>
                       </div>
                       <div className="flex items-center gap-6">
                          {/* W439 — an "Active" badge sat on every madhab row; madhabs are static
                              reference data, not live entities with a state */}
                          <Button onClick={() => navigate('/qep')} variant="outline" className="px-6">Open the Quran Education Platform</Button>
                       </div>
                    </motion.div>
                  )) : schoolsError ? (
                    <div role="alert" data-testid="religion-schools-failed" className="text-center py-8 text-warn text-sm">The schools of jurisprudence could not be read: {schoolsError}</div>
                  ) : madhabs ? (
                    <div data-testid="religion-schools-none" className="text-center py-8 text-ink-muted text-sm">No school of jurisprudence is listed.</div>
                  ) : (
                    <div className="text-center py-8 text-ink-muted text-sm animate-pulse">Loading jurisprudential traditions…</div>
                  )}
               </div>
            </Card>
         </div>

         <div className="@[440px]:col-span-4 space-y-10">
            <Card className="p-10 space-y-10 bg-accent/5 border-accent/20">
               <div className="w-16 h-16 rounded-2xl bg-accent flex items-center justify-center text-accent-ink shadow-xl shadow-aura/20">
                  <ShieldCheck size={32} />
               </div>
               <div>
                  <h3 className="text-2xl font-black text-ink mb-2 uppercase tracking-tight">Ethical Guidance</h3>
                  {/* W503 (FU-209, class C2) — "moral alignment checks" described judgement. The §11
                      Halal/Sharia and Ethical engines are KEYWORD and BARE-WORD SCREENS (R1.0, R3.4): a
                      list can flag a term and escalate it, and by the standing rule it can never clear
                      one: a list that matches no term has found nothing, which is not a verdict about
                      the text and must never be rendered as one. (The exact wording is deliberately not
                      repeated in this comment — a guard asserting a phrase can be satisfied by a comment
                      containing it, which is how blind G15 walked past this round's first guard.) W439 removed a
                      fabricated "Alignment Score OPTIMAL 98%" from under this sentence; the sentence was
                      the same claim in prose. */}
                  <p className="text-sm text-ink-muted font-bold leading-relaxed">
                     The §11 screens read your text against the Halal/Sharia and Ethical
                     <span className="text-warn"> word lists</span> — they FLAG terms for review and
                     escalate them. They do not judge moral alignment, and an unmatched list means
                     <span className="font-black"> nothing matched</span>, never "no concerns". A ruling
                     belongs to a qualified scholar, not to a screen.
                  </p>
               </div>
               {/* W439 — an "Alignment Score OPTIMAL" row with a 98% bar sat here, directly under
                   copy claiming the real §11 engines. Both figures were literals: nothing computed
                   an alignment score for this page. Removed rather than replaced — the real
                   compliance checks run per-entity in the §11 engines, not as a page decoration. */}
               {/* W593 (FU-434, M1 R5.1) — this read "Consult Ethics Council" and navigated to /ceo.
                   No Ethics Council exists: no body, no roster, no route. The paragraph directly above
                   already says a ruling belongs to a qualified scholar and not to a screen, and the button
                   contradicted it by offering a council to consult. Relabelled rather than removed — the
                   navigation is real and /ceo is where an escalation is actually discussed, so deleting it
                   would take a working path away with the false name. */}
               <Button onClick={() => navigate('/ceo')} className="w-full bg-accent text-accent-ink py-6 rounded-2xl font-semibold text-xs">Open the Living Organisation (AI CEO)</Button>
            </Card>

            {/* W439 — two fabrication cards sat here: "Spiritual Markers (Methylation)" with
                COMPASSION_STRICT SET / CONTEMPLATION_MODE ACTIVE badges (nothing sets or reads
                either), and "Interfaith Mesh — 142 Global Nodes Synchronized" (nothing counts
                nodes and no mesh exists — the same fabricated-figure class the browser smoke
                bans). Removed rather than replaced: no real source exists for any of it. */}
         </div>
      </div>
      {/* W1758 (M18; P4.2) - what is kept of your questions on this page, seen and deleted by you (signed in) */}
      <Card className="p-6"><KeptQuestions page="religion" title="What is kept of your Religion questions" /></Card>
    </div>
  );
};
