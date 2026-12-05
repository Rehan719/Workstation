// W2200 - NOTHING SHOWS WHAT IS NOT THERE. The header's bell button opened the transparency page, was labelled "View
// Notifications" and drew an unread dot on every render, though no notification store exists. It now says where it goes
// (Transparency) and draws no dot; W2205's seam is the `unread` prop (a count the notification centre will answer),
// absent or 0 = no dot. The real header is mounted; the avatar session is a made-up stand-in (no request is made).
import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { Header } from './Header';
import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';

const avatar = {
  messages: [], input: '', setInput: () => undefined, sending: false, sendMessage: () => undefined, sendError: null,
} as unknown as UseAvatarSessionReturn;

//  where the router is, said as text (the page itself is not mounted here)
const Where: React.FC = () => <p>{`at ${useLocation().pathname}`}</p>;

const mount = (unread?: number) => render(
  <MemoryRouter initialEntries={['/']}>
    <Header avatar={avatar} unread={unread} />
    <Where />
  </MemoryRouter>,
);

describe('the header bell (W2200)', () => {
  it('W2200 says Transparency, draws no dot with nothing unread given, and opens the transparency page', () => {
    mount();
    const bell = screen.getByRole('button', { name: 'Transparency' });
    expect(bell.getAttribute('title')).toBe('Transparency');
    expect(screen.queryByTestId('header-unread-dot')).toBeNull();
    expect(bell.querySelector('span')).toBeNull();
    expect(screen.queryByRole('button', { name: /notification/i })).toBeNull();
    expect(document.body.innerHTML).not.toMatch(/notification/i);
    fireEvent.click(bell);
    expect(screen.getByText('at /transparency')).toBeTruthy();
  });

  it('W2200 draws no dot for a count of 0', () => {
    mount(0);
    expect(screen.queryByTestId('header-unread-dot')).toBeNull();
  });

  it("W2200 draws the dot only when the seam is given a count above 0 (W2205's wiring)", () => {
    mount(2);
    expect(screen.getByTestId('header-unread-dot')).toBeTruthy();
  });
});
