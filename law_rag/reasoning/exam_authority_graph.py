"""Bounded, typed references between admissible provisions and holdings.
Reachability is diagnostic. Only a verified composition can decide a claim.
"""

from collections import defaultdict, deque
from dataclasses import dataclass
import re
from .exam_independent import proof
from .exam_links import bundle
from .exam_contradictions import compare_rule
from .exam_modality import standard
from .exam_live import digest
from .exam_authorities import DOCKET

REF = re.compile(r"제(\d+)조(?:의(\d+))?(?:제(\d+)항)?(?:제(\d+)호)?")
REL = re.compile(r"전(\d*)항")
ARTICLE = re.compile(r"cpa\.(\d+(?:-\d+)?)\.(\d+)")
OTHER = re.compile(r"(?:형법|민법|헌법|규칙|특별법|특례법|민사소송법|법률|소송규칙)(?:상)?$")
DEF = re.compile(
    r"(?:본법에서|이법에서)?([가-힣]{2,10}?)(?:이?라함은|이란|란)([가-힣]{2,12})[과와]([가-힣]{2,12})[을를]포함한다"
)


@dataclass(frozen=True, order=True)
class Edge:
    source: str
    target: str
    kind: str
    item: int = 0


class AuthorityGraph:
    def __init__(self, asof, review):
        self.units = asof.units
        self.nodes = dict(self.units)
        self.edges = defaultdict(set)
        articles = defaultdict(list)
        cases = defaultdict(list)
        for key, u in self.units.items():
            if m := ARTICLE.fullmatch(key):
                articles[m[1]].append(key)
        for key, u in asof.engine.sources.items():
            if (
                u.case
                and u.day <= asof.engine.day
                and u.ref not in asof.engine.changed
                and (u.status == "precedent_review" or key in review.items)
            ):
                self.nodes[key] = u
                cases[u.ref].append(key)
        for key, u in self.nodes.items():
            s = standard(u.text)
            for m in REF.finditer(s):
                prefix = s[: m.start()]
                if OTHER.search(prefix) or (u.case and not prefix.endswith("형사소송법")):
                    continue
                n = m[1] + ("-" + m[2] if m[2] else "")
                targets = [f"cpa.{n}.{m[3]}"] if m[3] else articles.get(n, [])
                for target in targets:
                    kind = (
                        "incorporation" if "준용" in s[m.end() :].partition(".")[0] else "citation"
                    )
                    self.add(key, target, kind, int(m[4] or 0))
            if m := ARTICLE.fullmatch(key):
                for back in REL.finditer(s):
                    for i in range(1, min(int(back[1] or 1), int(m[2]) - 1) + 1):
                        self.add(key, f"cpa.{m[1]}.{int(m[2])-i}", "previous")
            if u.case:
                for ref in DOCKET.findall(s):
                    for dest in cases.get(ref, ()):
                        if self.nodes[dest].day < u.day:
                            self.add(key, dest, "precedent")
        for k, cert in review.items.items():
            for a in cert.anchors:
                self.add(k, a.key, "reviewed_anchor")

    def add(self, key, target, kind, item=0):
        if key == target or target not in self.nodes:
            return
        u = self.nodes[key]
        v = self.nodes[target]
        if not u.case and (u.source, u.day) != (v.source, v.day):
            return
        if item and (not v.items or not re.search(rf"(?<!\d){item}\.", v.text)):
            return
        self.edges[key].add(Edge(key, target, kind, item))

    def expand(self, roots, depth=2, limit=24):
        if not 1 <= depth <= 3 or not 1 <= limit <= 64:
            raise ValueError("invalid graph budget")
        seen = set(roots)
        queue = deque((k, 0) for k in sorted(seen))
        paths = []
        while queue and len(paths) < limit:
            key, level = queue.popleft()
            if level >= depth:
                continue
            for edge in sorted(self.edges.get(key, ())):
                if edge.target in seen:
                    continue
                seen.add(edge.target)
                paths.append(edge)
                queue.append((edge.target, level + 1))
                if len(paths) >= limit:
                    break
        return paths

    def definitions(self, claim, ids):
        out = []
        s = standard(claim)
        for key in ids:
            u = self.units.get(key)
            if not u or not (m := DEF.fullmatch(standard(u.text))):
                continue
            category, left, right = m.groups()
            for value in (left, right):
                if hit := re.fullmatch(
                    re.escape(category)
                    + r"[은는]"
                    + re.escape(value)
                    + r"[을를](포함한다|포함하지않는다)",
                    s,
                ):
                    out.append(proof("defined_member", hit[1] == "포함한다", [u]))
        return out

    def custody(self, s):
        # One provision defines custody, the other supplies the required instrument.
        if rows := bundle(self.units, "69.0", "73.0"):
            a, b = map(lambda u: standard(u.text), rows)
            d = DEF.fullmatch(a)
            r = re.fullmatch(
                r"피고인을소환함에는소환장을([가-힣]+)또는([가-힣]+)함에는([가-힣]+)을발부해야한다",
                b,
            )
            if d and r and d.groups()[1:] == r.groups()[:2]:
                # An inclusive definition cannot license other unlisted actions.
                m = re.fullmatch(
                    r"피고인을(구인|구금)하는경우에는([가-힣]+)을발부(해야한다|할의무가없다)", s
                )
                if m and m[1] in d.groups()[1:] and m[2] == r[3]:
                    return proof("defined_warrant", m[3] == "해야한다", rows)

    def claimant(self, s):
        rows = bundle(self.units, "93.0", "30.2", "94.0")
        if not rows or not any(e.target == rows[1].key for e in self.edges[rows[0].key]):
            return
        revoke, family, bail = [standard(u.text) for u in rows]
        if not (
            revoke
            == "구속의사유가없거나소멸된때에는법원은직권또는검사피고인변호인과제30조제2항에규정한자의청구에의하여결정으로구속을취소해야한다"
            and family
            == "피고인또는피의자의법정대리인배우자직계친족과형제자매는독립하여변호인을선임할수있다"
        ):
            return
        group, _, tail = bail.partition("법원에구속된피고인의")
        if tail != "보석을청구할수있다" or "동거인또는고용주" not in group:
            return
        # A complete transplant of the broader bail list into the cancellation
        # rule is invalid. Do not disqualify an individual with another capacity.
        if (
            s
            == "구속의사유가없거나소멸된때에는"
            + group
            + "법원에구속된피고인의구속취소를청구할수있다"
        ):
            return proof("claimant_list_transfer", False, rows)

    def participation(self, s):
        rows = bundle(self.units, "279-2.1", "279-2.2")
        if not rows:
            return
        grant, limits = [standard(u.text) for u in rows]
        if not grant.endswith(
            "전문심리위원을지정하여공판준비및공판기일등소송절차에참여하게할수있다"
        ):
            return
        main, sep, exception = limits.partition(".다만")
        if not sep or exception != "재판의합의에는참여할수없다" or main.count("기일에") != 1:
            return
        if not main.endswith("진술할수있다"):
            return
        for stage in ("공판준비기일", "공판기일"):
            first = main.replace("전문심리위원은", "전문심리위원은소송절차에참여하여").replace(
                "기일에", stage + "에"
            )
            if s == first[:-1] + "지만" + exception:
                return proof("participation_limit", True, rows)
            if s == first[:-1] + "지만" + exception.replace("없다", "있다"):
                return proof("participation_limit", False, rows)

    def reference_proofs(self, claim, ids):
        """Resolve explicit incorporation only within its stated application clause."""
        out = []
        s = standard(claim)
        for k in sorted(ids & self.units.keys()):
            u = self.units[k]
            if u.items:
                continue
            source = standard(u.text)
            for target, body, kind in referenced_readings(self, source, k):
                v = (kind, True) if body == s else compare_rule(body, s)
                if v is not None:
                    out.append(proof(kind, v[1], [u, target]))
        return out

    def prove(self, claim, ids):
        out = self.definitions(claim, ids) + self.reference_proofs(claim, ids)
        s = standard(claim)
        for method in (self.custody, self.claimant, self.participation):
            if (p := method(s)) and set(p["ids"]) & ids:
                out.append(p)
        return out


def order_reference(review, claim, ids):
    # Establish the *name* of the referenced court order from two different
    # dockets. The operative effect must come from the current statute itself.
    u = review.asof.units.get("cpa.264-2.0")
    if (
        not u
        or standard(u.text)
        != "검사는제262조제2항제2호의결정에따라공소를제기한경우에는이를취소할수없다"
    ):
        return
    m = re.fullmatch(
        r"재정신청에서법원의공소제기결정에따라공소가제기된경우(?:에는)?검사는(?:공소취소를|공소를취소)(할수있다|할수없다)",
        standard(claim),
    )
    if not m:
        return
    witnesses = [
        obj
        for obj in review.items.values()
        if obj.kind == "citation"
        and u in obj.anchors
        and "재정신청" in obj.unit.title
        and re.fullmatch(r"(?:형사소송)?법제262조제2항제2호(?:의|에따라)공소제기결정", obj.text)
    ]
    if len({obj.unit.ref for obj in witnesses}) < 2 or not any(
        obj.unit.key in ids for obj in witnesses
    ):
        return
    return proof("corroborated_order", m[1] == "할수없다", [u] + [obj.unit for obj in witnesses])


PARTY = r"[甲乙丙丁戊己庚辛壬癸A-Z]"
JOINT = re.compile(
    rf"이해가상반(?:되는|된)공동피고인({PARTY})[과와]({PARTY})중({PARTY})[이가]({PARTY})법무법인을변호인으로선임하고({PARTY})법무법인이담당변호사로({PARTY})[을를]지정하였는데법원이({PARTY})[을를]({PARTY})의국선변호인으로선정하였다면이는({PARTY})의국선변호인의조력을받을권리를(침해하는것이다|침해하지않는다)"
)


def role_bindings(claim):
    m = JOINT.fullmatch(standard(claim))
    if not m:
        return
    a, b, first, firm, designating, lawyer, appointed, second, affected, effect = m.groups()
    if (
        len({a, b, firm, lawyer}) == 4
        and {a, b} == {first, second}
        and affected == second
        and firm == designating
        and lawyer == appointed
    ):
        return digest([first, firm, lawyer, second]), effect == "침해하는것이다"


def paired_holding(review, claim, ids):
    binding = role_bindings(claim)
    if not binding:
        return
    for key, case in review.items.items():
        if key not in ids or case.kind != "joint_counsel":
            continue
        if not (
            "이해가상반된피고인들" in case.text
            and "담당변호사중1인또는수인" in case.text
            and "국선변호인의실질적조력을받을수없게" in case.text
            and case.text.endswith("권리를침해하는것이다")
        ):
            continue
        for reason in review.items.values():
            if (
                reason.unit.source == case.unit.source
                and reason.unit.ref == case.unit.ref
                and reason.unit.key != key
                and reason.anchors == case.anchors
                and reason.text.endswith("실질적조력을받을수있도록할의무가포함된다")
            ):
                return dict(
                    proof("related_holdings", binding[1], [case.unit, reason.unit, *case.anchors]),
                    binding=binding[0],
                )


def same_right(review, claim, ids):
    # The judgment must expressly extend the same right to the second participant.
    for key, item in review.items.items():
        if key not in ids or item.kind != "same_right":
            continue
        m = re.fullmatch(
            r".+전제가되므로(.+?)의형식으로수사기관에연행된([가-힣]+)에게도(.+와의)([가-힣]+)은당연히인정된다고보아야하고\1의형식으로연행된([가-힣]+)의경우에도이는마찬가지이다",
            item.text,
        )
        if not m:
            continue
        kind, a, link, right, b = m.groups()
        body = f"수사기관에{kind}형식으로연행된{a}에게는{link}{right}이인정되지만{kind}형식으로연행된{b}의경우에는그{right}이"
        t = standard(claim)
        if t in (body + "인정된다", body + "인정되지않는다"):
            return item.path("same_right", t.endswith("인정된다"))


def referenced_readings(graph, source, key):
    # A direct override can be compared only while preserving both the reference
    # and the exception. No inference if the authorizing provision is absent.
    m = re.fullmatch(r"제(\d+)조(?:제(\d+)항)?(?:의규정)?에도?불구하고(.+)", source)
    if m:
        dest = f"cpa.{m[1]}.{m[2] or '0'}"
        if any(edge.target == dest for edge in graph.edges[key]):
            yield graph.units[dest], source, "express_override"
    # Restrict substitution to entire articles named without qualifications.
    # A reference to a paragraph, article range or proviso is not a whole grant.
    original = graph.units[key].text
    before, sep, after = original.partition("의 규정은")
    if not sep or not before.startswith("제"):
        return
    incorporation = re.fullmatch(r"(.+?경우에)이를준용한다\.이경우(.+)본다", standard(after))
    if not incorporation:
        return
    scope, terms = incorporation.groups()
    pairs = re.findall(r"“([가-힣]+)”[은는]이를“([가-힣]+)”(?:으로|로)", terms)
    if (
        not pairs
        or len(dict(pairs)) != len(pairs)
        or "".join(re.findall(r"“[가-힣]+”[은는]이를“[가-힣]+”(?:으로|로)", terms)) != terms
    ):
        return
    if set(x for x, y in pairs) & set(y for x, y in pairs):
        return
    changes = dict(pairs)
    pattern = re.compile("|".join(sorted(changes, key=len, reverse=True)))
    whole = {m[1] for part in before.split(",") if (m := re.fullmatch(r"제(\d+)조", part.strip()))}
    for edge in sorted(graph.edges[key]):
        target = graph.units[edge.target]
        if edge.kind != "incorporation" or target.ref not in whole or target.items:
            continue
        text = standard(target.text)
        if not pattern.search(text) or re.search(
            r"전항|본문|단서|다만|제\d+조|제\d+항|피고인|[.]", text
        ):
            continue
        yield target, scope + "는" + pattern.sub(
            lambda m: changes[m[0]], text
        ), "express_substitution"
