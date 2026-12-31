"""336. Follow explicit references. A citation is a search edge, never a vote."""

from collections import defaultdict
from dataclasses import dataclass
import re
from .auto298_graph import ADVERSE
from .exam_live import digest
from .link334_court import corroborate, surface
from .link334_statute import text
from .syntax322_korean import ACTOR, particle
from .cite310_resolve import resolve


class Citations:
    def __init__(self, book):
        self.book = book
        self.edges = defaultdict(set)
        for later, earlier, section, span, kind, *_ in book.tl.edges:
            if kind not in ADVERSE and section == "body":
                self.edges[later].add(earlier)

    def follow(self, keys, *, laws=True):
        book = self.book
        for key in keys:
            doc = book.tl.docs.get(key)
            if not doc or key in book.alerts or doc["ref"] in book.tl.held:
                continue
            for other in sorted(self.edges.get(key, ())):
                d = book.tl.docs[other]
                if (
                    d["day"] < doc["day"] <= book.day
                    and d["ref"] in doc["body"]
                    and d["ref"] != doc["ref"]
                ):
                    yield key, other
            if not laws:
                continue
            for ref in resolve(doc["articles"]).refs:
                u = ref.unit
                if u.law != "cpa" or not u.article:
                    continue
                if u.para:
                    yield key, "cpa." + u.article + "." + u.para
                else:
                    for k in sorted(book.current["rows"]):
                        if k.startswith("cpa." + u.article + "."):
                            yield key, k

    def witnesses(self, q, graph, keys):
        claim = surface(q.text)
        if not claim:
            return
        seen = set(keys)
        for parent, key in self.follow(keys, laws=False):
            if key in seen or key not in self.book.tl.docs:
                continue
            seen.add(key)
            # A literal prefix is only a cheap negative filter when it
            # cannot be changed by any of the surface transformations.
            prefix = claim[:6]
            if (
                re.fullmatch("[가-힣]{6}", prefix)
                and "할수" not in prefix
                and prefix not in text(self.book.tl.docs[key]["summary"])
            ):
                continue
            units = corroborate(self.book, graph, key, claim)
            if units:
                yield units, digest([parent, key, self.book.tl.docs[parent]["body"]])


def paragraph(book, key):
    r = book.current["rows"].get(key)
    if not r or not key.startswith("cpa.") or r.get("transition") or r.get("caution"):
        return
    unit = book.law(key[4:], r".+")
    if unit and unit["hash"] == digest(r["text"]):
        return text(r["text"]), unit


# Capture the recipient and the locally defined object. The applicant's own
# right is never inferred from this definition, which can have a proviso.
REQUEST = re.compile(
    rf"(?P<who>{ACTOR}(?:또는{ACTOR})?)[은는](?P<actor>{ACTOR})에게"
    r"(?P<context>[가-힣]{2,36}에관한)[가-힣]+\(이하“(?P<alias>[가-힣]{2,8})”이라한다\)의목록과"
    r"(?P<scope>[가-힣]{3,48})다음(?P=alias)의(?P<act>[가-힣ㆍ]{2,22})를신청할수있다(?:[.]|$)"
)
LIMIT = re.compile(
    r"제(?P<n>\d+)항에도불구하고(?P<obj>[가-힣]+)의목록에대하여는(?P<act>[가-힣ㆍ]+)[을를]거부할수없다"
)
NOTICE = re.compile(r"(?P<time>지체없이|즉시)그이유를(?P<form>서면)으로통지하여야한다")


@dataclass(frozen=True)
class Relation:
    kind: str
    prefix: str
    result: str
    units: tuple


def relations(book, article):
    """Require one declaration and one matching refusal power, in order."""
    rows = {}
    for key in sorted(book.current["rows"]):
        if key.startswith(article + "."):
            data = paragraph(book, key)
            if not data:
                return
            rows[key.split(".")[-1]] = data
    definitions = [(n, m, u) for n, (s, u) in rows.items() if (m := REQUEST.match(s))]
    if len(definitions) != 1:
        return
    first, m, definition = definitions[0]
    actor = m["actor"] + particle(m["actor"], "은", "는")
    action = m["act"] + "를"
    denial = action + "거부하거나그범위를제한"
    powers = [
        (n, u)
        for n, (s, u) in rows.items()
        if int(n) > int(first)
        and s.startswith(actor)
        and s.endswith("때에는" + denial + "할수있다")
        and not re.search("다만|예외|제외|[.]", s)
    ]
    if len(powers) != 1:
        return
    number, power = powers[0]
    # A competing obligation or an exception elsewhere in the same
    # article defeats the single-form reading, even if it is not retrieved.
    other = [s for n, (s, _) in rows.items() if n not in (first, number)]
    competing = any(re.search("구두|예외|제외|다만|갈음|대신|특례", s) for s in other)
    notice_count = sum("이유를" in s and "통지" in s for s in other)
    list_count = sum("목록" in s and "거부" in s for s in other)
    if competing or re.search("다만[^.]*?(?:통지|거부|목록)", rows[first][0]):
        return
    base = actor + m["scope"] + m["alias"] + "의"
    for n, (s, u) in rows.items():
        if int(n) <= int(number) or not s.startswith(actor):
            continue
        units = (definition, power, u)
        override = LIMIT.fullmatch(s[len(actor) :])
        if (
            list_count == 1
            and override
            and override["n"] == number
            and override["obj"] == m["alias"]
        ):
            # Keep the operative list prohibition literally, including particles.
            rule = s.split("불구하고", 1)[1]
            yield Relation(
                "list_limit",
                base + action + "거부하는때에도",
                m["context"] + rule,
                units,
            )
        trigger = actor + denial + "하는때에는"
        if (
            notice_count == 1
            and s.startswith(trigger)
            and (notice := NOTICE.fullmatch(s[len(trigger) :]))
        ):
            prefix = (
                base
                + denial
                + "하는때에는"
                + notice["time"]
                + m["who"]
                + "에게그이유를"
            )
            yield Relation("notice", prefix, notice["form"], units)
