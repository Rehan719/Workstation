import logging
import re
from typing import Dict, Any, List
from datetime import datetime

logger = logging.getLogger(__name__)

_ARABIC = re.compile(r"[؀-ۿ]")


class TajwidCoach:
    """Written-recall comparison against an authoritative ayah text — TEXT ONLY.

    W439 honesty rewrite. The old class claimed "real-time recitation analysis with feedback on
    makharij, sifat, and ahkam" over "10 Qira'at", and "emulated phoneme-level pitch contour
    extraction". None of that existed: it Levenshtein-compared the Arabic reference against
    WHATEVER STRING arrived (the API passed English educator notes, or the literal default
    "No audio — text-based analysis only."), then reported the garbage ratio as recitation
    "accuracy" with a HARDCODED confidence of 0.95 and a "makharij" verdict a text diff cannot
    make. A fabricated judgement about someone's recitation of the Qur'an is the repo's W403
    "false witness" case — the exact thing the frontend was already scrubbed of.

    What a text engine can honestly do, it now does: compare the learner's TYPED Arabic
    recollection with the authoritative text (real normalised Levenshtein), and report which
    madd/ghunnah MARKERS present in the reference are missing from the written attempt — a
    memorisation aid about the WRITTEN text. It refuses non-Arabic input instead of scoring it,
    and it makes no claim about pronunciation, articulation, or recitation. Two riwayah rule-sets
    are configured (Hafs, Warsh) — two, not "10 Qira'at".
    """

    def __init__(self, qiraat: str = "Hafs"):
        self.qiraat_rules = self._load_qiraat_rules()
        # W439 audit catch: an unknown riwayah used to be accepted silently and echoed in the
        # payload as if a qiraat-aware comparison ran; unconfigured values fall back, disclosed.
        self.qiraat = qiraat if qiraat in self.qiraat_rules else "Hafs"
        self.qiraat_fallback = qiraat if qiraat not in self.qiraat_rules else None

    def _load_qiraat_rules(self) -> Dict[str, Any]:
        """Rule-marker sets for the CONFIGURED riwayat (two exist; nothing claims more)."""
        return {
            "Hafs": {"madd_length": [2, 4, 5], "ghunnah_active": True},
            "Warsh": {"madd_length": [2, 6], "taghlib_lam": True},
        }

    def compare_written_recall(self, reference_text: Any, recited_text: Any) -> Dict[str, Any]:
        """Compare a typed Arabic recollection against the authoritative reference text."""
        if isinstance(reference_text, bytes):
            reference_text = reference_text.decode("utf-8", errors="ignore")
        if isinstance(recited_text, bytes):
            recited_text = recited_text.decode("utf-8", errors="ignore")
        reference_text = (reference_text or "").strip()
        recited_text = (recited_text or "").strip()

        if not reference_text or not _ARABIC.search(reference_text):
            return {"comparable": False,
                    "reason": "the reference text is empty or not Arabic — nothing to compare against"}
        if not recited_text or not _ARABIC.search(recited_text):
            return {"comparable": False,
                    "reason": ("the written attempt is empty or contains no Arabic — the old code "
                               "scored whatever string arrived; nothing is scored that cannot be "
                               "compared")}

        # W617 (FU-478, M2 v8 R1.3) — THE FIGURE A LEARNER SEES COMPARES LETTERS. The single figure compared
        # every character, so a word-perfect recall typed the way Arabic is normally typed (no harakat) scored
        # 49% against the Uthmani text: its diacritics, Quranic annotation marks and the alif wasla (ٱ) a
        # keyboard does not produce all counted as errors, and "normalised" in the label suggested otherwise.
        # Both figures are now reported, each saying what it compares; the letters figure leads.
        similarity = self._levenshtein_similarity(self._letters_only(reference_text),
                                                  self._letters_only(recited_text))
        exact_similarity = self._levenshtein_similarity(reference_text, recited_text)
        _attempt_marked = any(self._is_mark(ch) for ch in recited_text)
        missing_markers = (self._missing_rule_markers(reference_text, recited_text) if _attempt_marked else [])

        result = {
            "comparable": True,
            "qiraat": self.qiraat,
            **({"qiraat_note": f"requested riwayah {self.qiraat_fallback!r} is not configured - "
                               f"compared using the Hafs marker set"}
               if self.qiraat_fallback else {}),
            "text_similarity": round(similarity, 4),
            "similarity_basis": ("LETTERS ONLY: Levenshtein similarity after removing harakat, Quranic "
                                 "annotation marks and tatweel and reading the alif wasla as alif, so a recall "
                                 "typed without diacritics is not marked down for them — a WRITTEN-recall "
                                 "measure only"),
            "exact_similarity": round(exact_similarity, 4),
            "exact_similarity_basis": ("EVERY CHARACTER, diacritics and Uthmani marks included — a keyboard "
                                       "cannot type several of them, so this figure is low for a correct recall "
                                       "typed in ordinary Arabic"),
            "missing_rule_markers": missing_markers,
            "markers_basis": (("madd/ghunnah character sequences present in the reference but "
                               "absent from the written attempt — an aid for memorising the "
                               "written text, not a judgement of pronunciation") if _attempt_marked else
                              ("NOT COMPARED: the attempt carries no harakat, so a mark sequence cannot be "
                               "found in it either way, and listing every one as absent would be noise")),
            "scope": ("TEXT comparison only. This says NOTHING about recitation, pronunciation, "
                      "makharij, or sifat — assessing those requires hearing the recitation, and "
                      "no phonetic model is provisioned."),
            "timestamp": datetime.now().isoformat(),
        }
        #  W1723 (FU-1960) - decision 10 (2026-11-22): the figure is shown at the check and never stored, and the
        #  process log is kept, so the line says a check was made and keeps no figure
        logger.info("TajwidCoach: a written recall was compared; its figures went to the caller only")
        return result

    @staticmethod
    def _is_mark(ch: str) -> bool:
        o = ord(ch)
        return (0x064B <= o <= 0x065F) or o == 0x0670 or (0x06D6 <= o <= 0x06ED) or o == 0x0640

    @classmethod
    def _letters_only(cls, s: str) -> str:
        """The letters of a text: marks removed, alif wasla read as alif, whitespace collapsed."""
        out = "".join(("\u0627" if ch == "\u0671" else ch) for ch in str(s or "") if not cls._is_mark(ch))
        return " ".join(out.split())

    def _levenshtein_similarity(self, ref: str, usr: str) -> float:
        """Real normalised Levenshtein similarity (1.0 = identical)."""
        ref_n, usr_n = ref.strip(), usr.strip()
        if ref_n == usr_n:
            return 1.0
        rows, cols = len(ref_n) + 1, len(usr_n) + 1
        dist = [[0] * cols for _ in range(rows)]
        for i in range(1, rows):
            dist[i][0] = i
        for j in range(1, cols):
            dist[0][j] = j
        for col in range(1, cols):
            for row in range(1, rows):
                cost = 0 if ref_n[row - 1] == usr_n[col - 1] else 1
                dist[row][col] = min(dist[row - 1][col] + 1, dist[row][col - 1] + 1,
                                     dist[row - 1][col - 1] + cost)
        return 1.0 - (dist[rows - 1][cols - 1] / max(len(ref_n), len(usr_n)))

    def _missing_rule_markers(self, ref: str, usr: str) -> List[str]:
        """Rule-relevant character sequences present in the reference but absent in the attempt."""
        missing = []
        madd_chars = {"َا": "madd (fatha+alif)", "ُو": "madd (damma+waw)",
                      "ِي": "madd (kasra+ya)"}
        for seq, label in madd_chars.items():
            if seq in ref and seq not in usr:
                missing.append(f"{label} sequence present in reference, absent in attempt")
        # W439 audit catch: the old check required " نْ " with surrounding SPACES — a standalone
        # token that never occurs in real Quran text, so the marker could never fire (a blind
        # instrument). Nun-sukun occurs mid-word and word-final; match it bare.
        if self.qiraat == "Hafs" and "نْ" in ref and "نْ" not in usr:
            missing.append("sakin nun (ghunnah context) present in reference, absent in attempt")
        return missing
