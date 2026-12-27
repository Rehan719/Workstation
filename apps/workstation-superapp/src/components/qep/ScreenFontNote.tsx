import React from 'react';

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

export const EditionActNote: React.FC<{ contentKey: string }> = ({ contentKey }) => (contentKey.startsWith(EDITION_KEY)
  ? <span data-testid="edition-act-note" className="block mt-2"><ScreenFontNote /><span className="block text-xs text-warn">{CONFIRMS_THE_FILE}</span></span>
  : null);
