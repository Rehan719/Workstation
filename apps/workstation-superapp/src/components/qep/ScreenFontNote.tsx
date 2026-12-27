import React, { useState } from 'react';

import { errorMessage } from '../../lib/api';
import { downloadExport } from '../../lib/download';

// G184 (FU-3541) - said wherever a verse is drawn: the platform carries no font for the Qur'an's text, and a device's own font
// has left a letter of a verse out on the screen while the text behind it was right. It goes when the font is carried, never
// because a scholar confirmed the text: FONT_CARRIED turns true in the round that puts the font file into the build, and
// test_g184_the_font_ holds the two together. It takes no word of an answer, so no answer can take it away.
export const FONT_CARRIED = false;
export const FONT_NOTE = 'This device may not draw every letter or mark, so do not learn or copy a verse from this screen without checking it against a printed copy.';
// above a scholar's confirmation of the file: what the act is of
export const CONFIRMS_THE_FILE = 'What you confirm is the file itself, by its fingerprint (the long code in the statement), not what this screen shows. Read the text in the file or in a printed copy of the same edition before you decide.';
export const EDITION_KEY = 'quran-edition:';   // scholar_review.EDITION_PREFIX

export const ScreenFontNote: React.FC = () => (FONT_CARRIED ? null
  : <span data-testid="screen-font-note" className="block text-xs text-warn">{FONT_NOTE}</span>);

// G184 review 2 - the file itself, whole, for the scholar who is asked to confirm it (fetched with the sign-in and saved as a
// file, as W1706's pack is), and what a yes does and how it is taken back
export const EDITION_FILE = '/api/v1/scholar-review/edition-file';
export const EDITION_CHOICES = "If you approve, the Qur'an pages show the text to every reader, with the day. You can reject it now, or come back and reject it later: the pages then close it to readers again.";
const EditionFile: React.FC = () => {
  const [said, setSaid] = useState('');
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true); setSaid('');
    try { await downloadExport(EDITION_FILE, 'quran-text.txt'); } catch (e) { setSaid(`The file was not downloaded. ${errorMessage(e)}`); }
    setBusy(false);
  };
  return (
    <div data-testid="edition-file" className="mt-1">
      <button type="button" onClick={() => { void save(); }} disabled={busy} className="text-xs text-accent font-bold underline">Download the whole file, with its publisher's licence and source</button>
      {said && <p role="alert" data-testid="edition-file-refused" className="text-xs text-danger font-semibold">{said}</p>}
      <p data-testid="edition-choices" className="text-xs text-ink-secondary mt-1">{EDITION_CHOICES}</p>
    </div>
  );
};

// The scholar is asked one question at a time, each an item of its own with its own record (the server's keys under
// EDITION_PREFIX): the first match here says what the act is of. How the signs are drawn is a question of its own: a yes to it
// opens no text, and a yes to the file says nothing of the drawing.
export const SIGNS_KEY = `${EDITION_KEY}signs-drawn`;
export const CONFIRMS_THE_SIGNS = 'This question is only how the letters and signs are drawn on a screen. The words themselves are the file\'s, and that is a separate question. Compare the verses named above with a printed copy of the same edition before you decide.';
const ACTS: { key: string; says: string; file: boolean }[] = [
  { key: SIGNS_KEY, says: CONFIRMS_THE_SIGNS, file: false },
  { key: EDITION_KEY, says: CONFIRMS_THE_FILE, file: true },
];
export const EditionActNote: React.FC<{ contentKey: string }> = ({ contentKey }) => {
  const act = ACTS.find(a => contentKey.startsWith(a.key));
  return act ? (
    <div className="mt-2">
      <span data-testid="edition-act-note" className="block"><ScreenFontNote /><span className="block text-xs text-warn">{act.says}</span></span>
      {act.file && <EditionFile />}
    </div>
  ) : null;
};
