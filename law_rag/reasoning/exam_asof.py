"""Check the effective edition of every edge, including re-used proofs."""

from datetime import date
import re
from .exam_authorities import compare_registry
from .exam_auto import normal
from .exam_sources import load
from .exam_editions import load_cache, LAW_PIN
from .exam_independent import proof
from .exam_live import digest


def versions(folder):
    docs = load(folder / "bank") | {
        k: v for k, v in load_cache(folder / "laws", LAW_PIN).items() if v["law"] == "001671"
    }
    return [v for k, v in docs.items() if k.startswith("l")]


def equivalent(a, b):
    if not a or not b or a.get("caution") or b.get("caution"):
        return False

    def stripped(row):
        return dict(row, text="".join(row["text"].split()))

    return stripped(a) == stripped(b)


class AsOf:
    def __init__(self, engine, docs):
        self.engine = engine
        day = date.fromisoformat(engine.day)
        history = sorted(
            (v for v in docs if date.fromisoformat(v["day"]) <= day), key=lambda v: v["day"]
        )
        if (
            not history
            or len({v["day"] for v in history}) != len(history)
            or history[-1] != engine.bank.edition
        ):
            raise ValueError("missing, ambiguous or stale edition")
        now = history[-1]
        prev = history[-2] if len(history) > 1 else None
        self.units = {}
        self.prior = {}
        for k, row in now["rows"].items():
            u = engine.sources.get(k)
            if not u or not k.startswith("cpa.") or u.key != k or u.case or row.get("caution"):
                continue
            if (u.source, u.day, u.title, u.text, u.items) != (
                now["id"],
                now["day"],
                row["title"],
                row["text"],
                row.get("items", False),
            ):
                continue
            if compare_registry(k, row) not in ("new", "duplicate"):
                continue
            if u.status == "edition_review":
                before = prev and prev["rows"].get(k)
                if not equivalent(before, row):
                    continue
                self.prior[k] = dict(
                    source=prev["id"], day=prev["day"], hash=digest(before["text"])
                )
            elif u.status not in ("new", "duplicate"):
                continue
            self.units[k] = u

    def provenance(self, p):
        if len(p["ids"]) != len(p["hashes"]):
            return None
        if not p["ids"]:
            if p["method"] == "explicit_clock" and len(set(p["facts"])) == 2:
                return []
            return None
        trace = []
        for k, h in zip(p["ids"], p["hashes"], strict=True):
            u = self.engine.sources.get(k)
            if not u or u.key != k or digest(u.text) != h or not u.day or u.day > self.engine.day:
                return None
            if u.case:
                if u.ref in self.engine.changed or u.status != "precedent_review":
                    return None
            elif self.units.get(k) != u:
                return None
            trace.append(dict(id=k, source=u.source, day=u.day, prior=self.prior.get(k)))
        return trace


def temporal_claims(units, claim):
    s = normal(claim)
    u = units.get("cpa.255.1")
    if u and normal(u.text) == "공소는제1심판결의선고전까지취소할수있다":
        m = re.fullmatch(
            r"공소는(?:사실심의마지막단계인)?(제2심|항소심)판결(?:의)?선고전까지취소할수있다", s
        )
        if m:
            return [proof("later_instance_cutoff", False, [u])]
    u = units.get("cpa.410.0")
    if u and normal(u.text) == "즉시항고의제기기간내와그제기가있는때에는재판의집행은정지된다":
        m = re.fullmatch(
            r"(?:즉시항고에있어서는)?(?:다른특별한규정이없는한)?즉시항고의제기기간내와그제기가있는때에는재판의집행[은이](정지된다|정지되지않는다)",
            s,
        )
        if m:
            return [proof("appeal_window", m[1] == "정지된다", [u])]
    return []
