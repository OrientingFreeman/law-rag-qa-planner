"""247. Re-rank the union of two frozen top-20 lists. Never vote from similarity."""

from hashlib import sha256

from .embed_passage232 import title
from .run_passage232 import LOCK, checked, read, digest, assertions
from .run_structure226 import validate

REVISION = "woong0322/ko-legal-sbert-finetuned@16b5211ddc371d2739d1ec45e9ec4dd023b494c6"
FILES = {
    "model.safetensors": "35c4513f5d88d032b7c1c417956896d46f93d919799a0e1323ad471273dcba54",
    "tokenizer.json": "86d28c91acaeae29a2166628952b6a497085d34f2b6389e296eba7e52088be7e",
    "config.json": "f56f2274c70147f98b832b96614d8647ce2c52c411c5c403a3012909a1875d38",
    "1_Pooling/config.json": "1c8bc7bd750c5c20d8707f1c5c578f5d69bb3d1d5ebcf4b2fde5128de154ec1c",
    "sentence_bert_config.json": "ec8e29d6dcb61b611b7d3fdd2982c4524e6ad985959fa7194eacfb655a8d0d51",
}


class Legal:
    def __init__(self, folder):
        import torch, tokenizers, transformers, safetensors
        from transformers import BertModel, BertConfig
        from safetensors.torch import load_file

        for name, checksum in FILES.items():
            if sha256((folder / name).read_bytes()).hexdigest() != checksum:
                raise ValueError("model drift")
        self.runtime = [m.__version__ for m in (torch, tokenizers, transformers, safetensors)]
        self.tokenizer = tokenizers.Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        self.model = BertModel(BertConfig.from_json_file(str(folder / "config.json")))
        self.model.load_state_dict(load_file(folder / "model.safetensors"), strict=True)
        self.model.eval()
        self.cache = {}

    def encode(self, values):
        import torch

        tokens = self.tokenizer.encode_batch(values)
        mask = torch.tensor([t.attention_mask for t in tokens])
        with torch.inference_mode():
            x = self.model(
                input_ids=torch.tensor([t.ids for t in tokens]), attention_mask=mask
            ).last_hidden_state
            means = (x * mask.unsqueeze(-1)).sum(1) / mask.sum(1, keepdim=True)
            if not torch.isfinite(means).all() or (means.norm(dim=1) == 0).any():
                raise ValueError("invalid sentence")
            return torch.nn.functional.normalize(means)

    def index(self, docs, keys):
        todo = sorted(keys - self.cache.keys(), key=lambda k: (len(title(docs[k])), k))
        for i in range(0, len(todo), 8):
            block = todo[i : i + 8]
            self.cache.update(zip(block, self.encode([title(docs[k]) for k in block]), strict=True))

    def score(self, text, keys):
        q = self.encode([text])[0]
        return {k: round(float(q @ self.cache[k]), 6) for k in keys}


def order(ranks, scores):
    keys = set(ranks["bm25"]) | set(ranks["dense"])
    if keys != scores.keys() or not keys:
        raise ValueError("different candidate pool")
    ko = sorted(keys, key=lambda k: (-scores[k], k))
    # Equal-weight reciprocal rank fusion with the original sparse ordering.
    weight = {k: 0.0 for k in keys}
    for arm in (ko, ranks["bm25"]):
        for pos, k in enumerate(arm, 1):
            weight[k] += 1 / (60 + pos)
    return dict(**ranks, legal=ko[:20], fusion=sorted(keys, key=lambda k: (-weight[k], k))[:20])


def rerank(batch, docs, search, model):
    y = str(batch["year"])
    day = validate(batch)
    data = checked(search / f"search{y}", read(LOCK)["searches"][y])
    claims = dict(assertions(batch))
    inputs = {}
    for k, row in data["results"].items():
        identity = row["query"]["identity"]
        d = claims[k]
        keys = set(row["ranks"]["bm25"]) | set(row["ranks"]["dense"])
        if (
            data["day"] != day
            or d["context"]
            or identity != digest(d["claim"])
            or identity in inputs
            or any(docs[i]["day"] > day for i in keys)
        ):
            raise ValueError("unbound retrieval")
        inputs[identity] = (d["claim"], row["ranks"], keys)
    model.index(docs, set().union(*(v[2] for v in inputs.values())))
    return {i: order(ranks, model.score(text, keys)) for i, (text, ranks, keys) in inputs.items()}


def build(pool, court, search, model_dir, out):
    from .run_compound244 import private, PIN, persist

    private(out)
    docs = checked(court / "court", PIN)
    model = Legal(model_dir)
    for y in (2019, 2020):
        batch = read(pool / str(y))
        if batch["year"] != y:
            raise ValueError("wrong development cohort")
        ranks = rerank(batch, docs, search, model)
        print(y, len(ranks), digest(ranks), flush=True)
        persist(
            out / f"rank{y}",
            dict(
                year=y,
                model=REVISION,
                runtime=model.runtime,
                batch=digest(batch),
                source=digest(read(LOCK)),
                ranks=ranks,
            ),
        )


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    p = argparse.ArgumentParser(description=__doc__)
    for name in ("pool", "court", "search", "model_dir", "out"):
        p.add_argument(name, type=Path)
    build(**vars(p.parse_args()))
