"""Answer-free prediction on a Legal Choices export. No access to the exam keys."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
import re

from .integrated_choices import audit, _review_units, SUBJECT
from .exam_propositions import analyze_units, is_order_stem

from .exam_conditions import UNAVAILABLE, scoped_statement
from .exam_semantic import select, task
from .exam_subsumption import complete_case, case_passage
from .exam_llm import VERSION as EXTRACTION

SCHEMA = "law_rag.exam_predictions.v7"


def digest(data):
    return sha256(
        json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def source_digest(q):
    return digest([q["stem"], q["passage"], q["extra"], q["options"], q["units"]])


def decide(q, units):
    """No guessing from an issue cue or from the absence of evidence."""
    options = q["options"]
    positions = [o["position"] for o in options]
    if (
        len(options) not in (4, 5)
        or any(type(p) is not int for p in positions)
        or positions != list(range(1, len(options) + 1))
        or any(not o["body"].strip() for o in options)
    ):
        raise ValueError("invalid options")
    if any(u["status"] == "fragment" for u in units):
        return None, "fragment"
    if any(u["status"] == "conflict" for u in units):
        return None, "conflict"
    if any(
        u.get("proposition", {}).get("method")
        in {"llm_binding", "authority_binding", "requirement_alignment"}
        or u.get("proposition", {}).get("hold")
        in {"llm_conflict", "authority_conflict", "alignment_conflict"}
        for u in units
    ) and any(u["truth"] is None for u in units):
        return None, "incomplete_projection"
    stem = re.sub(r"\s+", "", q["stem"]).split("?")[0]
    if spec := task(q["stem"]):
        return select(spec, q, units)
    if is_order_stem(q["stem"]):
        if len(units) != len(options) or any(u["truth"] is None for u in units):
            return None, "incomplete_order"
        stem = "옳은것은"
    # A comparative stem requires a finding for every option.
    relative = re.search(r"가장(적절한|적절하지않은)것은$", stem)
    if relative:
        if any(u["truth"] is None for u in units):
            return None, "incomplete_comparison"
        stem = "옳은것은" if relative[1] == "적절한" else "옳지않은것은"
    target = re.search(r"(옳은|옳지않은)(것은|것만?을모두고(?:른것은|르면))$", stem)
    if not target:
        return None, "unsupported_stem"
    wanted = target[1] == "옳은"
    if target[2] == "것은":
        projected = all(
            u.get("proposition", {}).get("case", {}).get("version") == EXTRACTION for u in units
        )
        if (
            (q["passage"].strip() and not ((case_passage(q) or projected) and complete_case(units)))
            or q["extra"].strip()
            or any(u["kind"] != "option" for u in q["units"])
        ):
            return None, "context_review"
        if len(units) != len(options) or any(
            u["label"] != str(o["position"]) or u["body"] != o["body"]
            for u, o in zip(q["units"], options)
        ):
            raise ValueError("option and unit mismatch")
        matches = [o["position"] for o, u in zip(options, units) if u["truth"] is wanted]
    else:
        labels = [u["label"] for u in q["units"]]
        if (
            any(u["kind"] != "statement" for u in q["units"])
            or len(set(labels)) != len(labels)
            or len(labels) != len(units)
            or not all(re.fullmatch("[ㄱ-ㅎ]", k) for k in labels)
        ):
            return None, "combination_review"
        sets = []
        for o in options:
            if not re.fullmatch(r"\s*[ㄱ-ㅎ](?:\s*,\s*[ㄱ-ㅎ])*\s*", o["body"]):
                return None, "combination_review"
            marks = re.findall("[ㄱ-ㅎ]", o["body"])
            if len(set(marks)) != len(marks) or not set(marks) <= set(labels) or set(marks) in sets:
                return None, "combination_review"
            sets.append(set(marks))
        if any(u["truth"] is None for u in units):
            return None, "incomplete_combination"
        chosen = {k for k, u in zip(labels, units) if u["truth"] is wanted}
        matches = [n for n, s in enumerate(sets, 1) if s == chosen]
    if len(matches) == 1:
        return matches[0], "candidate"
    return None, "multiple_candidates" if matches else "insufficient_evidence"


def conclusion(hits, fragment=False):
    if fragment:
        return "fragment", None
    values = {h["truth"] for h in hits}
    if not values:
        return "unknown", None
    if len(values) > 1:
        return "conflict", None
    return "proposed", values.pop()


def predict(questions, concepts, notes=None):
    questions = list(questions)
    concepts = list(concepts)
    # Accept the retrieval projection, never a CBT answer or a reviewer conclusion.
    forbidden = {"answer", "key", "original_keys", "truth", "correct", "proposed_answer"}
    for q in questions:
        if q.get("review", "unreviewed") != "unreviewed" or any(
            forbidden.intersection(x) for x in (q, q["paper"], *q["units"], *q["options"])
        ):
            raise ValueError("answer-bearing question export")
    if any(forbidden.intersection(c) for c in concepts):
        raise ValueError("answer-bearing concept export")
    audit_result = audit(questions, concepts)
    release = audit_result["release"]
    by_id = {q["question_id"]: q for q in questions if q["paper"]["subject"] == SUBJECT}
    extra = {}
    if notes is not None:
        if notes["release"] != release or not notes["claims"]:
            raise ValueError("invalid annotation set")
        for entry in notes["claims"]:
            uid = entry["unit_id"]
            if (
                uid in extra
                or type(entry["truth"]) is not bool
                or not entry["reason"].strip()
                or not isinstance(entry["references"], list)
                or not entry["references"]
                or any(not isinstance(r, str) or not r.strip() for r in entry["references"])
            ):
                raise ValueError("invalid annotated claim")
            extra[uid] = entry
    held = {h["question_id"]: h["reason"] for h in audit_result["held"]}
    grouped = defaultdict(list)
    for row in audit_result["rows"]:
        grouped[row["question_id"]].append(row)
    output = []
    for qid in sorted(set(held) | set(grouped)):
        q = by_id.get(qid)
        item = dict(
            question_id=qid,
            prediction=None,
            units=[],
            review_required=True,
            year=q["paper"]["year"] if q else None,
            source_digest=source_digest(q) if q else None,
        )
        output.append(item)
        if qid in held:
            item["status"] = held[qid]
            continue
        for row, (uid, body, origin, frame, hits) in zip(
            grouped[qid], analyze_units(q, _review_units(q)), strict=True
        ):
            fragment = len(re.sub(r"\s+", "", body)) < 2

            if uid in extra:
                note = extra.pop(uid)
                if fragment or note["source_digest"] != item["source_digest"]:
                    raise ValueError("annotation source mismatch")
                hits.append(
                    dict(rule="assisted", **{k: note[k] for k in ("truth", "references", "reason")})
                )
            status, truth = conclusion(hits, fragment)
            item["units"].append(
                dict(
                    unit_id=uid,
                    proposition=frame,
                    origin=origin,
                    truth=truth,
                    status=status,
                    arguments=hits,
                    candidate_refs=sorted(row["reference_modules"]),
                    modules=row["order"],
                )
            )
        item["prediction"], item["status"] = decide(q, item["units"])
    if extra:
        raise ValueError("unmatched annotations")
    return dict(
        schema=SCHEMA,
        release=release,
        mode="assisted" if notes else "rules",
        review_required=True,
        questions=output,
    )


def impact(batch, changed):
    """Reverse index of references. A hit requests review and never edits the snapshot."""
    if not changed or any(not v.strip() for v in changed):
        raise ValueError("expected reference IDs")
    result = []
    for item in batch["questions"]:
        for u in item["units"]:
            cited = {r for h in u["arguments"] for r in h["references"]}
            hits = sorted(cited.intersection(changed))
            candidates = sorted(set(u["candidate_refs"]).intersection(changed) - cited)
            if hits or candidates:
                result.append(
                    dict(
                        question_id=item["question_id"],
                        unit_id=u["unit_id"],
                        cited=hits,
                        candidates=candidates,
                        review_required=True,
                    )
                )
    return result


def summarize(rows, keys):
    counts = Counter()
    units = Counter()
    errors = []
    for item in rows:
        qid = item["question_id"]
        units.update(u["status"] for u in item["units"])
        if item["status"] == "source_review":
            counts["source_review"] += 1
        elif qid not in keys:
            counts["key_review"] += 1
        elif item["prediction"] is None:
            counts[item["status"]] += 1
        elif keys[qid] == item["prediction"]:
            counts["correct"] += 1
        else:
            counts["incorrect"] += 1
            errors.append(qid)
    n = len(rows)
    answered = counts["correct"] + counts["incorrect"]
    return dict(
        total=n,
        answered=answered,
        held=n - answered,
        correct=counts["correct"],
        incorrect=counts["incorrect"],
        errors=errors,
        status=dict(counts),
        units=dict(units),
        coverage=answered / n if n else None,
        accuracy=counts["correct"] / answered if answered else None,
        correct_over_total=counts["correct"] / n if n else None,
    )


def decide_reviewed(q, units):
    """Second pass for a single-key exam. Never infer or overwrite an option truth."""
    if scoped_statement(q):
        if any(
            u["truth"] is not None
            and u.get("proposition", {}).get("reviewed", {}).get("condition") != UNAVAILABLE
            for u in units
        ):
            return None, "context_review"
        q = dict(q, stem="옳은 것만을 모두 고르면?")
    initial = decide(q, units)
    if initial[0] is not None or initial[1] not in {
        "incomplete_projection",
        "incomplete_comparison",
        "incomplete_combination",
        "insufficient_evidence",
    }:
        return initial
    if q["extra"].strip() or task(q["stem"]) or is_order_stem(q["stem"]):
        return initial
    known = {}
    if len(q["units"]) != len(units):
        return initial
    for i, u in enumerate(units):
        frame = u.get("proposition", {})
        if u["truth"] is None:
            if (
                u["status"] != "unknown"
                or frame.get("hold") != "no_rule"
                or frame.get("reviewed", {}).get("reason") != "no_scope"
            ):
                return initial
        elif (
            u["status"] == "proposed"
            and type(u["truth"]) is bool
            and frame.get("method")
            and not frame.get("hold")
        ):
            known[i] = u["truth"]
        else:
            return initial
    if len(known) < 2 or len(known) == len(units):
        return initial
    stem = re.sub(r"\s+", "", q["stem"])
    opts = q["options"]
    if m := re.search(r"(옳은|옳지않은|가장적절한|가장적절하지않은)것은\?$", stem):
        if (
            q["passage"].strip()
            or len(opts) != len(units)
            or any(
                a["kind"] != "option" or a["label"] != str(o["position"]) or a["body"] != o["body"]
                for a, o in zip(q["units"], opts, strict=True)
            )
        ):
            return initial
        positive = m[1] in {"옳은", "가장적절한"}
        matches = [i for i, v in known.items() if v is positive]
        unknown = set(range(len(opts))) - known.keys()
        if len(matches) == 1 and not m[1].startswith("가장"):
            return matches[0] + 1, "single_key_witness"
        if not matches and len(unknown) == 1:
            return unknown.pop() + 1, "single_key_elimination"
        return initial
    m = re.search(r"(옳은|옳지않은)것만을모두고(?:르면|른것은)\?$", stem)
    if not m or any(a["kind"] != "statement" for a in q["units"]):
        return initial
    labels = [a["label"] for a in q["units"]]
    if len(set(labels)) != len(labels) or not all(re.fullmatch("[ㄱ-ㅎ]", k) for k in labels):
        return initial
    seen = set()
    feasible = []
    for o in opts:
        if not re.fullmatch(r"\s*[ㄱ-ㅎ](?:\s*,\s*[ㄱ-ㅎ])*\s*", o["body"]):
            return initial
        marks = re.findall("[ㄱ-ㅎ]", o["body"])
        group = frozenset(marks)
        if group in seen or len(group) != len(marks) or not group.issubset(labels):
            return initial
        seen.add(group)
        if all((labels[i] in group) == (value == (m[1] == "옳은")) for i, value in known.items()):
            feasible.append(o["position"])
    return (feasible[0], "combination_elimination") if len(feasible) == 1 else initial
