"""Local selection of extractive case frames, followed by independent full-scope proof."""

from collections import defaultdict
from dataclasses import dataclass
import re

from .exam_case_application import normalize
from .exam_entailment import YES, NO
from .exam_evidence_frames import Proof
from .exam_llm_model import SelectionError
from .exam_precedents import REVIEWED, forms
from .exam_precedent_sources import catalog, verify, CONDITION, QUALIFIER, SENTENCE
from .exam_requirement_alignment import bind, step
from .exam_sources import fingerprint
from .exam_structure import ROLE

VERSION = "kr.criminal.case_llm.33"

# Approval concerns the entire field, never a question, matching pattern or answer.
TITLES = {
    **REVIEWED,
    "p100687.2": "85도951",
    "p105617.1": "89도612",
    "p116409.2": "97도1770",
    "p117090.2": "98도2111",
}
HOLDINGS = {
    "p105307.1": "88도1983",
    "p116532.1": "97도3079",
    "p115807.2": "97도1230",
    "p114625.1": "96도2507",
}

# Direction changes only at the terminal predicate. Modality is part of the key.
PAIRS = (
    ("수있다", "수없다"),
    ("된다", "되지않는다"),
    ("한다", "하지않는다"),
    ("되는것이다", "되는것이아니다"),
    ("이있다", "이없다"),
)


def canonical(s):
    s = normalize(s)
    for old, new in (
        ("하지아니한", "하지않은"),
        ("되지아니한", "되지않은"),
        ("하지아니하고", "하지않고"),
        ("되지아니하고", "되지않고"),
        ("에대하여", "에대해"),
        ("에관하여", "에관해"),
        ("에의하여", "에의해"),
        ("한바없는", "하지않은"),
        ("쌍방이", "양쪽이"),
        ("하였으나", "했으나"),
        ("인경우에는", "인경우"),
        ("한경우에는", "한경우"),
        ("없는경우에는", "없는경우"),
        ("한때에는", "한때"),
        ("제1심", "1심"),
        ("제2심", "2심"),
        ("할지라도", "하더라도"),
    ):
        s = s.replace(old, new)
    return s


def endings():
    forms = {}
    for i, pair in enumerate(PAIRS):
        for side, suffix in enumerate(pair):
            for form in (
                suffix,
                suffix.replace("않는다", "아니한다"),
                suffix.replace("수없다", "수는없다"),
                suffix.replace("수있다", "수가있다"),
            ):
                forms[form] = (i, side)
    # '하지 아니한다' also ends in '한다'.
    return sorted(forms.items(), key=lambda entry: -len(entry[0]))


ENDINGS = endings()


def predicate(text):
    s = normalize(text)
    for ending, (i, side) in ENDINGS:
        if s.endswith(ending) and len(s) > len(ending):
            return (canonical(s[: -len(ending)]), i), side
    return None


def scope_end(text):
    matches = list(CONDITION.finditer(text))
    return matches[-1].end() if matches else 0


def ranges(text):
    end = scope_end(text)
    # Offsets always point into the original, unmodified input.
    positions = [m.start() for m in re.finditer(r"[^\s,]", text)]
    roles = [
        [positions[m.start()], positions[m.end() - 1] + 1] for m in ROLE.finditer(normalize(text))
    ]
    return dict(
        condition=[0, end],
        consequent=[end, len(text)],
        roles=roles,
        qualifiers=[list(m.span()) for m in QUALIFIER.finditer(text)],
    )


def grams(text):
    s = canonical(text)
    return {s[i : i + 3] for i in range(len(s) - 2)}


@dataclass(frozen=True)
class Candidate:
    key: str
    field: str
    start: int
    text: str
    statement: str

    def prompt(self):
        cut = scope_end(self.text)
        if cut:
            return self.text[:cut] + " → " + self.text[cut:]
        return self.text


def extract(index, u):
    rule = index.row(u)["rule"]
    variants = forms(u.title)
    if rule["stance"] and variants:
        yield Candidate(u.key, "title", 0, u.title, variants[int(rule["stance"] == "소극")])
    for m in SENTENCE.finditer(u.text):
        text = m[0].strip()
        if text:
            yield Candidate(
                u.key, "holding", m.start() + len(m[0]) - len(m[0].lstrip()), text, text
            )


class CaseGeneralizer:
    def __init__(self, index, model):
        self.index, self.model = index, model
        self.specs = catalog()
        self.frames = defaultdict(list)
        self.support = defaultdict(list)
        for u in index.bank.units.values():
            for item in extract(index, u):
                if p := predicate(item.statement):
                    self.support[p[0]].append((item, p[1]))
                if 8 <= len(item.text) <= 360:
                    self.frames[u.key].append((item, grams(item.text)))

    def guard(self, item):
        u = self.index.bank.units[item.key]
        doc = self.index.docs[u.source]
        verify(doc, self.specs)
        row = self.index.row(u)
        if (u.text, u.title, u.ref, u.day) != (
            row["text"],
            row["title"],
            doc["docket"],
            doc["day"],
        ):
            raise ValueError("changed holding unit")
        if u.status != "precedent_review" or int(u.day[:4]) >= self.index.year:
            return "date_review"
        if self.index.changed.get(u.ref):
            return "change_review"
        if row.get("unpaired_group") or row["rule"]["separate_opinion"]:
            return "scope_review"
        if item.field == "title":
            if self.index.reason(u) == "conflict":
                return "conflict"
            if TITLES.get(item.key) != u.ref or not re.search(
                r"\((적극|소극)\)$", normalize(u.title)
            ):
                return "unreviewed"
        elif item.text != u.text or item.start or HOLDINGS.get(item.key) != u.ref:
            return "unreviewed"
        return None

    def shortlist(self, text, candidates):
        tokens = grams(text)
        if not tokens:
            return []
        ranked = []
        for row in candidates:
            for item, features in self.frames.get(row["id"], ()):
                shared = len(tokens & features)
                if shared >= 3 and shared / len(tokens) >= 0.30:
                    ranked.append((shared / (len(tokens) + len(features)), item))
        return [x for _, x in sorted(ranked, key=lambda r: -r[0])[:3]]

    def compare(self, text, candidates, *, detail=False):
        audit = dict(version=VERSION, reason="no_candidate", review_required=True, called=False)
        if not self.index.year or not 2013 <= self.index.year <= 2026:
            return dict(audit, reason="date_review"), []
        if len(text) > 500 or len(list(SENTENCE.finditer(text))) != 1:
            return dict(audit, reason="scope_review"), []
        choices = self.shortlist(text, candidates)
        if not choices:
            return audit, []
        audit.update(called=True, options=[[c.key, c.field, c.start] for c in choices])
        tasks = {"case_link": [c.prompt() for c in choices]}
        ends = [m.end() for m in CONDITION.finditer(text)]
        if ends and ends[-1] < len(text):
            # Ask for a complete premise independently of the retrieved case.
            # Include the consequent as a distractor, never as an alternate premise.
            spans = [[0, n] for n in ends] + [[ends[-1], len(text)]]
            tasks["case_scope"] = [text[a:b].strip(" ,") for a, b in spans]
        try:
            result = self.model.select(text, "", tasks)
        except SelectionError:
            return dict(audit, reason="model_error"), []
        if (
            not isinstance(result, dict)
            or set(result) != set(tasks)
            or any(
                type(result[k]) is not int or not 0 <= result[k] <= len(options)
                for k, options in tasks.items()
            )
        ):
            return dict(audit, reason="invalid_selection"), []
        if not all(result.values()):
            return dict(audit, reason="abstain"), []
        item = choices[result["case_link"] - 1]
        u = self.index.bank.units[item.key]
        audit.update(
            id=item.key,
            field=item.field,
            offset=item.start,
            digest=fingerprint(item.text),
            source_ranges=ranges(item.text),
            claim_ranges=ranges(text),
        )
        if detail:
            audit.update(source=item.text, claim=text)
        if "case_scope" in result:
            audit["selected_scope"] = spans[result["case_scope"] - 1]
            if audit["selected_scope"] != audit["claim_ranges"]["condition"]:
                return dict(audit, reason="condition_review"), []
        if blocked := self.guard(item):
            return dict(audit, reason=blocked), []
        source, claim = predicate(item.statement), predicate(text)
        if not source or not claim:
            return dict(audit, reason="predicate_review"), []
        a, b = scope_end(item.text), scope_end(text)
        condition_match = canonical(text[:b]) == canonical(item.text[:a])
        if source[0] != claim[0] or not condition_match:
            mismatch = "condition" if not condition_match else "consequent"
            return dict(audit, reason="scope_mismatch", mismatch=mismatch), []
        # Look outside the retrieval window as well, including unapproved contrary statements.
        matches = self.support[source[0]]
        if len({v for _, v in matches}) != 1:
            return dict(audit, reason="conflict"), []
        for other, _ in matches:
            if other != item and (reason := self.guard(other)) not in (None, "unreviewed"):
                return dict(audit, reason=reason), []
        verdict = YES if source[1] == claim[1] else NO
        pair = PAIRS[source[0][1]]
        proof = Proof(
            "case_llm_" + item.field, pair[source[1]], pair[claim[1]], verdict, source[0][0]
        )
        return dict(audit, reason="verified", relation=verdict), [step(u, text, proof)]

    def review(self, text, frame, hits, *, detail=False, passage=""):
        if hits:
            return hits
        if (
            passage.strip()
            or frame.get("hold") != "no_rule"
            or frame.get("comparisons")
            or frame["application"]["reason"] not in {"no_scope", "slot_review"}
            or frame["precedent"]["reason"] not in {"retrieval_only", "unreviewed"}
            or frame["alignment"]["reason"] not in {"partial", "unresolved", "no_evidence"}
            or frame["authority"]["reason"]
            in {"conflict", "ambiguous", "protected_hold", "context_review"}
        ):
            return hits
        audit, steps = self.compare(text, frame["precedent"]["candidates"], detail=detail)
        frame["case_llm"] = audit
        if not steps:
            return hits
        decision = dict(
            version=VERSION,
            relation=audit["relation"],
            steps=steps,
            reason="verified",
            review_required=True,
        )
        frame["diagnosis"]["rules"] = [steps[0]["basis"]]
        hits = bind(frame, hits, decision)
        audit.update(reason=decision["reason"], relation=decision["relation"])
        return hits
