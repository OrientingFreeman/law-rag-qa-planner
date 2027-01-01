"""464. Preserve assignments across a statement and its legal conclusion."""

from dataclasses import dataclass
import re
from .effect438_forms import formula
from .dep384_logic import Formula


@dataclass(frozen=True)
class Leaf:
    action: str
    subject: str
    value: str
    query: str
    basis: tuple = ()


def situation(sc):
    s = sc.text
    if sc.stop:
        return
    if m := re.fullmatch(
        r"수사기관과직접(?:적인)?관련이없는([甲乙丙丁])이([甲乙丙丁])의범의를유발하여범행하게하고그정보를제공하자,?수사기관이이를근거로\2을체포한경우(?:에는|는)?,?위법한수사에(해당한다|해당하지않는다)",
        s,
    ):
        if m[1] == m[2]:
            return
        return formula(
            "inducement",
            Leaf(
                "unlawful",
                "private_inducement",
                m[3],
                "함정수사에서유인자와수사기관의직접적관련성",
                (m[1], m[2]),
            ),
        )
    if m := re.fullmatch(
        r"수사기관이([甲乙丙丁])으로부터([甲乙丙丁])의범행에대한진술을들은다음추가적인증거확보를목적으로구속수감되어있던\1에게그로부터압수한휴대전화를제공하여\2과통화하고범행에관한통화내용을녹음하게한다음,?그휴대전화를제출받은경우(?:에는|는)?,?위법한수사에(해당한다|해당하지않는다)",
        s,
    ):
        if m[1] == m[2]:
            return
        return formula(
            "recording",
            Leaf(
                "unlawful",
                "intercept",
                m[3],
                "압수된휴대전화를제공하여피고인과통화하고범행에관한통화내용을녹음",
                (m[1], m[2]),
            ),
        )
    if m := re.fullmatch(
        r"피고인이범행현장부재(?:\(alibi\))?를주장한경우(?:에는)?,?이에대한(?:거증|입증|증명)책임은(검사|피고인)에게있다",
        s,
    ):
        return formula(
            "defense", Leaf("bearer", "absence", m[1], "범행현장부재에대한거증책임")
        )
    if m := re.fullmatch(
        r"([甲乙丙丁])이([甲乙丙丁])의기념전시회에참석한손님들에게\2이공사대금을주지않는다는취지로소리를치며소란을피워업무방해죄로유죄판결을받아판결이확정된후다시명예훼손죄로기소된경우,?양죄는죄질및피해법익을달리하므로전자의확정판결의기판력은후자의공소사실에대하여영향력을(미친다|미치지아니한다|미치지않는다)",
        s,
    ):
        if m[1] == m[2]:
            return
        actors = m[1], m[2]
        q = "명예훼손죄가확정판결의범죄사실중업무방해죄와상상적경합관계"
        return formula(
            "exhibition",
            Leaf("nature", "exhibition", "distinct", q, actors),
            Leaf("interest", "exhibition", "distinct", q, actors),
            Leaf("reach", "exhibition", "yes" if m[3] == "미친다" else "no", q, actors),
        )
    if m := re.fullmatch(
        r"동일인대출한도초과대출행위로인하여상호저축은행에손해를가함으로써(?:「상호저축은행법」|상호저축은행법)위반죄와업무상배임죄가모두성립한경우,?양죄는상상적경합관계에있으므로그중1죄에대한확정판결의기판력은다른죄에대하여도(미친다|미치지않는다)",
        s,
    ):
        return formula(
            "lending",
            Leaf(
                "concurrence",
                "lending",
                "ideal",
                "한도초과대출로인하여상호저축은행법위반죄와업무상배임죄가성립하는경우",
            ),
            Leaf(
                "reach",
                "ideal",
                "yes" if m[1] == "미친다" else "no",
                "상상적경합관계의경우1죄에대한확정판결의기판력이다른죄에대하여도미치는지여부",
            ),
        )
