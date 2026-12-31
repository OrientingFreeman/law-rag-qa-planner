"""284. Separate the event recorded from the report of sounds heard by another person."""

from dataclasses import dataclass, asdict
import re
from .cases286_events import clean, observe, PERSON, WHEN
from .cases286_identity import source, Passage
from .exam_live import digest
from .meaning_norm import proof
from .compound_tree import Formula, atom, both
from .compound_signed import Support, decide

RECORD = Passage(
    "p209161",
    "eb9bf3a8e72b03eaf5944e5ab9cf89a9a270c3cf34c94b2611b17ee24b8c0118",
    "녹음파일",
    ("녹음파일에담긴진술내용의진실성이아닌", "진술이존재하는것자체", "전문법칙이적용되지않는다"),
    "utterance_as_act",
    True,
)
STATEMENT = Passage(
    "p165432",
    "b8c51f50031cedaaffd6fce59bc7530ff081374a302fe3b4cc9f992c468499c1",
    "녹음테이프",
    (
        "피고인의진술내용을증거로사용하기위해서는",
        "형사소송법제313조제1항단서",
        "그작성자인상대방의진술",
        "진술한대로녹음된것임이증명",
        "특히신빙할수있는상태",
    ),
    "statement_for_truth",
)
SOUND = "ee53fbbc129b6b1a85ae128026e658b402c1a75debc7b07c7a30540eff0d6ce9"
NOISE = Passage(
    "p184525",
    SOUND,
    "음향",
    ("사물에서발생하는음향일뿐", "타인간의‘대화’에해당하지않는다"),
    "physical_sound",
)
CRY = Passage(
    "p184525",
    SOUND,
    "비명소리",
    (
        "단순한비명소리에지나지않아",
        "상대방에게의사를전달하는말",
        "특별한사정이없는한",
        "‘대화’에해당한다고볼수없다",
    ),
    "involuntary_cry",
)
PRIVACY = Passage(
    "p184525",
    SOUND,
    "통신비밀보호법",
    (
        "청취내용과시간경위",
        "개인의인격적이익",
        "비교형량",
        "사생활의비밀과자유",
        "증거의제출은허용",
    ),
    "incidental_listening",
)


@dataclass(frozen=True)
class Encounter:
    speaker: str
    recorder: str
    listener: str
    origin: str


def bind(context, day):
    s = clean(context)
    seen = observe(context)
    if not seen or len(seen.times) != 1:
        return
    t = seen.times[0]
    if t.precision != "day" or f"{t.year:04}-{t.month:02}-{t.day:02}" > day:
        return
    # Require full role continuity, including the quoted speech, caller, charge,
    # the copy's origin and lack of consent. Never infer any role from the options.
    m = re.fullmatch(
        rf"{WHEN}(?:[01]?\d|2[0-3]):[0-5]\d경(?P<v>{PERSON})[은는]자신의집에서(?P<d>{PERSON})에게(?:금품|현금)을강취당하면서"
        r"(?P=d)[이가]“(?:돈|금품)을(?:안주면|주지않으면)죽이겠다[.!]?”라고말하는것을(?:자신의)?휴대(?:폰으로|전화로)녹음(?:하였다|했다)[.]"
        rf"(?:한편,?)?사정을모르는(?P=v)의친구(?P<w>{PERSON})[이가]전화를걸자,?(?P=v)[은는](?P=d)의지시에따라"
        r"평상시와같이(?P=w)의전화를받고통화를마쳤으나전화가미처끊기기전에(?P=w)[은는]‘악’하는(?P=v)의비명소리와‘우당탕’하는소리를듣게되었다[.]"
        r"검사는(?P=d)[을를]강도죄로기소하고,?(?P=v)의휴대(?:폰|전화)에저장된(?P=d)의협박이담긴녹음파일의사본을증거로제출하였다[.]"
        r"(?:또한,?)?(?P=w)[은는]수사기관의참고인조사에서(?P=v)[과와]의통화도중들은것에대하여진술하였다[.]"
        r"(?:한편,?)?(?P=d)[은는]녹음파일의사본과(?P=w)의진술을증거로하는것에동의하지않았다[.]",
        s,
    )
    if m and len(set(m.groups())) == 3:
        return Encounter(m["d"], m["v"], m["w"], seen.source)


def complete(q, method, formula, findings, **details):
    scope = digest([q.text, q.day, method])
    supports = []
    units = {}
    for name, value, sources in findings:
        if not sources or not all(sources) or type(value) != bool:
            return []
        for s in sources:
            if s["day"] > q.day:
                return []
            units[digest(s)] = s
        supports.append(Support(name, value, tuple(map(digest, sources)), scope))
    result = decide(formula, scope, supports)
    if not result or set(result["trace"]) != {x.fact for x in supports}:
        return []
    p = proof(
        q.text,
        method,
        result["truth"],
        units.values(),
        tree=asdict(formula),
        derivation=result,
        request=q.key,
        **details,
    )
    return [dict(p, query=digest([q.text, q.context]))]


def evidence(book, q):
    if not q.context or q.day != book.day or q.goal or q.hold or q.topic:
        return [], dict(stop="scope")
    encounter = bind(q.context, q.day)
    if not encounter:
        return [], dict(stop="context")
    d, v = encounter.speaker, encounter.recorder
    text = clean(q.text).removesuffix(".")
    intro = rf"녹음파일에(?:있는|담긴){d}의진술을(?:(?P<use>발언의존재자체를|진술내용의진실성을)증명하기위해)?(?:증거로함에있어서는|증거로쓰려면)"
    provenance = rf"공판준비또는공판기일에서{v}의진술에(?:의하여|따라)녹음파일에있는진술내용이{d}[이가]진술한대로녹음된것임이"
    reliability = r"그진술이특히신빙할수있는상태하에서행하여진것임이"
    claim = re.fullmatch(
        intro
        + provenance
        + r"(증명되고|증명될필요가없고),?"
        + reliability
        + r"(인정되어야한다|인정될필요가없다)",
        text,
    )
    if claim:
        # Neither the alleged offence nor the recorded words resolve the
        # evidentiary purpose. Keep alternative readings out of the vote.
        support = [
            source(book, RECORD),
            source(book, STATEMENT),
            book.law("313.1", "피고인의진술을기재한서류.{0,95}특히신빙"),
        ]
        if not all(support):
            return [], dict(stop="authority")
        if not claim["use"]:
            return [], dict(
                stop="ambiguous_use", alternatives=["utterance", "truth"], sources=support
            )
        hearsay = claim["use"] == "진술내용의진실성을"
        leaves = [
            ("creator_requirement", (claim[2] == "증명되고") == hearsay, support),
            ("reliability_requirement", (claim[3] == "인정되어야한다") == hearsay, support),
        ]
        method = "statement_content" if hearsay else "utterance_as_act"
    else:
        law = r"통신비밀보호법(?:에서보호하는|상)타인간의‘?대화’?에"
        voice = rf"{v}의‘악’하는비명소리는" + law
        impact = r"‘우당탕’하는소리는음향으로서" + law
        purpose = rf"{d}의폭행사실에대한증거로"
        # Both halves independently encode a classification and a use claim.
        scopes = r"(해당하여|해당하지않아)"
        first = voice + scopes + r"증거로할수(없지만|있지만|있고|없고)"
        second = impact + scopes + purpose + r"사용할수(있다|없다)"
        m = re.fullmatch(first + ",?" + second, text)
        if not m:
            return [], dict(stop="purpose")
        cry, noise, privacy = [source(book, x) for x in (CRY, NOISE, PRIVACY)]
        # Limited to the communications/privacy objection. The police statement
        # of the listener has a separate evidentiary foundation.
        leaves = [
            ("cry_category", m[1] == "해당하지않아", [cry]),
            ("cry_use", m[2].startswith("있"), [cry, privacy]),
            ("impact_category", m[3] == "해당하지않아", [noise]),
            ("impact_use", m[4] == "있다", [noise, privacy]),
        ]
        method = "incidental_sound"
    formula = Formula(both(*(atom(k) for k, _, _ in leaves)))
    paths = complete(q, method, formula, leaves, encounter=asdict(encounter))
    return paths, dict(
        stop="proved" if paths else "authority", method=method, roles=digest(asdict(encounter))
    )
