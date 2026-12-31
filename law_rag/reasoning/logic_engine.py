"""A single-query API. Only full statutory matches and traceable authority joins can decide."""

from dataclasses import asdict
import re

from .exam_live import digest
from .inference_facts import Facts
from .logic_tree import clean, parse_tree
from .logic_audit import diagnose
from .logic_scope import scoped, explicit_application
from .logic_modal import modal
from .logic_links import packet, delegation, item_meaning


def joined(parts):
    """The operands have independent, non-conflicting proof sets, or none is emitted."""
    values = []
    for group in parts:
        signs = {p["truth"] for p in group}
        if len(signs) != 1:
            return
        values.append(signs.pop())
    return values or None


def shape(tree):
    return digest(asdict(tree)) if tree else None


class Engine:
    def __init__(self, book, timeline, history, notes, units):
        self.book = book
        self.timeline = timeline
        self.history = history
        self.notes = notes
        self.authorities = []
        for unit in units:
            if unit.kind != "statute" or not unit.eligible or unit.day > timeline.day:
                continue
            row = book.rows[unit.key]
            if (
                unit.source != book.edition["id"]
                or unit.binding != digest([unit.source, unit.key, row])
                or unit.text != row["text"]
            ):
                raise ValueError("statute mismatch")
            if re.search(
                "前|前項|준용|제[0-9]+조|전항|전조|각호|다음각|이경우|그경우", clean(unit.text)
            ):
                continue
            if tree := scoped(unit.text):
                self.authorities.append((unit, tree, modal(unit.text)))

    def proofs(self, text, t):
        paths = {s: [] for s in range(206, 211)}
        if t:
            target = modal(text)
            for unit, rule, source in self.authorities:
                if rule == t and clean(unit.text) == clean(text):
                    stage = 207 if rule.exceptions or rule.base.text == "없는한" else 206
                    paths[stage].append(packet(text, "whole_scope", True, [unit], tree=shape(t)))
                elif bindings := explicit_application(rule, t):
                    paths[207].append(
                        packet(
                            text,
                            "explicit_proviso",
                            True,
                            [unit],
                            tree=shape(t),
                            source_tree=shape(rule),
                            assumptions=digest(bindings),
                        )
                    )
                elif source and (value := source.compare(target)) is not None:
                    paths[209].append(
                        packet(
                            text,
                            "same_scope_force",
                            value,
                            [unit],
                            tree=shape(t),
                            source_tree=shape(rule),
                        )
                    )
            if not t.exceptions and t.base.op in ("and", "or"):
                groups = []
                for operand in t.base.parts:
                    group = []
                    for unit, rule, force in self.authorities:
                        if rule.exceptions or rule.base.op not in ("atom", "not"):
                            continue
                        if rule.base == operand:
                            group.append(packet(text, "operand", True, [unit], tree=shape(operand)))
                        elif force and not force.guards and operand.op in ("atom", "not"):
                            # A conflict in either sign blocks the complete connective.
                            if operand.op == "atom":
                                candidate = modal(operand.text)
                            elif operand.parts[0].op == "atom" and operand.parts[0].text.endswith(
                                "할수있다"
                            ):
                                candidate = modal(operand.parts[0].text[:-2] + "없다")
                            else:
                                continue
                            if (sign := force.compare(candidate)) is not None:
                                group.append(
                                    packet(text, "operand_force", sign, [unit], tree=shape(operand))
                                )
                    groups.append(group)
                values = joined(groups)
                if values:
                    trace = [p["trace"][0] for g in groups for p in g]
                    stage = (
                        209
                        if any(p["method"] == "operand_force" for g in groups for p in g)
                        else 206
                    )
                    paths[stage].append(
                        dict(
                            method="complete_connective",
                            query=digest(text),
                            truth=all(values) if t.base.op == "and" else any(values),
                            trace=trace,
                            ids=[p["id"] for p in trace],
                            hashes=[p["hash"] for p in trace],
                            components=values,
                            tree=shape(t),
                        )
                    )
        paths[208].extend(item_meaning(self.book, self.timeline, self.history, self.notes, text))
        paths[209].extend(delegation(self.book, text))
        return paths

    def inspect(self, raw, context, prior):
        report = diagnose(raw, context, prior)
        text = Facts(context).resolve(raw)
        t = scoped(text) if text else None
        report.update(
            operator=t.base.op if t else None,
            tree=shape(t),
            simple=bool(text and parse_tree(text)),
            modal=bool(text and modal(text)),
        )
        # Context-bound claims need their own subsumption evidence.
        if report["held"] or context or not text:
            return report, {}
        paths = self.proofs(text, t)
        report["proofs"] = {s: list(map(digest, v)) for s, v in paths.items() if v}
        return report, paths
