#!/usr/bin/env bash
# Verify the selected revision in the project's isolated server suite.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
for file in law_rag/reasoning/structure708.py tools/measure708.py tests/test_exam_structure708.py evaluation/datasets/exam_structure708.json; do
    git cat-file -e "$rev:$file"
done
git show "$rev:tools/test_evidence658.sh" | bash -s -- "$rev"
printf 'PASS 659-708 %s\n' "$rev"
