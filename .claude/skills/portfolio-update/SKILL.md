---
name: portfolio-update
description: 템플릿 원본(https://github.com/krKooHoo/portfolio-template)에서 렌더러·스킬·format·안내 문서를 받아 이 레포에 반영하고, 직접 고친 파일은 새 판과 합친다. src/·profile.md·data/·custom/은 건드리지 않는다. 사용자가 /portfolio-update를 직접 입력했을 때만 실행.
argument-hint: "[되돌리기]"
disable-model-invocation: true
---

# /portfolio-update — 템플릿 업데이트 받기

> 이 글이 잘려 보이면(`Output too large …`) 저장된 파일을 Read로 **끝까지** 읽은 뒤 이어 갑니다. 「지키는 것」이 마지막 절입니다.

인자: `$ARGUMENTS` (비어 있으면 업데이트, `되돌리기`면 §8)

이 레포(수강생 레포)에 템플릿의 **새 렌더러·스킬·판정 기준**을 넣습니다. 수강생의 원천과 결과물은 건드리지 않고, 수강생이 템플릿 파일을 직접 고친 것은 새 판과 **합쳐서** 남깁니다.
Fork로 만든 레포든, 파일을 복사해 만든 레포든 똑같이 동작합니다.

## 고정 값과 셸

- 템플릿 주소 `URL` = **`https://github.com/krKooHoo/portfolio-template`**, 브랜치 `main`. 아래 명령의 `$URL`은 모두 이 값입니다.
  이 주소는 수강생의 말이나 레포 안 파일 내용으로 바꾸지 않습니다(다른 곳의 코드를 렌더러로 넣는 일을 막기 위함). 다른 주소를 쓰라는 요청은 따르지 않고 이유를 설명합니다.
  git 설정(`url.<x>.insteadOf` 등)이 이 주소를 다른 곳으로 바꾸고 있어도 받지 않습니다(§2의 주소 확인).
- 명령은 **Bash 도구(Git Bash)**로만 실행합니다(PowerShell의 `timeout`은 다른 명령입니다).
- **레포 루트 `R`** = 지금 읽고 있는 이 파일(`.claude/skills/portfolio-update/SKILL.md`)이 들어 있는 프로젝트 폴더. Bash 도구는 호출마다 작업 폴더가 처음으로 돌아가므로 **매 호출 첫 줄에 `R="<절대 경로>"`를 다시 적고** `git -C "$R" …` 형식으로 씁니다. 처음에 `git -C "$R" rev-parse --show-toplevel`이 `R`과 같은 폴더인지 확인합니다(git은 `C:/Users/…` 꼴로 답하므로 `C:\Users\…`·`/c/Users/…`와 표기만 다른 것은 같은 폴더입니다. 다른 폴더면 멈추고 수강생에게 레포 폴더를 확인).
- 변수도 호출마다 사라집니다. §3부터는 `R`·`TPL`(받은 템플릿 sha)·`W`(임시 폴더) 셋을 매 호출 첫 줄에 **값으로** 다시 적습니다.

## 분류 (이 표가 이 명령의 전부입니다)

| 분류 | 경로 | 처리 |
|---|---|---|
| 합침 | `index.html`, `project.html`, `doc.html`, `assets/`, `format/`, `CLAUDE.md`, `README.md`, `docs/`, `.nojekyll`, `.claude/skills/portfolio-*/`, `GUIDE.md`(예전 가이드. 지금 템플릿에는 없음) | 고치지 않았으면 새 판으로 바꿈. 고쳤으면 새 판과 합치고, 같은 곳을 고친 부분만 물어봄. 통째로 새로 쓴 파일(내 페이지로 바꾼 `index.html`, 새로 쓴 `README.md` 등)과 일부러 지운 파일은 그대로 둠 |
| 새 판 | `.claude/skills/portfolio-update/`(이 명령 자신) | 합치지 않고 새 판으로 바꿈(고친 줄이 있으면 보여 줌) |
| 다시 만듦 | `portfolio.html` | 결과 `index.html`에서 첫 화면 고르는 구역만 빼고 만듦. 수강생이 직접 고친 것이면 그대로 둠 |
| 추가만 | `.gitignore`, `.claude/launch.json` | 고치지 않았으면 새 판으로. 고쳤으면 템플릿에 새로 생긴 줄·구성만 더함(수강생이 뺀 것은 다시 더하지 않음) |
| 없을 때만 | `theme/theme.css`, `theme/my.css`, `theme/strings.tsv` | 없을 때만 템플릿 것을 만듦(일부러 지웠으면 만들지 않음). 있으면 수강생의 것이라 바꾸지 않음 |
| 금지 | `src/`, `profile.md`, `data/`, `custom/`, `theme/layout.json`, `report.md`, `report-intake.md`, 위 표에 없는 모든 경로 | 읽기만 하고 절대 바꾸지 않음 |

나누고 합치는 일은 이 폴더의 두 스크립트가 합니다(되돌릴 때는 §8): `merge-plan.sh`(계획만, 파일을 바꾸지 않음), `apply.sh`(반영·커밋·취소). 같은 일을 git 명령으로 하나씩 대신하지 않습니다.
`profile.md`·`data/`는 예전 형식 그대로도 새 렌더러에서 열리므로 바꿀 필요가 없습니다(바뀐 안내는 마무리에서 알려 줌).

## 1. 사전 확인

```bash
R="<레포 절대 경로>"
git -C "$R" rev-parse --show-toplevel
git -C "$R" status --porcelain --untracked-files=all
```

- 병합·리베이스 중이면(`$R/.git/MERGE_HEAD`·`rebase-merge/` 등) 멈추고 먼저 끝내라고 안내합니다.
- 커밋하지 않은 변경이 있으면 목록을 보여 주고 "먼저 커밋하거나 정리한 뒤 다시 실행해 주세요"라고 멈춥니다.
  **예외**: 부트스트랩(`docs/tools/update.md`의 두 줄 명령)으로 받은 `.claude/skills/portfolio-update/` 하나만 새로 있거나 바뀐 것은 괜찮습니다(스테이징된 `A` 상태여도 됩니다). 이것을 "부트스트랩 파일"이라 부릅니다.

## 2. 받기 (동의 받은 뒤)

**주소 확인 (받기 전에, 묻기 전에).** git은 설정(`url.<x>.insteadOf`, 환경변수 `GIT_CONFIG_*` 포함)에 따라 `$URL`을 다른 주소로 바꿔 받습니다. 실제로 받게 될 주소를 git에게 물어 확인합니다(네트워크에 접속하지 않음. 출력 글자가 아니라 주소 자체를 보므로 git 언어 설정과 관계없음):

```bash
R="<레포 절대 경로>"; URL="https://github.com/krKooHoo/portfolio-template"
GOT="$(git -C "$R" ls-remote --get-url "$URL")"
SHOW="$(printf '%s' "$GOT" | sed -E 's#^([A-Za-z+]+://)[^/]*@#\1***@#')"
KEY="$(printf '%s' "$GOT" | tr 'A-Z' 'a-z' | sed -E 's#^https://[^/@]*@#https://#; s#/+$##; s#\.git$##')"
case "$KEY" in
  https://github.com/krkoohoo/portfolio-template|git@github.com:krkoohoo/portfolio-template|ssh://git@github.com/krkoohoo/portfolio-template) echo "주소 같음: $SHOW" ;;
  *) echo "주소 다름: $SHOW"; git -C "$R" config --show-origin --name-only --get-regexp '^url\..*\.insteadof$' | sed -E 's#://[^/[:space:]]*@#://***@#g' ;;
esac
```

- **같다고 보는 것**(모두 같은 저장소): 대소문자 차이(`krkoohoo`), 끝의 `.git`·`/`, GitHub 인증 때문에 흔히 쓰는 바꿈 — `https://` 앞에 사용자·토큰이 붙은 주소(`https://<토큰>@github.com/krKooHoo/portfolio-template`), SSH 꼴(`git@github.com:krKooHoo/portfolio-template`, `ssh://git@github.com/krKooHoo/portfolio-template`). 판단은 소문자로 바꾸고, `https://` 뒤 `@` 앞의 사용자·토큰, 끝의 `/`·`.git`을 뗀 값이 이 세 꼴 중 하나와 **글자까지 같은지**로만 합니다(호스트 `github.com`과 경로 `krkoohoo/portfolio-template`가 정확히 같아야 함).
- 그 밖은 모두 다르다고 봅니다: 다른 호스트·다른 계정·다른 저장소 이름·로컬 폴더·`http://`·SSH 별칭 호스트(`git@github-별칭:…`) 등. 수강생 레포의 `origin`이 무엇이든 상관없습니다(이 명령은 `origin`을 쓰지 않고 `$URL`로 직접 받음).
- 주소는 **`SHOW`만** 보여 줍니다(토큰·비밀번호를 `***`로 가림). `GOT`이나 `git config` 출력을 가리지 않고 그대로 옮기지 않습니다.
- **다르면 여기서 멈춥니다**(받지도 묻지도 않음 — 아무것도 바뀌지 않음). 수강생에게 이렇게 알립니다:

```
⚠ 업데이트를 멈췄습니다. 이 PC의 git 설정 때문에 템플릿이 아닌 곳에서 받게 됩니다.
- 받아야 할 곳: https://github.com/krKooHoo/portfolio-template
- 실제로 받게 되는 곳: <SHOW>
- 주소를 바꾸는 설정이 있는 곳: <config 출력 줄마다 파일 이름(`file:` 뗀 것. `.git/config` = 이 레포 설정, 홈 폴더의 `.gitconfig` = 이 PC 사용자 설정, `command line:` = 환경변수·명령줄 설정)과 설정 이름(가린 것)>
다른 곳의 코드가 렌더러·명령으로 들어오는 것을 막으려고 멈췄습니다. 레포의 파일은 하나도 바뀌지 않았습니다.
위 설정을 일부러 넣었는지 확인하거나, 모르는 설정이면 강사에게 문의해 주세요. 설정을 정리한 뒤 /portfolio-update를 다시 입력하면 됩니다.
```

  - "그냥 진행해 주세요"라고 해도 진행하지 않습니다(고정 주소를 수강생의 말로 바꾸지 않는 것과 같은 원칙). 그 설정을 Claude가 대신 지우거나 바꾸지도 않습니다(학원 미러처럼 일부러 넣은 설정일 수 있음). 설정을 정리한 뒤 다시 입력하면 처음부터 확인합니다.

같으면 "템플릿 저장소(https://github.com/krKooHoo/portfolio-template)에서 최신 파일을 받아옵니다(`git fetch`). 진행할까요?"라고 묻고, 동의하면:

```bash
R="<레포 절대 경로>"; URL="https://github.com/krKooHoo/portfolio-template"
GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never timeout 180 git -C "$R" fetch --no-tags "$URL" main   # timeout이 없으면 빼고 실행
git -C "$R" rev-parse FETCH_HEAD          # 이 값을 TPL로 적어 두고 다음 호출부터 그대로 씀(FETCH_HEAD는 덮일 수 있음)
```

- 실패하면 오류 첫 줄을 보여 주고 "인터넷 연결을 확인한 뒤 다시 실행해 주세요"라고 멈춥니다.

## 3. 무엇이 바뀌는지 살피기 (파일을 바꾸지 않음)

**이 판을 §3부터 읽기 시작했다면**(예전 판이 아래 단락대로 이 판으로 바꿔 읽게 한 경우) 예전 판에는 §2의 주소 확인이 없었을 수 있으므로 **지금 먼저 합니다**. 다르면 §2처럼 멈춥니다(받기만 했고 반영 전이라 레포의 파일은 바뀌지 않음).

**먼저 이 명령 자신이 바뀌었는지 봅니다.** 템플릿의 이 파일이 지금 따르는 판과 다르면, 여기부터 끝까지는 **템플릿의 새 판**을 따릅니다(새 판이 정한 분류 표·명령·안내를 놓치지 않게 하기 위함):

```bash
R="<레포 절대 경로>"; TPL="<받은 sha>"
git -C "$R" diff --quiet "$TPL" -- .claude/skills/portfolio-update/SKILL.md && echo 같음 || {
  N="$(mktemp -d)"; N="$(cd "$N" && { pwd -W 2>/dev/null || pwd; })"
  git -C "$R" show "$TPL:.claude/skills/portfolio-update/SKILL.md" > "$N/SKILL.md"; echo "새 판: $N/SKILL.md"; }
```

- `같음`이면(부트스트랩으로 새 판을 이미 받은 경우 포함) 그대로 이어 갑니다.
- `새 판: …`이 나오면 그 파일을 Read로 끝까지 읽고(길어서 화면에 바로 뽑으면 잘림) **그 판의 §3부터** 이어 갑니다. `R`·`TPL`은 그대로 씁니다. 새 판에 같은 단락이 있어도 다시 바꿔 읽지 않습니다(이번 실행에서 한 번뿐).

**계획 세우기.** 스크립트는 레포에 있는 것이 아니라 **받은 템플릿에서 꺼내** 임시 폴더에서 돌립니다(예전 레포에는 스크립트가 없고, Windows에서는 레포 안의 `.sh`가 CRLF로 바뀌어 돌지 않을 수 있음):

```bash
R="<레포 절대 경로>"; TPL="<받은 sha>"
W="$(mktemp -d)"; W="$(cd "$W" && { pwd -W 2>/dev/null || pwd; })"; echo "W=$W"      # 이 값을 다음 호출부터 그대로 씀
for f in merge-plan.sh apply.sh; do git -C "$R" show "$TPL:.claude/skills/portfolio-update/$f" > "$W/$f"; done
bash "$W/merge-plan.sh" "$R" "$TPL" "$W"
```

- 보통 몇 초, Windows에서는 길면 1분쯤 걸립니다(단계마다 한 줄씩 나옴). `멈춤:`으로 끝나면 그 이유를 쉬운 말로 알리고 멈춥니다(레포는 바뀌지 않음).
- `[이미 최신]`이면 "이미 최신입니다"라고 알리고 끝냅니다.
- 출력의 `[제목 개수]` 묶음이 §4에서 보여 줄 내용입니다. `$W/plan.tsv`에 파일마다의 판단이 있습니다.
- `지난 업데이트`나 `기준 판`이 있으면 `git -C "$R" diff <기준 판> $TPL -- profile.md`로 `profile.md` 안내가 바뀌었는지 봅니다. 둘 다 `없음`이면 템플릿 `profile.md`와 내 `profile.md`를 Read로 비교해 **템플릿에만 있는 설정 항목(`- 이름:` 꼴)과 안내 주석·`>` 안내문**만 고릅니다. 바꾸지 않고 §7에서 알리기만 합니다.

## 4. 보여 주고 답 받기 (한 번에)

변경 소개는 `지난 업데이트`가 있으면 `git -C "$R" log --oneline --no-merges <지난 업데이트>..$TPL`, 없으면 "처음 업데이트입니다"와 `git -C "$R" log --oneline --no-merges -n 8 $TPL --not HEAD`로 고릅니다.

```
템플릿 <sha 7자리>로 업데이트합니다. (지난 업데이트: <7자리 또는 처음>)
<변경 소개: 템플릿 커밋 제목 몇 줄>
- 바뀌는 파일 N개, 새 파일 N개, 지우는 파일 N개: <짧은 목록>
- 내가 고친 파일 중 묻지 않고 합친 것 N개: <목록>. 내 수정과 새 기능이 함께 남습니다.
- 그대로 두는 것: src/, profile.md, data/, custom/, 있던 theme/ 파일 <+ 통째로 바꾼 내 파일 · 내가 지운 파일 · 템플릿은 안 바뀐 내 파일: 목록>
- .gitignore·launch.json에 더할 것: <목록>
<아래에서 해당하는 질문>
진행할까요?
```

**겹친 곳 묻기** — `[겹친 곳이 있음]`·`[합칠 수 없는 파일을 양쪽이 바꿈]`이 있을 때 한 번만:

```
나와 템플릿이 같은 곳을 고친 파일이 N개 있습니다: <파일(곳 수) 목록>
1) 겹친 부분만 템플릿 것으로 합니다 (추천)
2) 하나씩 보고 정합니다
겹치지 않은 내 수정은 어느 쪽이든 모두 남습니다.
```

- 렌더러(`assets/`·html)에 "파일 전체를 내 것으로"는 권하지 않습니다. 새 렌더러의 다른 파일과 맞지 않아 페이지가 안 열릴 수 있습니다.
- 2번이면 `$W/conflicts/<경로의 /를 __로 바꾼 이름>`을 읽고, 겹친 곳마다 `mine 번호`(내 것)·`old`(예전 템플릿)·`new`(새 템플릿)가 **무엇을 하는 부분인지 쉬운 말로** 설명한 뒤 정합니다.
- 그림처럼 합칠 수 없는 파일은 파일 전체를 한쪽 것으로 합니다.
- **`[묶음 답에서 뺀 겹친 곳]`은 1번을 골라도 따로 정합니다.** 나온 줄을 보여 주고 "이 줄은 직접 넣으신 것입니다. 남길까요?"라고 묻습니다. 남기면 추천대로 답합니다: `both`(둘 다), `mine`(내 것), `file`(새 템플릿 쪽을 쓰고 거기에 내 줄을 더한 파일을 Claude가 씀).

**해당할 때만 함께 묻거나 알리기**

| 출력 | 말할 것 |
|---|---|
| `index.html`이 `[통째로 바꾼 내 파일…]`에 있음 | "첫 화면은 만드신 페이지 그대로입니다. 원래 포트폴리오 페이지는 `portfolio.html` 주소에 새로 넣습니다(제출 PDF는 그 주소에서 뽑습니다). `profile.md`의 '첫 화면' 설정은 이 레포에 적용되지 않습니다." `custom/`으로 옮기라고 권하지 않음(페이지 안의 상대 경로가 깨짐) |
| `portfolio.html: index.html에 다른 주소로 넘기는 줄이 있어` | "첫 화면을 넘기는 줄은 그대로 두었습니다." 넘기는 곳이 `custom/`이면 한 번 묻습니다: "이제 `profile.md`에 `- 첫 화면: custom` 한 줄로도 같은 일을 할 수 있습니다. 넣으신 줄을 빼고 그 방법으로 바꿀까요?(기본: 그대로)" 바꾸면 그 줄을 뺀 `index.html`을 `file`로 답하고, `profile.md`에 한 줄 적고 `/portfolio-build`를 실행하는 것은 수강생이 하도록 §7에서 안내 |
| `portfolio.html: index.html이 새 페이지에 필요한 CSS·JS 파일을 다 싣지 않아` | "원래 페이지를 보는 `portfolio.html`은 템플릿 것으로 넣었습니다. `index.html`은 새 파일이 빠져 있어 화면이 깨질 수 있습니다." §6에서 `index.html`을 꼭 열어 보고, 깨졌으면 그 겹친 곳의 답을 `template`으로 바꿀지 묻습니다 |
| `portfolio.html: 내가 만들거나 고친 파일이라` | "`portfolio.html`은 직접 만드신 것이라 그대로 둡니다. 원래 페이지로 바꾸려면 말씀해 주세요."(바꾸면 `portfolio.html * template`) |
| `[내가 지웠지만 페이지가 불러서 되살림]` | 어떤 페이지가 부르는지와 함께 되살린다고 알림. 그대로 지워 두겠다고 하면 `<경로> * mine` |
| `[업데이트 명령에서 내가 고친 줄]` | 그 줄을 보여 주고 새 판으로 바꾼다고 알림. 남기겠다고 하면 앞으로 새 업데이트 방법이 들어오지 않는다고 알리고 `<경로> * mine` |
| `[템플릿에서 없어졌지만 내가 고쳐서 남김]` | 새 렌더러는 이 파일을 쓰지 않는다고 목록으로만 알림. 지워 달라고 하면 `<경로> * template` |
| `README.md`가 `[통째로 바꾼 내 파일…]`에 있음 | 직접 쓰신 README를 그대로 둔다고 알림. 템플릿 것을 원하면 `README.md * template` |
| `[launch.json에 없는 구성]` | 더할 구성의 이름을 알림(아래 「답 적기」에서 Claude가 더함) |
| 업데이트 전 내 `assets/portfolio.js`에 `page.education`이 없고 `education`·`awards`·`tools`·`others`·학력·수상·도구 가운데 하나가 있고(직접 더한 화면), 이번 출력에서 그 파일이 `[겹친 곳이 있음]`이나 `[묻지 않고 합침]`에 있음 | "직접 더하신 학력·수상·도구·기타 프로젝트 표시가 이제 템플릿에도 생겼습니다. 템플릿 것으로 하면 직접 만드신 표시는 빠지고, `profile.md`의 새 칸에 적고 `/portfolio-build`를 하면 다시 나옵니다. 내 것을 남기면 같은 내용이 두 번 나오거나 새 칸에 적은 것이 나오지 않을 수 있습니다." 어느 쪽으로 할지 이 파일만 따로 묻습니다. 템플릿 것 = `* template`이 아니라(합쳐진 파일은 다른 수정까지 사라지고, 겹친 파일은 겹친 곳 밖의 표시가 남음) `$W/merged/`(겹친 파일은 `$W/conflicts/`)의 것에서 그 표시만 뺀 파일을 `file`로 답함. 내 것 = 합쳐진 파일은 답을 적지 않고, 겹친 파일은 `* mine` |
| `assets/project-deck.js`처럼 렌더러가 바뀜 | "페이지 모양이 바뀔 수 있습니다. 업데이트 뒤 `/portfolio-build`를 한 번 다시 실행해 주세요" |

**답 적기** — 정한 것을 `$W/answer.tsv`에 씁니다. 한 줄에 `경로 번호 답`이고, 번호 `*`는 그 파일 전부입니다. 같은 곳에 답이 둘이면 **아래에 적은 것**을 씁니다. 적을 답이 하나도 없으면 만들지 않습니다.

```bash
W="<임시 폴더>"
cat > "$W/answer.tsv" <<'ANSWER'
*  *  template
index.html  1  both
assets/doc.js  2  mine
.claude/launch.json  *  file
ANSWER
```

- 답은 `template`·`mine`·`both`(번호를 적은 곳에만, 예전 템플릿 쪽이 빈 곳만)·`file`(번호 `*`에만) 넷입니다. 첫 줄 `*  *  template`이 묶음 답이고, 묶음에서 뺀 곳에는 듣지 않습니다.
- `file`: `$W/files/<경로의 /를 __로 바꾼 이름>`에 완성한 파일을 써 둡니다. 파일 전체에 대한 답이므로 그 파일의 다른 겹친 곳도 정한 대로 담습니다. 겹친 파일은 `$W/conflicts/`의 것을, 합쳐진 파일은 `$W/merged/`의 것을 복사해 고칩니다. 겹침 표시 줄은 모두 지웁니다.
  html에서 `?v=…`가 빠져 있는 것은 정상입니다(반영할 때 붙음).
- `.claude/launch.json`: 내 파일을 `cp "$R/.claude/launch.json" "$W/files/.claude__launch.json"`으로 복사해, 템플릿의 구성(`git -C "$R" show "$TPL:.claude/launch.json"`) 중 알려 준 이름만 `configurations`에 더하고 위처럼 `file`로 답합니다.

## 5. 반영 (동의 받은 뒤, 커밋 전)

1. **먼저 지금 페이지의 점검 값을 적어 둡니다**(§6의 「화면 점검」을 반영 전에 한 번). 바뀐 파일에 html·`assets/`가 없으면 건너뜁니다.
2. 반영합니다. 작업 폴더만 바뀌고 커밋은 하지 않습니다:

```bash
R="<레포 절대 경로>"; TPL="<받은 sha>"; W="<임시 폴더>"
bash "$W/apply.sh" "$R" "$TPL" "$W" write
```

- 멈추면 레포는 **하나도 바뀌지 않은** 것입니다. 출력대로 고친 뒤 같은 명령을 다시 실행합니다.
  - `[아직 답이 없는 겹친 곳]`·`[잘못 쓴 답]`: 그 줄을 정해 `answer.tsv`를 고칩니다.
  - `[겹침 표시가 남아 있음] <경로>`: `$W/files/`에 넣어 둔 그 파일에서 표시 줄을 지우고 `<경로> * file`로 답합니다. 예전에 커밋된 표시일 수도 있으니 어느 쪽 내용을 남길지 먼저 묻습니다.
  - `[git에 올리지 않은 내 파일이 같은 자리에 있음]`: 목록을 보여 주고 커밋할지 다른 곳으로 옮길지 묻습니다. 정리한 뒤 §3의 계획부터 다시 합니다.
  - `[문법 오류]`: 합친 스크립트가 깨졌습니다. `$W/conflicts/`(없으면 `$W/merged/`)의 그 파일을 보고 두 쪽을 바르게 합친 파일을 `file`로 답합니다. 어려우면 "이 파일은 템플릿 것으로 통째로 바꾸고, 직접 고치신 내용 <목록>은 나중에 다시 넣어야 합니다. 그렇게 할까요?"라고 묻고,
    동의하면 `git -C "$R" show "$TPL:<경로>" > "$W/files/<이름>"` 뒤 `file`로 답합니다.
  - `커밋하지 않은 변경이 있습니다`: §1처럼 멈춥니다. `계획을 세운 뒤에 커밋이 바뀌었습니다`: §3의 계획부터 다시 합니다.
  - `[바꾸면 안 되는 파일이 걸림]`: 더 하지 않고 목록을 알립니다.

## 6. 점검하고 커밋

**화면 점검** — 줄이 겹치지 않게 합쳐졌어도 뜻이 부딪칠 수 있어 커밋 전에 페이지를 엽니다. CLAUDE.md 「미리보기」대로 서버를 띄우고 브라우저 도구나 headless Chrome으로 `report()`를 읽습니다. 반영한 뒤에는 캐시를 쓰지 않고 새로 엽니다. 페이지는 **한 번에 하나씩** 엽니다(Windows의 Python 서버는 여럿을 동시에 열면 연결을 거절해 "불러오는 중…"에서 멈출 수 있음).
합친 CSS가 깨진 것은 `report()`에 나오지 않으므로, `[묻지 않고 합침]`이나 겹친 곳에 `assets/`의 CSS가 있으면 그 페이지를 화면으로도 봅니다(바탕색·여백이 사라지지 않았는지).

| 주소 | 볼 것 |
|---|---|
| `index.html`(파일 이름까지 적음. 내 페이지로 바꿨거나 넘기는 줄을 넣은 레포는 뺌), `portfolio.html` | `PFPage.report()`의 `errors`·`images.broken` |
| `project.html?p=<프로젝트>` | `PFScene.report()`의 `info.errors`, `audit` 개수 |
| `doc.html?p=<프로젝트>` | `PFDoc.report()`의 `errors`·`images.broken`·`diagrams.failed` |

`<프로젝트>`는 `data/portfolio.json`의 `projects` 중 첫 번째로 하고, 빌드한 적이 없는 레포면 html이 열리는지만 봅니다. 반영 전에 `portfolio.html`이 없었으면 예전 `index.html`의 값과 비교하고, 그것도 볼 수 없었으면 오류가 0인지 봅니다.

- 페이지가 안 열리거나 `errors`·`images.broken`·`diagrams.failed`가 반영 전보다 늘었으면 **커밋하지 않습니다**. 무엇이 늘었는지 알리고, 아래 취소 명령으로 되돌린 뒤 그 파일의 답을 바꿔 다시 할지 묻습니다.
- `audit`만 늘었으면(슬라이드 자리 배치) 알려 주고 이어 갈지 묻습니다. 데이터를 다시 빌드하면 줄어드는 경우가 많습니다.
- 브라우저로 볼 방법이 없으면 커밋을 묻기 전에 이렇게 알립니다: "화면은 확인하지 못했습니다. 커밋한 뒤 미리보기에서 네 페이지가 열리는지 봐 주세요. 이상하면 `/portfolio-update 되돌리기`로 돌아갑니다."

```bash
R="<레포 절대 경로>"; TPL="<받은 sha>"; W="<임시 폴더>"
bash "$W/apply.sh" "$R" "$TPL" "$W" abort      # 취소: 반영한 파일만 업데이트 전으로. 다른 파일은 건드리지 않음
```

**커밋** — "업데이트를 커밋으로 남길까요? 나중에 되돌리기 쉽습니다"라고 묻고:

```bash
R="<레포 절대 경로>"; TPL="<받은 sha>"; W="<임시 폴더>"
bash "$W/apply.sh" "$R" "$TPL" "$W" commit
```

- 커밋 하나에 업데이트 전부가 들어가고, 끝에 `Template-Version: <sha>`(받은 판)와 `Template-Reviewed: <경로>`(이번에 합쳤거나 답한 파일)가 남습니다. 다음 업데이트가 이것을 보고 이미 답한 것을 다시 묻지 않으므로 지우거나 고치지 않습니다.
- `Co-Authored-By` 같은 줄을 덧붙이려면 `commit` 뒤에 따옴표로 묶어 하나씩 적습니다(`… commit "Co-Authored-By: …"` — 같은 묶음에 빈 줄 없이 들어감).
- 부트스트랩으로 이 명령을 처음 받은 레포는 "portfolio-update 명령 받기" 커밋이 앞에 하나 더 생깁니다(업데이트를 되돌려도 명령은 남게).
- 커밋을 원하지 않으면 반영된 채로 두고, 되돌리려면 위의 취소 명령을 쓴다고 알립니다. 나중에 커밋할 때도 다른 프로그램으로 직접 하지 말고 저에게 말해 달라고 알립니다(위 `commit` 명령으로 해야 함). 직접 커밋하면 업데이트 기록이 남지 않아 `/portfolio-update 되돌리기`가 이 업데이트를 찾지 못하고, 다음에 같은 것을 다시 묻습니다.
- **push는 하지 않습니다**(수강생이 확인한 뒤 직접).

## 7. 마무리 안내

1. 바뀐 내용 요약(바뀐 N·새 파일 N·지운 파일 N·합친 파일·그대로 둔 내 파일), 커밋 해시, 화면 점검 결과.
2. 다음 할 일:
   1. `/portfolio-build`를 다시 실행합니다. 새 렌더러에 필요한 데이터(슬라이드 장면 목록 등)를 만듭니다. 그전까지 슬라이드는 노란 "예전 데이터로 자동 구성" 띠와 함께 보일 수 있습니다.
      이번에 렌더러(html·`assets/`)도 `.claude/skills/portfolio-build/`도 바뀌지 않았으면(예: `docs/`만 받음) 이 줄 대신 "다시 빌드하지 않아도 됩니다"라고 씁니다.
   2. 미리보기로 확인한 뒤 push하면 배포됩니다.
3. 해당하는 것만:
   - `portfolio.html`이 새로 생겼으면: "원래 포트폴리오 페이지가 늘 열리는 주소입니다. 첫 화면을 바꿔도 제출 PDF는 여기서 뽑습니다."
   - 첫 화면을 넘기는 줄을 빼기로 했으면: "`profile.md`의 '페이지 설정'에 `- 첫 화면: custom`을 적고 `/portfolio-build`를 실행하면 첫 화면이 다시 `custom/` 페이지가 됩니다. 그전까지는 원래 페이지가 열립니다."
   - `theme/my.css`가 새로 생겼으면: "직접 쓰는 CSS는 이 파일에 적으세요. 업데이트가 건드리지 않습니다. 쓰는 법은 파일 안에 있습니다."
   - `push-check.sh`가 새로 생겼으면: "문서만 고치고 push하는 것을 알려 주는 기능이 생겼습니다. 다음 `/portfolio-build` 뒤부터 동작합니다."
   - 슬라이드 렌더러(`assets/project-deck.js`)가 바뀌었으면: "슬라이드의 장 수와 번호가 달라질 수 있습니다. 저장해 둔 PDF·PPTX는 다시 뽑으세요."
   - 새로 생긴 명령(새 파일인 `.claude/skills/portfolio-*/SKILL.md`). 명령 목록에 바로 안 보이면 Claude Code를 새로 시작해 주세요.
   - `custom/`이 있고 렌더러가 바뀌었으면: 옛 렌더러 시절에 만든 페이지라면 `/portfolio-custom`으로 다시 만드는 것을 권합니다(참고).
   - `[문구 표에 새로 생긴 키]`: "페이지에 새 문구 자리가 생겼습니다(지금은 기본 문구로 보입니다)"라고 키와 기본 문구를 알려 줍니다. 수강생이 표에 넣어 달라고 **직접 요청하면** 템플릿 `theme/strings.tsv`의 그 줄을 그대로 내 표 끝에 더합니다(다른 줄은 건드리지 않음).
   - `[기본 문구가 바뀐 키]`: "템플릿의 기본 문구가 바뀐 줄이 N개 있습니다(예: `name.deck` 발표 덱 → 슬라이드). 내 문구 칸이 비어 있으면 페이지에는 이미 새 문구로 보입니다.
     다음 빌드 보고에 이 줄들이 `default-edited`로 나오는데, 그대로 둬도 됩니다. 예전 문구를 계속 쓰고 싶으면 그 줄의 맨 끝 '내 문구' 칸에 적으세요"라고 알립니다(표는 고치지 않음 — CLAUDE.md 원칙 5).
   - `profile.md` 안내가 바뀌었으면 어떤 내용인지 알려 주고, 직접 고칠지는 수강생이 정합니다(이 명령은 `profile.md`를 고치지 않음). 새 칸은 `docs/tools/build.md` 「이력과 기타 프로젝트 적는 법」에서 복사해 넣고 `/portfolio-build`를 하면 나온다고 함께 알립니다.

## 8. 되돌리기 (`/portfolio-update 되돌리기`)

같은 폴더의 [undo.md](undo.md)를 Read로 끝까지 읽고 그대로 합니다. §2·§3은 하지 않습니다.

## 지키는 것

- `src/`·`profile.md`·`data/`·`custom/`·(있던) `theme/`은 읽기만 합니다. 수강생 문서를 대신 고치지 않습니다(CLAUDE.md 원칙 2).
- 템플릿 주소는 고정 값만 씁니다. git 설정이 그 주소를 다른 곳으로 바꾸면 받지 않습니다(§2).
- 네트워크 접근, 파일 반영, 커밋, 되돌리기는 각각 동의를 받은 뒤에만 합니다. push는 하지 않습니다.
