"""A separate allowlist of reviewed holding spans. Never promote a raw search result.

A certificate applies to one paired issue/holding and a set of dated statutory
anchors. No answer positions, question identifiers or labels enter this file.
"""

from dataclasses import dataclass
from pathlib import Path
import json
import re
from .exam_analogies import surface
from .exam_live import digest
from .exam_independent import proof
from .exam_authorities import Unit
from .exam_elements import elements
from .exam_modality import predicate, standard

REGISTRY = Path(__file__).resolve().parents[2] / "evaluation/datasets/exam_scope_review.json"
PIN = "93b307f7ae49b2e0ede2dc970f2f5bf2fd792b6612ae0f3163356e99caa12b30"


def registry():
    data = json.loads(REGISTRY.read_text(encoding="utf8"))
    if digest(data) != PIN:
        raise ValueError("changed scope registry")
    return data


@dataclass(frozen=True)
class Reviewed:
    unit: Unit
    anchors: tuple
    text: str
    kind: str
    ranges: tuple

    def path(self, method, value):
        return dict(proof(method, value, [self.unit, *self.anchors]), ranges=self.ranges)


def verify_span(u, meta, asof):
    if (
        not u
        or not u.case
        or u.status != meta["status"]
        or u.status not in {"discovery", "precedent_review"}
        or u.ref in asof.engine.changed
    ):
        return
    if u.day > asof.engine.day or (u.day, u.ref) != (meta["day"], meta["docket"]):
        return
    if digest([u.source, u.ref, u.day, u.title, u.text]) != meta["source"]:
        return
    anchors = tuple(asof.units.get(k) for k in meta["anchors"])
    if not anchors or not all(anchors):
        return
    if {v.key: digest(surface(v.text)) for v in anchors} != meta["laws"]:
        return
    s = surface(u.text)
    prior = 0
    parts = []
    for a, b in meta["ranges"]:
        if not prior <= a < b <= len(s):
            return
        prior = b
        parts.append(s[a:b])
    excerpt = "".join(parts)
    if not parts or digest(excerpt) != meta["span"]:
        return
    return Reviewed(u, anchors, excerpt, meta["kind"], tuple(map(tuple, meta["ranges"])))


def expression(text):
    # Scope-local orthographic alternatives. Never remove a party, negation,
    # exception, evidentiary threshold or deadline for a partial match.
    s = surface(text)
    for a, b in (
        ("형사소송법제244조의4제3항및제1항", "형사소송법제244조의4제3항제1항"),
        ("공소권의남용", "공소권남용"),
        ("공소제기의효력", "공소제기효력"),
        ("할수있는것이고", "할수있으며"),
        ("행사라고함은", "행사라함은"),
        ("경우에이를", "경우에는이를"),
        ("경우에는특별한사정", "경우특별한사정"),
        ("심판을해야", "심판해야"),
        ("하지아니한", "하지않은"),
        ("항고로써불복", "항고로불복"),
        ("할수도있다", "할수있다"),
        ("간주된다고하더라도", "간주되더라도"),
        ("여전히그물품", "그물품"),
        ("그압수해제된물품", "그물품"),
        ("병합되어심리", "병합심리"),
        ("계속된이상그후", "계속되었지만그후"),
        ("종결되었다하더라도", "종결되었다면"),
        ("여전히유지된다", "유지된다"),
        ("보고서가있더라도", "보고서로써"),
        ("다고하더라도절차상", "다고하여절차상"),
        ("제출된경우에법원이", "제출된경우법원은"),
        ("뿐이고그에따라", "뿐이므로"),
        ("적용된다고보는것이타당하다", "적용된다"),
    ):
        s = s.replace(a, b)
    return s


def same_scope(source, claim):
    a, b = expression(source), expression(claim)
    if a == b:
        return True
    p, q = predicate(a), predicate(b)
    if p.mode and q.mode and p.body == q.body:
        return p.compare(q)
    # These are factual oppositions, not changes in modality.
    for x, y in (
        ("유지된다", "유지되지않는다"),
        ("포함된다", "포함되지않는다"),
        ("적용된다", "적용되지않는다"),
        ("해당한다", "해당하지않는다"),
    ):
        if (a.endswith(x) and b == a[: -len(x)] + y) or (a.endswith(y) and b == a[: -len(y)] + x):
            return False


def separate_appeal(s, t):
    # A wrong classification AND its opposite remedy. Both must match the
    # same order and procedural condition. One word of overlap is insufficient.
    a = re.fullmatch(
        r"(.+결정은)형사소송법제403조가규정하는(.+결정)에해당하는것이아니므로(.+때에는)같은법제402조에의한(.+?)고보아야할것이다",
        s,
    )
    if not a:
        return
    head, category, condition, remedy = a.groups()
    prefix = head + category + "이므로" + condition
    if t.startswith(prefix) and same_scope(remedy, t[len(prefix) :]) is False:
        return False


def match(item, claim, category=""):
    s = item.text
    t = surface(claim)
    k = item.kind
    if category:
        if standard(category) != "엄격한증명의대상":
            return
        if k == "territory":
            # Require the foreign offender and locus, not merely a question about foreign law.
            m = re.fullmatch(r"외국인의국외범\(형법제(\d+)조\)에해당되는사실이(.+)는지여부", t)
            if (
                m
                and s.startswith("형법제" + m[1] + "조본문에의하여외국인이대한민국영역외")
                and s.endswith(m[2] + "는지는엄격한증명에의하여검사가이를증명해야한다")
            ):
                return True
        if k == "witness":
            m = re.fullmatch(
                r"참고인진술조서의증거능력에관하여참고인의진술이(.+)하에서행하여졌다는사실", t
            )
            if (
                m
                and s.startswith("형사소송법제312조제4항에서" + m[1] + "란")
                and s.endswith("엄격한증명을요하지아니하고자유로운증명으로족하다")
            ):
                return False
        if k == "confiscation":
            # Only the two enumerated objects, no extension to criminal liability.
            head, sep, end = s.partition("은엄격한증명을")
            if (
                sep
                and end == "필요로하지않는다"
                and t.removesuffix("등몰수·추징의사유") == head.replace("몰수추징의", "몰수의")
            ):
                return False
        if k != "proof_standard":
            return
        target = s.partition("는적법한증거조사를거친")
        if target[1] and target[0] == t and target[2].endswith("엄격한증명으로증명되어야한다"):
            return True
        return
    if k == "citation":
        return
    if k == "appeal":
        return separate_appeal(s, t)
    if k == "reason":
        # A false explicit reason refutes the conjunction. Never derive a
        # positive conclusion about a procedure from a true reason alone.
        if not s.endswith("에도미치는것이므로"):
            return
        prefix = s.removesuffix("에도미치는것이므로") + "에는미치지않으므로"
        if t.startswith(prefix):
            tail = t[len(prefix) :]
            title = surface(item.unit.title)
            if (
                "항소심에서" in title
                and "병합된사건" in title
                and tail.startswith("항소심에서")
                and "변호인이없는다른사건이병합된경우" in tail
                and tail.endswith("병합된사건에관한소송기록접수통지를하지않아도된다")
            ):
                return False
        return
    if k == "because":
        if not s.endswith("해야하므로"):
            return
        s = s.removesuffix("하므로") + "한다"
    if k == "omission":
        before, sep, after = s.partition("것준항고")
        if not sep or "고소인또는고발인" not in surface(item.unit.text):
            return
        allowed = [
            before + "것에대하여" + who + "준항고" + after for who in ("고소인은", "고발인은")
        ]
        if any(expression(x) == expression(t) for x in allowed):
            return True
        return
    if k == "notice":
        if not all(ref in s for ref in ("제262조제1항", "제262조제2항제2호")):
            return
        s = s.replace("송부받았음에도송부받은", "송부받은").replace(
            "형사소송법제262조제2항제2호에서정한공소제기결정", "공소제기결정"
        )
    if k in ("scope", "statute"):
        u = item.anchors[0]
        article = "제" + u.ref.replace("-", "조의") + ("" if "-" in u.ref else "조")
        if article not in surface(item.unit.title + item.unit.text):
            return
        if k == "scope":
            prefix = "“" + surface(u.text) + ".”라는형사소송법규정은"
        else:
            prefix = "형사소송법" + article + "(" + surface(u.text) + ")의규정은"
            s = s.removeprefix("위규정은")
        if not t.startswith(prefix):
            return
        t = t[len(prefix) :]
    return same_scope(s, t)


class ScopeReview:
    def __init__(self, asof):
        self.asof = asof
        self.items = {}
        for key, meta in registry().items():
            u = asof.engine.sources.get(key)
            if u and u.key == key and (item := verify_span(u, meta, asof)):
                self.items[key] = item

    def search(self, hits, claim, category=""):
        out = []
        for hit in hits:
            item = self.items.get(hit["id"])
            if not item:
                continue
            value = match(item, claim, category)
            if value is not None:
                path = item.path("reviewed_" + item.kind, value)
                path["scope"] = elements(item.text).differences(elements(claim))
                out.append(path)
        return out

    def provenance(self, path):
        trace = []
        for key, h in zip(path["ids"], path["hashes"], strict=True):
            if key in self.items:
                obj = self.items[key]
                u = obj.unit
                if (
                    self.asof.engine.sources.get(key) != u
                    or u.day > self.asof.engine.day
                    or u.ref in self.asof.engine.changed
                    or digest(u.text) != h
                    or not all(x.key in path["ids"] for x in obj.anchors)
                ):
                    return
                trace.append(dict(id=key, source=u.source, day=u.day, span=digest(obj.text)))
            else:
                entry = self.asof.provenance(dict(ids=[key], hashes=[h]))
                if not entry:
                    return
                trace.extend(entry)
        return trace or None
