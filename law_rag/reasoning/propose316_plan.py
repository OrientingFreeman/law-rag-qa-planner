"""312. Sample complete reason spans and masked controls before model inference."""

import re
from .exam_live import digest
from .cite310_bind import catalogue
from .propose316_local import prompt

SIZE = 10


def titles(book):
    pairs = {}
    for k, row in sorted(book.current["rows"].items()):
        if not k.startswith("cpa.") or row.get("caution"):
            continue
        title = row.get("title", "")
        if title and len(title) <= 35 and "삭제" not in title:
            pairs[k.split(".")[1]] = title
    return pairs


def slots(seed, articles, names):
    pool = sorted(articles, key=lambda a: digest([seed, a]))
    choices = []
    for a in pool + sorted(names, key=lambda a: digest([a, seed])):
        if (
            a in names
            and a not in choices
            and all(names[a] != names[b] for b in choices)
        ):
            choices.append(a)
        if len(choices) == 3:
            break
    return sorted(choices, key=lambda a: digest(["slot", a, seed]))


def packet(row, book, names):
    r = row.r
    doc = book.tl.docs[r.key]
    raw = doc["body"][r.start : r.end]
    if digest(raw) != r.raw_hash:
        raise ValueError("changed source")
    if len(raw) > 210 or "<|" in raw or "|>" in raw:
        return
    links = row.link
    if row.old == "references" and links.state == "no_anchor":
        kind = "implicit"
        articles = {
            u.article
            for _, units in catalogue(doc["articles"])
            for u in units
            if u.law == "cpa"
        }
        if (
            not 1 <= len(articles) <= 3
            or not articles <= names.keys()
            or re.search(r"제\s*\d+\s*조", raw)
        ):
            return
        text = raw
    elif links.source == "direct" and len(links.body) == 1:
        anchor = links.body[0]
        if anchor.unit.law != "cpa" or anchor.unit.article not in names:
            return
        kind = "masked"
        articles = {anchor.unit.article}
        m = anchor.mention
        if not r.start <= m.start < m.end <= r.end:
            return
        text = raw[: m.start - r.start] + "[법조문]" + raw[m.end - r.start :]
        if re.search(r"제\s*\d+\s*조", text):
            return
    else:
        return
    key = digest([r.key, r.start, r.end, r.raw_hash])
    options = slots(key, articles, names)
    if not articles <= set(options) or len(options) != 3:
        return
    labels = [names[k] for k in options]
    return key, dict(
        kind=kind,
        text=text,
        titles=labels,
        options=options,
        source=digest(r.trace()),
        prompt=digest(prompt(text, labels)),
    )


def select(index):
    names = titles(index.book)
    pool = {}
    for row, _ in index.reviews:
        value = packet(row, index.book, names)
        if value:
            k, p = value
            pool[k] = (row, p)
    plan = {}
    seen = set()
    for kind in ("implicit", "masked"):
        count = 0
        for k, (row, p) in sorted(pool.items()):
            if p["kind"] != kind or row.r.ref in seen or row.p.key in seen:
                continue
            seen.update([row.r.ref, row.p.key])
            plan[k] = p
            count += 1
            if count == SIZE:
                break
        if count != SIZE:
            raise ValueError(f"insufficient {kind} sources: {count}")
    return plan
