# VZ-LAYOUT-SHIFT 로드 뒤 요소 크기가 바뀜
- 주체: 검사기 — `dom_check.mjs`, `page_check.mjs`
- 증상: 표가 나중에 커져 장면에서 조용히 잘렸습니다(렌더러 주석에만 남은 과거 사례).
- 원인: 크기를 늦게 재면 표가 커진 뒤 잘립니다.
- 고침: 지금은 `vboxHtml`이 크기를 먼저 적어 막습니다(V37). 크기는 `document.fonts.ready`·`img.decode()` 뒤에 잽니다(V37 초안).
- 경계: 근거 있는 오탐 경우 없음.
- 관련 문제: V37
- 출처: `report/시각화-검증/2026-12-09-그림-문제-목록.md` V37(T#41 `assets/deck-common.js` 주석, `local_f6d01bcf`(2026-11-27), `local_e787205b`(2026-11-19))
- 상태: 확인됨 — 과거 사례(렌더러 주석 기록).
