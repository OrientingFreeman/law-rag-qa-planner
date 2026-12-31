"""293. Partition original reasons before normalization. Never infer from a title."""

from dataclasses import dataclass
import re

from .exam_live import digest
from .exam_reason_catalog import SPLIT, SEPARATE
from .exam_precedent_sources import CHANGE, DOCKET, LOWER, RECORD
from .doctrine_lineage import bench
from .exam_doctrine import DANGER
from .doctrine_frames import readings

BOUNDARY = re.compile(r"\n+|(?<=다)[.。](?=\s|$)")
PREFIX = re.compile(
    r"^(?:\s*(?:\(?\d{1,2}|[가나다라마바사아자차카타파하])(?:[)]|[.])\s+)+"
)
CITE = re.compile(r"\((?:대법원|당원)[^()]{1,230}?(?:판결|결정)(?:등)?참조\)$")
DEPENDENT = re.compile(
    r"^(?:그런데|따라서|그러므로|이러한|이와같|그렇다면|앞서|이경우|위와|이를|그경우|같은법|이에따라|위규정|한편|그러나|다만|또한|반면|이와달리)"
)
APPLICATION = re.compile(
    "이사건|이사안|원심|기록상|상고이유|항소이유가|수긍|한사례|기록에의|구체적사정|공소외|피고인[0-9甲乙]|판시와|잘못이없"
)
WHEN = re.compile(
    "경우|이라면|한다면|때에는|하는때|이상|없는한|한하여|더라도|하더라도|있다면|없다면"
)
NEXT_LIMIT = re.compile(
    r"^(?:다만|그러나|그렇지만|그럼에도|이와달리|단,|단\s|예외적으로)"
)


@dataclass(frozen=True)
class Part:
    kind: str
    start: int
    end: int
    text: str
    fingerprint: str


def blocked(doc):
    body = doc["body"]
    return (
        len(SPLIT.findall(body)) != 1
        or bench(doc) == "plenary"
        or bool(
            SEPARATE.search(body)
            or CHANGE.search(body)
            or re.search(r"다수\s*의견", body)
        )
    )


def normalize(raw):
    s = readings(raw).replace("「형사소송법」", "형사소송법")
    if (m := CITE.search(s)) and DOCKET.search(m[0]):
        s = s[: m.start()].removesuffix(".")
    return s


def classify(raw, s):
    if not s or DANGER.search(s) or SEPARATE.search(raw) or CHANGE.search(raw):
        return "review"
    if (
        RECORD.search(raw)
        or LOWER.search(raw)
        or re.search("사실을알수|공소사실의요지|인정한사실", s)
    ):
        return "facts"
    if APPLICATION.search(s):
        return "application"
    if re.search(r"상고를기각|파기하고|이유없다|주문과같이|결정한다|판결한다", s):
        return "conclusion"
    if NEXT_LIMIT.search(raw) or DEPENDENT.search(s):
        return "dependent"
    if s.endswith("다") and len(s) >= 18:
        return "principle"
    return "other"


def paragraphs(doc):
    body = doc["body"]
    if blocked(doc):
        return ()
    start = SPLIT.search(body).end()
    result = []
    for end, nxt in [(m.start(), m.end()) for m in BOUNDARY.finditer(body, start)] + [
        (len(body), len(body))
    ]:
        raw = body[start:end]
        a = start + len(raw) - len(raw.lstrip())
        b = start + len(raw.rstrip())
        start = nxt
        if b <= a:
            continue
        prefix = PREFIX.match(body[a:b])
        if prefix:
            a += prefix.end()
        raw = body[a:b]
        s = normalize(raw)
        if s:
            result.append(Part(classify(raw, s), a, b, s, digest(raw)))
    return tuple(result)
