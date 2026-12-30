"""Explicit cross-references. Never compose two statutes on the strength of retrieval scores."""

import re
from .exam_auto import normal
from .exam_authorities import split_force
from .exam_entailment import relation, YES, NO
from .exam_independent import proof


def bundle(units, *suffixes):
    rows = [units.get("cpa." + s) for s in suffixes]
    if not all(rows) or len({(u.source, u.day) for u in rows}) != 1:
        return ()
    if any(u.key != "cpa." + s or u.case for s, u in zip(suffixes, rows)):
        return ()
    return tuple(rows)


def modal(source, claim):
    a, x = split_force(source)
    b, y = split_force(claim)
    if a == b and x and y:
        return {YES: True, NO: False}.get(relation(x, y))


def linked_claims(units, claim):
    s = normal(claim.replace("․", "·"))
    paths = []

    def emit(rows, value, method):
        if type(value) is bool:
            paths.append(proof(method, value, rows))

    if "공소" in s and (rows := bundle(units, "264-2.0", "262.2")):
        limit, order = [normal(u.text) for u in rows]
        if (
            limit == "검사는제262조제2항제2호의결정에따라공소를제기한경우에는이를취소할수없다"
            and order.startswith("법원은재정신청서를")
            and order.endswith("2.신청이이유있는때에는사건에대한공소제기를결정한다")
        ):
            m = re.fullmatch(
                r"재정신청에서법원의공소제기결정에따라공소가제기된경우(?:에는)?검사는(?:공소취소를|공소를취소)(할수있다|할수없다)",
                s,
            )
            if m:
                emit(rows, m[1] == "할수없다", "order_and_withdrawal")

    if "전문심리위원" in s and (rows := bundle(units, "279-2.1", "279-3.2")):
        grant, revoke = [normal(u.text) for u in rows]
        if (
            grant.endswith(
                "결정으로전문심리위원을지정하여공판준비및공판기일등소송절차에참여하게할수있다"
            )
            and revoke
            == "법원은검사와피고인또는변호인이합의하여제279조의2제1항의결정을취소할것을신청한경우에는그결정을취소해야한다"
        ):
            scope = "검사와피고인또는변호인이합의하여전문심리위원의소송절차참여결정을취소할것을신청한경우에는"
            if s.startswith(scope):
                emit(
                    rows,
                    modal("법원은그결정을취소해야한다", s[len(scope) :]),
                    "revocation_by_agreement",
                )

    if "열람" in s and (rows := bundle(units, "266-3.1", "266-3.2", "266-3.5")):
        intro, refusal, exception = [normal(u.text) for u in rows]
        if (
            "공소제기된사건에관한서류또는물건" in intro
            and "공소사실의인정또는양형에영향을미칠수있는다음서류등" in intro
            and refusal.endswith("열람·등사또는서면의교부를거부하거나그범위를제한할수있다")
            and exception
            == "검사는제2항에도불구하고서류등의목록에대하여는열람또는등사를거부할수없다"
        ):
            m = re.fullmatch(
                r"검사는(?:공소사실의인정또는양형에영향을미칠수있는)?서류등의열람·등사또는서면의교부를(?:거부하는|제한하는)때에도(?:공소제기된사건에관한)?서류등의목록에대하여는열람또는등사를거부(할수있다|할수없다)",
                s,
            )
            if m:
                emit(rows, m[1] == "할수없다", "list_override")
        if notice := bundle(units, "266-3.1", "266-3.3"):
            duty = normal(notice[1].text)
            if (
                duty
                == "검사는열람·등사또는서면의교부를거부하거나그범위를제한하는때에는지체없이그이유를서면으로통지해야한다"
            ):
                m = re.fullmatch(
                    r"검사는(?:공소사실의인정또는양형에영향을미칠수있는서류등의)?열람·등사또는서면의교부를거부하거나그범위를제한하는때에는지체없이(?:피고인또는변호인에게)?그이유를(서면|구두|서면또는구두의방법)으로통지해야한다",
                    s,
                )
                if m and m[1] != "서면":
                    emit(notice, False, "required_written_form")

    # Restricted mutatis mutandis: only the warrant object can change.
    if "압수·수색영장" in s:
        for n in ("83.1", "83.2"):
            if not (rows := bundle(units, "115.2", n)):
                continue
            link, target = [normal(u.text) for u in rows]
            if link != "제83조의규정은압수·수색영장의집행에준용한다":
                continue
            if target.count("구속영장") != 1 or re.search(r"제\d+조|전항|[.]|다만|단서", target):
                continue
            if s == target.replace("구속영장", "압수·수색영장"):
                emit(rows, True, "warrant_incorporation")
    return paths
