"""Reviewed propositions with independent evidence, scope and effect checks.

No answer, question identifier, search rank or model score is a premise.
"""

from dataclasses import dataclass
import re

from .exam_entailment import YES, NO
from .exam_authorities import compare_registry
from .exam_evidence_frames import Proof
from .exam_precedent_sources import catalog, verify
from .exam_requirement_alignment import bind, step, usable
from .exam_sources import manifest, verify as verify_law, fingerprint

VERSION = "kr.criminal.reviewed.34"


def compact(text):
    # Keep internal sentence boundaries, names, exceptions and all quantities.
    s = re.sub(r"\s+", "", text).removesuffix(".").replace("ㆍ", "·")
    s = re.sub(r"(?<![0-9]),|,(?![0-9])", "", s)
    for old, new in (
        ("에관해", "에관하여"),
        ("에대해", "에대하여"),
        ("하여야", "해야"),
        ("할수는없다", "할수없다"),
        ("하지아니하면", "하지않으면"),
        ("하지아니하는", "하지않는"),
        ("하지아니하였다", "하지않았다"),
        ("하지아니한다", "하지않는다"),
        ("되지아니한다", "되지않는다"),
        ("아니하여", "않아"),
        ("아니하더라도", "않더라도"),
    ):
        s = s.replace(old, new)
    return s


@dataclass(frozen=True)
class Rule:
    name: str
    sources: tuple  # (article or case row, mandatory contiguous text)
    scope: str
    expected: str
    opposite: str
    tail: str = ""

    def pattern(self):
        return re.compile(
            f"(?P<scope>{self.scope})(?:(?P<expected>{self.expected})|(?P<opposite>{self.opposite}))(?:{self.tail})"
        )


CAN = ("할수있다", "할수없다|하지못한다")
MUST = ("해야한다", "할필요가없다|하지않아도된다|할의무가없다")
PARTIES = "(?:검사|피고인|피의자|변호인|검사피고인피의자또는변호인)"


def provision(ref, anchor):
    return "cpa." + ref, anchor


# Enumerated rights are distributive. A joint act, a different actor or
# an altered qualification requires a different proof.
TRIAL = (
    Rule(
        "record_access",
        (
            provision(
                "35.1",
                "피고인과 변호인은 소송계속 중의 관계 서류 또는 증거물을 열람하거나 복사할 수 있다",
            ),
        ),
        "(?:피고인|변호인)은소송계속중의관계(?:서류또는증거물|서류|증거물)을(?:열람하거나복사|열람·복사|열람|복사)",
        *CAN,
    ),
    Rule(
        "direct_examination",
        (
            provision("163.1", "피고인 또는 변호인은 증인신문에 참여할 수 있다"),
            provision("161-2.1", "변호인 또는 피고인이 먼저 이를 신문하고"),
        ),
        "피고인은(?:증인신문에참여할수있으나)?증인을직접신문",
        CAN[0],
        "(?:할수없고그를대신하여변호인이신문해야한다|할수없다)",
    ),
    Rule(
        "charge_identity",
        (
            provision("254.3", "피고인의 성명 기타 피고인을 특정할 수 있는 사항"),
            provision("248.1", "검사가 피고인으로 지정한 자에게만 미친다"),
            provision("246.0", "공소는 검사가 제기"),
        ),
        "(?:검사는공소장에피고인을특정할수있는사항을기재해야하고)?공소(?:제기)?의효력은검사가피고인으로지정한(?:사람|자)에게만",
        "미친다",
        "미치지않는다",
    ),
    Rule(
        "preserve_testimony",
        (
            provision("184.1", "검사, 피고인, 피의자 또는 변호인"),
            provision("184.1", "압수, 수색, 검증, 증인신문 또는 감정"),
        ),
        PARTIES
        + "[은는]미리증거를보전하지않으면그증거를사용하기곤란한사정이(?:있음을이유로|있는때에는)(?:제1회공판기일전이라도)?판사에게(?:제3자인참고인에대한)?증인신문을청구",
        *CAN,
    ),
    Rule(
        "preserve_methods",
        (provision("184.1", "압수, 수색, 검증, 증인신문 또는 감정"),),
        PARTIES
        + "[은는]미리증거를보전하지않으면그증거를사용하기곤란한사정이있는때라도제1회공판기일전피고인신문을증거보전방법으로청구",
        *CAN[::-1],
    ),
    Rule(
        "simplified_revocation",
        (
            provision("286-2.0", "간이공판절차"),
            provision("286-3.0", "현저히 부당하다고 인정할 때에는 검사의 의견을 들어"),
        ),
        "법원은간이공판절차의결정을한사건에대하여간이공판절차로심판하는것이현저히부당하다고인정할때에는",
        "검사",
        "피고인또는변호인|피고인|변호인",
        "의의견을들어그결정을취소해야한다",
    ),
    Rule(
        "pretrial_issues",
        (
            provision("266-9.1", "사건의 쟁점을 정리하는 행위"),
            provision(
                "266-9.1", "신청된 증거와 관련하여 입증 취지 및 내용 등을 명확하게 하는 행위"
            ),
        ),
        "법원은공판준비절차에서(?:공소사실과관련하여주장할내용을명확히하여사건의쟁점을정리하는행위를할수있으나)?신청된증거와관련하여입증취지를명확하게",
        "할수있다",
        "(?:할수없다|하는것은증거조사절차의핵심적인부분이므로공판준비절차에서이를행할수없다)",
    ),
    Rule(
        "leap_appeal",
        (
            provision("372.0", "제1심판결에 대하여 항소를 제기하지 아니하고 상고를 할 수 있다"),
            provision("372.0", "법령의 적용에 착오가 있는 때"),
        ),
        "제1심법원이결정으로인정한사실에대하여법령을적용하지않았거나법령의적용에착오가있는경우그결정은비약적상고의대상이",
        "되지않는다",
        "된다",
    ),
)


RULES = TRIAL


class Review:
    def __init__(self, bank, index, rules=RULES):
        if bank.year != index.year:
            raise ValueError("different source years")
        self.bank, self.index = bank, index
        self.rules = [(r, r.pattern()) for r in rules]
        self.specs = catalog()
        self.laws = manifest()
        self.checked = set()

    def resolve(self, key, anchor):
        if key.startswith("cpa."):
            u = self.bank.units.get(key)
            if not u:
                return None
            doc = self.bank.edition
            if not doc or doc["id"] != u.source or doc["rows"][key]["text"] != u.text:
                raise ValueError("unexpected edition")
            if not usable(self.bank, u):
                # For years strictly between snapshots, require the complete
                # paragraph to be identical on both sides. No future text is
                # used as the premise and changed rows remain blocked.
                later = self.bank.next_edition
                row = doc["rows"][key]
                if (
                    not later
                    or u.status != "edition_review"
                    or int(u.day[:4]) >= self.bank.year
                    or row.get("caution")
                    or later["rows"].get(key) != row
                    or compare_registry(key, row) not in {"duplicate", "new"}
                ):
                    return None
                if later["id"] not in self.checked:
                    verify_law(later, self.laws)
                    self.checked.add(later["id"])
            if u.source not in self.checked:
                verify_law(doc, self.laws)
                self.checked.add(u.source)
        else:
            u = self.index.bank.units.get(key)
            if not u or u.status != "precedent_review" or self.index.changed.get(u.ref):
                return None
            doc = self.index.docs[u.source]
            verify(doc, self.specs)
            row = self.index.row(u)
            if (u.ref, u.title, u.text, u.day) != (
                doc["docket"],
                row["title"],
                row["text"],
                doc["day"],
            ):
                raise ValueError("unexpected case")
            if (
                row.get("unpaired_group")
                or row["rule"]["separate_opinion"]
                or self.index.reason(u) == "conflict"
            ):
                return None
        if not anchor or anchor not in u.text:
            return None
        return u

    def review(self, text, frame, hits, *, passage="", detail=False):
        if hits or passage.strip() or frame.get("hold") != "no_rule" or frame.get("comparisons"):
            return hits
        if (
            frame.get("application", {}).get("reason") not in {"no_scope", "slot_review"}
            or frame.get("case_llm", {}).get("reason")
            in {"conflict", "change_review", "date_review", "scope_review", "alignment_conflict"}
            or frame["authority"]["reason"]
            in {"conflict", "ambiguous", "protected_hold", "context_review"}
            or frame["alignment"]["reason"] not in {"partial", "unresolved", "no_evidence"}
            or not self.bank.year
            or not 2013 <= self.bank.year <= 2026
            or len(text) > 1600
        ):
            return hits
        claim = compact(text)
        steps = []
        audit = frame["reviewed"] = dict(
            version=VERSION, reason="no_scope", proofs=[], review_required=True
        )
        for rule, pattern in self.rules:
            if not (m := pattern.fullmatch(claim)):
                continue
            refs = {}
            anchors = []
            for k, anchor in rule.sources:
                u = self.resolve(k, anchor)
                if u is None:
                    audit.update(reason="source_review", blocked=k)
                    return hits
                refs[k] = u
                start = u.text.index(anchor)
                a = dict(id=k, start=start, end=start + len(anchor), digest=fingerprint(anchor))
                if detail:
                    a.update(text=anchor)
                anchors.append(a)
            if not refs:
                audit.update(reason="source_review")
                return hits
            tag = "expected" if m["expected"] is not None else "opposite"
            verdict = YES if tag == "expected" else NO
            first, *others = refs.values()
            proof = Proof(rule.name, rule.expected, m[tag], verdict, m["scope"])
            steps.append(step(first, claim, proof, others))
            audit["proofs"].append(
                dict(rule=rule.name, anchors=anchors, verdict=verdict, effect=list(m.span(tag)))
            )
        if not steps:
            return hits
        if len({s["verdict"] for s in steps}) != 1:
            audit["reason"] = "conflict"
            return hits
        if detail:
            audit["normalized_claim"] = claim
        decision = dict(
            version=VERSION,
            relation=steps[0]["verdict"],
            steps=steps,
            reason="verified",
            review_required=True,
        )
        frame["diagnosis"]["rules"] = [s["basis"] for s in steps]
        hits = bind(frame, hits, decision)
        audit["reason"] = decision["reason"]
        return hits
