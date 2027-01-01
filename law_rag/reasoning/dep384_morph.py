"""380. Deterministic shallow Korean morphology and clause-local dependency arcs.

Offsets address the supplied string, not the whitespace-free comparison key.
These tags describe candidate roles. A dependency arc never supplies evidence.
"""

from dataclasses import dataclass
import re
from .logic_tree import split_outer

CASES = {
    "에게서": "source",
    "으로부터": "source",
    "로부터": "source",
    "부터": "start",
    "까지": "end",
    "에게는": "recipient",
    "에게": "recipient",
    "한테": "recipient",
    "에서는": "setting",
    "에서": "setting",
    "에는": "oblique",
    "에": "oblique",
    "으로": "means",
    "로": "means",
    "은": "topic",
    "는": "topic",
    "이": "subject",
    "가": "subject",
    "을": "object",
    "를": "object",
    "의": "genitive",
    "와": "coordinate",
    "과": "coordinate",
    "이나": "coordinate",
}
ENDINGS = {
    "경우에만": "necessary",
    "때에만": "necessary",
    "한하여": "necessary",
    "경우에도": "concession",
    "경우라도": "concession",
    "더라도": "concession",
    "경우에는": "condition",
    "때에는": "condition",
    "경우는": "condition",
    "때에": "condition",
    "경우": "condition",
    "다면": "condition",
    "때": "condition",
    "이면서도": "join",
    "하여야하며": "join",
    "있으며": "join",
    "없으며": "join",
    "하지만": "join",
    "있으나": "join",
    "없으나": "join",
    "이지만": "join",
    "하였으나": "join",
    "하고": "sequence",
    "이후": "time",
    "경과": "time",
    "한다": "finite",
    "있다": "finite",
    "없다": "finite",
    "된다": "finite",
    "않다": "finite",
    "않는다": "finite",
    "이다": "finite",
    "아니다": "finite",
    "진다": "finite",
    "미친다": "finite",
    "하는": "modifier",
    "되는": "modifier",
    "하지": "negative",
    "않은": "negative",
    "아니한": "negative",
    "못한": "negative",
    "하여": "adverbial",
}
SUFFIXES = sorted({**CASES, **ENDINGS}, key=lambda s: (-len(s), s))
TEMPORAL = re.compile(
    r"^(?:즉시|지체없이|비로소|다시|이후|이전|시점|전후|경과|차후|\d+(?:일|회|월|년|분|시간)(?:간|마다|이내)?)$"
)
LEXEME = re.compile(r"[가-힣A-Za-z0-9甲乙丙丁戊己庚辛壬癸]+|[^\s]")
BOUNDARY = {"finite", "condition", "necessary", "concession", "sequence", "join"}
FIXED = {
    "또는": "coordinate",
    "및": "coordinate",
    "다만": "exception",
    "직권으로": "means",
    "항상": "quantifier",
    "오로지": "quantifier",
    "경우에": "condition",
    "경우에는": "condition",
    "때에는": "condition",
}


@dataclass(frozen=True)
class Arc:
    start: int
    end: int
    stem: str
    suffix: str
    relation: str
    head: int


def segment(word):
    if word in FIXED:
        return word, "", FIXED[word]
    if TEMPORAL.fullmatch(word):
        return word, "", "time"
    if not word[0].isalnum():
        return word, "", "punct"
    for ending in SUFFIXES:
        if word.endswith(ending):
            if ending in ENDINGS:
                return word[: -len(ending)], ending, ENDINGS[ending]
            if len(word) > len(ending):
                return word[: -len(ending)], ending, CASES[ending]
    return word, "", "lexical"


def dependencies(raw):
    if not raw.strip() or len(raw) > 2400:
        return ()
    try:
        split_outer(raw, re.compile(r"(?!)"))
    except ValueError:
        return ()
    words = list(LEXEME.finditer(raw))
    tags = [segment(m[0]) for m in words]
    ends = [i for i, (_, _, kind) in enumerate(tags) if kind in BOUNDARY]
    if not ends:
        return ()
    root = ends[-1]
    result = []
    for i, (w, (stem, suffix, rel)) in enumerate(zip(words, tags, strict=True)):
        if i == root:
            head = -1
        elif i > root or rel in BOUNDARY:
            head = root
        else:
            head = next(j for j in ends if j > i)
            if rel in ("genitive", "modifier"):
                head = next(
                    (j for j in range(i + 1, head) if tags[j][2] != "punct"), head
                )
        result.append(Arc(w.start(), w.end(), stem, suffix, rel, head))
    return tuple(result)
