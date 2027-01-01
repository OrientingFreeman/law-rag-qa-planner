"""372. Integrate the retrieval experiment at the isolated proposition boundary."""

from dataclasses import replace
from .match366_index import Matcher as Previous
from .route372_court import Court
from .route372_rank import Ranker
from .route372_scope import Rule, parse, readings, statute, ASSERT, surface, digest
from .route372_terms import extract
from .route372_audit import classify
from .scope338_logic import conjunction


def scoped(q):
    return bool(q.hold or q.goal or q.context or q.topic)


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ranker = Ranker(self)
        self.reader = Court(self, parse)
        self.rules = {
            k: rules
            for k in sorted(self.ranker.laws)
            if (rules := tuple(readings(self, k)))
        }
        self.routed = {}

    def examine(self, q):
        if q not in self.routed:
            ranks = self.ranker.rank(q)
            paths = [] if scoped(q) else list(self.project(q, dict(ranks)))
            self.routed[q] = ranks, paths
        return self.routed[q]

    def project(self, q, shortlist):
        frame = parse(q.text)
        # Check all statutory matches and both sets of court candidates for
        # contrary proofs. Ranking must not silence a dissenting signed path.
        pool = set(shortlist) | set(self.candidates[q][1])
        keys = set(self.rules)
        if frame:
            keys.update(k for k in pool if k.startswith("p"))
        for key in sorted(keys):
            if key.startswith("p"):
                rules = [
                    Rule("whole", f, tuple(units))
                    for f, units in self.reader.inspect(key)[2]
                ]
            else:
                rules = self.rules[key]
            for rule in rules:
                values = rule.sign(q.text, frame)
                if not values:
                    continue
                for u in rule.units:
                    if u["id"].startswith("p"):
                        if digest(self.book.tl.docs[u["id"]]) != u["document"]:
                            raise ValueError("changed holding")
                    else:
                        data = statute(self, u["id"])
                        if not data or data[1] != u:
                            raise ValueError("changed statutory basis")
                parts = [("source_scope", True, rule.units)]
                parts.extend(
                    (f"effect_{i}", v, rule.units) for i, v in enumerate(values)
                )
                path = conjunction(q, "routed_" + rule.kind, parts)
                if path:
                    yield path

    def routed_paths(self, q, reduced=False):
        ranks, paths = self.examine(q)
        if reduced:
            paths = [p for p in paths if p["method"] == "routed_whole"]
        ids = dict(ranks)
        if len({p["truth"] for p in paths}) > 1:
            return paths
        return [p for p in paths if p["ids"][0] in ids]

    def audit(self, q, prior, row):
        ranks, paths = self.examine(q)
        terms = extract(q.text)
        nearest = [self.reader.nearest(terms, k) for k, _ in ranks if k.startswith("p")]
        old = set(self.candidates[q][1])
        found = {p["ids"][0] for p in paths}
        parsed = bool(parse(q.text) or ASSERT.fullmatch(surface(q.text)) or paths)
        cause = classify(
            resolved=prior["state"] in ("TRUE", "FALSE"),
            scoped=scoped(q),
            paths=found,
            legacy=old,
            shortlist=set(dict(ranks)),
            parsed=parsed,
            nearby=bool(ranks and ranks[0][1] >= 4000),
            blocked=bool(
                ranks and ranks[0][0].startswith("p") and nearest[0][0] == "review"
            ),
        )
        return dict(
            claim=prior["claim"],
            cause=cause,
            primary_miss=bool(row),
            low=bool(row and row["dice"] < 4000),
            ranked=digest(ranks),
            lanes=[p[0] for p in nearest],
            passages=digest(nearest),
            found=sorted(found),
            legacy=sorted(old & found),
            shortlist=sorted(set(dict(ranks)) & found),
            controls=controls(self, q, paths),
        )


def controls(index, q, paths):
    if not paths:
        return []
    tests = {
        "context": replace(q, context="별개 사건"),
        "restriction": replace(q, text="예외적으로 " + q.text),
        "timing": replace(q, text="다음 날부터 " + q.text),
        "quotation": replace(q, text=q.text.rstrip(".") + "고 주장한다."),
        "spacing": replace(q, text="".join(q.text.split())),
    }
    signature = lambda ps: sorted(
        (p["method"], p["truth"], digest(p["trace"])) for p in ps
    )
    out = []
    for kind, other in tests.items():
        expected = signature(paths) if kind == "spacing" else []
        if signature(index.examine(other)[1]) != expected:
            raise ValueError("unstable scope: " + kind)
        out.append(dict(kind=kind, test=other.key))
    return out
