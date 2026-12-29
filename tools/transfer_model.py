"""Run an explicitly selected local model adapter or print blinded requests for a session."""

import argparse
import json
from pathlib import Path
from law_rag.reasoning.exam_transfer_model import PROMPT, validate, infer

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("requests", type=Path)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int)
    p.add_argument("--brief", action="store_true")
    p.add_argument("--command", nargs=argparse.REMAINDER)
    a = p.parse_args()
    req = json.loads(a.requests.read_text())
    validate(req)
    subset = req[a.start : a.end]
    if a.command:
        for line in infer(subset, a.command):
            print(line, flush=True)
    else:
        print(PROMPT)
        for r in subset:
            print(r["id"][:8], r["as_of"], r["context"], r["claim"])
            for n, u in enumerate(r["evidence"], 1):
                print(n, u["reference"], u["title"][:30] if a.brief else u["text"])
