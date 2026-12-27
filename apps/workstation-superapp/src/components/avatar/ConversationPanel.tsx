import { SendOutside } from '../SendOutside';   // FU-9752 - the person's own tick, for this one request
import React, { useRef } from 'react';
import { useT } from '../../lib/i18n';
import { ArrowUp, ImagePlus, Trash2, Volume2, VolumeX } from 'lucide-react';
import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';
//  W2404 (merged round D03, P11.8) - the messages, who served each reply, what each could not do and the reply that did
//  not come are drawn by the one conversation view the header's assistant and the Output column draw too; this panel
//  gives it the footer's composer and its first-use hint
import { ConversationView } from '../conversation/ConversationView';
import { browserReads, READ_ELSEWHERE, READ_NOT_HERE, READ_ON_DEVICE, useClosedBesideThePage, useReadsOnDevice } from '../../lib/browserSpeech';   // G185 (FU-3512)
import { ClearConversationButton } from './ClearConversationButton';   // G58 (FU-2703) - asked by its words

//  On a domain's page the companion answers for religion, law and care among others, and the server keeps every message in
//  (avatars/api.py _AVATAR_DOMAIN1753): no send is possible there, so no box is drawn
export const KEPT_CONTEXTS = ['domains'];

interface ConversationPanelProps {
  avatar: UseAvatarSessionReturn;
}

// W1238 - the reply's text is rendered by components/RichText.tsx (headings, lists, bold, code, italics, lines),
// shared with the AI CEO chat (W2404: through components/conversation/ConversationView.tsx).

/**
 * Footer-center conversation panel — the real, scrollable, rich-text user
 * <-> avatar history (replaces the old fake "Sovereign Mesh" canned-reply
 * chat), with an input row that fills the remaining width. Fed by the same
 * shared `avatar` session as the VoiceVisualizer and AvatarWidget.
 */
export const ConversationPanel: React.FC<ConversationPanelProps> = ({ avatar }) => {
  //  P3.6 clause (1) — the avatar reads the translation. An aria-label is the string where this
  //  matters most: a screen-reader user in Arabic or Urdu also gets an RTL layout.
  const { t } = useT();
  const {
    messages, input, setInput, sending, context,
    sendMessage, clearConversation, pendingImage, setPendingImage, handleImageFile,
    speakReplies, setSpeakReplies,   // W325 — spoken replies are finally REACHABLE
  } = avatar;

  //  G185 (FU-3512) - where the words go to be read aloud, said beside the control before it is pressed
  const readsHere = useReadsOnDevice();
  const readsNothing = useClosedBesideThePage(window.location.pathname);
  const readWhere = readsNothing ? READ_NOT_HERE : readsHere ? READ_ON_DEVICE : READ_ELSEWHERE;
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const autoResize = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 160) + 'px';
  };

  const handleSend = () => {
    if (!input.trim() && !pendingImage) return;
    sendMessage();
    if (textareaRef.current) textareaRef.current.style.height = 'auto';
  };

  const handleImagePick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    handleImageFile(file);
    e.target.value = '';
  };

  return (
    <ConversationView
      avatar={avatar}
      thinking="Thinking..."
      composer={<>
      {pendingImage && (
        <div className="shrink-0 mt-2 flex items-center gap-2">
          <img src={pendingImage} alt="Pending attachment" className="h-9 w-9 rounded-lg object-cover border border-accent/30" />
          <button type="button" onClick={() => setPendingImage(null)} className="text-xs font-black uppercase text-ink-muted hover:text-danger">Remove</button>
        </div>
      )}

      <div className="shrink-0 mt-2 empty:hidden">{!KEPT_CONTEXTS.includes(context) && <SendOutside doors={['/api/v1/avatar/chat']} testId="send-outside-avatar" name="avatar-panel" short />}</div>
      <div className="shrink-0 mt-2 flex items-end gap-2">
        <div className="flex-1 flex items-end gap-2 bg-surface/90 border rounded-3xl px-4 py-2.5 shadow-2xl backdrop-blur-md transition-all duration-200 border-slate-700/40 focus-within:border-accent/40 min-w-0">
          <input ref={fileInputRef} type="file" accept="image/*" className="hidden" aria-label={t('avatar.attachImage', 'Attach image')} onChange={handleImagePick} />
          <button type="button" onClick={() => fileInputRef.current?.click()} aria-label={t('avatar.attachImage', 'Attach image')} title="Attach image" className="shrink-0 p-1.5 rounded-xl text-ink-muted hover:text-accent transition-colors">
            <ImagePlus size={15} />
          </button>
          {/* W325 — the speak-replies capability was exported but reachable from NO component */}
          <button type="button" onClick={() => setSpeakReplies(!speakReplies)}
            aria-label={speakReplies ? 'Disable spoken replies' : 'Enable spoken replies'}
            title={speakReplies ? 'Spoken replies ON (your browser\'s voice)' : 'Spoken replies OFF'}
            aria-describedby={browserReads() ? 'avatar-read-where' : undefined}
            className={`shrink-0 p-1.5 rounded-xl transition-colors ${speakReplies ? 'text-accent' : 'text-ink-muted hover:text-accent'}`}>
            {speakReplies ? <Volume2 size={15} /> : <VolumeX size={15} />}
          </button>
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => { setInput(e.target.value); autoResize(); }}
            placeholder="Message the avatar…"
            rows={1}
            className="flex-1 min-w-0 bg-transparent text-sm text-ink placeholder-slate-600 resize-none focus:outline-none leading-relaxed font-medium min-h-6 max-h-40"
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
          />
        </div>
        <button
          type="button"
          onClick={handleSend}
          disabled={(!input.trim() && !pendingImage) || sending}
          aria-label="Send message to avatar"
          title="Send message to avatar"
          className={`flex-shrink-0 w-9 h-9 rounded-2xl flex items-center justify-center transition-all duration-150 ${(input.trim() || pendingImage) && !sending ? 'bg-accent text-accent-ink shadow-lg shadow-aura/20 hover:scale-110 active:scale-95' : 'bg-surface-raised text-ink-muted cursor-not-allowed'}`}
        >
          <ArrowUp size={15} />
        </button>
        {messages.length > 0 && (
          <ClearConversationButton onClear={clearConversation} label="Clear chat history" className="flex-shrink-0 w-9 h-9 rounded-2xl flex items-center justify-center bg-surface-raised text-ink-muted hover:text-danger hover:bg-danger/10 transition-all">
            <Trash2 size={14} />
          </ClearConversationButton>
        )}
      </div>

      {browserReads() && (
        <p id="avatar-read-where" data-testid="avatar-read-where" className="shrink-0 mt-1.5 text-xs text-ink-muted leading-relaxed">{readWhere}</p>
      )}

      {messages.length === 0 && (
        <p className="shrink-0 mt-1.5 text-xs text-ink-muted font-bold leading-relaxed">
          Ask anything — by text or voice; an attached image is read only where a local vision model is installed.
          Your question is sent with the <span className="text-accent">{context}</span> context, and each reply says
          whether a model or the deterministic floor answered it.
        </p>
      )}
      </>}
    />
  );
};
