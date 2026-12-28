"""G131 (P18.19) - THE RECORDS PASS FOR PHASE 18'S IVVA ITEMS, THE RE-ASSESSMENT'S WORKLIST AND THE BRIEFING.

    python scripts/wave4_records.py render    # writes docs/assurance/REASSESSMENT_WORKLIST.md and docs/WAVE4_BRIEFING.md
    python scripts/wave4_records.py check     # exit 1 on any problem below; nothing written

The records pass (G64's method) is data here, read clause by clause: for each of P18.10-P18.21 the guards that hold each
ACCEPT clause, where the blinds that drove them red are recorded, and what in the statement is not built; for each of
wave 4's six IVVA riders the rows that built it and the rows that still hold its rest. An item is markable only when
every clause has a guard the suite holds and a blind on record, nothing in its statement is left unbuilt, and no row
rides it. The record in the plan (P18.19's RECORDS PASS) says the same in words.

check refuses:
  - a Phase 18 item marked done in the plan whose block carries no completion record citing a guard the suite holds and
    a blind (P18.19 ACCEPT 1: a mark without a guard and a blind);
  - an item marked done here that this pass does not find markable, and a cited guard the suite does not hold;
  - an open wave-4 row with no owner and size in WORK (the worklist would silently drop it);
  - the worklist or the briefing not being what render writes: every count in them is computed from the register, the
    plan and the holds register, never typed (a hand-typed count is red);
  - WHOLE_VISION section 5's G131 status line not being the rendered one.

It reads the tracked files only. It writes the two pages on render and nothing else; it sends nothing, marks nothing,
closes no row and turns no switch.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agentic_core import plan_followups as pf  # noqa: E402

PROMPT = ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md"
REGISTER = ROOT / "docs" / "FOLLOWUPS.json"
HOLDS = ROOT / "docs" / "HOLDS_REGISTER.json"
VISION = ROOT / "docs" / "WORKSTATION_IDBO_WHOLE_VISION.md"
WORKLIST = ROOT / "docs" / "assurance" / "REASSESSMENT_WORKLIST.md"
BRIEFING = ROOT / "docs" / "WAVE4_BRIEFING.md"
TESTS = ROOT / "integration_tests"

#  The pass. Each clause: (its words, the guards that hold it, the blinds on record or None). A clause with no guard,
#  or with no blind on record, is not held. "unbuilt" names what the statement asks that is not built.
RECORDS = {
    #  W3549 - the four items marked before this pass was built, read here too: so it reads every one of the 21
    "P18.1": {"rounds": "G107", "clauses": [
        ("the matrix's check fails on a role it does not render", ["test_g107_fu3118_the_coverage_file_",
         "test_g107_fu3118_the_check_is_red_"], "G107's B7, B16"),
        ("every function names an owner, or EXCL or H with its ruling", ["test_g107_fu3118_red_on_an_unowned_"],
         "G107's B8, B9"),
        ("a claimed resource the census lacks is refused", ["test_g107_fu3117_a_claimed_resource_"], "G107's B3, B18"),
        ("no remit implies a person, staff or hiring", ["test_g107_fu3117_a_remit_naming_"], "G107's B4"),
        ("a second copy of a remit is refused", ["test_g107_fu3116_"], "G107's B1, B2"),
        ("a roster change without its record is refused", ["test_g107_fu3119_a_roster_change_"], "G107's B10"),
        ("an IVVA seat under the AI CEO, a CoE or the BTO is refused", ["test_g107_fu3122_"], "G107's B5, B17"),
        ("a seat holding two duties kept apart is refused", ["test_g107_fu3119_one_ai_may_", "test_g107r_a_pair_"],
         "G107's B11, B19")],
        "unbuilt": []},
    "P18.2": {"rounds": "G108a, G108b, G108c", "clauses": [
        ("BDP's eight stages read back from a new entity's store", ["test_g108c_fu3189_bdps_eight_"],
         "G108c's B1-B6, B10"),
        ("a CBDO duty run produces a labelled draft", ["test_g108c_a_cbdo_duty_", "test_g108b_fu3188_a_seat_job_"],
         "G108c's B8, B9; W3549's P18.2(2)"),
        ("another entity's and account's ids get 404", ["test_g108a_isolation_", "test_g108c_fu3189_isolation_"],
         "G108a's B9, B10; G108c's B7"),
        ("a machine's move to won is refused", ["test_g108a_fu3164_", "test_g108b_fu3188_a_forged_"],
         "G108a's B1, B5; G108b's B4c"),
        ("no route has a contact or send verb", ["test_g108a_fu3166_"], "G108a's B3, B8; W3549's planted send route"),
        ("a figure without its mark, a benchmark without source and date, refused",
         ["test_g108b_fu3185_", "test_g108b_fu3187_"], "G108b's B1, B5")],
        "unbuilt": []},
    "P18.3": {"rounds": "G109", "clauses": [
        ("two archetypes give different rosters and stages", ["test_g109_fu3142_two_concepts_", "test_g109_fu3145_"],
         "G109's B1, B6, B16"),
        ("the same input gives the same digest", ["test_g109_fu3142_the_same_record_"], "G109's B2"),
        ("a machine's activation is refused", ["test_g109_fu3147_a_machine_", "test_g109r1_"], "G109's B12"),
        ("a Religion entity keeps its executive board; its role gives no ruling", ["test_g109_a_religion_domain_"],
         "G109's B15, B17"),
        ("an entity made before reads unchanged", ["test_g109_fu3144_an_entity_made_before_"], "G109's B9")],
        "unbuilt": []},
    "P18.9": {"rounds": "G115a, G115b", "clauses": [
        ("workflow sets differ by archetype", ["test_g115a_fu3155_", "test_g115b_fu3177_three_kits_"],
         "G115a's B1, B11; G115b's 1, 2"),
        ("data survives a reload (EntityKits.test.ts, its page held by the guard cited)", ["test_g115b_fu3179_"],
         "G115b's 17, 19"),
        ("a planted fetch is refused", ["test_g115a_fu3158_"], "G115a's B7, B9"),
        ("a planted testimonial is refused", ["test_g115b_fu3178_", "test_g115a_fu3156_"], "G115b's 10"),
        ("a child's age is refused", ["test_g115b_fu3177_courses_", "test_g115b_review1_"], "G115b's 11, 13"),
        ("a rendered test completes a workflow per kit (EntityKits.test.ts, its page held by the guard cited)",
         ["test_g115b_fu3179_"], "G115b's 17, 19, 20")],
        "unbuilt": []},
    "P18.5": {"rounds": "G111, G136c", "clauses": [
        ("a job carrying another entity's identity is refused", ["test_g111_fu3125_fu3126_"], "G131's R5"),
        ("a revoked identity's job is refused", ["test_g111_fu3125_fu3126_"], "G131's R6"),
        ("set_password refuses the account", ["test_g111_fu3123_fu3124_"], "G131's R2"),
        ("no route lets the identity decide", ["test_g111_fu3123_fu3124_", "test_g111_fu3128_"], "G131's R7, R8"),
        ("every approving writer refuses the ivva identity", ["test_g111_fu3128_"], "G131's R8; G111's C, H")],
        "unbuilt": []},
    #  G145 (2026-12-26) - P18.4, P18.6 and P18.7, read here too; P18.4's clause 1 as the Owner reworded it (G164)
    "P18.4": {"rounds": "G110a, G110b, G135, G145", "clauses": [
        ("off runs nothing; on, with the owner's standing order as well, every active role delivered, never accepted",
         ["test_g110b_fu3167_fu3169_", "test_g145_fu3154_the_owners_standing_order_",
          "test_g164_p184_"], "G145's B1, B2, B3, B25; G164's B1, B2"),
        ("an active role with nothing executable is refused", ["test_g110a_fu3152_", "test_g145_fu3154_an_outside_"],
         "G110a's B6; G145's B8"),
        ("past the seat's budget or permission is refused", ["test_g110a_fu3149_fu3150_", "test_g145_fu3154_a_run_past_"],
         "G110a's B2, B5; G145's B6"),
        ("an outside model is refused", ["test_g145_fu3154_an_outside_"], "G145's B7"),
        ("another entity's job gets 404", ["test_g110a_fu3149_fu3150_", "test_g145_fu3154_an_outside_"],
         "G145's B26; G110a's B4"),
        ("the owning role closing an IVVA finding is refused",
         ["test_g145_fu3154_an_ivva_finding_", "test_g145_fu3154_a_findings_row_"], "G145's B10-B13")],
        "unbuilt": []},
    "P18.6": {"rounds": "G112, G135, G145", "clauses": [
        ("a proposal or a re-read never applies itself", ["test_g112_fu3173_", "test_g145_fu3175_a_cadence_"],
         "G112's B2, B3; G145's B16, B17; W3549's P18.6(1)"),
        ("a lesson is read by the next run and cited", ["test_g112_fu3174_"], "G112's B8"),
        ("the observation names no person", ["test_g112_fu3171_"], "G112's B10"),
        ("no IVVA evidence reads not independently verified", ["test_g112_fu3170_", "test_g145_fu3175_an_outcome_"],
         "G112's B4; G145's B14, B15; W3549's P18.6(4)")],
        "unbuilt": []},
    "P18.7": {"rounds": "G113, G136c, G145", "clauses": [
        ("rendered tests wait for text", ["test_w1014_"], "G145's B27"),
        ("another entity's tree gets 404", ["test_g113_fu3213_"], "G113's B3, B4"),
        ("a machine's act is refused", ["test_g113_fu3216_", "test_g136c_fu3217a_", "test_g145_fu3217_"],
         "G112's B2; G145's B22, B28"),
        ("no act on the page reaches IVVA", ["test_g113_fu3214_", "test_g145_fu3255_"], "G113's B7; G145's B21, B29")],
        "unbuilt": []},
    "P18.8": {"rounds": "G114, G135", "clauses": [
        ("one scenario guard, isolation every way", ["test_g114_fu3249_"], "G114's B3, B7, B8; G135's B8"),
        ("every summary figure from the stores", ["test_g114_fu3249_"], "G114's B6; G135's B6"),
        ("red on a stage that produced nothing", ["test_g114_fu3249_"], "G114's B5, B14; G135's B11, B13"),
        ("a completion line only with a guard and a blind", ["test_g131_fu3257_", "test_g114r2_"], "G131's B1, B2")],
        "unbuilt": []},
    "P18.10": {"rounds": "G116, G136b", "clauses": [
        ("a clean clone runs the app's tests in the box", ["test_g116_fu3194_"], "G116's B1, B2, B11"),
        ("two builds give the same digest", ["test_g116_fu3197_"], "G116's B6, B7"),
        ("a host in the SBOM is refused", ["test_g116_fu3195_", "test_g116_review2_an_ipv6_"], "G116's B3, B4")],
        "unbuilt": []},
    "P18.11": {"rounds": "G117, G136b, G147", "clauses": [
        ("every value names its records", ["test_g117_fu3190_no_figure_without_a_measurement",
                                           "test_g147_fu3210_each_other_source_"], "G117's blinds note; G147's B1-B4"),
        ("another entity's vitals 404", ["test_g117_fu3190_fu3191_the_routes_answer_only_",
                                         "test_g147_fu3210_the_statements_address_"], "G117's blinds note; G147's B7"),
        ("no person is scored", ["test_g117_fu3190_no_second_health_system_", "test_g147_fu3210_no_person_"],
         "G117's blinds note; G147's B5"),
        ("a signal with no setpoint says so", ["test_g117_fu3191_", "test_g147_fu3210_no_person_"],
         "G117's blinds note; G147's B6")],
        "unbuilt": []},                    # every source its statement names is read (G147, FU-3210); G117's review passed
    "P18.12": {"rounds": "G119a, G119b", "clauses": [
        ("auto_ivva off claims nothing", ["test_g119a_fu3200_", "test_g119b_fu3204_"], "G119b's B1"),
        ("an unregistered check is refused", ["test_g119a_fu3200_"], "G119a's blinds note"),
        ("a status read as the AI CEO changes nothing, and no page offers a directing act",
         ["test_g119a_fu3202_the_ai_ceo_", "test_g119a_w3549_no_page_"], "G119a's B1; W3549's P18.12(3)"),
        ("IVVA closing a row, approving, releasing or writing a VerificationResult is refused at every writer",
         ["test_g119a_fu3202_ivva_never_", "test_g119b_fu3205_", "test_g111_fu3128_every_deciding_writer_"],
         "G119a's B2-B4, G119b's B2; W3549's P18.12(4), one at each writer"),
        ("a commit to one slice enqueues that slice", ["test_g119b_fu3204_"], "G119b's blinds note"),
        ("the cadence runs nothing while off", ["test_g119b_fu3206_"], "G119b's blinds note"),
        ("a request for a session is never started by IVVA, and a packet listing an answer file or a completion-claim "
         "file is refused", ["test_g119b_fu3207_", "test_g119a_review2_", "test_g119a_fu3200_a_request_"],
         "G119b's B3; W3549's P18.12(7)")],
        "unbuilt": []},
    "P18.13": {"rounds": "G120, G120b, G120c", "clauses": [
        ("a record rooted in a worktree is refused", ["test_g120_c1_"], "G120's B1-B4"),
        ("\"done by\" planted in a requirement is refused", ["test_g120_c2_"], "G120's B5-B7"),
        ("E5 without a burn mark is refused", ["test_g120_c3_"], "G120's B8-B10"),
        ("an edited prompt makes the next counted run refuse", ["test_g120_c4_"], "G120's B11-B14"),
        ("a case citing no record is red", ["test_g120_c5_"], "G120's B15-B17")],
        "unbuilt": []},
    "P18.14": {"rounds": "G121, G123, G136a, G146", "clauses": [
        ("a disagreeing hand edit of touches is red", ["test_g121_c4_"], "G121's blinds note"),
        ("removing H64 from the Online Safety row is red", ["test_g121_c2_the_online_safety_row_"],
         "G121's blinds note"),
        ("H41 refused only by the every rows, H64 by the Online Safety row", ["test_g123_m1_", "test_g123_m2_"],
         "G123's blinds note"),
        ("sign-up 403 naming the core's row, 201 with a manifest", ["test_g123_m5_"], "G123's blinds note"),
        ("review accounts and local preview unaffected", ["test_g123_m5_", "test_g123_m6_"], "G123's blinds note"),
        ("no AI path satisfies an exit", ["test_g146_c6_"], "G146's B9-B14")],
        "unbuilt": []},
    "P18.15": {"rounds": "G122", "clauses": [
        ("an open item means never ready_for_owner", ["test_g122_fu3219_an_open_item_"], "G122's B5"),
        ("a release word in a pack is red", ["test_g122_fu3220_a_pack_claiming_"], "G122's B1"),
        ("no act is offered from the report", ["test_g122_fu3222_"], "G131's R3"),
        ("the draft validates and imports no writer", ["test_g122_fu3223_a_nameable_draft_",
                                                       "test_g122_fu3223_the_preparation_imports_no_writer"],
         "G122's B2, B4; G131's R4")],
        "unbuilt": []},
    "P18.16": {"rounds": "G124, G128, G137c, G146", "clauses": [
        ("IVVA writing sent is refused", ["test_g124_fu3243_sent_is_refused_"], "G124's blinds note"),
        ("a question restating an E2 fact is flagged", ["test_g124_fu3241_a_question_restating_"],
         "G124's blinds note"),
        ("\"compliant\", \"exempt\", \"not required\", \"approved\" or \"certified\" in a draft is red",
         ["test_g124_fu3242_a_claim_a_name_or_a_host_"], "G146's B39; W3549's P18.16(3), each word"),
        ("a host, name or email in a pack is red", ["test_g124_fu3242_a_claim_a_name_or_a_host_",
                                                    "test_g128_names_a_planted_one_", "test_g146_fu3264_"],
         "G124's 3; G146's B22, B40, R2"),
        ("the measure is counts, never costs", ["test_g124_fu3242_the_measure_is_counts_"], "G124's blinds note")],
        "unbuilt": []},
    "P18.17": {"rounds": "G126, G127, G147, G153", "clauses": [
        ("an answer or secret-shaped file in the image is red", ["test_g126_the_image_copies_no_answer_file_"],
         "G126's B1, B6"),
        ("an unclassed licence is red", ["test_w2807_unknown_licences_are_never_guessed_"], "G147's B8, B9"),
        ("four callers give one computation and a new row is seen at once",
         ["test_fu2994_four_callers_at_once_", "test_fu2994_a_change_to_any_file_read_"], "G147's B10, B11"),
        ("four callers within twice the time of one", ["test_g127_fu3226_nothing_is_measured_without_the_caps_"],
         "G127's blind 6"),
        ("no lock changes", ["test_g147_fu3261_the_rounds_of_p18_17_changed_no_lock"], "G147's B12")],
        "unbuilt": []},      # entity generation, the job limits and the four checks' wiring built by G153
    "P18.18": {"rounds": "G130, G147", "clauses": [
        ("a check green on a plant is E1, never E2", ["test_g130_fu3233_", "test_g147_fu3240_an_entitys_ivva_"],
         "G130's B2; G147's B17 to B21"),
        ("another entity's record in scope is refused", ["test_g130_fu3232_"], "G130's B1, B9"),
        ("a platform row resolved leaves the entity's view unchanged", ["test_g130_fu3235_"], "G130's B6"),
        ("an AI seat writing sent is refused", ["test_g130_fu3236_"], "G130's B5"),
        ("no personal data means no DPIA request", ["test_g130_fu3236_"], "G130's B7")],
        "unbuilt": []},                                                       # FU-3240's three parts built by G147
    "P18.19": {"rounds": "G131, W3549", "clauses": [
        ("a mark without a guard and a blind is refused", ["test_g131_fu3257_"], "G131's blinds note"),
        ("the gate guard is green with P18.1-P18.21 closed",
         ["test_g106_the_audit_gate_refuses_while_any_p18_item_is_open_"], "W3549's P18.19(2), P18.19(2b)")],
        "unbuilt": ["the item's own mark: every other item is marked, and this one waits for the word to mark it"]},
    "P18.20": {"rounds": "G132, G136c, G146", "clauses": [
        ("a word outside the fixed list is refused", ["test_g132_a_seat_states_one_engagement_word_"],
         "G132's blinds note"),
        ("any other field about the person is refused", ["test_g132_a_seat_states_one_engagement_word_"],
         "G132's blinds note"),
        ("an AI seat with an engagement word is refused", ["test_g132_an_ai_seat_with_an_engagement_word_"],
         "G132's blinds note"),
        ("a cost line entered by a machine is refused", ["test_g132_a_cost_line_entered_by_a_machine_"],
         "G132's blinds note"),
        ("no tax, payroll or statutory figure", ["test_g132_no_tax_payroll_or_statutory_figure_"],
         "G132's blinds note")],
        "unbuilt": []},
    "P18.21": {"rounds": "G133, G146", "clauses": [
        ("a file with no class is red", ["test_g133_each_rule_gives_its_class_"], "G146's B34"),
        ("a file a live file names is never obsolete", ["test_g133_each_rule_gives_its_class_",
                                                        "test_g133_the_manifest_is_a_dry_run_"],
         "G146's B35"),
        ("writes nothing under _archive/, deletes nothing", ["test_g133_nothing_in_the_tree_changes_"],
         "G146's B36, B37"),
        ("a personal file's content never in the list", ["test_g133_a_personal_file_is_named_by_its_path_only"],
         "G146's B38")],
        "unbuilt": []},
}

#  Wave 4's six IVVA riders (the re-plan's draft rows, never register rows): what built each, what still holds its rest.
RIDERS = [
    ("4137", "G107", "the IVVA agency and its eleven seats in the one catalogue, at arm's length",
     ["FU-3122"], ["test_g107_fu3122_"], "G107's B5, B17", []),
    ("4157", "G109", "the entity's IVVA seat-set, proportionate to its record and latent until it has records",
     ["FU-3143", "FU-3232"], ["test_g109_fu3143_", "test_g130_fu3232_", "test_g130_review2_two_entities_"],
     "G109's B5, G130's B1, G131's R1", []),
    ("4167", "G110", "an IVVA finding as an assignment to its owning role, which cannot close it",
     ["FU-3154"], ["test_g145_fu3154_an_ivva_finding_"], "G145's B10, B11, B12, B13", []),
    ("4177", "G111", "the ivva service identity per scope, read-only, refused by every approving writer",
     ["FU-3128"], ["test_g111_fu3128_"], "G111's C", []),
    ("4187", "G112", "outcomes by IVVA evidence class, 'not independently verified' said, proposals citing IVVA",
     ["FU-3170", "FU-3175"], ["test_g112_fu3170_", "test_g145_fu3175_an_outcome_"], "G112's B4, B5; G145's B14, B15", []),
    ("4195", "G113", "the agency beside the Board in the tree, with its runs, findings and readiness reports",
     ["FU-3213"], ["test_g113_fu3213_", "test_g136c_fu3217b_"], "G113's B2; G136c's 5, 6", []),
]

#  Who acts on each open wave-4 row, and its size in builder-days (a judgement, never a measurement; 0 for a charter
#  row that closes when its item's other rows do). AI: a build round; the Owner: an act or ruling only the Owner makes;
#  a professional: an answer only a qualified person outside gives; hardware: a measurement on a machine not here.
WORK = {
    "FU-3079": ("AI", 0), "FU-3080": ("AI", 0), "FU-3081": ("AI", 0), "FU-3082": ("AI", 0), "FU-3083": ("AI", 0),
    "FU-3085": ("AI", 0), "FU-3086": ("AI", 0), "FU-3088": ("AI", 0), "FU-3089": ("AI", 0), "FU-3090": ("AI", 0),
    "FU-3091": ("AI", 0), "FU-3092": ("AI", 0), "FU-3093": ("AI", 0), "FU-3094": ("AI", 0), "FU-3095": ("AI", 0),
    "FU-3096": ("AI", 0),
    "FU-3154": ("AI", 2.0), "FU-3254": ("AI", 1.5), "FU-3129": ("AI", 0.5), "FU-3175": ("AI", 2.0),
    "FU-3217": ("AI", 1.5), "FU-3466": ("AI", 0.5),          # FU-3466: G120b (P5.22)
    "FU-3253": ("AI", 2.0), "FU-3183": ("AI", 0.75), "FU-3210": ("AI", 0),
    "FU-3211": ("AI", 1.0), "FU-3107": ("the Owner", 0), "FU-3108": ("AI", 0.5), "FU-3109": ("AI", 0.75),
    "FU-3132": ("AI", 0.75), "FU-3133": ("AI", 0.75), "FU-3134": ("AI", 1.0), "FU-3135": ("AI", 0.5),
    "FU-3137": ("AI", 0.5), "FU-3224": ("AI", 0.5), "FU-3246": ("AI", 0.5), "FU-3161": ("AI", 0.5),
    "FU-3245": ("AI", 3.0), "FU-3248": ("AI", 0.25), "FU-3240": ("AI", 1.5), "FU-3141": ("AI", 1.0),
    "FU-3160": ("AI", 0.5), "FU-3106": ("AI", 0.5), "FU-3247": ("AI", 1.0),
    "FU-3097": ("the Owner", 0), "FU-3102": ("the Owner", 0), "FU-3105": ("the Owner", 0), "FU-3110": ("the Owner", 0),
    "FU-3111": ("the Owner", 0), "FU-3115": ("the Owner", 0), "FU-3136": ("the Owner", 0),
    "FU-3231": ("the Owner", 0),
    "FU-2994": ("AI", 0), "FU-3131": ("the Owner", 0),
    "FU-3257": ("AI", 0), "FU-3258": ("AI", 0), "FU-3259": ("AI", 0), "FU-3260": ("AI", 0),
    "FU-3261": ("the Owner", 0), "FU-3434": ("the Owner", 0), "FU-3435": ("AI", 1.5),
    "FU-3262": ("AI", 0.5), "FU-3255": ("AI", 1.0), "FU-3263": ("AI", 1.0), "FU-3256": ("AI", 0.75),
    "FU-3264": ("AI", 0.25), "FU-3265": ("AI", 0.75),
    "FU-3773": ("AI", 0),             # built by W3549 (test_g128_outside_); it waits to be closed
}
OWNERS = ("AI", "the Owner", "a professional", "hardware")
#  G131 review: the Owner's pending acts that are not register rows (the coordinator's own reminders), said in the
#  briefing beside the rows: the setting the API lane needed, the switch of the coding session's model the Owner asked
#  for before the audit, and the laptop sitting brought forward before the audit. No model is named here.
OWNER_ACTS = (
    "Switch OFF the setting that allows API keys and sign-ins from other organisations: the API lane has stopped "
    "for good.",
    "Before the audit (G44, G45) starts: switch this coding session's model, as you asked; the audit starts only "
    "after you confirm the switch.",
    "Before the audit: the laptop sitting brought forward (sitting H; docs/OWNER_SITTINGS.md, Sitting 2, holds its "
    "commands).",
)
#  rows outside Phase 18's slots that the wave-4 items' statements lean on (P18.17's slow plan read)
LEANS_ON = {"FU-2994": "P18.17", "FU-3131": "P18.17"}
WAVE4 = re.compile(r"\b(G1(0[6-9]|[12][0-9]|3[0-5])[abc]?|wave 4)\b", re.I)
G131_HEAD = "RECORDS PASS (G131"
VISION_HEAD = "**IVVA AND THE RECORDS, re-stated by G131 (P18.19, 25 Dec 2026), measured on the tree.**"


class Unreadable(Exception):
    pass


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Unreadable(f"{p.relative_to(ROOT)}: {e}") from None


def _num(slot: str) -> int:
    return int(slot.split(".")[1])


def guards_defined(tests: Path = TESTS) -> set:
    out = set()
    for f in tests.glob("test_*.py"):
        out |= set(re.findall(r"(?m)^(?:async )?def (test_\w+)\(", f.read_text(encoding="utf-8")))
    return out


def accept_clauses(text: str, slot: str) -> list:
    """G131 review: the numbered clauses of a plan item's ACCEPT, as the plan words them (none when unreadable)."""
    m = re.search(r"(?ms)^ " + re.escape(slot) + r" .*?^\s+ACCEPT:(.*?)^\s+DEPENDS:", text)
    if not m:
        return []
    body = " ".join(m.group(1).split())
    body = body.split(" Each clause is driven red", 1)[0]
    return [c.strip().rstrip(";.").strip() for c in re.split(r"\(\d{1,2}\)", body)[1:]]


def facts(prompt_text: str | None = None, register: dict | None = None, holds: dict | None = None,
          tests: Path = TESTS) -> dict:
    """Everything the pages say, computed: the plan's P18 items, the register's rows, the holds."""
    text = _read(PROMPT) if prompt_text is None else prompt_text
    reg = json.loads(_read(REGISTER)) if register is None else register
    hreg = json.loads(_read(HOLDS)) if holds is None else holds
    rows = [r for r in pf.raw_items(reg) if isinstance(r, dict)]
    items = [i for i in pf.plan_items(text) if i["phase"] == "P18"]
    if not items or not rows:
        raise Unreadable("no Phase 18 item or no register row: examined nothing")
    by_id = {r["id"]: r for r in rows}
    wave4 = [r for r in rows if str(r.get("slot", "")).startswith("P18.") or WAVE4.search(str(r.get("source") or ""))
             or r["id"] in LEANS_ON]
    open4 = [r for r in wave4 if r["status"] == "open"]
    open_on = {i["slot"]: sorted((r["id"] for r in rows if r.get("slot") == i["slot"] and r["status"] == "open"),
                                 key=lambda x: int(x[3:])) for i in items}
    defined = guards_defined(tests)
    wave_tests = sorted(p.name for p in tests.glob("test_g1*.py")
                        if re.match(r"test_g1(0[6-9]|[12]\d|3[0-5])[abc]?_", p.name))
    n_guards = sum(len(re.findall(r"(?m)^(?:async )?def test_\w+\(", (tests / n).read_text(encoding="utf-8")))
                   for n in wave_tests)
    h = hreg.get("holds") or []
    return {
        "items": items, "open_on": open_on, "rows": rows, "by_id": by_id, "wave4": wave4, "open4": open4,
        "done4": [r for r in wave4 if r["status"] == "done"], "dropped4": [r for r in wave4 if r["status"] == "dropped"],
        "defined": defined, "wave_tests": wave_tests, "n_guards": n_guards,
        "accept": {i["slot"]: accept_clauses(text, i["slot"]) for i in items},
        "holds": len(h), "released": sum(1 for x in h if x.get("released_on")),
    }


def clause_state(slot: str, defined: set) -> list:
    out = []
    for words, guards, blind in RECORDS[slot]["clauses"]:
        missing = [g for g in guards if not any(d.startswith(g) for d in defined)]
        held = bool(guards) and not missing and bool(blind)
        out.append({"words": words, "guards": guards, "blind": blind, "missing": missing, "held": held})
    return out


def markable(slot: str, f: dict) -> bool:
    cs = clause_state(slot, f["defined"])
    return all(c["held"] for c in cs) and not RECORDS[slot]["unbuilt"] and not f["open_on"].get(slot)


def rider_state(r, f) -> str:
    _, _, _, built, guards, blind, holding = r
    if any(f["by_id"].get(x, {}).get("status") == "open" for x in holding):
        return "open" if not built else "open in part"
    ok = built and all(f["by_id"].get(x, {}).get("status") == "done" for x in built) and guards and blind \
        and all(any(d.startswith(g) for d in f["defined"]) for g in guards)
    return "met" if ok else "open"


def mark_problems(prompt_text: str, defined: set) -> list:
    """P18.19 ACCEPT 1: every Phase 18 item marked done carries a completion record that cites a guard the suite holds
    and names a blind; a mark without both is refused."""
    blocks = pf._item_blocks(pf.delivery_plan_body(prompt_text) or "")
    out = []
    for it in pf.plan_items(prompt_text):
        if it["phase"] != "P18" or not it["done"]:
            continue
        b = blocks.get(it["slot"], "")
        rec = " ".join(b.split("COMPLETION RECORD", 1)[1].split()) if "COMPLETION RECORD" in b else ""
        cited = set(re.findall(r"\btest_[a-z0-9_]+\b(?!\.py)", rec))
        held = [g for g in cited if any(d.startswith(g) for d in defined)]
        if not rec:
            out.append(f"{it['slot']} is marked done with no completion record")
        elif not held:
            out.append(f"{it['slot']} is marked done and its record cites no guard the suite holds")
        elif "blind" not in rec.lower():
            out.append(f"{it['slot']} is marked done and its record names no blind")
    return out


# ── the pages ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _days(x: float) -> str:
    return "none" if x == 0 else f"{x:g} day" + ("" if x == 1 else "s")


def _order(r, f) -> tuple:
    who, _ = WORK.get(r["id"], ("?", 0))
    slot = LEANS_ON.get(r["id"]) or str(r.get("slot", ""))
    n = _num(slot) if slot.startswith("P18.") else 99
    return (OWNERS.index(who) if who in OWNERS else 9, n, int(r["id"][3:]))


def render_worklist(f: dict) -> str:
    open4 = sorted(f["open4"], key=lambda r: _order(r, f))
    by_who = {w: [r for r in open4 if WORK.get(r["id"], ("?",))[0] == w] for w in OWNERS}
    days = {w: sum(WORK[r["id"]][1] for r in by_who[w]) for w in OWNERS}
    open_items = [i for i in f["items"] if not i["done"]]
    L = ["# The re-assessment's worklist: every open wave-4 row and Phase 18 clause", "",
         "Generated by `python scripts/wave4_records.py render` and held by its `check`. Do not edit by hand. For the "
         "audit that follows Phase 18 (G44, G45): it starts from this list. Who acts is one of: AI (a build round), the "
         "Owner (an act or ruling only the Owner makes), a professional (an answer only a qualified person outside "
         "gives), hardware (a measurement on a machine that is not here). A size is builder-days, a judgement, never a "
         "measurement; a size of none means nothing is left to build: a charter row closes when its item's other rows "
         "do, a built row at its round's landing, and an act is the Owner's. Nothing here is sent, marked or closed.", "",
         f"Phase 18: {sum(1 for i in f['items'] if i['done'])} of {len(f['items'])} items marked done; "
         f"{len(open_items)} open. Open wave-4 rows: {len(open4)} "
         + "(" + ", ".join(f"{w} {len(by_who[w])}" for w in OWNERS) + "). Builder-days on them, a judgement: "
         + ", ".join(f"{w} {days[w]:g}" for w in OWNERS) + ".", "",
         "## 1. The rows, in the order the audit takes them", "",
         "AI rows first by the item they hold, then the Owner's, a professional's and hardware's.", "",
         "| # | Row | Item | Who acts | Size | What |", "|---:|---|---|---|---|---|"]
    for n, r in enumerate(open4, 1):
        who, size = WORK.get(r["id"], ("UNASSIGNED", 0))
        slot = LEANS_ON.get(r["id"], r.get("slot"))
        title = str(r["title"]).replace("|", "/")
        L.append(f"| {n} | {r['id']} | {slot} | {who} | {_days(size)} | {title} |")
    L += ["", "## 2. The open Phase 18 items, clause by clause", "",
          "A clause is held when a guard the suite holds drives it and a blind is on record. All 21 items are read here "
          "(G131, with G145's reading of P18.4, P18.6, P18.7 and P18.8, and W3549's of P18.1, P18.2, P18.3 and P18.9).", ""]
    for it in open_items:
        rows = ", ".join(f["open_on"].get(it["slot"]) or []) or "none"
        L.append(f"### {it['slot']} {it['title'].strip().rstrip('.').capitalize()}")
        L.append("")
        L.append(f"Open rows: {rows}.")
        if it["slot"] in RECORDS:
            for k, c in enumerate(clause_state(it["slot"], f["defined"]), 1):
                if c["held"]:
                    st = "held: " + ", ".join(f"`{g}`" for g in c["guards"]) + f" ({c['blind']})"
                elif c["guards"] and not c["missing"]:
                    st = "guarded, no blind on record: " + ", ".join(f"`{g}`" for g in c["guards"])
                else:
                    st = "open: no guard"
                L.append(f"- ({k}) {c['words']}: {st}.")
            for u in RECORDS[it["slot"]]["unbuilt"]:
                L.append(f"- not built: {u}.")
        else:
            L.append("- read in its own record and P18.8's (G114's pass), not by this records pass; its ACCEPT's clauses:")
            L += [f"- ({k}) {c}." for k, c in enumerate(f["accept"].get(it["slot"]) or [], 1)] or \
                ["- (its ACCEPT could not be read from the plan)"]
        L.append("")
    L += ["## 3. Wave 4's six IVVA riders", "", "| Draft row | Round | What | State | Built by | Held by |",
          "|---|---|---|---|---|---|"]
    for r in RIDERS:
        L.append(f"| {r[0]} | {r[1]} | {r[2]} | {rider_state(r, f)} | {', '.join(r[3]) or '-'} | "
                 f"{', '.join(x for x in r[6] if f['by_id'].get(x, {}).get('status') == 'open') or '-'} |")
    return "\n".join(L) + "\n"


def render_briefing(f: dict) -> str:
    items = f["items"]
    done = [i["slot"] for i in items if i["done"]]
    open_items = [i for i in items if not i["done"]]
    open4 = f["open4"]
    who = {w: sum(1 for r in open4 if WORK.get(r["id"], ("?",))[0] == w) for w in OWNERS}
    owners = sorted((r for r in open4 if WORK.get(r["id"], ("?",))[0] == "the Owner"), key=lambda r: int(r["id"][3:]))
    riders = [rider_state(r, f) for r in RIDERS]
    L = ["# Wave 4 and 4b: what was delivered, what stays open, and what waits for you", "",
         "Generated by `python scripts/wave4_records.py render` from the plan, the follow-up register and the holds "
         "register, and held by its `check`: every number below is counted from them, none is typed. Plain words; it "
         "names no person and states no money figure.", "",
         "## What was delivered", "",
         f"- Phase 18, the organisation and its independent verification: {len(done)} of {len(items)} items are "
         f"marked done ({', '.join(done)}). Each mark has a completion record citing the guards that hold it and the "
         "blinds that drove them red.",
         f"- Wave 4's rows: {len(f['done4'])} closed as built, {len(f['dropped4'])} dropped, {len(open4)} open.",
         f"- The guards: {len(f['wave_tests'])} test files of wave 4's rounds hold {f['n_guards']} tests.",
         f"- The six IVVA riders: {riders.count('met')} met, {riders.count('open in part')} met in part, "
         f"{riders.count('open')} open.",
         f"- The holds: {f['holds']} held features in the register, {f['released']} released. No round released one.",
         "", "## What stays open, and why", "",
         f"{len(open_items)} Phase 18 items are open. None is marked unless every clause of its ACCEPT is held by a guard "
         "with a blind, nothing its statement asks is left unbuilt, and no row rides it. Each open item, with the rows "
         "that hold it, is in docs/assurance/REASSESSMENT_WORKLIST.md, the list the audit starts from.", "",
         f"Who acts on the {len(open4)} open wave-4 rows: " + ", ".join(f"{w} {who[w]}" for w in OWNERS) + ".", "",
         "The final audit waits while any Phase 18 item is open (P5.22's gate reads them). The evidence item (P18.13) "
         "is built and marked, with its stated limits; the launcher's key, a person's sign-in and the first real session "
         "wait on FU-3466.", "",
         "## Your own pending acts from wave 4", "",
         "Each is yours alone; nothing waits on a round, and no round does it for you.", ""]
    L += [f"- {r['id']}: {r['title']}" for r in owners] or ["- None."]
    L += ["", f"And {len(OWNER_ACTS)} that are not register rows:", ""] + [f"- {x}" for x in OWNER_ACTS]
    L += ["", "Nothing in this page turns a switch on, sends anything or marks anything done.", ""]
    return "\n".join(L)


def render_vision_line(f: dict) -> str:
    items = f["items"]
    done = sum(1 for i in items if i["done"])
    riders = [rider_state(r, f) for r in RIDERS]
    return (f"{VISION_HEAD} Phase 18 has {done} of {len(items)} items marked done, each with its guards and blinds "
            f"cited; the IVVA agency runs only when a person starts it, every switch off. Of wave 4's six IVVA riders "
            f"{riders.count('met')} are met and {len(riders) - riders.count('met')} are not; {len(f['open4'])} wave-4 "
            "rows stay open, each in docs/assurance/REASSESSMENT_WORKLIST.md with who acts and its size.")


def problems(prompt_text: str | None = None, register: dict | None = None, worklist: str | None = None,
             briefing: str | None = None, vision: str | None = None) -> list:
    text = _read(PROMPT) if prompt_text is None else prompt_text
    f = facts(text, register)
    out = mark_problems(text, f["defined"])
    marked = {i["slot"] for i in f["items"] if i["done"]}
    for slot in RECORDS:
        if len(f["accept"].get(slot) or []) != len(RECORDS[slot]["clauses"]):         # G131 review
            out.append(f"{slot}: the record reads {len(RECORDS[slot]['clauses'])} clause(s), its ACCEPT has "
                       f"{len(f['accept'].get(slot) or [])}")
        for c in clause_state(slot, f["defined"]):
            out += [f"{slot}: the record cites {g}, which the suite does not hold" for g in c["missing"]]
        if slot in marked and not markable(slot, f):
            out.append(f"{slot} is marked done but this records pass does not find its ACCEPT wholly met")
    for r in RIDERS:
        for g in r[4]:
            if not any(d.startswith(g) for d in f["defined"]):
                out.append(f"rider {r[0]}: cites {g}, which the suite does not hold")
    for r in f["open4"]:
        if r["id"] not in WORK:
            out.append(f"{r['id']} is an open wave-4 row with no owner and size in the worklist")
        elif WORK[r["id"]][0] not in OWNERS:
            out.append(f"{r['id']}: who acts is not one of {OWNERS}")
    want_w, want_b = render_worklist(f), render_briefing(f)
    got_w = _read(WORKLIST) if worklist is None else worklist
    got_b = _read(BRIEFING) if briefing is None else briefing
    if got_w != want_w:
        out.append("docs/assurance/REASSESSMENT_WORKLIST.md is not what render writes (a typed count or a stale list)")
    if got_b != want_b:
        out.append("docs/WAVE4_BRIEFING.md is not what render writes (a typed count or a stale page)")
    vis = " ".join(" ".join(ln.lstrip("> ") for ln in (_read(VISION) if vision is None else vision).splitlines()).split())
    if " ".join(render_vision_line(f).split()) not in vis:
        out.append("WHOLE_VISION section 5's G131 status line is not the measured one")
    if G131_HEAD not in text:
        out.append("P18.19 carries no records pass of G131")
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    cmd = argv[0] if argv else "check"
    try:
        if cmd == "render":
            f = facts()
            WORKLIST.write_text(render_worklist(f), encoding="utf-8", newline="\n")
            BRIEFING.write_text(render_briefing(f), encoding="utf-8", newline="\n")
            print("wrote", WORKLIST.name, "and", BRIEFING.name)
            print(render_vision_line(f))
            return 0
        if cmd == "check":
            p = problems()
            for x in p:
                print("PROBLEM:", x)
            print("wave4_records check:", "ok" if not p else f"{len(p)} problem(s)")
            return 1 if p else 0
    except Unreadable as e:
        print("UNREADABLE:", e)
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
