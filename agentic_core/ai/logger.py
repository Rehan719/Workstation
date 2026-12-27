import sqlite3
import datetime
import logging
import os
import uuid
from agentic_core.store_paths import INTERACTIONS_DB

class InteractionLogger:
    def __init__(self):
        self.db_path = str(INTERACTIONS_DB)
        self._not_opened = False
        try:
            self._init_db()
        except sqlite3.OperationalError:             # locked, or the disk
            raise
        except sqlite3.DatabaseError:                # review 2 of G193: a damaged log does not keep the platform from starting.
            self._not_opened = True                  # Nothing is read from it or written to it until it opens
            logging.getLogger(__name__).error("the interaction log %s is damaged: it stays shut, and an AI answer that cannot be "
                                              "logged is not given", os.path.basename(self.db_path))

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS logs
                     (timestamp TEXT, agent TEXT, user_query TEXT, ai_response TEXT, feedback INTEGER)''')
        # §17.5 invariant 1 (W333) — the interaction log is the third tenant-blind store (parallel
        # to VectorMemory and to memory_v01, the avatar and upload memory the Owner retired on 2026-11-22,
        # W1196); stamp the owning tenant so it is never a cross-tenant read
        # surface. Added idempotently to the existing table (older DBs gain the column, NULL = legacy).
        cols = {r[1] for r in c.execute("PRAGMA table_info(logs)").fetchall()}
        if "owner_id" not in cols:
            c.execute("ALTER TABLE logs ADD COLUMN owner_id TEXT")
        _kept_ids(c)
        conn.commit()
        conn.close()

    def log_interaction(self, agent, query, response, feedback=0, owner_id=None, basis=None, said=None):
        if self._not_opened:                         # it may have been put back since
            self._init_db()
            self._not_opened = False
        conn = sqlite3.connect(self.db_path, timeout=LOG_WAIT_SECONDS)
        c = conn.cursor()
        _kept_ids(c, fill=False)        # review 2 of M18: the legacy rows were given ids when the log opened
        c.execute("INSERT INTO logs (timestamp, agent, user_query, ai_response, feedback, owner_id, kept_id, owner_basis, "
                  "said) "
                  "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  (datetime.datetime.now().isoformat(), agent, query, response, feedback, owner_id,
                   uuid.uuid4().hex[:16], basis, said))
        conn.commit()
        conn.close()

def _kept_ids(c, fill: bool = True) -> None:
    """W1745 (M18) - each row's kept id: a column added to an older log, and an id given to each row without one, so
    a row a person is shown is named the same after any delete and VACUUM (SQLite may renumber rowids on VACUUM).
    Review 2 of M18: the rows without one are filled when the log opens and before a person's read or delete
    (fill), not at every write, which would read the whole table each time a question is logged."""
    cols = {r[1] for r in c.execute("PRAGMA table_info(logs)").fetchall()}
    #  G186 (FU-3517) - how the owner was read (words_owner.py's fixed strings; it names no person). NULL: a row kept
    #  before the owner was read at one place. Here, not only when the log is made: a restore may put back an older log
    #  said: what the person typed, where the caller of the gateway says it, beside the prompt composed from it
    #  Review 2 of G186: owner_id with them (a log older still, put back while the platform runs, refused every row until
    #  a restart), and a column another writer added between the read above and here is no failure
    for col in ("owner_id", "kept_id", "owner_basis", "said"):
        if col not in cols:
            try:
                c.execute(f"ALTER TABLE logs ADD COLUMN {col} TEXT")
            except sqlite3.OperationalError as exc:
                if "duplicate column" not in str(exc):
                    raise
    if fill:
        c.execute("UPDATE logs SET kept_id = lower(hex(randomblob(8))) WHERE kept_id IS NULL")


#  review 2 of M18 - HOW LONG A WRITER WAITS FOR THE LOG. A person's delete rebuilds the whole file (VACUUM), holding
#  it alone while it does: 13 s on a log of 781 MB here, past SQLite's 5 s default, so another person's question being
#  logged meanwhile failed ("database is locked": an error on the gateway's call, a row lost on the stream path).
#  Every connection here waits this long instead.
LOG_WAIT_SECONDS = 120


interaction_logger = InteractionLogger()


class LogUnreadable(RuntimeError):
    """W1745 - the interaction log exists and could not be read whole: nothing is listed as empty, nothing deleted."""


def _open_strict(path: str):
    """The log opened for a person's own read or delete, read strictly: a file that is not a SQLite database, or one
    whose pages fail the quick check, is refused (LogUnreadable), never read as empty."""
    conn = sqlite3.connect(path, timeout=LOG_WAIT_SECONDS)
    try:
        ok = conn.execute("PRAGMA quick_check").fetchone()
        if not ok or ok[0] != "ok":
            raise LogUnreadable("the interaction log failed its check")
        _kept_ids(conn)
        conn.commit()
        return conn
    except sqlite3.DatabaseError as exc:
        conn.close()
        raise LogUnreadable(f"the interaction log could not be read whole ({exc.__class__.__name__})") from None
    except LogUnreadable:
        conn.close()
        raise


def _agents_clause(agents):
    names = sorted({str(a) for a in agents})
    return (" AND agent IN (" + ",".join("?" for _ in names) + ")", names) if names else (" AND 0", [])


def rows_for(owner: str, agents, db_path=None) -> list:
    """W1745 (M18; P4.2) - one person's rows of the interaction log for the tools named, oldest first: the kept id,
    when, which tool, and the kept question and answer whole with their lengths. The owner is matched exactly, never
    by a part of a name; a tool not in the list is never read. A log that is not there holds none."""
    path = str(db_path or interaction_logger.db_path)
    if not owner or not agents or not os.path.exists(path):
        return []
    clause, names = _agents_clause(agents)
    conn = _open_strict(path)
    try:
        got = conn.execute("SELECT kept_id, timestamp, agent, user_query, ai_response FROM logs WHERE owner_id = ?"
                           + clause + " ORDER BY rowid", [owner, *names]).fetchall()
    except sqlite3.DatabaseError as exc:
        raise LogUnreadable(f"the interaction log could not be read whole ({exc.__class__.__name__})") from None
    finally:
        conn.close()
    return [{"id": k, "when": t, "agent": a, "question": q or "", "answer": r or "",
             "question_length": len(q or ""), "answer_length": len(r or "")} for k, t, a, q, r in got]


#  G82 (FU-2925) - A KEPT QUESTION THAT IS NO ONE'S, RETURNED. The log keeps a row under its owner's name and the time it
#  was written; a row whose time cannot be read is no one's (api/kept.py). account_id, a column added at the first
#  return, holds the account id a row was returned to (auth/record_returns.py: an administrator's offer and the person's
#  own confirmation); no other writer sets it.
def _returned_column(c) -> None:
    if "account_id" not in {r[1] for r in c.execute("PRAGMA table_info(logs)").fetchall()}:
        c.execute("ALTER TABLE logs ADD COLUMN account_id TEXT")


def row_named(kept_id: str, db_path=None):
    """{id, when, agent, owner_id, question, account_id} of one row by its kept id, or None; read strictly."""
    path = str(db_path or interaction_logger.db_path)
    if not kept_id or not os.path.exists(path):
        return None
    conn = _open_strict(path)
    try:
        _returned_column(conn)
        conn.commit()
        got = conn.execute("SELECT kept_id, timestamp, agent, owner_id, user_query, account_id FROM logs "
                           "WHERE kept_id = ?", [str(kept_id)]).fetchone()
    except sqlite3.DatabaseError as exc:
        raise LogUnreadable(f"the interaction log could not be read whole ({exc.__class__.__name__})") from None
    finally:
        conn.close()
    return dict(zip(("id", "when", "agent", "owner_id", "question", "account_id"), got)) if got else None


def which_named(kept_ids, db_path=None) -> set:
    """G193 (FU-3552) - those of KEPT_IDS a row of the log has; read strictly, once for them all."""
    path = str(db_path or interaction_logger.db_path)
    if not kept_ids or not os.path.exists(path):
        return set()
    conn = _open_strict(path)
    try:
        return {r[0] for r in conn.execute("SELECT kept_id FROM logs")} & {str(k) for k in kept_ids}
    except sqlite3.DatabaseError as exc:
        raise LogUnreadable(f"the interaction log could not be read whole ({exc.__class__.__name__})") from None
    finally:
        conn.close()


def return_row(kept_id: str, owner: str, account_id: str, db_path=None) -> int:
    """The row bound to the account it is returned to, only while it is still that name's and bound to no account."""
    conn = _open_strict(str(db_path or interaction_logger.db_path))
    try:
        _returned_column(conn)
        n = conn.execute("UPDATE logs SET account_id = ? WHERE kept_id = ? AND owner_id = ? AND account_id IS NULL",
                         [account_id, str(kept_id), owner]).rowcount
        conn.commit()
        return n
    finally:
        conn.close()


def returned_ids(owner: str, db_path=None) -> dict:
    """{kept id: the account id it was returned to} of one name's rows ({} while none was ever returned)."""
    path = str(db_path or interaction_logger.db_path)
    if not owner or not os.path.exists(path):
        return {}
    conn = _open_strict(path)
    try:
        _returned_column(conn)
        conn.commit()
        return dict(conn.execute("SELECT kept_id, account_id FROM logs WHERE owner_id = ? AND account_id IS NOT NULL",
                                 [owner]).fetchall())
    except sqlite3.DatabaseError as exc:
        raise LogUnreadable(f"the interaction log could not be read whole ({exc.__class__.__name__})") from None
    finally:
        conn.close()


def delete_rows(owner: str, agents=None, rowid=None, db_path=None) -> int:
    """W1745 (M18; P4.2) - one person's rows taken out of the interaction log: every row of the owner (agents None:
    the erasure's, W1717), or only the tools named, or only the one row whose kept id is `rowid`. The owner is matched
    exactly. PRAGMA secure_delete=ON overwrites the deleted rows' bytes, and VACUUM rebuilds the file, so nothing of
    them stays in its free pages. Returns the rows taken out; a log that is not there takes out none."""
    path = str(db_path or interaction_logger.db_path)
    if not owner or not os.path.exists(path):
        return 0
    conn = _open_strict(path) if agents is not None else sqlite3.connect(path, timeout=LOG_WAIT_SECONDS)
    try:
        conn.execute("PRAGMA secure_delete=ON")
        sql, args = "DELETE FROM logs WHERE owner_id = ?", [owner]
        if agents is not None:
            clause, names = _agents_clause(agents)
            sql, args = sql + clause, args + names
        if rowid is not None:
            sql, args = sql + " AND kept_id = ?", args + [str(rowid)]
        n = conn.execute(sql, args).rowcount
        conn.commit()
        conn.execute("VACUUM")
        return n
    finally:
        conn.close()


def erase_owner(owner_id: str, db_path=None) -> int:
    """W1717 (FU-1863) - one person's rows taken out of the interaction log, by the exact owner_id, for the erasure
    (agentic_core/retention.py). PRAGMA secure_delete=ON overwrites the deleted rows' bytes, and VACUUM rebuilds the
    file, so nothing of them stays in its free pages (a plain DELETE leaves the bytes there). Returns the rows taken
    out; a log that is not there takes out none."""
    #  W1745 (M18) - the one deleting path: delete_rows, for every row of the owner
    return delete_rows(owner_id, None, None, db_path)


#  G186 (FU-3517, P4.2) - THE ROWS WITH NO OWNER. A row kept before the owner was read at one place, and a row of the
#  platform's own work, is under nobody's name, so no erasure by name reaches it. They are counted for the erasure's
#  report and aged out by the retention rule (agentic_core/retention.py); a row kept with sign-in off says so in its
#  basis and is never among them: it is the one person's own.
_UNOWNED = "owner_id IS NULL AND (owner_basis IS NULL OR owner_basis <> ?) AND user_query NOT LIKE '[NOT KEPT:%'"


def unowned_rows(db_path=None) -> dict:
    """{"rows", "oldest", "platform", "older"}: the rows under no name, the oldest's time, how many say whose work they are,
    and how many rows under a name were kept before a row said why it is that person's (G186: those are not looked into)."""
    from agentic_core.ai.words_owner import SIGN_IN_OFF, WORK
    path = str(db_path or interaction_logger.db_path)
    if not os.path.exists(path):
        return {"rows": 0, "oldest": None, "platform": 0, "older": 0}
    conn = _open_strict(path)
    try:
        n, oldest, ours = conn.execute(
            "SELECT COUNT(*), MIN(timestamp), COALESCE(SUM(owner_basis LIKE ? || '%'), 0) FROM logs WHERE " + _UNOWNED,
            [WORK, SIGN_IN_OFF]).fetchone()
        older = conn.execute("SELECT COUNT(*) FROM logs WHERE owner_id IS NOT NULL AND owner_basis IS NULL").fetchone()[0]
        return {"rows": n, "oldest": oldest, "platform": ours, "older": older}
    except sqlite3.DatabaseError as exc:
        raise LogUnreadable(f"the interaction log could not be read whole ({exc.__class__.__name__})") from None
    finally:
        conn.close()


def signed_off_rows(db_path=None) -> int:
    """The rows under no name that say they were kept while sign-in was off: the one person's of that time, never aged
    out, and in no erasure's reach by a name (its report says how many)."""
    from agentic_core.ai.words_owner import SIGN_IN_OFF
    path = str(db_path or interaction_logger.db_path)
    if not os.path.exists(path):
        return 0
    conn = _open_strict(path)
    try:
        return conn.execute("SELECT COUNT(*) - COUNT(owner_id) FROM logs WHERE owner_basis = ?", [SIGN_IN_OFF]).fetchone()[0]
    except sqlite3.DatabaseError as exc:
        raise LogUnreadable(f"the interaction log could not be read whole ({exc.__class__.__name__})") from None
    finally:
        conn.close()


def delete_unowned(before: str, db_path=None) -> int:
    """The rows under no name written before this time taken out, as delete_rows takes a person's (secure_delete, then
    VACUUM when any went). Returns how many."""
    from agentic_core.ai.words_owner import SIGN_IN_OFF
    path = str(db_path or interaction_logger.db_path)
    if not os.path.exists(path):
        return 0
    conn = _open_strict(path)
    try:
        conn.execute("PRAGMA secure_delete=ON")
        n = conn.execute("DELETE FROM logs WHERE " + _UNOWNED + " AND timestamp < ?", [SIGN_IN_OFF, before]).rowcount
        conn.commit()
        if n:
            conn.execute("VACUUM")
        return n
    finally:
        conn.close()
