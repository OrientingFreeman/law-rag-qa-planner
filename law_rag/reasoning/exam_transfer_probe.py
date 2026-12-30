"""Out-of-register passage tests. No generated variant constitutes a legal label."""

from collections import Counter
from dataclasses import replace
from types import SimpleNamespace
import re

from .exam_live import digest
from .exam_modality import standard
from .exam_multisearch import MultiSearch, search_form
from .exam_mutations import Change, variants, summarize
from .exam_refutation import assess, RISK


def changes(source):
    seen = {source}
    # Keep formatting controls separate from linguistic changes.
    extra = Change("line_break", source.replace(" ", "\n", 1), "same")
    for v in (*variants(source), extra):
        if v.text not in seen:
            yield v
            seen.add(v.text)


def choose(search, excluded, count):
    if count < 1:
        raise ValueError("expected a positive sample size")
    index = search.index
    blocked = set(excluded)
    blocked.update(u.ref for u in index.units.values() if u.case and u.status != "discovery")
    seen = set()
    selected = []
    for k in sorted(search.by_kind["case"], key=digest):
        u = index.units[k]
        if not u.ref or u.ref in blocked or u.status != "discovery":
            continue
        for e in index.entries[k]:
            if e.span.kind != "principle":
                continue
            text = index.verify(k, e)
            form = standard(text)
            if not 30 <= len(text) <= 245 or " " not in text or RISK.search(form) or form in seen:
                continue
            selected.append((k, e))
            blocked.add(u.ref)
            seen.add(form)
            break
        if len(selected) == count:
            return selected
    raise ValueError("too few distinct dockets")


def run_probe(search, excluded, count=300):
    selected = choose(search, excluded, count)
    index = search.index
    # The query comes from the issue heading. Keep headings out of all indexed documents.
    bare = MultiSearch(
        SimpleNamespace(
            day=index.day,
            changed=set(),
            sources={k: replace(index.units[k], title="") for k in search.by_kind["case"]},
        )
    )
    retrieval = Counter()
    outcomes = Counter()
    original = Counter()
    manifest = []
    for k, e in selected:
        u = index.units[k]
        text = index.verify(k, e)
        query = search_form(re.sub(r"[(（][^()（）]*(?:소극|적극)[^()（）]*[)）]", "", u.title))
        ids = []
        if len(query) >= 6 and query not in search_form(u.text):
            ids = bare.rank(query, 5)
            retrieval["queries"] += 1
            for n in (1, 5):
                retrieval[f"top{n}"] += any(index.units[key].ref == u.ref for key in ids[:n])
        original[str(assess(text, text).value)] += 1
        checks = []
        for variant in changes(text):
            result = assess(text, variant.text)
            outcome = {None: "abstained", True: "retained", False: "reversed"}[result.value]
            outcomes[(variant.kind, variant.expectation, outcome)] += 1
            checks.append([variant.kind, result.binding])
        manifest.append([k, u.ref, e.span.fingerprint, digest(query), ids, checks])
    return dict(
        role="source_derived_stress_only",
        independently_labelled=0,
        snapshot=index.snapshot,
        sample=digest(manifest),
        excluded=digest(sorted(excluded)),
        dockets=len(selected),
        original=original,
        issue_to_body=retrieval,
        variants=summarize(outcomes),
    )


def blind_rows(search, excluded, count=300):
    """One shuffled linguistic or scope challenge per docket. Omit predictions and variant types."""
    rows = []
    for k, e in choose(search, excluded, count):
        text = search.index.verify(k, e)
        u = search.index.units[k]
        choices = [v.text for v in changes(text) if v.kind not in ("line_break", "spacing")]
        claim = min(choices, key=digest)
        rows.append(
            dict(
                id=digest([e.span.fingerprint, claim]),
                docket=u.ref,
                date=u.day,
                source=text,
                claim=claim,
            )
        )
    return sorted(rows, key=lambda r: r["id"])


def reviewed(rows, forms):
    """Score independent agreement only. Never use reviewer files to change inference."""
    ids = {r["id"] for r in rows}
    if len(ids) != len(rows) or not rows or len(forms) != 2:
        raise ValueError("need unique items and two forms")
    for form in forms:
        if (
            not form.get("reviewer", "").strip()
            or set(form["labels"]) != ids
            or any(
                v not in ("supports", "refutes", "conditional", "insufficient")
                for v in form["labels"].values()
            )
        ):
            raise ValueError("incomplete review")
    if forms[0]["reviewer"].strip() == forms[1]["reviewer"].strip():
        raise ValueError("duplicate reviewer")
    result = Counter(items=len(rows))
    for row in rows:
        a, b = (form["labels"][row["id"]] for form in forms)
        if a != b:
            result["disagreement"] += 1
            continue
        result["agreed"] += 1
        value = assess(row["source"], row["claim"]).value
        if a in ("supports", "refutes"):
            result["decidable"] += 1
            if value is not None:
                result["answered"] += 1
                result["correct"] += int(value == (a == "supports"))
        else:
            result["requires_review"] += 1
            result["unsafe_confirmation"] += int(value is not None)
    return dict(sample=digest(rows), review=digest(forms), counts=result)
