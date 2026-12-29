"""Run or audit the stage 104 paired regression, without opening answer sheets."""

from pathlib import Path
import argparse
import json
from collections import Counter
from law_rag.reasoning.exam_embeddings import MiniLM
from law_rag.reasoning.exam_editions import build
from law_rag.reasoning.exam_hybrid import HybridIndex
from law_rag.reasoning.exam_pair_rank import HybridGrounding, PairModel
from law_rag.reasoning.exam_live import LocalModel, WEIGHTS, MODEL, REVISION, FILES, RUNTIME, verify
from tools.audit_retrieval import audit
from tools.verify_exam import prediction, lock, save, validate, digest
from law_rag.reasoning.exam_budget import render


def diagnostics(batch, g):
    report = audit(batch, g)
    rows = report["records"]
    options = [o for r in rows for o in r["options"]]
    ids = {h["id"] for row in rows for h in row["hits"]}
    report["summary"] = dict(
        indexed=len(g.index.keys),
        act=g.engine.bank.edition["id"] if g.engine.bank.edition else None,
        cases=len({u.ref for u in g.sources.values() if u.case}),
        candidates=sum(len(o["ranked"]) for o in options),
        reranked=sum(
            bool(o["ranked"]) and o["ranked"][0]["fusion"] < max(c["fusion"] for c in o["ranked"])
            for o in options
        ),
        query_expansions=sum(o["alternatives"] for o in options),
        distinct_sources=dict(Counter(g.sources[k].status for k in sorted(ids))),
        tokens=sum(r["used_tokens"] for r in rows),
        maximum=max(r["used_tokens"] for r in rows),
    )
    return report


def tokenizer(path):
    import llama_cpp

    if llama_cpp.__version__ != RUNTIME:
        raise RuntimeError("unexpected llama-cpp-python version")
    verify(path, WEIGHTS, files=FILES, model=MODEL, revision=REVISION)
    return llama_cpp.Llama(model_path=str(path), vocab_only=True, verbose=False)


class AuditInputs:
    """Rebuild prompts in a separate process. Scoring still requires a fresh retrieval replay."""

    def __init__(self, batch, engine, report):
        if report["batch"] != digest(batch) or report["date"] != engine.day:
            raise ValueError("different audit inputs")
        self.cutoff = engine.day
        self.engine = engine
        self.records = {}
        for row, record in zip(batch["rows"], report["records"], strict=True):
            for hit in record["hits"]:
                u = engine.sources[hit["id"]]
                if (hit["ref"], hit["hash"], hit["day"]) != (
                    u.ref,
                    digest(u.text),
                    u.day,
                ) or u.day > engine.day:
                    raise ValueError("invalid saved evidence")
            self.records[digest(row)] = record["hits"]

    def search(self, row):
        return self.records[digest(row)]

    def render(self, row, hits):
        if self.search(row) != hits:
            raise ValueError("unexpected evidence")
        return render(row, hits, self.engine.sources, self.cutoff)


class Checkpoints:
    def __init__(self, model, directory, direct):
        self.model = model
        self.root = directory / digest(direct)
        self.root.mkdir(parents=True, exist_ok=True)

    def infer(self, text):
        from tempfile import NamedTemporaryFile

        key = digest(text)
        path = self.root / (key + ".json")
        if path.exists():
            record = json.loads(path.read_text())
            if record["checksum"] != digest(record["raw"]) or record["raw"]["prompt"] != key:
                raise ValueError("invalid checkpoint")
            return record["raw"]
        raw = self.model.infer(text)
        with NamedTemporaryFile(mode="w", dir=self.root, delete=False) as f:
            json.dump(dict(raw=raw, checksum=digest(raw)), f)
        Path(f.name).replace(path)
        return raw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "batch",
        "direct",
        "bank",
        "cases",
        "supplement",
        "expansion",
        "extra",
        "laws",
        "weights",
        "encoder",
        "reranker",
        "output",
    ):
        p.add_argument(name, type=Path)
    p.add_argument("--date", required=True)
    p.add_argument("--vectors", type=Path)
    p.add_argument("--replay", type=Path)
    p.add_argument("--audit", type=Path)
    p.add_argument(
        "--retrieval-only",
        action="store_true",
        help="Save the audit without running generation or grading",
    )
    p.add_argument(
        "--from-audit", type=Path, help="Run inference from a previous retrieval-only audit"
    )
    p.add_argument(
        "--checkpoints", type=Path, help="Save or resume per-prompt logits in a private directory"
    )
    a = p.parse_args()
    if a.from_audit and (a.replay or a.retrieval_only or a.audit):
        p.error("--from-audit requires inference without other audit options")
    if a.checkpoints and (a.replay or a.retrieval_only):
        p.error("--checkpoints requires inference")
    if a.retrieval_only and (a.replay or a.audit):
        p.error("--retrieval-only writes the audit to output and cannot replay")
    if a.vectors and a.vectors in (a.output, a.audit):
        p.error("use a separate vector cache path")
    if a.output.exists() or (a.audit and (a.audit.exists() or a.audit == a.output)):
        p.error("use fresh outputs")
    batch = json.loads(a.batch.read_text())
    direct = json.loads(a.direct.read_text())
    validate(batch, direct)
    engine = build(a.bank, a.cases, a.supplement, a.expansion, a.extra, a.laws, a.date)
    if a.from_audit:
        report = json.loads(a.from_audit.read_text())
        g = AuditInputs(batch, engine, report)
    else:
        print("Building hybrid index", flush=True)
        idx = HybridIndex(engine, MiniLM(a.encoder), a.vectors)
        model = tokenizer(a.weights)

        def count(text):
            return len(model.tokenize(text.encode(), add_bos=False, special=True))

        g = HybridGrounding(engine, idx, PairModel(a.reranker), count)
        print("Ranking", len(batch["rows"]), "questions", flush=True)
        report = diagnostics(batch, g)
        print(report["option_status"], report["summary"], flush=True)
        if a.retrieval_only:
            save(a.output, report)
            return
        if a.audit:
            save(a.audit, report)
        g = AuditInputs(batch, engine, report)
        del idx, model

    backend = None
    if not a.replay:
        backend = LocalModel(a.weights, direct["threads"])
        if a.checkpoints:
            backend = Checkpoints(backend, a.checkpoints, direct)
    replay = json.loads(a.replay.read_text()) if a.replay else None
    result = prediction(batch, direct, g, backend, replay=replay)
    for r, d in zip(result["records"], report["records"], strict=True):
        if r["inference"] and r["inference"]["tokens"] != d["used_tokens"]:
            raise ValueError("token count drift")
    save(a.output, lock(result) if replay is not None else result)


if __name__ == "__main__":
    main()
