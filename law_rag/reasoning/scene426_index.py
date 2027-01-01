"""425. A complete, claim-local scenario proof or an explicit abstention."""

from collections import Counter
from dataclasses import asdict, replace
from .clause420_index import Matcher as Previous
from .gen408_index import Union
from .role414_audit import record
from .gen408_audit import summarize as counts
from .gen408_search import search
from .compound_sources import Join
from .compound_tree import atom
from .integrated274_proof import validate
from .match366_frame import digest
from .scene426_people import mentions, PERSON
from .scene426_events import relations, consistency
from .scene426_evidence import parse, barrier
from .scene426_source import inspect
import re


def graph(q):
    labels = mentions(q.text, q.context)
    links = relations(q.text)
    return dict(
        scene=bool(labels or q.context),
        context=bool(q.context),
        entities=len({m.identity for m in labels}),
        relations=[x.relation for x in links],
        binding=digest([[asdict(m) for m in labels], [asdict(l) for l in links]]),
        alignment=consistency(links),
    )


class Reader:
    def __init__(self, idx):
        self.idx = idx

    def scan(self, q):
        hits = search(self.idx, q)
        if q.hold or q.goal or q.context or q.topic:
            return ("scope", None, [], None), hits, []
        f = parse(q.text)
        if not f:
            state = "unsupported" if hits else "no_hit"
            return (state, None, [], None), hits, ["unparsed"] * len(hits)
        (x,) = f.effects
        stop = barrier(f)
        checked = [(stop, ()) if stop else inspect(self.idx, h, x) for h in hits]
        screens = [k for k, _ in checked]
        refs = {digest(u): u for _, units in checked for u in units}
        if stop or "restriction" in screens or not refs:
            state = stop or (
                "restriction"
                if "restriction" in screens
                else "no_eligible_source" if hits else "no_hit"
            )
            return (state, f, [(state, None, (), ())], None), hits, screens
        units = tuple(refs[k] for k in sorted(refs))
        method = "same_document_capacity"
        j = Join(q.text, q.day, method)
        key = digest(asdict(x))
        j.add(key, x.possible, units)
        (p,) = j.conclude(atom(key))
        p.update(request=q.key, reading=f.stamp, binding=graph(q)["binding"])
        validate(q, p)
        return (
            ("proved", f, [("bound", x.possible, units, (method,))], p),
            hits,
            screens,
        )

    def evaluate(self, q):
        return self.scan(q)[0]

    def controls(self, q, p):
        renamed = replace(
            q, text=re.sub(PERSON, lambda m: "甲" if m[0] != "甲" else "乙", q.text)
        )
        other = self.evaluate(renamed)[-1]
        if not other or (other["truth"], other["reading"], other["ids"]) != (
            p["truth"],
            p["reading"],
            p["ids"],
        ):
            raise ValueError("renaming drift")
        changes = [
            dict(context="별건"),
            dict(topic="별건"),
            dict(hold="보류"),
            dict(goal="별건"),
            dict(text="다만, " + q.text),
            dict(text="“" + q.text + "”"),
            dict(text=q.text.replace("자백", "강요된 자백", 1)),
            dict(text=re.sub(r"제출된", "복제되어 제출된", q.text)),
            dict(text=re.sub(r"될\s*수", "반드시 될 수", q.text)),
        ]
        if any(self.evaluate(replace(q, **change))[-1] for change in changes):
            raise ValueError("scope drift")
        return len(changes) + 1


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.scenes = Reader(self)
        self.alignment = Union(self.alignment, self.scenes)

    def report(self, q, previous, old, final, group):
        result, hits, checks = self.scenes.scan(q)
        controls = self.scenes.controls(q, result[-1]) if result[-1] else 0
        row = record(q, previous, old, final, group, result, hits, checks, controls)
        return dict(
            row,
            **graph(q),
            baseline=old["baseline"],
            focus=old["focus"],
            source=result[1].effects[0].source if result[1] else None,
        )


def summarize(rows):
    scenes = [r for r in rows if r["target"] and r["scene"]]
    return dict(
        counts(rows),
        scenes=len(scenes),
        relations=Counter(x for r in scenes for x in r["relations"]),
        states=Counter(r["state"] for r in scenes),
        sources=Counter(r["source"] for r in scenes if r["source"]),
        added=Counter(
            r["reading"] or "other" for r in rows if r["target"] and not r["pending"]
        ),
    )
