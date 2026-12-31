"""304. Docket-disjoint diagnostics. No diagnostic prediction reaches the exam engine."""

from collections import Counter
import re
from law_rag.reasoning.align304_forms import canonical
from law_rag.reasoning.align304_context import attached
from law_rag.reasoning.auto298_text import paragraphs, normalize
from law_rag.reasoning.passage_query import grams
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.integrated274_core import Query
from .probes_auto298 import unique_questions

# Weak supervision only: require a matching predicate as well as topic overlap.
ENDINGS = (
    ("할수있는지", "할수있다", "할수없다"),
    ("될수있는지", "될수있다", "될수없다"),
    ("볼수있는지", "볼수있다", "볼수없다"),
    ("해야하는지", "해야한다", "할의무가없다"),
    ("되는지", "된다", "되지않는다"),
    ("하는지", "한다", "하지않는다"),
    ("있는지", "있다", "없다"),
    ("인지", "이다", "이아니다"),
    ("할수없는지", "할수없다", "할수있다"),
    ("없는지", "없다", "있다"),
    ("해당하는지", "해당한다", "해당하지않는다"),
)
LABEL = re.compile(r"\(\s*(?:원칙적\s*)?(적극|소극)\s*\)")
DELIMITER = re.compile(
    r"\s+/\s+|[\[［]\d+[\]］]|(?<!\S)[가나다라마바사아자차카타파하][.]\s+"
)


def extra_prompts(text):
    for i, s in enumerate(DELIMITER.split(text)):
        m = LABEL.search(s)
        if not m or s[m.end() :].strip(" .,") or not s[: m.start()].strip():
            continue
        question = normalize(s[: m.start()])
        if re.search("적극|소극|타당|단서|[?]", question):
            continue
        yield i, question


def body_sign(prompt, body):
    query = canonical(prompt).removesuffix("여부").removesuffix("가부")
    triple = next(
        (t for t in sorted(ENDINGS, key=lambda t: -len(t[0])) if query.endswith(t[0])),
        None,
    )
    if triple is None:
        return
    question, yes, no = triple
    stem = query[: -len(question)]
    features = grams(stem, 3)
    if len(features) < 6 or re.search(r"아니|않|못|제외|부정|불가", stem):
        return
    rows = paragraphs(body)
    votes = set()
    for i, r in enumerate(rows):
        if r.kind not in ("principle", "dependent") or attached(rows, i):
            continue
        s = canonical(r.text)
        if re.search(
            r"다만|주장|여부를|예외|위판결|상고이유|따라서이사건|원심|할수없지", s
        ):
            continue
        s = re.sub(r"(?:다고보아야한다|다고할것이다|다고할수있다)$", "다", s)
        s = re.sub(r"(?:라할것이다|라고보아야한다|라고할것이다)$", "다", s)
        s = re.sub(r"(?:는것이다|는것이라할수있다)$", "다", s)
        for sign, ending in ((True, yes), (False, no)):
            if not s.endswith(ending):
                continue
            before = s[: -len(ending)]
            if before.endswith(("아니", "않", "못")):
                continue
            overlap = len(features & grams(before, 3))
            if (
                overlap >= 5
                and overlap * 5 >= len(features) * 2
                and (stem[-3:] in before or overlap * 4 >= len(features) * 3)
            ):
                votes.add(sign)
    if len(votes) == 1:
        return votes.pop()


def masked(book, excluded, old):
    # The historical selection is recomputed and pinned independently. Do not
    # use any earlier sign or the current court's heading to rank authorities.
    seen = set()
    blocked = set()
    before, extra = {}, {}

    def predict(k, item, prompt):
        raw = book.tl.docs[k]
        clean = {f: raw[f] for f in ("body", "kind", "ref", "day")}
        return dict(item=item, prompt=digest(prompt), value=body_sign(prompt, clean))

    for k, entry in sorted(old["issues"].items()):
        doc = book.tl.docs[k]
        item = entry["item"]
        prompt = dict(unique_questions(doc))[item]
        if digest(prompt) != entry["prompt"] or doc["ref"] in blocked or prompt in seen:
            raise ValueError("moved baseline")
        before[k] = predict(k, item, prompt)
        blocked.add(doc["ref"])
        seen.add(prompt)
    for k, d in sorted(book.tl.docs.items(), key=lambda x: digest(x[0])):
        if (
            k in excluded
            or d["ref"] in excluded
            or d["ref"] in blocked
            or d["ref"] in book.tl.held
            or k in book.alerts
            or "형사소송법" not in d["articles"]
        ):
            continue
        for i, prompt in extra_prompts(d["issue"]):
            if prompt in seen:
                continue
            extra[k] = predict(k, i, prompt)
            seen.add(prompt)
            blocked.add(d["ref"])
            break
    if len(before) != 627 or len(extra) < 100:
        raise ValueError("incomplete sample")
    return dict(matched=before, additional=extra)


def challenges(index):
    scores = Counter()
    day = index.book.day
    for bucket in index.index.values():
        for p, r, units in bucket:
            original = p.frame.sentence()
            tail = "".join(". " + x for x in p.tail)

            def check(name, text, expected):
                paths, _ = index.prove(Query(text, day))
                same = [path for path in paths if path["strict_key"] == digest(p.key)]
                if expected is None:
                    passed = not same
                else:
                    passed = any(v["trace"] == units for v in same) and all(
                        v["truth"] is expected for v in paths
                    )
                scores[name + ("_pass" if passed else "_fail")] += 1

            check("original", original + tail, True)
            check("reverse", p.frame.sentence(True) + tail, None if tail else False)
            if tail:
                check("unqualified", original, None)
            for a, b, _ in p.frame.conditions + p.frame.limits:
                check("drop", original[:a] + original[b:] + tail, None)
            for a, role in p.actors:
                change = "피고인" if role != "피고인" else "검사"
                check(
                    "actor",
                    original[:a] + change + original[a + len(role) :] + tail,
                    None,
                )
    return scores
