# 템플릿 업데이트 받기

| | |
|---|---|
| **명령** | `/portfolio-update [되돌리기]` · ✋ **직접 입력할 때만** |
| **언제 쓰나** | 템플릿에 새 기능이 생겼을 때 |
| **바뀌는 것** | 렌더러 · 명령 · 판정 기준 · 문서, 그리고 업데이트 커밋 1개 (아래 표) |
| **되돌리기** | `/portfolio-update 되돌리기` |

템플릿에 새 기능이 생기면 `/portfolio-update`로 받습니다. Fork로 만든 레포든 파일을 복사해 만든 레포든 똑같이 동작합니다.
템플릿 파일을 직접 고쳤어도 괜찮습니다. 내가 고친 부분과 새 기능을 합쳐 줍니다.

```text
/portfolio-update
```

| 바뀌는 것 | 그대로 두는 것 |
|---|---|
| 렌더러(`index.html`·`project.html`·`doc.html`·`assets/`), Claude 명령(`.claude/skills/portfolio-*`), 판정 기준(`format/`), 문서(`docs/`), `README.md`, `CLAUDE.md`, `.nojekyll`. `portfolio.html`은 `index.html`에서 다시 만듦. `.gitignore`·`.claude/launch.json`은 고쳤으면 새 줄만 더함 | `src/`, `profile.md`, `data/`, `custom/`, `report.md`, `theme/layout.json`. `theme/theme.css`·`theme/my.css`·`theme/strings.tsv`는 없을 때만 새로 만듦 |

- 템플릿(`https://github.com/krKooHoo/portfolio-template`)에서 받기 전, 파일을 바꾸기 전, 커밋하기 전에 **각각 동의를 받습니다**. 무엇이 바뀌는지 먼저 보여 줍니다.
- 업데이트는 커밋 1개로 남고 **push는 하지 않습니다**. **되돌리기**: `/portfolio-update 되돌리기`.
- 커밋하기 전에 페이지가 잘 열리는지 확인합니다. 오류가 늘었으면 커밋하지 않고 업데이트 전으로 되돌립니다. 브라우저로 볼 수 없는 환경이면 확인하지 못했다고 알려 줍니다.
- 끝나면 `/portfolio-build`를 다시 실행하고, 미리보기로 확인한 뒤 push하세요. 다시 빌드하기 전에는 슬라이드가 노란 **예전 데이터로 자동 구성** 띠와 함께 보입니다.

## 내가 고친 파일은 어떻게 되나요

| 내 파일 | 업데이트하면 |
|---|---|
| 고치지 않음 | 새 판으로 바뀜 |
| 조금 고침 | 내가 고친 부분과 새 기능이 함께 남음 |
| 템플릿과 **같은 곳**을 고침 | 그 부분만 어느 쪽으로 할지 물어봄 |
| 통째로 새로 씀(내 페이지로 바꾼 `index.html`, 새로 쓴 `README.md` 등) | 묻지 않고 내 것 그대로. 템플릿 것을 원하면 말하면 됨 |
| 일부러 지움 | 다시 들어오지 않음. 다만 페이지가 아직 부르는 파일이면 되살리고 알려 줌 |

- 겹친 곳은 업데이트마다 **한 번만** 묻습니다. "겹친 부분만 템플릿 것으로"(추천)를 고르거나 하나씩 볼 수 있습니다. 어느 쪽이든 겹치지 않은 내 수정은 모두 남습니다.
- html에 내가 넣은 CSS·JS 연결 줄(`<link>`·`<script>`)은 추천을 골라도 남습니다. 새 판과 부딪쳐 그대로 둘 수 없으면 그 줄을 보여 주고 따로 묻습니다.
- 한 번 답한 곳은 템플릿이 그 뒤에 또 바꾸기 전까지 다시 묻지 않습니다.
- 앞으로 CSS만 바꿀 때는 `assets/`를 고치지 말고 `theme/my.css`에 적으세요. 업데이트가 건드리지 않아 겹칠 일이 없습니다.

## 첫 화면(`index.html`)을 바꿨다면

- **내 페이지로 통째로 바꿈**: 그대로 둡니다. 원래 포트폴리오 페이지는 `portfolio.html`에 새로 들어옵니다(`https://<아이디>.github.io/<레포>/portfolio.html`). 제출 PDF는 이 주소에서 뽑으세요. `profile.md`의 "첫 화면" 설정은 이 레포에 적용되지 않습니다.
- **다른 페이지로 넘기는 줄을 넣음**: 그 줄도 그대로 둡니다. `custom/`으로 넘기는 줄이면 `profile.md`의 `- 첫 화면: custom` 설정으로 바꿀지 한 번 묻습니다.
- 위 두 경우 `index.html`에 더한 CSS·JS 줄은 `portfolio.html`에는 없습니다. 조금만 고친 `index.html`이면 `portfolio.html`에도 내 수정이 들어갑니다.
- `portfolio.html`은 업데이트할 때마다 다시 만드는 파일이라 직접 고치지 않는 것이 좋습니다. 이미 고쳤으면 덮지 않고 남겨 둡니다.

## 더 알아 둘 것

- 커밋하지 않은 변경이 있으면 먼저 커밋하라고 하고 멈춥니다.
- 이 PC의 git 설정(`url.….insteadOf`)이 템플릿 주소를 다른 곳으로 바꾸고 있으면 받기 전에 멈춥니다(다른 곳의 코드가 렌더러로 들어오지 않게). 설정을 확인하거나 강사에게 문의하세요. GitHub 로그인 때문에 같은 저장소를 SSH·토큰 주소로 바꾸는 설정은 그대로 진행됩니다.
- 예전 템플릿에 있던 `GUIDE.md`(전체 흐름 가이드)는 `docs/2-workflow.md`로 옮겨졌으므로 지웁니다. 직접 고쳤으면 남겨 두고 알려 줍니다.
- `.gitignore`에서 지운 줄이나 `.claude/launch.json`에서 뺀 구성은 다시 더하지 않습니다.
- 업데이트 명령(`.claude/skills/portfolio-update/`)을 직접 고쳤으면 고친 줄을 보여 준 뒤 새 판으로 바꿉니다.
- 커밋 메시지 끝의 `Template-Version`·`Template-Reviewed` 줄은 다음 업데이트가 보는 기록이니 그대로 두세요.
- 문구 표에 새 문구 자리가 생겼거나 기본 문구가 바뀌었거나 `profile.md` 안내가 바뀌었으면 알려만 줍니다(내 파일은 고치지 않음). 새로 생긴 칸은 [profile.md 채우기](build.md#profilemd-채우기)를 보고 직접 더하면 됩니다.
  기본 문구가 바뀐 줄은 다음 빌드 보고에 `default-edited`로 나오지만 그대로 둬도 됩니다.

## `docs/` 폴더가 없다면

예전 템플릿에 들어 있던 `/portfolio-update`는 `docs/`(이 안내 문서들)를 받지 않았습니다. 그 명령으로 한 번 받은 레포에는 새 `CLAUDE.md`·명령·렌더러는 들어오고 `docs/`만 없습니다.
README의 `docs/…` 링크가 열리지 않으면 `/portfolio-update`를 **한 번 더** 입력하세요. 두 번째에는 새 명령이 실행되어 `docs/`가 들어옵니다(내 문서·데이터는 그대로). Claude도 이 상태를 알아채면 같은 안내를 합니다.
처음부터 한 번에 받으려면 아래 방법으로 명령을 먼저 새로 받은 뒤 `/portfolio-update`를 입력합니다.

## `/portfolio-update` 명령이 없거나 오래됐다면

명령이 없거나, 명령 파일을 직접 고쳤거나, 템플릿을 받은 지 오래되어 어느 판인지 모르겠으면 명령부터 새로 받으세요. 여러 번 해도 괜찮습니다.

레포 폴더의 터미널에서 먼저 받을 곳을 확인합니다(접속하지 않고 주소만 보여 줌).

```bash
git ls-remote --get-url https://github.com/krKooHoo/portfolio-template
```

`https://github.com/krKooHoo/portfolio-template`(또는 `git@github.com:krKooHoo/portfolio-template`)이 나오면 아래 두 줄을 차례로 실행해 명령부터 받습니다. 다른 주소가 나오면 이 PC의 git 설정이 주소를 바꾸고 있는 것이니 실행하지 말고 강사에게 문의하세요.

```bash
git fetch https://github.com/krKooHoo/portfolio-template main
```

```bash
git checkout FETCH_HEAD -- .claude/skills/portfolio-update
```

그다음 Claude Code에서 `/portfolio-update`를 입력합니다(명령 목록에 안 보이면 Claude Code를 새로 시작하세요).

## GitHub의 **Sync fork** 버튼은 쓰지 마세요

Sync fork는 내가 고친 파일을 골라 합쳐 주지 않아, 직접 고친 파일이 있으면 대부분 충돌이 납니다. 업데이트는 `/portfolio-update`로 받으세요.

- ⚠ **Discard commits**(커밋 버리기)를 누르면 **내가 커밋한 작업이 레포에서 모두 사라집니다.** 누르지 마세요.
- 이미 눌렀다면 더 커밋하지 말고 강사에게 알려 주세요. 내 PC에 남아 있는 레포 폴더에서 되찾을 수 있습니다(그 폴더에서 `git pull`을 하지 마세요).
- Sync fork로 받다가 `data/`에서만 충돌이 났으면 **내 것을 유지**하면 됩니다. 템플릿의 샘플 빌드 결과와 내 빌드 결과가 같은 파일이라서 생기는 충돌이고, `data/`는 `/portfolio-build`가 다시 만듭니다.
