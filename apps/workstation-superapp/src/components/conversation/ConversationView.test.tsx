// W2404 (merged round D03, P11.8) - ONE CONVERSATION VIEW FOR THE AVATAR'S THREE PLACES. The view is given a made-up
// avatar session value (no request is made): a question, a reply the structured floor served with an image it could
// not read, and the reply that did not come. Rendered alone, in the footer's panel and in the header's assistant, each
// reply says who served it and what it could not do, the failure sentence is said, the view keeps nothing of its own
// (a new session value replaces what it shows), and the hosts' test ids are kept. The Output column is the third
// host (layout/Shell.overlays.w2405.test.tsx).
import { fireEvent, render, screen, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { beforeAll, describe, expect, it, vi } from 'vitest';

import { ConversationView } from './ConversationView';
import { ConversationPanel } from '../avatar/ConversationPanel';
import { Header } from '../layout/Header';
import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';

const FAILED = 'The avatar did not answer: the server could not be reached. Your message was kept; send it again.';

const madeUpSession = (over: Partial<Record<string, unknown>> = {}) => ({
  messages: [
    { role: 'user', content: 'What does my plan need next?' },
    { role: 'assistant', content: 'A **made-up** reply from the floor.', servedBy: 'native', isExternal: false,
      imageRequested: true, imageUnderstood: false },
    { role: 'assistant', content: 'A made-up reply from a model.', servedBy: 'w2404-made-up-model', isExternal: false },
  ],
  input: '', setInput: vi.fn(), sending: false, notice: null, sendError: FAILED, context: 'general',
  sendMessage: vi.fn(), clearConversation: vi.fn(), pendingImage: null, setPendingImage: vi.fn(), handleImageFile: vi.fn(),
  speakReplies: false, setSpeakReplies: vi.fn(),
  ...over,
}) as unknown as UseAvatarSessionReturn;

beforeAll(() => { Element.prototype.scrollIntoView = vi.fn(); });   // jsdom lays nothing out

function saysEachReply(root: HTMLElement) {
  //  who served each reply, under it, in the provenance badge's words
  expect(within(root).getByText('structured floor — not model analysis')).toBeInTheDocument();
  expect(within(root).getByText(/w2404-made-up-model/)).toBeInTheDocument();
  //  what the floor's reply could not do
  expect(within(root).getByTestId('image-not-read').textContent).toContain('The image was received but not read');
  //  the reply that did not come, as a sentence, read out as an alert
  const failed = within(root).getByTestId('avatar-send-error');
  expect(failed.textContent).toBe(FAILED);
  expect(failed.getAttribute('role')).toBe('alert');
  //  the reply's text through the one renderer (bold is drawn, not printed with its stars)
  expect(root.textContent).not.toContain('**made-up**');
  expect(within(root).getByText('made-up').tagName).toBe('STRONG');
}

describe('the conversation view (W2404 V3)', () => {
  it('says who served each reply, what it could not do, and the reply that did not come', () => {
    const { container } = render(<MemoryRouter><ConversationView avatar={madeUpSession()} data-testid="sovereign-output" /></MemoryRouter>);
    saysEachReply(container);
  });

  it('keeps no conversation of its own: what it shows is the session value it is given now', () => {
    const { container, rerender } = render(<MemoryRouter><ConversationView avatar={madeUpSession()} /></MemoryRouter>);
    expect(container.textContent).toContain('What does my plan need next?');
    rerender(<MemoryRouter><ConversationView avatar={madeUpSession({ messages: [], sendError: null })} empty={<p>Nothing asked yet.</p>} /></MemoryRouter>);
    expect(container.textContent).not.toContain('What does my plan need next?');
    expect(container.textContent).toContain('Nothing asked yet.');
    rerender(<MemoryRouter><ConversationView avatar={madeUpSession({ messages: [], sendError: null, sending: true })} thinking="Thinking..." /></MemoryRouter>);
    expect(within(container).getByRole('status').textContent).toContain('Thinking...');
  });

  it('is what the footer\'s panel draws, with the panel\'s composer and test ids', () => {
    const { container } = render(<MemoryRouter><ConversationPanel avatar={madeUpSession()} /></MemoryRouter>);
    saysEachReply(container);
    expect(screen.getByPlaceholderText('Message the avatar…')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send message to avatar' })).toBeInTheDocument();
  });

  it('is what the header\'s assistant draws', () => {
    render(<MemoryRouter><Header avatar={madeUpSession()} /></MemoryRouter>);
    fireEvent.click(screen.getByRole('button', { name: 'Toggle Sovereign Assistant' }));
    const pop = screen.getByTestId('assistant-popover');
    saysEachReply(pop);
    expect(within(pop).getByPlaceholderText('Ask your avatar...')).toBeInTheDocument();
  });
});
