"""비교용 텍스트 정규화 (F2, F1 추출 단계에 통합).

기준은 docs/normalization.md에 기록한다. 원문을 고치지 않으며, 여기서 하는 일은
1) 한자가 아닌 문자 제거, 2) gaiji(<g>)를 charDecl에 따라 유니코드로 치환하는 것뿐이다.
이체자·통용자 변환은 v0.1에서 하지 않는다.
"""

import xml.etree.ElementTree as ET
from dataclasses import dataclass

from phrase_finder.structure import NS

# 일치가 가로지르지 않도록 끊는 기호. 치환할 수 없는 gaiji 자리에 넣는다.
BREAK = ""

# 한자로 인정하는 유니코드 범위 (docs/normalization.md 1절)
HAN_RANGES = (
    (0x4E00, 0x9FFF),    # CJK 통합한자
    (0x3400, 0x4DBF),    # 확장 A
    (0x20000, 0x2A6DF),  # 확장 B
    (0x2A700, 0x2B73F),  # 확장 C
    (0x2B740, 0x2B81F),  # 확장 D
    (0x2B820, 0x2CEAF),  # 확장 E
    (0x2CEB0, 0x2EBEF),  # 확장 F
    (0x30000, 0x3134F),  # 확장 G
    (0xF900, 0xFAFF),    # 호환한자
    (0x2F800, 0x2FA1F),  # 호환한자 보충
)


def is_han(ch: str) -> bool:
    """비교 대상 글자인지 판정한다."""
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in HAN_RANGES)


@dataclass(frozen=True)
class GaijiEntry:
    char: str    # 치환할 글자 (없으면 BREAK)
    source: str  # "unicode" | "normal_unicode" | "none"


def _codepoint(value: str) -> str:
    """'U+9EA8' → '麨'."""
    return chr(int(value.removeprefix("U+"), 16))


def load_gaiji_table(root: ET.Element) -> dict[str, GaijiEntry]:
    """<teiHeader>의 charDecl을 읽어 {id: GaijiEntry}를 만든다. 없으면 빈 표."""
    table: dict[str, GaijiEntry] = {}
    for char in root.iterfind("tei:teiHeader//tei:charDecl/tei:char", NS):
        cid = char.get("{http://www.w3.org/XML/1998/namespace}id")
        mappings = {m.get("type"): m.text for m in char.iterfind("tei:mapping", NS)}
        for kind in ("unicode", "normal_unicode"):
            if mappings.get(kind):
                table[cid] = GaijiEntry(_codepoint(mappings[kind]), kind)
                break
        else:
            table[cid] = GaijiEntry(BREAK, "none")
    return table


def resolve_gaiji(ref: str, table: dict[str, GaijiEntry]) -> GaijiEntry:
    """<g ref="#CB00595">의 ref를 치환 글자로 바꾼다. 표에 없으면 BREAK."""
    return table.get(ref.removeprefix("#"), GaijiEntry(BREAK, "none"))
