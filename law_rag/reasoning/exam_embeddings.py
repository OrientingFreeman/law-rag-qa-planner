"""Optional, local-only CPU encoder for the pinned multilingual MiniLM export."""

from hashlib import sha256

MODEL = "Xenova/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
FILES = {
    "tokenizer.json": "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
    "onnx/model_quantized.onnx": "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc",
}


def verify(path, name, *, files=FILES, model=MODEL, revision=REVISION):
    with path.open("rb") as src:
        h = sha256()
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            h.update(chunk)
    if h.hexdigest() != files[name]:
        raise ValueError(f"unexpected {name} for {model}@{revision}")


class MiniLM:
    def __init__(self, directory):
        model = directory / "model_quantized.onnx"
        tokenizer = directory / "tokenizer.json"
        verify(model, "onnx/model_quantized.onnx")
        verify(tokenizer, "tokenizer.json")
        try:
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise ValueError("install the exam-onnx extra for multilingual MiniLM") from exc
        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        self.tokenizer.enable_truncation(max_length=128)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("<pad>"), pad_token="<pad>")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(model), sess_options=opts, providers=["CPUExecutionProvider"]
        )

    def encode(self, texts, **kwargs):
        import numpy as np

        for i in range(0, len(texts), 16):
            tokens = self.tokenizer.encode_batch(texts[i : i + 16])
            mask = np.asarray([x.attention_mask for x in tokens], dtype=np.int64)
            feeds = dict(
                input_ids=np.asarray([x.ids for x in tokens], dtype=np.int64),
                attention_mask=mask,
                token_type_ids=np.zeros_like(mask),
            )
            hidden = self.session.run(["last_hidden_state"], feeds)[0]
            yield from (hidden * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
