"""Issue, fact, counterexample and citation retrieval over the dated doctrine index."""

from collections import defaultdict
import re
from .exam_multisearch import MultiSearch, grams, merge, search_form
from .exam_adversarial import reverse_query, EXCEPTION
from .exam_modality import standard
from .exam_elements import elements
from .exam_live import digest
from .exam_doctrine import FACT
from .exam_refutation import assess


def facts(text):
    return " ".join(
        part
        for part in re.split("경우|때에|이라면|였으나|었으나|있으나|한후", standard(text))[:-1]
        if len(part) >= 4
    )


def topic(stem):
    return standard(stem.partition("?")[0])[:90]


def overlap(a, b):
    return len(a & b) / max(1, len(a))


class BalancedSearch:
    def __init__(self, index, lineage, block=()):
        self.index = index
        self.ms = MultiSearch(index.asof.engine)
        self.allowed = set(index.units) - lineage.hold
        self.allowed = {k for k in self.allowed if index.units[k].ref not in block}
        self.by_kind = {t: set() for t in ("law", "case")}
        self.provisos = set()
        self.links = defaultdict(set)
        sources = defaultdict(set)
        for k in sorted(self.allowed):
            u = index.units[k]
            if u.day > index.day or u.ref in index.asof.engine.changed:
                raise ValueError("out of date")
            self.by_kind["case" if u.case else "law"].add(k)
            if EXCEPTION.search(standard(u.text)):
                self.provisos.add(k)
            sources[u.source].add(k)
        for edge in sorted(lineage.edges):
            if edge.relation not in ("statute_lookup", "cites", "mentions", "repeated"):
                continue
            targets = (
                [edge.target] if edge.target in self.allowed else index.by_ref.get(edge.target, ())
            )
            for root in sources.get(edge.source, [edge.source]):
                self.links[root].update(set(targets) & self.allowed)

    def channels(self, stem, text, passage):
        form = search_form(text)
        base = self.ms.channels(text)
        out = {name: [k for k in ids if k in self.allowed] for name, ids in base.items()}
        out["topic"] = self.ms.rank(topic(stem) + " " + form[:54], 8, self.allowed)
        out["facts"] = self.ms.rank(facts(text) + " " + standard(passage), 8, self.allowed)
        out["counter"] = self.ms.rank(reverse_query(text), 8, self.allowed)
        out["exception"] = self.ms.rank(form, 6, self.provisos)
        for name, pool in self.by_kind.items():
            out[name] = self.ms.rank(form, 7, pool)
        linked = {
            k
            for name in ("case", "law", "reference")
            for root in out.get(name, [])[:3]
            for k in self.links.get(root, ())
        }
        out["linked"] = self.ms.rank(form, 6, linked)
        return out

    def extract(self, k, query):
        u = self.index.units[k]
        # Never split a statute, its list or an attached proviso.
        if len(u.text) <= 245:
            return 0, len(u.text)
        if not u.case:
            return
        spans = []
        for entry in self.index.entries[k]:
            if entry.span.kind != "principle":
                continue
            t = self.index.verify(k, entry)
            if len(t) <= 245 and not FACT.search(standard(t)):
                spans.append(
                    (-overlap(query, grams(search_form(t))), entry.span.start, entry.span.end)
                )
        if spans:
            return min(spans)[1:]

    def search(self, stem, text, passage=""):
        channels = self.channels(stem, text, passage)
        q = grams(search_form(text))
        frame = elements(text)
        result = []
        for h in merge(channels, 42):
            k = h["id"]
            u = self.index.units[k]
            interval = self.extract(k, q)
            if not interval:
                continue
            a, b = interval
            source = u.text[a:b]
            body = grams(search_form(source))
            cover = overlap(q, body)
            if cover < 0.095 or len(q & body) < 3:
                continue
            diff = elements(source).differences(frame)
            mismatch = [
                t
                for t in ("actors", "timing", "quantities", "procedure")
                if diff.get(t) == "changed"
            ]
            complete = a == 0 and b == len(u.text)
            scale = (0.80 if u.status == "discovery" else 1) * (0.82 if not complete else 1)
            score = (
                scale
                * (
                    0.69 * cover
                    + 0.14 * overlap(body, q)
                    + 0.12 * min(1, len(h["channels"]) / 5)
                    + 0.05 * overlap(q, grams(search_form(u.title)))
                )
                / (1 + 0.15 * len(mismatch))
            )
            result.append(
                dict(
                    h,
                    kind="case" if u.case else "law",
                    start=a,
                    end=b,
                    score=round(score, 6),
                    coverage=round(cover, 6),
                    mismatch=mismatch,
                    tier=u.status,
                    complete=complete,
                    source=digest([u.ref, u.day, u.text]),
                    excerpt=digest(source),
                    contrary=complete and assess(source, text).value is False,
                )
            )
        result.sort(key=lambda h: (-h["score"], h["id"]))
        chosen = {}
        for h in result:
            for tag in [h["kind"]] + (
                ["adverse"] if h["contrary"] or "exception" in h["channels"] else []
            ):
                chosen.setdefault(tag, h)
        return dict(
            channels={k: len(v) for k, v in channels.items()}, ranking=result[:8], selected=chosen
        )

    def resolve(self, h):
        k = h["id"]
        u = self.index.units[k]
        if (
            k not in self.allowed
            or u != self.index.asof.engine.sources.get(k)
            or u.ref in self.index.asof.engine.changed
            or u.day > self.index.day
            or digest([u.ref, u.day, u.text]) != h["source"]
        ):
            raise ValueError("stale candidate")
        text = u.text[h["start"] : h["end"]]
        if not 0 <= h["start"] < h["end"] <= len(u.text) or digest(text) != h["excerpt"]:
            raise ValueError("different source range")
        return text
