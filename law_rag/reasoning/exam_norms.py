"""Reviewed projections from authority spans. The head only supplies omitted subject matter."""

from dataclasses import dataclass
from functools import lru_cache
import re


@dataclass(frozen=True)
class Norm:
    name: str
    anchors: tuple
    scope: str
    accepts: str
    rejects: str
    suffix: str = ""
    context: str = ""

    @lru_cache(None)
    def pattern(self):
        return re.compile(
            f"(?:{self.scope})(?:(?P<yes>{self.accepts})|(?P<no>{self.rejects}))(?:{self.suffix})"
        )

    def match(self, stem, claim, sources, normalize):
        if self.context and not re.search(self.context, stem):
            return None
        m = self.pattern().fullmatch(claim)
        if not m:
            return None
        evidence = []
        for key, text in self.anchors:
            u = sources.get(key)
            if not u or not text or normalize(text) not in normalize(u.text):
                return None
            evidence.append(u)
        return m["yes"] is not None, evidence


def statute(key, fragment):
    return ("cpa." + key, fragment)


TIME = (
    Norm(
        "limitations_day",
        (statute("66.1", "초일은 시간을 계산하지 아니하고 1일로 산정한다"),),
        "(?:공소)?시효(?:기간)?(?:를|을|의기간을)계산할(?:때|경우)(?:에는|는)?초일(?:을|은)",
        "산입한다|산입해야한다",
        "산입하지않는다|산입하지않아야한다",
    ),
    Norm(
        "review_toll",
        (statute("262-4.1", "재정결정이 확정될 때까지 공소시효의 진행이 정지된다"),),
        "재정신청이있으면재정결정(?:의확정|이확정될)때까지공소시효(?:의진행)?가",
        "정지된다",
        "정지되지않는다|중단된다",
    ),
    Norm(
        "limitation_disposition",
        (statute("326.0", "면소의선고"), statute("326.0", "공소의시효가완성")),
        "(?:공소제기후(?:사건에대하여)?)?공소시효가완성(?:된사실이판명된|된|되었을)경우(?:에는)?(?:법원은)?",
        "면소(?:의)?판결",
        "공소기각(?:결정|판결)|무죄판결",
        "(?:을|를)(?:한다|해야한다|선고한다)",
    ),
    Norm(
        "prosecution_withdrawal",
        (statute("255.1", "제1심판결의선고전까지취소"),),
        "(?:검사는)?(?:공소를제기한피고사건에대하여)?(?:공소를)?",
        "(?:제)?1심판결(?:의)?선고전",
        "(?:판결이확정될|상고심판결선고|항소심판결선고)(?:때)?",
        "까지(?:그)?(?:공소를)?취소할수있다",
    ),
    Norm(
        "private_custody_clock",
        (("p159905.2", "기산점은체포시가아니라"), ("p159905.2", "인도받은때")),
        "(?:사인|일반인|검사또는사법경찰관리아닌이)(?:이|에의하여)현행범인(?:이|을)체포(?:한|된)후(?:불필요한지체없이)?(?:검사또는사법경찰관리|수사기관)에게인도된경우(?:위|구속영장청구기간인)?48시간의기산점은(?:현행범인)?",
        "인도시|인도받은때",
        "체포시|체포한때",
        "이다|다",
    ),
    Norm(
        "private_delivery",
        (("p159905.2", "인도받은때"),),
        "(?:사인|일반인)이현행범인을체포하여수사기관에인도한경우수사기관이그피의자를구속하고자할때에는수사기관이사인으로부터현행범인을",
        "인도받은",
        "체포한",
        "때로부터48시간이내에구속영장을청구해야한다",
    ),
)
NORMS = TIME
