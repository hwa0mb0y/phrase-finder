# phrase-finder

CBETA 화엄 문헌 두 편(T45n1866 『華嚴一乘教義分齊章』, T45n1868 『華嚴一乘十玄門』)에서 공통 구절을 찾아,
대정장 권·쪽·행 위치와 함께 비교하는 연구용 도구. 요구사항은 [`prd.md`](prd.md), 진행 상황은 [`docs/progress.md`](docs/progress.md)에 있다.

## 원본 데이터

원본 XML은 Git에 올리지 않는다. 아래 두 파일을 직접 받아 `data/raw/`에 넣는다. 이 폴더는 읽기 전용이며 수정하지 않는다.

| 파일 | 문헌 | 저자(헤더 표기) | 헤더 날짜 |
|---|---|---|---|
| `data/raw/T45n1866.xml` | 華嚴一乘教義分齊章 (4권) | 唐 法藏述 | 2026-05-19 17:41:09 +0800 |
| `data/raw/T45n1868.xml` | 華嚴一乘十玄門 (1권) | 隋 杜順說．唐 智儼撰 | 2026-05-19 17:41:09 +0800 |

- **받은 곳**: CBETA GitHub 저장소 [cbeta-org/xml-p5](https://github.com/cbeta-org/xml-p5)
- **형식**: CBETA XML TEI P5

### 배포 정보와 이용 조건 (파일 헤더 `<publicationStmt>`에서 그대로 옮김)

두 파일 모두 같다.

```
distributor: 財團法人佛教電子佛典基金會 (CBETA)
             service@cbeta.org
availability: Available for non-commercial use when distributed with this header intact.
```

텍스트 제공자 (헤더 `<projectDesc>`):

- T45n1866: 蕭鎮國大德提供，北美某大德提供，Z先生提供新式標點
  (Text as provided by Mr. Hsiao Chen-Kuo, Text as provided by Anonymous from USA, Punctuated text as provided by Ms. Z)
- T45n1868: 蕭鎮國大德提供，北美某大德提供，CBETA 提供新式標點
  (Text as provided by Mr. Hsiao Chen-Kuo, Text as provided by Anonymous from USA, Punctuated text as provided by CBETA)

## 실행 환경

- Python 3.12 (`.python-version`), 패키지 관리 [uv](https://docs.astral.sh/uv/)
- 처음 한 번: `uv sync`

## 사용법

### 본문 구조 점검

새 문헌을 처음 쓸 때, 본문 요소 목록과 `<cb:div>` type 목록을 보고 처리 규칙에 없는 요소가 있는지 확인한다.

```sh
uv run python -m phrase_finder.structure data/raw/T45n1866.xml data/raw/T45n1868.xml
```

### 본문 추출 (F1)

```sh
uv run python -m phrase_finder.extract data/raw/T45n1866.xml data/raw/T45n1868.xml
```

결과는 `data/processed/`에 저장된다. 이 폴더는 Git에 올리지 않으며, 위 명령으로 언제든 다시 만들 수 있다.

- `<문헌ID>.tsv`: 추출한 한자 한 글자당 한 줄 (`idx`, `char`, `lb`(쪽·단·줄), `juan`(권))
- `<문헌ID>.meta.json`: 제목, 글자 수, 위치 범위, `cb:div` type, gaiji 치환 내역, 제거한 문자 집계

## 테스트

**`data/raw/`에 XML 두 편(T45n1866.xml, T45n1868.xml)을 먼저 넣어야 테스트가 돈다.** 테스트는 `data/processed/`를 쓰지 않는다.

```sh
uv run pytest
```

## 문서

- [`prd.md`](prd.md): 요구사항과 처리 규칙
- [`docs/normalization.md`](docs/normalization.md): 정규화 기준 (한자 범위, 이체자, gaiji)
- [`docs/learning-notes.md`](docs/learning-notes.md): 연구자용 쉬운 설명
- [`docs/progress.md`](docs/progress.md): 한 일, 결정, 다음 할 일
