"""319. Mark clause boundaries without turning a necessary condition into a sufficient one."""

from dataclasses import dataclass
import re
from .syntax322_korean import read, MENTION, OBJECT
from .exam_live import digest

CLOSE = {"(": ")", "[": "]", "「": "」", "『": "』", "‘": "’", "“": "”", "〈": "〉"}
MARKERS = {
    "exception": r"특별한사정이없는한|다른특별한규정이없는한|다만|예외적으로|제외하고|불구하고|없는한",
    "only_if": r"경우에만|때에만|한하여만|한하여|에한해|인경우라야|아니면|에만(?=[가-힣])",
    "concession": r"경우에도|때에도|더라도|하여도|하였어도",
    "if": r"경우에는|경우라면|경우에(?!도|만)|경우(?=,)|때에는|때에(?!도|만)|인때|이라면|[한된있없하]다면|[되하으이]면|하여야(?=[가-힣])|해야(?=[가-힣])",
    "limit": r"원칙적으로|절대로|언제나|반드시|한해서|오직|전혀|에한정하여",
    "alternative": r"또는|거나|혹은",
    "coordinate": r"그러나|이지만|되지만|지만,|하고,|되고,|없고,|있고,|아니하고,|않고,",
    "time": r"즉시|지체없이|[0-9]+(?:시간|일|월|년)(?:이내|이후|이전|전|후)?|때까지|하기까지|동안에는",
}
NEGATIVE = re.compile(
    r"없(?=[는어었을지으다곤고])|않(?=[는은아았을지으다고])|아니[한하였면]|못하|금지"
)
TOKEN = re.compile("|".join(f"(?P<{name}>{expr})" for name, expr in MARKERS.items()))
CUT = {"if", "concession", "only_if", "coordinate"}
ANAPHOR = re.compile(
    "이사건|그경우|같은법|그조항|이경우|전항|전조|위와같|앞서|이러한|해당사건|위사건|위절차|이를|그러하지"
)
COMPOUND = re.compile(
    r"다[.]|다만|[가-힣](?:하고|되고|하며|되며|하면서|아니고|있고|없고|지만),|[甲乙丙丁]|경우등|[.](?!\d)"
)


def outside(text):
    """Hide embedded quotes from the scanner while retaining every character in the key."""
    out = []
    stack = []
    for c in text:
        if c in CLOSE:
            stack.append(CLOSE[c])
        elif c in CLOSE.values():
            if not stack or stack.pop() != c:
                return
            out.append(" ")
            continue
        out.append(" " if stack else c)
    if not stack:
        return "".join(out)


@dataclass(frozen=True)
class Structure:
    surface: object
    marks: tuple
    segments: tuple
    participants: tuple
    objects: tuple
    safe: bool

    @property
    def key(self):
        return (self.surface.stem, self.surface.mode, self.marks)

    def trace(self):
        return dict(
            key=digest(self.key),
            mode=self.surface.mode,
            sign=self.surface.sign,
            voice=self.surface.voice,
            terminal=self.surface.ending,
            marks=self.marks,
            segments=self.segments,
            participants=self.participants,
            objects=self.objects,
            safe=self.safe,
        )


def structure(raw):
    x = read(raw)
    if not x:
        return
    s = outside(x.stem)
    if (
        not s
        or re.search(r"다[.](?!\d)", s)
        or s.startswith(("다만", "그런데", "그러나", "따라서"))
    ):
        return
    # Polarity can overlap an antecedent marker, e.g. 없으면.
    marks = [("negative", m.start(), m.end(), m[0]) for m in NEGATIVE.finditer(s)]
    segments = []
    pos = 0
    for m in TOKEN.finditer(s):
        name = m.lastgroup
        marks.append((name, m.start(), m.end(), m[0]))
        if name in CUT or (name == "exception" and m[0].endswith("한")):
            if not s[pos : m.start()].strip(", ") and name == "if":
                return
            segments.append((name, pos, m.end(), digest(x.stem[pos : m.end()])))
            pos = m.end()
    marks.sort(key=lambda item: (item[1], item[2], item[0]))
    if not x.stem[pos:].strip(","):
        return
    segments.append(("main", pos, len(s), digest(x.stem[pos:])))
    people = tuple((m.start(), m[1], m[2]) for m in MENTION.finditer(s))
    objects = tuple((m.start(), digest(m[1])) for m in OBJECT.finditer(s))
    # An observed verb ending alone is not enough to restore an argument.
    if not (
        people
        or objects
        or re.search(r"[가-힣]{2,}(?:이|가|은|는|에는|에서|으로|에게|에)(?=[가-힣])", s)
    ):
        return
    safe = not (
        ANAPHOR.search(s)
        or COMPOUND.search(s)
        or s != x.stem
        or any(
            name
            in {
                "exception",
                "alternative",
                "coordinate",
                "negative",
                "only_if",
                "concession",
            }
            for name, *_ in marks
        )
        or len(segments) > 2
        or re.search(
            "준용|특례|각호|본문|단서|경과조치|제[0-9]+조|원심|사례|[?!,]|중[의에]|다음|그밖",
            s,
        )
        or x.mode in {"assertion", "denotation", "existence", "availability", "되_verb"}
    )
    return Structure(x, tuple(marks), tuple(segments), people, objects, safe)
