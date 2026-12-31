"""Development-only diagnostics, separate from the independently proved exam paths."""

from collections import Counter
from pathlib import Path
import re

from law_rag.reasoning.auto298_frame import parse
from law_rag.reasoning.auto298_text import normalize
from law_rag.reasoning.auto298_scope import extract
from law_rag.reasoning.exam_precedent_sources import DOCKET
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.ratio_sections import sections
from law_rag.reasoning.passage_query import grams
from .run_transfer292 import core, extra, YEARS

ID = re.compile(r"p\d{4,7}(?!\d)")
TAG = re.compile(r"\(\s*(?:적극|소극)\s*\)$")


def exclusions(inventory, links, cases, development):
    # Candidate discovery in an earlier corpus is not itself a registered rule.
    known = set()
    root = Path(__file__).resolve().parents[1]
    for folder in ("law_rag/reasoning", "tools"):
        for path in sorted((root / folder).glob("*.py")):
            body = path.read_text(encoding="utf-8")
            known.update(ID.findall(body))
            known.update(DOCKET.findall(body))
    registered = core.checked(inventory / "opinions", core.INVENTORY)["anchors"]
    known.update(k.split(".")[0] for k in registered)
    for y in YEARS:
        verified = core.checked(links / f"check{y%100}", extra.PINS[y])["verified"]
        known.update(k.split(".")[0] for k in verified)
    known.update(d["source"] for d in cases.values() if d.get("certificate"))
    for run in development:
        for row in run["audit"]:
            for t in row["nodes"].values():
                known.update(ID.findall(t["id"]))
    return known


def unique_questions(doc):
    for n, part in sections(doc["issue"]):
        if len(TAG.findall(part)) != 1:
            continue
        prompt = normalize(TAG.sub("", part))
        if not prompt.endswith(("여부", "가부")) or re.search(
            "적극|소극|타당|단서|[?]", prompt
        ):
            continue
        yield n, prompt


def probe_sign(prompt, rules):
    """Weak-label experiment only. Never send this output to the proof engine."""
    query = grams(prompt, 3)
    if not query or re.search("아니|않|없|못|부정|무효|위법|제외|불가", prompt):
        return
    ranked = []
    for r in rules:
        common = len(query & grams(r.frame.stem, 3))
        if common >= 6 and common * 2 >= len(query):
            ranked.append((common, r.frame.sign))
    if ranked and len({v for _, v in ranked}) == 1:
        return ranked[0][1]


def mutation_counts(rule):
    f = rule.frame
    result = Counter()
    for name, text, expected in [
        ("original", f.sentence(), f.sign),
        ("negated", f.sentence(True), not f.sign),
    ]:
        candidate = parse(text)
        if candidate and candidate.key == f.key and candidate.sign is expected:
            result[name + "_pass"] += 1
        else:
            result[name + "_fail"] += 1
    for kind, spans in (("limit", f.limits), ("condition", f.conditions)):
        for a, b, _ in spans:
            text = f.sentence()
            altered = parse(text[:a] + text[b:])
            result[
                kind + ("_fail" if altered and altered.key == f.key else "_pass")
            ] += 1
    return result


def audit(index, excluded):
    totals = Counter()
    mutation = Counter()
    issues = {}
    ids = set()
    seen_titles = set()
    seen_rules = set()
    for key, doc in sorted(index.book.tl.docs.items(), key=lambda x: digest(x[0])):
        if (
            key in excluded
            or doc["ref"] in excluded
            or doc["ref"] in ids
            or doc["ref"] in index.book.tl.held
            or key in index.book.alerts
            or "형사소송법" not in doc["articles"]
        ):
            continue
        ids.add(doc["ref"])
        totals["documents"] += 1
        # Re-extract without titles, references to labels, summaries, or exam statements.
        restricted = {k: doc[k] for k in ("ref", "day", "kind", "body")}
        rules = tuple(extract(key, restricted))
        if rules != index.candidates.get(key, ()):
            raise ValueError("metadata dependent extraction")
        if rules:
            totals["with_candidates"] += 1
            totals["candidates"] += len(rules)
            totals["with_conditions"] += any(r.frame.conditions for r in rules)
            totals["with_limits"] += any(r.frame.limits for r in rules)
            unique = [r for r in rules if r.frame.key not in seen_rules]
            if unique:
                selected = min(unique, key=lambda r: digest(r.frame.key))
                seen_rules.add(selected.frame.key)
                mutation.update(mutation_counts(selected))
                totals["distinct_rule_cases"] += 1
        for n, prompt in unique_questions(doc):
            if prompt in seen_titles:
                continue
            seen_titles.add(prompt)
            issues[key] = dict(
                item=n, prompt=digest(prompt), value=probe_sign(prompt, rules)
            )
            break
    if len(issues) < 300:
        raise ValueError("not enough distinct unregistered issue probes")
    totals["admitted_cases"] = len(
        {
            r.key
            for bucket in index.index.values()
            for r, status, _ in bucket
            if status == "accepted" and r.ref in ids
        }
    )
    return dict(
        exclusions=digest(sorted(excluded)),
        pool=digest(sorted(ids)),
        counts=totals,
        mutations=mutation,
        issues=issues,
    )


def licensed(index):
    """Exercise the actual proof channel, not just the low-level comparison."""
    tests = Counter()
    for group in index.index.values():
        for r, status, _ in group:
            if status != "accepted":
                continue
            f = r.frame
            for name, text, expected in (
                ("original", f.sentence(), True),
                ("negated", f.sentence(True), False),
            ):
                paths, _ = index.prove(Query(text, index.book.day))
                tests[
                    name
                    + (
                        "_pass"
                        if paths and all(p["truth"] is expected for p in paths)
                        else "_fail"
                    )
                ] += 1
            for a, b, _ in (*f.conditions, *f.limits):
                s = f.sentence()
                paths, _ = index.prove(Query(s[:a] + s[b:], index.book.day))
                reused = any(p["strict_key"] == digest(f.key) for p in paths)
                tests["drop_fail" if reused else "drop_pass"] += 1
    return tests
