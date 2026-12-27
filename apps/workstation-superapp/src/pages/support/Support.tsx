import { SendOutside } from '../../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import React, { useEffect, useState } from 'react';
import { RecoveryActions } from './RecoveryActions';
import axios from 'axios';
import { LifeBuoy, CheckCircle2, XCircle, AlertTriangle, FileText } from 'lucide-react';
import { provenanceBadge, axiosDetail } from '../../lib/api';
import { SupportClaims } from '../../components/SupportClaims';   // W942 (P5.3)
import { WhereHelpIs } from '../../components/WhereHelpIs';       // W953 (P5.20 clause 6)
import { DataComplaintLink } from '../../components/DataComplaintLink';   // G176 (FU-3489)
import { RichText } from '../../components/RichText';   // W1255 - the answer is rendered, never raw markdown
import { apiJson, errorMessage } from '../../lib/api';   // G18 (W2113) - the knowledge search reads through fetch

// P3.18 — the support surface, told truthfully.
//
// THE PAGE EXISTS BECAUSE THE ARCHIVED VERSION OF THIS COMPONENT WOULD HAVE LOOKED PERFECT HERE. Its
// agent slept a tier-shaped latency and returned a formatted string announcing a resolution of whatever
// was asked, with success set unconditionally; its SLA monitor then divided a real sum by a real length
// over tickets it had invented and printed 100%. Nothing about that reads as a fabrication on screen — a
// fast answer, a green tick and a perfect rate. So this page is built so the honest states are the ones
// that are easy to render and the dishonest ones have nowhere to go:
//
//   * THE RATE CARD HAS NO PERCENTAGE PATH AT ALL. When the backend reports rate === null the card prints
//     the backend's own basis sentence. It never computes a percentage from the counts itself, and it
//     never falls back to 0 — a zero would read as "we resolve nothing" and a one as the archived
//     monitor's figure. The number shown, when there is one, is the one the backend computed.
//   * RESOLVED IS NEVER DRAWN FROM "ANSWERED". The answer card shows the answer; the resolution is a
//     separate state that only the confirm buttons below can write, and until one is pressed the card
//     says so in words.
//   * A FAILED CALL IS DRAWN AS A FAILURE, never as an empty answer. The two are indistinguishable if you
//     render `answer ?? ''`, and only one of them is the platform's fault.
//   * PROVENANCE TRAVELS WITH THE ANSWER through the one shared helper, so the deterministic floor cannot
//     wear an in-house badge here when eight other renderers were already corrected for exactly that.
//   * W2100 (P8.1) - NO SUPPORT TEAM STANDS BEHIND THIS, and the page says so: under the ask box and beside every
//     escalated or reopened ticket, in the server's own sentence (staffing_sentence; SUPPORT_STAFFING is "none"). "Your tickets"
//     lists the person's own tickets in their state's words, with the moves each made and a box to reopen it.

interface Provenance {
  served_by: string | null;
  is_external: boolean;
  failed: boolean;
  latency_ms: number;
  provenance_basis: string;
}

interface AskResponse {
  //  null, with `ledger`, where the answer is where help is (G190, W1744): no ticket was opened and nothing was recorded
  ticket_id: string | null;
  answer: string | null;
  answered: boolean;
  provenance: Provenance;
  resolved: boolean | null;
  resolved_basis: string;
  next_step: string;
  escalated: boolean;
  ledger: { recorded: boolean; ledger_entry: string | null; basis: string } | null;
  state?: string;
  state_words?: string | null;
  staffing?: string;
  staffing_sentence?: string;
}

interface TicketMove { state: string; at: number | string | null; by: string | null; derived?: boolean }

interface Ticket {
  ticket_id: string;
  state: string;
  state_words: string | null;
  query: string | null;
  created_at: number | string | null;
  answer: string | null;
  provenance_basis: string | null;
  next_step: string | null;
  confirmed: boolean | null;
  escalated: boolean;
  history: TicketMove[];
  history_not_shown: number;
  messages: { words: string; at: number | string | null }[];
  may_reopen: boolean;
}

interface TicketsAnswer {
  tickets: Ticket[];
  shown: number;
  more_not_shown: number;
  listed_basis: string;
  unconfirmed_close_days: number;
  unconfirmed_close_basis: string;
  staffing: string;
  staffing_sentence: string;
}

//  W2100 - the server's sentence, held equal to agentic_core/api/support.py NO_SUPPORT_TEAM by test_w2100; shown when
//  the list could not be read, so the page never goes quiet about who reads a ticket
//  W2104 (merged round A03) - the operations alerts are built: the sentence names them, true whether ATS runs or
//  is stopped (review 1 of A03)
export const NO_SUPPORT_TEAM = "This is recorded for the platform's operator to read. While ATS is running it is also listed in the operator's operations alerts; while ATS is stopped it is not. There is no support team.";

//  a time the server stored (seconds, or an ISO string) as words that do not depend on the reader's locale
const when = (t: number | string | null | undefined) => {
  if (typeof t === 'number' && Number.isFinite(t)) return `${new Date(t * 1e3).toISOString().slice(0, 16).replace('T', ' ')} UTC`;
  return typeof t === 'string' && t ? t : 'time not recorded';
};

interface Sla {
  rate: number | null;
  confirmed_resolved: number | null;
  confirmed_unresolved: number | null;
  unconfirmed: number | null;
  answered: number | null;
  tickets: number | null;
  unreadable: string | null;
  basis: string;
  method: string;
}

interface Satisfaction {
  mean: number | null;
  count: number;
  state: string;
  scale: string;
  distribution: Record<string, number>;
  rejected_non_explicit: number;
  basis: string;
  method: string;
  inferred_from_behaviour: boolean;
}

//  W995 (FU-399 part 27) - a refusal said only its status. The server's reason travels beside it, read through the
//  shared helper, so a structured or validation reason is words and never an object.
const said = (r: { status: number; data: unknown }) => {
  const why = axiosDetail({ response: r }, '');
  return `HTTP ${r.status}${why ? `: ${why}` : ''}`;
};

// G18 (W2113, P8.12 clause 5) - KNOWLEDGE SEARCH over the platform's active, unexpired known errors (and an entity's,
// for its owner, on the Cockpit's Support panel). It reads only when asked. Each record is shown as the server sent it,
// marked as retrieved text: data, never an instruction. A candidate is never served, so never shown.
export const KNOWLEDGE = '/api/v1/support/knowledge';
export interface KnowledgeRecord {
  id: string; failure_class: string; service: string; symptoms: string; procedure: string; recovery?: string;
  review_date: string; untrusted: boolean; untrusted_said: string;
}
export const KnowledgeSearch: React.FC = () => {
  const [q, setQ] = useState('');
  const [rows, setRows] = useState<KnowledgeRecord[] | null>(null);
  const [said, setSaid] = useState('');
  const search = async () => {
    setSaid('');
    try {
      const b = await apiJson<{ records: KnowledgeRecord[]; basis: string }>(`${KNOWLEDGE}?q=${encodeURIComponent(q)}`);
      setRows(Array.isArray(b?.records) ? b.records : []);
      setSaid(b?.basis ?? '');
    } catch (e) {
      setRows(null);
      setSaid(errorMessage(e));
    }
  };
  return (
    <section data-testid="support-knowledge" className="border border-subtle rounded-2xl p-6 bg-surface/40 space-y-3">
      <h2 className="text-xl font-black uppercase tracking-wider text-ink-secondary">Known errors</h2>
      <div className="flex gap-2">
        <input aria-label="Search the known errors" value={q} onChange={e => setQ(e.target.value)}
          className="flex-1 bg-overlay border border-subtle rounded-lg p-2 text-sm text-ink-secondary" />
        <button type="button" onClick={search} data-testid="support-knowledge-search"
          className="px-4 py-2 rounded-lg bg-surface-raised text-ink-secondary text-sm font-bold">Search</button>
      </div>
      {said && <p data-testid="support-knowledge-said" className="text-ink-muted text-xs">{said}</p>}
      {rows && rows.length === 0 && <p data-testid="support-knowledge-none" className="text-ink-muted text-sm">No known error matches.</p>}
      {rows && rows.map(r => (
        <article key={r.id} data-testid="support-knowledge-record" className="border-t border-subtle pt-2 space-y-1">
          <p className="text-ink-secondary text-sm font-bold">{r.failure_class} on {r.service}</p>
          <p data-testid="support-knowledge-untrusted" className="text-warn text-xs">{r.untrusted_said}</p>
          <p className="text-ink-secondary text-sm whitespace-pre-wrap">{r.symptoms}</p>
          <p className="text-ink-secondary text-sm whitespace-pre-wrap">{r.procedure}</p>
          <p className="text-ink-muted text-xs">review by {r.review_date}</p>
        </article>
      ))}
    </section>
  );
};

export const Support: React.FC = () => {
  const [query, setQuery] = useState('');
  const [asking, setAsking] = useState(false);
  const [ans, setAns] = useState<AskResponse | null>(null);
  const [err, setErr] = useState('');
  const [sla, setSla] = useState<Sla | null>(null);
  const [slaErr, setSlaErr] = useState('');
  const [confirmed, setConfirmed] = useState<boolean | null>(null);
  const [sat, setSat] = useState<Satisfaction | null>(null);
  const [satErr, setSatErr] = useState('');
  const [rating, setRating] = useState<number | null>(null);
  const [ratingMsg, setRatingMsg] = useState('');
  const [tk, setTk] = useState<TicketsAnswer | null>(null);
  const [tkErr, setTkErr] = useState('');
  const [reopenWords, setReopenWords] = useState<Record<string, string>>({});
  const [reopenMsg, setReopenMsg] = useState<Record<string, string>>({});

  //  W2100 - the person's own tickets, newest first; a refusal is said with the server's reason
  const loadTickets = () => {
    axios.get<TicketsAnswer>('/api/v1/support/tickets', { validateStatus: () => true })
      .then(r => {
        if (r.status === 200 && r.data) { setTk(r.data); setTkErr(''); }
        else { setTk(null); setTkErr(`Your tickets could not be read (${said(r)}).`); }
      })
      .catch(() => { setTk(null); setTkErr('Your tickets could not be read — the support surface could not be reached.'); });
  };
  const reopen = (t: Ticket) => {
    const words = (reopenWords[t.ticket_id] ?? '').trim();
    if (!words) return;
    setReopenMsg(m => ({ ...m, [t.ticket_id]: '' }));
    axios.post('/api/v1/support/reopen', { ticket_id: t.ticket_id, words, expect: t.state }, { validateStatus: () => true })
      .then(r => {
        if (r.status === 200) {
          setReopenWords(w => ({ ...w, [t.ticket_id]: '' }));
          setReopenMsg(m => ({ ...m, [t.ticket_id]: 'Reopened with your words. Nobody is notified: it is recorded for the platform\'s operator to read.' }));
        } else setReopenMsg(m => ({ ...m, [t.ticket_id]: `Not reopened (${said(r)}).` }));
      })
      .catch(() => setReopenMsg(m => ({ ...m, [t.ticket_id]: 'Not reopened — the support surface could not be reached.' })))
      .finally(() => { loadTickets(); loadSla(); });
  };
  const staffing = tk?.staffing_sentence ?? ans?.staffing_sentence ?? NO_SUPPORT_TEAM;

  const loadSla = () => {
    axios.get<Sla>('/api/v1/support/sla', { validateStatus: () => true })
      .then(r => {
        if (r.status === 200 && r.data) { setSla(r.data); setSlaErr(''); }
        else { setSla(null); setSlaErr(`The support record is not reporting (${said(r)}).`); }
      })
      .catch(() => { setSla(null); setSlaErr('The support record could not be reached.'); });
  };
  const loadSat = () => {
    axios.get<Satisfaction>('/api/v1/support/satisfaction', { validateStatus: () => true })
      .then(r => {
        if (r.status === 200 && r.data) { setSat(r.data); setSatErr(''); }
        else { setSat(null); setSatErr(`The satisfaction record is not reporting (${said(r)}).`); }
      })
      .catch(() => { setSat(null); setSatErr('The satisfaction record could not be reached.'); });
  };
  useEffect(() => { loadSla(); loadSat(); loadTickets(); }, []);

  const rate = (n: number) => {
    setRating(n); setRatingMsg('');
    axios.post('/api/v1/support/satisfaction',
               { subject: 'the platform', rating: n }, { validateStatus: () => true })
      .then(r => {
        //  a refusal is shown AS a refusal. The store refuses rather than clamping, so a rejected
        //  rating must not leave the page looking as though something was recorded.
        if (r.status === 200) setRatingMsg('Recorded. Thank you — this is the only satisfaction signal this platform has.');
        else setRatingMsg(`Not recorded (${said(r)}).`);
      })
      .catch(() => setRatingMsg('Not recorded — the surface could not be reached.'))
      .finally(() => loadSat());
  };

  const ask = () => {
    if (!query.trim()) return;
    setAsking(true); setErr(''); setAns(null); setConfirmed(null);
    axios.post<AskResponse>('/api/v1/support/ask', { query }, { validateStatus: () => true })
      .then(r => {
        if (r.status === 200 && r.data) setAns(r.data);
        else setErr(`The support surface did not answer (${said(r)}). Nothing was recorded as an answer.`);
      })
      .catch(() => setErr('The support surface could not be reached. Nothing was recorded as an answer.'))
      .finally(() => { setAsking(false); loadSla(); loadTickets(); });
  };

  //  W995 - a refused confirmation was silent, and a server that could not be reached was not caught: the person said
  //  whether it resolved anything and nothing on the page said it was not recorded
  const [confirmErr, setConfirmErr] = useState('');
  const confirm = (resolved: boolean) => {
    if (!ans?.ticket_id) return;
    setConfirmErr('');
    axios.post('/api/v1/support/confirm',
      { ticket_id: ans.ticket_id, resolved, by: '' }, { validateStatus: () => true })
      .then(r => {
        if (r.status === 200) setConfirmed(resolved);
        else setConfirmErr(`What you said was not recorded (${said(r)}).`);
      })
      .catch(() => setConfirmErr('What you said was not recorded — the support surface could not be reached.'))
      .finally(() => { loadSla(); loadTickets(); });
  };

  const badge = ans ? provenanceBadge(ans.provenance.served_by, ans.provenance.is_external) : null;

  return (
    <div className="space-y-10">
      <header>
        <h1 className="text-5xl font-black tracking-tighter uppercase flex items-center gap-3">
          <LifeBuoy className="w-10 h-10 text-accent" /> Support
        </h1>
        <p className="text-ink-muted font-bold max-w-2xl leading-relaxed mt-2">
          Ask a technical question about this platform. Every answer says what served it and how long that
          took; whether it resolved anything is yours to say, not ours.
        </p>
      </header>

      <section className="space-y-3">
        <textarea
          value={query}
          onChange={e => setQuery(e.target.value)}
          rows={3}
          placeholder="What is going wrong?"
          className="w-full bg-surface/60 border border-subtle rounded-xl p-4 text-ink-secondary font-medium"
        />
        <SendOutside doors={['/api/v1/support/ask']} />
        <button
          type="button" onClick={ask} disabled={asking || !query.trim()}
          className="px-6 py-3 rounded-xl bg-accent/20 text-accent font-semibold disabled:opacity-40"
        >
          {asking ? 'Asking…' : 'Ask'}
        </button>
        {err && <div role="alert" className="text-danger font-bold">{err}</div>}
        {/* W2100 - who reads a ticket: nobody is notified, and the page says so before anyone asks */}
        <p data-testid="support-staffing" className="text-warn text-sm font-bold">{staffing}</p>
      </section>

      {/* WHERE HELP IS, and no ticket: there is no ledger line, no measured time and nothing to say was resolved. The card
          below read the ledger's sentence off an answer that has none, and the whole page fell to its error screen for
          the person who had just been shown the help (found on the served build, 27 December 2026). */}
      {ans && !ans.ticket_id && (
        <section data-testid="support-help-answer" className="space-y-4 border border-subtle rounded-2xl p-6 bg-surface/40">
          {ans.answer && <div className="text-ink-secondary leading-relaxed space-y-1"><RichText text={ans.answer} /></div>}
          <p className="text-ink-muted text-sm font-bold">No ticket was opened and nothing was sent to support.</p>
        </section>
      )}

      {ans?.ticket_id && (
        <section className="space-y-4 border border-subtle rounded-2xl p-6 bg-surface/40">
          {/* A failed call is a failure on screen. Rendering `answer ?? ''` would make it an empty answer. */}
          {ans.answered && ans.answer ? (
            // W1255 - the answer, rendered by the shared renderer: printed as it came, it reached the asker as raw markdown
            <div data-testid="support-answer" className="text-ink-secondary leading-relaxed space-y-1"><RichText text={ans.answer} /></div>
          ) : (
            <div role="alert" className="flex items-start gap-2 text-warn font-bold">
              <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
              <span>No answer was produced for this ticket. {ans.provenance.provenance_basis}</span>
            </div>
          )}

          {badge && (
            <div className="flex items-center gap-3 flex-wrap">
              <span className={`px-3 py-1 rounded-full text-xs font-black uppercase tracking-wider ${badge.cls}`}
                    title={badge.title}>{badge.label}</span>
              <span className="text-ink-muted text-xs font-bold">{ans.provenance.latency_ms} ms measured</span>
              {/* The backend's own sentence, not a second wording of it. Both branches of the append carry
                  a basis for exactly this reason: a page that paraphrases "appended" and "not appended"
                  itself is a second place the truth can drift, and the drift always favours the happy one.
                  It also matters here because the attestation is an UNSIGNED digest when no key is
                  configured, and only the backend knows which of those two it just produced. */}
              <span className="text-ink-muted text-xs font-bold">{ans.ledger?.basis}</span>
            </div>
          )}

          {ans.state_words && <p data-testid="support-answer-state" className="text-ink-muted text-xs font-bold uppercase tracking-wider">{ans.state_words}</p>}
          {/* RESOLVED IS ITS OWN STATE. Nothing above writes it. */}
          <div className="border-t border-subtle pt-4 space-y-3">
            <p className="text-ink-muted text-sm font-bold">{ans.next_step}</p>
            {confirmed === null ? (
              <>
                <p className="text-ink-muted text-xs font-bold italic">{ans.resolved_basis}</p>
                <div className="flex gap-3">
                  <button type="button" onClick={() => confirm(true)}
                          className="px-4 py-2 rounded-lg bg-ok/15 text-ok font-black text-sm uppercase flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4" /> This resolved it
                  </button>
                  <button type="button" onClick={() => confirm(false)}
                          className="px-4 py-2 rounded-lg bg-danger/15 text-danger font-black text-sm uppercase flex items-center gap-2">
                    <XCircle className="w-4 h-4" /> It did not
                  </button>
                </div>
                {confirmErr && <p role="alert" className="text-danger text-xs font-bold" data-testid="support-confirm-error">{confirmErr}</p>}
              </>
            ) : (
              <p className={`font-black text-sm uppercase ${confirmed ? 'text-ok' : 'text-danger'}`}>
                {confirmed ? 'Recorded as resolved — thank you.' : 'Recorded as unresolved. It stays open.'}
              </p>
            )}
          </div>
        </section>
      )}

      {/* G18 (W2113) - the known errors: active, in scope, read only when asked */}
      <KnowledgeSearch />

      {/* W2100 (P8.1) - the person's own tickets: each in its state's words, the moves it made, and a way back */}
      <section data-testid="support-tickets" className="border border-subtle rounded-2xl p-6 bg-surface/40 space-y-4">
        <h2 className="text-xl font-black uppercase tracking-wider flex items-center gap-2 text-ink-secondary">
          <LifeBuoy className="w-5 h-5" /> Your tickets
        </h2>
        {tkErr && <div role="alert" data-testid="support-tickets-error" className="text-danger font-bold">{tkErr}</div>}
        {!tkErr && !tk && <p className="text-ink-muted font-bold animate-pulse">Reading your tickets…</p>}
        {tk && (
          <>
            <p data-testid="support-tickets-listed" className="text-ink-muted text-xs font-bold">{tk.listed_basis}</p>
            <p className="text-ink-muted text-xs font-bold">{tk.unconfirmed_close_basis}</p>
            {tk.tickets.length === 0 && <p data-testid="support-tickets-none" className="text-ink-muted font-bold">You have no tickets.</p>}
            {tk.tickets.map(t => (
              <article key={t.ticket_id} data-testid="support-ticket" className="border-t border-subtle pt-4 space-y-2">
                <div className="flex items-center gap-3 flex-wrap">
                  <span data-testid="support-ticket-state" className="px-3 py-1 rounded-full text-xs font-black uppercase tracking-wider bg-surface-raised text-ink-secondary">{t.state_words ?? t.state}</span>
                  <span className="text-ink-muted text-xs font-bold">asked {when(t.created_at)}</span>
                </div>
                {t.query && <p className="text-ink-secondary font-medium">{t.query}</p>}
                {t.provenance_basis && <p className="text-ink-muted text-xs font-bold">{t.provenance_basis}</p>}
                {/* review 2 of A01 - a reopened ticket is not answered by anyone either: the sentence stands beside it too */}
                {(t.escalated || t.state === 'reopened') && (
                  <p data-testid="support-ticket-staffing" className="text-warn text-sm font-bold">{staffing}</p>
                )}
                {t.history.length > 0 && (
                  <ol className="text-ink-muted text-xs font-bold space-y-0.5">
                    {t.history_not_shown > 0 && <li>{t.history_not_shown} earlier move(s) not shown</li>}
                    {t.history.map((h, i) => (
                      <li key={i}>{when(h.at)}: {h.state.replace(/_/g, ' ')}{h.by ? ` (${h.by})` : ''}</li>
                    ))}
                  </ol>
                )}
                {t.messages.map((m, i) => (
                  <p key={i} className="text-ink-muted text-sm border-l-2 border-subtle pl-3">{m.words}</p>
                ))}
                {t.may_reopen && (
                  <div className="flex gap-2 items-start flex-wrap">
                    <textarea
                      aria-label={`What still fails (${t.ticket_id})`}
                      value={reopenWords[t.ticket_id] ?? ''}
                      onChange={e => { const v = e.target.value; setReopenWords(w => ({ ...w, [t.ticket_id]: v })); }}
                      rows={2} placeholder="What still fails?"
                      className="flex-1 min-w-[16rem] bg-surface/60 border border-subtle rounded-lg p-2 text-ink-secondary text-sm"
                    />
                    <button type="button" onClick={() => reopen(t)} disabled={!(reopenWords[t.ticket_id] ?? '').trim()}
                            className="px-4 py-2 rounded-lg bg-surface-raised text-ink-secondary font-black text-sm uppercase disabled:opacity-40">
                      Reopen
                    </button>
                  </div>
                )}
                {reopenMsg[t.ticket_id] && <p data-testid="support-reopen-result" className="text-ink-muted text-xs font-bold">{reopenMsg[t.ticket_id]}</p>}
              </article>
            ))}
            {tk.more_not_shown > 0 && <p className="text-ink-muted text-xs font-bold">{tk.more_not_shown} more not shown.</p>}
          </>
        )}
      </section>

      <section data-testid="support-satisfaction"
               className="border border-subtle rounded-2xl p-6 bg-surface/40 space-y-3">
        <h2 className="text-xl font-black uppercase tracking-wider flex items-center gap-2 text-ink-secondary">
          <LifeBuoy className="w-5 h-5" /> Satisfaction — what people actually said
        </h2>
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-ink-muted text-xs font-bold uppercase tracking-wider">rate this platform</span>
          {[1, 2, 3, 4, 5].map(n => (
            <button key={n} type="button" onClick={() => rate(n)} data-testid={`support-rate-${n}`}
              className={`w-9 h-9 rounded-lg border font-black tabular-nums transition-colors ${rating === n ? 'border-accent/60 bg-accent/10 text-accent' : 'border-subtle bg-overlay text-ink-muted hover:border-strong'}`}>
              {n}
            </button>
          ))}
        </div>
        {ratingMsg && <p data-testid="support-rating-result" className="text-ink-muted text-xs font-bold">{ratingMsg}</p>}
        {satErr && <div role="alert" className="text-danger font-bold">{satErr} No figure is shown.</div>}
        {!satErr && !sat && <p className="text-ink-muted font-bold animate-pulse">Reading the record…</p>}
        {sat && (
          <>
            {sat.state === 'not_measured' ? (
              /* NO NUMBER HERE, BY DESIGN — not a zero, not a one. Nobody has said anything, and that is
                 the absence of a signal rather than a low one. The backend's own sentence. */
              <p data-testid="support-satisfaction-not-measured"
                 className="text-warn font-bold leading-relaxed">{sat.basis}</p>
            ) : (
              <>
                <p data-testid="support-satisfaction-mean"
                   className="text-5xl font-black text-ok tabular-nums">
                  {sat.mean} <span className="text-ink-muted text-2xl">from {sat.count} rating(s)</span>
                </p>
                <p className="text-ink-muted font-bold text-sm leading-relaxed">{sat.basis}</p>
              </>
            )}
            <p data-testid="support-satisfaction-explicit-only"
               className="text-ink-muted text-xs font-bold leading-relaxed border-t border-subtle pt-3">
              {sat.method}
            </p>
          </>
        )}
      </section>

      <section className="border border-subtle rounded-2xl p-6 bg-surface/40 space-y-3">
        <h2 className="text-xl font-black uppercase tracking-wider flex items-center gap-2 text-ink-secondary">
          <FileText className="w-5 h-5" /> Resolution record
        </h2>
        {slaErr && <div role="alert" className="text-danger font-bold">{slaErr} No figure is shown.</div>}
        {!slaErr && !sla && <p className="text-ink-muted font-bold animate-pulse">Reading the record…</p>}
        {sla && (
          <>
            {sla.unreadable ? (
              <div role="alert" className="text-danger font-bold">{sla.basis}</div>
            ) : sla.rate === null ? (
              /* NO NUMBER HERE, BY DESIGN — not a zero, not a one. The backend's own sentence. */
              <p className="text-warn font-bold leading-relaxed">{sla.basis}</p>
            ) : (
              <>
                <p className="text-5xl font-black text-ok tabular-nums">
                  {sla.confirmed_resolved} <span className="text-ink-muted text-2xl">of</span>{' '}
                  {(sla.confirmed_resolved ?? 0) + (sla.confirmed_unresolved ?? 0)}
                </p>
                <p className="text-ink-muted font-bold text-sm leading-relaxed">{sla.basis}</p>
              </>
            )}
            <p className="text-ink-muted text-xs font-bold leading-relaxed border-t border-subtle pt-3">
              {sla.method}
            </p>
          </>
        )}
      </section>
      {/* W942 (P5.3) - claims that an output is wrong: OPEN until a person answers them */}
      <SupportClaims />
      {/* G176 (FU-3489) - a complaint about how a person's data is used has a page of its own, open to anyone */}
      <section className="border border-subtle rounded-2xl p-6 bg-surface/40 space-y-2">
        <h2 className="text-xl font-black uppercase tracking-wider text-ink-secondary">Your data</h2>
        <p className="text-sm"><DataComplaintLink to="/data-complaint" /></p>
        <p className="text-ink-muted text-sm">Anyone can use that page. You do not need an account.</p>
      </section>
      {/* W953 (P5.20 clause 6) - the one page of where help is: a qualified scholar, legal help, how to complain */}
      <WhereHelpIs />
      {/* G185 (FU-3514) - a barrier, or another format, told to the Owner without an account */}
      <p className="text-sm text-ink-secondary"><a href="/accessibility" className="text-accent underline">Is something hard to use, or do you need another format? Tell us</a></p>
      {/* G88 (FU-2941, P8.9) - the administrator's recovery actions, folded until opened */}
      <RecoveryActions />
    </div>
  );
};

export default Support;
