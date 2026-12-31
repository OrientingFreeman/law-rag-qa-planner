"""343. Require the same full rule in the holding and reasons, and its referenced law."""

import re
from .auto298_graph import ADVERSE, legislation
from .auto298_text import paragraphs, NEXT_LIMIT
from .align304_sections import restore, references_for
from .exam_precedent_sources import OPINION
from .link334_statute import text
from .exam_live import digest
from .meaning_norm import proof

QUOTE = re.compile(
    r'형사소송법제(\d+)조는"([^".]+)[.]"고규정하고있는바,이규정은([가-힣]+절차)에는그대로적용될수없다'
)
CONTINUING = re.compile(
    r"형사소송법제(\d+)조에정한관련사건의관할은,이른바고유관할사건및그관련사건이반드시병합기소되거나병합되어심리될것을전제요건으로하는것은아니고,"
    r"(고유관할사건계속중고유관할법원에관련사건이)계속된이상(그후양사건이)병합되어심리(되지아니한채고유사건에대한심리가먼저종결되었다)하더라도(관련사건에대한관할권은)여전히유지된다"
)


def forms(sentence, law):
    if m := QUOTE.fullmatch(sentence):
        if m[2] != law:
            return
        labels = [""]
        if law.startswith(
            "변호인또는변호인이되려는자는신체구속을당한피고인또는피의자와접견하고"
        ):
            labels.append("변호인의구속된피고인과의접견교통권에관한")
        for label in labels:
            start = label + "형사소송법제" + m[1] + "조는" + m[3]
            for marker in ("에는", "에도"):
                for ending, sign in (("적용된다", False), ("적용될수없다", True)):
                    yield start + marker + "그대로" + ending, sign, "quoted_scope"
    elif m := CONTINUING.fullmatch(sentence):
        if "관련된때에는" not in law or not law.endswith("다른사건까지관할할수있다"):
            return
        for action in ("병합심리", "병합되어심리"):
            for join in ("계속되었지만", "계속된이상"):
                for condition in ("면", "하더라도"):
                    start = m[2] + join + m[3] + action + m[4] + condition + m[5]
                    for ending, sign in (
                        ("유지된다", True),
                        ("유지되지않는다", False),
                        ("유지되지아니한다", False),
                    ):
                        yield start + ending, sign, "preserved_effect"


def corroboration(doc, sentence):
    parts = paragraphs(doc)
    matches = []
    for i, p in enumerate(parts):
        raw = text(doc["body"][p.start : p.end])
        if CONTINUING.fullmatch(sentence):
            raw = raw.replace("계속된이상,그후", "계속된이상그후").removesuffix(
                "고볼것이다"
            )
        if p.kind != "principle" or raw != sentence:
            continue
        if i + 1 < len(parts) and NEXT_LIMIT.search(parts[i + 1].text):
            return
        matches.append(p)
    if len(matches) == 1:
        return matches[0]


def holdings(q, index, hits):
    claim = text(q.text).replace("「형사소송법」", "형사소송법")
    if not any(x in claim for x in ("그대로적용", "관할권은")):
        return
    book = index.book
    for key in hits:
        doc = book.tl.docs.get(key)
        if (
            not doc
            or doc["day"] > q.day
            or doc["ref"] in book.tl.held
            or key in book.alerts
            or OPINION.search(doc["summary"])
            or any(k in ADVERSE for k, _ in index.graph.incoming.get(key, ()))
        ):
            continue
        items = restore(doc["summary"]).items
        for item in items:
            raw = text(item.raw)
            m = QUOTE.fullmatch(raw) or CONTINUING.fullmatch(raw)
            if not m:
                continue
            cited = text(references_for(doc["articles"], item.number)).strip("/")
            article = m[1]
            name = "cpa." + article + ".0"
            if cited != "형사소송법제" + article + "조" or name not in hits:
                continue
            law = legislation(book, [(article, "")], doc["day"])
            if not law or len(law) != 1 or law[0]["id"] != name:
                continue
            row = book.current["rows"][name]
            if (
                row.get("transition")
                or row.get("caution")
                or row.get("items")
                or digest(row["text"]) != law[0]["hash"]
            ):
                continue
            for form, truth, kind in forms(raw, text(row["text"])):
                if claim != form:
                    continue
                part = corroboration(doc, raw)
                if part:
                    unit = dict(
                        id=key,
                        day=doc["day"],
                        hash=part.fingerprint,
                        document=digest(doc),
                        span=[part.start, part.end],
                        section=item.stamp,
                        citations=index.graph.incoming.get(key, ()),
                    )
                    yield proof(
                        q.text,
                        kind,
                        truth,
                        [unit, *law],
                        request=q.key,
                        form=digest(form),
                    )
