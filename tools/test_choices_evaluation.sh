#!/usr/bin/env bash
# Read only. Usage: bash tools/test_choices_evaluation.sh ../Legal_Choices
set -euo pipefail
lc=$(cd "${1:-../Legal_Choices}" && pwd)
cd "$(dirname "$0")/.."
datasets=evaluation/datasets
db="$lc/instance/choices.sqlite3"
test -f "$db" || { echo "Expected initialized Legal Choices v0.5.2 database: $db" >&2; exit 1; }
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
(cd "$lc" && bash run.sh export-lr) > "$work/questions"
(cd "$lc" && bash run.sh export-concepts) > "$work/concepts"
python3 -m tools.review_integrated_evidence audit "$work/questions" "$work/concepts" \
    --pilots "$datasets" --summary > "$work/audit"
diff -u "$datasets/integrated_evidence_baseline.json" "$work/audit"
for mode in rules assisted; do
    args=()
    if [[ $mode == assisted ]]; then args=(--notes "$datasets/exam_review_notes.json"); fi
    python3 -m tools.evaluate_choices freeze "$work/questions" "$work/concepts" "$work/$mode.json" \
        "${args[@]}" > "$work/$mode.hash"
done
for mode in rules assisted; do
    expected=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["digest"])' \
        "$datasets/exam_evaluation_baseline.json" "$mode")
    [[ $(cat "$work/$mode.hash") == "$expected" ]] || { echo "Changed predictions: $mode" >&2; exit 1; }
    python3 -m tools.evaluate_choices score "$work/$mode.json" "$db" --digest "$expected" > "$work/$mode.score"
done
python3 - "$work" "$datasets/exam_evaluation_baseline.json" <<'PY'
import json
import sys
from pathlib import Path

work=Path(sys.argv[1])
baseline=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
for mode in ("rules","assisted"):
    result=json.loads((work/(mode+".score")).read_text(encoding="utf-8"))
    totals=result["overall"]
    years={year:[v[k] for k in ("answered","correct","held")] for year,v in result["years"].items()}
    if result["mode"] != mode or dict(digest=result["digest"],overall=totals,by_year=years,option_key_consistency=result["option_key_consistency"])!=baseline[mode]:
        raise SystemExit(f"Unexpected result for {mode}")
    print(mode, "correct/answered/total", totals["correct"], totals["answered"], totals["total"])
print("PASS Legal Choices")
PY
