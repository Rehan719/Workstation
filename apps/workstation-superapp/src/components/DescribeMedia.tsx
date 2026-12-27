import React, { useRef, useState } from 'react';
import { Film, Globe } from 'lucide-react';
import { bodyDetail, bodyOrNull } from '../lib/api';

//  W1923 (merged round G55; P6.13 clause 1; ledger v16 R2.13) - DESCRIBE IN EVERY MEDIUM. Audio, video, a picture, a data file, a
//  saved web page or an app or model artefact goes to POST /api/v1/describe/file; a web page by its address to POST
//  /api/v1/describe/web. Each is read on the platform by a local engine in a contained process, or recorded as
//  "received, not read" with the reason, and nothing is ever run. This control shows exactly what the server said: the
//  state, the reason and the facts read. Read text joins the description only when the person adds it, and nothing is
//  added for an input nothing read.
export const MEDIA_ACCEPT = ['audio/*', 'video/*', 'image/*', '.csv', '.tsv', '.json', '.jsonl', '.html', '.htm', '.zip', '.apk',
  '.whl', '.jar', '.gguf', '.safetensors', '.onnx'].join(',');
export const NOTHING_TO_ADD = 'Nothing was read from it, so nothing can be added to the description.';

type Rec = {
  medium?: string | null; kind?: string; state?: string; said?: string; text?: string | null;
  facts?: Record<string, unknown>; host?: string;
};

const factsLine = (f: Record<string, unknown> | undefined): string =>
  Object.entries(f ?? {}).filter(([, v]) => v !== null && v !== '' && !(Array.isArray(v) && v.length === 0))
    .slice(0, 8).map(([k, v]) => `${k.split('_').join(' ')}: ${Array.isArray(v) ? v.slice(0, 6).join(', ') : String(v)}`)
    .join(' · ');

export const DescribeMedia: React.FC<{ onText: (block: string) => void }> = ({ onText }) => {
  const fileRef = useRef<HTMLInputElement>(null);
  const [rec, setRec] = useState<Rec | null>(null);
  const [name, setName] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [address, setAddress] = useState('');

  const send = async (url: string, init: RequestInit, label: string) => {
    setBusy(true); setErr(''); setRec(null); setName(label);
    try {
      const r = await fetch(url, init);
      const body = await bodyOrNull(r);   // W960 - a body that is not JSON is read as none, through the one reader
      if (!r.ok) {
        const d = (body as any)?.detail;
        setErr(`Not read: ${typeof d === 'object' && d?.why ? d.why : bodyDetail(body, `the server answered ${r.status}`)}`);
        return;
      }
      setRec(body as Rec);
    } catch {
      setErr('Not read: the server could not be reached.');
    } finally { setBusy(false); }
  };

  const onFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (e.target) e.target.value = '';
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    void send('/api/v1/describe/file', { method: 'POST', body: fd }, file.name);
  };

  const onAddress = () => {
    if (!address.trim()) return;
    void send('/api/v1/describe/web', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ address: address.trim() }) }, address.trim());
  };

  const read = rec?.state === 'read' && !!rec?.text;
  return (
    <div className="space-y-1.5" data-testid="describe-media">
      <input ref={fileRef} type="file" onChange={onFile} accept={MEDIA_ACCEPT} className="hidden" aria-hidden="true"
        tabIndex={-1} data-testid="describe-media-input" />
      <div className="flex items-center gap-2 flex-wrap">
        <button type="button" onClick={() => fileRef.current?.click()} disabled={busy}
          className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-surface border border-subtle text-ink-muted hover:text-ink disabled:cursor-not-allowed flex items-center gap-1.5">
          <Film size={11} /> {busy ? 'Reading…' : 'Describe audio, video, a picture, data or an artefact'}
        </button>
        <label className="sr-only" htmlFor="describe-address">A web page's address</label>
        <input id="describe-address" value={address} onChange={e => setAddress(e.target.value)} placeholder="or a web page's address"
          className="text-xs px-2 py-1.5 rounded-lg bg-surface border border-subtle text-ink placeholder:text-ink-muted min-w-[12rem]" />
        <button type="button" onClick={onAddress} disabled={busy || !address.trim()}
          className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-surface border border-subtle text-ink-muted hover:text-ink disabled:cursor-not-allowed flex items-center gap-1.5">
          <Globe size={11} /> Read the page
        </button>
      </div>
      <p className="text-xs text-ink-muted">Read on the platform by a local engine, or recorded as received, not read; nothing you give is ever run.</p>
      {err && <p className="text-xs text-warn font-bold" role="status" data-testid="describe-media-error">{err}</p>}
      {rec && (
        <div className="text-xs rounded-lg border border-subtle bg-surface p-2 space-y-1" role="status" data-testid="describe-media-record">
          <p className="font-bold text-ink">{name}: <span data-testid="describe-media-state">{rec.state}</span>{rec.medium ? ` (${rec.medium})` : ''}</p>
          <p className="text-ink-muted">{rec.said}</p>
          {factsLine(rec.facts) && <p className="text-ink-muted">{factsLine(rec.facts)}</p>}
          {read ? (
            <button type="button" className="text-xs font-semibold px-2 py-1 rounded bg-accent/10 text-accent"
              onClick={() => onText(`--- Described ${rec.medium}: ${name} (${rec.said}) ---\n${rec.text}`)}>
              Add what was read to the description
            </button>
          ) : <p className="text-ink-muted" data-testid="describe-media-nothing">{NOTHING_TO_ADD}</p>}
        </div>
      )}
    </div>
  );
};
