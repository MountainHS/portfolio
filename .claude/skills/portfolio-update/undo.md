# 되돌리기 (`/portfolio-update 되돌리기`)

`/portfolio-update 되돌리기`로 왔을 때만 읽습니다. 템플릿에서 받지 않고 내 레포의 기록만 쓰므로 주소 확인은 하지 않습니다.
아래의 §는 모두 [SKILL.md](SKILL.md)의 절입니다. 명령은 Bash 도구(Git Bash)로 돌리고, 변수는 호출마다 값을 다시 적습니다. 커밋과 되돌리기는 동의를 받은 뒤에만 하고, push는 하지 않습니다.

- **커밋 전**(§5까지 하고 멈췄을 때): §6의 취소 명령(`apply.sh … abort`)을 씁니다. 임시 폴더를 모르거나 없어졌으면 `git -C "$R" status --short`의 목록이 업데이트가 바꾼 파일뿐인지 확인받은 뒤 그 경로만 `git -C "$R" restore --source=HEAD --staged --worktree -- <경로…>`로 되돌립니다.
- **커밋 후**: 먼저 §1의 사전 확인을 똑같이 합니다(커밋하지 않은 변경이 있으면 멈춤). `git -C "$R" show HEAD:.claude/skills/portfolio-update/last-update.sh | bash -s "$R"`에 나온 커밋이 되돌릴 업데이트입니다(이미 되돌린 것은 건너뜀. GitHub의 Revert 버튼으로 되돌린 것도 포함). 오류 글이 나오면 "없음"으로 읽지 말고 그 글을 보여 주고 멈춥니다.
  커밋이 나오지 않으면(업데이트 커밋이 없거나 모두 되돌림) "되돌릴 업데이트가 없습니다"라고 알리고 끝냅니다. 한 번 더 실행하면 그 앞의 업데이트가 되돌려집니다(한 번에 하나씩).

  되돌리기 전에 그 커밋에 업데이트가 다루지 않는 내 파일(`src/`·`profile.md`·`data/` 등)이 섞여 있는지 봅니다. PR을 Squash로 합치면 문서와 업데이트가 한 커밋이 됩니다.

  ```bash
  R="<레포 절대 경로>"; C="<그 커밋>"
  X=(. ':!index.html' ':!project.html' ':!doc.html' ':!portfolio.html' ':!CLAUDE.md' ':!README.md' ':!GUIDE.md' ':!.nojekyll' ':!.gitignore' ':!.claude/launch.json' ':!assets' ':!format' ':!docs' ':!.claude/skills/portfolio-*' ':!theme')
  git -C "$R" -c core.quotepath=off show --name-status --format= "$C" -- "${X[@]}"
  ```
  - 아무것도 안 나오면: 그 커밋을 보여 주고, 동의하면 `git -C "$R" revert --no-edit <그 커밋>`.
  - 나오면: 그 커밋과 목록을 보여 주고 "업데이트와 함께 합쳐진 내 파일은 그대로 두고 템플릿 파일만 되돌립니다"라고 알립니다. 동의하면 아래를 합니다(`R`·`C`·`X`는 같은 호출에 다시 적음).
    `restore` 뒤에도 겹친 파일이 남으면 맨 아래 충돌 안내를 먼저 따르고, 다 풀렸을 때만 `revert --continue`를 합니다.

    ```bash
    git -C "$R" revert --no-commit "$C"
    git -C "$R" restore --source=HEAD --staged --worktree -- "${X[@]}"
    git -C "$R" diff --name-only --diff-filter=U        # 아무것도 안 나와야 다음 줄로
    git -C "$R" -c core.editor=true revert --continue
    ```

  충돌이 나거나 특별한 경우:
  - 충돌로 멈췄는데 겹친 파일(`git -C "$R" diff --name-only --diff-filter=U`)이 `theme/` 아래 파일뿐이면(업데이트가 만든 `theme/my.css` 등에 그 뒤 직접 쓴 경우) 내 파일을 남기고 이어 갑니다: `git -C "$R" add -- <그 파일…>` 뒤 `git -C "$R" -c core.editor=true revert --continue`.
    "직접 쓰신 `theme/…` 파일은 남겨 두었습니다"라고 알리고, 되돌린 `index.html`에 `theme/my.css` 줄이 없으면 "예전 페이지는 `theme/my.css`를 읽지 않아 거기 쓴 규칙은 다시 업데이트할 때까지 보이지 않습니다"를 덧붙입니다.
  - 그 밖의 파일에서 충돌로 멈추면(업데이트 뒤 같은 파일을 다시 고친 경우) `git -C "$R" revert --abort`로 원래대로 돌리고, 어떤 파일이 겹쳤는지 알린 뒤 멈춥니다.
  - 바뀐 파일이 없는 업데이트 커밋(답을 모두 "내 것"으로 해 기록만 남은 경우. `git -C "$R" show --name-only --format= <그 커밋>`이 비어 있음)은 `revert` 대신 `git -C "$R" commit --allow-empty -m "업데이트 되돌리기" -m "This reverts commit <그 커밋 sha>."`로 남깁니다.
  - 부트스트랩 커밋("portfolio-update 명령 받기")은 되돌리지 않으므로 이 명령은 남습니다.
- 끝나면 `/portfolio-build`를 한 번 더 실행하라고 안내합니다.
