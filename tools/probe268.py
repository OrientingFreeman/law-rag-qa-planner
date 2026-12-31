"""Authored controls, independent of the exam input and not an external evaluation."""


def scenarios():
    duty = "법원은 직권으로 변호인을 선정해야 한다."
    denial = "법원은 직권으로 변호인을 선정할 의무가 없다."
    subjects = [
        "피고인 甲은 구속됐다.",
        "甲은 피고인이다. 그 사람은 미성년자이다.",
        "피고인 甲은 만 72세이다.",
    ]
    absence = "甲에게는 변호인이 없다."
    for event in subjects:
        ctx = event + " " + absence
        yield "new", duty, ctx, True
        yield "reverse", denial, ctx, False
        yield "rename", duty, ctx.replace("甲", "丙"), True
        yield "recipient", duty, ctx.replace("甲에게", "乙에게"), None
        yield "role", duty, ctx.replace("피고인", "피의자"), None
        yield "actor", duty.replace("법원", "검사"), ctx, None
        yield "omission", duty, event, None
        yield "exception", duty, ctx + " 단, 다른 특별한 사정이 있다.", None
        yield "change", duty, ctx.replace("없다", "있다"), None
        yield "conflict", duty, ctx + " 甲에게는 변호인이 있다.", None
        yield "compound", denial + " 그리고 " + duty, ctx, False
        yield "incomplete", denial + " 그리고 검사는 기록을 보관해야 한다.", ctx, None

    yield "boundary", duty, "피고인이 70세이다. 변호인이 없다.", True
    yield "boundary", duty, "피고인이 69세이다. 변호인이 없다.", None
    conclusion = "일몰 후라도 검증을 계속할 수 있다."
    ctx = "일몰 전에 검증을 시작했다."
    yield "new", conclusion, ctx, True
    yield "change", conclusion, ctx.replace("전", "후"), None
    yield "reverse", conclusion.replace("있다", "없다"), ctx, False
    yield "omission", conclusion, "", None
    ctx = "유죄판결이 확정되었다. 특별사면으로 그 판결의 형 선고의 효력이 상실되었다."
    conclusion = "이 판결은 재심청구의 대상이 될 수 있다."
    yield "new", conclusion, ctx, True
    yield "reverse", conclusion.replace("있다", "없다"), ctx, False
    yield "change", conclusion, ctx.replace("특별사면", "일반사면"), None
    yield "omission", conclusion, ctx.split(". ")[1], None
