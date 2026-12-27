"""Erase one made-up person from every store the retention register names (W1717, FU-1863, P4.2).

An administrator's command, run over SSH on the machine, inside the platform's container:

    sudo docker exec -it workstation python -m agentic_core.auth.erase_person NAME

NEVER ON A REAL PERSON YET: the Owner's ruling of 2026-11-22 builds this as a drill on made-up accounts, a pre-flight
of the invited stage; erasing a real person waits for the Owner's instruction, after the solicitor's engagement
(FU-1817) answers. It takes one name, shows the account's role and when it was made, and asks for the name again; a
mismatch is refused, and so are no name, more than one, and a name starting with '-' or blank (unless it comes after
--), before anything is read. It refuses an administrator's account, a name no account holds that the names' history
does not hold as removed (a name removed by remove_account can be erased: its records stayed under it), a users store
that is not there, cannot be read whole, holds no admin account or belongs to another user: the store is read strictly
BEFORE agentic_core.auth.core is imported, as remove_account does.

Then agentic_core.retention.erase ends the account's access first (M12 review 2: every sign-in and key, so no live
session writes the person's records back meanwhile), runs each store's method from the register, by its exact key,
each store read whole first (one that cannot be read stops the erasure there, and the report says which stores were
done), and keeps what
the rules keep, each with its reason: no entity record is touched (decision 19 of 2026-11-27), no ledger posting and no
UEG entry. The account goes last, through remove_account, so the name is refused to anyone else (W1711). The report
gives counts and reasons and no part of the person's name or texts, and says that a prompt sent to an external
provider is beyond the platform's reach.
"""
from __future__ import annotations

import sys

from agentic_core.auth import remove_account as _ra


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    after_dashes = args[:1] == ["--"]
    named = args[1:] if after_dashes else args
    if len(named) != 1 or (not after_dashes and (not named[0].strip() or named[0].startswith("-"))):
        print("usage: python -m agentic_core.auth.erase_person [--] USERNAME (one made-up account, never an "
              "administrator's; never a real person before the Owner's instruction, after the solicitor answers; its "
              "name is asked for again before anything is erased)", file=sys.stderr)
        return 2
    username = named[0]
    from agentic_core.config import data_path
    store = data_path("users.json")
    _users, acct, why = _ra._removable(store, username)       # the store read strictly, before core is imported
    removed_before = False
    if why and _users is None and "holds no account named" in str(why):
        from agentic_core.auth import names
        try:
            held = names.removed_record(username)
        except Exception:                                      # the history could not be read whole
            return _ra._refuse("the names' history beside the users store could not be read whole")
        if not isinstance(held, dict):
            return _ra._refuse("no account holds that name, and the names' history does not hold it as removed")
        acct, removed_before, why = {"role": "-", "created_at": "-", "user_id": held.get("user_id")}, True, None
    if why:                                                    # the refusal names no one: "that name"
        return _ra._refuse(why if isinstance(why, _ra._Said) else str(why).replace(repr(username), "that name"))
    if acct.get("role") == "admin":
        return _ra._refuse("an administrator's account is never erased")
    from agentic_core.auth import entity_service as _es111
    if _es111.looks_like(acct):                                # G111 - not a person: revoked and kept, never erased
        return _ra._refuse(_es111.NOT_ERASED)
    from agentic_core import retention
    print(retention.before_said(acct))                         # FU-9906 review 2: what goes, before the act
    try:
        typed = input(f"{username}: role {acct.get('role', '-')}, made {acct.get('created_at', '-')}"
                      f"{' (removed before; its records stayed under the name)' if removed_before else ''}. Its "
                      "access ends first; then every store the retention register gives an erasure is erased of "
                      "this person, what the rules keep is listed, and so are the stores the register names that "
                      "this erasure does not reach (M12 review 2): older prompt rows with nobody's name, or under "
                      "another person's, may hold this person's words and are not erased (G186). Type its name again to erase it: ")
    except (EOFError, KeyboardInterrupt):
        return _ra._refuse("the name was not typed again")
    if typed != username:
        return _ra._refuse("the name typed again is not the account's")
    report = retention.erase(username)
    print(retention.report_text(report))
    return 1 if report.get("stopped") else 0


# ── W2114 (P8.13 clause 3; merged round G06, absorbing A08) - THE ONE ERASURE JOURNAL AND ITS HOOK TABLE ──────────────
#
#  Integration I7 of rounds v2: the later rounds' erase steps (BM-17's imported records, R08's knowledge, MCP-A03's
#  grants, AP-14's run log, V07's entity evidence) are ROWS OF HOOKS below, run by agentic_core/retention.erase after
#  its own erasers, never erasers of their own beside it; and every completed erasure is one line of the JOURNAL.
#
#  THE JOURNAL (data_path(JOURNAL_NAME), JSON lines, appended and fsynced; contracts.ErasureJournalEntry) keeps the
#  erased account's key (its name and its account id) and the counts, never its records: it is what a restore replays.
#  A store restored from a snapshot taken before the erasure (agentic_core/ops/snapshots.py), or the Owner's restore of
#  the whole disk, brings the person's records back; replay() runs before anything is served (the restore action calls
#  it, and so does the server's start), finds each journalled account the users store holds again (by name AND account
#  id) and erases it again, recording a "replayed" line. A disk restore brings back an OLDER journal too, so the
#  journal is also appended to ERASURE_JOURNAL_MIRROR when the Owner's server setting names a path off the data disk
#  (none in the tree: an Owner's act at the deploy sitting, FU-2541); replay reads both, by id.
JOURNAL_NAME = "erasure_journal.jsonl"
MIRROR_SETTING = "ERASURE_JOURNAL_MIRROR"
#  the hook table: key (the store or the round) -> (what it erases, by what key, "module:function" taking (name, acct))
HOOKS = {
    "ops_incidents.json": ("ATS's incidents and problems: the account id of a person who moved one taken out (\"an "
                           "erased account\"; W2106)", "the account's id", "agentic_core.ops.incidents:erase_hook"),
    "ops_diagnoses.json": ("ATS's diagnoses: the account id of a person who asked for one taken out (W2108)",
                           "the account's id", "agentic_core.ops.diagnosis:erase_hook"),
    #  V07 (W2815) and MCP-A03 (W2903), merged round G03 (its notes, item 27): rows of this table, not erasers beside it
    "vsb_assurance": ("an entity's assurance files: the account id on each evidence entry the person made becomes \"an "
                      "erased account\"; every profile and entry is kept with the entity (W2815)",
                      "the account's id (by_account)", "agentic_core.retention:_erase_vsb_assurance"),
    "mcp": ("the one grant ledger (mcp/grants.json): each grant of the person's account revoked and its account id "
            "replaced by \"an erased account\"; no grant is removed (W2903)", "the account's id (account_id)",
            "agentic_core.retention:_erase_mcp_grants"),
    #  W2013 (P7.14; merged round G07): an entity's commissions keep its founder's words; erased with them, never deleted
    "commissions.json": ("an entity's commissions: the words its founder wrote (the need's what and evidence) become "
                         "\"[erased]\" and their account id \"an erased account\", on the record and each move they "
                         "made; no commission and no entity is deleted (W2013)", "the account's id (opened_by)",
                         "agentic_core.api.commissions:erase_hook"),
    #  G17 (W2206, W2208, W2209, W2213, W2214; merged round absorbing R05, R08 and R09): ONE row for the organisation's
    #  records the round adds, never erasers of their own beside the table
    "org_g17": ("an entity's AI roles and drafts, assignments, knowledge records and answers, and a meeting's recordings, "
                "transcripts and summaries: the person's account id taken out, the words they wrote and their tracks "
                "and turns blanked with every item derived from them, their display label in adopted minutes made \"a "
                "participant\" (MQ21), and the live rooms of the process left; nothing is deleted (G17)",
                "the account's id", "agentic_core.org:erase_hook"),
    #  G28 (W2210; merged round absorbing R06, R07 and R10): ONE row for the organisation's records the round adds
    "org_g28": ("an entity's mentoring offers and pairs, challenges and pathways: the person's account id taken out, "
                "the words they wrote (expertise, a mentee's plan and notes, a mentor's feedback, a judge's words) "
                "blanked, a pairing they were in ended, and their own pathway progress taken out whole; a community's "
                "members are a channel's, taken out by the channels' own erasure; nothing else is deleted (G28)",
                "the account's id", "agentic_core.org:erase_hook_g28"),
    #  G18 (W2112, W2113, W2116, W2117; merged round G18): ATS's verifications, knowledge, entity consents and actions
    "ops_verifications.json": ("ATS's verifications: the verifier's account id taken out (\"an erased account\"); every "
                               "result is kept (W2112)", "the account's id", "agentic_core.ops.verify:erase_hook"),
    "ops_knowledge.json": ("ATS's known errors: the account id of who proposed, accepted, re-confirmed or deprecated one "
                           "taken out (W2113)", "the account's id", "agentic_core.ops.knowledge:erase_hook"),
    "ops_support_consents.json": ("an entity owner's consents and the reads logged under them: the account id taken out "
                                  "(W2117); no consent is removed", "the account's id",
                                  "agentic_core.ops.federation:erase_hook"),
    "ops_action_runs.json": ("the typed recovery actions' runs: the executor's account name or id taken out (\"an "
                             "erased account\"); every run and its rollback kept (W2110, G59)", "the account's name or id",
                             "agentic_core.ops.run:erase_hook"),
    "ops_entity_actions.json": ("an entity's standing approvals, runs and fix offers: the account id taken out (W2116); "
                                "nothing is removed and no entity is touched", "the account's id",
                                "agentic_core.ops.actions:erase_hook"),
    #  G15 (W2312, W2319; merged round G15): a screener's account id on another person's review run (the person's own
    #  enquiries, reviews and computations go with their evidence file, erased whole before the hooks)
    "science_reviews": ("a review run another person owns: the screener's account id taken out of each decision, "
                        "resolution, value, appraisal and GRADE row they entered (\"an erased account\"); every record "
                        "is kept with its owner (G15)", "the account's id", "agentic_core.science.review:erase_hook"),
    #  G25 (W3015; P15.17): who promoted a document-ingestion adapter (the person's library, dossiers and notes go with
    #  their evidence file, erased whole before the hooks)
    "ingestion_adapter": ("the record of the ingestion adapter in use (ingestion/adapter.json): the account id of the "
                          "person who promoted an adapter taken out (\"an erased account\"); the promotion is kept "
                          "(G25)", "the account's id", "agentic_core.ingestion.api:erase_hook"),
    #  G37 (W3119, BM-18; P16.21): a bundle held on the server until it is fetched (an entity's or a person's) may hold
    #  the person's records, so every one held is removed; the person who asked for one makes it again
    "migration_bundles": ("the bundles held on the server until fetched (data/migration_bundles/, made or part made): "
                          "every one removed, so no bundle outlives an erasure; never an entity (G37)",
                          "every bundle held (none is kept past an erasure)",
                          "agentic_core.migration.bundle:erase_account_hook"),
    #  merged round G30 (M42: W1805; P5.9 clauses 4 and 5): an entity's calendar of what is owed and its funding records
    "economy_obligations": ("an entity's calendar of what is owed: the account id of who entered or withdrew an entry "
                            "taken out (\"an erased account\"); every entry is kept with its entity, and no entity is "
                            "touched (W1805, merged round G30)", "the account's id",
                            "agentic_core.economy.obligations:erase_hook"),
    "economy_funding": ("an entity's funding records: the account id of who recorded a state or a certificate taken out "
                        "(\"an erased account\"); every record is kept with its entity (W1805, merged round G30)",
                        "the account's id", "agentic_core.economy.funding:erase_hook"),
    #  merged round G50 (W1912, W1913; P6.6 clauses 3-5; FU-1935): an adult's private reflection and worship records
    "reflection_private": ("an adult's private writing, their words on the Fitrah aid and their deeds log "
                           "(data/reflection_private/, one file per account): the file removed whole, being theirs "
                           "alone; no entity is touched (G50)", "the account's id",
                           "agentic_core.religious_domain.reflection.writing:erase_hook"),
    #  merged round G46 (W1901, P6.1 clauses 2-4): a teacher's onboarding record, institutions' members and
    #  administrators, and a person's links to an outside sign-in (held: H28, H55, H10); nothing is deleted but the
    #  person's own records, and no institution
    "qep_teachers.json": ("a teacher's onboarding record: who named them and on what basis, in the Owner's words, taken "
                          "out (G46, W1901)", "the account's name", "agentic_core.religious_domain.teachers:erase_hook"),
    "qep_institutions.json": ("the person taken out of every institution's members; an institution they administer is "
                              "kept (never deleted), its administrator shown as \"an erased account\" (G46, W1901)",
                              "the account's name (members; administrator)",
                              "agentic_core.religious_domain.institutions:erase_hook"),
    #  merged round G56 (W1921, P6.11; W1926, P6.15): QEP's own ledger (a giver's account id, and who proposed or decided a
    #  spend; the money stays in QEP's books) and an entity's customers (who recorded a record, a move or a rating; the
    #  records are the entity's, kept with it, decision 19)
    "qep_trust": ("a giver's account id taken out of each gift to QEP's trust, kept under one fresh erased key so a closed "
                  "month's published figures do not change; who proposed or decided a spend shown as \"an erased "
                  "account\"; the gifts stay in QEP's books (G56, W1921)", "the account's id",
                  "agentic_core.economy.qep_trust:erase_hook"),
    #  G70 (FU-2919): an invited adult's invitations and their own words, taken out whole
    "qep_trust/interest.json": ("an invited adult's invitations to express interest in QEP and their own words, taken out "
                           "whole (G70, FU-2919)", "the account's id",
                           "agentic_core.economy.qep_trust:erase_interest_hook"),
    "customers": ("who recorded an entity's customer record, a request's move or a customer's rating, shown as \"an erased "
                  "account\"; the records are the entity's, kept with it (decision 19; G56, W1926)",
                  "the account's id and name", "agentic_core.customers.records:erase_hook"),
    "outside_signin.json": ("the person's links to an outside sign-in (the provider's issuer and a hash of its "
                            "subject) and any link they started, taken out (G46, P6.1 clause 2)", "the account's name",
                            "agentic_core.auth.outside_signin:erase_hook"),
    #  merged round G47 (W1920, FU-2838; held: H17, H24): a made-up child's facts (sittings, portions its guardian
    #  noted, limits, theme) and every one-time code issued for the child or by the guardian
    "child_facts.json": ("a child's facts, limits and theme (child_facts.json) taken out whole, the child's kept "
                         "recordings (child_recordings/, the folder whole; G77, FU-2937), and every one-time code "
                         "issued for the child or by the guardian (child_codes.json) with the guardian's count of "
                         "codes issued (G47)", "the account's id", "agentic_core.auth.child_accounts:erase_hook"),
    #  merged round G21 (W3313, AP-14; P17.14; S-13 of the design's critique): the AG-UI run logs hold streamed text,
    #  a care or a children's page's answer included, so they join the walk as a row of this table
    "agui_runs": ("the person's AG-UI run logs (data/agui/<their folder>/, a digest of their account id names it): the "
                  "folder removed whole, its runs being theirs alone; no entity is touched (W3313, G21)",
                  "the account's id", "agentic_core.interop.agui.log:erase_hook"),
    #  merged round G48 (W1902, W1904, W1910; P6.2 clauses 2 and 5, P6.5 clauses 4-5): moderation, the translator
    #  workflow and the permission to be counted (held: H58, H60, H28); every decision and takedown is kept as the act
    "qep_moderation.json": ("the person's name replaced by \"an erased account\" wherever they reported, were reported, "
                            "moderated or appealed, and their own words taken out; every decision and takedown kept "
                            "(G48, W1902)", "the account's name",
                            "agentic_core.religious_domain.moderation:erase_hook"),
    "qep_translations.json": ("the person taken off the translators' and reviewers' roster; a proposal or review they "
                              "made kept under \"an erased account\" (G48, W1904)", "the account's name",
                              "agentic_core.religious_domain.translations:erase_hook"),
    "qep_count_permissions.json": ("the person's permission to be counted, and a teacher's consent to their "
                                   "circle in an institution's counts, taken out: in no count from then (G48, W1910)",
                                   "the account's name", "agentic_core.religious_domain.counts:erase_hook"),
    #  G176 (FU-3489): complaints about how a person's data is used, made by anyone
    "data_complaints.json": ("each data complaint whose way to reach the person is this account's name or holds its email "
                             "address: its words, that contact, the notes and the answers taken out; an administrator's "
                             "name and id taken off the steps they recorded; its reference and "
                             "dated steps kept; one that gave no contact names no account and is found only by its "
                             "reference (G176, FU-3489)", "the account's name or email address, as the contact typed; its id, on a step",
                             "agentic_core.support.data_complaints:erase_hook"),
    #  merged round G51 (W1914, W1915; P6.7): boards, events and Ask a Scholar by people (held: H64, H65, H14)
    "qep_community.json": ("the person's name replaced by \"an erased account\" on their posts, replies, reactions, "
                           "shares, RSVPs, the events they organised and their questions and answers, and their own "
                           "words taken out (an event's address with them, a scholar's answer's text in the scholar "
                           "review too); nothing deleted (G51, W1914, W1915)", "the account's name",
                           "agentic_core.religious_domain.community:erase_hook"),
    #  merged round G54 (W1955; P6.17): AI Ask-a-Scholar's answers kept for their asker and a scholar's later review
    "ask_scholar_ai_answers.json": ("the asker's name replaced by \"an erased account\" on every answer they asked and "
                                    "their question taken out; the answer's versions and any scholar's review kept; "
                                    "nothing deleted (G54, W1955)", "the account's name and id",
                                    "agentic_core.religious_domain.ask_scholar.answers:erase_hook"),
    #  merged round G52 (W1916, W1917; P6.8): live teaching sessions and their MADE-UP records (held: H15, H28); a
    #  session the person taught is kept (cancelled, "an erased account"), never deleted
    "qep_teaching_sessions.json": ("the person taken out of every teaching session's learners; a session they taught "
                                   "kept, cancelled if scheduled, its teacher shown as \"an erased account\"; and the "
                                   "person taken out of every open live room of this process with their own typed "
                                   "lines and drawings (G52, W1916)", "the account's name and id",
                                   "agentic_core.religious_domain.teaching_sessions:erase_hook"),
    "qep_teaching_records.json": ("every made-up recording and transcript item of the person taken out (G52, W1916; "
                                  "the store holds made-up items only: capture is held)", "the account's id",
                                  "agentic_core.religious_domain.teaching_sessions:erase_records_hook"),
    #  merged round G49 (FU-2075, P6.19 clause 5): a teacher's vetting records, as the Owner entered them, and every
    #  teacher-to-child link naming the person (held)
    "teacher_vetting.json": ("a teacher's vetting records (type, date and reference as the Owner entered them) and "
                             "every link naming the person as teacher or child, taken out (G49, FU-2075)",
                             "the account's name", "agentic_core.auth.teacher_vetting:erase_hook"),
    #  merged round G58 (FU-2315): the agent registry, whose deregister retires a record in place (W3101)
    "agent_registry": ("the agent registry (agent_registry/): every registration of the person's, live or retired, "
                       "de-named (registered_by \"an erased account\", its account binding taken out, a live one "
                       "retired) and their name as a retirer of another's taken out; no file is deleted (G58)",
                       "the account's id (the binding, or the migration's rule over registered_by and its time)",
                       "agentic_core.api.agent_hub:erase_hook"),
    #  merged round G36 (W3330, FU-2887; P17.30): the Agentic Commerce facade's records (checkout sessions, orders,
    #  disputes, AP2 charges) name a buyer by an account id label and keep a dispute's words
    "interop_commerce": ("the Agentic Commerce records (interop/commerce/records.json): the person's account id label "
                         "as a buyer, a preparer or an AP2 charge's person becomes \"an erased account\", the words of "
                         "their disputes (reason and notes) \"[erased]\", and their synthetic fixture balance their signed "
                         "mandates kept for a flow (G44a), and their AP2 signing key are taken out; amounts, modes and states are kept for the books and no record is removed (G36)",
                         "the account's id (the label account:<id>)",
                         "agentic_core.interop.commerce.checkout:erase_hook"),
    #  merged round G58 (FU-2424): an administrator's offers of a record that is no one's
    "record_returns.json": ("the offers of a record that is no one's: the person's account id, as the account offered "
                            "to or the administrator who offered, becomes \"an erased account\", and an offer to them "
                            "keeps none of the administrator's typed reason, here or in the admin actions history's "
                            "line of it (G58 review 1); every offer is kept (G58)", "the account's id",
                            "agentic_core.auth.record_returns:erase_hook"),
    #  G119a (P18.12): IVVA's runs keep the account id of the person (the Owner) who started each
    "ivva/runs.json": ("IVVA's runs: the account id of the person who started one becomes \"an erased account\"; every "
                       "run is kept (G119a)", "the account's id", "agentic_core.ivva.agency:erase_hook"),
    #  G111 review 1: a service identity is never erased, but the account id of the owner who made or revoked it is
    "g111_service_identities": ("each entity's service identity and ivva identity in the users store: the account id "
                                "of the owner who made or revoked it becomes \"an erased account\"; the identity is "
                                "kept, never erased (G111)", "the account's id",
                                "agentic_core.auth.entity_service:erase_hook"),
    #  G44a (FU-2815; P16.23): the members a person named to read an established business's imported records
    "migrations/readers": ("the acts naming who reads a mandate's imported records (assimilated.json readers): the "
                           "person's account id, as the member named or the representative who acted, given the erased "
                           "marker, and taken out of every imported knowledge item's readers; every act and record "
                           "is kept (G44a)", "the account's id",
                           "agentic_core.migration.readers:erase_account_hook"),
}
#  merged round G16 (FU-2712, G16's own; P16.32) - A DATA SUBJECT'S ROWS of the one table. A customer's data subject in
#  a migration mandate is no account: its row is keyed by the mandate's id and the subject's source references (ids
#  the platform made, never a value of the subject's), "module:function" taking (mandate_id, source_refs, who, reason),
#  source_refs None for the whole mandate's zones. staging.erase_subject and staging.erase_mandate run them through
#  erase_subject() below, which journals the erasure as one "subject_erased" line; the replay runs every such line
#  again (always, not only in full: a disk restore brings the zones back with no account to be found by), so a
#  restore never serves a subject's records again. Each row counts only what it erased this time.
SUBJECT_HOOKS = {
    "migrations/staging": ("a mandate's staging zones (quarantine, raw, normalised, validated, imported) and its "
                           "staging index: the subject's records a tombstone in every zone, every upload that held one "
                           "erased whole, the names as stated and the object names replaced (W3106, merged round G16); "
                           "and what a step of the mandate's plan was given of theirs, or said of it (G159)",
                           "the mandate's id and the subject's source references",
                           "agentic_core.migration.staging:erase_hook"),
    "migrations/crosswalk": ("a mandate's identity crosswalk: each current entry of the subject's source ids superseded "
                             "by an appended, chained erasure entry, and each exception naming one given the erased "
                             "marker; the crosswalk stays with a whole mandate's erasure (W3107, merged round G16)",
                             "the mandate's id and the subject's source ids",
                             "agentic_core.migration.crosswalk:erase_hook"),
    #  merged round G24 (BM-08 W3109, BM-09 W3110, BM-14 W3115 in part) - the round's new stores, rows of the one table
    "migrations/fidelity": ("a mandate's secret key for keyed digests (data/migrations/keys/<mandate_id>.key): removed "
                            "with the whole mandate's erasure, so no digest of the fidelity ledger or the crosswalk "
                            "can be recomputed; the ledgers' counts and digests stay, unlinkable, and the entity is "
                            "kept; one subject's erasure never touches the key: the subject's member digests join the "
                            "mandate's erased set (BM-17, merged round G37) (W3109, merged round G24)",
                            "the mandate's id (and one subject's source references)",
                            "agentic_core.migration.fidelity:erase_hook"),
    "migrations/equivalence": ("a mandate's capability equivalence matrix: each note (a person's own words) given the "
                               "erased marker with the whole mandate's erasure; it names no data subject (W3110, "
                               "merged round G24)", "the mandate's id",
                               "agentic_core.migration.equivalence:erase_hook"),
    "migrations/sql_cursors": ("a mandate's SQLite cursors: each checkpoint (a value of the customer's records) given "
                               "the erased marker with the whole mandate's erasure (W3115 in part, merged round G24)",
                               "the mandate's id", "agentic_core.migration.sources.sql:erase_hook"),
    #  merged round G37 (BM-17 W3118, BM-18 W3119; P16.32, P16.21) - the fidelity row above now also adds one subject's
    #  member digests to the mandate's erased set (the key kept); the bundles held on the server are this row
    "migrations/bundles": ("the bundles held on the server until fetched (data/migration_bundles/): every one removed "
                           "with any data subject's or mandate's erasure, so none outlives it; the person who asked "
                           "makes it again (W3119, merged round G37)", "every bundle held",
                           "agentic_core.migration.bundle:erase_hook"),
    #  merged round G30 (BM-12 W3113, BM-13 W3114) - the finance records, a row of the one table
    "migrations/finance": ("a mandate's finance records (finance/finance.json and finance/reconcile.json): removed whole "
                           "with the mandate's erasure; for one subject, each journal line's memo, kept statement "
                           "line's description and match proposal's reference of theirs given the erased marker, and "
                           "their party name in every kept ageing run given it with a tombstone, the amounts kept so "
                           "the books still balance (W3113, W3114, merged round G30)",
                           "the mandate's id and the subject's source references",
                           "agentic_core.migration.finance:erase_hook"),
    #  merged round G38 (BM-11 W3112; P16.14) - the records assimilated into a customer business's organisation stores
    "migrations/assimilated": ("the records a mandate assimilated into its customer business (imported people, "
                               "channels, messages, meetings, knowledge, agreements): for one subject, each record "
                               "that is theirs or names them kept in its place, its personal fields the tombstone, and "
                               "every knowledge answer resting on one revoked; with the whole mandate's erasure they "
                               "are kept, the business's records (decision 19) (W3112, merged round G38)",
                               "the mandate's id and the subject's source references",
                               "agentic_core.migration.assimilate:erase_hook"),
    #  merged round G39 (BM-16 W3117; P16.19, P16.20) - the named products' runs and round trips, a row of the one table
    "migrations/products": ("a mandate's named-product runs and round trips (products.json): ids, counts, the "
                            "profile's field names and keyed digests only; each difference row and refusal naming "
                            "one subject's source references (every row, with the whole mandate) becomes a tombstone "
                            "{source_ref, erased, tombstone} (W3117, merged round G39)",
                            "the mandate's id and the subject's source references",
                            "agentic_core.migration.products:erase_hook"),
}
#  merged round G58 (FU-2859; the Owner's ruling: a self-service delete survives a restore, as an erasure does, MQ10
#  widened) - A PERSON'S OWN DELETE OF EVERYTHING IN A STORE IS JOURNALLED TOO. Each self-service delete-everything
#  appends one "self_deleted" line (journal_self_deleted: the store's key below, the account's name and id, the scope -
#  a page's name for the kept questions - and the instant), and the replay runs the store's row again before anything
#  is served: it takes out what the person had there AT OR BEFORE THAT INSTANT, so a restore of a snapshot taken
#  before the delete never serves those records again, and anything they kept after the delete is left. Rows of this
#  table, never steps of their own: "module:function" taking (name, user_id, at, part), returning the count removed
#  (the line's "part": the page's name for the kept questions, "history" or "profile" for the workspace).
SELF_DELETE_HOOKS = {
    "reflection_private": ("an adult's private writing, Fitrah words and deeds log (DELETE /api/v1/qep/reflection/mine):"
                           " every entry written at or before the delete taken out again, the file removed when none "
                           "is left", "the account's id",
                           "agentic_core.religious_domain.reflection.writing:replay_self_delete"),
    "kept": ("a page's kept questions and the recall entries made from them (DELETE /api/v1/kept/{page}, "
             "/api/v1/law/kept): every row the account wrote at or before the delete taken out again",
             "the account's name and id (the account-id rule over each row's time)",
             "agentic_core.api.kept:replay_self_delete"),
    "user_workspace": ("the workspace's history or the profile (DELETE /api/v1/user/workspace, /api/v1/user/profile): "
                       "a workspace file last written at or before the delete cleared again",
                       "the account's own workspace file", "agentic_core.api.user_workspace:replay_self_delete"),
    #  G81 (FU-2926) - the learner's own Qur'an delete, one row for all its parts
    "qep_learner": ("a learner's own Qur'an record (DELETE /api/v1/qep/learner/{uid}): the memorisation and award "
                    "records, the imported plan, copies set aside, their circle records with their recordings' bytes, "
                    "their children's record, explanation requests, lesson completions and memory palace, each as it "
                    "was at or before the delete, taken out again; nothing kept since is touched",
                    "the account's name and id (the learner's key, and whose the name is now)",
                    "agentic_core.religious_domain.api:replay_self_delete"),
    #  G176 (FU-3489) - a data complaint's words, removed by an administrator when the person asks. The person may have no
    #  account, so the line's name and id are the complaint's own reference
    "data_complaints.json": ("what one data complaint said (POST /api/v1/support/data-complaints/{complaint_reference}/"
                             "remove): its words, contact, notes and answers taken out again", "the complaint's reference",
                             "agentic_core.support.data_complaints:replay_removal"),
    #  G193 (FU-3552) - one thing of a person's own, by its kind and its id. Its lines are replayed together
    "one_thing": ("one thing a person deleted (agentic_core/auth/one_delete.py KINDS: a kept question, a note, a project and the "
                  "rest), taken out again", "the thing's kind and its own id", "agentic_core.auth.one_delete:replay"),
}
SELF_DELETED_SAID = ("journalled: a restore of a snapshot taken before this delete deletes these records again before "
                     "any of them is served")


def journal_self_deleted(store: str, name: str, user_id, scope: str = "") -> str:
    """G58 (FU-2859) - one "self_deleted" line for a person's own delete-everything (its store, the account's name and
    id, the scope); the words the route answers with. With sign-in off (no account) nothing is journalled."""
    if store not in SELF_DELETE_HOOKS:
        raise ValueError(f"no self-service delete row for {store}")
    if not (isinstance(user_id, str) and user_id and isinstance(name, str) and name):
        return "not journalled: with sign-in off there is no account whose delete a restore would replay"
    try:
        j = _append({"event": "self_deleted", "store": store, "name": name, "user_id": user_id,
                     "part": str(scope or "")[:160 if store == "one_thing" else 40]})
    except (OSError, ValueError) as exc:
        return (f"NOT journalled ({type(exc).__name__}): a restore of a snapshot taken before this delete would bring "
                "these records back; delete them again after any restore")
    return SELF_DELETED_SAID + (f" (not written to: {', '.join(j['failed'])})" if j["failed"] else "")


def _replay_self_deletes(lines, via: str, out: dict) -> None:
    """G58 (FU-2859) - every self_deleted line run again (always: a restore of one store brings records back while
    the account still exists). A row that cannot run stops the replay, which holds."""
    import importlib
    from agentic_core.auth import one_delete
    left = {}                                    # FU-3782 - each file that stays shut, once for what it holds
    for e in lines:
        if e.get("event") != "self_deleted" or e["store"] == "one_thing":
            continue
        what, by, target = SELF_DELETE_HOOKS[e["store"]]
        mod, fn = target.split(":", 1)
        try:
            n = getattr(importlib.import_module(mod), fn)(e["name"], e["user_id"], e["at"], e.get("part") or "")
        except one_delete.StaysShut as exc:
            n = exc.done
            left.update({(r["file"], r["what"]): r for r in exc.rows})
        except Exception as exc:                 # noqa: BLE001 - stopped, held
            out["stopped"] = f"a self-service delete could not be replayed ({type(exc).__name__})"
            return
        if isinstance(n, int) and n:
            _append({"event": "replayed", "of": e.get("id"), "user_id": e["user_id"], "via": str(via)[:40]})
            out["replayed"] += 1
            out["self_deletes_replayed"] = out.get("self_deletes_replayed", 0) + 1
            out["erased_again"].append(e.get("id"))
    if left:
        out["shut"] = list(left.values())
    ones = [e for e in lines if e.get("event") == "self_deleted" and e["store"] == "one_thing"]
    if not ones:
        return
    try:
        again, shut = one_delete.replay(ones)
        for e in again:
            _append({"event": "replayed", "of": e.get("id"), "user_id": e["user_id"], "via": str(via)[:40]})
    except Exception as exc:                     # noqa: BLE001 - stopped, held
        out["stopped"] = f"a self-service delete could not be replayed ({type(exc).__name__})"
        return
    if shut:
        out["shut"] = [*out.get("shut", []), *shut]
    if again:
        out["replayed"] += len(again)
        out["self_deletes_replayed"] = out.get("self_deletes_replayed", 0) + len(again)
        out["erased_again"] += [e.get("id") for e in again]


REPLAY_SAID = ("replayed: {n} journalled erasure(s) whose account or records a restore brought back were erased "
               "again")
#  review 2 of G06 - THE HOLD: a replay that cannot finish (a journal line that is not whole, a journal that cannot be
#  read, an erasure that stopped, a restore whose replay has not run) must never leave a restored person's records
#  served. The hold is a file beside the journal (a dot file: no snapshot copies it and no restore puts it back), made
#  before a restore swaps a store and whenever a replay stops; while it is there the server answers every request but
#  the liveness check with 503 (app_mvp). Only a replay that finished whole takes it away; nothing else is deleted, and
#  nothing of the person's is touched by the hold itself. The repair is the Owner's: mend the journal's line (or what
#  stopped the erasure) on the machine, then `python -m agentic_core.ops replay` or a restart.
HOLD_NAME = ".erasure_replay_hold"
HOLD_SAID = ("held: the erasure journal's replay has not finished ({why}), so nothing is served until it does; the "
             "Owner repairs it on the machine, then runs python -m agentic_core.ops replay (or restarts the server)")


class JournalUnreadable(Exception):
    """The journal (or its mirror) holds a line that is not a whole entry, or could not be read."""


def register_hook(key: str, what: str, by: str, target: str) -> None:
    """A later round's erase step, as a row of the one table (I7). A key already held is refused."""
    if key in HOOKS:
        raise ValueError(f"the hook table already holds {key}")
    if ":" not in target:
        raise ValueError("a hook names \"module:function\"")
    HOOKS[key] = (what, by, target)


def run_hook(target: str, name: str, acct):
    import importlib
    mod, fn = target.split(":", 1)
    return getattr(importlib.import_module(mod), fn)(name, acct)


def journal_paths():
    import os
    import pathlib
    from agentic_core.config import data_path
    out = [pathlib.Path(data_path(JOURNAL_NAME))]
    m = (os.environ.get(MIRROR_SETTING) or "").strip()
    if m:
        out.append(pathlib.Path(m))
    return out


def _append(entry, paths=None) -> dict:
    """One line, to the journal and to the mirror when it is set (or to PATHS alone); fsynced. Says where it could not be
    written."""
    import json
    import os
    from agentic_core.ops import contracts
    entry = {"id": contracts.new_id("ErasureJournalEntry"), "version": 1, "at": contracts.now_iso(), **entry}
    entry.setdefault("provenance", contracts.provenance("agentic_core.retention", "erasure"))
    probs = contracts.check("ErasureJournalEntry", entry)
    if probs:
        raise ValueError("; ".join(probs))
    line = json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n"
    written, failed = [], []
    for i, p in enumerate(paths or journal_paths()):
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
            written.append("journal" if i == 0 else "mirror")
        except OSError as exc:
            failed.append(("journal" if i == 0 else "mirror") + f" ({type(exc).__name__})")
    if "journal" not in written:
        raise OSError("the erasure journal could not be appended: " + ", ".join(failed))
    return {"id": entry["id"], "written": written, "failed": failed}


def hold_path():
    return journal_paths()[0].with_name(HOLD_NAME)


def hold(why: str) -> None:
    """Refuse to serve until a replay finishes whole (review 2 of G06). Raises OSError when it cannot be written."""
    import json
    import os
    import time
    p = hold_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps({"why": str(why)[:300], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


def held():
    """None when the server may serve; else the sentence it answers with. A hold that cannot be read is a hold."""
    import json
    import os
    try:
        p = hold_path()
        if not os.path.lexists(p):
            return None
    except Exception:                            # noqa: BLE001 - where the hold is cannot be told: held (fail closed)
        return HOLD_SAID.format(why="where the hold lives could not be read")
    try:
        why = str(json.loads(p.read_text(encoding="utf-8")).get("why") or "")[:300]
    except Exception:                            # noqa: BLE001
        why = ""
    return HOLD_SAID.format(why=why or "the reason could not be read")


def _release() -> None:
    import os
    try:
        os.unlink(hold_path())
    except FileNotFoundError:
        pass


#  review 2 of G193 - A STORE THAT STAYS SHUT: the replay could not look for a deleted thing in one file, and nobody can read that
#  file either. The rest is served. The marker (a dot file, as the hold) names it; when the file changes, the next request waits for
#  another replay (app_mvp), so a mended file shows nobody what was deleted.
SHUT_NAME = ".one_delete_shut"
SHUT_SAID = ("{file} stays shut: {why}, and something a person deleted may still be in it. It holds {what}. Nobody can read it, "
             "nothing in it was changed, and everything else is served. Put back or mend the file in the data folder: what was deleted "
             "is taken out again before anyone reads it")


def shut_path():
    return journal_paths()[0].with_name(SHUT_NAME)


def _mark_shut(rows) -> None:
    import os
    from agentic_core.config import atomic_write_json
    if rows:
        atomic_write_json(shut_path(), rows)
    elif os.path.lexists(shut_path()):
        os.unlink(shut_path())


def shut_stores():
    """The files that stay shut ([] for none), or None when the marker does not read."""
    import json
    import os
    p = shut_path()
    if not os.path.lexists(p):
        return []
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
        return rows if all(isinstance(r["file"], str) for r in rows) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def shut_said(rows) -> str:
    """One sentence for each file, however many kinds of thing it holds."""
    import pathlib
    by = {}
    for r in rows:
        by.setdefault(r["file"], []).append(r)
    from agentic_core.auth.one_delete import MANY

    def named(f, rs):                            # one of many files is named with its folder, so it can be found
        return "/".join(pathlib.Path(f).parts[-2 if rs[0]["kind"] in MANY else -1:])
    return " ".join(SHUT_SAID.format(file=named(f, rs), why=rs[0]["why"], what="; ".join(r["what"] for r in rs)) + "."
                    for f, rs in by.items())


def shut_moved() -> bool:
    """Whether a shut file is not the one the replay met any more: it has to be looked through before anything is served."""
    from agentic_core.auth import one_delete
    rows = shut_stores()
    return rows is None or any(one_delete.seen(r["file"]) != r.get("seen") for r in rows)


_SHUT_LOCK = __import__("threading").Lock()


def look_again() -> None:
    """The replay again, once however many requests wait for it."""
    with _SHUT_LOCK:
        if shut_moved():
            replay(via="a shut store changed")


def register_subject_hook(key: str, what: str, by: str, target: str) -> None:
    """A later round's data-subject erase step (BM-17's imported records), as a row of the one table."""
    if key in SUBJECT_HOOKS or key in HOOKS:
        raise ValueError(f"the hook table already holds {key}")
    if ":" not in target:
        raise ValueError("a hook names \"module:function\"")
    SUBJECT_HOOKS[key] = (what, by, target)


def _subject_hooks(mandate_id: str, refs, who: dict, reason: str) -> list:
    import importlib
    done = []
    for key, (what, by, target) in SUBJECT_HOOKS.items():
        mod, fn = target.split(":", 1)
        n = getattr(importlib.import_module(mod), fn)(mandate_id, refs, who, reason)
        done.append({"store": key, "what": what, "by": by, "removed": n})
    return done


def erase_subject(mandate_id: str, source_refs, who: dict, reason: str) -> dict:
    """FU-2712 - one data subject of a mandate (source_refs: the subject's source references), or the whole mandate's
    zones (None), erased through every data-subject row, then journalled: {"hooks": [...], "journal": said}. The
    caller (staging.erase_subject / erase_mandate) has checked that `who` is the mandate's representative. A row that
    raises stops the erasure there and nothing is journalled (running it again takes up where it stopped)."""
    from agentic_core.ops import contracts
    refs = None if source_refs is None else sorted({str(r) for r in source_refs if isinstance(r, str)})
    #  merged round G37 (BM-17, P16.32): the line's id is made FIRST and handed to every row (who["journal_id"]), so
    #  each tombstone a row writes {erased_at, journal_id, reason} names the journal line that erased it; the replay
    #  hands the same line's id again
    jid = contracts.new_id("ErasureJournalEntry")
    who = {**dict(who or {}), "journal_id": jid}
    done = _subject_hooks(str(mandate_id), refs, who, str(reason or "")[:200])
    plain, digests = _journalled_refs(str(mandate_id), refs or [])
    try:
        j = _append({"id": jid, "event": "subject_erased", "mandate_id": str(mandate_id),
                     "extent": "mandate" if refs is None else "subject", "source_refs": plain,
                     **({"source_digests": digests} if digests else {}),
                     "by": who.get("account_id") or who.get("rule") or ("the one person of this install"
                                                                        if who.get("signin") == "off" else None),
                     "counts": {d["store"]: d["removed"] for d in done}})
        said = ("journalled (" + ", ".join(j["written"]) + ")" +
                (f"; not written to: {', '.join(j['failed'])}" if j["failed"] else "") +
                ": a restore replays it before serving")
    except (OSError, ValueError) as exc:
        said = (f"NOT journalled ({type(exc).__name__}): a restore of a snapshot taken before this erasure would not "
                "replay it; run the erasure again after any restore")
    return {"hooks": done, "journal": said}


#  merged round G37 (BM-17) - MINIMISED EVIDENCE: a source reference the platform made (an upload's id and the record's
#  place in it) is journalled as it is; any other (a customer's own id for the subject, which may be their address, or
#  a reference naming a sheet) only as its keyed digest under the mandate's secret key, which the replay matches
#  against the restored crosswalk and staging rows (subject_refs). The journal holds no name, address or source value.
_PLATFORM_REF = __import__("re").compile(r"^up-[0-9a-f]{16}(:[0-9]{1,9}){1,3}\Z")


def _journalled_refs(mandate_id: str, refs) -> tuple:
    from agentic_core.migration import fidelity as FD
    plain = sorted(r for r in refs if _PLATFORM_REF.match(r))
    rest = sorted(r for r in refs if not _PLATFORM_REF.match(r))
    if not rest:
        return plain, []
    try:
        return plain, sorted({FD.keyed(mandate_id, "subject|" + r) for r in rest})
    except FD.Refused:                       # the key is gone with the whole mandate: nothing is left to match
        return plain, ["unmatched: the mandate's key was erased with it"]


def subject_refs(e: dict, candidates=None) -> list:
    """A journal line's source references: those journalled as they are, and those journalled as keyed digests found
    again among the candidates (the mandate's crosswalk source ids and staging references, read now unless given).
    With the mandate's key gone (its whole erasure) a digest matches nothing, and nothing of it is left to match."""
    out = set(e.get("source_refs") or [])
    want = set(e.get("source_digests") or [])
    if want:
        from agentic_core.migration import crosswalk as XW, fidelity as FD
        cands = XW.source_ids(e["mandate_id"]) if candidates is None else candidates
        try:
            k = FD.key(e["mandate_id"], create=False)
        except FD.Refused:
            k = None
        if k is not None:
            import hashlib
            import hmac as _h
            for c in cands:
                if _h.new(k, ("subject|" + str(c)).encode("utf-8"), hashlib.sha256).hexdigest() in want:
                    out.add(c)
    return sorted(out)


def journal_erased(name: str, acct, report) -> dict:
    """retention.erase's last step: the completed erasure's key and counts, one line."""
    done = {d["store"]: d["removed"] for d in ((report or {}).get("done") or []) + ((report or {}).get("hooks") or [])}
    return _append({"event": "erased", "name": str(name), "user_id": (acct or {}).get("user_id"), "counts": done,
                    "access_log": access_log_note(name, acct),
                    #  G186 - what this erasure could not reach, in its own record: never read later as "all is erased"
                    "not_reached": [s for s in ((report or {}).get("unowned"), (report or {}).get("left_behind"),
                                              (report or {}).get("not_reached")) if s]})


def access_log_note(name: str, acct) -> dict:
    """FU-2643 (the Owner's ruling of 2026-12-13, verbatim "go wth recommendation") - what the erasure leaves on the
    hash-chained access grant log: NOTHING IS WRITTEN TO IT (the chain is not re-sealed, so it stays tamper-evident);
    the account's opaque id stays on its lines as a pseudonymous id; a line keyed by the account's name (written before
    that rule) is not changed either, and its grantee is withheld wherever the log is shown (access_grants.shown_line).
    Counts only, never a line's values."""
    from agentic_core.auth import access_grants as AG
    from agentic_core.auth import owner_ids
    key = owner_ids.key_of(acct, name) if acct else None
    try:
        n = AG.lines_naming(key)
    except (OSError, ValueError):
        n = {"pseudonymous": None, "withheld": None}
    out = {"kept": AG.RULING_2026_12_13, "resealed": False, "lines_with_pseudonymous_id": n["pseudonymous"]}
    if n["withheld"]:
        out["withheld_when_shown"] = (f"grantee on {n['withheld']} line(s): an id keyed by the account's name, written "
                                      "before the rule; withheld wherever the log is shown, the line not changed")
    return out


def _disk_restored() -> bool:
    """Review 2 of G06 - the mirror (off the data disk) holds an erasure the live journal does not: the data disk was
    put back from an older snapshot (the Owner's disk restore), so the replay is a FULL one (a person removed before the
    disk snapshot and erased after it has no account in the users store to be found by)."""
    return bool(_erased_since_the_disk())


def _erased_since_the_disk() -> str:
    """When the newest erasure was that the mirror holds and the live journal does not; "" for none."""
    import json
    paths = journal_paths()
    if len(paths) < 2:
        return ""

    def erased_ids(p):
        if not p.exists():
            return {}
        out = {}
        for ln in p.read_bytes().decode("utf-8").splitlines():
            if ln.strip():
                e = json.loads(ln)
                if isinstance(e, dict) and e.get("event") == "erased":
                    out[e.get("id")] = str(e.get("at") or "always")
        return out
    here = erased_ids(paths[0])
    return max((at for i, at in erased_ids(paths[1]).items() if i not in here), default="")


def read_journal(strict: bool = False) -> list:
    """Every line of the journal and the mirror, by id, in time order. Not strict (a listing): a line that is not a
    whole entry is skipped. STRICT (the replay, review 2 of G06): a file that cannot be read, a line that is not JSON
    (a torn line after a crash included) or not in the entry's shape, and an "erased" line without its name and
    account id, each raise JournalUnreadable naming the file and the line, so the replay stops and holds rather than
    passing over an erasure it could not read."""
    import json
    from agentic_core.ops import contracts
    seen, out = set(), []
    for i, p in enumerate(journal_paths()):
        which = "the journal" if i == 0 else "the mirror"
        try:
            lines = p.read_bytes().decode("utf-8").splitlines() if p.exists() else []
        except (OSError, UnicodeDecodeError) as exc:
            if strict:
                raise JournalUnreadable(f"{which} could not be read ({type(exc).__name__})") from None
            continue
        for n, ln in enumerate(lines, 1):
            if not ln.strip():
                continue
            try:
                e = json.loads(ln)
            except ValueError:
                e = None
            bad = (not isinstance(e, dict) or contracts.check("ErasureJournalEntry", e) or
                   (e.get("event") == "erased" and not (e.get("name") and e.get("user_id"))) or
                   (e.get("event") == "self_deleted" and not (                 # G58 (FU-2859): whole, a known row
                       e.get("store") in SELF_DELETE_HOOKS and isinstance(e.get("user_id"), str) and e.get("user_id")
                       and isinstance(e.get("name"), str) and e.get("name"))) or
                   (e.get("event") == "subject_erased" and not (               # FU-2712: a subject's line whole
                       isinstance(e.get("mandate_id"), str) and e.get("mandate_id") and
                       e.get("extent") in ("subject", "mandate") and isinstance(e.get("source_refs"), list) and
                       (e.get("extent") == "mandate" or e.get("source_refs") or e.get("source_digests")))))
            if bad:
                if strict:
                    raise JournalUnreadable(f"{which}'s line {n} is not a whole entry")
                continue
            if e.get("id") not in seen:
                seen.add(e.get("id"))
                out.append(e)
    return sorted(out, key=lambda e: str(e.get("at")))


def restore_begun(what: str) -> str:
    """W2114 review 1 - the line a store restore appends BEFORE it swaps the live file: until a full replay closes it
    ("restore_replayed"), the next replay (the server's start included, after a crash between the restore and its
    replay) is a FULL one. Raises OSError when it cannot be appended, so no restore runs unjournalled. Review 2 of
    G06: the hold is made first (nothing is served from the swap until the full replay finishes whole); when the line
    cannot be appended either, a hold this call made is taken away again (nothing was restored)."""
    was_held = held() is not None
    hold("a store restore began and its full replay has not finished")
    try:
        return _append({"event": "restore_begun", "what": str(what)[:80]})["id"]
    except BaseException:
        if not was_held:
            _release()
        raise


def restore_begun_in(root, what: str) -> None:
    """FU-3551 - the same line in a folder a backup was restored into, not served yet: its first start replays the journal in
    full before it serves, so a person erased since the backup is erased again."""
    import pathlib
    _append({"event": "restore_begun", "what": str(what)[:80]}, [pathlib.Path(root) / journal_paths()[0].name])


def _pending_restores(lines) -> list:
    closed = {e.get("of") for e in lines if e.get("event") == "restore_replayed"}
    return [e.get("id") for e in lines if e.get("event") == "restore_begun" and e.get("id") not in closed]


def _removed(rep) -> int:
    return sum(int(d.get("removed") or 0) for d in (rep.get("done") or []) + (rep.get("hooks") or [])
               if isinstance(d.get("removed"), int))


def replay(via: str = "restore", full: bool = False) -> dict:
    """Erase again what a restore brought back of a journalled erasure. Never raises.

    Always: every journalled account the users store holds again (its name AND its account id) is erased again.
    FULL (after a store restore, and at the next start when a restore began and its replay did not finish, W2114
    review 1): a restored store other than the users store brings back a person's records while the users store still
    holds no account of theirs, so every journalled erasure whose name the users store does not hold (the names'
    history holding it as removed with the same account id) is erased again too; a name the users store holds for
    another account id is never touched. One "replayed" line per account where something was erased again; the
    pending restores are closed only when the full replay did not stop.

    FAIL CLOSED (review 2 of G06): a replay that stops for any reason (a journal line that is not whole, a journal or
    users store or names' history that cannot be read, an erasure that stopped, an error) leaves the HOLD (hold()):
    the server serves nothing until a later replay finishes whole, which alone takes the hold away. Nothing is deleted
    to get there: the restored store, the kept file and the journal stay as they are for the Owner's repair."""
    from agentic_core.auth import core
    try:
        #  the users store is read here (W1710's census: a tolerant reader, "replay"), only when the journal holds
        #  something to replay, and taken only once it is known to be read whole (_users_whole): never {} for a store
        #  that cannot be read, which would take every journalled account for gone
        out = _replay(via, full, lambda: _users_whole(core._load_users(), core))
    except Exception as exc:                     # noqa: BLE001 - never raises; an error is a stop, and holds
        out = {"replayed": 0, "erased_again": [], "full": bool(full),
               "stopped": f"the replay raised {type(exc).__name__}"}
    try:
        if out.get("stopped"):
            hold(str(out["stopped"]) if not isinstance(out["stopped"], dict) else
                 f"the erasure stopped at {out['stopped'].get('store')}")
        else:
            _mark_shut(out.get("shut") or [])
            _release()
    except OSError as exc:
        out["hold"] = f"the hold could not be {'made' if out.get('stopped') else 'taken away'} ({type(exc).__name__})"
    out["held"] = held()
    out["said"] = (REPLAY_SAID.format(n=out.get("replayed", 0)) if not out.get("stopped") else out["held"])
    if out.get("shut") and not out["held"]:
        out["said"] += ". " + shut_said(out["shut"])
    return out


def _users_whole(users, core) -> dict:
    """The tolerant read's answer, taken only when the store reads whole: it answers {} for a store that is missing
    AND for one that cannot be read, so an empty or non-dict answer is checked against users_store_state(), and a store
    that cannot be read whole raises (the replay stops and holds; an unreadable store replays nothing)."""
    if isinstance(users, dict) and users:
        return users
    ok, why = core.users_store_state()
    if not ok or not isinstance(users, dict):
        raise RuntimeError(why)
    return users


def _replay(via: str, full: bool, read_users) -> dict:
    from agentic_core import retention
    try:
        lines = read_journal(strict=True)
    except JournalUnreadable as exc:
        return {"replayed": 0, "erased_again": [], "full": bool(full), "stopped": str(exc)}
    pending = _pending_restores(lines)
    disk = _disk_restored()                      # read whole already (strict above): a mirror ahead of the journal
    full = bool(full or pending or disk)
    out = {"replayed": 0, "erased_again": [], "stopped": None, "full": full, "pending_restores": len(pending),
           "disk_restored": disk}
    latest = {}
    for e in lines:                              # one pass per account: its newest erasure line
        if e.get("event") == "erased" and e.get("user_id") and e.get("name"):
            latest[e["user_id"]] = e
    subjects = [e for e in lines if e.get("event") == "subject_erased"]
    if subjects:                                 # FU-2712: every subject's erasure, again, before any account's
        out["subjects_replayed"] = 0
        for e in subjects:
            refs = None if e.get("extent") == "mandate" else subject_refs(e)
            try:
                done = _subject_hooks(e["mandate_id"], refs, {"rule": "the erasure journal's replay",
                                                              "journal_id": e.get("id")},
                                      f"replayed after a restore ({str(via)[:40]})")
            except Exception as exc:             # noqa: BLE001 - a row that cannot run: stopped, held
                out["stopped"] = f"a data subject's erasure could not be replayed ({type(exc).__name__})"
                return out
            if any(isinstance(d["removed"], int) and d["removed"] for d in done):
                _append({"event": "replayed", "of": e.get("id"), "mandate_id": e["mandate_id"],
                         "via": str(via)[:40]})
                out["replayed"] += 1
                out["subjects_replayed"] += 1
                out["erased_again"].append(e.get("id"))
    _replay_self_deletes(lines, via, out)        # G58 (FU-2859) - every person's own delete, again
    if out["stopped"]:
        return out
    if not latest and not pending:
        return out                               # no account journalled to replay
    try:
        users = read_users()
    except Exception as exc:                     # noqa: BLE001 - a users store that cannot be read: stopped, held
        out["stopped"] = f"the users store could not be read ({type(exc).__name__})"
        return out
    for uid, e in latest.items():
        name = e["name"]
        acct = users.get(name) if isinstance(users, dict) else None
        if isinstance(acct, dict):
            if acct.get("user_id") != uid:
                continue                         # another account holds the name now: never touched
        elif not full:
            continue
        else:
            try:
                from agentic_core.auth import names
                held_ = names.removed_record(name)
            except Exception:                    # noqa: BLE001 - the history unread: stopped, said
                out["stopped"] = "the names' history could not be read whole"
                break
            if not (isinstance(held_, dict) and held_.get("user_id") == uid):
                continue
        rep = retention.erase(name, journal=False)
        if rep.get("stopped"):
            out["stopped"] = rep["stopped"]
            break
        if isinstance(acct, dict) or _removed(rep):
            _append({"event": "replayed", "of": e.get("id"), "user_id": uid, "via": str(via)[:40]})
            out["replayed"] += 1
            out["erased_again"].append(e.get("id"))
    if full and out["stopped"] is None:
        try:                                     # G188 - and what a guardian's withdrawal erased of their child
            from agentic_core.auth import child_accounts
            if disk:
                child_accounts.close_after_a_disk_restore(_erased_since_the_disk())
            out["withdrawn_children"] = child_accounts.erase_withdrawn_again()
        except Exception as exc:                 # noqa: BLE001 - stopped, held
            out["stopped"] = f"what a guardian's withdrawal erased could not be erased again ({type(exc).__name__})"
            return out
        for bid in pending:
            try:
                _append({"event": "restore_replayed", "of": bid, "via": str(via)[:40]})
            except (OSError, ValueError) as exc:
                out["stopped"] = f"the replay's close could not be journalled ({type(exc).__name__})"
                break
    return out


if __name__ == "__main__":
    sys.exit(main())
