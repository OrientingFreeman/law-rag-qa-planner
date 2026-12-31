"""One proposition, its fact frame, and full-scope authority comparisons."""

import re
from .ratio_scope import frame, direct, endpoint
from .doctrine_frames import readings
from .exam_live import digest

# Capture the actual person, actor, sequence and limiting conditions. Do not
# manufacture facts from the statute, another party, or the selected conclusion.
APPOINT = re.compile(
    r"피고인이([가-힣]{2,12})인경우(?:에는)?(법원|검사)[은는]([가-힣·]+)등을확인한다음(권리보호를위하여필요하다고인정하는)때에는(피고인의명시적의사에반하지않는)범위(?:내|안)에서국선변호인을선정(해야한다|할의무가있다|할의무가없다)"
)
PARTICULARS = re.compile(
    r"(포괄적?일죄)에대한공소사실의기재에있어서는그일죄의일부를구성하는개개의행위가구체적으로특정되지않으면그전체범행의([가-힣·]{8,90})등을명시(?:하더라도|하면)범죄사실이특정된것으로(볼수는없다|볼수없다|보아야한다|볼수있다)"
)
ORDER = re.compile(
    r"(피고인만|검사만)이항소한사건에서(항소심|상고심)이(제1심)과동일한형을선고하면서제1심에서정한([가-힣]+)기간보다(더긴|더짧은)([가-힣]+)명령을부가한것은불이익변경금지(?:의)?원칙에(반한다|반하지않는다)"
)
EXPIRY = re.compile(
    r"원판결이선고한집행유예가(실효또는취소됨이없이)(?:그)?유예기간이(지난후|지나기전)에새로운형을정한재심판결이선고되었다면(?:비록)?그재심판결의형이원판결의형보다(중하지않더라도|중하더라도)불이익변경금지(?:의)?원칙에(반한다|반하지않는다)"
)


def proposition(text):
    s = readings(text)
    if m := APPOINT.fullmatch(s):
        return frame(
            "counsel",
            m[6] != "할의무가없다",
            actor=m[2],
            person=m[1],
            inquiry=m[3],
            need=m[4],
            limit=m[5],
            action="국선변호인선정",
            force="duty",
        )
    if m := PARTICULARS.fullmatch(s):
        return frame(
            "particulars",
            m[3] in ("보아야한다", "볼수있다"),
            offence="포괄일죄",
            individual="특정되지않음",
            listing=m[2],
            scope="전체범행",
            action="명시",
        )
    if (m := ORDER.fullmatch(s)) and m[4] == m[6]:
        return frame(
            "aggravation",
            m[7] == "반한다",
            actor=m[1],
            phase=m[2],
            sentence="동일",
            order=m[4],
            duration=m[5],
            base=m[3],
        )
    if m := EXPIRY.fullmatch(s):
        return frame(
            "suspension",
            m[4] == "반한다",
            phase="재심",
            order="집행유예",
            unchanged=m[1],
            timing=m[2],
            comparison="중하지않음" if m[3] == "중하지않더라도" else "중함",
            base="원판결",
        )
    return direct(s) or endpoint(s)


def differences(a, b):
    if a is None or b is None:
        return ["unparsed"]
    if a.issue != b.issue:
        return ["issue"]
    x, y = dict(a.elements), dict(b.elements)
    return sorted(k for k in x.keys() | y.keys() if x.get(k) != y.get(k))


# Retrieval diagnostics only. A missing feature or high overlap cannot be a proof.
AXES = {
    "actor": "피고인|피의자|검사|법원|변호인|증인|경찰관|고소인|고발인",
    "object": "공소사실|공소장|접견교통|소송기록|보석|영장|압수|구속|감정서|공판조서|증거능력|증명력|증거조사|증거동의",
    "phase": "제1심|항소심|상고심|재심|공판기일|수사과정|공소제기|공판절차",
    "time": r"\d+(?:년|개월|일)|선고전|선고후|이후|이전|다음날|확정전|확정후",
    "limit": "특별한사정|불구하고|다만|한하여|경우에만|제외|경우에도|더라도",
}


def features(raw):
    return {k: sorted(set(re.findall(pattern, raw))) for k, pattern in AXES.items()}


def compare_features(query, candidate):
    a = features(query)
    b = features(candidate)
    return {
        k: dict(missing=sorted(set(a[k]) - set(b[k])), extra=sorted(set(b[k]) - set(a[k])))
        for k in a
        if a[k] != b[k]
    }


def match(text, context, rule):
    f = proposition(text)
    axes = differences(f, rule.frame)
    if context:
        axes.append("unbound_context")
    if axes:
        return None, axes
    return (
        dict(
            query=digest([text, context]),
            elements=f.trace(),
            claim_sign=f.positive,
            source_sign=rule.frame.positive,
            truth=f.positive == rule.frame.positive,
            rule=rule.fingerprint(),
            method=f.issue,
        ),
        [],
    )
