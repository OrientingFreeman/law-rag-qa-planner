"""386. Rank dated sections, including issue-only records, without scoring truth."""

from collections import defaultdict, Counter
from dataclasses import dataclass
import re
from .align304_sections import restore
from .route372_rank import provisions
from .route372_terms import TERMS, NAMES
from .match366_frame import digest, surface

# Normalization here is deliberately lossy. Never pass this form to a proof.
ENDING = re.compile(
    r"(?:할수(?:있|없)다|허용(?:된다|되지(?:않는다|아니한다))|위법(?:하다|하지않다)|효력이(?:있|없)다|여부|유무)$"
)
STATUS = re.compile(r"\((?:적극|소극|한정적극|한정소극)\)$")


def shingles(raw):
    s = STATUS.sub("", surface(raw))
    s = TERMS.sub(lambda m: NAMES[m[0]], ENDING.sub("", s))
    s = re.sub("[^가-힣0-9]", "", s)
    return {s[i : i + 4] for i in range(len(s) - 3)}


@dataclass(frozen=True)
class Hit:
    key: str
    lane: str
    number: int
    stamp: str
    score: int
    legacy: bool


class Sections:
    def __init__(self, index):
        self.rows = []
        self.postings = defaultdict(list)
        for key, row in provisions(index):
            self.add(key, "law", 0, row["text"])
        for source in (index.book.tl.docs, index.supplement.docs):
            for key, d in source.items():
                if d["day"] > index.book.day:
                    raise ValueError("future judgment")
                for lane in ("summary", "issue"):
                    for item in restore(d[lane]).items:
                        self.add(key, lane, item.number, item.raw)

    def add(self, key, lane, number, raw):
        words = shingles(raw)
        for w in words:
            self.postings[w].append(len(self.rows))
        self.rows.append((key, lane, number, digest(raw), len(words)))

    def rank(self, text, legacy):
        words = shingles(text)
        shared = Counter(i for w in words for i in self.postings.get(w, ()))
        best = {}
        for i, n in shared.items():
            # At least four different shared 4-grams and 20% query coverage.
            if n < 4 or 5 * n < len(words):
                continue
            key, lane, num, stamp, size = self.rows[i]
            score = 10000 * n // len(words) + 10000 * n // (len(words) + size)
            hit = Hit(key, lane, num, stamp, score, key in legacy)
            order = (-score, lane != "summary", num, stamp)
            if key not in best or order < best[key][0]:
                best[key] = (order, hit)
        # Keep every qualifying legacy hit for the coverage comparison.
        return tuple(
            sorted((v[1] for v in best.values()), key=lambda h: (-h.score, h.key))
        )
