"""
The C-Suite meeting log (MeetingLog and its instance meeting_log), which the AI CEO's debate flow writes and reads.

THE AVATAR AND UPLOAD MEMORY IS RETIRED (W1196, FU-1843), as the Owner ruled on 2026-11-22 (P3.32). This module
held it: MemoryV01 and its instance, which every avatar message and every extracted upload wrote and which no
production caller read back. It opened a chromadb collection with no embedding function, so its first write fetched
chromadb's default embedding model from an outside host into the user's home; its client kept everything in this
process only, while this docstring said the memory was kept for good. MemoryV01, its instance and the chromadb
import are removed, so nothing writes that memory, nothing reads it and nothing fetches a model for it. The AI CEO
and the avatars recall from VectorMemory (agentic_core/ai/memory.py), which this does not change.

The ruling's reason, which any later memory must meet: if conversation memory is wanted later, it is to be built
after sign-in, with a retention period and with no outside download. chromadb is no longer declared: W3404 removed it
by the Owner's ruling of 2026-12-12 (FU-2502); no module imports it.

W1713 (FU-1968, P4.1) - THE DEBATE RECORD IS PER PERSON AND PER SCOPE. Every entry carries its owner (the signed-in
person who called the meeting, or the single-user owner with sign-in off) and its scope (the chat's: an entity id or
"workstation"). A chat is handed only the entries of its own scope and owner; the two GET routes answer a person their
own entries and an administrator all; an entry with no owner (the shape before this round) is an administrator's only
while sign-in is on. What is NOT per person: the list itself is one process-wide list, kept in this process's memory
only and never written to disk, so a restart empties it (keeping a person's words is a retention question, W1716's
register). MAX_ENTRIES is now kept PER SCOPE (the oldest entries of a scope are cut first), so one entity's meetings
can never crowd another's out of the record, and MAX_TOTAL bounds the whole list (the oldest entries of all are cut
past it).
"""
import datetime as _dt


class MeetingLog:
    """The C-Suite debate record.

    W400 - this was a type('Mock', ...) whose lambdas took no self, so EVERY bound call raised
    "TypeError: <lambda>() takes 0 positional arguments but 1 was given". Two live paths hit it:
    GET /api/v138/ceo/meeting/minutes (a 500 on a plain GET) and ceo.py's debate flow, which calls
    get_recent_debate() before synthesising. post_argument survived only because "lambda *a" happens
    to swallow self - so every argument the C-Suite posted went nowhere, silently.

    It also returned the literal string "# Minutes" as the meeting minutes. It now records what was
    actually argued and renders that; with nothing recorded it says so, rather than emitting a
    header that looks like a document.
    """

    MAX_ENTRIES = 500          # W1713 - per scope
    MAX_TOTAL = 10000          # W1713 - the whole list

    def __init__(self) -> None:
        self.log: list[dict] = []

    def post_argument(self, agent: str, argument: str, stance: str = "", served_by: str = "",
                      owner_id: str | None = None, scope: str | None = None) -> None:
        self.log.append({
            "agent": agent,
            "argument": argument,
            "stance": stance,
            "served_by": served_by,          # W475 (ledger v4 R3.0) — who produced the position
            "owner_id": owner_id or None,    # W1713 (FU-1968) - who called the meeting
            "scope": scope or "workstation",  # W1713 - the chat's scope: an entity id or "workstation"
            "at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        })
        #  W1713 - the cap is per scope, so one entity's meetings never cut another's entries
        mine = [i for i, e in enumerate(self.log) if entry_scope(e) == (scope or "workstation")]
        for i in reversed(mine[:-self.MAX_ENTRIES]):
            del self.log[i]
        del self.log[:-self.MAX_TOTAL]

    def entries_for(self, scope: str, owner_id: str | None, unowned: bool) -> list:
        """W1713 (FU-1968) - the entries a chat on SCOPE may be handed: that scope's, and of them those whose owner is
        OWNER_ID (None: any owner, which is sign-in off) and, when UNOWNED, those with no owner (the shape before this
        round: an administrator's)."""
        return [e for e in self.log if isinstance(e, dict) and entry_scope(e) == scope
                and (owner_id is None or e.get("owner_id") == owner_id or (unowned and not e.get("owner_id")))]

    def get_recent_debate(self, limit: int = 12, *, scope: str = "workstation", owner_id: str | None = None,
                          unowned: bool = False) -> str:
        recent = self.entries_for(scope, owner_id, unowned)[-limit:]
        if not recent:
            return "No recent debates recorded."
        out = []
        for e in recent:
            stance = " (" + e["stance"] + ")" if e.get("stance") else ""
            out.append(e["agent"] + stance + ": " + e["argument"])
        return chr(10).join(out)

    def export_minutes(self, entries: list | None = None) -> str:
        entries = self.log if entries is None else entries     # W1713 - the entries this reader may see
        if not entries:
            return ("# C-Suite meeting minutes" + chr(10) + chr(10)
                    + "No arguments have been recorded. Nothing is minuted because nothing was said."
                    + chr(10))
        lines = ["# C-Suite meeting minutes", ""]
        for e in entries:
            stance = " - **" + e["stance"] + "**" if e.get("stance") else ""
            lines.append("- `" + str(e.get("at", "")) + "` **" + e["agent"] + "**"
                         + stance + ": " + e["argument"])
        lines.append("")
        lines.append("_" + str(len(entries)) + " argument(s) recorded._")
        return chr(10).join(lines)


def entry_scope(entry: dict) -> str:
    """W1713 - an entry's scope; one written before this round carries none and is the platform's ("workstation")."""
    return str(entry.get("scope") or "workstation") if isinstance(entry, dict) else ""


meeting_log = MeetingLog()
