#!/usr/bin/env bash
# merge-plan.sh <레포> <받은 템플릿 커밋> <임시 폴더>
#
# /portfolio-update의 첫 단계: 파일마다 어떻게 할지 정해 계획과 알릴 내용만 냅니다.
# 작업 폴더·인덱스·커밋은 바꾸지 않습니다(합친 내용은 .git 안에 연결되지 않은 조각으로만 남고, git이 나중에 치움).
# 반영은 같은 임시 폴더의 apply.sh가 합니다. 두 파일은 레포에 있는 것이 아니라 받은 템플릿에서 꺼내 씁니다(SKILL.md §3).
#
# Git Bash에 들어 있는 것만 씁니다(bash·git·awk·sort·tr 등. Python·Node 없음). macOS의 bash 3.2·awk에서도 돕니다.
# Windows는 프로그램을 하나 켜는 데 30~60ms가 걸려, 파일마다 git을 부르지 않고 한 번에 몰아서 묻습니다.
#
# 임시 폴더에 남기는 것
#   plan.tsv        경로·판단·번호·내 것·기준·템플릿·기준을 찾은 방법·CRLF·내 모드·템플릿 모드·덧붙임
#   hunks.tsv       겹친 곳마다 한 줄: 경로·번호·종류(plain | link | redirect)·예전 템플릿 쪽이 비었는지(empty | -)
#   merged/         묻지 않고 합쳐진 파일        conflicts/   겹친 곳에 번호와 표시가 든 파일
#   (둘 다 이름은 경로의 /를 __로 바꾼 것. 겹친 곳의 답은 answer.tsv, Claude가 직접 쓴 파일은 files/에 둠 — apply.sh)
set -euo pipefail

die() { echo "멈춤: $*" >&2; exit 1; }
say() { echo "… $*" >&2; }
[ $# -eq 3 ] || die "사용법: merge-plan.sh <레포> <템플릿 커밋> <임시 폴더>"
R=$(cd "$1" && pwd)
mkdir -p "$3"
# Windows에서는 C:/… 꼴로 바꿔 둠(git과 Claude의 파일 도구가 함께 읽을 수 있는 표기)
W=$(cd "$3" && { pwd -W 2>/dev/null || pwd -P; })
HERE=$(cd "$(dirname "$0")" && pwd)

# 글자 단위가 아니라 바이트 단위로 다뤄야 한글·다른 인코딩에서 결과가 같음
awk() { LC_ALL=C command awk "$@"; }
g() { git -C "$R" -c core.quotepath=off -c log.showRoot=true -c log.showSignature=false "$@"; }

INFO=$(g rev-parse --is-shallow-repository --absolute-git-dir 'HEAD^{commit}' "$2^{commit}") || die "커밋이 없는 레포이거나 받은 템플릿을 찾지 못했습니다."
{ read -r SHALLOW; read -r GITDIR; read -r HEADC; read -r T; } <<< "$INFO"
{ read -r TOP; read -r PREFIX || true; } <<< "$(g rev-parse --show-toplevel --show-prefix 2>/dev/null || echo)"
[ -z "$PREFIX" ] || die "레포의 맨 위 폴더가 아닙니다: $R (맨 위: $TOP)"
case "$W/" in "$GITDIR"/*) ;; "${TOP:-/dev/null}"/*) die "임시 폴더가 레포 안에 있습니다: $W" ;; esac
for f in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-merge rebase-apply; do
  [ ! -e "$GITDIR/$f" ] || die "병합·리베이스·되돌리기가 끝나지 않았습니다($f). 먼저 끝내거나 취소해 주세요."
done

X=$W/x
rm -rf "${W:?}/x" "$W/merged" "$W/conflicts" "$W/files" "$W/written" "$W/answer.tsv"
mkdir -p "$X/r" "$W/merged" "$W/conflicts" "$W/files"
printf '%s\n%s\n' "$HEADC" "$T" > "$W/head"

# 업데이트가 다루는 경로. 여기 없는 경로(src/·data/·custom/·profile.md 등)는 계획에 아예 들어오지 않음
SCOPE='
function scope(p) {
  return p ~ /^(index|project|doc|portfolio)\.html$/ || p ~ /^(CLAUDE|GUIDE|README)\.md$/ || p == ".nojekyll" ||
    p == ".gitignore" || p == ".claude/launch.json" || p ~ /^(assets|format|docs)\// ||
    p ~ /^\.claude\/skills\/portfolio-[^\/]+\// || p ~ /^theme\/(theme\.css|my\.css|strings\.tsv)$/
}'
ZERO=0000000000000000000000000000000000000000

# ---------- 1. 기록 읽기 ----------
say "기록을 읽는 중 (1/4)"
now() { g ls-tree -r "$1" | awk "$SCOPE"'{ m = $1; b = $3; sub(/^[^\t]*\t/, ""); if (scope($0)) print m "\t" b "\t" $0 }'; }
now "$T" > "$X/tpl.now"
now "$HEADC" > "$X/my.now"

# 템플릿 기록에 있던 (내용, 경로) 전부
g log "$T" -m --format= --raw --no-abbrev --no-renames --no-color |
  awk "$SCOPE"'/^:/ { split($0, a, "\t"); if (!scope(a[2])) next; split(a[1], m, " "); print m[3] "\t" a[2]; print m[4] "\t" a[2] }' |
  awk -v Z=$ZERO 'index($0, Z) != 1 && !s[$0]++' > "$X/tpl.hist"

# 내 기록(새것부터): 순서·커밋·바뀐 뒤 내용·경로
g log "$HEADC" --first-parent -m --format='C%x09%H' --raw --no-abbrev --no-renames --no-color |
  awk -F'\t' -v O="$X/my.order" "$SCOPE"'
    /^C\t/ { c = $2; print c "\t" ++n > O; next }
    /^:/ && scope($2) { split($1, m, " "); print n "\t" c "\t" m[4] "\t" $2 }' > "$X/my.hist"
[ -e "$X/my.order" ] || : > "$X/my.order"
# 병합(PR·git pull)으로 들어온 커밋에는 그것을 들여온 병합 커밋의 순서를 줌. 자식이 먼저 나오므로 한 번에 됨
g log "$HEADC" --topo-order --no-color --format='%H %P' |
  awk -v O="$X/my.order" '
    BEGIN { while ((getline s < O) > 0) { split(s, a, "\t"); at[a[1]] = a[2]; line[a[1]] = 1 } close(O) }
    { if (!($1 in line)) print $1 "\t" at[$1] >> O
      for (i = 2; i <= NF; i++) if (!($i in line) && at[$i] + 0 < at[$1] + 0) at[$i] = at[$1] }'

# 업데이트 커밋. 되돌린 것은 빼고, 되돌리기를 다시 되돌렸으면 살림(새것부터 보므로 한 번에 됨)
#   U 커밋 템플릿판 · P 커밋 템플릿판 경로(Template-Reviewed) · V 업데이트를 되돌린 커밋 · X 되돌려진 커밋
#   병합을 통째로 되돌렸으면(GitHub의 Revert 버튼) 그 병합이 들여온 커밋도 되돌린 것(pulled: 병합·들여온 커밋)
g log "$HEADC" --format=%B --no-color --grep='^This reverts commit [0-9a-f]*, reversing' |
  sed -n 's/^This reverts commit \([0-9a-f]\{40\}\), reversing.*$/\1/p' | LC_ALL=C sort -u |
  while IFS= read -r m; do { g rev-list "$m^1..$m" 2>/dev/null || true; } | awk -v m="$m" '{ print m, $1 }'; done > "$X/pulled"
g log "$HEADC" --date-order --encoding=UTF-8 --no-color --format='%x01%H%x09%s%n%B' --grep='^Template-Version: ' --grep='^This reverts commit ' |
  awk '
    # 한 커밋에 판이 여럿이면(Squash로 합친 PR) 마지막 것이 그 커밋의 판
    function flush(   i) { if (v != "") { print "U\t" c "\t" v; for (i = 1; i <= pn; i++) print "P\t" c "\t" v "\t" path[i] } v = ""; pn = 0 }
    FILENAME == ARGV[1] { in_[$1] = in_[$1] " " $2; next }
    FILENAME == ARGV[2] { split($0, q, "\t"); has[q[1]] = 1; next }
    { sub(/\r$/, "") }
    substr($0, 1, 1) == "\001" {
      flush(); i = index($0, "\t"); c = substr($0, 2, i - 2); s = substr($0, i + 1)
      # rebase로 sha가 바뀐 되돌리기는 제목으로 짝을 맞춤(lost: 되돌릴 제목마다 되돌린 커밋)
      if (!(c in gone) && lost[s] > 0) { gone[c] = 1; rev[by[s, lost[s]--], s] = c }
      dead = (c in gone)
      if (s ~ /^Revert ".*"$/) want = substr(s, 9, length(s) - 9); else if (s ~ /^Reapply ".*"$/) want = "Revert " substr(s, 9); else want = ""
      next
    }
    /^This reverts commit / && !dead {
      t = $4; sub(/[^0-9a-f].*$/, "", t); n = split(t in_[t], q, " "); for (i = 1; i <= n; i++) { gone[q[i]] = 1; rev[c, i] = q[i] }
      if (!(t in has) && want != "") by[want, ++lost[want]] = c
      next
    }
    /^Template-Version: [0-9a-f]+$/ && length($2) == 40 { upd[c] = 1; if (!dead) v = $2; next }
    /^Template-Reviewed: / && v != "" { path[++pn] = substr($0, 20) }
    END { flush(); for (c in gone) print "X\t" c; for (k in rev) if (rev[k] in upd) { split(k, q, SUBSEP); print "V\t" q[1] } }' "$X/pulled" "$X/my.order" - > "$X/upd"
# 파일마다 마지막으로 지운 커밋(병합 안쪽까지): 업데이트를 되돌리면서 사라진 것과 직접 지운 것을 가르려고
: > "$X/my.del"
if grep -q '^V' "$X/upd"; then
  g log "$HEADC" --topo-order --format='C%x09%H' --raw --diff-filter=D --no-abbrev --no-renames --no-color |
    awk -F'\t' '/^C\t/ { c = $2; next } /^:/ && !s[$2]++ { print c "\t" $2 }' > "$X/my.del"
fi

# 레포 전체의 기준 판 RB = 지난 업데이트의 판과 템플릿과 갈라진 커밋(MB) 중 나중 것
MB=$(g merge-base "$HEADC" "$T" 2>/dev/null | head -n 1) || MB=
LAST=$(awk -F'\t' '$1 == "U" { print $3; exit }' "$X/upd")
: > "$X/mb.anc"
if [ -n "$MB" ] && [ -n "$LAST" ]; then g rev-list "$MB" > "$X/mb.anc"; fi
RB=$LAST
if [ -n "$MB" ] && { [ -z "$LAST" ] || grep -qxF "$LAST" "$X/mb.anc"; }; then RB=$MB; fi
: > "$X/base.now"
if [ -n "$RB" ] && ! now "$RB" > "$X/base.now" 2>/dev/null; then RB=$MB; [ -z "$RB" ] || now "$RB" > "$X/base.now"; fi

# ---------- 2. 파일마다 나누기 ----------
# 여기서는 내용 해시만 비교함. 고친 파일(edited)과 따로 볼 파일은 번호를 붙여 다음 단계로 넘김
say "파일을 비교하는 중 (2/4)"
awk -F'\t' -v Z=$ZERO -v RB="$RB" '
  FILENAME == ARGV[1] { hist[$1, $2] = 1; known[$2] = 1; next }
  FILENAME == ARGV[2] { if ($1 == "V") undo[$2] = 1; next }
  FILENAME == ARGV[3] { if ($1 in undo) undone[$2] = 1; next }
  FILENAME == ARGV[4] { inbase[$3] = 1; next }
  FILENAME == ARGV[5] { if (!($4 in last)) last[$4] = $3; if ($3 != Z) held[$4] = 1; next }
  FILENAME == ARGV[6] { tb[$3] = $2; tm[$3] = $1; all[$3] = 1; next }
  { mb[$3] = $2; mm[$3] = $1; all[$3] = 1 }
  # 일부러 지운 파일: 기준 판에 있었고, 내 레포에 있던 적이 있고, 업데이트를 되돌리면서 사라진 것이 아님
  function removed(p) { return (p in held) && (RB == "" || (p in inbase)) && !(last[p] == Z && (p in undone)) }
  END {
    for (p in all) {
      m = (p in mb) ? mb[p] : "-"; t = (p in tb) ? tb[p] : "-"
      self = (p ~ /^\.claude\/skills\/portfolio-update\//)
      if (p == "portfolio.html") { if (t == "-") continue; a = "portfolio" }
      else if (m == "-") a = (self || !removed(p)) ? "new" : "left-out"
      else if (p ~ /^theme\//) continue
      else if (!(p in known)) continue
      else if (m == t) a = "same"
      else if ((m, p) in hist) a = (t == "-") ? "tpldel" : "take"
      else if (t == "-") a = "tpldel-edited"
      else if (self) a = "self"
      else a = "edited"
      if (m != "-" && mm[p] !~ /^100/ && a != "same") a = "odd"
      print p "\t" a "\t" m "\t" t "\t" (p in mm ? mm[p] : "-") "\t" (p in tm ? tm[p] : "-")
    }
  }' "$X/tpl.hist" "$X/upd" "$X/my.del" "$X/base.now" "$X/my.hist" "$X/tpl.now" "$X/my.now" | LC_ALL=C sort |
  awk -F'\t' '
    # 번호가 필요한 것: 내용을 열어 봐야 하는 파일. js는 node --check가 알아보게 확장자를 붙임
    { id = "-" }
    $2 ~ /^(edited|tpldel-edited|self)$/ || ($2 == "portfolio" && $3 != "-") { id = ++n; if (match($1, /\.m?js$/)) id = id substr($1, RSTART) }
    { print id "\t" $0 }' > "$X/class"

# 여러 조각을 한 번에 파일로 꺼냄(인자: 이번 인덱스 이름). 입력: "해시<탭>이름". 줄 끝 설정과 .gitattributes가 끼어들지 않게 따로 만든 인덱스·폴더로
extract() {
  awk -F'\t' '{ print "100644 " $1 "\t" $2 }' > "$X/$1.in"
  [ -s "$X/$1.in" ] || return 0
  ( cd "$X" && export GIT_DIR="$GITDIR" GIT_WORK_TREE="$X" GIT_INDEX_FILE="$X/$1.ix" &&
    git update-index --add --index-info < "$1.in" &&
    git -c core.autocrlf=false -c core.eol=lf -c core.attributesFile="$X/none" checkout-index -a -f -q )
}

# 내 파일의 줄 끝을 LF로 맞춘 해시. CRLF로 커밋된 레포는 줄 끝만 다른 파일이 모두 "고친 파일"로 보이기 때문
awk -F'\t' '$1 != "-" { print $4 "\tm/" $1 }' "$X/class" | extract mine
awk -F'\t' '$1 != "-" { print "m/" $1 }' "$X/class" > "$X/m.list"
: > "$X/m.lf"
if [ -s "$X/m.list" ]; then
  ( cd "$X" && export GIT_DIR="$GITDIR" GIT_WORK_TREE="$X" GIT_INDEX_FILE="$X/none" &&
    git -c core.autocrlf=input -c core.safecrlf=false -c core.attributesFile="$X/none" hash-object -w --stdin-paths < m.list > m.lf )
fi
#   edit: 번호·경로·판단·내 것·내 것(LF)·템플릿·CRLF·모드 둘
awk -F'\t' '
  FILENAME == ARGV[1] { hist[$1, $2] = 1; next }
  FILENAME == ARGV[2] { lf[FNR] = $1; next }
  $1 == "-" { next }
  { l = lf[++n]; a = $3; cr = (l != $4)
    if (cr && a != "portfolio") { if (l == $5) a = "same"; else if ((l, $2) in hist) a = ($5 == "-") ? "tpldel" : "take" }
    print $1 "\t" $2 "\t" a "\t" $4 "\t" l "\t" $5 "\t" (cr ? 1 : 0) "\t" $6 "\t" $7 }' "$X/tpl.hist" "$X/m.lf" "$X/class" > "$X/edit"
awk -F'\t' '$4 != $5 { print $5 "\tm/" $1 }' "$X/edit" | extract lf

# ---------- 3. 기준 판 고르기 ----------
# 후보를 모두 모아 한 번의 diff로 거리를 재고, 내 파일과 가장 비슷한 판을 고름.
#   reviewed  지난 업데이트에서 이미 정리한 파일: 비슷한 정도를 보지 않고 그 업데이트의 판
#   history   내 기록에 있던 템플릿 판     trailer  지난 업데이트들의 판     mergebase  템플릿과 갈라진 곳의 판
#   closest   위 후보가 하나도 없을 때(처음부터 고쳐서 복사한 레포) 템플릿의 모든 판
say "고친 파일의 기준을 찾는 중 (3/4)"
awk -F'\t' -v MB="$MB" '
  FILENAME == ARGV[1] { if ($1 == "U" && !s[$3]++) v[++n] = $3; else if ($1 == "P") print $3 ":" $4; next }
  $3 ~ /^(edited|self|tpldel-edited)$/ { for (i = 1; i <= n; i++) print v[i] ":" $2; if (MB != "") print MB ":" $2 }' "$X/upd" "$X/edit" |
  awk '!s[$0]++' > "$X/ask"
: > "$X/got"
if [ -s "$X/ask" ]; then g cat-file --batch-check='%(objectname)' < "$X/ask" > "$X/got"; fi
#   cand: 번호·순서·후보 내용·찾은 방법
awk -F'\t' -v MB="$MB" -v Z=$ZERO '
  FILENAME == ARGV[1] { ask[FNR] = $0; next }
  FILENAME == ARGV[2] { if ($0 !~ / missing$/) at[ask[FNR]] = $1; next }
  FILENAME == ARGV[3] { hist[$1, $2] = 1; ver[$2, ++vn[$2]] = $1; next }
  FILENAME == ARGV[4] { anc[$1] = 1; next }
  FILENAME == ARGV[5] { order[$1] = $2; next }
  FILENAME == ARGV[6] { if ($1 == "U") u[++un] = $3; else if ($1 == "X") undone[$2] = 1; else if ($1 == "P" && !($4 in rc)) { rc[$4] = $2; rv[$4] = $3 } next }
  FILENAME == ARGV[7] { if ($3 != Z && !($2 in undone)) { k = ++hn[$4]; hb[$4, k] = $3; hs[$4, k] = $1 } next }
  $3 !~ /^(edited|self|tpldel-edited)$/ { next }
  function put(b, how) { if (b != "" && !((id, b) in done)) { done[id, b] = 1; print id "\t" ++cn[id] "\t" b "\t" how } }
  { id = $1; p = $2
    if (p in rc) {
      # 그 업데이트 뒤에 템플릿 파일을 그대로 가진 적이 있으면(새로 받음) 그 판, 더 새 템플릿을 git으로 합쳤으면 그 판
      if (rc[p] in order) for (i = 1; i <= hn[p]; i++) if (hs[p, i] < order[rc[p]] && ((hb[p, i], p) in hist)) { put(hb[p, i], "history"); break }
      if (!cn[id] && MB != "" && rv[p] != MB && (rv[p] in anc)) put(at[MB ":" p], "mergebase")
      if (!cn[id]) put(at[rv[p] ":" p], "reviewed")
      if (cn[id]) next
    }
    for (i = 1; i <= hn[p]; i++) if ((hb[p, i], p) in hist) put(hb[p, i], "history")
    for (i = 1; i <= un; i++) put(at[u[i] ":" p], "trailer")
    if (MB != "") put(at[MB ":" p], "mergebase")
    if (!cn[id]) for (i = 1; i <= vn[p]; i++) put(ver[p, i], "closest")
  }' "$X/ask" "$X/got" "$X/tpl.hist" "$X/mb.anc" "$X/my.order" "$X/upd" "$X/my.hist" "$X/edit" > "$X/cand"

: > "$X/num"
if [ -s "$X/cand" ]; then
  # 후보와 내 파일을 짝지은 가짜 폴더 두 개를 만들어 한 번에 비교. t는 템플릿 새 판과의 짝(합칠 수 없는 파일을 알아내려고)
  awk -F'\t' '
    FILENAME == ARGV[1] { me[$1] = $5; if ($6 != "-") tp[$1] = $6; next }
    { k = ++n; a[k] = $3; b[k] = me[$1]; nm[k] = "c" $1 "_" $2; if (!($1 in s)) { s[$1] = 1; if ($1 in tp) { k = ++n; a[k] = tp[$1]; b[k] = me[$1]; nm[k] = "t" $1 "_0" } } }
    END { for (i = 1; i <= n; i++) print "100644 blob " a[i] "\t" nm[i]; print ""; for (i = 1; i <= n; i++) print "100644 blob " b[i] "\t" nm[i] }' "$X/edit" "$X/cand" |
    g mktree --batch > "$X/trees"
  { read -r A; read -r B; } < "$X/trees"
  g diff-tree -r --numstat --no-renames "$A" "$B" > "$X/num"
fi
#   base: 번호·기준·찾은 방법·기준에서 없어진 줄 수·글 파일인지(text|bin)
awk -F'\t' '
  FILENAME == ARGV[1] { add[$3] = $1; del[$3] = $2; next }
  FILENAME == ARGV[2] { tpl[$1] = $6; next }
  { k = "c" $1 "_" $2; d = (k in add) ? (add[k] == "-" ? -1 : add[k] + del[k]) : 0
    if (d < 0 || add["t" $1 "_0"] == "-") bin[$1] = 1
    if (!($1 in best)) { best[$1] = d; b[$1] = $3; h[$1] = $4; x[$1] = del[k] + 0; o[++n] = $1 }
    # 그림은 비슷한 정도를 잴 수 없어 첫 후보. 후보가 추측(closest)이면 "안 바뀜"으로 넘기지 않게 새 판이 아닌 것을 고름
    else if ($1 in bin) { if ($4 == "closest" && b[$1] == tpl[$1]) b[$1] = $3 }
    else if (d < best[$1]) { best[$1] = d; b[$1] = $3; h[$1] = $4; x[$1] = del[k] + 0 } }
  END { for (i = 1; i <= n; i++) print o[i] "\t" b[o[i]] "\t" h[o[i]] "\t" x[o[i]] "\t" (o[i] in bin ? "bin" : "text") }' "$X/num" "$X/edit" "$X/cand" > "$X/base"

# ---------- 4. 합치기 ----------
#   todo: 합칠 파일의 번호·경로·기준·템플릿·없어진 줄 수
awk -F'\t' '
  FILENAME == ARGV[1] { b[$1] = $2; x[$1] = $4; t[$1] = $5; next }
  $3 == "edited" && $2 != ".gitignore" && $2 != ".claude/launch.json" && b[$1] != $6 && t[$1] == "text" { print $1 "\t" $2 "\t" b[$1] "\t" $6 "\t" x[$1] }' "$X/base" "$X/edit" > "$X/todo"
# .gitignore와 launch.json은 합치지 않고 더하기만. 레포 전체의 기준 판에 있던 것이 지금 없으면 수강생이 뺀 것
#   (기준 판이 없는 복사 레포는 내 기록의 첫 내용과 비교)
for q in '.gitignore' '.claude/launch.json'; do
  awk -F'\t' -v p="$q" -v Z=$ZERO -v n="${q##*[./]}" '
    FILENAME == ARGV[1] { if ($3 == p) b = $2; next }
    FILENAME == ARGV[2] { if ($4 == p && $3 != Z) o = $3; next }
    $2 == p && $3 == "edited" { print $5 "\ts/" n ".m"; print $6 "\ts/" n ".t"; if (b == "") b = o; if (b != "") print b "\ts/" n ".b" }' "$X/base.now" "$X/my.hist" "$X/edit"
done > "$X/want"
# 문구 표: 템플릿에 새로 생긴 키와 기본 문구가 바뀐 줄을 알리기만 함
awk -F'\t' '
  FILENAME == ARGV[1] { if ($3 == "assets/strings.js") a = $2; if ($3 == "theme/strings.tsv") b = $2; next }
  $3 == "theme/strings.tsv" { m = $2 }
  END { if (a != "" && b != "" && m != "" && m != b) { print a "\ts/str.js"; print b "\ts/str.t"; print m "\ts/str.m" } }' "$X/tpl.now" "$X/my.now" >> "$X/want"
awk -F'\t' '{ print $3 "\tb/" $1; print $4 "\tt/" $1 }' "$X/todo" >> "$X/want"
extract rest < "$X/want"

# html: 배포마다 바뀌는 버전 값(assets/이름?v=…)을 셋 모두에서 뗌. 결과에는 템플릿 새 판의 값을 붙임(vmap, apply.sh).
#   자기 화면을 그리는 스크립트를 싣지 않으면 수강생이 통째로 바꾼 페이지(own). 예전 이름의 스크립트도 템플릿 것으로 봄
: > "$X/vmap"; : > "$X/own"
awk -F'\t' '$2 ~ /^[a-z]+\.html$/ { print $1 "\t" $2 }' "$X/todo" > "$X/html"
if [ -s "$X/html" ]; then
  awk -F'\t' -v X="$X" '
    function strip(s, id, learn,   out, k, i, v) {
      out = ""
      while (match(s, /assets\/[A-Za-z0-9_-]+\.(css|js)\?v=[0-9A-Za-z]+/)) {
        k = substr(s, RSTART, RLENGTH); i = index(k, "?v="); v = substr(k, i); k = substr(k, 1, i - 1)
        if (learn && !((id, k) in ver)) { ver[id, k] = v; print id "\t" k "\t" v > (X "/vmap") }
        out = out substr(s, 1, RSTART - 1) (((id, k) in ver) ? k : k v); s = substr(s, RSTART + RLENGTH)
      }
      return out s
    }
    function nocomment(s,   i, j) { while ((i = index(s, "<!--")) && (j = index(substr(s, i), "-->"))) s = substr(s, 1, i - 1) substr(s, i + j + 2); return s }
    { id = $1; own = 1
      re = ($2 == "index.html") ? "(portfolio|portfolio-deck|landing)" : ($2 == "project.html") ? "(project-deck|project)" : "doc"
      re = "src=[\"\047]?(\\./)?assets/" re "\\.js"
      for (q = 1; q <= 3; q++) {
        k = substr("tbm", q, 1); f = X "/" k "/" id; o = X "/" k "/" id ".n"
        while ((getline s < f) > 0) { print strip(s, id, k == "t") > o; if (k == "m" && nocomment(s) ~ re) own = 0 }
        close(f); close(o)
      }
      if (own) print id > (X "/own") }' "$X/html"
fi
# html이 아닌 파일은 기준 판의 줄이 절반도 남지 않았으면 통째로 바꾼 것(새로 쓴 README.md 등)
: > "$X/lines"
if [ -s "$X/todo" ]; then ( cd "$X/b" && wc -l -- * ) > "$X/lines"; fi
awk -F'\t' '
  FILENAME == ARGV[1] { split($0, a, " "); tot[a[2]] = a[1]; next }
  FILENAME == ARGV[2] { own[$1] = 1; next }
  { html = ($2 ~ /^[a-z]+\.html$/); n = tot[$1]; left = n > 0 ? int((n - $5) * 100 / n) : 0
    print $1 "\t" $2 "\t" ((html ? ($1 in own) : left < 50) ? "replaced" : html ? "html" : "text") "\t" left }' "$X/lines" "$X/own" "$X/todo" > "$X/work"

TOTAL=$(awk -F'\t' '$3 != "replaced" { n++ } END { print n + 0 }' "$X/work")
say "파일을 합치는 중 (4/4, 양쪽이 고친 파일 ${TOTAL}개)"
: > "$X/merge.out"
while IFS=$'\t' read -r id p kind _; do
  [ "$kind" != replaced ] || continue
  n=; [ "$kind" != html ] || n=.n
  # 표시를 15글자로 길게: 본문에 있는 ======= 같은 줄과 헷갈리지 않게
  rc=0; git merge-file -p -q --diff3 --marker-size=15 -L mine -L old -L new "$X/m/$id$n" "$X/b/$id$n" "$X/t/$id$n" > "$W/merged/${p//\//__}" || rc=$?
  [ $rc -lt 128 ] || die "합치지 못했습니다: $p"
  printf '%s\t%s\n' "$id" "$rc" >> "$X/merge.out"
done < "$X/work"

# 겹친 곳 나누기. 내가 <link>·<script> 줄을 더하기만 한 곳은 묻지 않고 둘 다 남김(내 줄 다음에 템플릿 줄).
# 템플릿 것을 고르면 내 <link>·<script>나 다른 주소로 넘기는 줄이 사라지는 곳은 종류를 적어 묶음 답에서 뺌
: > "$W/hunks.tsv"; : > "$X/left"; : > "$X/guard"
awk -F'\t' -v W="$W" -v X="$X" '
  FILENAME == ARGV[1] { if ($2 > 0) c[$1] = 1; next }
  ($1 in c) { conflict($1, $2) }
  function trim(s) { gsub(/^[ \t]+|[ \t]+$/, "", s); return s }
  function redirect(s) { s = tolower(s); return s !~ /onclick=|addeventlistener/ && s ~ /http-equiv=["\047]?refresh|location\.(replace|assign)[ \t]*\(|location(\.href)?[ \t]*=[^=]/ }
  # 줄이 부르는 주소(버전 값은 뗌). 주소가 없는 <script>·<style>은 태그 이름
  function calls(s,   r) {
    if (match(s, /(href|src)=["\047][^"\047]*/)) { r = substr(s, RSTART, RLENGTH); sub(/^(href|src)=./, "", r); sub(/\?.*$/, "", r); return r }
    return s ~ /<style/ ? "<style" : "<script"
  }
  function islink(s) { return s ~ /<(link|script|style)[ \t>]/ }
  function resolve(p, html,   i, s, k, plain, added, cnt, seen) {
    plain = html; added = 0; kind = "plain"
    for (i = 1; i <= bn; i++) { if (trim(B[i]) != "") plain = 0; seen[trim(B[i])] = 1 }
    if (html) {
      for (i = 1; i <= tn; i++) if (islink(T[i])) cnt[calls(T[i])]++
      for (i = 1; i <= mn; i++) {
        s = trim(M[i]); if (s == "") continue
        if (redirect(s) && !(s in seen)) kind = "redirect"
        # 한 줄로 끝나는 <link>·<script src>(와 설명 주석)만 "줄을 더하기만 한 것"으로 봄. 여러 줄 스크립트는 직접 봐야 함
        if (s ~ /^<link[ \t].*>/ || s ~ /^<script[ \t].*src=.*<\/script>/) added = 1; else if (s !~ /^<!--.*-->$/) plain = 0
        if (islink(s) && !(s in seen) && --cnt[calls(s)] < 0 && kind == "plain") kind = "link"
      }
      if (plain && added && kind != "redirect") {
        for (i = 1; i <= tn; i++) seen[trim(T[i])] = 1
        for (i = 1; i <= mn; i++) if (!(trim(M[i]) in seen)) print M[i] > out
        for (i = 1; i <= tn; i++) print T[i] > out
        both++; return
      }
    }
    hn++; print p "\t" hn "\t" kind "\t" (bn ? "-" : "empty") > (W "/hunks.tsv")
    if (kind != "plain") for (i = 1; i <= mn; i++) if (trim(M[i]) != "") print p "\t" hn "\t" kind "\t" trim(M[i]) > (X "/guard")
    print "<<<<<<<<<<<<<<< mine " hn > out; for (i = 1; i <= mn; i++) print M[i] > out
    print "||||||||||||||| old " hn > out; for (i = 1; i <= bn; i++) print B[i] > out
    print "=============== " hn > out; for (i = 1; i <= tn; i++) print T[i] > out
    print ">>>>>>>>>>>>>>> new " hn > out
  }
  function conflict(id, p,   name, f, s, st) {
    name = p; gsub(/\//, "__", name); f = W "/merged/" name; out = W "/conflicts/" name
    st = 0; hn = 0; both = 0
    while ((getline s < f) > 0) {
      if (s == "<<<<<<<<<<<<<<< mine") { st = 1; mn = bn = tn = 0 }
      else if (st == 1 && s == "||||||||||||||| old") st = 2
      else if (st == 2 && s == "===============") st = 3
      else if (st == 3 && s == ">>>>>>>>>>>>>>> new") { st = 0; resolve(p, p ~ /^[a-z]+\.html$/) }
      else if (st == 1) M[++mn] = s
      else if (st == 2) B[++bn] = s
      else if (st == 3) T[++tn] = s
      else print s > out
    }
    close(f); close(out)
    # 모두 풀렸으면 합쳐진 파일로 돌려놓음
    if (!hn) while ((getline s < out) > 0) print s > f
    close(f); close(out)
    print id "\t" hn "\t" both > (X "/left")
  }' "$X/merge.out" "$X/work"

# .gitignore: 없는 줄만 끝에 더함(바로 위 설명 주석과 함께)
ADDIGN=0
if [ -e "$X/s/gitignore.m" ]; then
  [ -e "$X/s/gitignore.b" ] || : > "$X/s/gitignore.b"
  awk -v L="$X/ignore.add" '
    function t(s) { sub(/[ \t\r]+$/, "", s); return s }
    FILENAME == ARGV[1] { old[t($0)] = 1; next }
    FILENAME == ARGV[2] { have[t($0)] = 1; print; next }
    { s = t($0) }
    s == "" { nc = 0; next }
    s ~ /^#/ { note[++nc] = s; next }
    !(s in have) && !(s in old) {
      if (!any++) print ""
      for (i = 1; i <= nc; i++) if (!(note[i] in have)) { print note[i]; have[note[i]] = 1 }
      print s; print s > L; nc = 0
    }' "$X/s/gitignore.b" "$X/s/gitignore.m" "$X/s/gitignore.t" > "$W/merged/.gitignore"
  [ ! -e "$X/ignore.add" ] || ADDIGN=1
fi
# launch.json: 더할 구성의 이름만 알려 줌. JSON을 고치는 것은 Claude(answer.tsv의 file)
LAUNCH=
if [ -e "$X/s/json.m" ]; then
  [ -e "$X/s/json.b" ] || : > "$X/s/json.b"
  LAUNCH=$(awk '
    match($0, /"name"[ \t]*:[ \t]*"[^"]*"/) { s = substr($0, RSTART, RLENGTH); sub(/^"name"[ \t]*:[ \t]*"/, "", s); sub(/"$/, "", s)
      if (FILENAME != ARGV[3]) has[s] = 1; else if (!(s in has)) out = out (out == "" ? "" : ", ") s }
    END { print out }' "$X/s/json.b" "$X/s/json.m" "$X/s/json.t")
fi

# portfolio.html은 합치지 않고 다시 만듦. 다만 지금 것이 수강생이 고친 것이면 남김(own)
PAGE=absent
PID=$(awk -F'\t' '$2 == "portfolio.html" { print $1 }' "$X/edit")
if [ -n "$PID" ]; then
  # 템플릿의 어느 판(예전 index.html 포함)과 같거나, 지난 업데이트가 만든 뒤로 손대지 않았으면 made
  PAGE=$(awk -F'\t' '
    FILENAME == ARGV[1] { if ($2 == "portfolio.html" || $2 == "index.html") h[$1] = 1; next }
    FILENAME == ARGV[2] { if ($1 == "U") u[$2] = 1; next }
    FILENAME == ARGV[3] { if ($4 == "portfolio.html" && !seen++ && ($2 in u)) ok = 1; next }
    $2 == "portfolio.html" && ($5 in h) { ok = 1 }
    END { print ok ? "made" : "own" }' "$X/tpl.hist" "$X/upd" "$X/my.hist" "$X/edit")
  IID=$(awk -F'\t' '$2 == "index.html" { print $1 }' "$X/edit")
  if [ "$PAGE" = own ] && [ -n "$IID" ]; then
    # 지금 index.html에서 첫 화면 구역만 뺀 것과 같으면 made
    if awk '/첫 화면: 여기부터/ { s = 1 } !s; /첫 화면: 여기까지/ { s = 0 }' "$X/m/$IID" | cmp -s - "$X/m/$PID"; then PAGE=made; fi
  fi
  # 줄 끝(CRLF)만 다르고 템플릿 것과 같으면 다시 쓰지 않음
  if awk -F'\t' '$2 == "portfolio.html" && $5 == $6 { ok = 1 } END { exit !ok }' "$X/edit"; then PAGE=same; fi
fi

# ---------- 계획 쓰기 ----------
awk -F'\t' -v OFS='\t' -v IGN=$ADDIGN -v LAUNCH="$LAUNCH" -v PAGE=$PAGE '
  FILENAME == ARGV[1] { b[$1] = $2; h[$1] = $3; tx[$1] = $5; next }
  FILENAME == ARGV[2] { w[$1] = $3; kept[$1] = $4; next }
  FILENAME == ARGV[3] { left[$1] = $2; both[$1] = $3; next }
  FILENAME == ARGV[4] { a2[$1] = $3; cr[$1] = $7; next }
  { id = $1; p = $2; a = (id in a2) ? a2[id] : $3; x = "-"
    if (a == "edited") {
      if (p == ".gitignore") a = IGN ? "addlines" : "keep"
      else if (p == ".claude/launch.json") { a = LAUNCH != "" ? "launch" : "keep"; if (LAUNCH != "") x = LAUNCH }
      else if (b[id] == $5) a = "keep"
      else if (tx[id] == "bin") a = "binary"
      else if (w[id] == "replaced") { a = "replaced"; x = "kept=" kept[id] }
      else if (left[id] > 0) { a = "conflict"; x = "hunks=" left[id] }
      else { a = "merged"; if (both[id]) x = "both=" both[id] }
    }
    if (a == "self" && h[id] == "reviewed" && b[id] == $5) a = "keep"
    if (a == "portfolio") x = PAGE
    print p, a, id, $4, (id in b ? b[id] : "-"), $5, (id in h ? h[id] : "-"), cr[id] + 0, $6, $7, x }' \
  "$X/base" "$X/work" "$X/left" "$X/edit" "$X/class" > "$W/plan.tsv"

# 지운 파일을 아직 부르는 페이지가 있는지. 해당하는 파일이 있을 때만 찾음
#   수강생이 지운 파일(left-out): 업데이트한 뒤의 페이지·스크립트가 부르면 되살리는 것이 기본(restore). theme/은 없어도 되므로 뺌
#   템플릿에서 지워진 파일(tpldel): 수강생이 만든 페이지가 부르면 지우지 않음(tpldel-kept)
looking() { awk -F'\t' -v a="$1" '$2 == a && $1 !~ /^theme\// { print $1 }' "$W/plan.tsv" > "$X/look.$1"; [ -s "$X/look.$1" ]; }
#   ref: 판단·어디서 찾았는지(new 새 템플릿 | mine 내 레포 | merged 합친 결과)·git grep의 "커밋:경로:줄" 또는 grep의 "이름:줄"
: > "$X/ref"
refs() { awk -v a="$1" -v k="$2" '{ if (k != "merged") sub(/^[0-9a-f]+:/, ""); i = index($0, ":"); print a "\t" k "\t" substr($0, 1, i - 1) "\t" substr($0, i + 1) }' >> "$X/ref"; }
if looking left-out; then
  { g grep -F --no-color -f "$X/look.left-out" "$T" -- '*.html' 'assets/*.js' || true; } | refs left-out new
  { g grep -F --no-color -f "$X/look.left-out" "$HEADC" -- '*.html' 'assets/*.js' || true; } | refs left-out mine
  { ( cd "$W" && grep -F -r -f "$X/look.left-out" merged conflicts ) || true; } | awk '{ sub(/^[a-z]+\//, ""); print }' | refs left-out merged
fi
if looking tpldel; then { g grep -F --no-color -f "$X/look.tpldel" "$HEADC" -- '*.html' || true; } | refs tpldel mine; fi
if [ -s "$X/ref" ]; then
  # 답을 받은 업데이트에 이미 없던 파일 = "그대로 지워 두기"로 답한 것(kept)
  awk -F'\t' '$1 == "P" && !s[$4]++ { print $2 ":" $4 }' "$X/upd" | g cat-file --batch-check='-' | awk 'sub(/ missing$/, "") { print substr($0, 42) }' > "$X/kept"
  awk -F'\t' -v OFS='\t' '
    FILENAME == ARGV[1] { n++; for_[n] = $1; from[n] = $2; file[n] = $3; text[n] = $0; next }
    FILENAME == ARGV[3] { if ($1 == "P" && !($4 in pc)) pc[$4] = $2; next }
    FILENAME == ARGV[4] { ord[$1] = $2; next }
    FILENAME == ARGV[5] { if (!($4 in ln)) ln[$4] = $1; next }
    FILENAME == ARGV[6] { kept[$0] = 1; next }
    { row[++r] = $0; act[$1] = $2; s = $1; gsub(/\//, "__", s); real[s] = $1 }
    # 따옴표 바로 뒤에 경로가 나와야 "부르는 것"(주석에서 이름만 말한 것은 뺌)
    function called(s, p,   i, c) { while (i = index(s, p)) { c = substr(s, 1, i - 1); while (sub(/\.\.?\/$/, "", c)); if (c ~ /["\047`]$/) return 1; s = substr(s, i + length(p)) } return 0 }
    END {
      for (i = 1; i <= r; i++) { $0 = row[i]; hit = ""
        # 지난 업데이트에서 "그대로 지워 두기"로 답한 파일은 다시 되살리지 않음
        if ($2 == "left-out" && ($1 in pc) && (pc[$1] in ord) && ln[$1] >= ord[pc[$1]] && ($1 in kept)) { print; continue }
        for (k = 1; k <= n && hit == ""; k++) {
          if (for_[k] != $2) continue
          f = file[k]; if (from[k] == "merged") f = real[f]
          a = act[f]
          if ($2 == "tpldel") ok = (a == "" || a == "replaced")
          else if (from[k] == "new") ok = (a ~ /^(same|take|new|portfolio)$/)
          else if (from[k] == "mine") ok = (a == "keep")
          else ok = (a ~ /^(merged|conflict)$/ && f ~ /\.(html|js)$/)
          if (ok && f != $1 && called(text[k], $1)) hit = f
        }
        if (hit != "") { $2 = ($2 == "left-out") ? "restore" : "tpldel-kept"; $11 = hit }
        print
      }
    }' "$X/ref" "$W/plan.tsv" "$X/upd" "$X/my.order" "$X/my.hist" "$X/kept" > "$X/plan2"
  mv "$X/plan2" "$W/plan.tsv"
fi

# ---------- 알릴 내용 ----------
bash "$HERE/apply.sh" "$R" "$T" "$W" preview > "$X/preview" || { cat "$X/preview"; exit 1; }

# 판단마다 제목과 파일 목록. 인자: "판단|제목" 여러 개(판단 끝의 +는 덧붙임도 괄호로 보여 줌)
lists() {
  awk -F'\t' -v P="$W/plan.tsv" '
    BEGIN {
      while ((getline s < P) > 0) { split(s, f, "\t"); n[f[2]]++; e = f[11]; sub(/^hunks=/, "", e); l[f[2]] = l[f[2]] "\n    " f[1]; x[f[2]] = x[f[2]] "\n    " f[1] (e == "-" ? "" : " (" e ")") }
      for (i = 1; i < ARGC; i++) { k = substr(ARGV[i], 1, index(ARGV[i], "|") - 1); t = substr(ARGV[i], index(ARGV[i], "|") + 1); more = sub(/\+$/, "", k); if (n[k]) print "[" t " " n[k] "]" (more ? x[k] : l[k]) }
      exit
    }' "$@"
}
echo "템플릿 ${T:0:7} · 지난 업데이트 $([ -n "$LAST" ] && echo "${LAST:0:7}" || echo 없음) · 기준 판 $([ -n "$RB" ] && echo "${RB:0:7}" || echo 없음) · 임시 폴더 $W"
[ "$SHALLOW" = false ] || echo "[참고] 기록 일부만 받은 레포(shallow)입니다. 예전에 지운 파일을 알아채지 못해 다시 넣을 수 있습니다."
cat "$X/preview"
if grep -qF '[이미 최신]' "$X/preview"; then exit 0; fi
lists 'merged|묻지 않고 합침' 'conflict+|겹친 곳이 있음(괄호 = 곳 수)' 'binary|합칠 수 없는 파일을 양쪽이 바꿈'
if [ -s "$X/guard" ]; then
  echo "[묶음 답에서 뺀 겹친 곳] 템플릿 것을 고르면 내가 넣은 아래 줄이 사라짐"
  awk -F'\t' -v H="$W/hunks.tsv" '
    BEGIN { while ((getline s < H) > 0) { split(s, a, "\t"); e[a[1], a[2]] = a[4] } }
    { k = $1 " " $2; if (k != last) { print "    " $1 " " $2 "번 (" ($3 == "redirect" ? "다른 주소로 넘기는 줄" : "내 link·script") ", 추천 " (e[$1, $2] == "empty" ? "both" : $3 == "redirect" ? "mine" : "file") ")"; last = k } print "        " $4 }' "$X/guard"
fi
lists 'replaced|통째로 바꾼 내 파일이라 그대로 둠' 'keep|내가 고쳤고 템플릿은 안 바뀜' 'odd|그림 링크 같은 특별한 파일이라 그대로 둠' \
  'left-out|내가 지워서 다시 넣지 않음' 'restore+|내가 지웠지만 페이지가 불러서 되살림(괄호 = 부르는 파일)' \
  'tpldel-edited|템플릿에서 없어졌지만 내가 고쳐서 남김' 'tpldel-kept+|템플릿에서 없어졌지만 내 페이지가 불러서 남김(괄호 = 부르는 파일)'
if [ -e "$X/ignore.add" ]; then echo "[.gitignore에 더할 줄]"; sed 's/^/    /' "$X/ignore.add"; fi
if [ -n "$LAUNCH" ]; then echo "[launch.json에 없는 구성] $LAUNCH"; fi
if grep -q $'\tself\t' "$W/plan.tsv"; then
  echo "[업데이트 명령에서 내가 고친 줄] 새 판으로 바꿈"
  awk -F'\t' '$2 == "self" { print $5 "\t" $4 "\t" $1 }' "$W/plan.tsv" | while IFS=$'\t' read -r b m p; do
    echo "    $p"; g diff --no-color --no-ext-diff --ignore-space-at-eol -U0 "$b" "$m" | awk '/^@@/ { on = 1; next } on && n++ < 40 { print "        " $0 }'
  done
fi
if [ -e "$X/s/str.m" ]; then
  tr -d '\000\r' < "$X/s/str.m" > "$X/s/str.n"
  # 다른 인코딩(UTF-16·CP949)으로 저장된 표는 한글을 비교할 수 없어, 절반 넘게 다르면 기본 문구 비교를 뺌
  awk -F'\t' '
    FILENAME == ARGV[1] { sub(/^\357\273\277/, ""); if ($1 ~ /^[a-z]/) { have[$1] = 1; d[$1] = $3; n++ } next }
    FILENAME == ARGV[2] { sub(/\r$/, ""); if ($1 ~ /^[a-z]/) { def[$1] = $3; if (($1 in have) && d[$1] != $3) c[++cn] = $1 } next }
    match($0, /^ +\[\047[a-z][a-z0-9.-]+\047/) { k = substr($0, RSTART, RLENGTH); gsub(/^ +\[\047|\047$/, "", k); if (!(k in have)) new[++nn] = k }
    END {
      if (nn) { print "[문구 표에 새로 생긴 키 " nn "]"; for (i = 1; i <= nn; i++) print "    " new[i] ": " def[new[i]] }
      if (cn && cn * 2 <= n) { print "[기본 문구가 바뀐 키 " cn "]"; for (i = 1; i <= cn; i++) print "    " c[i] ": " d[c[i]] " → " def[c[i]] }
    }' "$X/s/str.n" "$X/s/str.t" "$X/s/str.js"
fi
