# viz-check — 그림 결정론 검사기

그림(matplotlib·Mermaid·SVG·HTML 장면·이미지·영상·PDF)을 숫자로 재서, 사람이나 판정 에이전트가 보기 전에 잴 수 있는 결함을 막습니다.
문제 목록: `report/시각화-검증/2026-12-09-그림-문제-목록.md`(V01~V79). 여기서 `D-신규`로 분류한 문제를 이 폴더 검사기가 맡습니다.

## 검사기

| 파일 | 대상 | 실행 |
|---|---|---|
| `mpl_check.py` | matplotlib 그림 | `python tools/viz-check/mpl_check.py <그림 스크립트.py>` · 스크립트 안에서 `from mpl_check import guard_savefig; guard_savefig()` |
| `dom_check.mjs` | 독립 HTML·SVG·Mermaid(`.mmd`) 파일 | `node tools/viz-check/dom_check.mjs <파일> [--width 1280] [--json <out>]` |
| `page_check.mjs` | 이 포크의 페이지(슬라이드·상세 문서·포트폴리오 페이지), 미리보기 서버 필요 | `node tools/viz-check/page_check.mjs <deck|doc|portfolio> [프로젝트] [--json <out>]` |
| `raster_check.py` | PNG·JPG·GIF·영상 파일·PDF | `python tools/viz-check/raster_check.py <파일...> [--json <out>]` |

테스트: `python tools/viz-check/tests/run_tests.py` (검사기마다 좋은 입력은 통과, 망친 입력은 지정 코드로 실패하는지). `tools/verify-checks.py --only J`도 같은 테스트를 부릅니다.

## 결과 규약 (모든 검사기 공통)

- 화면: 결함 한 줄에 하나 `FAIL|WARN <코드> <대상> — <설명>`, 끝에 `viz-check: fail n / warn m`.
- `--json <경로>`: 아래 객체의 배열.

```json
{"code": "VZ-TEXT-OVERLAP", "severity": "fail", "target": "파일 또는 선택자", "message": "한국어 설명(잰 값 포함)",
 "bbox": [x0, y0, x1, y1], "issue": "V08", "case": "failures/VZ-TEXT-OVERLAP.md"}
```

- `bbox`는 화면 픽셀(좌상단 원점), 없으면 생략. `case`는 `.claude/skills/viz-verify/failures/` 안 실패 사례 파일(없을 수 있음).
- 종료 코드: fail이 하나라도 있으면 1, 아니면 0. 입력 오류는 2.
- 임계값은 각 검사기 맨 위 상수 표 한 곳에 둡니다(문제 목록의 후보값에서 시작, 실측 뒤 조정).

## 코드 표

| 코드 | 심각도 | 잡는 것 | 문제 | 검사기 |
|---|---|---|---|---|
| VZ-TEXT-OVERLAP | fail | 글자끼리 상자 교차 | V08 (+기존 간트) | mpl, dom |
| VZ-MARKER-OVERLAP | fail | 글자와 마커(크기 pt→px 포함) 교차 | 기존 간트 | mpl |
| VZ-TEXT-SHAPE | fail | 글자와 남의 막대·칸·가로선·간선 교차 | V04, V08, V09 | mpl, dom |
| VZ-CELL-MARGIN | fail | 글자가 자기 칸 여백 안에 안 들어감(정렬 무관) | 기존 간트, V04 | mpl |
| VZ-OUT-OF-CANVAS | fail | 그림 밖 넘침(x·y 모두, 범례·패치 포함) | V03 | mpl, dom |
| VZ-SVG-FONT-DRIFT | warn | 저장 SVG를 브라우저로 열었을 때 글자 폭 차이 | V05 | dom |
| VZ-TINY-TEXT | fail | 실효 글자 크기 미달(표시 폭 ÷ viewBox 폭 반영) | V07, V12, V52, V53 | dom, page |
| VZ-NARROW-DIAGRAM | warn | 그림 표시 폭이 부모 칸에 비해 너무 좁음 | V07, V52 | dom, page |
| VZ-EDGE-CROSS | warn | 간선끼리 교차 | V09 | dom |
| VZ-LABEL-WRAP | fail | 노드 라벨이 원문보다 많은 줄로 꺾임 | V13 | dom, page |
| VZ-WORD-BREAK | fail | 표 칸 낱말이 중간에서 끊김 | V19 | dom, page |
| VZ-RENDER-MISSING | fail | 그림이 안 그려짐(svg 0개·크기 0·단색 PNG) | V14 | dom, raster |
| VZ-LAYOUT-SHIFT | fail | 글꼴·그림 로드 뒤 요소 크기가 바뀜 | V37 | dom, page |
| VZ-DIAGRAM-ADJACENT | warn | 다이어그램 둘 사이에 본문이 없음 | V17 | page |
| VZ-PAIRED-NARROW | warn | paired 칸이 좁아 글이 세로로 깨짐 | V24 | page |
| VZ-CODE-SPLIT | warn/fail | 코드가 장면 사이에서 쪼개짐·강조 줄과 설명 카드가 다른 장면 | V28 | page |
| VZ-CODE-HIGHLIGHT-GAP | warn | 코드 강조 막대가 첫 글자에 붙음 | V29 | page |
| VZ-BORDER-INVISIBLE | fail | 표시해야 할 테두리가 안 보임·칸이 빔 | V44 | page |
| VZ-TOC-LEVEL | fail | 목차 단계가 구분 안 됨 | V46 | page |
| VZ-LINK-GROUP | warn | 같은 종류 링크 버튼이 떨어져 있음 | V50 | page |
| VZ-CARD-COLUMNS | fail | 카드가 기대 열 수로 안 놓임(화면·인쇄) | V51, V54 | page |
| VZ-ORPHAN-HEADING | fail | 인쇄 쪽 끝 고아 제목 | V55 | raster(PDF) |
| VZ-PAGE-GAP | warn | PDF 쪽 하단 빈 공간·쪽 수 초과 | V71 | raster(PDF) |
| VZ-FONT-FALLBACK | fail | PDF에 지정 글꼴이 안 들어감 | V72 | raster(PDF) |
| VZ-TOO-DARK | warn | 이미지가 너무 어둡거나 밋밋함 | V58 | raster |
| VZ-NO-MOTION | warn | GIF·영상 프레임 변화가 거의 없음 | V59 | raster |
| VZ-MEDIA-BUDGET | fail | GIF 용량·폭·길이 기준 초과 | V60 | raster |
| VZ-OVERLAY-OVERLAP | fail | 영상 오버레이 상자와 자막·글자 상자 교차 | V62 | raster |
| VZ-EDGE-BAND | fail | 프레임 가장자리 띠(창 테두리·1px 선) | V63 | raster |

## 판정에서 정한 것 (2026-12-09)

- **자기 칸(mpl)**: 글자 중심을 담고 글자 상자 넓이의 60% 이상을 덮는 가장 작은 사각형. 칸 밖에 붙은 행 라벨은 자기 칸이 없어 여백 검사 대상이 아닙니다. 글자를 가로지르는 남의 얇은 막대는 `VZ-TEXT-SHAPE`로 잡힙니다.
- **그림 밖(mpl)**: 기준은 `fig.bbox`. `bbox_inches="tight"`는 그림 크기를 바꿔 슬라이드에서 글자가 작아지므로 기준으로 쓰지 않습니다. 축 클립으로 잘리는 범례·패치는 클립 상자로 따로 잡습니다(V03).
- **마커(mpl)**: 선 전체 상자가 아니라 데이터 점마다 `markersize × dpi / 72`(◆는 대각선 1.41배) 상자.
- **좁은 그림(dom·page)**: 폭 비율 < 0.5이고 viewBox 원래 폭보다 줄었을 때만, 가로형(폭 ≥ 높이)만.
- **svg 0개(dom)**: `.mmd`·`.svg` 입력이거나 mermaid 블록이 있을 때만 셉니다.
- **표 낱말 끊김(dom·page)**: 인라인 코드 식별자도 같은 낱말로 셉니다(`RoomClien/t`).
- **Mermaid 버전**: `dom_check.mjs`가 실행할 때마다 `doc.html`의 CDN 주소를 읽어 같은 버전을 씁니다.
- **가장자리 띠(raster)**: 띠 줄 표준편차 ≤ 12(한 색 줄)일 때만. 1~4px만 보므로 두꺼운 제목 표시줄은 못 잡습니다.

## matplotlib SVG 글자 폭 기준 파일 (`VZ-SVG-FONT-DRIFT`)

`<그림>.svg` 옆에 `<그림>.bbox.json`을 두면 브라우저로 연 글자 폭과 비교합니다(2px 또는 3% 초과 warn).

```json
{"generator": "matplotlib 3.x", "unit": "svg user unit (pt)",
 "texts": [{"gid": "label0", "text": "Sprint planning", "width": 95.0}]}
```

`width` = 회전 전 `Text.get_window_extent(renderer).width × 72 / fig.dpi`. `gid`가 있으면 그 id의 `<g>` 안 `<text>`와, 없으면 같은 글자의 n번째 `<text>`와 짝짓습니다.

## 알려진 한계

- 영상 오버레이 겹침은 OCR을 하지 않습니다. 글자 상자는 렌더 설정(ASS 등)에서 계산해 `--text-boxes`로 넘깁니다(아직 연결 없음).
- PDF 검사는 합성 PDF로만 확인했습니다. 인쇄 열 수(page `VZ-CARD-COLUMNS`)는 인쇄 에뮬레이션 703px 기준입니다.
- 사선·계단선·원·다각형과 글자 교차(mpl), stateDiagram `state "…" as X` 라벨 원문 줄 수(dom)는 보지 않습니다.
