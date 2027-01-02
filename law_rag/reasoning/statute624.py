"""619–624. Bind complete statute paragraphs to the dated court branch."""

from collections import defaultdict
from datetime import date
from hashlib import sha256
import re
from .meaning606 import parse, compare, wording, digest
from .meaning612 import assess, compile_rule
from .integrated274_proof import validate

HEADER = re.compile(r"^##### 제(\d+)조(?:의(\d+))?(?:\s|$)", re.M)
PARA = re.compile(r"^\*\*([①-⑳])\*\*\s*", re.M)
ITEM = re.compile(r"^\s*\d+\\?\.\s", re.M)
NOTE = re.compile(r"<(?:개정|신설|전문개정|타법개정|본조신설)\s*[\d.,\s]+>")
REF = re.compile(
    r"전항|전조|같은조|각호|다음|본문|단서|종전|이경우|그밖|이법|준용|해당조|제\d+항|전단|후단"
)


def decode(raw, spec):
    if sha256(raw).hexdigest() != spec["sha256"]:
        raise ValueError("unrecognized edition")
    meta, sep, body = raw.decode().partition("\n---\n")
    if not sep or not meta.startswith("---\n"):
        raise ValueError("missing header")
    for label, field in (
        ("법령MST", "version"),
        ("법령ID", "law"),
        ("시행일자", "day"),
    ):
        m = re.search(rf"^{label}: '?([^'\n]+)'?$", meta, re.M)
        if not m or m[1] != spec[field]:
            raise ValueError("wrong edition metadata")
    body = body.partition("\n## 부칙")[0]
    titles = list(HEADER.finditer(body))
    rows = {}
    for i, h in enumerate(titles):
        n = h[1] + ("-" + h[2] if h[2] else "")
        end = titles[i + 1].start() if i + 1 < len(titles) else len(body)
        raw_article = body[h.start() : end].partition("\n")[2]
        article = re.split(r"^#+ ", raw_article, maxsplit=1, flags=re.M)[0]
        parts = list(PARA.finditer(article))
        if parts and article[: parts[0].start()].strip():
            continue
        for j, part in enumerate(parts or [None]):
            num = ord(part[1]) - ord("①") + 1 if part else 0
            fragment = article[
                part.end() if part else 0 : (
                    parts[j + 1].start() if j + 1 < len(parts) else len(article)
                )
            ]
            text = NOTE.sub("", fragment).replace("\\.", ".").strip()
            if not text or text.startswith("삭제"):
                continue
            key = f"{spec['family']}.{n}.{num}"
            if key in rows:
                raise ValueError("duplicate provision")
            row = dict(
                text=text,
                items=bool(ITEM.search(fragment)),
                caution="**" in text or "시행일" in text or "부칙" in text,
            )
            unit = dict(
                id=key,
                day=spec["day"],
                hash=digest(text),
                source="l" + spec["version"],
                document=spec["sha256"],
                raw=digest(fragment),
            )
            rows[key] = (row, unit)
    if not rows:
        raise ValueError("empty edition")
    return rows


def select(versions, day):
    date.fromisoformat(day)
    latest = {}
    for spec, rows in versions:
        name = spec["family"]
        if spec["day"] > day:
            continue
        if name in latest and latest[name][0] == spec["day"]:
            raise ValueError("ambiguous edition")
        if name not in latest or latest[name][0] < spec["day"]:
            latest[name] = spec["day"], rows
    if set(latest) != {"cpa", "jury", "rules"}:
        raise ValueError("incomplete law set")
    result = {k: v for _, rows in latest.values() for k, v in rows.items()}
    # This publication archive does not provide the delayed commencement
    # snapshot separately. Never infer the affected payment provision.
    if "2018-01-07" <= day < "2019-12-31":
        for k in list(result):
            if k.startswith("cpa.477."):
                result.pop(k)
    return result


class Statutes:
    """Only self-contained paragraphs can start a vote. Lists require a reviewed join."""

    def __init__(self, db):
        self.db = db
        self.by_frame = defaultdict(list)
        self.by_effect = defaultdict(list)
        for key, (row, unit) in db.laws.items():
            text = row["text"]
            if (
                unit["id"] != key
                or unit["day"] > db.day
                or digest(text) != unit["hash"]
            ):
                raise ValueError("broken statutory binding")
            s = wording(text)
            if (
                row["items"]
                or row["caution"]
                or len(s) < 15
                or REF.search(s)
                or "다." in s
                or "[" in s
            ):
                continue
            self.by_frame[parse(s).scope].append(key)
            if cond := compile_rule(s):
                self.by_effect[cond.effect].append(key)

    def decide(self, q, primary, extra):
        if q.day != self.db.day:
            raise ValueError("wrong day")
        votes = {}
        if not (q.context or q.topic or q.goal or q.hold):
            a = parse(q.text)
            cond = compile_rule(q.text)
            ids = set(self.by_frame.get(a.scope, ()))
            if cond:
                ids.update(self.by_effect.get(cond.effect, ()))
            for k in sorted(ids):
                row, t = self.db.laws[k]
                raw = row["text"]
                if digest(raw) != t["hash"]:
                    raise ValueError("source drift")
                vote = compare(a, parse(raw))
                if vote is None and wording(q.text) == wording(raw):
                    vote = True
                if vote is None and cond:
                    v = assess(cond, compile_rule(raw))
                    vote = {"supported": True, "refuted": False}.get(v)
                if vote is None:
                    continue
                p = dict(
                    method="statute624",
                    truth=vote,
                    ids=[k],
                    hashes=[t["hash"]],
                    trace=[t],
                    request=q.key,
                    query=digest(q.text),
                )
                validate(q, p)
                votes.setdefault(vote, p)
        state = "UNKNOWN"
        if votes:
            state = (
                "CONFLICT" if len(votes) > 1 else "TRUE" if True in votes else "FALSE"
            )
        return dict(
            state=state,
            review=bool(q.hold or len(votes) > 1),
            proofs=list(votes.values()),
        ), dict(
            stop=q.hold
            or ("conflict" if len(votes) > 1 else "proved" if votes else "unresolved")
        )
