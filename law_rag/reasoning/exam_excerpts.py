"""Auditable, short majority/holding excerpts. Separate from the retrieval index."""

from datetime import date
from pathlib import Path
import json
import re

from .exam_authorities import Unit
from .exam_precedent_sources import CasePage, OPINION
from .exam_sources import MANIFEST, MAX_BYTES, fingerprint, source_url

FILE = MANIFEST.with_name("exam_excerpts.json")


def extract(raw, source, section, paragraph):
    if len(raw) > MAX_BYTES or not re.fullmatch(r"p[0-9]{4,8}", source):
        raise ValueError("unexpected judgment")
    page = CasePage()
    page.feed(raw.decode("utf8"))
    page.close()
    c = page.meta.get("court", "")
    m = re.match(r"\[대법원 (\d{4})\.\s*(\d+)\.\s*(\d+)\.\s*(?:선고 |자 )?(\d{2,4}[가-힣]+\d+)", c)
    if not m or page.meta.get("precSeq") != source[1:]:
        raise ValueError("wrong judgment")
    if section == "yo":
        rows = [s for kind, key, s in page.rows if kind == "pty4" and key == "yo-" + source[1:]]
    elif section == "jun" and page.ids.count("jun-" + source[1:]) == 1:
        rows = page.paragraphs
    else:
        raise ValueError("invalid section")
    if not 0 <= paragraph < len(rows) or any(OPINION.search(s[:90]) for s in rows[: paragraph + 1]):
        raise ValueError("unverified opinion")
    return date(*map(int, m.group(1, 2, 3))).isoformat(), m[4], rows[paragraph]


def audit(row, raw):
    day, docket, s = extract(raw, row["source"], row["section"], row["paragraph"])
    start = row["start"]
    if (
        day != row["day"]
        or docket != row["ref"]
        or fingerprint(s) != row["digest"]
        or start < 0
        or not row["text"]
        or not s.startswith(row["text"], start)
    ):
        raise ValueError("excerpt drift")


def readings():
    rows = json.loads(FILE.read_text(encoding="utf8"))
    if fingerprint(rows) != DIGEST:
        raise ValueError("reviewed excerpt mismatch")
    return rows


def resolve(rows, key, year, changed):
    row = rows.get(key)
    if not row or not year or int(row["day"][:4]) >= year or changed.get(row["ref"]):
        return None
    return Unit(
        key, row["ref"], row["section"], row["text"], row["source"], row["day"], "precedent_review"
    )


def recheck(directory=None):
    """Read only listed public judgments. No options or keys are needed."""
    from urllib.request import urlopen

    seen = {}
    for row in readings().values():
        k = row["source"]
        if k not in seen:
            if directory is None:
                with urlopen(source_url(k, None), timeout=20) as resp:
                    seen[k] = resp.read(MAX_BYTES + 1)
            else:
                seen[k] = (directory / (k + ".html")).read_bytes()
        audit(row, seen[k])
    return len(seen)


DIGEST = "c0ea3871c00955f746b797e260d76e258bf4dab5823d6afef6f05690b27862b6"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path)
    print("Verified judgments", recheck(parser.parse_args().directory))
