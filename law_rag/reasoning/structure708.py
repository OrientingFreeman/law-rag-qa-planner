"""Source-bound structural review. Offsets are Unicode code points."""

from dataclasses import dataclass
import re
from . import grounded640 as g
from .auto570 import compact


def route(text):
    t = compact(text)
    if re.search("같이(?:판결|결정)한다$", t):
        return "order"
    if re.search(
        r"(?:주장|상고이유|논지|소론).{0,40}(?:이유가?없다|받아들일수없다|있다|아니다)$",
        t,
    ):
        return "argument"
    if re.search(r"(?:규정하고있다|규정한다|정하고있다)$", t):
        return "quotation"
    if re.search(r"(?:하였다|되었다|사실이인정된다|알수있다)$", t):
        return "history"
    return (
        "topic"
        if any("topic_only" in p.issues for p in g.extract_claim(text))
        else "other"
    )
