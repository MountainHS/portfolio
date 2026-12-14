# VZ-RENDER-MISSING 그림이 안 그려짐
- 주체: 검사기 — `dom_check.mjs`, `raster_check.py`
- 증상: `make_cards.py`가 mermaid를 CDN에서 받아, 오프라인이면 영상 카드 그림이 비어 찍힙니다.
- 원인: 외부 CDN 의존, 빈 그림 검사 없음.
- 고침: (원인에서 추론) mermaid를 CDN 대신 로컬에서 불러오거나, 렌더 뒤 svg 수를 확인하고 캡처합니다.
- 경계: svg 0개는 `.mmd`·`.svg` 입력이거나 mermaid 블록이 있을 때만 셉니다. mermaid 없는 HTML은 정상입니다(README).
- 관련 문제: V14
- 출처: `report/시각화-검증/2026-12-09-그림-문제-목록.md` V14(G#8 `12-07_WGO-본영상-개선:16-17, 21`)
- 상태: 잠재 — 회고 「남은 위험」에 적힌 것이고, 빈 그림이 찍힌 기록은 없습니다.
