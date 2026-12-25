"""IVVA, THE INDEPENDENT VERIFICATION, VALIDATION AND ASSURANCE AGENCY, RUNNING (G119a, P18.12 part 1).

The agency is the Living Organisation's arm's-length assurance body (the Owner's decision 6 of 24 Dec 2026): it reports
to the Owner and the Board, sponsored by the Director of Governance & Compliance; it FINDS, REGISTERS, HOLDS and
PREPARES; it never approves, releases, signs off, decides or closes anything; the AI CEO cannot instruct it.

  agency.py    the agency record (read from G107's one catalogue, never a second registry), its status, a person's
               start of a run, and the job refusal every IVVA job passes at its claim and before it runs
  checks.py    the registry of checks (each read-only; its seat, its evidence class)
  findings.py  a check's findings filed as follow-up rows (scripts/followups.py add, the one row writer) and QMS
               nonconformity records, each with its evidence class and the exact commit it measured
  requests.py  a verification request (ivva.request) and a sealed record taken back by its digest (ivva.ingest)

The job kinds ivva.check, ivva.request and ivva.ingest are registered on the ONE queue (agentic_core/organism/jobs.py)
under the Owner's switch auto_ivva, OFF. In this round every run is STARTED BY A PERSON (the Owner's POST
/api/v1/ivva/start): there is no schedule, no feeder and no trigger (G119b adds them behind the same switch).
"""
