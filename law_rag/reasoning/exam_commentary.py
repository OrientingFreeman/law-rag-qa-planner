"""Private source crosswalk. Secondary texts are annotations, never proof votes."""

from collections import Counter, defaultdict
from datetime import date
import re
from .ocr_audit import OcrSourceManifest, OcrPageInput, audit_ocr_source
from .pdf_import import PDF_IMPORT_SCHEMA_VERSION
from .exam_doctrine import CUT, DOCKET, article_refs
from .exam_live import digest
from .exam_modality import predicate
from .exam_elements import ACTION

POSITIONS = re.compile("다수설|통설|소수설|반대설|필자|저자|사견|대법원|판례|헌법재판소|헌재")
COURTS = {
    "대법원": "precedent",
    "판례": "precedent",
    "헌재": "constitutional",
    "헌법재판소": "constitutional",
    "필자": "author",
    "저자": "author",
    "사견": "author",
}
CONCEPT = re.compile(r"([가-힣·]{2,20})(?:이란|란|이라함은|라함은)")


def requested(stem):
    tags = {COURTS.get(t, t) for t in POSITIONS.findall(stem)}
    return sorted(tags) or ["unspecified"]


def assess(text, targets, index):
    # Restrict an agreement to complete quoted propositions with the same referents.
    m = re.search("“([^“”]{12,})”", text)
    if not m or text.count("“") != 1 or text.count("”") != 1:
        return "unresolved"
    claim = predicate(m[1])
    support = set()
    for k in sorted(targets):
        for e in index.entries[k]:
            if e.tier not in ("checked", "statute"):
                continue
            p = predicate(index.verify(k, e))
            if p.mode and claim.mode and (v := p.compare(claim)) is not None:
                support.add(v)
    if False in support:
        return "conflict_review"
    return "quote_aligned" if support else "unresolved"


class Commentary:
    def __init__(self, index):
        self.index = index
        self.rows = []
        self.terms = defaultdict(set)
        self.sources = {}

    def ingest(self, data, issued, kind="textbook"):
        if (
            kind not in ("textbook", "exam_guide")
            or data["schema_version"] != PDF_IMPORT_SCHEMA_VERSION
        ):
            raise ValueError("unsupported local envelope")
        if date.fromisoformat(issued) > date.fromisoformat(self.index.day):
            raise ValueError("future commentary")
        m = OcrSourceManifest.from_dict(data["manifest"])
        pages = [OcrPageInput.from_dict(p) for p in data["pages"]]
        audit = audit_ocr_source(m, pages)
        if audit.quality_gate == "blocked" or m.document_id in self.sources:
            raise ValueError("unusable source")
        flagged = {w.page_number for w in audit.warnings}
        source = digest([m.document_id, m.edition, issued, audit.content_sha256, kind])
        self.sources[m.document_id] = source
        for page in pages:
            for line in CUT.split(page.text):
                if not line.strip():
                    continue
                targets = set()
                dockets = {x[0] for x in DOCKET.finditer(line)}
                for ref in dockets:
                    targets.update(
                        k
                        for k in self.index.by_ref.get(ref, ())
                        if self.index.units[k].case and self.index.units[k].day <= issued
                    )
                for ref, p in article_refs(line):
                    targets.update(
                        k
                        for k in self.index.by_ref.get(ref, ())
                        if k.startswith("cpa.") and (not p or k.endswith("." + p))
                    )
                terms = set(ACTION.findall(line)) | set(CONCEPT.findall(line)) | dockets
                if not (targets or terms or POSITIONS.search(line)):
                    continue
                status = (
                    "ocr_review"
                    if page.page_number in flagged or None in flagged
                    else assess(line, targets, self.index)
                )
                row = dict(
                    source=source,
                    page=page.page_number,
                    position=requested(line),
                    passage=digest(line),
                    kind=kind,
                    targets=sorted(targets),
                    status=status,
                    concepts=sorted(terms),
                )
                for term in terms | targets:
                    self.terms[term].add(len(self.rows))
                self.rows.append(row)

    def lookup(self, stem, claim, keys=(), limit=5):
        query = set(ACTION.findall(claim)) | set(keys) | {x[0] for x in DOCKET.finditer(claim)}
        query.update(t for t in self.terms if len(t) >= 3 and t in claim)
        rank = Counter(i for t in sorted(query) for i in sorted(self.terms.get(t, ())))
        desired = set(requested(stem)) - {"unspecified"}
        order = sorted(
            rank,
            key=lambda i: (-int(bool(desired.intersection(self.rows[i]["position"]))), -rank[i], i),
        )
        return [self.rows[i] for i in order[:limit]]

    def stats(self):
        return dict(
            documents=len(self.sources),
            counts=Counter(row["status"] for row in self.rows),
            references=sum(bool(r["targets"]) for r in self.rows),
            fingerprint=digest([sorted(self.sources.values()), self.rows]),
        )


def existing_reviews(index, stem, text):
    """Use existing issue maps for follow-up review only. Never assume textbook provenance."""
    from .integrated_choices import suggest

    result = suggest(text, stem, None, index.day)
    keep = {"search", "hearsay", "confession", "agreement", "exclusion"}
    topics = {
        k: dict(issues=v["issues"], date_review=v["date_review"])
        for k, v in result["modules"].items()
        if k in keep
    }
    links = set()
    for ref, names in result["reference_modules"].items():
        if keep.intersection(names):
            links.update(index.by_ref.get(ref, ()))
    return dict(topics=topics, targets=sorted(links))
