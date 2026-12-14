# VZ-SVG-FONT-DRIFT SVG 글자 폭이 브라우저에서 달라짐
- 주체: 검사기 — `dom_check.mjs`
- 증상: matplotlib가 저장한 간트 SVG를 다른 PC에서 열면 글자 폭이 달라질 수 있습니다(그림 글꼴 맑은 고딕, 문서 본문 Arial).
- 원인: `svg.fonttype = none`이 글자를 글꼴 이름으로 저장합니다.
- 고침: `svg.fonttype none`이면 font-family가 대상 환경에 있는지 확인합니다(V05 초안). 비교하려면 `<그림>.bbox.json`을 함께 저장합니다(README 형식).
- 경계: 2px 또는 3% 이하 차이는 통과합니다(3%는 후보, 실측 안 함). `.bbox.json`이 없으면 비교하지 않습니다.
- 관련 문제: V05
- 출처: `report/시각화-검증/2026-12-09-그림-문제-목록.md` V05(T#5 `local_d63194d0` · R#4 `report/WGO/2026-12-09-우선순위-시각화-사례.md:140`, `output/wgo-6-1-gantt3.py:6` · R3절:127) · README 「matplotlib SVG 글자 폭 기준 파일」
- 상태: 잠재 — Claude가 한계로 기록한 위험이고, 관찰된 결함은 아닙니다.
