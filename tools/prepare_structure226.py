"""Verify historical legislation used to interpret definitions and scope. No exam inputs."""

import argparse
from pathlib import Path
from urllib.request import urlopen
import re
from .run_extract220 import private, digest
from law_rag.reasoning.exam_sources import Page, source_url, MAX_BYTES, ROOT
from law_rag.reasoning.exam_provisions import extract

# Effective snapshots for the two communication definitions from 2012 through September 2020.
COMM = (
    ("97057", "2010-05-03"),
    ("137264", "2013-03-23"),
    ("138772", "2013-04-05"),
    ("149923", "2014-01-14"),
    ("160962", "2014-10-15"),
    ("177654", "2015-12-22"),
    ("178987", "2016-01-06"),
    ("179017", "2016-01-06"),
    ("166494", "2016-01-07"),
    ("181615", "2016-03-03"),
    ("179028", "2017-07-07"),
    ("195244", "2017-07-26"),
    ("202761", "2018-03-20"),
    ("213017", "2019-12-31"),
    ("215679", "2020-03-24"),
    ("218819", "2020-06-09"),
)
PINS = {
    "005988": "8636fd9a56a8f654f873e99edbeeaa69af665030810a50f7fa503da5d92cf435",
    "001669": "94681851ffc0a5727fe0d5fd26c375b7e38edaec316d0f603ec7f55c18d21a33",
    "000036": "2a71240f66b0b0fea8a9ad71426a7abe50e7cb89a26d0924f8b0e3e2f04bb54e",
    "001671": "6c5cee27683356a9afbc83c0be95738e14b7a12533afda33900aa89e09b3129a",
}
SOURCES = (
    ("187998", "2016-12-01", "005988"),
    ("195051", "2017-07-26", "001669"),
    ("53856", "1973-12-20", "001671"),
    *((n, d, "000036") for n, d in COMM),
)


def decode(spec, raw):
    n, day, law = spec
    if len(raw) > MAX_BYTES:
        raise ValueError("large source")
    p = Page()
    p.feed(raw.decode())
    p.close()
    if (p.meta["lsId"], p.meta["efYd"], p.meta["lsiSeq"]) != (law, day.replace("-", ""), n):
        raise ValueError("wrong effective edition")
    if law == "005988":
        _, rows = extract(raw, "l" + n, law)
    else:
        article = {"001669": "10", "000036": "2", "001671": "255"}[law]
        if "Y" + article.zfill(4) + "00" in p.cautions:
            raise ValueError("review required")
        rows = []
        active = False
        for kind, _, t in p.rows:
            if kind == "pty1_p4":
                active = bool(re.match(r"제" + article + r"조\s*\(", t))
                if active and law != "000036":
                    rows.append(t.split(" <")[0])
            elif active and kind == "pty1_de2h" and law == "000036" and re.match(r"^[37]\.\s", t):
                rows.append(t)
    if digest(rows) != PINS[law]:
        raise ValueError("changed provision " + n)
    return dict(id="l" + n, day=day, law=law, rows=rows)


def load(folder, download=False):
    result = {}
    for spec in SOURCES:
        n, day, law = spec
        file = folder / f"l{n}.html"
        if not file.exists() and download:
            urls = [
                source_url("l" + n, day, True),
                ROOT + "lsInfoR.do?lsiSeq=" + n + "&efYd=" + day.replace("-", ""),
                ROOT + "lsInfoR.do?lsiSeq=" + n + "&viewCls=lsInfoP",
            ]
            for url in urls:
                try:
                    with urlopen(url, timeout=40) as r:
                        raw = r.read(MAX_BYTES + 1)
                    decode(spec, raw)
                except (OSError, ValueError, KeyError):
                    continue
                file.write_bytes(raw)
                break
        result[n] = decode(spec, file.read_bytes())
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--download", action="store_true")
    a = p.parse_args()
    private(a.out)
    print(digest(load(a.out, a.download)))
