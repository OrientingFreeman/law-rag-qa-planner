"""430. Independent per-leaf search plus direct lookup of statutory dependencies."""

from dataclasses import asdict, replace
import re
from .match366_frame import surface, digest
from .route372_scope import statute
from .ratio396_read import contested
from .ratio396_spans import clauses, numbered
from .link402_cite import verify
from .link402_quote import constitution
from .track432_parse import sentence, read, Status

# Deliberately require the entire proviso and distinguish initial referral,
# subsequent termination, and a possible second referral after transfer.
RULES = {
    "cpa.266-5.1": "재판장은효율적이고집중적인심리를위하여사건을공판준비절차에부칠수있다",
    "cpa.266-5.2": "공판준비절차는주장및입증계획등을서면으로준비하게하거나공판준비기일을열어진행한다",
    "cpa.266-7.1": "법원은검사,피고인또는변호인의의견을들어공판준비기일을지정할수있다",
    "jury.4.0": "국민참여재판에관하여이법에특별한규정이없는때에는「법원조직법」·「형사소송법」등다른법령을적용한다",
    "jury.8.3": "피고인이제2항의서면을제출하지아니한때에는국민참여재판을원하지아니하는것으로본다",
    "jury.36.1": "재판장은제8조에따라피고인이국민참여재판을원하는의사를표시한경우에사건을공판준비절차에부쳐야한다.다만,공판준비절차에부치기전에제9조제1항의배제결정이있는때에는그러하지아니하다",
    "jury.36.2": "공판준비절차에부친이후피고인이국민참여재판을원하지아니하는의사를표시하거나제9조제1항의배제결정이있는때에는공판준비절차를종결할수있다",
    "jury.36.3": "지방법원본원합의부가지방법원지원합의부로부터제10조제1항에따라이송받은사건에대하여는이미공판준비절차를거친경우에도필요한때에는공판준비절차에부칠수있다",
    "jury.37.1": "법원은주장과증거를정리하고심리계획을수립하기위하여공판준비기일을지정하여야한다",
}


def legislation(idx, x):
    if not isinstance(x, Status):
        return "inapplicable", None, ()
    if x.scope.track == "ordinary":
        keys = ["cpa.266-5.1"]
        if x.scope.event == "hearing":
            keys += ["cpa.266-5.2", "cpa.266-7.1"]
        observed = "discretionary"
        limit = "ordinary_initial"
    else:
        keys = [
            "jury.4.0",
            "jury.8.3",
            "jury.36.1",
            "jury.36.2",
            "jury.36.3",
            "jury.37.1",
        ]
        observed = "required"
        limit = "participating_initial_not_excluded"
    units = []
    for key in keys:
        data = statute(idx, key)
        if not data:
            return "unavailable", None, ()
        row, unit = data
        if unit["day"] > idx.book.day or digest(row["text"]) != unit["hash"]:
            raise ValueError("unbound statute")
        if surface(row["text"]) != RULES[key]:
            return "restriction", None, ()
        units.append(
            dict(unit, procedure=asdict(x.scope), limit=limit, classification=observed)
        )
    return "statutory", x.compare(observed), tuple(units)


def retrieve(idx, x):
    queries = [sentence(x)]
    if isinstance(x, Status):
        queries = [
            sentence(replace(x, mode=m, positive=p))
            for m in ("required", "discretionary")
            for p in (True, False)
        ]
    elif x.role == "standard":
        queries += [sentence(replace(x, value=v)) for v in ("자유로운", "엄격한")]
    else:
        queries += [sentence(replace(x, value=v)) for v in ("검사", "피고인")]
        queries.append(sentence(x).removesuffix("있다") + "없다")
    pool = {}
    for query in sorted(set(queries)):
        for h in idx.sections.rank(query, frozenset()):
            pool.setdefault((h.key, h.number, h.lane), h)
    return tuple(pool[k] for k in sorted(pool))


def candidate(x, s):
    if isinstance(x, Status):
        f = read(s)
        if f and len(f.effects) == 1:
            (y,) = f.effects
            if y.scope == x.scope:
                if y.positive:
                    return x.compare(y.mode)
                if x.mode == y.mode:
                    return not x.positive
    elif sentence(x) == s:
        return True
    elif x.role == "standard" and any(
        sentence(replace(x, value=v)) == s for v in ("자유로운", "엄격한")
    ):
        return False
    # An allocation to a different party alone is not an express denial.
    elif x.role != "standard" and sentence(x).removesuffix("있다") + "없다" == s:
        return False


def holding(idx, h, x):
    if h.lane == "law":
        return "indexed_law", None, ()
    d = idx.book.tl.docs.get(h.key)
    if not d or contested(d, idx, h.key):
        return "review", None, ()
    fields = numbered(d, h)
    if not fields or not fields["summary"]:
        return "sections", None, ()
    s = surface(fields["summary"].raw)
    value = candidate(x, s)
    if value is None:
        return "other", None, ()
    issue = surface(fields["issue"].raw)
    if re.search("사례|한정|적극|소극|예외", issue):
        return "restriction", None, ()
    if isinstance(x, Status):
        term = "공판준비절차" if x.scope.event == "referral" else "공판준비기일"
        if term not in issue or ("국민참여재판" in issue) != (x.scope.track == "jury"):
            return "restriction", None, ()
    elif x.subject not in issue:
        return "restriction", None, ()
    found = [p for p in clauses(d) if p.kind == "principle" and p.text == s]
    if len(found) != 1:
        return "restriction", None, ()
    _, refs = verify(idx, fields["articles"].raw, d["day"], constitution)
    if not refs:
        return "restriction", None, ()
    (p,) = found
    unit = dict(
        id=h.key,
        day=d["day"],
        ref=d["ref"],
        hash=p.raw_hash,
        document=digest(d),
        span=[p.start, p.end],
        sections={k: v.stamp for k, v in fields.items()},
    )
    return "holding", value, (unit, *refs)
