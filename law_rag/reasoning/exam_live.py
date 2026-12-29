"""Local Qwen3.5 multiple-choice inference. No key, network or answer replay."""

from .exam_embeddings import verify
import math
from .exam_evaluation import digest

MODEL = "unsloth/Qwen3.5-9B-GGUF"
REVISION = "3885219b6810b007914f3a7950a8d1b469d598a5"
WEIGHTS = "Qwen3.5-9B-Q4_K_M.gguf"
SHA256 = "03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8"
RUNTIME = "0.3.38"
FILES = {WEIGHTS: SHA256}
LABELS = "ABCD"


def prompt(row):
    if len(row) != 5 or not all(isinstance(x, str) and x.strip() and "<|" not in x for x in row):
        raise ValueError("expected a stem and four plain options")
    options = "\n".join(f"{k}. {v}" for k, v in zip(LABELS, row[1:], strict=True))
    return (
        "<|im_start|>system\n당신은 대한민국 형사소송법 전문가입니다. 다툼이 있으면 대법원 판례에 따르세요."
        " 문제에서 옳은 것과 옳지 않은 것 중 무엇을 요구하는지 확인하세요.<|im_end|>\n"
        f"<|im_start|>user\n{row[0]}\n{options}\n정답을 A, B, C, D 중 한 글자로만 답하세요.<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def probabilities(logits):
    if len(logits) != 4 or not all(math.isfinite(x) for x in logits):
        raise ValueError("invalid choice scores")
    scores = [math.exp(x - max(logits)) for x in logits]
    return [v / sum(scores) for v in scores]


class LocalModel:
    def __init__(self, path, threads, *, variant=None):
        if not 1 <= threads <= 128:
            raise ValueError("invalid thread count")
        if variant is None:
            verify(path, WEIGHTS, files=FILES, model=MODEL, revision=REVISION)
        else:
            verify(
                path,
                variant.WEIGHTS,
                files=variant.FILES,
                model=variant.MODEL,
                revision=variant.REVISION,
            )
        import llama_cpp

        if llama_cpp.__version__ != RUNTIME:
            raise RuntimeError("unexpected llama-cpp-python version")
        self.model = llama_cpp.Llama(
            model_path=str(path),
            n_ctx=3072,
            n_batch=512,
            n_threads=threads,
            n_threads_batch=threads,
            n_gpu_layers=0,
            verbose=False,
            seed=0,
        )
        self.ids = []
        for k in LABELS:
            ids = self.model.tokenize(k.encode(), add_bos=False)
            if len(ids) != 1:
                raise RuntimeError("label must be a single token")
            self.ids.append(ids[0])
        if len(set(self.ids)) != 4:
            raise RuntimeError("non-unique label tokens")

    def infer(self, text, *, bos=False):
        import llama_cpp

        tokens = self.model.tokenize(text.encode(), add_bos=False, special=True)
        if bos:
            if self.model.token_bos() < 0:
                raise ValueError("missing beginning of sequence")
            tokens.insert(0, self.model.token_bos())
        if len(tokens) >= self.model.n_ctx():
            raise ValueError("context overflow")
        self.model.reset()
        self.model._ctx.kv_cache_clear()
        self.model.eval(tokens)
        raw = llama_cpp.llama_get_logits_ith(self.model._ctx.ctx, -1)
        scores = [float(raw[i]) for i in self.ids]
        probabilities(scores)
        return dict(prompt=digest(text), tokens=len(tokens), logits=scores)
