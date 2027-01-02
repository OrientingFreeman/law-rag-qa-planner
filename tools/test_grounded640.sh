#!/usr/bin/env bash
# Verify the selected revision in the project's isolated server suite.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
for file in law_rag/reasoning/grounded640.py tools/measure640.py tests/test_exam_grounded640.py evaluation/datasets/exam_grounded640.json; do
    git cat-file -e "$rev:$file"
done
git show "$rev:tools/test_meaning630.sh" | bash -s -- "$rev"
printf 'PASS 631-640 %s\n' "$rev"
