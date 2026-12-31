"""Paired development controls. No exam labels enter the inference process."""

from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.exam_live import digest
from .probes_rules280 import probes


def examples():
    for stage, allowed in (
        ("제1심 합의부", True),
        ("제1심 단독판사", True),
        ("항소심", False),
        ("상고심", False),
    ):
        for end, sign in (("인정된다", True), ("인정되지 않는다", False)):
            yield "stage", f"간이공판절차는 {stage}에서 {end}.", "", allowed == sign
    yield "stage", "간이공판절차는 항소심 또는 상고심에서 인정되지 않는다.", "", True
    yield "stage", "간이공판절차는 재심에서 인정된다.", "", None
    for suffix, v in (("있다", True), ("없다", False)):
        yield "carry", "제1심법원에서 간이공판절차에 따라 증거로 할 수 있었던 증거는 항소법원에서도 증거로 할 수 " + suffix + ".", "", v
    for a, b in (("甲", "乙"), ("X", "Y")):
        ctx = f"{b}는 피고인 {a}과의 대화를 직접 녹음하였다. 검사는 그 녹음파일의 사본을 제출하였고 {a}은 증거로 사용하는 데 동의하지 않았다."
        for use, need in (
            ("", None),
            ("발언 사실을 증명하기 위해 ", False),
            ("진술의 내용이 사실임을 증명하기 위해 ", True),
        ):
            start = f"녹음파일에 담긴 {a}의 진술을 " + use + "증거로 쓰려면 "
            yield "copy", start + "사본이 원본과 동일하다는 점이 증명되어야 한다.", ctx, True
            yield "copy", start + "사본이 원본과 동일하다는 점이 증명될 필요가 없다.", ctx, False
            s = (
                start
                + f"공판준비 또는 공판기일에서 {b}의 진술에 따라 녹음파일에 있는 진술 내용이 {a}이 진술한 대로 녹음된 것임이 증명되고, 그 진술이 특히 신빙할 수 있는 상태하에서 행하여진 것임이 인정되어야 한다."
            )
            yield "use", s, ctx, need
            yield "use", s.replace(b + "의 진술", "丙의 진술"), ctx, None
    for act in (
        "처벌희망 의사표시",
        "처벌불원 의사표시",
        "처벌희망 의사표시의 철회",
        "고소",
    ):
        s = f"반의사불벌죄에서 의사능력이 있는 미성년 피해자는 단독으로 {act}를 할 수 "
        yield "capacity", s + "있다.", "", True
        yield "capacity", s + "없고 법정대리인의 동의가 있어야 한다.", "", False
        yield "capacity", s.replace("있는", "없는") + "있다.", "", None
        yield "capacity", s.replace("피해자", "피의자") + "있다.", "", None
    for act, limit, verb in (
        ("고소", "제1심 판결선고", "취소"),
        ("반의사불벌죄에서 처벌희망 의사표시", "제1심 판결선고", "철회"),
        ("증거동의", "증거조사 완료", "철회"),
    ):
        for when, v in (("전까지", True), ("후에도", False)):
            yield "time", f"{act}는 {limit} {when} {verb}할 수 있다.", "", v
    yield "time", "고소는 증거조사 완료 전까지 취소할 수 있다.", "", None
    for action in ("포기", "취하"):
        yield "waiver", f"상소의 {action}는 공판정에서 구술로 할 수 있다.", "", True
    for end, v in (("확인해야 한다", True), ("확인할 필요가 없다", False)):
        yield "rights", "국민참여재판 대상 사건의 공소제기가 있으면 법원은 피고인에게 국민참여재판 희망 여부를 " + end + ".", "", v
    for group, text, label in probes():
        if "국민참여재판" in text:
            yield "cure", text, "", label
            if group == "plain":
                yield "cure", text.replace("원하지 않는다고", "원한다고"), "", None
                yield "cure", text.replace("항소심", "상고심"), "", None


def challenge(app):
    rows = {}
    for group, text, context, _ in examples():
        q = Query(text, app.book.day, context)
        paths, info = app.review(q)
        if q.key in rows or len(paths) > 1:
            raise ValueError("duplicate test or ambiguous result")
        rows[q.key] = dict(
            group=group,
            value=paths[0]["truth"] if paths else None,
            reason=info["stop"],
            evidence=digest(paths),
        )
    return rows
