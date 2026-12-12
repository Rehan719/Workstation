// W2206 (merged round G17; P9.6) - the AI drafter in a channel: shown as AI, never a person; its draft is labelled and
// goes to the channel only when the person sends it.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AiDrafter } from './AiDrafter';

const LABEL = 'AI-generated: not a person; not checked by a person';

describe('the AI drafter (W2206)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2206 labels the draft and sends it only on the person\'s own click', async () => {
    const posts: string[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === 'POST') posts.push(url);
      return { ok: true, status: 200, statusText: '', json: async () => ({ label: LABEL,
        roles: [{ role_id: 'ai-aaaaaaaaaaaa', kind: 'AI', role_key: 'drafter', label: 'AI: drafter (a platform resource; not a person)', does: 'drafts a reply; changes nothing' }],
        your_drafts: [{ draft_id: 'ad-aaaaaaaaaaaa', label: LABEL, text: 'A draft reply.', withheld: null, read: [{ message_id: 'msg-aaaaaaaaaaaa', seq: 3 }], sent: false, discarded: false }] }) } as unknown as Response;
    }));
    render(<AiDrafter vsbId="vsb-a" channelId="ch-aaaaaaaaaaaa" messageIds={['msg-aaaaaaaaaaaa']} />);
    expect(await screen.findByText(LABEL)).toBeTruthy();
    expect(screen.getByText(/AI: drafter \(a platform resource; not a person\)/)).toBeTruthy();
    expect(screen.getByText('Read: #3')).toBeTruthy();
    expect(posts).toEqual([]);
    fireEvent.click(screen.getByRole('button', { name: 'Send it to the channel' }));
    await waitFor(() => expect(posts).toEqual(['/api/v1/org/vsb-a/channels/ch-aaaaaaaaaaaa/ai/drafts/ad-aaaaaaaaaaaa/send']));
  });
});
