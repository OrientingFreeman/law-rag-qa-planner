"""Pin selected Constitutional Court decisions by content, excluding site navigation."""

import argparse
from html import unescape
from pathlib import Path
import re
from urllib.request import urlopen
from datetime import date
from .run_semantics256 import digest, private

URL = "https://www.law.go.kr/LSW/detcInfoP.do?detcSeq="
PINS = {
    "134574": "1a1d516c5d175e4069e310c8f5d0d78a801895e8d8847c540f4f4adae1bf0674",
    "135141": "11b963cdc024835313f0314479861941bc515828d33aec2312e6bf54ac96f1b9",
}


def clean(html):
    return "".join(unescape(re.sub(r"<[^>]*>", "", html)).split())


def extract(html, key):
    if html.count(f'id="detcSeq" value="{key}"') != 1:
        raise ValueError("wrong decision")
    ((ref, y, m, d),) = re.findall(
        r"\[전원재판부\s+(\d+헌[가-힣]\d+),\s*(\d+)[.]\s*(\d+)[.]\s*(\d+)[.]\]", html
    )
    (summary,) = re.findall(r'<h4 id="yo">[^<]+</h4>\s*<p class="pty4">(.*?)</p>', html, re.S)
    summary = re.split(r"재판관[^.]{1,60}(?:반대|별개|보충)의견", clean(summary))[0]
    rows = [clean(s) for s in re.findall(r'<p class="pty4_dep1">(.*?)</p>', html, re.S)]
    (start,) = [i for i, t in enumerate(rows) if re.fullmatch(r"\d+[.]판단", t)]
    (stop,) = [i for i, t in enumerate(rows) if re.fullmatch(r"\d+[.]결론", t)]
    if start >= stop or not summary or re.search("반대의견|별개의견|보충의견", summary):
        raise ValueError("invalid majority boundary")
    return dict(
        ref=ref,
        day=date(int(y), int(m), int(d)).isoformat(),
        summary=summary,
        reasons="".join(rows[start + 1 : stop]),
        url=URL + key,
    )


def load(folder, download=False):
    decisions = {}
    for key, pin in PINS.items():
        path = folder / key
        if download and not path.exists():
            private(folder)
            with urlopen(URL + key, timeout=45) as res:
                raw = res.read().decode()
            doc = extract(raw, key)
            if digest(doc) != pin:
                raise ValueError("changed official decision")
            with path.open("x", encoding="utf-8") as f:
                f.write(raw)
        doc = extract(path.read_text(encoding="utf-8"), key)
        if digest(doc) != pin:
            raise ValueError("unregistered decision")
        decisions["cc." + key] = doc
    return decisions


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(digest(load(p.parse_args().folder, download=True)))
