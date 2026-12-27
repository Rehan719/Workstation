import { SendOutside } from '../../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import React, { useState, useCallback, useRef } from 'react';
import { errorMessage } from '../../lib/api';   // W1015 - a caught failure, said as what it was
import { REALMS as CANON_REALMS } from '../../lib/taxonomy';
import ReactFlow, {
  addEdge,
  Background,
  Controls,
  applyEdgeChanges,
  applyNodeChanges,
  Node,
  Edge,
  Connection
} from 'reactflow';
import 'reactflow/dist/style.css';
import axios from 'axios';
import {
  Wand2, Database, Plus, Save, Play, Sparkles,
  Download, X, ChevronRight, Loader2, CheckCircle2
} from 'lucide-react';
import { axiosDetail, provenanceBadge, provenanceLine, provenanceField } from '../../lib/api';   // W1011: axiosDetail
import { AskPerson } from '../../components/AskPerson';   // W968 (P5.14 clause 6)
import { motion, AnimatePresence } from 'framer-motion';
import componentRegistry from '@workstation/shared/data/component_registry.json';

// ── Types ────────────────────────────────────────────────────────────────────

interface BlueprintResponse {
  status: string;
  blueprint_id: string;
  name: string;
  stage: string;
  realm: string;
  domain: string;
  deliverable: string;
  nodes: Array<{ id: string; label: string; position: { x: number; y: number }; source?: string }>;
  nodes_source?: string | null;
  nodes_basis?: string | null;
  generated_at: number;
  // W490 (sweep S12.4, C7) — what composed the deliverable. A success tick over the deterministic
  // floor's own outline told the user the AI CEO had synthesised a blueprint for them.
  ai_provenance?: { served_by?: string | null; is_external?: boolean };
}

// §17.1 (W321) — canonical realms (previously a mixed realm/domain list)
const REALMS = [...CANON_REALMS];
const STAGES = ['concept', 'design', 'build', 'launch', 'commercialise'];

// ── Component ────────────────────────────────────────────────────────────────

export const CreatorStudio: React.FC = () => {
  const [nodes, setNodes] = useState<Node[]>([]);
  const [askingRegenerate, setAskingRegenerate] = useState(false);   // W968 - the question before a built graph is replaced
  const [edges, setEdges] = useState<Edge[]>([]);
  const [isGenerating, setIsGenerating] = useState(false);
  const [intent, setIntent]       = useState('');
  const [realm, setRealm]         = useState('enterprise');
  const [stage, setStage]         = useState('concept');
  const [blueprint, setBlueprint] = useState<BlueprintResponse | null>(null);
  const [showDeliverable, setShowDeliverable] = useState(false);
  const [error, setError]         = useState('');
  const deliverableRef            = useRef<HTMLPreElement>(null);

  const onNodesChange = useCallback(
    (changes: any) => setNodes((nds) => applyNodeChanges(changes, nds)),
    []
  );
  const onEdgesChange = useCallback(
    (changes: any) => setEdges((eds) => applyEdgeChanges(changes, eds)),
    []
  );
  const onConnect = useCallback(
    (connection: Connection) => setEdges((eds) => addEdge(connection, eds)),
    []
  );

  const addNode = (component: any) => {
    const id = `node-${Date.now()}`;
    setNodes((nds) => nds.concat({
      id,
      data: { label: component.name },
      position: { x: 120 + nds.length * 40, y: 150 + nds.length * 40 },
      style: { background: '#0f172a', color: '#64ffda', border: '1px solid #64ffda', borderRadius: 12 },
    }));
  };

  const handleAIGenerate = async () => {
    if (!intent.trim()) return;
    setIsGenerating(true);
    setError('');
    setBlueprint(null);
    try {
      const res = await axios.post<BlueprintResponse>('/api/v290/ceo/generate-blueprint', {
        intent,
        realm,
        stage,
        domain: realm,
      });
      const bp = res.data;
      setBlueprint(bp);
      setShowDeliverable(true);

      // Populate canvas with the pipeline nodes from the AI response
      const newNodes: Node[] = bp.nodes.map((n) => ({
        id: n.id,
        data: { label: n.source === 'template_fallback' ? `${n.label} (template)` : n.label },
        position: n.position,
        //  a template node is drawn dashed and grey: it is a placeholder, not a part of this blueprint
        style: n.source === 'template_fallback'
          ? { background: '#0f172a', color: '#94a3b8', border: '1px dashed #64748b', borderRadius: 12 }
          : { background: '#0f172a', color: '#64ffda', border: '1px solid #64ffda', borderRadius: 12 },
      }));
      // Auto-connect sequential nodes
      const newEdges: Edge[] = newNodes.slice(1).map((n, i) => ({
        id: `e${i}-${i+1}`,
        source: newNodes[i].id,
        target: n.id,
        animated: bp.nodes_source !== 'template_fallback',
        style: { stroke: bp.nodes_source === 'template_fallback' ? '#64748b' : '#64ffda' },
      }));
      setNodes(newNodes);
      setEdges(newEdges);
    } catch (err: any) {
      setError(axiosDetail(err, errorMessage(err)));
    } finally {
      setIsGenerating(false);
    }
  };

  //  W1038 - every way to generate asks first over a graph a person built (W968). The intent bar's button and the
  //  intent's Enter replaced the canvas with no question; only the canvas's own button asked. An empty canvas
  //  loses nothing
  const requestGenerate = () => {
    if (isGenerating || !intent.trim()) return;
    if (nodes.length > 0) { setAskingRegenerate(true); return; }
    void handleAIGenerate();
  };

  const handleExport = () => {
    if (!blueprint) return;
    const content = [
      `# ${blueprint.name}`,
      ``,
      `**Stage:** ${blueprint.stage}  |  **Realm:** ${blueprint.realm}  |  **Domain:** ${blueprint.domain}`,
      `**Generated:** ${new Date(blueprint.generated_at * 1000).toLocaleString()}`,
      ``,
      `---`,
      ``,
      blueprint.deliverable,
    ].join('\n');
    // W490 (sweep S12.4, C7) — the file that leaves says what COMPOSED it, not only when it was made.
    // The deliverable is often the deterministic floor's own outline, and the export asserted a
    // Stage/Realm/Generated header over it with nothing to distinguish that from model analysis.
    const exported = provenanceLine(blueprint.ai_provenance?.served_by,
                                    blueprint.ai_provenance?.is_external,
                                    blueprint.generated_at * 1000) + content;
    const blob = new Blob([exported], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `blueprint-${blueprint.blueprint_id.slice(0,8)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleSaveCanvas = () => {
    // W506 (P2.4/FU-248) - the canvas save carried no provenance. JSON has no comment syntax, so a
    // markdown line would corrupt the download; the provenance goes in as a KEY instead.
    const data = { nodes, edges, blueprint: blueprint?.name, generated_at: Date.now(),
                   ...provenanceField(blueprint?.ai_provenance?.served_by) };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `canvas-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="h-[calc(100vh-10rem)] flex flex-col gap-4">
      {/* Header */}
      <header className="flex justify-between items-center shrink-0">
        <div>
          <h1 className="text-3xl font-black text-ink tracking-tighter uppercase">Creator Studio</h1>
          <p className="text-accent font-black uppercase text-xs tracking-[0.3em] mt-0.5">
            AI Blueprint Generator · Concept → Commercialise
          </p>
        </div>
        <div className="flex gap-3">
          <button
            type="button"
            onClick={handleSaveCanvas}
            className="px-4 py-2 border border-subtle rounded-xl font-black text-xs text-ink-muted hover:text-ink transition-all flex items-center gap-2 uppercase tracking-widest"
          >
            <Save size={14} /> Save Canvas
          </button>
          {blueprint && (
            <button
              type="button"
              onClick={handleExport}
              className="px-4 py-2 bg-accent text-accent-ink rounded-xl font-semibold text-xs flex items-center gap-2 hover:opacity-90 transition-opacity"
            >
              <Download size={14} /> Export Blueprint
            </button>
          )}
        </div>
      </header>

      <div className="flex-1 flex gap-5 min-h-0">
        {/* Left sidebar — component palette */}
        <aside className="w-56 flex flex-col gap-4 overflow-y-auto pr-1 shrink-0">
          {componentRegistry.categories.map(cat => (
            <div key={cat.id} className="space-y-2">
              <h3 className="text-xs font-black uppercase text-ink-muted tracking-[0.2em]">{cat.name}</h3>
              <div className="space-y-1">
                {cat.components.map(comp => (
                  <button
                    key={comp.id}
                    type="button"
                    onClick={() => addNode(comp)}
                    className="w-full p-3 rounded-xl bg-surface/40 border border-white/5 hover:border-accent/30 transition-all flex items-center gap-3 group text-left"
                  >
                    <Database size={12} className="text-ink-muted group-hover:text-accent transition-colors shrink-0" />
                    <span className="text-xs font-bold text-ink-secondary truncate">{comp.name}</span>
                    <Plus size={10} className="ml-auto opacity-0 group-hover:opacity-100 transition-opacity shrink-0" />
                  </button>
                ))}
              </div>
            </div>
          ))}
        </aside>

        {/* Main canvas area */}
        <main className={`flex-1 flex flex-col gap-4 min-w-0 transition-all ${showDeliverable ? 'max-w-[54%]' : 'max-w-full'}`}>
          {/* Intent bar */}
          <div className="shrink-0 p-4 rounded-2xl border border-accent/20 bg-accent/5 flex flex-col gap-3">
            <div className="flex gap-3 items-center">
              <div className="p-2 bg-accent/20 text-accent rounded-xl shrink-0">
                <Sparkles size={16} />
              </div>
              <input
                value={intent}
                onChange={(e) => setIntent(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') requestGenerate(); }}
                placeholder="Describe what you want to build…"
                aria-label="Blueprint intent"
                className="flex-1 bg-transparent border-none outline-none font-bold text-sm placeholder-slate-600 text-ink"
              />
            </div>
            <div className="flex gap-3 items-center">
              <select
                value={realm}
                onChange={e => setRealm(e.target.value)}
                aria-label="Realm"
                className="bg-surface border border-subtle rounded-xl px-3 py-1.5 text-xs font-black uppercase text-ink focus:outline-none focus:border-accent"
              >
                {REALMS.map(r => <option key={r} value={r}>{r.charAt(0).toUpperCase()+r.slice(1)}</option>)}
              </select>
              <select
                value={stage}
                onChange={e => setStage(e.target.value)}
                aria-label="Stage"
                className="bg-surface border border-subtle rounded-xl px-3 py-1.5 text-xs font-black uppercase text-ink focus:outline-none focus:border-accent"
              >
                {STAGES.map(s => <option key={s} value={s}>{s.charAt(0).toUpperCase()+s.slice(1)}</option>)}
              </select>
              <button
                type="button"
                onClick={requestGenerate}
                disabled={isGenerating || !intent.trim()}
                className="ml-auto px-5 py-1.5 bg-accent text-accent-ink font-black rounded-xl flex items-center gap-2 hover:opacity-90 transition-opacity disabled:opacity-40 text-xs uppercase tracking-widest"
              >
                {isGenerating ? <Loader2 size={12} className="animate-spin" /> : <Wand2 size={12} />}
                {isGenerating ? 'Generating…' : 'AI Generate'}
              </button>
            </div>
            <SendOutside doors={['/api/v290/ceo/generate-blueprint']} />
            {error && (
              <p className="text-xs text-danger px-1">{error}</p>
            )}
            {/* W1038 - the question is here, under the button a generation is asked from; it was only beside the
                canvas's own button, and the intent bar's button asked nothing */}
            {askingRegenerate && (
              <AskPerson question="Regenerate the blueprint from the intent text?" kind="confirmation"
                options={[
                  { id: 'regenerate', label: 'Regenerate and replace the canvas', differs: 'the nodes and edges on the canvas are replaced by a new blueprint from the intent text; the graph you built is not executed', undo: 'it cannot be undone: the graph on the canvas is discarded and no copy is kept' },
                  { id: 'keep', label: 'Keep the canvas', differs: 'the graph you built stays as it is', undo: 'there is nothing to undo', recommended: true },
                ]}
                typeBack={{ optionId: 'regenerate', text: 'replace', label: 'Type "replace" to discard the graph you built' }}
                onChoose={id => { setAskingRegenerate(false); if (id === 'regenerate') void handleAIGenerate(); }} />
            )}
            {blueprint && !error && (
              <div className="flex items-center gap-2 text-xs font-black text-accent uppercase tracking-widest">
                <CheckCircle2 size={11} />
                {blueprint.name}
                <button
                  type="button"
                  onClick={() => setShowDeliverable(v => !v)}
                  className="ml-auto flex items-center gap-1 text-ink-muted hover:text-ink transition-colors"
                >
                  {showDeliverable ? 'Hide' : 'Show'} deliverable
                  <ChevronRight size={10} className={`transition-transform ${showDeliverable ? 'rotate-180' : ''}`} />
                </button>
              </div>
            )}
          </div>

          {blueprint && !error && blueprint.nodes_source === 'template_fallback' && (
            <p data-testid="creator-nodes-template" className="text-xs font-bold text-warn px-2">
              {blueprint.nodes_basis}
            </p>
          )}
          {/* ReactFlow canvas */}
          <div className="flex-1 bg-overlay/50 border border-white/5 rounded-[2rem] relative overflow-hidden">
            <ReactFlow
              nodes={nodes}
              edges={edges}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onConnect={onConnect}
              fitView
            >
              <Background color="#1e293b" gap={20} />
              <Controls />
            </ReactFlow>

            {nodes.length === 0 && !isGenerating && (
              <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                <Wand2 size={32} className="text-ink-muted mb-3" />
                <p className="text-xs text-ink-muted font-bold">Type an intent above and click AI Generate</p>
                {/* W493 (FU-152) - the palette adds label-only nodes; none of the nine components is
                    implemented, and no runner executes a canvas. */}
                <p className="text-xs text-ink-muted mt-1" data-testid="palette-caption">
                  or sketch with the left palette — the components are labels for planning only; none is
                  executable and the canvas is never run
                </p>
              </div>
            )}

            {isGenerating && (
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-overlay/80 pointer-events-none">
                <Loader2 size={28} className="text-accent animate-spin mb-3" />
                {/* W490 — the spinner promised model synthesis before anything was known about what
                    would serve it; on the floor nothing synthesises. The badge below says what did. */}
                <p className="text-xs text-accent font-black uppercase tracking-widest">Composing your blueprint…</p>
              </div>
            )}

            <div className="absolute bottom-4 right-4">
              {/* W493 (FU-152, sweep S12.5, C4) - this button claimed to run the pipeline and was wired to
                  handleAIGenerate, which never reads `nodes`/`edges`: it re-requests a blueprint from
                  the intent text and then REPLACES the canvas with the returned template. The graph the
                  user built is discarded, not executed. No backend route takes a canvas graph. */}
              <button
                type="button"
                onClick={requestGenerate}
                disabled={isGenerating || !intent.trim()}
                title="Regenerates a blueprint from the intent text and replaces the canvas. It does not execute the graph — no pipeline runner exists yet."
                data-testid="regenerate-blueprint"
                className="flex items-center gap-2 px-5 py-2.5 bg-vital text-accent-ink font-semibold rounded-xl hover:opacity-90 transition-opacity disabled:opacity-40 text-xs shadow-lg shadow-vital/20"
              >
                <Play size={12} fill="currentColor" />
                Regenerate blueprint
              </button>
            </div>
          </div>
        </main>

        {/* Right panel — deliverable */}
        <AnimatePresence>
          {showDeliverable && blueprint && (
            <motion.div
              initial={{ opacity: 0, width: 0 }}
              animate={{ opacity: 1, width: 380 }}
              exit={{ opacity: 0, width: 0 }}
              className="shrink-0 flex flex-col bg-overlay border border-subtle rounded-[2rem] overflow-hidden"
            >
              <div className="flex items-center justify-between px-5 py-3 border-b border-subtle shrink-0">
                <div>
                  <p className="text-xs font-semibold text-accent">Blueprint Deliverable</p>
                  {/* W490 (sweep S12.4, C7) — what composed this document */}
                  {(() => { const b = provenanceBadge(blueprint.ai_provenance?.served_by, blueprint.ai_provenance?.is_external);
                    return <span data-testid="blueprint-provenance" className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                  <p className="text-xs text-ink-muted mt-0.5 capitalize">{blueprint.stage} · {blueprint.realm}</p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={handleExport}
                    aria-label="Export blueprint as markdown"
                    className="p-1.5 text-ink-muted hover:text-accent transition-colors"
                  >
                    <Download size={13} />
                  </button>
                  <button
                    type="button"
                    aria-label="Close deliverable panel"
                    onClick={() => setShowDeliverable(false)}
                    className="p-1.5 text-ink-muted hover:text-ink transition-colors"
                  >
                    <X size={13} />
                  </button>
                </div>
              </div>
              <div className="flex-1 overflow-y-auto p-5">
                <pre
                  ref={deliverableRef}
                  className="text-xs text-ink-secondary font-mono leading-relaxed whitespace-pre-wrap"
                >
                  {blueprint.deliverable}
                </pre>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
};
