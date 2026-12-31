"""258. Keep item boundaries, provisos and incorporation references under their parent."""

from dataclasses import dataclass
import re

from .exam_live import digest
from .ground262_cases import Rule, split
from .semantics256_alignment import term
from .semantics256_normal import normalize

ITEM = re.compile(r"(?:^|\s)([1-9]\d*)[.]\s+")
EXCEPTION = re.compile(r"(?<=[.。])\s*(?=다만|단[,，])")
REFERENCE = re.compile(r"제\s*(\d+)\s*조(?:의(\d+))?(?:\s*제\s*(\d+)\s*항)?")
OPEN = re.compile(
    r"전[0-9]*항|전조|제\d+[조항호]|이경우|본문|단서|각호|다음|준용|그러하지|삭제|개정|신설|다만|제외|[.。]|「"
)


@dataclass(frozen=True)
class Provision:
    key: str
    title: str
    main: str
    proviso: str
    items: tuple[str, ...]
    references: tuple[str, ...]
    incorporates: bool
    complete: bool
    trace: dict | None

    def rules(self):
        if (
            not self.complete
            or not self.trace
            or self.proviso
            or self.references
            or self.incorporates
        ):
            return
        text = self.main
        if self.items:
            # One branch is sufficient only if the statute expressly says so.
            marker = re.match(r"다음각호의어느하나에해당하는경우에(?:는)?", text)
            if not marker:
                return
            text = text[marker.end() :]
        if OPEN.search(text):
            return
        try:
            value = normalize(text).value
        except ValueError:
            return
        guards, effect = split(value)
        if not term(effect):
            return
        if not self.items:
            yield Rule("statute", self.key, guards, effect, (self.trace,))
        else:
            for i, item in enumerate(self.items, 1):
                if item.endswith("때") and not OPEN.search(item):
                    yield Rule(
                        "item",
                        self.key,
                        (item + "에는", *guards),
                        effect,
                        (dict(self.trace, item=i, item_hash=digest(item)),),
                    )


def parse(key, row, trace):
    raw = row["text"]
    if trace and (trace["id"] != key or trace["hash"] != digest(raw)):
        raise ValueError("detached statute")
    parts = EXCEPTION.split(raw, maxsplit=1)
    body = parts[0]
    markers = list(ITEM.finditer(body))
    valid = bool(markers) == bool(row.get("items")) and [int(m[1]) for m in markers] == list(
        range(1, len(markers) + 1)
    )

    def compact(s):
        return "".join(s.split()).rstrip(".。")

    main = compact(body[: markers[0].start()] if markers else body)
    items = tuple(
        compact(body[m.end() : markers[i + 1].start() if i + 1 < len(markers) else None])
        for i, m in enumerate(markers)
    )
    # A mixed citation may change the referent of every subsequent article.
    external = re.search(
        r"「(?!형사소송법」)|(?:형법|민사소송법|헌법|규칙|특례법|특별법)\s*제", raw
    )
    prefix = "unresolved." if external else "cpa."
    refs = tuple(
        dict.fromkeys(
            prefix + a + ("-" + b if b else "") + "." + (p or "0")
            for a, b, p in REFERENCE.findall(raw)
        )
    )
    return Provision(
        key,
        row.get("title", ""),
        main,
        compact(parts[1]) if len(parts) > 1 else "",
        items,
        refs,
        "준용" in raw,
        bool(valid and main and all(items) and not row.get("caution")),
        trace,
    )


def provisions(book):
    return {
        k: parse(k, row, book.law(k[4:], r".+"))
        for k, row in sorted(book.current["rows"].items())
        if k.startswith("cpa.") and row.get("text")
    }
