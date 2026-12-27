import { SendOutside } from '../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import React, { useEffect, useRef, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { FileText, Loader2, Sparkles, RefreshCw, Layers, Download } from 'lucide-react';
import { downloadExport } from '../lib/download';
import { apiJson, ApiError, errorMessage, provenanceBadge, qmsChip, qmsStubFlag, complianceChip, immuneReading } from '../lib/api';
import { bodyDetail, bodyOrNull } from '../lib/api';   // W1825 (M45) - the price route's answer, read once
import { ReadFailures, useReadFailures } from '../components/ReadFailures';   // W928
import { Technical } from '../components/TechnicalDetails';   // W1257 - the quality bar's chip is a technical label
import { qualityBarPlain } from '../lib/plainWords';   // W1257 - the quality bar in plain words
import { RichText } from '../components/RichText';   // W1255 - a deliverable is rendered, never raw markdown

interface DType { id: string; sections: string[] }
interface DeliverableSummary {
  id: string; type: string; title: string; vsb_id?: string;
  versions: number; served_by?: string; updated_at?: string; qms_gate_passed?: boolean | null;
  stub_found?: boolean | null; stub_marker_found?: boolean | null; substantive_length?: boolean | null;   // FU-933
  is_external?: boolean;   // W490 (refutation) — without it the ROW badge greened an external serve
  compliance_overall?: string | null;   // W455 — a FAIL is visible on the row
}
interface QualityAssurance {
  quality?: { qms_gate_passed?: boolean | null; qms_basis?: string; delivery_coverage?: number; bar?: string[];
    // §10 (W419) — the bar resolved per-criterion in THREE states. `measured` counts only what the
    // gate computed; `attested` counts what a caller asserted and nothing verified. Rendering one
    // conflated number is what let 4 real measurements vouch for 12 nobody evaluated.
    bar_measured?: { measured: number; attested: number; not_measured: number; summary?: string;
      measured_criteria?: string[]; attested_criteria?: string[]; gate_measurements_summary?: string };
    qms_non_conformance_rate?: number; quality_record_hash?: string; document_controlled?: boolean;
    compliance?: { overall?: string; compliant?: boolean; verdicts?: { framework: string; status: string }[] } };
  biomimetic?: { immune?: { health?: number }; circadian?: string; layers?: string[]; self?: string };
}
// W1708 (FU-2006) - what a refine's answer said it was, kept with the version saved from it: its tier of review and
// each check it went through, in the refine's own sentences
interface RefineKept {
  refine_id?: string | null; review?: { tier?: string; label?: string; basis?: string };
  checks?: { by?: string; check?: string; said?: string }[]; basis?: string;
}
interface Deliverable {
  id: string; type: string; title: string; brief: string; sections: string[];
  vsb_id?: string | null;   // W1825 (M45) - the entity it was made for, whose price route prices it
  content: string; ai_provenance: { posture: string; served_by: string; is_external: boolean; refine?: RefineKept };
  quality_assurance?: QualityAssurance;
  // W574 (M1 R2.5) — the payload has always carried `atp_measured` and `atp_basis` saying the ratio
  // is a simulation that cannot fall; the type stopped at the number, so the only fields that could
  // have qualified it were invisible to the page that claimed ATP had been "expended".
  homeostasis?: { posture?: string; organism?: { circadian?: string;
                                                 energy_ratio?: number | null; energy_basis?: string; energy_scope_said?: string | null } } | null;
  // §13 (W-versions) — each version carries its full stored text (the API already returns it);
  // the UI now lets the user read any prior version, not just the count.
  versions: { created_at: string; content?: string; brief?: string; ai_provenance?: { refine?: RefineKept } }[];
  // §13 (W425) — a regeneration is now an IMPROVEMENT pass over the prior draft, and whether it
  // actually improved is MEASURED. It has to reach the screen: the old behaviour replaced the
  // content unconditionally, so a worse draft could displace a better one with nothing said.
  improvement?: {
    compared_against_prior_draft: boolean;
    improvement_focus?: string[];
    coverage_before?: number | null; coverage_after?: number | null;
    coverage_delta?: number | null;
    sections_uncovered_after?: string[];
    verdict: 'improved' | 'regressed' | 'unchanged' | 'not_compared';
    note?: string | null;
  };
}

//  W1760 (P5.13) - A REFUSAL THAT OPENS WITH THE 999 LINE KEEPS IT FIRST. A care score or a safeguarding concern asked for
//  here is refused and sent to the Care page with the 999 line first (agentic_core/api/care.py RISK_URGENT, which
//  test_lane_e_w1760 holds this to); the page's own words (what failed, the status) come after that line, never before it.
export const URGENT_FIRST = 'If anyone is in immediate danger, call 999 now.';
export function urgentFirst(said: string, e: unknown): string {
  const detail = e instanceof ApiError ? e.detail : '';   // ApiError's detail is already text (lib/api reads it through bodyDetail)
  return detail.startsWith(URGENT_FIRST) && said.includes(detail)
    ? `${URGENT_FIRST} ${said.replace(detail, detail.slice(URGENT_FIRST.length).trim())}` : said;
}

export const Deliverables: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W928 - a read that fails is said
  const [types, setTypes] = useState<DType[]>([]);
  const [list, setList] = useState<DeliverableSummary[]>([]);
  const [type, setType] = useState('report');
  const [title, setTitle] = useState('');
  const [brief, setBrief] = useState('a halal, zero-waste community meal service for elderly Londoners');
  const [producing, setProducing] = useState(false);
  const [selected, setSelected] = useState<Deliverable | null>(null);
  const [viewVer, setViewVer] = useState<number | null>(null);   // §13 (W-versions) — which version's text is shown (null = latest)
  const [regenBrief, setRegenBrief] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [dlFormat, setDlFormat] = useState('md');   // §4.9 — selectable in-house export format
  // The live export formats are fetched from the backend so the selector reflects REAL capability
  // (e.g. PDF appears only when the in-house renderer is available). Falls back to the always-on set.
  const [formats, setFormats] = useState<{ id: string; label: string; basis?: string }[]>([
    { id: 'md', label: 'Markdown (.md)' }, { id: 'html', label: 'HTML document (.html)' },
    { id: 'slides', label: 'Presentation (.html)' }, { id: 'txt', label: 'Plain text (.txt)' },
    { id: 'json', label: 'JSON (.json)' },
  ]);

  // W576 (FU-316) — the store keeps only its newest rows, so a count over one that has been
  // dropping its oldest reads as complete. The API now says whether it is AT its cap; this page is
  // where a reader meets the number, so it is said here rather than only in the payload.
  const [listBasis, setListBasis] = useState<{ truncated?: boolean; total_basis?: string } | null>(null);
  //  W989 (FU-399 part 21) - AN UNREAD LIST IS NOT AN EMPTY ONE. A refused read left the list at none, so under the
  //  failure the page said "Deliverables (0)" and "None yet — produce one above." It says the list was not read.
  const [listUnread, setListUnread] = useState(false);
  const loadList = () =>
    apiJson('/api/v1/deliverables').then(d => {
      setList(d.deliverables || []);
      setListBasis({ truncated: d.truncated, total_basis: d.total_basis });
      setListUnread(false);
      clearRead('the deliverables');
    }).catch(e => { setListUnread(true); noteRead('the deliverables')(e); });

  useEffect(() => {
    //  W989 - this said "Failed to load types", with no reason, as the action error the next action cleared
    apiJson('/api/v1/deliverables/types').then(d => setTypes(d.types || [])).catch(noteRead('the deliverable types'));
    apiJson('/api/v1/deliverables/output-formats')
      .then(d => { if (Array.isArray(d.live) && d.live.length) setFormats(d.live.map((f: any) => ({ id: f.id, label: f.label, basis: typeof f.basis === 'string' ? f.basis : undefined }))); })
      .catch(noteRead('the output formats'));
    loadList().finally(() => setLoading(false));
  }, []);

  // Ledger cluster 2 — apiJson throws on !ok, so an error body can never become `selected`
  // (it used to crash the detail pane dereferencing versions/ai_provenance on {detail:...}).
  const produce = async () => {
    if (!brief.trim()) return;
    setProducing(true); setError('');
    try {
      setSelected(await apiJson('/api/v1/deliverables/produce', { method: 'POST', body: { type, title, brief } }));
      await loadList();
    } catch (e) { setError(urgentFirst(errorMessage(e), e)); }
    setProducing(false);
  };

  //  W1825 (M45, P5.10 clause 6) - AN ENTITY'S DELIVERABLE SAYS ITS PRICE, OR WHY IT HAS NONE, in the price route's own
  //  words (GET /api/v1/economy/price, recomputed on each read from the declared cost): a null price names what is
  //  missing; a refusal (not for sale) is said as the server says it; nothing here computes or types a figure.
  const [priceSaid, setPriceSaid] = useState('');
  const priceFor = useRef('');
  useEffect(() => {
    const vid = selected?.vsb_id, did = selected?.id;
    const key = vid && did ? `${vid}/${did}` : '';
    priceFor.current = key;
    setPriceSaid('');
    if (!key) return;
    (async () => {
      try {
        const r = await fetch(`/api/v1/economy/price?vsb_id=${encodeURIComponent(String(vid))}&deliverable_id=${encodeURIComponent(String(did))}`);
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const b: any = await bodyOrNull(r);
        if (priceFor.current !== key) return;
        if (!r.ok) { setPriceSaid(bodyDetail(b, `The price could not be read (HTTP ${r.status}).`)); return; }   // W1013's one reading
        if (b?.price_wst == null) {
          const why = Array.isArray(b?.missing) ? b.missing.map((m: { says?: string }) => m?.says).filter(Boolean).join('; ') : '';
          setPriceSaid(`Not priced: ${why || 'the server named no reason'}.`);
          return;
        }
        setPriceSaid(`Price: ${b.price_wst} ${b.currency ?? 'WST (virtual)'}. ${b.basis ?? ''}`.trim());
      } catch {
        if (priceFor.current === key) setPriceSaid('The price could not be read: the backend did not answer.');
      }
    })();
  }, [selected?.id, selected?.vsb_id]);

  const open = async (id: string) => {
    setViewVer(null);   // W-versions — always open on the latest version
    setError('');
    try { setSelected(await apiJson(`/api/v1/deliverables/${id}`)); }
    catch (e) { setError(errorMessage(e)); }
  };

  const regenerate = async () => {
    if (!selected) return;
    setBusy(true); setError('');
    try {
      setSelected(await apiJson(`/api/v1/deliverables/${selected.id}/regenerate`, {
        method: 'POST', body: { brief: regenBrief || undefined } }));
      setRegenBrief('');
      await loadList();
    } catch (e) { setError(urgentFirst(errorMessage(e), e)); }
    setBusy(false);
  };

  // §3A (W308) — DEVELOP: refine the deliverable's OWN content in-house, and the refined text
  // persists as the next version (verbatim, QMS-gated) instead of evaporating in the UI.
  const [refineInstr, setRefineInstr] = useState('');
  const [refining, setRefining] = useState(false);
  const refineToNextVersion = async () => {
    if (!selected || !refineInstr.trim() || refining) return;
    setRefining(true); setError('');
    //  W989 (FU-399 part 21) - a refusal said only "refine HTTP 503" or "version HTTP 409". Both calls go through
    //  apiJson: the page says which step stopped and the server's reason; its own messages stand as written.
    let step: 'refine' | 'version' = 'refine';
    try {
      const rj = await apiJson('/api/v1/refine', {
        method: 'POST',
        // W671 (Owner ruling 2026-10-11) - a religion-domain deliverable is named as one, so the route's scholar rule applies
        body: { previous: selected.content, instruction: refineInstr, context: selected.title,
                source_endpoint: String((selected as any).domain || '').toLowerCase() === 'religion' ? '/api/v1/religion/deliverable' : '' },
      });
      // a withheld rewrite is NOT a new version: the route returned the draft unchanged, so nothing is saved
      if (rj?.refine_withheld) throw new Error(`${rj?.refused === true ? 'Not rewritten' : 'Scholar review — the rewrite is withheld'} and no new version was saved: ${String(rj?.review_note || 'it awaits a named scholar\'s review')}`);
      const refined = String(rj?.refined ?? '');
      if (!refined.trim()) throw new Error('refine returned empty content');
      //  W1708 (FU-2006) - a refine's rewrite is saved WITH WHAT IT WAS: its tier of review and the checks it went
      //  through, as the refine said them, kept with the version. An answer that says neither is not saved, so no
      //  version is kept as an unchecked document (a care plan asked for in a refine is refused before it is composed)
      const review = rj?.ai_provenance?.review;
      const checks = Array.isArray(rj?.checks) ? rj.checks : [];
      if (!review?.label || !checks.length) throw new Error('The refine did not say its tier of review and the checks it went through, so its text was not saved as a new version.');
      step = 'version';
      setSelected(await apiJson(`/api/v1/deliverables/${selected.id}/regenerate`, {
        method: 'POST',
        // W449 — the next version is the refiner's text verbatim: the gate is told who refined it
        body: { content: refined, source_served_by: rj?.ai_provenance?.served_by ?? null,
                refine: { refine_id: rj?.refine_id ?? null, review, checks } },
      }));
      setRefineInstr('');
      await loadList();
    } catch (e) {
      setError(e instanceof ApiError || e instanceof TypeError
        ? urgentFirst(`${step === 'refine' ? 'The refine was not done' : 'The refined text was not saved as a new version'}: ${errorMessage(e)}`, e)
        : (e instanceof Error ? e.message : String(e)));
    }
    setRefining(false);
  };

  return (
    <div className="space-y-8 pb-24">
      <ReadFailures failures={readFailures} />
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">IDBO · Living Deliverables</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">Living Deliverables</h1>
        {/* W830 (FU-855, ledger v16 R2.15) - every type is ONE text document under its type's section headings
            (GET /api/v1/deliverables/types). The heading listed websites and apps as if they were built, and said
            each deliverable was kept living; it now says what is produced and what re-running it does. */}
        <p className="text-ink-muted font-bold mt-2 max-w-2xl leading-relaxed" data-testid="deliverables-what-is-produced">
          One text document per deliverable, under its type's section headings: a report, a presentation, website copy,
          an app specification, a service description or a brief. An app or a website here is a document that describes
          it; nothing is built, hosted or deployed. A deliverable can be re-run from its stored brief or refined; every
          run is kept as a version that records what wrote it, and the current version can be exported in the formats
          offered.
        </p>
      </header>

      {error && <p className="text-danger text-xs font-bold" data-testid="deliverables-error">{error}</p>}

      {/* Produce */}
      <Card className="p-6 border-accent/30">
        <h3 className="text-xs font-semibold text-accent mb-3 flex items-center gap-2"><Sparkles size={14} /> Produce a deliverable</h3>
        <div className="flex flex-wrap gap-2 mb-3">
          {types.map(t => (
            <button key={t.id} onClick={() => setType(t.id)}
              title={`one document with the sections: ${(t.sections || []).join(' · ')}`}
              className={`text-xs font-black uppercase px-3 py-1.5 rounded-lg ${type === t.id ? 'bg-accent text-accent-ink' : 'bg-surface text-ink-muted'}`}>
              {t.id}
            </button>
          ))}
        </div>
        <input value={title} onChange={e => setTitle(e.target.value)}
          className="w-full text-xs font-bold bg-overlay border border-subtle rounded-xl p-2.5 text-ink mb-2"
          placeholder="Title (optional)…" />
        <textarea value={brief} onChange={e => setBrief(e.target.value)} rows={2}
          className="w-full text-xs bg-overlay border border-subtle rounded-xl p-3 text-ink-secondary mb-3"
          placeholder="Brief — what should this deliverable cover?" />
        <div className="mb-3 empty:hidden"><SendOutside doors={['/api/v1/deliverables/produce']} /></div>
        <Button onClick={produce} disabled={producing || !brief.trim()} className="flex items-center gap-2 bg-accent text-accent-ink text-xs">
          {producing ? <Loader2 size={13} className="animate-spin" /> : <FileText size={13} />} Produce {type}
        </Button>
      </Card>

      <div className="grid grid-cols-1 @[900px]:grid-cols-[280px_1fr] gap-6">
        {/* List */}
        <div>
          <h3 className="text-xs font-semibold text-ink-muted mb-3 flex items-center gap-2"><Layers size={14} /> Deliverables ({listUnread && list.length === 0 ? 'not read' : list.length})
            {listBasis?.truncated && (
              <span data-testid="deliverables-truncated" title={listBasis.total_basis}
                    className="normal-case tracking-normal text-xs font-bold px-1.5 py-0.5 rounded bg-warn/20 text-warn">
                older ones dropped
              </span>
            )}
          </h3>
          <div className="space-y-2">
            {loading && <p className="text-xs text-ink-muted">Loading…</p>}
            {!loading && list.length === 0 && (listUnread
              ? <p className="text-xs text-warn font-bold" data-testid="deliverables-unread">The deliverables could not be read, so this is not a list of none.</p>
              : <p className="text-xs text-ink-muted">None yet — produce one above.</p>)}
            {list.map(d => (
              <button key={d.id} onClick={() => open(d.id)}
                className={`w-full text-left p-3 rounded-xl border ${selected?.id === d.id ? 'border-accent/50 bg-accent/5' : 'border-subtle bg-overlay'}`}>
                <p className="text-xs font-black text-ink truncate">{d.title}</p>
                <p className="text-xs font-bold uppercase text-ink-muted mt-0.5 flex items-center gap-1.5">
                  {d.type} · v{d.versions} ·
                  {/* W490 (sweep S6.14, C7) — the raw token read as a product name. (refutation) The
                      first cut took .label and .title and DROPPED .cls, which is the exact shape W453's
                      class-kill guard forbids: without the class the floor chip inherits the row's grey
                      and the amber warning disappears, while the detail pane shows the same fact in
                      amber. One call, all three fields. */}
                  {(() => { const b = provenanceBadge(d.served_by, d.is_external);
                    return <span className={`px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                  {(() => { const q933 = { qms_gate_passed: d.qms_gate_passed, stub_found: d.stub_found,
                              stub_marker_found: d.stub_marker_found, substantive_length: d.substantive_length };
                    const c = qmsChip(q933); const f933 = c && c.verdict === 'not assessable' ? qmsStubFlag(q933) : '';
                    return c && (<>
                    <span className={c.verdict === 'pass' ? 'text-ink-secondary' : c.verdict === 'fail' ? 'text-danger' : 'text-ink-muted'} title={`Living-QMS structure gate: ${c.verdict} — ${c.title}`}>● QMS structure</span>
                    {f933 && <span className="text-warn" data-testid="deliv-row-stub-flag">{f933}</span>}
                  </>); })()}
                  {d.compliance_overall === 'fail' && <span className="px-1.5 py-0.5 rounded bg-danger/15 text-danger" title="§11 compliance FAIL — routed to Change Control; every export carries the verdict on page one">compliance FAIL</span>}
                </p>
              </button>
            ))}
          </div>
        </div>

        {/* Detail */}
        <div>
          {!selected && <p className="text-xs text-ink-muted">Select or produce a deliverable to view it.</p>}
          {selected && (
            <Card className="p-6">
              <div className="flex items-center justify-between mb-2">
                <div>
                  <p className="text-xs font-semibold text-accent-2">{selected.type} · v{selected.versions.length}</p>
                  <h3 className="text-lg font-black text-ink">{selected.title}</h3>
                </div>
                {(() => { const b = provenanceBadge(selected.ai_provenance.served_by, selected.ai_provenance.is_external); return <span className={`text-xs font-black uppercase px-2 py-1 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
              </div>
              {priceSaid && <p data-testid="deliverable-price" className="text-xs text-ink-muted font-bold mb-2 leading-relaxed">{priceSaid}</p>}
              {/* Continual operational delivery within the living QMS — §10 bar + §8 organism */}
              {selected.quality_assurance?.quality && (
                <div className="flex flex-wrap items-center gap-1.5 mb-3">
                  {(() => { const c = qmsChip(selected.quality_assurance.quality, 'Living-QMS gate:'); return c && (
                    <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`}
                      title={`${c.title}
§10 Solution-Quality Bar — ${selected.quality_assurance.quality.bar_measured?.summary ?? 'per-criterion breakdown unavailable'}
MEASURED by this gate, of the bar's sixteen: ${(selected.quality_assurance.quality.bar_measured?.measured_criteria || []).join(' · ') || 'none'}
STRUCTURE EVIDENCE (not a bar criterion): ${selected.quality_assurance.quality.bar_measured?.gate_measurements_summary ?? 'not recorded on this delivery'}
ATTESTED by a caller (a claim about a run, not a measurement): ${(selected.quality_assurance.quality.bar_measured?.attested_criteria || []).join(' · ') || 'none'}
The full 16: ${(selected.quality_assurance.quality.bar || []).join(' · ')}${selected.quality_assurance.quality.quality_record_hash ? `
Document-controlled under the QMS (DCMS) · record ${selected.quality_assurance.quality.quality_record_hash.slice(0, 16)}…` : ''}`}>
                      {c.label}
                    </span>
                  ); })()}
                  {/* §10 (W419) — the bar's real shape ON the surface, not only in the sealed record. */}
                  {/* W1257 - the quality bar in plain words; its "§10 bar:" chip is a technical label */}
                  {(() => { const plain = qualityBarPlain(selected.quality_assurance.quality.bar_measured); return plain && (
                    <p data-testid="deliverable-quality-plain" className="w-full text-xs text-ink-secondary leading-relaxed">{plain}</p>
                  ); })()}
                  {selected.quality_assurance.quality?.bar_measured && (
                    <Technical>
                    <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-slate-700/40 text-ink-secondary"
                      title="§10 — measured: this gate computed it. attested: a caller asserted it and nothing verified the claim. not measured: nothing established it.">
                      §10 bar: {selected.quality_assurance.quality.bar_measured.summary ?? `${selected.quality_assurance.quality.bar_measured.measured} of 16 measured`}
                    </span>
                    </Technical>
                  )}
                  {/* §13 (W425) — did the last regeneration actually IMPROVE this? Measured, and
                      said out loud. A regression used to replace the content with nothing reported. */}
                  {selected.improvement && selected.improvement.verdict !== 'not_compared' && (
                    <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${selected.improvement.verdict === 'improved' ? 'bg-ok/15 text-ok' : selected.improvement.verdict === 'regressed' ? 'bg-danger/15 text-danger' : 'bg-surface-raised text-ink-muted'}`}
                      title={`§13 — measured against the draft this version replaced.\ncoverage ${selected.improvement.coverage_before} -> ${selected.improvement.coverage_after}${(selected.improvement.improvement_focus || []).length ? `\nthe pass was aimed at: ${(selected.improvement.improvement_focus || []).join(' · ')}` : ''}${(selected.improvement.sections_uncovered_after || []).length ? `\nstill uncovered: ${(selected.improvement.sections_uncovered_after || []).join(' · ')}` : ''}${selected.improvement.note ? `\n${selected.improvement.note}` : ''}`}>
                      v{selected.versions?.length ?? 1} {selected.improvement.verdict}
                      {typeof selected.improvement.coverage_delta === 'number' && selected.improvement.coverage_delta !== 0
                        ? ` ${selected.improvement.coverage_delta > 0 ? '+' : ''}${Math.round(selected.improvement.coverage_delta * 100)}%`
                        : ''}
                    </span>
                  )}
                  {selected.improvement?.verdict === 'regressed' && (
                    <span className="text-xs font-bold text-danger">
                      This version scored lower than the one it replaced — the previous version is kept in history.
                    </span>
                  )}
                  {selected.quality_assurance.biomimetic?.immune && (
                    <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300"
                      title={`biomimetic organism — only the Immune layer contributes a measured value here; the delivery record names all seven but six contribute nothing (§8/§17.2, open) · ${selected.quality_assurance.biomimetic.self || ''}`}>
                      organism: immune {immuneReading(selected.quality_assurance.biomimetic.immune)} · {selected.quality_assurance.biomimetic.circadian}
                    </span>
                  )}
                  {selected.quality_assurance.quality?.compliance && (
                    (() => { const _c = complianceChip(selected.quality_assurance.quality.compliance); return (
                      <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                        {_c.label}
                      </span>); })()
                  )}
                  {selected.homeostasis?.posture && (
                    <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300"
                      /* W574 (M1 R2.5) — this said "producing it expended metabolic ATP (ATP N%)".
                         The same payload says atp_measured false, atp_can_fall false and, in its own
                         basis, "It is a simulation, not a reading of this platform's energy" — a
                         model whose production term always exceeds its consumption term, so the
                         figure only rises. Nothing was expended and the number is not a cost. The
                         posture is real and is still shown; the ATP figure is labelled as what it
                         is, and the payload's own basis is carried here rather than summarised. */
                      title={`§8→§13 — produced under the organism's homeostatic posture (${selected.homeostasis.organism?.circadian}). `
                        + `Work budget left ${selected.homeostasis.organism?.energy_ratio != null ? Math.round((selected.homeostasis.organism?.energy_ratio ?? 0) * 100) + '%' : 'not recorded (this deliverable ran before W902)'} — `
                        + `${selected.homeostasis.organism?.energy_basis ?? 'no basis recorded for this figure'}`
                        + (selected.homeostasis.organism?.energy_scope_said ? ` — ${selected.homeostasis.organism.energy_scope_said}` : '')}>
                      §8 homeostasis: {selected.homeostasis.posture}
                      {/* W756 (FU-1114) — while the work budget holds, the reason the posture is what it is */}
                      {(selected.homeostasis as any).work_budget?.holds && <span data-testid="deliverable-work-budget-reason"> · held at 1 by the work budget: {(selected.homeostasis as any).work_budget.basis}</span>}
                    </span>
                  )}
                </div>
              )}
              {/* §13 (W-versions) — read any prior version, not just the count. Newest first;
                  the latest is the live selected.content. */}
              {selected.versions.length > 1 && (
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {selected.versions.map((_, i) => {
                    const idx = selected.versions.length - 1 - i;   // render newest→oldest
                    const isLatest = idx === selected.versions.length - 1;
                    const active = (viewVer ?? (selected.versions.length - 1)) === idx;
                    return (
                      <button key={idx} type="button" onClick={() => setViewVer(isLatest ? null : idx)}
                        className={`text-xs font-black uppercase px-2 py-1 rounded ${active ? 'bg-accent text-accent-ink' : 'bg-surface text-ink-muted hover:text-accent'}`}>
                        v{idx + 1}{isLatest ? ' (latest)' : ''}
                      </button>
                    );
                  })}
                </div>
              )}
              {/* W1255 - the deliverable, or the version chosen, rendered by the shared renderer: set in a <pre> as it
                  came, its sections reached the reader as raw markdown */}
              <div data-testid="deliverable-content" className="text-xs text-ink-secondary leading-relaxed bg-overlay border border-subtle rounded-xl p-4 max-h-[420px] overflow-y-auto space-y-1">
                <RichText text={
                  (viewVer !== null && selected.versions[viewVer]?.content !== undefined
                    ? selected.versions[viewVer].content
                    : selected.content) ?? ''
                } />
              </div>
              {/* W1708 (FU-2006) - a version saved from a refine says what it was: the refine's tier of review and each
                  check it went through, in the refine's own words, as they were kept with it */}
              {(() => { const rf = (viewVer !== null ? selected.versions[viewVer]?.ai_provenance : selected.ai_provenance)?.refine;
                return rf && (
                <div data-testid="deliverable-refine-said" className="mt-2 text-xs text-ink-muted leading-relaxed space-y-0.5">
                  <p>{`This version is a refine's rewrite, kept as the refine returned it. Its tier of review: ${rf.review?.label ?? 'not said'}${rf.review?.basis ? ` (${rf.review.basis})` : ''}.`}</p>
                  {(rf.checks || []).map((c, i) => <p key={i} data-testid="deliverable-refine-check">{c.said}</p>)}
                </div>); })()}
              <div className="mt-3 flex items-end gap-2">
                <input value={regenBrief} onChange={e => setRegenBrief(e.target.value)}
                  className="flex-1 text-xs bg-overlay border border-subtle rounded-xl p-2.5 text-ink-secondary"
                  placeholder="Reconfigure the brief, then regenerate (blank = re-run as-is)…" />
                <Button onClick={regenerate} disabled={busy} className="flex items-center gap-1.5 bg-surface text-accent text-xs">
                  {busy ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />} Regenerate
                </Button>
                <select value={dlFormat} onChange={e => setDlFormat(e.target.value)} aria-label="Export format"
                  className="text-xs bg-overlay border border-subtle rounded-xl p-2 text-ink-secondary">
                  {formats.map(f => <option key={f.id} value={f.id}>{f.label}</option>)}
                </select>
                {/* W338 — bearer-carrying download (a raw anchor 401s under auth) */}
                <button type="button" onClick={async () => {
                    setError('');
                    try { await downloadExport(`/api/v1/deliverables/${selected.id}/export?format=${dlFormat}`, `${selected.title || 'deliverable'}.${dlFormat}`); }
                    //  W989 (FU-399 part 21) - a failed export is said on the page, with the server's reason, not in an alert
                    catch (e: any) { setError(errorMessage(e)); }
                  }}
                  title={selected.quality_assurance?.quality?.compliance?.overall === 'fail' ? 'This export carries the COMPLIANCE FAIL verdict on page one — the artifact is not cleared for use' : undefined}
                  className={`flex items-center gap-1.5 text-xs font-bold px-3 py-2 rounded-xl hover:opacity-90 ${selected.quality_assurance?.quality?.compliance?.overall === 'fail' ? 'bg-danger/20 text-danger border border-danger/40' : 'bg-accent text-accent-ink'}`}>
                  <Download size={12} /> {selected.quality_assurance?.quality?.compliance?.overall === 'fail' ? 'Download (carries FAIL verdict)' : 'Download'}
                </button>
              </div>
              {/* P3.30 r6 (ledger v16 R2.15) - what the chosen format IS, in the server's words, as text */}
              {formats.find(f => f.id === dlFormat)?.basis && (
                <p className="text-xs text-warn mt-1 leading-relaxed" data-testid="export-format-basis">{formats.find(f => f.id === dlFormat)?.basis}</p>
              )}
              {/* §3A (W308) — DEVELOP: the refined result persists as the next version */}
              <div className="mt-2 flex items-end gap-2">
                <input value={refineInstr} onChange={e => setRefineInstr(e.target.value)}
                  className="flex-1 text-xs bg-overlay border border-subtle rounded-xl p-2.5 text-ink-secondary"
                  placeholder="Refine this deliverable (in-house) — the result is saved as the next version…" />
                <Button onClick={refineToNextVersion} disabled={refining || !refineInstr.trim()}
                  className="flex items-center gap-1.5 bg-surface text-accent-2 text-xs">
                  {refining ? <Loader2 size={12} className="animate-spin" /> : <Sparkles size={12} />} Refine → new version
                </Button>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
};
