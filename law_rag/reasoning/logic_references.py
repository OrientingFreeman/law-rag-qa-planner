"""Resolve local references in one effective criminal procedure statute edition."""

import re
from dataclasses import dataclass
from .logic_tree import clean
from .exam_live import digest

CITE = re.compile(
    r"(?:형사소송법|「형사소송법」)?(?:제(\d+)조(?:의(\d+))?|전조)?(전항|제\d+항)?(제\d+호|각호)?(본문|단서)?"
)
ITEM = re.compile(r"(?:^|\s)(\d+)\.\s+")


@dataclass(frozen=True)
class Link:
    key: str
    section: str
    parent: str
    text: str
    edition: str
    day: str
    binding: str

    def trace(self):
        return dict(
            id=self.key,
            section=self.section,
            hash=digest(self.text),
            parent=digest(self.parent),
            source=self.edition,
            day=self.day,
            binding=self.binding,
        )


def partition(raw):
    matches = list(ITEM.finditer(raw))
    if not matches or [int(m[1]) for m in matches] != list(range(1, len(matches) + 1)):
        return
    slots = [
        clean(raw[m.end() : matches[i + 1].start() if i + 1 < len(matches) else None])
        for i, m in enumerate(matches)
    ]
    if all(slots) and not any(re.search(r"\d+\.", v) for v in slots):
        return slots


class Book:
    def __init__(self, edition, day):
        if edition["day"] > day or edition.get("law", "001671") != "001671":
            raise ValueError("wrong statute or effective date")
        self.edition = edition
        self.rows = edition["rows"]
        self.articles = {}
        for k in self.rows:
            code, article, p = k.split(".")
            if code == "cpa":
                self.articles.setdefault(article, []).append(p)
        self.order = sorted(self.articles, key=lambda a: tuple(map(int, a.split("-"))))

    def resolve(self, ref, origin=None):
        s = clean(ref)
        m = CITE.fullmatch(s)
        if not m or not s or origin is not None and origin not in self.rows:
            return
        article, sub, p, item, part = m.groups()
        if not article:
            if not origin or s.startswith(("형사소송법", "「")):
                return
            _, article, here = origin.split(".")
            if s.startswith("전조"):
                i = self.order.index(article)
                if not i or p == "전항":
                    return
                article = self.order[i - 1]
            elif p == "전항":
                if int(here) < 2:
                    return
                p = f"제{int(here)-1}항"
            elif not p:
                p = f"제{here}항" if here != "0" else None
        elif sub:
            article += "-" + sub
        if p == "전항" or article not in self.articles:
            return
        if p:
            number = p[1:-1]
            if not int(number):
                return
        elif self.articles[article] == ["0"]:
            number = "0"
        else:
            return  # never silently use paragraph one
        key = "cpa." + article + "." + number
        row = self.rows.get(key)
        if not row or row.get("caution") or not row["text"] or row["text"].startswith("삭제"):
            return
        raw = row["text"]
        parent = clean(raw)
        text = parent
        if item:
            slots = partition(raw)
            if not slots or part:
                return
            if item == "각호":
                text = tuple(slots)
            elif 1 <= int(item[1:-1]) <= len(slots):
                text = slots[int(item[1:-1]) - 1]
            else:
                return
        elif part:
            chunks = re.split(r"[.](?=다만,?|단,)", parent)
            if len(chunks) != 2 or any("." in x for x in chunks):
                return
            text = chunks[part == "단서"]
        return Link(
            key,
            (item or part or "whole"),
            parent,
            text,
            self.edition["id"],
            self.edition["day"],
            digest([self.edition["id"], key, row]),
        )

    def edges(self, key):
        # Link only fully scoped references. Application by analogy needs separate substitutions.
        raw = clean(self.rows[key]["text"])
        if re.search(r"「(?!형사소송법)|다른법률|같은법|(?:[가-힣]+법|규칙)제", raw):
            return []
        out = []
        for m in re.finditer(
            r"(?:제\d+조(?:의\d+)?(?:제\d+항)?|전조|전항|제\d+항)(?:제\d+호|각호)?(?:본문|단서)?",
            raw,
        ):
            link = self.resolve(m[0], key)
            if link and link.key != key:
                out.append(
                    dict(
                        origin=key,
                        span=m.span(),
                        kind="mutatis_mutandis" if "준용" in raw else "reference",
                        target=link.trace(),
                    )
                )
        return out
