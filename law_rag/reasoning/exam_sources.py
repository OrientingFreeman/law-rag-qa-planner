"""Extract evidence units from National Law Information Center HTML. No exam inputs."""

from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re

MANIFEST = Path(__file__).resolve().parents[2] / "evaluation/datasets/exam_authorities.json"
ROOT = "https://www.law.go.kr/LSW/"
SCHEMA = "kr.criminal.sources.27"
MAX_BYTES = 8_000_000


def fingerprint(obj):
    return sha256(
        json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def source_url(key, day, download=False):
    if not re.fullmatch(r"[lp][0-9]{4,8}", key):
        raise ValueError("invalid source ID")
    if key.startswith("p"):
        return ROOT + "precInfoP.do?precSeq=" + key[1:]
    if download:
        return (
            ROOT
            + "lsInfoR.do?lsiSeq="
            + key[1:]
            + "&efYd="
            + date.fromisoformat(day).strftime("%Y%m%d")
            + "&viewCls=lsInfoP"
        )
    return ROOT + "lsInfoP.do?lsiSeq=" + key[1:]


def tidy(s):
    return " ".join(s.split())


class Page(HTMLParser):
    """Keep paragraph boundaries and headings. No notes, UI, addenda or case body."""

    def __init__(self):
        super().__init__()
        self.meta = {}
        self.cautions = set()
        self.article = None
        self.rows = []
        self.section = self.kind = ""
        self.note = False
        self.buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        ident, cls = a.get("id", ""), a.get("class", "")
        if tag == "input" and ident in {"lsId", "efYd", "lsiSeq", "lsNm"}:
            self.meta[ident] = a.get("value")
        if tag == "input" and a.get("name") == "joNoList":
            self.article = ident
        if tag == "h4":
            self.section = ident
        if tag == "p":
            self.kind, self.buf, self.note = cls, [], False
        if tag == "span" and cls == "sfon":
            self.note = True
        if tag == "br":
            self.buf.append(" ")

    def handle_endtag(self, tag):
        if tag == "span":
            self.note = False
        if tag == "p" and self.kind:
            text = tidy("".join(self.buf))
            if text:
                self.rows.append((self.kind, self.section, text))
            self.kind = ""

    def handle_data(self, data):
        if (
            self.note
            and self.kind.startswith("pty1_")
            and re.search("위헌|헌법불합치|시행일|효력정지", data)
        ):
            self.cautions.add(self.article)
        if self.kind and not self.note:
            self.buf.append(data)
        if data.strip().startswith("[대법원 "):
            self.meta.setdefault("court", tidy(data))


def legislation(page, key):
    m = page.meta
    if m.get("lsId") != "001671" or m.get("lsiSeq") != key[1:] or m.get("lsNm") != "형사소송법":
        raise ValueError("wrong law or edition")
    day = date.fromisoformat(re.sub(r"^(\d{4})(\d\d)(\d\d)$", r"\1-\2-\3", m["efYd"])).isoformat()
    rows = {}
    ref = None
    for kind, _, text in page.rows:
        if kind == "pty1_p4":
            match = re.fullmatch(r"제(\d+)조(?:의(\d+))?\s*(?:\(([^()]*)\))?\s*(.*)", text)
            if not match:
                raise ValueError("unrecognized article heading: " + text[:25])
            number = match[1] + ("-" + match[2] if match[2] else "")
            title = match[3] or ""
            text = match[4].strip()
        elif kind == "pty1_de2h":
            if not ref:
                raise ValueError("orphan item")
            rows[ref]["text"] += " " + text
            rows[ref]["items"] = True
            continue
        elif kind != "pty1_de2_1":
            continue
        elif ref is None:
            raise ValueError("orphan paragraph")
        paragraph = 0
        if text and "①" <= text[0] <= "⑳":
            paragraph = ord(text[0]) - ord("①") + 1
            text = text[1:].strip()
        ref = f"cpa.{number}.{paragraph}"
        if ref in rows:
            raise ValueError("duplicate paragraph: " + ref)
        label = f"Y{int(match[1]):04d}{int(match[2] or 0):02d}"
        rows[ref] = dict(title=title, text=text, items=False, caution=label in page.cautions)
    return dict(id=key, day=day, rows=rows)


def numbered(text):
    parts = re.split(r"\[(\d+)\]\s*", text)
    if len(parts) == 1:
        return {"1": text}
    if parts[0].strip() or parts[1::2] != [str(i) for i in range(1, len(parts) // 2 + 1)]:
        raise ValueError("ambiguous issue numbering")
    return {n: t.strip() for n, t in zip(parts[1::2], parts[2::2], strict=True)}


def precedent(page, key):
    info = page.meta.get("court", "")
    m = re.match(
        r"\[대법원 (\d{4})\.\s*(\d+)\.\s*(\d+)\.\s*(?:선고 |자 )?(\d{2,4}[가-힣]+\d+)", info
    )
    if not m:
        raise ValueError("missing court/date/docket")
    day = date(int(m[1]), int(m[2]), int(m[3])).isoformat()

    def section(name):
        return " ".join(
            s for kind, ident, s in page.rows if kind == "pty4" and ident == name + "-" + key[1:]
        )

    issues, holdings = numbered(section("sa")), numbered(section("yo"))
    if issues.keys() != holdings.keys() or not all(issues.values()) or not all(holdings.values()):
        raise ValueError("unpaired holdings")
    rows = {n: dict(title=issues[n], text=t) for n, t in holdings.items()}
    linked = sorted(
        set(re.findall(r"\b(?:\d{4}|\d{2})(?:도|모)\d+\b", section("conPrec"))) - {m[4]}
    )
    return dict(id=key, day=day, docket=m[4], court=info, rows=rows, linked=linked)


def parse(key, raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("oversized source")
    page = Page()
    page.feed(raw.decode("utf-8"))
    page.close()
    return (legislation if key.startswith("l") else precedent)(page, key)


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def verify(source, specs):
    if not isinstance(source, dict) or not isinstance(source.get("id"), str):
        raise ValueError("invalid authority")
    key = source["id"]
    if key not in specs or fingerprint(source) != specs[key]["digest"]:
        raise ValueError("unregistered or changed authority: " + key)


def load(path):
    specs = manifest()
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("oversized bank")
    data = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(data, dict)
        or data.get("schema") != SCHEMA
        or not isinstance(data.get("sources"), list)
    ):
        raise ValueError("invalid authority bank")
    sources = {}
    for doc in data["sources"]:
        verify(doc, specs)
        if doc["id"] in sources:
            raise ValueError("repeated source")
        sources[doc["id"]] = doc
    if not all(k in sources for k in specs if k.startswith("l")):
        raise ValueError("missing legislation, cannot compare editions")
    return sources


def frontier(sources):
    """The queue depends only on trusted judgments. Never follow pending links."""
    known = {d["docket"] for d in sources.values() if "docket" in d}
    parents = {}
    for key, doc in sorted(sources.items()):
        for docket in doc.get("linked", ()):
            if docket not in known:
                parents.setdefault(docket, []).append(key)
    return parents


def pending(sources, directory):
    parents = frontier(sources)
    found = {}
    if not directory.is_dir():
        raise ValueError("missing pending directory")
    for path in sorted(directory.glob("p*.html")):
        if not re.fullmatch(r"p[0-9]{4,8}", path.stem) or path.stem in sources:
            raise ValueError("unexpected or repeated pending ID")
        with path.open("rb") as src:
            doc = parse(path.stem, src.read(MAX_BYTES + 1))
        docket = doc["docket"]
        if docket not in parents or docket in found:
            raise ValueError("unlinked or duplicate pending docket")
        found[docket] = doc
    return found
