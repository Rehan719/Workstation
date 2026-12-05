import logging
import json
import os
from typing import List, Dict, Any
from datetime import datetime
from agentic_core.store_paths import LOG_DIR

logger = logging.getLogger(__name__)

#  W1766 (M19; FU-1955) - what the introspection record's reasoning is, on the record and for every reader
STATED_REASONING_BASIS = "stated by the caller; not a trace of the model's internals"


def stated_entry(entry: Any) -> Any:
    """W1766 - one introspection record as every reader is given it: an old record's reasoning_steps is read as
    stated_reasoning, with the basis. A copy: the record on disk is never rewritten."""
    if not isinstance(entry, dict):
        return entry
    out = dict(entry)
    if "stated_reasoning" not in out and "reasoning_steps" in out:
        out["stated_reasoning"] = out.pop("reasoning_steps")
    out.pop("reasoning_steps", None)
    out["stated_reasoning_basis"] = STATED_REASONING_BASIS
    return out


class AutonomyPipelines:
    """
    v1.0 Production: Unified Autonomy Pipelines.
    Introspection, Retrospection, and Extrospection for AI CEO self-evolution.
    """
    def __init__(self, log_dir: str = None):
        if not log_dir:
            log_dir = str(LOG_DIR / "autonomy")
        self.log_dir = log_dir
        os.makedirs(self.log_dir, exist_ok=True)
        self.introspection_log = []
        self.trends = []

    def log_introspection(self, action: str, reasoning: List[str], confidence: float):
        """Introspection: log the reasoning the CALLER stated for an action.

        W1766 (merged round M19; FU-1955, P3.32) - its docstring called this text the internal reasoning, stored as
        reasoning_steps: it is what the caller passed, not a trace of any model's internals, and the record says so
        (stated_reasoning, with its basis). Records written before are read as stated too (read_introspection renames
        the key on read; nothing on disk is rewritten)."""
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "action": action,
            "stated_reasoning": reasoning,
            "stated_reasoning_basis": STATED_REASONING_BASIS,
            "confidence": confidence,
            # W415 — this was the literal ["Article 1127", "Article 306"] stamped on EVERY entry and
            # persisted to introspection.json, asserting the logged action had been checked against
            # two named constitutional articles. Nothing on this path evaluates constitutional
            # alignment; the `action` string is never examined at all.
            "constitution_alignment": {
                "status": "not_evaluated",
                "detail": "no constitutional check runs on this logging path",
            },
        }
        #  W1766 - THE RECORDS ALREADY ON DISK ARE KEPT AS THEY WERE WRITTEN. The list started empty in each process and
        #  the save replaced the file with it, so the first entry a process logged dropped every earlier record. Each
        #  save now reads the file afresh under its lock and writes it back, atomically, with this one record added
        #  (review 1: a list read once per process still dropped what another writer had saved since), so the old
        #  records are written back unchanged (an old one keeps its reasoning_steps; readers rename it on read). A file
        #  there that cannot be read is not overwritten.
        self.introspection_log.append(entry)
        self._append_on_disk1766(entry)
        return entry

    def _append_on_disk1766(self, entry: Dict[str, Any]) -> bool:
        """W1766 (review 1) - one record added to the file as it is now, under the file's lock, written atomically.
        False (and nothing written) when the file cannot be read as a list or the lock is not had."""
        from agentic_core.config import atomic_write_json, store_lock
        path = os.path.join(self.log_dir, "introspection.json")
        try:
            with store_lock(path):
                ok, rows = self._on_disk1766()
                if not ok:
                    logger.warning("introspection.json cannot be read as a list of records; it is not overwritten")
                    return False
                atomic_write_json(path, rows + [entry])
                return True
        except (OSError, TimeoutError) as e:
            logger.warning("introspection record not saved (%s)", e.__class__.__name__)
            return False

    def _on_disk1766(self):
        """(may the file be written, the records on it as written): no file is (True, []); one that cannot be read
        as a list is (False, []), so it is never overwritten."""
        path = os.path.join(self.log_dir, "introspection.json")
        if not os.path.exists(path):
            return True, []
        try:
            with open(path, encoding="utf-8") as f:
                rows = json.load(f)
        except (OSError, ValueError):
            return False, []
        return (True, rows) if isinstance(rows, list) else (False, [])

    def read_introspection(self) -> List[Dict[str, Any]]:
        """W1766 - the introspection records on disk, each read as stated (stated_entry); the file is not rewritten.
        An unreadable file reads as no records, said by the empty list (nothing here serves it to a page)."""
        try:
            with open(os.path.join(self.log_dir, "introspection.json"), encoding="utf-8") as f:
                rows = json.load(f)
        except (OSError, ValueError):
            return []
        return [stated_entry(r) for r in rows] if isinstance(rows, list) else []

    def run_retrospection(self, incident_log: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Retrospection: summarise the failures in a supplied incident log.

        No root-cause analyser exists in this repo, so the cause is reported as un-analysed rather
        than asserted.
        """
        # W415 — called with no argument, this MANUFACTURED its own incident
        # ([{"status": "FAILED", "reason": "PQC Handshake Timeout", ...}]) under a comment claiming
        # "Read from existing logs" — it read nothing. The post-mortem it then wrote to
        # LOG_DIR/autonomy was a durable record of a failure that never happened. There is no
        # incident store anywhere in this repo to read, so the honest answer to "no log supplied"
        # is that nothing was examined.
        if incident_log is None:
            return {"status": "NOT_CHECKED",
                    "incident_count": 0,
                    "message": "No incident log supplied, and no incident store exists to read."}

        failures = [i for i in incident_log if i.get("status") == "FAILED"]
        if not failures:
            return {"status": "NOMINAL", "message": "No incidents requiring retrospection."}

        # W415 — `root_cause_analysis` was the fixed string "Lattice-based signature derivation
        # exceeded latency thresholds in standalone mode." with a fixed `proposed_fixes` pair,
        # identical for every incident_log ever passed in. A reader of post_mortem_PM-*.json takes
        # a root-cause analysis for a derived finding; nothing here analyses the log. Report what
        # the log genuinely says (the reported reasons — real, derived from the input) and report
        # the causal analysis as not performed.
        post_mortem = {
            "timestamp": datetime.utcnow().isoformat(),
            "incident_count": len(failures),
            "observed_failure_reasons": sorted({str(i.get("reason") or "unspecified") for i in failures}),
            "root_cause_analysis": None,
            "root_cause_status": "NOT_ANALYSED",
            "root_cause_detail": ("No root-cause analyser is implemented; only the reasons reported "
                                  "by the incidents themselves are known."),
            "proposed_fixes": [],
            "proposed_fixes_status": "NOT_IMPLEMENTED",
            "automated_ticket_id": f"PM-{datetime.utcnow().strftime('%Y%m%d%H%M')}"
        }
        self._save_to_file(f"post_mortem_{post_mortem['automated_ticket_id']}.json", post_mortem)
        return post_mortem

    def run_extrospection(self, external_data: List[str] = None) -> Dict[str, Any]:
        """Extrospection: map SUPPLIED external trend signals to suggested updates."""
        # W415 — with no argument this invented its own "external" signals ("Global PQC Adoption",
        # "Interfaith AI Ethics Consensus v2") and then reported external_signals_analyzed: 2, so a
        # run that observed nothing looked like two real-world signals had been scanned. No external
        # feed is wired to this method; there is nothing to fall back to.
        if external_data is None:
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "status": "NOT_CHECKED",
                "external_signals_analyzed": 0,
                "suggested_actions": [],
                "detail": ("No external signal feed is wired; pass external_data explicitly to have "
                           "signals mapped."),
            }

        suggested_updates = []
        for trend in external_data:
            if "pqc" in trend.lower():
                # W526 (P3.15, found W521) — this recommended a signature parameter set that DOES
                # NOT EXIST in the family it named (the real ones are 2, 3 and 5; it asked for 7).
                # The algorithm name is in the commit message, not here, because a guard forbids it
                # in source. Of the four over-claims this round fixed it
                # was the worst: the others described work that was not happening, while this told
                # a user to do something impossible, from the CEO surface. The suggestion now names
                # what this platform actually has and what adopting a real scheme would require.
                suggested_updates.append(
                    "Post-quantum signing is NOT implemented here: clearance verdicts are attested "
                    "with a keyed MAC (HMAC-SHA3-512) under a configured key, which proves the key "
                    "holder produced a payload and does not identify a signer to a third party. "
                    "Adopting a post-quantum signature would need a vetted library and a key "
                    "custody decision, neither of which exists yet - so this is a decision to "
                    "take, not an upgrade to apply.")
            if "religion" in trend.lower() or "interfaith" in trend.lower():
                suggested_updates.append("Extend QEP-Religion with interfaith-dialogue datasets.")

        self.trends.extend(suggested_updates)
        # W576 (FU-334) — THE SIBLING RETURNS AGREE ON THEIR KEYS. The not-checked branch above
        # carries `status` and `detail` and this one did not, so a caller reading `status` got
        # `undefined` depending on which path ran — and the path that ran is exactly what `status`
        # exists to tell them. The same class W524 fixed in the cognitive engines: a key set that
        # changes with the branch makes every consumer index defensively or be wrong.
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "status": "CHECKED",
            "detail": (f"{len(external_data)} supplied external signal(s) were mapped to "
                       f"{len(suggested_updates)} suggested update(s). These are SUPPLIED signals: "
                       f"no external feed is wired to this method, so nothing was observed in the "
                       f"world here"),
            "external_signals_analyzed": len(external_data),
            "suggested_actions": suggested_updates
        }

    def generate_v10_roadmap(self) -> str:
        """v0.9: Automatically generate the v1.0 Roadmap (a fixed template, not a derived plan)."""
        roadmap_path = "v1.0_ROADMAP.md"

        # W415 — the generated document said "Based on v0.9 performance and civilisational seeding
        # results." and signed off "*Verified by CGO under Article 1127.*". This method reads no
        # performance data and no seeding results, and no CGO — human or automated — sees the file:
        # it writes a fixed template. Both lines are now honest about what the document is.
        content = f"""# v1.0 Roadmap – Global Launch & Civilisational Scaling
*Generated on: {datetime.utcnow().isoformat()}*

## Overview
Fixed template. NOT derived from v0.9 performance or civilisational seeding results — this
generator reads no performance data.

## 1. Global Scaling
- [ ] **Sovereign Mesh Launch:** Expand to 10,000+ nodes globally.
- [ ] **Institutional Partnerships:** Onboard 50+ global universities and centers of excellence.

## 2. Infrastructure Evolution
- [ ] **Hardware-level PQC:** Native TPM integration for all workstations.
- [ ] **Neural Mesh v3:** 0-latency distributed inference for ESE simulations.

## 3. Religion Domain Flagship v1.0
- [ ] **Real-time Global Competitions:** Monthly live global tournaments.
- [ ] **AR/VR Mosque Network:** Full immersive connectivity.

---
*Machine-generated draft — NOT reviewed or verified by the CGO. No constitutional review has run
on this document.*
"""
        with open(roadmap_path, "w") as f:
            f.write(content)
        return roadmap_path

    def _save_to_file(self, filename: str, data: Any):
        path = os.path.join(self.log_dir, filename)
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

autonomy_pipelines = AutonomyPipelines()
