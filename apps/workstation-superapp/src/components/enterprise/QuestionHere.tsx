// G193 (FU-3780) - THE QUESTION STANDS WHERE THE PERSON PRESSED. A list can be long, and a question drawn under it was out of sight. The
// panel draws this inside the entry's own row: it is brought into view, its first field takes the keyboard, and when it closes the
// keyboard goes back to the button that opened it, if that is still there.
import React, { useEffect, useRef } from 'react';

//  a finger needs 44 pixels and a pointer 24
export const ROW_BUTTON = 'ml-2 inline-flex items-center min-h-[44px] sm:min-h-[24px] text-xs font-semibold text-warn underline';

export const QuestionHere: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const from = document.activeElement as HTMLElement | null;
    box.current?.querySelector<HTMLElement>('textarea, input, button')?.focus();
    box.current?.scrollIntoView?.({ block: 'nearest' });
    return () => { if (from?.isConnected) from.focus(); };
  }, []);
  return <div ref={box} data-testid="question-here" className="mt-2 mb-3 space-y-2">{children}</div>;
};

export default QuestionHere;
