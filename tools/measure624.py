"""624. Rebuild old and new independent evidence channels from published inputs."""

from pathlib import Path
from hashlib import sha256
import json
import argparse
from .measure600 import Archive, Unresolved, pair, PIN, checked, Extension, base
from .measure606 import measure, save
from .measure588 import DATA
from law_rag.reasoning.statute624 import decode, select, Statutes
from law_rag.reasoning.meaning618 import Reader as Prior

MANIFEST = "f49fa657571ffbcdd50cc909c66bb5353696be6485a4c5101f20df4cb356a3e1"


class Reader(Prior):
    stage = 624


def sources(folder, repo=None):
    raw = (DATA / "exam_sources624.json").read_bytes()
    if sha256(raw).hexdigest() != MANIFEST:
        raise ValueError("unexpected sources")
    versions = []
    for spec in json.loads(raw):
        p = folder / (spec["commit"] + ".md")
        if repo and not p.exists():
            import subprocess

            data = subprocess.check_output(
                ["git", "-C", str(repo), "show", spec["commit"] + ":" + spec["path"]]
            )
            decode(data, spec)
            with p.open("xb") as f:
                f.write(data)
        versions.append((spec, decode(p.read_bytes(), spec)))
    return versions


def join(reader, packets, docs, versions):
    results = {k: {} for k in ("without_law", "reviewed", "combined", "strict")}
    for y, _, groups in packets:
        day = base.DAYS[y]
        db = Archive(docs, day)
        empty = Unresolved()
        inputs = {
            q.key: dict(primary=None, extra=None) for _, g in groups for _, _, q in g
        }
        before = base.old.evaluate(groups, Extension(empty, db), inputs)
        results["without_law"][y] = (before, {})
        db.laws = select(versions, day)
        results["reviewed"][y] = (
            base.old.evaluate(groups, Extension(empty, db), inputs),
            {},
        )
        for strict in (False, True):
            app = Extension(Statutes(db), db, strict=strict)
            _, new = pair(reader, groups, app, db, inputs)
            results["strict" if strict else "combined"][y] = new
    return results


def run(root, court, repo=None, cls=Reader, live=False, adapter=join):
    versions = sources(root, repo)
    docs = checked(court, PIN)

    def extension(reader, packets):
        return adapter(reader, packets, docs, versions)

    result = measure(root, cls, extension, live=live)
    result["statutes"] = dict(
        manifest=MANIFEST, counts={s["version"]: len(v) for s, v in versions}
    )
    result["archive"] = PIN
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("court", type=Path)
    p.add_argument("--repo", type=Path)
    a = p.parse_args()
    save(run(a.root, a.court, a.repo))
