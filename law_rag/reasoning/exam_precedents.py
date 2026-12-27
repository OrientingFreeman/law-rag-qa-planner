"""Separate precedent retrieval from proof. Factual similarity never establishes truth."""

from collections import Counter, defaultdict
from math import log
import re

from .exam_authorities import AuthorityIndex, compact
from .exam_entailment import YES, NO
from .exam_evidence_frames import Proof
from .exam_issue_search import issues
from .exam_requirement_alignment import bind, compare_fields, evidence, step
from .exam_search import features
from .exam_sources import fingerprint, source_url
from .exam_precedent_sources import span, summary
from .exam_structure import ROLE

VERSION = "kr.criminal.precedents.31"
# Reviewed question/holding pairs only. Never promote an unseen summary or
# infer direction from lexical proximity. Each template consumes the FULL title.
REVIEWED = {
    "p100459.1": "85도441",
    "p113826.1": "96모18",
    "p115646.1": "97도1211",
    "p118061.2": "99도2317",
    "p604753.1": "92모21",
    "p84875.2": "2006모646",
    "p85556.1": "2007도10937",
    "p95899.1": "81도1314",
}
ENDINGS = (
    ("수있는지", "수있다", "수없다"),
    ("되는지", "된다", "되지않는다"),
    ("하는지", "한다", "하지않는다"),
    ("유무", "이있다", "이없다"),
)


def forms(title):
    question = re.sub(r"\((?:적극|소극)\)$", "", compact(title))
    question = re.sub(r"지의?여부$", "지", question)
    for suffix, affirm, deny in ENDINGS:
        if question.endswith(suffix):
            prefix = question[: -len(suffix)]
            return (prefix + affirm, prefix + deny)
    return ()


MENTIONS = {
    "participants": ROLE,
    "times": re.compile(
        r"(?<!\d)(?:\d{4}\. *\d{1,2}\. *\d{1,2}\.|\d{4}년 *\d+월 *\d+일|\d{1,2}:\d\d|\d+시(?: *\d+분)?|다음 ?날|당일|야간|새벽)"
    ),
    "actions": re.compile(
        r"긴급체포|현행범체포|체포|구속|압수|수색|검증|임의제출|제출|진술|증언|신문|자백|송달|기소|공소제기|신청|청구|선고|항소|상고"
    ),
}


def describe_fact(f):
    # Mentions are not actor-action links. Keep negation and context in text.
    mentions = {
        name: [span(f["text"], *m.span()) for m in pattern.finditer(f["text"])]
        for name, pattern in MENTIONS.items()
    }
    return dict(f, mentions=mentions)


class PrecedentIndex:
    def __init__(self, docs, year):
        self.year = year
        self.docs = {k: d for k, d in docs.items() if not year or int(d["day"][:4]) <= year}
        self.bank = AuthorityIndex(self.docs, year)
        self.changed = defaultdict(set)
        self.variants = defaultdict(list)
        self.postings = defaultdict(list)
        self.topics = {}
        self.nfacts = 0
        self.incoming = defaultdict(set)
        for key, doc in self.docs.items():
            for link in doc["citations"]:
                self.incoming[link["docket"]].add(key)
                if link["change_review"]:
                    self.changed[link["docket"]].add(key)
            for i, f in enumerate(doc["facts"]):
                self.nfacts += 1
                for token in features(f["text"]):
                    self.postings[token].append((key, i))
        for u in self.bank.units.values():
            self.topics[u.key] = {name for name, _ in issues(u.title + " " + u.text)}
            rule = self.row(u)["rule"]
            if rule["stance"]:
                for i, claim in enumerate(forms(u.title)):
                    self.variants[claim].append((u, (i == 0) == (rule["stance"] == "적극")))

    def knowledge(self, reference=None):
        result = summary(self.docs)
        if reference:
            result["matches"] = [
                dict(
                    doc,
                    url=source_url(key, doc["day"]),
                    facts=[describe_fact(f) for f in doc["facts"]],
                    change_sources=sorted(self.changed.get(doc["docket"], ())),
                )
                for key, doc in self.docs.items()
                if reference in (key, doc["docket"])
                or reference in {key + "." + n for n in doc["rows"]}
            ]
        return result

    def row(self, u):
        return self.docs[u.source]["rows"][u.key.split(".")[1]]

    def reason(self, u):
        rule = self.row(u)["rule"]
        if u.status == "date_review":
            return "date_review"
        if self.changed.get(u.ref):
            return "change_review"
        if rule["separate_opinion"] or not rule["stance"]:
            return "scope_review"
        if any(len({v for _, v in self.variants[form]}) > 1 for form in forms(u.title)):
            return "conflict"
        if REVIEWED.get(u.key) != u.ref or not forms(u.title):
            return "unreviewed"
        return "reviewed_pair"

    def nearest(self, text):
        # Score each cited factual sentence separately, then take one per case.
        scores = Counter()
        total = 0
        for token, weight in features(text).items():
            hits = self.postings.get(token, ())
            w = weight * log(1 + (self.nfacts + 1) / (1 + len(hits)))
            total += w
            for hit in hits:
                scores[hit] += w
        best = {}
        for (key, i), v in scores.items():
            if v > best.get(key, (0, None))[0]:
                best[key] = (v, i)
        return {key: (round(v / max(total, 1), 5), i) for key, (v, i) in best.items()}

    def search(self, text, limit=5, *, detail=True, passage=""):
        if not 1 <= limit <= 25 or not text.strip():
            raise ValueError("expected nonempty query and limit 1..25")
        nearest = self.nearest(passage or text)
        query = {name for name, _ in issues(text)}
        law = {u.key: s for u, s in self.bank.rank(text, 25)}
        exact = {u.key for u, _ in self.variants.get(compact(text), ())}
        ranked = []
        for u in self.bank.units.values():
            similarity, index = nearest.get(u.source, (0, None))
            common = query & self.topics[u.key]
            if u.key not in law and not common and similarity < 0.12 and u.key not in exact:
                continue
            score = (
                law.get(u.key, 0) + 0.35 * similarity + 0.08 * len(common) + 3 * (u.key in exact)
            )
            ranked.append((score, u, common, similarity, index))
        result = []
        for score, u, common, sim, i in sorted(ranked, key=lambda x: (-x[0], x[1].key))[:limit]:
            doc = self.docs[u.source]
            f = doc["facts"][i] if i is not None and sim >= 0.08 else None
            item = dict(
                id=u.key,
                score=round(score, 5),
                holding_score=round(law.get(u.key, 0), 5),
                topics=sorted(common),
                fact_score=sim,
                status=self.reason(u),
                change_sources=sorted(self.changed.get(u.ref, ())),
                fact={k: v for k, v in f.items() if k != "text"} if f else None,
            )
            if f:
                item["fact"]["digest"] = fingerprint(f["text"])
            if detail:
                row = self.row(u)
                item.update(
                    evidence(u),
                    label=row.get("label"),
                    unpaired_group=row.get("unpaired_group", False),
                    title=u.title,
                    holding=u.text,
                    rule=row["rule"],
                    comparisons=compare_fields(u.text, text),
                    case_fact=describe_fact(f) if f else None,
                    fact_comparisons=compare_fields(f["text"], passage or text) if f else {},
                    cited_by=sorted(self.incoming.get(u.ref, ())),
                    citations=doc["citations"],
                    articles=doc["articles"],
                    reason_digest=doc["reason_digest"],
                    review_required=True,
                )
            result.append(item)
        return result

    def review(self, text, frame, hits, *, detail=False, passage=""):
        if hits:
            return hits
        candidates = self.search(text, 3, detail=detail, passage=passage)
        report = frame["precedent"] = dict(
            version=VERSION, candidates=candidates, proofs=[], review_required=True
        )
        if (
            passage
            or frame.get("hold") != "no_rule"
            or frame.get("comparisons")
            or frame["alignment"]["reason"] not in {"partial", "unresolved", "no_evidence"}
            or frame["authority"]["reason"] in {"ambiguous", "conflict", "protected_hold"}
            or not self.year
            or not 2013 <= self.year <= 2026
        ):
            report["reason"] = "protected_hold"
            return hits
        matched = self.variants.get(compact(text), [])
        if not matched:
            report["reason"] = "retrieval_only"
            return hits
        blocked = {self.reason(u) for u, _ in matched}
        if blocked & {"conflict", "change_review", "date_review", "scope_review"}:
            report["reason"] = sorted(blocked - {"reviewed_pair", "unreviewed"})[0]
            return hits
        pairs = [(u, v) for u, v in matched if self.reason(u) == "reviewed_pair"]
        if not pairs:
            report["reason"] = "unreviewed"
            return hits
        u, truth = pairs[0]
        verdict = YES if truth else NO
        rule = self.row(u)["rule"]
        proof = Proof(
            "precedent_title",
            rule["stance"],
            "적극" if compact(text) == forms(u.title)[0] else "소극",
            verdict,
            u.title,
        )
        entry = step(u, text, proof, [a for a, _ in pairs[1:]])
        result = dict(
            version=VERSION,
            relation=verdict,
            reason="verified",
            steps=[entry],
            review_required=True,
        )
        report["proofs"] = [a.key for a, _ in pairs]
        frame["diagnosis"]["rules"] = [proof.basis]
        hits = bind(frame, hits, result)
        report["reason"] = result["reason"]
        return hits
