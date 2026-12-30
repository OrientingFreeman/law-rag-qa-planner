"""Apply time- and person-scoped facts. Similar allegations alone cannot prove identity."""

from collections import Counter
from datetime import date
import re

from .exam_application import common
from .exam_clock import PERSON
from .exam_history import History
from .exam_elements import elements
from .exam_live import digest
from .exam_independent import update
from .exam_effect_graph import EffectGraph
from .exam_generalization import remove_heading

DATE = re.compile(r"(\d{4})\s*[.년]\s*(\d{1,2})\s*[.월]\s*(\d{1,2})(?:[.일]|\b)")
ACTION = re.compile(
    "수수|교부|대여|송금|취득|양도|편취|말소|설정|기망|위조|판매|전매|횡령|운전|폭행|상해|절취|소지|보관|수집|제출|압수|취소|동의|철회|녹음|강취|진술"
)
QUOTE = re.compile("‘([^‘’]+)’|“([^“”]+)”")


def observations(t):
    times = []
    invalid = False
    for m in DATE.finditer(t):
        try:
            times.append(date(*map(int, m.groups())).isoformat())
        except ValueError:
            invalid = True
    return dict(
        people=sorted(set(re.findall(PERSON, t))),
        actors=sorted(set(re.findall(f"({PERSON})[이가은는]", t))),
        counterparts=sorted(set(re.findall(f"({PERSON})(?:에게|로부터|으로부터)", t))),
        dates=times,
        invalid_date=invalid,
        actions=ACTION.findall(t),
        amounts=[
            digest(re.sub(r"[,\s]", "", x))
            for x in re.findall(r"\d[\d,]*(?:억\s*\d[\d,]*)?\s*만?\s*원", t)
        ],
        slots=elements(t).fingerprint(),
    )


def allegations(t):
    parts = [m[1] or m[2] for m in QUOTE.finditer(t)]
    if len(parts) != 2 or not re.search("기소|공소사실|변경|예비적", t):
        return None
    a, b = map(observations, parts)
    differences = [
        k
        for k in ("actors", "counterparts", "people", "dates", "actions", "amounts")
        if a[k] != b[k]
    ]
    return dict(before=a, after=b, changed=differences, review=True)


def window(search, j):
    index = search.index
    hits = j["search"]["ranking"] + list(j["search"]["selected"].values())
    units = {}
    for h in hits:
        if not h["complete"] or h["tier"] == "discovery":
            continue
        k = h["id"]
        u = index.units[k]
        if u.case and (
            u.status != "precedent_review"
            or not all(
                e.span.kind == "principle" for e in index.entries[k] if e.span.section == "text"
            )
        ):
            continue
        if search.resolve(h) != u.text:
            raise ValueError("incomplete authority")
        units[k] = u
    return units


def apply(row, layout, checks, jury, search):
    shared = common(row[0])
    history = History(shared)
    pool = {}
    for j in jury:
        pool.update(window(search, j))
    graph = EffectGraph(pool.values(), search.index.asof)
    additions = []
    traces = []
    for claim, c, j in zip(layout.claims, checks, jury, strict=True):
        text = remove_heading(claim, layout)
        if digest([row[0], c["label"], claim]) != j["search"]["claim"]:
            raise ValueError("unexpected option")
        delta = allegations(text)
        paths = []
        binding = history.bind(text)
        if layout.patterns and not delta:
            paths = list(graph.prove(text, history))
            if binding:
                bound, facts = binding
                for path in graph.prove(bound, history):
                    paths.append(
                        dict(path, facts=sorted(set(path["facts"] + facts)), method="bound_role")
                    )
        traces.append(dict(allegations=delta, role=bool(binding), paths=len(paths)))
        additions.append(paths)
    return additions, dict(
        facts=observations(shared),
        history=history.trail(),
        claims=traces,
        units=len(pool),
        clauses=len(graph.nodes),
    )


def extend(checks, paths):
    return [
        update(dict(c, proofs=c["proofs"] + new)) if new else c
        for c, new in zip(checks, paths, strict=True)
    ]
