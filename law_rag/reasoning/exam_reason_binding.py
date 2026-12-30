"""Locate complete holdings or restricted clauses in the majority and the digest.
Locations refer to normalized text. Source hashes refer to unmodified input.
"""

from collections import Counter
import re
from .exam_doctrine import DANGER, FACT, BACK, CUT
from .exam_reason_catalog import SPLIT, SEPARATE
from .exam_precedent_sources import citations
from .exam_modality import standard
from .exam_live import digest

# Clause projections are admitted only to the corresponding scoped proof procedure.
CLAUSES = {
    "classification": re.compile(
        r"(?<=는데)[^.]{3,36}이요증사실인경우에는[^.]{2,15}이나[^.]{3,35}가요증사실인경우에는[^.]{2,15}이지[^.]{2,15}가아니다$"
    ),
    "definition": re.compile(
        r'^형사소송법제[0-9]+조제[0-9]+항본문은"[^"]+"고규정하고있는바여기서[^.]{3,36}다함은[^.]{12,260}말한다$'
    ),
    "consequence": re.compile(r"^[^.]{10,60}하지않았다하더라도이로써[^.]{10,90}해당한다고할수없고"),
    "requirement": re.compile(r"(?<=할것인바)[^.]{18,110}를요구하고있는점(?=에비추어)"),
}


def locate(s, body):
    if len(s) < 24 or s not in body:
        return
    pos = body.index(s)
    if body.find(s, pos + 1) >= 0:
        return
    return [pos, pos + len(s)]


def attest(unit, doc, row):
    raw = row["전문"]
    summary = row["판결요지"] or ""
    title = row["판시사항"] or ""
    if (
        doc["full"] != digest(raw)
        or doc["summary"] != digest(summary)
        or doc["issue"] != digest(title)
        or doc["day"] != unit.day
        or doc["ref"] != unit.ref
    ):
        raise ValueError("opinion changed")
    if doc["disputed"] or doc["change"] or not unit.title or not raw or not summary:
        return []
    parts = SPLIT.split(raw)
    if len(parts) != 2 or SEPARATE.search(parts[1]):
        return []
    body = standard(parts[1])
    head = standard(summary)
    issue = standard(unit.title)
    if issue not in standard(title) or not issue:
        return []
    full = standard(unit.text)
    if full not in head or DANGER.search(full):
        return []
    slots = []
    if not FACT.search(full) and not BACK.search(full) and full.endswith("다"):
        slots.append(("whole", full))
    for kind, pattern in CLAUSES.items():
        m = pattern.search(full)
        if m:
            slots.append((kind, m[0]))
    # Keep antecedent and effect together. A later, independent rule about a
    # different form of the same object cannot justify a broader application.
    first = CUT.split(unit.text)[0]
    if "적용될 여지가 없다" in first and first != unit.text and not FACT.search(standard(first)):
        slots.append(("nonapplication", standard(first)))
    out = []
    for kind, fragment in slots:
        # A terminal declarative ending may precede a citation or connective in the reasons.
        span = locate(fragment, body)
        if not span and fragment.endswith("다") and kind in ("whole", "nonapplication"):
            s = fragment[:-1]
            pos = locate(s, body)
            if pos and body[pos[1] :].startswith(("므로", "고할것", "고보아야")):
                span = pos
        if not span and kind == "nonapplication":
            span = locate(fragment.replace("므로증거능력은", "므로그증거능력은"), body)
        if not span:
            continue
        offset = head.index(fragment)
        out.append(
            dict(
                kind=kind,
                unit=unit.key,
                ref=unit.ref,
                day=unit.day,
                body=doc["full"],
                summary=doc["summary"],
                title=doc["issue"],
                source=digest(unit.text),
                reason=span,
                located=digest(body[span[0] : span[1]]),
                holding=[offset, offset + len(fragment)],
                fragment=fragment,
            )
        )
    return out


def verify(graph, rows):
    by_source = {}
    for k, u in graph.units.items():
        if graph.tiers[k] in ("reviewed", "discovery") and u.source in graph.docs:
            by_source.setdefault(u.source, []).append(u)
    warnings = set(graph.index.asof.engine.changed)
    result = {}
    seen = set()
    links = set()
    for row in rows:
        if (
            row["법원명"] != "대법원"
            or not row["선고일자"]
            or str(row["선고일자"]) > graph.day.replace("-", "")
        ):
            continue
        source = "p" + str(row["판례정보일련번호"])
        ref = row["사건번호"]
        for edge in citations(ref, row["참조판례"] or "", [row["판결요지"] or ""]):
            if edge["change_review"]:
                warnings.add(edge["docket"])
            if source in by_source:
                links.add((ref, edge["docket"]))
        if source not in by_source:
            continue
        if source in seen:
            raise ValueError("repeated authority")
        seen.add(source)
        doc = graph.docs[source]
        if ref != doc["ref"] or str(row["선고일자"]) != doc["day"].replace("-", ""):
            raise ValueError("wrong opinion")
        for u in by_source[source]:
            if proofs := attest(u, doc, row):
                result[u.key] = proofs
    if seen != set(by_source):
        raise ValueError("missing opinions")
    valid = {k: v for k, v in result.items() if graph.units[k].ref not in warnings}
    return dict(
        day=graph.day,
        verified=valid,
        warnings=sorted(warnings),
        links=sorted([list(p) for p in links if not set(p) & warnings]),
        stats=dict(
            checked=sum(map(len, by_source.values())),
            matched=len(valid),
            withdrawn=len(result) - len(valid),
            kinds=Counter(p["kind"] for ps in valid.values() for p in ps),
        ),
    )
