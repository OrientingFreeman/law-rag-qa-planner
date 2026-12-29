"""Versioned authority retrieval. Retrieval similarity is never a truth predicate."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from math import log
import re

from .exam_sources import load, source_url, pending, frontier
from .exam_articles import STATUTES
from .exam_entailment import statement, relation, YES, NO
from .exam_knowledge import NORMS
from .exam_structure import ROLE, BOUNDARY
from .exam_search import features

VERSION = "kr.criminal.authority.27"
# Restricted equivalents for full-paragraph comparisons. The looser search
# normalization (synonyms, role expansions) must never enter this function.
ENDINGS = {
    "허용": ("할수있다",),
    "금지": ("할수없다", "하여서는아니된다", "해서는안된다", "하지못한다"),
    "의무": ("하여야한다", "해야한다"),
    "의무없음": ("할의무가없다", "하지않아도된다"),
}
LIMIT = re.compile(
    r"다만|그러나|단서|한하여|한한다|제외|불구하고|예외|특별한사정|그러하지|아니한때|한정"
)
UNSAFE = re.compile(
    r"[.。?!①-⑳‘’“”「」]|다음각|전항|전조|전\d+조|각호|각목|제\d+[조항호목]|이경우|본문|위와|이를|그때|준용|삭제|경우에만"
)
NUMBERS = re.compile(r"\d+(?:시간|개월|주일|일|년|원|명|인)")
CITE = re.compile(r"형사소송법\s*제(\d+)조(?:의(\d+))?(?:\s*제(\d+)항)?")
DOCKET = re.compile(r"(?:\d{4}|\d\d)(?:도|모)\d+")
LEGACY = defaultdict(list)
for topic, norm in NORMS.items():
    for ref in norm.refs.split():
        LEGACY[ref].append(topic)


def compact(text):
    return re.sub(r"[.。]$", "", re.sub(r"\s+", "", text))


def split_force(text):
    s = compact(text)
    for force, forms in ENDINGS.items():
        for end in forms:
            if s.endswith(end):
                return s[: -len(end)], force
    return s, None


def structure(text):
    body, force = split_force(text)
    condition = list(BOUNDARY.finditer(body))
    exception = LIMIT.search(body)
    edge = condition[-1].end() if condition else 0
    # Do not assign the grammatical object (e.g. 피고인을) the actor's role.
    actors = [m for m in ROLE.finditer(body) if m[0].endswith(("은", "는", "이", "가"))]
    actor = next((m for m in actors if m.start() == edge), None)
    if not actor:
        actor = next((m for m in actors if m.start() == 0), None)
    if not actor:
        actor = re.match(r"[^.,]{2,35}?는자(?:는|가)", body)
    start = actor.end() if actor and actor.start() == 0 else 0
    clause = body[start:edge] if edge > start else None
    if actor and actor.start() == edge:
        edge = actor.end()
    return dict(
        actor=actor[0] if actor else None,
        condition=clause,
        action=body[edge:] or None,
        force=force,
        exception=body[exception.start() :] if exception else None,
        quantities=NUMBERS.findall(body),
    )


def simple(text):
    """One complete operative sentence, no list, cross-reference or proviso."""
    s = compact(text)
    return len(s) >= 10 and not UNSAFE.search(s) and not LIMIT.search(s)


@dataclass(frozen=True)
class Unit:
    key: str
    ref: str
    title: str
    text: str
    source: str
    day: str
    status: str
    items: bool = False
    previous: tuple = ()
    cited_by: tuple = ()

    @property
    def case(self):
        return self.source.startswith("p")

    def describe(self, score, query):
        shape = structure(self.text)
        other = structure(query)
        changed = [
            k
            for k in ("actor", "condition", "action", "force", "exception", "quantities")
            if shape[k] != other[k]
        ]
        return dict(
            id=self.key,
            reference=self.ref,
            title=self.title,
            source=self.source,
            url=source_url(self.source, self.day),
            date=self.day,
            status=self.status,
            kind="holding" if self.case else "statute",
            score=round(score, 5),
            text=self.text,
            structure=shape,
            differences=changed,
            related_topics=sorted(LEGACY.get(self.ref, ())),
            variants=list(self.previous),
            cited_by=list(self.cited_by),
            review_required=True,
        )


def is_deleted(row):
    return not row or row["text"].startswith("삭제")


def compare_registry(key, row):
    if key not in STATUTES:
        return "new"
    before, after = statement(key), row["text"]
    left, lf = split_force(before)
    right, rf = split_force(after)
    if compact(before) == compact(after) or (left == right and lf and lf == rf):
        return "duplicate"
    if left == right and lf and rf and relation(lf, rf) == NO:
        return "conflict"
    return "scope_review"


def editions(sources, year):
    laws = sorted((d for d in sources.values() if "docket" not in d), key=lambda d: d["day"])
    available = [d for d in laws if year is None or int(d["day"][:4]) <= year]
    if not available:
        return
    current = available[-1]
    for key, row in current["rows"].items():
        if is_deleted(row):
            continue
        variants = [d["id"] for d in laws if d["rows"].get(key) != row]
        status = compare_registry(key, row)
        if year is None or year < 2013 or year > 2026:
            status = "date_review"
        elif row.get("caution"):
            status = "annotation_review"
        elif variants:
            status = "edition_review"
        yield Unit(
            key,
            key.split(".")[1],
            row["title"],
            row["text"],
            current["id"],
            current["day"],
            status,
            row["items"],
            tuple(variants),
        )


def holdings(sources, year):
    for doc in sources.values():
        if "docket" not in doc or (year and int(doc["day"][:4]) > year):
            continue
        for n, row in doc["rows"].items():
            status = "precedent_review" if year and int(doc["day"][:4]) < year else "date_review"
            yield Unit(
                doc["id"] + "." + n,
                doc["docket"],
                row["title"],
                row["text"],
                doc["id"],
                doc["day"],
                status,
            )


def signature(text):
    stem, force = split_force(text)
    return stem if force else compact(text)


class AuthorityIndex:
    def __init__(self, sources, year, staged=None):
        self.year = year
        self.edition = self.next_edition = None
        self.corroborated = set()
        if year:
            laws = sorted(
                (d for d in sources.values() if "docket" not in d and int(d["day"][:4]) <= year),
                key=lambda d: d["day"],
            )
            self.edition = laws[-1] if laws else None
            self.next_edition = min(
                (d for d in sources.values() if "docket" not in d and int(d["day"][:4]) > year),
                key=lambda d: d["day"],
                default=None,
            )
            if len(laws) >= 2 and int(laws[-2]["day"][:4]) < year:
                self.corroborated = {
                    key
                    for key, row in laws[-1]["rows"].items()
                    if laws[-2]["rows"].get(key) == row and not row.get("caution")
                }
        self.units = {}
        self.postings = defaultdict(list)
        self.lengths = {}
        self.groups = defaultdict(list)
        self.stats = Counter()
        self.refs = defaultdict(set)
        self.conflicts = set()
        self.statuses = Counter()
        parents = frontier(sources)
        extra = [
            replace(u, status="pending_review", cited_by=tuple(parents[u.ref]))
            for u in holdings(staged or {}, year)
        ]
        for unit in (*editions(sources, year), *holdings(sources, year), *extra):
            if unit.key in self.units:
                raise ValueError("duplicate authority ID")
            self.units[unit.key] = unit
            self.statuses[unit.status] += 1
            self.refs[unit.ref].add(unit.key)
            self.stats["holdings" if unit.case else "paragraphs"] += 1
            if not unit.case:
                group = self.groups[signature(unit.text)]
                if group:
                    self.stats["same_body"] += 1
                group.append(unit)
                if unit.key in STATUTES:
                    self.stats["legacy_" + compare_registry(unit.key, {"text": unit.text})] += 1
            terms = features(unit.text)
            title = features(unit.title)
            self.lengths[unit.key] = len(terms)
            for token in terms.keys() | title.keys():
                self.postings[token].append((unit.key, terms[token] + 1.4 * title[token]))
        self.avg = sum(self.lengths.values()) / max(1, len(self.lengths))
        for stem, group in self.groups.items():
            modes = {split_force(u.text)[1] for u in group}
            if any(relation(a, b) == NO for a in modes for b in modes if a and b):
                self.conflicts.add(stem)
        self.stats["opposed_groups"] = len(self.conflicts)
        self.stats["eligible_paragraphs"] = sum(
            self.compare(u.text)[1] is not None for u in self.units.values() if not u.case
        )

    def summary(self):
        return dict(
            version=VERSION,
            year=self.year,
            legacy=len(NORMS),
            **self.stats,
            statuses=dict(self.statuses),
            review_required=True,
        )

    def rank(self, text, limit=5):
        if not 1 <= limit <= 25 or not text.strip():
            raise ValueError("expected nonempty query and limit 1..25")
        # BM25 with title boosts and character n-grams. Explicit identifiers
        # improve discovery, but have no effect on the comparison gate.
        weights = features(text)
        scores = Counter()
        total = 0.0
        for token, w in weights.items():
            entries = self.postings.get(token, ())
            if not entries:
                continue
            idf = log(1 + (len(self.units) - len(entries) + 0.5) / (len(entries) + 0.5))
            total += idf * w
            for key, tf in entries:
                denom = tf + 1.2 * (0.35 + 0.65 * self.lengths[key] / max(1, self.avg))
                scores[key] += w * idf * tf * 2.2 / denom
        total = max(total, 1)
        for match in CITE.finditer(text):
            ref = match[1] + ("-" + match[2] if match[2] else "")
            for key in self.refs.get(ref, ()):
                if not match[3] or key == f"cpa.{ref}.{match[3]}":
                    scores[key] += 2 * total
        for ref in DOCKET.findall(text):
            for key in self.refs.get(ref, ()):
                scores[key] += 2 * total
        for unit in self.groups.get(signature(text), ()):
            scores[unit.key] += 3 * total
        return [
            (self.units[k], v / total)
            for k, v in sorted(scores.items(), key=lambda p: (-p[1], p[0]))[:limit]
        ]

    def search(self, text, limit=5):
        return [u.describe(s, text) for u, s in self.rank(text, limit)]

    @staticmethod
    def trace(uid, reason, rows):
        fields = ("id", "source", "date", "url", "status", "score", "differences")
        return dict(
            unit=uid,
            reason=reason,
            candidates=[{field: r[field] for field in fields} for r in rows],
        )

    def compare(self, text):
        stem = signature(text)
        matches = self.groups.get(stem, [])
        if stem in self.conflicts:
            return "conflict", None
        if len(matches) != 1:
            return ("ambiguous" if matches else "retrieval_only"), None
        u = matches[0]
        if u.status != "new":
            return u.status, None
        if u.items or not simple(u.text) or not simple(text):
            return "scope_review", None
        src, mode = split_force(u.text)
        claim, wanted = split_force(text)
        if compact(text) == compact(u.text):
            result = YES
        elif src == claim and mode and wanted:
            result = relation(mode, wanted)
        else:
            return "scope_review", None
        if result not in (YES, NO):
            return "undetermined", None
        return "verified", dict(
            topic=u.key,
            source=u.source,
            url=source_url(u.source, u.day),
            references=[u.ref],
            expected=mode,
            claim=wanted,
            relation=result,
            matched=result == YES,
            review_required=True,
        )

    def review(self, text, frame, hits, *, context="", allow=True, limit=3):
        query = (context + " " + text).strip()
        candidates = self.search(query, limit)
        reason, row = self.compare(text)
        result = frame["authority"] = dict(
            version=VERSION, reason=reason, candidates=candidates, review_required=True
        )
        if not allow or context.strip():
            result["reason"] = "context_review"
            return hits
        if row is None:
            if reason == "conflict" and hits:
                frame["hold"] = "authority_conflict"
                return []
            return hits
        result["comparison"] = row
        if hits:
            if any(h["truth"] != row["matched"] for h in hits):
                result["reason"] = frame["hold"] = "authority_conflict"
                return []
            result["reason"] = "agreement"
            return hits
        model = frame.get("llm", {})
        opposed = (
            model.get("force")
            and model.get("terminal_force")
            and model["force"] != model["terminal_force"]
        )
        if frame.get("hold") != "no_rule" or model.get("reason") == "force_conflict" or opposed:
            result["reason"] = "protected_hold"
            return hits
        frame.pop("suggestions", None)
        frame.update(method="authority_binding", hold=None, comparisons=[row])
        return [
            dict(
                rule="authority." + row["topic"],
                truth=row["matched"],
                references=row["references"],
                reason="판본별 조문 전체와 법적 양태 대조: " + row["topic"],
            )
        ]


def authority_index(path, year=None, pending_dir=None):
    sources = load(path)
    staged = pending(sources, pending_dir) if pending_dir else None
    return AuthorityIndex(sources, year, staged)
