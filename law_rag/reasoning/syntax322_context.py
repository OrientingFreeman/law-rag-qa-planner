"""320. Complete only from the isolated question's own task and shared facts."""

from dataclasses import asdict, dataclass
import re
from .cases286_evidence import bind
from .cases286_events import observe, PERSON
from .syntax322_korean import ACTOR, compact, particle
from .syntax322_scope import outside
from .exam_live import digest

CATEGORY = re.compile(r"[가-힣·]{2,35}의(?:대상|요건|사유|주체|객체|범위)")
TERM = re.compile(
    r"(?:사실|사유|경우|여부|결과|서류|문서|증거|행위|사항|진술|절차|청구|결정|사건|재판|처분)$"
)
REFER = re.compile(
    r"(?:해당|위|그|이)(사건|절차|신청|결정|서류|재판)(?=[은는을를이가의에])"
)
SINGLE = re.compile(
    rf"({ACTOR})[은는이가]([가-힣]{{1,14}}?(사건|절차|신청|결정|서류|재판))[을를](?:검토|접수|개시|담당|송부|신청)(?:하였다|했다)"
)
OMISSION = re.compile(
    r"(?:해당|위|그|이)(?:사건|절차|신청|결정|서류|재판)[을를][가-힣]{2,10}(?:할수있다|할수없다|해야한다)"
)


@dataclass(frozen=True)
class Bound:
    text: str
    kind: str
    query: str
    anchors: tuple = ()

    def trace(self):
        return dict(
            query=self.query,
            kind=self.kind,
            text=digest(self.text),
            anchors=self.anchors,
        )


def complete(q):
    if q.hold or q.goal or not q.text.strip():
        return
    s = compact(q.text)
    if q.topic:
        topic = compact(q.topic)
        if (
            q.context
            or not CATEGORY.fullmatch(topic)
            or not TERM.search(s)
            or not outside(s)
            or re.search(r"[?;①-⑳]|다[.]|다만|그러나|(?:^|[.])(?:위|해당)사건", s)
        ):
            return
        return Bound(
            s + particle(s, "은", "는") + topic + particle(topic, "이", "가") + "된다",
            "category",
            q.key,
            (digest(q.topic), digest(q.text)),
        )
    if not q.context:
        return Bound(q.text, "direct", q.key)
    # These links can support search, but cannot certify an application of law.
    facts = observe(q.context)
    if not facts or any(
        f"{t.year:04}-{t.month:02}-{t.day:02}" > q.day for t in facts.times
    ):
        return
    if m := SINGLE.fullmatch(compact(q.context)):
        refs = list(REFER.finditer(s))
        if len(refs) != 1 or refs[0][1] != m[3]:
            return
        ref = refs[0]
        text = s[: ref.start()] + m[2] + s[ref.end() :]
        if OMISSION.fullmatch(s):
            text = m[1] + particle(m[1], "은", "는") + text
        elif not re.match(rf"({ACTOR})[은는이가]", s):
            return
        return Bound(
            text, "antecedent", q.key, (facts.source, ref.span(), digest(m[2]))
        )
    if case := bind(q.context, q.day):
        names = set(re.findall(PERSON, s))
        if names and names <= set(facts.people) and ("녹음" in s or "통화" in s):
            return Bound(
                q.text,
                "event_roles",
                q.key,
                (digest(asdict(case)), facts.source, tuple(sorted(names))),
            )
    return None
