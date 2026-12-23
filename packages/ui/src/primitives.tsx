import React, { useId, useRef, useState } from 'react';

// Merged round G73 (FU-2912, P17.21) - THE PRIMITIVES A2UI'S CATALOGUE DRAWS THROUGH.
// Each A2UI component in scope (packages/ui/src/a2ui_rules.json, `primitive` packages/ui:<Export>) is drawn by one of
// these, from the design tokens only (docs/DESIGN_TOKENS.json's semantic names: text-ink, text-ink-muted, bg-surface,
// bg-surface-raised, border-subtle, border-strong ...), so light and dark read alike. They are plain, typed elements: no
// markup is drawn from a string, nothing is positioned over the page (no overlay, no fixed position), no outside
// address is loaded (an image is the caller's own file, with no referrer), and every interactive control is a native
// one keeping the global focus ring, at least 24 by 24 CSS pixels (WCAG 2.2 2.5.8: TARGET). A field takes its caption
// as a label tied to it by id. The pages may use them too; nothing here fetches, stores or decides anything.

/** every interactive control: at least 24 by 24 CSS pixels, and the global focus ring is never removed */
export const TARGET = 'min-h-[24px] min-w-[24px]';

export const TEXT_TONES = { body: 'text-ink', muted: 'text-ink-muted', secondary: 'text-ink-secondary' } as const;
export type TextTone = keyof typeof TEXT_TONES;
export const GAPS = { small: 'gap-2', medium: 'gap-4', large: 'gap-6' } as const;
export type Gap = keyof typeof GAPS;

type DataAttrs = { [key: `data-${string}`]: string | undefined };

export interface TextBlockProps extends DataAttrs {
  tone?: TextTone | (string & {});
  children?: React.ReactNode;
}
export const TextBlock = ({ tone = 'body', children, ...data }: TextBlockProps) => (
  <p {...data} className={`text-sm ${TEXT_TONES[tone as TextTone] ?? TEXT_TONES.body}`}>{children}</p>
);

export interface HeadingProps extends DataAttrs {
  level?: 2 | 3 | 4 | '2' | '3' | '4';
  children?: React.ReactNode;
}
export const Heading = ({ level = 3, children, ...data }: HeadingProps) => {
  const n = Number(level);
  const H = (`h${n === 2 || n === 4 ? n : 3}`) as 'h2' | 'h3' | 'h4';
  return <H {...data} className="text-lg font-bold text-ink">{children}</H>;
};

export interface PictureProps extends DataAttrs {
  /** the caller's own file (never an outside address) */
  file: string;
  alt: string;
}
export const Picture = ({ file, alt, ...data }: PictureProps) => (
  <img {...data} src={file} alt={alt} referrerPolicy="no-referrer" className="max-w-full h-auto" />
);

export interface ItemListProps extends DataAttrs {
  ordered?: boolean;
  items: React.ReactNode[];
}
export const ItemList = ({ ordered = false, items, ...data }: ItemListProps) => {
  const L = ordered ? 'ol' : 'ul';
  return (
    <L {...data} className={`${ordered ? 'list-decimal' : 'list-disc'} ps-5 space-y-1 text-ink`}>
      {items.map((it, i) => <li key={i}>{it}</li>)}
    </L>
  );
};

export interface PanelProps extends DataAttrs {
  title?: React.ReactNode;
  children?: React.ReactNode;
}
export const Panel = ({ title, children, ...data }: PanelProps) => (
  <section {...data} className="rounded-xl bg-surface-raised p-4 space-y-2 text-ink">
    {title !== undefined && <h3 className="text-base font-bold text-ink">{title}</h3>}
    {children}
  </section>
);

export interface StackProps extends DataAttrs {
  gap?: Gap | (string & {});
  children?: React.ReactNode;
}
export const Row = ({ gap = 'small', children, ...data }: StackProps) => (
  <div {...data} className={`flex flex-row flex-wrap items-center ${GAPS[gap as Gap] ?? GAPS.small}`}>{children}</div>
);
export const Column = ({ gap = 'medium', children, ...data }: StackProps) => (
  <div {...data} className={`flex flex-col ${GAPS[gap as Gap] ?? GAPS.medium}`}>{children}</div>
);

export interface TabPanelProps {
  id: string;
  labelledBy: string;
  hidden: boolean;
  children?: React.ReactNode;
}
export const TabPanel = ({ id, labelledBy, hidden, children }: TabPanelProps) => (
  <div role="tabpanel" id={id} aria-labelledby={labelledBy} hidden={hidden} className="space-y-2">{children}</div>
);

export interface TabItem {
  key: string;
  title: React.ReactNode;
  body: React.ReactNode;
}
export interface TabsProps extends DataAttrs {
  tabs: TabItem[];
  dir?: 'ltr' | 'rtl';
  /** marks each tab control (the surface's control census) */
  control?: string;
}
/** the ARIA tabs pattern: arrows move (mirrored right to left), Home and End jump; one tab in the tab order */
export const Tabs = ({ tabs, dir = 'ltr', control, ...data }: TabsProps) => {
  const [at, setAt] = useState(0);
  const base = useId();
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const move = (e: React.KeyboardEvent, i: number) => {
    const forward = dir === 'rtl' ? 'ArrowLeft' : 'ArrowRight';
    const back = dir === 'rtl' ? 'ArrowRight' : 'ArrowLeft';
    let n = i;
    if (e.key === forward) n = (i + 1) % tabs.length;
    else if (e.key === back) n = (i - 1 + tabs.length) % tabs.length;
    else if (e.key === 'Home') n = 0;
    else if (e.key === 'End') n = tabs.length - 1;
    else return;
    e.preventDefault();
    setAt(n);
    refs.current[n]?.focus();
  };
  return (
    <div {...data} className="space-y-3">
      <div role="tablist" className="flex flex-wrap gap-2 border-b border-subtle">
        {tabs.map((t, i) => (
          <button key={t.key} type="button" role="tab" id={`${base}-${t.key}`} aria-selected={i === at}
            aria-controls={`${base}-${t.key}-panel`} tabIndex={i === at ? 0 : -1}
            ref={el => { refs.current[i] = el; }} onClick={() => setAt(i)} onKeyDown={e => move(e, i)}
            data-a2ui-control={control}
            className={`${TARGET} px-3 py-1 text-sm font-semibold ${i === at ? 'text-ink border-b-2 border-strong' : 'text-ink-muted'}`}>
            {t.title}
          </button>
        ))}
      </div>
      {tabs.map((t, i) => (
        <TabPanel key={t.key} id={`${base}-${t.key}-panel`} labelledBy={`${base}-${t.key}`} hidden={i !== at}>
          {t.body}
        </TabPanel>
      ))}
    </div>
  );
};

const FIELD = `${TARGET} rounded-lg border border-strong bg-surface-raised px-3 py-1 text-sm text-ink`;

export interface TextFieldProps extends DataAttrs {
  caption: React.ReactNode;
  name: string;
  defaultValue?: string;
  multiline?: boolean;
  control?: string;
}
export const TextField = ({ caption, name, defaultValue = '', multiline = false, control, ...data }: TextFieldProps) => {
  const id = useId();
  const Field = multiline ? 'textarea' : 'input';
  return (
    <div {...data} className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm text-ink-secondary">{caption}</label>
      <Field id={id} name={name} defaultValue={defaultValue} data-a2ui-control={control} className={FIELD} />
    </div>
  );
};

export interface CheckBoxProps extends DataAttrs {
  caption: React.ReactNode;
  name: string;
  defaultChecked?: boolean;
  control?: string;
}
export const CheckBox = ({ caption, name, defaultChecked = false, control, ...data }: CheckBoxProps) => {
  const id = useId();
  return (
    <div {...data} className="flex items-center gap-2">
      <input id={id} type="checkbox" name={name} defaultChecked={defaultChecked} data-a2ui-control={control}
        className={`${TARGET} border border-strong`} />
      <label htmlFor={id} className="text-sm text-ink">{caption}</label>
    </div>
  );
};

export interface SelectFieldProps extends DataAttrs {
  caption: React.ReactNode;
  name: string;
  options: string[];
  control?: string;
}
export const SelectField = ({ caption, name, options, control, ...data }: SelectFieldProps) => {
  const id = useId();
  return (
    <div {...data} className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm text-ink-secondary">{caption}</label>
      <select id={id} name={name} data-a2ui-control={control} className={FIELD}>
        {options.map((o, i) => <option key={i} value={o}>{o}</option>)}
      </select>
    </div>
  );
};

export interface DateFieldProps extends DataAttrs {
  caption: React.ReactNode;
  name: string;
  control?: string;
}
export const DateField = ({ caption, name, control, ...data }: DateFieldProps) => {
  const id = useId();
  return (
    <div {...data} className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm text-ink-secondary">{caption}</label>
      <input id={id} type="date" name={name} data-a2ui-control={control} className={FIELD} />
    </div>
  );
};

export const Divider = (data: DataAttrs) => <hr {...data} className="border-subtle" />;
