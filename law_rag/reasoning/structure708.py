"""Source-bound structural review. Offsets are Unicode code points."""

from dataclasses import dataclass
import re
from . import grounded640 as g
from .auto570 import compact


def route(text):
    t = compact(text)
    if re.search("같이(?:판결|결정)한다$", t):
        return "order"
    return (
        "topic"
        if any("topic_only" in p.issues for p in g.extract_claim(text))
        else "other"
    )
