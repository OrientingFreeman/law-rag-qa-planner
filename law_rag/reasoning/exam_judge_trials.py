"""Controlled Korean inference trials. Premises are synthetic assumptions, never authorities."""

from .exam_deliberate import SUFFIX
from .exam_live import digest, probabilities
from .exam_juror import OUTCOMES

# Each block uses different subject matter. No development or holdout exam rows.
FIT = (
    ("법원은 통지서를 작성해야 한다.", "법원은 통지서를 작성할 의무가 있다.", 0),
    ("검사는 증거물을 보관할 수 있다.", "검사는 증거물을 보관할 수 없다.", 1),
    ("동의가 있는 경우에만 기록을 열람할 수 있다.", "기록을 열람할 수 있다.", 2),
    ("피고인은 출석할 수 있다.", "변호인은 복사할 수 있다.", 3),
    ("재판장은 5일 이내에 결과를 통지해야 한다.", "재판장은 5일 이내에 결과를 통지해야 한다.", 0),
    ("법원은 의견서를 접수할 의무가 없다.", "법원은 의견서를 접수해야 한다.", 1),
    ("승인을 받은 때에만 검사는 자료를 송부할 수 있다.", "검사는 자료를 송부할 수 있다.", 2),
    ("변호인은 서류를 제출할 수 있다.", "변호인은 신문에 참여할 수 있다.", 3),
)
TEST = (
    ("검사는 신청을 취소할 수 있다.", "검사는 신청을 취소하는 것이 허용된다.", 0),
    ("피고인은 증인을 소환할 수 없다.", "피고인은 증인을 소환할 수 있다.", 1),
    ("허가가 있는 경우에만 증거를 공개할 수 있다.", "증거를 공개할 수 있다.", 2),
    ("재판장은 기일을 정해야 한다.", "검사는 공소를 제기해야 한다.", 3),
    ("법원은 결정서를 교부하여야 한다.", "법원은 결정서를 교부해야 한다.", 0),
    ("판사는 영장을 발부해야 한다.", "판사는 영장을 발부할 의무가 없다.", 1),
    ("요청이 있는 때에만 피의자는 사본을 받을 수 있다.", "피의자는 사본을 받을 수 있다.", 2),
    ("변호인은 감정을 신청할 수 있다.", "피의자는 감정을 신청할 수 있다.", 3),
)

# Separate, non-exam demonstrations. Decide relevance using the form of the claim.
DEMOS = (
    ("담당자는 표를 지워야 한다.", "담당자는 표를 지울 의무가 있다.", 0),
    ("직원은 장부를 옮길 수 없다.", "직원은 장부를 옮길 수 있다.", 1),
    ("확인한 경우에만 상자를 열 수 있다.", "상자를 열 수 있다.", 2),
    ("갑은 회의에 참석한다.", "을은 편지를 받는다.", 3),
    ("기한은 3일이다.", "기한은 3일이다.", 0),
    ("신고 기간은 2일이다.", "신고 기간은 7일이다.", 1),
    ("점심에만 식사가 가능하다.", "식사가 가능하다.", 2),
    ("갑은 신청한다.", "을은 신청한다.", 3),
)
LABELS = ("지지", "반박", "조건 누락", "무관·불충분")
NATURAL = ("맞다", "틀리다", "조건부", "모른다")
PADDING = "별건에서 관리자는 청사 출입자 명단을 보관하고, 담당 직원은 매월 말일에 시설 점검 결과를 보고해야 한다. "


def demos(claim):
    bank = DEMOS[4:] if any(x.isdigit() for x in claim) else DEMOS[:4]
    return " ".join(f"{p}→{c} {'ABCD'[n]}" for p, c, n in bank)


def chat(premise, claim, mode="plain", turn=0):
    if not 0 <= turn < 4 or mode not in ("plain", "long", "natural", "few", "think"):
        raise ValueError("unexpected trial")
    if not all(x.strip() and "<|" not in x for x in (premise, claim)):
        raise ValueError("unsafe text")
    order = tuple((i + turn) % 4 for i in range(4))
    spec = " ".join(f"{k} {LABELS[i]}" for k, i in zip("ABCD", order, strict=True))
    system = "근거만으로 진술을 판정. " + spec + ". 알파벳 한 글자로 답하라."
    if mode == "natural":
        system = "근거와 진술을 비교하라. 결론을 맞다, 틀리다, 조건부, 모른다 중 한 단어로 답하라."
    if mode == "long":
        premise = PADDING + premise
    if mode == "few":
        if turn:
            raise ValueError("unrotated examples required")
        system += "\n예시 " + demos(claim)
    return (
        f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n"
        f"근거 {premise}\n진술 {claim}<|im_end|>\n<|im_start|>assistant\n" + SUFFIX
    )


def jobs():
    for i, (p, c, _) in enumerate(TEST[:4]):
        for name, turn in [
            ("plain", 0),
            ("plain", 1),
            ("plain", 2),
            ("plain", 3),
            ("long", 0),
            ("natural", 0),
            ("think", 0),
        ]:
            yield ("test", i, name, turn), chat(p, c, name, turn)
    for split, rows in (("fit", FIT), ("test", TEST)):
        for i, (p, c, _) in enumerate(rows):
            for name in ("plain", "few"):
                if split == "test" and i < 4 and name == "plain":
                    continue
                yield (split, i, name, 0), chat(p, c, name)


def align(logits, turn):
    probs = probabilities(logits)
    return [probs[(i - turn) % 4] for i in range(4)]


def pick(ps):
    return ps.index(max(ps)) if ps.count(max(ps)) == 1 else None
