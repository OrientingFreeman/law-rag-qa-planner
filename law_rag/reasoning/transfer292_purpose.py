"""289. Enumerate evidentiary uses. Consensus must extend to every subclaim."""

import re
from dataclasses import replace
from .cases286_events import clean, PERSON
from .cases286_evidence import bind, complete, source, STATEMENT, RECORD, evidence
from .compound_tree import Formula, atom, both

COPY = replace(
    STATEMENT,
    markers=(
        "원본으로부터복사한사본일경우에는",
        "인위적개작없이",
        "원본의내용그대로복사된사본임이입증되어야한다",
    ),
    holding="copy_integrity",
)
USES = {
    "발언의존재자체를": "utterance",
    "진술내용의진실성을": "truth",
    "발언사실을": "utterance",
    "진술의내용이사실임을": "truth",
}


def participants(q):
    encounter = bind(q.context, q.day)
    if encounter:
        return encounter.speaker, encounter.recorder
    # A compact independent scenario. All mentions must co-refer.
    m = re.fullmatch(
        rf"(?P<r>{PERSON})[은는]피고인(?P<s>{PERSON})[과와]의대화를직접녹음하였다[.]"
        r"검사는그녹음파일의사본을제출하였고(?P=s)[은는]증거로사용하는데동의하지않았다[.]",
        clean(q.context),
    )
    if m and m["r"] != m["s"]:
        return m["s"], m["r"]


def consensus(q, branches, roles):
    info = dict(
        alternatives={
            use: {k: v for k, (v, _) in facts.items()}
            for use, facts in branches.items()
        }
    )
    if not branches or not all(branches.values()):
        return [], dict(info, stop="authority")
    names = sorted(set.union(*(set(facts) for facts in branches.values())))
    findings = []
    for name in names:
        if any(name not in facts for facts in branches.values()):
            return [], dict(info, stop="missing_condition")
        values = [facts[name] for facts in branches.values()]
        if any(type(v) != bool or not src or not all(src) for v, src in values):
            return [], dict(info, stop="authority")
        if len({v for v, _ in values}) != 1:
            return [], dict(info, stop="ambiguous_use")
        findings.append((name, values[0][0], [s for _, src in values for s in src]))
    formula = Formula(
        both(*(atom(k) for k in names)) if len(names) > 1 else atom(names[0])
    )
    paths = complete(q, "purpose_consensus", formula, findings, roles=roles, **info)
    return paths, dict(info, stop="proved" if paths else "authority")


def purpose(book, q):
    if not q.context or q.goal or q.hold or q.topic or q.day != book.day:
        return [], dict(stop="scope")
    roles = participants(q)
    if not roles:
        return [], dict(stop="context")
    speaker, recorder = roles
    prefix = rf"녹음파일에(?:있는|담긴){speaker}의진술을(?:(?P<use>{'|'.join(USES)})증명하기위해)?(?:증거로함에있어서는|증거로쓰려면)"
    statement = rf"공판준비또는공판기일에서{recorder}의진술에(?:의하여|따라)녹음파일에있는진술내용이{speaker}[이가]진술한대로녹음된것임이(?P<creator>증명되고|증명될필요가없고),?그진술이특히신빙할수있는상태하에서행하여진것임이(?P<reliable>인정되어야한다|인정될필요가없다)"
    copy = r"사본이원본과동일하다는점이(?P<integrity>증명되어야한다|증명될필요가없다)"
    m = re.fullmatch(
        prefix + "(?:" + statement + "|" + copy + ")", clean(q.text).removesuffix(".")
    )
    if not m:
        return evidence(book, q)
    branches = {}
    for use in ([USES[m["use"]]] if m["use"] else ["utterance", "truth"]):
        if m["integrity"]:
            branches[use] = {
                "copy_integrity": (
                    m["integrity"] == "증명되어야한다",
                    [source(book, COPY)],
                )
            }
        else:
            content = use == "truth"
            support = [
                source(book, STATEMENT if content else RECORD),
                book.law("313.1", "피고인의진술을기재한서류.{0,95}특히신빙"),
            ]
            branches[use] = {
                "creator_requirement": (
                    (m["creator"] == "증명되고") == content,
                    support,
                ),
                "reliability_requirement": (
                    (m["reliable"] == "인정되어야한다") == content,
                    support,
                ),
            }
    return consensus(q, branches, roles)
