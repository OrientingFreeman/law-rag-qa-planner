"""Fact perturbations on development inputs, separate from the official grade."""

import re
from dataclasses import replace
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.cases286_compare import compare
from law_rag.reasoning.cases286_scope import expand

SWAP = str.maketrans("甲乙AB", "丙丁XY")


def changed(q, fn):
    return replace(q, text=fn(q.text), context=fn(q.context))


def shift(s):
    return re.sub(r"\b(20\d\d)(?=\s*[.])", lambda m: str(int(m[1]) - 2), s)


def perturb(q):
    if q.goal:
        pair = compare(q.text)
        if not pair:
            return
        yield "rename", changed(q, lambda s: s.translate(SWAP))
        yield "time", changed(
            q, lambda s: re.sub(r"(20\d\d)(?=\s*[.])", lambda m: str(int(m[1]) - 2), s)
        )
        yield "rewrite", changed(
            q,
            lambda s: s.replace("하였다’", "했다’")
            .replace("공모하여", "공모해")
            .replace("전화로", "전화상으로")
            .replace("실제 운영자", "실질 운영자"),
        )
        yield "future_guard", changed(q, lambda s: re.sub(r"20\d\d(?=\s*[.])", "2098", s))
        # Replace the amount consistently, without changing the payment's nature.
        yield "amount", changed(
            q, lambda s: re.sub(r"[1-9][\d,]*(?=\s*(?:억|천만|만)\s*원?)", "8", s)
        )
        left, right = q.text.rsplit("‘", 1)
        yield "actor_guard", replace(q, text=left + "‘" + right.replace(pair.after.actor, "戊"))
        yield "other_guard", replace(q, text=left + "‘" + right.replace(pair.after.other, "戊"))
        yield "invalid_date_guard", replace(
            q, text=re.sub(r"20\d\d[.]\s*\d+[.]", "2015. 13.", q.text, count=1)
        )
        if pair.after.action == "joint_open":
            yield "site_guard", replace(
                q, text=left + "‘" + right.replace(pair.after.target, "Z병원")
            )
            yield "time_guard", replace(q, text=left + "‘" + shift(right))
    elif q.context and ("특히 신빙" in q.text or "비명소리" in q.text):
        yield "rename", changed(q, lambda s: s.translate(SWAP))
        yield "time", replace(q, context=shift(q.context))
        yield "medium", changed(
            q, lambda s: s.replace("휴대폰으로", "휴대전화로").replace("휴대폰에", "휴대전화에")
        )
        yield "rewrite", changed(
            q,
            lambda s: s.replace("있는", "담긴", 1)
            .replace("증거로 함에 있어서는", "증거로 쓰려면")
            .replace("법」에서 보호하는", "법」상"),
        )
        yield "unbound_guard", replace(q, context="")
        yield "speaker_guard", replace(q, text=q.text.replace("甲", "丙"))
        yield "listener_guard", replace(q, context=q.context.replace("A는", "丙은", 1))
        yield "purpose_guard", replace(
            q, context=q.context.replace("협박이", "진술 내용의 진실성이")
        )
        if "비명소리" in q.text:
            yield "omission_guard", replace(q, text=q.text.split(",")[0] + ".")
            yield "reverse", replace(
                q,
                text=q.text.replace(
                    "해당하여 증거로 할 수 없지만", "해당하지 않아 증거로 할 수 있고"
                ),
            )
        else:
            inverted = q.text.replace("증명되고", "증명될 필요가 없고").replace(
                "인정되어야 한다", "인정될 필요가 없다"
            )
            yield "ambiguous_guard", replace(q, text=inverted)
            for kind, use in (("act", "발언의 존재 자체를"), ("content", "진술 내용의 진실성을")):
                for suffix, text in (("required", q.text), ("optional", inverted)):
                    yield kind + "_" + suffix, replace(
                        q, text=text.replace("증거로 함", use + " 증명하기 위해 증거로 함")
                    )
    elif expand(q.text):
        yield "ellipsis_guard", replace(
            q, text="간이공판절차는 제1심 단독판사에 대하여만 인정된다."
        )


def challenge(app, queries):
    outcomes = {}
    for q in queries:
        for group, variant in perturb(q):
            key = digest([q.key, group, variant.key])
            if key in outcomes or q.key == variant.key:
                raise ValueError("duplicate or unchanged probe " + group)
            paths, info = app.review(variant)
            if len(paths) > 1:
                raise ValueError("multiple determinations")
            outcomes[key] = dict(
                parent=q.key,
                group=group,
                stop=info["stop"],
                value=paths[0]["truth"] if paths else None,
                evidence=digest(paths),
            )
    return outcomes
