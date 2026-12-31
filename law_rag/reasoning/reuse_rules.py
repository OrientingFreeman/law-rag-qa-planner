"""245. Compile whole, dated holdings without looking at any queries."""

from collections import defaultdict
from dataclasses import dataclass
import re

from .doctrine_frames import SPECIFIC, QUALIFIER
from .exam_doctrine import ARTICLE, GUARD, article_refs
from .exam_live import digest
from .meaning_norm import proof
from .passage_review import neutral
from .ratio_sections import Located, bind, readings, reasons, sections, verify

# Negate only a complete terminal permission, never an internal premise.
ENDINGS = ("할수있다", "할수없다")
DEPENDENT = re.compile(
    "^(따라서|그러므로|그러나|다만|그런데|또한|이러한|위와|이와|한편|앞서)|[.]|같은법|위규정|위경우"
)


def signature(text):
    for end in ENDINGS:
        if text.endswith(end):
            return text[: -len(end)], end == ENDINGS[0]
    return text, None


@dataclass(frozen=True)
class Rule:
    location: Located
    issue: str
    laws: tuple
    guards: tuple

    def trace(self):
        return dict(**self.location.trace(), issue=digest(self.issue), guards=self.guards)


def candidates(book):
    for k, h in sorted(book.titles.items()):
        doc = book.tl.docs[k]
        if not doc["summary"] or not h or "형사소송법" not in doc["summary"]:
            continue
        issues = dict(sections(h))
        body = reasons(doc)
        if not body:
            continue
        for n, raw in sections(doc["summary"]):
            text = readings(raw)
            articles = article_refs(text)
            issue = issues.get(n)
            if not issue or not articles or SPECIFIC.search(text) or DEPENDENT.search(text):
                continue
            loc = bind(k, doc, n, text, text, body)
            if loc and loc.mode == "exact":
                yield Rule(
                    loc,
                    issue,
                    tuple(a + "." + (p or "0") for a, p in articles),
                    tuple(
                        m.span() for m in re.finditer(f"{GUARD.pattern}|{QUALIFIER.pattern}", text)
                    ),
                )


class Registry:
    def __init__(self, book):
        self.book = book
        self.index = defaultdict(list)
        for rule in candidates(book):
            self.index[signature(rule.location.anchor)[0]].append(rule)

    def prove(self, text):
        value = readings(text)
        key, sign = signature(value)
        paths = []
        for rule in self.index.get(key, ()):
            loc = rule.location
            expected = signature(loc.anchor)[1]
            if (
                loc.ref in self.book.tl.held
                or loc.source in self.book.alerts
                or len(self.book.dispositions.get(neutral(rule.issue), ())) > 1
                or (sign is None) != (expected is None)
            ):
                return []
            # Keep candidates citing other acts or shorthand references in the
            # index for review. A partial statute chain must never authorize a vote.
            if re.search(r"제[0-9]+(?:조|항)|전항|전조|동법|동조", ARTICLE.sub("", loc.anchor)):
                return []
            verify(loc, self.book.tl.docs[loc.source])
            laws = [self.book.law(k, r".+", since=loc.day) for k in rule.laws]
            if not laws or not all(laws):
                return []
            paths.append(proof(text, "whole_holding", sign == expected, [rule.trace(), *laws]))
        return paths if len({p["truth"] for p in paths}) == 1 else []
