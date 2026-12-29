"""Bounded, fully traced joins. Intermediate steps must have a complete positive proof."""

from collections import defaultdict
import re
from .exam_auto import normal
from .exam_scope import shape, comparison
from .exam_independent import proof, update, verdict
from .exam_claims import components
from .exam_timeline import explicit_facts
from .exam_requirement_alignment import usable
from .exam_live import digest


def edge(text):
    # Restricted self-contained conditional, retaining both subjects verbatim.
    s = normal(text)
    if re.search("다만|또는|및|거나|예외|제외|아니|전항|각호|단서|하지않|있는때|[.①-⑳]", s):
        return None
    m = re.fullmatch(r"(.{6,}?)(인|하는|있는)경우에는(.+)", s)
    if not m or "경우" in m[1] + m[3] or not re.search("은|는|이|가", m[3]):
        return None
    premise = m[1] + {"인": "이다", "하는": "한다", "있는": "있다"}[m[2]]
    if not shape(premise) or not shape(m[3]):
        return None
    return premise, m[3]


class Chains:
    def __init__(self, index):
        self.index = index
        self.engine = index.engine
        self.incoming = defaultdict(list)
        for u in self.engine.sources.values():
            if u.case or u.day > self.engine.day or u.items or not usable(self.engine.bank, u):
                continue
            if link := edge(u.text):
                premise, conclusion = link
                self.incoming[shape(conclusion).root].append((premise, conclusion, u))

    def derive(self, stem, text, facts, visited=()):
        target = shape(text)
        if not target or len(visited) >= 4:
            return []
        paths = []
        for premise, conclusion, u in self.incoming.get(target.root, ()):
            value = comparison(shape(conclusion), target)
            if value is None or u.key in visited:
                continue
            # Do not let an unsupported model estimate or missing fact seed a chain.
            paths_in = self.index.search(premise)
            for p in self.engine.prove(stem, premise):
                ids = [s["id"] for s in p["sources"]]
                if ids and all(k in self.engine.sources for k in ids):
                    paths_in.append(
                        proof(p["rule"], p["truth"], [self.engine.sources[k] for k in ids])
                    )
            if premise in facts:
                paths_in.append(dict(truth=True, ids=[], hashes=[], facts=[digest(premise)]))
            paths_in.extend(self.derive(stem, premise, facts, visited + (u.key,)))
            if verdict(paths_in) != "TRUE":
                continue
            for previous in paths_in:
                ids = previous["ids"] + [u.key]
                if len(set(ids)) != len(ids) or len(ids) > 4 or set(ids) & set(visited):
                    continue
                path = proof("conditional_chain", value, [self.engine.sources[i] for i in ids])
                path.update(
                    facts=previous.get("facts", []),
                    intermediate=previous.get("intermediate", []) + [digest(premise)],
                )
                paths.append(path)
        return paths

    def check(self, stem, text, option, hits):
        out = self.index.check(stem, text, option, hits)
        facts = explicit_facts(stem)
        out["proofs"].extend(self.derive(stem, text, facts))
        pieces = components(text)
        if len(pieces) > 1:
            children = [self.index.check(stem, x, option, hits) for x in pieces]
            for child, part in zip(children, pieces, strict=True):
                child["proofs"].extend(self.derive(stem, part, facts))
                update(child)
            out["children"] = children
            states = [c["state"] for c in children]
            if "CONFLICT" in states:
                out["state"] = "CONFLICT"
                return out
            if "FALSE" in states or all(s == "TRUE" for s in states):
                chosen = [c["proofs"][0] for c in children if c["state"] in ("TRUE", "FALSE")]
                ids = list(dict.fromkeys(i for p in chosen for i in p["ids"]))
                if len(ids) <= 4:
                    out["proofs"].append(
                        proof(
                            "conjunction",
                            "FALSE" not in states,
                            [self.engine.sources[i] for i in ids],
                        )
                    )
        return update(out)
