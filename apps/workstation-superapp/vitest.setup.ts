// W579 (FU-352) — the frontend test runner's setup.
//
// Until now every page guard in the Python suite was a TEXT SCAN: 81 tests read a .tsx file and assert
// by substring, and 295 `data-testid` attributes existed for a renderer that did not exist. A substring
// scan is not worthless — one caught the `{false && …}` class in W577, where a render was switched off
// while its field name survived in the source — but it cannot tell whether a component actually renders
// anything, and P2.18's clause (b) is that an instrument says what it is.
//
// This file is the minimum that makes a render real: jest-dom's matchers, and cleanup between tests so
// one test's DOM cannot satisfy the next one's assertion.
import '@testing-library/jest-dom/vitest';
import { cleanup, configure } from '@testing-library/react';
import { afterEach } from 'vitest';
import { OBJECT_TEXT, objectTextIn } from './src/audit/objectText';   // W1256

//  review 2 of G18 - Testing Library's findBy and waitFor wait up to 10s (its default is 1s): on a loaded machine a
//  slow render's answer came after a second and the test failed with the page right. Time only: every wait still
//  fails if what it waits for never holds.
configure({ asyncUtilTimeout: 10000 });

//  W1256 - THE CENSUS: NO RENDERED PAGE SHOWS AN OBJECT AS TEXT. The organism's Anatomy tab printed
//  "domains.religion = [object Object]" on the live site, and its rendered test passed over it. Every rendered test's
//  page is read after the test and before it is cleared (src/audit/objectText.ts: its text, a field's value, a title,
//  aria-label, placeholder or alt), and a test whose page shows that text fails, saying where it was.
afterEach(() => {
  const shown = objectTextIn(document.body);
  cleanup();
  if (shown.length > 0) {
    throw new Error(`W1256 census: this test's page showed "${OBJECT_TEXT}", an object turned into text, in ${shown.join('; ')}. `
      + 'Show a value of any shape through components/ValueView.tsx (valueText for one line), or read the field it holds.');
  }
});
