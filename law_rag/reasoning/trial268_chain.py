"""266. Closed, signed derivations. Documents supply edges and facts supply their inputs."""

from dataclasses import dataclass
import re

from .exam_live import digest
from .meaning_norm import proof
from .ratio_sections import readings
from .trial268_match import Fact, status


@dataclass(frozen=True)
class Edge:
    needs: tuple[Fact, ...]
    result: Fact
    sources: tuple[dict, ...]


def derive(facts, edges, target, day):
    """Compute closure, including counterevidence. Require every leaf and reject cycles."""
    if not facts or not edges or len({e.result.name for e in edges}) < 1:
        return
    known = set(facts)
    parents = {}
    for e in edges:
        if not e.needs or not e.sources or any(not s["hash"] or s["day"] > day for s in e.sources):
            raise ValueError("unbound edge")
    while True:
        before = len(known)
        for e in edges:
            if set(e.needs) <= known and e.result not in known:
                parents[e.result] = e
                known.add(e.result)
        if before == len(known):
            break
    if any(status(f, known) == "conflict" for f in known):
        return
    if status(target, known) not in ("met", "failed"):
        return
    answer = next(f for f in known if f.name == target.name)
    if answer not in parents:
        return
    used = set()
    trace = []

    def visit(f):
        if f in used:
            return
        used.add(f)
        if f in parents:
            e = parents[f]
            for child in e.needs:
                visit(child)
            trace.append(
                dict(
                    input=[(x.name, x.sign) for x in e.needs],
                    output=(f.name, f.sign),
                    sources=[digest(s) for s in e.sources],
                )
            )

    visit(answer)
    if not set(facts) <= used:
        return
    return answer == target, trace


# Manual section review applies only to these exact documents. The issue and majority
# must both witness each rule. Reopen a changed edition for fresh review.
DOCUMENTS = {
    "p178136": (
        "retrial",
        "82900b36fdbd81ee96e7346db28cd39fa83dd73eed0b7e32a1cbdccc40b4bc93",
        "420.0",
        "유죄의확정판결",
    ),
    "p225459": (
        "joinder",
        "9dc0b8b5cd4498ed519970b7301ef85ab6bb6e6fd21e69cf21e2c592f8870c20",
        "364-2.0",
        "공동피고인",
    ),
    "p157286": (
        "appeal",
        "34ff1d7c12da02eb35b511da14dcb8b684b1876983e4f22d969c399384b1824b",
        "383.0",
        "상고이유",
    ),
}


def witness(kind, issue, summary, majority):
    if kind == "retrial":
        s = "특별사면으로형선고의효력이상실된유죄의확정판결"
        result = "형사소송법제420조의‘유죄의확정판결’에해당하여재심청구의대상이될수있"
        if not (
            s + "이" + result + "는지여부(적극)" in issue
            and s + "도" + result + "다" in summary
            and re.search("96도2153판결.{0,50}2010모24결정.{0,33}이를변경한다", majority)
        ):
            return
        return "따라서" + s + "도" + result + "다고해석함이타당하다"
    if kind == "joinder":
        s = "위규정은공동피고인사이에서파기의이유가공통되는해당범죄사실이동일한소송절차에서병합심리된경우에만적용"
        phrase = s + "된다고보는것이타당하다"
        if "형사소송법제364조의2의취지및" + s + "되는지여부(적극)" in issue and phrase in summary:
            return phrase
    if kind == "appeal" and "사유를상고이유로삼을수있는지여부(소극)" in issue:
        return "상고심은항소법원판결에대한사후심이므로항소심에서심판대상이되지않은사항은상고심의심판범위에들지않는것이어서피고인이항소심에서항소이유로주장하지아니하거나항소심이직권으로심판대상으로삼은사항이외의사유에대하여는이를상고이유로삼을수없는바"


def authorities(book):
    for key, (kind, pin, statute, token) in DOCUMENTS.items():
        d = book.tl.docs.get(key)
        if (
            not d
            or d["day"] > book.day
            or digest(d) != pin
            or d["ref"] in book.tl.held
            or book.alerts.get(key)
        ):
            continue
        parts = readings(d["body"]).split("【이유】")
        if len(parts) != 2:
            continue
        main = re.split("반대의견|별개의견|보충의견", parts[1], maxsplit=1)[0]
        needle = witness(kind, readings(d["issue"]), readings(d["summary"]), main)
        law = book.law(statute, token, since=d["day"])
        if not needle or main.count(needle) != 1 or not law:
            continue
        start = main.index(needle)
        yield kind, (
            dict(
                id=key,
                ref=d["ref"],
                day=d["day"],
                document=pin,
                majority=(start, start + len(needle)),
                hash=digest(needle),
            ),
            law,
        )


def path(scene, name, inputs, edges, target, refs, day):
    outcome = derive(inputs, edges, target, day)
    if outcome:
        truth, steps = outcome
        return dict(
            proof("", name, truth, refs, steps=steps, facts=[r.bind() for r in scene.facts]),
            query=scene.query,
        )


def statutory(scene, graph, comparisons):
    for match in comparisons:
        if not match["exact"] or set(match["guards"]) != {"met"}:
            continue
        direction = {"entailment": True, "contradiction": False}.get(match["relation"])
        if direction is None:
            continue
        rule = graph.validate(match["node"])
        leaves = tuple(Fact(i) for i in match["witnesses"])
        scope = Fact("conditions_met")
        edges = [
            Edge(leaves, scope, rule.authority),
            Edge((scope,), Fact("effect"), rule.authority),
        ]
        yield path(
            scene,
            "applied_statute",
            leaves,
            edges,
            Fact("effect", direction),
            rule.authority,
            graph.day,
        )


def opinions(scene, sources, day, quotation):
    s = (
        readings(scene.effect.value).removeprefix("이경우")
        if scene.facts
        else readings(scene.effect.value)
    )
    intro = r"(?:「형사소송법」|형사소송법)"
    # A loss of the effect of the sentence must be express. An amnesty alone is insufficient.
    premise = r"특별사면으로형선고의효력이상실된유죄의확정판결"
    if "retrial" in sources:
        refs = sources["retrial"]
        facts = tuple(readings(v) for v in scene.resolved() or ())
        full = re.fullmatch(
            premise
            + r"[은도](?:"
            + intro
            + r"제420조의‘유죄의확정판결’에해당하(?:므로|여))?재심청구의대상이될수(있다|없다)",
            s,
        )
        applied = re.fullmatch(r"(?:그|이)판결은재심청구의대상이될수(있다|없다)", s)
        if (full and not scene.facts) or (
            applied
            and facts == ("유죄판결이확정되었다", "특별사면으로그판결의형선고의효력이상실되었다")
        ):
            leaves = (Fact("final_conviction"), Fact("pardon_lost_sentence_effect"))
            middle = Fact("conviction_under_420")
            edges = [Edge(leaves, middle, refs), Edge((middle,), Fact("reviewable"), refs)]
            yield path(
                scene,
                "review_retrial",
                leaves,
                edges,
                Fact("reviewable", (full or applied)[1] == "있다"),
                refs,
                day,
            )
    if scene.facts:
        return
    if "joinder" in sources:
        m = re.fullmatch(
            intro
            + r"제364조의2(?:\(([^()]+)\))?의?규정은공동피고인사이에서파기의이유가공통되는해당범죄사실이동일한소송절차에서병합심리된경우(에만적용된다|가아니어도적용된다)",
            s,
        )
        if m and (not m[1] or m[1] == quotation):
            refs = sources["joinder"]
            leaves = (Fact("co_defendants"), Fact("shared_ground"))
            scope = Fact("common_count")
            edges = [Edge(leaves, scope, refs), Edge((scope,), Fact("joinder_required"), refs)]
            yield path(
                scene,
                "review_joinder",
                leaves,
                edges,
                Fact("joinder_required", m[2] == "에만적용된다"),
                refs,
                day,
            )
    if "appeal" in sources:
        m = re.fullmatch(
            r"(?:항소인|피고인)이항소이유로주장하거나항소심이직권으로심판대상으로삼아판단한사항이외의사유는상고이유로삼을수(없|있)고이를상고심의심판범위에포함시키는것은상고심의사후심구조에(반한다|반하지않는다)",
            s,
        )
        if m:
            refs = sources["appeal"]
            leaves = (Fact("raised", False), Fact("reviewed_ex_officio", False))
            outside = Fact("outside_appeal")
            a, b = Fact("can_raise", False), Fact("inconsistent", True)
            edges = [
                Edge(leaves, outside, refs),
                Edge((outside,), a, refs),
                Edge((outside,), b, refs),
                Edge((a, b), Fact("both", m[1] == "없" and m[2] == "반한다"), refs),
            ]
            yield path(scene, "review_appeal", leaves, edges, Fact("both"), refs, day)
