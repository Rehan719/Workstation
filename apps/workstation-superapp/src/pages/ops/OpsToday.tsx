// W2105 (P8.6; merged round A03) - THE "TODAY" PANEL at the top of the Operations page: the latest morning brief, for an
// administrator only (agentic_core/ops/brief.py; GET /api/v1/ops/brief/latest).
//
// Each section is the server's: its title, its lines and its words. Every line names its record; a line with a link
// is a link, and a line whose record was not found again is said as such, with no text. The panel composes nothing:
// no score, no traffic light, no percent, no recommendation of its own, and it has no control - links only. A session
// that is not an administrator's (or not known to be one) is shown nothing and reads nothing.
import React, { useEffect, useState } from 'react';
import { HoldMark } from '../../components/HoldMark';   // G81 - this section names its hold

import { apiJson, errorMessage } from '../../lib/api';
import { whoami } from '../../lib/auth';
import { seesAdminPages } from '../../lib/roles';

export const BRIEF_LATEST = '/api/v1/ops/brief/latest';
export const SECTION_ORDER = ['what_broke', 'what_ats_did', 'waiting_for_owner', 'not_seen', 'mode', 'budgets',
  'support', 'counted_apart'] as const;

export interface BriefLine {
  text?: string; record_kind: string; record_id: string; link?: string | null; refused?: string;
}
export interface BriefSection { title: string; lines: BriefLine[]; said?: string | null; built?: boolean }
export interface Brief {
  day: string; window: { from: string; to: string }; set_time?: string; day_basis?: string;
  sections: Record<string, BriefSection>; written_at?: string; basis?: string;
}

const Line: React.FC<{ line: BriefLine }> = ({ line }) => {
  if (line.refused) {
    return (
      <li data-testid="ops-today-refused" className="text-xs text-warn">
        {line.refused} ({line.record_kind} {line.record_id})
      </li>
    );
  }
  return (
    <li data-testid="ops-today-line" data-record={`${line.record_kind}:${line.record_id}`} className="text-xs text-ink">
      {line.link
        ? <a href={line.link} className="underline decoration-slate-600 hover:text-highlight">{line.text}</a>
        : <span>{line.text} <span className="text-xs text-ink-muted">({line.record_kind} {line.record_id})</span></span>}
    </li>
  );
};

export const OpsToday: React.FC = () => {
  const [admin, setAdmin] = useState<boolean | null>(null);
  const [brief, setBrief] = useState<Brief | null>(null);
  const [said, setSaid] = useState('');

  useEffect(() => {
    let live = true;
    whoami().then(w => { if (live) setAdmin(seesAdminPages(w)); }).catch(() => { if (live) setAdmin(false); });
    return () => { live = false; };
  }, []);

  useEffect(() => {
    if (!admin) return;
    let live = true;
    apiJson(BRIEF_LATEST)
      .then(b => {
        if (!live) return;
        const got = b && typeof b === 'object' && 'sections' in b ? (b as Brief) : null;
        setBrief(got);
        //  no brief written yet: the server's own sentence (GET answers 200 with brief null)
        if (!got && b && typeof b === 'object' && typeof (b as { said?: unknown }).said === 'string') setSaid((b as { said: string }).said);
      })
      .catch(e => { if (live) setSaid(errorMessage(e)); });
    return () => { live = false; };
  }, [admin]);

  if (!admin) return null;

  return (
    <section data-testid="ops-today" className="p-4 rounded-2xl bg-surface border border-subtle space-y-3">
      <HoldMark id="H39 H40" />
      <h2 className="text-xs font-black uppercase tracking-[0.3em] text-ink-muted">
        Today{brief ? ` - the morning brief for ${brief.day}` : ''}
      </h2>
      {!brief && (
        <p data-testid="ops-today-none" className="text-xs text-ink-muted">
          {said ? `No morning brief to show: ${said}` : 'Reading the latest morning brief…'}
        </p>
      )}
      {brief && (
        //  a literal id for the drawn brief, so a rendered test waits on an id the census can read (PR 476)
        <div data-testid="ops-today-brief" className="space-y-3">
          <p className="text-xs text-ink-muted">
            From {brief.window.from} to {brief.window.to}{brief.day_basis ? `; ${brief.day_basis}` : ''}
          </p>
          {SECTION_ORDER.filter(k => brief.sections[k]).map(k => {
            const s = brief.sections[k];
            return (
              <div key={k} data-testid={`ops-today-${k}`} className="space-y-1">
                <h3 className="text-xs font-semibold text-ink-muted">{s.title}</h3>
                {s.said && <p className="text-xs text-ink-muted">{s.said}</p>}
                {s.lines.length > 0 && <ul className="space-y-0.5">{s.lines.map((l, i) => <Line key={i} line={l} />)}</ul>}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
};
