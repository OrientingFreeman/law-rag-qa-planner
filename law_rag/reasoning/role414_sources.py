"""412. Check ordered lists and limits against intact reasons and dated law."""

from dataclasses import asdict, replace
import re
from .align304_sections import restore, LETTERS
from .auto298_text import paragraphs, NEXT_LIMIT
from .ratio396_read import contested
from .ratio396_spans import clauses, numbered
from .link402_cite import verify
from .link402_quote import constitution
from .route372_scope import statute
from .syntax322_index import usable
from .match366_frame import surface, digest
from .role414_conditions import Test, PART, event, BLOCK
from .role414_voice import modal


def shared(d, h):
    """Read explicit joint labels such as 가.나. and reject ambiguous mappings."""
    a, b = restore(d["issue"]), restore(d["summary"])
    if (
        not h.number
        or not all(re.match(r"^\s*가\.\s+", d[k]) for k in ("issue", "summary"))
        or len(a.items) != len(b.items)
        or not 1 <= h.number <= len(a.items)
    ):
        return
    fields = dict(issue=a.items[h.number - 1], summary=b.items[h.number - 1])
    if digest(fields[h.lane].raw) != h.stamp:
        raise ValueError("changed joint reference")
    selected = []
    seen = set()
    for section in d["articles"].split("/"):
        m = re.fullmatch(r"\s*((?:[" + LETTERS + r"]\.)+)\s+(.+?)\s*", section)
        if not m:
            return
        labels = [LETTERS.index(c) + 1 for c in m[1][::2]]
        if sorted(set(labels)) != labels or max(labels) > len(a.items):
            return
        seen.update(labels)
        if h.number in labels:
            selected.append(m[2])
    if not selected or seen != set(range(1, len(a.items) + 1)):
        return
    return fields, ", ".join(selected)


def citation(d, h):
    fields = numbered(d, h)
    if fields and fields["summary"]:
        return fields, fields["articles"].raw
    if h.number and re.match(r"^\s*(?:[" + LETTERS + r"]\.){2,}", d["articles"]):
        return shared(d, h)


GROUND = re.compile(
    PART
    + r"하거나,?(?P<other>[가-힣·]{2,42}?)(?:이|가)(?:다시)?(?P=process)에(?P=verb)하였다는(?:이유|사정)만으로(?:바로)?그(?P=process)[이가](?P<quality>위법|부적법|무효)하다(?:거나그에따른[가-힣·]{3,56}없다)?고볼수(?:는)?없다"
)


def limited(issue, note):
    m = GROUND.fullmatch(note)
    if not m or BLOCK.search(m["agent"] + m["other"]):
        return
    # The topic must identify BOTH alternatives and the same process.
    # Only project the first explicitly stated ground. The second qualifier
    # and any further conclusion cannot become premises by substitution.
    prefix = m["agent"] + "또는" + m["other"]
    titles = {prefix, re.sub(r"^([가-힣]{2,10})의(?=[가-힣]+자인)", r"\1", prefix)}
    if issue not in {
        s + p + m["verb"] + "한" + m["process"] + "의적법여부"
        for s in titles
        for p in ("이", "가")
    }:
        return
    if m["quality"] != "위법":
        return
    return (Test(event(m), m["quality"], "", "sufficient", False),)


ORDERED = re.compile(
    r"(?P<act>[가-힣]{3,20}행위)[이가](?P<cause>[가-힣]{2,10})(?:으)?로인하여행하여진경우,?"
    r"(?P<why>(?:[가-힣]{5,110}므로)?)"
    r"(?P=cause)에의한(?P<subject>[가-힣]{2,14}행위)[이가](?P<effect>[가-힣]{2,9})(?:으)?로되기위하여(?:서)?는"
    r"첫째(?P<one>[^,]{3,130}),둘째(?P<two>[^,]{3,130}),셋째(?P<three>[^,]{3,130})등세가지요건을필요로한다"
)


def required(issue, note):
    m = ORDERED.fullmatch(note)
    if (
        not m
        or not m["act"].endswith(m["subject"])
        or BLOCK.search(m["why"])
        or re.search(r"경우|한해|그때|사안|한하여|한정|외에는|때에는", m["why"])
    ):
        return
    title = re.fullmatch(
        r"([가-힣]+?)(?:으)?로인하여행하여진([가-힣]+?)[이가]([가-힣]+?)(?:으)?로(?:인정)?되기위한요건",
        issue,
    )
    if not title or title.groups() != (m["cause"], m["act"], m["effect"]):
        return
    facts = []
    for part in (m["one"], m["two"], m["three"]):
        if re.search(
            r"첫째|둘째|셋째|넷째|다만|예외|거나|대신|중하나|택일|[.?!]", part
        ):
            return
        match = re.fullmatch(
            m["cause"]
            + r"[이가]([가-힣]{4,50}사유로)(?:인하여)?발생하였(?:으며|고|을것)",
            part,
        )
        if match and not BLOCK.search(match[1]):
            facts.append(
                Test((m["act"], m["cause"]), m["effect"], match[1], "necessary", True)
            )
    return tuple(facts) if len(facts) == 1 else None


def paired(note, d, kind):
    if kind == "sufficient":
        for p in clauses(d):
            if p.kind == "principle" and p.text == note:
                yield p.start, p.end
        return
    # A dependent lead-in is licensed only by a complete numbered rule
    # independently preserved in the issue and summary.
    parts = paragraphs(d)
    for i, p in enumerate(parts):
        if p.kind not in ("principle", "dependent"):
            continue
        if i + 1 < len(parts) and NEXT_LIMIT.search(surface(parts[i + 1].text)):
            continue
        raw = d["body"][p.start : p.end]
        if digest(raw) != p.fingerprint:
            raise ValueError("reason drift")
        text = surface(raw).removeprefix("이와같이").removesuffix("고해석된다")

        # Only an accusative allomorph before an explicit predicate may differ.
        def tidy(s):
            return re.sub(r"[을를](?=강조하|고려하|설명하)", "을", s)

        if tidy(text) == tidy(note):
            yield p.start, p.end


def inspect(index, h):
    if h.lane == "law":
        data = statute(index, h.key)
        if not data or not usable(data[0]):
            return "dependent_law", ()
        raw = data[0]["text"]
        if digest(raw) != h.stamp:
            raise ValueError("statute drift")
        if h.key.startswith("jury.") and "국민참여재판" not in surface(raw):
            return "jurisdiction", ()
        a = modal(raw)
        return ("modal", ((a, (data[1],)),)) if a else ("other_law", ())
    d = index.book.tl.docs.get(h.key)
    if not d or contested(d, index, h.key):
        return "review", ()
    bound = citation(d, h)
    if not bound:
        return "sections", ()
    fields, raw = bound
    title, note = (surface(fields[k].raw) for k in ("issue", "summary"))
    items = limited(title, note) or required(title, note)
    if not items:
        return "other_holding", ()
    kind = items[0].direction
    spans = list(paired(note, d, kind))
    if len(spans) != 1:
        return "not_corroborated", ()
    status, refs = verify(index, raw, d["day"], constitution)
    if not refs:
        return status, ()
    a, b = spans[0]
    unit = dict(
        id=h.key,
        day=d["day"],
        ref=d["ref"],
        document=digest(d),
        hash=digest(d["body"][a:b]),
        span=[a, b],
        citation=digest(raw),
        sections={k: v.stamp for k, v in fields.items()},
        binding=digest([asdict(t) for t in items]),
    )
    return kind, tuple((t, (unit, *refs)) for t in items)


def match(leaf, sources):
    refs = {}
    truths = set()
    for item, units in sources:
        if replace(item, sign=leaf.sign) == leaf:
            truths.add(item.sign == leaf.sign)
            refs.update((digest(u), u) for u in units)
    if len(truths) != 1:
        return ("conflict" if truths else "missing"), None, (), ()
    return (
        "bound",
        truths.pop(),
        tuple(refs[k] for k in sorted(refs)),
        ("role_alignment",),
    )
