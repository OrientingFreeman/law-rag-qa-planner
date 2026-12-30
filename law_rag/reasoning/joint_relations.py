"""Whole-scope entailment and refutation. A proposed source is only a lookup key."""

from collections import defaultdict, Counter
from dataclasses import asdict
import re

from .exam_doctrine import DANGER, FACT, BACK
from .exam_entailment import YES, NO, relation
from .exam_live import digest
from .exam_modality import standard, OUTPUT, LIMIT
from .exam_elements import elements
from .rebuttal import path
from .rebuttal_alignment import BLOCK, differences
from .joint_atoms import split, compose
from .joint_meaning import normalize

CLOSED = re.compile(
    r"경우에만|때에만|한하여|한해서|에한해|오직|제외|예외|다만|불구하고|언제나|항상|준용|전조|전항|각호"
)
VERDICTS = {"identical": True, "equivalent": True, "entails": True, "contradicts": False}
OPPOSITE = ({"유효", "무효력"}, {"past", "not_past"}, {"now", "not_now"})


def compare(source, claim):
    a, b = normalize(source), normalize(claim)
    if not a or not b:
        return "unsupported"
    if a == b:
        return "identical" if standard(source) == standard(claim) else "equivalent"
    if a.form == b.form and a.core == b.core and not CLOSED.search(a.core):
        if {a.mode, b.mode} in OPPOSITE:
            return "contradicts"
        if a.mode in OUTPUT and b.mode in OUTPUT:
            return {YES: "entails", NO: "contradicts"}.get(relation(a.mode, b.mode), "unsupported")
        return "unsupported"
    delta = differences(source, claim)
    if "exception" in delta:
        return "exception_omitted" if not elements(claim).exceptions else "exception_gap"
    if "condition" in delta:
        e = elements(claim)
        return "condition_omitted" if not (e.positive or e.negative) else "condition_gap"
    if "actor" in delta or "object" in delta:
        return "participant_gap"
    if set(delta) & {"period", "scope", "time"} or LIMIT.findall(standard(source)) != LIMIT.findall(
        standard(claim)
    ):
        return "scope_gap"
    return "unsupported"


def eligible(text):
    s = standard(text)
    return len(s) >= 7 and not any(p.search(s) for p in (BLOCK, DANGER, FACT, BACK))


class Relations:
    def __init__(self, graph):
        self.units = {}
        self.index = defaultdict(list)
        self.groups = defaultdict(list)
        for k, u in sorted(graph.units.items()):
            if not graph.authorized(k):
                continue
            group = split(u.text)
            if group:
                if all(eligible(a.text) for a in group.parts):
                    self.groups[(group.op, len(group.parts), group.paired)].append((u, group))
                continue
            if not eligible(u.text) or not (m := normalize(u.text)):
                continue
            self.units[k] = u
            self.index[m.core].append(k)

    def suggested(self, text, proposal):
        """Advisory model interface. No probability or verdict enters a proof."""
        if proposal.get("claim") != digest(text):
            raise ValueError("wrong model query")
        keys = proposal.get("ids", [])
        if not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
            raise ValueError("expected candidate IDs")
        return self.prove(text, keys)

    def single(self, text, hints=(), *, exact=False):
        reading = normalize(text)
        results = []
        counts = Counter()
        if not reading or not eligible(text):
            return results, dict(unsupported=1)
        # Even a model suggestion must resolve to a current verified primary unit.
        for k in dict.fromkeys([*self.index.get(reading.core, ()), *hints]):
            if k not in self.units:
                continue
            u = self.units[k]
            rel = compare(u.text, text)
            counts[rel] += 1
            if rel in VERDICTS and (not exact or rel in ("identical", "equivalent")):
                p = path(u, "meaning190", VERDICTS[rel])
                results.append(dict(p, relation=rel, reading=digest(asdict(reading))))
        return results, dict(counts)

    def participation(self, u, source, claim):
        """Narrow a generic hearing to an expressly listed hearing for the same participant.
        Keep the grant as an extra premise. Never infer that appointment actually occurred.
        """
        if u.kind != "statute" or not re.fullmatch(r"cpa[.]\d+(?:-\d+)?[.]\d+", u.key):
            return
        article, n = u.key.rsplit(".", 1)
        prev = self.units.get(f"{article}.{int(n)-1}")
        if not prev or prev.kind != "statute" or (prev.source, prev.day) != (u.source, u.day):
            return
        actor = re.match(r"([가-힣]{2,12})[은는]\s", source)
        main = standard(source)
        if not actor or main.count("기일에") != 1 or not main.endswith("할수있다"):
            return
        scope = re.search(
            r"(?:^|\s)"
            + actor[1]
            + r"[을를]\s*지정하여\s+([가-힣 및·,]+기일)\s*등\s*소송절차에\s*참여하게\s*할\s*수\s*있다[.]?$",
            prev.text,
        )
        if not scope or re.search("제외|불구하고|다만|아니한", prev.text):
            return
        topic = main[: len(actor[1]) + 1]
        scoped = topic + "소송절차에참여하여" + main[len(topic) :]
        for hearing in re.split(r"\s+및\s+|[,·]\s*", scope[1]):
            if re.fullmatch("[가-힣]{2,10}기일", hearing) and scoped.replace(
                "기일에", hearing + "에"
            ) == standard(claim):
                return prev, dict(span=list(scope.span()), quote=digest(scope[0]))

    def prove(self, text, hints=(), *, exact=False):
        group = split(text)
        if not group:
            return self.single(text, hints, exact=exact)
        # Evaluate every atom even after an unknown, conflict, or decisive value.
        bundles = [[] for _ in group.parts]
        if not group.paired and group.op == "and":
            for i, part in enumerate(group.parts):
                bundles[i].extend(self.single(part.text, hints, exact=exact)[0])
        for u, ref in self.groups.get((group.op, len(group.parts), group.paired), ()):
            # A disjunctive authority does not prove either disjunct separately.
            if ref.op != "and":
                continue
            relations = [
                compare(a.text, b.text) for a, b in zip(ref.parts, group.parts, strict=True)
            ]
            grant = None
            if group.paired and relations[0] not in VERDICTS:
                grant = self.participation(u, ref.parts[0].text, group.parts[0].text)
                if grant:
                    relations[0] = "entails"
            if not all(r in VERDICTS for r in relations):
                continue
            # Never lift a proviso out of context or assume that it inverts the main rule.
            if exact and any(r not in ("identical", "equivalent") for r in relations):
                continue
            if group.paired and any(
                r not in ("identical", "equivalent") for r in relations[int(bool(grant)) :]
            ):
                continue
            for i, (atom, rel) in enumerate(zip(ref.parts, relations, strict=True)):
                p = path(u, "bound_atom189", VERDICTS[rel])
                if grant and i == 0:
                    prev, location = grant
                    p.update(method="scoped_atom190", grant=location)
                    p["ids"].append(prev.key)
                    p["hashes"].append(digest(prev.text))
                    p["trace"].append(prev.trace())
                bundles[i].append(dict(p, relation=rel, location=atom.trace(u.text)))
        if group.op == "or":
            bundles = [self.single(a.text, hints, exact=exact)[0] for a in group.parts]
        p = compose(text, group, bundles)
        return ([p] if p else []), dict(
            atoms=len(bundles), unproved=sum(len({p["truth"] for p in ps}) != 1 for ps in bundles)
        )
