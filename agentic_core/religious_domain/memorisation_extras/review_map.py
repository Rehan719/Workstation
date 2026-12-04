"""THE MAP OF A LEARNER'S OWN REVIEWS (W1908; P6.4 clause 1).

A count, by surah and by mushaf page, of the reviews the learner recorded themselves (POST /api/v1/qep/hifz/review keeps
each as a session of the learner's own record, the last of them kept). It counts; it does not judge:
- every answer says, in one sentence, that it is a count of the learner's reviews and not a hifz certification;
- nothing about how well is read or said: a session's quality, interval and ease are never read here, and no figure
  other than a count of recorded reviews is computed;
- only the record handed in is read: the route resolves whose record it is (the signed-in caller's own) before this
  runs, and no other learner's record is opened here;
- a verse's page is the source's own page number from the metadata fetched with that verse (the register row that
  page numbering comes from is cited, its layout NOT VERIFIED, as every practice answer says); a review whose verse's
  page was not in what was fetched is counted under "page not known", never guessed.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, Optional

NOT_A_CERTIFICATION = ("A count of your reviews, not a hifz certification: it counts the reviews you recorded "
                       "yourself and says nothing about how well you know any verse.")
_REF = re.compile(r"(\d{1,3}):(\d{1,3})")


def review_map(record: Any, page_of: Callable[[int, int], Optional[int]], kept: int) -> Dict[str, Any]:
    """Counts of the recorded reviews in this one record, by surah and by page."""
    sessions = [s for s in ((record or {}).get("sessions") or []) if isinstance(s, dict)]
    by_surah: Dict[int, int] = {}
    by_page: Dict[int, int] = {}
    counted = no_page = 0
    for s in sessions:
        m = _REF.fullmatch(str(s.get("ayah_ref") or ""))
        if not m or not 1 <= int(m.group(1)) <= 114:
            continue
        surah, ayah = int(m.group(1)), int(m.group(2))
        counted += 1
        by_surah[surah] = by_surah.get(surah, 0) + 1
        page = page_of(surah, ayah)
        if isinstance(page, int) and 1 <= page <= 604:
            by_page[page] = by_page.get(page, 0) + 1
        else:
            no_page += 1
    return {
        "said": NOT_A_CERTIFICATION,
        "reviews_counted": counted,
        "by_surah": [{"surah": k, "reviews": v} for k, v in sorted(by_surah.items())],
        "by_page": [{"page": k, "reviews": v} for k, v in sorted(by_page.items())],
        "page_not_known": no_page,
        "counts_basis": (f"each review you recorded is counted once, under its verse's surah and page; your record keeps "
                         f"your last {kept} reviews, so an earlier one is not in this count. Nothing about how a "
                         f"review went is read or shown."),
    }
