"""Build a private CPU index. Batch documents by availability, never batch claims."""

from pathlib import Path
import argparse
from hashlib import sha256
from .run_structure226 import checked, PIN, private, digest, persist, read, prior, validate
from law_rag.reasoning.exam_embeddings import MiniLM, FILES


def title(doc):
    return (doc["issue"] or doc["summary"] or doc["articles"] or "판결").strip()


def blocks(docs, dates):
    previous = ""
    for day in sorted(set(dates)):
        keys = [k for k, d in docs.items() if previous < d["day"] <= day]
        keys.sort(key=lambda k: (len(title(docs[k])), k))
        if keys:
            yield keys
        previous = day


def vectorize(model, strings):
    import numpy as np

    a = np.array(list(model.encode(strings)), dtype="<f4")
    if a.shape != (len(strings), 384) or not np.isfinite(a).all():
        raise ValueError("bad representation")
    lengths = np.linalg.norm(a, axis=1, keepdims=True)
    if (lengths <= 0).any():
        raise ValueError("empty representation")
    return a / lengths


def build(folder, pool, court, out):
    import numpy as np
    import tokenizers, onnxruntime

    private(out)
    docs = checked(court / "court", PIN)
    dates = [validate(read(pool / str(y))) for y in prior.YEARS]
    model = MiniLM(folder / "mini")
    groups = list(blocks(docs, dates))
    chunks = []
    for keys in groups:
        for i in range(0, len(keys), 512):
            batch = keys[i : i + 512]
            chunks.append(vectorize(model, [title(docs[k]) for k in batch]))
            print(len(batch), len(chunks), flush=True)
    a = np.concatenate(chunks)
    manifest = dict(
        court=PIN,
        model=FILES,
        dates=dates,
        order=digest(groups),
        array=sha256(a.tobytes()).hexdigest(),
        count=len(a),
        runtime=[np.__version__, onnxruntime.__version__, tokenizers.__version__],
    )
    persist(out / "manifest232", manifest)
    np.save(out / "matrix232.npy", a, allow_pickle=False)
    return manifest


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "court", "out"):
        p.add_argument(n, type=Path)
    print(build(**vars(p.parse_args())))


class Dense:
    def __init__(self, folder, out, docs, dates):
        import numpy as np
        import tokenizers, onnxruntime

        m = read(out / "manifest232")
        order = list(blocks(docs, dates))
        self.keys = [k for g in order for k in g]
        self.days = [docs[k]["day"] for k in self.keys]
        self.matrix = np.load(out / "matrix232.npy", allow_pickle=False)
        if (
            m["court"] != PIN
            or m["dates"] != dates
            or m["model"] != FILES
            or m["order"] != digest(order)
            or m["count"] != len(self.keys)
            or self.matrix.shape != (len(self.keys), 384)
            or m["runtime"] != [np.__version__, onnxruntime.__version__, tokenizers.__version__]
            or sha256(self.matrix.tobytes()).hexdigest() != m["array"]
        ):
            raise ValueError("embedding manifest mismatch")
        self.model = MiniLM(folder / "mini")

    def score(self, q, day):
        import numpy as np

        ids = [i for i, d in enumerate(self.days) if d <= day]
        vector = vectorize(self.model, [q.text])[0]
        scores = self.matrix[ids] @ vector
        if not np.isfinite(scores).all():
            raise ValueError("nonfinite ranking")
        return {self.keys[i]: round(float(s), 6) for i, s in zip(ids, scores, strict=True)}
