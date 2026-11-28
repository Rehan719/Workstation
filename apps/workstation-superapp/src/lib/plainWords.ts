// W1257 - PLAIN WORDS FOR THE TECHNICAL LABELS A NEWCOMER MEETS (the Owner's acceptance of 2026-11-22: "a plain-language
// view: a details toggle hides the technical labels"). The Owner's live test of 2026-11-27 met, among others, the six
// cognitive lens names shown bare as headings ("## INKASHAF", "## SAMAJH") and the quality bar as "§10 BAR: 0 MEASURED
// · 1 ATTESTED ...". This module says each in plain words; components/TechnicalDetails.tsx keeps the technical label
// behind "Show technical details". Nothing here reads or writes anything.

// The six lenses the cognitive prompt is headed by (agentic_core/api/cognitive.py and intelligence.py name what each
// is for). A gloss says what the section is about in everyday words; the lens's own name is the technical label.
export const LENS_GLOSS: Readonly<Record<string, string>> = {
  inkashaf: 'Discovery: patterns and connections',
  samajh: 'Understanding: what the problem really is',
  soch: 'Reflection: other ways to see it',
  aqal: 'Reasoning: a logical plan',
  hoshiyari: 'Awareness: risks and blind spots',
  iman: 'Values: what is right to do',
};

const LENS_HEADING = /^(inkashaf|samajh|soch|aqal|hoshiyari|iman)(?:\s*\([^()]*\))?\s*:?$/i;

/** The lens a heading names, when the heading is a lens name alone (with or without its description in brackets). */
export function lensOf(heading: string): string | null {
  const m = LENS_HEADING.exec((heading ?? '').trim());
  return m ? m[1].toLowerCase() : null;
}

/** The figures of a delivery's quality bar, as the quality record gives them (agentic_core/vbs/quality.py). */
export type QualityBar = { measured?: number | null; attested?: number | null; total?: number | null } | null | undefined;

/** The quality bar in plain words, or '' when the record carries no count. Its three figures add up to the bar. */
export function qualityBarPlain(bar: QualityBar): string {
  if (!bar || typeof bar.measured !== 'number') return '';
  const total = typeof bar.total === 'number' ? bar.total : 16;
  const attested = typeof bar.attested === 'number' ? bar.attested : 0;
  const unchecked = Math.max(0, total - bar.measured - attested);
  const rests = attested === 0 ? 'none rests' : attested === 1 ? '1 rests' : `${attested} rest`;
  const left = unchecked === 0 ? 'none was' : unchecked === 1 ? '1 was' : `${unchecked} were`;
  return `Quality: the platform itself checked ${bar.measured} of the ${total} quality points; ${rests} only on what the `
    + `run reported about itself; ${left} not checked. Turn on "Show technical details" at the top of the page to see `
    + 'the quality record\'s own figures.';
}
