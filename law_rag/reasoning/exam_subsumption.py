"""Local, answer-free case proofs. Offsets refer to original strings, never an export ID."""

from dataclasses import dataclass, field
import re

from .exam_semantic import clean

VERSION = "kr.criminal.case.25"
PERSON = r"[甲乙丙丁戊己庚辛壬癸A-Z갑을병정]"
DATE = r"\d{4}[.년]\d{1,2}[.월]\d{1,2}[.일]"


def conjunction(values):
    """Even a false conjunct cannot license dropping an unparsed qualifier."""
    return None if not values or None in values else all(values)


@dataclass
class Proof:
    passage: str
    year: int | None
    facts: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)
    holds: list = field(default_factory=list)

    def __post_init__(self):
        self.offsets = [i for i, c in enumerate(self.passage) if not c.isspace()]
        self.text = "".join(self.passage[i] for i in self.offsets)
        if type(self.year) is not int or not 2013 <= self.year <= 2026:
            self.hold("date_review")
        if re.search(
            "가정하|여부는불분명|사실과달리|진술을번복|여부는알수없|하지않았|하지아니했|아니라고|아니었다|사실은아니|사실이아니|했다고가정|사실은없|사실이없|지않았다는",
            self.text,
        ):
            self.hold("ambiguous_context")

    def hold(self, code):
        if code not in self.holds:
            self.holds.append(code)

    def fact(self, key, pattern, value=True, *, required=True):
        """Only a unique text span can fill a single-valued role."""
        matches = list(re.finditer(pattern, self.text))
        if len(matches) > 1:
            self.hold("ambiguous:" + key)
            return None
        m = matches[0] if len(matches) == 1 else None
        if m is None:
            if required:
                self.hold("missing:" + key)
            return None
        v = value(m) if callable(value) else value
        self.facts[key] = dict(
            value=v, span=[self.offsets[m.start()], self.offsets[m.end() - 1] + 1]
        )
        return v

    def step(self, key, inputs, refs, value, *, claim=None, assumption=None):
        """A reason node must point backwards to case facts or earlier findings."""
        known = set(self.facts) | {r["id"] for r in self.steps}
        if key in known or not refs:
            raise ValueError("invalid proof step")
        unresolved = {r["id"] for r in self.steps if r["value"] is None}
        if not inputs or not set(inputs) <= known - unresolved:
            self.hold("unbound:" + key)
            value = None
        if value is None:
            self.hold("unknown:" + key)
        row = dict(id=key, inputs=inputs, references=refs.split(), value=value)
        if assumption:
            row["assumption"] = assumption
        if claim is not None:
            matched = None if value is None else value == claim
            row.update(
                claim=claim,
                matched=matched,
                status={None: "unknown", True: "satisfied", False: "unsatisfied"}[matched],
            )
        self.steps.append(row)
        return value

    def finish(self, topic):
        checks = [r["matched"] for r in self.steps if "matched" in r]
        if not checks:
            self.hold("unsupported_claim")
        verdict = None if self.holds else conjunction(checks)
        refs = list(dict.fromkeys(ref for r in self.steps for ref in r["references"]))
        return dict(
            version=VERSION,
            topic=topic,
            year=self.year,
            facts=self.facts,
            steps=self.steps,
            holds=self.holds,
            truth=verdict,
            references=refs,
            review_required=True,
        )


def context_kind(passage):
    s = clean(passage)
    if re.search("진술분석관|영상녹화", s):
        return "recording"
    if re.search("특수절도|공소시효|법정형", s):
        return "limitation"
    if re.search("임의제출|자필진술서|진술서를작성", s):
        return "submission"
    if "자백" in s and re.search("일반공판|즉결심판|간이공판|약식절차", s):
        return "confession"
    return None


def case_passage(q):
    p = q.get("passage", "").strip()
    return bool(
        p
        and not re.match(r"(?:[ㄱ-ㅎ]\.|[○◯]|\([가-힣]\))", p)
        and all(u["kind"] == "option" for u in q["units"])
        and context_kind(p)
    )


def complete_case(units):
    """No partial selection, memo-only solution or ungrounded answer in a case."""
    return bool(units) and all(
        type(u["truth"]) is bool
        and u.get("proposition", {}).get("case", {}).get("truth") is u["truth"]
        for u in units
    )


# Restrict joins to finite clauses. An embedded "갑 또는 을" is one role.
JOIN = re.compile(
    r"(?<=다)[.。](그리고|또한|또는|그러나)?|"
    r"(?<=할수있|할수없)(?:고,|으며,|거나,)|"
    r"(?<=해야)(?:하고,|하며,|하거나,)"
)


def split_claim(s):
    parts = []
    operators = set()
    cursor = 0
    for m in JOIN.finditer(s):
        left = s[cursor : m.start()]
        if not left:
            return None
        if not left.endswith("다"):
            left += "한다" if left.endswith("해야") else "다"
        operators.add("any" if m[1] == "또는" or "거나" in m[0] else "all")
        parts.append(left)
        cursor = m.end()
    if not parts or not s[cursor:] or len(operators) != 1 or len(parts) > 3:
        return None
    return operators.pop(), parts + [s[cursor:]]


def compose(s, year, passage, prior, analyze):
    """Bind each conjunct/disjunct separately. Refuse residual references."""
    parsed = split_claim(s)
    if not parsed or re.search(
        r"위[①-⑤]|다만|제외하고|그경우|그때에는|이에따라|예외적으로|그렇지", s
    ):
        return None
    op, parts = parsed
    rows = []
    refs = []
    values = []
    for part in parts:
        frame, hits = analyze(part, year, prior, passage=passage, _atomic=True)
        if len(hits) != 1 or frame.get("hold") or frame.get("operator") == "all":
            return None
        if not passage:
            comparisons = frame["comparisons"]
            if len(comparisons) != 1 or not comparisons[0].get("binding"):
                return None
            binding = comparisons[0]["binding"]
            if not binding.get("actor") or binding.get("condition"):
                # An initial condition may also govern the following predicate.
                return None
        hit = hits[0]
        values.append(hit["truth"])
        refs.extend(hit["references"])
        rows.append(
            dict(
                rule=hit["rule"],
                references=hit["references"],
                truth=hit["truth"],
                comparison=frame["comparisons"],
                case=frame.get("case"),
            )
        )
    truth = all(values) if op == "all" else any(values)
    return dict(
        version=VERSION,
        operator=op,
        parts=rows,
        truth=truth,
        references=list(dict.fromkeys(refs)),
        review_required=True,
    )
