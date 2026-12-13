import React from 'react';

// W1256 - A VALUE OF ANY SHAPE, SAID SO A PERSON CAN READ IT. The organism's Anatomy tab printed each setting with
// String(), and a setting that holds settings of its own (domains.religion = { enabled, priority }, and science and
// education beside it) read "domains.religion = [object Object]". A plain value is said as itself; a list as its
// items; a record as one line per name, nested as deep as it goes. React elements only: no raw HTML is set.

export type PlainValue = string | number | boolean | bigint | null | undefined;

export const isPlainValue = (v: unknown): v is PlainValue =>
  v === null || v === undefined || ['string', 'number', 'boolean', 'bigint'].includes(typeof v);

/** One line of text for a value of any shape, for where it must sit inside a sentence, a title or a field. */
export function valueText(v: unknown): string {
  if (v === null || v === undefined) return 'not set';
  if (typeof v === 'string') return v;
  if (typeof v === 'number' || typeof v === 'boolean' || typeof v === 'bigint') return String(v);
  const inner = (x: unknown) => (isPlainValue(x) ? valueText(x) : `(${valueText(x)})`);
  if (Array.isArray(v)) return v.length ? v.map(inner).join(', ') : 'none';
  if (typeof v === 'object') {
    const entries = Object.entries(v as Record<string, unknown>);
    return entries.length ? entries.map(([k, x]) => `${k}: ${inner(x)}`).join('; ') : 'nothing set';
  }
  return 'a value that cannot be shown';
}

/** A value of any shape as nested lists: a record's names each with its value, a list's items in order. */
export const ValueView: React.FC<{ value: unknown; depth?: number }> = ({ value, depth = 0 }) => {
  if (isPlainValue(value)) return <span>{value === '' ? 'empty' : valueText(value)}</span>;
  const list = Array.isArray(value);
  const entries: [string, unknown][] = list
    ? (value as unknown[]).map((x, i) => [String(i), x])
    : Object.entries(value as Record<string, unknown>);
  if (entries.length === 0) return <span>{list ? 'none' : 'nothing set'}</span>;
  if (depth >= 6) return <span>{valueText(value)}</span>;
  return (
    <ul data-testid="value-list" className="pl-3 space-y-0.5 list-none">
      {entries.map(([k, x]) => (
        <li key={k}>
          {!list && <span className="text-ink-muted">{k}: </span>}
          <ValueView value={x} depth={depth + 1} />
        </li>
      ))}
    </ul>
  );
};
