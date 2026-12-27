//  G174 (FU-3016) - NIDIRECT'S STEPS, FOR NORTHERN IRELAND ONLY, drawn in a block of their own and never among England's
//  steps or numbers, under a heading that names Northern Ireland. G174 review 1 - a person in danger opens nothing: the 999
//  line first and whose words it is, the nations the block is not for, and whom to call are drawn open; only when there is
//  more is the copied text, whole and in the page's own order, folded under its own line. Then the attribution, address and
//  dates, open. The text is drawn as it was copied: a heading's stars and an address's angle brackets are the only marks not shown.
import React from 'react';

type Source = { read: boolean; name?: string; checked: string };
export type NorthernIreland = {
  nation: string; heading: string; not_for: string; first: { text: string; whose: string; said: string };
  open_text: string | null; whole_said: string; page: string; title: string | null; modified: string | null; text: string | null; not_shown: string | null;
  licence: string | null; sources: Source[];
};

const LINK = /<(https:\/\/[^\s<>]+)>/;
//  the words as typed, each address a link that shows the address itself
export const withLinks = (line: string): React.ReactNode[] => line.split(LINK).map((part, i) => (i % 2
  ? <a key={i} href={part} target="_blank" rel="noreferrer" className="underline text-info break-all">{part}</a>
  : <React.Fragment key={i}>{part}</React.Fragment>));

const cells = (row: string) => row.slice(1, -1).split('|').map(c => c.trim());

const Block: React.FC<{ part: string }> = ({ part }) => {
  const lines = part.split('\n');
  const heading = /^\*\*(.+)\*\*$/.exec(part);
  if (heading) return <p className="font-bold text-ink">{heading[1]}</p>;
  if (lines.every(l => l.startsWith('- '))) {
    return <ul className="list-disc ml-5 space-y-0.5">{lines.map((l, i) => <li key={i}>{withLinks(l.slice(2))}</li>)}</ul>;
  }
  if (lines.length > 2 && lines.every(l => l.startsWith('|') && l.endsWith('|'))) {
    return (
      <div className="overflow-x-auto">
        <table className="text-left border-collapse">
          <thead><tr>{cells(lines[0]).map((c, i) => <th key={i} scope="col" className="p-1 border border-subtle text-ink">{c}</th>)}</tr></thead>
          <tbody>{lines.slice(2).map((l, n) => (
            <tr key={n}>{cells(l).map((c, i) => <td key={i} className="p-1 border border-subtle align-top">{c}</td>)}</tr>
          ))}</tbody>
        </table>
      </div>
    );
  }
  return <p>{withLinks(part)}</p>;
};

const Copied: React.FC<{ text: string }> = ({ text }) => (
  <div className="space-y-2">{text.split('\n\n').map((part, i) => <Block key={i} part={part} />)}</div>
);

//  G174 review 1 - what is said when the answer does not carry it: never an empty block, and 999 whatever is missing
export const DANGER_LINE = 'If anyone is in immediate danger, call 999 now.';
export const STEPS_NOT_SHOWN = "nidirect's steps cannot be shown here now.";

export default function NidirectSteps({ block }: { block: NorthernIreland }) {
  const { text } = block;
  const folded = text && block.open_text && block.open_text !== text;
  return (
    <section data-testid="ni-steps" data-nation={block.nation} aria-label={block.heading}
      className="mt-2 rounded-lg border border-subtle p-3 text-xs text-ink-secondary space-y-2">
      <p data-testid="ni-heading" className="font-semibold text-ink">{block.heading}</p>
      <div>
        <p data-testid="ni-first" className="text-sm font-bold text-danger">{block.first?.text || DANGER_LINE}</p>
        {block.first?.said && <p data-testid="ni-first-said" className="text-ink-muted">({block.first.said})</p>}
      </div>
      <p data-testid="ni-not-for" className="font-semibold text-warn">{block.not_for}</p>
      {!text && <p data-testid="ni-not-shown" className="text-warn">{block.not_shown || STEPS_NOT_SHOWN}</p>}
      {folded && <div data-testid="ni-open"><Copied text={block.open_text as string} /></div>}
      {text && !folded && <div data-testid="ni-text"><Copied text={text} /></div>}
      {folded && (
        <details data-testid="ni-whole">
          <summary className="cursor-pointer font-semibold text-ink">{block.whole_said}</summary>
          <div data-testid="ni-text" className="mt-2"><Copied text={text as string} /></div>
        </details>
      )}
      <p data-testid="ni-page" className="text-ink-muted">
        {block.title ? `${block.title}, ` : ''}<a href={block.page} target="_blank" rel="noreferrer" className="underline text-info break-all">{block.page}</a>
        {block.modified ? `, changed by nidirect on ${block.modified}` : ''}; {(block.sources || []).map(s => s.checked).join('; ') || 'NOT CHECKED'}.
      </p>
      {block.licence && <p data-testid="ni-licence" className="text-ink-muted">{withLinks(block.licence)}</p>}
    </section>
  );
}
