"""Pinned multilingual pair scorer with independent legal-scope signals."""

from math import isfinite, exp
from copy import deepcopy
from .exam_live import digest
from .exam_embeddings import verify
from .exam_composite import split
from .exam_budget import pack, render
from .exam_requirement_alignment import fields

MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
REVISION = "1427fd652930e4ba29e8149678df786c240d8825"
FILES = {
    "tokenizer.json": "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
    "onnx/model_quint8_avx2.onnx": "6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b",
}


class PairModel:
    def __init__(self, folder):
        from pathlib import Path
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name in FILES:
            verify(folder / Path(name).name, name, files=FILES, model=MODEL, revision=REVISION)
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("<pad>"), pad_token="<pad>")
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = 3
        self.session = ort.InferenceSession(
            str(folder / "model_quint8_avx2.onnx"), opt, providers=["CPUExecutionProvider"]
        )

    def score(self, pairs):
        import numpy as np

        if not pairs:
            return []
        enc = self.tokenizer.encode_batch(pairs)
        data = dict(
            input_ids=np.asarray([v.ids for v in enc], dtype=np.int64),
            attention_mask=np.asarray([v.attention_mask for v in enc], dtype=np.int64),
        )
        out = self.session.run(["logits"], data)[0]
        if out.shape != (len(pairs), 1) or not np.isfinite(out).all():
            raise ValueError("bad reranker output")
        return [round(float(x), 5) for x in out[:, 0]]


def rerank(query, candidates, sources, model):
    pairs = [
        (query.contextual, sources[c["id"]].title[:50] + " " + sources[c["id"]].text)
        for c in candidates
    ]
    shape = fields(query.original)
    results = []
    for c, logit in zip(candidates, model.score(pairs), strict=True):
        if not isfinite(logit):
            raise ValueError("invalid pair score")
        other = fields(sources[c["id"]].text)
        same = [
            k
            for k in ("actor", "condition", "procedure", "quantities")
            if shape[k] and shape[k] == other[k]
        ]
        # Opposite conclusions and different quantities can be useful counterevidence.
        # Do not require matching polarity or treat the logit as a probability of truth.
        pair = 1 / (1 + exp(-max(-30, min(30, logit)) / 3))
        value = (
            0.28 * c["concept"]
            + 0.22 * c["bm25"]
            + 0.13 * c["dense"]
            + 0.14 * c["fusion"]
            + 0.23 * pair
            + 0.02 * len(same)
        )
        eligible = c["concept"] >= 0.18 or c["bm25"] >= 0.18 or (c["dense"] >= 0.66 and logit >= -3)
        results.append(
            dict(
                c,
                logit=logit,
                same=same,
                score=round(value, 6),
                accepted=eligible and value >= 0.265,
            )
        )
    return sorted(results, key=lambda x: (-x["score"], x["id"]))


class HybridGrounding:
    def __init__(self, engine, index, pair_model, token_count):
        self.engine = engine
        self.sources = engine.sources
        self.cutoff = engine.day
        self.index = index
        self.model = pair_model
        self.count = token_count
        self.cache = {}

    def diagnose(self, row):
        key = digest(row)
        if key not in self.cache:
            layout = split(row)
            options = []
            rankings = []
            retrieved = self.index.retrieve(row[0], layout.claims)
            for label, (q, raw) in zip(layout.labels, retrieved, strict=True):
                ranked = rerank(q, raw, self.sources, self.model)
                accepted = [(c["score"], c["id"]) for c in ranked if c["accepted"]]
                rankings.append(accepted)
                options.append(dict(label=label, alternatives=len(q.alternatives), ranked=ranked))
            record = pack(row, self.cutoff, self.sources, rankings, self.count)
            assigned = record.pop("assigned")
            for i, o in enumerate(options):
                o["candidate"] = assigned.get(i)
                if i in assigned:
                    o.update(status="hit", rejected=[])
                elif rankings[i]:
                    o.update(status="budget", rejected=["token_budget"])
                else:
                    o.update(
                        status="miss", rejected=["relevance" if o["ranked"] else "no_candidate"]
                    )
            self.cache[key] = dict(record, options=options, kind=layout.kind)
        return deepcopy(self.cache[key])

    def search(self, row):
        return self.diagnose(row)["hits"]

    def render(self, row, hits):
        if not hits or hits != self.search(row):
            raise ValueError("evidence mismatch")
        for h in hits:
            u = self.sources[h["id"]]
            if (u.day, u.ref, digest(u.text)) != (h["day"], h["ref"], h["hash"]):
                raise ValueError("changed source")
        return render(row, hits, self.sources, self.cutoff)
