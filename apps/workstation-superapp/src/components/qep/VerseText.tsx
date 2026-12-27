import React from 'react';

//  G191 (W3535) - A PAUSE SIGN STAYS ON ITS WORD'S LINE. The Qur'an text the platform keeps writes a space before each sign
//  that tells a reciter where to stop, so a browser could end the line at that space and draw the sign alone at the start of
//  the next one, away from its word (141 times in the whole text at 300 pixels). Here a word and the signs after it stand in
//  one element that is not broken. Drawing only: the characters, their order and their spaces are the text's own, so what is
//  read from the page or copied is what was given. No text is written here: a sign is told by being a mark (a class of
//  characters) that stands after a space, or the sign of a place of prostration, by its number.
const SIGN = `(?:\\p{M}|${String.fromCodePoint(0x6e9)})`;
const WITH_SIGNS = new RegExp(`\\S+(?: +(?=${SIGN})\\S+)+`, 'gu');
const IS_SIGN = new RegExp(`^${SIGN}`, 'u');

export const VerseText: React.FC<{ text: string | null | undefined }> = ({ text }) => {
  const whole = text ?? '';
  const out: React.ReactNode[] = [];
  let at = 0;
  for (const m of whole.matchAll(WITH_SIGNS)) {
    if (m.index > at) out.push(whole.slice(at, m.index));
    out.push(<span key={m.index} className="whitespace-nowrap">{m[0]}</span>);
    at = m.index + m[0].length;
  }
  out.push(whole.slice(at));
  return <>{out}</>;
};

//  The same for a verse drawn word by word (the word the recitation lights): `draw` draws one word by its place,
//  with the space after it; the line may end between two groups (wbr), not inside one.
export const VerseWords: React.FC<{ words: string[]; draw: (word: string, i: number) => React.ReactNode }> = ({ words, draw }) => {
  const groups: number[][] = [];
  words.forEach((w, i) => { if (i > 0 && IS_SIGN.test(w)) groups[groups.length - 1].push(i); else groups.push([i]); });
  return <>{groups.map(g => (
    <React.Fragment key={g[0]}>
      <span className="whitespace-nowrap">{g.map(i => <React.Fragment key={i}>{draw(words[i], i)}</React.Fragment>)}</span><wbr />
    </React.Fragment>
  ))}</>;
};
