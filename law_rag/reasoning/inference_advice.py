"""Local Qwen selects a retrieval focus, never polarity or legal effect."""

from dataclasses import dataclass, asdict
import math
import re
from .exam_claims import ROLES
from .exam_live import LocalModel, digest
from .exam_variants import MODELS
from .inference_facts import Facts

VARIANT = MODELS["2b"]


@dataclass(frozen=True)
class Focus:
    kind: str
    span: tuple

    def extract(self, text):
        a, b = self.span
        if not 0 <= a < b <= len(text):
            raise ValueError("invalid search span")
        return text[a:b]


def options(text):
    if "<|" in text or not 5 < len(text) <= 500:
        return ()
    boundary = re.search(r"경우(?:에만|에는|에도)?|때에(?:는|만)|하더라도|하여야만|라면", text)
    actor = list(re.finditer(rf"({ROLES})[은는이가](?=\s|$)", text))
    if not boundary or not actor or boundary.end() >= len(text) - 4:
        return ()
    return (
        Focus("actor", actor[-1].span(1)),
        Focus("premise", (0, boundary.end())),
        Focus("consequence", (boundary.end(), len(text))),
    )


def prompt(text):
    choices = options(text)
    if len(choices) != 3:
        raise ValueError("unsupported advisory query")
    return (
        "<|im_start|>system\n법률 검색어를 고른다. 진위는 판단하지 않는다.<|im_end|>\n"
        "<|im_start|>user\n"
        + text
        + "\n판례 검색에서 우선 확인할 부분은? A 행위자 B 조건 C 효과 D 불명확. 한 글자만.<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def advice(text, response):
    if set(response) != {"prompt", "logits", "tokens"} or response["prompt"] != digest(
        prompt(text)
    ):
        raise ValueError("unexpected model payload")
    scores = response["logits"]
    if len(scores) != 4 or not all(type(x) in (int, float) and math.isfinite(x) for x in scores):
        raise ValueError("invalid local scores")
    if type(response["tokens"]) != int or not 0 < response["tokens"] < 3072:
        raise ValueError("token count")
    winner = scores.index(max(scores))
    if winner == 3 or scores.count(max(scores)) != 1:
        return None
    return options(text)[winner]


def plan(text, context, packet, concepts):
    focus = advice(text, packet) if packet else None
    if not focus:
        return dict(scope=None, ids=[])
    raw = focus.extract(text)
    f = Facts(context)
    return dict(
        scope=asdict(focus),
        quote=digest(raw),
        events=len(f.observations),
        ids=sorted({a["id"] for a in concepts.search(raw)}),
    )


def local(folder, threads=2):
    return LocalModel(folder / VARIANT.WEIGHTS, threads, variant=VARIANT)
