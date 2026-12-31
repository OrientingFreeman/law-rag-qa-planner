"""314. The model may request a check; only dated sources can supply a proof."""

from .align304_logic import proposition
from .align304_match import trace
from .auto298_scope import extract as rules
from .cite310_history import verify_all
from .cite310_index import independent
from .cite310_laws import application
from .exam_live import digest
from .propose316_plan import packet
from .propose316_extract import extract, expected
from .propose316_match import options


def support(index, row, link, laws, article):
    # Require the entire rule to be independently attested. Title similarity,
    # article occurrence and model agreement cannot satisfy this requirement.
    book = index.book
    for u in laws:
        if not u["id"].startswith(f"cpa.{article}.") or not any(
            ref.law == "cpa"
            and ref.article == article
            and not (ref.item or ref.letter or ref.part)
            and u["request"] == digest(ref.__dict__)
            for ref in link.units
        ):
            continue
        para = book.current["rows"].get(u["id"])
        if (
            para
            and not para.get("items")
            and not para.get("caution")
            and digest(para["text"]) == u["hash"]
            and proposition(para["text"]) == row.p
        ):
            return "statute", []
    for p, r, units in index.index.get(row.p.key, ()):
        if (
            p == row.p
            and independent(book, row.r, r)
            and any(u.get("document") and u["id"] == r.key for u in units)
            and {(u["id"], u["hash"]) for u in laws}
            == {(u["id"], u["hash"]) for u in units if "document" not in u}
            and all(
                not ref.item and not ref.letter and not ref.part for ref in link.units
            )
            and all(
                not u.get("document")
                or (
                    u["id"] != row.r.key
                    and digest(book.tl.docs[u["id"]]) == u["document"]
                )
                for u in units
            )
        ):
            return "other_holding", units
    return "", []


def verify(index, row, task, suggestion, names, library, graph):
    book = index.book
    r = row.r
    doc = book.tl.docs[r.key]
    if (
        row.link.state != "no_anchor"
        or row.old != "references"
        or task["kind"] != "implicit"
    ):
        return "not_eligible", []
    if (
        graph.book is not book
        or r.day > book.day
        or r.day != doc["day"]
        or r.ref != doc["ref"]
        or r.ref in book.tl.held
        or r.key in book.alerts
        or graph.review(r)[0] in ("review", "opinion")
        or not any(known is row for known, _ in index.reviews)
    ):
        return "authority", []
    value = packet(row, book, names)
    if not value or value[1] != task or r not in rules(r.key, doc):
        raise ValueError("changed citation plan or rule")
    if not suggestion:
        return "unparsed", []
    labels = suggestion.scope, suggestion.effect, suggestion.article
    checked = extract(doc, (r.start, r.end), task, labels)
    if checked != suggestion or proposition(task["text"]) != row.p:
        raise ValueError("candidate changed after extraction")
    if not all(labels):
        return "abstain", []
    if labels[:2] != expected(row.p):
        return "structure", []
    status, link, ev = options(doc, row.p, suggestion.article)
    if not link:
        return status, []
    rel = application(link, task["text"])
    if not rel:
        return "precedence", []
    status, laws = verify_all(link, library, r.day, book.day)
    if status != "verified":
        return status, []
    mode, other = support(index, row, link, laws, suggestion.article)
    if not mode:
        return "no_independent_support", []
    entry = ev or dict(item=0, layout="missing", summary=None)
    signed = trace(
        r,
        row.p,
        graph,
        doc,
        dict(
            entry,
            binding=link.trace(),
            application=rel,
            corroboration=mode,
            proposal=digest(suggestion.trace()),
        ),
    )
    return "accepted", [signed, *laws, *other]
