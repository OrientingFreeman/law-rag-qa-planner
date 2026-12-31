"""Preserve the direction of an exception, a relational predicate or a split remedy."""

from .logic_tree import clean
import re


def parallel_limits(q, head, body, laws):
    # Extract the two offence names, do not infer equal prescription from concurrence.
    pair = re.search(
        r"상상적경합의관계에있는([가-힣]+죄)와([가-힣]+죄)중\2의공소시효가완성된경우\1의공소시효까지완성된것으로볼수있는지여부\(소극\)",
        head,
    )
    if not pair:
        return
    first, second = pair.groups()
    joint = first + "와" + second
    anchor = re.search(
        r"공소시효를적용함에있어서는각죄마다따로따져야할것인바([가-힣·]+)경우에성립하는"
        + joint
        + "는상상적경합의관계에있으므로"
        + r"(?:\(대법원[^()]{1,60}판결\))?"
        + second
        + "의공소시효가완성되었다고하여그죄와상상적경합관계에있는"
        + first
        + "의공소시효까지완성되는것은아니다",
        body,
    )
    if not anchor:
        return
    acts = anchor[1].replace("을할의사와능력", "의의사와능력")
    premise = acts + "행위가" + joint + "의상상적경합이되는경우" + second + "의공소시효가완성되면"
    if not q.startswith(premise):
        return
    conclusion = q[len(premise) :]
    if conclusion in (first + "의공소시효도완성된다", first + "의공소시효까지완성되는것은아니다"):
        return anchor[0], conclusion.endswith("아니다"), ("cpa.250.0",)


def remedy(q, head, body, laws):
    # Retain both limitations and the scope of the judgment. The explanatory
    # parent is part of the trace even where it is not repeated by the claimant.
    if "재심법원의심판범위" not in head or "불가분의확정판결" not in head:
        return
    m = re.search(
        r"(경합범관계에있는[^.()]{15,110}재심청구의이유가있는것으로인정된경우)에는형식적으로는1개의형이선고된판결에대한것이어서(그판결전부에대하여재심개시의결정을할수밖에없지만)비상구제수단인재심제도의본질상(재심사유가없는범죄사실에대하여는)재심개시결정의효력이그부분을형식적으로심판의대상에포함시키는데에그칠뿐이므로재심법원은그부분에대하여는(이를다시심리하여유죄인정을파기할수없고)다만그부분에관하여새로이양형을해야하므로(양형을위하여필요한범위에한하여만심리할수있을뿐이다)",
        body,
    )
    if not m:
        return
    target = m[1] + m[2].replace("개시의결정", "개시결정") + m[3] + m[4] + "그부분에관하여는" + m[5]
    if q.replace("재심개시의결정", "재심개시결정") == target:
        return m[0], True, ("cpa.435.1", "cpa.438.1")


def tender(q, head, body, laws):
    if "무죄에관한자료" not in head or "유죄인정의증거" not in head:
        return
    m = re.search(
        r"(피고인이나변호인이무죄에관한자료로제출한서증가운데[^.]{1,48}내용이)있다하여도법원은상대방의원용\(동의\)이없는한(.{1,120}?)아니면(그서증을유죄인정의증거로)쓸수없다\.그러나당해서류를제출한당사자는그것을증거로함에동의하고있음이명백한것이므로상대방인검사의원용이있으면그서증을유죄의증거로사용할수있다",
        body,
    )
    if not m or "진정성립여부" not in m[2]:
        return
    if not q.startswith(m[1] + "있는경우"):
        return
    other = q[len(m[1] + "있는경우") :]
    conditions, sep, end = other.partition(m[3])
    if not sep or end not in ("쓸수있다", "쓸수없다", "사용할수있다", "사용할수없다"):
        return
    if re.fullmatch(
        r"(?:해당증거에대한)?상대방(?:인검사)?의동의가있고진정성립여부등법원의적법한증거조사가있었(?:더라도|다면)",
        conditions,
    ):
        return m[0], end.endswith("있다"), ("cpa.318.1", "cpa.307.1")


def prior_collection(q, head, body, laws):
    if "그전에이미" not in head or "채취한지문이위법수집증거에해당하는지여부(소극)" not in head:
        return
    # Admissibility concerns only the earlier evidence. Require the later seizure
    # to be separately identifiable and preserve the non-derivation finding.
    m = re.search(
        r"(범행현장에서지문채취대상물에대한지문채취가)먼저(이루어진이상수사기관이그이후에지문채취대상물을적법한절차에의하지아니한채압수)하였다고하더라도(?:\(한편이사건지문채취대상물[^()]{1,210}보기도어렵다\))?위와같이(채취된지문은위법하게압수한지문채취대상물로부터획득한2차적증거에해당하지)아니함이분명하여이를가리켜위법수집증거라고할수없으므로",
        body,
    )
    if not m:
        return
    if q == m[1] + "적법하게" + m[2] + "하였더라도이미" + m[3] + "않으므로위법수집증거라고할수없다":
        return m[0], True, ("cpa.308-2.0",)


def indivisible(q, head, body, laws):
    # The effect concerns the scope of review only, never the outcome on appeal.
    if "일죄의관계" not in head or "상고심의심판범위" not in head:
        return
    m = re.search(
        r"(일죄의관계에있는공소사실중일부유죄나머지무죄의판결에대하여)(검사만무죄부분에대한상고를하고)(피고인은상고하지않았다고하더라도)상소불가분의원칙상검사의상고는판결의유죄부분과무죄부분전부에미치는것이어서(유죄부분도상고심에이전되어심판대상이된다)",
        body,
    )
    if not m or "cpa.342.2" not in laws or "불가분" not in clean(laws["cpa.342.2"].text):
        return
    s = (
        q.replace("1죄의관계", "일죄의관계")
        .replace("부분에대하여상고", "부분에대한상고")
        .replace("상고하지아니하였더라도", "상고하지않았다고하더라도")
        .replace("유죄부분은상고심", "유죄부분도상고심")
    )
    if s == "".join(m.groups()):
        return m[0], True, ("cpa.342.2",)


def resubmission(q, head, body, laws):
    if "증명책임소재(=검사)" not in head or "증거능력을인정할수있는지여부(소극)" not in head:
        return
    m = re.search(
        r"(영장발부의사유로된범죄혐의사실과무관한별개의증거를)압수하였을경우이는원칙적으로유죄인정의증거로사용할수없다\.다만수사기관이그별개의증거를(피압수자등에게환부하고후에)이를(임의제출받아다시압수)하였다면[^.]{10,230}그제출에임의성이있다는점에관하여는(검사가합리적의심을배제할수있을정도로증명)해야하고임의로제출된것이라고볼수없는경우에는그(증거능력을인정할수없다)",
        body,
    )
    if not m:
        return
    event = m[1] + "영장없이압수한후에수사기관이그증거를" + m[2] + m[3] + "한경우"
    if not q.startswith(event):
        return
    scope = q[len(event) :].replace("그제출의임의성에관하여", "그제출에임의성이있다는점에관하여")
    if scope == "그제출에임의성이있다는점에관하여" + m[4] + "하지못한다면" + m[5]:
        return m[0], True, ("cpa.218.0", "cpa.308-2.0")
