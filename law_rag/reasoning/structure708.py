"""Source-bound structural review. Offsets are Unicode code points."""

from dataclasses import dataclass
import re
from . import grounded640 as g
from .auto570 import compact


def route(text):
    t = compact(text)
    if re.search("같이(?:판결|결정)한다$", t):
        return "order"
    if re.search(
        r"(?:주장|상고이유|논지|소론).{0,40}(?:이유가?없다|받아들일수없다|있다|아니다)$",
        t,
    ):
        return "argument"
    if re.search(r"(?:규정하고있다|규정한다|정하고있다)$", t):
        return "quotation"
    if re.search(r"(?:하였다|되었다|사실이인정된다|알수있다)$", t):
        return "history"
    return (
        "topic"
        if any("topic_only" in p.issues for p in g.extract_claim(text))
        else "other"
    )


@dataclass(frozen=True)
class View:
    flat: str
    index: tuple[int, ...]

    def original(self, a, b):
        if not 0 <= a < b <= len(self.index):
            raise ValueError("invalid boundary")
        return self.index[a], self.index[b - 1] + 1


def surface(text):
    pairs = {"(": ")", "[": "]", "「": "」", "“": "”", "‘": "’", "『": "』", "〈": "〉"}
    stack = []
    letters = []
    indices = []
    for i, ch in enumerate(text):
        if ch.isspace():
            continue
        if ch in pairs:
            stack.append(pairs[ch])
        letters.append("■" if stack else ch)
        indices.append(i)
        if ch in pairs.values() and (not stack or stack.pop() != ch):
            return None
    if not stack:
        return View("".join(letters), tuple(indices))


PATTERNS = {
    "effect": g._PRED.pattern
    + r"|속한다|사유가되지|이유가되지|수없으며|하여서는아니|잘못이없|부정된다|할수(?:는)?(?:있|없)|될수(?:는)?(?:있|없)|야(?:만)?(?:하|한다|할)|아니(?:다|라고)|못한다|인정(?:된|할)|허용|무효|위법|적법|해당(?:하|한|되)|효력(?:이|을)(?:있|없|발생)|필요가(?:있|없)",
    "topic": r"(?:은|는)(?!데|바|것|경우|때)",
    "conditional": g._BOUNDARY.pattern,
    "rationale": r"(?:이|으|하|되|했|였|있|없|었|되었|않|되)는?므로|것이어서|것인바|것이기에|따라서|그러므로",
}


def markers(text):
    v = surface(text)
    if not v:
        return
    for kind, pattern in PATTERNS.items():
        for m in re.finditer(pattern, v.flat):
            a, b = v.original(*m.span())
            if kind != "topic" or text[b : b + 1].isspace():
                yield kind, a, b


GUARDS = {"conditional"}


def sentences(text):
    v = surface(text)
    if not v:
        return
    start = 0
    for m in re.finditer(r"다[.]|$", v.flat):
        stop = m.end()
        if start < stop:
            yield v.original(start, stop)
        start = stop


def segments(text, side, *, support=False):
    result = {"guards": [], "effects": []}
    for a, b in sentences(text):
        tokens = list(markers(text[a:b]))
        ends = [i for k, i, j in tokens if k == "effect"]
        cuts = [
            j
            for k, i, j in tokens
            if k in GUARDS and i >= 3 and any(x >= j for x in ends)
        ]
        if not cuts and support:
            cuts = [
                j
                for k, i, j in tokens
                if k == "rationale" and i >= 3 and any(x >= j for x in ends)
            ]
        if not cuts:
            continue
        j = a + max(cuts)
        result["guards"].append((a, j))
        result["effects"].append((j, b))
    return result


JOIN = r"[，,]|(?:하|되|있|없|였|했|받|었|았|않|이)(?:고|으며)|(?:하고|하며|거나|또는|및|그러나|다만)"


def split(text, a, b):
    view = surface(text[a:b])
    if not view:
        return
    i = a
    for m in re.finditer(JOIN, view.flat):
        if (
            m.start()
            and m.end() < len(view.flat)
            and view.flat[m.start() - 1].isdigit()
            and view.flat[m.end()].isdigit()
        ):
            continue
        j = a + view.index[m.end() - 1] + 1
        if j - i >= 4:
            yield i, j
            i = j
    if text[i:b].strip(" ,.，"):
        yield i, b


def atoms(text, side):
    return {
        k: [span for a, b in chunks for span in split(text, a, b)]
        for k, chunks in segments(text, side, support=True).items()
    }


def trim(t, a, b):
    sub = t[a:b]
    left = re.match(
        r"^[ ,，]*(?:(?:따라서|그러므로|또한|그러나|결국|한편|즉|다만)\s+)?", sub
    ).end()
    right = re.search(
        r"(?:\s*\([^()]{0,250}(?:판결|결정|참조)[^()]{0,25}\))?[. ,，]*$", sub
    ).start()
    return a + left, a + right


def trimmed(t, side):
    return {
        k: [
            (i, j)
            for a, b in chunks
            for i, j in [trim(t, a, b)]
            if len(compact(t[i:j])) >= 3
        ]
        for k, chunks in atoms(t, side).items()
    }


def filtered(t, side):
    spans = trimmed(t, side)
    spans["effects"] = [
        (a, b)
        for a, b in spans["effects"]
        if any(k == "effect" for k, _, _ in markers(t[a:b]))
    ]
    return spans


LOCATOR = r"제\d+(?:심|조(?:의\d+)?(?:제\d+항)?(?:제\d+호)?)"


def with_refs(t, side):
    spans = filtered(t, side)
    v = surface(t)
    if v:
        slots = spans["guards"]
        for m in re.finditer(LOCATOR, v.flat):
            a, b = v.original(*m.span())
            if any(i <= a and b <= j and j - i >= 3 * (b - a) for i, j in slots):
                slots.append((a, b))
    return spans


def shared(t, side, other):
    spans = filtered(t, side)
    common = set(re.findall(LOCATOR, compact(other)))
    for a, b in with_refs(t, side)["guards"]:
        if (a, b) not in spans["guards"] and compact(t[a:b]) in common:
            spans["guards"].append((a, b))
    return spans


def boundaries(tokens):
    for idx, (word, tag, a, b) in enumerate(tokens):
        if tag == "JKS" and idx and g._PARTIES.fullmatch(tokens[idx - 1][0]):
            yield tokens[idx - 1][2]
        if (
            idx
            and word in {"후", "이후", "당시", "전", "때", "직후"}
            and tokens[idx - 1][1] == "ETM"
        ):
            yield b
        if (
            word == "도"
            and idx >= 2
            and tokens[idx - 1][0] == "에"
            and tokens[idx - 2][1] == "ETN"
        ):
            yield b
        if tag == "EC" and word in {
            "고",
            "어서",
            "며",
            "으며",
            "거나",
            "므로",
            "으므로",
            "더라도",
            "다면",
            "면",
        }:
            yield b


def refined(text, side, tokens):
    spans = filtered(text, side)
    view = surface(text)
    if not view:
        return spans
    visible = {i for i, c in zip(view.index, view.flat) if c != "■"}
    cuts = sorted(set(boundaries(tokens)) & (visible | {i + 1 for i in visible}))
    guards = []
    for a, b in spans["guards"]:
        i = a
        for j in cuts:
            if i < j < b and min(len(compact(text[i:j])), len(compact(text[j:b]))) >= 5:
                guards.append(trim(text, i, j))
                i = j
        guards.append(trim(text, i, b))
    spans["guards"] = guards
    return spans


def link(q, s, src, dst, minimum=0.0):
    result = []
    for a in src:
        ranked = sorted(
            (
                (g.similarity(compact(q[slice(*a)]), compact(s[slice(*b)])), b)
                for b in dst
            ),
            reverse=True,
        )
        if not ranked or ranked[0][0] <= minimum:
            continue
        if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
            continue
        result.append((a, ranked[0][1]))
    return result


def mutual(q, s, src, dst, minimum=0.0):
    reverse = {(a, b) for b, a in link(s, q, dst, src, minimum)}
    return [pair for pair in link(q, s, src, dst, minimum) if pair in reverse]


def selective(q, s, src, dst):
    return link(q, s, src, dst, minimum=0.25)


def anchors(q, s):
    return [
        ((a.claim.start, a.claim.end), (a.law.start, a.law.end))
        for a in g.anchors(q, s)
    ]


def classify(q, span, slots):
    a, b = span
    roles = {
        k for k in slots for i, j in slots[k] if 2 * (min(b, j) - max(a, i)) > b - a
    }
    if len(roles) == 1:
        return next(iter(roles))
    if any(k == "effect" for k, _, _ in markers(q[a:b])):
        return "effects"
    return None


def supported(q, s):
    hits = anchors(q, s)
    lengths = [len(compact(q[slice(*a)])) for a, _ in hits]
    if max(lengths, default=0) >= 10 or (len(hits) >= 2 and sum(lengths) >= 13):
        return hits
    return []


from .auto570 import REASONS, OTHER, digest
from .semantic650 import Span

END = re.compile(
    r"다\s*(?:\([^()\n]{0,260}(?:판결|결정|참조)[^()\n]{0,25}\)\s*)?\.(?=\s|$)"
)


def passages(body):
    """Independent review pool. Stop before any separate opinion."""
    marker = REASONS.search(body)
    if not marker:
        return
    start = marker.end()
    end = min(
        [
            m.start()
            for regex in (OTHER, re.compile("【|대법관\\s"))
            if (m := regex.search(body, start))
        ]
        + [len(body)]
    )
    doc = digest(body)
    for line in re.compile(r"[^\n]+").finditer(body, start, end):
        a = line.start()
        for m in END.finditer(body, a, line.end()):
            b = m.end()
            while a < b and body[a].isspace():
                a += 1
            if 12 <= b - a <= 1024:
                yield Span(a, b, body[a:b], doc).verify(body)
            a = b


def clean(q, options):
    return [o for o in options if not set(o["flags"]) - {"reference"}][:10]


def fused(q, options):
    pool = [o for o in options if not set(o["flags"]) - {"reference"}]
    return sorted(pool, key=lambda o: -(o["score"] + 0.15 / (1 + o["rank"])))[:10]


def ranked(q, options):
    def score(o):
        links = supported(q, o["text"])
        share = sum(len(compact(q[slice(*a)])) for a, _ in links) / max(
            len(compact(q)), 1
        )
        return o["score"] + 0.15 / (1 + o["rank"]) + 0.35 * share

    return sorted(fused(q, options), key=score, reverse=True)


@dataclass(frozen=True)
class Identity:
    key: str
    document: str
    start: int
    end: int
    statement: str

    def replay(self, q, doc):
        return (
            type(self.start) is int
            and type(self.end) is int
            and self == identify(q, doc, self.start)
        )


def identify(q, doc, start):
    """Textual identity only. The caller independently checks time and eligibility."""
    from .evidence658 import warnings

    if type(start) is not int or not q or route(q) not in {"topic", "other"}:
        return
    body = doc["body"]
    for p in passages(body):
        if p.start == start and q == p.text and not any(warnings(body, p)):
            return Identity(doc["key"], p.document, p.start, p.end, digest(q))
