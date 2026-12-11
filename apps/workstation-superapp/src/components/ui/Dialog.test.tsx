// W2405 (merged round D03, P11.9) - THE SHARED DIALOG TRAPS AND RETURNS FOCUS. jsdom 29 has no showModal: it is stubbed
// here as a browser's (it opens the dialog), and the component's own fallback (the open attribute) is read once too.
// Opened by its trigger, focus is inside; Tab and Shift+Tab cycle inside; Escape closes it and focus is back on the
// trigger; a 'dialog' holding a typed draft is not closed by a click on its shade, a drawer and a sheet are; a dialog
// opened over another traps, and the first answers again when it closes; with dir=rtl the start drawer is at the right.
import { act, fireEvent, render, screen } from '@testing-library/react';
import React, { useRef, useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { Dialog, type DialogVariant } from './Dialog';

const proto = HTMLDialogElement.prototype as unknown as Record<string, unknown>;
const hadShow = 'showModal' in proto;
beforeEach(() => {
  if (!hadShow) {
    proto.showModal = vi.fn(function (this: HTMLDialogElement) { this.setAttribute('open', ''); });
    proto.close = vi.fn(function (this: HTMLDialogElement) { this.removeAttribute('open'); });
  }
});
afterEach(() => {
  if (!hadShow) { delete proto.showModal; delete proto.close; }
  document.documentElement.removeAttribute('dir');
});

function Harness({ variant = 'dialog' as DialogVariant, withDraft = false, light = false }) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState('');
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>Open it</button>
      <Dialog open={open} onClose={() => setOpen(false)} title="A made-up dialog" variant={variant} dismissOnShade={light || undefined}>
        <input aria-label="Draft" value={draft} onChange={e => setDraft(e.target.value)} />
        <button type="button">Middle</button>
        {withDraft && <p>draft: {draft}</p>}
      </Dialog>
    </>
  );
}

const trigger = () => screen.getByRole('button', { name: 'Open it' });
const openIt = () => { trigger().focus(); fireEvent.click(trigger()); };
const tab = (shift = false) => fireEvent.keyDown(document.activeElement ?? document.body, { key: 'Tab', shiftKey: shift });

describe('the shared Dialog (W2405 V1-V3)', () => {
  it('opens with focus inside, keeps Tab inside, closes on Escape and gives focus back to its trigger', () => {
    render(<Harness />);
    openIt();
    const dlg = screen.getByRole('dialog', { name: 'A made-up dialog' });
    expect(dlg.tagName).toBe('DIALOG');
    expect(dlg.hasAttribute('open')).toBe(true);
    expect(dlg.getAttribute('aria-modal')).toBe('true');
    expect(document.body.classList.contains('ws-dialog-open')).toBe(true);
    //  first focusable: the close control in the title bar
    const close = screen.getByRole('button', { name: 'Close' });
    expect(document.activeElement).toBe(close);
    tab(); expect(document.activeElement).toBe(screen.getByRole('textbox', { name: 'Draft' }));
    tab(); expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Middle' }));
    tab(); expect(document.activeElement).toBe(close);              // wraps to the first
    tab(true); expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Middle' }));   // and back
    act(() => { fireEvent.keyDown(document.activeElement!, { key: 'Escape' }); });
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(document.activeElement).toBe(trigger());
    expect(document.body.classList.contains('ws-dialog-open')).toBe(false);
  });

  it('is closed by its close control too, with focus back on the trigger', () => {
    render(<Harness />);
    openIt();
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(document.activeElement).toBe(trigger());
  });

  it('keeps a dialog holding a typed draft open on a click on its shade; a drawer and a sheet close', () => {
    const { unmount } = render(<Harness withDraft />);
    openIt();
    fireEvent.change(screen.getByRole('textbox', { name: 'Draft' }), { target: { value: 'half a thought' } });
    fireEvent.mouseDown(screen.getByTestId('dialog-backdrop'));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('draft: half a thought')).toBeInTheDocument();
    unmount();
    for (const variant of ['drawer-start', 'drawer-end', 'sheet-bottom'] as DialogVariant[]) {
      const r = render(<Harness variant={variant} />);
      openIt();
      fireEvent.mouseDown(screen.getByTestId('dialog-backdrop'));
      expect([variant, screen.queryByRole('dialog')]).toEqual([variant, null]);
      expect(document.activeElement).toBe(trigger());
      r.unmount();
    }
  });

  it('puts the start drawer at the left, and at the right when the document is right to left', () => {
    const r = render(<Harness variant="drawer-start" />);
    openIt();
    expect(screen.getByRole('dialog').getAttribute('data-edge')).toBe('left');
    r.unmount();
    document.documentElement.setAttribute('dir', 'rtl');
    render(<Harness variant="drawer-start" />);
    openIt();
    expect(screen.getByRole('dialog').getAttribute('data-edge')).toBe('right');
  });

  it('traps in a dialog opened over another, and the first answers again when the second closes', () => {
    function Two() {
      const [a, setA] = useState(false);
      const [b, setB] = useState(false);
      const second = useRef<HTMLButtonElement>(null);
      return (
        <>
          <button type="button" onClick={() => setA(true)}>Open it</button>
          <Dialog open={a} onClose={() => setA(false)} title="The first">
            <button type="button" ref={second} onClick={() => setB(true)}>Open the second</button>
            <Dialog open={b} onClose={() => setB(false)} title="The second">
              <button type="button">Inside the second</button>
            </Dialog>
          </Dialog>
        </>
      );
    }
    render(<Two />);
    openIt();
    const opener = screen.getByRole('button', { name: 'Open the second' });
    opener.focus();
    fireEvent.click(opener);
    expect(screen.getByRole('dialog', { name: 'The second' })).toBeInTheDocument();
    const inner = screen.getByRole('button', { name: 'Inside the second' });
    inner.focus();
    tab(); tab(); tab();
    expect(screen.getByRole('dialog', { name: 'The second' }).contains(document.activeElement)).toBe(true);
    act(() => { fireEvent.keyDown(document.activeElement!, { key: 'Escape' }); });
    expect(screen.queryByRole('dialog', { name: 'The second' })).toBeNull();
    expect(screen.getByRole('dialog', { name: 'The first' })).toBeInTheDocument();   // one Escape, one dialog
    expect(document.activeElement).toBe(opener);
    act(() => { fireEvent.keyDown(document.activeElement!, { key: 'Escape' }); });
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(document.activeElement).toBe(trigger());
  });

  it('closes a light menu (dismissOnShade) on its shade, with focus back on its trigger (review 1 of D03)', () => {
    render(<Harness light />);
    openIt();
    fireEvent.mouseDown(screen.getByTestId('dialog-backdrop'));
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(document.activeElement).toBe(trigger());
  });

  it('a non-modal panel leaves the page usable: no shade, Tab not held, Escape inside closes it (review 1 of D03)', () => {
    const onClose = vi.fn();
    function Side() {
      const [open, setOpen] = useState(false);
      return (
        <>
          <button type="button" onClick={() => setOpen(true)}>Open it</button>
          <input aria-label="Composer" />
          <Dialog open={open} onClose={() => { onClose(); setOpen(false); }} title="A side panel" variant="sheet-bottom"
                  modal={false} frameClassName="inset-x-0 bottom-24">
            <button type="button">Inside</button>
          </Dialog>
        </>
      );
    }
    render(<Side />);
    openIt();
    const panel = screen.getByRole('dialog', { name: 'A side panel' });
    expect(panel.hasAttribute('open')).toBe(true);
    expect(panel.getAttribute('aria-modal')).toBeNull();
    expect(screen.queryByTestId('dialog-backdrop')).toBeNull();
    expect(document.body.classList.contains('ws-dialog-open')).toBe(false);
    expect(document.activeElement).toBe(trigger());                 // focus stays where the person put it
    const composer = screen.getByRole('textbox', { name: 'Composer' });
    composer.focus();
    expect(document.activeElement).toBe(composer);                  // the page beside it is usable
    const inside = screen.getByRole('button', { name: 'Inside' });
    inside.focus();
    const ev = new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true });
    inside.dispatchEvent(ev);
    expect(ev.defaultPrevented).toBe(false);                         // Tab is the browser's, not held inside
    act(() => { fireEvent.keyDown(inside, { key: 'Escape' }); });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(document.activeElement).toBe(trigger());                  // focus was inside: it goes back
  });

  it('moves focus to the first control when the browser\'s own focusing steps chose a wrapper (review 1 of D03)', () => {
    //  Chromium's showModal() focuses the first focusable node, a tabindex=-1 wrapper included (the palette's cmdk
    //  root): the field after it never got focus. A browser's showModal is stood in for here, doing the same.
    const had = proto.showModal;
    proto.showModal = vi.fn(function (this: HTMLDialogElement) {
      this.setAttribute('open', '');
      this.querySelector<HTMLElement>('[tabindex]')?.focus();
    });
    try {
      function Wrapped() {
        const [open, setOpen] = useState(false);
        return (
          <>
            <button type="button" onClick={() => setOpen(true)}>Open it</button>
            <Dialog open={open} onClose={() => setOpen(false)} title="A made-up palette" hideTitle>
              <div tabIndex={-1} data-testid="wrapper"><input aria-label="Find" /></div>
            </Dialog>
          </>
        );
      }
      render(<Wrapped />);
      openIt();
      expect(document.activeElement).toBe(screen.getByRole('textbox', { name: 'Find' }));
    } finally {
      if (had) proto.showModal = had; else delete proto.showModal;
    }
  });

  it('opens by its attribute where the browser has no showModal', () => {
    if (!hadShow) { delete proto.showModal; delete proto.close; }
    render(<Harness />);
    openIt();
    expect(screen.getByRole('dialog').hasAttribute('open')).toBe(true);
    act(() => { fireEvent.keyDown(document.activeElement!, { key: 'Escape' }); });
    expect(document.activeElement).toBe(trigger());
  });
});
