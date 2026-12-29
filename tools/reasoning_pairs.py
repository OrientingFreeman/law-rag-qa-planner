"""Independent binary prompts and development-only temperature selection."""

import argparse
from pathlib import Path
import json, re
from hashlib import sha256
from tools.prepare_reasoning import SPLIT, digest, extract
from tools.hybrid_exam import Checkpoints, LocalModel, save
from law_rag.reasoning.exam_decisions import layout_for, fit
from law_rag.reasoning.exam_live import SHA256, RUNTIME


def query(body, day, authority=""):
    if not body.strip() or "<|" in body + authority:
        raise ValueError("invalid prompt content")
    hint = f"관련 자료 (적용 요건이 다를 수 있음)\n{authority}\n" if authority else ""
    return (
        "<|im_start|>system\n대한민국 형사소송법의 조문과 대법원 판례에 따라 주어진 진술 하나의 진위를 판단하세요. 예외와 부정 표현에 유의하세요.<|im_end|>\n"
        f"<|im_start|>user\n{day} 기준\n{hint}진술: {body}\nA. 옳다\nB. 옳지 않다\nA 또는 B 한 글자만 답하세요.<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def key_marks(raw, count):
    text = raw.decode()
    table = re.findall(r'<td class="ans">([①-④])</td>', text)
    marked = re.findall(r'<ol class="qc">(.*?)</ol>', text, re.S)
    check = [re.findall(r'<li class="ok"><span class="m">([①-④])</span>', s) for s in marked]
    if len(table) != count or check != [[x] for x in table]:
        raise ValueError("inconsistent key")
    return ["①②③④".index(x) + 1 for x in table]


def development(page):
    raw = page.read_bytes()
    meta = json.loads(SPLIT.read_text())
    if sha256(raw).hexdigest() != meta["controls"]["2016"]:
        raise ValueError("development paper only")
    rows = extract(raw, 20)
    keys = key_marks(raw, 20)
    selected = []
    for i, row in enumerate(rows, 1):
        layout = layout_for(row)
        if (
            layout.kind == "single"
            and "가장" not in row[0]
            and i not in meta["papers"]["2016"]["overlaps"]
        ):
            selected.extend(
                (query(x, "2016년"), t)
                for x, t in zip(layout.claims, layout.patterns[keys[i - 1] - 1], strict=True)
            )
            if len(selected) == 16:
                break
    if len(selected) != 16:
        raise ValueError("not enough development claims")
    return selected


def main():
    p = argparse.ArgumentParser()
    for k in ("page", "weights", "cache", "output"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    samples = development(a.page)
    model = Checkpoints(
        LocalModel(a.weights, 8), a.cache, dict(weights=SHA256, threads=8, runtime=RUNTIME)
    )
    pairs = []
    for i, (text, label) in enumerate(samples):
        x, y, *_ = model.infer(text)["logits"]
        pairs.append((x - y, label))
        print(i + 1, flush=True)
    save(
        a.output,
        dict(fit=fit(pairs), n=len(pairs), sample=digest(samples), responses=digest(pairs)),
    )


if __name__ == "__main__":
    main()
