"""306. Only inherit a unique antecedent at the requested level of detail."""

from dataclasses import dataclass, replace
import re
from .cite310_text import scan, Unit, Mention


@dataclass(frozen=True)
class Bound:
    mention: Mention
    unit: Unit
    anchors: tuple


@dataclass(frozen=True)
class Reading:
    refs: tuple = ()
    stop: str = ""


def one(rows, field):
    values = {getattr(r.unit, field) for r in rows}
    return values.pop() if len(values) == 1 else ""


def resolve(text, offset=0, previous=()):
    hits = list(scan(text, offset))
    if re.search(r"(?:조|항|호)\s*(?:내지|부터|[~～–])", text):
        return Reading(stop="range")
    refs = []
    for hit in hits:
        u = hit.unit
        p = hit.pointer
        if hit.old:
            return Reading(stop="old_edition")
        if u.law == "unknown":
            return Reading(stop="unsupported_law")
        anchors = ()
        if not u.law:
            gap = (
                text[refs[-1].mention.end - offset : hit.start - offset] if refs else ""
            )
            # Only an immediately coordinated list can supply an implicit law.
            if not p and (
                not refs
                or not re.fullmatch(r"\s*(?:,|ㆍ|·|및|와|과|또는|/|및같은법)?\s*", gap)
            ):
                return Reading(stop="unbound")
            context = (refs or list(previous)) if p else refs[-1:]
            law = one(context, "law")
            art = one(context, "article")
            para = one(context, "para")
            if not law:
                return Reading(stop="ambiguous_law")
            if p in ("위조항", "위규정", "위단서"):
                if len({r.unit for r in context}) != 1 or u.article or u.para or u.item:
                    return Reading(stop="ambiguous_pointer")
                u = replace(
                    context[0].unit,
                    part="단서" if p == "위단서" else u.part or context[0].unit.part,
                )
            elif p == "전조":
                # A previous article may have been split, deleted or renumbered.
                return Reading(stop="previous_article")
            elif p == "전항":
                if not art or not para or int(para) < 2 or u.para or u.article:
                    return Reading(stop="previous_paragraph")
                u = replace(u, law=law, article=art, para=str(int(para) - 1))
            elif u.article:
                if p and p not in ("같은법", "동법", "같은법률"):
                    return Reading(stop="mixed_pointer")
                u = replace(u, law=law)
            else:
                if not art or p in ("같은법", "동법", "같은법률"):
                    return Reading(stop="ambiguous_article")
                if p in ("같은항", "동항") and (not para or u.para):
                    return Reading(stop="ambiguous_paragraph")
                if (
                    (u.item or u.letter)
                    and not u.para
                    and len({r.unit.para for r in context}) != 1
                ):
                    return Reading(stop="ambiguous_paragraph")
                if u.letter and not u.item and not one(context, "item"):
                    return Reading(stop="ambiguous_item")
                u = replace(
                    u,
                    law=law,
                    article=art,
                    para=u.para
                    or (para if p in ("동항", "같은항") or u.item or u.letter else ""),
                    item=u.item or (one(context, "item") if u.letter else ""),
                )
            anchors = tuple(
                (r.mention.start, r.mention.end, r.mention.raw_hash) for r in context
            )
        if not u.article:
            return Reading(stop="no_article")
        refs.append(Bound(hit, u, anchors))
    return Reading(tuple(refs))
