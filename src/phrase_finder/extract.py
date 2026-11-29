"""CBETA P5 XML에서 본문 추출 + 권·쪽 위치 보존 (F1).

규칙은 prd.md 3-3, 정규화 기준은 docs/normalization.md를 따른다.
- <text><body> 안의 <p>, <l>, <head> 텍스트만 읽는다.
- 제외 요소·제외 구역은 텍스트만 버리고, 그 안의 <lb>·<milestone>은 위치 추적에 반영한다.
- 제외 요소 뒤의 tail 텍스트는 바깥 맥락에 따라 읽는다.
- 각 글자의 위치는 직전 <lb n>으로 정한다(<pb>가 없는 파일이 있다).

실행: uv run python -m phrase_finder.extract data/raw/T45n1866.xml ...
"""

import csv
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from phrase_finder.normalize import BREAK, is_han, load_gaiji_table, resolve_gaiji
from phrase_finder.structure import (
    EXCLUDED_ELEMENTS,
    KNOWN_DIV_TYPES,
    KNOWN_ELEMENTS,
    NS,
    READ_ELEMENTS,
    qname,
)

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"

# 기본으로 텍스트를 버리는 <cb:div> type
DEFAULT_EXCLUDED_DIV_TYPES = frozenset({"w"})


@dataclass(frozen=True)
class Position:
    """글자 하나의 위치. 필요한 정보(원문 오프셋 등)는 필드를 추가해 확장한다."""

    lb: str          # 쪽·단·줄, 예: "0477a06"
    juan: int | None  # 권 번호 (<milestone unit="juan" n>)


@dataclass
class GaijiUse:
    lb: str
    ref: str
    char: str
    source: str


@dataclass
class ExtractedText:
    doc_id: str
    title: str
    author: str
    text: str                  # 비교용 한자열 (치환 못 한 gaiji 자리는 BREAK)
    positions: list[Position]  # text와 같은 길이
    div_types: Counter = field(default_factory=Counter)
    removed_chars: Counter = field(default_factory=Counter)  # 읽는 범위에서 제거한 비한자
    gaiji: list[GaijiUse] = field(default_factory=list)
    out_of_scope_han: int = 0  # 읽는 범위 밖(p/l/head 밖)에서 발견된 한자 수
    unknown_elements: Counter = field(default_factory=Counter)
    unknown_div_types: Counter = field(default_factory=Counter)

    @property
    def char_count(self) -> int:
        return len(self.text) - self.text.count(BREAK)

    def location(self, i: int) -> str:
        """i번째 글자의 출처 표기. 예: 'T45n1866 0477a06'."""
        return f"{self.doc_id} {self.positions[i].lb}"

    def span_location(self, start: int, end: int) -> str:
        """[start, end) 구간의 출처 표기. 줄을 넘으면 시작~끝."""
        a, b = self.positions[start].lb, self.positions[end - 1].lb
        return f"{self.doc_id} {a}" if a == b else f"{self.doc_id} {a}~{b}"


class _Extractor:
    def __init__(self, root: ET.Element, excluded_div_types: frozenset[str]):
        self.gaiji_table = load_gaiji_table(root)
        self.excluded_div_types = excluded_div_types
        self.lb: str | None = None
        self.juan: int | None = None
        self.chars: list[str] = []
        self.positions: list[Position] = []
        self.result = ExtractedText("", "", "", "", [])

    def emit(self, text: str | None, excluded: bool, reading: bool) -> None:
        if not text or excluded:
            return
        if not reading:
            self.result.out_of_scope_han += sum(1 for ch in text if is_han(ch))
            return
        for ch in text:
            if is_han(ch):
                self._append(ch)
            else:
                self.result.removed_chars[ch] += 1

    def _append(self, ch: str) -> None:
        if self.lb is None:
            raise ValueError("첫 <lb> 앞에 본문 글자가 있어 위치를 정할 수 없습니다.")
        self.chars.append(ch)
        self.positions.append(Position(self.lb, self.juan))

    def walk(self, el: ET.Element, excluded: bool, reading: bool) -> None:
        name = qname(el.tag)
        extra = self.result

        # 위치 표지는 제외 구역 안에서도 반영한다.
        if name == "lb":
            if el.get("ed", "T") == "T":
                self.lb = el.get("n")
        elif name == "milestone" and el.get("unit") == "juan":
            self.juan = int(el.get("n"))

        if name not in KNOWN_ELEMENTS:
            extra.unknown_elements[name] += 1
        if name == "cb:div":
            dtype = el.get("type", "(없음)")
            extra.div_types[dtype] += 1
            if dtype not in KNOWN_DIV_TYPES:
                extra.unknown_div_types[dtype] += 1

        inner_excluded = (
            excluded
            or name in EXCLUDED_ELEMENTS
            or (name == "cb:div" and el.get("type") in self.excluded_div_types)
        )
        inner_reading = reading or name in READ_ELEMENTS

        if name == "g":
            if not inner_excluded and inner_reading:
                entry = resolve_gaiji(el.get("ref", ""), self.gaiji_table)
                self._append(entry.char)
                extra.gaiji.append(GaijiUse(self.lb, el.get("ref", ""), entry.char, entry.source))
            # <g>의 텍스트(PUA)는 쓰지 않는다. tail은 부모가 처리한다.
            return

        self.emit(el.text, inner_excluded, inner_reading)
        for child in el:
            self.walk(child, inner_excluded, inner_reading)
            self.emit(child.tail, inner_excluded, inner_reading)


def extract(
    path: str | Path,
    excluded_div_types: frozenset[str] = DEFAULT_EXCLUDED_DIV_TYPES,
) -> ExtractedText:
    root = ET.parse(path).getroot()
    body = root.find("tei:text/tei:body", NS)
    if body is None:
        raise ValueError(f"<text><body>가 없습니다: {path}")

    ex = _Extractor(root, excluded_div_types)
    ex.walk(body, excluded=False, reading=False)

    result = ex.result
    result.doc_id = root.get(XML_ID, "")
    title = root.find("tei:teiHeader/tei:fileDesc/tei:titleStmt/tei:title[@level='m']", NS)
    author = root.find("tei:teiHeader/tei:fileDesc/tei:titleStmt/tei:author", NS)
    result.title = (title.text or "") if title is not None else ""
    result.author = (author.text or "") if author is not None else ""
    result.text = "".join(ex.chars)
    result.positions = ex.positions
    return result


def save(result: ExtractedText, out_dir: str | Path) -> tuple[Path, Path]:
    """data/processed/에 글자별 위치 TSV와 메타데이터 JSON을 쓴다."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tsv = out_dir / f"{result.doc_id}.tsv"
    with tsv.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["idx", "char", "lb", "juan"])
        for i, (ch, pos) in enumerate(zip(result.text, result.positions)):
            w.writerow([i, ch, pos.lb, pos.juan])
    meta = out_dir / f"{result.doc_id}.meta.json"
    meta.write_text(
        json.dumps(
            {
                "doc_id": result.doc_id,
                "title": result.title,
                "author": result.author,
                "char_count": result.char_count,
                "first_lb": result.positions[0].lb if result.positions else None,
                "last_lb": result.positions[-1].lb if result.positions else None,
                "div_types": dict(result.div_types),
                "gaiji": [asdict(g) for g in result.gaiji],
                "removed_chars": dict(result.removed_chars.most_common()),
                "out_of_scope_han": result.out_of_scope_han,
                "unknown_elements": dict(result.unknown_elements),
                "unknown_div_types": dict(result.unknown_div_types),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return tsv, meta


def format_summary(r: ExtractedText) -> str:
    lines = [f"== {r.doc_id} 『{r.title}』 {r.author}"]
    lines.append(f"추출 글자 수: {r.char_count:,}")
    if r.positions:
        lines.append(f"위치 범위: {r.positions[0].lb} ~ {r.positions[-1].lb}")
    lines.append("cb:div type: " + ", ".join(f"{k} ×{v}" for k, v in sorted(r.div_types.items())))
    for g in r.gaiji:
        lines.append(f"gaiji: {g.lb} {g.ref} → {g.char} ({g.source})")
    removed = "".join(
        f"[{ch if ch.strip() else repr(ch)}]×{n} " for ch, n in r.removed_chars.most_common()
    )
    lines.append(f"제거한 비한자: {removed}")
    if r.out_of_scope_han:
        lines.append(f"[주의] 읽는 범위 밖 한자 {r.out_of_scope_han}자")
    if r.unknown_elements:
        lines.append("[주의] 처리 규칙에 없는 요소: " + ", ".join(sorted(r.unknown_elements)))
    if r.unknown_div_types:
        lines.append("[주의] 알 수 없는 cb:div type: " + ", ".join(sorted(r.unknown_div_types)))
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    for i, path in enumerate(argv):
        if i:
            print()
        result = extract(path)
        print(format_summary(result))
        tsv, meta = save(result, "data/processed")
        print(f"저장: {tsv}, {meta}")


if __name__ == "__main__":
    main(sys.argv[1:])
