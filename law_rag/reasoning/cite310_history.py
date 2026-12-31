"""309. Verify every observed edition, including intervening changes and ties."""

from dataclasses import dataclass
import re
from .exam_live import digest
from .passage_continuity import scope

ITEM = re.compile(r"(?:^|\s)(\d+(?:의\d+)?)[.]\s+")
LETTER = re.compile(r"(?:^|\s)([가나다라마바사아자차카타파하])[.]\s+")
CHANGE = re.compile("다만|예외|제외|단서|불구하고|원칙적으로")
EFFECT = re.compile(
    "하여야|해야|할수|할수없|아니|않|못|무효|효력|금지|허용|취소|한다|된다"
)
CONDITION = re.compile("경우|때에|때는|때에는|한하여|경우에만|한도|이내|이후|이전")


@dataclass(frozen=True)
class Move:
    law: str
    day: str
    before: str
    after: str
    authority: str


def clean(s):
    # No punctuation deletion, numeral folding, token substitution or paraphrases.
    return re.sub(r"\s+", "", re.sub(r"<(?:개정|신설)\s*[\d. ,ㆍ]+>", "", s)).replace(
        "ㆍ", "·"
    )


def changed(a, b):
    for pattern, kind in (
        (CHANGE, "exception"),
        (EFFECT, "effect"),
        (CONDITION, "condition"),
    ):
        if pattern.findall(a) != pattern.findall(b):
            return kind
    return "wording"


def segment(raw, matches, target):
    marks = list(matches.finditer(raw))
    labels = [m[1].replace("의", "-") for m in marks]
    if labels.count(target) != 1:
        return
    i = labels.index(target)
    return raw[
        marks[i].end() : marks[i + 1].start() if i + 1 < len(marks) else len(raw)
    ]


def contains(text, u, partial):
    # Select the subunit, but retain the complete parent for continuity.
    if u.item and not partial:
        text = segment(text, ITEM, u.item)
    if u.letter and text:
        text = segment(text, LETTER, u.letter)
    if not text or not text.strip():
        return False
    if u.part == "단서" and "다만" not in text:
        return False
    if u.part in ("전단", "후단") and len(re.split(r"다[.]\s+", text.strip())) < 2:
        return False
    return True


def select(v, u, article):
    if v.partial and u.law == "communications":
        if u.para or not u.item:
            return
        key = f"{article}.0.{u.item}"
        if key in v.rows:
            return [(key, v.rows[key])]
        return
    keys = [
        k
        for k in v.rows
        if k.split(".")[0] == article and (not u.para or k == article + "." + u.para)
    ]
    if not keys:
        return
    if u.item and len(keys) > 1:
        return
    return [(k, v.rows[k]) for k in sorted(keys)]


def verify(u, library, since, day, moves=()):
    versions = library.get(u.law, ())
    if not versions:
        return "unavailable", []
    first = max((v.day for v in versions if v.day <= since), default=None)
    if not first or since > day:
        return "no_edition", []
    chain = sorted(
        (v for v in versions if first <= v.day <= day), key=lambda v: (v.day, v.source)
    )
    last = None
    snapshots = []
    notes = []
    article = u.article
    for v in chain:
        # Moves must have been reviewed externally. No text similarity lookup.
        links = [
            m
            for m in moves
            if m.law == u.law
            and m.before == article
            and m.day == v.day
            and since < m.day
        ]
        if links:
            if len(links) != 1 or not links[0].authority:
                return "ambiguous_move", []
            article = links[0].after
            notes.append(links[0].authority)
        rows = select(v, u, article)
        if not rows:
            return "unit_absent", []
        current = {}
        for k, row in rows:
            text = row["text"]
            if (
                row.get("caution")
                or row.get("transition")
                or re.search(r"^\s*삭제|경과조치|적용례", text)
            ):
                return "transition", []
            if not contains(text, u, v.partial and u.law == "communications"):
                return "subunit", []
            scoped = scope(k, text) if u.law == "cpa" else text
            current[k.split(".", 1)[1]] = clean(scoped)
        if last is not None:
            if last.keys() != current.keys():
                return "structure", []
            for k, s in current.items():
                if s != last[k]:
                    return changed(last[k], s), []
        last = current
        snapshots.append((v.day, v.source, [(k, digest(r["text"])) for k, r in rows]))
    if not snapshots:
        return "no_edition", []
    h = digest(snapshots)
    return "verified", [
        dict(
            day=v.day,
            source=v.source,
            id=u.law + "." + k,
            hash=digest(r["text"]),
            history=h,
            relocations=notes,
            request=digest(u.__dict__),
        )
        for k, r in rows
    ]


def verify_all(link, library, since, day, moves=()):
    units = []
    for u in link.units:
        status, refs = verify(u, library, since, day, moves)
        if status != "verified":
            return status, []
        units.extend(refs)
    return ("verified", units) if units else ("unit_absent", [])
