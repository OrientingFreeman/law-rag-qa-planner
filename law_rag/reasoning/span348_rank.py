"""346. Allocate a fixed candidate budget per claim. No reference answers or traces."""

from collections import defaultdict
from heapq import nsmallest
import re
from .auto298_graph import ARTICLE
from .join344_search import expand
from .syntax322_korean import compact
from .scope338_rank import scores


def citations(raw):
    """Extract only explicit Act lists. Reset the law at an item or a foreign instrument."""
    active = False
    for token in re.split(r",|및|/|\[\d+\]", compact(raw)):
        if token.startswith("형사소송법"):
            active = True
            token = token[len("형사소송법") :]
        match = ARTICLE.fullmatch(re.sub(r"제\d+호$", "", token))
        if not match:
            active = False
        elif active:
            yield match[1] + ("-" + match[2] if match[2] else ""), match[3]


def allocate(index, q):
    values = scores(index.search, q)
    wide = tuple(nsmallest(24, values, key=lambda k: (-values[k], k)))
    primary = wide[:12]
    links = index.links
    groups = [links.neighbors(k, values) for k in primary]
    bundle = links.bundle(primary, groups)
    linked = expand(primary, wide, groups, bundle)
    extra = index.supplement.rank(q)
    # Protect the leading result and short explicit dependency chains. Rank
    # sibling paragraphs together for an unqualified article citation.
    keep = dict.fromkeys(primary)
    if len(bundle) <= 6:
        keep.update(dict.fromkeys(bundle))
    keep.update(dict.fromkeys(extra[:3]))
    ranked = defaultdict(int)
    for i, k in enumerate(linked[12:]):
        ranked[k] += 60 - 3 * i
    for i, k in enumerate(wide[12:]):
        ranked[k] += 30 - i
    for pos, k in enumerate((*primary[:4], *extra[:3])):
        doc = index.supplement.docs.get(k) or index.book.tl.docs.get(k)
        if not doc:
            continue
        for article, para in set(citations(doc["articles"])):
            for name in links.article.get(article, ()):
                if not para or name.endswith("." + para):
                    ranked[name] += 65 if pos == 0 or k in extra else 24
    for pos, group in enumerate(groups[:4]):
        for k in group:
            ranked[k] += max(1, 14 - pos * 3)
    for k in sorted(ranked, key=lambda k: (-ranked[k], -values.get(k, 0), k)):
        keep.setdefault(k, None)
        if len(keep) >= len(wide):
            break
    mixed = tuple(keep)[: len(wide)]
    return wide, linked, mixed
