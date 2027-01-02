#!/usr/bin/env bash
# Verify the selected revision includes the three court reports and their tests.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
for stage in 588 594 600; do
    git cat-file -e "$rev:evaluation/datasets/exam_auto$stage.json"
    git cat-file -e "$rev:tests/test_exam_auto$stage.py"
done
git show "$rev:tools/test_auto582.sh" | bash -s -- "$rev"
printf 'PASS 583-600 %s\n' "$rev"
