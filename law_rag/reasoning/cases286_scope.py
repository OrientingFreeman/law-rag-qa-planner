"""285. Expand jurisdictional ellipsis and require proof for every coordinate."""

import re
from .cases286_events import clean
from .cases286_evidence import complete
from .compound_tree import Formula, atom, both, either, negate, leaves

STAGES = {"제1심단독판사": "single", "제1심합의부": "panel", "항소심": "appeal", "상고심": "final"}
ITEM = "(?:" + "|".join(STAGES) + ")(?:의?관할사건)?"
PREFIX = "간이공판절차는"
PRED = r"(?:에대하여|에서|에)(만|는)?(인정된다|인정되지않는다|인정되고|인정되지않고)"


def group(text):
    m = re.fullmatch(rf"({ITEM}(?:(?:,|및|또는){ITEM})*)" + PRED, text)
    if not m:
        return
    names = re.findall("|".join(STAGES), m[1])
    keys = [STAGES[x] for x in names]
    if len(keys) != len(set(keys)):
        return
    negative = m[3].startswith("인정되지")
    if m[2] == "만":
        if negative or len(keys) != 1:
            return
        # 'only' makes one positive assertion and excludes the rest of this domain.
        tree = both(atom(keys[0]), *(negate(atom(v)) for v in STAGES.values() if v != keys[0]))
    else:
        if "또는" in m[1] and "및" in m[1]:
            return
        nodes = list(map(atom, keys))
        if len(nodes) == 1:
            tree = nodes[0]
        elif "또는" in m[1]:
            tree = either(*nodes)
        else:
            if negative:
                nodes = list(map(negate, nodes))
            tree = both(*nodes)
            negative = False
        if negative:
            tree = negate(tree)
    return tree, m[3].endswith("고")


def expand(text):
    s = clean(text).removesuffix(".")
    if not s.startswith(PREFIX):
        return
    parts = re.split(r"(?<=되고),?|(?<=않고),?", s[len(PREFIX) :])
    nodes = []
    for i, part in enumerate(parts):
        parsed = group(part)
        if not parsed or parsed[1] != (i < len(parts) - 1):
            return
        nodes.append(parsed[0])
    return Formula(nodes[0] if len(nodes) == 1 else both(*nodes))


def scope(book, q):
    if q.context or q.goal or q.topic or q.hold or q.day != book.day:
        return [], dict(stop="scope")
    formula = expand(q.text)
    if not formula:
        return [], dict(stop="parse")
    trial = book.law(
        "286-2.0", "공판정에서공소사실에대하여자백한경우에는법원은그공소사실에한하여간이공판절차"
    )
    # Provisions on carrying over trial rules and on admitting existing evidence
    # do not by themselves resolve whether a new simplified hearing may begin.
    review = {"appeal": ("370.0", "항소의심판에준용"), "final": ("399.0", "상고의심판에준용")}
    missing = {}
    findings = []
    for k in sorted(set(leaves(formula.result))):
        if k in review:
            t = book.law(*review[k])
            missing[k] = dict(reason="no_direct_scope_authority", checked=t)
        elif not trial:
            missing[k] = dict(reason="statute")
        else:
            findings.append((k, True, [trial]))
    paths = complete(q, "trial_jurisdiction", formula, findings)
    return paths, dict(
        stop="proved" if paths else "unproved_scope",
        formula=formula.fingerprint(),
        identified=sorted(set(leaves(formula.result))),
        missing=missing,
    )
