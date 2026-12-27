// G51 (W1914, W1915; P6.7) - WHAT EVERY POSTING SURFACE OF THE COMMUNITY CARRIES: the terms of use and the privacy
// notice, linked, with whether they are published (in the server's words: nothing here claims a legal duty is met),
// and the report control a reportable thing draws (G48's moderation: POST /api/v1/qep/moderation/reports, a named
// moderator decides; nothing here hides or removes anything).
import React, { useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { DataComplaintLink } from '../DataComplaintLink';   // G176 (FU-3489)

export type LegalLink = { title: string; href: string; published: boolean; said: string };
export type Legal = { terms_of_use: LegalLink; privacy_notice: LegalLink; claims_no_legal_duty_met: boolean };
export type Passage = { passage: string; shown_from: string; label: string };

export const small = 'text-xs text-ink-muted break-words';
export const head = 'text-sm font-black text-ink uppercase tracking-wide';
export const act = 'text-[10px] font-black uppercase tracking-[0.2em] text-ink disabled:text-ink-muted';
export const field = 'block w-full mt-1 rounded border border-subtle bg-transparent p-1.5 text-xs text-ink';
export const box = 'space-y-2 p-3 rounded border border-subtle';

export const PostingLinks: React.FC<{ legal: Legal | null | undefined }> = ({ legal }) => {
  if (!legal) return null;
  const one = (l: LegalLink) => (
    <span key={l.title}>
      <a href={l.href} className="underline text-ink">{l.title}</a>{l.published ? '' : ` (${l.said})`}
    </span>
  );
  return (
    <p data-testid="posting-links" className={small}>
      {one(legal.terms_of_use)} · {one(legal.privacy_notice)} · <DataComplaintLink to="/data-complaint" />
    </p>
  );
};

export const Passages: React.FC<{ items: Passage[] | undefined }> = ({ items }) => {
  if (!items || items.length === 0) return null;
  return (
    <p className={small}>
      Verses: {items.map(p => <span key={p.passage} className="me-2">{p.passage} ({p.label})</span>)}
    </p>
  );
};

const REASONS = ['harassment', 'hate', 'spam', 'sexual_content', 'self_harm', 'misrepresents_the_religion', 'other'];

export const ReportControl: React.FC<{ kind: string; refId: string }> = ({ kind, refId }) => {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('spam');
  const [words, setWords] = useState('');
  const [said, setSaid] = useState('');
  const send = (ev: React.FormEvent) => {
    ev.preventDefault();
    apiJson('/api/v1/qep/moderation/reports', { method: 'POST', body: { kind, ref: refId, reason, words: words.trim() || null } })
      .then(() => { setSaid('Reported: a named moderator reads it and decides. Nothing was hidden or removed.'); setOpen(false); })
      .catch(e => setSaid(errorMessage(e)));
  };
  return (
    <span>
      {!open && <button type="button" className={act} onClick={() => setOpen(true)}>Report</button>}
      {open && (
        <form className="space-y-1" onSubmit={send} aria-label="Report this">
          <label className="block text-xs text-ink">Reason
            <select aria-label="Reason" value={reason} onChange={e => setReason(e.target.value)} className={field}>
              {REASONS.map(r => <option key={r} value={r}>{r.replace(/_/g, ' ')}</option>)}
            </select>
          </label>
          <label className="block text-xs text-ink">Your words (if you wish)
            <input aria-label="Your words" value={words} maxLength={500} onChange={e => setWords(e.target.value)} className={field} />
          </label>
          <button type="submit" className={act}>Send the report</button>
        </form>
      )}
      {said && <span role="status" className={small}> {said}</span>}
    </span>
  );
};

export const passagesOf = (s: string): string[] => s.split(',').map(x => x.trim()).filter(Boolean);
