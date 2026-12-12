// W3400 (G01; P6.21) - the preview banner, rendered against what GET /api/v1/preview/status answers in the Owner's
// local preview (agentic_core/preview/web.py status) and against no preview at all (404: nothing drawn). Every name is
// made up.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { PreviewBanner, statusOf } from './PreviewBanner';

const BAND = "PREVIEW: the Owner's own laptop only. Nothing here is released to the public.";
const VIEWS = [{ id: 'owner', said: 'the Owner' }, { id: 'adult', said: 'an adult learner (made up)' },
  { id: 'child', said: 'a made-up child' }, { id: 'public', said: 'the public' }];

function answer(body: any, status = 200) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })));
}

//  the preview's door marks every page it serves (agentic_core/preview/web.py MARK); a page without the mark asks nothing
function servedByPreview() {
  const m = document.createElement('meta');
  m.setAttribute('name', 'workstation-preview'); m.setAttribute('content', 'on');
  document.head.appendChild(m);
}

afterEach(() => { vi.unstubAllGlobals(); document.head.querySelectorAll('meta[name="workstation-preview"]').forEach(m => m.remove()); });

describe('W3400 the preview banner', () => {
  it('draws the band, the view, the switcher and the held features shown', async () => {
    servedByPreview();
    answer({ preview: true, view: 'owner', view_said: 'the Owner, as the administrator', band: BAND, said: 'x',
      views: VIEWS, held_shown: [{ id: 'H01', what: "the children's tools", public_waits_for: 'a safeguarding review' }] });
    render(<PreviewBanner />);
    await waitFor(() => expect(screen.getByTestId('preview-band').textContent).toBe(BAND));
    expect(screen.getByTestId('preview-view').textContent).toContain('the Owner');
    expect(screen.getByRole('button', { name: 'public' })).toBeTruthy();
    expect(screen.getByTestId('preview-held').textContent).toContain('safeguarding review');
    expect(screen.queryByTestId('preview-child-screens')).toBeNull();
  });

  it('draws nothing without preview (404) or for an answer that is not the preview', async () => {
    servedByPreview();
    const f = vi.fn(async () => new Response(JSON.stringify({ detail: 'Not Found' }), { status: 404 }));
    vi.stubGlobal('fetch', f);
    const { unmount } = render(<PreviewBanner />);
    await waitFor(() => expect(f).toHaveBeenCalled());
    expect(screen.queryByTestId('preview-banner')).toBeNull();
    unmount();
    expect(statusOf({ auth_enabled: false })).toBeNull();
    expect(statusOf({ preview: 'yes', band: BAND, view: 'owner', views: [] })).toBeNull();
  });

  it('asks nothing on a page the preview did not serve (PR 479: no failing request on a normal page)', async () => {
    const f = vi.fn(async () => new Response('{}', { status: 404 }));
    vi.stubGlobal('fetch', f);
    render(<PreviewBanner />);
    await new Promise(r => setTimeout(r, 20));
    expect(f).not.toHaveBeenCalled();
    expect(screen.queryByTestId('preview-banner')).toBeNull();
  });
});
