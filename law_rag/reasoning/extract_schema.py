"""Lossless reference spans for one claim or one complete court paragraph."""

from dataclasses import dataclass, asdict
import re
from .exam_live import digest
from .exam_claims import ROLES

SCHEMA = "kr.procedure.extract.1"
LABELS = ("unknown", "premise", "effect", "exception", "case_fact", "rationale")
# Cut only at complete connectors outside quoted statutory language.
CUT = re.compile(
    r"경우(?:에는|에도|에만|에|라도)?|때(?:에는|에도|에만)|하더라도|하였더라도|아니한 이상|한 이상|하였다 하여|있는 한|없는 한|한 때|한 경우|있으면|없으면|된다면|이라면|하면|되면|한다면|(?:으)?므로|(?<=다)[.。](?=\s|$)|(?=다만[, ]|그러나 )"
)
FEATURES = {
    "actor": rf"(?:{ROLES})(?=[이가은는의]|\s|$)",
    "object": r"항고이유서|증거신청|보강증거|진술조서|소송기록|공소사실|증인신문|공소장(?:변경)?|약식명령|증거능력|영장|벌금형|무죄부분|항소이유서|구속|보석|항소|상고|증거|자백|판결|처분|신청|자료|서류|기록|증인",
    "action": r"(?:신청|변경|철회|제출|발부|송부|선정|취소|보장|인정|파기|환송|선고|기각|접수|거부|허가|심판|집행|압수|교부|진술|자백|조사|첨부|열람|재개|판단|배제|제기)(?:하였|해야|하여|하|된|한|할|되|받|시킬|시킨)?",
    "negation": r"아니|않|없|금지|못|무효|불가|부족|반하지",
    "force": r"할\s*수\s*(?:있|없)|해야\s*한다|하여야\s*한다|허용(?:되지\s*않|되)|필요(?:가|는)\s*(?:있|없)|의무가?\s*(?:있|없)|위법|반한다|유효|무효|증거능력|해당(?:하지\s*않|한)",
    "time": r"제1심|항소심|상고심|재심|이후|이전|다음날|선고\s*전|\d+(?:개월|일|년)",
    "limit": r"다만|그러나|한하여|특별한\s*사정|제외|경우에만|(?:때|경우)에도|아니면|불구하고|아닌\s*한|없는\s*한",
}


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    checksum: str

    def read(self, text):
        if (
            type(self.start) != int
            or type(self.end) != int
            or not 0 <= self.start < self.end <= len(text)
            or digest(text[self.start : self.end]) != self.checksum
        ):
            raise ValueError("detached span")
        return text[self.start : self.end]


def span(s, a, b):
    return Span(a, b, digest(s[a:b]))


def parts(text):
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > 1200
        or "<|" in text
        or "|>" in text
    ):
        raise ValueError("unsafe text")
    pairs = {"‘": "’", "“": "”", "「": "」", "(": ")", "[": "]"}
    stack = []
    a = 0
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in pairs:
            stack.append(pairs[ch])
        elif ch in pairs.values():
            if not stack or stack.pop() != ch:
                raise ValueError("unbalanced")
        if not stack and (m := CUT.match(text, i)):
            b = m.end()
            while b < len(text) and text[b] in ", \n\t":
                b += 1
            if text[a:b].strip() and text[b:].strip():
                out.append(span(text, a, b))
                a = b
            i = max(i + 1, b)
        else:
            i += 1
    if stack:
        raise ValueError("unclosed")
    out.append(span(text, a, len(text)))
    return tuple(out)


def features(text):
    return {
        name: [asdict(span(text, *m.span())) for m in re.finditer(rx, text)]
        for name, rx in FEATURES.items()
    }


def document(text, kind, roles):
    chunks = parts(text)
    if (
        kind not in ("claim", "holding", "control")
        or len(chunks) != len(roles)
        or any(type(i) != int or not 0 <= i < len(LABELS) for i in roles)
    ):
        raise ValueError("bad role vector")
    return dict(
        schema=SCHEMA,
        kind=kind,
        source=digest(text),
        clauses=[
            dict(role=LABELS[i], **asdict(chunk)) for chunk, i in zip(chunks, roles, strict=True)
        ],
        features=features(text),
    )


def validate(text, kind, record):
    roles = [LABELS.index(p["role"]) for p in record["clauses"]]
    if digest(record) != digest(document(text, kind, roles)):
        raise ValueError("changed extraction or missing material")
    return roles


# Author-labelled controls exercise role extraction, not substantive legal correctness.
CONTROLS = (
    ("신청이 있는 경우 법원은 기록을 송부해야 한다.", (1, 2)),
    ("법원은 서류를 교부할 수 있다. 다만, 이의가 있는 경우 그러하지 아니하다.", (2, 3, 3)),
    ("허가가 있는 경우에도 검사는 자료를 제출할 수 없다.", (1, 2)),
    ("피고인이 신청한 경우 법원은 증인을 조사할 수 있다.", (1, 2)),
)
