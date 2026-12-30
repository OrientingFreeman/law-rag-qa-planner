"""Elapsed time from exact event stamps. This does not infer a legal deadline from a date."""

from datetime import datetime
import re
from .exam_auto import normal
from .exam_fact_bindings import SENTENCE
from .exam_live import digest
from .exam_independent import proof

PERSON = r"[甲乙丙丁戊己庚辛壬癸A-Z]"
EVENT = r"긴급체포|체포|구속|석방|압수|수색|기소|송달|선고"
STAMP = re.compile(
    rf"({PERSON})(?:은|는|이|가)(\d{{4}})년(\d{{1,2}})월(\d{{1,2}})일(\d{{1,2}})시(?:(\d{{1,2}})분)?에?({EVENT})(?:되었다|됐다)"
)
ORDER = re.compile(rf"({PERSON})의({EVENT})(?:은|는)({PERSON})의({EVENT})보다(앞선다|늦다)")
ELAPSED = re.compile(
    rf"({PERSON})의({EVENT})부터({PERSON})의({EVENT})까지(\d+)시간(이내이다|을초과한다|이경과하였다)"
)


def stamps(passage):
    events = {}
    for clause in SENTENCE.split(passage.strip()):
        # Convert only an exact local calendar timestamp. Do not round times with 경.
        text = re.sub(
            r"(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{1,2}):(\d{2})(?![\d:])",
            r"\1년\2월\3일\4시\5분",
            clause,
        )
        m = STAMP.fullmatch(normal(text))
        if not m:
            continue
        person, *parts, event = m.groups()
        key = person, event
        try:
            when = datetime(*(int(x or 0) for x in parts))
        except ValueError:
            when = None
        # A second mention needs an event identity, even if a stamp repeats.
        events[key] = None if key in events or when is None else (when, digest(clause.strip()))
    return events


def compare_clock(events, claim):
    text = normal(claim)
    m = ORDER.fullmatch(text) or ELAPSED.fullmatch(text)
    if not m:
        return None
    start = events.get((m[1], m[2]))
    end = events.get((m[3], m[4]))
    if not start or not end or start[1] == end[1]:
        return None
    minutes = int((end[0] - start[0]).total_seconds() // 60)
    if m.re is ORDER:
        value = minutes > 0 if m[5] == "앞선다" else minutes < 0
    else:
        if minutes < 0:
            return None
        limit = 60 * int(m[5])
        value = {
            "이내이다": minutes <= limit,
            "을초과한다": minutes > limit,
            "이경과하였다": minutes == limit,
        }[m[6]]
    return dict(
        method="explicit_clock",
        truth=value,
        minutes=minutes,
        facts=[start[1], end[1]],
        ids=[],
        hashes=[],
    )


def calendar_rules(units, claim):
    # The two exceptions must be bound separately; no default assumption about a holiday.
    first = units.get("cpa.66.1")
    last = units.get("cpa.66.3")
    if not first or not last or first.source != last.source:
        return []
    t = normal(claim)
    m = re.fullmatch(
        r"(공소시효|시효|구속)기간을계산할(?:때|경우)(?:에는|에)?초일은시간을계산함이없이1일로산정하며(공소시효|시효|구속)기간의말일이공휴일또는토요일에해당하는날인경우에도기간에(산입한다|산입하지않는다)",
        t,
    )
    if not m or m[1] != m[2]:
        return []
    a = normal(first.text)
    b = normal(last.text)
    if (
        a.endswith(".단시효와구속기간의초일은시간을계산함이없이1일로산정한다")
        and b
        == "기간의말일이공휴일또는토요일에해당하는날은기간에산입하지않는다.단시효와구속의기간에관하여서는예외로한다"
    ):
        return [proof("calendar_exceptions", m[3] == "산입한다", [first, last])]
    return []
