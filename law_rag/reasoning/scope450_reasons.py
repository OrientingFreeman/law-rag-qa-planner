"""447. Compare the two asserted duties separately against a numbered holding."""

import re
from .effect438_forms import Effect, formula, surface
from .auto298_text import paragraphs, NEXT_LIMIT
from .ratio396_read import contested
from .ratio396_spans import numbered
from .link402_cite import verify
from .link402_quote import constitution
from .match366_frame import digest

CLAIM = re.compile(
    r"공정증서원본[부불]실기재죄로공소제기된피고인이(?:당해|해당)등기가실체적권리관계에부합하는유효한등기라고주장하는경우,?그주장이받아들여지지(?:아니하는|않는)경우에는유죄의선고를하는것으로(부족|충분)하고그에대한판단을판결이유(?:중)?에명시(하여야한다|해야한다|할필요가없다)"
)
QUERY = "공정증서원본불실기재죄실체권리관계에부합하는등기주장명시적판단"
ISSUE = "공정증서원본불실기재죄및그행사죄로공소제기된경우실체권리관계에부합하는등기라는주장에대한명시적판단을하지아니한것이판단유탈인지여부"
# The source's heading and summary spell the name differently. Accept
# this variant only inside the matched pair, never as a global synonym.
SUMMARY = re.compile(
    r"공[정증]증서원본불실기재죄및그행사죄로공소가제기된경우피고인이당해등기가실체적권리관계에부합하는유효한등기라고주장하는것은공소사실에대한적극부인에해당할뿐,범죄의성립을조각하는사유에관한주장이라고는볼수없으므로그주장이받아들여지지아니한다면그대로유죄의선고를함으로써족하고반드시그에대한판단을판결이유에명시하여야만하는것은아니다"
)


def read(raw):
    m = CLAIM.fullmatch(surface(raw))
    if m:
        guard = "공정증서원본불실기재_실체관계부합주장배척"
        return formula(
            "reasons",
            Effect(guard, "conviction_suffices", m[1] == "충분", QUERY + "유죄의선고"),
            Effect(
                guard, "express_finding", m[2] != "할필요가없다", QUERY + "판단유탈"
            ),
        )


def section(idx, h):
    if h.lane == "law":
        return
    d = idx.book.tl.docs.get(h.key)
    if not d or contested(d, idx, h.key):
        return
    fields = numbered(d, h)
    if fields and fields["summary"]:
        return d, fields


def passage(h, d, fields, action, accept):
    parts = paragraphs(d)
    matches = [
        i for i, p in enumerate(parts) if accept(surface(d["body"][p.start : p.end]))
    ]
    if len(matches) != 1:
        return
    i = matches[0]
    if i + 1 < len(parts) and NEXT_LIMIT.search(surface(parts[i + 1].text)):
        return
    p = parts[i]
    if digest(d["body"][p.start : p.end]) != p.fingerprint:
        raise ValueError("changed reason")
    return dict(
        id=h.key,
        day=d["day"],
        ref=d["ref"],
        hash=p.fingerprint,
        span=[p.start, p.end],
        document=digest(d),
        sections={k: v.stamp for k, v in fields.items()},
        action=action,
    )


def check(idx, h, x):
    data = section(idx, h)
    if not data:
        return "unavailable", None, ()
    d, fields = data
    issue = surface(fields["issue"].raw)
    if not issue.startswith(ISSUE):
        return "other", None, ()
    note = surface(fields["summary"].raw)
    refs = fields["articles"].raw
    if (
        issue != ISSUE + "(소극)"
        or not SUMMARY.fullmatch(note)
        or surface(refs).rstrip("/") != "형사소송법제323조,형법제228조"
    ):
        return "restriction", None, ()

    def supports(s):
        return s.count(
            "설령그와같은주장이있었다하더라도"
            + note.removesuffix("아니다")
            + "아니라할것이므로"
        ) == 1 and s.endswith("명시적인판단을하지아니한채유죄의선고를하였다고하더라도이를들어판단유탈의위법이있다고볼수없다}")

    u = passage(h, d, fields, x.action, supports)
    if not u:
        return "restriction", None, ()
    status, units = verify(idx, refs, d["day"], constitution)
    if not units:
        return status, None, ()
    # The holding concerns a count accompanied by use of the instrument.
    # Refute an unqualified duty, never assert its converse for all cases.
    if (x.action == "conviction_suffices") == x.positive:
        return "narrower_facts", None, ()
    return "counterexample", False, (dict(u, limit="registration_with_use"), *units)
