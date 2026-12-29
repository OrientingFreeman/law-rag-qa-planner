"""Import pinned Supreme Court cases or inspect one unregistered case offline."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from law_rag.reasoning.exam_precedent_sources import (
    SCHEMA,
    case_specs,
    catalog,
    supplement_catalog,
    extract,
    load_cases,
    spec,
    summary,
    verify,
)
from law_rag.reasoning.exam_sources import MAX_BYTES
from .prepare_exam_authorities import fetch


def read_html(path):
    with path.open("rb") as f:
        return extract(path.stem, f.read(MAX_BYTES + 1))


def prepare(output, directory=None, *, download=False, supplement=False, expansion=False):
    if download and directory is not None:
        raise ValueError("select only one source")
    if expansion:
        specs = case_specs(supplement=supplement, expansion=True)
    else:
        specs = supplement_catalog() if supplement else catalog()

    def validate(path):
        return load_cases(path, supplement=supplement, expansion=expansion)

    if output.exists() and directory is None:
        return summary(validate(output))
    if not directory and not download:
        raise ValueError("provide --html-dir or --download for initial import")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Per-source checkpoints permit resuming a network interruption. The
    # complete bank is published only after all IDs and digests are checked.
    staging = output.with_name(output.name + ".partial")
    if download:
        staging.mkdir(mode=0o700, exist_ok=True)

    def read(key):
        if directory is not None:
            doc = read_html(directory / (key + ".html"))
        else:
            path = staging / (key + ".json")
            if path.exists() and path.stat().st_size <= MAX_BYTES:
                doc = json.loads(path.read_text("utf8"))
            else:
                doc = extract(key, fetch(key, specs[key]))
        if not isinstance(doc, dict) or doc.get("id") != key:
            raise ValueError("wrong case ID " + key)
        verify(doc, specs)
        if download and not path.exists():
            atomic(path, doc)
        return doc

    with ThreadPoolExecutor(max_workers=3) as pool:
        cases = list(pool.map(read, sorted(specs)))
    atomic(output, dict(schema=SCHEMA, cases=cases), validate=validate)
    if download:
        for key in specs:
            (staging / (key + ".json")).unlink(missing_ok=True)
        if not any(staging.iterdir()):
            staging.rmdir()
    return summary({d["id"]: d for d in cases})


def atomic(path, data, validate=None):
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf8", delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(data, f, ensure_ascii=False)
            f.close()
            if validate:
                validate(tmp)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--expansion", action="store_true", help="Prepare the stage 92 retrieval corpus separately"
    )
    group.add_argument(
        "--supplement", action="store_true", help="Prepare reviewed supplement in a separate cache"
    )
    parser.add_argument("path", type=Path, help="Output cache or, with --inspect, p<ID>.html")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--html-dir", type=Path)
    mode.add_argument("--download", action="store_true")
    mode.add_argument(
        "--inspect", action="store_true", help="Preview only. Does not register a case."
    )
    args = parser.parse_args()
    try:
        if args.inspect:
            doc = read_html(args.path)
            result = dict(case=doc, spec=spec(doc), review_required=True)
        else:
            result = prepare(
                args.path,
                args.html_dir,
                download=args.download,
                supplement=args.supplement,
                expansion=args.expansion,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
