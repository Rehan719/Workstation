//  G174 (FU-3016) - NIDIRECT'S STEPS, FOR NORTHERN IRELAND ONLY, drawn in a block of their own and never among England's
//  steps or numbers. The block is closed until a person opens it by the line that names Northern Ireland, so a person
//  elsewhere is not shown its numbers as theirs. Inside: the nations it is not for, the 999 line first and whose words it
//  is, the copied text whole and in the page's own order, then its attribution, address and dates. The text is drawn as
//  it was copied: a heading's stars and an address's angle brackets are the only marks not shown.
import React from 'react';

type Source = { read: boolean; name?: string; checked: string };
export type NorthernIreland = {
  nation: string; heading: string; not_for: string; first: { text: string; whose: string; said: string };
  page: string; title: string | null; modified: string | null; text: string | null; not_shown: string | null;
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

export default function NidirectSteps({ block }: { block: NorthernIreland }) {
  return (
    <details data-testid="ni-steps" data-nation={block.nation} className="mt-2 rounded-lg border border-subtle p-3 text-xs text-ink-secondary">
      <summary data-testid="ni-heading" className="cursor-pointer font-semibold text-ink">{block.heading}</summary>
      <div className="mt-2 space-y-2">
        <p data-testid="ni-not-for" className="font-semibold text-warn">{block.not_for}</p>
        <div>
          <p data-testid="ni-first" className="text-sm font-bold text-danger">{block.first.text}</p>
          <p data-testid="ni-first-said" className="text-ink-muted">({block.first.said})</p>
        </div>
        {block.text
          ? <div data-testid="ni-text" className="space-y-2">{block.text.split('\n\n').map((part, i) => <Block key={i} part={part} />)}</div>
          : <p data-testid="ni-not-shown" className="text-warn">{block.not_shown}</p>}
        <p data-testid="ni-page" className="text-ink-muted">
          {block.title ? `${block.title}, ` : ''}<a href={block.page} target="_blank" rel="noreferrer" className="underline text-info break-all">{block.page}</a>
          {block.modified ? `, changed by nidirect on ${block.modified}` : ''}; {block.sources.map(s => s.checked).join('; ')}.
        </p>
        {block.licence && <p data-testid="ni-licence" className="text-ink-muted">{withLinks(block.licence)}</p>}
      </div>
    </details>
  );
}
