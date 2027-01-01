"""376. Create atomic requests from one proposition without consulting a source."""

from dataclasses import dataclass
import re
from .atom378_guards import clauses
from .atom378_roles import unique_recipient
from .match366_frame import surface


@dataclass(frozen=True)
class Atom:
    relation: str
    args: tuple
    sign: bool = True

    @property
    def key(self):
        return self.relation, self.args


@dataclass(frozen=True)
class Plan:
    kind: str
    atoms: tuple
    operator: str = "and"
    recovered: tuple = ()


ACT = r"(?:고소|고발|변호인의선임|상소의포기|상소의취하|항소의포기|항소의취하)"
FORMS = re.compile(
    rf"소송행위의방식에서({ACT}(?:(?:와|과|,|및){ACT})*)[은는]"
    r"(구두|서면)주의[와과](구두|서면)주의가모두적용된다"
)
KIN = r"(?:배우자|직계친족|형제자매|친구|대리인)"
HEARING = re.compile(
    rf"범죄로인(?:해|하여)사망한피해자의({KIN})[이가]피해자진술을신청하는경우(?:에는)?,?"
    r"(법원|검사)[은는]법률이정한예외사유에해당하지않는한(그를)증인으로"
    r"신문(?:하여야하지만|해야하지만|하여야하며),?(처벌에관한의견|피해의정도및결과)[을를]"
    r"(진술하게할수는없다|진술하게할수없다|진술할기회를주어야한다)"
)
OVERRIDE = re.compile(
    r"(공판준비기일|공판기일)에당사자가신청하지못한(증거|증인)에대(?:해서|하여)는"
    r"소송이현저히지연되지않는경우에한하여(법원|검사)[이가](공판기일|공판준비기일)에"
    r"직권으로(증거조사|증인신문)를할수있다"
)
REASONS = re.compile(
    r"([가-힣]{5,65}때)에는(항소이유|상고이유)(또는|및)(항소이유|상고이유)가된다"
)


def predicate_atom(guards, p):
    return Atom(
        "predicate", (guards, p.actor, p.target, p.modifier, p.verb, p.mode), p.sign
    )


# Preserve the shared topic for both remedies. Never infer that a bar on
# one remedy creates a right to another.
REMEDY = r"(?:이의신청|항고|즉시항고|상소|항소|상고|재항고|재심청구)"
TOPIC = r"(?P<topic>[가-힣]{3,60}(?:사항|결정|판결|처분))에대(?:하여|해서)는"
PAIR = re.compile(
    TOPIC
    + rf"(다시)?({REMEDY})[을를]할수(?:는)?(없으나|있으나),?({REMEDY})[은는](허용된다|허용되지않는다)"
)
SINGLE = re.compile(TOPIC + rf"(다시)?({REMEDY})[을를]할수(없다|있다)")


def remedy(m):
    return Atom("remedy", (m[1], bool(m[2]), m[3]), m[4].startswith("있"))


def plan(raw):
    s = surface(raw)
    if not s or len(s) > 1200:
        return
    if data := clauses(s):
        guards, ps = data
        atoms = tuple(predicate_atom(guards, p) for p in ps)
        if len({a.key for a in atoms}) == len(atoms):
            return Plan(
                "predicate", atoms, recovered=tuple(x for p in ps for x in p.inherited)
            )
    if (m := PAIR.fullmatch(s)) and m[3] != m[5]:
        return Plan(
            "remedies",
            (remedy(m), Atom("remedy", (m[1], False, m[5]), m[6] == "허용된다")),
            recovered=("topic",),
        )
    if m := FORMS.fullmatch(s):
        acts = re.split("와|과|,|및", m[1])
        if len(set(acts)) != len(acts) or m[2] == m[3]:
            return
        # The question concerns availability of each form, not unrestricted use.
        return Plan(
            "forms",
            tuple(
                Atom("available", (act, mode)) for act in acts for mode in (m[2], m[3])
            ),
        )
    if m := HEARING.fullmatch(s):
        person = unique_recipient(m[3], (m[1],))
        if person:
            scope = (m[2], person, "death", "requested", "statutory_exceptions")
            return Plan(
                "hearing",
                (
                    Atom("eligible", scope),
                    Atom("examine", scope),
                    Atom("opportunity", scope + (m[4],), m[5].endswith("주어야한다")),
                ),
                recovered=("recipient", "actor"),
            )
    if m := OVERRIDE.fullmatch(s):
        # Bind the target of the ordinary rule before testing whether its
        # restriction still governs a different actor acting on its own motion.
        scope = m.groups()
        return Plan(
            "override",
            (
                Atom("covered_material", scope),
                Atom("own_motion", scope),
                Atom("delay_required", scope),
            ),
        )
    if (m := REASONS.fullmatch(s)) and m[2] != m[4]:
        return Plan(
            "grounds",
            tuple(Atom("listed_ground", (m[1], name)) for name in (m[2], m[4])),
            "or" if m[3] == "또는" else "and",
        )
