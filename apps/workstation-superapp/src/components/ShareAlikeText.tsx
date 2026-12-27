// G150 (FU-2961) - SHARE-ALIKE TEXT ON A PAGE. The one component that draws it: the words in a block of their own, the
// article's title as a link to the article, and the licence. Without the title, an https link or the licence it draws
// none of the words and says so. The server makes the block (agentic_core/share_alike.py); nothing is fetched here.
import React from 'react';

export type ShareAlikeBlock = { kind: 'share_alike_text'; text: string; title: string; link: string; licence: string; said: string };

export const ShareAlikeText: React.FC<{ block: Partial<ShareAlikeBlock> | null | undefined }> = ({ block }) => {
  if (!block) return null;
  const credited = !!block.title?.trim() && /^https:\/\/[^/]+\/.+/.test(block.link ?? '') && !!block.licence?.trim();
  if (!credited || !block.text?.trim()) {
    return <p role="status" data-testid="share-alike-refused" className="text-xs text-ink-muted">Quoted text is not shown here: its credit did not come with it.</p>;
  }
  return (
    <figure data-testid="share-alike-text" className="border border-subtle rounded p-3 space-y-2">
      <blockquote cite={block.link} className="text-xs text-ink-secondary whitespace-pre-wrap break-words">{block.text}</blockquote>
      <figcaption data-testid="share-alike-credit" className="text-xs text-ink-muted break-words">
        From <a href={block.link} rel="noreferrer noopener" target="_blank" className="text-accent underline">{block.title}</a> · {block.licence} · {block.said}
      </figcaption>
    </figure>
  );
};
export default ShareAlikeText;
