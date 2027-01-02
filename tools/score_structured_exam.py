"""Score the frozen development-only annotation experiment after sealing predictions."""

import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys

from law_rag.reasoning.meaning612 import Requirements, assess, compile_rule
from law_rag.reasoning.rule_logic import Rule, Term, Clause
from law_rag.reasoning.exam_nli_model import KoreanNLI, REVISION
from .structured_exam_probe import PINS, frames, jobs, sample, digest, WEIGHTS
from .score_direct_exam import counts, decision, load_model, score_sheet


def exact(frame, atom):
    return Requirements(
        frozenset(frame.guards),
        "single" if len(frame.guards) == 1 else "all",
        (atom[1:], "effect"),
        atom[0] == "+",
    )


def fired(frame, atom, facts):
    terms = []
    for guard in frame.guards:
        node = Term("fact", (guard[1:],))
        terms.append(node if guard[0] == "+" else Term("not", (node,)))
    return Rule(atom[1:], (Clause(Term("and", tuple(terms)), atom[0]),)).apply(facts)


def judge(claim, laws, *, strict=False):
    """No ids or pairing metadata. Require a unique polarity for EVERY effect."""
    facts = {x[1:]: x[0] == "+" for x in claim.guards}
    verdicts = []
    for target in claim.effects:
        signs = set()
        for law in laws:
            for atom in law.effects:
                if atom[1:] != target[1:]:
                    continue
                if strict:
                    result = assess(exact(claim, target), exact(law, atom))
                    if result in {"supported", "refuted"}:
                        signs.add(result == "supported")
                elif (mode := fired(law, atom, facts)) is not None:
                    signs.add(mode == target[0])
        if len(signs) != 1:
            return None
        verdicts.append(signs.pop())
    return all(verdicts) if verdicts else None


def invert(x):
    return ("-" if x[0] == "+" else "+") + x[1:]


def controls(claim, law, others):
    """Mutations are mechanical checks, never new exam observations."""
    base = judge(claim, [law])

    def check(key, want, actual):
        if actual is not want:
            raise ValueError("failed control " + key)
        return key

    yield check("unpaired", None, judge(claim, others))
    yield check("pool_order", base, judge(claim, list(reversed([law, *others]))))
    yield check(
        "atom_order",
        base,
        judge(
            replace(claim, guards=claim.guards[::-1], effects=claim.effects[::-1]),
            [law],
        ),
    )
    if base is None:
        return
    yield check(
        "extra",
        base,
        judge(replace(claim, guards=claim.guards + ("+외부사정",)), [law]),
    )
    for atom in law.guards:
        rest = tuple(x for x in claim.guards if x != atom)
        for name, extra in (
            ("delete", ()),
            ("negate", (invert(atom),)),
            ("rename", (atom + "변경",)),
        ):
            yield check(name, None, judge(replace(claim, guards=rest + extra), [law]))
    for target in claim.effects:
        unit = replace(claim, effects=(target,))
        value = judge(unit, [law])
        yield check(
            "reverse_effect",
            not value,
            judge(replace(unit, effects=(invert(target),)), [law]),
        )
        missing = replace(
            law, effects=tuple(x for x in law.effects if x[1:] != target[1:])
        )
        yield check("drop_effect", None, judge(claim, [missing]))
        opposite = replace(
            law,
            effects=tuple(invert(x) if x[1:] == target[1:] else x for x in law.effects),
        )
        yield check("conflict", None, judge(claim, [law, opposite]))


def diagnose(claim, law):
    if {x[1:] for x in claim.effects} - {x[1:] for x in law.effects}:
        return "effect_gap"
    if set(law.guards) - set(claim.guards):
        return "guard_gap"
    if set(claim.guards) - set(law.guards):
        return "extra_facts"
    return "same"


def run(root, court, out, nli):
    reader, packets, cases = sample(root, court)
    pairs = frames(root, cases)
    core = {k: cases[k] for k in pairs}
    arms = {}
    checks = Counter()
    gaps = Counter()
    for name, norm in (
        ("literal", ()),
        ("guards_only", ("guards",)),
        ("effects_only", ("effects",)),
        ("structured", ("guards", "effects")),
    ):
        inputs = frames(root, cases, norm)
        arms[name] = {k: judge(c, [law]) for k, (c, law) in inputs.items()}
    arms["strict612"] = {
        k: judge(c, [law], strict=True) for k, (c, law) in pairs.items()
    }
    arms["pool"] = {}
    arms["reader630"] = {}
    parsed = Counter()
    for k, (claim, law) in pairs.items():
        _, q, r, _ = core[k]
        pool = [f for j, (_, f) in pairs.items() if reader.active(core[j][2], q.day)]
        if law not in pool:
            raise ValueError("ineligible source")
        arms["pool"][k] = judge(claim, pool)
        arms["reader630"][k] = reader.relation(q.text, r)
        checks.update(controls(claim, law, [f for f in pool if f != law]))
        gaps[diagnose(claim, law)] += 1
        a, b = compile_rule(q.text), compile_rule(r.text)
        parsed.update(claim=int(bool(a)), law=int(bool(b)), both=int(bool(a and b)))
    prompts = jobs(pairs)
    ratings, raw = load_model(prompts, out)
    for arm in ("direct", "swapped"):
        arms["qwen_" + arm] = {k: decision(arm, r[arm]) for k, r in ratings.items()}
    direct, swapped = arms["qwen_direct"], arms["qwen_swapped"]
    arms["qwen_agree"] = {k: v if swapped[k] is v else None for k, v in direct.items()}
    model = KoreanNLI(nli)
    predictions = {
        k: model.predict([(law.render(), c.render())])[0]
        for k, (c, law) in pairs.items()
    }
    tags = {k: v.get("hold") or v["label"] for k, v in predictions.items()}
    decode = {
        "entailment": True,
        "contradiction": False,
        "length": None,
        "neutral": None,
    }
    arms["klue"] = {k: decode[v] for k, v in tags.items()}

    # Test the model on exactly matched conditions with a single effect.
    # Order is always positive then negative, independent of the court polarity.
    polarity = []
    for _, law in pairs.values():
        for effect in law.effects:
            material = replace(law, effects=(effect,)).render()
            probes = [
                (material, replace(law, effects=(sign + effect[1:],)).render())
                for sign in "+-"
            ]
            answers = model.predict(probes)
            got = [decode[v.get("hold") or v["label"]] for v in answers]
            polarity.append(
                (answers, got == [effect.startswith("+"), effect.startswith("-")])
            )

    def seal():
        return digest(
            [
                PINS,
                prompts,
                raw,
                REVISION,
                predictions,
                polarity,
                arms,
                checks,
                gaps,
                parsed,
            ]
        )

    frozen = seal()
    print("prediction digest", frozen, file=sys.stderr, flush=True)
    labels = score_sheet(root, packets, core)
    if seal() != frozen:
        raise ValueError("predictions changed")
    if not all(type(x) is bool for x in labels.values()):
        raise ValueError("unscorable population")
    return dict(
        n=len(labels),
        true=sum(labels.values()),
        annotations=PINS,
        seal=frozen,
        qwen=WEIGHTS.SHA256,
        klue=REVISION,
        scores={name: counts(labels, v) for name, v in arms.items()},
        structured_years={
            year: counts(
                {k: labels[k] for k in keys}, {k: arms["structured"][k] for k in keys}
            )
            for year in (2019, 2020)
            for keys in [[k for k in core if core[k][0] == year]]
        },
        qwen_flips=sum(
            v is not None and swapped[k] is not None and v != swapped[k]
            for k, v in direct.items()
        ),
        klue_effects=dict(
            pairs=len(polarity), both_correct=sum(ok for _, ok in polarity)
        ),
        klue_tags=Counter(tags.values()),
        controls=checks,
        comparison=gaps,
        parsed=parsed,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "court", "out", "nli"):
        p.add_argument(arg, type=Path)
    print(json.dumps(run(**vars(p.parse_args())), indent=2, sort_keys=True))
