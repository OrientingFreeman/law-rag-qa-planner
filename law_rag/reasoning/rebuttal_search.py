"""Parallel evidence channels for one proposition. Search direction never implies truth."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import re

from .exam_adversarial import EXCEPTION
from .exam_hybrid import BM25
from .exam_live import digest
from .exam_claims import ROLES
from .exam_modality import standard, predicate, OUTPUT, OPPOSE
from .exam_refutation import SCALES
from .exam_scope import branches

ENDINGS = sorted(
    set(SCALES)
    | {
        ("해당한다", "해당하지않는다"),
        ("적용된다", "적용되지않는다"),
        ("필요하다", "필요하지않다"),
        ("가능하다", "불가능하다"),
        ("인정된다", "인정되지않는다"),
        ("있다", "없다"),
    },
    key=lambda pair: (-max(map(len, pair)), pair),
)
UNIVERSAL = re.compile("예외없이|언제나|항상|무조건|어떠한경우에도")


def terminal(text):
    p = predicate(text)
    if p.mode:
        return p.body, OUTPUT[p.mode], OUTPUT[OPPOSE[p.mode]]
    s = standard(text)
    matches = [(a, b) for yes, no in ENDINGS for a, b in ((yes, no), (no, yes)) if s.endswith(a)]
    if not matches:
        return s, "", ""
    a, b = max(matches, key=lambda v: len(v[0]))
    return s[: -len(a)], a, b


@dataclass(frozen=True)
class Passage:
    key: str
    text: str
    source: str
    ref: str
    day: str
    kind: str
    binding: str = ""

    @property
    def eligible(self):
        return self.kind in {"statute", "holding"} and bool(self.binding)

    def trace(self):
        return dict(
            id=self.key,
            day=self.day,
            source=self.source,
            ref=self.ref,
            hash=digest(self.text),
            kind=self.kind,
            binding=self.binding,
        )


def dated(cases, warnings, laws, day):
    """Only the latest available edition on or before the batch day is eligible."""
    date.fromisoformat(day)
    editions = [d for d in laws.values() if d["law"] == "001671" and d["day"] <= day]
    current = max(editions, key=lambda d: d["day"])
    if sum(d["day"] == current["day"] for d in editions) != 1:
        raise ValueError("ambiguous law")
    for k, u in sorted(current["rows"].items()):
        text = u["text"]
        if not text or text.startswith("삭제"):
            continue
        safe = not u["items"] and not u["caution"]
        yield Passage(
            k,
            text,
            current["id"],
            k.split(".")[1],
            current["day"],
            "statute" if safe else "review",
            digest([current["id"], k, u]) if safe else "",
        )
    for k, u in sorted(cases.items()):
        if u["day"] > day or warnings.get(u["ref"], "9999-12-31") <= day:
            continue
        p = u["certificate"]
        if p and (
            p["kind"] != "whole"
            or p["unit"] != k
            or p["ref"] != u["ref"]
            or p["day"] != u["day"]
            or p["source"] != digest(u["body"])
            or p["fragment"] != standard(u["body"])
            or not p["located"]
        ):
            raise ValueError("detached holding")
        yield Passage(
            k,
            u["body"],
            u["source"],
            u["ref"],
            u["day"],
            "holding" if p else "review",
            digest(p) if p else "",
        )


# The actor must be explicit in the consequent. Do not lift an elliptical
# result out of multiple guards or a list of alternative procedures.
CONDITIONAL = re.compile(
    rf"([^.!?]{{2,52}}?)(?:경우에는|때에는)((?:{ROLES})[은는][가-힣0-9·]{{2,100}})"
)
DEPENDENT = re.compile(
    r"전\d*항|전조|제\d+[조항]|다음각|각호|준용|다만|제외|한하여|경우|때에는|또는|거나|아니면|및|할수있고|해야하고|그경우|이를|그사유|할때까지"
)


def conditional_parts(text):
    match = CONDITIONAL.fullmatch(standard(text))
    if not match or DEPENDENT.search(match[1] + match[2]) or not predicate(match[2]).mode:
        return
    return match.groups()


class CounterSearch:
    def __init__(self, passages, day):
        self.day = date.fromisoformat(day)
        self.units = {}
        self.direct = defaultdict(list)
        self.limits = set()
        self.reversals = defaultdict(set)
        for u in passages:
            if date.fromisoformat(u.day) > self.day or not u.text.strip() or u.key in self.units:
                raise ValueError("invalid, duplicate or future source")
            self.units[u.key] = u
            body, tail, _ = terminal(u.text)
            if len(body) >= 5:
                self.direct[body].append(u.key)
            if parts := conditional_parts(u.text):
                self.direct[terminal(parts[1])[0]].append(u.key)
            if tail:
                self.reversals[tail].add(u.key)
            if EXCEPTION.search(standard(u.text)) or re.search(
                r"적용되지|적용할여지|배제|[.]단", standard(u.text)
            ):
                self.limits.add(u.key)
                if rules := branches(u.text):
                    self.direct[rules[0].effect.root].append(u.key)
        self.index = BM25({k: u.text for k, u in self.units.items()})

    def search(self, claim, limit=6):
        if not claim.strip() or type(limit) is not int or not 1 <= limit <= 25:
            raise ValueError("invalid search")
        plain = UNIVERSAL.sub("", standard(claim))
        root, tail, contrary = terminal(plain)

        def top(q, include=None, prefer=()):
            scores = self.index.rank(q)
            ids = [k for k in scores if include is None or k in include]
            return sorted(ids, key=lambda k: (-scores[k] * (1.25 if k in prefer else 1), k))[:limit]

        counter = root + contrary if contrary else plain + " 인정되지 않는다 허용되지 않는다"
        return dict(
            support=top(claim),
            opposition=top(counter, prefer=self.reversals.get(contrary, ())),
            exceptions=top(plain, self.limits),
            exact=sorted(set(self.direct.get(root, ()))),
        )
