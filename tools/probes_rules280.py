"""Development controls, authored from legal distinctions, excluded from exam scores."""

from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.integrated274_proof import validate


def probes():
    # Positive, meaning-preserving rewrite, opposite and near miss per relation.
    for subject, paraphrase, pred, opposite, unsafe in (
        (
            "책임능력이 없는 사람도 피고인능력이",
            "책임무능력자에게도 당사자능력이",
            "인정될 수 있다",
            "인정될 수 없다",
            "책임무능력자도 소송능력이 인정될 수 있다",
        ),
        (
            "소송무능력자에 대해 기소한 때 법원은 공소기각 결정을",
            "소송능력이 없는 자에 대하여 공소를 제기한 경우 공소기각의 결정을",
            "할 의무가 없다",
            "해야 한다",
            "소송무능력자에 대해 기소한 때 법원은 공소기각 판결을 해야 한다",
        ),
        (
            "특별한 사정이 없다면 피고인이 직접 선임한 변호인이 수임제한을 위반했더라도 공판절차는",
            "피고인이 스스로 선임한 사선변호인이 수임제한규정을 위반하였더라도 특별한 사정이 없는 한 그 소송절차는",
            "무효가 아니다",
            "무효이다",
            "피고인이 직접 선임한 변호인이 수임제한을 위반한 경우 공판절차는 무효가 아니다",
        ),
        (
            "반의사불벌죄에서 의사능력이 있는 피해자는 처벌불원의 의사표시를 단독으로",
            "반의사불벌죄의 경우 피해자가 의사능력이 있다면 단독으로 처벌을 희망하지 않는다는 의사표시를",
            "할 수 있다",
            "할 수 없다",
            "반의사불벌죄에서 의사능력이 있는 피해자는 단독으로 처벌을 희망하는 의사표시를 할 수 있다",
        ),
        (
            "반의사불벌죄에서 미성년 피해자가 의사능력이 있으면 단독으로 처벌희망의사표시의 철회를",
            "반의사불벌죄에서는 의사능력이 있는 미성년자인 피해자는 처벌을 희망하는 의사표시의 철회를 단독으로",
            "할 수 있다",
            "할 수 없다",
            "반의사불벌죄에서 피해자는 처벌희망의사표시의 철회를 단독으로 할 수 있다",
        ),
        (
            "변호사가 의뢰인에 대한 법률자문을 위해 작성해 의뢰인에게 보낸 전자문서를 인쇄한 법률의견서는 업무상 통상문서에",
            "변호사가 의뢰인에 대한 법률자문 과정에서 작성하여 의뢰인에게 전송한 전자문서를 출력한 법률의견서는 업무상 통상문서에",
            "해당하지 않는다",
            "해당한다",
            "변호사가 작성한 법률의견서는 업무상 통상문서에 해당하지 않는다",
        ),
    ):
        for group, prefix, suffix, value in (
            ("plain", subject, pred, True),
            ("rewrite", paraphrase, pred, True),
            ("opposite", paraphrase, opposite, False),
            ("guard", unsafe, "", None),
        ):
            yield group, (prefix + " " + suffix).strip() + ".", value
    trial = "1심 법원이 국민참여재판 대상사건의 피고인에게 희망 여부를 확인하지 않은 채 통상의 공판절차로 재판을 했더라도 "
    time = "항소심에서 피고인에게 국민참여재판에 관하여 충분히 안내하고 숙고할 수 있는 상당한 시간을 부여하고 "
    choice = "피고인이 숙고한 후 국민참여재판을 원하지 않는다고 하면서 "
    waiver = "1심의 절차적 위법을 문제 삼지 않겠다는 의사를 명백히 표시한 경우 공판절차상 하자는 "
    case = trial + time + choice + waiver
    yield "plain", case + "치유된다.", True
    yield "rewrite", case.replace("1심 법원이", "제1심 재판부가").replace(
        "않은 채", "아니한 채"
    ) + "치유된다.", True
    yield "opposite", case + "치유되지 않는다.", False
    for part in (
        time,
        choice,
        "명백히 ",
        "상당한 시간을 ",
        "국민참여재판을 원하지 않는다고 하면서 ",
    ):
        yield "guard", case.replace(part, "") + "치유된다.", None


def challenge(app):
    results = {}
    for _, text, _ in probes():
        q = Query(text, app.book.day)
        paths, report = app.search(q)
        for path in paths:
            validate(q, path)
        if len(paths) > 1 or q.key in results:
            raise ValueError("ambiguous control")
        results[q.key] = dict(
            value=paths[0]["truth"] if paths else None,
            evidence=digest(paths),
            reason=report["first_failure"],
        )
    return results
