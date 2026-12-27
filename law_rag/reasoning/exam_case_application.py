"""Full-claim case application. No rankings, answer keys or question IDs in proof."""

from dataclasses import dataclass
import re

from .exam_entailment import YES, NO
from .exam_evidence_frames import Proof
from .exam_holding_patterns import Rule, Slot, Effect, RULES, SENTENCES, INQUIRY, BURDEN
from .exam_precedent_sources import catalog, verify
from .exam_precedents import REVIEWED
from .exam_authorities import Unit
from .exam_requirement_alignment import bind, step

VERSION = "kr.criminal.application.32"


def normalize(text):
    # Keep negation, numbers, paragraph references, names and sentence boundaries.
    return re.sub(r"[\s,]", "", text).replace("ㆍ", "·").removesuffix(".")


# Inflect only the final predicate of reviewed binary titles. The entire
# preceding scope, including parties, quantities and qualifications, is fixed.
INFLECTIONS = {
    "수있는지": (r"수(?:가)?있다", r"수(?:가|는)?없다"),
    "되는지": (r"된다|되는것이다", r"되지(?:않는다|아니한다)"),
    "하는지": (r"한다|하는것이다", r"하지(?:않는다|아니한다)"),
    "유무": (r"[이은]있다", r"[이은]없다"),
}


def title_rules(index):
    for key, ref in REVIEWED.items():
        u = index.bank.units.get(key)
        if not u or u.ref != ref or index.reason(u) != "reviewed_pair":
            continue
        title = normalize(u.title)
        m = re.fullmatch(r"(.+?)(수있는지|되는지|하는지|유무)(?:의?여부)?\((적극|소극)\)", title)
        if not m:
            continue
        positive, negative = INFLECTIONS[m[2]]
        if m[3] == "소극":
            positive, negative = negative, positive
        yield Rule(
            "title_inflection",
            (key,),
            (Slot("scope", m[1]),),
            Effect(title[m.start(2) :], positive, negative),
            from_title=True,
        )


def sentence_rules(index):
    for name, key, markers, effect in SENTENCES:
        unit = index.bank.units.get(key)
        if unit is None:
            continue
        sentences = [normalize(s) for s in re.split(r"(?<=다)\.\s+", unit.text)]
        candidates = [
            s for s in sentences if s.startswith(markers[0][1]) and s.endswith(effect.anchor)
        ]
        if len(candidates) != 1:
            raise ValueError("ambiguous holding sentence " + key)
        s = candidates[0]
        starts = []
        for _, marker in markers:
            starts.append(s.index(marker, starts[-1] + 1 if starts else 0))
        starts.append(len(s) - len(effect.anchor))
        if starts != sorted(set(starts)):
            raise ValueError("ambiguous holding segments " + key)
        yield Rule(
            name,
            (key,),
            tuple(
                Slot(field, s[starts[i] : starts[i + 1]]) for i, (field, _) in enumerate(markers)
            ),
            effect,
        )


@dataclass(frozen=True)
class Projection:
    rule: Rule
    unit: Unit
    ranges: dict
    pattern: re.Pattern
    blocked: str | None

    def mismatch(self, claim):
        """Diagnostic only. Require every other slot and the effect to match."""
        if self.blocked or len(self.rule.slots) < 3:
            return None
        parts = [f"(?:{s.pattern or re.escape(s.anchor)})" for s in self.rule.slots]
        end = f"(?:{self.rule.effect.agrees}|{self.rule.effect.contradicts})"
        for i, slot in enumerate(self.rule.slots):
            pattern = "".join(parts[:i]) + r"(.{0,80}?)" + "".join(parts[i + 1 :]) + end
            if gap := re.fullmatch(pattern, claim):
                return dict(
                    id=self.unit.key,
                    field=slot.name,
                    expected=slot.anchor,
                    observed=gap[1],
                    status="changed" if gap[1] else "missing",
                    claim_range=gap.span(1),
                    source_range=self.ranges[slot.name],
                )
            if i == 0 and not re.match(parts[0], claim):
                break
        return None

    def compare(self, claim):
        match = self.pattern.fullmatch(claim)
        if not match:
            return None
        return dict(
            verdict=YES if match["support"] else NO,
            slots={slot.name: match.span(slot.name) for slot in self.rule.slots},
            effect=match.span("effect"),
        )


def compile_rule(index, rule, u):
    text = normalize(u.title if rule.from_title else u.text)
    # For a divided opinion only a separately approved majority segment counts.
    if rule.majority:
        if not text.startswith("[다수의견]"):
            raise ValueError("missing majority boundary")
        text = text[: text.find("[", 1)] if "[" in text[1:] else text
    elif index.row(u)["rule"]["separate_opinion"]:
        raise ValueError("unscoped divided opinion")
    ranges = {}
    start = 0
    slots = {s.name: s for s in rule.slots}
    ordered = [slots[k] for k in rule.source_order] if rule.source_order else rule.slots
    if set(ordered) != set(rule.slots):
        raise ValueError("missing holding requirement")
    for slot in (*ordered, Slot("effect", rule.effect.anchor)):
        pos = text.find(slot.anchor, start)
        if pos < 0:
            raise ValueError(f"unbound holding slot {u.key} {slot.name}")
        start = pos + len(slot.anchor)
        ranges[slot.name] = (pos, start)
    parts = []
    for slot in rule.slots:
        parts.append(f"(?P<{slot.name}>{slot.pattern or re.escape(slot.anchor)})")
    parts.append(f"(?P<effect>(?P<support>{rule.effect.agrees})|(?:{rule.effect.contradicts}))")
    blocked = None
    if u.status == "date_review":
        blocked = "date_review"
    elif index.changed.get(u.ref):
        blocked = "change_review"
    elif index.reason(u) == "conflict":
        blocked = "conflict"
    return Projection(rule, u, ranges, re.compile("".join(parts)), blocked)


def prepare_claim(text):
    """Bind repeated actor mentions only within a single, unambiguous account."""
    s = normalize(text)
    if len(s) > 1600:
        return s, "length_review"
    # Named roles may be instantiated, never interchanged. Unconsumed names
    # and additional clauses still fail the full match.
    names = re.findall(r"[甲乙丙丁A-Z]", s)
    if names:
        if len(set(names)) != 1:
            return s, "actor_conflict"
        name = names[0]
        roles = set(re.findall(r"(피의자|증인|피고인|검사|사법경찰관)" + name, s))
        if len(roles) != 1:
            return s, "actor_conflict"
        role = roles.pop()
        s = s.replace(role + name, role)
        s = s.replace(name + "에게", role + "에게").replace(name + "의진술", role + "의진술")
    # A completed fact followed by a scoped conclusion can be transposed
    # into the corresponding conditional. No free-form context is dropped.
    s = s.replace("증언을거부하였다.이경우", "증언을거부한경우")
    s = s.replace("압수·수색을하였다.이경우", "압수·수색을한경우")
    s = s.replace("이의신청을하였다.이경우", "이의신청을한경우")
    return s, None


class CaseApplication:
    def __init__(self, index):
        self.index = index
        self.year = index.year
        specs = catalog()
        self.projections = []
        verified = set()
        for rule in (*RULES, *sentence_rules(index), *title_rules(index)):
            for key in rule.sources:
                u = index.bank.units.get(key)
                if u is None:
                    continue
                doc = index.docs[u.source]
                if u.source not in verified:
                    verify(doc, specs)
                    verified.add(u.source)
                if (u.text, u.title, u.ref, u.day) != (
                    index.row(u)["text"],
                    index.row(u)["title"],
                    doc["docket"],
                    doc["day"],
                ):
                    raise ValueError("changed holding unit")
                self.projections.append(compile_rule(index, rule, u))

    def compare(self, text, *, detail=False):
        claim, guard = prepare_claim(text)
        report = dict(version=VERSION, reason=guard or "no_scope", proofs=[], review_required=True)
        if guard or not self.year or not 2013 <= self.year <= 2026:
            report["reason"] = guard or "date_review"
            return report, []
        # License only explicitly linked conjunctions. Both operands must
        # have a complete proof before either can affect the decision.
        joint = re.fullmatch(r"(.+?)(하여야|해야)하고(검사가그임의성의.+)", claim)
        if joint:
            left, a = self.single(joint[1] + joint[2] + "한다", detail)
            right, b = self.single(joint[3], detail, dependent=True)
            if (
                a
                and b
                and {x["basis"] for x in a} == {INQUIRY.name}
                and {x["basis"] for x in b} == {BURDEN.name}
            ):
                report.update(
                    reason="verified", operator="all", proofs=left["proofs"] + right["proofs"]
                )
                return report, a + b
            report.update(reason="partial", operands=[left["reason"], right["reason"]])
            return report, []
        return self.single(claim, detail)

    def single(self, claim, detail, dependent=False):
        report = dict(version=VERSION, reason="no_scope", proofs=[], review_required=True)
        matches = []
        nearest = None
        for p in self.projections:
            if (p.rule.name == BURDEN.name) != dependent:
                continue
            if result := p.compare(claim):
                matches.append((p, result))
                continue
            # Prefix diagnostics are never evidence. Do not identify an issue
            # from a generic role alone.
            cursor = 0
            for slot in p.rule.slots:
                found = re.compile(slot.pattern or re.escape(slot.anchor)).match(claim, cursor)
                if not found:
                    break
                cursor = found.end()
            else:
                slot = Slot("effect", "")
            if cursor >= 6 and (not nearest or cursor > nearest[0]):
                nearest = (cursor, slot.name, p.unit.key)
        if not matches:
            if nearest:
                report.update(reason="slot_review", mismatch=nearest[1], candidate=nearest[2])
            if detail:
                gaps = [
                    g
                    for p in self.projections
                    if (p.rule.name == BURDEN.name) == dependent and (g := p.mismatch(claim))
                ]
                if gaps and len({g["field"] for g in gaps}) == 1:
                    report.update(
                        reason="slot_review",
                        mismatch=gaps[0]["field"],
                        candidate=gaps[0]["id"],
                        differences=gaps,
                    )
            return report, []
        blocked = {p.blocked for p, _ in matches if p.blocked}
        if len({m["verdict"] for _, m in matches}) > 1:
            blocked.add("conflict")
        if blocked:
            report.update(reason=sorted(blocked)[0], blocked=[p.unit.key for p, _ in matches])
            return report, []
        steps = []
        for p, m in matches:
            rule = p.rule
            verdict = m["verdict"]
            proof = Proof(
                rule.name,
                rule.effect.anchor,
                claim[slice(*m["effect"])],
                verdict,
                claim[: m["effect"][0]],
            )
            steps.append(step(p.unit, claim, proof))
            audit = dict(id=p.unit.key, rule=rule.name, verdict=verdict, fields=list(m["slots"]))
            if detail:
                audit.update(
                    source_ranges=p.ranges,
                    claim_ranges=dict(m["slots"], effect=m["effect"]),
                    source_field="title" if rule.from_title else "holding",
                    normalized_source=normalize(p.unit.title if rule.from_title else p.unit.text),
                    normalized_claim=claim,
                )
            report["proofs"].append(audit)
        report["reason"] = "verified"
        return report, steps

    def review(self, text, frame, hits, *, detail=False, passage=""):
        if hits:
            return hits
        prior = frame["precedent"]
        # Release only the structural multi-sentence guard when a single
        # explicit fact + "이 경우" maps to one complete reviewed conditional.
        normalized = normalize(text)
        bridge = (
            frame.get("hold") == "compound_review"
            and prior["reason"] == "protected_hold"
            and normalized.count(".") == 1
            and ".이경우" in normalized
        )
        if (
            (
                not bridge
                and (
                    prior["reason"] not in {"retrieval_only", "unreviewed"}
                    or frame.get("hold") != "no_rule"
                )
            )
            or passage.strip()
            or frame.get("comparisons")
            or frame["alignment"]["reason"] not in {"partial", "unresolved", "no_evidence"}
            or frame["authority"]["reason"]
            in {"conflict", "ambiguous", "protected_hold", "context_review"}
        ):
            frame["application"] = dict(
                version=VERSION, reason="protected_hold", proofs=[], review_required=True
            )
            return hits
        report, steps = self.compare(text, detail=detail)
        frame["application"] = report
        if not steps:
            return hits
        verdict = NO if any(s["verdict"] == NO for s in steps) else YES
        decision = dict(
            version=VERSION, relation=verdict, steps=steps, reason="verified", review_required=True
        )
        if "operator" in report:
            decision["operator"] = report["operator"]
        frame["diagnosis"]["rules"] = list(dict.fromkeys(s["basis"] for s in steps))
        if bridge:
            frame["hold"] = "no_rule"
            report["fact_bridge"] = True
        hits = bind(frame, hits, decision)
        if bridge and not hits and frame["hold"] == "no_rule":
            frame["hold"] = "compound_review"
        report["reason"] = decision["reason"]
        return hits
