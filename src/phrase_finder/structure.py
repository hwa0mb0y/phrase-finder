"""CBETA P5 XML 본문 구조 점검 (F1 1단계).

새 문헌을 처음 읽을 때 본문(<text><body>)에 나오는 요소 목록과 <cb:div> type 목록을
보고, prd.md 3-3의 처리 규칙에 없는 요소가 있는지 확인하기 위한 도구다.
원본 파일은 읽기만 한다.

실행: uv run python -m phrase_finder.structure data/raw/T45n1866.xml ...
"""

import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field

NS = {
    "tei": "http://www.tei-c.org/ns/1.0",
    "cb": "http://www.cbeta.org/ns/1.0",
}
_PREFIX = {uri: prefix for prefix, uri in NS.items()}

# prd.md 3-3에서 처리 방식이 정해진 요소 (접두어 없는 이름은 TEI 네임스페이스)
KNOWN_ELEMENTS = {
    # 읽는 요소
    "p": "읽음",
    "l": "읽음(게송)",
    "head": "읽음",
    # 제외 요소
    "cb:docNumber": "제외",
    "cb:jhead": "제외(권 제목)",
    "byline": "제외(저자 표기)",
    "cb:mulu": "제외(목차)",
    "note": "제외(협주)",
    "anchor": "제외(교감 표지)",
    # 위치 표지
    "lb": "위치(줄)",
    "pb": "위치(쪽)",
    "milestone": "위치(권)",
    "cb:juan": "위치(권)",
    # 통과 요소 (텍스트 없음, 무시)
    "lg": "통과(게송 묶음)",
    "caesura": "통과(게송 반구 표지)",
    # 특수 한자
    "g": "gaiji 치환",
    # 구역
    "cb:div": "구역(type으로 판단)",
    "body": "본문 루트",
}

# 텍스트를 읽는 요소와, 그 안의 텍스트를 버리는 요소
READ_ELEMENTS = {"p", "l", "head"}
EXCLUDED_ELEMENTS = {"cb:docNumber", "cb:jhead", "byline", "cb:mulu", "note", "anchor"}

# 알려진 <cb:div> type
KNOWN_DIV_TYPES = {
    "jing": "본문",
    "w": "제외(후대 부가 구역)",
}


def qname(tag: str) -> str:
    """'{uri}local' 형태의 태그를 'cb:local' 또는 'local'(TEI)로 바꾼다."""
    if tag.startswith("{"):
        uri, local = tag[1:].split("}", 1)
        prefix = _PREFIX.get(uri)
        if prefix == "tei":
            return local
        return f"{prefix}:{local}" if prefix else tag
    return tag


def _attr_name(name: str) -> str:
    return qname(name).replace("{http://www.w3.org/XML/1998/namespace}", "xml:")


@dataclass
class StructureReport:
    doc_id: str
    title: str
    element_counts: Counter = field(default_factory=Counter)
    # (요소, 속성, 값) 조합별 개수. 처리 방식이 속성에 따라 달라지는 것만 센다.
    attr_counts: Counter = field(default_factory=Counter)
    div_types: Counter = field(default_factory=Counter)
    unknown_elements: Counter = field(default_factory=Counter)
    unknown_div_types: Counter = field(default_factory=Counter)
    has_char_decl: bool = False
    gaiji_refs_in_body: Counter = field(default_factory=Counter)
    first_lb: str | None = None
    last_lb: str | None = None
    # 본문 텍스트의 한자 수를 어느 맥락에 있는지로 나눠 센다.
    # 키: "읽음", "제외:<요소>", "제외 구역:<type>", "읽기 범위 밖:<부모 요소>"
    han_by_context: Counter = field(default_factory=Counter)


_HAN = re.compile(
    "[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003134f]"
)


def _count_han(text: str | None) -> int:
    return len(_HAN.findall(text)) if text else 0


def _count_text_contexts(el, context: str | None, parent: str, report) -> None:
    """el의 텍스트와 하위 요소를 맥락별로 센다. context는 el 바깥에서 정해진 맥락."""
    name = qname(el.tag)
    inner = context
    if inner is None or inner == "읽음":
        if name in EXCLUDED_ELEMENTS:
            inner = f"제외:{name}"
        elif name == "cb:div" and KNOWN_DIV_TYPES.get(el.get("type", "")) != "본문":
            inner = f"제외 구역:{el.get('type', '(없음)')}"
        elif inner is None and name in READ_ELEMENTS:
            inner = "읽음"
    n = _count_han(el.text)
    if n:
        report.han_by_context[inner or f"읽기 범위 밖:{name}"] += n
    for child in el:
        _count_text_contexts(child, inner, name, report)
        n = _count_han(child.tail)
        if n:
            report.han_by_context[inner or f"읽기 범위 밖:{name}"] += n


# 개수를 따로 보고할 속성
_REPORTED_ATTRS = {
    ("note", "place"),
    ("p", "cb:place"),
    ("lb", "ed"),
    ("pb", "ed"),
    ("milestone", "unit"),
    ("byline", "cb:type"),
    ("cb:juan", "fun"),
    ("lg", "type"),
}


def inspect_structure(path: str) -> StructureReport:
    root = ET.parse(path).getroot()
    doc_id = root.get("{http://www.w3.org/XML/1998/namespace}id", "")
    title_el = root.find(
        "tei:teiHeader/tei:fileDesc/tei:titleStmt/tei:title[@level='m']", NS
    )
    title = title_el.text if title_el is not None and title_el.text else ""

    report = StructureReport(doc_id=doc_id, title=title)
    report.has_char_decl = root.find("tei:teiHeader//tei:charDecl", NS) is not None

    body = root.find("tei:text/tei:body", NS)
    if body is None:
        return report

    for el in body.iter():
        name = qname(el.tag)
        report.element_counts[name] += 1
        if name not in KNOWN_ELEMENTS:
            report.unknown_elements[name] += 1
        for attr, value in el.attrib.items():
            a = _attr_name(attr)
            if (name, a) in _REPORTED_ATTRS:
                report.attr_counts[(name, a, value)] += 1
        if name == "cb:div":
            t = el.get("type", "(없음)")
            report.div_types[t] += 1
            if t not in KNOWN_DIV_TYPES:
                report.unknown_div_types[t] += 1
        elif name == "g":
            report.gaiji_refs_in_body[el.get("ref", "")] += 1
        elif name == "lb":
            n = el.get("n")
            if report.first_lb is None:
                report.first_lb = n
            report.last_lb = n
    _count_text_contexts(body, None, "", report)
    return report


def format_report(r: StructureReport) -> str:
    lines = [f"== {r.doc_id} 『{r.title}』 =="]
    lines.append(f"lb 범위: {r.first_lb} ~ {r.last_lb}")
    lines.append(f"charDecl: {'있음' if r.has_char_decl else '없음'}")
    if r.gaiji_refs_in_body:
        refs = ", ".join(f"{k} ×{v}" for k, v in sorted(r.gaiji_refs_in_body.items()))
        lines.append(f"본문 gaiji: {refs}")
    lines.append("")
    lines.append("[본문 요소]")
    for name, count in sorted(r.element_counts.items()):
        rule = KNOWN_ELEMENTS.get(name, "** 규칙 없음 **")
        lines.append(f"  {name:<14} {count:>6}  {rule}")
    lines.append("")
    lines.append("[속성별 개수]")
    for (name, attr, value), count in sorted(r.attr_counts.items()):
        lines.append(f"  {f'{name} @{attr}={value!r}':<30} {count:>6}")
    lines.append("")
    lines.append("[cb:div type]")
    for t, count in sorted(r.div_types.items()):
        rule = KNOWN_DIV_TYPES.get(t, "** 알 수 없는 type — 연구자 판단 필요 **")
        lines.append(f"  {t:<14} {count:>6}  {rule}")
    lines.append("")
    lines.append("[본문 한자 수 — 맥락별]")
    for ctx, count in sorted(r.han_by_context.items()):
        lines.append(f"  {ctx:<24} {count:>7}")
    if r.unknown_elements:
        lines.append("")
        lines.append("[주의] 처리 규칙에 없는 요소: " + ", ".join(sorted(r.unknown_elements)))
    if r.unknown_div_types:
        lines.append("[주의] 알 수 없는 cb:div type: " + ", ".join(sorted(r.unknown_div_types)))
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    for i, path in enumerate(argv):
        if i:
            print()
        print(format_report(inspect_structure(path)))


if __name__ == "__main__":
    main(sys.argv[1:])
