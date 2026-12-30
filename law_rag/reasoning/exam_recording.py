"""Bind the creator and speaker of a submitted recording. Only test a necessary condition."""

import re
from .exam_clock import PERSON
from .exam_auto import normal
from .exam_fact_bindings import SENTENCE
from .exam_independent import proof
from .exam_live import digest

DEVICE = r"(?:휴대폰|휴대전화|스마트폰|녹음기)"
RECORD = re.compile(
    rf"({PERSON})[은는이가]([^“”‘’]{{0,50}}?)({PERSON})[이가](?:[“\"][^“”\"]+[”\"]라고)?(?:말하는것|진술하는것)을(?:자신의)?({DEVICE})(?:으로|로)녹음(?:하였다|했다)$"
)
FILED = re.compile(
    rf"({PERSON})의({DEVICE})에저장된({PERSON})의(?:발언|진술|협박|대화)(?:내용)?이?담긴녹음파일(?:의)?사본을증거로제출(?:하였다|했다)$"
)
NECESSITY = re.compile(
    rf"({PERSON})의녹음파일(?:의)?사본(?:에대한|의)증거능력이인정되기위해서는(?:해당|그)?사본이복사과정에서편집되는등(?:의)?인위적개작없이원본(?:의)?내용그대로복사된것임이(증명되어야한다|증명될필요가없다)"
)
UNSAFE = re.compile(r"주장|가정|아니|대신|여부|만약|다른|조작|이라고한다|위조|경우")


def recording(licensed, passage, claim):
    u = licensed.get("p165432.1")
    m = NECESSITY.fullmatch(normal(claim))
    if not m or not u:
        return None
    source = normal(u.text)
    if not (
        "대화내용을녹음한파일등전자매체" in source
        and source.endswith(
            "사본일경우에는복사과정에서편집되는등의인위적개작없이원본의내용그대로복사된사본임이증명되어야한다"
        )
    ):
        return None
    made = []
    filed = []
    for part in SENTENCE.split(passage.strip()):
        s = normal(part)
        if "녹음" not in s:
            continue
        if UNSAFE.search(s):
            return None
        if a := RECORD.search(s):
            if re.search(rf"{PERSON}[은는이가]", a[2]) or a[1] == a[3]:
                return None
            made.append(((a[1], a[4], a[3]), digest(part)))
        elif b := FILED.search(s):
            filed.append((b.groups(), digest(part)))
        elif re.search("녹음(?:하|했|된)|제출", s):
            return None
    if len(made) != 1 or len(filed) != 1 or made[0][0] != filed[0][0] or m[1] != made[0][0][0]:
        return None
    return dict(
        proof("recording_copy_requirement", m[2] == "증명되어야한다", [u]),
        facts=[made[0][1], filed[0][1]],
    )
