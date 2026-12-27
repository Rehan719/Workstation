// G180 review 2 (P16.10) - asking for a person's record to be joined, from the Change Control page: three ids, sent once, for
// under a day; nothing decided by it, and the server's words on a refusal. Made-up ids only.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { PutRightRequest } from './PutRightRequest';

const MID = '0b3f1c2e-1111-4a2b-9c3d-000000000180';
const [XW, WS] = ['xw-0000000000000001', 'ws-' + 'a'.repeat(20)];
type Post = { action_id: string; targets: string[]; environment: string; expires_at: string; args: object };

function serve(post: [number, object]) {
  const posts: Post[] = [];
  vi.stubGlobal('fetch', vi.fn(async (_url: string, init?: RequestInit) => {
    if (init?.method === 'POST') posts.push(JSON.parse(String(init.body)) as Post);
    const [status, body] = init?.method === 'POST' ? post : [200, { environment: 'local' }];
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return posts;
}
const type = (label: RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });

afterEach(() => { vi.unstubAllGlobals(); delete document.documentElement.dataset.appearance; });

describe('asking for a person\'s record to be joined (G180 review 2)', () => {
  for (const theme of ['light', 'dark']) {
    it(`needs the three ids, is sent once, and says nothing is decided and who decides (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const posts = serve([200, { cca_id: 'cca-0000000001' }]);
      const filed = vi.fn();
      render(<PutRightRequest onFiled={filed} />);
      expect(screen.getByTestId('cca-put-right').textContent).toContain('cannot be');
      const send = screen.getByTestId('cca-put-right-send') as HTMLButtonElement;
      type(/mandate/, MID); type(/exception/, XW); type(/existing/, 'ws-short');
      expect(send.disabled).toBe(true);
      type(/existing/, ` ${WS} `);
      expect(send.disabled).toBe(false);
      fireEvent.submit(screen.getByTestId('cca-put-right'));
      fireEvent.submit(screen.getByTestId('cca-put-right'));
      await waitFor(() => expect(screen.getByTestId('cca-put-right-said').textContent).toContain('Asked: cca-0000000001. Nothing is decided.'));
      expect(screen.getByTestId('cca-put-right-said').textContent).toContain('you can be neither');
      expect(posts).toHaveLength(1);
      expect(posts[0]).toMatchObject({ action_id: 'migration.remediate_sensitive', targets: [MID], environment: 'local', args: { exception_id: XW, ws_id: WS } });
      const hours = (Date.parse(posts[0].expires_at) - Date.now()) / 3600e3;
      expect(hours > 22 && hours < 24).toBe(true);
      expect(filed).toHaveBeenCalledTimes(1);
      expect(send.disabled).toBe(true);                       // cleared: a second press asks for nothing
    });
  }

  it('a refusal is said in the server\'s words, and what was typed stays', async () => {
    serve([403, { detail: 'made-up: administrators only' }]);
    render(<PutRightRequest onFiled={() => undefined} />);
    type(/mandate/, MID); type(/exception/, XW); type(/existing/, WS);
    fireEvent.submit(screen.getByTestId('cca-put-right'));
    await waitFor(() => expect(screen.getByTestId('cca-put-right-said').textContent).toContain('made-up: administrators only'));
    expect((screen.getByLabelText(/exception/) as HTMLInputElement).value).toBe(XW);
  });
});
