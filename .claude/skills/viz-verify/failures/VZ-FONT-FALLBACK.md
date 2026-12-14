# VZ-FONT-FALLBACK PDF에 지정 글꼴이 안 들어감
- 주체: 검사기 — `raster_check.py`(PDF)
- 증상: 맑은 고딕을 넣자 PDF에서 굴림·Arial로 바뀌고 13쪽으로 늘어났습니다(Google Docs).
- 원인: Google Docs에 Malgun Gothic이 없어 대체 글꼴로 넓어졌습니다.
- 고침: (원인에서 추론) Google Docs에 있는 글꼴을 지정하고, 내보낸 PDF의 임베드 글꼴로 확인합니다.
- 경계: 근거 있는 오탐 경우 없음. PDF 검사는 합성 PDF로만 확인했습니다(README 한계).
- 관련 문제: V72
- 출처: `report/시각화-검증/2026-12-09-그림-문제-목록.md` V72(R#31 `report/WGO/2026-12-08-창업계획서-피드백-반영.md:402-404` · G#20 `12-09_WGO-창업계획서-압축-형식:7, 11, 21`)
- 상태: 확인됨
