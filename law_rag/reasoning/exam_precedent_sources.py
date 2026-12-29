"""Local, extractive Supreme Court case files. Coordinates use normalized paragraphs."""

from collections import Counter
import json
from pathlib import Path
import re

from .exam_sources import MAX_BYTES, Page, MANIFEST, fingerprint, precedent, tidy

CATALOG = MANIFEST.with_name("exam_precedents.json")
SCHEMA = "kr.criminal.precedents.31"
DOCKET = re.compile(r"(?<!\d)(?:\d{4}|\d\d)(?:도|모)\d+")
SECTION = re.compile(r"(sa|yo|jun)-(\d+)$")
SENTENCE = re.compile(r".+?(?:다[.。](?=\s|$)|$)")
RECORD = re.compile(
    r"(?:기록|원심판결 이유|증거들?)(?:과 원심판결 이유| 및 기록| 및 원심판결 이유)?에 (?:의하면|따르면)"
    r"|사실(?:을|이|관계를|관계가) (?:인정|알 수|확인)"
)
LOWER = re.compile(r"(?:원심|제1심)(?:은|판결은).{0,220}?(?:인정|판단|보아|선고)")
INTRO = re.compile(
    r"(?:다음|아래|이하)[과와]? ?같은 (?:사실|사정)|(?:기록에 의하면|기록에 따르면),?$"
)
ENUM = re.compile(r"^[(（]?([가나다라마바사아자차카타파하]|[0-9]{1,2})[.)）] *")
EVALUATION = re.compile(
    r"법리오해|잘못이 없|위법이 없|이유 없|상고이유가|정당하다|수긍|보기 어렵|판시한 법리|볼 수 없|인정할 수 없|위법하다고"
)
QUALIFIER = re.compile(r"(?:다만[, ]|특별한 사정|예외적|원칙적|한하여|제외하고)")
CONDITION = re.compile(r"(?:경우|때)(?:에는|라면|에도|에만|에|는|이면)?(?=[, ]|$)")
OPINION = re.compile(r"반대의견|별개의견|보충의견")
CHANGE = re.compile(r"(?:판례|견해|판결|결정).{0,90}?(?:변경하기로|변경한다|변경함|변경되어야)")


class CasePage(Page):
    """Only read the reasons under the full-text heading, never the party list."""

    def __init__(self):
        super().__init__()
        self.heading = None
        self.in_reasons = False
        self.paragraphs = []
        self.ids = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        key = a.get("id")
        if tag == "input" and key in {"precSeq", "precNo", "precYd"}:
            if key in self.meta:
                raise ValueError("ambiguous case metadata")
            self.meta[key] = a.get("value")
        if tag == "h4":
            self.in_reasons = False
            if SECTION.fullmatch(key or ""):
                self.ids.append(key)
        if tag == "h5":
            self.heading = []
            self.in_reasons = False
        if tag == "br" and self.in_reasons and self.kind == "pty4_dep1":
            self.buf.append("\n")
            return
        super().handle_starttag(tag, attrs)

    def handle_data(self, data):
        if self.heading is not None:
            self.heading.append(data)
        super().handle_data(data)

    def handle_endtag(self, tag):
        if tag == "h5" and self.heading is not None:
            self.in_reasons = (
                self.section.startswith("jun-")
                and re.sub(r"\s", "", "".join(self.heading)) == "【이유】"
            )
            self.heading = None
        if tag == "p" and self.in_reasons and self.kind == "pty4_dep1":
            for part in "".join(self.buf).split("\n"):
                if text := tidy(part):
                    self.paragraphs.append(text)
        super().handle_endtag(tag)


def span(text, start, end):
    while start < end and text[start].isspace():
        start += 1
    return dict(start=start, end=end, text=text[start:end])


def facts(paragraphs):
    """Require an explicit reporting cue. Never assume allegations are findings."""
    sequence = None
    for number, text in enumerate(paragraphs, 1):
        if OPINION.search(text[:65]):
            break
        label = ENUM.match(text)
        listed = bool(sequence and label and label[1] == sequence[0])
        sequence = sequence[1:] if listed else None
        for m in SENTENCE.finditer(text):
            s = m[0]
            if OPINION.search(s) or re.search("공소사실의 요지|주장한다|주장하는|가정하면", s):
                continue
            if RECORD.search(s) and INTRO.search(s) and len(s) < 130:
                if number < len(paragraphs) and (first := ENUM.match(paragraphs[number])):
                    if first[1] in {"가", "1"}:
                        sequence = (
                            list("가나다라마바사아자차카타파하")
                            if first[1] == "가"
                            else list(map(str, range(1, 31)))
                        )
                continue
            if EVALUATION.search(s) or len(s.strip()) < (10 if listed else 20):
                continue
            if LOWER.search(s):
                kind = "lower_court"
            elif listed or RECORD.search(s):
                kind = "record"
            else:
                continue
            yield dict(paragraph=number, kind=kind, **span(text, *m.span()))


def rule(row):
    title, text = row["title"], row["text"]
    signs = re.findall(r"\(([^()]{0,18}(?:적극|소극)[^()]{0,12})\)", title)
    stance = (
        signs[0]
        if not row.get("unpaired_group") and len(signs) == 1 and signs[0] in {"적극", "소극"}
        else None
    )
    clauses = []
    for m in SENTENCE.finditer(text):
        sentence = m[0]
        boundary = list(CONDITION.finditer(sentence))
        split = m.start() + boundary[-1].end() if boundary else m.start()
        if split >= m.end():
            split = m.start()
        clauses.append(
            dict(
                condition=span(text, m.start(), split) if split > m.start() else None,
                conclusion=span(text, split, m.end()),
                qualifications=[
                    span(text, m.start() + x.start(), m.start() + x.end())
                    for x in QUALIFIER.finditer(sentence)
                ],
            )
        )
    return dict(
        stance=stance, markers=signs, separate_opinion=bool(OPINION.search(text)), clauses=clauses
    )


def citations(docket, refs, paragraphs):
    """Keep the first locator per target and distinct change warnings."""
    seen = set()
    for number, text in enumerate([refs, *paragraphs]):
        for m in DOCKET.finditer(text):
            target = m[0]
            if target == docket:
                continue
            tail = text[m.end() :]
            if not number:
                changed = bool(
                    re.match(
                        r"\s*(?:전원합의체\s*)?(?:판결|결정)?\s*(?:\(공[^)]*\)\s*)?\(변경\)", tail
                    )
                )
            else:
                changed = bool(CHANGE.search(re.split(r"다\.", tail, 1)[0][:400]))
            if (target, changed) in seen:
                continue
            seen.add((target, changed))
            yield dict(
                docket=target,
                section="reasons" if number else "references",
                paragraph=number,
                start=m.start(),
                change_review=changed,
            )


LETTERS = "가나다라마바사아자차카타파하"


def pair_legacy(rows):
    """Do not pair fragments when a letter is skipped, repeated, or ambiguous."""
    if len(rows) != 1 or not rows["1"]["title"].startswith("가."):
        return rows
    row = rows["1"]
    parts = [re.split(r"(?:^|\s)([" + LETTERS + r"])\.\s*", row[k]) for k in ("title", "text")]
    labels = parts[0][1::2]
    if (
        len(labels) < 2
        or labels != parts[1][1::2]
        or "".join(labels) != LETTERS[: len(labels)]
        or any(p[0] or not all(x.strip() for x in p[2::2]) for p in parts)
    ):
        row["unpaired_group"] = True
        return rows
    return {
        str(i + 1): dict(
            label=label, title=parts[0][2 * i + 2].strip(), text=parts[1][2 * i + 2].strip()
        )
        for i, label in enumerate(labels)
    }


def extract(key, raw):
    if not re.fullmatch(r"p[0-9]{4,8}", key) or len(raw) > MAX_BYTES:
        raise ValueError("bad case ID or size")
    page = CasePage()
    page.feed(raw.decode("utf-8"))
    page.close()
    if page.ids != [s + "-" + key[1:] for s in ("sa", "yo", "jun")]:
        raise ValueError("missing or ambiguous sections")
    doc = precedent(page, key)
    if (
        page.meta.get("precSeq") != key[1:]
        or not re.fullmatch(
            re.escape(doc["docket"]) + r"(?:, *(?:[0-9]{4}전도)?[0-9]+)*",
            page.meta.get("precNo") or "",
        )
        or page.meta["precNo"] not in doc["court"]
        or not DOCKET.fullmatch(doc["docket"])
        or page.meta.get("precYd") != doc["day"].replace("-", "")
        or not page.paragraphs
    ):
        raise ValueError("unverified criminal case or missing reasons")

    def section(name):
        return " ".join(
            s for kind, ident, s in page.rows if kind == "pty4" and ident == name + "-" + key[1:]
        )

    refs = section("conPrec")
    doc.update(
        articles=section("conLsJo"),
        references=refs,
        reason_digest=fingerprint(page.paragraphs),
        paragraphs=len(page.paragraphs),
        facts=list(facts(page.paragraphs)),
        citations=list(citations(doc["docket"], refs, page.paragraphs)),
    )
    doc["rows"] = pair_legacy(doc["rows"])
    for row in doc["rows"].values():
        row["rule"] = rule(row)
    return doc


def spec(doc):
    return dict(day=doc["day"], docket=doc["docket"], digest=fingerprint(doc))


def catalog():
    return json.loads(CATALOG.read_text("utf8"))


def verify(doc, specs):
    if (
        not isinstance(doc, dict)
        or not isinstance(doc.get("id"), str)
        or doc["id"] not in specs
        or spec(doc) != specs[doc["id"]]
    ):
        raise ValueError("unregistered or changed precedent")


def supplement_catalog():
    return json.loads(CATALOG.with_name("exam_supplement.json").read_text("utf8"))


def case_specs(*, supplement=False, expansion=False):
    if not expansion:
        return supplement_catalog() if supplement else catalog()
    if supplement:
        raise ValueError("choose one supplemental catalog")
    extra = json.loads(CATALOG.with_name("exam_expansion.json").read_text("utf8"))
    prior = catalog() | supplement_catalog()
    merged = prior | extra
    if prior.keys() & extra.keys() or len({v["docket"] for v in merged.values()}) != len(merged):
        raise ValueError("duplicate case in expansion")
    return extra


def load_cases(path, *, supplement=False, expansion=False):
    if path.stat().st_size > 64_000_000:
        raise ValueError("oversized precedent cache")
    data = json.loads(path.read_text("utf8"))
    if (
        not isinstance(data, dict)
        or data.get("schema") != SCHEMA
        or not isinstance(data.get("cases"), list)
    ):
        raise ValueError("invalid precedent cache")
    specs = case_specs(supplement=supplement, expansion=expansion)
    out = {}
    seen = set()
    for doc in data["cases"]:
        verify(doc, specs)
        if doc["docket"] in seen:
            raise ValueError("duplicate precedent")
        out[doc["id"]] = doc
        seen.add(doc["docket"])
    if out.keys() != specs.keys():
        raise ValueError("incomplete precedent cache")
    return out


def summary(docs):
    kinds = Counter(f["kind"] for d in docs.values() for f in d["facts"])
    rows = [r for d in docs.values() for r in d["rows"].values()]
    edges = [e for d in docs.values() for e in d["citations"]]
    dockets = {d["docket"] for d in docs.values()}
    return dict(
        cases=len(docs),
        issues=len(rows),
        grouped=sum(bool(r.get("unpaired_group")) for r in rows),
        explicit_signs=sum(bool(r["rule"]["stance"]) for r in rows),
        conditions=sum(bool(c["condition"]) for r in rows for c in r["rule"]["clauses"]),
        cases_with_facts=sum(bool(d["facts"]) for d in docs.values()),
        candidates=dict(kinds),
        citations=len(edges),
        change_warnings=sum(e["change_review"] for e in edges),
        frontier=len({e["docket"] for e in edges} - dockets),
        review_required=True,
    )
