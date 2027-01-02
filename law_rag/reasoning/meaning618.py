"""613–618. Bind explicitly named roles and one completed procedural event."""

from dataclasses import replace
import re
from .meaning612 import Reader as Prior, compile_rule
from .auto570 import compact, digest
from .integrated274_proof import validate

PERSON = r"[甲乙丙丁戊己]"
ROLE = r"사법경찰관|검사|피의자|피고인|변호인|피해자|증인|고소인"
DECLARE = re.compile(rf"(?<![가-힣])({ROLE})\s*({PERSON})(?=[은는이가을를의에]|$)")
PARTICLE = re.compile(rf"({PERSON})(은|는|이|가|을|를|에게|의)(?!라고|라는)")
EVENT = re.compile(
    rf"((?:{ROLE}|법원|재판장)[이가][가-힣]{{0,24}}?(?:신청|동의|제출|철회|청구|상소|취하|기각|송달|진술|출석|선임|포기))(?:했다|하였다)"
)
BLOCK = re.compile(
    "다만|누구|한편|반면|아니|그러나|다른|공동|각각|않|거나|또는|없이|못|였고|하고|으나|에도|이후|만약"
)


def project(q):
    if q.hold or q.goal or q.topic:
        return None, "task"
    source = q.context + " " + q.text
    if not q.context and not re.search(PERSON, source):
        return None, "plain"
    roles = {}
    for m in DECLARE.finditer(source):
        role, name = m.groups()
        if name in roles and roles[name] != role:
            return None, "ambiguous"
        roles[name] = role
    if len(roles) != len(set(roles.values())):
        return None, "ambiguous"
    if not set(re.findall(PERSON, source)) <= roles.keys():
        return None, "unbound"

    def expand(s):
        def sub(m):
            role = roles[m[1]]
            consonant = (ord(role[-1]) - ord("가")) % 28 != 0
            pair = next((v for v in ("은는", "이가", "을를") if m[2] in v), None)
            return role + (pair[0 if consonant else 1] if pair else m[2])

        return compact(PARTICLE.sub(sub, DECLARE.sub(r"\2", s)))

    fact, text = expand(q.context), expand(q.text)
    if re.search(PERSON, fact + text):
        return None, "unbound"
    if fact:
        m = EVENT.fullmatch(fact)
        if not m or BLOCK.search(fact):
            return None, "complex_event"
        text = m[1] + "한경우," + text
    if not compile_rule(text):
        return None, "unresolved_scope"
    return replace(q, text=text, context=""), "event" if fact else "roles"


EVENT_ROLE = re.compile(
    rf"(?P<who>{PERSON})(?:을|를|에게|으로부터)(?P<gap>[^.。甲乙丙丁戊己]{{0,18}}?)(?P<act>긴급체포|체포|구속|신문|압수|강제연행|임의동행|송달|고지|질문|교부)"
)


def events(q):
    # Surface mentions preserve actor identity and location. No inference of guilt,
    # completion or procedural status from the verb alone.
    return [
        (where, m.start(), m.end(), m["who"], m["act"], digest(m[0]))
        for where, s in (("context", q.context), ("claim", q.text))
        for m in EVENT_ROLE.finditer(s)
    ]


class Reader(Prior):
    stage = 618

    def evaluate_hits(self, q, hits):
        child, kind = project(q)
        if child is None:
            check, log = super().evaluate_hits(q, hits)
        else:
            check, log = super().evaluate_hits(child, hits)
            check["query"] = q.key
            for p in check["proofs"]:
                p.update(
                    request=q.key,
                    query=digest([q.text, q.context]),
                    application=child.key,
                )
                validate(q, p)
        log["events"] = events(q)
        log["binding"] = kind
        return check, log

    def verify(self, q, proof):
        child, _ = project(q)
        if child is None:
            if "application" in proof:
                raise ValueError("unexpected substitution")
            return super().verify(q, proof)
        validate(q, proof)
        if proof.get("request") != q.key or proof.get("application") != child.key:
            raise ValueError("changed role binding")
        # Replay the canonical inference as well as its provenance.
        from .auto600 import Reader as Original
        from .meaning606 import parse
        from dataclasses import asdict

        if proof.get("frame") != digest(asdict(parse(q.text))):
            raise ValueError("changed statement")
        Original.verify(
            self, child, dict(proof, request=child.key, query=digest(child.text))
        )
