"""Freeze before opening the key database. Only aggregate metrics leave the grader."""

import argparse
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from law_rag.reasoning.exam_evaluation import (
    SCHEMA,
    SUBJECT,
    digest,
    decide,
    conclusion,
    impact,
    predict,
    source_digest,
    summarize,
)
from law_rag.reasoning.integrated_choices import _review_units
from law_rag.reasoning.evidence_choices import SegmentationReview
from law_rag.reasoning.exam_propositions import analyze, analyze_units, is_order_stem
from law_rag.reasoning.exam_semantic import task
from law_rag.reasoning.exam_search import local_index, retrieval_audit
from law_rag.reasoning.exam_knowledge import catalog
from law_rag.reasoning.exam_authorities import authority_index
from law_rag.reasoning.exam_precedents import PrecedentIndex
from law_rag.reasoning.exam_case_application import CaseApplication
from law_rag.reasoning.exam_case_llm import CaseGeneralizer
from law_rag.reasoning.exam_conditions import scoped_statement
from law_rag.reasoning.exam_reviewed import Review
from law_rag.reasoning.exam_evaluation import decide_reviewed
from law_rag.reasoning.exam_precedent_sources import load_cases
from law_rag.reasoning import exam_requirement_alignment as requirements, exam_coverage as coverage
from law_rag.reasoning import exam_issue_inference as issues
from law_rag.reasoning.exam_requirement_alignment import evidence
from .evidence_cli import records
from law_rag.reasoning import exam_entailment as entailment
from law_rag.reasoning.exam_nli_model import KoreanNLI
from law_rag.reasoning.exam_llm_model import LocalSelector
from law_rag.reasoning.exam_llm_binding import eligible, assess
from law_rag.reasoning.exam_nli_audit import audit as nli_audit
from .exam_holdout import parse_paper, Exclusions
from law_rag.reasoning.exam_structure import extract
from law_rag.reasoning.exam_subsumption import case_passage, complete_case


def validate_row(q, row, mode):
    """Replay the frozen evidence chain without consulting the key."""
    try:
        original = _review_units(q)
    except SegmentationReview:
        if row["status"] != "segmentation_review" or row["units"] or row["prediction"] is not None:
            raise ValueError("invalid segmentation hold")
        return
    for (uid, body, origin, frame, expected), u in zip(
        analyze_units(q, original), row["units"], strict=True
    ):
        if uid != u["unit_id"] or origin != u["origin"]:
            raise ValueError("inconsistent unit IDs")
        hits = u["arguments"]
        generated = [h for h in hits if h["rule"] != "assisted"]
        if frame != u["proposition"] or generated != expected or len(hits) - len(generated) > 1:
            raise ValueError("inconsistent proposition or arguments")
        for h in hits:
            if (
                type(h["truth"]) is not bool
                or not h["reason"].strip()
                or not h["references"]
                or (mode == "rules" and h["rule"] == "assisted")
            ):
                raise ValueError("invalid argument")
        status, truth = conclusion(hits, len(re.sub(r"\s+", "", body)) < 2)
        if status != u["status"] or truth is not u["truth"]:
            raise ValueError("inconsistent truth label")
    if decide(q, row["units"]) != (row["prediction"], row["status"]):
        raise ValueError("inconsistent decision")


def key_consistency(rows, keys, polarities):
    """Indirect check only. Do not impute labels into the frozen batch."""
    checked = agreed = skipped = 0
    for row in rows:
        qid = row["question_id"]
        for i, unit in enumerate(row["units"], 1):
            if unit["truth"] is None:
                continue
            if qid not in keys or qid not in polarities:
                skipped += 1
                continue
            expected = (keys[qid] == i) == polarities[qid]
            checked += 1
            agreed += unit["truth"] is expected
    return dict(checked=checked, agreed=agreed, skipped=skipped)


def grade(batch, db_path):
    # Refuse partial, edited or mixed-release cohorts before looking up answers.
    if batch["schema"] != SCHEMA or batch["mode"] not in ("rules", "assisted"):
        raise ValueError("unexpected prediction schema")
    rows = batch["questions"]
    by_id = {r["question_id"]: r for r in rows}
    if not rows or len(by_id) != len(rows):
        raise ValueError("empty or duplicate prediction IDs")
    years = defaultdict(list)
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        bank = list(
            db.execute(
                """SELECT q.id,q.ready,q.stem,q.passage,q.extra,p.year,p.source_release
          FROM questions q JOIN ranked_papers p ON q.paper_id=p.id
          WHERE p.subject=? AND p.priority=1 AND p.code='08'""",
                (SUBJECT,),
            )
        )
        if len(bank) != len(rows) or {q["id"] for q in bank} != set(by_id):
            raise ValueError("expected complete representative cohort")
        ready = {}
        polarities = {}
        for src in bank:
            qid = src["id"]
            row = by_id[qid]
            years[src["year"]].append(row)
            p = row["prediction"]
            if src["source_release"] != batch["release"] or bool(src["ready"]) != (
                row["status"] != "source_review"
            ):
                raise ValueError("source status or release mismatch")
            if not src["ready"]:
                if p is not None or row["units"]:
                    raise ValueError("prediction for held source")
                continue
            q = dict(src, question_id=qid, paper={"year": src["year"]})
            q["options"] = [
                dict(v)
                for v in db.execute(
                    "SELECT position,body FROM options WHERE question_id=? ORDER BY position",
                    (qid,),
                )
            ]
            q["units"] = [
                dict(v)
                for v in db.execute(
                    "SELECT id,kind,label,body FROM units WHERE question_id=? ORDER BY label",
                    (qid,),
                )
            ]
            if row["year"] != src["year"] or source_digest(q) != row["source_digest"]:
                raise ValueError("source content changed")
            validate_row(q, row, batch["mode"])
            # decide already verified option text, order and labels for this form.
            stem = re.sub(r"\s+", "", q["stem"]).split("?")[0]
            simple = re.search(r"(옳은|옳지않은)것은$", stem)
            if (
                simple
                and (not q["passage"].strip() or complete_case(row["units"]))
                and not q["extra"].strip()
                and len(q["options"]) == len(row["units"]) == len(q["units"])
                and all(
                    u["kind"] == "option"
                    and u["label"] == str(o["position"])
                    and u["body"] == o["body"]
                    for u, o in zip(q["units"], q["options"])
                )
            ):
                polarities[qid] = simple[1] == "옳은"
            ready[qid] = {o["position"] for o in q["options"]}
            if (p is not None) != (row["status"] == "candidate") or (
                p is not None and (type(p) is not int or p not in ready[qid])
            ):
                raise ValueError("invalid prediction")
        keys = {}
        for qid, positions in ready.items():
            key = db.execute(
                "SELECT answer,source,crosscheck,conflict FROM original_keys WHERE question_id=?",
                (qid,),
            ).fetchone()
            if (
                key
                and key["source"] in ("사이트", "정답표")
                and key["crosscheck"] != "불일치"
                and key["conflict"] != "1"
                and re.fullmatch("[1-5]", key["answer"] or "")
                and int(key["answer"]) in positions
            ):
                keys[qid] = int(key["answer"])
    # Keep source holds in the denominator with their original reason.
    return dict(
        mode=batch["mode"],
        release=batch["release"],
        digest=digest(batch),
        overall=summarize(rows, keys),
        option_key_consistency=key_consistency(rows, keys, polarities),
        years={str(y): summarize(items, keys) for y, items in years.items()},
    )


def probe(
    rows,
    year,
    *,
    retriever=None,
    exclusions=None,
    nli=None,
    raw_paper=False,
    on_frozen=None,
    llm=None,
    bank=None,
    authority_trace=False,
    align=False,
    diagnose=False,
    expand=False,
    discover=False,
    precedents=None,
    apply_cases=False,
    case_llm=None,
    reviewed_rules=False,
    supplement=None,
):
    """Score coverage on unseen four/five-choice texts without a key or reviewer data."""
    from collections import Counter

    report = Counter(questions=0, units=0, proposed=0, answered=0, suggested_only=0)
    statuses = Counter()
    methods = Counter()
    holds = Counter()
    signals = Counter()
    excluded_questions = excluded_units = 0
    fingerprints = set()
    predictions = []
    checks = Counter()
    extraction = Counter()
    authority = Counter()
    aligned = Counter()
    if precedents is not None:
        if precedents.year != year:
            raise ValueError("precedent year mismatch")
        discover = True
    reviewed_rules = reviewed_rules or supplement is not None
    apply_cases = apply_cases or case_llm is not None or reviewed_rules
    if apply_cases and precedents is None:
        raise ValueError("case application requires --precedents")
    application = CaseApplication(precedents) if apply_cases else None
    generalizer = CaseGeneralizer(precedents, case_llm) if case_llm is not None else None
    generalized = Counter(eligible=0, called=0, selected=0, resolved=0, vetoed=0)
    general_reasons = Counter()
    applied = Counter(checked=0, resolved=0, protected=0, vetoed=0)
    cases = Counter(searched=0, candidates=0, fact_matches=0, resolved=0)
    expand = expand or discover
    diagnose = diagnose or expand
    discovery = Counter(searched=0, resolved=0, combined=0, retries=0)
    align = align or diagnose
    audits = coverage.Diagnostics()
    if align and bank is None:
        raise ValueError("alignment requires --authorities")
    trace = []
    reviewer = Review(bank, precedents, supplement=supplement) if reviewed_rules else None
    promotions = Counter(checked=0, resolved=0, vetoed=0)
    if authority_trace and bank is None:
        raise ValueError("authority trace requires --authorities")
    if bank is not None and bank.year != year:
        raise ValueError("authority bank year mismatch")
    for n, row in enumerate(rows, 1):
        if (
            not isinstance(row, list)
            or len(row) not in (5, 6)
            or any(not isinstance(s, str) or not s.strip() for s in row)
        ):
            raise ValueError("expected [question, option 1, ..., option 4 or 5]")
        head, *choices = row
        stem, sep, passage = head.partition("?")
        if not sep:
            raise ValueError("probe expects a question mark before the optional passage")
        qid = f"probe-{n}"
        options = [dict(position=i, body=s.strip()) for i, s in enumerate(choices, 1)]
        # A narrative after the question is shared context. Never grade
        # its options as free-standing propositions or silently drop them.
        narrative = (
            (raw_paper or llm is not None or bank is not None)
            and passage.strip()
            and not re.search("[ㄱ-ㅎ]", passage)
        )
        if passage.strip() and not narrative:
            parts = re.split(r"([ㄱ-ㅎ])\.", passage)
            labels = parts[1::2]
            if (
                parts[0].strip()
                or not labels
                or labels != list("ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"[: len(labels)])
            ):
                raise ValueError("probe expects ordered statements")
            units = [
                dict(id=qid + ":" + k, label=k, kind="statement", body=b.strip())
                for k, b in zip(labels, parts[2::2], strict=True)
            ]
        else:
            units = [
                dict(id=qid + ":" + str(i), label=str(i), kind="option", body=o["body"])
                for i, o in enumerate(options, 1)
            ]
        q = dict(
            stem=stem + "?",
            paper={"year": year},
            question_id=qid,
            options=options,
            extra="",
            passage=passage,
            units=units,
        )
        if not stem.strip() or head.count("?") != 1 or any(not u["body"] for u in units):
            raise ValueError("empty or ambiguous question")
        fingerprint = digest(
            [re.sub(r"\s+", "", head), sorted(re.sub(r"\s+", "", c) for c in choices)]
        )
        if fingerprint in fingerprints:
            raise ValueError("duplicate question in evaluation set")
        fingerprints.add(fingerprint)
        inputs = list(_review_units(q))
        if exclusions is not None and any(exclusions.overlaps(b) for _, b, _ in inputs):
            excluded_questions += 1
            excluded_units += len(inputs)
            continue
        model_context = narrative and llm is not None and not case_passage(q)
        if narrative and (
            (not case_passage(q) and not model_context)
            or task(q["stem"])
            or is_order_stem(q["stem"])
        ):
            if llm is not None:
                extraction["filtered"] += len(inputs)
            if bank is not None:
                authority["context_review"] += len(inputs)
                if align:
                    aligned["context_review"] += len(inputs)
                if authority_trace:
                    for uid, body, _ in inputs:
                        trace.append(
                            bank.trace(uid, "context_review", bank.search(passage + " " + body, 3))
                        )
            if diagnose:
                for index, (_, body, _) in enumerate(inputs):
                    frame = dict(hold="case_context", alignment=dict(reason="context_review"))
                    coverage.review(bank, body, frame, [], expand)
                    audits.add(
                        coverage.finish(frame, None),
                        trace[index - len(inputs)] if authority_trace else None,
                    )
            report["questions"] += 1
            report["units"] += len(inputs)
            holds["case_context"] += len(inputs)
            statuses["case_context"] += 1
            if nli is not None:
                checks["skipped"] += len(inputs)
            predictions.append([n, None, [None] * len(inputs)])
            continue
        reviewed = []
        if model_context:
            # Preserve a previously unsupported passage. Never score its options in isolation.
            stream = (
                (uid, body, origin, *analyze(body, year, passage=passage))
                for uid, body, origin in inputs
            )
        else:
            stream = analyze_units(q, inputs, retriever=retriever)
        for uid, body, origin, frame, hits in stream:
            if llm is not None:
                context = passage if narrative else ""
                if task(q["stem"]) or is_order_stem(q["stem"]) or not eligible(body, context):
                    extraction["filtered"] += 1
                else:
                    hits = assess(
                        body, context, year, retriever or local_index(None), llm, frame, hits
                    )
                    extraction[frame["llm"]["reason"]] += 1
            if bank is not None:
                hits = bank.review(
                    body,
                    frame,
                    hits,
                    context=passage if narrative else "",
                    allow=not task(q["stem"]) and not is_order_stem(q["stem"]),
                )
                item = frame["authority"]
                authority[item["reason"]] += 1
                if authority_trace:
                    trace.append(bank.trace(uid, item["reason"], item["candidates"]))
                if align:
                    hits = requirements.review(
                        bank,
                        body,
                        frame,
                        hits,
                        context=passage if narrative else "",
                        allow=not task(q["stem"]) and not is_order_stem(q["stem"]),
                    )
                    if diagnose:
                        hits = coverage.review(bank, body, frame, hits, expand)
                    if discover:
                        hits = issues.review(bank, body, frame, hits)
                    if precedents is not None and not hits:
                        hits = precedents.review(
                            body, frame, hits, passage=passage if narrative else ""
                        )
                    if application is not None and not hits:
                        hits = application.review(
                            body, frame, hits, passage=passage if narrative else ""
                        )
                    if generalizer is not None and not hits:
                        hits = generalizer.review(
                            body, frame, hits, passage=passage if narrative else ""
                        )
                    if reviewer is not None and not hits:
                        hits = reviewer.review(
                            body,
                            frame,
                            hits,
                            passage=passage if narrative else "",
                            statement_stem=q["stem"] if scoped_statement(q) else "",
                        )
                    aligned[frame["alignment"]["reason"]] += 1
                    if authority_trace:
                        trace[-1]["alignment"] = requirements.trace(frame["alignment"])
            if nli is not None:
                result, hits = entailment.review(body, year, frame, hits, nli)
                if result["checked"]:
                    checks[result["basis"]] += 1
                    if result.get("veto"):
                        frame["hold"] = "nli_review"
                elif result.get("candidate"):
                    checks["retrieved_" + str(result["candidate"]["model"]["label"])] += 1
                else:
                    checks["skipped"] += 1
            status, truth = conclusion(hits, frame["hold"] == "fragment")
            if diagnose:
                audits.add(coverage.finish(frame, truth), trace[-1] if authority_trace else None)
            promoted = frame.get("reviewed")
            if promoted:
                promotions["checked"] += 1
                promotions["resolved"] += truth is not None
                promotions["vetoed"] += bool(promoted["proofs"]) and truth is None
                if authority_trace:
                    trace[-1]["reviewed"] = promoted
            proposal = frame.get("case_llm")
            if proposal:
                generalized["eligible"] += 1
                generalized["called"] += proposal["called"]
                generalized["selected"] += "id" in proposal
                generalized["resolved"] += truth is not None and promoted is None
                generalized["vetoed"] += "relation" in proposal and truth is None
                general_reasons[proposal["reason"]] += 1
                if authority_trace:
                    trace[-1]["case_llm"] = proposal
            mapping = frame.get("application")
            if mapping:
                applied["protected"] += mapping["reason"] == "protected_hold"
                applied["checked"] += mapping["reason"] != "protected_hold"
                applied["resolved"] += truth is not None and proposal is None and promoted is None
                applied["vetoed"] += bool(mapping["proofs"]) and truth is None
                if authority_trace:
                    trace[-1]["application"] = mapping
            case = frame.get("precedent")
            if case:
                cases["searched"] += 1
                cases["resolved"] += truth is not None and mapping is None
                cases["candidates"] += bool(case["candidates"])
                cases["fact_matches"] += any(c["fact"] for c in case["candidates"])
                if authority_trace:
                    trace[-1]["precedent"] = case
            if discover and (route := frame.get("discovery")):
                discovery["searched"] += 1
                discovery["resolved"] += truth is not None and case is None
                discovery["combined"] += (
                    truth is not None
                    and len({ref for p in route["proofs"] for ref in p["sources"]}) > 1
                )
                discovery["retries"] += route["retry"]
                if authority_trace:
                    trace[-1]["discovery"] = route
            if align and authority_trace:
                trace[-1].update(truth=truth, method=frame.get("method"), hold=frame["hold"])
            report["units"] += 1
            report["proposed"] += truth is not None
            report["suggested_only"] += truth is None and bool(frame.get("suggestions"))
            shape = frame["structure"]
            for field in ("actor", "modality", "has_condition", "compound"):
                signals[field] += bool(shape[field])
            if truth is None:
                holds[frame.get("hold") or status] += 1
            else:
                methods[frame["method"] or "other"] += 1
            reviewed.append(dict(status=status, origin=origin, truth=truth, proposition=frame))
        prediction, status = (decide_reviewed if reviewed_rules else decide)(q, reviewed)
        report["questions"] += 1
        report["answered"] += prediction is not None
        statuses[status] += 1
        predictions.append([n, prediction, [x["truth"] for x in reviewed]])
    if not report["questions"] and not excluded_questions:
        raise ValueError("empty probe")
    if on_frozen is not None:
        # Only completed option decisions, no texts, labels or mutable references.
        on_frozen(tuple((n, choice) for n, choice, _ in predictions if choice is not None))
    return dict(
        **report,
        **(
            {"case_llm": dict(generalized, reasons=dict(general_reasons))}
            if case_llm is not None
            else {}
        ),
        **({"reviewed": dict(promotions)} if reviewed_rules else {}),
        **({"application": dict(applied)} if apply_cases else {}),
        **({"precedents": dict(cases)} if precedents is not None else {}),
        **({"discovery": dict(discovery)} if discover else {}),
        **({"diagnostics": audits.report()} if diagnose else {}),
        **({"alignment_review": dict(aligned)} if align else {}),
        **({"authority_trace": trace} if authority_trace else {}),
        **({"authority_review": dict(authority)} if bank is not None else {}),
        **({"llm_review": dict(extraction)} if llm is not None else {}),
        **({"model_review": dict(checks)} if nli is not None else {}),
        statuses=dict(statuses),
        review_required=True,
        methods=dict(methods),
        holds=dict(holds),
        detected=dict(signals),
        excluded_questions=excluded_questions,
        excluded_units=excluded_units,
        cohort_digest=digest([year, rows]),
        prediction_digest=digest(predictions),
        backend=(
            "hybrid" if retriever is not None and retriever.encoder is not None else "concept_tfidf"
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    test = modes.add_parser("probe", help="Check coverage on unlabelled questions")
    test.add_argument("path", type=Path)
    test.add_argument(
        "--raw-paper", action="store_true", help="Read a supported pdftotext -raw paper"
    )
    test.add_argument(
        "--authority-trace",
        action="store_true",
        help="Return unit IDs, holds and ranked sources without question texts",
    )
    test.add_argument("--exclude-export", type=Path, help="Exclude development overlaps by unit")
    test.add_argument("--model-dir", type=Path)
    test.add_argument("--year", required=True, type=int, choices=range(2011, 2027), metavar="YEAR")
    kb = modes.add_parser("knowledge", help="List reusable norms and their authorities")
    kb.add_argument("--reference")
    modes.add_parser("search-audit", help="Measure top-k retrieval without examples").add_argument(
        "--model-dir", type=Path
    )
    search = modes.add_parser("search", help="Rank possible authorities without assigning truth")
    search.add_argument("text")
    search.add_argument("--limit", type=int, default=5)
    search.add_argument("--year", type=int, choices=range(2011, 2027), metavar="YEAR")
    search.add_argument("--model-dir", type=Path, help="Optional local Sentence Transformer")
    search.add_argument("--stem")
    single = modes.add_parser("analyze", help="Review one Korean criminal procedure claim")
    single.add_argument("text")
    single.add_argument("--passage", help="Shared case facts, separate from the claim")
    single.add_argument("--model-dir", type=Path)
    single.add_argument("--stem", help="Special question asking about a specific property")
    single.add_argument("--year", type=int, choices=range(2011, 2027), metavar="YEAR")
    kb.add_argument("--year", type=int, choices=range(2011, 2027), metavar="YEAR")
    for command in (kb, search, single, test):
        command.add_argument(
            "--pending-dir", type=Path, help="Include linked judgments as review candidates only"
        )
        command.add_argument(
            "--authorities", type=Path, help="Verified local statute and holding cache"
        )
        command.add_argument(
            "--precedents", type=Path, help="Verified case files. Enables --discover."
        )
    for command in (single, test, search):
        command.add_argument(
            "--discover",
            action="store_true",
            help="Route by issue and combine verified evidence with --authorities",
        )
    for command in (single, test):
        command.add_argument(
            "--supplement",
            type=Path,
            help="Separate reviewed case cache. Enables --reviewed-rules",
        )
        command.add_argument(
            "--reviewed-rules",
            action="store_true",
            help="Check reviewed propositions after case application",
        )
        command.add_argument(
            "--case-llm-dir",
            type=Path,
            help="Use a pinned local model to align precedent frames after --apply-cases",
        )
        command.add_argument(
            "--apply-cases",
            action="store_true",
            help="Compare scoped facts and effects using --precedents",
        )
        command.add_argument(
            "--align", action="store_true", help="Compare requirements using verified --authorities"
        )
        command.add_argument(
            "--diagnose",
            action="store_true",
            help="Classify holds without changing --align decisions",
        )
        command.add_argument(
            "--expand",
            action="store_true",
            help="Diagnose and retry eligible holds with verified sources",
        )
        command.add_argument(
            "--llm-dir",
            type=Path,
            help="Extract and verify evidence with the pinned local Qwen model",
        )
    pairs = modes.add_parser("nli", help="Compare a supplied premise to a hypothesis in that order")
    pairs.add_argument("premise")
    pairs.add_argument("hypothesis")
    experiment = modes.add_parser(
        "nli-audit", help="Measure directional inference on authored pairs"
    )
    for command in (pairs, experiment, single, test):
        command.add_argument("--nli-dir", type=Path, help="Local KLUE NLI model for cross-checking")
    freeze = modes.add_parser("freeze")
    freeze.add_argument("questions", type=Path)
    freeze.add_argument("concepts", type=Path)
    freeze.add_argument("snapshot", type=Path)
    freeze.add_argument("--notes", type=Path)
    for name in ("score", "impact"):
        command = modes.add_parser(name)
        command.add_argument("snapshot", type=Path)
        command.add_argument("--digest", required=True)
        if name == "score":
            command.add_argument("database", type=Path)
        else:
            command.add_argument("references", nargs="+")
    args = parser.parse_args()
    try:
        if getattr(args, "pending_dir", None) and not args.authorities:
            parser.error("--pending-dir requires --authorities")
        bank = (
            authority_index(args.authorities, args.year, args.pending_dir)
            if getattr(args, "authorities", None)
            else None
        )
        precedents = None
        if getattr(args, "precedents", None):
            if bank is None:
                parser.error("--precedents requires --authorities")
            args.discover = True
            precedents = PrecedentIndex(load_cases(args.precedents), args.year)
        case_dir = getattr(args, "case_llm_dir", None)
        supplement = None
        if getattr(args, "supplement", None):
            args.reviewed_rules = True
            supplement = load_cases(args.supplement, supplement=True)
        if getattr(args, "reviewed_rules", False):
            args.apply_cases = True
        if case_dir:
            if precedents is None:
                parser.error("--case-llm-dir requires --precedents")
            args.apply_cases = True
        if getattr(args, "apply_cases", False) and precedents is None:
            parser.error("--apply-cases requires --precedents")
        if getattr(args, "discover", False) and bank is None:
            parser.error("--discover requires --authorities")
        if args.mode in {"analyze", "probe"}:
            args.expand = args.expand or args.discover
            args.diagnose = args.diagnose or args.expand
            args.align = args.align or args.diagnose
        if getattr(args, "align", False) and bank is None:
            parser.error("--align requires --authorities")
        llm = LocalSelector(args.llm_dir) if getattr(args, "llm_dir", None) else None
        case_llm = None
        if case_dir:
            case_llm = llm if case_dir == args.llm_dir else LocalSelector(case_dir)
        nli = KoreanNLI(args.nli_dir) if getattr(args, "nli_dir", None) else None
        if args.mode in {"nli", "nli-audit"}:
            report = (
                entailment.judge(args.premise, args.hypothesis, nli)
                if args.mode == "nli"
                else nli_audit(nli)
            )
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return
        if args.mode == "probe":
            data = args.path.read_text(encoding="utf-8")
            rows = parse_paper(data, args.year) if args.raw_paper else json.loads(data)
            print(
                json.dumps(
                    probe(
                        rows,
                        args.year,
                        retriever=local_index(args.model_dir),
                        nli=nli,
                        llm=llm,
                        bank=bank,
                        align=args.align,
                        diagnose=args.diagnose,
                        expand=args.expand,
                        discover=args.discover,
                        precedents=precedents,
                        apply_cases=args.apply_cases,
                        case_llm=case_llm,
                        reviewed_rules=args.reviewed_rules,
                        supplement=supplement,
                        authority_trace=args.authority_trace,
                        raw_paper=args.raw_paper,
                        exclusions=Exclusions(args.exclude_export) if args.exclude_export else None,
                    ),
                    sort_keys=True,
                )
            )
            return
        if args.mode == "search-audit":
            print(json.dumps(retrieval_audit(args.model_dir), sort_keys=True))
            return
        if args.mode == "knowledge":
            result = catalog(args.reference)
            if bank is not None:
                result = dict(
                    authorities=bank.summary(), legacy=result if args.reference else result["count"]
                )
                if precedents is not None:
                    result["precedents"] = precedents.knowledge(args.reference)
                if args.reference:
                    result["units"] = [
                        u.describe(0, "")
                        for u in bank.units.values()
                        if args.reference in (u.ref, u.key)
                    ]
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if args.mode in {"search", "analyze"}:
            spec = task(args.stem) if args.stem is not None else None
            if args.stem is not None and not spec:
                parser.error("unsupported special question")
            if args.mode == "search":
                ranker = local_index(args.model_dir)
                result = dict(
                    backend="hybrid" if args.model_dir else "concept_tfidf",
                    review_required=True,
                    candidates=ranker.search(
                        args.text, args.year, args.limit, spec.scope if spec else None
                    ),
                )
                if bank is not None:
                    result["authorities"] = bank.search(args.text, args.limit)
                    if args.discover:
                        route = issues.discover(bank, args.text, args.limit)
                        if precedents is not None:
                            result["precedents"] = precedents.search(args.text, args.limit)
                        result["discovery"] = route.report
                        result["discovered_sources"] = [evidence(u) for u in route.ranked]
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return
            ranker = local_index(args.model_dir)
            frame, hits = analyze(
                args.text,
                args.year,
                scope=spec.scope if spec else "general",
                retriever=ranker,
                passage=args.passage,
            )
            frame["structure"] = extract(args.text, spans=True)
            if llm is not None:
                if spec:
                    parser.error("LLM extraction supports ordinary claims only")
                hits = assess(args.text, args.passage, args.year, ranker, llm, frame, hits)
            if bank is not None:
                hits = bank.review(
                    args.text, frame, hits, context=args.passage or "", allow=not spec
                )
            if args.align:
                hits = requirements.review(
                    bank, args.text, frame, hits, context=args.passage or "", allow=not spec
                )
            if args.diagnose:
                hits = coverage.review(bank, args.text, frame, hits, args.expand)
            if args.discover:
                hits = issues.review(bank, args.text, frame, hits)
            if precedents is not None:
                hits = precedents.review(
                    args.text, frame, hits, detail=True, passage=args.passage or ""
                )
            if args.apply_cases and not hits:
                hits = CaseApplication(precedents).review(
                    args.text, frame, hits, detail=True, passage=args.passage or ""
                )
            if case_llm is not None and not hits:
                hits = CaseGeneralizer(precedents, case_llm).review(
                    args.text, frame, hits, detail=True, passage=args.passage or ""
                )
            if args.reviewed_rules and not hits:
                hits = Review(bank, precedents, supplement=supplement).review(
                    args.text, frame, hits, passage=args.passage or "", detail=True
                )
            if nli is not None:
                check, hits = entailment.review(args.text, args.year, frame, hits, nli)
                frame["nli_review"] = check
                if check.get("veto"):
                    frame["hold"] = "nli_review"
            if not hits and frame.get("suggestions"):
                frame["suggestions"] = ranker.search(args.text, args.year, 3, "general")
            status, truth = conclusion(hits, frame["hold"] == "fragment")
            if args.diagnose:
                coverage.finish(frame, truth)
                if "discovery" in frame:
                    frame["discovery"]["outcome"] = (
                        "held" if truth is None or "precedent" in frame else "resolved"
                    )
                if "precedent" in frame:
                    frame["precedent"]["outcome"] = (
                        "held" if truth is None or "application" in frame else "resolved"
                    )
                if "application" in frame:
                    frame["application"]["outcome"] = (
                        "held"
                        if truth is None or "case_llm" in frame or "reviewed" in frame
                        else "resolved"
                    )
                if "case_llm" in frame:
                    frame["case_llm"]["outcome"] = (
                        "held" if truth is None or "reviewed" in frame else "resolved"
                    )
                if "reviewed" in frame:
                    frame["reviewed"]["outcome"] = "held" if truth is None else "resolved"
            result = dict(
                backend="hybrid" if args.model_dir else "concept_tfidf",
                proposition=frame,
                arguments=hits,
                status=status,
                truth=truth,
                year=args.year,
                review_required=True,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if args.mode == "freeze":
            notes = json.loads(args.notes.read_text(encoding="utf-8")) if args.notes else None
            batch = predict(records(args.questions), records(args.concepts), notes)
            with args.snapshot.open("x", encoding="utf-8") as target:
                json.dump(batch, target, sort_keys=True, ensure_ascii=False)
            print(digest(batch))
            return
        batch = json.loads(args.snapshot.read_text(encoding="utf-8"))
        if digest(batch) != args.digest:
            raise ValueError("snapshot digest mismatch")
        result = (
            grade(batch, args.database) if args.mode == "score" else impact(batch, args.references)
        )
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OSError,
        sqlite3.Error,
    ) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
