import React, { useEffect, useState } from 'react';
import { Card, Button, Badge, toast } from '@workstation/ui';
import { apiJson, errorMessage } from '../../lib/api';
import { QEPStudio } from '../../components/QEPStudio';
import { Mic, MicOff, Play, CheckCircle2, AlertCircle, Sparkles, BookOpen, Trophy, Glasses, History, Activity, Brain } from 'lucide-react';
import QEPIntelligence from '../../components/qep/QEPIntelligence';
import QepDonorStatement from '../../components/QepDonorStatement';
import QepBooks from '../../components/QepBooks';   // G56 (W1921) - QEP's own books as a trust (H18)
import QepGovernance from '../../components/QepGovernance';   // G56 (W1921) - its governance, proposed (H20)
import ScholarReviewPanel from '../../components/qep/ScholarReviewPanel';
import { isHeld, PinnedTextNote, saidOf } from '../../components/qep/PinnedTextNote';
import { ArabicLabel, passageWords } from '../../components/qep/ArabicLabel';   // W1826 (M40) - the Arabic kept from a synthesised voice
import { VerseText } from '../../components/qep/VerseText';
import { useTab } from '../../lib/useTab';   // W1027 - the tab is in the address
import { ScreenFontNote } from '../../components/qep/ScreenFontNote';   // G184
import { useVerseFont } from '../../components/qep/verseFont';

const QEP_TABS = ['coach', 'mem', 'comp', 'intel', 'lab', 'review'] as const;

export const QEPReligionHub: React.FC = () => {
  useVerseFont();   // G191: the verses' font is asked for as the page opens
  //  W1027 - the tab is in the address (it was kept in state only, so no link could open the scholar review)
  const [activeTab, setActiveTab] = useTab(QEP_TABS, 'coach');

  return (
    <div className="space-y-10 pb-24">
      {/* W2704 - the six tabs and the title side by side only where both fit (the column is 703 px at 1366 px): the tab
          bar wraps inside the column instead of widening it, so the page never slides sideways */}
      <header className="flex flex-col @[1100px]:flex-row @[1100px]:justify-between @[1100px]:items-end gap-6 min-w-0">
        <div className="min-w-0">
          <h1 className="text-3xl @[480px]:text-4xl @[680px]:text-6xl font-black mb-1 text-ink tracking-tighter uppercase italic break-words">QEP <span className="text-accent">Religion</span></h1>
          {/* W625 (FU-538, M2 v9 R5.5) — "Advanced AI Flagship • v1.0" headed a hub where most of A.6's fifteen features are
              absent, and the hub never said so. The header now says what stage it is at and where the state of each is. */}
          <p className="text-accent font-black uppercase text-xs tracking-[0.3em]" data-testid="qep-hub-stage">Quran Education Platform • in development — a few features live; <a href="/religion?tab=qep" data-testid="qep-roadmap-link" className="underline underline-offset-2">the roadmap on the Religion hub (its QEP tab)</a> states each one's state</p>
          {/* W712 - WHO IT IS FOR, said where a person reads it. Resolved 2026-10-13 on the Owner's instruction: children do
              not use these tools. The rule is looked at again only when sign-in is on, a safeguarding lead and a scholar
              are named and the code for children's data has been read; then the Owner rules. */}
          <p className="text-xs text-ink-muted mt-1 leading-relaxed" data-testid="qep-for-whom">
            For adults. These tools are not offered to children: that waits on a named scholar, a named safeguarding
            lead and sign-in, and then on the Owner's decision.
          </p>
        </div>
        <div className="flex gap-2 p-1 rounded-2xl bg-surface border border-subtle flex-wrap min-w-0 max-w-full">
           {[
             // P3.30 (ledger v13 R5[4]) — nothing coaches and nothing is scored (A.9.1); the tab says so
             { id: 'coach', label: 'Recitation (not scored)', icon: MicOff },
             { id: 'mem', label: 'Memorization', icon: BookOpen },
             { id: 'comp', label: 'Competitions', icon: Trophy },
             // W444 — the intelligence layer (XAI/adaptation/compliance) had no surface
             { id: 'intel', label: 'Intelligence', icon: Brain },
             { id: 'lab', label: 'AR/VR Lab', icon: Glasses },
             // W669 (FU-693) - the reviewing half of the scholar gate
             { id: 'review', label: 'Scholar Review', icon: CheckCircle2 }
           ].map(t => (
             <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`flex items-center gap-3 px-6 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === t.id ? 'bg-accent text-accent-ink' : 'text-ink-muted hover:text-ink'}`}
             >
                <t.icon size={16} />
                {t.label}
             </button>
           ))}
        </div>
      </header>

      {activeTab === 'coach' && <TajwidCoach />}
      {activeTab === 'mem' && <MemorizationSuite />}
      {activeTab === 'intel' && <QEPIntelligence />}
      {activeTab === 'comp' && <QuranCompetitions />}
      {activeTab === 'lab' && <ARVRLab />}
      {activeTab === 'review' && <ScholarReviewPanel />}
      {/* FU-467 — A.8's transparent donor view, on every tab */}
      <div className="p-6 rounded-2xl bg-surface border border-subtle">
        <QepDonorStatement />
      </div>
      {/* G56 (W1921, P6.11) — QEP's own books as a trust: giving, the published books and the governance records (H18, H20) */}
      <div className="p-6 rounded-2xl bg-surface border border-subtle space-y-4">
        <QepBooks />
        <QepGovernance />
      </div>
    </div>
  );
};

// W403 — this reported a recitation score of 94.2% and two named tajwid violations (Ikhfa,
// Qalqalah) after a three-second setTimeout. It never recorded audio and never called anything:
// the score and the "errors" were literals. It told a user their recitation of the Qur'an was
// assessed, and named mistakes they did not make.
//
// The backend HAS since been fixed (qep_flagship.tajwid_coach now honestly returns
// status UNAVAILABLE with score None) — the capability itself still does not exist.
//
// Assessing recitation needs a phonetic/audio model that is not provisioned. Precedent is already
// set in this repo (W148: image input was left unbuilt because the native floor has no vision
// model, rather than faking analysis). The same applies here, and it matters more: a fabricated
// judgement about someone's recitation of scripture is not a placeholder, it is a false witness.
// W572 (MILESTONE M1 · R5.3) — THE AYAH WAS A LITERAL IN THIS FILE, UNDER A REFERENCE THAT WAS NOT
// ITS OWN. The panel hard-coded the Basmala and badged it with a surah-and-ayah RANGE whose text
// under Hafs is something else, with no source on the panel and no retrieval call anywhere in the
// file. The prose below then vouched for the pairing, so the page asserted the correctness of its own
// mislabelling — scripture under a citation that does not match it, on the one surface where the
// constitution is strictest. (The exact wording of both is in W572's commit message, not here: a
// comment that quotes the string its own guard forbids is the guard's first false positive.)
//
// THE PLATFORM ALREADY HELD THE HONEST PATH: GET /api/v1/qep/ayah/{s}/{a} serves alquran.cloud with
// provenance and separates a prepended Basmala with a stated basis (W483). This panel is now a
// CONSUMER of it, and EVERY LABEL IS DERIVED FROM THE RESPONSE — the surah name, the ref and the
// source are the ones the source returned, never a literal that can drift away from the text beside
// it, which is exactly how this defect was possible. No Arabic is stored in this file any more.
//
// AND THERE IS DELIBERATELY NO FALLBACK COPY. If the retrieval fails, the panel shows no scripture
// and says why. A verse under the wrong reference is worse than no verse.
const COACH_AYAH = { surah: 2, ayah: 1 };   // WHICH ayah is displayed; its LABEL comes from the response

interface SourcedAyah {
  ref: string;
  text_arabic: string;
  surah_name: string;
  source: string;
  edition?: string;                 // W671 (ledger v16 R1.5) — returned with the text since R8, typed nowhere
  riwayah?: string | null;
  provenance_basis?: string;
  basmala?: string;
  basmala_separated?: boolean | null;
  basmala_basis?: string | null;
  edition_note?: string; names_basis?: string; source_link?: string | null;      // G184
  credit?: string;                  // W1775 (M29) - whom the text credits, as the studio shows it (W1725)
}

const TajwidCoach = () => {
  const [ayah, setAyah] = useState<SourcedAyah | null>(null);
  const [ayahErr, setAyahErr] = useState('');
  const [ayahHeld, setAyahHeld] = useState(false);      // G184 - here and not shown: the server's sentence stands alone

  useEffect(() => {
    let live = true;
    apiJson<SourcedAyah>(`/api/v1/qep/ayah/${COACH_AYAH.surah}/${COACH_AYAH.ayah}`)
      .then(d => { if (live) setAyah(d); })
      .catch((e: unknown) => { if (live) { setAyahErr(saidOf(e)); setAyahHeld(isHeld(e)); } });
    return () => { live = false; };
  }, []);

  return (
    <div className="grid grid-cols-1 @[440px]:grid-cols-12 gap-10 animate-in fade-in slide-in-from-bottom-4 duration-700">
       <div className="@[440px]:col-span-8">
          {/* W2704 review 2 (an adviser demo) - the badges keep a band of their own and wrap inside the card, so "verse
              unavailable" no longer sits over the sentence that says why. G184 - the band stands in the page's flow, above the
              verse: laid over the card, the source's credit was drawn across the verse itself */}
          <Card className="p-12 pt-10 border-subtle bg-overlay/20 relative min-h-[500px] flex flex-col items-center justify-center text-center" data-testid="coach-verse-card">
             <div className="w-full mb-10 flex flex-wrap items-center gap-x-4 gap-y-2">
                {/* The reference is the one the SOURCE returned for the text below it. The old pair
                    was two literals: a surah-ayah range the text was not, and a riwayah nothing in
                    the response states. */}
                {ayah ? (
                  <>
                    {/* The ref leads because it is unambiguous; the name is the SOURCE's own, which
                        is Arabic, so it carries its own direction. It is omitted when the response
                        has none rather than left as a dangling separator implying a missing word. */}
                    {/* W1826 (M40, P5.17 clause 6) - the Arabic name hidden from assistive technology, labelled */}
                    {ayah.surah_name ? <ArabicLabel passage={`the surah of ${passageWords(ayah.ref)}`} what="The name in Arabic of" where=" (both in the Quran studio, on this page's Memorization tab)" /> : null}
                    <Badge color="aura">
                      {ayah.ref}
                      {ayah.surah_name ? <> · <span aria-hidden="true" dir="rtl" lang="ar" className="font-arabic">{ayah.surah_name}</span></> : null}
                    </Badge>
                    <Badge color="slate-800">{ayah.source}</Badge>
                    <span data-testid="coach-provenance" title={ayah.provenance_basis || undefined}
                          className="text-xs font-bold text-ink-muted">
                      edition {ayah.edition ?? 'not stated'} · {ayah.riwayah ? `riwayah ${ayah.riwayah}` : 'riwayah not declared'}
                    </span>
                    {/* W1775 (M29) - the same credit the studio shows beside the text: the answer's own words */}
                    {ayah.credit && <span data-testid="coach-credit" className="text-xs text-ink-muted">{ayah.credit}</span>}
                    <PinnedTextNote answer={ayah} />{/* G184 */}
                    <ScreenFontNote />
                  </>
                ) : (
                  <Badge color="slate-800">{ayahHeld ? 'verse not shown' : ayahErr ? 'verse unavailable' : 'retrieving verse…'}</Badge>
                )}
             </div>

             <div className="mb-12">
                {ayah ? (
                  <>
                    {/* Where this edition PREPENDS the Basmala to ayah 1, the route returns it
                        separately with the basis on which it was separated (W483). It is shown as
                        what it is, above the ayah, rather than silently inside it. */}
                    {/* W1826 (M40, P5.17 clause 6) - each node of sourced Arabic hidden from assistive technology, labelled */}
                    {ayah.basmala && ayah.basmala_separated && (<>
                      <ArabicLabel passage={passageWords(ayah.ref)} what="The Basmala separated from" where=" (both in the Quran studio, on this page's Memorization tab)" />
                      <p aria-hidden="true" lang="ar" className="text-2xl text-slate-400 mb-6 leading-verse font-arabic verse-text" dir="rtl"
                         title={ayah.basmala_basis || undefined}>
                         <VerseText text={ayah.basmala} />
                      </p>
                    </>)}
                    <ArabicLabel passage={passageWords(ayah.ref)} where=" (both in the Quran studio, on this page's Memorization tab)" />
                    <p aria-hidden="true" lang="ar" className="text-4xl text-white mb-4 leading-verse font-arabic verse-text" dir="rtl">
                       <VerseText text={ayah.text_arabic} />
                    </p>
                    {/* W1079 - the route's own sentence on whether a prefix was separated, whatever it found: it was
                        shown only when one was separated, so "not checked ... no boundary is asserted" never reached
                        the reader of a verse whose text may carry the prefix */}
                    {ayah.basmala_basis && (
                      <p data-testid="coach-basmala-basis" className="mx-auto max-w-md text-xs text-ink-muted font-semibold leading-relaxed">
                         {ayah.basmala_basis}
                      </p>
                    )}
                  </>
                ) : (
                  <p className="max-w-md text-xs text-ink-muted font-semibold leading-relaxed" data-testid="coach-no-verse">
                     {ayahHeld ? ayahErr : ayahErr
                       ? `No verse is shown: the sourced text could not be retrieved \u2014 ${ayahErr}`
                       : 'Retrieving the verse from its source\u2026'}
                  </p>
                )}
             </div>

             <div className="w-32 h-32 rounded-full flex items-center justify-center bg-surface border border-subtle text-ink-muted">
                <MicOff size={44} />
             </div>
             <p className="mt-8 text-xs font-black uppercase tracking-[0.4em] text-ink-muted">
                Recitation assessment unavailable
             </p>
             <p className="mt-4 max-w-md text-xs text-ink-muted font-semibold leading-relaxed" data-testid="coach-not-scored">
                Recitation is not scored here, by ruling (A.9.1). Assessing tajwid would need a phonetic
                model, and none is provisioned on this deployment; even a validated one would be used only
                after scholar review and the Owner&rsquo;s ruling. Rather than show a score nothing measured,
                this reports nothing.
                {ayah
                  ? ` The text above was retrieved from ${ayah.source} at ${ayah.ref}: it is not stored in this page and is never generated.`
                  : ' This page keeps no copy of the Qur\u2019an to fall back on, so when the source cannot be reached it shows no verse at all.'}
                {' '}No judgement is made about your recitation.
             </p>
          </Card>
       </div>
       <div className="@[440px]:col-span-4 space-y-8">
          <Card className="p-8 bg-overlay border-subtle">
             <h3 className="text-sm font-semibold text-ink mb-4">Coaching</h3>
             <p className="text-xs text-ink-muted font-semibold leading-relaxed">
                Per-rule coaching (Ikhfa, Qalqalah, Ghunnah and the rest) is produced from a real
                assessment of recorded audio. With no phonetic model provisioned there is nothing
                to coach from, so nothing is shown. Previously this panel listed specific rule
                violations that were written into the page as literals.
             </p>
             <p className="text-xs text-accent font-semibold leading-relaxed mt-4">
                What IS live: a written-recall check against the authentic text, in the Memorization
                tab. Lesson outlines are composed and then WITHHELD: nothing is shown until a named scholar
                has approved it. Neither claims anything about your recitation.
             </p>
          </Card>
       </div>
    </div>
  );
};

const MemorizationSuite = () => (
   // W439 — the empty-state suite below became the REAL wired studio: authentic Qur'an text,
   // SM-2 scheduling + reviews, written-recall, provenance-labelled lessons, persisted awards.
   <div className="animate-in fade-in duration-700"><QEPStudio /></div>
);

const QuranCompetitions = () => (
   <div className="space-y-8 animate-in fade-in duration-700">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
         {/* W329/W339 — honest: illustrative previews; no tournament backend exists yet.
             W613 (FU-499, M1 v8 R5.0) — "Sovereign Reciters" was a RECITATION tournament marked PLANNED, and
             Appendix A.9.1 rules that recitation is never scored, so it is not planned: it is refused. */}
         <TournamentCard title="Ramadan Global (preview)" tier="Expert" players={0} status="PLANNED" />
         <TournamentCard title="Linguistic Roots (preview)" tier="Novice" players={0} status="PLANNED" />
         <TournamentCard title="Machine-scored recitation contests" tier="Not offered" players={0} status="REFUSED (A.9.1)" />
      </div>
   </div>
);

const ARVRLab = () => (
   <Card className="p-20 border-dashed border-2 border-subtle bg-overlay/40 text-center space-y-8 animate-in zoom-in-95 duration-700">
      <div className="w-24 h-24 rounded-3xl bg-surface border border-subtle flex items-center justify-center text-accent mx-auto">
         <Glasses size={48} />
      </div>
      <div>
         <h3 className="text-2xl font-black text-ink uppercase tracking-tighter italic">Immersive Lab — planned (Phase 4)</h3>
         <p className="text-ink-muted font-bold max-w-md mx-auto mt-2">
            AR articulation overlays and VR environments are planned; no WebXR code exists yet,
            so nothing here claims readiness.
         </p>
      </div>
      <div className="flex gap-4 justify-center">
         <Button onClick={() => toast('No WebXR code exists yet - this is not blocked by your device')} variant="outline" className="border-subtle">Launch AR Mouth Model</Button>
         <Button onClick={() => toast('No WebXR code exists yet - this is not blocked by your headset')} className="bg-white text-accent-ink">Enter VR Mosque</Button>
      </div>
   </Card>
);

const TournamentCard = ({ title, tier, players, status }: any) => (
  <Card className="p-8 border-subtle bg-overlay/40 group hover:border-accent/30 transition-all">
     <div className="flex justify-between items-start mb-6">
        <Badge color={status === 'LIVE' ? 'vital' : status === 'OPEN' ? 'aura' : 'slate-800'}>{status}</Badge>
        <Trophy size={20} className="text-ink-muted group-hover:text-accent transition-colors" />
     </div>
     <h4 className="text-xl font-black text-ink uppercase tracking-tight mb-2">{title}</h4>
     <p className="text-xs font-bold text-ink-muted uppercase tracking-widest">{tier} • {players} Participants</p>
     <Button onClick={() => toast(status === 'PLANNED' ? 'No tournament exists yet - this card is a preview, not a fixture. Your own progress, this month against last, is on the Memorization tab.' : 'Recitation is never scored (Appendix A.9.1), so no recitation contest is run or ranked by the platform. Judged events with named human judges are planned, after sign-in; none exists yet.')} variant="outline" className="w-full mt-8 text-xs uppercase font-black">What exists today</Button>
  </Card>
);
