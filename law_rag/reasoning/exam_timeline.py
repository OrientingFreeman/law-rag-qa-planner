"""Party-specific case timeline. A procedural link is not a finding of legality."""

import re
from .exam_claims import ROLES
from .exam_composite import PARTIES
from .exam_live import digest
from .exam_auto import normal

STEP = re.compile(
    r"긴급체포|체포|구속|압수|수색|녹음|신문|증거수집|공소제기|기소|증거신청|증거조사|선고|항소|상고|취하|재심"
)
IDENTITY = re.compile(
    rf"(?P<role>{ROLES})\s*(?P<name>[{PARTIES}])|(?P<other>[{PARTIES}])(?:은|는|이|가)\s*(?P<position>{ROLES})(?=으?로|이|인|$)"
)
MENTION = re.compile(rf"[{PARTIES}]")
ORDER = re.compile(r"이후|직후|한\s*후|다음|이전|하기\s*전|앞서")
DATE = re.compile(r"\d{4}[.년]\s*\d{1,2}[.월]\s*\d{1,2}")


def timeline(text):
    actors = {}
    for m in IDENTITY.finditer(text):
        name = m["name"] or m["other"]
        roles = actors.setdefault(name, [])
        role = m["role"] or m["position"]
        if role not in roles:
            roles.append(role)
    events = []
    edges = []
    for clause in re.split(r"(?<=[다요])[.]\s*|[;\n]", text):
        players = list(dict.fromkeys(MENTION.findall(clause)))
        previous = None
        for m in STEP.finditer(clause):
            before = clause[: m.start()]
            people = re.findall(rf"([{PARTIES}])(?:은|는|이|가)\s", before)
            actor = people[-1] if people else None
            node = dict(
                action=m[0],
                subject=actor,
                participants=players,
                dates=DATE.findall(before)[-1:],
                disputed=bool(re.search("위법|부적법|허가없이|영장없이", normal(clause))),
                clause=digest(clause),
            )
            if previous is not None:
                marker = ORDER.search(clause[previous.end() : m.start()])
                if marker:
                    i, j = len(events) - 1, len(events)
                    if re.search("이전|전|앞서", marker[0]):
                        i, j = j, i
                    edges.append(
                        dict(
                            earlier=i,
                            later=j,
                            review_dependency=events[i if i < len(events) else j]["disputed"],
                        )
                    )
            events.append(node)
            previous = m
    return dict(actors=actors, events=events, edges=edges)


def explicit_facts(stem):
    # Only affirmative declarative sentences preceding the question, never answer options.
    body = stem.partition("?")[0]
    result = []
    for sentence in re.split(r"(?<=다)\.\s+", body)[:-1]:
        if re.search(
            "경우|라면|주장|다툼|아니|않|없|다고|인지|다만|예외|거나|또는|[ㄱ-ㅎ][.]", sentence
        ):
            continue
        if re.fullmatch(r"[가-힣甲乙丙丁戊己庚辛壬癸 ]{6,90}(?:이다|있다|한다)", sentence.strip()):
            result.append(normal(sentence))
    return result
