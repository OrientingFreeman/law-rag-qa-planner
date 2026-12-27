"""Compose fully scoped legal effects. The discovery vocabulary never enters comparison."""

from dataclasses import dataclass
import re

from .exam_authorities import compact
from .exam_entailment import YES, NO, UNKNOWN, statement
from .exam_evidence_frames import Proof
from .exam_projections import compare, render, project, TOPIC
from .exam_requirement_alignment import bind, step, usable, prove_one
from .exam_issue_search import discover, VERSION

JOIN = re.compile(
    r"(할수(?:있|없)|할수도있|하여야하|해야하|할의무가없)(?:고,|며,|으며,|지만,?)|(?<=다)\.(?:그리고|또한)?"
)
UNSAFE = re.compile(r"다만|단,|따라서|따르면|예외|인용|가정|아니라면|불구하고|[“”‘’「」?？①-⑳]")
PARTIES = "검사,피고인또는변호인"


@dataclass(frozen=True)
class Effect:
    basis: str
    refs: tuple
    norm: str
    scope: str

    def match(self, text):
        proof = compare(self.norm, text, self.basis)
        if proof:
            return step(
                self.refs[0],
                text,
                Proof(proof.basis, proof.expected, proof.asserted, proof.verdict, self.scope),
                self.refs[1:],
            )


def order_equivalent(u):
    """The registry puts the subject before the named hearing. Compare both full strings."""
    if u.key != "cpa.266-8.1" or u.status != "scope_review" or u.items:
        return False
    m = re.fullmatch(r"(공판준비기일에는)(검사및변호인이)(출석하여야한다)", compact(u.text))
    return bool(m and compact(statement(u.key)) == m[2] + m[1] + m[3])


class Grounds:
    def __init__(self, bank, pool):
        self.bank = bank
        self.pool = pool
        self.rows = {u.key[4:]: u for u in pool if usable(bank, u) or order_equivalent(u)}

    def get(self, *keys):
        rows = tuple(self.rows[k] for k in keys if k in self.rows)
        if len(rows) == len(keys) and len({(u.source, u.day) for u in rows}) == 1:
            return rows
        return ()

    def effects(self):
        # Duties are projected only as to the act and addressee, never a
        # substituted deadline. The two documents travel in opposite directions.
        refs = self.get("266.0", "254.1", "246.0")
        if refs:
            a, b, c = map(lambda u: render(u.text), refs)
            m = re.fullmatch(
                r"공소제기가있는때에법원은지체없이(공소장의부본을)(피고인또는변호인에게)(송달해야한다)\.단,제1회공판기일전5일까지송달해야한다",
                a,
            )
            if (
                m
                and b == "공소를제기함에는공소장을관할법원에제출해야한다"
                and c == "공소는검사가제기하여수행한다"
            ):
                for modifier in ("검사가제출한", ""):
                    yield Effect("service", refs, "법원은" + modifier + "".join(m.groups()), a)
        refs = self.get("266-2.2", "266-2.1")
        if refs:
            a, b = (render(u.text) for u in refs)
            person = re.match(r"(.+?)은공소장부본을송달받은날부터", b)
            m = re.fullmatch(r"제1항의(의견서)가제출된때에법원은이를(.+에게)(송부해야한다)", a)
            if m and person and "의견서를법원에제출해야한다" in b:
                yield Effect(
                    "forward",
                    refs,
                    "법원은" + person[1] + "이제출한" + m[1] + "를" + m[2] + m[3],
                    a,
                )
        # Instantiate the object in paragraph 2 from paragraph 1. Restoring
        # '제출된 서면' later requires the same person, object and article.
        refs = self.get("266-6.2", "266-6.1")
        if refs:
            a, b = (render(u.text) for u in refs)
            m = re.fullmatch(r"재판장은(.+?)에대하여제1항에따른서면의제출을명할수있다", a)
            if m and b.startswith(m[1] + "은") and b.endswith("서면을법원에제출할수있다"):
                obj = b[len(m[1]) + 1 :].removesuffix("을법원에제출할수있다")
                yield Effect(
                    "filing_order", refs, "재판장은" + m[1] + "에게" + obj + "의제출을명할수있다", a
                )
        refs = self.get("266-7.2")
        if refs:
            a = render(refs[0].text)
            m = re.fullmatch(
                r"(.+?)은법원에대하여(공판준비기일의지정을신청할수있다)\.이경우당해신청에관한법원의결정에대하여는불복할수없다",
                a,
            )
            if m:
                for post in ("법원에", "법원에대하여"):
                    yield Effect("request_hearing", refs, m[1] + "은" + post + m[2], a)
        # Default procedural powers. Permission is not compulsory exercise.
        for key, action in (("300.0", "변론을분리하거나병합"), ("305.0", "종결한변론을재개")):
            refs = self.get(key)
            if not refs:
                continue
            p = render(refs[0].text)
            ways = "직권또는검사,피고인이나변호인의신청에의하여"
            if p == "필요하다고인정한때에법원은" + ways + "결정으로" + action + "할수있다":
                for power in (ways, "직권으로", "검사나피고인·변호인의신청없이"):
                    yield Effect("own_motion", refs, "법원은" + power + action + "할수있다", p)

    def attendance(self, h):
        refs = self.get("266-8.1", "266-8.5")
        if not refs:
            return None
        main, call = (render(u.text) for u in refs)
        if main != "공판준비기일에는검사및변호인이출석해야한다" or call != (
            "필요하다고인정하는때에법원은피고인을소환할수있으며,피고인은법원의소환이없는때에도공판준비기일에출석할수있다"
        ):
            return None
        # This concerns an unconditional attendance requirement, not a
        # defendant under summons. Both the duty and the special option matter.
        h = h.replace("필수적인요건", "필수요건")
        if h in {
            "공판준비기일에는피고인의출석이필수요건이아니다",
            "공판준비기일에는피고인의출석이필수요건이다",
        }:
            mandatory = h.endswith("요건이다")
        elif m := re.fullmatch(r"공판준비기일에는([검사피고인및·,변호]+)[이가]출석해야한다", h):
            actors = re.split("및|·|,", m[1])
            if (
                len(actors) != len(set(actors))
                or "피고인" not in actors
                or set(actors) - {"검사", "변호인", "피고인"}
            ):
                return None
            mandatory = True
        else:
            return None
        return step(
            refs[0],
            h,
            Proof(
                "attendance",
                "소환없는경우출석가능",
                "필수" if mandatory else "비필수",
                NO if mandatory else YES,
                "공판준비기일의일반출석요건",
            ),
            refs[1:],
        )

    def special_use(self, h):
        # Paragraph 2 overrides the general rule in paragraph 1. It restricts
        # the use of a recorded statement, not every recording or exhibit.
        refs = self.get("318-2.2", "318-2.1")
        if not refs:
            return None
        special, general = (render(u.text) for u in refs)
        if not (
            general.endswith("진술의증명력을다투기위하여증거로할수있다")
            and special.startswith(
                "제1항에도불구하고피고인또는피고인이아닌자의진술을내용으로하는영상녹화물은"
            )
            and special.endswith(
                "기억을환기시켜야할필요가있다고인정되는때에한하여피고인또는피고인이아닌자에게재생하여시청하게할수있다"
            )
        ):
            return None
        m = re.fullmatch(
            r"(?:수사기관이조사과정에서촬영한|피고인또는피고인이아닌자의진술을내용으로하는)영상녹화물은"
            r"((?:피고인또는제3자의기억을환기시키거나)?녹화된진술의증명력을다투기위한탄핵증거로)사용(할수있다|할수없다)",
            h,
        )
        if not m or ("거나" in m[1] and m[2] == "할수없다"):
            return None
        # A grant of each of two alternative uses includes the excluded use.
        return step(
            refs[0],
            h,
            Proof(
                "restricted_use", "탄핵목적제외", m[2], NO if m[2] == "할수있다" else YES, special
            ),
            refs[1:],
        )

    def exceptions(self, h):
        refs = self.get("277.0", "276.0")
        if refs:
            a, b = (render(u.text) for u in refs)
            items = re.split(r"\d+\.", a)
            if (
                a.startswith(
                    "다음각호의어느하나에해당하는사건에관하여는피고인의출석을요하지아니한다."
                )
                and "특별한규정이없으면개정할수없다" in b
                and len(items) >= 4
            ):
                # Later entries have independent restrictions. Do not project them.
                for scope in (items[1], items[2], items[1] + "이나" + items[2]):
                    norm = scope + "은피고인의출석없이개정할수있다"
                    if proof := Effect("attendance_exception", refs, norm, scope).match(h):
                        return proof
        refs = self.get("106.3")
        if refs:
            source = render(refs[0].text)
            m = re.fullmatch(
                r"법원은압수의목적물이컴퓨터용디스크,그밖에이와비슷한정보저장매체\(.+?\)인경우에(기억된정보의범위를정하여출력하거나복제하여제출)받아야한다\.단,.+?정보저장매체등을압수할수있다",
                source,
            )
            if m and h == "정보저장매체가압수의목적물인경우" + m[1] + "받는것이원칙이다":
                return step(refs[0], h, Proof("qualified_rule", m[1], "원칙", YES, source))
        refs = self.get("328.1")
        if refs:
            source = render(refs[0].text)
            m = re.fullmatch(
                r"다음경우에결정으로공소를기각해야한다\..+4\.(공소장에기재된사실이진실하다하더라도범죄가될만한사실이포함되지아니)하는때",
                source,
            )
            if m:
                for start in ("", "실체심리를행하기전부터"):
                    for modifier in ("", "무죄판결이아니라"):
                        scope = start + m[1] + "함이명백한경우"
                        proof = Effect(
                            "dismissal_form",
                            refs,
                            scope + modifier + "공소기각결정을해야한다",
                            scope,
                        ).match(h)
                        if proof:
                            return proof
        return None


def clauses(text):
    # Only complete finite conjuncts are eligible. Search-only fragments and
    # clauses under a proviso, quotation, disjunction or shared negation stay out.
    s = compact(text)
    if UNSAFE.search(s):
        return []
    out = []
    end = 0
    for m in JOIN.finditer(s):
        head = s[end : m.start()]
        if m[1]:
            head += m[1].replace("하여야하", "하여야한").replace("해야하", "해야한") + "다"
        out.append(head)
        end = m.end()
    out.append(s[end:])
    if len(out) > 4 or any(len(x) < 6 or not x.endswith("다") or "." in x for x in out):
        return []
    return out


def continuation(grounds, previous, h):
    if previous.get("basis") != "filing_order" or previous["verdict"] != YES:
        return None
    refs = grounds.get("266-6.4", "266-6.1")
    if not refs:
        return None
    p = render(refs[0].text)
    if (
        p
        != "재판장은"
        + PARTIES
        + "에게공소장등법원에제출된서면에대한설명을요구하거나그밖에공판준비에필요한명령을할수있다"
    ):
        return None
    return Effect("filing_explanation", refs, "제출된서면에대한설명을요구할수있다", p).match(h)


def infer(bank, text, search):
    if not bank.year or not 2013 <= bank.year <= 2026:
        return "unsupported", []
    parts = clauses(text)
    if not parts:
        return "unsupported", []
    g = Grounds(bank, search.pool)
    effects = list(g.effects())
    proofs = []
    for i, part in enumerate(parts):
        h = render(part).replace("변론을분리할수도병합할수도", "변론을분리하거나병합할수")
        candidates = [e.match(h) for e in effects]
        candidates.extend([g.attendance(h), g.exceptions(h), g.special_use(h)])
        if i:
            candidates.append(continuation(g, proofs[-1], h))
            # Only inherit the subject of a licensed, unqualified procedural
            # pairing. Never infer a new actor from the nearest search hit.
            if proofs[-1]["verdict"] == YES and proofs[-1]["basis"] in {"service", "own_motion"}:
                scope = "법원은" + h
                candidates.extend(
                    e.match(scope)
                    for e in effects
                    if e.basis
                    in ({"forward"} if proofs[-1]["basis"] == "service" else {"own_motion"})
                )
        steps = [p for p in candidates if p]
        # Allow independent, explicitly scoped clauses to use the prior engines.
        # Joining arbitrary fragments or applying the final clause alone is unsafe.
        # A dependent qualification cannot silently carry over to the next
        # predicate. Closed, independently checked effects above have their own scope.
        shared = i and re.search("경우에|때에|한하여|한정하여|조건으로|한해서", parts[i - 1])
        if len(parts) == 1 or (not shared and re.match(TOPIC, part)):
            result, rows = prove_one(bank, part, search.pool)
            if result == "conflict":
                return "conflict", proofs + rows
            if result in (YES, NO):
                steps.extend(rows)
            result, rows = project(bank, part, search.pool)
            if result == "conflict":
                return "conflict", proofs + rows
            if result in (YES, NO) and all(s["basis"] != "shared_topic" for s in rows):
                steps.extend(rows)
        if not steps:
            return "partial" if proofs else "unresolved", proofs
        if len({p["verdict"] for p in steps}) > 1:
            return "conflict", proofs + steps
        proofs.append(dict(steps[0], clause=i + 1))
    return (NO if any(p["verdict"] == NO for p in proofs) else YES), proofs


def review(bank, text, frame, hits):
    if hits:
        return hits
    prior = frame["alignment"]
    if (
        prior["reason"] not in {"unresolved", "partial", "no_evidence"}
        or frame.get("hold") not in {"no_rule", "compound_review"}
        or frame.get("comparisons")
        or frame["authority"]["reason"] in {"ambiguous", "conflict", "protected_hold"}
    ):
        return hits
    search = discover(bank, text)
    report = frame["discovery"] = search.report
    result, steps = infer(bank, text, search)
    report["reason"] = result
    report["proofs"] = [
        dict(basis=p["basis"], sources=[u["id"] for u in p["sources"]], verdict=p["verdict"])
        for p in steps
    ]
    report["support_paths"] = {
        key: search.paths[key]
        for p in report["proofs"]
        for key in p["sources"]
        if key in search.paths
    }
    if result not in (YES, NO, "conflict"):
        return hits
    decision = dict(
        version=VERSION,
        relation=UNKNOWN if result == "conflict" else result,
        steps=steps,
        reason="conflict" if result == "conflict" else "verified",
        review_required=True,
    )
    if len(steps) > 1:
        decision["operator"] = "all"
    frame["diagnosis"]["rules"] = [s["basis"] for s in steps]
    old = frame["hold"]
    if old == "compound_review" and len(steps) < 2 and result != "conflict":
        report["reason"] = "compound_review"
        return hits
    frame["hold"] = "no_rule"
    hits = bind(frame, hits, decision)
    if not hits and frame["hold"] == "no_rule":
        frame["hold"] = old
    return hits
