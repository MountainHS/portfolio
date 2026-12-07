// 카드의 mermaid 그림을 영상용 큰 글자로 그린다. make_cards.py는 headless 크롬이 이 렌더를 기다린 뒤 찍는다
mermaid.initialize({
  startOnLoad: true,
  theme: "dark",
  themeVariables: { fontFamily: "Malgun Gothic", fontSize: "30px", primaryColor: "#16384d", primaryBorderColor: "#ffd94a", lineColor: "#ffd94a", primaryTextColor: "#f2f5f7" },
  markdownAutoWrap: false,
  // htmlLabels false: 글자를 SVG text로 재서 칸 폭을 정함 (html 글자는 글꼴 로드 전 폭으로 재서 한 글자씩 꺾였음)
  flowchart: { nodeSpacing: 60, rankSpacing: 90, padding: 22, htmlLabels: false, useMaxWidth: false, wrappingWidth: 900 },
});
