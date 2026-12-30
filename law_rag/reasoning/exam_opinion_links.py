"""Cross-check extractive joins against the reasons, not the issue heading alone."""

from datetime import datetime
from hashlib import sha256
import re
from .exam_library import FILES, COLUMNS
from .exam_live import digest
from .exam_modality import standard
from .exam_precedent_sources import citations
from .exam_authorities import Unit
from .exam_independent import proof

# Deliberately restricted, anchored templates. No fuzzy deletion of material wording.
SUBJECT = r"(?:국선변호인|사선변호인|변호인|피고인|검사)"
ACTORS = rf"{SUBJECT}(?:또는{SUBJECT})?"
QUOTED = re.compile(
    r'형사소송법제(\d+)조[은는]([^.]{12,280})고규정하고있는데여기서말하는["“‘]([^"”’]{3,40})["”’](?:이란|란)([^.]{5,115})(?:을|를)말하는것이므로'
)
DURATION = re.compile(
    r"([가-힣·]{12,90}행위)는[^.]{5,70}계속범에해당한다고보아야할것인만큼([가-힣·]{6,60}동안에는)아직공소시효가진행하지않"
)
PERIOD = re.compile(
    rf"이는([^.]+?)경우에도마찬가지이다\.이러한경우([가-힣]{{4,24}}기간)은({ACTORS})[이가]([가-힣]+)를받은날부터계산해야한다"
)
FILING = re.compile(
    r"(\w+신고서)를제출하지아니한변호인이변호인명의로(\w+청구서)만제출하고형사소송법제(\d+)조제(\d+)항이정하는(\w+청구기간)경과후에비로소\1를제출한경우변호인명의로제출한위\2는([^.(]+)효력이(없다|있다)"
)
HEAD = re.compile(r"\[(?:대법관[^]]{1,240})?(?:별개|보충|반대)의견[^]]*\]")
DOCKET = re.compile(r"\d{2,4}(?:초기|초|모|도)\d+")


def original_rows(folder):
    import pyarrow.parquet as pq

    for name, expected in FILES.items():
        with (folder / name).open("rb") as f:
            h = sha256()
            for chunk in iter(lambda: f.read(1024**2), b""):
                h.update(chunk)
            if h.hexdigest() != expected:
                raise ValueError("different public opinions")
            f.seek(0)
            for batch in pq.ParquetFile(f).iter_batches(
                512, columns=COLUMNS + ["전문", "판결유형"]
            ):
                yield from batch.to_pylist()


def opinion_rows(rows, cutoff):
    """Keep evidence apart from questions. Never use dissent to complete a majority."""
    found = []
    warnings = []
    for row in rows:
        ref = row.get("사건번호") or ""
        if row["법원명"] != "대법원" or not DOCKET.fullmatch(ref):
            continue
        try:
            day = datetime.strptime(str(row["선고일자"]), "%Y%m%d").date().isoformat()
        except ValueError:
            continue
        if day > cutoff:
            continue
        summary = row["판결요지"] or ""
        title = row["판시사항"] or ""
        for c in citations(ref, row["참조판례"] or "", [summary]):
            if c["change_review"]:
                warnings.append([day, c["docket"]])
        raw = row["전문"] or ""
        if not title or not re.search(
            "계속범|기간|정식재판|각각 다른 법원|병합|정의|의미|해석", title + summary
        ):
            continue
        reason = re.split(r"【이\s*유】", raw)
        if len(reason) != 2:
            continue
        majority = summary.startswith("[다수의견]")
        if "전원합의체" in (row["판결유형"] or "") and not majority:
            continue
        if not majority and re.search("반대의견|별개의견|보충의견|다수의견", summary + reason[1]):
            continue
        main = HEAD.split(summary, 1)[0].removeprefix("[다수의견]")
        if re.search("반대의견|별개의견|보충의견", main):
            continue
        # The controlling explanation must also occur before any separate opinion.
        body = standard(re.split("반대의견|별개의견|보충의견", reason[1], 1)[0])
        head = standard(main)
        for rule, pattern in (
            ("definition", QUOTED),
            ("continuing", DURATION),
            ("period", PERIOD),
            ("filing", FILING),
        ):
            if rule == "filing" and (summary or not body.startswith("변호인선임신고서")):
                continue
            for m in pattern.finditer(head if rule == "continuing" else body):
                if rule == "continuing":
                    start = body.find(m[0])
                    if (
                        start < 0
                        or not head[m.end() :].startswith("는다.")
                        or not body[start + len(m[0]) :].startswith(("는것이다(", "는다."))
                    ):
                        continue
                    m = pattern.fullmatch(body, start, start + len(m[0]))
                    if not m:
                        continue
                # An opinion with only a question heading needs the operative paragraph.
                if rule == "filing":
                    if (
                        m.start() != 0
                        or m[1] not in title
                        or m[2] not in title
                        or "효력" not in title
                    ):
                        continue
                elif m[0] not in head:
                    continue
                if rule == "period" and not majority:
                    continue
                if rule == "continuing" and ("계속범" not in title or "공소시효" not in title):
                    continue
                found.append(
                    dict(
                        rule=rule,
                        ref=ref,
                        day=day,
                        source="p" + str(row["판례정보일련번호"]),
                        start=m.start(),
                        end=m.end(),
                        text=m[0],
                        majority=majority,
                        summary=digest(summary),
                        full=digest(raw),
                        normalized=digest(body),
                    )
                )
    return dict(
        entries=sorted(found, key=lambda r: (r["day"], r["source"], r["start"])),
        warnings=sorted(warnings),
    )


CUTOFF = "2020-09-26"
PIN = "b1fd94c506c61a784194b18d7922de8c53de19e5c6e2185f514471a573f80931"


def resolve(entry, claim, units):
    """Join to current statutory premises. Require all arguments, including the triggering event."""
    t = standard(claim).replace("「형사소송법」", "형사소송법")
    text = entry["text"]
    if entry["rule"] == "definition":
        m = QUOTED.fullmatch(text)
        if not m:
            return
        u = units.get("cpa." + m[1] + ".0")
        if not u or standard(u.text) != m[2] or m[3] not in m[2]:
            return
        a = re.fullmatch(
            r"형사소송법제(\d+)조\((.+?)\)의[‘\"']([^’\"']+)[’\"'][은는](.+?)(?:을|를)(말한다|의미한다|의미하지않는다)",
            t,
        )
        if a and a.groups()[:4] == m.groups():
            return a[5] != "의미하지않는다", [u]
    if entry["rule"] == "continuing":
        m = DURATION.fullmatch(text)
        u = units.get("cpa.252.1")
        if not m or not u or standard(u.text) != "시효는범죄행위의종료한때로부터진행한다":
            return
        a = re.fullmatch(
            r"(.+행위)가계속범에해당하는경우(.+동안에는)공소시효가(진행되지않는다|진행하지않는다|진행된다|진행한다)",
            t,
        )
        if a and a.groups()[:2] == m.groups():
            return "않" in a[3], [u]
    if entry["rule"] == "period":
        m = PERIOD.fullmatch(text)
        u, v, w = (units.get(k) for k in ("cpa.361-2.1", "cpa.361-2.2", "cpa.361-3.1"))
        if not (m and u and v and w and entry["majority"]):
            return
        if (
            "통지" not in u.text
            or "전항의통지전에변호인의선임" not in standard(v.text)
            or not standard(w.text).startswith("항소인또는변호인은전조의통지를받은날로부터")
        ):
            return
        a = re.fullmatch(
            rf"(.+?)경우([가-힣]+기간)은({ACTORS})[이가]([가-힣]+)를받은날부터계산해야한다",
            t.replace("통지를한후", "통지를한다음"),
        )
        if not a or (a[1], a[2], a[4]) != (m[1], m[2], m[4]):
            return
        if a[3] == m[3]:
            return True, [u, v, w]
        # Reject only the replacement by newly appointed counsel in the stated sequence.
        if (
            m[3] == "국선변호인또는피고인"
            and a[3] == "사선변호인"
            and "사선변호인을선임함에따라" in m[1]
        ):
            return False, [u, v, w]
    if entry["rule"] == "filing":
        m = FILING.fullmatch(text)
        if not m:
            return
        u = units.get("cpa.32.1")
        v = units.get(f"cpa.{m[3]}.{m[4]}")
        if not (
            u
            and v
            and "변호인의선임은심급마다" in standard(u.text)
            and "정식재판의청구" in standard(v.text)
        ):
            return
        a = re.fullmatch(
            r"(?:약식명령후)?선임된변호인이(.+신고서)를제출하지않고자신의명의로(.+청구서)만제출하고(.+청구기간)경과후에(.+신고서)가제출된경우그(.+청구서)는(.+?)효력이(있다|없다)",
            t,
        )
        if a and a.groups()[:6] == (m[1], m[2], m[5], m[1], m[2], m[6]):
            return a[7] == m[7], [u, v]


class OpinionLinks:
    def __init__(self, index, data):
        if digest(data) != PIN or index.day > CUTOFF:
            raise ValueError("unregistered opinion snapshot")
        self.index = index
        self.warnings = {
            ref for day, ref in data["warnings"] if day <= index.day
        } | index.asof.engine.changed
        self.entries = [
            r for r in data["entries"] if r["day"] <= index.day and r["ref"] not in self.warnings
        ]
        self.pin = digest(self.entries)

    def prove(self, claim):
        if digest(self.entries) != self.pin:
            raise ValueError("changed opinion")
        for e in self.entries:
            match = resolve(e, claim, self.index.units)
            if not match:
                continue
            value, laws = match
            if not laws or len({(u.source, u.day) for u in laws}) != 1:
                continue
            u = Unit(
                e["source"] + ".reason." + str(e["start"]),
                e["ref"],
                e["rule"],
                e["text"],
                e["source"],
                e["day"],
                "located",
            )
            yield dict(
                proof("opinion_" + e["rule"], value, [u, *laws]),
                original={k: v for k, v in e.items() if k != "text"},
                verified=digest(e),
            )
