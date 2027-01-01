"""459. Keep the confessing party, the source and the asserted degree separate."""

import re
from .proof462_forms import Claim, formula, surface

START = r"피고인(?:[甲乙丙丁])?(?:이|가)"
END = r"자백(?:하는때에|한경우|하는경우)(?:는)?,?"
RESULT = r"(?:이|가)제출된경우(?:에는|는|에)?,?피고인의자백에대한보강증거가(될수있다|될수없다|될수는없다)"
SCENES = {
    "motive_only": (
        r"주거침입(?:의범행|사실)을",
        r"주거침입행위의동기에관한참고인의전문진술",
        "공소사실의객관적부분과관련이없는것이어서자백에대한보강증거가될수없다고본사례",
    ),
    "observed_absence": (
        r"간통사실을",
        r"그범행(?:시점|일시경)에가출과외박이잦아의심을하게되었다는남편의진술조서",
        "가출과외박이잦았다는내용의남편진술과간통자백에대한보강증거",
    ),
    "property_trace": (
        r"(?P<item>금?반지)를편취(?:하였|했)다고",
        r"피고인으로부터(?:그)?(?P=item)를매입(?:하였|했)다는참고인의진술",
        "편취물품의소재내지행방에부합하는진술",
    ),
}
PATTERNS = {
    k: re.compile(START + event + END + source + RESULT)
    for k, (event, source, _) in SCENES.items()
}


def corroboration(raw):
    s = surface(raw)
    for subject, pattern in PATTERNS.items():
        if m := pattern.fullmatch(s):
            return formula(
                "corroboration",
                Claim(
                    "possible_support",
                    subject,
                    "yes" if m.groups()[-1] == "될수있다" else "no",
                    SCENES[subject][2],
                    (m.groupdict().get("item", ""),),
                ),
            )
