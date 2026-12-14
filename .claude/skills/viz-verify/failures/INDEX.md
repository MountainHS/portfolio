# 그림 실패 사례 INDEX

- 검사기 결과의 `case`(예: `failures/VZ-TEXT-OVERLAP.md`)나 `code`로 같은 이름 파일을 엽니다. 증상만 알면 이 표의 키워드를 grep합니다. `V`로 시작하는 행은 기존 결정론 검사가 맡고, 파일 칸은 같은 결함을 다루는 VZ 파일이거나 `—`입니다.
- 판정자는 `J-` 질문 파일만 읽고, 질문 하나에 예/아니오 하나를 냅니다.
- 새 사례는 같은 ID면 그 파일 예시 표에 행을 더하고(합격·불합격 같은 수), 새 증상이면 새 파일과 이 표의 행을 더합니다.

| ID | 주체 | 증상 키워드 | 그림 종류 | 파일 |
|---|---|---|---|---|
| VZ-TEXT-OVERLAP | 검사기 | 글자, 겹침, 라벨, 간트, overlap | matplotlib·Mermaid | VZ-TEXT-OVERLAP.md |
| VZ-MARKER-OVERLAP | 검사기 | 마커, 날짜, ◆, 마일스톤, 겹침 | matplotlib | VZ-MARKER-OVERLAP.md |
| VZ-TEXT-SHAPE | 검사기 | 글자, 막대, 가로선, 간선, 걸침, shape | matplotlib·Mermaid | VZ-TEXT-SHAPE.md |
| VZ-CELL-MARGIN | 검사기 | 칸, 여백, 꽉 참, 띠 제목, margin | matplotlib | VZ-CELL-MARGIN.md |
| VZ-OUT-OF-CANVAS | 검사기 | 그림 밖, 잘림, 범례, 넘침, ylim | matplotlib·SVG | VZ-OUT-OF-CANVAS.md |
| VZ-SVG-FONT-DRIFT | 검사기 | SVG, 글꼴, 글자 폭, 다른 PC, fonttype | SVG | VZ-SVG-FONT-DRIFT.md |
| VZ-TINY-TEXT | 검사기 | 작은 글자, 실효 글자, 판독 불가, 찌그러짐, viewBox | Mermaid·포트폴리오 페이지 | VZ-TINY-TEXT.md |
| VZ-NARROW-DIAGRAM | 검사기 | 좁은 그림, 표시 폭, 찌그러짐, 300px, useWidth | Mermaid·포트폴리오 페이지 | VZ-NARROW-DIAGRAM.md |
| VZ-EDGE-CROSS | 검사기 | 간선, 교차, 전이선, 상태 머신, stateDiagram | Mermaid | VZ-EDGE-CROSS.md |
| VZ-LABEL-WRAP | 검사기 | 노드, 줄바꿈, 꺾임, 라벨, markdownAutoWrap | Mermaid | VZ-LABEL-WRAP.md |
| VZ-WORD-BREAK | 검사기 | 낱말, 끊김, 표 칸, 식별자, word-break | HTML 슬라이드 장면·상세 문서 | VZ-WORD-BREAK.md |
| VZ-RENDER-MISSING | 검사기 | 빈 그림, 안 그려짐, CDN, 오프라인, svg | Mermaid·이미지 | VZ-RENDER-MISSING.md |
| VZ-LAYOUT-SHIFT | 검사기 | 늦게 커짐, 잘림, 글꼴 로드, 표, layout shift | HTML 슬라이드 장면 | VZ-LAYOUT-SHIFT.md |
| VZ-DIAGRAM-ADJACENT | 검사기 | 다이어그램, 연달아, 작은 그림, 본문 없음, deck-only | Mermaid·상세 문서 | VZ-DIAGRAM-ADJACENT.md |
| VZ-PAIRED-NARROW | 검사기 | paired, 좁은 칸, 세로로 깨짐, 라벨 없음, 요점 | HTML 슬라이드 장면 | VZ-PAIRED-NARROW.md |
| VZ-CODE-SPLIT | 검사기 | 코드, 쪼개짐, 분할, 강조 줄, 카드, 1/2 | HTML 슬라이드 장면 | VZ-CODE-SPLIT.md |
| VZ-CODE-HIGHLIGHT-GAP | 검사기 | 강조 막대, 첫 글자, 붙음, 코드, highlight | HTML 슬라이드 장면 | VZ-CODE-HIGHLIGHT-GAP.md |
| VZ-BORDER-INVISIBLE | 검사기 | 테두리, 안 보임, 빈 칸, 편집 모드, border | HTML 슬라이드 장면 | VZ-BORDER-INVISIBLE.md |
| VZ-TOC-LEVEL | 검사기 | 목차, 단계, H4, 들여쓰기, TOC | 상세 문서 | VZ-TOC-LEVEL.md |
| VZ-LINK-GROUP | 검사기 | 링크, 버튼, GitHub, 떨어짐, 캐시 | 포트폴리오 페이지 | VZ-LINK-GROUP.md |
| VZ-CARD-COLUMNS | 검사기 | 카드, 열 수, 한 줄, 인쇄 1열, columns | 포트폴리오 페이지 | VZ-CARD-COLUMNS.md |
| VZ-ORPHAN-HEADING | 검사기 | 고아 제목, 쪽 끝, 인쇄, PDF, orphan | 포트폴리오 페이지(PDF) | VZ-ORPHAN-HEADING.md |
| VZ-PAGE-GAP | 검사기 | 빈 공간, 쪽 수, 그림 높이, 쪽 넘김, PDF | Google Docs(PDF) | VZ-PAGE-GAP.md |
| VZ-FONT-FALLBACK | 검사기 | 글꼴, 대체 글꼴, 맑은 고딕, 쪽 수, PDF | Google Docs(PDF) | VZ-FONT-FALLBACK.md |
| VZ-TOO-DARK | 검사기 | 어두움, 검게, 밝기, 사진, dark | 이미지 | VZ-TOO-DARK.md |
| VZ-NO-MOTION | 검사기 | 변화 없음, 정지, 프레임, GIF, motion | 이미지·영상(GIF) | VZ-NO-MOTION.md |
| VZ-MEDIA-BUDGET | 검사기 | 용량, MB, 폭, 길이, GIF | 이미지·영상(GIF) | VZ-MEDIA-BUDGET.md |
| VZ-OVERLAY-OVERLAP | 검사기 | 배지, 자막, 오버레이, 겹침, 영상 | 이미지·영상(영상) | VZ-OVERLAY-OVERLAP.md |
| VZ-EDGE-BAND | 검사기 | 테두리, 제목 표시줄, 1px 선, 가장자리, crop | 이미지·영상(프레임) | VZ-EDGE-BAND.md |
| J-GANTT-READ | 판정자 | 간트, 가시성, 줄 구분, 눈금, gantt | Mermaid·matplotlib | J-GANTT-READ.md |
| J-FLOW-STRUCTURE | 판정자 | 화살표, 인과, 순환, 점선, 루프, 일렬 | Mermaid·HTML 슬라이드 장면 | J-FLOW-STRUCTURE.md |
| J-SOURCE-MATCH | 판정자 | 본문 불일치, 날짜, 일정, 원문, 코드 설명 | Mermaid·HTML 슬라이드 장면 | J-SOURCE-MATCH.md |
| J-CARD-REPEAT | 판정자 | 카드, 뜻 반복, 핵심 경계, 다이어그램, repeat | HTML 슬라이드 장면 | J-CARD-REPEAT.md |
| J-COMPARE-BALANCE | 판정자 | 대안, 비교, 장단점, 수치, 불균형 | HTML 슬라이드 장면 | J-COMPARE-BALANCE.md |
| J-HERO-BALANCE | 판정자 | Hero, 메타 칸, 깨짐, 비율, 밀도 | 포트폴리오 페이지 | J-HERO-BALANCE.md |
| J-TARGET-VISIBLE | 판정자 | 대상, 작음, 안 보임, 몬스터, 캡처 글자 | 이미지·영상 | J-TARGET-VISIBLE.md |
| J-HIGHLIGHT-TRACK | 판정자 | 강조 상자, 따라감, 추적, 보간, drawbox | 이미지·영상(GIF) | J-HIGHLIGHT-TRACK.md |
| J-IMAGE-CLAIM | 판정자 | 캡션, 그림 설명, 주장, 증빙, 캡처 범위 | 이미지·영상 | J-IMAGE-CLAIM.md |
| J-VIDEO-CUT | 판정자 | 컷, 자막, 의미 없는 전환, 화면 확인 필요, cut | 이미지·영상(영상) | J-VIDEO-CUT.md |
| V01 | `check_overlap.py` 「마커 겹침」 | 마커, 날짜, ◆, 겹침 | matplotlib | VZ-MARKER-OVERLAP.md |
| V02 | `check_overlap.py` 「칸 넘침」 | 칸, 여백, 띠 제목, 꽉 참 | matplotlib | VZ-CELL-MARGIN.md |
| V11 | `tiny-diagram`(note) | 실효 글자, 다이어그램, 작은 글자, 10px | Mermaid | — |
| V18 | 식별자 끊김 JS(수동) | 식별자, 인라인 코드, 줄바꿈, 끊김 | HTML 슬라이드 장면 | — |
| V20 | `points rendered`·`flow-table bracket note starts its own line`·`tiny-diagram` | pair, 요점 사라짐, 표 눌림, 흐름도 작아짐 | HTML 슬라이드 장면 | — |
| V21 | `diagram steps match explanation cards`·`explanation cards do not repeat diagram node text`·`vertical diagram beside cards keeps node text on its written lines` | 카드 중복, 단계 수, 노드 글, 꺾임 | HTML 슬라이드 장면 | — |
| V23 | `paired panel bodies align row by row`·`paired panels placement` | paired, 행 어긋남, 정렬, 행 높이 | HTML 슬라이드 장면 | — |
| V25 | `screen cells share one frame and text rows` | screens, 사진 칸, 틀 크기, 어긋남 | HTML 슬라이드 장면 | — |
| V26 | `code scene keeps code column left and cards column right`·`code-stack` | 코드 장면, 좌우, 쌓임, 넓은 코드 | HTML 슬라이드 장면 | — |
| V27 | `clipped`·`scene-scroll` | 코드 캡션, 두 줄, 넘침, caption | HTML 슬라이드 장면 | — |
| V30 | `clipped` | 장 표지, 빨간 띠, 목록 넘침, clipped | HTML 슬라이드 장면 | — |
| V31 | `clipped`·`font-floor` | 넘침, 요점 빼기, 글자 하한, clipped | HTML 슬라이드 장면 | — |
| V32 | `low-fill` | 빈 장면, 채움률, 납작, low-fill | HTML 슬라이드 장면 | — |
| V33 | `link cards same size` | 링크 카드, 크기, 표지, 맺음 | HTML 슬라이드 장면 | — |
| V34 | `chapterKeywordLine`(목차 키워드·장면 수 표시) | 목차, 장 표지, 장면 수, 들쭉날쭉 | HTML 슬라이드 장면 | — |
| V38 | `body content is vertically centered`·`stage table columns and explicit line breaks`·해결 배지 색 | 세로 가운데, 단계 표, 배지 색, 정렬 | HTML 슬라이드 장면 | — |
| V39 | `print audit` | 인쇄, 1px, 경계 초과, outside | HTML 슬라이드 장면 | — |
| V43 | audit `outside`·`inner-scroll`·`scene-scroll`·`clipped` | deck-only, HTML 그림, 넘침, 칸 | HTML 슬라이드 장면 | — |
| V47 | `PFPage.report().cardTags` | 태그, 카드, 시작 높이, 줄 맞춤 | 포트폴리오 페이지 | — |
| V48 | `verify-checks.py` G | 기술 역량, 카드 높이, 불균일, grid | 포트폴리오 페이지 | — |
