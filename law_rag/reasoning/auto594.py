"""589–594. Align complete conclusions and explicit independent conjuncts."""

from collections import defaultdict
from dataclasses import replace
from functools import lru_cache
import re

from .auto588 import Reader as Prior, direct
from .auto576 import analyze, normalize
from .auto570 import compact
from .meaning_atom import terminal

# Citation stripping is anchored. Don't discard quoted requirements or cross-references.
CITE = re.compile(
    r"\((?:대법원|당원)(?:\d{4}\.\d{1,2}\.\d{1,2}\.(?:선고|자)?)?\d{2,4}(?:도|모)\d+(?:판결|결정)(?:등)?참조\)$"
)
ENDING = re.compile(
    r"(있다|없다|않는다|아니다|된다|한다|이다)고(?:보아야한다|볼것이다|할것이다|봄이타당하다)$"
)
ACTOR = re.compile(
    r"^(?:법원|재판장|검사|피의자|피고인|변호인|사법경찰관|증인)(?:은|는|이|가)"
)
COMPLEX = re.compile(
    r"경우|때|조건|한하여|한해서|로서만|에만|면|므로|이상|아니면|전제|거나|또는|각각|각기|따라|관련|다만|예외|이경우|그러한|이에|위와|그때|[;:]"
)
JOIN = re.compile(r"(있|없|않|하|되)(?:으며|고),")


@lru_cache(maxsize=16384)
def canonical(text):
    s = normalize(CITE.sub("", compact(text)))
    s = re.sub("「(형사소송법|형사소송규칙)」", r"\1", s)
    s = re.sub(
        r"제([일이삼])심", lambda m: "제" + str("일이삼".index(m[1]) + 1) + "심", s
    )
    s = re.sub(r"(경우|때)(?:에는|는|에)?,", r"\1는,", s)
    s = re.sub(r"에대(?:해|하여)서?(?=[도는,])", "에대하여", s)
    s = s.replace("에의해서", "에의하여").replace("에관해서", "에관하여")
    s = ENDING.sub(r"\1", s)
    s = re.sub(r"(있|없)는것이다$", r"\1다", s)
    s = (
        re.sub(r"하지못한다$", "할수없다", s)
        if re.search(r"(?:신청|제출|제기|청구)하지못한다$", s)
        else s
    )
    return s


@lru_cache(maxsize=8192)
def propositions(text):
    """Project A and B only when both have explicit subjects and finite modal predicates."""
    full = canonical(text)
    yieldable = [full]
    joins = list(JOIN.finditer(full))
    if (
        len(joins) == 1
        and full.count(",") == 1
        and not COMPLEX.search(full)
        and "다." not in full
    ):
        m = joins[0]
        left = (
            full[: m.start()]
            + {"하": "한다", "되": "된다", "않": "않는다", "있": "있다", "없": "없다"}[
                m[1]
            ]
        )
        right = full[m.end() :]
        if all(ACTOR.match(v) and terminal(v) and len(v) >= 10 for v in (left, right)):
            if analyze(left)[0] != analyze(right)[0]:
                yieldable.extend((left, right))
    return tuple(yieldable)


def key(text):
    return analyze(canonical(text))[0]


class Reader(Prior):
    stage = 594

    def extract_rules(self, doc):
        def short(s):
            return ACTOR.match(s) and terminal(s) and not COMPLEX.search(s)

        return direct(doc, short_clause=short)

    def __init__(self, docs):
        super().__init__(docs)
        self.aligned = defaultdict(list)
        for rules in self.rules.values():
            for rule in rules:
                for sentence in propositions(rule.text):
                    self.aligned[key(sentence)].append(rule)

    def decide(self, q):
        check, log = super().decide(q)
        for proof in check["proofs"]:
            t = proof["trace"][0]
            text = self.docs[t["id"]]["body"][slice(*t["span"])]
            proof["alignment"] = dict(
                strategy="whole" if key(text) == key(q.text) else "conjunct",
                modality=key(q.text).modality,
                conditions=key(q.text).direction,
            )
        return check, log

    def relation(self, text, rule):
        # Never transport a negative conclusion across multiple predicates.
        target = canonical(text)
        votes = set()
        for sentence in propositions(rule.text):
            if key(target) != key(sentence):
                continue
            vote = super().relation(target, replace(rule, text=sentence))
            if vote is False and (JOIN.search(sentence) or "다." in sentence):
                continue
            if vote is not None:
                votes.add(vote)
        if len(votes) == 1:
            return votes.pop()

    def candidates(self, q, hits):
        found = False
        for k in hits:
            for r in self.rules[k]:
                if self.active(r, q.day):
                    yield r
                    if self.relation(q.text, r) is not None:
                        found = True
        if found:
            for r in self.aligned.get(key(q.text), ()):
                if r.key not in hits and self.active(r, q.day):
                    yield r
