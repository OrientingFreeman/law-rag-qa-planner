#!/usr/bin/env bash
# Verify the selected revision in the project's isolated server suite.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
for file in law_rag/reasoning/evidence658.py tools/measure658.py tests/test_exam_evidence658.py evaluation/datasets/exam_evidence658.json; do
    git cat-file -e "$rev:$file"
done
git show "$rev:tools/test_semantic650.sh" | bash -s -- "$rev"
printf 'PASS 651-658 %s\n' "$rev"
