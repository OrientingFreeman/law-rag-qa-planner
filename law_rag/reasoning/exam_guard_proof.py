"""Typed guards and scoped consequences. Missing facts cannot satisfy a negative condition."""

from dataclasses import dataclass
import re
from .exam_scope_pairs import clean, pair, project, predicate_pair
from .exam_scope import branches, shape, apply_branches
from .exam_independent import proof, update
from .exam_live import digest


def conjunction(values):
    if not values or any(v is not None and type(v) != bool for v in values):
        raise ValueError("invalid premise")
    return False if False in values else None if None in values else True


@dataclass(frozen=True)
class Conditions:
    all_of: tuple = ()
    any_of: tuple = ()
    absent: tuple = ()
    exception: object = None

    def holds(self, facts):
        def negate(v):
            if v is None:
                return None
            if type(v) != bool:
                raise ValueError("untyped fact")
            return not v

        values = [facts.get(k) for k in self.all_of]
        if self.any_of:
            values.append(negate(conjunction([negate(facts.get(k)) for k in self.any_of])))
        values.extend(negate(facts.get(k)) for k in self.absent)
        if self.exception:
            values.append(negate(self.exception.holds(facts)))
        return conjunction(values) if values else True


def conditional(source, claim):
    # Explicit same-subject exception statements only. A missing guard never
    # licenses either conclusion. Nested provisos are resolved in textual order.
    rules = branches(source)
    if not rules:
        return
    s = clean(claim)
    for rule in rules[1:]:
        for end in ("경우에는", "때에는"):
            prefix = rule.guard + end
            if s.startswith(prefix):
                value = apply_branches(rules, {rule.guard: True}, shape(s[len(prefix) :]))
                if value is not None:
                    return pair("explicit_proviso", value)


def consequence(binding, t, laws):
    s = binding["fragment"]
    if binding["kind"] == "consequence":
        # Bind additional procedural history to the actual provision, not to a guess.
        m = re.fullmatch(
            r"([가-힣]+)과([가-힣]+)가종료한경우에는([가-힣]+)는.+의견을진술해야한다[.].+",
            laws.get("cpa.302.0", ""),
        )
        if m and s.startswith(m[3] + "가"):
            prefix = m[2] + "와" + m[1] + "을종료한후" + m[3] + "에게의견진술의기회를주었음에도"
            if t.startswith(prefix) and (answer := project(binding, t[len(prefix) :], {})):
                return pair("opportunity_and_effect", answer[1], "cpa.302.0")
    if binding["kind"] != "whole":
        return
    # Distributive coordination with a defeasible exception. Splitting the
    # two objects cannot make a categorical exclusion of the first valid.
    m = re.fullmatch(
        r"(.{15,110}파기이유로한)([가-힣]{2,10})및([가-힣]{2,10})(의판단)에기속되는것이지만(.{8,90})경우에는그러하지아니하다",
        s,
    )
    if m:
        base = m[1] + m[3] + m[4] + "에는기속되지만" + m[2] + m[4] + "에는"
        if t == base + "기속되지않는다":
            return pair("default_counterexample", False)
    # Express denial of the effect of waiver, plus the positive duty.
    m = re.fullmatch(
        r"(.{4,26}압수후)그소유권을포기하더라도그때문에압수물을환부해야하는(.{2,10})의의무에어떠한영향을미칠수없고또\2에대하여(.{4,60}포기한다는의사표시를)하더라도그효력이없다",
        s,
    )
    if m:
        prefix = m[1] + m[2] + "에대하여" + m[3] + "하면" + m[2] + "의필요적환부의무가"
        if t in (prefix + "면제된다", prefix + "면제되지않는다"):
            return pair("ineffective_waiver", t.endswith("면제되지않는다"))


def statutory(k, t, laws):
    s = laws[k]
    # A necessity assessment and a separate court order are not triggered
    # automatically by an application. Never infer this from 'may' alone.
    m = re.fullmatch(
        r"(법원은).+위하여필요한경우에는직권으로또는(.{3,40})의신청에의하여결정으로(.{2,30}지정하여)(?:공판준비및공판기일등)(.{4,20})할수있다",
        s,
    )
    if m and k == "cpa.279-2.1":
        companion = "cpa.279-4.1"
        detail = laws.get(companion, "")
        # An obligation to designate applies only once participation is decided.
        if (
            "제279조의2제1항에따라" in detail
            and "참여시키는경우" in detail
            and "지정한다" in detail
        ):
            request = m[1] + m[2] + "의신청이있는경우에는" + m[3] + m[4]
            if t == request + "해야한다":
                return pair("conditional_discretion", False, companion)
    # Do not transport an expressly assigned procedural duty to an enlarged
    # list of parties. Distinguish the adjacent permission in the transfer rule.
    if k == "cpa.14.0":
        m = re.fullmatch(r"(검사)는다음경우에는(.{5,60})해야한다\.1\.(.{5,32})때2\..+", s)
        other = laws.get("cpa.15.0", "")
        if m and "관할이전을신청해야한다.피고인도이신청을할수있다" in other:
            pre = m[3] + "경우"
            if t.startswith(pre) and t.endswith(m[2] + "해야한다"):
                roles = t[len(pre) : -len(m[2] + "해야한다")]
                if roles == "검사는":
                    return pair("listed_duty", True)
                if re.fullmatch("검사(?:피고인)?또는(?:변호인|피고인)[은는]", roles):
                    return pair("listed_duty", False, "cpa.15.0")
    # A cross-reference to the suspension provision determines whether the
    # period counts. Resolve both conjuncts independently before combining.
    if k == "cpa.298.4":
        required = ("cpa.298.1", "cpa.298.2", "cpa.298.3", "cpa.92.1", "cpa.92.2", "cpa.92.3")
        if not all(x in laws for x in required):
            return
        m = re.fullmatch(r"(법원은)전3항의규정에의한(.{5,40}변경)이(.{15,160})정지할수있다", s)
        if not m:
            return
        facts = dict(
            definition="공소장에기재한" + m[2] in laws[required[0]],
            same="제298조제4항" in laws[required[-1]]
            and "공판절차가정지된기간" in laws[required[-1]],
            duration=laws["cpa.92.1"].startswith("구속기간은")
            and "구속을계속할필요" in laws["cpa.92.2"],
            excluded=laws[required[-1]].endswith("제1항및제2항의기간에산입하지않는다"),
        )
        if Conditions(tuple(facts)).holds(facts) is not True:
            return
        left = m[1] + "공소장변경이" + m[3] + "정지할수있고"
        right = "이정지된기간은피고인의구속기간에"
        if t in (left + right + "산입한다", left + right + "산입하지않는다"):
            return pair(
                "linked_period", conjunction([True, t.endswith("산입하지않는다")]), *required
            )


def arrest_sources(asof):
    """An equivalent registry entry may swap the topic and universal subject only."""
    from .exam_authorities import statement
    from .exam_asof import compare_registry
    from .exam_authorities import Unit

    k = "cpa.212.0"
    ed = asof.engine.bank.edition
    row = ed["rows"].get(k)
    if not row or row.get("caution") or ed["day"] > asof.engine.day:
        return
    if compare_registry(k, row) != "scope_review":
        return
    a, b = clean(row["text"]), clean(statement(k))
    if (
        a != "현행범인은누구든지영장없이체포할수있다"
        or b != "누구든지현행범인은영장없이체포할수있다"
    ):
        return
    return Unit(k, "212", row["title"], row["text"], ed["id"], ed["day"], "verified_permutation")


def reference_class(k, t, laws):
    # The ordinary CPA arrest categories must all be evidenced and the entire
    # operative text, including the special-circumstances proviso, must match.
    if k != "cpa.201-2.1":
        return
    rule = laws[k]
    refs = "제200조의2·제200조의3또는제212조에따라"
    if (
        not rule.startswith(refs + "체포된피의자")
        or t != rule[len(refs) :]
        or "특별한사정이없는한" not in t
    ):
        return
    required = {
        "cpa.200-2.1": "체포영장을발부받아",
        "cpa.200-3.1": "긴급을요하여",
        "cpa.212.0": "현행범인",
        "cpa.201-2.2": "제1항외의피의자",
        "cpa.213-2.0": "현행범인을체포하거나",
    }
    if all(term in laws.get(ref, "") for ref, term in required.items()):
        return pair("arrest_class", True, *required)


class Resolver:
    def __init__(self, graph, bindings):
        if bindings["day"] != graph.day:
            raise ValueError("wrong proof date")
        self.g = graph
        self.units = dict(graph.units)
        self.verified = bindings["verified"]
        self.warn = set(bindings["warnings"])
        asof = graph.index.asof
        self.laws = {
            k: clean(u.text) for k, u in self.units.items() if not u.case and asof.units.get(k) == u
        }
        if (u := arrest_sources(asof)) and u.key not in self.units:
            self.units[u.key] = u
            self.laws[u.key] = clean(u.text)

    def bind(self, k, decision, binding=None):
        tag, value, refs = decision
        if any(ref not in self.laws for ref in refs):
            return
        keys = [k, *refs]
        if len(keys) != len(set(keys)):
            raise ValueError("circular justification")
        units = [self.units[key] for key in keys]
        path = proof(tag, value, units)
        trace = []
        for u in units:
            if u.day > self.g.day or u.ref in self.warn:
                return
            if u.case:
                if not binding or binding not in self.verified.get(u.key, []):
                    raise ValueError("unbound case")
                doc = self.g.docs[u.source]
                if (
                    self.g.tiers[u.key] not in ("discovery", "reviewed")
                    or doc["change"]
                    or doc["disputed"]
                    or (
                        binding["unit"],
                        binding["ref"],
                        binding["source"],
                        binding["body"],
                        binding["day"],
                    )
                    != (u.key, u.ref, digest(u.text), doc["full"], u.day)
                ):
                    raise ValueError("opinion mismatch")
                trace.append(
                    dict(
                        id=u.key,
                        source=u.source,
                        day=u.day,
                        location=binding["reason"],
                        span=binding["located"],
                        certificate=digest(binding),
                    )
                )
            elif u.status == "verified_permutation":
                if u != arrest_sources(self.g.index.asof):
                    raise ValueError("registry changed")
                trace.append(dict(id=u.key, source=u.source, day=u.day, permutation=True))
            else:
                entries = self.g.index.asof.provenance(proof(tag, value, [u]))
                if not entries:
                    return
                trace.extend(entries)
        return dict(path, trace=trace)

    def derive(self, text, ids):
        t = clean(text)
        pairs = []
        rules = []
        for k in dict.fromkeys(ids):
            u = self.units[k]
            if not u.case and k in self.laws:
                if not u.items:
                    v = predicate_pair(u.text, text)
                    if v is not None:
                        pairs.append(self.bind(k, pair("statutory_relation", v)))
                    if result := conditional(u.text, text):
                        rules.append(self.bind(k, result))
                for fn in (statutory, reference_class):
                    if result := fn(k, t, self.laws):
                        rules.append(self.bind(k, result))
            for item in self.verified.get(k, ()):
                if result := project(item, text, self.units):
                    pairs.append(self.bind(k, result, item))
                if result := consequence(item, t, self.laws):
                    rules.append(self.bind(k, result, item))
        return [[p for p in seq if p] for seq in (pairs, rules)]


def merge(check, paths):
    if check.get("review") or check["state"] == "CONFLICT" or not paths:
        return check
    unique = {digest(p): p for p in check["proofs"] + paths}
    result = update(dict(check, proofs=list(unique.values())))
    if result["state"] == "CONFLICT":
        result["review"] = True
    return result
