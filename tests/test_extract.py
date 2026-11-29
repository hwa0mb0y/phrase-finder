"""F1 본문 추출 검증 (prd.md 3-4 1단계 4~7번, 3-5 확인값)."""

import re
from pathlib import Path

import pytest

from phrase_finder.extract import extract
from phrase_finder.normalize import BREAK

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
PUA = re.compile("[-\U000f0000-\U0010ffff]")


@pytest.fixture(scope="module")
def t1866():
    return extract(RAW / "T45n1866.xml")


@pytest.fixture(scope="module")
def t1868():
    return extract(RAW / "T45n1868.xml")


def line(result, lb):
    """한 줄(lb)에 속한 추출 글자."""
    return "".join(c for c, p in zip(result.text, result.positions) if p.lb == lb)


# --- 글자 수와 위치 범위 (3-4 참조 시험값, 3-5) ---

def test_char_counts(t1866, t1868):
    assert t1866.char_count == 42364
    assert t1868.char_count == 6481


def test_doc_ids(t1866, t1868):
    assert t1866.doc_id == "T45n1866"
    assert t1868.doc_id == "T45n1868"
    assert len(t1866.positions) == len(t1866.text)


def test_t1868_range(t1868):
    # 파일은 0514a18부터 시작하지만, 권 제목·저자 표기를 뺀 본문은 0514a25부터다.
    assert t1868.positions[0].lb == "0514a25"
    # 0518c17 이후는 후대 발문(cb:div type="w")이다.
    assert t1868.positions[-1].lb == "0518c15"


def test_juan(t1866, t1868):
    juans = [p.juan for p in t1866.positions]
    assert juans == sorted(juans)
    assert set(juans) == {1, 2, 3, 4}
    assert {p.juan for p in t1868.positions} == {1}


# --- 알려진 구절의 위치 (3-4, N=6 최장 구간) ---

def test_known_phrase_location(t1866, t1868):
    phrase = "云以一佛土滿十方十方入一亦無餘世界本相亦不壞"
    for result, lb in ((t1866, "0505a22"), (t1868, "0517b19")):
        i = result.text.find(phrase)
        assert i >= 0
        assert result.positions[i].lb == lb


# --- 위치 표본 대조 (1단계 4번) ---
# 원본 XML의 해당 줄에서 문장부호와 <anchor>를 뺀 글자. CBETA 웹 뷰어 대조는 연구자가 한다.

@pytest.mark.parametrize(
    "doc, lb, expected",
    [
        ("t1866", "0477b19", "進入別教一乘問臨門三車為實不實耶"),
        ("t1866", "0500a11", "道理故餘句準知又問有耶不也執有"),
        ("t1866", "0505b25", "中所攝一切者但應攝自門中一切豈可"),
        ("t1868", "0516a24", "果因即成果那得言不失因果耶答如地論"),
        ("t1868", "0517c21", "德用耶若十信同果德者即果德是可說之"),
    ],
)
def test_position_samples(doc, lb, expected, request):
    assert line(request.getfixturevalue(doc), lb) == expected


# --- 추출 규칙 (1단계 6번) ---

def test_excludes_juan_title_and_byline(t1866, t1868):
    assert "教義分齊章卷第" not in t1866.text
    assert "大薦福寺沙門法藏述" not in t1866.text
    assert "華嚴一乘十玄門" not in t1868.text
    assert "大唐終南太一山至相寺釋智儼撰" not in t1868.text
    assert "承杜順和尚說" not in t1868.text


def test_excludes_inline_note(t1866, t1868):
    # 0503b18: 自無力<note>反上可知</note>，不據自體
    assert line(t1866, "0503b18") == "以能入自他有力自無力不據自體"
    # 0517a05: 重重<note>復重重成其無</note>盡者 — 협주를 빼면 본문이 이어진다.
    assert line(t1868, "0517a05") == "顯發重重盡者即是因陀羅網門中攝"


def test_corrected_readings(t1866, t1868):
    # <back>의 <app>에서 <lem wit="#wit.cbeta">로 교정된 자리. 본문에는 교정 글자가 들어 있다.
    # 0484b22: 議 (대정장 원래 識), 0514b17: 二 (대정장 원래 三). 연구자가 원본에서 확인함.
    assert line(t1866, "0484b22") == "又若以神通不思議力容得暫現非是彼"
    assert "不思識" not in line(t1866, "0484b22")
    assert line(t1868, "0514b17") == "門就異體門中復有二一者一中多多中一"
    assert "復有三" not in line(t1868, "0514b17")


def test_excludes_appendix_div(t1868):
    assert "華嚴大教闡揚十玄門者" not in t1868.text
    assert "楊文會記" not in t1868.text
    assert all(p.lb < "0518c17" for p in t1868.positions)


def test_lb_inside_excluded_element_is_tracked(t1868):
    # 저자 표기(<byline>) 안의 <lb n="0514a24">를 지나야 0514a25가 맞다.
    assert line(t1868, "0514a24") == ""
    assert line(t1868, "0514a25") == "明一乘緣起自體法界義者不同大乘二乘"


def test_no_unknown_structure(t1866, t1868):
    for r in (t1866, t1868):
        assert not r.unknown_elements
        assert not r.unknown_div_types
        assert r.out_of_scope_han == 0


# --- 특수 한자 (1단계 7번) ---

def test_gaiji_resolved(t1866):
    assert not PUA.search(t1866.text)
    assert line(t1866, "0482c23") == "七日提謂等五百賈人施佛麨蜜佛與授"
    assert [(g.lb, g.ref, g.char, g.source) for g in t1866.gaiji] == [
        ("0482c23", "#CB00595", "麨", "normal_unicode")
    ]


def test_no_gaiji_file(t1868):
    assert not PUA.search(t1868.text)
    assert t1868.gaiji == []


def _tei(header: str, body: str) -> str:
    return (
        '<TEI xmlns="http://www.tei-c.org/ns/1.0" xmlns:cb="http://www.cbeta.org/ns/1.0"'
        f' xml:id="T00n0000"><teiHeader>{header}</teiHeader>'
        f"<text><body>{body}</body></text></TEI>"
    )


def test_gaiji_fallbacks(tmp_path):
    header = (
        "<encodingDesc><charDecl>"
        '<char xml:id="A"><mapping type="unicode">U+4E00</mapping>'
        '<mapping type="normal_unicode">U+4E8C</mapping></char>'
        '<char xml:id="B"><mapping type="PUA">U+F0000</mapping></char>'
        "</charDecl></encodingDesc>"
    )
    body = (
        '<lb n="0001a01"/><p>甲<g ref="#A">\U000f0001</g>乙'
        '<g ref="#B">\U000f0000</g>丙<g ref="#C">\U000f0002</g>丁</p>'
    )
    path = tmp_path / "t.xml"
    path.write_text(_tei(header, body), encoding="utf-8")
    r = extract(path)
    assert r.text == f"甲一乙{BREAK}丙{BREAK}丁"
    assert r.char_count == 5
    assert [g.source for g in r.gaiji] == ["unicode", "none", "none"]


# --- 재현성 (1단계 5번) ---

def test_reproducible(t1866):
    again = extract(RAW / "T45n1866.xml")
    assert again.text == t1866.text
    assert again.positions == t1866.positions
