import { SendOutside } from '../components/SendOutside';   // FU-9752 - the person's own tick, for this one request
import React, { useState } from 'react';
import { qmsChip, provenanceMapBadge, provenanceBadge, errorMessage } from '../lib/api';
import {
  Settings2, Fingerprint, Dna, Building2, Users, Award, Globe,
  ShoppingBag, Wrench, Box, Cpu, CheckSquare, Square,
  ChevronDown, ChevronUp, MessageSquare, Loader2, ExternalLink,
  Sparkles, Layers, Package,
} from 'lucide-react';
import { Card } from '@workstation/ui';
import { useStore } from '@workstation/shared';
import { useNavigate } from 'react-router-dom';
import { FabricLink } from '../components/FabricLink';
import { REALM_LABELS, DOMAIN_LABELS } from '../lib/taxonomy';
import axios from 'axios';

// ── BTO component registry ────────────────────────────────────────────────────

const BTO_COMPONENTS = [
  { id: 'entity',   label: 'Entity',                    icon: Fingerprint, desc: 'Sovereign Digital Identity · L1 Core' },
  { id: 'organism', label: 'Organism',                   icon: Dna,         desc: 'Full L1–L12 Multi-Layer Fabric' },
  { id: 'vsb',      label: 'Virtual Sovereign Business', icon: Building2,   desc: 'AI CEO + Autonomous Operations' },
  { id: 'csuite',   label: 'C-Suite',                    icon: Users,       desc: 'CFO · CTO · CMO · COO Agents' },
  { id: 'coe',      label: 'Centers of Excellence',      icon: Award,       desc: 'Security · Ethics · QA · Compliance' },
  { id: 'domains',  label: 'Domains',                    icon: Globe,       desc: Object.values(DOMAIN_LABELS).join(' · ') },   // W637 (FU-606): computed, never typed
  { id: 'realms',   label: 'Realms',                     icon: Layers,      desc: Object.values(REALM_LABELS).join(' · ') },
  { id: 'products', label: 'Products',                   icon: ShoppingBag, desc: 'Full BTO Product Catalog access' },
  { id: 'services', label: 'Services',                   icon: Wrench,      desc: 'Synthesis Studio · Capital · Marketplace' },
] as const;

type ComponentId = typeof BTO_COMPONENTS[number]['id'];

// ── Component ─────────────────────────────────────────────────────────────────

export const BTOCatalog: React.FC = () => {
  const { setCurrentTab } = useStore();
  const navigate = useNavigate();

  const [entityName, setEntityName]             = useState('');
  const [selectedComponents, setSelectedComponents] = useState<ComponentId[]>([]);
  const [building, setBuilding]                 = useState(false);
  const [blueprint, setBlueprint]               = useState<any>(null);
  const [expandedKeys, setExpandedKeys]         = useState<Set<string>>(new Set());
  const [errorMsg, setErrorMsg]                 = useState<string | null>(null);
  // §13 real Build-to-Order: produce genuine deliverables for the blueprint's catalog products
  const [btoBuilding, setBtoBuilding]           = useState(false);
  const [btoResult, setBtoResult]               = useState<any>(null);

  // ── Helpers ───────────────────────────────────────────────────────────────

  const toggleComponent = (id: ComponentId) =>
    setSelectedComponents(prev =>
      prev.includes(id) ? prev.filter(c => c !== id) : [...prev, id]
    );

  const allSelected = selectedComponents.length === BTO_COMPONENTS.length;
  const toggleAll   = () =>
    setSelectedComponents(allSelected ? [] : BTO_COMPONENTS.map(c => c.id) as ComponentId[]);

  const toggleExpand = (key: string) =>
    setExpandedKeys(prev => {
      const next = new Set(prev);
      next.has(key) ? next.delete(key) : next.add(key);
      return next;
    });

  const handleBuild = async () => {
    if (selectedComponents.length === 0) {
      setErrorMsg('Select at least one infrastructure component to build.');
      return;
    }
    setErrorMsg(null);
    setBuilding(true);
    setBlueprint(null);
    setExpandedKeys(new Set());
    try {
      const resp = await axios.post('/api/v1/bto/configure', {
        entity_name: entityName.trim() || 'Sovereign Entity',
        components: selectedComponents,
        product_resources: [],
      });
      setBlueprint(resp.data);
      setExpandedKeys(new Set(Object.keys(resp.data.components || {})));
      //  W1032 - a failure is said by what it was: every failure, a refusal included, was "check the API server
      //  is running"
    } catch (e) {
      setErrorMsg(`Build failed: ${errorMessage(e)}`);
    } finally {
      setBuilding(false);
    }
  };

  const handleBuildToOrder = async () => {
    const catalog = blueprint?.components?.products?.catalog;
    const list = Array.isArray(catalog) ? catalog : (catalog?.products || []);
    // W470 — only a served entry is buildable (the blueprint's catalogue is served-only; older answers are filtered too)
    const slugs = list.filter((p: any) => p.live).map((p: any) => p.slug).filter(Boolean).slice(0, 3);   // bounded: build the first few
    if (slugs.length === 0) return;
    setBtoBuilding(true);
    setBtoResult(null);
    try {
      const resp = await axios.post('/api/v1/bto/build', {
        entity_name: blueprint.entity_name || 'Sovereign Entity',
        product_resources: slugs,
        objective: `Build-to-order delivery for ${blueprint.entity_name || 'Sovereign Entity'}`,
      });
      setBtoResult(resp.data);
      //  W1032 - and the build-to-order's, the same way
    } catch (e) {
      setErrorMsg(`Build-to-Order failed: ${errorMessage(e)}`);
    } finally {
      setBtoBuilding(false);
    }
  };

  const componentSummary = (data: any): string => {
    if (data.status && typeof data.status === 'string') return data.status;
    if (data.type)    return data.type;
    if (data.name)    return data.name;
    if (Array.isArray(data.layers))   return `${data.layers.length} layers`;
    if (Array.isArray(data.members))  return data.members.map((m: any) => m.role).join(', ');
    if (Array.isArray(data.centers))  return data.centers.slice(0, 3).join(', ');
    if (Array.isArray(data.available)) return data.available.slice(0, 3).join(', ') + (data.available.length > 3 ? '…' : '');
    return 'Configured';
  };

  // ── Render ────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-8 pb-10">

      {/* Header */}
      <header>
        <h1 className="text-3xl @[440px]:text-4xl @[900px]:text-5xl font-black mb-1 text-ink tracking-tighter uppercase italic break-words">
          Build-to-<span className="text-accent">Order</span>
        </h1>
        <p className="text-accent font-black uppercase text-xs tracking-[0.3em]">
          Sovereign Entity Configurator · Select components · Compose your blueprint (specification only — nothing is provisioned)
        </p>
        <div className="mt-3"><FabricLink /></div>
        {/* W758 (FU-958) — §6 names this page as a place to reconfigure cascades; it is not one, and says where they are */}
        <p data-testid="cascade-design-where" className="mt-2 text-xs text-ink-muted">
          Cascade design is not on this page. Design and run swarm cascades on <a className="text-accent underline" href="/native-ai">Native AI</a>,
          compose resource cascades on <a className="text-accent underline" href="/resource-fabric">Resource Fabric</a>, and configure stages in <a className="text-accent underline" href="/forge-pipeline">Forge</a>.
        </p>
      </header>

      {/* Blueprint result card */}
      <Card className="p-8 border-subtle bg-overlay/20 flex flex-col min-h-[260px]">
        {!blueprint && !building && (
          <div className="flex-1 flex flex-col items-center justify-center text-center gap-4">
            <div className="w-14 h-14 rounded-full bg-surface border border-subtle flex items-center justify-center text-ink-muted">
              <Box size={28} />
            </div>
            <div>
              <p className="text-base font-black text-ink-muted uppercase tracking-tighter italic">No Blueprint Active</p>
              <p className="text-xs text-ink-muted font-bold max-w-xs mx-auto mt-1">
                Select infrastructure components below, name your entity, then hit Build.
              </p>
            </div>
          </div>
        )}

        {building && (
          <div className="flex-1 flex flex-col items-center justify-center text-center gap-8">
            <div className="relative w-20 h-20">
              <div className="absolute inset-0 rounded-full border-2 border-accent/20 animate-ping" />
              <div className="w-20 h-20 rounded-full border-2 border-accent animate-spin border-t-transparent" />
            </div>
            <div>
              {/* W488 (sweep S5.7, C5) — this spinner claimed the infrastructure was being provisioned
                  and the L1–L12 fabric bootstrapped, over an API that returns provisioned:false with every
                  component marked specified-only. Nothing is provisioned: a blueprint is being composed. */}
              <p className="text-accent font-black uppercase tracking-[0.3em] text-xs">Composing the blueprint</p>
              <p className="text-ink-muted text-xs mt-1 font-bold uppercase tracking-widest italic animate-pulse">
                Specifying the L1–L12 components — nothing is provisioned yet
              </p>
            </div>
          </div>
        )}

        {blueprint && !building && (
          <div className="flex-1 animate-in fade-in slide-in-from-bottom-4 duration-500">
            {/* Blueprint header */}
            <div className="flex items-start gap-4 mb-6">
              <div className="w-10 h-10 rounded-xl bg-ok/10 text-ok flex items-center justify-center shrink-0">
                <Cpu size={18} />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-xs font-black text-ink-muted uppercase tracking-widest">
                  Blueprint specified{blueprint.provisioned === false ? " — not provisioned" : ""}
                </p>
                <h3 className="text-xl font-black text-ink uppercase tracking-tight">{blueprint.entity_name}</h3>
                <p className="text-xs text-accent font-mono mt-0.5">{blueprint.blueprint_id}</p>
              </div>
              <div className="shrink-0 text-right">
                <p className="text-2xl font-black text-ink">{blueprint.component_count}</p>
                <p className="text-xs text-ink-muted uppercase tracking-widest">Components</p>
              </div>
            </div>
            {/* W660 (FU-717) - what was asked for and matched nothing is named, not folded into the count */}
            {((blueprint.unknown_slugs?.length ?? 0) + (blueprint.unknown_components?.length ?? 0)) > 0 && (
              <p data-testid="bto-unknown" className="text-xs text-warn leading-relaxed">
                {typeof blueprint.unknown_basis === 'string' ? blueprint.unknown_basis : 'Some items asked for were not recognised.'}{' '}
                {[...(blueprint.unknown_components ?? []), ...(blueprint.unknown_slugs ?? [])].map(String).join(' · ')}
              </p>
            )}

            {/* Components grid */}
            <div className="grid grid-cols-1 @[440px]:grid-cols-2 gap-3">
              {Object.entries(blueprint.components || {}).map(([key, data]: [string, any]) => {
                const meta      = BTO_COMPONENTS.find(c => c.id === key);
                const Icon      = meta?.icon || Package;
                const isExpanded = expandedKeys.has(key);
                const summary   = componentSummary(data);
                return (
                  <div key={key} className="border border-subtle rounded-2xl overflow-hidden">
                    <div
                      className="flex items-center gap-3 p-4 cursor-pointer hover:bg-surface/40 transition-colors"
                      onClick={() => toggleExpand(key)}
                    >
                      <div className="w-8 h-8 rounded-lg bg-accent/10 flex items-center justify-center shrink-0">
                        <Icon size={14} className="text-accent" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-xs font-black text-accent uppercase tracking-widest">{meta?.label || key}</p>
                        <p className="text-xs text-ink-secondary font-bold truncate">{summary}</p>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        {data.route && (
                          <button
                            type="button"
                            onClick={e => { e.stopPropagation(); navigate(data.route); }}
                            className="flex items-center gap-1 px-2.5 py-1.5 bg-accent text-accent-ink rounded-lg text-xs font-black uppercase tracking-widest"
                          >
                            Launch <ExternalLink size={9} />
                          </button>
                        )}
                        {data.routes && (
                          <button
                            type="button"
                            onClick={e => { e.stopPropagation(); navigate(Object.values(data.routes as Record<string, string>)[0]); }}
                            className="flex items-center gap-1 px-2.5 py-1.5 bg-accent text-accent-ink rounded-lg text-xs font-black uppercase tracking-widest"
                          >
                            Explore <ExternalLink size={9} />
                          </button>
                        )}
                        {isExpanded ? <ChevronUp size={13} className="text-ink-muted" /> : <ChevronDown size={13} className="text-ink-muted" />}
                      </div>
                    </div>
                    {isExpanded && (
                      <div className="border-t border-subtle px-4 py-3 bg-overlay/40">
                        <pre className="text-xs text-ink-muted font-mono leading-relaxed overflow-x-auto whitespace-pre-wrap break-words">
                          {JSON.stringify(data, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* §13 Build-to-Order — turn the catalog products in this blueprint into REAL deliverables */}
            {blueprint.components?.products && (
              <div className="mt-6 border border-accent/30 bg-accent/5 rounded-2xl p-4">
                <div className="flex items-center justify-between gap-3 flex-wrap">
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-accent flex items-center gap-1.5"><Package size={12} /> Build-to-Order · real §13 delivery</p>
                    <p className="text-xs text-ink-muted font-bold mt-0.5">Produce genuine, QMS-gated deliverables for this blueprint's catalog products (first 3) on Workstation's own engines.</p>
                  </div>
                  <button
                    type="button"
                    onClick={handleBuildToOrder}
                    disabled={btoBuilding}
                    className={`flex items-center gap-2 px-4 py-2 rounded-xl font-semibold text-xs transition-all shrink-0 ${
                      btoBuilding ? 'bg-surface-raised text-ink-muted cursor-not-allowed' : 'bg-accent text-accent-ink hover:scale-105 active:scale-95'}`}
                  >
                    {btoBuilding ? <Loader2 size={13} className="animate-spin" /> : <Wrench size={13} />}
                    {btoBuilding ? 'Building…' : 'Build to Order'}
                  </button>
                </div>
                <div className="mt-3 empty:hidden"><SendOutside doors={['/api/v1/bto/build']} /></div>
                {btoResult && (
                  <div className="mt-3 space-y-2">
                    {/* W494 (FU-147) — "Delivered N" counted every product whose produce() call did not
                        raise, including floor-composed scaffolds the quality gate could not assess.
                        The two outcomes are counted separately and the basis is on the line. */}
                    <p className="text-xs font-semibold text-ink-muted"
                       data-testid="bto-delivered-line" title={btoResult.delivered_basis}>
                      Delivered <span className={btoResult.delivered_count ? 'text-ok' : 'text-ink-muted'}>{btoResult.delivered_count}</span>
                      {typeof btoResult.composed_not_assessed_count === 'number' && btoResult.composed_not_assessed_count > 0 && (
                        <span className="text-ink-muted"> · {btoResult.composed_not_assessed_count} composed, not assessed</span>
                      )}
                      {' · '}{btoResult.posture}
                    </p>
                    {btoResult.delivered_basis && (
                      <p className="text-xs text-warn leading-relaxed" data-testid="bto-delivered-basis">
                        {btoResult.delivered_basis}
                      </p>
                    )}
                    {/* P2.2 (W511) — what served the RUN, read from the server's own count map. The §13
                        engine reported it per deliverable and this handler used to drop it, so a build
                        served entirely by the deterministic floor looked identical to one a model served. */}
                    {(() => {
                      const rb = provenanceMapBadge(btoResult.served_by, btoResult.any_external);
                      return (
                        <p className="flex items-center gap-2" data-testid="bto-run-provenance">
                          <span title={rb.title}
                                className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${rb.cls}`}>
                            {rb.label}
                          </span>
                          {btoResult.ai_provenance?.basis && (
                            <span className="text-xs text-ink-muted leading-relaxed">
                              {btoResult.ai_provenance.basis}
                            </span>
                          )}
                        </p>
                      );
                    })()}
                    {(btoResult.built || []).map((b: any, i: number) => (
                      <div key={i} className="flex items-center gap-2 p-2.5 rounded-lg bg-overlay border border-subtle">
                        {/* a composed-but-unassessed product is neither a pass nor a failure: neutral */}
                        <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${
                          b.status === 'BUILT' ? 'bg-ok/15 text-ok'
                          : b.status === 'COMPOSED_NOT_ASSESSED' ? 'bg-surface-raised text-ink-muted'
                          : 'bg-danger/15 text-danger'}`} title={b.status_basis}
                              data-testid={`bto-status-${b.slug ?? i}`}>{String(b.status).replace(/_/g, ' ').toLowerCase()}</span>
                        {/* P2.2 (W511) — per-entry provenance, from the deliverable's own ai_provenance.
                            An entry that raised carries served_by null and the helper says so rather than
                            claiming the floor served it. */}
                        {(() => {
                          const eb = provenanceBadge(b.served_by, b.is_external);
                          return <span title={eb.title}
                                       data-testid={`bto-prov-${b.slug ?? i}`}
                                       className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${eb.cls}`}>
                            {eb.label}
                          </span>;
                        })()}
                        <span className="text-xs font-bold text-ink truncate flex-1">{b.name}</span>
                        {(() => { const c = qmsChip({ qms_gate_passed: b.qms_gate_passed }); return c && (
                          <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                        ); })()}
                        {b.deliverable_id && (
                          <span className="text-xs font-mono text-accent shrink-0" title="Produced via the §13 living-deliverables engine">{b.deliverable_id}</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Reset */}
            <div className="mt-6 flex justify-end">
              <button
                type="button"
                onClick={() => { setBlueprint(null); setSelectedComponents([]); setEntityName(''); setExpandedKeys(new Set()); setErrorMsg(null); setBtoResult(null); }}
                className="text-xs font-semibold text-ink-muted hover:text-ink transition-colors"
              >
                Reset Builder
              </button>
            </div>
          </div>
        )}
      </Card>

      {/* Error banner */}
      {errorMsg && (
        <div role="alert" className="flex items-center gap-3 px-4 py-3 rounded-2xl bg-danger/10 border border-danger/30 text-danger">
          <span className="text-xs font-bold flex-1">{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg(null)} aria-label="Dismiss error" title="Dismiss" className="text-danger hover:text-danger transition-colors shrink-0">✕</button>
        </div>
      )}

      {/* ── Composer ──────────────────────────────────────────────────────── */}
      <div className="bg-surface border border-subtle rounded-3xl overflow-hidden shadow-2xl">

        {/* Entity name */}
        <div className="px-5 py-4">
          <p className="text-xs font-black text-ink-muted uppercase tracking-[0.2em] mb-2">Entity Name</p>
          <input
            value={entityName}
            onChange={e => setEntityName(e.target.value)}
            placeholder="Name your Sovereign Digital Entity..."
            aria-label="Entity Name"
            className="w-full bg-transparent text-sm text-ink placeholder-slate-600 outline-none font-medium leading-relaxed"
          />
        </div>

        <div className="border-t border-subtle" />

        {/* Component grid */}
        <div className="px-5 py-4">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-black text-ink-muted uppercase tracking-[0.2em]">
              Infrastructure Components
              {selectedComponents.length > 0 && (
                <span className="ml-2 text-accent">· {selectedComponents.length} of {BTO_COMPONENTS.length} selected</span>
              )}
            </span>
            <button
              type="button"
              onClick={toggleAll}
              {...({ 'aria-pressed': allSelected ? 'true' : 'false' } as { 'aria-pressed': 'true' | 'false' })}
              className="flex items-center gap-1 text-xs font-semibold text-ink-muted hover:text-ink transition-colors"
            >
              {allSelected ? <CheckSquare size={11} className="text-accent" /> : <Square size={11} />}
              {allSelected ? 'Deselect All' : 'Select All'}
            </button>
          </div>

          <div className="grid grid-cols-3 @[420px]:grid-cols-5 gap-2">
            {BTO_COMPONENTS.map(c => {
              const active = selectedComponents.includes(c.id);
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => toggleComponent(c.id)}
                  title={c.desc}
                  {...({ 'aria-pressed': active ? 'true' : 'false' } as { 'aria-pressed': 'true' | 'false' })}
                  className={`flex flex-col items-center gap-1.5 p-3 rounded-2xl border text-center transition-all ${
                    active
                      ? 'bg-accent text-accent-ink border-accent shadow-lg shadow-aura/10'
                      : 'bg-surface-raised border-subtle text-ink-muted hover:border-strong hover:text-ink-secondary'
                  }`}
                >
                  <c.icon size={15} />
                  <span className="text-xs font-black uppercase tracking-wide leading-tight">{c.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="border-t border-subtle" />

        {/* Toolbar */}
        <div className="px-5 py-3 flex items-center gap-3 flex-wrap">
          <button
            type="button"
            onClick={() => { setCurrentTab('ceo'); navigate('/ceo'); }}
            className="flex items-center gap-1.5 px-3 py-2 rounded-2xl border bg-surface-raised border-subtle text-ink-muted hover:text-ink hover:border-strong text-xs font-black uppercase tracking-wider transition-all"
          >
            <MessageSquare size={12} /> Consult AI CEO
          </button>
          <button
            type="button"
            onClick={() => navigate('/marketplace?tab=products')}
            className="flex items-center gap-1.5 px-3 py-2 rounded-2xl border bg-surface-raised border-subtle text-ink-muted hover:text-ink hover:border-strong text-xs font-black uppercase tracking-wider transition-all"
          >
            <ShoppingBag size={12} /> Browse Products
          </button>

          <div className="flex-1" />

          <button
            type="button"
            onClick={handleBuild}
            disabled={building || selectedComponents.length === 0}
            className={`flex items-center gap-2 px-5 py-2.5 rounded-2xl font-semibold text-xs transition-all duration-150 ${
              !building && selectedComponents.length > 0
                ? 'bg-white text-accent-ink shadow-lg shadow-white/10 hover:scale-105 active:scale-95'
                : 'bg-surface-raised text-ink-muted cursor-not-allowed'
            }`}
          >
            {building ? <Loader2 size={14} className="animate-spin" /> : <Settings2 size={14} />}
            {building
              ? 'Composing the blueprint...'
              : `Build Entity${selectedComponents.length > 0 ? ` (${selectedComponents.length})` : ''}`
            }
          </button>
        </div>
      </div>

      {/* Info strip */}
      <div className="flex flex-wrap gap-4 text-xs font-black text-ink-muted uppercase tracking-widest">
        <span className="flex items-center gap-1.5"><Sparkles size={10} className="text-accent" /> AI-Mediated Specification</span>
        <span className="flex items-center gap-1.5"><Cpu size={10} className="text-accent" /> L1–L12 Sovereign Fabric</span>
        <span className="flex items-center gap-1.5"><Settings2 size={10} className="text-accent" /> {BTO_COMPONENTS.length} Infrastructure Modules</span>
      </div>
    </div>
  );
};
