"""Conservative import of national and military civil service procedure papers.

Read text from pdftotext -raw. Reject unexpected page layouts, nested numbers,
and ambiguous references instead of modifying the source bank.
"""

from collections import Counter, defaultdict
from pathlib import Path
import re

from law_rag.reasoning.exam_evaluation import SUBJECT
from law_rag.reasoning.exam_semantic import clean
from law_rag.reasoning.integrated_choices import _review_units
from .evidence_cli import records


def split_choices(raw, number):
    """Allow explicit inline back-references only with four unambiguous line starts."""
    marks = re.findall("[①-⑳]", raw)
    order = list("①②③④")
    if raw.count("?") == 1:
        if marks == order:
            return re.split("[①-④]", raw)
        if re.findall(r"(?m)^[①-⑳](?=\s)", raw) == order:
            parts = re.split(r"(?m)^[①-④](?=\s)", raw)
            for i, part in enumerate(parts):
                refs = re.findall("[①-⑳]", part)
                if any(ref not in order[: max(0, i - 1)] for ref in refs) or re.search(
                    r"[①-⑳](?!의\s)", part
                ):
                    break
            else:
                return parts
    raise ValueError(f"review boundaries of question {number}")


def parse_paper(text, year):
    header = rf"(?m)^{year}년도 국가공무원 7급 공채 제2차 필기시험 형사소송법 (?:[가-힣] )?책형 [0-9]+ ?쪽\s*$"
    if year == 2026:
        header = header.replace("공채 제2차 필기시험", "공개경쟁채용 제2차시험")
    intro = bool(re.match(rf"{year}년도 국가공무원 9급 공채 필기시험 형사소송법개론 ", text))
    if intro:
        header = rf"(?m)^{year}년도 국가공무원 9급 공채 필기시험 형사소송법개론 (?:[가-힣] )?책형 ([0-9]+)쪽[ \t]*$"
        pages = re.findall(header, text.replace("\f", "\n"))
        if len(pages) < 2 or pages != [str(i + 1) for i in range(len(pages))]:
            raise ValueError("unexpected grade 9 pages")
    military = re.match(r"형사소송법\(([79])급\) ([678]) - 1", text)
    if year in (2025, 2026) and military:
        grade, pages = military.groups()
        if (year, grade, pages) not in {
            (2026, "7", "8"),
            (2026, "9", "7"),
            (2025, "7", "6"),
            (2025, "9", "7"),
        }:
            raise ValueError("unexpected grade or page count")
        header = rf"(?m)^형사소송법\({grade}급\) {pages} - ([1-9])\s*$"
        if re.findall(header, text.replace("\f", "\n")) != list("12345678"[: int(pages)]):
            raise ValueError("unexpected military paper pages")
        title = (
            f"형사소송법({grade}급)\n(과목코드 : 133)\n{year}년 군무원 채용시험 응시번호 : 성명 :"
        )
        if text.count(title) != 1:
            raise ValueError("unexpected military paper header")
        text = text.replace(title, "")
    # A form feed is a page boundary in the raw export.
    body, count = re.subn(header, "", text.replace("\f", "\n"))
    if not count or "년도 국가공무원" in body:
        raise ValueError("unexpected paper header")
    split = re.split(r"(?m)^(?:문 )?([1-9][0-9]?)\. ", body)
    count = 20 if intro else 25
    if split[1::2] != [str(n) for n in range(1, count + 1)]:
        raise ValueError(f"expected consecutive questions 1–{count}")
    if intro and not split[0].strip().startswith("형사소송법개론\n"):
        raise ValueError("unexpected grade 9 title")
    if (
        split[0].strip().replace("형사소송법개론", "형사소송법") if intro else split[0].strip()
    ) not in {
        "",
        "형사소송법",
        "형사소송법\n지문의 내용에 대해 학설의 대립 등 다툼이 있는 경우 판례에 의함",
    }:
        raise ValueError("unexpected text before question 1")
    rows = []
    for i, raw in enumerate(split[2::2], 1):
        row = [" ".join(x.split()) for x in split_choices(raw, i)]
        if "?" not in row[0] or not all(row):
            raise ValueError(f"review question {i}")
        row[0] = row[0].replace("? (다툼이 있는 경우 판례에 의함)", "?")
        rows.append(row)
    return rows


def shingles(body):
    text = re.sub(r"[,·.。]", "", clean(body))
    return {text[i : i + 3] for i in range(len(text) - 2)} or {text}


class Exclusions:
    """Flag a whole question if even one unit has Jaccard >= .85 with development."""

    @classmethod
    def from_claims(cls, claims):
        result = cls.__new__(cls)
        result.postings = defaultdict(list)
        result.sizes = []
        for text in claims:
            result.add(text)
        return result

    def __init__(self, path: Path):
        self.postings = defaultdict(list)
        self.sizes = []
        for q in records(path):
            if q["paper"]["subject"] != SUBJECT:
                continue
            for _, body, _ in _review_units(q):
                self.add(body)
        if not self.sizes:
            raise ValueError("no procedure development units to compare")

    def add(self, body):
        grams = shingles(body)
        for term in grams:
            self.postings[term].append(len(self.sizes))
        self.sizes.append(len(grams))

    def overlaps(self, body):
        grams = shingles(body)
        counts = Counter(i for term in grams for i in self.postings.get(term, ()))
        return any(
            100 * common >= 85 * (len(grams) + self.sizes[i] - common)
            for i, common in counts.items()
        )
