import React, { useEffect, useId, useLayoutEffect, useRef } from 'react';
import { X } from 'lucide-react';
import { useT } from '../../lib/i18n';

// W2405 (merged round D03, P11.9) - DIALOGS, DRAWERS AND SHEETS TRAP AND RETURN FOCUS, ON THE NATIVE <dialog>. The
// palette, the header's assistant, the phone's menu drawer and its Output sheet were divs fixed over the page: focus
// stayed behind them, Tab walked out of them and nothing gave focus back. Each is now this one component:
//  - a native <dialog> opened with showModal() (the page behind is inert in the browser; where showModal is missing, as
//    in jsdom, the dialog is opened by its attribute and the trap below still holds); aria-modal and labelled by its title;
//  - focus moves to initialFocusRef, or to a field the content focuses itself, or to the first control inside;
//  - Tab and Shift+Tab cycle inside it; Escape and the close button call onClose; only the topmost of stacked dialogs
//    answers a key (a dialog opened over another traps; the first resumes when it closes);
//  - on close, focus goes back to the element that had it when the dialog opened;
//  - a click on the backdrop closes a drawer or a sheet, never a 'dialog' (a dialog may hold a draft, and a stray click
//    does not lose it);
//  - the page behind does not scroll while it is open (index.css .ws-dialog-open); nothing slides (no motion).
// Review 1 of D03 (2026-12-06): two choices a host may make, each said where it is used:
//  - dismissOnShade: a 'dialog' that holds nothing a stray click could lose (the palette: a filter of page names, a
//    light menu) may close on its shade as a drawer does; a plain 'dialog' never does;
//  - modal={false}: a panel that sits beside what the person is doing (the phone's Output sheet, above the footer's
//    composer) is opened with show(), not showModal(): the page stays usable, no shade, Tab is not held, the page
//    scrolls; Escape inside it still closes it, and focus goes back to its opener only if focus was inside it.
// G79 (FU-3029, P11.9: "tab never leaves an open dialog") - holdTab: a non-modal panel that is still a dialog keeps Tab
//    inside it while focus is inside it (Tab and Shift+Tab cycle its own controls, wrapping at either end); focus is
//    moved in when it opens. The page stays usable by pointer and touch (nothing is inert, no shade): a tap on the
//    composer below moves focus out, and from there Tab walks the page as it always did.
// A drawer's edge is logical: 'drawer-start' opens at the reading start (left; right when the document is dir=rtl).
// No dialog library: the browsers the smoke drives support <dialog> (S/design_census.md A11).

export type DialogVariant = 'dialog' | 'drawer-start' | 'drawer-end' | 'sheet-bottom';

export interface DialogProps {
  open: boolean;
  onClose: () => void;
  /** the dialog's name, said by a screen reader when it opens */
  title: string;
  variant?: DialogVariant;
  initialFocusRef?: React.RefObject<HTMLElement | null>;
  /** the title is said to assistive technology but not drawn (the content names itself) */
  hideTitle?: boolean;
  /** the close button's label (default: the interface language's "Close") */
  closeLabel?: string;
  /** the panel's own size, place and colours */
  panelClassName?: string;
  /** a 'dialog' that holds no draft (a light menu) closes on its shade too; drawers and sheets always do */
  dismissOnShade?: boolean;
  /** false: a non-modal panel (show(), no shade, Tab not held, the page usable); placed by frameClassName */
  modal?: boolean;
  /** where a non-modal panel sits on the page (fixed: e.g. 'inset-x-0 top-1/4 bottom-24') */
  frameClassName?: string;
  /** G79 (FU-3029): a non-modal panel moves focus in when it opens and keeps Tab inside while focus is inside it */
  holdTab?: boolean;
  children?: React.ReactNode;
  'data-testid'?: string;
}

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), '
  + 'textarea:not([disabled]), [tabindex]:not([tabindex="-1"]), [contenteditable="true"]';

/** the open dialogs, the topmost last: only it answers Tab and Escape */
const stack: HTMLDialogElement[] = [];

function focusables(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(el => !el.closest('[inert]'));
}

/** every Tab is moved here, in the dialog's own order, wrapping at either end: focus never leaves it */
function cycle(el: HTMLElement, e: React.KeyboardEvent<HTMLElement>) {
  e.preventDefault();
  const list = focusables(el);
  if (list.length === 0) return;
  const at = list.indexOf(document.activeElement as HTMLElement);
  const next = at < 0 ? (e.shiftKey ? list.length - 1 : 0) : (at + (e.shiftKey ? -1 : 1) + list.length) % list.length;
  list[next].focus();
}

/** the physical edge a variant opens at, read from the document's direction when it opens */
export function edgeOf(variant: DialogVariant): 'left' | 'right' | 'bottom' | 'centre' {
  const rtl = typeof document !== 'undefined' && document.documentElement.getAttribute('dir') === 'rtl';
  if (variant === 'drawer-start') return rtl ? 'right' : 'left';
  if (variant === 'drawer-end') return rtl ? 'left' : 'right';
  return variant === 'sheet-bottom' ? 'bottom' : 'centre';
}

const PANEL: Record<ReturnType<typeof edgeOf>, string> = {
  left: 'absolute inset-y-0 left-0 h-full',
  right: 'absolute inset-y-0 right-0 h-full',
  bottom: 'absolute inset-x-0 bottom-0',
  centre: 'relative mx-auto',
};

export const Dialog: React.FC<DialogProps> = ({
  open, onClose, title, variant = 'dialog', initialFocusRef, hideTitle = false, closeLabel, panelClassName = '',
  dismissOnShade, modal = true, frameClassName = '', holdTab = false, children, ...rest
}) => {
  const shadeCloses = dismissOnShade ?? variant !== 'dialog';
  const { t } = useT();
  const titleId = useId();
  const ref = useRef<HTMLDialogElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  //  the element focused when the dialog opened, taken as it renders open (a field inside may take focus as it mounts)
  const opener = useRef<Element | null>(null);
  const wasOpen = useRef(false);
  if (open && !wasOpen.current && typeof document !== 'undefined') opener.current = document.activeElement;
  wasOpen.current = open;

  useLayoutEffect(() => {
    const el = ref.current;
    if (!open || !el) return undefined;
    const back = opener.current;
    if (!modal) {
      //  a non-modal panel: shown beside the page, focus left where the person put it
      if (typeof el.show === 'function') { if (!el.open) el.show(); } else el.setAttribute('open', '');
      stack.push(el);
      //  G79 (FU-3029) - a panel that holds Tab takes focus as it opens (its first control, else the panel itself)
      if (holdTab) (focusables(el)[0] ?? el).focus();
      return () => {
        const at = stack.indexOf(el);
        if (at >= 0) stack.splice(at, 1);
        const had = document.activeElement === document.body || document.activeElement === null || el.contains(document.activeElement);
        if (typeof el.close === 'function' && el.open) el.close();
        else el.removeAttribute('open');
        if (had && back instanceof HTMLElement && back.isConnected && back !== document.body) back.focus();
      };
    }
    if (typeof el.showModal === 'function') {
      if (!el.open) el.showModal();
    } else {
      el.setAttribute('open', '');
    }
    stack.push(el);
    document.body.classList.add('ws-dialog-open');
    const focusNow = () => {
      //  a control the content focused as it mounted is kept; anything else the browser's own dialog focusing steps
      //  chose (a wrapper with tabindex=-1: the palette's cmdk root, found in Chromium by review 1 of D03) is not
      const now = document.activeElement;
      if (now instanceof HTMLElement && now !== el && el.contains(now) && now.matches(FOCUSABLE)) return;
      const first = initialFocusRef?.current ?? focusables(el)[0];
      (first ?? el).focus();
    };
    focusNow();
    return () => {
      const at = stack.indexOf(el);
      if (at >= 0) stack.splice(at, 1);
      if (stack.length === 0) document.body.classList.remove('ws-dialog-open');
      if (typeof el.close === 'function' && el.open) el.close();
      else el.removeAttribute('open');
      if (back instanceof HTMLElement && back.isConnected && back !== document.body) back.focus();
    };
  }, [open, initialFocusRef, modal, holdTab]);

  //  a <dialog> may be given focus as a whole when it opens empty; its content is what is focused
  useEffect(() => {
    if (!open || !modal) return;
    const el = ref.current;
    if (el && document.activeElement === el) focusables(el)[0]?.focus();
  }, [open]);

  if (!open) return null;

  const edge = edgeOf(variant);
  const onKeyDown = (e: React.KeyboardEvent<HTMLDialogElement>) => {
    const el = ref.current;
    if (!el || stack[stack.length - 1] !== el) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      closeRef.current();
      return;
    }
    //  G79 (FU-3029) - a non-modal panel that holds Tab: the key reaches here only while focus is inside it
    if (e.key === 'Tab' && !modal && holdTab) { cycle(el, e); return; }
    if (e.key !== 'Tab' || !modal) return;
    cycle(el, e);
  };

  if (!modal) {
    return (
      <dialog
        ref={ref}
        aria-labelledby={titleId}
        data-variant={variant}
        data-edge={edge}
        data-modal="false"
        data-holds-tab={holdTab ? 'true' : undefined}
        tabIndex={holdTab ? -1 : undefined}
        onKeyDown={onKeyDown}
        className={`fixed z-40 m-0 max-h-none max-w-none border-0 bg-transparent p-0 text-ink ${frameClassName}`.trim()}
      >
        <div data-testid={rest['data-testid']} className={`flex h-full w-full flex-col overflow-hidden ${panelClassName}`.trim()}>
          <div className={hideTitle ? 'sr-only' : 'flex shrink-0 items-center justify-between gap-3 border-b border-subtle px-6 py-4'}>
            <h2 id={titleId} className="text-sm font-semibold text-accent">{title}</h2>
            {!hideTitle && (
              <button type="button" onClick={() => closeRef.current()} aria-label={closeLabel ?? t('dialog.close', 'Close')}
                      title={closeLabel ?? t('dialog.close', 'Close')} className="rounded-md p-1 text-ink-muted hover:text-ink">
                <X size={16} aria-hidden="true" />
              </button>
            )}
          </div>
          {children}
        </div>
      </dialog>
    );
  }

  return (
    <dialog
      ref={ref}
      aria-modal="true"
      aria-labelledby={titleId}
      data-variant={variant}
      data-edge={edge}
      onKeyDown={onKeyDown}
      //  the browser's own Escape (its cancel event): the dialog closes through its owner, never by itself
      onCancel={e => { e.preventDefault(); if (stack[stack.length - 1] === ref.current) closeRef.current(); }}
      className="fixed inset-0 z-50 m-0 h-full max-h-none w-full max-w-none border-0 bg-transparent p-0 text-ink backdrop:bg-transparent"
    >
      <div
        data-testid="dialog-backdrop"
        aria-hidden="true"
        className="absolute inset-0 bg-black/60"
        onMouseDown={() => { if (shadeCloses) closeRef.current(); }}
      />
      <div data-testid={rest['data-testid']}
           className={`${PANEL[edge]} flex flex-col overflow-hidden ${variant === 'dialog' ? 'mt-24' : ''} ${panelClassName}`.trim()}>
        <div className={hideTitle ? 'sr-only' : 'flex shrink-0 items-center justify-between gap-3 border-b border-subtle px-6 py-4'}>
          <h2 id={titleId} className="text-sm font-semibold text-accent">{title}</h2>
          {!hideTitle && (
            <button type="button" onClick={() => closeRef.current()} aria-label={closeLabel ?? t('dialog.close', 'Close')}
                    title={closeLabel ?? t('dialog.close', 'Close')} className="rounded-md p-1 text-ink-muted hover:text-ink">
              <X size={16} aria-hidden="true" />
            </button>
          )}
        </div>
        {children}
        {hideTitle && (
          <button type="button" onClick={() => closeRef.current()} aria-label={closeLabel ?? t('dialog.close', 'Close')}
                  className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:right-2 focus:rounded-md focus:bg-surface-raised focus:px-2 focus:py-1 focus:text-ink">
            {closeLabel ?? t('dialog.close', 'Close')}
          </button>
        )}
      </div>
    </dialog>
  );
};
