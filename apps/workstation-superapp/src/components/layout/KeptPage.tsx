// G194 (FU-3582) - ONE MOUNTED PAGE UNDER TWO SHELLS. The shell draws one tree under 768 px and another over it. The page is
// mounted once, through a portal, into an element of its own, and whichever tree is drawn holds that element. Turning a phone or zooming the browser moves the element:
// nothing in it is unmounted, so a draft, an answer on its way and the last answer's words stay. A browser drops the focus and
// the scrolling of what is moved, so both are put back. A video or a frame inside starts again, as it did before.
import React, { useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';

interface Moved { focused: HTMLElement | null; scrolled: [Element, number, number][]; at: number }
export interface Kept { host: HTMLElement; moved: Moved | null }

/** The element something is mounted in, one for the life of the shell. It takes no box of its own. */
export function useKept(): Kept {
  const [kept] = useState<Kept>(() => {
    const host = document.createElement('div');
    host.className = 'contents';
    return { host, moved: null };
  });
  return kept;
}

/** Where the element stands in the tree drawn now. */
export function KeptPlace({ kept }: { kept: Kept }) {
  const place = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const at = place.current;
    if (!at) return undefined;
    const { host } = kept;
    at.appendChild(host);
    const main = at.closest('main');
    const was = kept.moved;
    kept.moved = null;
    if (was) {
      was.scrolled.forEach(([el, top, left]) => { el.scrollTop = top; el.scrollLeft = left; });
      if (main) main.scrollTop = was.at * main.scrollHeight;
      if (was.focused && host.contains(was.focused)) was.focused.focus();
    }
    //  read while this tree is still on the page: its end comes before the other's beginning
    return () => {
      const now = document.activeElement;
      kept.moved = {
        focused: now instanceof HTMLElement && host.contains(now) ? now : null,
        scrolled: [...host.querySelectorAll('*')].filter(e => e.scrollTop || e.scrollLeft).map(e => [e, e.scrollTop, e.scrollLeft]),
        at: main && main.scrollHeight ? main.scrollTop / main.scrollHeight : 0,
      };
    };
  }, [kept]);
  return <div ref={place} className="contents" />;
}

/** What is mounted in it. Drawn after both trees, so the element is on the page before anything in it looks at itself. */
export const KeptContent: React.FC<{ kept: Kept; children: React.ReactNode }> = ({ kept, children }) => createPortal(children, kept.host);
