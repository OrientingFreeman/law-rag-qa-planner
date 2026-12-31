"""Closed Korean constructions. No appeal to a missing exception or a neighboring answer."""

import re
from .exam_live import digest
from .compound_tree import atom as A, both, either, negate
from .compound_sources import Join
from .compound_exceptions import Provision, resolve
from .ratio_sections import readings


def signed(name, positive):
    return A(name) if positive else negate(A(name))


def statutory(book, text):
    s = readings(text)
    # Abstract competence only. The existential grant retains its statutory
    # precondition. Never authorize a concrete bail application from this projection.
    m = re.fullmatch(
        r"법원은(?:상당한이유가있는때에는)?(직권|보석청구권자의청구)(?:또는(직권|보석청구권자의청구))?에의하여결정으로보석을허가할수(있다|없다)",
        s,
    )
    if m:
        if m[1] == m[2]:
            return []
        j = Join(text, book.day, "bail_competence")
        request = book.law("94.0", "법원에구속된피고인의보석을청구할수있다$")
        grant = book.law(
            "96.0",
            "법원은제95조의규정에불구하고상당한이유가있는때에는직권또는제94조에규정한자의청구에의하여결정으로보석을허가할수있다$",
        )
        j.add("grant_with_sufficient_grounds", True, [grant])
        j.add("motion", True, [request, grant])
        j.add("own", True, [grant])
        modes = [A("own" if k == "직권" else "motion") for k in (m[1], m[2]) if k]
        # A list of authorized routes claims availability of each route.
        routes = both(*modes) if len(modes) > 1 else modes[0]
        return j.conclude(
            (
                routes
                if m[3] == "있다"
                else both(*(negate(k) for k in modes)) if len(modes) > 1 else negate(routes)
            ),
            A("grant_with_sufficient_grounds"),
        )
    m = re.fullmatch(
        "법인에대한형사처벌이양벌규정을통하여인정되는경우에도법인의당사자능력은(인정된다|인정되지않는다)",
        s,
    )
    if m:
        j = Join(text, book.day, "corporate_party")
        representative = book.law(
            "27.1", "피고인또는피의자가법인인경우에는그대표자가소송행위를대표한다"
        )
        dissolution = book.law("328.1", "피고인인법인이존속하지아니하게되었을때")
        j.add("corporate_defendant", True, [representative])
        j.add("corporate_party", True, [representative, dissolution])
        return j.conclude(signed("corporate_party", m[1] == "인정된다"), A("corporate_defendant"))
    return []


def evidence(book, text):
    s = readings(text)
    m = re.fullmatch(
        "공범인공동피고인은(?:당해)?소송절차에서분리되어피고인의지위에서벗어나게되면다른공동피고인에대한공소사실에관하여증인이될수(있지만|있고|없지만)대향범인공동피고인의경우에는증인이될수(없다|있다)",
        s,
    )
    if m:
        sources = book.link(
            "공동피고인이소송절차의분리로.{0,80}대향범인공동피고인의경우에도동일한법리가적용되는지여부[(]적극",
            "소송절차가분리되어피고인의지위에서벗어나게되면다른공동피고인에대한공소사실에관하여증인이될수있고이는대향범인공동피고인의경우에도다르지않다",
            [("146.0", "다른규정이없으면누구든지증인으로신문할수있다")],
        )
        j = Join(text, book.day, "separate_witness")
        for name in ("separated", "ordinary", "opposing"):
            j.add(name, True, sources)
        return j.conclude(
            both(signed("ordinary", m[1] != "없지만"), signed("opposing", m[2] == "있다")),
            A("separated"),
        )
    m = re.fullmatch(
        "변호인의구속된피고인과의접견교통권에관한「?형사소송법」?제34조는형이확정되어집행중에있는수형자에대한재심개시의여부를결정하는재심청구절차에도그대로(적용된다|적용되지않는다)",
        s,
    )
    if m:
        sources = book.link(
            "접견교통권이재심청구절차에도준용되는지여부[(]소극",
            "형이확정되어집행중에있는수형자에대한재심개시의여부를결정하는재심청구절차에는그대로적용될수없다",
            [("34.0", "신체구속을당한피고인또는피의자와접견")],
        )
        j = Join(text, book.day, "prisoner_retrial")
        j.add("direct_application", False, sources)
        return j.conclude(signed("direct_application", m[1] == "적용된다"))
    return []


def indictment(book, text):
    s = readings(text)
    m = re.fullmatch(
        "공소사실의동일성이인정되는(?:범위내의)?공소사실의일부를(?:심판|소추)대상에서(?:제외시키는|제외하는|철회하는)것은공소취소에(해당한다|해당하지않는다)",
        s,
    )
    if not m:
        return []
    # Two holdings distinguish narrowing within the same charge from
    # withdrawing a separate count. Do not reason from a converse alone.
    amend = book.link(
        "실체적경합관계.{0,50}철회절차",
        "공소장변경의방식에의한공소사실의철회는공소사실의동일성이인정되는범위내의일부공소사실에한하여가능.{0,125}공소의일부취소절차",
        [
            ("298.1", "공소사실의동일성을해하지않는한도에서허가"),
            ("255.1", "공소는제1심판결의선고전까지취소"),
        ],
    )
    scope = book.link(
        "공소장변경.{0,40}제329조의제한이적용되는지여부[(]소극",
        "공소사실의동일성이인정되지아니하고실체적경합관계.{0,150}이와달리포괄일죄.{0,90}일부철회의경우에는그러한제한이적용되지않는다",
        [("329.0", "공소취소에의한공소기각의결정이확정된때")],
    )
    j = Join(text, book.day, "partial_amendment")
    j.add("within_identity", True, amend)
    j.add("withdrawal", False, amend + scope if scope and amend else [])
    return j.conclude(signed("withdrawal", m[1] == "해당한다"), A("within_identity"))


def sentencing(book, text):
    s = readings(text)
    m = re.fullmatch(
        "사형·무기또는10년이상의징역이나금고가선고된사건에서는검사가양형부당을이유로피고인에게불이익한상고를제기하는것이(허용된다|허용되지않는다)",
        s,
    )
    if not m:
        return []
    rule = book.law(
        "383.0", "4[.]사형무기또는10년이상의징역이나금고가선고된사건.{0,70}형의양정이심히부당"
    )
    limits = book.link(
        "양형과경을이유로한검사상고의가부|검사가형이심히가볍다는이유로상고할수있는지여부[(]소극",
        "피고인에대하여사형무기또는10년이상의징역이나금고의형이선고된경우에있어서도형사소송법제383조제4항의해석상검사는그형이심히가볍다는이유로는상고할수없다",
        [("383.0", "형의양정이심히부당")],
    )
    if not limits or not rule:
        return []
    j = Join(text, book.day, "aggravation")
    for name in ("capital", "life", "threshold"):
        j.add(name, True, [rule])
    j.add("adverse_prosecution", True, limits)
    base = Provision(
        True,
        (digest(rule),),
        either(A("capital"), A("life"), A("threshold")),
        (Provision(False, tuple(map(digest, limits)), A("adverse_prosecution")),),
    )
    effect = resolve("appeal", j.scope, base, j.facts)
    if not effect:
        return []
    j.facts.append(effect)
    return j.conclude(signed("appeal", m[1] == "허용된다"), A("adverse_prosecution"))


def review(book, text):
    for adapter in (statutory, evidence, indictment, sentencing):
        if paths := adapter(book, text):
            return paths
    return []
