"""Keep the question context intact while searching each numbered proposition."""

from dataclasses import dataclass
import re
from .exam_ranker import polarity
from .exam_retrieval import ConceptGrounding

LETTERS = "ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"
PARTIES = "甲乙丙丁戊己庚辛壬癸"


@dataclass(frozen=True)
class Split:
    kind: str
    labels: tuple
    claims: tuple
    patterns: tuple = ()

    def feasible(self, truths):
        if len(truths) != len(self.claims) or any(
            x is not None and type(x) != bool for x in truths
        ):
            raise ValueError("one boolean or unknown per proposition required")
        if not self.patterns:
            return []
        feasible = []
        for i, p in enumerate(self.patterns, 1):
            if self.kind == "count":
                ok = truths.count(True) <= p <= len(truths) - truths.count(False)
            else:
                ok = all(v is None or v == expected for v, expected in zip(truths, p, strict=True))
            if ok:
                feasible.append(i)
        return feasible


def patterns(stem, labels, choices):
    head = re.sub(r"\s+", "", stem)
    if all(re.fullmatch(r"[○×](?:[ /,]*[○×]){" + str(len(labels) - 1) + "}", x) for x in choices):
        if not re.search(r"옳은것\(○\).*옳지않은것\(×\)", head):
            return None
        rows = [tuple(m == "○" for m in re.findall("[○×]", x)) for x in choices]
        kind = "matrix"
    else:
        match = re.search(
            r"(옳은|옳지않은)것(?:만을?모두고(?:르면|른것은)|의?개수는|은모두몇개인가)\?$", head
        )
        if not match:
            return None
        positive = match[1] == "옳은"
        if "개" in head[match.start() :]:
            if not all(re.fullmatch(r"\d+\s*개", x) for x in choices):
                return None
            counts = [int(x[:-1]) for x in choices]
            if max(counts) > len(labels):
                return None
            rows = [c if positive else len(labels) - c for c in counts]
            kind = "count"
        else:
            rows = []
            for x in choices:
                group = [m.strip() for m in x.split(",")]
                if len(group) != len(set(group)) or not set(group) <= set(labels):
                    return None
                rows.append(tuple((m in group) == positive for m in labels))
            kind = "group"
    if len(set(rows)) == 4:
        return kind, tuple(rows)


def split(row):
    question, _, tail = row[0].partition("?")
    choices = tuple(row[1:])
    stem = question + "?"
    tail = re.sub(
        r"^\s*(?:\(다툼이 (?:있는 경우|있으면) 판례에 의함\))?\s*(?:<보기>)?\s*", "", tail
    )
    for alphabet, marker in (
        (LETTERS, r"([ㄱ-ㅎ])[.)]"),
        (PARTIES, r"(?:피고인\s*)?([甲乙丙丁戊己庚辛壬癸])\s*[–—:-]"),
    ):
        parts = re.split(r"(?<!\S)" + marker, tail)
        if len(parts) == 1:
            continue
        labels = tuple(parts[1::2])
        bodies = tuple(s.strip() for s in parts[2::2])
        if len(labels) < 2 or "".join(labels) != alphabet[: len(labels)] or not all(bodies):
            return Split("unparsed", tuple("ABCD"), choices)
        mapping = (
            patterns(stem, labels, choices)
            if not parts[0].strip() and alphabet == LETTERS
            else None
        )
        if mapping:
            return Split(mapping[0], labels, bodies, mapping[1])
        return Split("context", labels, bodies)
    direction = polarity(stem)
    if tail or direction is None:
        return Split("context", tuple("ABCD"), choices)
    matrix = tuple(tuple((i == j) == direction for j in range(4)) for i in range(4))
    return Split("single", tuple("ABCD"), choices, matrix)


class CompositeGrounding(ConceptGrounding):
    def claims(self, row):
        return split(row).claims

    def diagnose(self, row):
        result = super().diagnose(row)
        layout = split(row)
        result["kind"] = layout.kind
        for item, label in zip(result["options"], layout.labels, strict=True):
            item["label"] = label
        return result
