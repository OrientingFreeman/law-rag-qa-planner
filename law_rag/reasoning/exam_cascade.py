"""Bounded, same-edition derivations. Every branch needs a separate witness."""

import re
from .exam_independent import proof
from .exam_modality import standard
from .exam_fact_bindings import conditions
from .exam_scope import branches, comparison, shape
from .exam_live import digest

# Full reviewed operative rows in the edition in force. Never borrow a later revision.
EDITION = {
    "cpa.262-4.1": "af917db32e790c851e88b865bdb76a3b27e0954416ae0d569e4b344e63916ad2",
    "cpa.262.2": "d3d58770f8a5bd1ff77e3b124a59c8367472bdebb59bf43f4eb826679cd667da",
    "cpa.438.2": "0dcff32ea9170de366c5e683d39721bc1f25dbc66f359babd87100eb75b2762d",
}


def checked(asof):
    out = dict(asof.units)
    bank = getattr(asof.engine, "bank", None)
    if not bank or not bank.edition or bank.edition["id"] != "l199774":
        return out
    ed = bank.edition
    for k, h in EDITION.items():
        r = ed["rows"].get(k)
        u = asof.engine.sources.get(k)
        if not u or not r or digest(r) != h or r.get("caution") or u.status != "edition_review":
            continue
        if (u.key, u.source, u.day, u.text, u.title, u.items) == (
            k,
            ed["id"],
            ed["day"],
            r["text"],
            r["title"],
            r.get("items", False),
        ) and u.day <= asof.engine.day:
            out[k] = u
    return out


def same(units, *keys):
    rows = [units.get(k) for k in keys]
    if all(rows) and len({(u.source, u.day) for u in rows}) == 1:
        return rows
    return []


def statutory_links(units, claim):
    s = standard(claim)
    # Resolve both the application and the resulting order, preserving the suspension endpoint.
    group = same(units, "cpa.260.1", "cpa.262.2", "cpa.262-4.1")
    if group:
        request, order, effect = (standard(u.text) for u in group)
        if (
            "검사로부터공소를제기하지않는다는통지" in request
            and "재정을신청할수있다" in request
            and order.startswith("법원은재정신청서를송부받은날부터")
            and "신청을기각한다" in order
            and "공소제기를결정한다" in order
            and effect.startswith(
                "제260조에따른재정신청이있으면제262조에따른재정결정이확정될때까지"
            )
        ):
            projection = effect.replace("제260조에따른", "검사의불기소처분에대하여").replace(
                "제262조에따른", ""
            )
            if (value := comparison(shape(projection), shape(s))) is not None:
                yield dict(
                    proof("application_order_effect", value, group),
                    steps=["request", "order", "endpoint"],
                )
    group = same(units, *(f"cpa.438.{i}" for i in range(1, 5)))
    if group:
        hear, items, absence, duty = (standard(u.text) for u in group)
        if (
            "재심개시의결정이확정" in hear
            and "전항의심판" in items
            and "전항의경우에는" in absence
            and "변호인이출정하지않으면개정하지못한다" in absence
            and duty.startswith("전2항의경우에재심을청구한자가")
        ):
            m = re.search(r"1\.([가-힣]+)또는([가-힣]+)을위하여재심의청구가있는때2\.", items)
            if m:
                for actor in m.groups():
                    projected = duty.replace(
                        "전2항의경우에",
                        actor + ("를" if (ord(actor[-1]) - 44032) % 28 == 0 else "을") + "위하여",
                    ).replace("청구한자가", "청구한자가재심심판절차에서")
                    if (
                        v := comparison(
                            shape(projected), shape(s.replace("하지않은때에는", "하지않은경우에는"))
                        )
                    ) is not None:
                        yield dict(
                            proof("prior_paragraph_list", v, group),
                            item=1,
                            steps=["hearing", "scope", "absence", "duty"],
                        )


# Chain only a complete operative paragraph with no substitutions or unstated exceptions.
INCORP = re.compile(r"(.{3,60}경우에는)제(\d+)조제(\d+)항(?:의규정)?을준용한다")


def expand(units, start, limit=3):
    row = units.get(start)
    if not row or not 1 <= limit <= 4:
        return
    visited = []
    guards = []
    while True:
        if row in visited or row.items or len(visited) > limit:
            return
        visited.append(row)
        s = standard(row.text)
        m = INCORP.fullmatch(s)
        if not m:
            if len(visited) < 2 or re.search(r"전항|제\d+조|준용|다만|예외|그때|이경우|[.]", s):
                return
            return "".join(guards) + s, visited
        if re.search("각호|다만|[.]|전항|그경우|이경우|제외", m[1]):
            return
        guards.append(m[1])
        pair = same(units, row.key, "cpa." + m[2] + "." + m[3])
        if not pair:
            return
        row = pair[1]


def grounded(u, history, claim):
    """Follow a nested exception only if its parent also holds."""
    if u.items or re.search(r"전항|제\d+조|준용", standard(u.text)):
        return
    rules = branches(u.text)
    if not rules:
        return
    facts = []
    active = 0
    for i, branch in enumerate(rules[1:], 1):
        required = conditions(branch.guard)
        if not required:
            return
        witnesses = [history.fact(c) for c in required]
        if any(type(v) != bool or not refs for v, refs in witnesses):
            return
        facts.extend(h for _, refs in witnesses for h in refs)
        if not all(v for v, _ in witnesses):
            break
        active = i
    value = comparison(rules[active].effect, shape(claim))
    if value is not None:
        return dict(proof("nested_witness", value, [u]), facts=facts, branch=active)
