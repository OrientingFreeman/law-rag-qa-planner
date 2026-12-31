"""276. Typed reading aids for retrieval. Only the proof engine assigns truth."""

from dataclasses import dataclass
import re
import unicodedata


@dataclass(frozen=True)
class Concept:
    name: str
    terms: tuple
    subject: str
    scope: str
    anchors: tuple


TERMS = (
    Concept(
        "responsibility",
        ("책임능력", "책임무능력", "심신상실"),
        "actor",
        "offence",
        ("98도549", "99도1194"),
    ),
    Concept(
        "party", ("당사자능력", "피고인능력"), "defendant", "party_status", ("99도1194", "328.1")
    ),
    Concept(
        "procedural",
        ("소송행위능력", "소송능력", "소송무능력"),
        "participant",
        "personal_act",
        ("2009도6058", "306.1"),
    ),
    Concept(
        "understanding", ("의사능력", "의사무능력"), "declarant", "decision", ("26.0", "2009도6058")
    ),
    Concept("civil", ("행위능력",), "civil_party", "civil_act", ("2009도6058",)),
    Concept("requirement", ("소송조건", "공소기각"), "court", "admissibility", ("327.0", "328.1")),
    Concept(
        "effect",
        ("소송행위의효력", "무효", "치유"),
        "court",
        "consequence",
        ("2008도9812", "2012도1225"),
    ),
    Concept(
        "choice", ("반의사불벌", "처벌희망", "처벌불원"), "victim", "declaration", ("2009도6058",)
    ),
    Concept("record", ("통상문서", "법률의견서"), "author", "record_type", ("315.0", "2015도2625")),
    Concept("retainer", ("수임제한", "수임금지"), "counsel", "conflict", ("2008도9812",)),
    Concept("jury", ("국민참여재판",), "defendant", "trial_choice", ("2011도15484",)),
)
INDEX = {term: c for c in TERMS for term in c.terms}
LEX = re.compile("|".join(sorted(INDEX, key=len, reverse=True)))


def compact(text):
    return re.sub(r"[\s「」‘’,]", "", unicodedata.normalize("NFC", text)).removesuffix(".")


def concepts(text):
    return tuple(dict.fromkeys(INDEX[m[0]] for m in LEX.finditer(compact(text))))


def topic(text):
    names = {c.name for c in concepts(text)}
    matches = [key for key in ("retainer", "jury", "choice", "record") if key in names]
    if {"party", "responsibility"} <= names:
        matches.append("standing")
    if {"procedural", "requirement"} <= names:
        matches.append("dismissal")
    return matches[0] if len(matches) == 1 else ""
