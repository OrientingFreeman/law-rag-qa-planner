"""Bounded multi-issue lookup. Never infer a proposition from a rank or citation."""

from types import SimpleNamespace
import re
from .exam_multisearch import MultiSearch, search_form, grams, merge
from .exam_issue_search import ROUTES
from .exam_modality import standard, predicate
from .exam_elements import elements
from .exam_adversarial import reverse_query
from .exam_live import digest

LIMITS = dict(issues=5, rounds=2, first=24, retry=16, keep=12, chars=220)
PARTS = re.compile(
    r"[,，;]|(?:\s+)(?:또는|그리고|그러나|다만|및|반면)\s+|(?<=경우에는)|(?<=때에는)|(?<=하였으나)"
)
TOPICS = {
    "영장": "영장주의",
    "전자정보": "정보저장매체",
    "휴대전화": "전자정보",
    "압수": "압수수색",
    "별건": "관련성",
    "증거능력": "증거배제",
    "위법": "위법수집증거",
    "전문증거": "전문법칙",
}


def decompose(text, stem=""):
    if not text.strip():
        raise ValueError("empty claim")
    norm = standard(text)
    f = elements(text)
    context = standard(stem.partition("?")[0])[:60]
    topics = {
        tag: refs.split()
        for tag, terms, refs in ROUTES
        if any(word in norm + context for word in terms.split())
    }
    for term, tag in TOPICS.items():
        if term in norm:
            topics.setdefault(tag, [])
    if "영장없이" in norm and "압수" in norm:
        topics.setdefault("무영장압수", ["216", "217", "218"])
    if "별건" in norm and ("압수" in norm or "전자정보" in norm):
        topics.setdefault("별건영장", ["215", "106"])
    bodies = list(dict.fromkeys(search_form(x) for x in PARTS.split(text) if len(standard(x)) >= 6))
    terms = " ".join(f.actors + f.actions + f.objects + f.procedure + f.quantities)
    return dict(
        issues=sorted(topics),
        references=sorted({r for refs in topics.values() for r in refs}),
        parts=sorted(bodies, key=lambda x: (-len(x), x))[: LIMITS["issues"]],
        slots=terms,
        context=context,
        opposite=reverse_query(text),
        effect=predicate(text).mode,
    )


def share(q, b):
    return len(q & b) / max(1, len(q))


def distinct(order, units, limit):
    refs = set()
    result = []
    for k in order:
        ref = units[k].ref
        if ref not in refs:
            refs.add(ref)
            result.append(k)
            if len(result) == limit:
                break
    return result


class IssueSearch:
    def __init__(self, units, day, links=None):
        self.units = units
        self.day = day
        if any(k != u.key or not u.day or u.day > day for k, u in units.items()):
            raise ValueError("unbound source or date")
        self.index = MultiSearch(SimpleNamespace(sources=units, day=day, changed=set()))
        self.links = links or {}
        self.grams = {k: grams(search_form(u.text)) for k, u in units.items()}
        self.frame = {}

    def search(self, text, stem="", prior=(), allow_refs=True):
        spec = decompose(text, stem)
        q = search_form(text)
        f = elements(text)
        g = grams(q)
        channels = {"full": self.index.rank(q, 18), "prior": list(prior)[:12]}
        for i, part in enumerate(spec["parts"]):
            if part != q:
                channels[f"clause{i}"] = self.index.rank(part, 6)
        if allow_refs:
            pool = {k for ref in spec["references"] for k in self.index.refs.get(ref, ())}
            channels["references"] = self.index.rank(q, 6, pool)
        if any(k not in self.units for k in channels["prior"]):
            raise ValueError("unavailable prior")
        if spec["slots"]:
            channels["slots"] = self.index.rank(standard(spec["slots"]), 6)
        first = merge(channels, LIMITS["first"])
        cache = {}

        def rank(keys):
            result = []
            for k in keys:
                if k not in cache:
                    u = self.units[k]
                    if k not in self.frame:
                        self.frame[k] = elements(u.text)
                    frame = self.frame[k]
                    diff = f.differences(frame)
                    axes = ("actors", "timing", "procedure", "quantities", "objects")
                    mismatch = [x for x in axes if diff.get(x) == "changed"]
                    match = sum(diff.get(x) == "same" for x in axes)
                    body = self.grams[k]
                    quality = (
                        0.72 * share(g, body)
                        + 0.17 * share(body, g)
                        + 0.065 * share(g, grams(standard(u.title)))
                        + 0.025 * min(2, match)
                        + 0.035 * int(bool(f.mode) and f.mode == frame.mode)
                    )
                    quality /= 1 + 0.13 * len(mismatch)
                    cache[k] = dict(
                        id=k,
                        quality=round(quality, 7),
                        mismatch=mismatch,
                        coverage=round(share(g, body), 7),
                        day=u.day,
                        source=digest([u.ref, u.day, u.text]),
                    )
                h = cache[k]
                bonus = sum(1 / (14 + ids.index(k)) for ids in channels.values() if k in ids)
                result.append(dict(h, score=round(h["quality"] + 0.24 * bonus, 7)))
            return sorted(result, key=lambda x: (-x["score"], x["id"]))

        ids = [h["id"] for h in first]
        initial = rank(ids)
        retries = []
        for attempt in range(LIMITS["rounds"]):
            current = rank(ids)
            top = current[:3]
            covered = set().union(*(self.grams[h["id"]] for h in top))
            missing = sorted(g - covered, key=lambda t: (len(self.index.postings.get(t, ())), t))
            if top and top[0]["coverage"] >= 0.85 and not top[0]["mismatch"] and not missing:
                break
            if not attempt:
                extra = " ".join(missing[:24]) or spec["opposite"]
                tags = {
                    "missing": self.index.rank(extra, 8),
                    "reverse": self.index.rank(spec["opposite"], 8),
                }
            else:
                neighbors = {
                    n for h in current[:6] for n in self.links.get(h["id"], ()) if n in self.units
                }
                tags = {
                    "link": self.index.rank(q, 6, neighbors),
                    "topic": self.index.rank(
                        " ".join(spec["issues"] + [spec["context"], q[-38:]]), 8
                    ),
                }
            fresh = [h["id"] for h in merge(tags, LIMITS["retry"]) if h["id"] not in ids]
            channels.update(tags)
            ids.extend(fresh)
            retries.append(dict(uncovered=len(missing), added=len(fresh)))
        return dict(
            issues=spec["issues"],
            parts=[digest(p) for p in spec["parts"]],
            retries=retries,
            initial=initial[: LIMITS["keep"]],
            ranking=rank(ids)[: LIMITS["keep"]],
            examined=len(ids),
            channels={k: len(v) for k, v in channels.items()},
        )
