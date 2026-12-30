"""Unresolved-only expansion. Similarity affects review order, never truth."""

from collections import Counter, defaultdict
from .doctrine_frames import extract, verify, readings, common_principles
from .doctrine_projection import examination, identity_split, restatements
from .doctrine_topics import Topics
from .doctrine_lineage import bench
from .exam_doctrine import article_refs
from .exam_live import digest
from .joint_relations import compare, eligible, VERDICTS
from .joint_meaning import normalize
from .joint_atoms import split


def grams(s):
    return {s[i : i + 4] for i in range(len(s) - 3)}


def flip(s):
    for a, b in (
        ("할수있다", "할수없다"),
        ("해야한다", "할의무가없다"),
        ("에해당한다", "에해당하지않는다"),
        ("필요가없다", "필요가있다"),
    ):
        for x, y in ((a, b), (b, a)):
            if s.endswith(x):
                return s[: -len(x)] + y


def control(text, test):
    """A polarity change must not preserve the result."""
    answer = test(text)
    if not answer:
        return
    other = flip(text)
    if other:
        opposite = test(other)
        if opposite and opposite[0] == answer[0]:
            return
    return answer


class Expansion:
    def __init__(self, timeline, graph):
        if graph.day != timeline.day:
            raise ValueError("mismatched cutoff")
        self.time = timeline
        self.laws = {
            k: u for k, u in graph.units.items() if k.startswith("cpa.") and graph.authorized(k)
        }
        self.topics = Topics(timeline, self.laws)
        self.registry = {}
        self.terms = defaultdict(set)
        self.by_article = defaultdict(set)
        self.by_core = defaultdict(set)
        self.items = defaultdict(list)
        self.tails = defaultdict(list)
        self.direct = defaultdict(set)
        for k, d in sorted(timeline.docs.items()):
            if d["ref"] in timeline.held or bench(d) == "plenary":
                continue
            for x in extract(k, d):
                self.items[k].append(x)
                if x.standalone and (m := normalize(x.text)):
                    self.by_core[m.core].add(k)
            for tail, key, trace in restatements(k, d, self.laws):
                self.tails[k].append((tail, key, trace))
                self.direct[tail].add(k)
            if k not in self.items and k not in self.tails:
                continue
            for token in grams(readings(d["summary"])):
                self.terms[token].add(k)
            for ref, _ in article_refs(d["articles"] + " " + d["summary"]):
                self.by_article[ref].add(k)
        allitems = [x for group in self.items.values() for x in group]
        self.common = common_principles(allitems)
        self.stats = dict(
            timeline.stats(),
            sentences=len(allitems),
            standalone=sum(x.standalone for x in allitems),
            common=len(self.common),
            tails=sum(map(len, self.tails.values())),
            topics=len(self.topics.tree),
            catalog=digest([x.trace() for x in allitems]),
        )

    def candidates(self, raw, hints):
        s = readings(raw)
        seed = {k.split(".")[0] for k in hints} & self.time.docs.keys()
        near = seed.union(*(self.time.neighbors[k] for k in seed))
        info = self.topics.lookup(raw)
        refs = {r for r, _ in article_refs(raw)}
        refs.update(k.split(".")[1] for k in hints + info["targets"] if k.startswith("cpa."))
        linked = near.union(info["targets"], *(self.by_article[r] for r in refs))
        counts = Counter(k for word in grams(s) for k in self.terms.get(word, ()))
        order = sorted(counts, key=lambda k: (-counts[k], k))
        more = set(order[:30]) | self.direct.get(s, set())
        if m := normalize(s):
            more.update(self.by_core.get(m.core, ()))
        # Exhaustive retrieval for the two closed event grammars, including dissenting matches.
        for token in ("간이공판", "공소장변"):
            if token in s:
                more.update(self.terms.get(token, ()))
        stages = [seed, near, linked, linked | more]
        active = self.items.keys() | self.tails.keys()
        return [keys & active for keys in stages], info

    def paths(self, k, raw):
        d = self.time.docs[k]
        s = readings(raw)
        groups = defaultdict(list)

        def path(method, result, anchors, traces):
            if not result or not anchors:
                return
            bridges = []
            for key in sorted(anchors):
                law = self.laws.get(key)
                edge = self.time.bridge(k, key)
                if (
                    not law
                    or not edge
                    or edge["hash"] != digest(law.text)
                    or law.source != edge["editions"][-1][0]
                ):
                    return
                bridges.append(edge)
                traces.append(law.trace())
            return dict(
                method=method,
                truth=result[0],
                claim_hash=digest(raw),
                scope=result[1],
                trace=traces,
                ids=[x["id"] for x in traces],
                hashes=[x["hash"] for x in traces],
                bridges=bridges,
            )

        for x in self.items.get(k, ()):
            groups[x.key.split("#")[0]].append(x)
            if not x.standalone:
                continue
            if ("286-2", "") in article_refs(d["articles"]) and "간이공판" in s:
                result = control(s, lambda z: examination(x, z))
                if result:
                    yield path("ordered_examination", result, ["cpa.286-2.0"], [verify(x, d)])
            if not x.authority or split(raw) or not eligible(x.text) or not eligible(raw):
                continue
            keys = {f"cpa.{ref}.{p or '0'}" for ref, p in x.authority}

            def match(z):
                r = compare(x.text, z)
                if r in VERDICTS:
                    return VERDICTS[r], dict(relation=r, guards=x.guards, limits=x.exceptions)

            result = control(s, match)
            if result:
                yield path("whole_principle", result, keys, [verify(x, d)])
        if ("298", "") in article_refs(d["articles"]) and "공소장변경" in s:
            for group in groups.values():
                result = control(s, lambda z: identity_split(group, z))
                if result:
                    yield path(
                        "intervening_judgment", result, ["cpa.298.1"], [verify(x, d) for x in group]
                    )
        for tail, key, trace in self.tails.get(k, ()):
            if s == tail and (tail, key, trace) in restatements(k, d, self.laws):
                yield path(
                    "statutory_consequences",
                    (True, dict(parts=[True, True], op="and")),
                    [key],
                    [trace],
                )

    def propose(self, raw, hints):
        stages, info = self.candidates(raw, hints)
        results = {k: [p for p in self.paths(k, raw) if p] for k in sorted(stages[-1])}
        paths = [[p for k in sorted(keys) for p in results[k]] for keys in stages]
        # Validate the full competing set first. Keep conflicts in the audit, never
        # export them for reuse. The registry is not queried by later exam claims.
        for path in paths[-1]:
            self.verify(raw, path)
        entries = []
        if len({p["truth"] for p in paths[-1]}) == 1:
            for p in paths[-1]:
                rule = dict(
                    method=p["method"],
                    sources=p["trace"],
                    bridges=p["bridges"],
                    as_of=self.time.day,
                )
                key = digest(rule)
                entries.append(key)
                self.registry[key] = rule
        return paths, dict(
            query=digest(raw),
            topics=info,
            sources=[sorted(a) for a in stages],
            rejected=[k for k, v in results.items() if not v],
            registered=entries,
        )

    def verify(self, raw, path):
        k = path["trace"][0]["source"]
        if k not in self.time.docs or not any(
            digest(p) == digest(path) for p in self.paths(k, raw) if p
        ):
            raise ValueError("detached expansion")
