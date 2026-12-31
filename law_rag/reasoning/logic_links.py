"""Proofs from a cross-reference or an expressly quoted statutory item.

An item definition establishes the meaning of the item, never the satisfaction
of its enclosing paragraph. A delegation is not a finding of mandatory process.
"""

import re
from datetime import date
from html import unescape
from .logic_tree import clean
from .logic_modal import modal
from .exam_live import digest
from .doctrine_frames import extract, verify
from .doctrine_lineage import bench


def packet(text, method, value, units, **bindings):
    trace = [u.trace() for u in units]
    return dict(
        method=method,
        query=digest(text),
        truth=value,
        trace=trace,
        ids=[x["id"] for x in trace],
        hashes=[x["hash"] for x in trace],
        **bindings,
    )


def delegation(book, text):
    if "이행하게" not in clean(text):
        return []
    # A warrant is linked to the procedure, not to the separate power to issue it.
    definition, order = book.resolve("제69조"), book.resolve("제73조")
    if (
        not definition
        or not order
        or definition.text != "본법에서구속이라함은구인과구금을포함한다"
        or order.text != "피고인을소환함에는소환장을,구인또는구금함에는구속영장을발부하여야한다"
    ):
        return []
    out = []
    for key, row in book.rows.items():
        match = re.fullmatch(
            r"법원은([가-힣]+)으로하여금(제\d+조)의절차를이행하게할수있다", clean(row["text"])
        )
        if not match or row.get("caution") or not key.endswith(".0"):
            continue
        delegate, ref = match.groups()
        article, _, suffix = key.split(".")[1].partition("-")
        authority = book.resolve("제" + article + "조" + ("의" + suffix if suffix else ""))
        procedure = book.resolve(ref)
        if not authority or authority.key != key or not procedure:
            continue
        duty = re.fullmatch(
            r"피고인에대하여([가-힣,]+)기회를준후가아니면구속할수없다[.]다만,피고인이도망한경우에는그러하지아니하다",
            procedure.text,
        )
        if not duty:
            continue
        # Require the entire notice and opportunity, in the same order.
        expected = (
            "법원은피고인에대한구속영장을발부함에있어서,피고인에게"
            + duty[1]
            + "기회를주는것을"
            + delegate
            + "으로하여금이행하게할수있다"
        )
        target = modal(expected)
        result = target.compare(modal(text)) if target else None
        if result is not None:
            out.append(
                packet(
                    text,
                    "delegated_procedure",
                    result,
                    [authority, procedure, definition, order],
                    action=digest(duty[1]),
                    scope="permission_only",
                    edge=book.edges(key),
                )
            )
    return out


def revision_index(html, edition):
    """Only accept an unbroken full set of paragraphs with one adjacent revision note."""
    raw = "".join(unescape(re.sub("<[^>]*>", "", html)).split())
    index = {}
    for key, row in edition["rows"].items():
        if not key.endswith(".1") or not row.get("items") or row.get("caution"):
            continue
        ref = key.split(".")[1]
        head = "제" + ref + "조(" + row["title"] + ")"
        if not ref.isdigit() or raw.count(head) != 1:
            continue
        group = [(k, v) for k, v in edition["rows"].items() if k.startswith("cpa." + ref + ".")]
        full = head + "".join(
            chr(0x245F + int(k.split(".")[2])) + "".join(v["text"].split())
            for k, v in sorted(group, key=lambda pair: int(pair[0].split(".")[2]))
        )
        m = re.search(re.escape(full) + r"\[전문개정(\d{4})\.(\d+)\.(\d+)\.\]", raw)
        if m:
            index[key] = dict(
                day=date(*map(int, m.groups())).isoformat(),
                edition=edition["id"],
                hash=digest(m[0]),
            )
    return index


DEFINITION = re.compile(
    r"(?:「형사소송법」|형사소송법)(제\d+조제\d+항)의([가-힣]+)선정사유중(제\d+호)에서정한‘([^’]+)’라고함은,?(.+)경우를의미하고,?(.+)경우는이에해당(한다|하지않는다|하지아니한다)"
)
RATIO = re.compile(
    r"원래([^,]+)등에비추어볼때(.+)경우를의미하고(.+)있거나(.+)경우는이에해당하지않는다"
)


def item_meaning(book, timeline, history, revisions, text):
    q = DEFINITION.fullmatch(clean(text))
    if not q or timeline.day < book.edition["day"]:
        return []
    parent, title, number, phrase, included, excluded, sign = q.groups()
    unit = book.resolve(parent + number)
    if not unit or unit.text != phrase or book.rows[unit.key]["title"] != title:
        return []
    if "변호인을선정하여야한다" not in unit.parent.split("1.")[0]:
        return []
    note = revisions.get(unit.key)
    if not note:
        return []
    anchor = "형사소송법" + parent + number
    prefix = anchor + "의‘" + phrase + "’라고함은"
    proofs = []
    for key, d in timeline.docs.items():
        if phrase not in clean(d["summary"]) or anchor not in clean(d["articles"]):
            continue
        if (
            d["ref"] in timeline.held
            or bench(d) == "plenary"
            or not note["day"] < d["day"] <= timeline.day
        ):
            continue
        # The court itself must quote this item, followed by an unchanged paragraph
        # in every available later snapshot, including a full-text revision marker.
        chain = [v for v in history if d["day"] <= v["day"] <= timeline.day]
        if not any(v["id"] == note["edition"] for v in chain) or any(
            v["rows"].get(unit.key) != book.rows[unit.key] for v in chain
        ):
            continue
        for x in extract(key, d):
            if not x.standalone or not x.text.startswith(prefix):
                continue
            m = RATIO.fullmatch(x.text[len(prefix) :])
            if not m or included != m[2] or excluded != m[3] + "있는":
                continue
            if any(
                t in m[3] + m[4]
                for t in (
                    "다만",
                    "제외",
                    "경우",
                    "아니면",
                    "거나",
                    "한하여",
                    "조건",
                    "에만",
                    "특별한",
                )
            ):
                continue
            verify(x, d)
            proofs.append(
                packet(
                    text,
                    "quoted_item_scope",
                    sign != "한다",
                    [unit, x],
                    revision=note,
                    later=digest([(v["id"], v["day"], v["rows"][unit.key]) for v in chain]),
                    components=[True, sign != "한다"],
                    disjunct=digest(m[3]),
                )
            )
    return proofs
