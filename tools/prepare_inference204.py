"""Reconstruct amendment snapshots separately from the exam-day statute bank."""

import argparse
from datetime import date
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError
from law_rag.reasoning.exam_sources import parse, source_url, MAX_BYTES
from .run_doctrine194 import digest, persist

HISTORY = "a593f18d3f32ff810cc719f125fe12073334a2467e353dfe2ee52d8b98ac2c56"
EDITIONS = """53850-19801218 59904-19880225 59903-19950101 60014-19951229 60014-19970101 59902-19971213 59901-19980101 59900-20020701 60102-20040120 59542-20041016 74887-20060820 81986-20071221 67506-20080101 79087-20080101 79245-20080101 94653-20100101 114886-20120101 115729-20120805 114886-20130101 138759-20130405 130857-20130619 153907-20140514 160763-20141015 165507-20141230 173582-20150731 179019-20160106 173582-20160201 183537-20160529 183537-20161001 179031-20170707 199510-20171212 199774-20171219 179019-20180107""".split()


def collect(folder, download=False):
    history = []
    for label in EDITIONS:
        key, rawday = ("l" + label).split("-")
        day = date.fromisoformat(f"{rawday[:4]}-{rawday[4:6]}-{rawday[6:]}").isoformat()
        file = folder / ("l" + label + ".html")
        if download and not file.exists():
            preferred = source_url(key, day, True)
            for url in dict.fromkeys(
                [
                    preferred,
                    preferred.partition("&viewCls=")[0],
                    preferred.split("&efYd=")[0] + "&viewCls=lsInfoP",
                ]
            ):
                try:
                    with urlopen(url, timeout=60) as resp:
                        raw = resp.read(MAX_BYTES + 1)
                    if parse(key, raw)["day"] != day:
                        continue
                    file.write_bytes(raw)
                    break
                except (URLError, TimeoutError, ValueError, KeyError):
                    continue
            else:
                raise ValueError("cannot verify " + label)
        doc = parse(key, file.read_bytes())
        if doc["day"] != day:
            raise ValueError("edition mismatch")
        history.append(doc)
    if digest(history) != HISTORY:
        raise ValueError("historical text drift")
    return history


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--download", action="store_true")
    a = p.parse_args()
    directory = a.folder / "archive"
    directory.mkdir(exist_ok=True, parents=True)
    persist(a.folder / "historical", collect(directory, a.download))
