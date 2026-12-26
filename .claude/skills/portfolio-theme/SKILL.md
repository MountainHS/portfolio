---
name: portfolio-theme
description: 수강생이 첨부한 웹페이지 스크린샷(또는 사이트 주소)에서 색·모양·영문 글꼴·효과를 정해진 규칙으로 뽑아 theme/theme.css 한 파일에 쓰고, 포트폴리오 페이지·슬라이드·상세 문서 세 페이지에 함께 입힌다. 사용자가 이미지·사이트를 보여 주며 "이런 느낌으로", "이 사이트 테마·색으로 바꿔줘", "밝은/어두운 테마로", "버튼 덜 둥글게·광채 빼 줘"처럼 페이지의 색·스타일·테마를 바꿔 달라고 하거나, "글자 조금 크게", "여백 줄여 줘"처럼 크기·간격을 조금 고쳐 달라고 하거나(→ theme/my.css), /portfolio-theme를 입력할 때 사용. 다른 페이지의 배치를 따라 하는 요청은 /portfolio-layout(→ /portfolio-custom), 배치를 새로 그리는 요청은 /portfolio-custom.
argument-hint: "[되돌리기 | 덧붙일 요청 — 예: 강조색은 내 색 유지, 광채는 약하게]"
---

# /portfolio-theme — 레퍼런스 화면에서 테마 뽑기

인자: `$ARGUMENTS`

수강생이 보여 준 화면에서 **색·모양·영문 글꼴·효과**를 [rules.md](rules.md)의 규칙으로 뽑아 **`theme/theme.css` 한 파일**에 씁니다.
세 렌더러가 이 파일을 렌더러 CSS 다음에 싣기 때문에 포트폴리오 페이지·슬라이드·상세 문서가 함께 바뀝니다.

**테마로 쓰는 파일은 `theme/theme.css` 하나뿐입니다.** 글자 크기·여백처럼 손잡이에 없는 작은 요청은 `theme/my.css`에 씁니다(§6만 따름).
렌더러(`index.html`·`portfolio.html`·`project.html`·`doc.html`·`assets/`)·`src/`·`profile.md`·`data/`는 고치지 않습니다.
렌더러에 쓴 테마는 `/portfolio-update`가 새 판과 합칠 때 겹쳐서 바뀔 수 있지만, `theme/theme.css`는 업데이트가 건드리지 않습니다.

**`theme/theme.css`를 통째로 다시 쓰지 않습니다.** 이 명령의 것은 [rules.md](rules.md) §1의 손잡이(`--t-*`)와 영문 글꼴 `@import`(그리고 그 줄의 설명·머리 주석)뿐이고, **나머지는 모두 수강생의 것**입니다.
수강생이 직접 쓴 규칙은 `/* ▼ 내 규칙 … */` 줄 아래에 그대로 둡니다. 새 테마·되돌리기·작은 수정이 모두 `write-theme.py`를 거치면 이렇게 됩니다.

## 0. 되돌리기

`$ARGUMENTS`가 `되돌리기`면 아래를 돌리고, §4-2(포트폴리오 페이지)만 확인한 뒤
"기본 테마(어두운 바탕 · profile.md 강조색)로 돌아갔습니다"라고 알리고 끝냅니다. 스크립트의 `[참고]`(그대로 둔 규칙 등)도 함께 알립니다.

```bash
python .claude/skills/portfolio-theme/write-theme.py --reset theme/theme.css      # 없으면 py
```

## 1. 입력 확인

- **스크린샷이 첨부됨** → 그것을 씁니다. 여러 장이면 모두 보고 공통된 인상을 뽑습니다(한 장에만 있는 색은 강조로 쓰지 않음).
  그림이 파일 경로로 주어졌으면 rules.md §2의 `sample-colors.py`로 실제 픽셀 색을 읽습니다(붙여 넣은 그림처럼 파일이 없으면 눈대중).
- **주소만 있음** → 브라우저 도구가 있으면 그 주소를 열어 첫 화면과 한두 번 스크롤한 화면을 스크린샷으로 봅니다. 로그인·쿠키 동의·팝업은 누르지 않습니다(거절이 있으면 거절).
  브라우저 도구가 없으면 "그 사이트 화면을 캡처해서 첨부해 주세요"라고 안내하고 멈춥니다.
- **둘 다 없이 말로만**("네온 느낌 다크 테마") → 같은 규칙(§2)으로 정하되, 보고에 "참고 화면 없이 말로 정한 테마"라고 적습니다.
- 웹페이지가 아니라 게임 화면·일러스트여도 됩니다. 색은 같은 순서로 뽑고, 모양·글꼴은 화면에 근거가 없으면 기본값(카드 `20px` · 알약 · Montserrat)에 둡니다.

## 2. 준비

1. [rules.md](rules.md)를 읽습니다(손잡이 표 §1 · 뽑는 순서 §2 · 대비 §3 · 고정 §4).
2. 렌더러가 테마 파일을 싣는지 확인: `portfolio.html`(없으면 `index.html`)에 `theme/theme.css` 링크가 없으면 옛 렌더러입니다 → "먼저 `/portfolio-update`로 템플릿을 업데이트해 주세요"라고 안내하고 멈춥니다.
3. 지금 `theme/theme.css`를 읽습니다. 손잡이(`--t-…`)가 이미 있으면 **이미 테마가 있는 것**입니다. 새 화면으로 덮어쓴다고 보고에 적습니다(손으로 고친 손잡이 값이 사라짐 — git으로 되돌릴 수 있음. 직접 쓴 규칙은 남음).
   대화가 "버튼 덜 둥글게"처럼 **지금 테마를 조금 고치는 요청**이면 §3 대신 이렇게 하고, `check-theme.py theme/theme.css`로 점검한 뒤 §4로 갑니다. 이때 `[고칠 것]` 가운데 이번에 고친 손잡이의 것만 고칩니다. 나머지(수강생이 직접 고른 목록 밖 글꼴·값 등)는 그대로 두고 보고에만 적습니다.
   - 먼저 `python .claude/skills/portfolio-theme/write-theme.py --tidy theme/theme.css` — 손잡이 값은 그대로 두고, 섞여 있던 직접 쓴 규칙만 「▼ 내 규칙」 줄 아래로 나눕니다.
   - 그다음 rules.md §5에 맞는 손잡이 줄만 Edit로 고칩니다(줄이 없으면 「▼ 내 규칙」 줄 **위**의 `:root`에 더함. 그 위에 `:root`가 없으면 머리 주석과 `@import` 줄 다음, 「▼ 내 규칙」 줄 앞에 `:root { }`를 새로 만듦. 줄 아래의 `:root`에는 적지 않음. 손잡이가 하나도 없던 파일이면 필수 색은 rules.md §1 「비었을 때」 값으로 함께 적음).
4. `profile.md`의 강조색을 읽어 둡니다(보고에서 비교).
5. `data/portfolio.json`이 없으면 확인(§4)을 할 수 없습니다. 테마는 쓰되 보고에 "`/portfolio-build` 뒤 미리보기에서 확인해 주세요"라고 적습니다.
6. **기본 상태 기록**: 미리보기를 띄워(§4-1) 프로젝트마다 슬라이드(`project.html?p=<id>`)의 `PFScene.report().audit` 개수를 적어 둡니다. 테마를 입힌 뒤 늘어난 것만 테마 탓으로 봅니다.

## 3. 뽑기 → 쓰기

1. rules.md §2 순서대로 화면을 보고 값을 정합니다. 보고에 쓸 표(손잡이 · 값 · 화면에서 본 것)를 함께 만들어 둡니다.
2. 수강생의 덧붙인 요청(`$ARGUMENTS`·대화)을 반영합니다 — 규칙의 결과보다 요청이 먼저입니다.
3. [theme-template.css](theme-template.css)의 형식 그대로 임시 파일 `theme/_new.css`에 새 테마를 씁니다(Write).
   - 머리 주석의 `{자리}`를 채웁니다. **참고한 화면 설명에 회사·서비스 이름, 로고, 문구를 적지 않습니다**("검은 바탕의 게임 회사 소개 페이지"처럼 인상만).
   - 쓰지 않는 줄은 지웁니다(Montserrat·Pretendard면 `@import` 두 줄, 어두운 바탕이면 `--t-diagram`).
   - 강조가 한 색이면 `--t-accent-2`·`-3`은 지우지 말고 `--t-accent`와 **같은 값**으로 둡니다(지우면 자동 짝 색이 선 끝·진행 막대에 보임).
4. 새 테마를 점검하고, 통과하면 입힙니다:
   ```bash
   python .claude/skills/portfolio-theme/check-theme.py theme/_new.css                        # 없으면 py. [고칠 것] 0개가 될 때까지 _new.css를 고침
   python .claude/skills/portfolio-theme/write-theme.py theme/_new.css theme/theme.css && rm theme/_new.css
   python .claude/skills/portfolio-theme/check-theme.py theme/theme.css
   ```
   - `[고칠 것]`은 rules.md §3의 방법(색상은 그대로, 밝기만 바탕 반대쪽으로)으로 고치고 다시 돌립니다. 입힌 뒤에 더 고칠 때는 `theme/theme.css`의 손잡이 줄만 Edit로 고칩니다. `[참고]`는 보고에 적습니다.
   - "직접 쓴 규칙이 손잡이와 섞여 있습니다"가 나오면 **규칙을 지우지 말고** `write-theme.py --tidy`를 돌립니다.
   - "「▼ 내 규칙」 아래에서 정한 손잡이"가 나오면 그 자리에서는 새 테마 대신 그 값이 보입니다. 손잡이 이름을 보고에 적고 지울지 묻습니다(묻지 않고 지우지 않음).
   - "「▼ 내 규칙」 아래의 @import N개는 브라우저가 읽지 않습니다"가 나오면 전에는 보이던 수강생의 글꼴이 새 테마를 입히며 빠진 것일 수 있습니다. 보고에 적고, 그 줄을 `:root` 바로 위로 옮길지 묻습니다(묻지 않고 옮기지 않음).
   - "붙어 있던 설명 N개는 … 지웠습니다" 가운데 수강생이 적은 메모로 보이는 것이 있으면 보고에 옮겨 적습니다.
   - `[멈춤]`이 나오면(UTF-8이 아님, 괄호가 닫히지 않음 등) 파일은 바뀌지 않은 것입니다. 나온 줄을 보여 주고 어떻게 고치면 되는지 알린 뒤, 고쳐도 되는지 묻습니다. 끝낼 때 `theme/_new.css`가 남아 있으면 지웁니다.
5. **Python이 없으면**(`python`도 `py`도 안 됨) 같은 일을 Edit로 직접 합니다. 파일을 통째로 다시 쓰지 않습니다.
   - `:root`에서 rules.md §1 표에 있는 `--t-…` 줄과 `@fontsource` 글꼴 `@import` 두 줄, 맨 위 테마 머리 주석만 새 값으로 바꾸고, 새 테마에 없는 손잡이 줄은 지웁니다. 되돌리기는 이 줄들을 모두 지우고 머리 주석만 [theme-default.css](theme-default.css) 것으로 둡니다.
   - 그 밖의 규칙·변수·주석은 한 글자도 바꾸지 않습니다. 손잡이 `:root` 뒤에 직접 쓴 규칙이 있는데 경계 줄이 없으면, 그 앞에 `/* ▼ 내 규칙 — 여기부터 아래는 /portfolio-theme가 바꾸지 않습니다. 새로 쓰는 규칙은 theme/my.css에 적으세요 */` 한 줄만 넣습니다. 수강생이 넣은 `@import`는 파일 위쪽에 그대로 둡니다.
   - 대비는 rules.md §3 표를 보고 확인하고, 보고에 "점검 스크립트는 돌리지 못했습니다"라고 적습니다.

## 4. 확인 — 세 페이지를 열어 봄

1. 미리보기: `http://localhost:4600`이 이미 열려 있고 **이 레포의 서버이면**(`f=_check-$RANDOM.tmp; echo x > $f; curl -sf -o /dev/null http://localhost:4600/$f && echo '이 레포' || echo '다른 폴더'; rm -f $f`에 `이 레포`가 나옴) 그대로 씁니다(새로 띄우지 않음).
   다른 폴더의 서버이면 끄지 말고 다른 포트(4601…)로 띄워 아래 주소도 그 포트로 읽습니다. 열려 있지 않으면 Claude 데스크톱 앱은 `.claude/launch.json`의 `portfolio` 구성(Windows에 Python이 없으면 `portfolio-powershell`),
   그 밖에는 백그라운드로 `python edit-server.py`(없으면 `py edit-server.py`, 그것도 없으면 `powershell -NoProfile -ExecutionPolicy Bypass -File .claude/skills/portfolio-build/serve.ps1`).
   브라우저가 예전 `theme.css`를 기억하고 있을 수 있으므로 **처음 한 번** `await fetch('theme/theme.css', {cache: 'reload'})` 뒤 새로고침합니다(파일을 다시 고쳤을 때도 한 번).
   - 브라우저 화면이 숨겨져 있으면 폭이 0으로 재어집니다 → 화면 크기를 1440×900으로 지정한 뒤 잽니다(끝나면 되돌림).
     스크린샷이 시간 초과·잘림으로 안 되면 headless Chrome으로 찍습니다: `chrome --headless=new --hide-scrollbars --window-size=1440,900 --virtual-time-budget=20000 --screenshot=<파일.png> <주소>`.
   - 브라우저 도구가 없으면 `CLAUDE.md` 「미리보기」의 headless Chrome 방법(`?pf-audit=1`)으로 아래 `report()`를 읽고, 스크린샷도 위 headless 명령으로 찍습니다.
2. **포트폴리오 페이지**(`/portfolio.html`, 그 파일이 없으면 `/index.html` — `/`는 첫 화면이 내가 만든 페이지일 수 있어 쓰지 않음): `await PFPage.whenReady()` 뒤 `PFPage.report()` — `overflowX` 0 · `images.broken` 없음 · `errors` 없음.
   첫 화면과 프로젝트 소개·기능 소개를 스크린샷으로 보고, **레퍼런스와 나란히** rules.md §2의 인상(바탕·카드·글자 단계·강조·버튼 모양·라벨 글꼴·광채)이 살아 있는지 봅니다.
   다르면 `theme/theme.css`의 손잡이 줄을 고치고 점검(§3-4의 마지막 줄)부터 다시.
3. **슬라이드**(`data/projects/*.json`마다 `project.html?p=<id>`): `await PFScene.whenReady()` 뒤 `PFScene.report()` — `ready`가 `yes`, `audit`이 §2-6의 기록보다 늘지 않음.
   - 늘었다면 대부분 영문 라벨 글꼴이 넓어 윗줄이 넘친 것입니다 → rules.md §2-8 표에서 같은 인상의 **폭이 더 좁은** 글꼴로 바꾸고 다시. 그래도 남으면 Montserrat로.
   - `document.documentElement.dataset.pfFont`가 `fallback`이면 글꼴을 받지 못한 것 → `@import` 주소를 확인.
   - 표지·장 표지(광채)·코드나 표가 있는 장면을 한 장씩 스크린샷으로 봅니다.
4. **상세 문서**(`doc.html?p=<id>` 하나): 콘솔 오류가 없고 본문·코드 판·표·다이어그램 판이 읽히는지 스크린샷으로 봅니다.
5. **좁은 화면**: 브라우저 화면 크기를 375px로 흉내 내어(모바일) 포트폴리오 페이지 `PFPage.report().overflowX`가 0인지 봅니다. 끝나면 화면 크기를 되돌립니다.
   headless 스크린샷을 `--window-size=375,…`로 찍으면 페이지가 더 넓게 그려진 뒤 잘려 넘친 것처럼 보이므로, 좁은 화면 판정에는 쓰지 않습니다.
6. 인쇄는 확인하지 않아도 됩니다 — 포트폴리오 페이지(제출 PDF)·상세 문서는 테마와 상관없이 흰 종이로 찍힙니다(강조색만 테마를 따름). 슬라이드 PDF는 화면 색 그대로입니다.

## 5. 보고

```
테마를 theme/theme.css에 썼습니다. 포트폴리오 페이지·슬라이드·상세 문서가 함께 바뀝니다.

| | 값 | 화면에서 본 것 |
|---|---|---|
| 바탕 · 카드 | #… · #… | … |
| 글자(제목 · 본문 · 보조) | #… · #… · #… | … |
| 강조 | #…(한 색) 또는 #… → #…(그러데이션) | 버튼 칠·그러데이션 글자 … |
| 모양 | 카드 Npx · 알약 버튼 | … |
| 영문 라벨 글꼴 | … | … |
| 효과 | 그러데이션 글자 · 광채 N · 큰 영문 이름 보임/숨김 | … |

- 강조색: profile.md(#…) 대신 테마 색(#…)을 씁니다. 원래 색으로 → theme/theme.css의 --t-accent로 시작하는 줄을 모두 지우세요   (테마에 강조색이 없으면 이 줄 대신 "profile.md 강조색 그대로")
- 옮기지 않은 것: 로고·문구·그림, 배치(…가 화면에 있었지만 배치는 그대로), 한글 글꼴
- 직접 쓴 규칙 N개를 그대로 두었습니다. 예전 색을 직접 적은 규칙은 새 테마와 안 어울릴 수 있습니다   (있을 때만. 새 테마 대신 쓰이는 손잡이가 있으면 이름과 함께 "지울까요?")
- 첫 화면은 직접 만든 페이지이고 theme/theme.css를 싣지 않아 바뀌지 않았습니다   (그럴 때만)
- 일부러 다르게 둔 것: 인쇄(제출 PDF)는 흰 종이, 다이어그램은 밝은 판, 코드는 어두운 판
- 참고: (있을 때만) 레퍼런스와 일부러·어쩔 수 없이 달라진 점 — 예: 레퍼런스는 작은 라벨이 고딕인데 큰 제목 글꼴(세리프)을 따라 라벨도 세리프
- 점검: 대비 통과([참고] …) · 포트폴리오 페이지 넘침 0 · 슬라이드 N개 빨간 숫자 늘어남 0(원래 있던 것 n개는 /portfolio-build 리포트에서)
- 더 고치려면 "버튼을 덜 둥글게", "광채 빼 줘"처럼 말하거나 theme/theme.css 값을 직접 고치세요(저장 → 새로고침)
- 기본 테마로: /portfolio-theme 되돌리기
- 배포: theme/theme.css를 커밋·push하면 배포된 페이지에도 적용됩니다
```

## 6. 글자 크기·여백·작은 배치 — theme/my.css

"본문 글자 조금 크게", "카드 여백 줄여 줘", "이 장식 숨겨 줘"처럼 **CSS 몇 줄로 되는 요청**은 거절하지 않고 `theme/my.css`에 씁니다. 이 파일은 수강생의 것이고 세 페이지가 테마 다음에 싣습니다.
색·모서리·광채·영문 글꼴은 손잡이(rules.md §5)가 먼저입니다. 더 큰 배치는 여기서 하지 않습니다: 따라 할 페이지가 있으면 `/portfolio-layout`(→ `/portfolio-custom`), 새로 그리려면 `/portfolio-custom`, 슬라이드 장면 하나의 틀·순서는 `/portfolio-edit`.

1. 고칠 페이지(`portfolio.html` — 없으면 `index.html` · `project.html` · `doc.html`)에 `theme/my.css` 링크가 있는지 봅니다. 없으면 "먼저 `/portfolio-update`로 템플릿을 업데이트해 주세요"라고 안내하고 멈춥니다.
   첫 화면 이야기면 `주소/`가 수강생이 직접 만든 페이지인지도 봅니다(`data/portfolio.json`의 `settings.home`이 `custom`, `index.html`의 「첫 화면: 여기부터 ~ 여기까지」 구역 **밖에** 다른 페이지로 넘기는 줄이 있음, 또는 `index.html`이 `assets/portfolio.js`를 싣지 않음). 그런 페이지는 `theme/my.css`를 읽지 않습니다.
   어느 화면을 말하는지 분명하지 않으면 묻고, 직접 만든 페이지면 `my.css` 대신 그 파일(`custom/index.html` 또는 `index.html`)의 CSS에서 고쳐도 되는지 물은 뒤 요청한 곳만 고치고 그 주소에서 확인합니다.
2. `theme/my.css`를 읽고 **그 안의 안내를 따라** 해당 페이지 자리에 규칙을 더합니다(Edit, 이미 있는 규칙은 그대로). 파일이 없으면 새로 만듭니다.
   선택자는 `assets/`의 CSS에서 실제 이름을 찾아 쓰고, 앞에 `[data-page="portfolio"]`·`[data-page="slides"]`·`[data-page="doc"]`를 붙입니다(같은 이름이 페이지끼리 겹침).
   `theme/theme.css`에 이미 있는 규칙을 `my.css`로 옮기지 않습니다(`theme.css`만 싣는 자기 페이지에서 풀림).
3. 네 가지 주의:
   - 포트폴리오 페이지(와 상세 문서) 규칙은 `@media screen { … }` 안에 씁니다. 밖에 쓰면 제출 PDF의 쪽수와 색이 바뀝니다.
   - 포트폴리오 페이지의 단 나눔·px 칸 폭은 `@media screen and (min-width: 760px)` 안에 씁니다. 아니면 휴대폰에서 옆으로 넘칩니다.
   - 슬라이드 규칙에 `#deck`·`.pf-cur`를 쓰지 않습니다. 자리를 재는 상자에는 듣지 않아 배치가 어긋납니다. 슬라이드 규칙은 `@media screen`으로 감싸지 않습니다(PDF도 화면 그대로).
   - 슬라이드에 배경 그림을 넣지 않습니다. 배치 점검의 빨간 숫자가 크게 늘어납니다.
4. 확인: 슬라이드 규칙이면 **넣기 전후로** 프로젝트마다 `PFScene.report().audit` 개수를 재어 늘지 않았는지 봅니다(방법은 §4). 늘었으면 값을 줄입니다.
   글자를 키우면 자리가 모자란 장면은 작은 글자(`.dk.tight`, 15px)로 바뀌는데 빨간 숫자에는 나오지 않습니다. 몇 장면을 눈으로 보고 "일부 장면은 커지지 않았습니다"라고 알립니다.
   포트폴리오 페이지면 1440px과 375px에서 `PFPage.report().overflowX`가 0인지, 상세 문서면 `PFDoc.report().errors`가 없는지 봅니다. 새로고침 전에 `await fetch('theme/my.css', {cache: 'reload'})`를 한 번 합니다.
5. 보고: 어느 페이지의 무엇을 얼마로 바꿨는지, 되돌리려면 `theme/my.css`의 어느 규칙을 지우면 되는지, 커밋·push해야 배포에 보인다는 것.

## 지키는 것

- 레퍼런스의 **로고·회사/서비스 이름·문구·그림·아이콘을 옮기지 않습니다**(테마 파일 주석 포함). 색·모양·글꼴 인상만 가져옵니다. 남의 브랜드처럼 보이는 포트폴리오가 되면 안 됩니다.
- `theme/theme.css`와 `theme/my.css` 말고는 고치지 않습니다(§6-1에서 동의받은 직접 만든 페이지는 예외). 배치·글자 크기·간격은 테마(손잡이)로 하지 않습니다: 작은 것은 `theme/my.css`(§6), 큰 배치는 `/portfolio-layout`(→ `/portfolio-custom`)이나 `/portfolio-custom`을 안내합니다.
- 수강생이 `theme/theme.css`·`theme/my.css`에 직접 쓴 규칙은 지우거나 고치지 않습니다(고쳐 달라고 한 것만).
- 커밋·push는 하지 않습니다(수강생이 확인한 뒤 직접).
