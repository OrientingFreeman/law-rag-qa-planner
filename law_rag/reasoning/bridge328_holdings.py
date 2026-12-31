"""325. Retry only intact 310 candidates. New proofs cannot validate one another."""

from collections import Counter, defaultdict
from copy import copy
from .bridge328_peers import Peers
from .align304_match import trace
from .cite310_history import verify_all
from .cite310_laws import application
from .propose316_plan import packet, titles
from .propose316_match import options
from .propose316_gate import support
from .exam_live import digest


def unanchored(source, prior, pool, row, task, laws):
    book = prior.book
    r = row.r
    doc = book.tl.docs[r.key]
    raw = doc["body"][r.start : r.end]
    if task["text"] != raw or digest(raw) != r.raw_hash:
        raise ValueError("unbound reason")
    attempted = set()
    results = []
    passed = False
    for article in task["options"]:
        _, link, ev = options(doc, row.p, article)
        if not link:
            continue
        rel = application(link, raw)
        if not rel:
            continue
        attempted.add(link.units)
        status, refs = verify_all(link, laws, r.day, book.day)
        if status != "verified":
            continue
        passed = True
        peer = pool.find(row, link, refs)
        # The statute itself must match the whole proposition if no peer exists.
        mode = "peer" if peer else support(prior, row, link, refs, article)[0]
        if mode not in ("peer", "statute"):
            continue
        extra = ev or dict(item=0, layout="missing", summary=None)
        signed = trace(
            r,
            row.p,
            source.graph,
            doc,
            dict(extra, binding=link.trace(), application=rel, corroboration=mode),
        )
        results.append([signed, *refs, *peer])
    if not attempted:
        return "unbound", []
    if not passed:
        return "history", []
    if not results:
        return "unconfirmed", []
    unique = {digest(proof): proof for proof in results}
    if len(unique) != 1:
        return "ambiguous", []
    return "accepted", next(iter(unique.values()))


def restore(source, prior, laws):
    if source.book is not prior.book:
        raise ValueError("mixed timelines")
    names = titles(source.book)
    pool = Peers(source, laws)
    target = copy(prior)
    target.status = prior.status.copy()
    target.index = defaultdict(list, {k: list(v) for k, v in prior.index.items()})
    counts = {"implicit": Counter(), "linked": Counter()}
    stamps = []
    for original, previous in prior.reviews:
        ident = digest(original.r.trace())
        row = pool.rows[ident]
        if (row.p, row.r, row.link, row.old) != (
            original.p,
            original.r,
            original.link,
            original.old,
        ):
            raise ValueError("changed baseline candidate")
        units = []
        if row.link.state == "linked":
            group = "linked"
            status = row.state
            if previous == "accepted":
                if status != "verified":
                    raise ValueError("previous holding needs review")
                status = "retained"
            elif status == "verified":
                peer = [] if row.summary else pool.find(row, row.link, row.units[1:])
                if row.summary or (peer and row.link.source == "direct"):
                    status, units = "accepted", row.units + peer
                else:
                    status = "unconfirmed"
        else:
            v = packet(row, source.book, names)
            if not v or v[1]["kind"] != "implicit":
                continue
            group = "implicit"
            status, units = unanchored(source, prior, pool, row, v[1], laws)
        if units:
            target.index[row.p.key].append((row.p, row.r, units))
            target.status[row.old] -= 1
            target.status["accepted"] += 1
        stamps.append((ident, group, status, digest(units)))
        counts[group][status] += 1
    for group in target.index.values():
        group.sort(key=lambda x: (x[1].key, x[1].start))
    target.manifest = digest([prior.manifest, sorted(stamps)])
    return target, counts
