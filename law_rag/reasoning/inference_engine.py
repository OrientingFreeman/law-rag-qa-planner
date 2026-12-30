"""End-to-end single-proposition reasoning. Suggestions never add textual facts."""

from collections import Counter, defaultdict
from .inference_advice import plan
from .inference_appeal import Remedies, omission
from .inference_concepts import Concepts
from .inference_proof import Inference
from .exam_live import digest
from .exam_guard_proof import merge
from .exam_modality import standard
from .doctrine_expansion import grams
from .joint_atoms import split, compose


class Reasoner:
    def __init__(self, graph, timeline, history):
        if graph.day != timeline.day:
            raise ValueError("different effective dates")
        units = {
            k: u
            for k, u in graph.units.items()
            if graph.authorized(k)
            and (u.kind == "statute" or (u.source in timeline.docs and u.ref not in timeline.held))
        }
        self.engine = Inference(units.values(), graph.day)
        self.concepts = Concepts(units.values(), graph.day)
        self.remedies = Remedies(timeline, units, history)
        self.postings = defaultdict(set)
        for key, u in self.engine.units.items():
            for word in grams(standard(u.text)):
                self.postings[word].add(key)

    def retrieve(self, text, context, hints, packet):
        focus = plan(text, context, packet, self.concepts)
        primary = {k for k in hints if k in self.engine.units}
        primary.update(a["id"] for a in self.concepts.search(text))
        more = set(focus["ids"])
        if focus["scope"]:
            a, b = focus["scope"]["span"]
            tally = Counter(k for token in grams(standard(text[a:b])) for k in self.postings[token])
            more.update(sorted(tally, key=lambda k: (-tally[k], k))[:8])
        return primary, more - primary, focus

    def evaluate(self, raw, context, hints, packet=None):
        primary, more, focus = self.retrieve(raw, context, hints, packet)
        paths = {s: [] for s in range(195, 205)}
        e = self.engine
        if group := split(raw):
            # Every subclaim must have independent support even if one decides the Boolean result.
            stacks = []
            for part in group.parts:
                t = part.text
                stacks.append(e.direct(t, context) + e.chain(t, context) + e.qualified(t, context))
            if full := compose(raw, group, stacks):
                paths[202].append(full)
        else:
            for p in e.direct(raw, context):
                if p["ids"][0] in primary:
                    rule = e.rules[p["ids"][0]]
                    if context:
                        stage = 200 if p["premises"] else 199
                    else:
                        stage = 198 if rule.branches[0].premises else 197
                    paths[stage].append(p)
                elif p["ids"][0] in more:
                    paths[203].append(p)
                else:
                    paths[204].append(p)
            paths[201].extend(e.chain(raw, context))
            paths[202].extend(e.qualified(raw, context))
            if not context:
                paths[201].extend(self.remedies.prove(raw))
                paths[202].extend(omission(self.remedies, raw))
        return paths, dict(focus=focus, primary=sorted(primary), additional=sorted(more))

    def apply(self, check, raw, context, hints, packet=None):
        if (
            check["state"] not in ("UNKNOWN", "CONDITIONAL")
            or check.get("review")
            or check["proofs"]
        ):
            raise ValueError("only unresolved unblocked propositions")
        paths, log = self.evaluate(raw, context, hints, packet)
        cumulative = []
        checks = {}
        for s, items in paths.items():
            cumulative.extend(items)
            checks[s] = merge(check, cumulative)
        # Challenge model-assisted joins by exhaustive re-evaluation without the model.
        if packet:
            plain, _ = self.evaluate(raw, context, hints)
            if sorted(digest(p) for group in plain.values() for p in group) != sorted(
                map(digest, cumulative)
            ):
                raise ValueError("advice changed the evidence")
        return checks, dict(
            log, proofs={s: [digest(p) for p in pp] for s, pp in paths.items() if pp}
        )
