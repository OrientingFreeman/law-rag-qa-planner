"""413. A single role or direction mismatch withholds the new inference."""

from collections import Counter, defaultdict
from dataclasses import asdict, replace
from .gen408_index import Matcher as Previous, Union
from .gen408_search import search
from .gap390_retrieve import Hit
from .route372_rank import provisions
from .compound_sources import Join
from .compound_tree import atom
from .integrated274_proof import validate
from .integrated274_core import Query
from .match366_frame import digest
from .role414_audit import record
from .role414_conditions import read
from .role414_sources import inspect, match
from .role414_voice import modal, render


def conclude(q, f, row):
    if f != read(q.text) or len(f.effects) != 1 or row[0] != "bound":
        raise ValueError("unbound role")
    key = digest(asdict(f.effects[0]))
    j = Join(q.text, q.day, "role_" + f.kind)
    j.add(key, row[1], row[2])
    (p,) = j.conclude(atom(key))
    p.update(request=q.key, reading=f.stamp)
    validate(q, p)
    return p


class Reader:
    def __init__(self, index):
        self.index = index
        self.acts = defaultdict(list)
        for k, row in sorted(provisions(index)):
            if not modal(row["text"]):
                continue
            h = Hit(k, "law", 0, digest(row["text"]), 0, False)
            for a, _ in inspect(index, h)[1]:
                self.acts[replace(a, sign=True)].append(h)

    def analyze(self, q):
        hits = search(self.index, q)
        if q.hold or q.goal or q.topic or q.context:
            return ("scope", None, [], None), hits, []
        f = read(q.text)
        if not f:
            return (
                ("unsupported" if hits else "no_hit", None, [], None),
                hits,
                ["unparsed"] * len(hits),
            )
        (leaf,) = f.effects
        if f.kind == "modal":
            # A short passive can have no lexical hits. Recheck every
            # indexed form of either sign against its current source.
            extra = self.acts.get(replace(leaf, sign=True), ())
        else:
            extra = ()
        examined = [inspect(self.index, h) for h in hits]
        checks = [s for s, _ in examined]
        pool = [u for _, found in examined for u in found]
        for h in extra:
            pool.extend(inspect(self.index, h)[1])
        row = match(leaf, pool)
        state = row[0]
        path = None
        if state == "bound":
            path = conclude(q, f, row)
            state = "proved"
        elif not pool:
            state = "no_eligible_source" if hits else "no_hit"
        return (state, f, [row], path), hits, checks

    def evaluate(self, q):
        return self.analyze(q)[0]


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.roles = Reader(self)
        self.general = Union(self.general, self.roles)
        self.alignment = Union(self.alignment, self.roles)

    def report(self, q, previous, old, final, group):
        result, hits, checks = self.roles.analyze(q)
        controls = 0
        if result[-1]:
            for change in (
                dict(context="별건"),
                dict(goal="추가판단"),
                dict(topic="다른 주제"),
                dict(hold="보류"),
                dict(text="다만, " + q.text),
                dict(text="오직 " + q.text),
                dict(text="“" + q.text + "”"),
            ):
                if self.roles.evaluate(replace(q, **change))[-1]:
                    raise ValueError("context changed")
                controls += 1
        return record(q, previous, old, final, group, result, hits, checks, controls)


def probes(idx):
    counts = Counter()
    runs = []
    for a, hits in sorted(
        idx.roles.acts.items(), key=lambda pair: digest(asdict(pair[0]))
    ):
        facts = [item for h in hits for item, _ in inspect(idx, h)[1]]
        if len({item.sign for item in facts}) != 1:
            counts["excluded"] += 1
            continue
        counts["bindings"] += 1
        for form in ("active", "passive", "nominal"):
            for sign in (True, False):
                target = replace(a, sign=sign)
                raw = render(target, form)
                if not raw:
                    counts["not_expressible"] += 1
                    continue
                if modal(raw) != target:
                    raise ValueError("role round trip failed")
                q = Query(raw, idx.book.day)
                p = idx.roles.evaluate(q)[-1]
                if (
                    not p
                    or p["truth"] != (sign == facts[0].sign)
                    or not {h.key for h in hits} <= set(p["ids"])
                ):
                    raise ValueError("voice lost its evidence")
                counts[form] += 1
                runs.append((q.key, digest(p)))
    return dict(counts=dict(counts), fingerprint=digest(runs))
