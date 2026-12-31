"""246. Side-channel review. Page annotations never participate in proof search."""

from collections import Counter
import re
from types import SimpleNamespace

from .doctrine_topics import Topics
from .exam_doctrine import CUT
from .exam_live import digest


def compare(registry, note, line):
    if note["passage"] != digest(line) or note["issued"] > registry.book.day:
        raise ValueError("unbound annotation")
    if note["status"] == "ocr_review":
        return "ocr_review"
    quotes = re.findall("“([^“”]+)”", line)
    if len(quotes) != 1 or line.count("“") != 1 or line.count("”") != 1:
        return "unresolved"
    claim = quotes[0]
    # Require a named case and all explicit statute references on the very same line.
    for path in registry.prove(claim):
        case, *laws = path["trace"]
        if (
            case["day"] <= note["issued"]
            and case["id"].split(":")[0] in note["targets"]
            and all(l["id"] in note["targets"] for l in laws)
        ):
            return "aligned" if path["truth"] else "conflict_review"
    return "unresolved"


def inspect(registry, sources=()):
    book = registry.book
    units = {
        k: SimpleNamespace(case=False, day=book.current["day"], ref=k.split(".")[1])
        for k in book.current["rows"]
        if k.startswith("cpa.")
    }
    topics = Topics(book.tl, units)
    reviews = []
    for source in sources:
        data = source["data"]
        chapters = {int(k): v for k, v in source["chapters"].items()}
        start = len(topics.book.rows)
        topics.ingest(data, source["issued"], author=source["author"], chapters=chapters)
        lines = {
            (p["page_number"], digest(s)): s for p in data["pages"] for s in CUT.split(p["text"])
        }
        for note in topics.book.rows[start:]:
            line = lines[note["page"], note["passage"]]
            reviews.append((digest(note), compare(registry, note, line)))
    rules = [r for group in registry.index.values() for r in group]
    # Source controls are independent of the exam. Dropping a guard boundary
    # must not return the intact rule, even if another rule matches.
    drops = 0
    for r in rules:
        text = r.location.anchor
        if r.guards and registry.prove(text):
            for i, j in r.guards:
                if any(r.trace()["id"] in p["ids"] for p in registry.prove(text[:i] + text[j:])):
                    raise ValueError("detached qualifier")
                drops += 1
    return dict(
        guard_deletions=drops,
        project_topics=len(topics.tree),
        rules=len(rules),
        guarded=sum(bool(r.guards) for r in rules),
        usable=sum(bool(registry.prove(r.location.anchor)) for r in rules),
        registry=digest([r.trace() for r in rules]),
        documents=len(topics.book.sources),
        annotations=Counter(state for _, state in reviews),
        review=digest(reviews),
    )
