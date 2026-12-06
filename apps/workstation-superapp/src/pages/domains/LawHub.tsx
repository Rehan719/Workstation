import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Badge, Button } from '@workstation/ui';
import { Layers, Landmark, History } from 'lucide-react';
import { useAdaptiveUI } from '../../components/AdaptiveUIProvider';
import MatterAssemblyPanel from '../../components/MatterAssemblyPanel';
import StatutePanel from '../../components/StatutePanel';
import GuidancePanel from '../../components/law/GuidancePanel';   // W1807 (P5.20 clause 1)
import JudgmentPanel from '../../components/law/JudgmentPanel';   // W1807 (P5.20 clause 1)
import TimeLimitPanel from '../../components/TimeLimitPanel';   // W875 (FU-1012)
import ChecklistsPanel from '../../components/ChecklistsPanel';   // W1168 (P5.11 clause 8)
import AgreementsPanel from '../../components/AgreementsPanel';   // W1081 (P5.18)
import AssetsPanel from '../../components/AssetsPanel';   // W1083 (P5.19)
import WaitingPanel from '../../components/WaitingPanel';   // W1086 (P5.18 clause 3)
import LawKeptPanel from '../../components/LawKeptPanel';   // W1745 (M18; P4.2)
import { DomainTool } from '../../components/DomainTool';
import { toolsFor } from '../../lib/toolRegistry';
import { useTab } from '../../lib/useTab';   // W1027 - the tab is in the address
import { useServingStatus, servingIsFloor } from '../../components/ServingNow';   // W866 (FU-1013)
import { apiJson, ApiError, errorMessage } from '../../lib/api';   // W996
import { placeSaid } from '../../lib/directory';   // W1163 (P5.11 clause 3)
import UrgentRoutes, { UrgentRoute } from '../../components/UrgentRoutes';   // W1166 (P5.11 clause 4)
import RegulatedBoundary from '../../components/RegulatedBoundary';   // W1167 (P5.11 clause 7)

//  W996 (FU-399 part 28) - a refusal says the server's status and reason, an unreachable server says that, and a
//  sentence of this page's own (an empty list) stands as written
const readFailure = (e: unknown) => (e instanceof ApiError || e instanceof TypeError ? errorMessage(e)
  : String((e as { message?: string } | null)?.message ?? e));

const LAW_TABS = ['compliance', 'draft', 'research'] as const;
//  W1818 (P5.15 clause 7, Law) - each Law form and the route its answer comes from, for the tier card
const REVIEWED: ReadonlyArray<readonly [(typeof LAW_TABS)[number], string]> = [
  ['compliance', '/api/v1/law/analyse'], ['draft', '/api/v1/law/generate'], ['research', '/api/v1/law/research'],
];

//  W1741 (P5.15) - THE ONE LIST OF PLACES A PERSON CAN GO, drawn the same way under every Law answer that carries one:
//  a question routed to people (W874, W1167) and every composed answer (W1741). Each place with what it is for, for
//  whom and the day its page was read, in the server's words (placeSaid, said once in this page's code: W1163). The
//  caller draws the box and its id.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const HelpFromAPerson: React.FC<{ places: any[]; heading: string; tone: string }> = ({ places, heading, tone }) => (
  <>
    <p className={`text-[10px] font-bold ${tone}`}>{heading}</p>
    <ul className="space-y-1">
      {places.map((h: any) => (
        <li key={h.link} className="text-[10px] text-slate-300"><a href={h.link} target="_blank" rel="noreferrer" className="underline text-sky-400">{h.name}</a> - {h.for_what}
          {/* W1163 (P5.11 clause 3) - for whom, and when the page that says so was read */}
          <span data-testid="law-routed-checked" className="block text-[9px] text-slate-500">{placeSaid(h)}</span></li>
      ))}
    </ul>
  </>
);

//  W1975 (F05) - the published material a routed own-case answer quotes (W1808): each item in its own words; a time
//  limit's periods, each in the provision's words with what it applies to and what it was read from; a list's groups,
//  each item in the page's words; and the rows each was read from, with the day each was read. Nothing is chosen here.
const sourcesSaid = (sources: any[]) => (sources ?? []).map((s: any) => `${s.name ?? s.id}, ${s.checked ?? `read on ${s.read_on}`}`).join('; ');
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const PublishedMaterial: React.FC<{ items: any[] }> = ({ items }) => (
  <div data-testid="law-research-published-material" className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
    <p className="text-[10px] font-bold text-slate-300">Published material held for this subject, quoted word for word</p>
    <ul className="space-y-2">
      {items.map((m: any, i: number) => (
        <li key={`${m.name}-${i}`} data-testid="law-research-material-item" className="text-[10px] text-slate-300 space-y-0.5">
          <span data-testid="law-research-material-name" className="block font-bold">{m.kind ? `${m.name} (${m.kind})` : m.name}</span>
          {m.how ? <span className="block text-slate-400">{m.how}</span> : null}
          {(m.periods ?? []).map((p: any, j: number) => (
            <span key={j} data-testid="law-research-material-words" className="block">&ldquo;{p.words}&rdquo; - {p.applies_to} ({p.read_from})</span>))}
          {(m.list?.groups ?? []).map((g: any, j: number) => (
            <span key={j} className="block">
              <span className="block text-slate-400">{g.heading}{g.lead ? ` - ${g.lead}` : ''}</span>
              {(g.items ?? []).map((w: string, k: number) => (
                <span key={k} data-testid="law-research-material-words" className="block pl-2">&ldquo;{w}&rdquo;</span>))}
            </span>))}
          {(m.sources ?? m.list?.sources ?? []).length > 0 && (
            <span data-testid="law-research-material-read" className="block text-[9px] text-slate-500">Read: {sourcesSaid(m.sources ?? m.list?.sources)}.</span>)}
          {m.basis ? <span className="block text-[9px] text-slate-500">{m.basis}</span> : null}
        </li>))}
    </ul>
  </div>
);

//  W1975 (F05) - the other kinds of authority a composed answer names (W1808: instruments, codes, citations): each
//  shown with the row it resolves against and the day it was read; each removed from the text said by its kind and why
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const OtherAuthorities: React.FC<{ other: any }> = ({ other }) => (
  <div data-testid="law-research-other-authorities" className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
    <p className="text-[10px] font-bold text-slate-300">Other authorities named in this answer: {other.basis}</p>
    <ul className="space-y-0.5">
      {(other.shown ?? []).map((a: any) => (
        <li key={a.name} data-testid="law-research-other-authority" className="text-[10px] text-slate-300">
          {a.name} ({a.kind}): {a.basis}{a.checked ? `, ${a.checked}` : ''}.</li>))}
      {(other.withheld ?? []).map((w: any, i: number) => (
        <li key={`${w.kind}-${i}`} data-testid="law-research-other-authority-withheld" className="text-[10px] text-amber-300">
          {`Removed from the answer: ${w.kind}`}{w.times > 1 ? ` (named ${w.times} times)` : ''}: {w.basis}.</li>))}
    </ul>
  </div>
);

export const LawHub: React.FC = () => {
  const T = toolsFor('/law');   // W470 — the one tool registry the front doors count from
  const navigate = useNavigate();
  const { layout, emotionalAdjustment } = useAdaptiveUI();
  const [activeTab, setActiveTab] = useTab(LAW_TABS, 'compliance');
  // W825 (FU-862) - the templates the API lists (GET /api/v1/law/templates had no caller), with the one it HOLDS for a
  // qualified read said on the page. A failed read is said, and the typed ids are offered.
  const [templates, setTemplates] = useState<string[] | null>(null);
  const [templateNames, setTemplateNames] = useState<Record<string, string>>({});
  const [templatesHeld, setTemplatesHeld] = useState<{ templates?: string[]; reason?: string } | null>(null);
  // W1195 (P5.18 clause 4) - the reserved documents, and what the screen of a request's words reads
  const [templatesReserved, setTemplatesReserved] = useState<{ kinds?: string[]; reason?: string; screen_basis?: string } | null>(null);
  const [templatesNote, setTemplatesNote] = useState('');
  useEffect(() => {
    let alive = true;
    //  W996 - this threw `HTTP ${r.status}`, so a refusal lost its reason and a body that was not JSON said a parse error
    apiJson('/api/v1/law/templates')
      .then(d => {
        if (!alive) return;
        const list = Array.isArray(d?.templates) ? d.templates : [];
        const ids = list.map((t: any) => String(t?.id ?? '')).filter(Boolean);
        if (ids.length === 0) throw new Error('the list came back empty');
        const names: Record<string, string> = {};
        list.forEach((t: any) => { if (t?.id && t?.name) names[String(t.id)] = String(t.name); });
        setTemplates(ids); setTemplateNames(names); setTemplatesHeld(d?.held ?? null);
        setTemplatesReserved(d?.reserved ?? null); setTemplatesNote('');
      })
      .catch(e => { if (alive) { setTemplates(null); setTemplatesNote(`The template list could not be read (${readFailure(e)}), so the templates typed on this page are offered, and which is held and which documents this form refuses are not known.`); } });
    return () => { alive = false; };
  }, []);
  // W866 (FU-1013) - WHAT THIS MACHINE DOES IN LAW, said before any form: the server's list of the tools that call
  // no model, which come first on this page, and for each form the sentence its answer carries when no model
  // composed it. Whether a model is serving now is the one status read the forms below also show. A failed read
  // is said, and nothing is claimed in its place.
  const serving = useServingStatus();
  const [lawTools, setLawTools] = useState<{ needs_no_model?: any[]; needs_a_model?: any[]; basis?: string;
    reviewer?: { agent?: string; said?: string } } | null>(null);
  const [lawToolsNote, setLawToolsNote] = useState('');
  useEffect(() => {
    let alive = true;
    apiJson('/api/v1/law/tools')   // W996 - through apiJson, as the template list
      .then(d => { if (alive) { setLawTools(d); setLawToolsNote(''); } })
      .catch(e => { if (alive) { setLawTools(null); setLawToolsNote(`What each Law tool does could not be read (${readFailure(e)}), so nothing is said about it here. Each answer still says what composed it.`); } });
    return () => { alive = false; };
  }, []);
  //  W1818 (P5.15 clause 7, Law) - THE REVIEW EACH LAW FORM HAS REACHED, AND THE LAW REVIEWER. Each line is its form's
  //  answer from GET /api/v1/review-options: the one tier function every answer passes through, and the Law reviewer
  //  agent's calibration as the server states it. The page types no tier, label or figure, and an answer that carries
  //  no tier is not shown as one; a failed read is said on its form's line.
  const [tiers, setTiers] = useState<Record<string, { said?: any; error?: string }>>({});
  useEffect(() => {
    let alive = true;
    REVIEWED.forEach(([tab, endpoint]) => {
      apiJson<any>(`/api/v1/review-options?endpoint=${encodeURIComponent(endpoint)}`)
        .then(a => {
          if (!alive) return;
          setTiers(t => ({ ...t, [tab]: a?.review?.label && a?.review?.basis
            ? { said: a } : { error: 'the answer carried no tier of review' } }));
        })
        .catch(e => { if (alive) setTiers(t => ({ ...t, [tab]: { error: readFailure(e) } })); });
    });
    return () => { alive = false; };
  }, []);
  //  W1166 (P5.11 clause 4) - THE URGENT ROUTES, before anything else on this page: the server's fixed list, each
  //  step in the words of the GOV.UK page that gives it. A failed read is said in their place, with the one line that
  //  needs no page: in immediate danger, call 999.
  const [urgent, setUrgent] = useState<{ routes: UrgentRoute[]; basis: string } | null>(null);
  const [urgentNote, setUrgentNote] = useState('');
  useEffect(() => {
    let alive = true;
    apiJson('/api/v1/law/urgent')
      .then(d => { if (alive) { setUrgent(d); setUrgentNote(''); } })
      .catch(e => { if (alive) { setUrgent(null); setUrgentNote(`The urgent routes could not be read (${readFailure(e)}). If you are in immediate danger, call 999.`); } });
    return () => { alive = false; };
  }, []);
  const floorNow = serving ? servingIsFloor(serving) : null;
  const formsNow = serving === undefined ? ''
    : serving === null ? 'Whether one is serving could not be read just now, so what each returns without one is said here.'
    : floorNow ? 'None is serving on this deployment now, so each returns what is said here.'
    : `One is serving now (${serving.active_model_label || 'a local model'}): each returns that model's draft, which no person has reviewed and which is not legal advice.`;
  const showWithoutModel = serving === null || floorNow === true;
  // the forms whose answers carry the same sentence are named together, so the sentence is said once
  const withoutModel: [string, string[]][] = [];
  (lawTools?.needs_a_model ?? []).forEach((f: any) => {
    const title = T[String(f.id)]?.title ?? String(f.id);
    const at = withoutModel.find(([s]) => s === f.when_no_model_serves);
    if (at) at[1].push(title); else withoutModel.push([String(f.when_no_model_serves ?? ''), [title]]);
  });
  return (
    <div className="space-y-12 pb-24">
      {/* W1166 (P5.11 clause 4) - the urgent routes, before anything else, or why they could not be read */}
      {urgent ? <div data-testid="law-urgent"><UrgentRoutes routes={urgent.routes} basis={urgent.basis} /></div>
        : urgentNote ? <p data-testid="law-urgent-note" className="text-[11px] font-bold text-rose-300">{urgentNote}</p> : null}
      {/* W2704 - the title and the two buttons share the row only where both fit; each may shrink and wrap, so the
          column is never wider than the page (744 px in a 703 px column at 1366 px before) */}
      <header className="flex flex-col @[900px]:flex-row @[900px]:justify-between @[900px]:items-end gap-6 min-w-0">
        <div className="min-w-0">
          <h1 className="text-3xl @[480px]:text-4xl @[680px]:text-6xl font-black mb-1 text-white tracking-tighter uppercase break-words">Law</h1>
          {/* W1742 (P5.15) - the heading says plainly what the page is */}
          <p data-testid="law-what-this-page-is" className="text-[11px] text-slate-300 mb-1">General legal information and document tools. Not legal advice.</p>
          <div className="flex flex-wrap items-center gap-4 min-w-0">
             <p className="text-aura font-black uppercase text-[10px] tracking-[0.3em]">Law Hub • the tools that need no model come first</p>
             {/* W493 (FU-154, sweep S10.5, C4) - these read "GUIDED MODE" / "ENCOURAGING TONE" as
                 though the hub adapted to them. Nothing does: only this badge reads the values.
                 No affordance is gated on the mode and no request carries the tone. They are
                 saved preferences, and the badges now say so. */}
             <Badge color="highlight" className="text-[8px]"
                    title="a saved preference - no affordance on this hub is gated on it yet">{layout} MODE (saved pref.)</Badge>
             <Badge color="aura" className="text-[8px]"
                    title="a saved preference - no request from this hub carries it yet">{emotionalAdjustment} TONE (saved pref.)</Badge>
          </div>
        </div>
        <div className="flex gap-4 flex-wrap min-w-0">
           <Button type="button" onClick={() => navigate('/projects?realm=law&domain=policy')} variant="outline"><History size={18} /> Law projects</Button>
           <Button type="button" onClick={() => navigate('/projects?realm=law&domain=policy&new=1')} className="bg-aura text-sovereign shadow-xl shadow-aura/20">
              <Landmark size={18} /> Start a law project
           </Button>
        </div>
      </header>

      {/* W866 (FU-1013) - WHAT THIS MACHINE DOES IN LAW, before any form. The tools that call no model come first and
          work now; the forms say, before they are filled, what their answer is when no model composes it, in the
          server's own sentence - the one the answer carries. */}
      <Card className="p-6 space-y-3" data-testid="law-what-runs-here">
        <h3 className="text-sm font-black text-white uppercase tracking-widest">What this machine does in Law</h3>
        {lawToolsNote && <p data-testid="law-tools-note" className="text-[11px] text-amber-300/90">{lawToolsNote}</p>}
        {lawTools && (
          <>
            <p className="text-[11px] text-slate-400" title={lawTools.basis}>These call no model and work now. They are the first tools on this page:</p>
            <ul className="space-y-1">
              {(lawTools.needs_no_model ?? []).map((t: any) => (
                <li key={t.id} data-testid="law-no-model-tool" className="text-[11px] text-slate-300">
                  <span className="font-bold text-white">{t.name}</span>: {t.does} {t.does_not}
                </li>
              ))}
            </ul>
            {/* W996 - "The three forms" was typed; the count is the server's list's */}
            {(() => { const n = (lawTools.needs_a_model ?? []).length; return (
              <p data-testid="law-forms-need-a-model" className="text-[11px] text-slate-400">
                {n === 0 ? 'No form further down needs a model.' : `The ${n === 1 ? 'one form' : `${n} forms`} further down need${n === 1 ? 's' : ''} a model.`} {formsNow}
              </p>); })()}
            {showWithoutModel && withoutModel.map(([sentence, titles]) => (
              <p key={sentence} data-testid="law-form-without-model" className="text-[11px] text-amber-300/90">
                {titles.join(' and ')}, with no model: {sentence}
              </p>
            ))}
          </>
        )}
      </Card>
      {/* W724 (plan item P5.20) - one provision of an Act, word for word from its publisher, and where help is */}
      <Card className="p-6">
        <StatutePanel />
      </Card>
      {/* W1807 (plan item P5.20 clause 1) - official guidance and one judgment, word for word from their publishers */}
      <Card className="p-6 space-y-6">
        <GuidancePanel />
        <JudgmentPanel />
      </Card>
      {/* W875 (FU-1012) - how long a time limit runs: arithmetic on the rule's own words, and who to ask */}
      <Card className="p-6">
        <TimeLimitPanel />
        {/* W1168 (P5.11 clause 8) - what to gather, each list in the words of the page that gives it */}
        <ChecklistsPanel />
      </Card>
      {/* P3.23 — the matter specialist: provenance per particular, refused authorities, unresolved checks. W1742
          (P5.18) - drawn only when the server lists it: it serves the Owner's own matter on the Owner's own install,
          and a production deployment lists it nowhere. A list not read, or read without it, shows no clerk. */}
      {(lawTools?.needs_no_model ?? []).some((t: any) => t?.id === 'matter') && (
        <Card className="p-6">
          <MatterAssemblyPanel />
        </Card>
      )}

      <Card className="p-10 space-y-10">
         <div className="flex justify-between items-center border-b border-white/5 pb-8">
            <h3 className="text-2xl font-black text-white flex items-center gap-4 uppercase tracking-tight">
               <Layers size={24} className="text-aura" />
               Forms that need a model
            </h3>
            <div className="flex gap-4 p-1 rounded-2xl bg-slate-900 border border-slate-800">
               <button type="button" onClick={() => setActiveTab('compliance')} className={`px-4 py-2 rounded-xl text-[10px] font-black uppercase tracking-widest transition-all ${activeTab === 'compliance' ? 'bg-slate-800 text-aura shadow-lg' : 'text-slate-500 hover:text-white'}`}>Compliance</button>
               <button type="button" onClick={() => setActiveTab('draft')} className={`px-4 py-2 rounded-xl text-[10px] font-black uppercase tracking-widest transition-all ${activeTab === 'draft' ? 'bg-slate-800 text-aura shadow-lg' : 'text-slate-500 hover:text-white'}`}>Draft</button>
               <button type="button" onClick={() => setActiveTab('research')} className={`px-4 py-2 rounded-xl text-[10px] font-black uppercase tracking-widest transition-all ${activeTab === 'research' ? 'bg-slate-800 text-aura shadow-lg' : 'text-slate-500 hover:text-white'}`}>Research</button>
            </div>
         </div>

         <div className="space-y-12">
            {activeTab === 'research' ? (
              <DomainTool
                title={T['research'].title}
                description={<>General information about the law on a question, the options people commonly have, and where to get help from a person. With a model serving, an AI model writes the answer; it does not apply the law to your situation or say what you should do. Not legal advice.</>}
                endpoint="/api/v1/law/research"
                resultKey="analysis"
                submitLabel="Research question"
                renderExtra={(r: any) => <>
                  {/* W1166 (P5.11 clause 4) - every answer's urgent routes first, whatever the screen recognised */}
                  {Array.isArray(r?.urgent) && r.urgent.length > 0 && <div data-testid="law-research-urgent"><UrgentRoutes routes={r.urgent} /></div>}
                  {/* W1167 (P5.11 clause 7) - a subject that is regulated advice: its row, who regulates it, the pages read */}
                  {r?.boundary ? <div data-testid="law-research-boundary"><RegulatedBoundary b={r.boundary} /></div> : null}
                  {/* W1170 (P5.11 clause 6) - each Act the answer shows, with the source it resolves against; one
                      that resolves against none is withheld from the text, and said here only by why */}
                  {(r?.authorities?.shown?.length || r?.authorities?.withheld?.length) ? (
                    <div data-testid="law-research-authorities" className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
                      <p className="text-[10px] font-bold text-slate-300">Acts named in this answer</p>
                      <ul className="space-y-0.5">
                        {(r.authorities.shown ?? []).map((a: any) => (
                          <li key={a.name} data-testid="law-research-authority" className="text-[10px] text-slate-300">
                            {a.name}: {a.basis}{a.checked ? `, ${a.checked}` : ''}.</li>))}
                        {(r.authorities.withheld ?? []).map((w: any) => (
                          <li key={w.basis} data-testid="law-research-authority-withheld" className="text-[10px] text-amber-300">
                            An Act withheld from the answer{w.times > 1 ? ` (named ${w.times} times)` : ''}: {w.basis}.</li>))}
                      </ul>
                    </div>) : null}
                  {(r?.authorities?.other?.shown?.length || r?.authorities?.other?.withheld?.length)
                    ? <OtherAuthorities other={r.authorities.other} /> : null}
                  {Array.isArray(r?.published_material) && r.published_material.length > 0
                    ? <PublishedMaterial items={r.published_material} /> : null}
                  {Array.isArray(r?.routed_to_people) && r.routed_to_people.length > 0 ? (
                  /* W874 (FU-1082), W1167 - a question about the person's own case, or on a subject that is
                     regulated advice, is routed to people: who they are */
                  <div data-testid="law-routed-to-people" className="p-3 rounded-xl bg-slate-950 border border-amber-500/30 space-y-1">
                    <HelpFromAPerson places={r.routed_to_people} heading="Help from a person" tone="text-amber-300" />
                  </div>
                ) : null}
                  {Array.isArray(r?.help_from_a_person) && r.help_from_a_person.length > 0 && (
                    <div data-testid="law-research-help" className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
                      <HelpFromAPerson places={r.help_from_a_person} heading="Help from a person" tone="text-slate-300" /></div>)}</>}
                fields={[
                  { name: 'question', label: 'Legal question', type: 'textarea', placeholder: 'e.g. Can an employer enforce a 12-month non-compete clause against a junior employee?' },
                  { name: 'area_of_law', label: 'Area of law', type: 'select', options: ['general', 'contract', 'employment', 'intellectual property', 'data protection', 'dispute resolution', 'company', 'property', 'consumer'], default: 'general' },
                  { name: 'jurisdiction', label: 'Jurisdiction', type: 'text', default: 'England & Wales' },
                ]}
              />
            ) : activeTab === 'draft' ? (
              <DomainTool
                title={T['draft'].title}
                description={<>Pick a template. With a model serving, an AI model writes a first draft from the template for your parties: a starting point that a solicitor must review before anyone relies on it, signs it or sends it.
                  {(templatesHeld?.templates ?? []).length > 0 && (
                    <span className="block text-[10px] text-amber-400 mt-1" data-testid="law-templates-held">
                      Held for a qualified read: {(templatesHeld!.templates ?? []).map(t => templateNames[t] ?? t).join(', ')} - {templatesHeld!.reason}
                    </span>
                  )}
                  {templatesReserved?.reason && (
                    <span className="block text-[10px] text-amber-400 mt-1" data-testid="law-templates-reserved">
                      {templatesReserved!.reason} {templatesReserved!.screen_basis ?? ''}
                    </span>
                  )}
                  {templatesNote && <span className="block text-[10px] text-amber-400 mt-1" data-testid="law-templates-note">{templatesNote}</span>}</>}
                endpoint="/api/v1/law/generate"
                resultKey="document"
                submitLabel="Draft document"
                fields={[
                  { name: 'template_id', label: 'Template', type: 'select', options: (templates && templates.length > 0 ? templates : ['nda', 'employment_contract', 'service_agreement', 'partnership_deed', 'privacy_policy', 'terms_of_service', 'ip_assignment', 'data_processing_agreement']), optionLabels: templateNames, default: 'nda' },
                  { name: 'parties', label: 'Parties (key: value per line)', type: 'keyvalue', default: 'party_a: \nparty_b: ' },
                  { name: 'custom_instructions', label: 'Custom instructions (optional)', type: 'textarea', placeholder: 'e.g. 2-year term, mutual confidentiality, governed by English law' },
                  { name: 'jurisdiction', label: 'Jurisdiction', type: 'text', default: 'England & Wales' },
                ]}
              />
            ) : (
              /* W662 (FU-726) - the shared tool component, like every other form tool on this hub: the compliance
                 verdict and the floor note the response carries are shown, and the output can be copied,
                 downloaded, refined and saved to My Work. It was a hand-built form that showed none of those. */
              <DomainTool
                title={T['compliance'].title}
                description={<>Paste a contract or other legal document. With a model serving, an AI model explains in general terms what clauses of this kind commonly mean and lists questions to take to a solicitor; it does not assess your document's risks, recommend changes or propose terms. Not legal advice.</>}
                endpoint="/api/v1/law/analyse"
                resultKey="analysis"
                submitLabel="Analyse document"
                renderExtra={(r: any) => (Array.isArray(r?.help_from_a_person) && r.help_from_a_person.length > 0
                  ? <div data-testid="law-analyse-help" className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
                    <HelpFromAPerson places={r.help_from_a_person} heading="Help from a person" tone="text-slate-300" /></div> : null)}
                fields={[
                  { name: 'document_text', label: 'Legal document text', type: 'textarea', placeholder: 'Paste the legal document text here…' },
                  //  W1741 - the four ids stay (the route and the fabric read them); the labels say what each asks for
                  { name: 'analysis_focus', label: 'What to explain', type: 'select', options: ['general', 'risk', 'compliance', 'negotiation'],
                    optionLabels: { general: 'The clauses in general', risk: 'Clauses people often ask a solicitor about', compliance: 'Clauses that relate to rules such as data protection', negotiation: 'Clauses often discussed before signing' }, default: 'general' },
                ]}
              />
            )}
         </div>
      </Card>

      {/* W1818 (P5.15 clause 7, Law) - THE REVIEW EACH FORM HAS REACHED, each line in the server's words: its tool, the
          tier and its basis, and the Law reviewer agent's calibration, with its rates once it has a run of its own;
          and what the Law reviewer is, in the Law router's sentence. A failed read is said on its form's line. */}
      <Card className="p-6" data-testid="law-tiers">
        <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3">The review each form has reached</h3>
        {lawTools?.reviewer?.said && (
          <p data-testid="law-reviewer-said" className="text-[10px] text-slate-400 leading-relaxed mb-3">{lawTools.reviewer.said}</p>
        )}
        <ul className="space-y-3">
          {REVIEWED.map(([tab]) => {
            const got = tiers[tab];
            const said = got?.said;
            return (
              <li key={tab} data-testid="law-tier" className="text-[10px] text-slate-300 space-y-0.5">
                <p data-testid="law-tier-tool" className="font-bold text-white">{T[tab]?.title ?? tab}{said ? ` · ${said.tool}` : ''}</p>
                {got?.error ? (
                  <p data-testid="law-tier-refusal" className="text-amber-300 leading-relaxed">The tier of review this form has reached could not be read, so none is shown: {got.error}</p>
                ) : !said ? (
                  <p className="text-slate-600">Reading the tier of review this form has reached…</p>
                ) : (
                  <>
                    <p data-testid="law-tier-review" className="text-slate-400 leading-relaxed">
                      <span className="font-black uppercase tracking-widest text-[9px] text-slate-300">Review reached: {said.review.label}</span>
                      {' — '}{said.review.basis}.
                    </p>
                    {said.reviewer && (
                      <p data-testid="law-tier-reviewer" className="text-slate-400 leading-relaxed">
                        <span className="font-black uppercase tracking-widest text-[9px] text-slate-300">Reviewer agent ({said.reviewer.agent}): {said.reviewer.label}</span>
                        {' — '}{said.reviewer.basis}.
                      </p>
                    )}
                    {said.reviewer?.rates && (
                      <p data-testid="law-tier-reviewer-rates" className="text-slate-500 leading-relaxed">{said.reviewer.rates.basis}.</p>
                    )}
                  </>
                )}
              </li>
            );
          })}
        </ul>
      </Card>
      {/* W1086 (P5.18 clause 3) - the one list of what waits on you, from the records it reads */}
      <Card className="p-6">
        <WaitingPanel />
      </Card>

      {/* W1081 (P5.18 clauses 1 and 2) - the enterprise's own agreements, as records that say only what is true of
          them: kept only for a signed-in person, and never on an entity of this platform as a party */}
      <Card className="p-6">
        <AgreementsPanel />
      </Card>

      {/* W1083 (P5.19) - the physical assets held under those agreements, as records and evidence: six facts kept
          apart, nothing computed across them, and nothing connected or controlled */}
      <Card className="p-6">
        <AssetsPanel />
      </Card>

      {/* W1745 (M18; P4.2) - what is kept of your Law questions, seen and deleted by you (signed in) */}
      <Card className="p-6">
        <LawKeptPanel />
      </Card>
    </div>
  );
};
