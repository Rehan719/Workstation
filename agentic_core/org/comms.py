"""AN ENTITY'S CHANNELS AND MESSAGES: THE STORE AND ITS RULES (W2204, merged round R03; P9.4 clauses 1-10).

Served by agentic_core/api/comms.py (/api/v1/org/{vsb_id}/channels). Built and held: hold "organisation channels and
messages" of docs/HOLDS_REGISTER.json opens for the Owner's review accounts only; with sign-in off nothing is kept.

WHO READS A CHANNEL is decided at every call, never kept: the entity's members now (agentic_core/org/membership.py,
W2202: its owner and the holders of its appointed person fills), and of them the channel's own readers -
    direct, group, team, project   the accounts the channel names that are members now (direct: exactly two);
    board                          the owner and the holders of appointed fills in the Board roster's seats, read now;
    announcements                  every member reads; the owner and the members the owner named post.
A fill suspended, ended or left, a seat gone from its roster, or a Board seat whose holder changed, loses its reader
at the next read. An administrator is a reader only through a seat (HQ3, as recommended: a lawful request for
disclosure is answered by the Owner reading the store by hand, recorded). Anyone else is answered exactly as for an
id that names nothing (the api module's NOT_FOUND).

A MESSAGE is a person's words: its author is stamped by the server (the account id) with the display label of their
seat ("the entity's owner" for the owner), never taken from the request; the body is capped (BODY_CAP); a repeat of
the same idempotency key by the same author within a day returns the first message; the sequence number is assigned
under the channel's lock; an edit appends a version; a removal (by the author, or the entity's owner) takes the body
out of the current view and keeps the versions for the channel's readers until the author's erasure. No AI reads or
summarises a message (no use of it is registered in docs/PERMITTED_USE.json).

NOT KEPT: no read receipt to a sender, no typing indicator, presence or last-seen, no per-person count (R01's dignity
census). Each reader's own "read up to" and "delivered up to" are kept for that reader alone; an acknowledgement is
asked for by the author (needs_ack) and only then recorded, and only its author sees who acknowledged.
"DELIVERED UP TO n" claims that every message of the channel up to n was handed to that reader, so it moves only over
an unbroken run (review 2): a fetch that starts at or below it moves it to the last message returned; a stream moves
it, after the connection took each frame, over the frames it took without a hole (a frame dropped from a full queue,
or messages stored before the stream opened and never fetched, stop it); the author's own post moves the author's
markers only when they were caught up. A marker never claims a message nobody handed over.

TWO STORES, each file read whole (an unreadable one is refused, 503, nothing written) and written whole under its lock:
    org/{vsb_id}/channels.json               the entity's channels (_channels_path)
    org/{vsb_id}/messages/{channel_id}/      one channel's messages in fixed-size segments, its id and key buckets, and
                                             its head (its sequence and its readers' own markers) (FU-2816, merged round
                                             G71: see "A CHANNEL'S MESSAGES IN FIXED-SIZE SEGMENTS" below; the folder is
                                             named from _messages_path, where the one document of earlier rounds stood)
Every file is a JSON document written whole, as every store of this tree is (read_json_strict and atomic_write_json under
store_lock), not an append-only JSON-lines file: an edit, a removal, an acknowledgement and a marker each change a
record already written, in its own segment or the head only, so a single post's cost does not grow with the channel. Their retention entries are docs/RETENTION_REGISTER.json's; the erasure
(agentic_core/retention.py) blanks a person's bodies and versions, leaving "removed: erased" where each stood, and
takes their account id from every channel and marker. Nothing here passes a message's body to a log, the UEG chain,
an attestation or an audit writer: the one log line names ids and an event's kind.
"""
from __future__ import annotations

import contextvars
import functools
import hashlib
import logging
import pathlib
import re
import time
import uuid
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

_log = logging.getLogger("agentic_core.org.comms")

HOLD_ID = "H44"
HOLD_WHAT = "organisation channels and messages"
KINDS = ("direct", "group", "team", "project", "board", "announcements", "community")
#  W2210 (merged round G28 (R06); P9.10 clause 1) - A COMMUNITY of practice is a channel kind members join and leave by
#  their own act: its maker is its first member, nobody is added by another, and leaving ends its reads at once (its
#  readers are its members now, as for any named channel)
COMMUNITY = "community"
NAMED_KINDS = ("direct", "group", "team", "project")      # a member makes one, naming its members
OWNER_KINDS = ("board", "announcements")                   # the entity's owner makes one
BODY_CAP = 4000
TITLE_CAP = 120
PAGE_DEFAULT = 50
PAGE_MAX = 200
VERSIONS_CAP = 50              # an edit past this many versions is refused (409): the record stays bounded
NAMED_CAP = 50                 # members a channel may name
LINKS_CAP = 5
KEY_CAP = 80
IDEMPOTENCY_S = 24 * 3600
LINK_KINDS = ("channel", "project")
OWNER_LABEL = "the entity's owner"
ERASED_LABEL = "a removed person"
REMOVED = {"author": "removed by its author", "owner": "removed by the entity's owner", "erased": "removed: erased"}
LINK_CLOSED = "a link you cannot open"
ALREADY = "already received: this is the message first sent with that key, and nothing new was stored"
NOT_ENCRYPTED = ("Messages are stored on the platform's server and are readable by it; they are not end-to-end "
                 "encrypted.")
WHO_READS = ("A channel is read by its members while they are members of this entity, decided at every read. An "
             "administrator is not a reader unless they hold a seat here. No AI reads or summarises messages. Nothing "
             "tells a sender who has read a message: there are no read receipts, typing indicators, presence or "
             "last-seen.")
_ID = re.compile(r"^[a-z]{2,3}-[0-9a-f]{12}$")
_SEAT = re.compile(r"^[a-z][a-z0-9_]{0,47}$")
_KEY = re.compile(r"^[A-Za-z0-9._:-]{1,80}$")


class Refused(Exception):
    """A refusal the route says as it is: (status, detail). Nothing was written when it is raised."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class NotYours(Refused):
    """An id that names nothing this caller reads: answered exactly as an unknown id (the route's NOT_FOUND)."""

    def __init__(self):
        super().__init__(404, "")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _epoch(at: Any) -> float:
    try:
        return time.mktime(time.strptime(str(at), "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    except (TypeError, ValueError):
        return 0.0


def valid_id(x: Any, prefix: str) -> bool:
    return isinstance(x, str) and bool(_ID.match(x)) and x.startswith(prefix + "-")


# ── the stores ──────────────────────────────────────────────────────────────────────────────────────────────────────

def _channels_path(vsb_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "channels.json"))


def _messages_path(vsb_id: str, channel_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "messages", f"{channel_id}.json"))


def _org_root() -> pathlib.Path:
    """The folder every entity's channels live under (the erasure walks it)."""
    return _channels_path("x").parent.parent


def _read(path: pathlib.Path, missing) -> Dict[str, Any]:
    """A store read whole, or Refused(503) with nothing written (an unreadable store is never read as empty)."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        return read_json_strict(path, missing, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None


def _write(path: pathlib.Path, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        atomic_write_json(path, doc)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"{path.name} could not be written ({type(e).__name__}); nothing was changed.") from None


def _lock(path: pathlib.Path):
    from agentic_core.config import store_lock
    return store_lock(path)


def _new_channels() -> Dict[str, Any]:
    return {"channels": []}


def _new_messages() -> Dict[str, Any]:
    return {"seq": 0, "messages": [], "marks": {}}


def read_channels(vsb_id: str) -> List[Dict[str, Any]]:
    doc = _read(_channels_path(vsb_id), _new_channels)
    rows = doc.get("channels")
    if not isinstance(rows, list):
        raise Refused(503, "channels.json could not be read whole (no channel list). Nothing was written.")
    return [c for c in rows if isinstance(c, dict)]


def read_messages(vsb_id: str, channel_id: str) -> Dict[str, Any]:
    """The channel's messages assembled whole, {seq, messages, marks}: for a reader that walks every message (the
    observation counts, the export, the erasure's census). A single post, edit, acknowledgement or marker never calls
    it (FU-2816): those read and write the one segment, index bucket or head they touch."""
    log = open_log(vsb_id, channel_id)
    h = log.head()
    return {"seq": h["seq"], "messages": log.all_messages(h), "marks": h["marks"]}


# ── FU-2816 (merged round G71; P9.4 clause 3): A CHANNEL'S MESSAGES IN FIXED-SIZE SEGMENTS ────────────────────────────
#  A single post no longer reads and writes its channel's whole document, so its cost does not grow with the channel.
#  Each channel is a folder beside where its one document stood (org/{vsb_id}/messages/{channel_id}/), every file in it
#  a small JSON store read whole and written whole by the one writer (atomic_write_json, W1517) under ONE lock per
#  channel (store_lock on its head):
#      head.json        {format, seg_size, seq, marks}: the channel's sequence (the COMMIT POINT: a message whose number
#                       is above it is not in the channel) and each reader's own markers, kept apart from the messages
#      seg/NNNNNN.json  the messages numbered (k-1)*seg_size+1 .. k*seg_size: a post appends to the last segment only
#      ids/XX.json      message id -> number, in 256 buckets by the id's hash (a reply, an edit, a removal, an
#                       acknowledgement and the versions find their message without reading the channel)
#      keys/XX.json     the hash of (author, idempotency key) -> {seq, at}, kept a day: a repeat within a day returns
#                       the first message; no account id or key is written here in the clear
#  A post writes its segment, its id bucket, its key bucket and then the head: four bounded files whatever the channel's
#  length. A post cut off before its head was written is not in the channel (readers stop at the head's sequence) and
#  the next write under the lock drops it from its segment. A channel still in the one-document shape is moved into its
#  segments under its lock at its first read or write (the head records the old document's sha256; the old document
#  is then removed, so the erasure and the export have one shape to reach). An unreadable file is refused (503), never
#  read as empty; a head missing beside segments is refused too (never read as a fresh channel).
#  W-ERASE (FU-3002) - the one exception is the erasure: a channel whose FIRST post was cut off after its segment was
#  written but before its head (or whose head is otherwise gone) has no head to walk, and the erasure refused for every
#  person, so an erased person's words in that post were kept. Inside the erasures (_erasure_walk: erase_messages, and
#  so every pair channel it reaches through this same _Log, and tombstone_imported) such a channel is walked by a head
#  REBUILT IN MEMORY from the segments present (_head_from_segments: every row in every segment file, no markers). It is
#  never written (put_head and append refuse it), nothing of another person is dropped (what was committed cannot be
#  told, so every row is kept), and the person's rows are blanked as G71 blanks them, "removed: erased" where each
#  stood, their idempotency entries taken out of the key buckets. Every other reader and writer still refuses (503).
SEG_SIZE = 200
LOG_FORMAT = "segments-1"
REBUILT = "rebuilt_for_erasure"
_ERASING: contextvars.ContextVar[bool] = contextvars.ContextVar("org_comms_erasing", default=False)


def _erasure_walk(fn):
    """W-ERASE (FU-3002) - an erasure walks a channel whose head is missing beside its segments (see above)."""
    @functools.wraps(fn)
    def run(*a, **k):
        tok = _ERASING.set(True)
        try:
            return fn(*a, **k)
        finally:
            _ERASING.reset(tok)
    return run


def _new_head() -> Dict[str, Any]:
    return {"format": LOG_FORMAT, "seg_size": SEG_SIZE, "seq": 0, "marks": {}}


def _token(*parts: str) -> str:
    return hashlib.sha256("\x00".join(str(p) for p in parts).encode("utf-8")).hexdigest()


class _Log:
    """One channel's segments, indexes and head (see above). Every write happens inside `with log.lock():`."""

    def __init__(self, folder: pathlib.Path, legacy: Optional[pathlib.Path] = None, label: str = "the channel"):
        self.dir = folder
        self.legacy = legacy
        self.label = label
        self.head_path = folder / "head.json"

    def lock(self):
        return _lock(self.head_path)

    def exists(self) -> bool:
        return self.head_path.exists() or (self.dir / "seg").is_dir() or bool(self.legacy and self.legacy.exists())

    # ── reading ──
    def head(self) -> Dict[str, Any]:
        if self.legacy is not None and self.legacy.exists():
            with self.lock():
                self._migrate()
        if not self.head_path.exists() and (self.dir / "seg").is_dir() and any((self.dir / "seg").glob("*.json")):
            if _ERASING.get():                          # W-ERASE (FU-3002): the erasure walks it without a head
                return self._head_from_segments()
            raise Refused(503, f"{self.label}'s head is missing beside its messages; it is not read as empty. "
                               "Nothing was written.")
        if _ERASING.get() and self.head_path.exists() and self._head_doc() is None:
            return self._head_from_segments()           # G82 (FU-3009): a torn head, as a missing one
        h = _read(self.head_path, _new_head)
        if not self._is_head(h):
            raise Refused(503, f"{self.label} could not be read whole. Nothing was written.")
        return h

    def _head_from_segments(self) -> Dict[str, Any]:
        """W-ERASE (FU-3002) - for the erasure only: a head rebuilt in memory from the segments present, covering every
        row of every segment file (its sequence the highest number found, or the last file's first number), with no
        reader's markers. Never written. An unreadable segment is refused (503), as anywhere."""
        top, last = 0, 0
        for p in sorted((self.dir / "seg").glob("*.json")):
            rows = _read(p, {"messages": []}).get("messages")
            if not isinstance(rows, list):
                raise Refused(503, f"{self.label} could not be read whole. Nothing was written.")
            if p.stem.isdigit():
                last = max(last, int(p.stem))
            top = max([top] + [m["seq"] for m in rows if isinstance(m, dict) and isinstance(m.get("seq"), int)
                               and not isinstance(m.get("seq"), bool)])
        h = _new_head()
        h["seq"] = max(top, (last - 1) * h["seg_size"] + 1 if last else 0)
        h[REBUILT] = True
        return h

    def _seg_path(self, k: int) -> pathlib.Path:
        return self.dir / "seg" / f"{k:06d}.json"

    @staticmethod
    def seg_of(h: Dict[str, Any], seq: int) -> int:
        return (int(seq) - 1) // h["seg_size"] + 1

    def segment(self, k: int, h: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Segment k's committed messages (numbers at most the head's)."""
        doc = _read(self._seg_path(k), {"messages": []})
        rows = doc.get("messages")
        if not isinstance(rows, list):
            raise Refused(503, f"{self.label} could not be read whole. Nothing was written.")
        return [m for m in rows if isinstance(m, dict) and isinstance(m.get("seq"), int) and 0 < m["seq"] <= h["seq"]]

    def all_messages(self, h: Dict[str, Any]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for k in range(1, self.seg_of(h, h["seq"]) + 1 if h["seq"] else 1):
            out.extend(self.segment(k, h))
        return out

    def between(self, h: Dict[str, Any], lo: int, hi: int) -> List[Dict[str, Any]]:
        """The messages numbered lo..hi (inclusive), oldest first, reading only the segments that hold them."""
        hi = min(hi, h["seq"])
        if hi < lo or hi < 1:
            return []
        lo = max(lo, 1)
        out: List[Dict[str, Any]] = []
        for k in range(self.seg_of(h, lo), self.seg_of(h, hi) + 1):
            out.extend(m for m in self.segment(k, h) if lo <= m["seq"] <= hi)
        return sorted(out, key=lambda m: m["seq"])

    def _bucket(self, kind: str, token: str) -> pathlib.Path:
        return self.dir / kind / f"{_token(token)[:2]}.json"

    def _bucket_doc(self, path: pathlib.Path, key: str) -> Dict[str, Any]:
        doc = _read(path, {key: {}})
        if not isinstance(doc.get(key), dict):
            raise Refused(503, f"{self.label} could not be read whole. Nothing was written.")
        return doc

    def seq_of(self, message_id: Any, h: Dict[str, Any]) -> Optional[int]:
        if not isinstance(message_id, str) or not message_id:
            return None
        n = self._bucket_doc(self._bucket("ids", message_id), "ids")["ids"].get(message_id)
        return n if isinstance(n, int) and 0 < n <= h["seq"] else None

    def get(self, message_id: Any, h: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        n = self.seq_of(message_id, h)
        if n is None:
            return None
        return next((m for m in self.segment(self.seg_of(h, n), h)
                     if m.get("seq") == n and m.get("message_id") == message_id), None)

    def by_key(self, author: str, key: str, h: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """The message this author first sent with this key within a day, or None."""
        tok = _token(author, key)
        row = self._bucket_doc(self._bucket("keys", tok), "keys")["keys"].get(tok)
        if not isinstance(row, dict) or not isinstance(row.get("seq"), int) or not 0 < row["seq"] <= h["seq"]:
            return None
        m = next((x for x in self.segment(self.seg_of(h, row["seq"]), h) if x.get("seq") == row["seq"]), None)
        if m is None or m.get("author") != author or m.get("idempotency_key") != key \
                or _epoch(m.get("at")) < time.time() - IDEMPOTENCY_S:
            return None
        return m

    # ── writing (inside the lock) ──
    def append(self, rows: List[Dict[str, Any]], h: Dict[str, Any]) -> int:
        """Append messages numbered h.seq+1.. in order: their segments, id and key buckets, then the head (the commit).
        How many files were written."""
        if not rows:
            return 0
        if h.get(REBUILT):
            raise Refused(503, f"{self.label}'s head is missing beside its messages; nothing was written.")
        writes = 0
        by_seg: Dict[int, List[Dict[str, Any]]] = {}
        for m in rows:
            by_seg.setdefault(self.seg_of(h, m["seq"]), []).append(m)
        for k, ms in sorted(by_seg.items()):
            have = self.segment(k, h)               # a post cut off before its head was written is dropped here
            _write(self._seg_path(k), {"messages": have + ms})
            writes += 1
        ids: Dict[pathlib.Path, Dict[str, int]] = {}
        keys: Dict[pathlib.Path, Dict[str, Dict[str, Any]]] = {}
        for m in rows:
            ids.setdefault(self._bucket("ids", m["message_id"]), {})[m["message_id"]] = m["seq"]
            if m.get("author") and m.get("idempotency_key"):
                tok = _token(m["author"], m["idempotency_key"])
                keys.setdefault(self._bucket("keys", tok), {})[tok] = {"seq": m["seq"], "at": m["at"]}
        for path, add in ids.items():
            doc = self._bucket_doc(path, "ids")
            doc["ids"].update(add)
            _write(path, doc)
            writes += 1
        cut = time.time() - IDEMPOTENCY_S
        for path, add in keys.items():
            doc = self._bucket_doc(path, "keys")
            doc["keys"] = {t: r for t, r in doc["keys"].items() if isinstance(r, dict) and _epoch(r.get("at")) >= cut}
            doc["keys"].update(add)
            _write(path, doc)
            writes += 1
        h["seq"] = rows[-1]["seq"]
        _write(self.head_path, h)
        return writes + 1

    def put_segment(self, k: int, rows: List[Dict[str, Any]]) -> None:
        _write(self._seg_path(k), {"messages": rows})

    def put_head(self, h: Dict[str, Any]) -> None:
        if h.get(REBUILT):                              # W-ERASE: a head rebuilt for the erasure is never written
            raise Refused(503, f"{self.label}'s head is missing beside its messages; nothing was written.")
        _write(self.head_path, h)

    def forget_keys(self, seqs: Set[int], tokens: Iterable[str] = ()) -> int:
        """Take the idempotency entries of these messages (by number, or by their token) out of every key bucket (the
        erasure). How many."""
        n = 0
        toks = set(tokens)
        for path in sorted((self.dir / "keys").glob("*.json")) if (self.dir / "keys").is_dir() else []:
            doc = self._bucket_doc(path, "keys")
            kept = {t: r for t, r in doc["keys"].items()
                    if not (t in toks or (isinstance(r, dict) and r.get("seq") in seqs))}
            if len(kept) != len(doc["keys"]):
                n += len(doc["keys"]) - len(kept)
                _write(path, {"keys": kept})
        return n

    def drop_uncommitted(self, h: Dict[str, Any]) -> int:
        """Review 1 of G71 - what a post cut off before its head left on disk (its row in a segment, possibly a segment
        past the head's last, and its id and key entries) taken out now, inside the lock: such a row is not in the
        channel, but its words and its author's id stayed in the file until the channel's next post, so an erasure
        that walked only the committed segments left them there. The erasures call this first. How many rows."""
        n = 0
        self._sweep_temp()
        live: Set[str] = set()                          # W-ERASE review 1: the key tokens a kept row still answers to
        seg = self.dir / "seg"
        for p in sorted(seg.glob("*.json")) if seg.is_dir() else []:
            rows = _read(p, {"messages": []}).get("messages")
            if not isinstance(rows, list):
                raise Refused(503, f"{self.label} could not be read whole. Nothing was written.")
            kept = [m for m in rows if isinstance(m, dict) and isinstance(m.get("seq"), int)
                    and 0 < m["seq"] <= h["seq"]]
            live.update(_token(m["author"], m["idempotency_key"]) for m in kept
                        if m.get("author") and m.get("idempotency_key"))
            if len(kept) != len(rows):
                n += len(rows) - len(kept)
                _write(p, {"messages": kept})
        for kind in ("ids", "keys"):
            folder = self.dir / kind
            for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
                doc = self._bucket_doc(p, kind)

                def committed(t: str, r: Any) -> bool:
                    s = r.get("seq") if isinstance(r, dict) else r
                    if kind == "keys" and t not in live:    # W-ERASE review 1: a cut-off post's key whose number a
                        return False                        # later post took (no kept row answers to it) goes too
                    return isinstance(s, int) and not isinstance(s, bool) and 0 < s <= h["seq"]
                kept_b = {t: r for t, r in doc[kind].items() if committed(t, r)}
                if len(kept_b) != len(doc[kind]):
                    _write(p, {kind: kept_b})
        return n

    def _sweep_temp(self) -> None:
        """W-ERASE review 1 - a writer killed inside atomic_write_json (before its replace) leaves its temporary file
        (".<name>.<random>.tmp") beside the store, holding the whole document it was writing: a post's words and its
        author's id. Every write of this channel happens inside its lock, which the erasure holds, so any such file
        here now is a dead writer's: taken out, never read."""
        import os as _os
        found = list(self.dir.rglob(".*.tmp")) if self.dir.is_dir() else []
        if self.legacy is not None and self.legacy.parent.is_dir():
            found += list(self.legacy.parent.glob(f".{self.legacy.name}.*.tmp"))
        for p in found:
            if p.is_file() and p.name.startswith(".") and p.name.endswith(".tmp"):
                try:
                    _os.unlink(p)
                except OSError as e:
                    raise Refused(503, f"{self.label} could not be cleared ({type(e).__name__}). "
                                       "Nothing more was written.") from None

    def _migrate(self) -> None:
        """A channel still in the one-document shape moved into its segments (inside the lock)."""
        import hashlib as _h
        legacy = self.legacy
        if legacy is None or not legacy.exists():
            return
        raw = legacy.read_bytes()
        sha = _h.sha256(raw).hexdigest()
        if self.head_path.exists():
            h = _read(self.head_path, _new_head)
            if h.get("migrated_from_sha256") == sha:  # moved already, cut off before the old document was removed
                legacy.unlink()
                return
            raise Refused(503, f"{self.label} has an older document beside its segments that is not the one it was "
                               "moved from; neither is read. Nothing was written.")
        doc = _read(legacy, _new_messages)
        if not isinstance(doc.get("messages"), list) or not isinstance(doc.get("marks"), dict) \
                or not isinstance(doc.get("seq"), int):
            raise Refused(503, f"{legacy.name} could not be read whole. Nothing was written.")
        rows = sorted((m for m in doc["messages"] if isinstance(m, dict) and isinstance(m.get("seq"), int)
                       and m["seq"] > 0), key=lambda m: m["seq"])
        h = _new_head()
        h["marks"] = doc["marks"]
        h["seq"] = 0
        h["migrated_from_sha256"] = sha
        top = max([doc["seq"]] + [m["seq"] for m in rows])
        if rows:
            #  Review 2 (G71) - the stage starts at 0, so a segment left by a move cut off before its head is
            #  dropped, not read beside the messages written again (which kept every message twice)
            stage = dict(h)
            stage["seq"] = 0
            self.append(rows, stage)
        h["seq"] = top
        _write(self.head_path, h)
        legacy.unlink()
        _log.info("org comms: a channel moved into segments (%s messages)", len(rows))

    #  G77 (FU-3026, the landing tree's row) - A TORN SEGMENT NO LONGER REFUSES THE ERASURE. A segment file that is not
    #  whole JSON (a write torn by a crash outside atomic_write_json, a disk fault) was refused (503) by every reader, so
    #  the erasure, which walks every channel of every entity, refused for every person and the erased person's words,
    #  id and key stayed. The erasures (erase_messages, erase_between, tombstone_imported) call repair_torn first, inside
    #  the channel's lock: each torn segment is REBUILT from what can be read (every message object whole before the
    #  tear, read in order), the unreadable rest DROPPED, never kept anywhere (it may hold the erased person's words), and
    #  the act recorded in the channel's repairs.json (when, which segment, how many messages were kept, how many bytes
    #  were lost and their sha256: never a word, an id or a key) and logged. The rebuilt segment is then walked as any
    #  other, so the person's readable posts are blanked as G71 blanks them. Every other reader still refuses a torn
    #  segment (503): only an erasure repairs.
    #  G82 (FU-3009) - A TORN ID OR KEY BUCKET, OR A TORN HEAD, NO LONGER REFUSES THE ERASURE EITHER. After the segments,
    #  each torn ids/ bucket is rebuilt from the segments' rows and each torn keys/ bucket from the rows of the last
    #  day (review 1 of G82: emptied, a post sent again with its key that day was stored twice). A torn head cannot
    #  be trusted for what was committed and its bytes can hold a reader's account id, so they are replaced by a marker,
    #  {format, torn}, that is no head: it carries no sequence, every ordinary reader and writer still refuses the
    #  channel (503, never read as a fresh one), and the erasure walks it by the head rebuilt in memory, never written
    #  (as W-ERASE's). Each repair is recorded in repairs.json with a sha256 and a byte count, never a word, id or key;
    #  a repairs.json that is itself torn is begun again, saying so.
    #  G82 (FU-3025) - THE REPAIR BY A PERSON IN IT (repair_head, asked through repair_channel and between_repair): a
    #  channel whose head is missing or torn is given one written from the segments present, every row in them taken as
    #  committed, with the last number typed back. WHO (OWNER RULING 2026-12-26, "Yes, only people in it"; G164, FU-3068):
    #  a reader of the channel - either person of a private one; for a channel two entities share, a member of either who
    #  has written in it. Nobody else, the entity's owner and an administrator included, is told the channel exists; the
    #  others in it are told (last_repair, shown to its readers), and it is recorded with who did it (their account id,
    #  taken out by their erasure: forget_repairer). It drops no message, author, or live key: the rows stay as they are
    #  for the erasure to find, the id buckets are written again from them, and the key buckets from the rows of the last
    #  day. The readers' own markers are lost with the head (each starts again). A torn segment is not repaired by it.
    REPAIRS = "repairs.json"
    TORN = "torn"                                       # the marker's key: a head.json that says it is not a head

    @staticmethod
    def _salvage(raw: bytes) -> Tuple[List[Dict[str, Any]], int]:
        """The message objects readable whole, in order, from a torn segment's bytes, and how many bytes were lost."""
        import json as _json
        text = raw.decode("utf-8", errors="replace")
        at = text.find('"messages"')
        pos = text.find("[", at) if at >= 0 else -1
        rows: List[Dict[str, Any]] = []
        if pos < 0:
            return rows, len(raw)
        dec, pos, good = _json.JSONDecoder(), pos + 1, pos + 1
        while pos < len(text):
            while pos < len(text) and text[pos] in " \t\r\n,":
                pos += 1
            if pos >= len(text) or text[pos] == "]":
                break
            try:
                obj, pos = dec.raw_decode(text, pos)
            except ValueError:
                break
            if isinstance(obj, dict):
                rows.append(obj)
            good = pos
        return rows, max(0, len(raw) - len(text[:good].encode("utf-8")))

    def repair_torn(self) -> int:
        """G77 (FU-3026), G82 (FU-3009) - for the erasures only, inside the lock: each torn segment rebuilt from what can
        be read, the rest dropped and recorded; then each torn id bucket rebuilt from the segments, each torn key bucket
        from the last day's rows, and a torn head's bytes replaced by the marker (see above). How many files were repaired."""
        seg = self.dir / "seg"
        done = 0
        for p in sorted(seg.glob("*.json")) if seg.is_dir() else []:
            raw = self._torn_bytes(p, "messages", list)
            if raw is None:
                continue
            rows, lost = self._salvage(raw)
            rec = {"at": _now(), "segment": p.name, "kept_messages": len(rows), "lost_bytes": lost,
                   "lost_sha256": hashlib.sha256(raw).hexdigest(),
                   "why": "a torn segment rebuilt for an erasure from what could be read; the rest dropped, not kept"}
            log_path = self.dir / self.REPAIRS
            past = self._past_repairs()
            #  the lost messages' id and key entries go too (their row is gone; a key token names its author)
            size = SEG_SIZE
            try:
                hd = _read(self.head_path, _new_head) if self.head_path.exists() else {}
                size = hd["seg_size"] if isinstance(hd.get("seg_size"), int) and hd["seg_size"] > 0 else SEG_SIZE
            except (Refused, KeyError):
                pass
            k = int(p.stem) if p.stem.isdigit() else 0
            kept_seqs = {m.get("seq") for m in rows}
            lost_seqs = {q for q in range((k - 1) * size + 1, k * size + 1) if q not in kept_seqs} if k else set()
            rec["index_entries_dropped"] = 0
            _write(log_path, {"repairs": past + [rec]})      # the record first: a repair is never unrecorded
            _write(p, {"messages": rows})
            for kind in ("ids", "keys"):
                folder = self.dir / kind
                for b in sorted(folder.glob("*.json")) if folder.is_dir() else []:
                    if self._torn_bytes(b, kind, dict) is not None:
                        continue                        # G82 (FU-3009): a torn bucket is rebuilt below
                    bd = self._bucket_doc(b, kind)

                    def gone(r: Any) -> bool:
                        q = r.get("seq") if isinstance(r, dict) else r
                        return q in lost_seqs
                    kept_b = {t: r for t, r in bd[kind].items() if not gone(r)}
                    if len(kept_b) != len(bd[kind]):
                        rec["index_entries_dropped"] += len(bd[kind]) - len(kept_b)
                        _write(b, {kind: kept_b})
            if rec["index_entries_dropped"]:
                _write(log_path, {"repairs": past + [rec]})
            _log.warning("org comms: a torn segment rebuilt for an erasure (%s kept, %s bytes lost)", len(rows), lost)
            done += 1
        return done + self._repair_buckets("an erasure") + self._scrub_torn_head()

    def _torn_bytes(self, p: pathlib.Path, key: str, kind: type) -> Optional[bytes]:
        """The bytes of a store of this channel that is not whole JSON of its shape ({key: a `kind`}), or None when it is
        whole. A file the OS will not hand over is refused (503): unread is not torn."""
        from agentic_core.config import StoreUnavailable, read_json_strict
        try:
            if isinstance(read_json_strict(p, {key: kind()}, expect=dict).get(key), kind):
                return None
        except StoreUnavailable:
            pass
        try:
            return p.read_bytes()
        except OSError as e:
            raise Refused(503, f"{self.label} could not be read ({type(e).__name__}). Nothing was written.") from None

    def _past_repairs(self) -> List[Dict[str, Any]]:
        """The repairs recorded so far; a record that is itself torn is begun again, saying so (it holds numbers and
        hashes only, and a torn one never refuses an erasure)."""
        p = self.dir / self.REPAIRS
        raw = self._torn_bytes(p, "repairs", list) if p.exists() else None
        if raw is None:
            return list(_read(p, {"repairs": []})["repairs"])
        return [{"at": _now(), "file": self.REPAIRS, "lost_bytes": len(raw), "lost_sha256": hashlib.sha256(raw).hexdigest(),
                 "why": "the record of earlier repairs was torn and is begun again here"}]

    def _record_repair(self, rec: Dict[str, Any]) -> None:
        _write(self.dir / self.REPAIRS, {"repairs": self._past_repairs() + [{"at": _now(), **rec}]})

    def _rows_present(self) -> List[Dict[str, Any]]:
        """Every numbered row of every segment file, whatever the head says; a torn segment is refused (503)."""
        seg, out = self.dir / "seg", []
        for p in sorted(seg.glob("*.json")) if seg.is_dir() else []:
            rows = _read(p, {"messages": []}).get("messages")
            if not isinstance(rows, list):
                raise Refused(503, f"{self.label} could not be read whole. Nothing was written.")
            out += [m for m in rows if isinstance(m, dict) and isinstance(m.get("seq"), int)
                    and not isinstance(m.get("seq"), bool) and m["seq"] > 0]
        return sorted(out, key=lambda m: m["seq"])

    def _repair_buckets(self, for_what: str) -> int:
        """G82 (FU-3009) - each torn ids/ bucket written again from the segments' rows, each torn keys/ bucket from the
        rows of the last day, each recorded first. How many."""
        done, rows = 0, None
        for kind in ("ids", "keys"):
            folder = self.dir / kind
            for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
                raw = self._torn_bytes(p, kind, dict)
                if raw is None:
                    continue
                rows = self._rows_present() if rows is None else rows
                if kind == "ids":
                    new = {m["message_id"]: m["seq"] for m in rows if isinstance(m.get("message_id"), str)
                           and self._bucket("ids", m["message_id"]) == p}
                else:                                   # review 1 of G82: a day's keys written again from their rows,
                    new = {t: r for t, r in self._key_entries(rows).items()     # so a post re-sent is not stored twice
                           if self._bucket("keys", t) == p}
                self._record_repair({"file": f"{kind}/{p.name}", "kept_entries": len(new), "lost_bytes": len(raw),
                                     "lost_sha256": hashlib.sha256(raw).hexdigest(),
                                     "why": f"a torn {'id' if kind == 'ids' else 'key'} bucket rebuilt from the "
                                            f"segments{'' if kind == 'ids' else ' (the last day)'} for {for_what}"})
                _write(p, {kind: new})
                _log.warning("org comms: a torn %s bucket repaired for %s", kind, for_what)
                done += 1
        return done

    def _key_entries(self, rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """The idempotency entries of the rows sent within the last day, by token (as append writes them)."""
        cut = time.time() - IDEMPOTENCY_S
        return {_token(m["author"], m["idempotency_key"]): {"seq": m["seq"], "at": m["at"]} for m in rows
                if m.get("author") and m.get("idempotency_key") and _epoch(m.get("at")) >= cut}

    def _head_doc(self) -> Optional[Dict[str, Any]]:
        """head.json when it is a whole head, else None (missing, torn, or the marker that says it was torn)."""
        from agentic_core.config import StoreUnavailable, read_json_strict
        if not self.head_path.exists():
            return None
        try:
            h = read_json_strict(self.head_path, _new_head, expect=dict)
        except StoreUnavailable:
            try:
                self.head_path.read_bytes()             # unread is not torn
            except OSError as e:
                raise Refused(503, f"{self.label} could not be read ({type(e).__name__}). "
                                   "Nothing was written.") from None
            return None
        return h if self._is_head(h) else None

    @staticmethod
    def _is_head(h: Any) -> bool:
        return (isinstance(h, dict) and isinstance(h.get("seq"), int) and not isinstance(h.get("seq"), bool)
                and h["seq"] >= 0 and isinstance(h.get("marks"), dict) and isinstance(h.get("seg_size"), int)
                and h["seg_size"] >= 1)

    def _scrub_torn_head(self) -> int:
        """G82 (FU-3009) - a torn head's bytes (they can hold a reader's account id) replaced by the marker: 0 or 1."""
        if not self.head_path.exists() or self._head_doc() is not None:
            return 0
        raw = self.head_path.read_bytes()
        marker = {"format": LOG_FORMAT, self.TORN: True}
        try:
            import json as _json
            if _json.loads(raw.decode("utf-8")) == marker:
                return 0
        except ValueError:
            pass
        self._record_repair({"file": "head.json", "lost_bytes": len(raw), "lost_sha256": hashlib.sha256(raw).hexdigest(),
                             "why": "a torn head's bytes taken out for an erasure; the channel stays closed until a "
                                    "person in it repairs it"})
        _write(self.head_path, marker)
        _log.warning("org comms: a torn head's bytes taken out for an erasure (%s bytes)", len(raw))
        return 1

    def forget_repairer(self, account_id: str) -> int:
        """G164 - for the erasures, inside the lock: the person's account id and label taken out of each repair they made;
        a torn record of repairs (its bytes can hold the id) is begun again, saying so. How many records were changed."""
        p = self.dir / self.REPAIRS
        if not p.exists():
            return 0
        torn, rows = self._torn_bytes(p, "repairs", list) is not None, self._past_repairs()
        mine = [r for r in rows if isinstance(r, dict) and r.get("by") == account_id]
        for r in mine:
            r.update(by=None, by_label=ERASED_LABEL)
        if mine or torn:
            _write(p, {"repairs": rows})
        return len(mine)

    def last_repair(self) -> Optional[Dict[str, Any]]:
        """The latest repair a person in the channel made, or None (none made, none finished, or the record cannot be read).
        G164 review 2 - one that was begun (recorded first, `finished` False) and cut off is told only once the channel is
        whole: a repair that did not happen is never said to have."""
        p = self.dir / self.REPAIRS
        try:
            rows = _read(p, {"repairs": []})["repairs"] if p.exists() else []
        except (Refused, KeyError):
            return None
        if not isinstance(rows, list):
            return None
        made = [r for r in rows if isinstance(r, dict) and r.get("by_label")]
        if made and made[-1].get("finished") is False:
            try:
                if self._head_doc() is None or self._torn_buckets():
                    made = [r for r in made if r.get("finished") is not False]
            except Refused:
                return None
        return made[-1] if made else None

    def _torn_buckets(self) -> List[pathlib.Path]:
        return [p for kind in ("ids", "keys") if (self.dir / kind).is_dir()
                for p in sorted((self.dir / kind).glob("*.json")) if self._torn_bytes(p, kind, dict) is not None]

    def repair_head(self, confirm: Optional[int], by: str, by_label: str, by_entity: str) -> Dict[str, Any]:
        """G82 (FU-3025) - inside the lock, by the own act of a person in the channel (`by`, checked by the
        caller): a missing or torn head written from the segments present, and every torn or incomplete id and key bucket from their rows (see above). Refused (409) with
        nothing written when nothing is wrong, or until the last number it would take is typed back; refused (503) while
        a segment is torn. What it took as committed."""
        if self.legacy is not None and self.legacy.exists():
            self.head()                                 # the one-document file is moved, or refused, by its own rule
        h = self._head_doc()
        torn = self._torn_buckets()
        if h is not None and not torn:
            raise Refused(409, "This channel's record is whole, so there is nothing to repair. Nothing was changed.")
        if h is None and not self.exists():
            raise Refused(409, "This channel holds no messages, so there is nothing to repair. Nothing was changed.")
        rows = self._rows_present()
        if h is not None:
            rows = [m for m in rows if m["seq"] <= h["seq"]]
        seqs = [m["seq"] for m in rows]
        if len(set(seqs)) != len(seqs):
            raise Refused(409, "Two messages of this channel carry the same number, so what was sent cannot be told "
                               "from what is here. Nothing was changed.")
        last = h["seq"] if h is not None else (seqs[-1] if seqs else 0)
        took = {"messages": len(rows), "first": seqs[0] if seqs else 0, "last": last,
                "numbers_with_no_message": last - len(rows),
                "head": "kept" if h is not None else "written again from the messages present",
                "readers_markers": "kept" if h is not None else "lost with the head: each reader starts again"}
        if isinstance(confirm, bool) or confirm != last:
            raise Refused(409, f"Not done: this takes the {len(rows)} message(s) present, numbered up to {last}, as the "
                               f"channel's own, a post that was cut off among them, and it cannot be undone. To do it, "
                               f"type back the last number, {last} (confirm_last). Nothing was changed.")
        self._record_repair({"file": "head.json" if h is None else "ids, keys", **took,
                             "by": by, "by_label": by_label, "by_entity": by_entity, "finished": False,
                             "why": "repaired by a person in the channel, the last number typed back"})
        try:
            self._put_back(h, rows, torn, last)
        except Refused as e:                            # a full disk half way: said as it is, and asked again it goes on
            raise Refused(503, f"The repair was not finished: {e.detail.split(';')[0]}. No message was changed. Free the "
                               "disk, or ask for the repair again.") from None
        try:
            past = self._past_repairs()
            past[-1]["finished"] = True
            _write(self.dir / self.REPAIRS, {"repairs": past})
        except Refused:                                 # the repair is made; last_repair reads that the channel is whole
            pass
        _log.warning("org comms: a channel repaired by a person in it (%s message(s), last %s)", len(rows), last)
        return took

    def _put_back(self, h: Optional[Dict[str, Any]], rows: List[Dict[str, Any]], torn: List[pathlib.Path], last: int) -> None:
        """repair_head's writes: the buckets from the rows, then the head, the commit, last."""
        ids: Dict[pathlib.Path, Dict[str, Any]] = {}
        keys: Dict[pathlib.Path, Dict[str, Any]] = {}
        for m in rows:
            if isinstance(m.get("message_id"), str):
                ids.setdefault(self._bucket("ids", m["message_id"]), {})[m["message_id"]] = m["seq"]
        for tok, r in self._key_entries(rows).items():
            keys.setdefault(self._bucket("keys", tok), {})[tok] = r
        for kind, want in (("ids", ids), ("keys", keys)):
            for p in torn:
                if p.parent.name == kind:
                    want.setdefault(p, {})
            for p, add in want.items():
                have = {} if p in torn else dict(self._bucket_doc(p, kind)[kind])
                if p in torn or any(have.get(t) != r for t, r in add.items()):
                    _write(p, {kind: {**have, **add}})
        if h is None:                                   # the commit, last
            h = _new_head()
            h["seq"] = last
            _write(self.head_path, h)


def _log_dir(vsb_id: str, channel_id: str) -> pathlib.Path:
    p = _messages_path(vsb_id, channel_id)
    return p.with_name(p.stem)


def open_log(vsb_id: str, channel_id: str) -> _Log:
    """The channel's store (FU-2816): its folder of segments, and the one-document file it may still be moved from."""
    return _Log(_log_dir(vsb_id, channel_id), _messages_path(vsb_id, channel_id), f"{channel_id}'s messages")


def channel_ids_kept(vsb_id: str) -> List[str]:
    """Every channel id the entity's message store holds, in either shape (the erasure and the census walk these)."""
    folder = _messages_path(vsb_id, "x").parent
    if not folder.is_dir():
        return []
    ids = {p.stem for p in folder.glob("*.json")} | {p.name for p in folder.iterdir() if p.is_dir()}
    return sorted(ids)


def message_by_id(vsb_id: str, channel_id: str, message_id: Any) -> Optional[Dict[str, Any]]:
    """One message of the channel by its id, read from its own segment (None when it names none)."""
    log = open_log(vsb_id, channel_id)
    return log.get(message_id, log.head())


def stored_in_channels(vsb_id: str) -> int:
    """How many messages the entity's channels hold (R10's census): each channel's head, not its messages."""
    return sum(open_log(vsb_id, cid).head()["seq"] for cid in channel_ids_kept(vsb_id))


# ── who is here now ─────────────────────────────────────────────────────────────────────────────────────────────────

class Here:
    """The entity's members at the moment of one read: who they are, by account id, and how each is labelled. Read
    once per call (and once per delivery batch by the stream), never kept."""

    def __init__(self, vsb_id: str, accounts: Optional[Dict[str, Any]] = None):
        from agentic_core.api import people
        from agentic_core.config import read_json_strict, StoreUnavailable
        from agentic_core.org import membership
        self.vsb_id = vsb_id
        self.vsb = membership.entity_record(vsb_id)
        self.ids: Set[str] = set()
        self.board: Set[str] = set()
        self.labels: Dict[str, str] = {}
        self.seat_of: Dict[str, str] = {}
        self.owner_id: Optional[str] = None
        if self.vsb is None:
            return
        try:
            m = membership.members(vsb_id)
            held = read_json_strict(people._seats_path(), dict, expect=dict).get(vsb_id) or {}
        except StoreUnavailable as e:
            raise Refused(503, f"{e}. Nothing was written.") from None
        if accounts is None:
            from agentic_core.auth import core
            accounts = core._load_users()
        #  W2703 - the owner is the account the entity is bound to (its id), never whoever holds the owner's name now
        if m.owner_account:
            oid = m.owner_account
            if isinstance(oid, str) and oid:
                self.owner_id = oid
                self.ids.add(oid)
                self.board.add(oid)
                self.labels[oid] = OWNER_LABEL
        seats = {s["seat_id"]: s for s in people.roster_seats(self.vsb)}
        for sid, f in held.items() if isinstance(held, dict) else ():
            if sid not in seats or not isinstance(f, dict) or people.state_of(f) != people.APPOINTED:
                continue
            aid = str(f.get("account_id") or "")
            if not aid or aid not in m.holders:
                continue
            self.ids.add(aid)
            self.seat_of.setdefault(aid, sid)
            self.labels.setdefault(aid, f"{f.get('label') or 'a member'} ({seats[sid]['title']})")
            if seats[sid].get("source") == "board":
                self.board.add(aid)

    def account_for_seat(self, seat: str) -> Optional[str]:
        if seat == "owner":
            return self.owner_id
        return next((a for a, s in self.seat_of.items() if s == seat), None)

    def label(self, account_id: Optional[str]) -> str:
        return self.labels.get(str(account_id or ""), "a former member")


def known_here(vsb_id: str, user: Any) -> bool:
    """W2204 review 1 - asked only when the entity's members cannot be read (the seats store is unreadable): whether
    this caller already knows the entity, so that its 503 tells them nothing new. The entity's owner (its own record),
    or an account an entity's channel store names (a channel's members, posters or maker; a message's author or a
    reader's own markers), read from the stores that can be read. Anyone else is answered exactly as for an id that
    names nothing (the route's NOT_FOUND): a broken store never tells a stranger that the entity exists."""
    from agentic_core.org import membership
    if not isinstance(user, dict):
        return False
    vsb = membership.entity_record(vsb_id)
    if vsb is None:
        return False
    name, me = user.get("username"), str(user.get("user_id") or "")
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - the entity's owner by its account id
    if isinstance(name, str) and name and _oi2703.bound(vsb) and _oi2703.bound(vsb) == _oi2703.account_id_of(user):
        return True
    if not me:
        return False
    try:
        for c in read_channels(vsb_id):
            if me in (c.get("members") or []) or me in (c.get("posters") or []) or c.get("created_by") == me:
                return True
    except Refused:
        pass
    for cid in channel_ids_kept(vsb_id):                # FU-2816: each channel's head and segments
        try:
            doc = read_messages(vsb_id, cid)
        except Refused:
            continue
        if me in (doc.get("marks") or {}) or any(isinstance(m, dict) and m.get("author") == me
                                                  for m in doc.get("messages") or []):
            return True
    return False


def readers(channel: Dict[str, Any], here: Here) -> Set[str]:
    """The channel's readers now (see the module's words)."""
    kind = channel.get("kind")
    if kind == "board":
        return set(here.board)
    if kind == "announcements":
        return set(here.ids)
    return {str(a) for a in channel.get("members") or []} & here.ids


def posters(channel: Dict[str, Any], here: Here) -> Set[str]:
    if channel.get("kind") == "announcements":
        return ({here.owner_id} if here.owner_id else set()) | (
            {str(a) for a in channel.get("posters") or []} & here.ids)
    return readers(channel, here)


def find_channel(vsb_id: str, channel_id: str, me: str, here: Here) -> Dict[str, Any]:
    """The channel, if this caller reads it now; NotYours otherwise (and for an id that names none)."""
    if not valid_id(channel_id, "ch"):
        raise NotYours()
    c = next((x for x in read_channels(vsb_id) if x.get("channel_id") == channel_id), None)
    if c is None or me not in readers(c, here):
        raise NotYours()
    return c


# ── what a reader is shown ──────────────────────────────────────────────────────────────────────────────────────────

def channel_shown(c: Dict[str, Any], here: Here, me: str, marks: Optional[Dict[str, Any]] = None,
                  last_seq: Optional[int] = None) -> Dict[str, Any]:
    """A channel as one of its readers sees it: its members by their labels (never an account id), and the caller's
    own markers only."""
    mine = (marks or {}).get(me) if isinstance(marks, dict) else None
    mine = mine if isinstance(mine, dict) else {}
    return {"channel_id": c["channel_id"], "kind": c["kind"], "title": c.get("title") or "",
            "members": sorted(here.label(a) for a in readers(c, here)),
            "archived": bool(c.get("archived_at")), "may_post": (not c.get("archived_at")) and me in posters(c, here),
            "last_seq": last_seq, "yours": {"read_up_to": int(mine.get("read") or 0),
                                            "delivered_up_to": int(mine.get("delivered") or 0)}}


def _link_shown(link: Dict[str, Any], vsb_id: str, user: Dict[str, Any], me: str, here: Here) -> Dict[str, Any]:
    """A link to an existing record, rendered only if this reader's own permission reads the target, by the target's
    own rule, read now; else "a link you cannot open" with nothing of the target."""
    kind, target = link.get("kind"), str(link.get("id") or "")
    try:
        if kind == "channel":
            c = find_channel(vsb_id, target, me, here)
            return {"kind": kind, "id": target, "opens": True, "title": c.get("title") or c["kind"]}
        if kind == "project":
            from agentic_core.projects.api import project_for_caller
            p = project_for_caller(target, user)
            return {"kind": kind, "id": target, "opens": True, "title": str(getattr(p, "title", "") or "")}
    except Exception:                                   # noqa: BLE001 - any refusal reads as a link that does not open
        pass
    return {"kind": kind, "id": None, "opens": False, "title": LINK_CLOSED}


def message_shown(m: Dict[str, Any], vsb_id: str, user: Dict[str, Any], me: str, here: Here) -> Dict[str, Any]:
    """A message as a reader sees it: the author by label; the body unless it was removed (then who removed it); the
    reader's own acknowledgement; and, to its author only, who acknowledged."""
    tomb = m.get("tombstone") if isinstance(m.get("tombstone"), dict) else None
    out = {"message_id": m["message_id"], "channel_id": m["channel_id"], "seq": m["seq"],
           "author_label": m.get("author_label") or ERASED_LABEL, "yours": bool(me and m.get("author") == me),
           "body": None if tomb else m.get("body"), "removed": REMOVED.get(tomb.get("by_role")) if tomb else None,
           "edited": len(m.get("versions") or []) > 1, "at": m.get("at"), "reply_to": m.get("reply_to"),
           "needs_ack": bool(m.get("needs_ack")),
           "acknowledged_by_you": any(a.get("account_id") == me for a in m.get("acks") or [] if isinstance(a, dict)),
           "links": [_link_shown(x, vsb_id, user, me, here) for x in m.get("links") or [] if isinstance(x, dict)]
           if not tomb else []}
    if m.get("imported"):                               # BM-11 (W3112, G38) - a message imported from the source
        out["imported"] = True
        out["author_kind"] = "imported"
    if m.get("author_kind") == "ai":                    # W2206 (G17) - an AI's draft a person sent: AI, never a person
        out["author_kind"] = "ai"
        out["ai"] = {"label": m.get("ai_label"), "read": m.get("ai_read") or [],
                     "sent_by_label": here.label(m.get("sent_by")) if m.get("sent_by") else ERASED_LABEL,
                     "call": m.get("ai_call") or {}}
        out["yours"] = bool(me and m.get("sent_by") == me)
    if out["yours"] and m.get("needs_ack"):
        out["acknowledgements"] = [{"label": here.label(a.get("account_id")) if a.get("account_id") in here.ids
                                    else a.get("label") or "a former member", "at": a.get("at")}
                                   for a in m.get("acks") or [] if isinstance(a, dict)]
    return out


# ── the acts ────────────────────────────────────────────────────────────────────────────────────────────────────────

def create_channel(vsb_id: str, me: str, here: Here, kind: str, title: str, named: List[str],
                   posters_named: List[str]) -> Dict[str, Any]:
    if kind not in KINDS:
        raise Refused(422, f"kind must be one of {', '.join(KINDS)}; nothing was written")
    owner = me == here.owner_id
    if kind in OWNER_KINDS and not owner:
        raise Refused(409, f"a {kind} channel is made by the entity's owner; nothing was written")
    accounts: List[str] = []
    for seat in named:
        aid = here.account_for_seat(seat)
        if not aid:
            raise Refused(422, f"'{seat}' names no member of this entity now (a seat held by an appointed person, or "
                               "\"owner\"); nothing was written")
        if aid != me and aid not in accounts:
            accounts.append(aid)
    if kind == "direct" and len(accounts) != 1:
        raise Refused(422, "a direct channel is between exactly two members: name one other; nothing was written")
    if kind in ("group", "team", "project") and not accounts:
        raise Refused(422, f"a {kind} channel names at least one other member; nothing was written")
    if kind in OWNER_KINDS and accounts:
        raise Refused(422, f"a {kind} channel's readers are read from the entity, never named; nothing was written")
    if kind == COMMUNITY and accounts:
        raise Refused(422, "a community's members join it by their own act: nobody is added by another; nothing was "
                           "written")
    post: List[str] = []
    for seat in posters_named:
        aid = here.account_for_seat(seat)
        if not aid:
            raise Refused(422, f"'{seat}' names no member of this entity now; nothing was written")
        if aid not in post:
            post.append(aid)
    if post and kind != "announcements":
        raise Refused(422, "only an announcements channel names who posts; nothing was written")
    c = {"channel_id": f"ch-{uuid.uuid4().hex[:12]}", "kind": kind, "title": title, "created_by": me,
         "created_at": _now(), "members": ([me] + accounts) if kind in NAMED_KINDS + (COMMUNITY,) else [],
         "posters": post,
         "archived_at": None}
    path = _channels_path(vsb_id)
    with _lock(path):
        doc = _read(path, _new_channels)
        if not isinstance(doc.get("channels"), list):
            raise Refused(503, "channels.json could not be read whole (no channel list). Nothing was written.")
        doc["channels"].append(c)
        _write(path, doc)
    _log.info("org comms: channel made %s/%s (%s)", vsb_id, c["channel_id"], kind)
    return c


def repair_channel(vsb_id: str, channel_id: str, me: str, here: Here, confirm_last: Optional[int]) -> Dict[str, Any]:
    """G82 (FU-3025; P9.4 clause 3) - the own act of a person in the channel, the last number typed back: its lost head
    written from the messages present, and its torn buckets from their rows (_Log.repair_head, which says what it took).
    OWNER RULING 2026-12-26, "Yes, only people in it" (G164, FU-3068): any reader of the channel now, whatever its kind.
    Anyone else - the entity's owner of a private channel they are not in too - is answered as for an id that names
    nothing (find_channel)."""
    c = find_channel(vsb_id, channel_id, me, here)
    log = open_log(vsb_id, c["channel_id"])
    with log.lock():
        return log.repair_head(confirm_last, me, here.label(me), vsb_id)


def repaired_shown(rec: Optional[Dict[str, Any]], reader_entity: str) -> Optional[Dict[str, Any]]:
    """What the people in a channel are told of its latest repair: when, by whom (a label, never an account id; a member
    of the other entity as "a member of <entity id>"), how many messages it took and the last number. Never a word."""
    if not isinstance(rec, dict):
        return None
    by = rec.get("by_label")
    if by != ERASED_LABEL and rec.get("by_entity") != reader_entity:
        by = f"a member of {rec.get('by_entity')}"
    return {"at": rec.get("at"), "by": by, "messages": rec.get("messages"), "last": rec.get("last")}


def archive_channel(vsb_id: str, channel_id: str, me: str, here: Here) -> Dict[str, Any]:
    c = find_channel(vsb_id, channel_id, me, here)
    if me not in (here.owner_id, c.get("created_by")):
        raise NotYours()
    path = _channels_path(vsb_id)
    with _lock(path):
        doc = _read(path, _new_channels)
        row = next((x for x in doc.get("channels") or [] if isinstance(x, dict) and x.get("channel_id") == channel_id),
                   None)
        if row is None:
            raise NotYours()
        if not row.get("archived_at"):
            row["archived_at"] = _now()
            _write(path, doc)
    _log.info("org comms: channel archived %s/%s", vsb_id, channel_id)
    return row


# ── W2210 (merged round G28 (R06); P9.10 clause 1) - communities: joined and left by the person's own act ────────────
COMMUNITY_WHO = ("A community is open to every member of this entity to join by their own act, and to leave the same "
                 "way; only those who joined read it, and leaving ends its reads at once. Nobody is added by another, "
                 "and nobody outside this entity sees it.")


def communities(vsb_id: str, me: str, here: Here) -> List[Dict[str, Any]]:
    """Every open community of the entity, for one of its members: its id, title and whether the caller joined. Who
    else joined, and what is said in it, is shown only to those who joined (channel_shown, the messages' routes)."""
    if me not in here.ids:
        raise NotYours()
    return [{"channel_id": c["channel_id"], "title": c.get("title") or "", "joined": me in readers(c, here)}
            for c in read_channels(vsb_id) if c.get("kind") == COMMUNITY and not c.get("archived_at")]


def _own_act(vsb_id: str, channel_id: str, me: str, here: Here, join: bool) -> Dict[str, Any]:
    if me not in here.ids or not valid_id(channel_id, "ch"):
        raise NotYours()
    path = _channels_path(vsb_id)
    with _lock(path):
        doc = _read(path, _new_channels)
        if not isinstance(doc.get("channels"), list):
            raise Refused(503, "channels.json could not be read whole (no channel list). Nothing was written.")
        row = next((x for x in doc["channels"] if isinstance(x, dict) and x.get("channel_id") == channel_id
                    and x.get("kind") == COMMUNITY), None)
        if row is None or (not join and me not in (row.get("members") or [])):
            raise NotYours()
        if join and row.get("archived_at"):
            raise Refused(409, "This community is archived: nobody joins it now. Nothing was written.")
        was = list(row.get("members") or [])
        row["members"] = (was + [me]) if join and me not in was else (was if join else [a for a in was if a != me])
        if row["members"] != was:
            _write(path, doc)
    _log.info("org comms: community %s %s/%s", "joined" if join else "left", vsb_id, channel_id)
    return {"channel_id": channel_id, "joined": join, "said": ("You joined this community by your own act."
                                                              if join else "You left this community: it is no "
                                                              "longer open to you.")}


def join_community(vsb_id: str, channel_id: str, me: str, here: Here) -> Dict[str, Any]:
    return _own_act(vsb_id, channel_id, me, here, True)


def leave_community(vsb_id: str, channel_id: str, me: str, here: Here) -> Dict[str, Any]:
    return _own_act(vsb_id, channel_id, me, here, False)


def _check_links(links: Iterable[Dict[str, Any]]) -> List[Dict[str, str]]:
    out = []
    for x in links:
        if not isinstance(x, dict) or set(x) != {"kind", "id"} or x["kind"] not in LINK_KINDS \
                or not isinstance(x["id"], str) or not (0 < len(x["id"]) <= 120):
            raise Refused(422, f"a link is {{kind, id}} with kind one of {', '.join(LINK_KINDS)}; nothing was written")
        out.append({"kind": x["kind"], "id": x["id"]})
    return out


def post(vsb_id: str, c: Dict[str, Any], me: str, here: Here, body: str, key: str, reply_to: Optional[str],
         needs_ack: bool, links: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], bool]:
    """Store one message (or find the first one sent with this key by this author within a day): (message, is_new).
    No other reader's marker moves here (review 2): a reader's "delivered up to" moves only once the message was
    handed over (mark_delivered, by the stream; page, by a fetch). The author's own markers move to it only where they
    stood just below it (the author was caught up), so they never claim messages the author was not handed."""
    if c.get("archived_at"):
        raise Refused(409, "This channel is archived: it is read-only. Nothing was written.")
    if me not in posters(c, here):
        raise Refused(409, "In this channel the entity's owner and the members the owner named post; nothing was "
                           "written.")
    body = str(body)
    if not body.strip() or len(body) > BODY_CAP:
        raise Refused(422, f"a message's body is 1 to {BODY_CAP} characters; nothing was written")
    if not _KEY.match(str(key or "")):
        raise Refused(422, "idempotency_key is 1 to 80 letters, digits or . _ : -; nothing was written")
    links = _check_links(links)
    if len(links) > LINKS_CAP:
        raise Refused(422, f"at most {LINKS_CAP} links; nothing was written")
    log = open_log(vsb_id, c["channel_id"])
    with log.lock():                                    # FU-2816: the last segment, two buckets and the head only
        h = log.head()
        first = log.by_key(me, key, h)
        if first is not None:
            return first, False
        if reply_to is not None and log.seq_of(reply_to, h) is None:
            raise Refused(422, "reply_to names no message of this channel; nothing was written")
        at = _now()
        m = {"message_id": f"msg-{uuid.uuid4().hex[:12]}", "channel_id": c["channel_id"], "seq": h["seq"] + 1,
             "author": me, "author_kind": "person", "author_label": here.label(me), "body": body,
             "reply_to": reply_to, "idempotency_key": key, "versions": [{"body": body, "at": at}],
             "tombstone": None, "needs_ack": bool(needs_ack), "acks": [], "links": links, "at": at}
        mk = h["marks"].setdefault(me, {"read": 0, "delivered": 0})
        for field in ("delivered", "read"):
            if int(mk.get(field) or 0) == m["seq"] - 1:
                mk[field] = m["seq"]
        log.append([m], h)
    _log.info("org comms: message stored %s/%s seq %s", vsb_id, c["channel_id"], m["seq"])
    return m, True


def post_ai_draft(vsb_id: str, c: Dict[str, Any], me: str, here: Here, body: str, label: str,
                  read: List[Dict[str, Any]], call: Dict[str, Any]) -> Dict[str, Any]:
    """W2206 (merged round G17 (R09); P9.6 clause 3) - a person SENDS an AI's draft into the channel by their own act:
    one message whose author is the AI (author_kind "ai", no account id), labelled, carrying the ids it read and the call
    envelope, "sent by" that person. Only a poster of the channel sends one; the archive and the body's cap hold as for
    any message. Called by agentic_core/org/ai_participant.py send only."""
    if c.get("archived_at"):
        raise Refused(409, "This channel is archived: it is read-only. Nothing was written.")
    if me not in posters(c, here):
        raise Refused(409, "In this channel the entity's owner and the members the owner named post; nothing was "
                           "written.")
    body = str(body)
    if not body.strip() or len(body) > BODY_CAP:
        raise Refused(422, f"a message's body is 1 to {BODY_CAP} characters; nothing was written")
    log = open_log(vsb_id, c["channel_id"])
    with log.lock():
        h = log.head()
        at = _now()
        m = {"message_id": f"msg-{uuid.uuid4().hex[:12]}", "channel_id": c["channel_id"], "seq": h["seq"] + 1,
             "author": None, "author_kind": "ai", "author_label": label, "body": body, "reply_to": None,
             "idempotency_key": None, "versions": [{"body": body, "at": at}], "tombstone": None, "needs_ack": False,
             "acks": [], "links": [], "at": at, "sent_by": me, "ai_label": label,
             "ai_read": [{"message_id": r.get("message_id"), "seq": r.get("seq")} for r in read],
             "ai_call": {k: call.get(k) for k in ("route", "use", "data_class", "served_by", "is_external",
                                                   "manifest_digest", "correlation_id")}}
        log.append([m], h)
    _log.info("org comms: AI draft sent %s/%s seq %s", vsb_id, c["channel_id"], m["seq"])
    return m


def page(vsb_id: str, c: Dict[str, Any], me: str, since_seq: int, limit: int) -> Tuple[List[Dict[str, Any]], int,
                                                                                         bool, Dict[str, Any]]:
    """The messages after since_seq, oldest first, at most `limit`: (messages, last_seq, more, marks). The caller's own
    "delivered up to" moves to the last one returned (one write, only when it moves), and only when the page starts at
    or below it (review 2): a page that starts above it leaves a run nobody handed over, so the marker stays."""
    log = open_log(vsb_id, c["channel_id"])
    h = log.head()
    since_seq = max(0, int(since_seq))
    got = log.between(h, since_seq + 1, since_seq + max(0, int(limit)))   # FU-2816: only the segments it needs
    more = (got[-1]["seq"] if got else since_seq) < h["seq"]
    if got:
        top = got[-1]["seq"]
        mine = h["marks"].get(me) if isinstance(h["marks"].get(me), dict) else {}
        if since_seq <= int(mine.get("delivered") or 0) < top:
            with log.lock():
                h = log.head()
                mk = h["marks"].setdefault(me, {"read": 0, "delivered": 0})
                if since_seq <= int(mk.get("delivered") or 0) < top:
                    mk["delivered"] = top
                    log.put_head(h)
    return got, h["seq"], more, h["marks"]


def mark_delivered(vsb_id: str, channel_id: str, taken: Dict[str, List[int]]) -> int:
    """W2204 review 2 - the stream's frames that each reader's connection took, by sequence number: each reader's own
    "delivered up to" moves over the unbroken run that starts just above it, and no further (a dropped frame, or a
    message stored before the stream opened and never fetched, stops it). One write for every reader named, only
    when a marker moves. How many markers moved."""
    log = open_log(vsb_id, channel_id)
    with log.lock():                                    # FU-2816: the head (the readers' markers) only
        doc = log.head()
        moved = 0
        for aid, seqs in taken.items():
            mk = doc["marks"].get(aid) if isinstance(doc["marks"].get(aid), dict) else {"read": 0, "delivered": 0}
            upto = int(mk.get("delivered") or 0)
            for n in sorted(set(int(x) for x in seqs)):
                if n == upto + 1:
                    upto = n
                elif n > upto:
                    break
            if upto > int(mk.get("delivered") or 0):
                mk["delivered"] = upto
                doc["marks"][aid] = mk
                moved += 1
        if moved:
            log.put_head(doc)
    return moved


def _change(vsb_id: str, c: Dict[str, Any], message_id: str, act):
    return _change_in(open_log(vsb_id, c["channel_id"]), message_id, act)


def _change_in(log: _Log, message_id: str, act):
    if not valid_id(message_id, "msg"):
        raise NotYours()
    with log.lock():                                    # FU-2816: the message's own segment only
        h = log.head()
        n = log.seq_of(message_id, h)
        if n is None:
            raise NotYours()
        k = log.seg_of(h, n)
        rows = log.segment(k, h)
        m = next((x for x in rows if x.get("seq") == n and x.get("message_id") == message_id), None)
        if m is None:
            raise NotYours()
        changed = act(m)
        if changed:
            log.put_segment(k, rows)
    return m


def edit(vsb_id: str, c: Dict[str, Any], message_id: str, me: str, body: str) -> Dict[str, Any]:
    body = str(body)
    if not body.strip() or len(body) > BODY_CAP:
        raise Refused(422, f"a message's body is 1 to {BODY_CAP} characters; nothing was written")
    if c.get("archived_at"):
        raise Refused(409, "This channel is archived: it is read-only. Nothing was written.")

    def act(m):
        if m.get("author") != me:
            raise NotYours()                            # another person's message: as an id that names none
        if m.get("tombstone"):
            raise Refused(409, "This message was removed, so it is not edited. Nothing was written.")
        if len(m.get("versions") or []) >= VERSIONS_CAP:
            raise Refused(409, f"This message has {VERSIONS_CAP} versions, the most kept. Nothing was written.")
        m.setdefault("versions", []).append({"body": body, "at": _now()})
        m["body"] = body
        return True
    m = _change(vsb_id, c, message_id, act)
    _log.info("org comms: message edited %s/%s seq %s", vsb_id, c["channel_id"], m["seq"])
    return m


def remove(vsb_id: str, c: Dict[str, Any], message_id: str, me: str, here: Here, confirm_seq: Any) -> Dict[str, Any]:
    """The author, or the entity's owner, takes a message out of the current view. It is asked first: confirm_seq must
    be the message's own number, typed back (M43's rule for an act that is not undone, W1797; the versions are kept
    for the channel's readers)."""
    def act(m):
        role = ("author" if (m.get("author") == me or (m.get("author_kind") == "ai" and m.get("sent_by") == me))
                else "owner" if me == here.owner_id else None)
        if role is None:
            raise NotYours()
        if m.get("tombstone"):
            return False
        if not isinstance(confirm_seq, int) or isinstance(confirm_seq, bool) or confirm_seq != m.get("seq"):
            raise Refused(409, f"Nothing was removed: confirm_seq must be this message's number, {m.get('seq')}, "
                               "typed back.")
        m["tombstone"] = {"by_role": role, "at": _now()}
        m["body"] = None
        return True
    m = _change(vsb_id, c, message_id, act)
    _log.info("org comms: message removed %s/%s seq %s", vsb_id, c["channel_id"], m["seq"])
    return m


def acknowledge(vsb_id: str, c: Dict[str, Any], message_id: str, me: str, here: Here) -> Dict[str, Any]:
    def act(m):
        if not m.get("needs_ack") or m.get("tombstone"):
            raise Refused(409, "This message does not ask for an acknowledgement. Nothing was written.")
        if m.get("author") == me:
            raise Refused(409, "A message's author does not acknowledge it. Nothing was written.")
        acks = m.setdefault("acks", [])
        if any(isinstance(a, dict) and a.get("account_id") == me for a in acks):
            return False
        acks.append({"account_id": me, "label": here.label(me), "at": _now()})
        return True
    m = _change(vsb_id, c, message_id, act)
    _log.info("org comms: message acknowledged %s/%s seq %s", vsb_id, c["channel_id"], m["seq"])
    return m


def versions(vsb_id: str, c: Dict[str, Any], message_id: str) -> List[Dict[str, Any]]:
    if not valid_id(message_id, "msg"):
        raise NotYours()
    m = message_by_id(vsb_id, c["channel_id"], message_id)
    if m is None:
        raise NotYours()
    return [{"body": v.get("body"), "at": v.get("at")} for v in m.get("versions") or [] if isinstance(v, dict)]


def mark_read(vsb_id: str, c: Dict[str, Any], me: str, seq: int) -> Dict[str, int]:
    log = open_log(vsb_id, c["channel_id"])
    with log.lock():
        doc = log.head()
        if seq > doc["seq"]:
            raise Refused(422, f"seq is at most this channel's last, {doc['seq']}; nothing was written")
        mk = doc["marks"].setdefault(me, {"read": 0, "delivered": 0})
        if seq > int(mk.get("read") or 0):
            mk["read"] = seq
            mk["delivered"] = max(int(mk.get("delivered") or 0), seq)
            log.put_head(doc)
    return {"read_up_to": int(mk.get("read") or 0), "delivered_up_to": int(mk.get("delivered") or 0)}


def marks_of(vsb_id: str, c: Dict[str, Any], me: str) -> Dict[str, int]:
    doc = open_log(vsb_id, c["channel_id"]).head()
    mk = doc["marks"].get(me) if isinstance(doc["marks"].get(me), dict) else {}
    return {"read_up_to": int(mk.get("read") or 0), "delivered_up_to": int(mk.get("delivered") or 0),
            "last_seq": doc["seq"]}


def export_mine(vsb_id: str, me: str) -> List[Dict[str, Any]]:
    """Every message this person wrote in the entity's channels, with its versions, whether or not they read the
    channel now: their own words, as a person's export."""
    out = []
    for c in read_channels(vsb_id):
        if not valid_id(c.get("channel_id"), "ch"):
            continue
        doc = read_messages(vsb_id, c["channel_id"])
        for m in doc["messages"]:
            if isinstance(m, dict) and m.get("author") == me:
                out.append({"channel_id": c["channel_id"], "channel_kind": c.get("kind"), "seq": m.get("seq"),
                            "at": m.get("at"), "body": m.get("body"),
                            "removed": REMOVED.get((m.get("tombstone") or {}).get("by_role")) if m.get("tombstone")
                            else None,
                            "versions": [{"body": v.get("body"), "at": v.get("at")} for v in m.get("versions") or []
                                         if isinstance(v, dict)]})
    #  G82 (FU-2987): and what they wrote for this entity into its channels with other entities
    for name, log in _pair_logs():
        if vsb_id not in name.split("__"):
            continue
        for m in log.all_messages(log.head()):
            if m.get("author") == me and m.get("from_entity") == vsb_id:
                out.append({"channel_id": None, "channel_kind": "between entities", "with_entity": m.get("to_entity"),
                            "seq": m.get("seq"), "at": m.get("at"),
                            "body": next((p.get("text") for p in m.get("parts") or [] if isinstance(p, dict)), None),
                            "removed": REMOVED.get((m.get("tombstone") or {}).get("by_role")) if m.get("tombstone")
                            else None,
                            "versions": [{"body": v.get("body"), "at": v.get("at")} for v in m.get("versions") or []
                                         if isinstance(v, dict)]})      # FU-3068: kept once its author removed it
    return out


# ── BM-11 (W3112, merged round G38; P16.14; FU-2259): imported channels, and the BATCHED APPEND ─────────────────────
#  An established business's channels and messages arrive through these two writers only (migration/assimilate.py).
#  AN IMPORTED CHANNEL keeps the source's kind as far as it maps: an entity-wide channel is "announcements" (every member
#  reads, as at the source); any other is a group or a direct channel naming NO account (its source members are imported
#  people, no members: imported_members holds their Workstation ids), so nobody reads it until a person names its members
#  - a private conversation is never opened wider than it was. AN IMPORTED MESSAGE keeps its author (author_ref: the
#  imported person's Workstation id through the crosswalk, and their label as stated) and its ORIGINAL time, and is
#  marked imported with its source reference; it names no account. Both are upserts keyed by the crosswalk's id: a rerun
#  after a kill writes no second channel and no second message.
#  FU-2259: append_batch reads the channel's document ONCE and writes it ONCE for a whole batch, so an import of n
#  messages costs one whole-document write per channel per batch, not n; the per-post rewrite stays for a single post.
IMPORTED_KINDS = {"public": "announcements", "announcement": "announcements", "announcements": "announcements",
                  "everyone": "announcements", "direct": "direct", "dm": "direct", "private": "group",
                  "group": "group", "team": "team", "project": "project"}
IMPORTED_WHO = ("An imported channel is read as it was at its source: an entity-wide one by every member; any other by "
                "the members a person names (its source members are imported people, who hold no account).")


def imported_channel_id(ws_id: str) -> str:
    import hashlib
    return "ch-" + hashlib.sha256(str(ws_id).encode("utf-8")).hexdigest()[:12]


def imported_message_id(ws_id: str) -> str:
    import hashlib
    return "msg-" + hashlib.sha256(str(ws_id).encode("utf-8")).hexdigest()[:12]


def import_channel(vsb_id: str, ws_id: str, kind_as_stated: Any, title: Any, imported_members: List[str],
                   *, mandate_id: str, source_ref: str, at: Optional[str] = None) -> Dict[str, Any]:
    """One imported channel, an upsert by its Workstation id (the channel id is made from it)."""
    kind = IMPORTED_KINDS.get(str(kind_as_stated or "").strip().lower(), "group")
    t = " ".join(str(title or "").split())[:TITLE_CAP] or "an imported channel"
    cid = imported_channel_id(ws_id)
    path = _channels_path(vsb_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock(path):
        doc = _read(path, _new_channels)
        if not isinstance(doc.get("channels"), list):
            raise Refused(503, "channels.json could not be read whole (no channel list). Nothing was written.")
        row = next((c for c in doc["channels"] if isinstance(c, dict) and c.get("channel_id") == cid), None)
        new = {"channel_id": cid, "kind": kind, "title": t, "created_by": None, "created_at": at or _now(),
               "members": [], "posters": [], "archived_at": None, "imported": True, "ws_id": ws_id,
               "source_ref": source_ref, "mandate_id": mandate_id, "kind_as_stated": str(kind_as_stated or "")[:40],
               "imported_members": [str(x) for x in imported_members][:NAMED_CAP], "who_reads": IMPORTED_WHO}
        if row is None:
            doc["channels"].append(new)
        elif not row.get("erased"):
            keep = {k: row[k] for k in ("members", "posters", "archived_at") if k in row}
            row.update({**new, **keep})
            new = row
        else:
            new = row
        _write(path, doc)
    _log.info("org comms: channel imported %s/%s", vsb_id, cid)
    return new


def append_batch(vsb_id: str, channel_id: str, rows: List[Dict[str, Any]]) -> Dict[str, int]:
    """FU-2259 - a batch of imported messages appended to one channel under ONE read and ONE write of its document.
    Each row {ws_id, author_ref, author_label, body, at, source_ref, mandate_id}; a row whose message is there already
    (its id is made from its ws_id) is kept as it is. A body out of bounds refuses the whole batch: nothing written."""
    for r in rows:
        b = str(r.get("body") or "")
        if not b.strip() or len(b) > BODY_CAP:
            raise Refused(422, f"an imported message's body is 1 to {BODY_CAP} characters; nothing was written")
        if not re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", str(r.get("at") or "")):
            raise Refused(422, "an imported message keeps its original time (UTC, e.g. 2026-01-02T03:04:05Z); nothing "
                               "was written")
    log = open_log(vsb_id, channel_id)
    added = kept = 0
    writes = 0
    with log.lock():                                    # FU-2816: the touched segments and buckets, then the head
        h = log.head()
        have: Set[str] = set()
        new: List[Dict[str, Any]] = []
        for r in rows:
            mid = imported_message_id(r["ws_id"])
            if mid in have or log.seq_of(mid, h) is not None:
                kept += 1
                continue
            body = str(r["body"])
            new.append({
                "message_id": mid, "channel_id": channel_id, "seq": h["seq"] + len(new) + 1, "author": None,
                "author_kind": "imported", "author_ref": r.get("author_ref"),
                "author_label": str(r.get("author_label") or "an imported person")[:120], "body": body,
                "reply_to": None, "idempotency_key": None, "versions": [{"body": body, "at": r["at"]}],
                "tombstone": None, "needs_ack": False, "acks": [], "links": [], "at": r["at"], "imported": True,
                "ws_id": r["ws_id"], "source_ref": r.get("source_ref"), "mandate_id": r.get("mandate_id")})
            have.add(mid)
            added += 1
        if new:
            writes = log.append(new, h)
    _log.info("org comms: %s imported message(s) appended %s/%s in one commit", added, vsb_id, channel_id)
    return {"added": added, "kept": kept, "writes": 1 if added else 0, "files": writes}


@_erasure_walk
def tombstone_imported(vsb_id: str, ws_ids: List[str], tomb: Dict[str, Any]) -> int:
    """One data subject's erasure (migration/assimilate.py's row of the one journal): each imported message they wrote,
    or that names them as author, blanked with its versions and given the tombstone; each imported channel's member
    reference taken out. Every record keeps its place."""
    want = set(ws_ids)
    n = 0
    for cid in channel_ids_kept(vsb_id):                # FU-2816: every segment of every channel
        log = open_log(vsb_id, cid)
        with log.lock():
            log.repair_torn()                           # G77 (FU-3026): a torn segment no longer refuses the erasure
            h = log.head()
            log.drop_uncommitted(h)                     # review 1 of G71: a cut-off batch's words are not left behind
            for seg in range(1, log.seg_of(h, h["seq"]) + 1 if h["seq"] else 1):
                rows = log.segment(seg, h)
                k = 0
                for m in rows:
                    if m.get("imported") and (m.get("ws_id") in want or m.get("author_ref") in want) \
                            and not m.get("erased"):
                        m.update({"author_ref": None, "author_label": ERASED_LABEL, "body": None, "versions": [],
                                  "erased": True, "tombstone": {"by_role": "erased", **dict(tomb)}})
                        k += 1
                if k:
                    log.put_segment(seg, rows)
                n += k
    path = _channels_path(vsb_id)
    if path.exists():
        with _lock(path):
            doc = _read(path, _new_channels)
            k = 0
            for c in doc.get("channels") or []:
                if isinstance(c, dict) and c.get("imported"):
                    was = list(c.get("imported_members") or [])
                    c["imported_members"] = [x for x in was if x not in want]
                    k += len(was) - len(c["imported_members"])
                    if c.get("ws_id") in want and not c.get("erased"):
                        c.update({"title": "[erased]", "erased": True, "tombstone": dict(tomb)})
                        k += 1
            if k:
                _write(path, doc)
            n += k
    return n


def name_imported_readers(vsb_id: str, *, accounts: List[str], record_ws: Optional[str] = None,
                          person_ws: Optional[str] = None) -> int:
    """G44a (FU-2815): a person's act (migration/readers.py, which checks who acts and that each account is a member
    now). record_ws: this one imported channel's members are exactly `accounts`; person_ws: `accounts` added to every
    imported channel whose source members named that imported person. A channel every member reads already is refused
    by name, never narrowed. Returns the channels changed."""
    path = _channels_path(vsb_id)
    if not path.exists():
        return 0
    n = 0
    with _lock(path):
        doc = _read(path, _new_channels)
        for c in doc.get("channels") or []:
            if not (isinstance(c, dict) and c.get("imported")) or c.get("erased"):
                continue
            named = person_ws is not None and person_ws in (c.get("imported_members") or [])
            if not named and (record_ws is None or c.get("ws_id") != record_ws):
                continue
            if c.get("kind") == "announcements":
                if named:
                    continue
                raise Refused(409, "every member reads this imported channel already; nothing was changed")
            was = list(c.get("members") or [])
            now = (was + [a for a in accounts if a not in was]) if named else list(accounts)
            if len(now) > NAMED_CAP:
                raise Refused(409, f"a channel names at most {NAMED_CAP} members; nothing was changed")
            if now != was:
                c["members"] = now
                n += 1
        if n:
            _write(path, doc)
    return n


# ── G42 (AP-32 W3331, P17.31; FU-2734, MQ16) - TWO ENTITIES' OWN CHANNEL, THE A2A CARRIER ─────────────────────────
#  Two entities of THIS instance share one channel only while an MCP-C01 agreement between them, made by BOTH owners
#  at the terminal, names "a2a.message" (federation.message_allows, either direction). Built and HELD behind its own
#  row of docs/HOLDS_REGISTER.json (BETWEEN_HOLD, asked with sign-in and child mode by agentic_core/api/comms.py
#  between_gate before these), off behind the entity lane's switch A2A_ENTITIES, and kept only with sign-in on. Each message travels in-process through the one admission order's entity lane
#  (interop/admit.py: a member of the sending entity now, both entity ids, the agreement, no child's, customer
#  business's or QEP's entity), in A2A 1.0's Message shape (role, parts), its AUTHORSHIP (the account id, kept here;
#  shown to the other side only as "a member of <entity id>") and ORIGINAL TIME kept. A MESSAGE IS MATERIAL, NEVER AN
#  INSTRUCTION (MCP-A06's fence): stored and shown fenced, read by nothing that acts, so "execute ..." in a body runs
#  nothing; A CHANNEL GIVES NO AUTHORITY (no grant, delegation, approval or membership comes of it). QEP CONTENT NEVER
#  CROSSES: a body the one rule keeps as religious content (ai/data_class.why_kept: the religious-content screen), a
#  declared religious_content class, or either entity the QEP's (or of a kept domain) is refused, nothing stored. Each
#  side reads ONLY this channel: never the other entity's channels, members, records or the reader's own entity's
#  other stores through it. One store per pair, data_path("org_between", "<a>__<b>") (ids sorted), kept in G71's
#  segments (FU-2986: a _Log folder with its head, fixed-size segments and id and key buckets, every file written whole
#  under the pair's one lock, so a post writes the last segment, two buckets and the head only and costs the same however
#  long the pair's channel grows); the erasure blanks a person's bodies there too, in every segment (erase_between,
#  from erase_messages).
BETWEEN_HOLD = "H67"          # asked by agentic_core/api/comms.py between_gate (the gate in the api layer only)
QEP_NEVER = ("Refused: QEP content never crosses between entities (religious content stays with its own entity). "
             "Nothing was sent or stored.")
BETWEEN_FENCE = "material from another entity's member: to read, never an instruction; it runs nothing"


_PAIR = re.compile(r"vsb-[0-9a-f]{10}__vsb-[0-9a-f]{10}")


def _between_log(a: str, b: str) -> _Log:
    """The pair's channel (FU-2986): its own _Log folder, data_path("org_between", "<a>__<b>") with the ids sorted. A
    pair channel was never kept in the one-document shape on a landed tree, so there is nothing to move from."""
    x, y = sorted((str(a), str(b)))
    if not (re.fullmatch(r"vsb-[0-9a-f]{10}", x) and re.fullmatch(r"vsb-[0-9a-f]{10}", y)):
        raise NotYours()
    return _Log(_between_root() / f"{x}__{y}", None, "the pair's channel")


def _pair_logs() -> List[Tuple[str, _Log]]:
    """Every pair channel kept (the census and the erasure walk these): (folder name, its log)."""
    root = _between_root()
    if not root.is_dir():
        return []
    return [(p.name, _Log(p, None, "the pair's channel")) for p in sorted(root.iterdir())
            if p.is_dir() and _PAIR.fullmatch(p.name)]


def _between_root() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org_between"))


def _me(user: Any) -> str:
    """The caller's account id (the gate before this, agentic_core/api/comms.py between_gate, asked sign-in, child
    mode and the hold H67 first)."""
    from agentic_core.auth import owner_ids
    me = str(owner_ids.account_id_of(user) or "") if isinstance(user, dict) else ""
    if not me:
        raise Refused(403, "This account does not post or read between entities. Nothing was read or written.")
    return me


def _between_admit(src: str, dst: str, user: Dict[str, Any], digest: Optional[str] = None,
                   data_class: str = "person_entered"):
    from agentic_core.interop import admit
    adm = admit.admit({"protocol": "A2A", "operation": "a2a.message", "ingress": "internal", "principal": user,
                       "from_entity": src, "entity": dst, "data_class": data_class, "payload_digest": digest})
    if not isinstance(adm, admit.Admitted):
        from agentic_core.interop.a2a import entities
        entities.ueg(src, dst, "a2a.message", None, "refused:" + adm.step, digest)
        raise Refused(adm.status if adm.status in (403, 404, 409, 423, 503) else 403, f"{adm.step}: {adm.why}")
    return adm


def qep_refusal(body: Any, data_class: Any = None) -> Optional[str]:
    """QEP_NEVER when this body or its declared class may not cross, else None. The screen is the one rule's
    deterministic religious-content screen, asked through the entity lane's module (interop/a2a/entities.py
    qep_screen): no AI reads a message, and this module imports none."""
    from agentic_core.interop.a2a import entities
    return QEP_NEVER if entities.qep_screen(body, data_class) else None


def between_post(src: str, dst: str, user: Any, body: Any, key: Any,
                 data_class: str = "person_entered") -> Tuple[Dict[str, Any], bool]:
    """A member of entity src posts into the pair's own channel (see above): (the message as its author sees it,
    is_new). Refused with nothing stored for every rule; a repeat of the key by the same author within a day returns
    the first message."""
    import hashlib
    me = _me(user)
    body = str(body if body is not None else "")
    if not body.strip() or len(body) > BODY_CAP:
        raise Refused(422, f"a message's body is 1 to {BODY_CAP} characters; nothing was written")
    if not _KEY.match(str(key or "")):
        raise Refused(422, "idempotency_key is 1 to 80 letters, digits or . _ : -; nothing was written")
    qep = qep_refusal(body, data_class)
    if qep:
        from agentic_core.interop.a2a import entities
        entities.ueg(src, dst, "a2a.message", None, "refused:qep")
        raise Refused(403, qep)
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    adm = _between_admit(src, dst, user, digest, data_class)
    log = _between_log(src, dst)
    here = Here(src)

    def store() -> Tuple[Dict[str, Any], bool]:
        with log.lock():                                # FU-2986: the last segment, two buckets and the head only
            h = log.head()
            first = log.by_key(me, key, h)
            if first is not None:
                return first, False
            m = {"message_id": f"msg-{uuid.uuid4().hex[:12]}", "seq": h["seq"] + 1, "kind": "message",
                 "role": "ROLE_USER", "parts": [{"text": body}], "from_entity": src, "to_entity": dst,
                 "author": me, "author_kind": "person", "author_label": here.label(me), "at": _now(),
                 "idempotency_key": key, "agreement": adm.op.get("agreement_id"), "data_class": data_class,
                 "material": True, "instruction": False, "tombstone": None}
            log.append([m], h)
            return m, True
    from agentic_core.interop import admit
    try:
        m, new = admit.run(adm, store)
    except admit.Refused as r:
        raise Refused(403, f"{r.step}: {r.why}") from None
    from agentic_core.interop.a2a import entities
    entities.ueg(src, dst, "a2a.message", adm.op.get("agreement_id"), "stored" if new else "already", digest)
    _log.info("org comms: a message between entities stored %s -> %s seq %s", src, dst, m["seq"])
    return between_shown(m, src, me), new


def between_shown(m: Dict[str, Any], reader_entity: str, me: str) -> Dict[str, Any]:
    """A message of the pair's channel as one side's member sees it: fenced as material; the author by label to their
    own entity's members, else as a member of their entity (never an account id or a person's name across)."""
    tomb = m.get("tombstone") if isinstance(m.get("tombstone"), dict) else None
    own = m.get("from_entity") == reader_entity
    text = None if tomb else next((p.get("text") for p in m.get("parts") or [] if isinstance(p, dict)), None)
    return {"message_id": m.get("message_id"), "seq": m.get("seq"), "kind": "message", "role": m.get("role"),
            "from_entity": m.get("from_entity"), "to_entity": m.get("to_entity"), "at": m.get("at"),
            "author_label": (m.get("author_label") or ERASED_LABEL) if own else
            f"a member of {m.get('from_entity')}" if (tomb or {}).get("by_role") != "erased" else ERASED_LABEL,
            "yours": bool(me and m.get("author") == me),
            "material": None if text is None else {"untrusted": text, "fence": BETWEEN_FENCE},
            "removed": REMOVED.get(tomb.get("by_role")) if tomb else None,
            "instruction": False, "data_class": m.get("data_class")}


def between_read(vsb_id: str, other: str, user: Any, since_seq: int = 0,
                 limit: int = PAGE_DEFAULT) -> List[Dict[str, Any]]:
    """A member of entity vsb_id reads the pair's channel with entity other, after since_seq, oldest first: only that
    channel, through the same order (the agreement in force now)."""
    me = _me(user)
    _between_admit(vsb_id, other, user)
    log = _between_log(vsb_id, other)
    since = max(0, int(since_seq))
    rows = log.between(log.head(), since + 1, since + max(1, min(int(limit), PAGE_MAX)))   # only the segments it needs
    return [between_shown(m, vsb_id, me) for m in rows]


def between_remove(src: str, dst: str, user: Any, message_id: Any, confirm_seq: Any) -> Dict[str, Any]:
    """FU-3068 (P9.4 clause 2, as remove() in the entity's own channels) - the author, a member of src now, takes their
    own message out of the pair's view, its number typed back (W1797). Its place, number and time stay; the words are
    kept with the message as its version (the author's export holds them, their erasure blanks them) and shown to
    neither side. Nobody else removes it: neither entity's owner rules on the other's channel."""
    me = _me(user)
    _between_admit(src, dst, user)

    def act(m):
        if m.get("author") != me or m.get("from_entity") != src:
            raise NotYours()
        if m.get("tombstone"):
            return False
        if not isinstance(confirm_seq, int) or isinstance(confirm_seq, bool) or confirm_seq != m.get("seq"):
            raise Refused(409, f"Nothing was removed: confirm_seq must be this message's number, {m.get('seq')}, "
                               "typed back.")
        m["versions"] = [{"body": p.get("text"), "at": m.get("at")} for p in m.get("parts") or [] if isinstance(p, dict)]
        m["parts"] = []
        m["tombstone"] = {"by_role": "author", "at": _now()}
        return True
    m = _change_in(_between_log(src, dst), str(message_id), act)
    _log.info("org comms: a message between entities removed by its author %s -> %s seq %s", src, dst, m["seq"])
    return between_shown(m, src, me)


NOT_WRITTEN = ("Only a person who has written in this channel, a member of either entity, may repair it. Nothing was "
               "changed.")


def between_repair(src: str, dst: str, user: Any, confirm_last: Optional[int]) -> Tuple[Dict[str, Any], Set[str]]:
    """OWNER RULING 2026-12-26, "Yes, only people in it" (G164, FU-3068) - the pair's channel repaired by a member of
    either entity who has written in it, the last number typed back (as repair_channel): (what it took, the account ids of
    the others who have written in it, for the caller to tell; never shown). A member who has written nothing is refused
    before anything of the record is said; neither entity's owner is an exception."""
    me = _me(user)
    _between_admit(src, dst, user)
    log, here = _between_log(src, dst), Here(src)
    with log.lock():
        h, rows = log._head_doc(), log._rows_present()
        wrote = {str(m["author"]) for m in rows if m.get("author") and (h is None or m["seq"] <= h["seq"])}
        if me not in wrote:
            raise Refused(403, NOT_WRITTEN)
        took = log.repair_head(confirm_last, me, here.label(me), src)
    _log.info("org comms: a channel between entities repaired %s -> %s", src, dst)
    return took, wrote - {me}


def between_repaired(vsb_id: str, other: str) -> Optional[Dict[str, Any]]:
    """The pair channel's latest repair, as a member of entity vsb_id is told it (see repaired_shown)."""
    return repaired_shown(_between_log(vsb_id, other).last_repair(), vsb_id)


def between_count(vsb_id: str) -> int:
    """R10's census: the messages of every pair channel naming this entity (a fresh entity reads zero): each pair's
    head, not its messages."""
    return sum(log.head()["seq"] for name, log in _pair_logs() if vsb_id in name.split("__"))


def erase_between(account_id: Optional[str]) -> int:
    """The person's messages between entities, in every segment of every pair channel: each body blanked, the author's
    id and label taken out, the tombstone "removed: erased" left where it stood; their idempotency entries taken out of
    the key buckets, and what a post cut off before its head left behind dropped first (as erase_messages does for an
    entity's own channels). How many records were changed."""
    from agentic_core.config import StoreUnavailable
    if not account_id:
        return 0
    n = 0
    for _name, log in _pair_logs():
        with log.lock():
            try:
                log.repair_torn()                       # G77 (FU-3026): a torn segment no longer refuses the erasure
                n += log.forget_repairer(account_id)    # G164: who repaired it
                h = log.head()
                n += log.drop_uncommitted(h)
                erased: Set[int] = set()
                for seg in range(1, log.seg_of(h, h["seq"]) + 1 if h["seq"] else 1):
                    rows = log.segment(seg, h)
                    k = 0
                    for m in rows:
                        if m.get("author") == account_id:
                            m.update({"author": None, "author_label": ERASED_LABEL, "parts": [],
                                      "versions": [], "idempotency_key": None,
                                      "tombstone": {"by_role": "erased", "at": _now()}})
                            erased.add(m["seq"])
                            k += 1
                    if k:
                        log.put_segment(seg, rows)
                    n += k
                if erased:
                    log.forget_keys(erased)
                if account_id in h["marks"]:
                    del h["marks"][account_id]
                    log.put_head(h)
                    n += 1
            except Refused as e:
                raise StoreUnavailable(log.head_path, e.detail) from None
    return n


# ── the erasure (agentic_core/retention.py calls these) ────────────────────────────────────────────────────────────

def _entities_here() -> List[pathlib.Path]:
    root = _org_root()
    return sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []


def erase_channels(account_id: Optional[str]) -> int:
    """The person's account id taken out of every channel's members, posters and maker: how many places."""
    from agentic_core.config import StoreUnavailable
    if not account_id:
        return 0
    n = 0
    for ent in _entities_here():
        path = ent / "channels.json"
        if not path.exists():
            continue
        with _lock(path):
            try:
                doc = _read(path, _new_channels)
            except Refused as e:
                raise StoreUnavailable(path, e.detail) from None
            k = 0
            for c in doc.get("channels") or []:
                if not isinstance(c, dict):
                    continue
                for key in ("members", "posters"):
                    was = list(c.get(key) or [])
                    c[key] = [a for a in was if a != account_id]
                    k += len(was) - len(c[key])
                if c.get("created_by") == account_id:
                    c["created_by"] = None
                    k += 1
            if k:
                _write(path, doc)
            n += k
    return n


@_erasure_walk
def erase_messages(account_id: Optional[str]) -> int:
    """The person's messages: each body and every version blanked, the author's id and label taken out and the
    tombstone "removed: erased" left where it stood (the thread keeps its shape: its sequence and replies); their
    acknowledgements and their own markers taken out. How many records were changed. A channel whose head is missing
    beside its segments (a first post cut off before its head) is walked too, by a head rebuilt in memory and never
    written (W-ERASE, FU-3002): the erasure no longer refuses for every person."""
    from agentic_core.config import StoreUnavailable
    if not account_id:
        return 0
    n = 0
    for ent in _entities_here():
        for cid in channel_ids_kept(ent.name):          # FU-2816: every segment, the key buckets and the head
            log = open_log(ent.name, cid)
            with log.lock():
                try:
                    log.repair_torn()                   # G77 (FU-3026): a torn segment no longer refuses the erasure
                    n += log.forget_repairer(account_id)   # G164: who repaired it
                    h = log.head()
                    n += log.drop_uncommitted(h)    # review 1 of G71: a cut-off post's words are not left behind
                    erased: Set[int] = set()
                    toks: Set[str] = set()
                    for seg in range(1, log.seg_of(h, h["seq"]) + 1 if h["seq"] else 1):
                        rows = log.segment(seg, h)
                        k = 0
                        for m in rows:
                            if m.get("author") == account_id:
                                if m.get("idempotency_key"):
                                    toks.add(_token(account_id, m["idempotency_key"]))
                                m.update({"author": None, "author_label": ERASED_LABEL, "body": None, "versions": [],
                                          "idempotency_key": None, "links": [],
                                          "tombstone": {"by_role": "erased", "at": _now()}})
                                erased.add(m["seq"])
                                k += 1
                            if m.get("sent_by") == account_id:  # W2206 (G17) - who sent an AI's draft is taken out
                                m["sent_by"] = None
                                k += 1
                            acks = [a for a in m.get("acks") or [] if isinstance(a, dict)]
                            kept = [a for a in acks if a.get("account_id") != account_id]
                            if len(kept) != len(acks):
                                m["acks"] = kept
                                k += 1
                        if k:
                            log.put_segment(seg, rows)
                        n += k
                    if erased:
                        log.forget_keys(erased, toks)
                    if account_id in h["marks"]:
                        del h["marks"][account_id]
                        log.put_head(h)
                        n += 1
                except Refused as e:
                    raise StoreUnavailable(log.head_path, e.detail) from None
    return n + erase_between(account_id)              # G42 (W3331): the pair channels too
