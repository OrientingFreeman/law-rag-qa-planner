"""Measure edition, chapter, reference and source coverage without publishing private text."""

from collections import Counter
from .integrated_choices import MODULES
from .exam_live import digest


def audit(books, documents, controls):
    chapters = Counter()
    covered = Counter()
    editions = []
    positions = Counter()
    for data, issued, kind in documents:
        m = data["manifest"]
        source = books.sources[m["document_id"]]
        pages = {p["page_number"]: p for p in data["pages"]}
        mapped = set()
        required = set(m.get("expected_chapters", ()))
        located = set()
        for row in books.rows:
            if row["source"] != source:
                continue
            if row["page"] not in pages:
                raise ValueError("unbound annotation")
            p = pages[row["page"]]
            positions.update(row["position"])
            if row["targets"] and row["status"] != "ocr_review":
                mapped.add(row["page"])
                if p.get("chapter"):
                    located.add(p["chapter"])
        editions.append(
            dict(
                id=source,
                edition=digest(m["edition"]),
                issued=issued,
                kind=kind,
                pages=len(pages),
                printed=sum(bool(p.get("printed_page_label")) for p in pages.values()),
                linked_pages=len(mapped),
                expected=len(required),
                linked_chapters=len(required & located),
                missing=[digest(x) for x in sorted(required - located)],
            )
        )
    for r in controls["records"]:
        for c in r["checks"]:
            for name, topic in c["analysis"]["existing"]["topics"].items():
                if name not in MODULES:
                    raise ValueError("unknown pilot")
                chapters[name] += 1
                covered[name] += int(topic["date_review"])
    return dict(
        available_modules=len(MODULES),
        source_files=len(editions),
        editions=editions,
        textbook_files=sum(e["kind"] == "textbook" for e in editions),
        source_coverage="unmeasured" if not editions else "provided_only",
        review_links=chapters,
        date_review=covered,
        positions=positions,
        private_index=books.stats(),
    )
