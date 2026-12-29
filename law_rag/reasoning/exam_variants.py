"""Pinned local alternatives sharing the same Qwen3.5 tokenizer conventions."""

from dataclasses import dataclass
from . import exam_live
from .exam_deliberate import deliberate, structured


@dataclass(frozen=True)
class Variant:
    MODEL: str
    REVISION: str
    WEIGHTS: str
    SHA256: str
    size: int

    @property
    def FILES(self):
        return {self.WEIGHTS: self.SHA256}


MODELS = {
    "9b": Variant(
        exam_live.MODEL, exam_live.REVISION, exam_live.WEIGHTS, exam_live.SHA256, 5680522464
    ),
    "2b": Variant(
        "unsloth/Qwen3.5-2B-GGUF",
        "f6d5376be1edb4d416d56da11e5397a961aca8ae",
        "Qwen3.5-2B-Q4_K_M.gguf",
        "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223",
        1280835840,
    ),
}


class Local:
    def __init__(self, directory, name, threads, think_tokens=0, steps=False):
        v = MODELS[name]
        self.config = dict(
            provider="local",
            model=name,
            weights=v.SHA256,
            runtime=exam_live.RUNTIME,
            threads=threads,
        )
        if type(think_tokens) != int or not 0 <= think_tokens <= 2048:
            raise ValueError("invalid thinking budget")
        if think_tokens:
            self.config["think_tokens"] = think_tokens
        if steps:
            self.config["steps"] = True
        self.backend = exam_live.LocalModel(directory / v.WEIGHTS, threads, variant=v)

    def answer(self, text):
        if self.config.get("steps"):
            text = structured(text)
        budget = self.config.get("think_tokens")
        result = deliberate(self.backend, text, budget) if budget else self.backend.infer(text)
        scores = result["logits"]
        label = scores.index(max(scores)) + 1 if scores.count(max(scores)) == 1 else None
        return dict(
            choice=label,
            input_tokens=result["tokens"],
            output_tokens=result.get("generated", 0),
            **(dict(stop=result["stop"]) if budget else {}),
            status="ok" if label else "tie",
        )
