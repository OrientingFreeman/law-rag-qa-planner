"""257. Source-side extraction. Query text and exam metadata never enter compilation."""

from dataclasses import dataclass
import re
from .exam_live import digest
from .reuse_rules import Registry


@dataclass(frozen=True)
class Rule:
    kind: str
    subject: str
    conditions: tuple[str, ...]
    effect: str
    authority: tuple[dict, ...]

    def identity(self):
        return digest([self.kind, self.subject, self.conditions, self.effect, self.authority])


GUARD = re.compile(
    "경우에는|때에는|경우에만|때에만|없으면|있으면|(?:하는|된|한)경우(?!에|라|외)|했을때(?!에)|없는한|한하여|한다면"
)


def split(text):
    # No token is dropped, even between nested qualifiers. Keep quoted words opaque.
    stack = []
    pairs = {"「": "」", "‘": "’", "“": "”", "(": ")", "[": "]"}
    cuts = []
    for i, ch in enumerate(text):
        if ch in pairs:
            stack.append(pairs[ch])
        elif ch in pairs.values():
            if not stack or stack.pop() != ch:
                return (), text
        elif not stack and (not cuts or i >= cuts[-1]) and (m := GUARD.match(text, i)):
            cuts.append(m.end())
    if stack or not cuts or cuts[-1] == len(text):
        return (), text
    return tuple(text[a:b] for a, b in zip([0] + cuts, cuts)), text[cuts[-1] :]


def supreme(book):
    registry = Registry(book)
    for group in registry.index.values():
        for item in group:
            text = item.location.anchor
            for path in registry.prove(text):
                if path["trace"][0]["id"] != item.trace()["id"]:
                    continue
                guards, effect = split(text)
                yield Rule("holding", item.issue, guards, effect, tuple(path["trace"]))


def compact(s):
    return re.sub(r"\([一-龥]+\)|(?<!\d),|,(?!\d)|\s", "", s)


def shared(k, doc, pattern):
    # Both the official summary and the adjudicating court's reasoning must
    # independently contain these named roles, not merely a shared keyword.
    hits = []
    for field in ("summary", "reasons"):
        matches = list(re.finditer(pattern, compact(doc[field])))
        if len(matches) != 1:
            return
        hits.append(matches[0])
    if hits[0].groupdict() != hits[1].groupdict():
        return
    return hits[0].groupdict(), dict(
        id=k,
        ref=doc["ref"],
        day=doc["day"],
        document=digest(doc),
        summary=hits[0].span(),
        reasons=hits[1].span(),
        hash=digest([m[0] for m in hits]),
    )


BASIS = (
    r"(?P<right>[가-힣]{3,22}권리)는주로(?P<benefit>[가-힣]{2,16}의이익)을보호하기위하여"
    r"인정된기본권이지만동시에(?P<interests>[가-힣·]{8,96})에도근거가있기때문에"
)
SYSTEM = r"(?P<scope>소송절차의전반에걸쳐)기본적으로(?P<main>[가-힣]{2,12}주의)소송구조를취하고있는것으로이해되"
WITNESS = (
    r"형사소송구조상(?P<actor>[가-힣]{2,12})[은는]당사자가아닌제3자의지위에있을뿐만아니라"
    r"나아가(?P=actor)의증언에대하여(?P<holder>[가-힣]{2,16})[은는](?P<right>[가-힣]{2,12}권)을보장받고있다는점에서"
    r"(?:\(형사소송법제161조의2\))?이사건법률조항에의하여(?P=actor)의증인적격을인정한다하더라도"
    r"(?:이를가리켜)?(?P<norm>[가-힣]{2,10}의원칙)에반한다거나[^.]{1,65}말할수는없다"
)


def constitutional(k, doc):
    # Extract interpretive propositions only. Do not revive the challenged legislation.
    if pair := shared(k, doc, BASIS):
        a, ref = pair
        yield Rule("basis", a["right"], (a["benefit"],), a["interests"], (ref,))
    if pair := shared(k, doc, SYSTEM):
        a, ref = pair
        subject = re.search(r"우리나라([가-힣]+법)은그해석상" + a["scope"], compact(doc["summary"]))
        if subject and "현행" + subject[1] + "은" in compact(doc["reasons"]):
            yield Rule("primary", subject[1], (a["scope"],), a["main"], (ref,))
    if pair := shared(k, doc, WITNESS):
        a, ref = pair
        actor = a["actor"]
        subset = "수사담당" + actor
        if all(subset in compact(doc[f]) for f in ("summary", "reasons")):
            yield Rule("witness", actor, (subset, a["holder"], a["right"]), a["norm"], (ref,))
