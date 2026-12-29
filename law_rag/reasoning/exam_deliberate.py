"""Bounded native Qwen3.5 generation. Retain only timing, counts and the selected label."""

from .exam_live import probabilities

SUFFIX = "<think>\n\n</think>\n\n"
STEPS = (
    "발문의 요구 방향을 확인하고, 쟁점별 법적 요건과 예외를 구분하세요. "
    "각 보기의 사실관계에 적용한 뒤 오답 후보를 소거하고 마지막에 부정 표현을 재확인하세요."
)


def structured(text):
    marker = "<|im_end|>\n<|im_start|>user\n"
    if text.count(marker) != 1:
        raise ValueError("expected a Qwen instruction")
    return text.replace(marker, " " + STEPS + marker)


def bounded(model, tokens, end, closing, limit, next_token):
    if not 1 <= limit <= 2048 or len(tokens) + limit + len(closing) >= model.n_ctx():
        raise ValueError("invalid thinking budget or context overflow")
    model.reset()
    model._ctx.kv_cache_clear()
    model.eval(tokens)
    count = 0
    stop = "limit"
    for _ in range(limit):
        token = next_token()
        if token in (end, model.token_eos()):
            stop = "closed" if token == end else "eos"
            break
        model.eval([token])
        count += 1
    model.eval(closing)
    return count, stop


def deliberate(backend, text, limit):
    import llama_cpp
    import numpy as np

    model = backend.model

    def encode(s):
        return model.tokenize(s.encode(), add_bos=False, special=True)

    if not text.endswith(SUFFIX):
        raise ValueError("missing Qwen3.5 prefix")
    tokens = encode(text[: -len(SUFFIX)] + "<think>\n")
    closing = encode("\n</think>\n\n")
    end = encode("</think>")
    if len(end) != 1 or end[0] not in closing:
        raise ValueError("unsupported reasoning delimiter")

    def logits():
        return llama_cpp.llama_get_logits_ith(model._ctx.ctx, -1)

    def greedy():
        values = np.ctypeslib.as_array(logits(), shape=(model.n_vocab(),))
        return int(values.argmax())

    count, stop = bounded(model, tokens, end[0], closing, limit, greedy)
    raw = logits()
    scores = [float(raw[i]) for i in backend.ids]
    probabilities(scores)
    return dict(tokens=len(tokens), logits=scores, generated=count, stop=stop)
