"""428. Signed status for a procedural step, not an inference about every case."""

from dataclasses import dataclass
import re
from .track432_scope import Scope

MODE = re.compile(
    r"(필수적|의무적|임의적|재량적)(?:인)?(?:절차|사항)?(이다|[이가]아니다)"
)
PREDICATE = re.compile(r"(필수|의무|임의|재량)(이다|[이가]아니다)")


@dataclass(frozen=True)
class Status:
    scope: Scope
    mode: str
    positive: bool

    def compare(self, observed):
        # Only two positive, mutually exclusive source classifications are
        # licensed. No contraposition from silence or a mere prohibition.
        if observed in ("required", "discretionary"):
            return (self.mode == observed) == self.positive


def status(scope, s):
    m = MODE.fullmatch(s) or PREDICATE.fullmatch(s)
    if m:
        mode = "required" if m[1].startswith(("필수", "의무")) else "discretionary"
        return Status(scope, mode, m[2] == "이다")


def render(x):
    track = {"ordinary": "통상의재판", "jury": "국민참여재판"}[x.scope.track]
    event = {"referral": "공판준비절차는", "hearing": "공판준비기일은"}[x.scope.event]
    mode = {"required": "필수적", "discretionary": "임의적"}[x.mode]
    return (
        track + "에서는" + event + mode + ("절차이다" if x.positive else "절차가아니다")
    )
