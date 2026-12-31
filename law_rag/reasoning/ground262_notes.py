"""259. Index bibliographic provenance and attributed views on a separate review layer."""

from types import SimpleNamespace
import re
from .doctrine_topics import Topics
from .exam_doctrine import CUT
from .exam_live import digest
from .reuse_crosscheck import compare
from .reuse_rules import Registry

DEFINITION = re.compile(r"([가-힣·]{2,24})(?:이란|란)(.+?)(?:을|를)(?:의미한다|말한다|뜻한다)$")
THEORY = {"통설", "다수설", "소수설", "반대설"}


def annotate(book, provisions, decisions, sources):
    if not sources:
        return []
    units = {
        k: SimpleNamespace(case=False, day=v.trace["day"], ref=k.split(".")[1])
        for k, v in provisions.items()
        if v.trace
    }
    topics = Topics(book.tl, units)
    registry = Registry(book)
    notes = []
    for entry in sources:
        data = entry["data"]
        pages = {p["page_number"]: p.get("printed_page_label") for p in data["pages"]}
        if not pages or not all(pages.values()):
            raise ValueError("missing printed page")
        start = len(topics.book.rows)
        topics.ingest(
            data,
            entry["issued"],
            author=entry["author"],
            chapters={int(k): v for k, v in entry["chapters"].items()},
        )
        lines = {
            (p["page_number"], digest(t)): t for p in data["pages"] for t in CUT.split(p["text"])
        }
        for note in topics.book.rows[start:]:
            t = lines[note["page"], note["passage"]]
            status = compare(registry, note, t)
            groups = sorted({"theory" if v in THEORY else v for v in note["position"]})
            linked = set()
            if status != "ocr_review":
                linked.update(
                    k
                    for k in note["targets"]
                    if not k.startswith("cpa.") or book.law(k[4:], r".+", since=note["issued"])
                )
                linked.update(
                    k
                    for k, d in decisions.items()
                    if d["day"] <= note["issued"]
                    and re.search(r"(?<!\d)" + re.escape(d["ref"]) + r"(?!\d)", t)
                )
            definition = DEFINITION.search("".join(t.split()))
            notes.append(
                dict(
                    note,
                    printed=pages[note["page"]],
                    roles=groups,
                    definition=(
                        definition.groups() if definition and status != "ocr_review" else None
                    ),
                    targets=sorted(linked),
                    status=status,
                    role="review_only",
                )
            )
    return notes
