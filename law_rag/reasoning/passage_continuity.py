"""Check every available edition, including ties. Preserve raw fingerprints."""

import re
from .exam_live import digest


def scope(key, text):
    s = "".join(text.split())
    if key == "383.0":
        return re.sub(r"<개정[0-9ㆍ,.]+>", "", s)
    if key == "298.1":
        return s.replace("추가ㆍ철회", "추가,철회")
    if key == "315.0:3":
        parts = re.fullmatch(r"(.+?)1[.].+?2[.].+?3[.](.+)", s)
        if parts and parts[2] == "기타특히신용할만한정황에의하여작성된문서":
            return parts[1] + "3." + parts[2]
        return None
    if key == "314.0:proviso":
        # Only the standard of proof. Never use this to extend the class of records.
        main, sep, tail = s.partition("다만,")
        if (
            sep
            and tail == "그진술또는작성이특히신빙할수있는상태하에서행하여졌음이증명된때에한한다."
        ):
            return tail
        return None
    return s


def continuous(history, key, judgment, day):
    start = max((v["day"] for v in history if v["day"] <= judgment), default=None)
    if not start or judgment > day:
        return
    name = "cpa." + key.split(":")[0]
    chain = sorted(
        (v for v in history if start <= v["day"] <= day), key=lambda v: (v["day"], v["id"])
    )
    seen = set()
    stamps = []
    for v in chain:
        row = v["rows"].get(name)
        if not row or row.get("caution"):
            return
        s = scope(key, row["text"])
        if not s:
            return
        seen.add(s)
        stamps.append((v["day"], v["id"], digest(row["text"])))
    if len(seen) == 1:
        date, source, checksum = stamps[-1]
        return dict(
            day=date,
            source=source,
            id="cpa." + key,
            hash=checksum,
            scope=digest(s),
            history=digest(stamps),
        )
