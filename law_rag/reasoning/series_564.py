"""559–564. Live retrieval, context gating, review vetoes, proof validation,
sensitivity without new interpretations, and independent order checks.
"""

from .series import Reader, provision, digest
from .series_546 import context
from .ratio396_read import contested
from .integrated274_proof import validate

RULES = PROBES = ()


class Live:
    def __init__(self, idx):
        self.index = idx
        self.day = idx.book.day
        self.laws = self

    def get(self, key):
        return provision(self.index, key)

    def case(self, key):
        d = self.index.book.tl.docs.get(key)
        if d and not contested(d, self.index, key):
            return d


class Extension:
    """Combine a single primary decision with evidence available on its date."""

    def __init__(self, primary, db, stage=564, strict=False):
        self.primary = primary
        self.reader = Reader(db, stage, strict)
        self.strict = strict
        self.stage = stage

    def decide(self, q, primary, extra):
        check, log = self.primary.decide(q, primary, extra)
        if q.context:
            state, p = context(q, self.reader.db, self.stage, self.strict)
        else:
            state, _, _, p = self.reader.evaluate(q)
        if p:
            validate(q, p)
            if p["request"] != q.key:
                raise ValueError("different claim")
        if state == "conflict" or (
            p and any(a["truth"] != p["truth"] for a in check["proofs"])
        ):
            return dict(
                check,
                state="CONFLICT",
                review=True,
                proofs=check["proofs"] + ([p] if p else []),
            ), dict(log, stop="conflict")
        if (
            not p
            or check["review"]
            or log["stop"] != "unresolved"
            or check["state"] != "UNKNOWN"
        ):
            return check, log
        return dict(check, state="TRUE" if p["truth"] else "FALSE", proofs=[p]), dict(
            log, stop="proved", supplement=digest(p)
        )


def verify_cases(db):
    # A narrow inference cannot bypass scope, an explicit veto or a conflict.
    from types import SimpleNamespace
    from .integrated274_core import Query
    from .series_522 import PROBES as pairs

    t, a, b, *_ = pairs[0]
    q = Query(t + a, db.day)
    expected = Reader(db, 564).evaluate(q)[-1]
    if not expected:
        raise ValueError("missing positive control")
    for stop in ("review", "counter_review", "scope"):
        pair = (dict(state="UNKNOWN", proofs=[], review=True), dict(stop=stop))
        adapter = Extension(SimpleNamespace(decide=lambda *args: pair), db)
        if adapter.decide(q, None, None) != pair:
            raise ValueError("veto bypass")
    return 3
