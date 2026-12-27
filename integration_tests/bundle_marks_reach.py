"""WHAT AN ERASURE TAKES AND THE PERSON'S OWN FILE DOES NOT HOLD (G186, FU-3516; P16.21 clause 4). Not a test module.

Run by bundle_marks_drive.py on a COPY of the data root its made-up people wrote, in a process of its own:
    python integration_tests/bundle_marks_reach.py OUT.json NAME [NAME ...] [--handed-over]     (DATA_DIR = the copy, sign-in on)
For each person: their own file is made as the page makes it, every value of every store is read, they are erased by the platform's own
erasure (retention.erase), every store is read again, and each value that went and is not in their file is said by its
store and field. NOT_THEIRS names, each with its reason, what may be missing: the one exception (safety, security and
administration records), other people's part of a record, and ids that point at a record carried under its own words."""
import json
import os
import pathlib
import re
import sys
import zipfile
from collections import Counter

#  once a business is another's: what the platform composed about it is its new owner's words (bundle.py ASKS_SAID, said in
#  the file); what its old owner typed is still in their file
HANDED_OVER = (
    (r"interactions\.db", r"logs/(user_query|ai_response|said)"), (r"memory\.json", r"\[\]/text"),
    (r"support_tickets\.json", r"\[\]/answer/text"))
NOT_THEIRS = (                                          # (store, field) as regular expressions: why it is not in the file
    (r"users\.json", r"[^/]*/(password_\w+|hashed_password|refresh_chains/.*|api_keys/.*)", "security: what signs in"),
    (r"users\.json", r"[^/]*/(made_through/.*|review_\w+)", "administration: by which door the account was made"),
    (r"org_cascade_runs\.json", r"\[\]/ueg_hash", "a digest of the run the file holds; no field named like a credential is exported"),
    (r"(second_factor|outside_signin|child_codes)\.json|mcp/.*", r".*", "security"),
    (r"(teacher_vetting|qep_moderation)\.json", r".*", "safety"),
    (r"(admin_actions\.jsonl|record_returns\.json|qep_teachers\.json|qep_lesson_authors\.json|care/reviewers\.json|"
     r"scholar_roster\.json)", r".*", "administration"),
    (r"scholar_review\.json", r".*", "administration: whose review opens a teaching; its words are where they were written"),
    (r"care/holds\.json", r"\[\]/(reviewer|reviewed_by|reviewer_account_id)", "another person, the reviewer"),
    (r"care/holds\.json", r"\[\]/score/.*", "safety: a score no reviewer released"),
    (r"child_recordings/.*", r".*", "the child's: promised to the child only"),
    (r"child_facts\.json", r".*", "the child's: the guardian's page's own view is in the guardian's file"),
    (r"qep_circle\.json", r".*(learner|learner_id|account|account_id|with|with_id|educator|educator_id)", "another person"),
    (r"qep_circle\.json", r"shares/.*", "a learner's words to their teacher: the learner's own file"),
    (r"qep_circle\.json", r".*(/circle|/id|/share|/assignment)", "an id of a row carried by its words"),
    (r"wellbeing/entries\.json", r"entries/\[\]/shared_with(_id)?", "another person's account; the file says so"),
    (r"qep_circle\.json|qep_translations\.json", r".*/named_by", "the command that named them"),
    (r"science/gmp_records\.json|qep_authored_lessons/.*|qep_lesson_completions/.*", r".*(body_hash|text_hash)",
     "a digest of words the file holds beside it; no field named like a credential is exported"),
    (r"(deliverables|resource_compositions)\.json", r".*/quality_record_hash",
     "a digest of the platform's quality record; no field named like a credential is exported"),
    (r"qep_consent/.*", r"entries/\[\]/wording_hash", "a digest of the platform's own wording, whose version the file holds"),
    (r"token_ledger_snapshot\.json", r"ledgers/\*/public_key", "security: a wallet's key"),
    (r"board_directives\.json", r"\[\]/(ceo_plan_reason|delegation_chain_basis|directive_reason|instructed_by_source|instruction_source)",
     "the platform's own fixed sentence on how the words were taken"),
    (r"people/seats\.json", r".*/(entered_by|owner_id|by)", "another person, the business's owner"),
    (r"org/.*/meetings\.json", r".*/drafts/.*", "an AI draft of everybody's notes"),
    (r"org/.*/(ai_roles|meeting_records|meetings|knowledge|assignments)\.json", r".*(envelope|sources|call|read|source_ids)/.*",
     "the platform's own envelope of an AI answer: ids and constants"),
    (r"org(_between)?/.*/keys/.*", r".*", "the day's list of repeat keys, each on its message too"),
)


def leaves(v, path, out):
    if isinstance(v, dict):
        for k, x in v.items():
            leaves(x, path + (str(k),), out)
    elif isinstance(v, list):
        for x in v:
            leaves(x, path + ("[]",), out)
    elif isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v) != "":
        out.append((path, str(int(v) if isinstance(v, float) and v.is_integer() else v)))      # 1.0 is written 1 in a bundle


def read(root):
    """{store file: every (field, value) of it}, a file of bytes as its digest."""
    import hashlib
    import sqlite3
    got = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if not p.is_file() or rel.endswith((".lock", ".key")) or rel.startswith(("migration_bundles/", "ops_snapshots/")) \
                or rel == "erasure_journal.jsonl":
            continue
        out = []
        if rel.endswith(".json"):
            leaves(json.loads(p.read_text(encoding="utf-8")), (), out)
        elif rel.endswith((".jsonl", ".log")):
            for ln in p.read_text(encoding="utf-8").split("\n"):
                if ln.strip():
                    leaves(json.loads(ln), ("[]",), out)
        elif rel.endswith(".db"):
            con = sqlite3.connect(str(p))
            for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
                cur = con.execute(f'SELECT * FROM "{t}"')
                cols = [c[0] for c in cur.description]
                for row in cur:
                    leaves(dict(zip(cols, row)), (t,), out)
            con.close()
        else:
            out.append((("<its bytes>",), hashlib.sha256(p.read_bytes()).hexdigest()))
        got[rel] = out
    return got


def mark(name):
    """The words of a made-up person carry zq<who>zq (bundle_marks_drive.word)."""
    return next(f"zq{w}zq" for w in ("alice", "bobby", "carol", "david", "paren") if w in name)


def missing(root, name, handed_over=False):
    """{store | field: (how many values, one of them)} an erasure of this person takes that their file does not hold."""
    from agentic_core import retention as R
    from agentic_core.auth import core
    from agentic_core.migration import bundle as B
    acct = core._load_users()[name]
    uid, have = acct["user_id"], []
    z = B.export({"person": uid}, by=acct)["path"]          # their file as the page gives it, read from its own snapshot
    with zipfile.ZipFile(z) as f:
        for n in f.namelist():
            for ln in f.read(n).decode("utf-8").splitlines() if n.endswith(".jsonl") else ():
                leaves(json.loads(ln), (), have)
    held = {v for _p, v in have}
    text = "\0".join(held)
    before = read(root)
    rep = R.erase(name)
    if rep.get("stopped"):
        raise SystemExit(f"the erasure stopped: {rep['stopped']}")
    after, out = read(root), {}
    #  step 5: and what is left of them anywhere on the disk, but for what the retention register says is kept and why
    from erasure_marks import left
    for rel, rows in left(root, name, uid, [mark(name)]).items():
        out[f"LEFT ON THE DISK {rel} | {rows[0][0]}"] = (len(rows), rows[0][1])
    for rel, rows in before.items():
        left = Counter(after.get(rel, ()))
        whose = re.sub(r"^(quarantine/[^/]+|_pruned_[^/]+/files)/", "", rel)      # a copy set aside: its live store's rules
        for path, v in rows:
            if left[(path, v)] > 0:
                left[(path, v)] -= 1
                continue
            if v in held or uid in v and len(v) < len(uid) + 12 or v == name or len(v) > 12 and v in text:
                continue
            #  an ask that carries another made person's mark (a buyer's brief): its row stands and says so where the words stood
            if whose in B.ASKS and B.ASK_LEFT_OUT in held and {m for m in re.findall(r"zq([a-z]+)zq", v) if m not in name}:
                continue
            #  a business handed over: the row says "a business that is not yours" where its id stood
            if handed_over and re.fullmatch(r"(\w+_)?vsb-[0-9a-f]{10}", v) and any(B.NOT_YOUR_BUSINESS in x for x in held):
                continue
            store = re.sub(r"[0-9a-f]{8,}[-0-9a-f]*", "*", rel)
            field = "/".join("*" if re.search(r"\d|@", x) or len(x) > 28 else x for x in path)
            if any(re.fullmatch(a, whose) and re.fullmatch(b, field) for a, b, _why in NOT_THEIRS):
                continue
            if handed_over and any(re.fullmatch(a, whose) and re.fullmatch(b, field) for a, b in HANDED_OVER):
                continue
            n = out.get(f"{store} | {field}", (0, ""))
            out[f"{store} | {field}"] = (n[0] + 1, v[:160])
    return out


def set_aside(root):
    """An older copy of each store whose rows one rule reads, as an Owner's script would have moved it into quarantine/ and
    _pruned_*/: an erasure looks there too (FU-9911)."""
    import shutil
    from agentic_core import person_rows as P
    from agentic_core.migration import bundle as B
    pats = {r[0] for r in (*P.TAKEN.values(), *P.DENAMED.values())} | {r[0] for r in B.PERSON_STORES}
    files = sorted({p for pat in pats for p in root.glob(pat) if p.suffix == ".json"})
    for p in files:
        for at in ("quarantine/20261201T000000Z", "_pruned_20261201/files"):
            to = root / at / p.relative_to(root)
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, to)
    return len(files)


if __name__ == "__main__":
    at = pathlib.Path(os.environ["DATA_DIR"])
    set_aside(at)
    got = {n: missing(at, n, "--handed-over" in sys.argv) for n in sys.argv[2:] if not n.startswith("--")}
    pathlib.Path(sys.argv[1]).write_text(json.dumps(got, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    os._exit(0)
