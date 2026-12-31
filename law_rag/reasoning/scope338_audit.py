"""335. Diagnose after inference, never supply reference IDs to retrieval."""

from collections import Counter
import re
from .exam_live import digest
from .align304_sections import restore
from .syntax322_korean import compact, MENTION
from .syntax322_scope import outside, TOKEN, NEGATIVE
from .link334_search import grams
from .link334_audit import sources
from .bridge328_index import current


def profile(raw):
    value = compact(raw)
    visible = outside(value)
    if visible is None:
        return {"unbalanced": True}
    marks = [(m.lastgroup, m[0]) for m in TOKEN.finditer(visible)]
    return dict(
        actors=tuple(m[1] for m in MENTION.finditer(visible)),
        condition=tuple(t for k, t in marks if k in ("if", "only_if", "time")),
        exception=tuple(
            t for k, t in marks if k in ("exception", "limit", "concession")
        ),
        connectors=tuple(t for k, t in marks if k in ("alternative", "coordinate")),
        negation=tuple(NEGATIVE.findall(visible)),
        effect=tuple(
            re.findall(r"할수[없있]|하여야|해야|하지않|아니하|된다|무효|금지", visible)
        ),
        embedded=tuple(re.findall("[「‘“(]", value)),
    )


def passages(index, key):
    book = index.book
    if key in book.tl.docs:
        doc = book.tl.docs[key]
        if doc["day"] <= book.day:
            for item in restore(doc["summary"]).items:
                yield item.raw, item.stamp
    elif key.startswith("cpa."):
        row = book.current["rows"].get(key)
        if row:
            yield row["text"], (key, digest(row["text"]))
    else:
        family, _, number = key.partition(".")
        v = current(index.laws, family, book.day)
        if v and number in v.rows:
            raw = v.rows[number]["text"]
            yield raw, (key, digest(raw))


def review(index, q, old, check, rank, expanded):
    if (
        q.key != old["query"]
        or check["claim"] != old["claim"]
        or digest(rank) != old["rank"]
    ):
        raise ValueError("changed baseline")
    group = old["audit"]
    if not group or old["licences"]:
        return
    refs = sources(check)
    if digest(refs) != group["reference"]:
        raise ValueError("changed source set")
    words = grams(q.text)
    view = profile(q.text)
    details = []
    for key in sorted(set(rank) & set(refs)):
        options = []
        for raw, stamp in passages(index, key):
            terms = grams(raw)
            overlap = len(words & terms)
            if overlap >= 3:
                options.append(
                    (overlap * 20000 // (len(words) + len(terms)), digest(stamp), raw)
                )
        if not options:
            continue
        similarity, stamp, raw = max(options)
        other = profile(raw)
        details.append(
            dict(
                source=digest(key),
                passage=stamp,
                overlap=similarity,
                differences=sorted(
                    k for k in set(view) | set(other) if view.get(k) != other.get(k)
                ),
            )
        )
    return dict(
        state=group["state"],
        first=group["first"],
        details=details,
        alternative=next((i for i, k in enumerate(expanded, 1) if k in refs), 0),
    )


def summary(rows):
    results = {}
    for row in rows:
        a = row["audit"]
        if not a:
            continue
        group = results.setdefault(a["state"], Counter())
        group["total"] += 1
        group["extra_hit"] += int(not a["first"] and bool(a["alternative"]))
        group["lost_hit"] += int(bool(a["first"]) and not a["alternative"])
        group["located"] += int(bool(a["details"]))
        group.update({k for item in a["details"] for k in item["differences"]})
    return results
