// G51 (W1914, P6.7 clause 1; FU-2894's report control) - BOARDS, HELD (H64). A board is one circle's, one
// institution's or one platform topic's (the server asks the board's scope on every read and write); posts and replies
// are people's own words, each labelled with its typist's role and "not verified" as the server says it; a verse is
// named by its passage id and shown from its verified source; every post carries the report control (G48's named
// moderators). A ruling is asked of a scholar: the server refuses it here and names Ask a Scholar. Nothing is shared
// outside the platform: a post is shared with a person on it by their account's name. Every answer is said as the
// server says it; a held answer is shown as it comes.
// G70 (FU-2935; P6.7 clause 1's in-platform sharing) - the posts shared with the person (GET /shares/mine: only while
// they may still read each one's board), listed with who shared each and when, each post shown as on its board.
import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { act, box, field, head, Legal, Passage, Passages, passagesOf, PostingLinks, ReportControl, small } from './CommunityLinks';
import { Events } from './Events';

type Board = { board: string; scope: string; name: string };
type Post = {
  id: string; kind: string; title: string | null; text: string; passages: Passage[]; author: string; author_role: string;
  label: string; on: string; yours: boolean; taken_down: boolean; reactions: Record<string, number>; mine: string[];
  report: { kind: string; ref: string }; helpful: string | null; helpful_said: string | null; replies?: Post[]; waits?: string | null;
};

const PostView: React.FC<{ p: Post; reactions: string[]; onChange: () => void; say: (s: string) => void }> = ({ p, reactions, onChange, say }) => {
  const [reply, setReply] = useState('');
  const [to, setTo] = useState('');
  const call = (path: string, body: unknown) => apiJson(`/api/v1/qep/community/posts/${encodeURIComponent(p.id)}/${path}`, { method: 'POST', body })
    .then(() => onChange()).catch(e => say(errorMessage(e)));
  return (
    <li className={box} aria-label={p.title ?? 'A reply'}>
      {p.title && <p className="text-xs font-bold text-ink break-words">{p.kind === 'question' ? 'Question: ' : ''}{p.title}</p>}
      <p className="text-xs text-ink break-words"><bdi dir="auto">{p.text}</bdi></p>
      <p className={small}>{p.author} ({p.author_role}) · {p.on} · {p.taken_down ? 'taken down' : p.label}</p>
      <Passages items={p.passages} />
      {p.waits && <p role="status" data-testid="board-post-waits" className="text-xs text-ink break-words">{p.waits}</p>}
      {p.helpful_said && <p className={small}>{p.helpful_said}</p>}
      {!p.taken_down && !p.waits && (
        <div className="flex flex-wrap gap-3">
          {reactions.map(r => (
            <button key={r} type="button" className={act} aria-pressed={p.mine.includes(r)} onClick={() => call('reactions', { reaction: r })}>{r} {p.reactions[r] ?? 0}</button>
          ))}
          <ReportControl kind={p.report.kind} refId={p.report.ref} />
        </div>
      )}
      {p.replies && (
        <ul className="space-y-2 ms-3">
          {p.replies.map(r => (
            <PostView key={r.id} p={r} reactions={reactions} onChange={onChange} say={say} />
          ))}
          {p.yours && p.kind === 'question' && p.replies.map(r => (
            <li key={`h-${r.id}`}><button type="button" className={act} onClick={() => call('helpful', { reply_id: r.id })}>Mark the reply by {r.author} as the one that helped</button></li>
          ))}
        </ul>
      )}
      {p.replies && !p.taken_down && !p.waits && (
        <>
          <form onSubmit={ev => { ev.preventDefault(); if (reply.trim()) void call('replies', { text: reply }).then(() => setReply('')); }}>
            <label className="block text-xs text-ink">Reply
              <textarea aria-label="Your reply" value={reply} maxLength={2000} onChange={e => setReply(e.target.value)} className={field} />
            </label>
            <button type="submit" className={act}>Post the reply</button>
          </form>
          <form onSubmit={ev => { ev.preventDefault(); if (to.trim()) void call('share', { to }).then(() => { setTo(''); say('Shared with a person on the platform.'); }); }}>
            <label className="block text-xs text-ink">Share with a person on this board (their account's name)
              <input aria-label="Share with" value={to} maxLength={120} onChange={e => setTo(e.target.value)} className={field} />
            </label>
            <button type="submit" className={act}>Share</button>
          </form>
        </>
      )}
    </li>
  );
};

type Share = { id: string; by: string; on: string; post: Post };

export const SharedWithMe: React.FC<{ reactions: string[]; say: (s: string) => void }> = ({ reactions, say }) => {
  const [shares, setShares] = useState<Share[] | null>(null);
  const [basis, setBasis] = useState('');
  const [unread, setUnread] = useState('');
  const load = useCallback(() => {
    apiJson<{ shares: Share[]; basis: string }>('/api/v1/qep/community/shares/mine')
      .then(r => { setShares(Array.isArray(r?.shares) ? r.shares : []); setBasis(r?.basis ?? ''); setUnread(''); })
      .catch(e => setUnread(e instanceof ApiError ? e.detail : errorMessage(e)));   // the server's own words
  }, []);
  useEffect(load, [load]);
  if (unread) return <p data-testid="boards-shared-unread" className={small}>Posts shared with you could not be read: {unread}</p>;
  if (shares === null) return null;
  return (
    <section aria-label="Shared with you" data-testid="boards-shared-with-me" className="space-y-2">
      <p className={head}>Shared with you</p>
      {shares.length === 0
        ? <p className={small} data-testid="boards-shared-none">No post has been shared with you.</p>
        : (
          <ul className="space-y-2">
            {shares.map(s => (
              <li key={s.id} className="space-y-1">
                <p className={small}>Shared by {s.by} · {s.on}</p>
                <ul><PostView p={s.post} reactions={reactions} onChange={load} say={say} /></ul>
              </li>
            ))}
          </ul>
        )}
      {basis && <p className={small}>{basis}</p>}
    </section>
  );
};

export const Boards: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [boards, setBoards] = useState<Board[]>([]);
  const [reactions, setReactions] = useState<string[]>([]);
  const [legal, setLegal] = useState<Legal | null>(null);
  const [refused, setRefused] = useState('');
  const [board, setBoard] = useState('');
  const [posts, setPosts] = useState<Post[]>([]);
  const [form, setForm] = useState({ kind: 'post', title: '', text: '', passages: '' });
  const [said, setSaid] = useState('');

  useEffect(() => {
    if (!signedIn) return;
    apiJson<{ boards: Board[]; reactions: string[]; legal: Legal }>('/api/v1/qep/community/boards').then(r => {
      const bs = Array.isArray(r?.boards) ? r.boards : [];
      setBoards(bs); setReactions(Array.isArray(r?.reactions) ? r.reactions : []); setLegal(r?.legal ?? null);
      setBoard(b => b || (bs[0]?.board ?? ''));
    }).catch(e => setRefused(e instanceof ApiError ? e.detail : errorMessage(e)));
  }, [signedIn]);

  const load = useCallback(() => {
    if (!board) return;
    apiJson<{ posts: Post[] }>(`/api/v1/qep/community/boards/${encodeURIComponent(board)}/posts`)
      .then(r => setPosts(Array.isArray(r?.posts) ? r.posts : [])).catch(e => setSaid(errorMessage(e)));
  }, [board]);
  useEffect(load, [load]);

  if (!signedIn) return null;
  if (refused) return <section aria-label="Boards"><p className={head}>Boards</p><p role="alert" className="text-xs text-ink">{refused}</p></section>;
  const send = (ev: React.FormEvent) => {
    ev.preventDefault();
    apiJson<{ post?: Post }>(`/api/v1/qep/community/boards/${encodeURIComponent(board)}/posts`, { method: 'POST', body: { ...form, passages: passagesOf(form.passages) } })
      .then(r => { setForm({ kind: 'post', title: '', text: '', passages: '' }); setSaid(r?.post?.waits ? 'Not on the board yet: it waits for a person.' : 'Posted.'); load(); })
      .catch(e => setSaid(errorMessage(e)));   // a ruling: the server names Ask a Scholar, in its own words
  };
  return (
    <section className="space-y-3" aria-label="Boards">
      <HoldMark id="H64" />
      <p className={head}>Boards</p>
      <label className="block text-xs text-ink">Board
        <select aria-label="Board" value={board} onChange={e => setBoard(e.target.value)} className={field}>
          {boards.map(b => <option key={b.board} value={b.board}>{b.name} ({b.scope})</option>)}
        </select>
      </label>
      <ul className="space-y-2">
        {posts.map(p => <PostView key={p.id} p={p} reactions={reactions} onChange={load} say={setSaid} />)}
      </ul>
      {board && (
        <form className={box} onSubmit={send} aria-label="Write a post">
          <label className="block text-xs text-ink">Kind
            <select aria-label="Kind" value={form.kind} onChange={e => setForm({ ...form, kind: e.target.value })} className={field}>
              <option value="post">A post</option><option value="question">A question to the board (peers answer; a ruling is asked of a scholar)</option>
            </select>
          </label>
          <label className="block text-xs text-ink">Title
            <input aria-label="Title" value={form.title} maxLength={120} onChange={e => setForm({ ...form, title: e.target.value })} className={field} />
          </label>
          <label className="block text-xs text-ink">Your words
            <textarea aria-label="Your words" value={form.text} maxLength={2000} onChange={e => setForm({ ...form, text: e.target.value })} className={field} />
          </label>
          <label className="block text-xs text-ink">Verses by passage id (surah:ayah, comma separated)
            <input aria-label="Passages" value={form.passages} maxLength={60} onChange={e => setForm({ ...form, passages: e.target.value })} className={field} />
          </label>
          <button type="submit" className={act}>Post</button>
          <PostingLinks legal={legal} />
        </form>
      )}
      <p role="status" aria-live="polite" className={small}>{said}</p>
      <SharedWithMe reactions={reactions} say={setSaid} />
      <Events signedIn={signedIn} board={board} />
    </section>
  );
};

export default Boards;
