#!/bin/sh
# push-check.sh — 프로젝트 문서를 고치고 다시 빌드하지 않은 것을 push 전에 알려 줍니다.
#
# 부르는 법(레포 맨 위에서). Windows에서는 레포 안의 .sh가 CRLF로 바뀌어 그대로는 돌지 않으므로 CR을 빼고 넘깁니다:
#   tr -d '\r' < .claude/skills/portfolio-build/push-check.sh | sh -s -- <명령>
#
#   stamp <폴더>… | --all   지문 적기(빌드가 deck-edits.py apply 바로 뒤에 부름. 장면만 고쳤을 때는 부르지 않음). 빌드 결과가 없는 폴더 이름이 있으면 종료 1
#   stamp --home            첫 화면만 바꾼 뒤(/portfolio-custom) profile.md 줄만 다시 적기. 다른 것도 바뀌었거나 지난 빌드 때의 내용을 찾지 못하면 그대로 둠
#   check                   작업 폴더와 마지막 커밋을 봄. 할 일이 있으면 종료 1
#   status                  훅을 물어볼지: ask | installed | off | blocked: <이유>(이유는 한 번만 나오고 다음부터 off)
#   install | uninstall | off   훅 넣기 · 빼기 · 다시 묻지 않기
#   hook                    .git/hooks/pre-push가 부름(아래 install이 쓰는 토막). 멈출 때만 종료 9
#
# 지문 파일 data/built-from.txt: 한 줄에 `<지문> <경로>`. 지문 = CR을 뺀 문서의 git 번호(git hash-object)라서
#   줄 끝 설정이 달라도 같고, 적을 때 -w로 내용도 .git에 남겨 다음 빌드가 `git cat-file blob <지문>`으로 그때의 문서를 꺼냅니다.
#   data/projects/<폴더>.json이 없는 줄은 무시하고, 적을 때 지웁니다(지운 샘플 때문에 멈추지 않게).
#
# 훅은 작업 폴더가 아니라 push되는 커밋을 봅니다. main으로 가는 것만 한 번 멈추고, 같은 커밋을 다시 push하면 통과시킵니다.
# git에 들어 있는 것만 씁니다(sh·git·tr·sed·grep·head. Python 없음).

F=data/built-from.txt
SELF=.claude/skills/portfolio-build/push-check.sh
git()  { command git --literal-pathspecs -c core.quotepath=false "$@"; }
# 글자 단위가 아니라 바이트 단위로(CP949로 저장한 문서에서도 멈추지 않게). 화면에 쓰는 것은 그대로 UTF-8
tr()   { LC_ALL=C command tr "$@"; }
grep() { LC_ALL=C command grep "$@"; }
sed()  { LC_ALL=C command sed "$@"; }
hash() { tr -d '\r' | git hash-object --stdin; }                       # 표준 입력의 지문
me_line() { tr -d '\r' 2>/dev/null < "$F" | grep '^[0-9a-f]* profile\.md$' | head -n 1; }      # 작업 폴더의 profile.md 줄
line() { tr -d '\r' 2>/dev/null < "$F" | grep -F " src/$1/" | head -n 1; }                    # 작업 폴더의 그 폴더 줄
P=                                                                      # git 레포 맨 위에서 여기까지의 경로(맨 위면 빈 글자, check만 채움)
line_at() { git show "$1:$P$F" 2>/dev/null | tr -d '\r' | grep -F " src/$2/" | head -n 1; }     # 커밋 $1의 그 폴더 줄

# 그 프로젝트의 문서 이름: 빌드가 적은 doc → 없으면 빌드 §1과 같은 순서
doc_of() {
  d=$(tr -d '\r' 2>/dev/null < "data/projects/$1.json" | grep -o '"doc" *: *"[^"]*"' | head -n 1 | sed 's/^.*: *"//; s/"$//')
  if [ -n "$d" ] && [ -f "src/$1/$d" ]; then printf '%s\n' "$d"; return; fi
  for d in 프로젝트문서.md 기술문서.md README.md; do [ -f "src/$1/$d" ] && { printf '%s\n' "$d"; return; }; done
  for d in "src/$1/"*.md; do [ -f "$d" ] && { printf '%s\n' "${d##*/}"; return; }; done
}
# 작업 폴더에서는 문서와 지문이 맞는가(= 다시 빌드는 했는가)
built_here() {
  l=$(line "$1"); [ -n "$l" ] && [ -f "${l#* }" ] && [ "${l%% *}" = "$(hash < "${l#* }")" ]
}

no_home() {                                                             # 첫 화면 설정 줄과 빈 줄을 뺀 profile.md
  tr -d '\r' | grep -v -e '첫 화면:' -e '포트폴리오 = 원래' -e '^## 페이지 설정' -e '^[[:space:]]*$'
}
stamp() {
  w=; git rev-parse --git-dir >/dev/null 2>&1 && w=-w
  all= miss=
  case $1 in
    --all) all=1; set --; for f in data/projects/*.json; do [ -f "$f" ] || continue; f=${f##*/}; set -- "$@" "${f%.json}"; done;;
    --home) l=$(me_line); [ -n "$l" ] && [ -f profile.md ] || return 0
      if [ "$(git cat-file blob "${l%% *}" 2>/dev/null | no_home)" != "$(no_home < profile.md)" ]; then
        echo 'profile.md 지문은 그대로 두었습니다(첫 화면 말고도 바뀐 것이 있거나, 지난 빌드 때의 내용이 이 PC에 없음). 알림은 /portfolio-build(폴더 이름 없이)를 한 번 실행하면 없어집니다.'; return 0; fi
      all=1; set --;;
  esac
  mkdir -p data; [ -f "$F" ] || : > "$F"
  for id; do
    [ -f "data/projects/$id.json" ] || { miss="$miss${miss:+, }$id"; continue; }
    d=$(doc_of "$id"); new=
    [ -n "$d" ] && new="$(tr -d '\r' < "src/$id/$d" | git hash-object $w --stdin) src/$id/$d"
    put " src/$id/" "$new"
  done
  if [ -n "$all" ]; then
    new=; [ -f profile.md ] && new="$(tr -d '\r' < profile.md | git hash-object $w --stdin) profile.md"
    put ' profile.md' "$new"
  fi
  if [ -n "$miss" ]; then printf '빌드 결과가 없어 지문을 적지 않은 폴더: %s (이름에 빈칸이 있으면 따옴표로 묶으세요)\n' "$miss"; return 1; fi
  printf '지문을 적었습니다: %s\n' "$F"
}
# put <찾을 글자> <새 줄>: 그 줄을 같은 자리에서 바꿈(없으면 맨 끝, 새 줄이 비면 지움). 빌드 결과가 없는 폴더의 줄은 지움
put() {
  tr -d '\r' < "$F" | { done=
    while IFS= read -r l; do
      case " ${l#* }" in
        "$1"*) [ -z "$done" ] && [ -n "$2" ] && printf '%s\n' "$2"; done=1; continue;;
        ' src/'*) i=${l#* src/}; [ -f "data/projects/${i%%/*}.json" ] || continue;;
        ' ') continue;;
      esac
      printf '%s\n' "$l"
    done
    [ -z "$done" ] && [ -n "$2" ] && printf '%s\n' "$2"
    :; } > "$F.new" && mv -f "$F.new" "$F"
}

# 까닭마다 모은 폴더 이름을 안내로
say() {                                                                 # say <제목> <폴더 목록> <할 일>
  [ -n "$2" ] && printf '\n%s\n%s\n  → %s\n' "$1" "$2" "$3"
}
report() {
  say '프로젝트 문서가 마지막 빌드 뒤에 바뀌었습니다:' "$changed" 'Claude Code에서 /portfolio-build → 커밋 → push'
  say '프로젝트 문서가 없어졌거나 이름이 바뀌었습니다:' "$gone" '파일 이름을 확인하고 /portfolio-build → 커밋 → push'
  say '다시 빌드했지만 아직 다 커밋하지 않았습니다:' "$half" 'src/와 data/를 함께 커밋 → push'
}
# 다시 빌드했지만 커밋에 다 없는 프로젝트. 이름의 대소문자만 다르면(Windows에서 이름을 바꿈) git이 바뀐 것으로 보지 않아 커밋해도 그대로이므로 따로 알림
pend() {                                                                # pend <data 파일> <문서>
  for q; do
    [ -n "$(git ls-files -- "$q")" ] && continue
    c=$(command git -c core.quotepath=false ls-files -- ":(icase,literal)$q" 2>/dev/null | head -n 1)
    [ -n "$c" ] && { add cased "$id (git에는 $c)"; return; }
  done
  add half "$id"
}
add() { eval "$1=\"\${$1:+\$$1
}  - \$2\""; }                                                          # add <변수> <폴더>

check() {
  changed= gone= half= cased= none= has= todo=
  P=$(git rev-parse --show-prefix 2>/dev/null)
  if git cat-file -e "HEAD:$P$F" 2>/dev/null; then has=1; elif [ -f "$F" ] && git rev-parse -q --verify HEAD >/dev/null 2>&1; then todo=1; fi
  for f in data/projects/*.json; do
    [ -f "$f" ] || continue
    id=${f##*/}; id=${id%.json}; l=$(line "$id")
    if [ -z "$l" ]; then none="$none${none:+, }$id"; continue; fi
    if [ ! -f "${l#* }" ]; then add gone "$id"; continue; fi
    if ! built_here "$id"; then add changed "$id"; continue; fi
    h=$(line_at HEAD "$id")                                           # 여기부터는 다시 빌드한 것. 커밋까지 됐는가
    if [ -z "$h" ]; then                                              # 커밋에 그 줄이 없음: 문서만 커밋하고 새 data 파일을 빠뜨렸는가
      [ -n "$has" ] && [ "${l%% *}" = "$(git show "HEAD:$P${l#* }" 2>/dev/null | hash)" ] && pend "$f"
      continue
    fi
    git cat-file -e "HEAD:$P$f" 2>/dev/null && git cat-file -e "HEAD:$P${h#* }" 2>/dev/null && [ "${h%% *}" = "$(git show "HEAD:$P${h#* }" | hash)" ] || pend "$f" "${l#* }"
  done
  p=$(me_line)
  me=; [ -n "$p" ] && [ -f profile.md ] && [ "${p%% *}" != "$(hash < profile.md)" ] && me='  - profile.md'
  out=$(report
    say '이름의 대소문자가 git에 있는 것과 다릅니다(배포한 페이지에서 열리지 않습니다):' "$cased" 'git rm -r --cached로 예전 이름의 src/<폴더>와 data/projects/<폴더>.json을 빼고, src/와 data/를 함께 커밋 → push'
    say '내 정보가 마지막 전체 빌드 뒤에 바뀌었습니다:' "$me" '/portfolio-build(폴더 이름 없이) → 커밋 → push')
  [ -n "$out" ] && printf '%s\n' "$out" | sed 1d
  [ -n "$none" ] && printf '참고: 아직 확인할 수 없는 프로젝트(다음 /portfolio-build부터 확인합니다): %s\n' "$none"
  [ -n "$todo" ] && echo "참고: $F 파일이 아직 커밋에 없습니다. 커밋할 때 data/ 폴더를 통째로 넣으세요(없으면 push 전 확인이 동작하지 않습니다)."
  [ -z "$out$none$todo" ] && echo '프로젝트 문서와 빌드 결과가 맞습니다.'
  [ -z "$out" ]
}

hook() {
  seen=$(git rev-parse --git-path portfolio-push-seen); stop=0
  while read -r _ lsha rref rsha; do
    case $rref in refs/heads/*) ;; *) continue;; esac                   # 태그 · 빈 줄
    case $lsha in *[!0]*) ;; *) continue;; esac                         # 브랜치 지우기
    case $rsha in
      *[!0]*) git cat-file -e "$rsha^{commit}" 2>/dev/null || continue;; # 원격이 앞서 있음 → git이 스스로 거절
      *) rsha=;;                                                        # 원격에 아직 없는 브랜치 → 모든 프로젝트
    esac
    changed= gone= half=
    while IFS= read -r l; do
      p=${l#* }; case $p in src/*) ;; *) continue;; esac
      id=${p#src/}; id=${id%%/*}
      git cat-file -e "$lsha:data/projects/$id.json" 2>/dev/null || continue
      if [ -n "$rsha" ] && [ "$(line_at "$rsha" "$id")" = "$l" ] \
         && git diff --quiet "$rsha" "$lsha" -- "src/$id" "data/projects/$id.json"; then continue; fi    # 이번에 올리는 프로젝트가 아님
      if git cat-file -e "$lsha:$p" 2>/dev/null; then
        [ "${l%% *}" = "$(git show "$lsha:$p" | hash)" ] && continue
        kind=changed
      else kind=gone; fi
      built_here "$id" && kind=half
      add $kind "$id"
    done <<EOF
$(git show "$lsha:$F" 2>/dev/null | tr -d '\r')
EOF
    out=$(report); [ -n "$out" ] || continue
    if [ "$rref" != refs/heads/main ]; then
      printf '[포트폴리오] 참고 — 멈추지 않고 올립니다(%s).\n%s\n\n' "${rref#refs/heads/}" "$out" >&2; continue
    fi
    if [ "$(cat "$seen" 2>/dev/null)" = "$lsha" ]; then
      echo '[포트폴리오] 이미 알려 드린 커밋이라 그대로 올립니다.' >&2; continue
    fi
    echo "$lsha" > "$seen"; stop=9
    last='그대로 올리려면: 한 번 더 push하세요(같은 커밋은 다시 멈추지 않습니다).'
    [ -n "$CLAUDECODE" ] && last='Claude는 스스로 다시 push하지 말고, 그대로 올릴지 사용자에게 물어보세요.'
    printf '\n[포트폴리오] push를 잠깐 멈췄습니다.\n%s\n\n%s\n\n' "$out" "$last" >&2
  done
  return $stop
}

hook_file() { d=$(command git rev-parse --git-common-dir 2>/dev/null) && printf '%s/hooks/pre-push\n' "$d"; }
ours() { [ -f "$1" ] && grep -q '^# portfolio-push-check' "$1"; }
blocked() {                                                             # 설치할 수 없는 까닭(없으면 빈 글자)
  h=$(hook_file) || { echo 'git 레포가 아닙니다'; return; }
  [ -n "$(git rev-parse --show-prefix)" ] && { echo '포트폴리오 폴더가 git 레포의 맨 위가 아닙니다'; return; }
  [ -n "$(git config core.hooksPath)" ] && { echo '이 PC는 git 훅을 다른 폴더에서 읽습니다(core.hooksPath)'; return; }
  [ -e "$h" ] && ! ours "$h" && echo '이미 다른 pre-push 훅이 있습니다'
}
status() {
  git rev-parse --git-dir >/dev/null 2>&1 || { echo off; return; }       # git을 쓰지 않는 폴더: 기억해 둘 곳도 없으므로 묻지 않음
  if ours "$(hook_file)"; then echo installed; return; fi
  [ "$(git config portfolio.pushcheck)" = off ] && { echo off; return; }
  why=$(blocked); [ -z "$why" ] && { echo ask; return; }
  echo "blocked: $why"; git config portfolio.pushcheck off 2>/dev/null
}
install() {
  why=$(blocked); [ -n "$why" ] && { echo "설치하지 않았습니다: $why"; git config portfolio.pushcheck off 2>/dev/null; return 1; }
  h=$(hook_file); mkdir -p "${h%/*}"
  cat > "$h" <<'EOF'
#!/bin/sh
# portfolio-push-check — /portfolio-build가 넣음. 빼려면 Claude Code에서 "push 전 확인 빼 줘"
f=.claude/skills/portfolio-build/push-check.sh
[ -f "$f" ] || exit 0
in=$(cat)
s=$(tr -d '\r' < "$f") || exit 0
printf '%s\n' "$in" | sh -c "$s" push-check hook "$@"
[ $? -eq 9 ] && exit 1
exit 0
EOF
  chmod +x "$h"; git config --unset portfolio.pushcheck
  echo 'push 전 확인을 켰습니다. main으로 push할 때 빌드하지 않은 문서가 있으면 한 번 멈춥니다.'
}
uninstall() {
  h=$(hook_file); ours "$h" && rm -f "$h"
  git config portfolio.pushcheck off; echo 'push 전 확인을 껐습니다.'
}

[ -d data ] || [ "$1" = hook ] || { t=$(git rev-parse --show-toplevel 2>/dev/null) && cd "$t"; }
cmd=$1; [ $# -gt 0 ] && shift
case $cmd in
  stamp|check|hook|status|install|uninstall) "$cmd" "$@";;
  off) git config portfolio.pushcheck off;;
  *) echo '사용법: push-check.sh stamp <폴더>… | stamp --all | stamp --home | check | status | install | uninstall | off' >&2; exit 2;;
esac
