"""583–588. Read general principles from dated reasons with or without a summary."""

from datetime import date
import re

from .auto298_text import paragraphs, NEXT_LIMIT, DEPENDENT
from .auto570 import Rule, SCOPE, FACT, OTHER, compact, digest
from .auto576 import analyze
from .auto582 import Reader as Hybrid
from .doctrine_lineage import relation
from .exam_precedent_sources import DOCKET, CHANGE
from .exam_reason_catalog import FORM
from .exam_doctrine import DANGER

VOICE = re.compile(
    r"원심|제1심(?:은|판결은)|하급심|주장(?:에|하|의|을)|논지|소론|항소이유|상고이유|항고이유|상고인|항고인|변론요지|기록에|공소장에기재된사실|진술하였다|판단하였다|인정하였다|주문과같이|파기한다|[甲乙丙丁]|공소외|피고인[0-9]|[“”‘’「」"
    + '"]'
)
LIMIT = re.compile(
    r"다만|제외|예외|특별한사정|원칙적|불구하고|한하지|달리볼|없는한|아닌한|그러나|반면|그러하지|단서|개정되기전"
)
LINK = re.compile(r"^(?:이경우|그경우|이러한경우|그러한경우)(?:에는|에|에도)?[,]?")
FORMAL = re.compile(
    r"(?:있다|없다|한다|된다|아니다|않는다|이다|타당하다|본다|해석된다|보아야한다)(?:\(.*참조\))?$"
)
GROUNDED = re.compile(
    r"경우|때에는|제\d+조|법원|검사|피고인|피의자|변호인|수사기관|재판장|증거|항소|상고|공소|고소|압수|영장|판결|재판|재심|공판"
)
HANGING = re.compile(
    r"^(?:이는|이를|위와|위법리|앞서|이와|그와|그중|그결과|이에|한편|그렇|또한|이점|거기|그것|그에|같은법|동법)"
)


def changes(docs):
    """First public notice of a conflicting, restricted or duplicate authority."""
    seen = set()
    hold = {}
    for d in sorted(docs, key=lambda d: (d["day"], d["key"])):
        day = d["day"]
        date.fromisoformat(day)
        ref = d["ref"]
        if ref and ref in seen:
            hold.setdefault(ref, day)
        seen.add(ref)
        for s in (d["summary"], d["body"]):
            for m in DOCKET.finditer(s):
                tail = re.split(r"(?<=다)\.|\n", s[m.end() : m.end() + 420], 1)[0]
                if relation(compact(tail)) in {"change_review", "limit_review"}:
                    hold.setdefault(m[0], day)
    return hold


def direct(d, *, short_clause=None):
    body = d["body"]
    if OTHER.search(body + d["summary"]) or CHANGE.search(compact(body)):
        return
    parts = paragraphs(dict(d, kind=d.get("kind", "")))
    pin = digest(d)
    reported = False
    for i, p in enumerate(parts):
        # A party's or lower court's account may extend across sentences.
        if re.search(
            r"^(?:이에대하여|대법원의판단|당원의판단|그러나원심|살피건대|관련법리)",
            p.text,
        ):
            reported = False
        if re.search(
            r"(?:원심|제1심|피고인|검사|변호인|상고이유|항고이유).{0,55}(?:요지|다음과같|아래와같|다음과같이주장)",
            p.text,
        ):
            reported = True
        if reported:
            continue
        if p.kind != "principle" or not 16 <= len(p.text) <= 650:
            if not (
                short_clause
                and p.kind == "other"
                and 12 <= len(p.text) < 18
                and short_clause(p.text)
            ):
                continue
        if (
            VOICE.search(p.text)
            or FACT.search(p.text)
            or DANGER.search(p.text)
            or HANGING.search(p.text)
        ):
            continue
        if DEPENDENT.search(p.text) or not GROUNDED.search(p.text):
            continue
        last = i
        # A demonstrative may attach to the immediately preceding principle only.
        # Keep both sentences as one proposition, preserving the intervening text.
        if i + 1 < len(parts) and LINK.match(parts[i + 1].text):
            last += 1
            between = body[p.end : parts[last].start]
            if (
                not re.fullmatch(r"[.。]\s*", between)
                or parts[last].kind != "dependent"
            ):
                continue
        following = parts[last + 1].text if last + 1 < len(parts) else ""
        if (
            NEXT_LIMIT.search(following)
            or LINK.match(following)
            or following.startswith(("반면", "단서", "그렇지만"))
        ):
            continue
        text = body[p.start : parts[last].end]
        s = compact(text)
        if VOICE.search(s) or FACT.search(s) or LIMIT.search(s) or DANGER.search(s):
            continue
        if not FORMAL.search(s) or not (
            FORM.search(s)
            or re.search("아니한다|인정|적법|위법|해당|필요|없다|금지|무효", s)
        ):
            continue
        cut = SCOPE.search(text)
        a = p.end - p.start if last != i else cut.end() if cut else 0
        yield Rule(
            d["key"],
            d["day"],
            pin,
            p.start,
            text,
            text[:a],
            text[a:].lstrip(".。 ,\n"),
            (),
        )


class Reader(Hybrid):
    stage = 588

    def __init__(self, docs):
        docs = list(docs)
        self.holds = changes(docs)
        super().__init__(docs)

    def extract_rules(self, doc):
        yield from direct(doc)

    def active(self, r, day):
        return not r.barriers and r.day <= day < self.holds.get(
            self.docs[r.key]["ref"], "9999-12-31"
        )

    def candidates(self, q, hits):
        found = False
        for k in hits:
            for r in self.rules[k]:
                if self.active(r, q.day):
                    yield r
                    if self.relation(q.text, r) is not None:
                        found = True
        if found:
            for r in self.by_scope.get(analyze(q.text)[0], ()):
                if r.key not in hits and self.active(r, q.day):
                    yield r
