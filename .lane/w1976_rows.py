"""W1976 (F06) part 2, the register: the leftover row's count follows the census (found by its title pattern, never by
id), and FU-2171's and FU-399's dated notes say what this round rendered or re-classed and what remains. Idempotent:
re-run after every census --write. Usage: python .lane/w1976_rows.py"""
import collections
import re
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import page_guard_census as pc  # noqa: E402
from agentic_core import plan_followups as pf  # noqa: E402

d = pc.census(ROOT)
t = d["totals"]
left = d["scan_only_no_open_clause"]
held = sorted({s for s, *_ in pc.W1976_HELD})
over = sorted(k for k, v in pc.OVERRIDES.items() if v[1].startswith("W1976"))
reg = pf.load()
rows = pf._rows(reg)
LEFT = re.compile(r"^\d+ claims about what a person sees on a page are held only by a source scan, and no open plan "
                  r"item names their test$")
carry = [r for r in rows if LEFT.match(str(r.get("title", "")))]
assert len(carry) == 1, carry
c = carry[0]
c["title"] = re.sub(r"^\d+", str(t["scan_only_no_open_clause"]), c["title"])
pages = collections.Counter(p.rsplit("/", 1)[1] for n in left for p in d["tests"][n]["pages"])
top = ", ".join(f"{p} {k}" for p, k in pages.most_common(8))
note = (f"W1976 (F06, 2026-12-05): {len(held)} of the scan-only seen claims are now held beside their scans by a "
        f"rendered test (one already in the tree, extended, or a case added to one in part 2) that reads what the page says after it settles on a captured answer "
        f"(scripts/page_guard_census.py W1976_HELD, each naming the rendered file and the test in it), and "
        f"{len(over)} are re-classed with their reasons (OVERRIDES, W1976). {t['scan_only_no_open_clause']} remain "
        f"held only by a scan (docs/PAGE_GUARD_CENSUS.json scan_only_no_open_clause; most on {top}); they land as "
        f"their own round, and this row stays open with its count until it reaches 0. Held by "
        f"test_w1976_every_scan_only_seen_claim_is_rendered_beside_its_scan_or_re_classed_with_its_reason.")
old = str(c.get("note") or "")
old = re.sub(r"\s*W1976 \(F06, 2026-12-05\):.*?(?= W\d{3,4} \(|$)", "", old, flags=re.S).strip()
c["note"] = (old + " " + note).strip()
fu = next(r for r in rows if re.match(r"^\d+ page guards are still text scans and \d+ data-testid attributes are still "
                                     r"unexercised, now that a renderer exists$", str(r.get("title", ""))))
items = collections.Counter(d["scan_only_open_item"].values())
said = ", ".join(f"{k} {v}" for k, v in sorted(items.items()))
note399 = (f"W1976 (F06, 2026-12-05): the scan-only seen claims an open item names are {t['scan_only_open_item']} on "
           f"this base ({said}), so this row stays open: they close with their items or are rendered by them. The "
           f"leftover row carries the {t['scan_only_no_open_clause']} others (it fell from 325 on this base by "
           f"{len(held)} renders and {len(over)} re-classings).")
old = str(fu.get("note") or "")
old = re.sub(r"\s*W1976 \(F06, 2026-12-05\):.*?(?= W\d{3,4} \(|$)", "", old, flags=re.S).strip()
fu["note"] = (old + " " + note399).strip()
pf.save(reg)
print(c["id"], c["title"]); print(fu["id"], note399)
