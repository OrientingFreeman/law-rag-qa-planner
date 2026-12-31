"""311. Offline constrained decoding for one isolated source span, never an answer."""

from math import isfinite
from .exam_live import LocalModel, digest, RUNTIME
from .exam_variants import MODELS

ARMS = ("2b", "9b")
WIDTHS = (4, 4, 4)


def prompt(text, titles):
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(titles) != 3
        or any(
            not isinstance(s, str) or not s.strip() or "<|" in s or "|>" in s
            for s in [text, *titles]
        )
    ):
        raise ValueError("invalid source")
    return (
        "<|im_start|>user\n판시 법리를 분석해 숫자 3개만 출력.\n"
        "조건: 1없음 2조건 3예외·한정 0불명\n"
        "결론: 1긍정 2부정 3의무 0불명\n"
        "관련 조문: "
        + " ".join(f"{i}{t}" for i, t in enumerate(titles, 1))
        + " 0불명\n"
        + text
        + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n["
    )


def choose(row):
    if (
        type(row) != list
        or len(row) != 4
        or any(type(v) not in (float, int) or not isfinite(v) for v in row)
    ):
        raise ValueError("invalid logits")
    top = max(row)
    return row.index(top) if row.count(top) == 1 else 0


def decode(text, titles, packet):
    if (
        not isinstance(packet, dict)
        or set(packet) != {"prompt", "tokens", "logits"}
        or packet["prompt"] != digest(prompt(text, titles))
        or type(packet["tokens"]) != int
        or not 1 <= packet["tokens"] < 3072
        or type(packet["logits"]) != list
        or len(packet["logits"]) != len(WIDTHS)
    ):
        raise ValueError("unbound or malformed proposal")
    return tuple(choose(row) for row in packet["logits"])


class Reader:
    def __init__(self, folder, arm, threads):
        if arm not in ARMS:
            raise ValueError("unknown model")
        v = MODELS[arm]
        self.model = LocalModel(folder / v.WEIGHTS, threads, variant=v).model
        self.ids = [self.encode(str(i))[0] for i in range(4)]
        if len(set(self.ids)) != 4 or any(
            self.encode(str(i)) != [tid] for i, tid in enumerate(self.ids)
        ):
            raise ValueError("digit vocabulary")

    def encode(self, text):
        return self.model.tokenize(text.encode(), add_bos=False, special=True)

    def infer(self, text, titles):
        import llama_cpp

        m = self.model
        p = prompt(text, titles)
        tokens = self.encode(p)
        sep = self.encode(",")
        length = len(tokens) + (len(sep) + 1) * (len(WIDTHS) - 1)
        if length >= m.n_ctx():
            raise ValueError("input too long")
        m.reset()
        m._ctx.kv_cache_clear()
        m.eval(tokens)
        logits = []
        for i in range(len(WIDTHS)):
            raw = llama_cpp.llama_get_logits_ith(m._ctx.ctx, -1)
            row = [float(raw[j]) for j in self.ids]
            label = choose(row)
            logits.append(row)
            if i + 1 < len(WIDTHS):
                m.eval([self.ids[label], *sep])
        return dict(prompt=digest(p), tokens=length, logits=logits)
