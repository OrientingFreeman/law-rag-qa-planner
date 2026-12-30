"""Review-only concept tree. Keep project topics separate from page-backed annotations."""

from collections import defaultdict
from types import SimpleNamespace
import re
from .exam_commentary import Commentary, existing_reviews
from .exam_doctrine import CUT
from .exam_live import digest
from .integrated_choices import MODULES

CHAPTERS = {"수사": ("search",), "증거": ("exclusion", "hearsay", "agreement", "confession")}
FACETS = {
    "definition": "이란|란|이라함은|의미한다|뜻한다",
    "purpose": "취지|목적|위하여",
    "principle": "원칙|일반적으로",
    "exception": "예외|다만|불구하고|제외",
}


class Topics:
    def __init__(self, timeline, laws):
        self.day = timeline.day
        self.by_ref = defaultdict(set)
        self.units = {}
        self.entries = defaultdict(list)
        for k, d in timeline.docs.items():
            if d["ref"] in timeline.held:
                continue
            self.by_ref[d["ref"]].add(k)
            self.units[k] = SimpleNamespace(case=True, day=d["day"])
        for k, u in laws.items():
            if k.startswith("cpa.") and u.day <= self.day:
                self.units[k] = u
                self.by_ref[u.ref].add(k)
        self.tree = {}
        for chapter, names in CHAPTERS.items():
            for name in names:
                for issue, (refs, question, _) in MODULES[name][1].ISSUES.items():
                    self.tree[name + "." + issue] = dict(
                        chapter=chapter,
                        module=name,
                        issue=issue,
                        question=question,
                        origin="project_review",
                        targets=sorted({k for ref in refs for k in self.by_ref.get(ref, ())}),
                    )
        self.book = Commentary(self)
        self.pages = defaultdict(list)

    def ingest(self, data, issued, *, author, chapters):
        """Use explicit printed chapter metadata, never infer the book's outline."""
        if (
            not author
            or not data["manifest"].get("edition")
            or any(not chapters.get(p["page_number"]) for p in data["pages"])
        ):
            raise ValueError("missing bibliographic data")
        first = len(self.book.rows)
        self.book.ingest(data, issued)
        index = {
            (p["page_number"], digest(line)): line
            for p in data["pages"]
            for line in CUT.split(p["text"])
        }
        for row in self.book.rows[first:]:
            line = index[row["page"], row["passage"]]
            row.update(
                author=author,
                edition=data["manifest"]["edition"],
                issued=issued,
                chapter=chapters[row["page"]],
                facets=[key for key, pattern in FACETS.items() if re.search(pattern, line)],
            )
            row["nodes"] = [
                k
                for k, node in self.tree.items()
                if set(row["targets"]).intersection(node["targets"])
            ]
            self.pages[row["source"], row["chapter"]].append(row)

    def lookup(self, text, stem=""):
        hits = existing_reviews(self, stem, text)
        keys = sorted(
            name + "." + issue
            for name, hit in hits["topics"].items()
            for issue in hit["issues"]
            if name + "." + issue in self.tree
        )
        links = {k for key in keys for k in self.tree[key]["targets"]}
        notes = self.book.lookup(stem, text, links)
        links.update(k for row in notes if row["status"] != "ocr_review" for k in row["targets"])
        return dict(nodes=keys, targets=sorted(links), notes=notes, role="search_only")
