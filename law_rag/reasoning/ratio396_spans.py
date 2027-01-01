"""392. Candidate clauses in reasons, with exact offsets and a veto on exceptions."""

from dataclasses import dataclass
import re
from .auto298_text import paragraphs, NEXT_LIMIT, DOCKET
from .match366_frame import surface, digest
from .align304_sections import restore

CITATION = re.compile(
    r"\((?:대법원|당원)[\d가-힣.,]{4,225}?(?:판결|결정)(?:등)?(?:참조)?\)"
)
BOUNDARY = re.compile(r"[.,]\s*한편\s+")
VETO = re.compile(
    r"이사건|이사안|공소외|기록에|위피고인|판시사실|주장한다|원심판결|인정한사실|[甲乙丙丁“”‘’\"「」]|피고인\d"
)
PREFIX = re.compile(
    r"^(?:다만|그런데|위와|이에따라|앞서|이처럼|그러한|그러나|따라서|그러므로|또한|반면|이경우|그경우|항소이유로)"
)


@dataclass(frozen=True)
class Clause:
    start: int
    end: int
    raw_hash: str
    text: str
    kind: str


def trim(raw):
    s = surface(raw)
    for m in CITATION.finditer(s):
        if not DOCKET.search(m[0]):
            continue
        tail = s[m.end() :]
        # A joined, separately cited statute may start the next rule. Never
        # truncate an exception or qualification after a trailing citation.
        if not tail or re.match(r"^할것이고,형사소송법제\d+조제\d+항은", tail):
            return s[: m.start()]
    return s


def fragments(raw):
    yield 0, raw
    for m in BOUNDARY.finditer(raw):
        if not re.search(r'["“”「」]', raw[: m.start()]):
            yield m.end(), raw[m.end() :]


def clauses(doc):
    parts = paragraphs(doc)
    for i, p in enumerate(parts):
        if p.kind not in ("principle", "application", "dependent"):
            continue
        if i + 1 < len(parts) and NEXT_LIMIT.search(surface(parts[i + 1].text)):
            continue
        raw = doc["body"][p.start : p.end]
        if digest(raw) != p.fingerprint:
            raise ValueError("changed reason")
        for delta, piece in fragments(raw):
            s = trim(piece)
            if len(s) < 15 or VETO.search(s) or PREFIX.search(s):
                continue
            yield Clause(p.start + delta, p.end, digest(piece), s, p.kind)


def numbered(doc, hit):
    layouts = {name: restore(doc[name]) for name in ("issue", "summary", "articles")}
    items = {
        name: next((i for i in layout.items if i.number == hit.number), None)
        for name, layout in layouts.items()
    }
    found = items[hit.lane]
    if not found or digest(found.raw) != hit.stamp:
        raise ValueError("changed retrieval item")
    if not items["issue"] or not items["articles"]:
        return
    if not items["summary"] and layouts["summary"].state != "missing":
        return
    return items
