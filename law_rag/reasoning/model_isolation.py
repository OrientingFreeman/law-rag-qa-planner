"""Isolate one proposition and its shared facts. A model rating cannot produce a proof."""

from .exam_deliberate import SUFFIX
from .exam_live import digest, probabilities
from .exam_variants import gemma_chat
from .exam_trial_models import MODELS
from .exam_judge_trials import pick

ARMS = ("A", "B", "C", "D", "E", "F")
NAMES = ("9b", "2b", "gemma3-4b")
LABELS = ("true", "false", "conditional", "insufficient")


def prompt(claim, context="", material=""):
    if not claim.strip() or any(
        token in text
        for text in (claim, context, material)
        for token in ("<|", "<start_of_turn>", "<end_of_turn>", "<bos>", "<eos>")
    ):
        raise ValueError("invalid isolated text")
    basis = "제시된 자료로" if material else "한국 형사소송법 지식으로"
    instruction = basis + " 진술 판정. A 참 B 거짓 C 조건 누락 D 근거 부족. 한 글자만."
    parts = [("자료", material), ("사실", context), ("진술", claim)]
    user = "\n".join(k + " " + s for k, s in parts if s)
    return (
        f"<|im_start|>system\n{instruction}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n"
        + SUFFIX
    )


def ranked_source(data, log):
    # A whole passage from the 175 BM25 channel only. No proof-selected text here.
    for key in log["retrieved"]["channels"]["bm25"]:
        unit = data["sources"][key]
        if not unit["day"] or unit["day"] > data["asof"]:
            raise ValueError("future source")
        if "@" not in key and 0 < len(unit["body"]) <= 420:
            return key, unit["body"]
    return None, ""


def request(tag, arm, claim, context="", material="", sources=()):
    if arm not in ARMS or (arm == "A") != (not material):
        raise ValueError("invalid treatment")
    return dict(id=tag, arm=arm, source=digest(sources), prompt=prompt(claim, context, material))


def render(job, name):
    if name not in NAMES:
        raise ValueError("unknown model")
    return gemma_chat(job["prompt"]) if name == "gemma3-4b" else job["prompt"]


def interpret(raw, text):
    if (
        raw["prompt"] != digest(text)
        or type(raw["tokens"]) is not int
        or not 0 < raw["tokens"] < 3072
    ):
        raise ValueError("unbound reading")
    v = pick(probabilities(raw["logits"]))
    return LABELS[3 if v is None else v]
