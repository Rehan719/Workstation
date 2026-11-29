import sqlite3
import datetime
import os
from agentic_core.store_paths import INTERACTIONS_DB

class InteractionLogger:
    def __init__(self):
        self.db_path = str(INTERACTIONS_DB)
        self._init_db()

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
        conn.commit()
        conn.close()

    def log_interaction(self, agent, query, response, feedback=0, owner_id=None):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("INSERT INTO logs (timestamp, agent, user_query, ai_response, feedback, owner_id) "
                  "VALUES (?, ?, ?, ?, ?, ?)",
                  (datetime.datetime.now().isoformat(), agent, query, response, feedback, owner_id))
        conn.commit()
        conn.close()

interaction_logger = InteractionLogger()


def erase_owner(owner_id: str, db_path=None) -> int:
    """W1717 (FU-1863) - one person's rows taken out of the interaction log, by the exact owner_id, for the erasure
    (agentic_core/retention.py). PRAGMA secure_delete=ON overwrites the deleted rows' bytes, and VACUUM rebuilds the
    file, so nothing of them stays in its free pages (a plain DELETE leaves the bytes there). Returns the rows taken
    out; a log that is not there takes out none."""
    path = str(db_path or interaction_logger.db_path)
    if not owner_id or not os.path.exists(path):
        return 0
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA secure_delete=ON")
        n = conn.execute("DELETE FROM logs WHERE owner_id = ?", (owner_id,)).rowcount
        conn.commit()
        conn.execute("VACUUM")
        return n
    finally:
        conn.close()
