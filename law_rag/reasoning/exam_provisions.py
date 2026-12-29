"""Narrow extracts for separately versioned court rules and cross-edition checks."""

import json
import re
from datetime import datetime
from pathlib import Path

from .exam_authorities import Unit
from .exam_sources import MANIFEST, MAX_BYTES, Page, fingerprint, source_url

LAW_FILE = MANIFEST.with_name("exam_provisions.json")
NAMES = {
    "001671": "형사소송법",
    "005988": "형사소송규칙",
    "010458": "국민의 형사재판 참여에 관한 법률",
}
DIGEST = "a649f20c88667a5e3811dfba05adaf6adf0cd4ddf8539ed75570665d2dba85ca"


def extract(raw, source, law):
    if len(raw) > MAX_BYTES or law not in NAMES:
        raise ValueError("invalid law")
    page = Page()
    page.feed(raw.decode("utf8"))
    page.close()
    meta = page.meta
    if (
        meta.get("lsId") != law
        or meta.get("lsNm") != NAMES[law]
        or "l" + str(meta.get("lsiSeq")) != source
    ):
        raise ValueError("unexpected law or version")
    day = datetime.strptime(meta["efYd"], "%Y%m%d").date().isoformat()
    provision = None
    rows = {}
    for kind, _, s in page.rows:
        if kind == "pty1_p4":
            m = re.fullmatch(r"제(\d+)조(?:의(\d+))?\s*(?:\([^()]*\))?\s*(.*)", s)
            if not m:
                raise ValueError("unparsed article")
            provision = m[1] + ("-" + m[2] if m[2] else "")
            label = f"Y{int(m[1]):04d}{int(m[2] or 0):02d}"
            s = m[3].strip()
        elif kind == "pty1_de2h" and provision:
            if label not in page.cautions:
                rows[key] += " " + s
            continue
        elif kind != "pty1_de2_1" or not provision:
            continue
        n = 0
        if s and "①" <= s[0] <= "⑳":
            n = ord(s[0]) - ord("①") + 1
            s = s[1:].strip()
        key = provision + "." + str(n)
        if key in rows:
            raise ValueError("repeated provision")
        if label not in page.cautions:
            rows[key] = s
    return day, rows


def load():
    rows = json.loads(LAW_FILE.read_text("utf8"))
    if fingerprint(rows) != DIGEST:
        raise ValueError("provision digest mismatch")
    return rows


def resolve(rows, key, year):
    if not year or key not in rows:
        return None
    entry = rows[key]
    if not entry["start"] <= year <= entry["stop"]:
        return None
    return Unit(
        key,
        entry["ref"],
        NAMES[entry["law"]],
        entry["text"],
        entry["source"],
        entry["day"],
        "reviewed",
    )


def audit(directory=None):
    from urllib.request import urlopen

    cache = {}
    for entry in load().values():
        for proof in entry["checks"]:
            key = proof["source"]
            if key not in cache:
                if directory is None:
                    with urlopen(source_url(key, proof["day"], True), timeout=25) as response:
                        raw = response.read(MAX_BYTES + 1)
                else:
                    raw = (directory / (key + ".html")).read_bytes()
                cache[key] = extract(raw, key, entry["law"])
            day, rows = cache[key]
            text = rows.get(proof["id"], "")
            if (
                day != proof["day"]
                or fingerprint(text) != proof["hash"]
                or not all(anchor and anchor in text for anchor in proof["anchors"])
                or (key == entry["source"] and text != entry["text"])
            ):
                raise ValueError("changed provision " + entry["ref"])
    return len(cache)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path)
    print("Verified law editions", audit(parser.parse_args().directory))
