"""321. Only intact, date-bound legal sources may license a canonical comparison."""

from collections import defaultdict, Counter
from dataclasses import dataclass
import re
from .exam_live import digest
from .auto298_apply import Automatic
from .integrated274_core import Query
from .integrated274_proof import validate
from .meaning_norm import proof
from .syntax322_standard import analyze

DEPENDENT = re.compile(
    r"다만|각호|각항|전항|제[0-9]+(?:조|항|호)|전조|다음|경과조치|삭제|단서|준용|특례|위경우|그밖|이경우|이법|앞의|[①-⑳]"
)


@dataclass(frozen=True)
class Source:
    raw: str
    reading: object
    units: list
    stamp: str


def usable(row):
    return (
        row
        and not any(row.get(k) for k in ("caution", "items", "transition"))
        and not DEPENDENT.search("".join(row["text"].split()))
    )


class StandardIndex:
    def __init__(self, linked, reverse=False):
        self.book = linked.book
        self.index = defaultdict(list)
        self.counts = Counter()
        self.linked = linked
        b = self.book
        for key, row in sorted(b.current["rows"].items(), reverse=reverse):
            if not key.startswith("cpa.") or not usable(row):
                continue
            unit = b.law(key[4:], r".+")
            if unit and unit["hash"] == digest(row["text"]):
                self.add(row["text"], [unit], "law")
        for bucket in linked.index.values():
            for p, r, units in bucket:
                if p.tail:
                    continue
                raw = b.tl.docs[r.key]["body"][r.start : r.end]
                if digest(raw) != r.raw_hash:
                    raise ValueError("changed holding")
                self.add(raw, units, "holding")
        for group in self.index.values():
            group.sort(key=lambda e: e.stamp)
        self.manifest = digest(
            [linked.manifest, sorted(e.stamp for g in self.index.values() for e in g)]
        )

    def add(self, raw, units, kind):
        reading, state = analyze(Query(raw, self.book.day), source=True)
        self.counts[kind + "_" + state] += 1
        if state != "ready":
            return
        stamp = digest([raw, reading.trace(), units])
        self.index[reading.key].append(Source(raw, reading, units, stamp))

    def validate_source(self, entry):
        if entry.stamp != digest([entry.raw, entry.reading.trace(), entry.units]):
            raise ValueError("modified evidence")
        for u in entry.units:
            if "document" in u:
                if digest(self.book.tl.docs[u["id"]]) != u["document"]:
                    raise ValueError("modified holding")
            elif u["id"].startswith("cpa."):
                row = self.book.current["rows"].get(u["id"])
                if not row or digest(row["text"]) != u["hash"]:
                    raise ValueError("modified statute")
                if len(entry.units) == 1 and (
                    not usable(row) or self.book.law(u["id"][4:], r".+") != u
                ):
                    raise ValueError("different version")

    def compare(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("wrong cutoff or empty query")
        parsed, state = analyze(q)
        if state != "ready":
            return [], state
        matches = self.index.get(parsed.key, ())
        if not matches:
            return [], "no_match"
        paths = []
        for entry in matches:
            self.validate_source(entry)
            p = proof(
                q.text,
                "canonical_structure",
                parsed.sign == entry.reading.sign,
                entry.units,
                request=q.key,
                claim=parsed.trace(),
                authority=entry.reading.trace(),
                binding=entry.stamp,
            )
            validate(q, p)
            paths.append(p)
        return paths, "conflict" if len({p["truth"] for p in paths}) > 1 else "matched"

    def prove(self, q):
        prior, why = self.linked.prove(q)
        if q.topic:
            return prior, why  # category uses a distinct channel
        paths, state = self.compare(q)
        if why == "disputed":
            return [], "disputed"
        return prior + paths, ("proved" if prior or paths else state)


class SyntaxEngine(Automatic):
    """Use the same producer exclusions, conflicts and application vetoes as 316."""

    def mask(self, q, packet):
        result = super().mask(q, packet)
        if q.topic and "category" in result["paths"]:
            paths, _ = self.registry.compare(q)
            result["paths"]["category"].extend(paths)
        return result
