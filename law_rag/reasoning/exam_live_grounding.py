"""Select whole, dated authority units for a short second look, never an answer key."""

from collections import Counter
import re
from .exam_auto import normal
from .exam_ranker import AuthoritySignals
from .exam_live import digest, prompt


class Grounding(AuthoritySignals):
    def __init__(self, engine):
        super().__init__(engine)
        self.sources = engine.sources
        self.cutoff = engine.day

    def nearest(self, body, rejected=None):
        value = normal(body)
        if rejected is None:
            rejected = set()
        if len(value) < 18:
            rejected.add("short")
            return
        grams = sorted({value[i : i + 4] for i in range(len(value) - 3)})
        scores = Counter(k for gram in grams for k in self.postings.get(gram, ()))
        if not scores:
            rejected.add("no_overlap")
        for key, n in scores.most_common(8):
            unit = self.sources[key]
            if n < 6 or n / len(grams) < 0.35:
                if not rejected:
                    rejected.add("below_threshold")
                break
            if (
                unit.day > self.cutoff
                or len(unit.text) > 320
                or re.search("반대의견|별개의견|<\\|", unit.text)
            ):
                rejected.add(
                    "date"
                    if unit.day > self.cutoff
                    else "long_unit" if len(unit.text) > 320 else "unsafe"
                )
                continue
            yield (round(n / len(grams), 6), key)

    def search(self, row):
        return self.diagnose(row)["hits"]

    def diagnose(self, row):
        ranked = {}
        attempts = []
        for option in row[1:]:
            rejected = set()
            match = next(self.nearest(option, rejected), None)
            attempts.append(dict(candidate=match[1] if match else None, rejected=sorted(rejected)))
            if match:
                score, key = match
                ranked[key] = max(score, ranked.get(key, 0))
        # Never truncate a qualification. Include units in stable citation order.
        hits = []
        size = 0
        for key in sorted(ranked, key=lambda k: (-ranked[k], k)):
            u = self.sources[key]
            if size + len(u.text) > 480:
                continue
            hits.append(dict(id=key, day=u.day, ref=u.ref, hash=digest(u.text), score=ranked[key]))
            size += len(u.text)
        chosen = {hit["id"] for hit in hits}
        for entry in attempts:
            key = entry["candidate"]
            entry["status"] = "hit" if key in chosen else "budget" if key else "miss"
        return dict(hits=sorted(hits, key=lambda h: h["id"]), options=attempts)

    def render(self, row, hits):
        if not hits or self.search(row) != hits:
            raise ValueError("missing or changed evidence")
        citations = "\n".join(f"[{h['ref']}] {self.sources[h['id']].text}" for h in hits)
        stem = (
            f"{self.cutoff} 기준 검색 자료입니다. 관련된 부분만 참고하고 예외와 적용 범위를 확인하세요.\n"
            f"{citations}\n\n문제\n" + row[0]
        )
        return prompt([stem, *row[1:]])
