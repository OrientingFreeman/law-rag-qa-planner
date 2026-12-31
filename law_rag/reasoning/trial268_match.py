"""265. Signed facts. An absent guard is unknown, never proof of its opposite."""

from dataclasses import dataclass
from collections import Counter
import re

from .exam_live import digest
from .ground262_apply import scenario
from .semantics256_alignment import align, term
from .semantics256_normal import normalize


@dataclass(frozen=True)
class Fact:
    name: str
    sign: bool = True


# Each pattern consumes the entire fact. No fuzzy entity or time matching.
PAIRS = {
    "custody": (r"피고인[은이]구속(?:되어있다|되었다|됐다)", r"피고인[은이]구속되지않았다"),
    "minor": (r"피고인[은이]미성년자(?:이다|다)", r"피고인[은이](?:성년자이다|미성년자가아니다)"),
    "counsel": (r"(?:피고인에게는?)?변호인이있다", r"(?:피고인에게는?)?변호인이없다"),
    "illness": (
        r"피고인[은이]질병으로(?:인하여|인해)?출정할수없다",
        r"피고인[은이]질병에도불구하고출정할수있다",
    ),
    "before_sunset": (
        r"일몰전에검증(?:을시작|에착수)(?:하였다|했다)",
        r"일몰후에검증(?:을시작|에착수)(?:하였다|했다)",
    ),
}


def atom(s):
    for k, forms in PAIRS.items():
        for i, form in enumerate(forms):
            if re.fullmatch(form, s):
                return Fact(k, not i)
    if m := re.fullmatch(r"피고인[은이](?:만)?([1-9]\d)세이다", s):
        return Fact("age", int(m[1]) >= 70)
    if s == "피고인이70세이상이다":
        return Fact("age")
    return Fact("literal:" + s)


def status(required, facts, derived=()):
    signs = {x.sign for x in facts if x.name == required.name}
    if len(signs) > 1:
        return "conflict"
    if not signs:
        return "dependent" if required.name in derived else "missing"
    return "met" if required.sign in signs else "failed"


def predicate(s):
    t = term(normalize(s).value)
    return (t.stem, t.mode) if t else None


class Matcher:
    def __init__(self, graph):
        self.graph = graph
        self.index = {}
        for k, rule in graph.rules.items():
            if (rule.kind, rule.subject) in graph.blocked:
                continue
            guards = scenario(rule)
            target = predicate(rule.effect) if guards else None
            if not target or rule.kind not in ("statute", "item"):
                continue
            self.index.setdefault(target, []).append((k, tuple(map(atom, guards))))

    def compare(self, scene):
        result = []
        values = scene.resolved()
        if values is None:
            return result
        facts = tuple(map(atom, values))
        effect = scene.effect.value.removeprefix("이경우") if values else scene.effect.value
        if not effect:
            return result
        for k, guards in self.index.get(predicate(effect), []):
            rule = self.graph.validate(k)
            codes = [status(g, facts) for g in guards]
            exact = Counter(facts) == Counter(guards)
            relation = align(rule.effect, effect).relation
            result.append(
                dict(
                    node=k,
                    guards=codes,
                    exact=exact,
                    relation=relation,
                    witnesses=[digest((g.name, g.sign)) for g in guards],
                )
            )
        return result
