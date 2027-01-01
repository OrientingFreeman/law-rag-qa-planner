"""357. Parse complete group selection and scope propositions before projection."""

from dataclasses import dataclass, replace
import re
from .exam_decisions import layout_for
from .syntax322_korean import particle


@dataclass(frozen=True)
class Task:
    layout: object
    kind: str = "original"
    predicate: str = ""
    contexts: tuple = ()

    def statement(self, fragment):
        if not self.predicate:
            return fragment
        if self.kind == "classification":
            return (
                fragment
                + particle(fragment, "은", "는")
                + " "
                + self.predicate
                + "에 해당한다."
            )
        return fragment + particle(fragment, "은", "는") + " " + self.predicate + "."


def combinations(labels, options, positive):
    patterns = []
    for choice in options:
        if not re.fullmatch(r"[ㄱ-ㅎ](?:\s*[,ㆍ·]\s*[ㄱ-ㅎ])+", choice.strip()):
            return ()
        marked = re.split(r"\s*[,ㆍ·]\s*", choice.strip())
        if len(set(marked)) != len(marked) or set(marked) - set(labels):
            return ()
        patterns.append(tuple((label in marked) == positive for label in labels))
    if len(patterns) != 4 or len(set(patterns)) != 4:
        return ()
    return tuple(patterns)


QUALIFIER = r"(?:\(다툼이 (?:있는 경우|있으면) 판례에 의함\)\s*)?(?:<보기>\s*)?"


def task(row):
    layout = layout_for(row)
    old = Task(layout)
    stem, sep, tail = row[0].partition("?")
    if not sep or layout.kind != "context" or layout.patterns or len(row) != 5:
        return old
    question = "".join(stem.split())
    if layout.labels == tuple("ABCD"):
        if not re.fullmatch(QUALIFIER, tail.strip()):
            return old
        match = re.fullmatch(
            r"((?:피고인의)?자백에대한보강증거)가될수(있는|없는)것은", question
        )
        if not match:
            return old
        patterns = tuple(
            tuple((i == j) == (match[2] == "있는") for j in range(4)) for i in range(4)
        )
        return Task(
            replace(layout, kind="single", patterns=patterns),
            "evidence",
            stem.rsplit("가", 1)[0].strip() + "가 될 수 있다",
        )
    if not re.match(QUALIFIER + r"ㄱ[.)]", tail.strip()):
        return old
    positive = True
    kind = "statement"
    predicate = ""
    if m := re.fullmatch(
        r"(?:다음중|.{1,70}설명으로)?(옳은|맞는|옳지않은|틀린)것을모두고른것은",
        question,
    ):
        if any(
            t in question for t in ("가장", "제외", "아닌", "다만", "경우에", "한하여")
        ):
            return old
        positive = m[1] in ("옳은", "맞는")
    elif m := re.fullmatch(
        r"([가-힣]{2,35}(?:사유|대상|수사|증거|요건))에(해당하는|해당하지않는)것을모두고른것은",
        question,
    ):
        predicate = re.split(r"에\s*해당", stem)[0].strip()
        kind = "classification"
        positive = m[2] == "해당하는"
    elif re.fullmatch(
        r"자유로운증명의대상이면서도거증책임이검사에게있는것을모두고른것은", question
    ):
        predicate = "자유로운 증명의 대상이면서도 거증책임이 검사에게 있다"
        kind = "conjunction"
    else:
        return old
    patterns = combinations(layout.labels, row[1:], positive)
    if not patterns:
        return old
    return Task(replace(layout, kind="group", patterns=patterns), kind, predicate)
