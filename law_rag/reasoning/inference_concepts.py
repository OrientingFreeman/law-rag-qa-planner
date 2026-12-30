"""A typed, dated vocabulary for retrieval. No relation licenses substitution in a proof."""

from dataclasses import dataclass
from .exam_modality import standard
from .exam_live import digest


@dataclass(frozen=True)
class Link:
    left: str
    kind: str
    right: str
    article: str
    anchor: str


# Curated index terms, including conventional headings absent from the body.
LINKS = (
    Link("항소", "subtype", "상소", "357", "항소할수"),
    Link("상고", "subtype", "상소", "372", "상고를할수"),
    Link("항고", "subtype", "상소", "402", "항고를할수"),
    Link("피해자", "standing", "고소", "223", "피해자는고소할수"),
    Link("검사", "authority", "공소제기", "246", "검사가제기"),
    Link("피고인", "standing", "상소", "338", "피고인은상소"),
    Link("피의자", "stage", "수사", "215", "범죄수사"),
    Link("피고인", "stage", "공판", "270", "공판기일"),
    Link("피의자", "distinct", "피고인", "202", "피의자를"),
    Link("국선변호인", "subtype", "변호인", "33", "직권으로변호인을선정"),
    Link("필요적변호사건", "contrast", "임의적변호사건", "282", "변호인없이개정하지못"),
    Link("증거능력", "distinct", "증명력", "308", "증명력"),
    Link("증거능력", "related", "증거동의", "318", "증거로할"),
    Link("자백", "distinct", "불이익한진술", "310", "자백"),
    Link("자백", "related", "간이공판절차", "286-2", "자백"),
    Link("전문증거", "related", "전문법칙", "310-2", "진술"),
    Link("공소사실의동일성", "related", "범죄사실의동일성", "298", "공소사실의동일성"),
    Link("공소장변경", "related", "공소사실의동일성", "298", "동일성"),
    Link("증거재판주의", "related", "증명", "307", "증거"),
    Link("항소이유서", "related", "항소심", "361-3", "항소이유서"),
    Link("상고이유서", "related", "상고심", "379", "상고이유서"),
    Link("서면", "contrast", "구술", "237", "구술"),
    Link("석방", "related", "보석", "94", "보석"),
    Link("구속영장", "related", "구속", "70", "구속할수"),
    Link("공소제기", "alias", "기소", "246", "공소는검사"),
    Link("항소법원", "alias", "항소심법원", "361-3", "항소법원"),
)


class Concepts:
    def __init__(self, units, day):
        self.bound = []
        for u in units:
            if (
                u.kind != "statute"
                or not u.key.startswith("cpa.")
                or not u.binding
                or not u.day
                or u.day > day
            ):
                continue
            for link in LINKS:
                if u.ref == link.article and link.anchor in standard(u.text):
                    self.bound.append((link, u.key, digest(u.trace())))
        self.bound.sort(key=lambda b: (b[1], b[0].left, b[0].right))

    def search(self, text):
        s = standard(text)
        return [
            dict(term=l.left, relation=l.kind, target=l.right, id=k, binding=h)
            for l, k, h in self.bound
            if l.left in s or l.right in s
        ]
