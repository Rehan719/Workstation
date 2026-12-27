import { SendOutside } from '../../components/SendOutside';   // FU-9752 - the person's own tick, for this one request
import React, { useState, useRef, useCallback } from 'react';
import { WORKSPACE_DOMAINS } from '../../lib/taxonomy';
import { provenanceLine } from '../../lib/api';
import { aguiPost } from '../../lib/agui';   // W3314 - the one AG-UI client (W1009's refusal sentence with it)
import { RunKept } from '../../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import { useSearchParams } from 'react-router-dom';
import { Card, Badge } from '@workstation/ui';
import { Database, Plus, Settings, Play, Square, Download, Loader2, CheckCircle2, X, FileText } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

//  W3314 - a frame of the factory's own answer, as its route writes it (each in a CUSTOM ws.frame event)
type FactoryEvent = { token?: string; done?: boolean; run_id?: string; served_by?: string | null; is_external?: boolean; error?: string };

const PRODUCT_TYPES = [
  { id: 'business_model',   label: 'Business Model',    icon: Database  },
  { id: 'technical_spec',   label: 'Technical Spec',    icon: Settings  },
  { id: 'marketing_plan',   label: 'Marketing Plan',    icon: FileText  },
  { id: 'pitch_deck',       label: 'Presentation',      icon: FileText  },
  { id: 'research_report',  label: 'Research Report',   icon: FileText  },
  { id: 'operational_plan', label: 'Operational Plan',  icon: Settings  },
] as const;

const DOMAINS: readonly string[] = WORKSPACE_DOMAINS;   // §17.1 (W321) — one shared workspace list

interface ProductionLine {
  id: string;
  name: string;
  product_type: string;
  domain: string;
  description: string;
  status: 'idle' | 'running' | 'done' | 'error';
  // W506 (FU-164, sweep S8.11) - the done event carries served_by and is_external
  // (products.py:133 and :209) and this type had nowhere to put them, so the page showed no
  // provenance chip and its export header carried none. Same shape as FU-170's dropped tied_with.
  served_by?: string | null;
  is_external?: boolean;
  output: string;
  run_id: string;
}

export const Factory: React.FC = () => {
  const [searchParams] = useSearchParams();
  const urlDomain = searchParams.get('domain') ?? 'general';
  const urlType   = searchParams.get('type')   ?? 'business_model';

  const [lines,       setLines]       = useState<ProductionLine[]>([]);
  const [showNew,     setShowNew]     = useState(searchParams.get('new') === '1');
  const [selected,    setSelected]    = useState<string | null>(null);
  // New line form
  const [name,        setName]        = useState('');
  const [productType, setProductType] = useState(
    PRODUCT_TYPES.some(t => t.id === urlType) ? urlType : 'business_model'
  );
  const [domain,      setDomain]      = useState(
    DOMAINS.includes(urlDomain) ? urlDomain : 'general'
  );
  const [description, setDescription] = useState('');

  const stopRefs = useRef<Map<string, AbortController>>(new Map());   // W3314 - each running line's stop

  const updateLine = useCallback((id: string, patch: Partial<ProductionLine>) => {
    setLines(ls => ls.map(l => l.id === id ? { ...l, ...patch } : l));
  }, []);

  const handleCreate = () => {
    if (!name.trim()) return;
    const id = `line-${Date.now()}`;
    setLines(ls => [...ls, {
      id, name, product_type: productType, domain, description,
      status: 'idle', output: '', run_id: '',
    }]);
    setName(''); setDescription(''); setShowNew(false);
    setSelected(id);
  };

  const handleRun = async (id: string) => {
    const line = lines.find(l => l.id === id);
    if (!line || line.status === 'running') return;

    updateLine(id, { status: 'running', output: '' });

    //  W3314 (AP-15) - the one AG-UI client reads the run (it kept its own reader so a run could be stopped; the
    //  client's AbortSignal is that stop now, and a dropped connection resumes from the last event read)
    const ctl = new AbortController();
    stopRefs.current.set(id, ctl);
    let accumulated = '';
    //  W1009 - a refusal says the server's status and reason (refusalOf, lib/agui.ts's sentence) and an unreachable
    //  server is said as one (errorMessage): the client says both, and the line shows them after "[ERROR]"
    const failed = (said: string) => updateLine(id, { status: 'error', output: accumulated ? `${accumulated}\n\n[ERROR] ${said}` : `[ERROR] ${said}` });
    await aguiPost<FactoryEvent>('/api/v1/factory/produce', {
      name: line.name,
      product_type: line.product_type,
      domain: line.domain,
      description: line.description,
    }, ev => {
      if (ev.token) {
        accumulated += ev.token.replace(/\\n/g, '\n');
        updateLine(id, { output: accumulated });
      } else if (ev.done) {
        updateLine(id, { status: 'done', run_id: ev.run_id ?? '',
                        served_by: ev.served_by ?? null,
                        is_external: !!ev.is_external });
      } else if (ev.error) {
        updateLine(id, { status: 'error', output: accumulated + `\n\n[ERROR] ${ev.error}` });
      }
    }, () => {
      //  the run ended (RUN_FINISHED): a line its done frame did not reach is not left running
      stopRefs.current.delete(id);
      setLines(ls => ls.map(l => l.id === id && l.status === 'running' ? { ...l, status: 'done' } : l));
    }, e => { stopRefs.current.delete(id); failed(e); },
    { signal: ctl.signal, onProblem: failed });
  };

  const handleStop = (id: string) => {
    stopRefs.current.get(id)?.abort();
    stopRefs.current.delete(id);
    updateLine(id, { status: 'idle' });
  };

  // W520 (FU-164) - THE LABEL LEAVES WITH THE TEXT. W506 taught this page to CAPTURE served_by and
  // is_external from the done event, and the chip shows them - but the exported .md carried neither, so
  // the artefact left the platform saying nothing about what composed it. A badge is not a label on the
  // text: outside this page nobody can see it. The SHARED helper is used rather than a fourth local
  // wording, because it already answers the two cases a local version would have to rediscover - a
  // producer the run never recorded is reported as unknown rather than given the floor's name, and a
  // run that served nothing is never described as composed by anything.
  const handleExport = (line: ProductionLine) => {
    const content = provenanceLine(line.served_by, line.is_external)
      + `# ${line.name}\n**Type:** ${line.product_type}  |  **Domain:** ${line.domain}\n\n---\n\n${line.output}`;
    const blob = new Blob([content], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${line.name.toLowerCase().replace(/\s+/g, '-')}-${line.run_id || Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const selectedLine = lines.find(l => l.id === selected);

  return (
    <div className="space-y-8 pb-24">
      <header className="flex flex-col @[480px]:flex-row @[480px]:justify-between @[480px]:items-end gap-6">
        <div>
          <h1 className="text-2xl @[480px]:text-3xl @[680px]:text-4xl font-black text-ink uppercase tracking-tighter italic break-words">The Factory</h1>
          <p className="text-accent font-black uppercase text-xs tracking-[0.3em]">AI Production Lines · Real Artefact Generation</p>
        </div>
        <button
          type="button"
          onClick={() => setShowNew(true)}
          className="flex items-center gap-2 px-5 py-2.5 bg-accent text-accent-ink rounded-xl font-semibold text-xs hover:opacity-90 transition-opacity"
        >
          <Plus size={14} /> New Production Line
        </button>
      </header>

      <div className="grid grid-cols-1 @[440px]:grid-cols-12 gap-8">
        {/* Production line list */}
        <main className="@[440px]:col-span-5 space-y-4">
          <Card className="p-6 space-y-4">
            <h3 className="text-base font-black text-ink flex items-center gap-3 uppercase tracking-tight">
              <Database size={18} className="text-accent" /> Production Lines
            </h3>
            {lines.length === 0 && (
              <div className="py-8 text-center">
                <Database size={24} className="text-ink-muted mx-auto mb-3" />
                <p className="text-xs text-ink-muted font-bold">No production lines yet.</p>
                <p className="text-xs text-ink-muted mt-1">Click New Production Line to create your first AI artifact.</p>
              </div>
            )}
            {lines.map(line => (
              <motion.div
                key={line.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                onClick={() => setSelected(line.id)}
                className={`p-4 rounded-2xl border cursor-pointer transition-all ${selected === line.id ? 'border-accent bg-accent/5' : 'border-subtle bg-overlay/50 hover:border-subtle'}`}
              >
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-8 h-8 rounded-xl bg-surface flex items-center justify-center shrink-0">
                      <Settings size={14} className="text-accent" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-black text-ink uppercase truncate">{line.name}</p>
                      <p className="text-xs text-ink-muted uppercase tracking-widest">{line.product_type.replace(/_/g,' ')} · {line.domain}</p>
                    </div>
                  </div>
                  <Badge color={
                    line.status === 'done' ? 'emerald-500'
                    : line.status === 'running' ? 'aura'
                    : line.status === 'error' ? 'vital'
                    : 'slate-500'
                  }>
                    {line.status === 'running' ? 'Producing…' : line.status}
                  </Badge>
                </div>
              </motion.div>
            ))}
          </Card>
        </main>

        {/* Output panel */}
        <div className="@[440px]:col-span-7">
          {selectedLine ? (
            <Card className="p-6 space-y-4 h-full flex flex-col">
              <div className="flex items-center justify-between shrink-0">
                <div>
                  <h4 className="text-sm font-black text-ink uppercase">{selectedLine.name}</h4>
                  <p className="text-xs text-ink-muted capitalize mt-0.5">{selectedLine.product_type.replace(/_/g,' ')} · {selectedLine.domain}</p>
                </div>
                <div className="flex gap-2">
                  {selectedLine.status === 'running' ? (
                    <button type="button" onClick={() => handleStop(selectedLine.id)}
                      className="flex items-center gap-1.5 px-3 py-1.5 bg-vital text-accent-ink rounded-xl text-xs font-black uppercase tracking-widest">
                      <Square size={10} fill="currentColor" /> Stop
                    </button>
                  ) : (
                    <button type="button" onClick={() => handleRun(selectedLine.id)}
                      className="flex items-center gap-1.5 px-3 py-1.5 bg-accent text-accent-ink rounded-xl text-xs font-semibold hover:opacity-90">
                      <Play size={10} /> Produce
                    </button>
                  )}
                  {selectedLine.output && (
                    <button type="button" onClick={() => handleExport(selectedLine)}
                      className="flex items-center gap-1.5 px-3 py-1.5 border border-subtle text-ink-muted rounded-xl text-xs font-semibold hover:text-ink hover:border-accent/50 transition-colors">
                      <Download size={10} /> Export
                    </button>
                  )}
                </div>
              </div>

              <SendOutside doors={['/api/v1/factory/produce']} key={selectedLine.id} />
              <RunKept className="shrink-0" />

              <div className="flex-1 bg-overlay rounded-2xl border border-subtle overflow-y-auto p-5 min-h-[300px]">
                {selectedLine.output ? (
                  <pre className="text-xs text-ink-secondary font-mono leading-relaxed whitespace-pre-wrap">
                    {selectedLine.output}
                    {selectedLine.status === 'running' && <span className="text-accent animate-pulse">▌</span>}
                  </pre>
                ) : (
                  <div className="h-full flex flex-col items-center justify-center text-center gap-3 opacity-40">
                    {selectedLine.status === 'running'
                      ? <><Loader2 size={28} className="text-accent animate-spin" /><p className="text-xs text-accent font-black uppercase tracking-widest">AI is producing your artefact…</p></>
                      : <><FileText size={28} /><p className="text-xs font-black uppercase tracking-widest">Click Produce to generate the artefact</p></>
                    }
                  </div>
                )}
              </div>
            </Card>
          ) : (
            <Card className="p-12 flex flex-col items-center justify-center text-center h-full opacity-40 min-h-[300px]">
              <Database size={36} className="mb-4" />
              <p className="text-sm font-black uppercase tracking-widest">Select a production line</p>
              <p className="text-xs text-ink-muted mt-2">or create a new one to get started</p>
            </Card>
          )}
        </div>
      </div>

      {/* New line modal */}
      <AnimatePresence>
        {showNew && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-6"
          >
            <motion.div
              initial={{ scale: 0.95 }}
              animate={{ scale: 1 }}
              exit={{ scale: 0.95 }}
              className="bg-overlay border border-subtle rounded-[2rem] p-8 w-full max-w-lg space-y-6"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-xl font-black text-ink uppercase tracking-tight">New Production Line</h3>
                <button type="button" aria-label="Close" onClick={() => setShowNew(false)}
                  className="text-ink-muted hover:text-ink"><X size={18} /></button>
              </div>

              <div className="space-y-4">
                <div>
                  <label className="text-xs font-semibold text-ink-muted block mb-1">Line Name</label>
                  <input
                    value={name}
                    onChange={e => setName(e.target.value)}
                    placeholder="e.g. Enterprise Growth Strategy"
                    aria-label="Production line name"
                    className="w-full bg-surface border border-subtle rounded-xl px-4 py-2.5 text-sm text-ink focus:outline-none focus:border-accent"
                  />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="text-xs font-semibold text-ink-muted block mb-1">Product Type</label>
                    <select
                      value={productType}
                      onChange={e => setProductType(e.target.value)}
                      aria-label="Product type"
                      className="w-full bg-surface border border-subtle rounded-xl px-3 py-2 text-xs text-ink focus:outline-none focus:border-accent"
                    >
                      {PRODUCT_TYPES.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-ink-muted block mb-1">Domain</label>
                    <select
                      value={domain}
                      onChange={e => setDomain(e.target.value)}
                      aria-label="Domain"
                      className="w-full bg-surface border border-subtle rounded-xl px-3 py-2 text-xs text-ink focus:outline-none focus:border-accent"
                    >
                      {DOMAINS.map(d => <option key={d} value={d}>{d.charAt(0).toUpperCase()+d.slice(1)}</option>)}
                    </select>
                  </div>
                </div>
                <div>
                  <label className="text-xs font-semibold text-ink-muted block mb-1">Description (optional)</label>
                  <textarea
                    value={description}
                    onChange={e => setDescription(e.target.value)}
                    placeholder="Briefly describe the subject or goals of this production line…"
                    rows={3}
                    aria-label="Production line description"
                    className="w-full bg-surface border border-subtle rounded-xl px-4 py-2.5 text-xs text-ink focus:outline-none focus:border-accent resize-none"
                  />
                </div>
              </div>

              <button
                type="button"
                onClick={handleCreate}
                disabled={!name.trim()}
                className="w-full py-3 bg-accent text-accent-ink rounded-xl font-semibold text-xs hover:opacity-90 transition-opacity disabled:opacity-40"
              >
                Create Production Line
              </button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
