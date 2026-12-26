"""Optional local KLUE pair classifier, pinned to a single CPU checkpoint."""

import math
import re
from .exam_entailment import LABELS, parse
from .exam_embeddings import verify

MODEL = "Huffon/klue-roberta-base-nli"
REVISION = "3778d23ecb30a63babb17f5efb37b1493b08d975"
FILES = {
    "config.json": "fb4b53cb02bcc11f75431cbccafc7747ef5bda1841b667c3e16133ab86a5dcde",
    "pytorch_model.bin": "f8d70a766c0561bcd7fbd115d82a559cfd6d235af6294b0ccf03828f2e09b3a0",
    "tokenizer.json": "c0000d13c6b4136b2290abdd30bcf51c1c4d87353aa3c5d1640d003484516afe",
}


def verify_model(directory):
    for name in FILES:
        verify(directory / name, name, files=FILES, model=MODEL, revision=REVISION)


class KoreanNLI:
    def __init__(self, directory):
        verify_model(directory)
        try:
            import torch
            from tokenizers import Tokenizer
            from transformers import RobertaConfig, RobertaForSequenceClassification
        except ImportError as e:
            raise ValueError("install the exam-nli extra to run KLUE locally") from e
        self.torch = torch
        config = RobertaConfig.from_json_file(str(directory / "config.json"))
        if tuple(config.id2label[i].lower() for i in range(3)) != LABELS:
            raise ValueError("unexpected classification labels")
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        self.limit = config.max_position_embeddings - config.pad_token_id - 1
        self.model = RobertaForSequenceClassification.from_pretrained(
            str(directory / "pytorch_model.bin"),
            config=config,
            local_files_only=True,
            use_safetensors=False,
            weights_only=True,
        ).eval()

    def predict(self, pairs):
        torch = self.torch
        result = []
        # The last word may reverse polarity. Never classify truncated input.
        for start in range(0, len(pairs), 8):
            batch = pairs[start : start + 8]
            rows = [
                self.tokenizer.encode(a, b).ids if len(a) + len(b) <= 4096 else [] for a, b in batch
            ]
            selected = [i for i, row in enumerate(rows) if 0 < len(row) <= self.limit]
            output = [dict(label=None, hold="length") for _ in rows]
            if selected:
                ids = torch.nn.utils.rnn.pad_sequence(
                    [torch.tensor(rows[i]) for i in selected],
                    batch_first=True,
                    padding_value=self.model.config.pad_token_id,
                )
                # This checkpoint's configured pad ID is the tokenizer's
                # [UNK]. Keep every real token visible, including unknowns.
                lengths = torch.tensor([len(rows[i]) for i in selected])
                mask = torch.arange(ids.shape[1])[None, :] < lengths[:, None]
                with torch.inference_mode():
                    logits = self.model(input_ids=ids, attention_mask=mask).logits
                    for i, scores in zip(selected, logits.softmax(-1).tolist(), strict=True):
                        if not all(math.isfinite(v) for v in scores):
                            raise ValueError("nonfinite classifier scores")
                        output[i] = dict(
                            label=LABELS[scores.index(max(scores))],
                            scores=dict(zip(LABELS, scores, strict=True)),
                        )
            result.extend(output)
        return result


# Lightweight experimental head. No exam keys, KB identifiers or rule predictions
# are supplied as features. Fit only on role and modality perturbations of statutes.
FORCES = ("허용", "금지", "의무", "의무없음")


def features(pair, out):
    a, b = pair
    p, h = parse(a), parse(b)
    same = bool(p and h and p.body == h.body)

    def grams(s):
        s = re.sub(r"\s+", "", s)
        return {s[i : i + 3] for i in range(len(s) - 2)}

    x, y = grams(a), grams(b)
    return [
        1,
        *[out["scores"][k] for k in LABELS],
        len(x & y) / max(1, len(x | y)),
        int(same),
        int(re.findall(r"\d+", a) != re.findall(r"\d+", b)),
        *[int(same and p.force == i and h.force == j) for i in FORCES for j in FORCES],
    ]


class LegalHead:
    """Ridge classifier on frozen model scores and legal form features, for evaluation."""

    def __init__(self, model, training):
        import numpy as np

        self.model = model
        pairs, labels = zip(*training, strict=True)
        scores = model.predict(pairs)
        x = np.array([features(p, s) for p, s in zip(pairs, scores, strict=True)])
        y = np.eye(3)[[LABELS.index(label) for label in labels]]
        self.weights = np.linalg.solve(x.T @ x + np.eye(x.shape[1]), x.T @ y)

    def predict(self, pairs):
        return self.adjust(pairs, self.model.predict(pairs))

    def adjust(self, pairs, outputs):
        result = []
        for pair, out in zip(pairs, outputs, strict=True):
            if out.get("hold"):
                result.append(out)
                continue
            scores = (features(pair, out) @ self.weights).tolist()
            result.append(
                dict(
                    label=LABELS[scores.index(max(scores))],
                    margins=dict(zip(LABELS, scores, strict=True)),
                )
            )
        return result
