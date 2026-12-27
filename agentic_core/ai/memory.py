from typing import List, Dict, Any
import json
import os
import tempfile
from agentic_core.store_paths import MEMORY_FILE
import logging

logger = logging.getLogger(__name__)

class VectorMemory:
    """v1.1 Production: Unified Absolute Path Memory.

    Hardened against two real failure modes the original lock-free read-modify-write store hit
    under load:
      • Corruption tolerance — a partially/interleaved-written store (e.g. concurrent writers, or a
        crash mid-write) yields a JSONDecodeError on load. We recover the valid JSON prefix rather
        than letting EVERY downstream AI call raise (the gateway writes here after each completion).
      • Atomic writes — write to a temp file in the same directory and os.replace() it in, so a
        reader never observes a half-written file and a crash can't truncate the live store.
    """
    def __init__(self):
        self.storage_path = str(MEMORY_FILE)
        self._init_storage()

    def _init_storage(self):
        if not os.path.exists(self.storage_path):
            self._write([])

    def _load(self) -> List[Dict[str, Any]]:
        """Load the store, tolerating a corrupt file. On corruption, recover the first complete JSON
        value (the valid prefix written before the bytes got interleaved/truncated) and discard the
        trailing garbage; if nothing is recoverable, start clean. Never raises to the caller."""
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except FileNotFoundError:
            return []
        except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
            # recover the valid prefix, then heal the file so the next read is fast + clean
            try:
                with open(self.storage_path, "r", encoding="utf-8", errors="replace") as f:
                    raw = f.read()
                val, _ = json.JSONDecoder().raw_decode(raw.lstrip())
                recovered = [m for m in val if isinstance(m, dict) and "text" in m] if isinstance(val, list) else []
            except Exception:
                recovered = []
            self._write(recovered)   # self-heal: drop only the corrupt trailing bytes, keep real data
            return recovered

    def _write(self, memories: List[Dict[str, Any]]):
        """Atomic write via the shared hardened writer.

        W368 — this used to be a bespoke temp-file + os.replace. On Windows, os.replace fails with
        PermissionError when another writer holds the destination, so concurrent memory writes
        RAISED (93 of 120 in a measured stress) instead of retrying. config.atomic_write_json
        carries the bounded replace-retry added in W348; using it removes a second implementation
        of the same idea that never got the fix. Deliberately does NOT take store_lock: callers
        hold it around the whole load-modify-write, and store_lock is not reentrant."""
        from agentic_core.config import atomic_write_json
        atomic_write_json(self.storage_path, memories)

    MAX_MEMORIES = 500          # W277 — the store is CAPPED (most recent kept), not unbounded

    _STOP = {"the", "and", "for", "with", "that", "this", "from", "your", "have", "will",
             "what", "when", "where", "which", "their", "there", "then", "than", "them",
             "into", "about", "over", "under", "only", "also", "been", "being", "does",
             "each", "must", "should", "would", "could", "user", "output", "provide"}

    @classmethod
    def _tokens(cls, text: str) -> set:
        import re
        return {w for w in re.findall(r"[a-z]{4,}", (text or "").lower()) if w not in cls._STOP}

    # §17.5 invariant 1 (W333) — the namespace for owner-less / organism-internal memory. Recall is
    # scoped to the CALLER's own namespace PLUS this shared platform namespace, never across tenants.
    PLATFORM_NS = "platform"
    # §17.5 (W496, FU-258) — THE UNATTRIBUTED NAMESPACE. The gateway writes every completion here, and
    # only 9 of its 61 call sites thread an account id, so 52 calls' prompts AND answers were stamped
    # `platform` — the one namespace recall reads for EVERY tenant. Threading 52 call sites correctly
    # is the ongoing work; making the DEFAULT safe is the fix, because a call site that forgets must
    # not be able to leak. An unattributed write is recorded (the platform still has its audit trail)
    # and is never eligible for recall by anyone.
    UNATTRIBUTED_NS = "unattributed"

    def add_memory(self, text: str, metadata: Dict[str, Any] | None = None,
                   owner_id: str | None = None, platform: bool = False):
        """Store one memory. §17.5 invariant 1 (W333): the owning tenant is stamped into metadata
        so recall can be scoped — previously every write landed in one global pool with an empty
        metadata dict, so any user's prompts/responses were retrievable into any other user's AI
        calls (reproduced live: one user's confidential prompt shipped into another's public
        website). `owner_id=None` means genuinely shared platform memory (organism beats)."""
        meta = dict(metadata or {})
        # §17.5 (W496, FU-258) — `owner_id or PLATFORM_NS` made "nobody threaded an id" identical to
        # "this is shared platform memory". Platform memory is now written DELIBERATELY (platform=True,
        # which the organism's own beats pass); anything else with no id is UNATTRIBUTED and unrecallable.
        meta.setdefault("owner_id", owner_id or (self.PLATFORM_NS if platform else self.UNATTRIBUTED_NS))
        # G58 (FU-2425) - an entry carries its writer's account id (owner_ids.binding over the owner's name) and the
        # time it was made, so the kept-questions pages count and forget only the caller's own by the account-id rule
        #  G186 (FU-3517) - and an entry with no owner carries the time too, so the retention rule can age it out
        if not platform:
            meta.setdefault("made_at", __import__("time").strftime("%Y-%m-%dT%H:%M:%SZ", __import__("time").gmtime()))
        if owner_id and not platform:
            try:
                from agentic_core.auth import owner_ids as _oi2425
                for _k, _v in _oi2425.binding(owner_id).items():
                    meta.setdefault(_k, _v)
            except Exception:   # noqa: BLE001 - unbound: read by the rule over its name and made_at
                pass
        # W368 — the read→append→write cycle was UNSERIALISED: concurrent writers each loaded the
        # same list and wrote back their own copy, so all but one append was destroyed (measured:
        # 107 of 120 memories lost under 8 concurrent writers). The gateway writes here after every
        # completion, so this ran on the live request path. store_lock serialises it across threads
        # AND processes, exactly as the money paths and the constitutional ledger already do.
        from agentic_core.config import store_lock
        try:
            with store_lock(self.storage_path):
                memories = self._load()
                memories.append({"text": text, "metadata": meta})
                self._write(memories[-self.MAX_MEMORIES:])
        except TimeoutError:
            # A memory is a convenience, never worth failing the caller's AI call over. Losing one
            # under extreme contention is acceptable; corrupting the store is not — so we simply
            # do not write, and say so in the log rather than silently pretending success.
            logger.warning("memory write skipped: store busy (lock timeout) — memory not stored")

    def query_memory(self, query: str, k: int = 3, owner_id: str | None = None) -> List[str]:
        """W277 — SCORED retrieval that genuinely fires: rank memories by meaningful-token overlap
        with the query (≥2 shared tokens to count), best-then-most-recent first, top k.
        §17.5 invariant 1 (W333): recall is TENANT-SCOPED — only the caller's own namespace and the
        shared platform namespace are eligible; another tenant's memory can never be recalled.
        `owner_id=None` sees only platform memory (the safe default for anonymous/unattributed
        callers), never the whole pool."""
        q = self._tokens(query)
        if not q:
            return []
        from agentic_core.auth import erase_person as _ep193
        if any(r.get("kind") == "kept" for r in (_ep193.shut_stores() or [])):
            return []       # review 2 of G193: a deleted question cannot be named while the log is shut, and may be here still
        # §17.5 (W496, FU-258) — the platform namespace stays recallable for the organism's own
        # notes, but a row the GATEWAY wrote there without an account id is a user's prompt and answer
        # in a shared space: those are excluded by their own marker, legacy rows included, so a fix
        # today does not leave yesterday's writes readable by every tenant.
        allowed = {owner_id or self.UNATTRIBUTED_NS, self.PLATFORM_NS}
        if owner_id is None:
            # an anonymous caller sees platform notes only — never another tenant's, never unattributed
            allowed = {self.PLATFORM_NS}
        need = min(2, len(q))    # a 1-token query can genuinely match with 1 — 2 would be unreachable
        scored = []
        for i, m in enumerate(self._load()):
            _md = m.get("metadata") or {}
            if _md.get("owner_id", self.PLATFORM_NS) not in allowed:
                continue
            if _md.get("owner_read_from_request"):       # G186 (FU-3517) - its caller named no owner: never recalled,
                continue                                 # as before; it is the person's to be given and erased
            # a completion written with no account id: recorded, never recalled (legacy rows carry
            # `agent` from the gateway and the platform namespace — that pair is the marker)
            if (_md.get("owner_id") == self.PLATFORM_NS and _md.get("agent")
                    and owner_id is not None):
                continue
            overlap = len(q & self._tokens(m.get("text", "")))
            if overlap >= need:
                scored.append((overlap, i, m["text"]))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        return [t for _, _, t in scored[:max(1, int(k))]]

    #  W1745 (M18; P4.2) - A PERSON'S OWN ENTRIES, READ AND FORGOTTEN. Read strictly first (_load above heals a
    #  damaged store by keeping its valid prefix, which a delete must never write back as the whole store): an
    #  unreadable store is refused, nothing forgotten. The owner and the tool are matched exactly, never by a part
    #  of a name; one row's entries are those made from its prompt ("User: <prompt>", or "User: <prompt> | AI: ...").
    def _load_strict(self) -> List[Dict[str, Any]]:
        from agentic_core.config import read_json_strict
        return read_json_strict(self.storage_path, [], list)

    @staticmethod
    def _mine(m, owner: str, agents, prompt=None) -> bool:
        md = m.get("metadata") if isinstance(m, dict) else None
        if not (isinstance(md, dict) and md.get("owner_id") == owner and md.get("agent") in set(agents)):
            return False
        if prompt is None:
            return True
        text = str(m.get("text") or "")
        return text == f"User: {prompt}" or text.startswith(f"User: {prompt} | AI: ")

    def entries_for(self, owner: str, agents, prompt=None) -> List[Dict[str, Any]]:
        """The person's entries for the tools named (and, given a prompt, those made from it)."""
        if not owner or not agents:
            return []
        return [m for m in self._load_strict() if self._mine(m, owner, agents, prompt)]

    def bind_entries(self, owner: str, agents, prompt: str, binding: Dict[str, Any], only_if) -> int:
        """G82 (FU-2925) - the entries made from one question that `only_if` passes, bound to the account the question was
        returned to (api/kept.py returned_to), under the store's lock, from a strict read. Returns how many."""
        from agentic_core.config import store_lock
        with store_lock(self.storage_path):
            if not os.path.exists(self.storage_path):
                return 0
            rows = self._load_strict()
            hit = [m for m in rows if self._mine(m, owner, agents, prompt) and only_if(m)]
            for m in hit:
                m["metadata"].update(binding)
            if hit:
                self._write(rows)
            return len(hit)

    def forget(self, owner: str, agents, prompt=None, keep_if=None) -> int:
        """The person's entries for the tools named (or those made from one prompt) taken out, under the store's
        lock, from a strict read. Returns how many. G58 (FU-2425): `keep_if(entry)` keeps an entry that matches but
        is not the caller's own (an earlier holder's of the same name, by the account-id rule)."""
        if not owner or not agents:
            return 0
        from agentic_core.config import store_lock
        with store_lock(self.storage_path):
            if not os.path.exists(self.storage_path):
                return 0
            rows = self._load_strict()
            kept = [m for m in rows if not (self._mine(m, owner, agents, prompt)
                                            and not (keep_if is not None and keep_if(m)))]
            if len(kept) != len(rows):
                self._write(kept)
            return len(rows) - len(kept)

memory = VectorMemory()
