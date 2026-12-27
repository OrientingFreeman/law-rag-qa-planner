"""Issue-guided discovery. Search terms, scores and links are never legal premises."""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import re

from .exam_authorities import CITE, DOCKET, compact
from .exam_coverage import grams
from .exam_projections import render
from .exam_search import FAMILIES

VERSION = "kr.criminal.issues.30"
# Routing hints only. Refs denote articles or docket numbers in the *active* corpus.
# Prefer narrow topics: a broad word such as 증거 on its own is not a route.
ROUTES = (
    (
        "영장심사",
        "구속영장청구 구인영장 구속전피의자심문 영장실질심사 심문할피의자",
        "201-2 201 203-2 2006모646",
    ),
    ("구속기간", "구속기간 구금기간 구속일수 구속날짜", "92 105 202 203 203-2 201-2"),
    ("긴급체포", "긴급체포 영장없는체포", "200-3 200-4 2000도5701 2002모81"),
    ("증인소환", "증인을구인 증인을구속 출석하지않은증인 소환에응하지", "146 151 152 155"),
    (
        "전자정보",
        "정보저장매체 저장매체 디지털증거 디지털정보 하드디스크 전자정보 휴대전화기",
        "106 219 218 2019도13290",
    ),
    ("임의제출", "임의제출 자진제출 자발적으로제출 주인없이버려진 유류물", "108 218 2019도13290"),
    (
        "압수물환부",
        "압수물반환 압수물환부 압수물을돌려 가환부 환부청구 국고에귀속",
        "133 134 218-2 486",
    ),
    ("제척", "전심재판 법관의제척 제척사유 법관을배제 법관기피", "17 18 19"),
    (
        "공소제기",
        "공소장부본 공소장의부본 공소장의기재 공소제기의효력 피고인을특정",
        "246 248 254 266 266-2",
    ),
    (
        "공소장변경",
        "공소장변경 공소장을변경 공소사실의동일성 공소사실의추가 적용법조의변경 기소내용을수정",
        "298 254",
    ),
    ("의견서", "의견서 공소장부본 공소장의부본", "266-2 266 254"),
    (
        "공판준비",
        "공판준비 기일의지정 서면의제출 제출된서면 입증취지 재판준비",
        "266-5 266-6 266-7 266-8 266-9",
    ),
    (
        "기일출석",
        "공판준비기일 피고인의출석 피고인도출석 피고인이출석 소환이없는",
        "266-8 266-7 276 277 277-2",
    ),
    (
        "증거개시",
        "증거개시 열람·등사 열람등사 열람ㆍ등사 기록공개 수사기록을보여 수사서류 서류등의목록",
        "266-3 266-4 266-11 35",
    ),
    ("변론재개", "변론을재개 변론재개 변론을분리 변론을병합 종결한변론 심리를다시열", "300 305"),
    ("증인선서", "위증의벌 선서서 선서를 선서한증인", "156 157 158 159 160"),
    (
        "증인신문",
        "증인신문 증인신청 신문순서 반대신문 교호신문 주신문 증인을묻 증인을먼저",
        "161-2 163 146 152 297",
    ),
    (
        "증언거부권",
        "증언거부 증언을거부 진술을거부할수있음 자기부죄 증언하지않",
        "148 149 160 2009도6788",
    ),
    ("증거보전", "증거보전 증거를보전 증거를미리확보 참고인에대한증인신문", "184 185 221-2"),
    (
        "자백보강",
        "보강증거 자백의보강 자백만 자백이외 자백외에",
        "310 2017도17628 2007도10937 90도1939",
    ),
    (
        "자백임의성",
        "자백의임의성 진술의임의성 진술증거의임의성 강제로받은자백",
        "309 317 2017도17628",
    ),
    (
        "전문법칙",
        "전문증거 재전문 다른사람의진술 진술을기재 전문법칙 전해들은",
        "310-2 312 313 314 316 2012도725",
    ),
    ("증거동의", "증거동의 증거로함에동의 부동의 증거로쓰는데동의", "318 89도2366 84도1552"),
    ("탄핵증거", "탄핵증거 기억을환기 진술의증명력 신빙성을다투", "318-2 94도1159"),
    ("증거배제", "위법수집 위법하게수집 위법하게압수 적법절차의실질 2차적증거", "308-2 2007도3061"),
    ("공소기각", "공소기각 공소를기각 범죄가될만한사실", "327 328"),
    ("형종변경", "불이익변경 더무거운형 중한형 형량을높 형종상향", "368 457-2 98도2111 2004도6784"),
    ("약식명령", "정식재판 약식명령 약식절차", "448 453 456 457-2"),
    ("재심", "재심청구 재심사유 재심개시 재심을청구", "420 421 425 435"),
)
# These permissive fragments are used for retrieval only, including subordinate
# clauses and exceptions that must never be scored as independent assertions.
CUT = re.compile(
    r"(?<=다)[.。]|(?<=고),|(?<=며),|(?<=지만),?|(?<=하나),|(?<=경우),|(?<=때에는),?|(?=다만,|그러나,)"
)
REF = re.compile(r"제(\d+)조(?:의(\d+))?(?:제(\d+)항)?")
PARA = re.compile(r"제(\d+)항")


@lru_cache(maxsize=4096)
def terms(text):
    return frozenset(grams(text))


def sections(text):
    return [x for x in CUT.split(compact(text)) if len(x) >= 5][:5]


def issues(text):
    s = compact(text)
    return [
        (title, refs.split())
        for title, words, refs in ROUTES
        if any(word in s for word in words.split())
    ][:6]


def references(bank, text):
    for m in CITE.finditer(text):
        ref = m[1] + ("-" + m[2] if m[2] else "")
        for key in sorted(bank.refs.get(ref, ())):
            if not m[3] or key == f"cpa.{ref}.{m[3]}":
                yield key
    for docket in DOCKET.findall(text):
        yield from sorted(bank.refs.get(docket, ()))


def links(bank, u):
    """One hop. Unqualified case citations may be to another statute."""
    text = compact(u.text)
    for key in references(bank, text):
        yield key, "citation"
    if not u.case:
        for m in REF.finditer(text):
            if m.start() and text[m.start() - 1] in "」법":
                continue
            ref = m[1] + ("-" + m[2] if m[2] else "")
            for key in sorted(bank.refs.get(ref, ())):
                if not m[3] or key == f"cpa.{ref}.{m[3]}":
                    yield key, "article"
        number = int(u.key.rsplit(".", 1)[-1])
        for n in [number - 1, number + 1]:
            key = f"cpa.{u.ref}.{n}"
            if n > 0 and key in bank.units:
                yield key, "neighbor"
        for m in PARA.finditer(REF.sub("", text)):
            key = f"cpa.{u.ref}.{m[1]}"
            if key in bank.units:
                yield key, "paragraph"
    for ref in u.cited_by:
        for key in sorted(bank.refs.get(ref, ())):
            yield key, "cited_by"


@dataclass
class Search:
    ranked: list
    pool: list
    report: dict
    paths: dict


def discover(bank, text, limit=8):
    """Bounded retrieval with a residual query, then greedy marginal term coverage."""
    if not 1 <= limit <= 25 or not 1 <= len(text) <= 1500 or not text.strip():
        raise ValueError("expected a nonempty claim up to 1500 characters and limit 1..25")
    parts = sections(text)
    routes = issues(text)
    base = bank.rank(text, max(12, limit))
    initial = [u for u, _ in base[:limit]]
    support = defaultdict(dict)
    paths = defaultdict(set)

    def add(key, via, value, parent=None):
        if key not in bank.units or (key not in support and len(support) >= 128):
            return
        support[key][via] = max(value, support[key].get(via, 0))
        if parent and key != parent:
            paths[key].add((parent, via))

    def ranking(hits, via, weight):
        for i, (u, _) in enumerate(hits):
            add(u.key, via, weight / (1 + i / 4))

    ranking(base, "original", 1)
    for key in references(bank, text):
        add(key, "explicit", 3)
    if len(parts) > 1:
        for i, part in enumerate(parts):
            ranking(bank.rank(part, 6), f"part_{i+1}", 0.75)
    s = compact(text)
    short = len(s) <= 25
    for topic, refs in routes:
        for i, ref in enumerate(refs):
            for key in sorted(bank.refs.get(ref, ()))[:14]:
                add(key, "issue", 0.36)
                if short and key.endswith((".0", ".1")):
                    add(key, "topic_entry", 2 / (1 + i))
    expansion = [
        group[0] for group in FAMILIES if group[0] not in s and any(w in s for w in group[1:])
    ]
    expansion.extend(topic for topic, _ in routes if topic not in s)
    if expansion:
        ranking(bank.rank(" ".join(dict.fromkeys(expansion[:8])), 8), "concept", 0.38)
    target = grams(text)

    def union(rows):
        return set().union(*(terms(u.text) for u in rows)) & target

    seen = union(initial)
    # Search only the unmatched trigrams.
    retry = False
    if len(target - seen) >= 3:
        normalized = render(s)
        fragments = [normalized[i : i + 3] for i in range(len(normalized) - 2)]
        residual = list(dict.fromkeys(t for t in fragments if t not in seen))
        if residual:
            retry = True
            ranking(bank.rank(" ".join(residual[:30]), 8), "gap", 0.58)
    # Traverse one hop from the ten strongest fused candidates.
    seeds = sorted(support, key=lambda k: (-sum(support[k].values()), k))[:10]
    for parent in seeds:
        for key, via in links(bank, bank.units[parent]):
            add(key, via, 0.23 if via != "neighbor" else 0.12, parent)
    covered = set()
    selected = []
    available = set(support)
    hits = {k: terms(bank.units[k].text) & target for k in support}

    def score(key):
        signals = support[key]
        # Exact references and the original best result remain visible.
        rank = sum(signals.values()) + (1 if initial and initial[0].key == key else 0)
        return rank + 2 * len(hits[key]) / len(target) + 6 * len(hits[key] - covered) / len(target)

    while available and len(selected) < limit:
        key = min(available, key=lambda k: (-score(k), k))
        row = bank.units[key]
        selected.append(row)
        covered.update(hits[key])
        available.remove(key)
    # Retain the original slate when coverage drops. This is a lexical
    # safeguard, not evidence of improved legal relevance.
    fallback = not short and len(covered) < len(seen) and len(initial) == limit
    if fallback:
        selected = initial
        covered = seen
        available = set(support) - {u.key for u in selected}
    trace = []
    found = set()
    for u in selected:
        trace.append(
            dict(
                id=u.key,
                via=sorted(support[u.key]),
                new_terms=len(hits[u.key] - found),
                status=u.status,
                parents=sorted({parent for parent, _ in paths[u.key]})[:4],
            )
        )
        found.update(hits[u.key])
    pool = selected + [bank.units[k] for k in sorted(available, key=lambda k: (-score(k), k))]
    trail = {
        k: dict(
            via=sorted(v),
            links=[dict(parent=parent, kind=via) for parent, via in sorted(paths[k])[:4]],
        )
        for k, v in support.items()
    }
    return Search(
        selected,
        pool,
        dict(
            version=VERSION,
            issues=[t for t, _ in routes],
            parts=len(parts),
            retry=retry,
            fallback=fallback,
            initial=[u.key for u in initial],
            ranked=trace,
            pool_size=len(pool),
            before=len(seen),
            after=len(covered),
            total=len(target),
            review_required=True,
        ),
        trail,
    )
