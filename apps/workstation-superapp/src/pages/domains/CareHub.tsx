import { StartProjectCTA } from '../../components/StartProjectCTA';
import KeptQuestions from '../../components/KeptQuestions';   // W1758 (M18)
import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Badge, Button } from '@workstation/ui';
import { Layers, HeartPulse, History } from 'lucide-react';
import { useAdaptiveUI } from '../../components/AdaptiveUIProvider';
import { DomainTool } from '../../components/DomainTool';
import { toolsFor } from '../../lib/toolRegistry';
import { useTab } from '../../lib/useTab';   // W1027 - the tab is in the address
import { apiJson, errorMessage } from '../../lib/api';     // W955 (P5.13 clause 1)
import NidirectSteps from '../../components/NidirectSteps';   // G174 (FU-3016)
import UrgentRoutes from '../../components/UrgentRoutes';   // W1816 (P5.13 clause 3)

const CARE_TABS = ['clinical', 'care-plan', 'risk', 'safeguarding'] as const;
//  W1760 review 1 (the 999 line first: W1733, M12, M16) - what every Care answer draws before anything else: the
//  server's 999 line (danger_first, the risk door's "If anyone is in immediate danger, call 999 now."), then Care's
//  urgent routes from the one list, whose first step says what 999 is for but tells no one to call
const careFirst = (r: any) => (
  <div data-testid="care-urgent">
    {r?.danger_first && <p data-testid="care-danger-first" className="text-sm font-black text-rose-200">{r.danger_first}</p>}
    <UrgentRoutes routes={r?.urgent} />
    {/* G174 (FU-3016) - a safeguarding answer's own block: nidirect's steps for a child or an adult at risk */}
    {r?.northern_ireland && <NidirectSteps block={r.northern_ireland} />}
  </div>
);
//  W1185 (FU-1823) - the four tools whose tiers the page states together, in the order of their tabs, each with the
//  route its form sends to
const REVIEWED: ReadonlyArray<readonly [(typeof CARE_TABS)[number], string]> = [
  ['clinical', '/api/v1/care/handover'], ['care-plan', '/api/v1/care/care-plan'],
  ['risk', '/api/v1/care/risk-assess'], ['safeguarding', '/api/v1/care/safeguarding'],
];

export const CareHub: React.FC = () => {
  const T = toolsFor('/care');   // W470 — the one tool registry the front doors count from
  const navigate = useNavigate();
  const { layout, emotionalAdjustment } = useAdaptiveUI();
  const [activeTab, setActiveTab] = useTab(CARE_TABS, 'clinical');
  // W825 (FU-862) - the tools the API lists (GET /api/v1/care/tools had no caller): the select shows each runnable
  // tool's name and sends its id. Withheld and retired instruments stay out of the select, as its label says.
  const [toolNames, setToolNames] = useState<Record<string, string>>({});
  //  W955 (P5.13 clause 1) - each tool with its rows of the register of sources. A failed read is said, in the
  //  server's words, and the ids stay as the select's labels: nothing is claimed about a list that was not read
  const [tools, setTools] = useState<any[]>([]);
  const [sourcesBasis, setSourcesBasis] = useState('');
  const [toolsNote, setToolsNote] = useState('');
  useEffect(() => {
    let alive = true;
    apiJson<any>('/api/v1/care/tools')
      .then(d => {
        if (!alive || !Array.isArray(d?.tools)) return;
        const names: Record<string, string> = {};
        d.tools.forEach((t: any) => { if (t?.id && t?.name && t?.type !== 'withheld' && t?.type !== 'retired') names[String(t.id)] = String(t.name); });
        setToolNames(names);
        setTools(d.tools);
        setSourcesBasis(typeof d.sources_basis === 'string' ? d.sources_basis : '');
      })
      .catch(e => { if (alive) setToolsNote(`The tools and their sources could not be read: ${errorMessage(e)}`); });
    return () => { alive = false; };
  }, []);

  //  W863 (FU-1056) - the open hazard log: each hazard with its guard, or said to be unguarded
  const [hazards, setHazards] = useState<any>(null);
  //  W976 (FU-399 part 10) - a refused read of the log is said in its place. It was dropped in silence, so a log the
  //  server refused to give read the same as a page that has none.
  const [hazardsNote, setHazardsNote] = useState('');
  useEffect(() => {
    let alive = true;
    apiJson<any>('/api/v1/care/hazards').then(d => { if (alive) setHazards(d); })
      .catch(e => { if (alive) setHazardsNote(`The open hazard log could not be read: ${errorMessage(e)}`); });
    return () => { alive = false; };
  }, []);

  //  W1185 (FU-1823, P5.15) - EVERY CARE TOOL'S TIER OF REVIEW, IN ONE PLACE. Each tool's tier and its reviewer's
  //  calibration were said only by the options inside its own tab, so no place on the page gave the four together.
  //  Each line is its tool's answer from GET /api/v1/review-options: the answer the options before its form read, the
  //  one tier function every answer passes through and the reviewer's calibration as the server states it. That route
  //  is every signed-in person's; the tier route is the administrator's. The page types no tier, figure or sentence of
  //  the tier's, and an answer that carries no tier is not shown as one.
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
        .catch(e => { if (alive) setTiers(t => ({ ...t, [tab]: { error: errorMessage(e) } })); });
    });
    return () => { alive = false; };
  }, []);

  return (
    <div className="space-y-12 pb-24">
      <header className="flex flex-col @[480px]:flex-row @[480px]:justify-between @[480px]:items-end gap-6">
        <div>
          <h1 className="text-3xl @[480px]:text-4xl @[680px]:text-6xl font-black mb-1 text-ink tracking-tighter italic break-words">Sanctuary of Healing</h1>
          <div className="flex items-center gap-4">
             <p className="text-danger font-black uppercase text-xs tracking-[0.3em]">Care Hub • the tools are in the tabs below</p>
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
        <div className="flex gap-4 flex-wrap shrink-0">
           <Button type="button" onClick={() => navigate('/reactor?domain=care')} variant="outline"><History size={18} /> Open the Reactor (care)</Button>
           <Button type="button" onClick={() => navigate('/projects?realm=care&domain=service&new=1')} className="bg-vital text-accent-ink shadow-xl shadow-vital/20">
              <HeartPulse size={18} /> Start a care project
           </Button>
        </div>
      </header>
      {/* G174 review 1 - typed here and always drawn: no answer, no connection or a refused form takes it away */}
      <p data-testid="care-danger-always" className="text-sm font-bold text-danger">If anyone is in immediate danger, call 999 now.</p>
      <StartProjectCTA realm="care" domain="service" />

      <Card className="p-10 space-y-10">
         <div className="flex justify-between items-center border-b border-white/5 pb-8">
            <h3 className="text-2xl font-black text-ink flex items-center gap-4 uppercase tracking-tight">
               <Layers size={24} className="text-danger" />
               Clinical Engines
            </h3>
            <div className="flex gap-4 p-1 rounded-2xl bg-surface border border-subtle">
               <button type="button" onClick={() => setActiveTab('clinical')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'clinical' ? 'bg-surface-raised text-danger shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Clinical</button>
               <button type="button" onClick={() => setActiveTab('care-plan')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'care-plan' ? 'bg-surface-raised text-danger shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Care Plan</button>
               <button type="button" onClick={() => setActiveTab('risk')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'risk' ? 'bg-surface-raised text-danger shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Risk Assess</button>
               <button type="button" onClick={() => setActiveTab('safeguarding')} className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${activeTab === 'safeguarding' ? 'bg-surface-raised text-danger shadow-lg' : 'text-ink-muted hover:text-ink'}`}>Safeguarding</button>
            </div>
         </div>

         {/* W1708 review 1 (FU-2006) - none of the four offers "Refine this output" (refinable false): POST /api/v1/refine
             refuses every refine of a Care tool's draft and sends it back to the tool's form, which the card says */}
         <div className="space-y-12">
            {activeTab === 'care-plan' ? (
              <DomainTool
                title={T['care-plan'].title}
                description={<>Describe the person and their needs — Workstation's <span className="text-danger">own</span> AI drafts an organiser of what you supply (goals, interventions, review schedule), in-house. It is a draft, not a care plan.</>}
                endpoint="/api/v1/care/care-plan"
                resultKey="care_plan"
                submitLabel="Build care plan"
                refinable={false}
                // W1816 (P5.13 clause 3) - Care's urgent routes from the one list, before anything else of the answer
                renderFirst={careFirst}
                fields={[
                  { name: 'patient_profile', label: 'Patient profile (key: value per line)', type: 'keyvalue', default: 'age: \ncondition: \nmobility: ' },
                  { name: 'care_needs', label: 'Care needs (one per line)', type: 'list', placeholder: 'breathlessness management\nfalls prevention' },
                  { name: 'setting', label: 'Setting', type: 'select', options: ['community', 'hospital', 'care_home', 'mental_health'], default: 'community' },
                  { name: 'duration_weeks', label: 'Duration (weeks)', type: 'text', default: '4' },
                  { name: 'care_model', label: 'Care model', type: 'text', default: 'person_centred' },
                ]}
              />
            ) : activeTab === 'risk' ? (
              <DomainTool
                title={T['risk'].title}
                description={<>Enter the observations — the NEWS2 score is <span className="text-danger">computed in-house from the published chart</span> and shown after the urgent routes and the 999 line, with its band and the chart's clinical response; nothing is composed and nothing interprets it. MUST and Waterlow are withheld on their owners' terms. The care frames are used through the care plan tab, and safeguarding through its own tab. A decision aid — clinical judgement by a qualified professional is required.</>}
                endpoint="/api/v1/care/risk-assess"
                resultKey="assessment"
                // W1816 (M16 review 2) - the 999 line opens the text, drawn before the badge and the score
                emergencyFirst
                submitLabel="Assess risk"
                refinable={false}
                // W1816 (P5.13 clause 3) - Care's urgent routes from the one list, before anything else of the answer
                renderFirst={careFirst}
                renderExtra={(r: any) => r.held ? (
                  // W1718 (FU-1887) - a score for someone's care is held: the server's 999 line first, then that it
                  // is held for a named reviewer; nothing of the score is in the answer, so nothing of it is drawn
                  <div className="p-4 rounded-xl bg-overlay border border-danger/40 space-y-2" data-testid="care-held">
                    <p className="text-xs text-danger font-bold" data-testid="care-held-said">{r.said}</p>
                    <p className="text-xs text-ink-secondary" data-testid="care-held-reason">{r.held_said}</p>
                  </div>
                ) : r.score && (
                  <div className="p-4 rounded-xl bg-overlay border border-subtle space-y-2" data-testid="care-score">
                    {/* W1718 - a training score is labelled first, in the server's words */}
                    {r.label && <p className="text-xs text-warn font-black" data-testid="care-training-label">{r.label}</p>}
                    {/* W457 (P1.9) — the computed score renders FIRST; W1733 - the text below it holds typed lines only, and nothing interprets the score */}
                    {r.score.available === false ? (
                      <p className="text-xs text-warn font-bold">{r.score.note}</p>
                    ) : (
                      <>
                        <p className="text-sm font-black text-ink">{String(r.score.tool).toUpperCase().replace('_', ' ')} {r.score.tool === 'falls_risk' ? 'factor count ' : r.score.complete === false && r.score.total != null ? '≥ ' : ''}{r.score.total ?? '—'}{r.score.band ? <span className={`ml-2 text-xs uppercase tracking-widest px-1.5 py-0.5 rounded ${/high|very high|emergency/i.test(r.score.band) ? 'bg-danger/15 text-danger' : /medium|at risk|warranted/i.test(r.score.band) ? 'bg-warn/15 text-warn' : /not assessed|no trigger recorded|no band/i.test(r.score.band) ? 'bg-surface-raised text-ink-muted' : 'bg-ok/15 text-ok'}`}>{r.score.band}</span> : null}</p>
                        {r.score.response && <p className="text-xs text-ink-secondary">{r.score.response}</p>}
                        <p className="text-xs text-ink-muted">{r.score.table} · {r.score.basis}</p>
                        {/* W1098 (FU-1275) - the acknowledgement the chart's owner requires, whole, where its score is read */}
                        {r.score.acknowledgement && (
                          <p className="text-xs text-ink-muted" data-testid="care-score-acknowledgement">{r.score.acknowledgement}</p>
                        )}
                        <div className="flex flex-wrap gap-1.5">
                          {Object.entries(r.score.components || {}).map(([k, v]: [string, any]) => (
                            <span key={k} className="text-xs px-1.5 py-0.5 rounded bg-surface text-ink-muted" title={v.note || ''}>{k.replace(/_/g, ' ')}: {String(v.value)} → <b className="text-ink">{v.points}</b></span>
                          ))}
                        </div>
                        {/* W496 (FU-113) - a green chip for "no trigger recorded" read as a clean
                            result, and a key the instrument did not understand was dropped in silence. */}
                        {r.score.assessed === false && (
                          <p className="text-xs text-ink-muted font-bold" data-testid="care-not-assessed">
                            Not assessed — none of this instrument's factors was recorded, so nothing here is a finding about the patient.
                          </p>
                        )}
                        {(r.score.keys_not_read || []).length > 0 && (
                          <p className="text-xs text-warn font-bold" data-testid="care-keys-not-read"
                             title={(r.score.warnings || []).join(' | ')}>
                            Not read: {r.score.keys_not_read.join(' · ')} — these are not part of this instrument, so they did not affect the result.
                          </p>
                        )}
                        {(r.score.missing || []).length > 0 && <p className="text-xs text-warn font-bold">Incomplete — missing: {r.score.missing.join(' · ')}. The total is a lower bound{r.score.band ? '' : ' — no band until the missing observations are recorded'}.</p>}
                        {(r.score.warnings || []).length > 0 && <p className="text-xs text-warn">{r.score.warnings.join(' · ')}</p>}
                        {r.score.note && (r.score.missing || []).length === 0 && <p className="text-xs text-ink-muted">{r.score.note}</p>}
                      </>
                    )}
                  </div>
                )}
                fields={[
                  // W1733 (FU-1886) - each entry goes to its own door: only a score comes here; the frames go to the care plan tab and
                  // the safeguarding entry to its tab. Nothing here is composed, so no clinical context is asked for.
                  { name: 'tool', label: 'Tool (news2 computes a score and nothing is composed; the care frames are used through the care plan tab and safeguarding through its own tab; must and waterlow are withheld on their owners terms and the falls count is retired)', type: 'select', options: ['news2'], optionLabels: toolNames, default: 'news2' },
                  // W1718 - what the score is for is asked, never assumed: someone's care is held for a named reviewer
                  { name: 'purpose', label: 'What is this score for? (someone\'s care is held for a named reviewer; training shows it, labelled)', type: 'select', options: ['direct_care', 'training'], optionLabels: { direct_care: 'Someone\'s care (held for a named reviewer)', training: 'Training with made-up observations' }, default: 'direct_care' },
                  { name: 'reviewer', label: 'Clinical reviewer from the roster (optional; with sign-in on the held score is kept for them)', type: 'text', placeholder: 'the reviewer\'s account' },
                  { name: 'patient_data', label: 'Observations / data (key: value per line)', type: 'keyvalue', default: 'resp_rate: \nspo2: \noxygen: air\nsystolic_bp: \npulse: \ntemp: \nconsciousness: alert' },
                ]}
              />
            ) : activeTab === 'safeguarding' ? (
              <DomainTool
                title={T['safeguarding'].title}
                description={<>Describe a safeguarding concern — Workstation's <span className="text-danger">own</span> AI structures the right response under the Care Act 2014 (immediate-safety check, category, who to notify, what to record, consent &amp; Making Safeguarding Personal), in-house. Process guidance only — if anyone is in immediate danger, call 999.</>}
                endpoint="/api/v1/care/safeguarding"
                resultKey="guidance"
                emergencyFirst
                submitLabel="Set out the process"
                refinable={false}
                // W1816 (P5.13 clause 3) - Care's urgent routes from the one list, before anything else of the answer
                renderFirst={careFirst}
                fields={[
                  // W950 (P5.13 clause 4) - who the concern is about is asked, never assumed: a child's concern gets
                  // the children's route and nothing is composed
                  { name: 'concern_about', label: 'Who is the concern about?', type: 'select', options: ['', 'an adult', 'a child or young person'],
                    optionLabels: { '': 'Choose one', 'an adult': 'An adult', 'a child or young person': 'A child or young person' }, default: '' },
                  { name: 'concern', label: 'Safeguarding concern', type: 'textarea', placeholder: 'e.g. an elderly client has unexplained bruising and seems fearful of a relative who manages their finances' },
                  { name: 'setting', label: 'Setting', type: 'select', options: ['community', 'hospital', 'care_home', 'domiciliary'], default: 'community' },
                  { name: 'person_context', label: 'Context (optional)', type: 'textarea', placeholder: 'adult at risk, capacity, who is involved…' },
                  { name: 'jurisdiction', label: 'Framework', type: 'text', default: 'England (Care Act 2014)' },
                ]}
              />
            ) : (
              <DomainTool
                title={T['clinical'].title}
                description={<>Compose a structured clinical handover — Workstation's <span className="text-danger">own</span> AI drafts it using the SBAR/ISBAR framework, in-house.</>}
                endpoint="/api/v1/care/handover"
                resultKey="handover"
                submitLabel="Compose handover"
                refinable={false}
                // W1816 (P5.13 clause 3) - Care's urgent routes from the one list, before anything else of the answer
                renderFirst={careFirst}
                fields={[
                  { name: 'patient_summary', label: 'Patient summary', type: 'textarea', placeholder: 'e.g. 72yo M, admitted with community-acquired pneumonia, day 2 post-op' },
                  { name: 'current_situation', label: 'Current situation', type: 'textarea', placeholder: 'e.g. rising NEWS2, new confusion, sats 92% on 2L' },
                  { name: 'background', label: 'Background', type: 'text', placeholder: 'relevant history / admission reason' },
                  { name: 'assessment', label: 'Assessment', type: 'text', placeholder: 'your clinical assessment' },
                  { name: 'recommendation', label: 'Recommendation', type: 'text', placeholder: 'what you recommend / are asking for' },
                  { name: 'handover_type', label: 'Framework', type: 'select', options: ['sbar', 'isbar', 'nursing', 'medical'], default: 'sbar' },
                ]}
              />
            )}
         </div>
      </Card>
      {/* W1185 (FU-1823, P5.15) - THE REVIEW EACH TOOL HAS REACHED, the four together, each line in the server's
          words: its tool, the tier and its basis, and the reviewer agent's calibration, with its rates once it has a
          run of its own. A failed read is said on its tool's line, and no tier is shown there. */}
      <Card className="p-6" data-testid="care-tiers">
        <h3 className="text-xs font-semibold text-ink-muted mb-3">The review each tool has reached</h3>
        <ul className="space-y-3">
          {REVIEWED.map(([tab]) => {
            const got = tiers[tab];
            const said = got?.said;
            return (
              <li key={tab} data-testid="care-tier" className="text-xs text-ink-secondary space-y-0.5">
                <p data-testid="care-tier-tool" className="font-bold text-ink">{T[tab].title}{said ? ` · ${said.tool}` : ''}</p>
                {got?.error ? (
                  <p data-testid="care-tier-refusal" className="text-warn leading-relaxed">The tier of review this tool has reached could not be read, so none is shown: {got.error}</p>
                ) : !said ? (
                  <p className="text-ink-muted">Reading the tier of review this tool has reached…</p>
                ) : (
                  <>
                    <p data-testid="care-tier-review" className="text-ink-muted leading-relaxed">
                      <span className="font-black uppercase tracking-widest text-xs text-ink-secondary">Review reached: {said.review.label}</span>
                      {' — '}{said.review.basis}.
                    </p>
                    {said.reviewer && (
                      <p data-testid="care-tier-reviewer" className="text-ink-muted leading-relaxed">
                        <span className="font-black uppercase tracking-widest text-xs text-ink-secondary">Reviewer agent ({said.reviewer.agent}): {said.reviewer.label}</span>
                        {' — '}{said.reviewer.basis}.
                      </p>
                    )}
                    {said.reviewer?.rates && (
                      <p data-testid="care-tier-reviewer-rates" className="text-ink-muted leading-relaxed">{said.reviewer.rates.basis}.</p>
                    )}
                  </>
                )}
              </li>
            );
          })}
        </ul>
      </Card>
      {/* W955 (P5.13 clause 1) - WHERE EACH TOOL'S STANDARD COMES FROM: the rows of the one register of sources each
          entry points at, in the server's sentences (status, the date read, whether within the review period) */}
      {(toolsNote || tools.length > 0) && (
        <Card className="p-6" data-testid="care-sources">
          <h3 className="text-xs font-semibold text-ink-muted mb-1">Where each tool's standard comes from</h3>
          {toolsNote && <p data-testid="care-sources-refusal" className="text-xs text-warn">{toolsNote}</p>}
          {sourcesBasis && <p className="text-xs text-ink-muted mb-3">{sourcesBasis}</p>}
          <ul className="space-y-2">
            {tools.map((t: any) => (
              <li key={t.id} data-testid="care-source-tool" className="text-xs text-ink-secondary">
                <span className="font-bold text-ink">{t.name}</span>: {t.standard}
                {(t.sources ?? []).length === 0
                  ? <span className="text-ink-muted"> - no row of the register is named for this entry.</span>
                  : (
                    <ul className="ml-4 mt-1 space-y-0.5">
                      {t.sources.map((s: any) => (
                        <li key={s.id} data-testid="care-source-row" className="text-ink-muted">
                          <span className="font-mono text-ink-muted">{s.id}</span> · {s.status_said}
                        </li>
                      ))}
                    </ul>
                  )}
              </li>
            ))}
          </ul>
        </Card>
      )}
      {hazardsNote && (
        <Card className="p-6" data-testid="care-hazard-refusal">
          <h3 className="text-xs font-semibold text-ink-muted mb-1">Hazard log - open</h3>
          <p role="alert" className="text-xs text-warn">{hazardsNote}</p>
        </Card>
      )}
      {hazards?.hazards && (
        <Card className="p-6" data-testid="care-hazard-log">
          <h3 className="text-xs font-semibold text-ink-muted mb-1">Hazard log - open</h3>
          <p className="text-xs text-ink-muted mb-3">{hazards.basis}</p>
          <ul className="space-y-2">
            {hazards.hazards.map((h: any) => (
              <li key={h.id} className="text-xs text-ink-secondary" data-testid="care-hazard">
                <span className="font-mono text-ink-muted">{h.id}</span> · {h.tool} · {h.hazard} -{' '}
                {h.guarded
                  ? <span className="text-ok">guarded: {h.how}</span>
                  : <span className="text-warn">{h.guard && h.guard_present === false ? `GUARD MISSING (${h.guard}): ` : ''}{h.how}</span>}
                {h.residual && <span className="text-ink-muted"> Not covered: {h.residual}.</span>}
              </li>
            ))}
          </ul>
        </Card>
      )}
      {/* W1758 (M18; P4.2) - what is kept of your questions on this page, seen and deleted by you (signed in) */}
      <Card className="p-6"><KeptQuestions page="care" title="What is kept of your Care questions" /></Card>
    </div>
  );
};
