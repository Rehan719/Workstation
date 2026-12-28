import functools
import inspect
import logging
import time
import uuid
from typing import Dict, Any, List, Optional

from agentic_core.vbs.dcms import DocumentControlManagementSystem


#  W1206 (FU-1846; P5.10 clause 1) - A STORE READ TOLERANTLY INTO AN OBJECT IS NEVER WRITTEN BACK FROM IT. _state is
#  filled by read_json_reported, which answers an unreadable store with its prefix or the defaults; writing that
#  back replaced the history it could not read (FU-395's class, through an attribute). While _store_unreadable is
#  set every write is refused and said.
WRITES_REFUSED_BASIS = (
    "nothing is written to the QMS store while it cannot be read whole: it keeps its bytes, and a gate run, defect, "
    "correction, re-verification or disposition recorded since is held in this process only and is lost when it "
    "ends. The store is read once, at first use, so the refusal lasts until the platform is restarted with the "
    "store repaired")


def _locked(write):
    """FU-3800 - a writer reads, changes and writes the QMS store under the lock an erasure of a person takes."""
    def held(self):
        from agentic_core.config import store_lock
        self._load_state()                              # it says where the store is now; WRITE reads it again under the lock
        return store_lock(self._at)

    @functools.wraps(write)
    def under(self, *a, **k):
        with held(self):
            return write(self, *a, **k)

    @functools.wraps(write)
    async def under_async(self, *a, **k):
        with held(self):
            return await write(self, *a, **k)
    return under_async if inspect.iscoroutinefunction(write) else under


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


#  W853 (FU-1038) - THE LABELS A LIVE SURFACE OPENS A DEFECT UNDER, as fixed at each call site: every
#  run_quality_gates / assure_delivery call (no label is "delivery"), the management-system generators' agents, and the
#  reported-nonconformance door. test_w853 reads every call site so this list cannot fall behind or keep a dead entry.
#  Labels composed at run time from a prefix (tool:<agent>) cannot be listed: whether their surface is live is not
#  readable from the label.
LIVE_GATE_LABELS = (
    "delivery", "cockpit-what-if", "reported-nonconformance", "experiment", "petri", "studio", "composition",
    "composition_run", "vsb_repo", "vsb_website", "vsb_webapp", "vsb_mobile", "board_pack", "delegate", "cascade",
    "genesis", "deliverable", "mgmt_qms", "mgmt_bms", "mgmt_dcs", "mgmt_audit", "mgmt_risk", "mgmt_ems", "mgmt_capa")
COMPOSED_LABEL_PREFIXES = ("tool:",)


def label_is_live(label: Any) -> Optional[bool]:
    """True: a live surface opens defects under this label. False: none does. None: the label is composed at run time,
    so the label alone cannot say."""
    s = str(label or "")
    if s in LIVE_GATE_LABELS:
        return True
    if any(s.startswith(p) for p in COMPOSED_LABEL_PREFIXES):
        return None
    return False


#  W853 (FU-1038) - the two ways out of the loop that are not a re-verification, and what each one is
DISPOSITIONS = {
    "closed_source_retired": (
        "closed because the surface that opened it has been retired, on the statement of the person recorded here. "
        "It was not re-verified: it is not a gate pass and moves no count in the non-conformance rate"),
    "not_reproducible": (
        "reported as not reproducible by the person recorded here, with what they tried. It was not re-verified: it "
        "is not a gate pass and moves no count in the non-conformance rate"),
    #  W1133m (FU-1038; OWNER RULING 2026-11-20) - THE THIRD WAY OUT. Read on the Owner's store, all nineteen open
    #  defects had been opened by development runs that wrote into it (a page sweep, a reproduction and its guard, a
    #  probe), and the door fifteen of them carry is live, so 'source retired' would have been false. A defect a
    #  development run opened is not a nonconformance of a delivery a person made; it leaves the loop saying so, with
    #  the evidence. Its gate failure was counted when it was recorded and stays counted: the rate is never recomputed.
    "development_run": (
        "closed because a development or test run opened it, not a delivery a person made, on the evidence given by the "
        "person recorded here. It was not re-verified: it is not a gate pass and moves no count in the non-conformance "
        "rate, and the gate failure that opened it stays counted there as it was recorded"),
}


class QualityManagementSystem:
    """
    VBS: QMS Gatekeeper.
    Enforces quality thresholds and OAM validation (W1757: nothing here is aligned to a standard).

    The QMS OWNS the Document Control Management System: control of documented information is a
    core *function of* the QMS here, not a sibling system. So the QMS
    holds the DCMS as its document-control subsystem and exposes `control_document(...)` to place any
    quality record / controlled document under versioned, SHA3-512-sealed control.

    §10 (W307) — genuinely stateful and honest:
    - defects PERSIST (atomic JSON store) and are TRACEABLE (unique id · label · metrics · timestamps);
    - the non-conformance rate is a REAL rate (gate failures / gates run), not a normalised constant;
    - the ISO 8.7/10.2 loop exists: a defect is corrected, then RE-VERIFIED by re-running the same
      gate on the corrected delivery's real metrics — it closes only on a genuine pass, and reopens
      when a correction does not hold.
    """
    def __init__(self, config_path: str):
        self.logger = logging.getLogger("QMS")
        self.min_coverage = 0.95
        # ── The QMS owns document control (ISO 9001 §7.5). One DCMS instance, owned here.
        self.dcms = DocumentControlManagementSystem(config_path)
        self.controlled_documents = 0
        self._store_name = f"qms_state_{config_path}.json"
        self._state: Optional[Dict[str, Any]] = None
        self._read_at: Optional[tuple] = None           # the file's size and time when _state was read or written
        # W534 (FU-298) — why the store could not be read WHOLE, or None. It travels onto defect_summary,
        # because a truncated store makes the non-conformance rate look BETTER: the defects that cannot be
        # read are exactly the ones missing from the numerator.
        self._store_unreadable: Optional[str] = None
        #  W1206 (FU-1846) - the last write refused because the store could not be read whole: reason, writer, when
        self.last_write_refused: Optional[Dict[str, Any]] = None

    # ── persistent state (lazy: data_path resolves the live DATA_DIR at first use) ──
    def _load_state(self) -> Dict[str, Any]:
        #  FU-3826 - an erasure takes a person's words out of this file, in this process or by a command in another one: a
        #  copy held in memory from before would write them back at the next defect, so a file that has changed is read again
        from agentic_core.config import data_path
        self._at = data_path(self._store_name)
        now = self._signature(self._at)
        if self._state is not None and self._read_at is not None and now != self._read_at:
            self._state = None
        if self._state is None:
            self._read_at = now
            # W534 (FU-298) — was load_json_tolerant, which returns a truncated store's recoverable prefix
            # and says NOTHING to the caller. read_json_reported keeps that tolerance (no listing becomes a
            # 500) and hands back WHY, so the figures built from it can disclose that they are partial.
            from agentic_core.config import read_json_reported, data_path
            self._state, self._store_unreadable = read_json_reported(
                data_path(self._store_name), {"gates_run": 0, "defects_total": 0, "defects": []})
        return self._state

    @staticmethod
    def _signature(path: Any) -> tuple:
        try:
            st = path.stat()
        except OSError:
            return (0, 0, 0)                            # no file is a state of its own
        return st.st_mtime_ns, st.st_size, st.st_ino

    def _save_state(self) -> None:
        """Write _state whole. W1206 (FU-1846): refused with StoreUnavailable while the store could not be read
        whole, because _state is then a prefix or the defaults, and the store keeps its bytes."""
        if self._state is not None:
            from agentic_core.config import StoreUnavailable, atomic_write_json, data_path
            if self._store_unreadable:
                raise StoreUnavailable(data_path(self._store_name), self._store_unreadable)
            atomic_write_json(data_path(self._store_name), self._state)
            self._read_at = self._signature(data_path(self._store_name))

    def _save_or_refuse(self, writer: str) -> Optional[str]:
        """W1206 (FU-1846) - save, or record why the save was refused and return it. A gate's verdict and a
        defect writer's answer are still returned (never break a delivery on a QMS hiccup), and nothing is
        written. The refusal is said on the summary (last_write_refused) and on each defect writer's answer
        (write_refused); a gate's verdict is a bool, so a refused gate write is said only on the summary and by
        the gate route that lifts it."""
        from agentic_core.config import StoreUnavailable
        try:
            self._save_state()
        except StoreUnavailable as e:
            self.last_write_refused = {"reason": str(e), "writer": writer, "at": _now()}
            self.logger.error("QMS: %s refused its write: %s", writer, e)
            return str(e)
        return None

    @property
    def defects(self) -> List[Dict[str, Any]]:
        return self._load_state()["defects"]

    @_locked
    async def run_quality_gates(self, metadata: Dict[str, Any], label: str = "delivery",
                                owner_id: str | None = None,
                                delivery_ref: Dict[str, Any] | None = None,
                                count_in_rate: bool = True) -> bool:
        """
        Enforces >95% test coverage and zero-stub policy. A failure opens a persistent,
        traceable defect (unique id, the label of the delivery surface, the real metrics,
        and — W320 — the owning tenant where the delivery carries one).
        """
        coverage = float(metadata.get("coverage", 0.0))
        stubs_found = bool(metadata.get("stubs_found", False))
        passed = (coverage >= self.min_coverage) and not stubs_found

        st = self._load_state()
        # W489 (sweep S9.4, C3) — A GATE RUN ON TYPED NUMBERS IS NOT A DELIVERY.
        # The cockpit's Gate button posts a coverage figure the USER TYPES (default 0.97, which passes)
        # and it counted into the same gates_run/gate_failures as every real delivery — on a single
        # platform-wide store shared by every entity and tenant. The chip then called the quotient
        # 'a real rate'. What-if runs are now counted separately and excluded from the rate, so the
        # rate stays what it claims to be: failures over gates run on actual deliveries.
        #   (refutation) The first cut of this RETURNED EARLY for a what-if, which silently stopped it
        # opening a defect at all — so a user who ran a failing gate got no traceable record, and the
        # §10 defect→correction→re-verify loop lost its only user-reachable entry point. Excluding a
        # run from the RATE and refusing to RECORD it are different things. A what-if now does
        # everything a delivery gate does except move the rate: the defect is opened, traceable and
        # correctable, and carries what_if so nothing downstream mistakes it for a delivery failure.
        if count_in_rate:
            st["gates_run"] = int(st.get("gates_run", 0)) + 1
        else:
            st["what_if_gates"] = int(st.get("what_if_gates", 0)) + 1
        if not passed:
            # read the prior count BEFORE defects_total moves: on a pre-W316 store the fallback IS
            # defects_total, so reading it after the increment would double-count this failure
            _prior_failures = self._gate_failures(st)
            st["defects_total"] = int(st.get("defects_total", 0)) + 1
            # §10 (W316) — gate FAILURES are counted separately from distinct defects: a failed
            # re-verification must also count as a failure (previously it inflated the
            # denominator only, so WORSE corrections produced a BETTER reported rate).
            if count_in_rate:
                st["gate_failures"] = _prior_failures + 1
            else:
                st["what_if_failures"] = int(st.get("what_if_failures", 0)) + 1
            st["defects"].append({
                "id": f"DEF-{uuid.uuid4().hex[:8]}",
                "label": label,
                "owner_id": owner_id,   # §14 (W320) — None = platform-level (admin-only under auth)
                "delivery_ref": delivery_ref,   # §10 (W316) — the REAL delivery this defect traces to
                "meta": {"coverage": coverage, "stubs_found": stubs_found},
                # W489 — a defect opened by a what-if is a real record of a real run, and is NOT a
                # delivery failure; it is excluded from the rate and says so on its own row.
                "what_if": not count_in_rate,
                "status": "open",
                "opened_at": _now(),
                "correction": None,
                "reverified": False,
            })
            st["defects"] = st["defects"][-500:]   # bounded list; defects_total keeps the true count
            self.logger.warning(f"QMS: Quality Gate FAILED ({label}). Coverage: {coverage}")
        self._save_or_refuse("run_quality_gates")      # W1206 - refused while unreadable; the verdict returns

        return passed

    def get_non_conformance_rate(self) -> float:
        """Gate FAILURES over gates run (0.0 with no history — never fabricated).

        W489: this is a PLATFORM-WIDE figure. One QMS singleton serves every entity and tenant, so the
        rate is over all deliveries on this installation, not one entity's record — `rate_basis` in
        defect_summary() says so, and the surfaces that render it say so too. What-if gates run on
        typed metrics are excluded from both terms.
        §10 (W316): failures include failed re-verifications; the historical fallback for stores
        written before gate_failures existed is defects_total (the best available true count)."""
        st = self._load_state()
        gates = int(st.get("gates_run", 0))
        #  W635 (FU-575) - with NO gate run there is no rate: None, not a 0.0 defect rate nobody measured
        return round(self._gate_failures(st) / gates, 4) if gates > 0 else None

    @staticmethod
    def _gate_failures(st: Dict[str, Any]) -> int:
        """Delivery-gate failures. W489 (refutation) — the historical fallback to `defects_total` (for
        stores written before gate_failures existed) was counting WHAT-IF failures as delivery ones:
        a what-if raises defects_total and never gate_failures, so on any store that has only ever
        seen what-ifs the fallback reported them as delivery failures — the exact confusion this round
        separated. The fallback now applies only to a store that predates BOTH keys."""
        if "gate_failures" in st:
            return int(st["gate_failures"])
        if "what_if_gates" in st or "what_if_failures" in st:
            return 0                      # a modern store that has recorded only what-ifs
        return int(st.get("defects_total", 0))      # genuinely pre-W316 store

    @_locked
    def open_reported_defect(self, description: str, severity: str, organisation: str = "",
                             vsb_id: str | None = None, owner_id: str | None = None) -> Dict[str, Any]:
        """W733 (FU-986) - a nonconformance a PERSON reports opens a defect here, in the same durable loop a
        failed gate opens one in, so it can be listed, corrected and re-verified. It is not a gate run: no
        gate counter moves and the non-conformance rate is unchanged. It is counted apart (`reported_total`)
        and marked `person_reported`, so nothing downstream mistakes it for a measured failure."""
        st = self._load_state()
        st["reported_total"] = int(st.get("reported_total", 0)) + 1
        d = {
            "id": f"DEF-{uuid.uuid4().hex[:8]}",
            "label": "reported-nonconformance",
            "owner_id": owner_id,
            "delivery_ref": {"vsb_id": vsb_id} if vsb_id else None,
            "meta": {"severity": severity, "organisation": str(organisation)[:200],
                     "description": str(description)[:2000]},
            "person_reported": True,
            "what_if": False,
            "status": "open",
            "opened_at": _now(),
            "correction": None,
            "reverified": False,
        }
        st["defects"].append(d)
        st["defects"] = st["defects"][-500:]
        _refused = self._save_or_refuse("open_reported_defect")
        return {**d, "write_refused": _refused} if _refused else d

    #  G119a (P18.12; FU-3201) - AN IVVA FINDING'S NONCONFORMITY RECORD, citing the follow-up row the one row writer
    #  filed for it (agentic_core/ivva/findings.py). Not a gate run: no gate counter moves and the non-conformance rate
    #  is unchanged; counted apart (ivva_total) and marked found_by IVVA, with its evidence class and the exact commit
    #  it measured. One open record per row: the same row found again cites the record it has.
    IVVA_LABEL = "ivva-finding"

    @_locked
    def open_ivva_finding(self, *, row: str, check: str, seat: str, commit: str, evidence_class: str, title: str,
                          run_id: str, verified: str, model: str = "") -> Dict[str, Any]:
        st = self._load_state()
        for d in st["defects"]:
            if (d.get("label") == self.IVVA_LABEL and (d.get("meta") or {}).get("row") == row
                    and d.get("status") in ("open", "corrected")):
                return d
        st["ivva_total"] = int(st.get("ivva_total", 0)) + 1
        d = {
            "id": f"DEF-{uuid.uuid4().hex[:8]}",
            "label": self.IVVA_LABEL,
            "owner_id": None,
            "delivery_ref": None,
            "meta": {"severity": "medium", "row": str(row)[:20], "check": str(check)[:60], "seat": str(seat)[:60],
                     "commit": str(commit)[:40], "evidence_class": str(evidence_class)[:2],
                     "verified": str(verified)[:40], "run": str(run_id)[:40], "description": str(title)[:600],
                     #  G136b (FU-3211) - which kind of model served the finding (none: fixed rules); never an id
                     "model": str(model)[:160]},
            "found_by": "IVVA",
            "person_reported": False,
            "what_if": False,
            "status": "open",
            "opened_at": _now(),
            "correction": None,
            "reverified": False,
        }
        st["defects"].append(d)
        st["defects"] = st["defects"][-500:]
        _refused = self._save_or_refuse("open_ivva_finding")
        return {**d, "write_refused": _refused} if _refused else d

    @staticmethod
    def _closer_refusal() -> None:
        """G119a (P18.12; reusing G111's refusal) - no defect is corrected, re-verified or disposed of while a job
        runs as a service identity (the ivva identity included): IVVA never closes its own finding or any record."""
        from agentic_core.auth import entity_service as _es119
        if _es119.refusal(None):
            raise PermissionError(_es119.DECIDE_REFUSAL + " IVVA never closes a finding; a person does, once IVVA's "
                                  "later run no longer finds it.")

    #  G145 (P18.4 clause 6) - THE ROLE THAT OWNS AN IVVA FINDING NEVER CLOSES IT: no act on its record is made in a
    #  role's name, and a re-verification waits for IVVA's own later run (agentic_core/org/ivva_findings.py)
    def _ivva_refusal(self, d: Dict[str, Any], by: Any, rerun: bool = False) -> None:
        if d.get("label") != self.IVVA_LABEL:
            return
        from agentic_core.org import ivva_findings as _if145
        m = d.get("meta") or {}
        why = _if145.closing_refusal(by, key=(_if145._key(str(m.get("check")), str(m.get("description"))) if rerun
                                              else None))
        if why:
            raise PermissionError(why)

    # ── §10 (W307) — the defect → correction → re-verify loop (ISO 9001 §8.7 / §10.2) ──
    @_locked
    def correct_defect(self, defect_id: str, correction: str, actor: str = "owner") -> Optional[Dict[str, Any]]:
        """Record the correction taken for an OPEN defect. The defect is not closed here —
        closure requires re-verification against real metrics."""
        self._closer_refusal()
        st = self._load_state()
        for d in st["defects"]:
            if d["id"] == defect_id and d["status"] == "open":
                self._ivva_refusal(d, actor)
                d["status"] = "corrected"
                d["correction"] = str(correction)[:2000]
                d["corrected_at"] = _now()
                d["corrected_by"] = actor
                _refused = self._save_or_refuse("correct_defect")
                return {**d, "write_refused": _refused} if _refused else d
        return None

    @_locked
    def reverify_defect(self, defect_id: str, metadata: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Re-run the SAME gate on the corrected delivery's REAL metrics. Closes only on a genuine
        pass; a failed re-verification REOPENS the defect (the correction did not hold)."""
        self._closer_refusal()
        st = self._load_state()
        for d in st["defects"]:
            if d["id"] == defect_id and d["status"] == "corrected":
                self._ivva_refusal(d, metadata.get("actor"), rerun=True)
                coverage = float(metadata.get("coverage", 0.0))
                stubs_found = bool(metadata.get("stubs_found", False))
                passed = (coverage >= self.min_coverage) and not stubs_found
                # W489 (refutation) — a re-verification is counted the way its DEFECT was. Re-verifying
                # a what-if defect used to move the delivery rate, which made the new rate_basis false
                # the moment a user corrected the defect their own typed gate had opened.
                _what_if = bool(d.get("what_if"))
                if _what_if:
                    st["what_if_gates"] = int(st.get("what_if_gates", 0)) + 1
                else:
                    st["gates_run"] = int(st.get("gates_run", 0)) + 1
                if not passed:
                    # §10 (W316) — a FAILED re-verification RAISES the non-conformance rate
                    # (previously it only inflated the denominator, rewarding bad corrections)
                    if _what_if:
                        st["what_if_failures"] = int(st.get("what_if_failures", 0)) + 1
                    else:
                        st["gate_failures"] = self._gate_failures(st) + 1
                d["reverified"] = passed
                d["reverify_meta"] = {"coverage": coverage, "stubs_found": stubs_found}
                d["reverify_basis"] = str(metadata.get("basis", "caller_attested"))
                #  P3.30 (ledger v16 R1.12; OWNER RULING 2026-10-11) - A RE-VERIFICATION RUN ON FIGURES ITS
                #  CALLER TYPED STAYS IN THE RATE, AND IS COUNTED. The gate above has already been counted
                #  into gates_run (and gate_failures when it failed) exactly as before: nothing here moves
                #  either. This counts how many of those gates were attested rather than measured, from the
                #  first one after the counter exists, and records when counting began.
                if d["reverify_basis"] == "caller_attested" and not _what_if:
                    if "attested_reverifications" not in st:
                        st["attested_counted_since"] = _now()
                    st["attested_reverifications"] = int(st.get("attested_reverifications", 0)) + 1
                d["reverified_at"] = _now()
                d["status"] = "closed" if passed else "open"
                _refused = self._save_or_refuse("reverify_defect")
                return {"defect": d, "passed": passed, **({"write_refused": _refused} if _refused else {})}
        return None

    #  W853 (FU-1038; OWNER RULING 2026-10-12) - a defect leaves the loop without a re-verification only as one of
    #  DISPOSITIONS: its own status (so `closed` still means re-verified and passed), `reverified` left false, no gate
    #  counter moved, and the person's reason, name and time kept on the row. Only an open or corrected defect.
    @_locked
    def dispose_defect(self, defect_id: str, how: str, reason: str, by: str, by_verified: bool,
                       source_check: Optional[str] = None,
                       retired_route: Optional[str] = None) -> Optional[Dict[str, Any]]:
        self._closer_refusal()
        if how not in DISPOSITIONS:
            raise ValueError(f"not a disposition: {how!r}")
        st = self._load_state()
        for d in st["defects"]:
            if d["id"] == defect_id and d.get("status") in ("open", "corrected"):
                self._ivva_refusal(d, by)
                _before = d.get("status")
                d["status"] = how
                d["closure"] = {"how": how, "reason": str(reason)[:2000], "by": str(by)[:120],
                                "by_verified": bool(by_verified), "at": _now(), "status_before": _before,
                                **({"retired_route": retired_route} if retired_route else {}),
                                **({"source_check": source_check} if source_check else {}),
                                "basis": DISPOSITIONS[how]}
                _refused = self._save_or_refuse("dispose_defect")
                return {**d, "write_refused": _refused} if _refused else d
        return None

    def defect_summary(self) -> Dict[str, Any]:
        st = self._load_state()
        by = {"open": 0, "corrected": 0, "closed": 0, "closed_source_retired": 0, "not_reproducible": 0,
              "development_run": 0}
        for d in st["defects"]:
            by[d.get("status", "open")] = by.get(d.get("status", "open"), 0) + 1
        #  P3.30 (R1.12; OWNER RULING 2026-10-11) - how much of the rate rests on typed figures. Two counts
        #  with two sources: the counter of attested re-verification GATES (from when it began), and the
        #  defects that are closed NOW and were last re-verified that way, read from the defect rows
        #  themselves (so it covers the history the counter does not). The rate is not recomputed from either.
        _att = int(st.get("attested_reverifications", 0))
        _att_since = st.get("attested_counted_since")
        _closed_att = sum(1 for d in st["defects"]
                          if d.get("status") == "closed" and not d.get("what_if")
                          and d.get("reverify_basis") == "caller_attested")
        return {"gates_run": int(st.get("gates_run", 0)),
                "defects_total": int(st.get("defects_total", 0)),
                "gate_failures": self._gate_failures(st), **by,
                "non_conformance_rate": self.get_non_conformance_rate(),
                # W534 (FU-298) — present only when the store could NOT be read whole, which is the
                # convention the four converted readers set: absent means read whole.
                **({"store_incomplete": self._store_unreadable,
                    "counts_are_incomplete": True,
                    #  W1206 (FU-1846) - and nothing is written to it
                    "writes_refused": True, "writes_refused_basis": WRITES_REFUSED_BASIS,
                    "last_write_refused": self.last_write_refused} if self._store_unreadable else {}),
                # W489 — what the rate is OVER, and what it deliberately leaves out
                "what_if_gates": int(st.get("what_if_gates", 0)),
                #  W733 (FU-986) - defects a person reported: counted apart, never in the rate
                "reported_total": int(st.get("reported_total", 0)),
                "person_reported_open": sum(1 for d in st["defects"]
                                            if d.get("person_reported") and d.get("status") == "open"),
                "what_if_failures": int(st.get("what_if_failures", 0)),
                #  W853 (FU-1038) - the open defects whose label no live surface uses: the first ones read when the
                #  loop is turned, the candidates to close because their source was retired
                "open_from_retired_labels": sum(1 for d in st["defects"]
                                                if d.get("status") in ("open", "corrected")
                                                and label_is_live(d.get("label")) is False),
                "closed_basis": ("'closed' counts defects re-verified and passed. A defect closed because its source "
                                 "was retired or because a development run opened it, or reported not reproducible, was "
                                 "not re-verified: each is counted apart and moves nothing in the rate"),
                "dispositions_basis": (
                    f"{by['closed_source_retired']} defect(s) closed because the surface that opened them was "
                    f"retired and {by['not_reproducible']} reported not reproducible, each with the reason, name "
                    f"and time its person gave; neither is a re-verification, so neither is counted as closed above, "
                    f"as a gate pass or in the rate. {by['development_run']} defect(s) closed because a development "
                    f"run opened them, not a delivery, with the evidence its person gave: not a re-verification "
                    f"either, and the gate failures that opened them stay counted in the rate as they were recorded, "
                    f"because the rate is never recomputed. Open now under a label no live surface opens a defect under: "
                    f"{sum(1 for d in st['defects'] if d.get('status') in ('open', 'corrected') and label_is_live(d.get('label')) is False)}"),
                "attested_reverifications": _att,
                "attested_counted_since": _att_since,
                "defects_closed_on_attestation": _closed_att,
                "attested_basis": (
                    (f"{_att} of the {int(st.get('gates_run', 0))} gate(s) in this rate are re-verifications of "
                     f"a delivery defect run on coverage figures their caller TYPED (caller_attested), "
                     f"counted since {_att_since}; earlier ones are in the rate and not in this count. "
                     if _att_since else
                     "No caller-attested re-verification has been counted: the counter starts at the first "
                     "one after it was added, and any run before that is in the rate and not in this count. ")
                    + f"{_closed_att} defect(s) closed now were last re-verified on typed figures. By ruling "
                      f"(OWNER 2026-10-11) attested re-verifications STAY in the rate: these counts stand "
                      f"beside it and change it by nothing."),
                "rate_basis": ("gate failures / gates run across ALL deliveries on this platform (every "
                               "entity and tenant share one QMS store) — not one entity's record. "
                               "What-if gates run on typed metrics, and re-verifications of the defects "
                               "they open, are counted separately and excluded. A re-verification of a "
                               "DELIVERY defect does count, including one attested by its caller "
                               "(W316: a correction that does not hold must raise the rate)."
                               + (" THIS RATE IS INCOMPLETE: the store could not be read whole, and an "
                                  "unreadable store removes defects from the numerator, so the rate shown "
                                  "is no worse than the truth and may be better."
                                  if self._store_unreadable else ""))}

    async def control_document(self, doc_id: str, content: Dict[str, Any], actor: str) -> str:
        """Place a document under QMS document control — versioned + SHA3-512 sealed via the OWNED DCMS.
        Returns the controlled-document hash (the proof the record is under quality document control)."""
        h = await self.dcms.commit_artifact(doc_id, content, actor)
        self.controlled_documents += 1
        return h

    def document_control_status(self) -> Dict[str, Any]:
        """The QMS's document-control posture — proves the DCMS is owned and operating under the QMS.

        W1205 (FU-1845) - when the DCMS ledger could not be read whole, store_incomplete says why (and how the Owner
        repairs it) and writes_refused says no version is appended until it reads whole; registered_artifacts is
        then what was read before the problem. Both are absent when the ledger was read whole."""
        _why = getattr(self.dcms, "refusal", None)
        return {
            "owned_subsystem": "DCMS (Document Control Management System)",
            "controlled_documents": self.controlled_documents,
            "registered_artifacts": len(self.dcms.registry),
            "audit_integrity": self.dcms.get_audit_integrity(),
            **({"store_incomplete": _why, "writes_refused": True} if _why else {}),
        }
