import { SendOutside } from '../../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import { errorMessage } from '../../lib/api';   // W1015 - a caught failure, said as what it was
import { aguiPost } from '../../lib/agui';   // W3315 (AP-16) - the one AG-UI client
import { RunKept } from '../../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import { bodyDetail } from '../../lib/api';   // W1021 - a note's reason, read as every reason is
import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Card, Button } from '@workstation/ui';
import { FabricLink } from '../../components/FabricLink';
import { downloadExport } from '../../lib/download';
import { axiosDetail, provenanceBadge, provenanceMapBadge } from '../../lib/api';   // W1011: axiosDetail
import { FallbackFold, NoModelDetails, NoModelNotice, everyCallFloorServed } from '../../components/NoModelNotice';   // W1975
import {
  Sparkles, FileText, Presentation, Globe, Layers, Download, Play, Loader2,
  CheckCircle2, Upload, BarChart3, BookOpen, Archive, Video, Headphones,
  Smartphone, Bot, Package, Wrench, Briefcase, CheckSquare, Square,
  ClipboardCheck, X, Link, History, Trash2, ChevronDown, ChevronUp,
  ExternalLink, Clock,
} from 'lucide-react';
import axios from 'axios';
import { AskPerson } from '../../components/AskPerson';   // G58 (FU-2703) - a file's delete asked by its words
import { FILE_WORDS } from '../../lib/deleteWords';
import { PresentationPlayer } from './PresentationPlayer';
import { BusinessModelDashboard } from './BusinessModelDashboard';
import { RichText } from '../../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes
import { previewDocument } from '../../lib/inertPage';   // G62 (FU-2186) - the website preview drawn inert

// ── Output type registry ──────────────────────────────────────────────────────

const OUTPUT_TYPES = [
  { id: 'report',         label: 'Report',         icon: FileText,      group: 'Document' },
  { id: 'review',         label: 'Review',          icon: ClipboardCheck,group: 'Document' },
  { id: 'analysis',       label: 'Analysis',        icon: BarChart3,     group: 'Document' },
  { id: 'dissertation',   label: 'Dissertation',    icon: BookOpen,      group: 'Document' },
  { id: 'dossier',        label: 'Dossier',         icon: Archive,       group: 'Document' },
  { id: 'presentation',   label: 'Presentation',    icon: Presentation,  group: 'Media' },
  { id: 'website',        label: 'Website',         icon: Globe,         group: 'Media' },
  // honest label: the synthesis "video" output is a script & storyboard (slide deck + narration);
  // a real self-playing render exists via deliverables /export?format=video-html — mp4 stays not-yet.
  { id: 'video',          label: 'Video (script & storyboard)', icon: Video, group: 'Media' },
  { id: 'audiobook',      label: 'Audiobook',       icon: Headphones,    group: 'Media' },
  { id: 'app',            label: 'App',             icon: Smartphone,    group: 'Build' },
  { id: 'agent',          label: 'AI Agent',        icon: Bot,           group: 'Build' },
  { id: 'product',        label: 'Product',         icon: Package,       group: 'Build' },
  { id: 'service',        label: 'Service',         icon: Wrench,        group: 'Build' },
  { id: 'business_model', label: 'Business Model',  icon: Briefcase,     group: 'Strategy' },
  { id: 'simulation',     label: 'Simulation',      icon: Layers,        group: 'Strategy' },
] as const;

type OutputTypeId = typeof OUTPUT_TYPES[number]['id'];

// W1019, W1021 — the types composed whole: asked of /generate, which parses the model's reply into the structure
// drawn below and says when none came back. The stream handed each of them over as text: it asked for a
// simulation, an audiobook and the four specifications as markdown, and gave a deck's or a canvas's reply
// unparsed, so every display below that parses its output drew nothing. The stream route refuses each one now;
// it streams the five documents and the website, which are the text they stream.
const COMPOSED_WHOLE: readonly OutputTypeId[] = [
  'presentation', 'video', 'audiobook', 'app', 'agent', 'product', 'service', 'business_model', 'simulation'];
//  W2701 - the five documents: their text is drawn by the shared renderer, as it streams and when done. A website's
//  markup and a structured output's JSON are shown as they came.
const DOCUMENT_TYPES: readonly OutputTypeId[] = ['report', 'review', 'analysis', 'dissertation', 'dossier'];

// W1021 — the route's answer for a structured output the model did not return: { generated: false, detail } for an
// object, or a list whose every entry is one (a deck's or an audiobook's note). Each display below drew the
// structure's fields and nothing else, so that answer drew an empty panel. Undefined when an output was composed.
function notGenerated(content: string): string | undefined {
  let c: any;
  //  not JSON: not one of /generate's answers, so not one that says none came back
  try { c = JSON.parse(content); } catch { return undefined; }
  const notes: any[] = Array.isArray(c) ? c : [c];
  if (!notes.length || !notes.every(n => n?.generated === false)) return undefined;
  const n = notes[0];
  //  the route's own sentence, read as every reason is; a deck's note says it in its content
  return bodyDetail(n, typeof n?.content === 'string' && n.content
    ? n.content : 'The model returned none of this output, and the answer does not say why.');
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface IngestedFile {
  file_id: string;
  filename: string;
  content_type: string;
  size: number;
  timestamp: string;
  extracted_text: string;
  // W495 (FU-124) - three states now: EXTRACTED (the text below is what this platform read),
  // NOT_EXTRACTED (no reader is wired for this type) or NOT_TRANSCRIBED (there is no transcription
  // engine at all). Before this round every upload said INGESTED and carried invented text.
  status: string;
  extraction_basis?: string;
  reader_fell_back?: string | null;      // G163 review - why the promoted reader did not read it
  in_knowledge_base?: boolean;
}

interface SynthesisResult {
  output_id: string;
  output_url: string;
  content: string;
  metadata: Record<string, any>;
  timestamp: string;
  outputType: OutputTypeId;
  // W490 (sweep S4.12, C7) — the /stream done frame has carried served_by / is_external /
  // profile_applied since W451 and this page parsed them into `ev` and threw them away, so an
  // emerald 'Synthesis Complete' tick looked identical whether a model or the floor produced it.
  served_by?: string | null;
  is_external?: boolean;
  profile_applied?: boolean;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatBytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1048576) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1048576).toFixed(1)} MB`;
}

function formatTs(ts: string) {
  try { return new Date(ts).toLocaleString(); } catch { return ts; }
}

// ── Component ─────────────────────────────────────────────────────────────────

//  W1256 - a short pasted text is a source: the studio reads the first 1,000 characters of any file it is given
const PASTE_LIMIT = 1000;

export const SynthesisStudio: React.FC = () => {
  // Knowledge base
  const [ingestedFiles, setIngestedFiles] = useState<IngestedFile[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [ingesting, setIngesting] = useState(false);
  const [ingestUrl, setIngestUrl] = useState('');
  const [showUrlBar, setShowUrlBar] = useState(false);
  const [showPaste, setShowPaste] = useState(false);   // W1256 - a pasted text as a source
  const [pasted, setPasted] = useState('');

  // Composer
  const [outputTypes, setOutputTypes] = useState<OutputTypeId[]>(['report']);
  const [instructions, setInstructions] = useState('');

  // Generation
  const [generating, setGenerating] = useState(false);
  //  W3315 (AP-16) - the run's stop: aborting it ends the read and asks the server to stop the run
  const stopRef = useRef<AbortController | null>(null);
  const [results, setResults] = useState<SynthesisResult[]>([]);
  //  W1975 (F05) - how many calls the fallback served when it served every output's call (0 otherwise)
  const floorCalls = everyCallFloorServed(results.map(r => r.served_by));
  const [streamTokens, setStreamTokens] = useState<Record<string, string>>({});
  // W1023 - the deck's slides, and what composed them (the result's provenance, which the player now says)
  const [activePresentation, setActivePresentation] = useState<
    { slides: any[]; servedBy?: string | null; isExternal?: boolean } | null>(null);

  // History
  const [history, setHistory] = useState<SynthesisResult[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);

  // UI state
  const [expandedResults, setExpandedResults] = useState<Set<number>>(new Set());
  const [previewHtml, setPreviewHtml] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [asking, setAsking] = useState<{ file_id: string; filename: string } | null>(null);   // G58 (FU-2703)

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const urlInputRef = useRef<HTMLInputElement>(null);

  // ── Data loading ────────────────────────────────────────────────────────────

  // W1021 — an unread knowledge base was shown as an empty one ("No files ingested yet"), its failure in the console
  // only; an unread history likewise ("No synthesis runs yet"). Each is said where its list would be.
  const [filesUnread, setFilesUnread] = useState<string | null>(null);
  //  W1256 - whether the list has been read yet: until it is, no step is said as if the knowledge base were empty
  const [filesRead, setFilesRead] = useState(false);
  const [historyUnread, setHistoryUnread] = useState<string | null>(null);

  const fetchFiles = useCallback(async () => {
    try {
      const resp = await axios.get('/api/v1/ingest/list');
      setIngestedFiles(resp.data);
      setFilesUnread(null);
      setFilesRead(true);
    } catch (e) { setFilesUnread(errorMessage(e)); }
  }, []);

  useEffect(() => { fetchFiles(); }, [fetchFiles]);

  useEffect(() => {
    if (showUrlBar) urlInputRef.current?.focus();
  }, [showUrlBar]);

  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    try {
      const resp = await axios.get('/api/v1/synthesis/history');
      setHistory(resp.data);
      setHistoryUnread(null);
    } catch (e) { setHistoryUnread(errorMessage(e)); }
    finally { setLoadingHistory(false); }
  }, []);

  useEffect(() => {
    if (showHistory) loadHistory();
  }, [showHistory, loadHistory]);

  // ── Ingestion ────────────────────────────────────────────────────────────────

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files?.[0]) return;
    const file = e.target.files[0];
    setIngesting(true);
    const formData = new FormData();
    formData.append('file', file);
    try {
      const resp = await axios.post('/api/v1/ingest/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setIngestedFiles(prev => [resp.data, ...prev]);
      setSelectedIds(prev => [...prev, resp.data.file_id]);
    } catch (e) {
      setErrorMsg(`Upload failed: ${errorMessage(e)}`);   // W1021 - it said axios's words ("Network Error")
    } finally {
      setIngesting(false);
    }
  };

  const handleURLIngest = async () => {
    if (!ingestUrl.trim()) return;
    setIngesting(true);
    try {
      const resp = await axios.post('/api/v1/ingest/url', { url: ingestUrl });
      setIngestedFiles(prev => [resp.data, ...prev]);
      setSelectedIds(prev => [...prev, resp.data.file_id]);
      setIngestUrl('');
      setShowUrlBar(false);
    } catch (e: any) {
      // W506 (P2.4/FU-167) - this told the user to check their URL for a capability that does not
      // exist: nothing was ever fetched, one hard-coded link returned fabricated medical content, and
      // every other URL answered 500. The backend now refuses with 501 and explains; show what it said
      // rather than blaming the input.
      //  W1013 - a field check by its field: it said a refused field as "URL ingestion is not available"
      setErrorMsg(axiosDetail(e, 'URL ingestion is not available and nothing was ingested. Upload the file directly instead.'));
    } finally {
      setIngesting(false);
    }
  };

  //  W1256 - A SHORT PASTED TEXT, ADDED AS A FILE. The generate route reads files the knowledge base holds (it takes
  //  content_ids, no text), and the upload route reads a plain-text file in full, so a pasted text is sent through
  //  that route as one: it is kept, read and selected as an uploaded file is.
  const handlePasteIngest = async () => {
    const text = pasted.trim();
    if (!text) return;
    setIngesting(true);
    const formData = new FormData();
    //  W2407 first-impression pass (F) - every non-digit dropped (the same stamp). The earlier character class, a
    //  hyphen, a colon and a T in brackets, read to Tailwind as an arbitrary property and put a rule with no property
    //  name in the built CSS, which the minifier warned of at each build
    const stamp = new Date().toISOString().slice(0, 16).replace(/\D/g, '');
    formData.append('file', new File([text], `pasted-text-${stamp}.txt`, { type: 'text/plain' }));
    try {
      const resp = await axios.post('/api/v1/ingest/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setIngestedFiles(prev => [resp.data, ...prev]);
      setSelectedIds(prev => [...prev, resp.data.file_id]);
      setPasted('');
      setShowPaste(false);
    } catch (e) {
      setErrorMsg(`The pasted text was not added: ${errorMessage(e)}`);
    } finally {
      setIngesting(false);
    }
  };

  const deleteFile = async (fileId: string, ev: React.MouseEvent) => {
    ev.stopPropagation();
    const f = ingestedFiles.find(x => x.file_id === fileId);
    if (f) setAsking({ file_id: f.file_id, filename: f.filename });
  };
  //  G58 (FU-2703) - sent only once the file's name was typed back, with what was typed (confirm)
  const deleteAsked = async (fileId: string) => {
    try {
      await axios.delete(`/api/v1/ingest/${fileId}`, { params: { confirm: FILE_WORDS } });
      setIngestedFiles(prev => prev.filter(f => f.file_id !== fileId));
      setSelectedIds(prev => prev.filter(id => id !== fileId));
    } catch (e: any) {
      // Ledger cluster 2 — a failed delete leaves the file in the list; say so
      setErrorMsg(`Delete failed: ${errorMessage(e)}`);   // W1028 - a refusal with no reason was said as an unreachable server
    }
  };

  // ── Selection helpers ────────────────────────────────────────────────────────

  const toggleSelect = (id: string) =>
    setSelectedIds(prev => prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]);

  const toggleOutputType = (id: OutputTypeId) =>
    setOutputTypes(prev => prev.includes(id) ? prev.filter(t => t !== id) : [...prev, id]);

  const allTypesSelected = outputTypes.length === OUTPUT_TYPES.length;
  const toggleAllTypes = () =>
    setOutputTypes(allTypesSelected ? [] : OUTPUT_TYPES.map(t => t.id) as OutputTypeId[]);

  // ── Generation ───────────────────────────────────────────────────────────────

  const handleGenerate = async () => {
    if (selectedIds.length === 0) { setErrorMsg('Select at least one knowledge base file.'); return; }
    if (outputTypes.length === 0) { setErrorMsg('Select at least one output type.'); return; }
    setErrorMsg(null);
    setGenerating(true);
    setResults([]);
    setStreamTokens({});
    setExpandedResults(new Set());

    const completed: SynthesisResult[] = [];
    let stopped = false;

    for (const type of outputTypes) {
      try {
        if (COMPOSED_WHOLE.includes(type)) {
          const resp = await axios.post('/api/v1/synthesis/generate', {
            content_ids: selectedIds, output_type: type, instructions,
          });
          completed.push({ ...resp.data, outputType: type });
          continue;
        }
        //  W3315 (AP-16, P17.16; merged round G31) - each streamed type is read by lib/agui.ts's aguiPost, the one AG-UI
        //  client: the run is kept on the server, a dropped connection resumes from the last event read (the request is
        //  never sent twice), and the stop ends the run and the types after it
        const ctl = new AbortController();
        stopRef.current = ctl;
        let streamed = '';
        let taken: SynthesisResult | null = null;   // set by the done frame
        let framed = false;
        let failed = '';
        await aguiPost<any>('/api/v1/synthesis/stream', { content_ids: selectedIds, output_type: type, instructions },
          ev => {
            framed = true;
            if (!ev || typeof ev !== 'object') return;
            if (ev.token !== undefined) {
              const tok: string = String(ev.token).replace(/\\n/g, '\n');
              streamed += tok;
              setStreamTokens(prev => ({ ...prev, [type]: (prev[type] ?? '') + tok }));
            } else if (ev.done) {
              taken = {
                output_id: ev.output_id,
                output_url: ev.download_url,
                content: '',
                // W494 (FU-148) - this hard-coded the metadata for EVERY streamed type, so a
                // presentation arrived with format 'md', no slides_count, and content '' - and the
                // block below still announced a ready web player with a Launch button that could
                // only fail. The stream's own fields are used where it sends them, and what it does
                // not send is left absent rather than invented.
                // W494 (refutation) - `ev.format ?? 'md'` was still an invented default for every
                // non-presentation type. The stream reports its format; what it does not send stays absent.
                // W1021 - a deck is composed whole, so no streamed result carries a slide count.
                metadata: { type, title: type, format: ev.format },
                timestamp: ev.timestamp,
                outputType: type,
                served_by: ev.served_by, is_external: ev.is_external, profile_applied: ev.profile_applied,
              };
            }
          },
          () => undefined,
          why => { failed = why; },
          { signal: ctl.signal },
        );
        if (stopRef.current === ctl) stopRef.current = null;
        if (ctl.signal.aborted) { stopped = true; break; }
        if (failed && !framed) {
          // Fallback to non-streaming (a refusal or no stream, before anything was read)
          const resp = await axios.post('/api/v1/synthesis/generate', {
            content_ids: selectedIds, output_type: type, instructions,
          });
          completed.push({ ...resp.data, outputType: type });
          continue;
        }
        if (failed) throw new Error(failed);
        const finalResult = taken as SynthesisResult | null;   // set by the frames, which TypeScript does not follow

        if (finalResult) {
          // W1021 - the text the frames carried. This read it back off the page (innerText), which holds what React
          // had drawn when the stream closed, so the last frames could be missing from the text shown, copied and
          // previewed, while the downloaded file had it whole.
          finalResult.content = streamed;
          completed.push(finalResult);
        }
      } catch (e) {
        //  W1021 - this said every failure as a server that is not running, a refusal included, its reason dropped
        setErrorMsg(`Generation failed for ${type}: ${errorMessage(e)}`);
      }
    }

    if (stopped) setErrorMsg('Generation stopped: the run was stopped here; the outputs finished before it are shown.');
    setResults(completed);
    setExpandedResults(new Set([0]));
    setGenerating(false);
  };

  // ── Download ─────────────────────────────────────────────────────────────────

  const handleDownload = async (result: SynthesisResult) => {
    // Ledger cluster 5 — clicking a raw anchor at /api/... skips the bearer layer (401 under auth);
    // downloadExport fetches through the patched window.fetch and hands the browser a blob.
    const fmt = result.metadata?.format || 'json';
    const title = (result.metadata?.title || result.outputType).replace(/[^a-z0-9_\-]/gi, '_');
    try {
      await downloadExport(result.output_url, `${title}.${fmt}`);
    } catch (e: any) {
      setErrorMsg(`Download failed: ${errorMessage(e)}`);
    }
  };

  const handleWebsitePreview = (content: string) => {
    // G62 (FU-2186, P2.41) - drawn inert: no script a model wrote, no generated style content (lib/inertPage.ts)
    setPreviewHtml(previewDocument(content));
  };

  // ── Textarea auto-resize ─────────────────────────────────────────────────────

  const autoResize = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 180) + 'px';
  };

  const canGenerate = !generating && selectedIds.length > 0 && outputTypes.length > 0;

  //  W1256 - WHAT TO DO FIRST, SAID WHERE THE OUTPUT WILL BE. This read "Studio Offline" while the server answered, and
  //  Generate stayed disabled with nothing saying why: a newcomer has nothing to generate from until a file is added.
  //  The step that is missing is said, in the order a person meets them, and beside Generate while it cannot start.
  const firstStep: { title: string; say: string; why: string } =
    !filesRead && filesUnread === null && ingestedFiles.length === 0
      ? { title: 'Reading the knowledge base',
          say: 'The studio is checking which files the knowledge base holds. What to do first is said here once it knows.',
          why: 'Wait a moment: the knowledge base is still being read.' }
    : filesUnread !== null && ingestedFiles.length === 0
      ? { title: 'The knowledge base could not be read',
          say: 'So whether it holds a file is not known; the reason is said below. You can still add a file or paste some text to generate from.',
          why: 'Add a file or paste some text to generate from.' }
    : ingestedFiles.length === 0
      ? { title: 'Nothing to generate from yet',
          say: 'Add a file to generate from: upload one, or paste some text, with the buttons below. Then choose what to make and press Generate.',
          why: 'Add a file or paste some text to generate from.' }
    : selectedIds.length === 0
      ? { title: 'Choose what to generate from',
          say: 'Click a file in the knowledge base below to select it, choose what to make, then press Generate.',
          why: 'Select a file in the knowledge base to generate from.' }
    : outputTypes.length === 0
      ? { title: 'Choose what to make', say: 'Pick at least one output type below, then press Generate.',
          why: 'Choose at least one output type to make.' }
      : { title: 'Ready to generate',
          say: `Press Generate to make ${outputTypes.length === 1 ? 'one output' : `${outputTypes.length} outputs`} from ${selectedIds.length === 1 ? 'the selected file' : `the ${selectedIds.length} selected files`}.`,
          why: '' };

  // ── Render ───────────────────────────────────────────────────────────────────

  return (
    <div className="flex flex-col gap-8 pb-10">

      {/* Header */}
      <header>
        <h1 className="text-3xl @[440px]:text-4xl @[900px]:text-5xl font-black mb-1 text-ink tracking-tighter uppercase italic break-words">
          Synthesis <span className="text-accent">Studio</span>
        </h1>
        <p className="text-accent font-black uppercase text-xs tracking-[0.3em]">
          Multi-Modal AI Output Generation · Knowledge Base Synthesis · v2.0
        </p>
        <div className="mt-3"><FabricLink /></div>
        {/* W758 (FU-958) — §6 names this page as a place to reconfigure cascades; it is not one, and says where they are */}
        <p data-testid="cascade-design-where" className="mt-2 text-xs text-ink-muted">
          Cascade design is not on this page. Design and run swarm cascades on <a className="text-accent underline" href="/native-ai">Native AI</a>,
          compose resource cascades on <a className="text-accent underline" href="/resource-fabric">Resource Fabric</a>, and configure stages in <a className="text-accent underline" href="/forge-pipeline">Forge</a>.
        </p>
      </header>

      {/* Error banner */}
      {asking && (
        <AskPerson question={`Delete the file ${asking.filename}?`} kind="confirmation"
          options={[
            { id: 'delete', label: 'Delete it', differs: 'the uploaded file and its row are removed from this platform',
              undo: 'it cannot be undone: nothing is kept to restore it' },
            { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'delete', text: FILE_WORDS, label: `Type "${FILE_WORDS}" to delete it` }}
          onChoose={id => { const f = asking; setAsking(null); if (id === 'delete') void deleteAsked(f.file_id); }} />
      )}
      {errorMsg && (
        <div role="alert" className="flex items-center justify-between gap-4 px-5 py-3 rounded-2xl bg-danger/10 border border-danger/30 text-danger text-xs font-black uppercase tracking-widest">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg(null)} aria-label="Dismiss error" title="Dismiss" className="shrink-0 hover:text-ink transition-colors">✕</button>
        </div>
      )}

      {/* History panel (collapsible) */}
      {showHistory && (
        <Card className="p-6 border-subtle bg-overlay/30">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-xs font-semibold text-ink flex items-center gap-2">
              <History size={14} className="text-accent" /> Synthesis History
            </h3>
            {loadingHistory && <Loader2 size={14} className="animate-spin text-accent" />}
          </div>
          {historyUnread !== null && !loadingHistory && (
            <p role="alert" data-testid="studio-history-unread" className="text-xs text-danger font-bold">
              The history could not be read ({historyUnread}), so whether this session has any run is not known.
            </p>
          )}
          {historyUnread === null && history.length === 0 && !loadingHistory && (
            <p className="text-xs text-ink-muted italic">No synthesis runs yet this session.</p>
          )}
          <div className="space-y-2 max-h-64 overflow-y-auto custom-scrollbar pr-1">
            {history.map((h, i) => {
              const typeInfo = OUTPUT_TYPES.find(t => t.id === h.metadata?.type);
              return (
                <div
                  key={i}
                  className="flex items-center gap-3 p-3 rounded-xl bg-surface border border-subtle hover:border-subtle transition-colors cursor-pointer group"
                  onClick={() => {
                    setResults([{ ...h, outputType: h.metadata?.type as OutputTypeId }]);
                    setExpandedResults(new Set([0]));
                    setShowHistory(false);
                  }}
                >
                  {typeInfo && <typeInfo.icon size={14} className="text-accent shrink-0" />}
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-bold text-ink truncate">
                      {h.metadata?.title || h.metadata?.type}
                    </p>
                    <p className="text-xs text-ink-muted flex items-center gap-1 mt-0.5">
                      <Clock size={9} /> {formatTs(h.timestamp)}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => { e.stopPropagation(); handleDownload({ ...h, outputType: h.metadata?.type as OutputTypeId }); }}
                    className="shrink-0 p-1.5 rounded-lg text-ink-muted hover:text-accent transition-colors opacity-0 group-hover:opacity-100"
                    title="Download"
                  >
                    <Download size={13} />
                  </button>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {/* Results / Output area */}
      <Card className="p-8 border-subtle bg-overlay/20 relative overflow-hidden flex flex-col min-h-[320px]">

        {results.length === 0 && !generating && (
          <div className="flex-1 flex flex-col items-center justify-center text-center space-y-5">
            <div className="w-16 h-16 rounded-full bg-surface border border-subtle flex items-center justify-center text-ink-muted">
              <Play size={32} />
            </div>
            <div data-testid="studio-first-step">
              <p className="text-lg font-black text-ink-muted uppercase tracking-tighter italic">{firstStep.title}</p>
              <p className="text-xs text-ink-muted font-bold max-w-sm mx-auto">{firstStep.say}</p>
            </div>
          </div>
        )}

        {generating && (
          <div className="flex-1 overflow-y-auto custom-scrollbar space-y-4">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-6 h-6 rounded-full border-2 border-accent animate-spin border-t-transparent shrink-0" />
              <p className="text-accent font-black uppercase tracking-[0.3em] text-xs">Synthesising…</p>
            </div>
            {outputTypes.map(type => {
              const tokens = streamTokens[type] ?? '';
              return (
                <div key={type} className="border border-subtle rounded-2xl overflow-hidden">
                  <div className="flex items-center gap-2 px-4 py-2 border-b border-subtle bg-surface/40">
                    <span className="text-xs font-semibold text-accent">{type.replace('_', ' ')}</span>
                    {!tokens && <span className="text-xs text-ink-muted uppercase animate-pulse">
                      {COMPOSED_WHOLE.includes(type) ? 'composed whole · shown when done' : 'waiting…'}</span>}
                  </div>
                  {/* W2701 - a document is drawn by the shared renderer as it streams: printed as it came, the floor's "##"
                      headings and its marker reached the reader */}
                  {DOCUMENT_TYPES.includes(type) ? (
                    <div
                      id={`stream-${type}`}
                      className="p-4 text-xs text-ink-secondary leading-relaxed break-words max-h-64 overflow-y-auto space-y-1"
                    ><RichText text={tokens} /><span className="inline-block w-1.5 h-3 bg-accent animate-pulse ml-0.5" /></div>
                  ) : (
                  <pre
                    id={`stream-${type}`}
                    className="p-4 text-xs text-ink-secondary font-mono whitespace-pre-wrap break-words max-h-64 overflow-y-auto"
                  >{tokens}<span className="inline-block w-1.5 h-3 bg-accent animate-pulse ml-0.5" /></pre>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {results.length > 0 && !generating && (
          <div className="flex-1 overflow-y-auto custom-scrollbar animate-in fade-in slide-in-from-bottom-4 duration-500">
            {/* W1975 (F05) - every output floor-served: said first, in plain words, before anything the fallback produced */}
            {floorCalls > 0 && <div className="mb-6"><NoModelNotice calls={floorCalls} what="this synthesis" /></div>}
            <div className="flex items-center gap-4 mb-8">
              <div className="w-10 h-10 rounded-xl bg-ok/10 text-ok flex items-center justify-center shrink-0">
                <CheckCircle2 size={20} />
              </div>
              <div>
                <p className="text-xs font-black text-ink-muted uppercase tracking-widest">Synthesis Complete</p>
                <h3 className="text-xl font-black text-ink uppercase tracking-tight">
                  {results.length} Output{results.length > 1 ? 's' : ''} Generated
                </h3>
                {/* W490 — a green tick over floor-composed output said nothing about what composed
                    it. The aggregate badge reports the run; each result carries its own below
                    (refutation: the first cut promised that per-result badge and never rendered it). */}
                <NoModelDetails fold={floorCalls > 0}>
                {(() => { const m: Record<string, number> = {};
                  results.forEach(r => { const k = r.served_by ?? 'native'; m[k] = (m[k] || 0) + 1; });
                  const b = provenanceMapBadge(m, results.some(r => r.is_external));
                  return <span data-testid="synthesis-provenance" className={`text-xs font-black uppercase px-1.5 py-0.5 rounded mt-1 inline-block ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                </NoModelDetails>
              </div>
            </div>

            <FallbackFold fold={floorCalls > 0}>
            <div className="space-y-4">
              {results.map((result, i) => {
                const typeInfo = OUTPUT_TYPES.find(t => t.id === result.outputType);
                const isExpanded = expandedResults.has(i);
                const fmt = result.metadata?.format || 'json';
                // W1021 - why an output was not composed, said where its display would be (the simulation's
                // dashboard says its own)
                const note = COMPOSED_WHOLE.includes(result.outputType) && result.outputType !== 'simulation'
                  ? notGenerated(result.content) : undefined;

                return (
                  <div key={i} className="border border-subtle rounded-2xl overflow-hidden">
                    {/* Result header */}
                    <div
                      className="flex items-center gap-3 p-4 cursor-pointer hover:bg-surface/40 transition-colors"
                      onClick={() => setExpandedResults(prev => {
                        const next = new Set(prev);
                        isExpanded ? next.delete(i) : next.add(i);
                        return next;
                      })}
                    >
                      {typeInfo && (
                        <div className="w-8 h-8 rounded-lg bg-accent/10 flex items-center justify-center shrink-0">
                          <typeInfo.icon size={14} className="text-accent" />
                        </div>
                      )}
                      <div className="flex-1 min-w-0">
                        <p className="text-xs font-semibold text-accent flex items-center gap-2 flex-wrap">
                          {typeInfo?.label || result.outputType}
                          {/* W490 (refutation) — the per-result badge the aggregate comment promised */}
                          {(() => { const b = provenanceBadge(result.served_by, result.is_external);
                            return <span data-testid="synthesis-result-provenance" className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                          {/* and the profile flag the API has sent since W451 and nothing ever showed */}
                          {result.profile_applied && (
                            <span data-testid="synthesis-profile-applied" className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-muted"
                              title="your saved profile was prepended to the prompt for this output">profile applied</span>
                          )}
                        </p>
                        <p className="text-sm font-black text-ink truncate">
                          {result.metadata?.title || `${typeInfo?.label} Output`}
                        </p>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        {fmt === 'html' && (
                          <button
                            type="button"
                            onClick={(e) => { e.stopPropagation(); handleWebsitePreview(result.content); }}
                            className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-surface-raised border border-subtle text-ink-muted hover:text-accent text-xs font-black uppercase tracking-wider transition-colors"
                            title="Preview website"
                          >
                            <ExternalLink size={10} /> Preview
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={(e) => { e.stopPropagation(); handleDownload(result); }}
                          className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-surface-raised border border-subtle text-ink-muted hover:text-ink text-xs font-black uppercase tracking-wider transition-colors"
                          title={`Download ${fmt.toUpperCase()}`}
                        >
                          <Download size={10} /> {fmt.toUpperCase()}
                        </button>
                        <div className="text-ink-muted">
                          {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                        </div>
                      </div>
                    </div>

                    {/* Result body (expanded) */}
                    {isExpanded && (
                      <div className="border-t border-subtle">

                        {note !== undefined && (
                          <p role="status" data-testid="studio-not-generated"
                             className="p-6 text-xs font-bold text-warn leading-relaxed border-b border-subtle">{note}</p>
                        )}

                        {/* Presentation / video player */}
                        {(result.outputType === 'presentation' || result.outputType === 'video') && (
                          <div className="p-4 bg-accent/5 border-b border-subtle flex items-center justify-between gap-4">
                            <div className="flex items-center gap-3">
                              <div className="w-8 h-8 rounded-full bg-accent flex items-center justify-center text-accent-ink shrink-0">
                                <Play size={14} />
                              </div>
                              {/* W494 (FU-148) - this printed "undefined Slides" and claimed a ready
                                  player for a streamed result whose content is empty: nothing checked
                                  either. It states what it has, and says plainly when the player
                                  cannot open this result. */}
                              {/* W494 (refutation) - the fallback arm decided "player can open this"
                                  from the content being NON-EMPTY, which is exactly the predicate shape
                                  clause (2) forbids: a markdown blob is non-empty and the player cannot
                                  open it. It decides on an actual parse. */}
                              <p className="text-xs font-black uppercase tracking-widest"
                                 data-testid="studio-player-line">
                                {(() => {
                                  let slides: number | null = typeof result.metadata?.slides_count === 'number'
                                    ? result.metadata.slides_count : null;
                                  if (slides === null && result.content) {
                                    try {
                                      const p = JSON.parse(result.content);
                                      //  W1021 - a slide that says none came back is not a slide
                                      const made = (xs: any[]) => xs.filter(s => s?.generated !== false).length;
                                      if (Array.isArray(p)) slides = made(p);
                                      else if (Array.isArray(p?.slides)) slides = made(p.slides);
                                    } catch { slides = null; }
                                  }
                                  return slides !== null && slides > 0
                                    ? <span className="text-accent">{slides} slides · player can open this</span>
                                    : <span className="text-warn">no slide data in this result · the player has nothing to open</span>;
                                })()}
                              </p>
                            </div>
                            {/* W494 - offered on a result with empty content, where it could only fail */}
                            <button
                              type="button"
                              disabled={!result.content || note !== undefined}
                              onClick={() => {
                                //  W1023 - the slides themselves: a deck the route wrapped as {slides} was handed
                                //  over whole, and the player indexed it as a list
                                try {
                                  const p = JSON.parse(result.content);
                                  setActivePresentation({ slides: Array.isArray(p) ? p : Array.isArray(p?.slides) ? p.slides : [],
                                                          servedBy: result.served_by, isExternal: result.is_external });
                                }
                                catch { setErrorMsg('Could not parse slide data.'); }
                              }}
                              data-testid="studio-launch-player"
                              className={`px-4 py-2 rounded-xl text-xs font-semibold transition-transform ${
                                result.content && note === undefined ? 'bg-accent text-accent-ink hover:scale-105'
                                               : 'bg-surface-raised text-ink-muted cursor-not-allowed'}`}
                            >
                              {result.content && note === undefined ? 'Launch Player' : 'Nothing to play'}
                            </button>
                          </div>
                        )}

                        {/* Business Model Dashboard */}
                        {result.outputType === 'simulation' && (() => {
                          try {
                            const data = JSON.parse(result.content);
                            return (
                              <div className="p-6 border-b border-subtle">
                                <BusinessModelDashboard data={data} servedBy={result.served_by} isExternal={result.is_external} />
                              </div>
                            );
                          } catch { return null; }
                        })()}

                        {/* Business Model Canvas — structured display */}
                        {result.outputType === 'business_model' && note === undefined && (() => {
                          try {
                            const canvas = JSON.parse(result.content);
                            const sections = [
                              { label: 'Value Proposition', value: canvas.value_proposition },
                              { label: 'Customer Segments', value: Array.isArray(canvas.customer_segments) ? canvas.customer_segments.join(', ') : canvas.customer_segments },
                              { label: 'Revenue Streams', value: Array.isArray(canvas.revenue_streams) ? canvas.revenue_streams.join(', ') : canvas.revenue_streams },
                              { label: 'Key Resources', value: Array.isArray(canvas.key_resources) ? canvas.key_resources.join(', ') : canvas.key_resources },
                              { label: 'Key Activities', value: Array.isArray(canvas.key_activities) ? canvas.key_activities.join(', ') : canvas.key_activities },
                              { label: 'Key Partners', value: Array.isArray(canvas.key_partners) ? canvas.key_partners.join(', ') : canvas.key_partners },
                              { label: 'Channels', value: Array.isArray(canvas.channels) ? canvas.channels.join(', ') : canvas.channels },
                              { label: 'Cost Structure', value: Array.isArray(canvas.cost_structure) ? canvas.cost_structure.join(', ') : canvas.cost_structure },
                              { label: 'Market Opportunity', value: canvas.market_opportunity },
                              { label: 'Competitive Advantage', value: canvas.competitive_advantage },
                            ].filter(s => s.value);
                            return (
                              <div className="p-6 grid grid-cols-2 gap-3 border-b border-subtle">
                                {sections.map((s, si) => (
                                  <div key={si} className="p-3 rounded-xl bg-surface border border-subtle">
                                    <p className="text-xs font-semibold text-accent mb-1">{s.label}</p>
                                    <p className="text-xs text-ink-secondary leading-relaxed">{s.value}</p>
                                  </div>
                                ))}
                              </div>
                            );
                          } catch { return null; }
                        })()}

                        {/* Audiobook chapters */}
                        {result.outputType === 'audiobook' && note === undefined && (() => {
                          try {
                            const chapters = JSON.parse(result.content);
                            return (
                              <div className="p-6 space-y-3 border-b border-subtle max-h-72 overflow-y-auto custom-scrollbar">
                                {chapters.map((ch: any, ci: number) => (
                                  <div key={ci} className="flex gap-3 p-3 rounded-xl bg-surface border border-subtle">
                                    <div className="w-6 h-6 rounded-full bg-accent/10 flex items-center justify-center shrink-0 text-xs font-black text-accent">{ch.id}</div>
                                    <div>
                                      <p className="text-xs font-black text-ink">{ch.title}</p>
                                      <p className="text-xs text-ink-muted mt-0.5">{ch.narration}</p>
                                      <p className="text-xs text-accent mt-1 font-bold">{ch.duration_sec}s</p>
                                    </div>
                                  </div>
                                ))}
                              </div>
                            );
                          } catch { return null; }
                        })()}

                        {/* App / Agent / Product / Service structured display */}
                        {['app', 'agent', 'product', 'service'].includes(result.outputType) && note === undefined && (() => {
                          try {
                            const spec = JSON.parse(result.content);
                            return (
                              <div className="p-6 space-y-4 border-b border-subtle">
                                {spec.description && (
                                  <p className="text-sm text-ink-secondary leading-relaxed">{spec.description}</p>
                                )}
                                {spec.value_proposition && (
                                  <div className="p-3 rounded-xl bg-accent/5 border border-accent/20">
                                    <p className="text-xs font-semibold text-accent mb-1">Value Proposition</p>
                                    <p className="text-xs text-ink-secondary">{spec.value_proposition}</p>
                                  </div>
                                )}
                                <div className="grid grid-cols-2 gap-3">
                                  {spec.key_features && (
                                    <div className="p-3 rounded-xl bg-surface border border-subtle">
                                      <p className="text-xs font-semibold text-accent mb-2">Key Features</p>
                                      <ul className="space-y-1">
                                        {(spec.key_features as string[]).map((f, fi) => (
                                          <li key={fi} className="text-xs text-ink-muted flex gap-1.5">
                                            <span className="text-accent shrink-0">·</span>{f}
                                          </li>
                                        ))}
                                      </ul>
                                    </div>
                                  )}
                                  {spec.technical_stack && (
                                    <div className="p-3 rounded-xl bg-surface border border-subtle">
                                      <p className="text-xs font-semibold text-accent mb-2">Tech Stack</p>
                                      <div className="flex flex-wrap gap-1">
                                        {(spec.technical_stack as string[]).map((t, ti) => (
                                          <span key={ti} className="px-1.5 py-0.5 rounded bg-accent/10 text-accent text-xs font-bold">{t}</span>
                                        ))}
                                      </div>
                                    </div>
                                  )}
                                </div>
                                {spec.implementation_phases && (
                                  <div className="p-3 rounded-xl bg-surface border border-subtle">
                                    <p className="text-xs font-semibold text-accent mb-2">Implementation Phases</p>
                                    <div className="space-y-1.5">
                                      {(spec.implementation_phases as any[]).map((ph, pi) => (
                                        <div key={pi} className="flex items-start gap-2">
                                          <span className="text-xs font-black text-accent bg-accent/10 px-1.5 py-0.5 rounded shrink-0">{ph.phase || pi + 1}</span>
                                          <div>
                                            <p className="text-xs text-ink font-bold">{ph.milestone}</p>
                                            {ph.timeline && <p className="text-xs text-ink-muted">{ph.timeline}</p>}
                                          </div>
                                        </div>
                                      ))}
                                    </div>
                                  </div>
                                )}
                              </div>
                            );
                          } catch { return null; }
                        })()}

                        {/* W2701 - a document's text is drawn by the shared renderer, clean; a website's markup and a structured
                            output's JSON (and the route's note that none came back) are shown as they came */}
                        {DOCUMENT_TYPES.includes(result.outputType) && notGenerated(result.content) === undefined ? (
                          <div data-testid="studio-result-content" className="bg-overlay/80 mx-4 mb-4 mt-4 rounded-2xl p-6 text-xs text-ink-secondary max-h-96 overflow-y-auto custom-scrollbar leading-relaxed space-y-1">
                            <RichText text={result.content} />
                          </div>
                        ) : (
                        <div data-testid="studio-result-content" className="bg-overlay/80 mx-4 mb-4 mt-4 rounded-2xl p-6 font-mono text-xs text-ink-muted max-h-96 overflow-y-auto custom-scrollbar leading-relaxed whitespace-pre-wrap">
                          {result.content}
                        </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
            </FallbackFold>
          </div>
        )}
      </Card>

      {/* ── Unified Composer ─────────────────────────────────────────────────── */}
      <div className="bg-surface border border-subtle rounded-3xl overflow-hidden shadow-2xl">

        {/* Knowledge base */}
        <div className="px-5 pt-5 pb-4">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-black text-ink-muted uppercase tracking-[0.2em]">
              Knowledge Base
              {selectedIds.length > 0 && (
                <span className="ml-2 text-accent">· {selectedIds.length} of {ingestedFiles.length} selected</span>
              )}
            </span>
            {selectedIds.length > 0 && (
              <button
                type="button"
                onClick={() => setSelectedIds([])}
                className="text-xs font-semibold text-ink-muted hover:text-danger transition-colors"
              >
                Clear selection
              </button>
            )}
          </div>

          {filesUnread !== null && ingestedFiles.length === 0 ? (
            <p role="alert" data-testid="studio-files-unread" className="text-xs text-danger font-bold">
              The knowledge base could not be read ({filesUnread}), so whether it holds any file is not known.
            </p>
          ) : ingestedFiles.length === 0 ? (
            <p className="text-xs text-ink-muted italic">{filesRead ? 'No file has been added yet — upload a file or paste some text below.' : 'Reading the knowledge base…'}</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {ingestedFiles.map(f => {
                const active = selectedIds.includes(f.file_id);
                return (
                  <button
                    key={f.file_id}
                    type="button"
                    onClick={() => toggleSelect(f.file_id)}
                    /* W495 (FU-124) — this showed extracted_text, which for every type but .txt/.md was
                       invented: a constant for pdf/docx, a filename lookup for audio. When nothing was
                       read the chip says so instead of quoting text the platform never saw. */
                    title={`${f.filename} · ${formatBytes(f.size)}\n${
                      f.in_knowledge_base ? `${f.extracted_text?.slice(0, 120)}...`
                        : (f.extraction_basis || 'this file has not been read by the platform')}`}
                    className={`group flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold border transition-all ${
                      active
                        ? 'bg-accent/10 border-accent text-ink'
                        : 'bg-surface-raised border-subtle text-ink-muted hover:border-strong hover:text-ink-secondary'
                    }`}
                  >
                    <FileText size={9} className={active ? 'text-accent' : 'text-ink-muted'} />
                    <span className="max-w-[120px] truncate">{f.filename}</span>
                    {/* W495 (FU-124) — VISIBLE, not only in the tooltip: W490 established that a caveat
                        living in a hover title is itself the defect. A file the platform has not read
                        contributes nothing to any output, and the chip says so on its face. */}
                    {f.in_knowledge_base === false && (
                      <span className="text-xs font-black uppercase px-1 rounded bg-warn/15 text-warn shrink-0"
                            data-testid={`ingest-unread-${f.file_id}`}>not read</span>
                    )}
                    {f.reader_fell_back && (
                      <span className="text-xs font-bold px-1 rounded bg-warn/15 text-warn shrink-0" title={f.reader_fell_back}
                            data-testid={`ingest-fell-back-${f.file_id}`}>read by the plain reader</span>
                    )}
                    {active && <CheckSquare size={9} className="text-accent shrink-0" />}
                    <span
                      role="button"
                      tabIndex={0}
                      onClick={(e) => deleteFile(f.file_id, e)}
                      onKeyDown={(e) => e.key === 'Enter' && deleteFile(f.file_id, e as any)}
                      aria-label={`Remove ${f.filename} from knowledge base`}
                      className="ml-0.5 text-ink-muted hover:text-danger transition-colors opacity-0 group-hover:opacity-100 shrink-0"
                    >
                      <X size={9} />
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="border-t border-subtle" />

        {/* Instructions textarea */}
        <div className="px-5 py-4">
          <textarea
            ref={textareaRef}
            value={instructions}
            onChange={(e) => { setInstructions(e.target.value); autoResize(); }}
            placeholder="Describe the topic, focus, or angle for the generated output... (leave blank to infer from file names)"
            rows={2}
            className="w-full bg-transparent text-sm text-ink placeholder-slate-600 resize-none focus:outline-none leading-relaxed font-medium min-h-[48px] max-h-[180px]"
          />
        </div>

        <div className="border-t border-subtle" />

        {/* URL bar (expanded inline) */}
        {showUrlBar && (
          <>
            <div className="px-5 py-3 flex items-center gap-2">
              <Link size={13} className="text-ink-muted shrink-0" />
              <input
                ref={urlInputRef}
                value={ingestUrl}
                onChange={(e) => setIngestUrl(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') handleURLIngest(); if (e.key === 'Escape') { setShowUrlBar(false); setIngestUrl(''); } }}
                placeholder="Paste DeepSeek / web URL..."
                className="flex-1 bg-transparent text-sm text-ink placeholder-slate-600 outline-none min-w-0"
              />
              <button
                type="button"
                onClick={handleURLIngest}
                disabled={ingesting || !ingestUrl.trim()}
                className="shrink-0 px-3 py-1.5 rounded-xl bg-accent text-accent-ink text-xs font-black uppercase tracking-wider disabled:opacity-40 transition-opacity"
              >
                {ingesting ? <Loader2 size={11} className="animate-spin" /> : 'Fetch'}
              </button>
              <button
                type="button"
                onClick={() => { setShowUrlBar(false); setIngestUrl(''); }}
                title="Dismiss URL input"
                aria-label="Dismiss URL input"
                className="shrink-0 p-1.5 rounded-lg text-ink-muted hover:text-ink transition-colors"
              >
                <X size={13} />
              </button>
            </div>
            <div className="border-t border-subtle" />
          </>
        )}

        {/* W1256 - a short pasted text, added to the knowledge base as a plain-text file through the upload route */}
        {showPaste && (
          <>
            <div className="px-5 py-3 space-y-2">
              <textarea
                value={pasted}
                onChange={(e) => setPasted(e.target.value.slice(0, PASTE_LIMIT))}
                maxLength={PASTE_LIMIT}
                rows={4}
                aria-label="Text to generate from"
                placeholder="Paste or type the text to generate from"
                className="w-full bg-overlay border border-subtle rounded-xl p-3 text-sm text-ink placeholder-slate-600 focus:outline-none"
              />
              <div className="flex items-center gap-2 flex-wrap">
                <p data-testid="studio-paste-limit" className="flex-1 min-w-[200px] text-xs text-ink-muted">
                  {`${pasted.length.toLocaleString('en-GB')} of ${PASTE_LIMIT.toLocaleString('en-GB')} characters. The studio reads the first ${PASTE_LIMIT.toLocaleString('en-GB')} characters of any file, so a longer text is cut here. The text is kept in the knowledge base, as an uploaded file is.`}
                </p>
                <button
                  type="button"
                  onClick={handlePasteIngest}
                  disabled={ingesting || !pasted.trim()}
                  className="shrink-0 px-3 py-1.5 rounded-xl bg-accent text-accent-ink text-xs font-black uppercase tracking-wider disabled:opacity-40 transition-opacity"
                >
                  {ingesting ? <Loader2 size={11} className="animate-spin" /> : 'Add to knowledge base'}
                </button>
                <button
                  type="button"
                  onClick={() => { setShowPaste(false); setPasted(''); }}
                  title="Dismiss pasted text"
                  aria-label="Dismiss pasted text"
                  className="shrink-0 p-1.5 rounded-lg text-ink-muted hover:text-ink transition-colors"
                >
                  <X size={13} />
                </button>
              </div>
            </div>
            <div className="border-t border-subtle" />
          </>
        )}

        {/* Output type grid — ALL 15 types visible */}
        <div className="px-5 py-4">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-black text-ink-muted uppercase tracking-[0.2em]">
              Output Types
              {outputTypes.length > 0 && <span className="ml-2 text-accent">· {outputTypes.length} selected</span>}
            </span>
            <button
              type="button"
              onClick={toggleAllTypes}
              className="flex items-center gap-1 text-xs font-semibold text-ink-muted hover:text-ink transition-colors"
              {...({ 'aria-pressed': allTypesSelected ? 'true' : 'false' } as { 'aria-pressed': 'true' | 'false' })}
            >
              {allTypesSelected ? <CheckSquare size={11} className="text-accent" /> : <Square size={11} />}
              {allTypesSelected ? 'Deselect All' : 'Select All'}
            </button>
          </div>
          <div className="grid grid-cols-3 @[420px]:grid-cols-5 gap-2">
            {OUTPUT_TYPES.map(t => {
              const active = outputTypes.includes(t.id);
              const pressedAttrs = { 'aria-pressed': active ? 'true' : 'false' } as { 'aria-pressed': 'true' | 'false' };
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => toggleOutputType(t.id)}
                  {...pressedAttrs}
                  className={`flex flex-col items-center gap-1.5 p-3 rounded-2xl border text-center transition-all ${
                    active
                      ? 'bg-accent text-accent-ink border-accent shadow-lg shadow-aura/10'
                      : 'bg-surface-raised border-subtle text-ink-muted hover:border-strong hover:text-ink-secondary'
                  }`}
                >
                  <t.icon size={15} />
                  <span className="text-xs font-black uppercase tracking-wide leading-tight">{t.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="px-5 pb-3 empty:hidden"><SendOutside doors={['/api/v1/synthesis/generate', '/api/v1/synthesis/stream']} /></div>
        <div className="border-t border-subtle" />

        {/* Bottom toolbar */}
        <div className="px-5 py-3 flex items-center gap-2 flex-wrap">

          {/* Upload */}
          <label className="cursor-pointer">
            <input type="file" className="hidden" onChange={handleFileUpload} disabled={ingesting} />
            <span className={`flex items-center gap-1.5 px-3 py-2 rounded-2xl border text-xs font-black uppercase tracking-wider transition-all select-none ${
              ingesting
                ? 'bg-accent/10 border-accent text-accent cursor-wait'
                : 'bg-surface-raised border-subtle text-ink-muted hover:text-ink hover:border-strong cursor-pointer'
            }`}>
              {ingesting ? <Loader2 size={12} className="animate-spin" /> : <Upload size={12} />}
              {ingesting ? 'Ingesting...' : 'Upload File'}
            </span>
          </label>

          {/* URL toggle */}
          <button
            type="button"
            onClick={() => setShowUrlBar(v => !v)}
            className={`flex items-center gap-1.5 px-3 py-2 rounded-2xl border text-xs font-black uppercase tracking-wider transition-all ${
              showUrlBar
                ? 'bg-accent/10 border-accent text-accent'
                : 'bg-surface-raised border-subtle text-ink-muted hover:text-ink hover:border-strong'
            }`}
          >
            <Globe size={12} />
            URL
          </button>

          {/* W1256 - a short pasted text, as a source */}
          <button
            type="button"
            onClick={() => setShowPaste(v => !v)}
            className={`flex items-center gap-1.5 px-3 py-2 rounded-2xl border text-xs font-black uppercase tracking-wider transition-all ${
              showPaste
                ? 'bg-accent/10 border-accent text-accent'
                : 'bg-surface-raised border-subtle text-ink-muted hover:text-ink hover:border-strong'
            }`}
          >
            <FileText size={12} />
            Paste text
          </button>

          {/* History toggle */}
          <button
            type="button"
            onClick={() => setShowHistory(v => !v)}
            className={`flex items-center gap-1.5 px-3 py-2 rounded-2xl border text-xs font-black uppercase tracking-wider transition-all ${
              showHistory
                ? 'bg-accent/10 border-accent text-accent'
                : 'bg-surface-raised border-subtle text-ink-muted hover:text-ink hover:border-strong'
            }`}
          >
            <History size={12} />
            History
          </button>

          <div className="flex-1" />

          {/* Generate */}
          <button
            type="button"
            onClick={handleGenerate}
            disabled={!canGenerate}
            className={`flex items-center gap-2 px-5 py-2.5 rounded-2xl font-semibold text-xs transition-all duration-150 ${
              canGenerate
                ? 'bg-white text-accent-ink shadow-lg shadow-white/10 hover:scale-105 active:scale-95'
                : 'bg-surface-raised text-ink-muted cursor-not-allowed'
            }`}
          >
            {generating
              ? <Loader2 size={14} className="animate-spin" />
              : <Sparkles size={14} />
            }
            {generating
              ? 'Generating...'
              : outputTypes.length > 1
                ? `Generate ${outputTypes.length} Outputs`
                : 'Generate'
            }
          </button>
          {generating && (
            <button type="button" onClick={() => stopRef.current?.abort()} aria-label="Stop the run"
                    className="flex items-center gap-2 px-4 py-2.5 rounded-2xl border border-subtle text-ink text-xs font-semibold">
              <Square size={12} fill="currentColor" /> Stop
            </button>
          )}
          {/* W1256 - while Generate cannot start, what it needs */}
          {!generating && firstStep.why && (
            <p data-testid="studio-generate-why" className="basis-full text-right text-xs font-bold text-ink-muted">{firstStep.why}</p>
          )}
          <RunKept className="basis-full text-right" />
        </div>
      </div>

      {/* Presentation player overlay */}
      {activePresentation && (
        <PresentationPlayer
          slides={activePresentation.slides}
          servedBy={activePresentation.servedBy}
          isExternal={activePresentation.isExternal}
          onClose={() => setActivePresentation(null)}
        />
      )}

      {/* Website preview overlay */}
      {previewHtml && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex flex-col">
          <div className="flex items-center justify-between px-6 py-4 bg-surface border-b border-subtle">
            <span className="text-xs font-black text-ink uppercase tracking-widest">Website Preview</span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  const blob = new Blob([previewHtml], { type: 'text/html' });
                  const url = URL.createObjectURL(blob);
                  window.open(url, '_blank');
                }}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-surface-raised border border-subtle text-ink-muted hover:text-ink text-xs font-black uppercase tracking-wider transition-colors"
              >
                <ExternalLink size={11} /> Open in Tab
              </button>
              <button
                type="button"
                onClick={() => setPreviewHtml(null)}
                aria-label="Close website preview"
                className="p-2 rounded-xl text-ink-muted hover:text-ink transition-colors"
              >
                <X size={16} />
              </button>
            </div>
          </div>
          <iframe
            srcDoc={previewHtml}
            title="Generated website preview"
            className="flex-1 w-full border-0"
            sandbox=""
            data-testid="website-preview-frame"
          />
        </div>
      )}
    </div>
  );
};
