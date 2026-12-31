"""348. Re-run single-claim proof search on generated variations without option labels."""

from dataclasses import replace
import re
from .link334_statute import text
from .exam_live import digest
from .integrated274_proof import validate


def variants(q, reading):
    claim = text(q.text).replace("「형사소송법」", "형사소송법")
    sign = reading.sign(claim)
    if sign is None:
        raise ValueError("detached control")
    same, opp = (
        (reading.affirmed, reading.denied)
        if sign
        else (reading.denied, reading.affirmed)
    )
    i = same.index(claim)
    yield "paraphrase", same[1 - i], sign
    yield "opposite", opp[i], not sign
    yield "exception", "다만, " + claim, None
    yield "timing", "다음 날부터 " + claim, None
    other = re.sub(r"법관|피고인|법원|원진술|변호인", "감정인", claim, count=1)
    if other == claim:
        raise ValueError("no participant to vary")
    yield "participant", other, None


def check(index, q, path, reading):
    result = []
    for name, raw, expected in variants(q, reading):
        test = replace(q, text=raw)
        paths, why = index.prove(test)
        for p in paths:
            validate(test, p)
        signs = {p["truth"] for p in paths}
        same = any(
            p["method"] == path["method"] and p["trace"] == path["trace"] for p in paths
        )
        if expected is None:
            ok = not paths
        else:
            ok = signs == {expected} and same
        result.append(
            dict(
                kind=name,
                ok=ok,
                query=test.key,
                stop=why,
                proofs=digest(paths),
                reused=same,
            )
        )
    return result
