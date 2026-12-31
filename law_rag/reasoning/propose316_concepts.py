"""315. Use dated criminal-procedure concepts as retrieval hints only."""

from collections import defaultdict
from dataclasses import asdict
from .inference_concepts import LINKS
from .rules280_concepts import concepts
from .exam_modality import standard
from .exam_live import digest
from .propose316_match import lexical


class Vocabulary:
    def __init__(self, book):
        self.day = book.day
        self.bound = defaultdict(list)
        for link in LINKS:
            for k, row in sorted(book.current["rows"].items()):
                if not k.startswith("cpa." + link.article + ".") or row.get("caution"):
                    continue
                if link.anchor not in standard(row["text"]):
                    continue
                if book.current["day"] > book.day:
                    raise ValueError("future concept")
                key = digest(
                    [
                        k,
                        book.current["id"],
                        book.current["day"],
                        row["text"],
                        asdict(link),
                    ]
                )
                self.bound[link.left].append((link.right, link.kind, link.article, key))
                if link.kind in ("alias", "distinct", "contrast"):
                    self.bound[link.right].append(
                        (link.left, link.kind, link.article, key)
                    )
        self.manifest = digest(dict(self.bound))

    def hints(self, task):
        text = standard(task["text"])
        words = {term for term in self.bound if term in text}
        edges = []
        for word in sorted(words):
            for target, relation, article, key in self.bound[word]:
                if article not in task["options"]:
                    continue
                edges.append(
                    dict(
                        term=word,
                        target=target,
                        kind=relation,
                        article=article,
                        binding=key,
                    )
                )
        return dict(edges=edges, topics=sorted(c.name for c in concepts(text)))

    def propose(self, task):
        scope, effect, article = lexical(task)
        hits = self.hints(task)["edges"]
        # Never carry an effect across synonyms, subtypes or conflicting concepts.
        strong = {
            h["article"] for h in hits if h["kind"] in ("related", "alias", "subtype")
        }
        if not article and len(strong) == 1:
            article = next(iter(strong))
        return scope, effect, article
