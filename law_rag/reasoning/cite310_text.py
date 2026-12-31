"""305. Lexical citation spans in original text, before spacing or punctuation cleanup."""

from dataclasses import dataclass
import re
from .exam_live import digest

NAMES = {
    "형사소송법": "cpa",
    "형사소송규칙": "rules",
    "형법": "criminal",
    "국민의형사재판참여에관한법률": "jury",
    "소송촉진등에관한특례법": "expedite",
    "통신비밀보호법": "communications",
    "즉결심판에관한절차법": "summary",
    "경찰관직무집행법": "police",
}
LAW = "|".join(sorted(NAMES, key=len, reverse=True))
POINTER = r"같은법률|같은법|동법|같은조|동조|같은항|동항|위조항|위규정|위단서|전항|전조"
ART = r"제\d+조(?:의\d+)?"
PAR = r"제\d+항"
ITEM = r"제\d+호(?:의\d+)?"
SUB = r"(?:제)?(?:[가나다라마바사아자차카타파하]|\([가나다라마바사아자차카타파하]\))목"
PART = r"본문|단서|전단|후단"
TOKEN = re.compile(
    rf"(?:(?P<law>{LAW})|(?P<point>{POINTER}))?"
    rf"(?P<article>{ART})?(?P<para>{PAR})?(?P<item>{ITEM})?"
    rf"(?P<letter>{SUB})?(?P<part>{PART})?"
)
START = re.compile(
    rf"{LAW}|{POINTER}|제\d+(?:조|항|호)|[가나다라마바사아자차카타파하]목"
)
SPACES = re.compile(r"[\s「」『』]")
HISTORIC = re.compile(r"개정되기전|시행되기전|폐지되기전|종전의|법률제\d+호")
ROLE = re.compile(
    r"준용|적용하지않|적용하지아니|적용되지않|적용되지아니|배제|우선적용|특례|적용|의하면|따라|규정"
)


@dataclass(frozen=True, order=True)
class Unit:
    law: str
    article: str
    para: str = ""
    item: str = ""
    letter: str = ""
    part: str = ""


@dataclass(frozen=True)
class Mention:
    start: int
    end: int
    raw_hash: str
    unit: Unit
    pointer: str
    relation: str
    old: bool


def number(raw):
    return re.sub("[제조항호]", "", raw or "").replace("의", "-")


def scan(text, offset=0):
    positions = [i for i, c in enumerate(text) if not SPACES.fullmatch(c)]
    s = "".join(text[i] for i in positions)
    pos = 0
    while start := START.search(s, pos):
        i = start.start()
        m = TOKEN.match(s, i)
        pos = max(i + 1, m.end())
        law, point, article, para, item, letter, part = m.groups()
        if not (article or para or item or point or letter):
            continue
        if (
            letter
            and not (item or point)
            and letter[0] not in "가나다라마바사아자차카타파하"
        ):
            continue
        if law and s[max(0, i - 2) : i].endswith(("군", "특별", "구군")):
            law = "unknown"
        if (
            not law
            and not point
            and re.search(r"(?:법|규칙|법률|법령|령|헌법)$", s[:i])
        ):
            law = "unknown"
        a, b = positions[i], positions[m.end() - 1] + 1
        next_start = START.search(s, pos)
        role = ROLE.search(
            s[pos : min(pos + 14, next_start.start() if next_start else len(s))]
        )
        rel = role[0] if role else "citation"
        old = s[max(0, i - 1) : i] == "구" or bool(HISTORIC.search(s))
        ref = Unit(
            NAMES.get(law, law or ""),
            number(article),
            number(para),
            number(item),
            (letter or "").removeprefix("제").removesuffix("목").strip("()"),
            part or "",
        )
        yield Mention(
            offset + a, offset + b, digest(text[a:b]), ref, point or "", rel, old
        )
