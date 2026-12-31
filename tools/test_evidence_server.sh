#!/usr/bin/env bash
# Run from a Git checkout. Only the requested commit's tracked files enter the test tree.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"
rev=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
printf 'Testing Legal Reasoning %s\n' "$rev"
scratch=$(mktemp -d "$HOME/.law-rag-test.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir "$scratch/src"
git archive "$rev" | tar -xf - -C "$scratch/src"
cd "$scratch/src"
unset PYTHONPATH PYTHONHOME PYTEST_ADDOPTS PYTEST_PLUGINS
export LAW_RAG_ENV_FILE=/dev/null LAW_RAG_LLM_PROVIDER=deterministic
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONNOUSERSITE=1
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else "Python 3.10+ required")'
python3 -m venv "$scratch/venv"
py="$scratch/venv/bin/python"
"$py" -m pip --disable-pip-version-check install -q 'pytest>=8,<10' 'python-dotenv>=1,<2'
"$py" -m pytest -q -rs tests/test_legal_reasoning_schema.py tests/test_hearsay*.py \
    tests/test_exclusion.py tests/test_confession.py tests/test_agreement.py \
    tests/test_search_seizure.py tests/test_integrated_evidence.py tests/test_custody.py tests/test_investigation.py tests/test_prosecution.py tests/test_judgment.py tests/test_trial.py tests/test_appeal.py tests/test_special.py tests/test_court.py tests/test_procedure.py tests/test_principles.py tests/test_exam_evaluation.py tests/test_exam_propositions.py tests/test_exam_knowledge.py tests/test_exam_semantic.py tests/test_exam_search.py tests/test_exam_structure.py tests/test_exam_entailment.py tests/test_exam_subsumption.py tests/test_exam_llm.py tests/test_exam_authorities.py tests/test_exam_requirements.py tests/test_exam_coverage.py tests/test_exam_discovery.py tests/test_exam_precedents.py tests/test_exam_case_application.py tests/test_exam_case_llm.py tests/test_exam_reviewed.py tests/test_exam_transfer.py tests/test_exam_autonomous.py tests/test_exam_live.py tests/test_exam_compare.py tests/test_exam_retrieval.py tests/test_exam_hybrid.py tests/test_exam_reasoning.py tests/test_exam_contribution.py tests/test_exam_application.py tests/test_exam_generalization.py tests/test_exam_doctrine.py tests/test_exam_readiness.py tests/test_exam_transfer162.py tests/test_exam_authorities170.py tests/test_exam_proof175.py tests/test_exam_isolation177.py tests/test_exam_rebuttal181.py tests/test_exam_rules186.py tests/test_exam_integration190.py tests/test_exam_doctrine194.py tests/test_exam_inference204.py tests/test_exam_logic210.py tests/test_exam_ratio215.py

for name in integrated_evidence custody_interview investigation emergency_blood prosecution nonreferral limitation prior_summary trial cross_examination simplified appeal objection_order quasi_appeal retrial extraordinary summary_order immediate_trial court_priority judge_recusal codefendant identity procedural_defect summary_service warrant_clock decision_reasons cost_compensation circumstantial silence_review public_trial property_return surrender; do
    "$py" -m tools.review_integrated_evidence assess \
        "examples/legal_reasoning/$name.json" --graph > "$scratch/$name.json"
done
"$py" - "$scratch" <<'PY'
import json
import sys
from pathlib import Path

from law_rag.reasoning.legal_schema import LegalReasoningSchema


def validated(name):
    path = Path(sys.argv[1]) / (name + ".json")
    graph = LegalReasoningSchema.from_dict(json.loads(path.read_text(encoding="utf-8")))
    graph.validate()
    result = graph.metadata
    if result["admissibility"] is not None or result["review_required"] is not True:
        raise SystemExit("Expected review-only output for " + name)
    return result


report = validated("integrated_evidence")
if report["holds"] or report["stages"]["corroboration"]["route"] != "combined_weight_review":
    raise SystemExit("Unexpected evidence review result")
print("Review path:", " -> ".join(report["order"]))

review = validated("custody_interview")
if (review["stages"]["detention"]["timing"]["counted_seconds"] != 172800
        or review["holds"] != ["interview.procedure_risk", "exclusion.exclusion_review"]
        or review["stages"]["corroboration"]["route"] != "deferred"):
    raise SystemExit("Unexpected custody review result")
print("Custody path:", " -> ".join(review["order"]), "(deferred)")

encounter = validated("investigation")
findings = encounter["stages"]["investigation"]["findings"]
if (findings["custody"] != "possible_arrest" or findings["status"] != "suspect"
        or encounter["stages"]["interview"]["route"] != "criteria_review"
        or encounter["holds"] != ["investigation.procedure_risk", "arrest.needs_facts", "exclusion.needs_facts"]
        or encounter["stages"]["corroboration"]["route"] != "deferred"):
    raise SystemExit("Unexpected investigation review result")
print("Investigation path:", " -> ".join(encounter["order"]), "(deferred)")

blood = validated("emergency_blood")
if (blood["stages"]["search"]["classification"] != "crime_scene"
        or blood["holds"] != ["search.procedure_risk", "exclusion.exclusion_review"]):
    raise SystemExit("Unexpected emergency blood review result")
print("Emergency blood:", ", ".join(blood["holds"]))

case = validated("prosecution")
if (case["holds"] != ["amendment.identity_review"]
        or case["order"] != ["complaint", "police", "disposition", "petition", "charge", "amendment"]
        or case["stages"]["petition"]["periods"]["filing"]["weekend_adjusted"] != "2026-11-16"):
    raise SystemExit("Unexpected prosecution review result")
print("Prosecution path:", " -> ".join(case["order"]), "(identity_review)")

objection = validated("nonreferral")
if (objection["holds"] != ["police.needs_facts"]
        or objection["stages"]["police"]["findings"]["objector"] != "accuser"):
    raise SystemExit("Unexpected nonreferral review result")
print("Nonreferral:", ", ".join(objection["holds"]))

timing = validated("limitation")
clock = timing["stages"]["limitation"]["periods"]["ordinary"]
grounds = timing["stages"]["ruling"]["findings"]["candidates"]
if (timing["holds"] != ["limitation.expiry_review", "ruling.menso_review"]
        or clock["suspended_days"] != 12 or clock["last_day"] != "2026-12-16"
        or [(g["article"], g["number"]) for g in grounds] != [("326", 3)]):
    raise SystemExit("Unexpected limitation or disposition review result")
print("Limitation:", clock["last_day"], "(12 suspended days, menso_review)")

prior = validated("prior_summary")
if (prior["holds"] != ["prior.scope_review"] or not prior["follow_up"]
        or prior["stages"]["ruling"]["findings"]["candidates"]):
    raise SystemExit("Unexpected finality review result")
print("Prior summary:", ", ".join(prior["holds"]))

trial = validated("trial")
if (trial["holds"] != ["disclosure.application_restriction", "examination.procedure_risk"]
        or trial["stages"]["disclosure"]["findings"]["restricted_party"] != "prosecutor"
        or trial["stages"]["examination"]["risks"] != ["disclosure_order"]):
    raise SystemExit("Unexpected disclosure review result")
print("Trial:", ", ".join(trial["holds"]))

cross = validated("cross_examination")
if (cross["holds"] != ["witness.cross_review", "hearsay.not_met"]
        or "witness -> hearsay.cross" not in cross["links"]):
    raise SystemExit("Unexpected cross-examination review result")
print("Cross-examination:", ", ".join(cross["holds"]))

simple = validated("simplified")
if (simple["holds"] != ["confession.no_independent_support"]
        or simple["stages"]["agreement"]["route"] != "consent_candidate"
        or simple["stages"]["corroboration"]["route"] != "no_independent_support"):
    raise SystemExit("Unexpected simplified trial review result")
print("Simplified:", ", ".join(simple["holds"]))
appeal = validated("appeal")
filing = appeal["stages"]["appeal_filing"]["periods"]["period"]
if (appeal["holds"] != ["appeal_sentence.procedure_risk"]
        or "defense.mandatory -> appeal_brief" not in appeal["links"]
        or filing["end"] != "2026-11-09" or filing["court_receipt"] != "2026-11-11"
        or appeal["stages"]["appeal_brief"]["periods"]["reasons"]["nominal"] != "2026-12-07"
        or "98도2111" not in appeal["reference_modules"]):
    raise SystemExit("Unexpected appeal review")
print("Appeal:", ", ".join(appeal["holds"]))

order = validated("objection_order")
if (order["holds"] != ["ruling.dismissal_order_review", "appeal_challenge.procedure_risk"]
        or order["stages"]["appeal_challenge"]["risks"] != ["period"]):
    raise SystemExit("Unexpected immediate appeal review")
print("Immediate appeal:", ", ".join(order["holds"]))

quasi = validated("quasi_appeal")
if (quasi["holds"] or quasi["stages"]["appeal_challenge"]["periods"]
        or "417" not in quasi["reference_modules"] or "416" in quasi["reference_modules"]):
    raise SystemExit("Unexpected investigator quasi-appeal review")
print("Quasi-appeal: investigator (article 417)")
retrial = validated("retrial")
if (retrial["holds"] != ["rehearing.procedure_risk"]
        or "opening -> rehearing.opening_final" not in retrial["links"]
        or retrial["stages"]["retrial"]["findings"]["number"] != 5
        or retrial["stages"]["rehearing"]["risks"] != ["no_increase"]):
    raise SystemExit("Unexpected retrial result")
print("Retrial:", ", ".join(retrial["holds"]))

extra = validated("extraordinary")
effect = extra["stages"]["extraordinary"]["findings"]
if (extra["holds"] or effect["candidate"] != "retry_case"
        or not effect["affects_accused"] or "2018오2" not in extra["reference_modules"]):
    raise SystemExit("Unexpected extraordinary appeal result")
print("Extraordinary appeal:", effect["candidate"])

summary = validated("summary_order")
request = summary["stages"]["formal"]
if (summary["holds"] != ["appeal_sentence.procedure_risk"]
        or request["periods"]["period"]["end"] != "2026-11-11"
        or request["findings"]["original_effect"] != "lapsed"
        or summary["stages"]["appeal_sentence"]["risks"] != ["reasons_given"]):
    raise SystemExit("Unexpected summary order result")
print("Summary order:", request["findings"]["original_effect"])

immediate = validated("immediate_trial")
if (immediate["holds"] != ["confession.immediate_exception"]
        or immediate["stages"]["corroboration"]["route"] != "immediate_exception"
        or immediate["stages"]["immediate"]["findings"]["exceptions"] != ["310", "312(3)", "313"]):
    raise SystemExit("Unexpected immediate trial result")
print("Immediate trial:", ", ".join(immediate["holds"]))
priority = validated("court_priority")
if (priority["stages"]["ruling"]["findings"]["candidates"][0]["ground"] != "competing_courts"
        or "ruling.candidates -> appeal_challenge" not in priority["links"]):
    raise SystemExit("Unexpected court priority result")
motion = validated("judge_recusal")
if (motion["stages"]["appeal_challenge"]["findings"]["default_stay"] != "no_automatic_stay"
        or motion["stages"]["recusal"]["periods"]["proof"]["within_period"] is not False):
    raise SystemExit("Unexpected stay after recusal rejection")
witness = validated("codefendant")
if ("witness.warned -> codefendant.warned" not in witness["links"]
        or witness["stages"]["codefendant"]["risks"] != ["warned"]
        or "2024도163" not in witness["reference_modules"]):
    raise SystemExit("Unexpected co-defendant witness result")
identity = validated("identity")
if (identity["stages"]["accused"]["findings"]["charged"] != "impersonator"
        or "ruling" in identity["stages"]):
    raise SystemExit("Unexpected identity review")
print("Court: priority, recusal, co-defendant and identity verified")
defect = validated("procedural_defect")
if (defect["stages"]["act"]["route"] != "jury_defect_review"
        or defect["stages"]["minutes"]["findings"]["bar"] != "conviction_use"):
    raise SystemExit("Unexpected procedural defect review")
service = validated("summary_service")
if (service["stages"]["formal"]["periods"]["period"]["start"] != "2026-11-17"
        or "service -> formal.period.start" not in service["links"]):
    raise SystemExit("Unexpected service date")
clock = validated("warrant_clock")
if (clock["stages"]["duration"]["findings"]["excluded_seconds"] != 93600
        or clock["stages"]["detention"]["timing"]["counted_seconds"] != 172800):
    raise SystemExit("Unexpected arrest review interval")
judgment = validated("decision_reasons")
if (judgment["stages"]["appeal_filing"]["periods"]["period"]["start"] != "2026-12-10"
        or judgment["stages"]["adjudication"]["risks"] != ["answered"]
        or judgment["stages"]["appeal_filing"]["risks"] != ["period"]):
    raise SystemExit("Unexpected pronouncement or reasons")
costs = validated("cost_compensation")
periods = costs["stages"]["compensation"]["periods"]
if (periods["knowledge"]["nominal"] != "2029-10-19"
        or periods["finality"]["nominal"] != "2031-10-15"
        or "compensation -> appeal_challenge.express" not in costs["links"]):
    raise SystemExit("Unexpected cost reimbursement review")
print("Procedure: acts, service, custody clock, judgment and costs verified")
proof = validated("circumstantial")
if proof["holds"] or proof["order"][-3:] != ["corroboration", "proof", "weight"]:
    raise SystemExit("Unexpected proof review order")
silence = validated("silence_review")
if ("silence.procedure_risk" not in silence["holds"]
        or silence["stages"]["weight"]["route"] != "deferred"):
    raise SystemExit("Expected deferral after missing warning")
for name, reason in (
    ("public_trial", "publicity.needs_facts"),
    ("property_return", "property.court_request_review"),
    ("surrender", "surrender.procedure_risk"),
):
    if validated(name)["holds"] != [reason]:
        raise SystemExit("Unexpected review for " + name)
print("Principles: publicity, silence, property, surrender and proof verified")
PY
printf 'PASS %s\n' "$rev"
