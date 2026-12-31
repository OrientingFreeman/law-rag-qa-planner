"""254. Dated evidence only. Classifier outputs are never arguments to adjudication."""

from collections import defaultdict
from dataclasses import asdict
import re
from types import SimpleNamespace

from .exam_live import digest
from .meaning_norm import proof
from .reuse_rules import Registry
from .subsumption_engine import Engine, CATALOG
from .subsumption_match import match
from .semantics256_alignment import align, resolve, term
from .semantics256_normal import normalize

EXTERNAL = re.compile(
    r"전항|전조|제\d+(?:조|항|호)|이경우|본문|단서|각호|그러하지|준용|다만|삭제|개정|신설|[.]\S"
)
VOTES = {"entailment": True, "contradiction": False}


def bind(text, normal, path, day):
    normal.verify(text)
    if (
        not path["trace"]
        or any(t["day"] > day for t in path["trace"])
        or path["query"] != digest([normal.value, ""])
    ):
        raise ValueError("unbound inference")
    return proof(
        text,
        "semantic_" + path["method"],
        path["truth"],
        path["trace"],
        normal=asdict(normal),
        derivation=path,
    )


class Reviewer:
    def __init__(self, book):
        self.book = book
        self.case = Engine(book.tl, book.history)
        self.registry = Registry(book)
        self.articles = defaultdict(list)
        self.authorities = {}
        for k, row in sorted(book.current["rows"].items()):
            if not k.startswith("cpa.") or row.get("caution") or row.get("items"):
                continue
            raw = row["text"]
            if not raw or EXTERNAL.search("".join(raw.rstrip(". ").split())):
                continue
            try:
                atom = term(normalize(raw).value)
            except ValueError:
                continue
            if atom and len(atom.stem) >= 8:
                self.articles[atom.stem].append((k, raw))

    def discover(self, value):
        keys = set()
        for schema in CATALOG:
            if not match(value, schema):
                continue
            if schema.relation not in self.authorities:
                self.authorities[schema.relation] = tuple(
                    k for k, v in self.book.titles.items() if re.search(schema.issue, v)
                )
            keys.update(self.authorities[schema.relation])
        return sorted(keys)

    def review(self, text, *, keys=None):
        normal = normalize(text)
        value = normal.value
        day = self.book.day
        # Fixed candidates are used only for the paired 250 regression.
        fixed = keys is not None
        found, meta = self.case.review(
            SimpleNamespace(text=value), keys if fixed else self.discover(value)
        )
        if meta["blocked"]:
            return [], "conflict" if "conflict" in meta["blocked"] else "conditional"
        if not fixed:
            found.extend(self.registry.prove(value))
            atom = term(value)
            for k, raw in self.articles.get(atom.stem if atom else None, ()):
                result = align(raw, text)
                if result.relation not in VOTES:
                    continue
                trace = self.book.law(k[4:], r".+")
                if not trace or trace["hash"] != digest(raw):
                    return [], "conditional"
                found.append(
                    proof(
                        value,
                        "statute_alignment",
                        VOTES[result.relation],
                        [trace],
                        alignment=result.trace(),
                    )
                )
        result = resolve("entailment" if p["truth"] else "contradiction" for p in found)
        if result not in VOTES:
            return [], result
        return [bind(text, normal, p, day) for p in found], result
