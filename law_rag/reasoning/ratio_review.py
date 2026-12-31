"""Use all same-scope rules, even those outside the retrieval shortlist."""

from collections import Counter, defaultdict
import re
from .exam_live import digest
from .ratio_match import proposition, match, compare_features
from .ratio_scope import compile_case, verify_rule, readings
from .ratio_sections import segments
from .doctrine_lineage import bench


def transition(rule, history, book):
    """The operative paragraph must survive every snapshot, including same-day alternatives."""
    days = [v["day"] for v in history if v["day"] <= rule.location.day]
    row = book.rows.get(rule.target)
    if (
        not days
        or not row
        or row.get("caution")
        or row.get("items")
        or not row["text"]
        or row["text"].startswith("삭제")
    ):
        return
    first = max(days)
    chain = [v for v in history if first <= v["day"]]
    if any(v["rows"].get(rule.target) != row for v in chain):
        return
    # The judgment explains considerations. Force in the counsel path comes
    # separately from the operative statute, never from "필요가 있다" alone.
    if rule.frame.issue == "counsel":
        s = readings(row["text"])
        if (
            s
            != "법원은피고인의연령·지능및교육정도등을참작하여권리보호를위하여필요하다고인정하는때에는피고인의명시적의사에반하지않는범위안에서변호인을선정해야한다"
        ):
            return
    return dict(
        id=rule.target,
        source=book.edition["id"],
        day=book.edition["day"],
        hash=digest(row["text"]),
        snapshots=len(chain),
        history=digest([(v["day"], v["id"], v["rows"][rule.target]) for v in chain]),
    )


def grams(s):
    return {s[i : i + 4] for i in range(len(s) - 3)}


def resolve(support, blocked):
    signs = {p["truth"] for p in support}
    if len(signs) > 1:
        return [], "counterevidence"
    if blocked:
        return [], "unresolved_authority"
    return (support, "proved") if support else ([], "unmatched")


# Even a not-yet-authorized opposite summary is reason to request review.
# These pairs never create affirmative evidence.
OPPOSITES = (
    ("허용되지않는다", "허용된다"),
    ("보아야한다", "볼수없다"),
    ("필요가있다", "필요가없다"),
    ("반한다고볼수없다", "반한다고보아야한다"),
    ("할수있다", "할수없다"),
    ("해당한다", "해당하지않는다"),
    ("인정된다", "인정되지않는다"),
    ("증거능력이있다", "증거능력이없다"),
    ("효력이있다", "효력이없다"),
    ("해야한다", "할의무가없다"),
)


def challenge(anchor):
    for a, b in OPPOSITES:
        for pos, neg in [(a, b), (b, a)]:
            if anchor.endswith(pos):
                yield anchor[: -len(pos)] + neg


class Index:
    def __init__(self, timeline, history, book):
        self.tl = timeline
        self.book = book
        self.history = [v for v in history if v["day"] <= timeline.day]
        if book.edition["day"] > timeline.day or not self.history:
            raise ValueError("invalid timeline")
        self.lookup = defaultdict(list)
        self.lexical = {}
        self.rules = defaultdict(list)
        self.by_source = defaultdict(list)
        self.segments = {}
        self.status = Counter()
        self.roles = Counter()
        self.alerts = defaultdict(list)
        for k, old, section, span, relation, _, fingerprint in timeline.edges:
            if relation in ("distinguished", "limit_review", "change_review"):
                self.alerts[old].append((k, relation, fingerprint))
        for k, d in sorted(timeline.docs.items()):
            if d["day"] > timeline.day:
                raise ValueError("future case")
            raw = d["summary"]
            if not raw:
                continue
            s = re.sub(r"[\s.,「」]", "", raw)
            self.lexical[k] = s
            for g in grams(s):
                self.lookup[g].append(k)
            for rule in compile_case(k, d):
                status = self.status_of(rule)
                self.rules[rule.frame.issue].append((rule, status))
                self.by_source[k].append(rule)
                self.status[status] += 1

    def status_of(self, rule):
        item = rule.location
        if item.ref in self.tl.held or bench(self.tl.docs[item.source]) == "plenary":
            return "review"
        if not transition(rule, self.history, self.book):
            return "history"
        return "current"

    def retrieve(self, s, limit):
        words = grams(s)
        hits = Counter(k for word in words for k in self.lookup.get(word, ()))
        # Minimum overlap is only a diagnostic threshold. Never use it to decide truth.
        return [
            (k, hits[k])
            for k in sorted(hits, key=lambda k: (-hits[k], k))[:limit]
            if hits[k] >= max(4, (len(words) + 4) // 5)
        ]

    def contrary(self, rule):
        anchor = rule.location.anchor.rsplit(".", 1)[-1]
        for opposite in challenge(anchor):
            if len(opposite) < 24:
                continue
            # Preselection by an unchanged substantive fragment, then compare
            # the full opposite string. Ranking limits never affect the veto.
            for key in self.lookup.get(opposite[:4], ()):
                summary = readings(self.tl.docs[key]["summary"])
                if opposite in summary:
                    yield key, "opposite_summary"

    def inspect(self, text, context="", limit=8):
        f = proposition(text)
        s = readings(text)
        shortlist = self.retrieve(s, limit)
        candidates = []
        for k, n in shortlist:
            doc = self.tl.docs[k]
            if k not in self.segments:
                parts = list(segments(doc["body"]))
                self.roles.update(p.kind for p in parts)
                self.segments[k] = [(p.kind, p.start, p.end, p.fingerprint) for p in parts]
            candidates.append(
                dict(
                    source=k,
                    overlap=n,
                    document=digest(doc),
                    roles=digest(self.segments[k]),
                    differences=compare_features(s, self.lexical[k]),
                    rules=len(self.by_source.get(k, ())),
                )
            )
        aligned = 0
        matched = []
        blocked = []
        rejected = Counter()
        if f:
            for rule, status in self.rules.get(f.issue, ()):
                result, axes = match(text, context, rule)
                if axes:
                    rejected.update(axes)
                    continue
                aligned += 1
                k = rule.location.source
                if status != "current":
                    blocked.append((k, status))
                    continue
                doc = self.tl.docs[k]
                trace = [verify_rule(rule, doc), transition(rule, self.history, self.book)]
                blocked.extend(self.contrary(rule))
                alerts = self.alerts.get(k, [])
                # A later distinction concerning the same material elements must
                # be settled independently. Neither an unparsed distinction nor
                # a conflicting authority is resolved by majority vote.
                for later, kind, h in alerts:
                    later_rules = self.by_source.get(later, ())
                    if (
                        kind != "distinguished"
                        or not later_rules
                        or any(
                            r.frame.issue == f.issue and r.frame.elements == rule.frame.elements
                            for r in later_rules
                        )
                    ):
                        blocked.append((later, kind))
                if not trace[1]:
                    raise ValueError("stale history")
                matched.append(
                    dict(
                        result,
                        trace=trace,
                        ids=[t["id"] for t in trace],
                        hashes=[t["hash"] for t in trace],
                        alerts=alerts,
                    )
                )
        proofs, status = resolve(matched, blocked)
        audit = dict(
            query=digest([text, context]),
            issue=f.issue if f else None,
            features=f.trace() if f else {},
            candidates=candidates,
            comparisons=sum(len(v) for k, v in self.rules.items() if f and k == f.issue),
            matched=aligned,
            accepted=len(proofs),
            blocked=blocked,
            differences=rejected,
            signs=[p["truth"] for p in matched],
            result=status,
        )
        return proofs, audit

    def stats(self):
        return dict(
            summaries=len(self.lexical),
            reviewed_documents=len(self.segments),
            roles=self.roles,
            eligible=self.status,
            groups={k: len(v) for k, v in self.rules.items()},
            inventory=digest(sorted(r.fingerprint() for v in self.rules.values() for r, _ in v)),
        )
