"""Offline rule evidence over a dated, validated corpus. No question metadata."""

from collections import defaultdict
from datetime import date
import re

from .exam_authorities import AuthorityIndex, split_force
from .exam_entailment import relation, NO
from .exam_evaluation import digest
from .exam_reviewed import compact
from .exam_norms import NORMS
from .exam_auto_spans import eligible, cross


def normal(text):
    s = compact(text).replace("•", "·")
    for a, b in [
        ("에의해", "에의하여"),
        ("하여서는안된다", "하여서는아니된다"),
        ("제1심의판결", "제1심판결"),
        ("에대하여서는", "에대하여는"),
        ("한때에는", "한경우에는"),
        ("할수있는것이다", "할수있다"),
        ("할수없는것이다", "할수없다"),
        ("이라고할수없다", "이라할수없다"),
    ]:
        s = s.replace(a, b)
    return s


def proof(rule, truth, rows):
    return dict(
        rule=rule,
        truth=truth,
        sources=[dict(id=u.key, ref=u.ref, date=u.day, hash=digest(u.text)) for u in rows],
    )


def signatures(text):
    body = normal(text)
    if len(body) < 13 or re.search(
        r"다음각|다음과같|전항|전조|동조|각호|다만|제외하고|이경우|이사건|[①-⑳]|\d+\.", body
    ):
        return
    yield body, True
    root, op = split_force(body)
    if op:
        for suffix in ("할수있다", "할수없다", "해야한다", "할의무가없다"):
            other = split_force("X" + suffix)[1]
            if other and relation(op, other) == NO:
                yield root + suffix, False


class Engine:
    def __init__(self, docs, day):
        cutoff = date.fromisoformat(day)
        self.day = day
        self.year = cutoff.year
        available = {k: d for k, d in docs.items() if date.fromisoformat(d["day"]) <= cutoff}
        self.bank = AuthorityIndex(available, self.year)
        self.changed = {
            link["docket"]
            for d in available.values()
            for link in d.get("citations", [])
            if link.get("change_review")
        }
        self.index = defaultdict(list)
        self.sources = {u.key: u for u in (*eligible(day, self.changed), *cross(day))}
        for k, u in self.bank.units.items():
            if u.case:
                row = available[u.source]["rows"][k.split(".")[1]]
                if (
                    row.get("unpaired_group")
                    or row.get("rule", {}).get("separate_opinion")
                    or u.ref in self.changed
                ):
                    continue
            elif u.status in {"annotation_review", "scope_review", "conflict", "date_review"}:
                continue
            self.sources[k] = u
            if u.items:
                continue
            text = u.text
            if u.case:
                if re.search("다수의견|반대의견|별개의견", text):
                    continue
                text = re.sub("다고한사례[.]?$", "다", compact(text))
            for phrase, value in signatures(text):
                self.index[phrase].append(proof("full_scope", value, [u]))

    def prove(self, stem, body):
        claim = normal(body)
        result = list(self.index.get(claim, ()))
        for rule in NORMS:
            match = rule.match(normal(stem), claim, self.sources, normal)
            if match:
                truth, rows = match
                result.append(proof(rule.name, truth, rows))
        return result
