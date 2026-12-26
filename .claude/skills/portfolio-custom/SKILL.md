---
name: portfolio-custom
description: 직접 생성 모드 — data/의 포트폴리오 데이터로 Claude가 디자인을 새로 그린 단일 HTML 페이지(custom/index.html)를 만든다. theme/layout.json(/portfolio-layout이 뽑은 배치 레퍼런스)이 있으면 그 배치를 따른다. 사용자가 /portfolio-custom을 직접 입력했을 때만 실행.
argument-hint: "[디자인 요청 — 예: 다크 톤, 첫 화면은 이름만 크게]"
disable-model-invocation: true
---

# /portfolio-custom — 직접 생성 모드

디자인 요청: `$ARGUMENTS` (비어 있으면 "취업용답게 깔끔하고 절제된, 템플릿 같지 않은 디자인")

고정 렌더러(포트폴리오 페이지 `portfolio.html`)와 **같은 데이터**로, 겉모습만 새로 그린 페이지를 `custom/index.html`에 만듭니다.
고정 렌더러 파일(`index.html`·`portfolio.html`·`project.html`·`doc.html`·`assets/`)은 **수정하지 않습니다.**

이 페이지는 **아래로 읽는 한 페이지**이고, **포트폴리오 페이지만** 대신합니다. 슬라이드와 상세 문서는 템플릿의 것을 링크로 엽니다.
16:9 장면(한 장씩 넘기는 화면)으로는 만들지 않습니다(`format/05` 규칙 6).
슬라이드처럼 넘기는 화면을 원하면 이미 있는 `project.html`과 `/portfolio-edit`(장면 배치)를 안내합니다.

## 0. 준비

1. `format/05-custom-page-prompts.md`의 **생성 규칙**과 `format/04-layout-patterns.md`의 패턴 13종을 읽습니다.
2. `data/portfolio.json`과 `data/projects/*.json`을 읽습니다. **없으면 멈추고** `/portfolio-build`를 먼저 하라고 안내합니다.
3. 스키마는 [../portfolio-build/schema.md](../portfolio-build/schema.md) 참고.
4. `theme/layout.json`(배치 레퍼런스, `/portfolio-layout`이 씀 — 형식은 [../portfolio-layout/SKILL.md](../portfolio-layout/SKILL.md) §5)이 있으면 읽습니다. 있으면 §1-1을 따릅니다.
   JSON이 깨졌거나 `schemaVersion`이 1이 아니면 쓰지 않고 "배치 레퍼런스를 읽지 못했습니다 — `/portfolio-layout`으로 다시 뽑아 주세요"라고 보고에 적습니다.

5. **`custom/index.html`이 이미 있으면 덮어쓰기 전에 묻습니다**(지금 첫 화면으로 쓰고 있을 수 있습니다). 답을 듣기 전에는 파일을 쓰지 않습니다.
   > 이미 만든 페이지(`custom/index.html`)가 있습니다. ① 지금 페이지를 고칠까요, ② 새로 그릴까요? 새로 그리면 지금 페이지는 사라집니다.

   `git status --short custom/index.html`에 표시가 나오면(커밋하지 않은 내용이 있음) "커밋하지 않은 수정이 있어 되돌릴 수 없습니다. 먼저 커밋할까요?"를 함께 묻습니다.
   "방금 만든 페이지에서 이 부분을 바꿔 줘"처럼 고칠 곳을 이미 말했으면 묻지 않고 그 부분만 고칩니다.

## 1. 생성 규칙

- **단일 HTML 파일** `custom/index.html`. 설치·빌드 없음.
  - React 18 + ReactDOM은 CDN에서 **버전 고정** (`https://unpkg.com/react@18.3.1/umd/react.production.min.js` 등),
    JSX를 쓰면 `@babel/standalone@7.24.7`. 스타일은 Tailwind CDN(`https://cdn.tailwindcss.com`).
- **데이터는 `fetch('../data/portfolio.json')`로 읽어 렌더**합니다. JSON 내용을 HTML에 복사해 넣지 않습니다
  → 다음에 `/portfolio-build`만 다시 하면 이 페이지도 자동으로 최신이 됩니다.
- 내용은 데이터에 있는 것만. 문구를 새로 지어내지 않습니다 (섹션 제목·버튼 문구 같은 UI 텍스트는 예외).
  UI 텍스트는 문구 표 `theme/strings.tsv`를 따릅니다: 맨 끝 "내 문구" 칸이 있으면 그 문구, 비어 있으면 기본 문구(`assets/strings.js`의 같은 키). 표에 없는 자리만 새로 정합니다(어미와 피할 표현은 `portfolio-build/schema.md` 「말투」).
- **이력과 기타 프로젝트**(모두 선택 칸): 학력·수상·도구(`profile.education`·`awards`·`tools`, 글자 배열)는 **머리**에, 기타 프로젝트(`others[]`의 `title`·`desc`·`url`)는 **한눈에 보기**의 대표 프로젝트 아래에 그립니다.
  있으면 그리고 없으면 자리도 만들지 않습니다. 지금 비어 있어도 그리는 코드는 넣어 두고(나중에 채우면 나오게), 칸이 없거나 배열이 아닌 예전 데이터에서도 멈추지 않게 합니다. 대표 프로젝트가 없어도 기타 프로젝트가 있으면 한눈에 보기를 그립니다.
  이 규칙이 생기기 전에 만든 페이지에는 저절로 나오지 않습니다. 넣어 달라고 하면 같은 자리에 더합니다.
  이름은 문구 표의 `page.education`·`page.awards`·`page.tools`·`page.others`입니다.
- 프로젝트 페이지는 새로 만들지 않고 `format/05` 규칙 3대로 링크합니다: 슬라이드 `../project.html?p=<id>`, 프로젝트 상세 문서 `../doc.html?p=<id>`.
- 이미지 경로: `../src/<id>/<cover 또는 screenshots[].src>` (상대경로).
- 원래 포트폴리오 페이지로 가는 링크를 하나 둡니다: `../portfolio.html`, 글자는 "PDF용 페이지"(제출 PDF는 그 페이지에서 저장).
  `../`나 `../index.html`로 걸지 않습니다 — `../`는 첫 화면 주소라 이 페이지로 다시 돌아올 수 있습니다.
- 이 페이지에서 `../`로 **자동으로 넘기지 않습니다**(`location.replace`, `<meta http-equiv="refresh">` 모두). 첫 화면과 서로 넘기며 끝없이 돕니다.
- 색·모서리·영문 글꼴은 §1-2대로 정합니다(디자인 요청 → `theme/theme.css` → 기본값).
- 반응형(모바일 375px에서 가로 스크롤 없음), 3색 이내, 여백·타이포그래피 중심.
- 링크가 빈 값(`""`)이면 그 버튼을 그리지 않습니다.

### 1-1. 배치 레퍼런스(`theme/layout.json`)가 있을 때

- **절과 순서는 포트폴리오 페이지와 같습니다**: 머리(`cover`, 이력 포함) → 자기소개(`intro`) → 기술 스택(`stack`) → 프로젝트마다 [프로젝트 소개(`project`) → 기능 소개(`features`)] → 한눈에 보기(`glance`, 기타 프로젝트 포함) → 연락처(`contact`).
  `layout.json`은 레퍼런스의 띠 순서가 아니라 **절마다 빌려 올 배치**입니다.
- `sections`에 있는 절은 그 배치로 그립니다(`format/04`의 패턴 고르기보다 먼저):
  - `layout`: `stack` 한 단 · `split` 2단 · `columns` 3단 이상 · `grid` 카드 격자(`cols`열) · `rows` 줄마다 같은 비율로 나뉜 목록. `ratio`는 넓은 화면의 폭 비율(%).
  - `media`(그림 쪽): `project`는 대표 이미지(`cover`), `features`는 기능 화면(`highlights[].image`), 그 밖의 절은 그림을 새로 넣지 않습니다(데이터에 그림이 없는 절).
    그림이 없는 프로젝트·기능은 그 칸을 그리지 않고 글이 폭을 채웁니다 — **빈 자리·자리표시 그림을 만들지 않습니다.**
  - `alternate: true`(`project`): 프로젝트마다 그림 쪽을 왼쪽·오른쪽 번갈아.
  - `align`·`background`(`tinted` = 바탕과 다른 띠 색, `image` = 그러데이션 띠 — 그림 파일을 쓰지 않음)·`height`(`cover`의 화면 높이 배수, `min-height: <n>00vh`로).
  - `page.contentWidth`는 넓은 화면의 콘텐츠 최대 폭, `page.nav`가 `sticky`면 머리 막대를 화면 위에 고정합니다.
- `sections`에 없는 절은 디자인 요청대로 그립니다.
- **반응형이 먼저**입니다: 폭 760px 미만에서는 모든 배치를 한 열로(그림 → 글 순서), 가로 스크롤 없음.
- 디자인 요청(`$ARGUMENTS`)이 `layout.json`과 다르면 **요청이 먼저**입니다(예: "기능 소개는 카드 2열로").
- `layout.json`의 `reference`·`wireframe`은 참고용입니다. 레퍼런스의 글·그림·로고는 `layout.json`에 없으며, 페이지에 레퍼런스를 흉내 낸 문구·장식을 넣지 않습니다.

### 1-2. 색·모서리·영문 글꼴 — `theme/theme.css`의 손잡이를 먼저

첫 화면과 슬라이드·상세 문서의 색이 따로 놀지 않게, 디자인 요청에 색이 없으면 렌더러와 **같은 손잡이**(`--t-*`)를 읽습니다.

1. `<head>`에 `<link rel="stylesheet" href="../theme/theme.css" />`를 자기 `<style>`보다 **앞에** 싣습니다. 수강생이 고른 영문 글꼴(`@import`)도 이 파일에 있어 함께 들어옵니다.
   값을 옮겨 적지 않습니다 → 나중에 `/portfolio-theme`로 테마를 바꾸면 이 페이지도 따라 바뀝니다.
2. 자기 `<style>` 맨 위에서 이름을 한 번 붙이고, 페이지에서는 이 이름만 씁니다. 손잡이가 비어 있으면(기본 테마) 쉼표 뒤의 값이 쓰입니다 — 렌더러의 기본값과 같은 값이라 바꾸지 않습니다.

   ```css
   :root {
     color-scheme: var(--t-scheme, dark);
     --c-bg: var(--t-bg, #0A0A0D);         --c-surface: var(--t-surface, #131318);
     --c-ink: var(--t-ink, #F4F4F6);       --c-body: var(--t-body, #BDBDC7);      --c-muted: var(--t-muted, #9A9AA6);
     --c-line: var(--t-line, #24242C);     --c-line-2: var(--t-line-2, #3D3D48);
     --c-accent: var(--t-accent, var(--c-accent-profile, #2F6FEB));
     --c-radius: var(--t-radius, 20px);    --c-pill: var(--t-pill, 999px);
     --c-display: var(--t-display, 'Montserrat'), 'Pretendard', sans-serif;       /* 영문 라벨·큰 영문 이름. 한글은 늘 Pretendard */
   }
   ```
   글꼴 파일은 `portfolio.html` 머리의 Pretendard·Montserrat `<link>` 세 줄을 그대로 싣습니다.
   데이터를 읽은 뒤 `profile.md`의 강조색을 넘깁니다(테마에 강조색이 있으면 테마가 이김):
   `if (pf.settings?.accent) document.documentElement.style.setProperty('--c-accent-profile', pf.settings.accent);`
3. 디자인 요청에 색이 있으면 **요청이 먼저**입니다. 요청한 것만 `--c-*`에 직접 적고 나머지는 손잡이를 그대로 둡니다(예: "강조색만 초록" → `--c-accent`만).
   "밝게"처럼 바탕을 바꾸는 요청이면 바탕·카드·글자·선을 한 벌로 함께 정합니다(바탕만 바꾸면 글자가 안 읽힘).
4. 렌더러는 강조색을 바탕에 맞춰 밝기를 고쳐 쓰지만 이 페이지에는 그 계산이 없습니다. 강조색으로 **글자**를 쓰거나 강조색 위에 흰 글자를 올리면 대비가 4.5:1 이상인지 보고, 모자라면
   글자는 `color-mix(in srgb, var(--c-accent) 60%, var(--c-ink))`, 칠은 `color-mix(in srgb, var(--c-accent) 75%, black)`처럼 섞습니다.
   `--t-grad`·`--t-badge`는 렌더러가 계산한 색을 쓰므로 여기서는 쓰지 않습니다.
5. `theme/theme.css`의 「내 규칙」(`/* ▼ 내 규칙` 줄 아래, 수강생이 직접 쓴 규칙)은 렌더러의 클래스에 맞춘 것입니다. 이 페이지에 잘못 걸리지 않게 클래스 이름을 `c-`로 시작합니다(예: `c-hero`, `c-card`).
   `theme/my.css`는 렌더러 세 페이지 전용이라 **싣지 않습니다.** 이 페이지의 모양은 이 페이지 안에서 고칩니다.

## 2. 확인과 보고

1. 로컬 서버(`python edit-server.py`, 없으면 `py edit-server.py`)로 `http://127.0.0.1:4600/custom/`을 열어
   (4600이 이미 열려 있으면 `f=_check-$RANDOM.tmp; echo x > $f; curl -sf -o /dev/null http://localhost:4600/$f && echo '이 레포' || echo '다른 폴더'; rm -f $f`로 이 레포의 서버인지 먼저 확인하고, `다른 폴더`면 끄지 말고 다른 포트로 띄움)
   콘솔 오류·깨진 이미지를 확인하고(브라우저 도구가 있으면 스크린샷까지), 주소가 `/custom/`에 그대로 있는지(다른 곳으로 넘어가지 않는지) 봅니다.
2. 사용자에게 알립니다:
   - 주소와 어떤 디자인 결정을 했는지 3줄
   - `theme/layout.json`을 썼으면: 배치 레퍼런스를 따른 절과, 따르지 못한 절과 그 이유(예: "기능 화면이 없어 기능 소개는 글 카드로")
   - **"직접 생성 결과는 실행할 때마다 달라질 수 있습니다. 화면을 직접 확인하세요."**
   - 다듬고 싶으면 "방금 만든 페이지에서 [이 부분]을 [이렇게] 바꿔줘"처럼 이어서 말하면 된다는 안내
   - 원래 포트폴리오 페이지는 `portfolio.html`에 그대로 있고, 제출 PDF는 그 페이지에서 만든다는 안내
3. 보고 끝에 §3대로 첫 화면을 묻습니다.

## 3. 첫 화면으로 쓸지 묻기

`주소/`를 열었을 때 이 페이지가 나오게 할지 정합니다. **수강생이 그러겠다고 한 뒤에만** 바꿉니다(`profile.md`는 수강생의 파일).

1. **표시 확인** — `grep -q '첫 화면: 여기부터' index.html`. 표시가 없으면 묻지 않고 알리기만 합니다:
   "이 레포의 `index.html`은 템플릿 것이 아니어서 첫 화면 설정이 적용되지 않습니다. 이 페이지는 `…/custom/` 주소로 공유하세요."
   (`portfolio.html`도 없으면 템플릿이 예전 판입니다 → "`/portfolio-update`로 업데이트하면 첫 화면을 고를 수 있습니다"를 덧붙임)
2. **이미 켜져 있으면**(`profile.md`의 `첫 화면`과 `data/portfolio.json`의 `settings.home`이 모두 `custom`) 다시 묻지 않고 "지금 첫 화면입니다"라고만 적습니다.
   `profile.md`에만 `custom`이면 수강생이 이미 고른 것이므로 묻지 않고 `settings.home`만 맞춘 뒤 4번의 `stamp --home`을 돌립니다.
3. **묻기**
   > 이 페이지를 첫 화면으로 쓸까요? 그러면 `주소/`를 열 때 이 페이지가 나옵니다. 원래 포트폴리오 페이지는 `주소/portfolio.html`에 그대로 있고, 언제든 되돌릴 수 있습니다.
4. **그러겠다고 하면** 두 곳을 함께 적습니다(다시 빌드하지 않아도 됨):
   - `profile.md` 「페이지 설정」의 `- 첫 화면:` 줄을 `- 첫 화면: custom`으로. 줄이 없으면(예전 `profile.md`) 그 절의 마지막 항목 뒤에 아래 두 줄을 더하고, 「페이지 설정」 절이 없으면 파일 끝에 `## 페이지 설정`부터 더합니다. 다른 줄은 건드리지 않습니다.
     ```markdown
     - 첫 화면: custom
       <!-- 포트폴리오 = 원래 포트폴리오 페이지 / custom = /portfolio-custom으로 만든 페이지. 어느 쪽이든 원래 페이지는 portfolio.html 주소에 늘 있습니다 -->
     ```
   - `data/portfolio.json`의 `settings`에 `"home": "custom"`(있으면 값만 바꿈). 다른 값은 그대로 둡니다.
   - `tr -d '\r' < .claude/skills/portfolio-build/push-check.sh | sh -s -- stamp --home`을 돌립니다(안 하면 "profile.md가 바뀌었습니다"가 잘못 나옴. 첫 화면 말고 다른 것도 바뀌었으면 스크립트가 그대로 둠).
   - 미리보기에서 `http://localhost:4600/`이 `custom/`으로 넘어가는지, `http://localhost:4600/portfolio.html`이 원래 페이지인지 봅니다.
   - 알립니다: "commit·push하면 배포 주소에도 적용됩니다. 되돌리려면 `profile.md`에서 `첫 화면: 포트폴리오`로 바꾸고 `/portfolio-build`를 실행하세요."
5. **아니라고 하면** 아무것도 바꾸지 않습니다. 이 페이지는 `…/custom/` 주소로 열린다고 알립니다.
