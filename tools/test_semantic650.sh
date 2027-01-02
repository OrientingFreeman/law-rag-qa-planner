#!/usr/bin/env bash
# Verify the selected revision in the project's isolated server suite.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
rev=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
for file in law_rag/reasoning/semantic650.py tools/measure650.py tests/test_exam_semantic650.py evaluation/datasets/exam_semantic650.json; do
    git cat-file -e "$rev:$file"
done
git show "$rev:tools/test_grounded640.sh" | bash -s -- "$rev"
printf 'PASS 641-650 %s\n' "$rev"
