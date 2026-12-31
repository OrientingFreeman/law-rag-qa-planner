"""Grammar-constrained JSON. Qwen assigns source roles, never a verdict."""

from math import isfinite
from .exam_live import LocalModel, RUNTIME, digest
from .exam_variants import MODELS
from .extract_schema import parts, document, LABELS

VARIANTS = ("2b", "9b")
THREADS = 2


def prompt(text):
    blocks = parts(text)
    if len(blocks) > 12:
        raise ValueError("too many clauses")
    return (
        "<|im_start|>user\n구절별 역할 번호를 순서대로 JSON 배열로. 1조건 2법적효과 3예외 4사건사실 5설명 0불명\n"
        + "\n".join("· " + p.read(text).strip() for p in blocks)
        + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        + '{"roles":['
    )


def winner(row):
    if (
        type(row) != list
        or len(row) != len(LABELS)
        or not all(type(v) in (float, int) and isfinite(v) for v in row)
    ):
        raise ValueError("invalid token scores")
    return row.index(max(row)) if row.count(max(row)) == 1 else 0


def unpack(text, kind, packet):
    if (
        not isinstance(packet, dict)
        or set(packet) != {"prompt", "tokens", "logits"}
        or type(packet["logits"]) != list
        or packet["prompt"] != digest(prompt(text))
        or type(packet["tokens"]) != int
        or not 0 < packet["tokens"] < 3072
    ):
        raise ValueError("unbound output")
    return document(text, kind, [winner(row) for row in packet["logits"]])


class Extractor:
    def __init__(self, folder, name):
        if name not in VARIANTS:
            raise ValueError("unsupported variant")
        v = MODELS[name]
        self.model = LocalModel(folder / v.WEIGHTS, THREADS, variant=v).model
        self.ids = [self.encode(str(i))[0] for i in range(len(LABELS))]
        if len(set(self.ids)) != len(LABELS) or any(
            self.encode(str(i)) != [tid] for i, tid in enumerate(self.ids)
        ):
            raise ValueError("invalid digit tokens")

    def encode(self, s):
        return self.model.tokenize(s.encode(), add_bos=False, special=True)

    def infer(self, text):
        import llama_cpp

        m = self.model
        p = prompt(text)
        tokens = self.encode(p)
        comma = self.encode(",")
        n = len(parts(text))
        if len(tokens) + (1 + len(comma)) * n >= m.n_ctx():
            raise ValueError("overflow")
        m.reset()
        m._ctx.kv_cache_clear()
        m.eval(tokens)
        logits = []
        for i in range(n):
            raw = llama_cpp.llama_get_logits_ith(m._ctx.ctx, -1)
            row = [float(raw[j]) for j in self.ids]
            idx = winner(row)
            logits.append(row)
            if i + 1 < n:
                m.eval([self.ids[idx], *comma])
        return dict(
            prompt=digest(p), tokens=len(tokens) + (n - 1) * (1 + len(comma)), logits=logits
        )


def deterministic(text, kind):
    """A transparent role-only comparator. No change to 215 verdicts."""
    import re

    roles = []
    exception = False
    for p in parts(text):
        s = p.read(text).strip().rstrip(",")
        exception = exception or s.startswith(("다만", "그러나"))
        if exception:
            roles.append(3)
        elif re.search("이 사건|원심은|피고인은 .+하였다", s):
            roles.append(4)
        elif s.endswith(("므로", "이유로")):
            roles.append(5)
        elif s.endswith(("다.", "다", "다。")):
            roles.append(2)
        else:
            roles.append(1)
    return document(text, kind, roles)
