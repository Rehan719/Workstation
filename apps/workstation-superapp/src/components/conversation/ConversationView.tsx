import React, { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Compass, Loader2 } from 'lucide-react';
import { provenanceBadge } from '../../lib/api';
import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';
import { renderRichText } from '../RichText';   // W1238 - the one renderer, shared with the AI CEO chat

// W2404 (merged round D03, P11.8) - ONE CONVERSATION VIEW SERVES THE AVATAR'S THREE PLACES. The footer's panel
// (avatar/ConversationPanel.tsx), the header's assistant (layout/Header.tsx) and the Output column (layout/Shell.tsx)
// each drew useAvatarSession's messages their own way, and two of them showed a reply with no word of who answered it
// and none of what it could not do. They now render this view with the same session value: every reply in the one
// renderer, with who served it (the tree's provenance rule), and what the server said it could not do, under it; the
// reply that did not come (W1076's sentence) beside them. The view is presentational: it holds no conversation state
// (no store is merged: the avatar's session stays useAvatarSession's, bound to the person signed in, W1750); each host
// gives its own words for the empty state and its own composer.

export interface ConversationViewProps {
  /** the avatar's session (hooks/useAvatarSession.ts); read here, never kept */
  avatar: UseAvatarSessionReturn;
  /** what the host says before the first message, in its own words */
  empty?: React.ReactNode;
  /** the host's own input row */
  composer?: React.ReactNode;
  /** the word shown while a reply is being made (each host keeps its own) */
  thinking?: string;
  /** the scrolling list's spacing, the host's */
  listClassName?: string;
  'data-testid'?: string;
}

export const ConversationView: React.FC<ConversationViewProps> = ({
  avatar, empty, composer, thinking = 'Thinking...', listClassName = 'space-y-3 pr-1', ...rest
}) => {
  const { messages, sending, notice, sendError } = avatar;
  const navigate = useNavigate();
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    //  G185 (review 2) - only the list is moved to its newest words. scrollIntoView moved every scroller round it too, so a
    //  short window, which scrolls as one page, opened every page at its foot
    listRef.current?.scrollTo?.({ top: listRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, sending]);

  return (
    <div className="h-full w-full flex flex-col min-h-0 min-w-0" data-testid={rest['data-testid']}>
      <div ref={listRef} className={`flex-1 overflow-y-auto custom-scrollbar min-h-0 ${listClassName}`}>
        {messages.length === 0 && !sending && empty}
        {messages.map((m, i) => (
            <div key={i} className={`flex flex-col gap-1 ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
              <span className="text-xs font-semibold text-ink-muted px-1">
                {m.role === 'user' ? 'You' : 'Avatar'}
              </span>
              <div className={`max-w-[92%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed font-medium space-y-1 ${
                m.role === 'user' ? 'bg-accent/10 border border-accent/20 text-ink rounded-tr-sm' : 'bg-overlay border border-subtle text-ink-secondary rounded-tl-sm'
              }`}>
                {m.imageDataUrl && <img src={m.imageDataUrl} alt="Attached" className="rounded-lg mb-2 max-h-32 object-cover" />}
                {renderRichText(m.content)}
              </div>
              {m.role === 'assistant' && m.servedBy && (
                (() => { const b = provenanceBadge(m.servedBy, m.isExternal); return <span className={`text-xs font-semibold px-1 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()
              )}
              {/* W490 (sweep S10.11, C7) — the backend reports when it could NOT honour part of the
                  request; the reply used to look identical either way. An image that no vision model
                  read, and a language the deterministic floor could not answer in, are said here. */}
              {/* (refutation) The first cut said "no vision model was available" for EVERY not-read
                  state — false when one was available, the image was transmitted to it and the call
                  failed, and it suppressed the one fact that path most owes the user: their image
                  left the platform. Each state now says what actually happened. */}
              {m.role === 'assistant' && m.imageRequested && !m.imageUnderstood && (
                <p data-testid="image-not-read" className="text-xs font-bold text-warn px-1">
                  {m.imageStatus === 'failed_external'
                    ? <>Your image WAS sent to an external vision provider and the call failed, so it was
                        not read — this reply is not based on what is in it.</>
                    : m.imageStatus === 'blocked_by_policy'
                    ? <>The image was received and NOT sent anywhere: an external vision provider is
                        configured but external use is switched off, so it was not read.</>
                    //  W1146 (FU-1293) - the route's measured reason, when it gave one: a fixed "no vision model was
                    //  available" stood in its place
                    : m.imageRefusal
                    ? <>The image was received but not read, so this reply is not based on what is in it.
                        {' '}{m.imageRefusal}</>
                    : <>The image was received but not read — no vision model was available, so this
                        reply is not based on what is in it.</>}
                </p>
              )}
              {/* W505 (P2.3) — "profile: applied / not usable by the floor". The gateway has produced
                  `profile_applied` since W428 and no surface showed it. "Not usable by the floor" is said
                  only when the FLOOR served, because that is the reason; it is a different statement from
                  having no profile, and a user with no profile is told nothing. */}
              {m.role === 'assistant' && m.profileApplied === true && (
                <p data-testid="profile-applied" className="text-xs font-bold text-ok px-1">
                  profile: applied — your saved profile shaped this answer.
                </p>
              )}
              {/* ledger v17 R5.1 - Settings tells the person an unapproved answer "is shown and marked as not
                  cleared"; nothing marked it. The server's own reason is printed, as text, under every reply
                  the chain did not clear. */}
              {m.role === 'assistant' && m.cleared !== true && !!m.clearanceReason && (
                <p data-testid="avatar-not-cleared" className="text-xs font-bold text-warn px-1">
                  not cleared: {String(m.clearanceReason)}
                </p>
              )}
              {m.role === 'assistant' && m.groundedIn && (
                <p data-testid="avatar-grounded-in" className="text-xs font-bold text-ink-muted px-1">
                  {/* W648 (FU-650) — "grounded in" is said only when the reply USED the record; on the floor
                      the server's own sentence says it reached the prompt and was not read */}
                  {m.groundingUsed === false
                    ? <span data-testid="avatar-grounding-unused">{m.groundedIn}: {m.groundingBasis}</span>
                    : <>grounded in your enterprise {m.groundedIn} (your most recently updated one)</>}
                </p>
              )}
              {m.role === 'assistant' && (m.profileState === 'unreadable' || m.profileState === 'error') && (
                <p data-testid="profile-unreadable" className="text-xs font-bold text-danger px-1">
                  profile: NOT applied — {m.profileBasis || 'your saved profile could not be read'}.
                </p>
              )}
              {/* ledger v17 (FU-964) — keyed on the server's own state. A reply with no saved profile also has
                  profileApplied false, and it was told the floor "does not read your profile". */}
              {m.role === 'assistant' && m.profileApplied === false && m.servedBy === 'native' && m.profileState === 'not_usable_by_floor' && (
                <p data-testid="profile-not-usable" className="text-xs font-bold text-warn px-1">
                  profile: not usable by the floor — the structured floor answered this, and it does not
                  read your profile. Set up the owned model and ask again.
                </p>
              )}
              {m.role === 'assistant' && m.keptOnPlatform && (
                <p data-testid="avatar-kept-on-platform" className="text-xs text-ink-muted px-1">
                  Not sent to an outside AI model — {m.keptOnPlatform}.
                </p>
              )}
              {m.role === 'assistant' && m.languageRequested && !m.languageHonoured && (
                <p data-testid="language-not-honoured" className="text-xs font-bold text-warn px-1">
                  {/* W1146 (FU-1293) - the floor's own note, which says what to do about it, when it sent one */}
                  {m.languageNote || <>Answered in English: the structured floor cannot translate, so your
                    {' '}{m.languageRequested} request was not honoured.</>}
                </p>
              )}
              {m.role === 'assistant' && (m.suggestedAreas?.length ?? 0) > 0 && (
                // §5/§9 guided navigation — whitelisted platform areas only, honest match reason on hover
                <div className="flex flex-wrap gap-1.5 px-1 pt-0.5">
                  {m.suggestedAreas!.map((a, ai) => (
                    <button
                      key={`${a.route}-${ai}`}
                      type="button"
                      title={a.because}
                      onClick={() => navigate(a.route)}
                      className="flex items-center gap-1 text-xs font-semibold text-accent-2 border border-accent-2/40 px-2 py-1 rounded-lg hover:bg-accent-2/10 transition-colors"
                    >
                      <Compass size={9} /> {a.label} →
                    </button>
                  ))}
                  {m.suggestedAreasBasis && (
                    // W820 (FU-826) - how these were matched, in the server's words
                    <p className="w-full text-xs text-ink-muted" data-testid="suggested-areas-basis">{m.suggestedAreasBasis}</p>
                  )}
                </div>
              )}
            </div>
          ))
        }
        {sending && (
          <div role="status" className="flex items-center gap-2 text-xs text-ink-muted font-bold px-1">
            <Loader2 size={12} className="animate-spin" /> {thinking}
          </div>
        )}
      </div>

      {notice && (
        <div className="shrink-0 mt-2 px-3 py-2 text-xs font-bold text-warn bg-warn/10 border border-warn/20 rounded-xl">
          {notice}
        </div>
      )}

      {/* W1076 - a reply that did not come, said as that beside the input: it was put in the conversation in the
          avatar's own voice */}
      {sendError && (
        <p role="alert" data-testid="avatar-send-error" className="shrink-0 mt-2 px-1 text-xs font-bold text-danger">
          {sendError}
        </p>
      )}

      {composer}
    </div>
  );
};
