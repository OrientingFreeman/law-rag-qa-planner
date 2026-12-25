"""Local concept vectors for discovery. Only a complete aligned claim is evidence."""

from collections import Counter, defaultdict
from functools import lru_cache
from math import log, sqrt, isfinite
import re

from .exam_knowledge import NORMS, compare
from .exam_semantic import RELATIONS, clean, lex, resolve, ENDINGS
from .exam_cases import EXAMPLES
from .exam_alignment import FRAMES, projections, paraphrase, derive

# Retrieval may bridge broader terms. These rewrites never license inference.
FAMILIES = (
    "증거신청 증거를신청 증거채택",
    "공판조서 공판기록 재판기록",
    "열람등사 열람 복사 기록접근",
    "거부 거절 불응 응하지",
    "진술조서 진술서 진술기록",
    "늦어지 기간경과 지연 기한경과",
    "형사절차 형사재판 형사소송",
    "압수 수색 압수수색 강제처분 압수물 압수영장",
    "체포 구속 체포구속 신체구속 신체의자유",
    "조력 변호인 국선변호인 변호사 변호인선임",
    "재정신청 재정결정 공소제기결정 기소강제",
    "환부 가환부 돌려 반환 압수물반환",
    "재심 재심청구 재심개시 재심사유",
    "공판기일 재판날짜 공판날짜 재판기일",
    "불이익변경 형량증가 형을높 증형 중형 가중처벌",
    "공소장변경 공소사실변경 공소사실추가 공소장수정",
    "증거능력 증거로 증거가 증거사용 증거채택",
    "고소취소 고소철회 고소를취소 고소를철회",
    "상소 항고 항소 상고 불복",
    "유죄 무죄 형사판결",
    "기피 제척 불공평 공정성",
    "관할 이송 병합심리 재배당",
    "국민참여재판 배심원 배심재판",
    "기소 공소제기 소추",
    "공소시효 시효정지 시효완성 시효만료",
    "열람등사 증거개시 기록복사 기록열람",
    "법정대리인 미성년자 친권자",
    "선임비용 빈곤 경제적어려움 자력부족",
    "피의자신문조서 피신조서 신문조서",
    "무죄추정 무죄로추정 유죄확정전",
    "임의제출 자진제출 자발적제출",
    "입증책임 증명책임 거증책임",
)
FAMILIES = tuple(tuple(x.split()) for x in FAMILIES)

# Only equivalences in a supported frame. Preserve actors, quantifiers, exceptions,
# connecting clauses, and all digits except explicit one-week/day conversions.
EQUIV = (
    ("검사가공소를제기", "검사가기소"),
    ("공소제기", "기소"),
    ("제1심", "1심"),
    ("제2심", "2심"),
    ("형사소송법상", "형사소송법에따라"),
    ("입증책임", "증명책임"),
    ("거증책임", "증명책임"),
    ("증거로사용", "증거로"),
    ("구두로", "구술로"),
    ("한경우에는", "한경우"),
    ("하는경우에는", "하는경우"),
    ("한때에는", "한경우"),
    ("하는때에는", "하는경우"),
    ("에의하여", "에따라"),
    ("날로부터", "날부터"),
    ("하지아니하", "하지않"),
    ("하지아니한", "하지않은"),
    ("하지아니한다", "하지않는다"),
    ("하지아니하고", "하지않고"),
    ("하지아니하였다", "하지않았다"),
    ("하여야", "해야"),
    ("일주일이내", "7일이내"),
    ("1주일이내", "7일이내"),
    ("이의유무", "이의여부"),
    ("압수와수색", "압수수색"),
    ("피고인과검사쌍방", "검사와피고인쌍방"),
    ("피고인과검사모두", "검사와피고인쌍방"),
    ("처벌을희망하지않는다는의사표시", "처벌불원의사표시"),
    ("사법경찰관이작성한", "사법경찰관작성"),
    ("변호인을선임", "변호인선임"),
    ("법정대리인의동의", "법정대리인동의"),
)
EQUIV = tuple(sorted(EQUIV, key=lambda p: -len(p[0])))


def normalize(text):
    s = lex(clean(text)).replace("“", "").replace("”", "")
    for old, new in EQUIV:
        s = s.replace(old, new)
    return s


def features(text):
    s = paraphrase(normalize(text))
    result = Counter()
    for n in (2, 3):
        result.update({s[i : i + n]: 1 for i in range(len(s) - n + 1)})
    for family in FAMILIES:
        if any(word in s for word in family):
            result["#" + family[0]] = 2.4
    return result


def unit_vector(vector):
    v = [float(x) for x in vector]
    if not v or not all(isfinite(x) for x in v):
        raise ValueError("invalid embedding")
    norm = sqrt(sum(x * x for x in v)) or 1
    return [x / norm for x in v]


def domain(key):
    return key.split(".")[1] if key in RELATIONS else "general"


# Expose only bounded marker vocabulary, never the input or the example text.
# Differences are review prompts. They are not a contradiction classifier.
MARKERS = {
    "actors": r"사법경찰관|검사장|검사(?!장)|재판장|법원|법관|판사|피고인|피의자|법정대리인|변호인|배심원|신청인|피해자|증인",
    "quantities": r"[0-9]{1,6}(?:시간|개월|일|회|명|년|만원|원|인)(?:이내|이상|이하|미만|초과)?",
    "conditions": r"제외|특별한사정|원칙|예외|때에만|경우에만|한하여|반드시|불구하고|전까지|이후|기소전|기소후",
    "negation": r"불허|위법|무효|금지|없|못|않|아니",
}


def contrast(text, key):
    norm = NORMS[key]
    query = normalize(text)
    forms = EXAMPLES.get(key) or (
        " ".join((norm.actor, norm.condition, norm.effect, norm.expected)),
    )
    if len(forms) > 1:
        tokens = set(features(query))
        other = max(
            forms,
            key=lambda t: len(tokens.intersection(features(t))) / len(tokens.union(features(t))),
        )
    else:
        other = forms[0]
    other = normalize(other.split("@")[0])
    differences = {}
    for group, pattern in MARKERS.items():
        a, b = set(re.findall(pattern, query)), set(re.findall(pattern, other))
        if a != b:
            differences[group] = {"query_only": sorted(a - b), "candidate_only": sorted(b - a)}
    return differences


def retrieval_audit(model_dir=None):
    """Remove every example and all role expansions before ranking each form."""
    retriever = local_index(model_dir, include_examples=False)
    hits = Counter()
    for topic, forms in EXAMPLES.items():
        for form in forms:
            ranked = [key for key, _ in retriever.rank(form.split("@")[0])]
            hits["total"] += 1
            for k in (1, 3, 5, 12):
                hits[f"top_{k}"] += topic in ranked[:k]
    return dict(hits)


class Index:
    """Immutable inverted TF-IDF index. Optional locally supplied dense encoder."""

    def __init__(self, encoder=None, *, include_examples=True):
        self.keys = sorted(NORMS)
        self.encoder = encoder
        self.postings = defaultdict(list)
        texts = []
        metadata = []
        for key in self.keys:
            n = NORMS[key]
            metadata.append(" ".join((n.actor, n.condition, n.effect)))
            terms = (*FRAMES.get(key, ()), *EXAMPLES.get(key, ())) if include_examples else ()
            texts.append(" ".join((metadata[-1], *terms)).replace("@", " "))
        docs = [features(t) for t in texts]
        freq = Counter(t for d in docs for t in d)
        self.idf = {t: 1 + log((1 + len(docs)) / (1 + n)) for t, n in freq.items()}
        self.descriptions = defaultdict(list)
        for i, t in enumerate(metadata):
            for term, weight in self.vector(features(t)).items():
                self.descriptions[term].append((i, weight))
        for i, d in enumerate(docs):
            for term, weight in self.vector(d).items():
                self.postings[term].append((i, weight))
        if encoder is not None:
            self.dense = self.encode(texts)
            if len({len(row) for row in self.dense}) != 1:
                raise ValueError("inconsistent embedding size")

    def encode(self, texts):
        rows = [unit_vector(row) for row in self.encoder.encode(texts, show_progress_bar=False)]
        if len(rows) != len(texts):
            raise ValueError("incomplete embeddings")
        return rows

    def vector(self, terms):
        weights = {t: w * self.idf[t] for t, w in terms.items() if t in self.idf}
        length = sqrt(sum(w * w for w in weights.values())) or 1
        return {t: w / length for t, w in weights.items()}

    def rank(self, text, scope=None):
        if not text.strip():
            return []
        scores = Counter()
        short = Counter()
        for term, weight in self.vector(features(text)).items():
            for i, value in self.postings[term]:
                scores[i] += value * weight
            for i, value in self.descriptions.get(term, ()):
                short[i] += value * weight
        for i, v in short.items():
            scores[i] = max(v, scores[i])
        if self.encoder is not None:
            query = self.encode([text])[0]
            for i, row in enumerate(self.dense):
                cosine = sum(a * b for a, b in zip(query, row, strict=True))
                scores[i] = 0.6 * scores[i] + 0.4 * max(0, cosine)
        return sorted(
            (
                (self.keys[i], round(min(v, 1), 6))
                for i, v in scores.items()
                if v > 0 and (scope is None or domain(self.keys[i]) == scope)
            ),
            key=lambda x: (-x[1], x[0]),
        )

    def search(self, text, year=None, limit=5, scope=None):
        if not 1 <= limit <= 25:
            raise ValueError("limit must be 1..25")
        results = []
        for key, score in self.rank(text, scope)[:limit]:
            norm = NORMS[key]
            row = compare(key, norm.expected, year)
            results.append(
                dict(
                    topic=key,
                    scope=domain(key),
                    score=score,
                    actor=norm.actor,
                    condition=norm.condition,
                    effect=norm.effect,
                    expected=norm.expected,
                    references=row["references"],
                    date_hold=row["date_hold"],
                    review_differences=contrast(text, key),
                )
            )
        return results


@lru_cache(maxsize=1)
def index():
    return Index()


PREDICATES = ENDINGS + [
    (mode, sign, re.compile("(?:" + suffix + ")$"))
    for mode, positive, negative in (
        ("상실", "없다", "없는것은아니다|없다고할수는?없다"),
        ("다툼", "다툴수있다", "다툴수없다"),
        ("여부", "수있다", "수없다"),
    )
    for sign, suffix in (("+", positive), ("-", negative))
]


def readings(text):
    """Decompose a terminal predicate, never an embedded negation."""
    s = normalize(text)
    yield s, True
    for mode, sign, end in PREDICATES:
        if m := end.search(s):
            yield s[: m.start()] + "@" + mode, sign == "+"


def compile_examples():
    lookup = defaultdict(set)
    for key, items in EXAMPLES.items():
        if key not in NORMS:
            raise ValueError(key)
        for item in items:
            lookup[normalize(item)].add(key)
    for key, item in projections():
        lookup[paraphrase(normalize(item))].add(key)
    return lookup


PROJECTIONS = compile_examples()
ROLE_KEYS = frozenset(paraphrase(normalize(item)) for _, item in projections())


def align(text, year):
    """Retrieve first, then require a full semantic alignment within the shortlist."""
    if "@" in text or not text.strip():
        return []
    if steps := derive(normalize(text), year):
        return steps
    ranks = dict(index().rank(text, "general")[:12])
    if not ranks:
        return []
    matches = set()
    roles = set()
    for token, affirmed in readings(text):
        for key in PROJECTIONS.get(token, set()) | PROJECTIONS.get(paraphrase(token), set()):
            matches.add((key, affirmed))
            if paraphrase(token) in ROLE_KEYS:
                roles.add(key)
    for key, sign in resolve(normalize(text), "general"):
        matches.add((key, sign == "+"))
    if len(matches) > 1:
        return None
    if not matches:
        return []
    key, affirmed = matches.pop()
    if key not in ranks:
        return []
    result = compare(key, "긍정" if affirmed else "부정", year)
    method = "role" if key in roles else "normalized"
    result.update(similarity=ranks[key], rank=list(ranks).index(key) + 1, alignment=method)
    return [result]


def local_index(path, *, include_examples=True):
    if path is None:
        return index() if include_examples else Index(include_examples=False)
    if not path.is_dir():
        raise ValueError("expected a local sentence-transformers model directory")
    if (path / "model_quantized.onnx").exists():
        from .exam_embeddings import MiniLM

        return Index(MiniLM(path), include_examples=include_examples)
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise ValueError("install the ml extra to load an optional local encoder") from exc
    return Index(
        SentenceTransformer(str(path.resolve()), local_files_only=True, trust_remote_code=False),
        include_examples=include_examples,
    )
