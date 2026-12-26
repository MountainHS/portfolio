#!/usr/bin/env bash
# apply.sh <레포> <받은 템플릿 커밋> <임시 폴더> <할 일> [커밋 끝에 붙일 줄…]
#
# merge-plan.sh의 계획을 반영합니다. 할 일:
#   preview  어떤 파일이 어떻게 바뀔지만 셈(merge-plan.sh가 부름). 아무것도 바꾸지 않음
#   write    작업 폴더와 인덱스를 바꿈. 답하지 않은 겹친 곳, 깨진 파일, 건드리면 안 되는 경로가 있으면 하나도 바꾸지 않고 멈춤
#   commit   write한 것을 커밋 하나로 남김
#   abort    write하기 전으로 되돌림(write가 바꾼 파일만)
#
# 겹친 곳의 답은 <임시 폴더>/answer.tsv에 한 줄씩. 경로·번호·답을 빈칸이나 탭으로 나눔. 같은 곳에 답이 둘이면 아래에 적은 것을 씀
#   *              *  template   겹친 곳 전부 템플릿 것(묶음 답. 내 link·script나 넘기는 줄이 걸린 곳은 뺌)
#   index.html     2  both       index.html의 2번은 둘 다(내 줄 다음에 템플릿 줄. 예전 템플릿 쪽이 빈 곳만)
#   assets/doc.js  *  mine       assets/doc.js의 겹친 곳은 모두 내 것
#   assets/doc.js  *  file       <임시 폴더>/files/assets__doc.js에 써 둔 파일을 씀(경로의 /를 __로)
set -euo pipefail

die() { echo "멈춤: $*" >&2; exit 1; }
[ $# -ge 4 ] || die "사용법: apply.sh <레포> <템플릿 커밋> <임시 폴더> preview|write|commit|abort"
R=$(cd "$1" && pwd) T=$2 W=$3 DO=$4
shift 4
X=$W/x
[ -s "$W/plan.tsv" ] && [ -s "$W/head" ] || die "계획이 없습니다. merge-plan.sh부터 실행합니다."
awk() { LC_ALL=C command awk "$@"; }
g() { git -C "$R" -c core.quotepath=off -c log.showSignature=false "$@"; }
SELF=.claude/skills/portfolio-update

{ read -r HEADC; read -r PT; } < "$W/head"
{ read -r NOW; read -r T; read -r GITDIR; } <<< "$(g rev-parse HEAD "$T^{commit}" --absolute-git-dir)"
[ "$PT" = "$T" ] || die "계획을 세운 템플릿 판과 다릅니다. merge-plan.sh를 다시 실행합니다."
[ "$NOW" = "$HEADC" ] || die "계획을 세운 뒤에 커밋이 바뀌었습니다. merge-plan.sh를 다시 실행합니다."

# ---------- 답을 넣어 결과 만들기 ----------
#   dec: 경로·한 일(tpl | new | mine | del)·새 내용의 이름·모드·답하거나 합친 파일인지
#   note: 알릴 것      todo: 답이 없는 곳      bad: 잘못 쓴 답
build() {
  rm -rf "${X:?}/r" "$X/dec" "$X/note" "$X/todo" "$X/bad" "$X/js"
  mkdir -p "$X/r"
  : > "$X/dec"; : > "$X/note"; : > "$X/todo"; : > "$X/bad"; : > "$X/js"
  [ -e "$X/vmap" ] || : > "$X/vmap"
  [ -e "$W/answer.tsv" ] || : > "$X/answer.none"
  g cat-file blob "$T:portfolio.html" > "$X/tpl.page" 2> /dev/null || : > "$X/tpl.page"
  awk -v W="$W" -v X="$X" -v PREVIEW="$([ "$DO" = preview ] && echo 1 || echo 0)" '
    function nm(p) { gsub(/\//, "__", p); return p }
    function redirect(s) { s = tolower(s); return s !~ /onclick=|addeventlistener/ && s ~ /http-equiv=["\047]?refresh|location\.(replace|assign)[ \t]*\(|location(\.href)?[ \t]*=[^=]/ }
    # 답 찾기: 아래에 적은 것이 먼저. bulk가 0이면 묶음 답(경로 *)은 보지 않음
    function answer(p, n, bulk,   i) { for (i = an; i >= 1; i--) if ((ap[i] == p || (bulk && ap[i] == "*")) && (ah[i] == n || ah[i] == "*")) return av[i]; return "" }
    # 떼어 둔 버전 값을 템플릿 새 판의 값으로 붙임
    function version(s, id,   out, k, c) {
      out = ""
      while (match(s, /assets\/[A-Za-z0-9_-]+\.(css|js)/)) {
        k = substr(s, RSTART, RLENGTH); c = substr(s, RSTART + RLENGTH, 1)
        out = out substr(s, 1, RSTART - 1) k (((id, k) in ver) && (c == "\"" || c == "\047") ? ver[id, k] : ""); s = substr(s, RSTART + RLENGTH)
      }
      return out s
    }
    function put(s) { if (id in hasver) s = version(s, id); if (p == "index.html") page[++pn] = s; printf "%s%s", s, eol > (X "/r/" id) }
    function side(p, n, kind, empty,   v) {
      v = answer(p, n, kind == "plain")
      if (v == "both" && !empty) { print p " " n "번: 예전 템플릿 쪽에 줄이 있어 both를 쓸 수 없음(files/에 직접 써서 file로 답함)" > (X "/bad"); v = "mine" }
      if (v == "") { print p "\t" n "\t" kind > (X "/todo"); v = kind == "plain" ? "template" : empty ? "both" : "mine" }
      return v
    }
    FILENAME == ARGV[1] {
      sub(/[ \t\r]+$/, ""); sub(/^[ \t]+/, ""); if ($0 == "" || $0 ~ /^#/) next
      s = $0; match(s, /[^ \t]+$/); v = substr(s, RSTART); s = substr(s, 1, RSTART - 1); sub(/[ \t]+$/, "", s)
      h = ""; if (match(s, /[ \t][^ \t]+$/)) { h = substr(s, RSTART + 1); s = substr(s, 1, RSTART - 1); sub(/[ \t]+$/, "", s) }
      if (h !~ /^([0-9]+|\*)$/ || v !~ /^(mine|template|both|file)$/ || (v == "file" && (h != "*" || s == "*"))) { print "읽을 수 없는 줄: " $0 > (X "/bad"); next }
      ap[++an] = s; ah[an] = h; av[an] = v; next
    }
    { split($0, f, "\t") }
    FILENAME == ARGV[2] { if (f[1] == "x") next; hk[f[1], f[2]] = f[3]; he[f[1], f[2]] = (f[4] == "empty"); next }
    FILENAME == ARGV[3] { ver[f[1], f[2]] = f[3]; hasver[f[1]] = 1; next }
    { row[++rn] = $0; known[f[1]] = 1 }
    END {
      for (i = 1; i <= an; i++) if (ap[i] != "*" && (!(ap[i] in known) || (ah[i] != "*" && !((ap[i], ah[i]) in hk)))) print "계획에 없는 경로·번호: " ap[i] " " ah[i] > (X "/bad")
      for (r = 1; r <= rn; r++) {
        split(row[r], f, "\t"); p = f[1]; a = f[2]; id = f[3]; t = f[6]; cr = f[8]; mode = f[9]; x = f[11]
        if (p == "portfolio.html") { last = row[r]; continue }
        v = answer(p, "*", 0); op = "mine"; src = "-"; rev = 0
        if (a == "conflict") { rev = 1; op = v == "file" ? "file" : "conflict" }
        else if (a == "merged") { rev = 1; op = v == "" ? "merged" : v }
        else if (a == "binary") { rev = 1; v = answer(p, "*", 1); if (v == "") { print p "\t*\tbinary" > (X "/todo"); v = "template" } op = v }
        else if (a == "addlines") op = v == "" ? "merged" : v
        else if (v != "") { op = v; rev = (p != ".claude/launch.json") }
        else if (a ~ /^(take|new|restore|self)$/) op = "template"
        else if (a == "tpldel") op = "template"
        if (op == "both") { print p ": both는 겹친 곳의 번호에만 씀" > (X "/bad"); op = "mine" }
        if (op == "template") { op = t == "-" ? "del" : "tpl"; src = t; mode = f[10] }
        else if (op == "mine") { if (f[4] == "-" && a != "restore") rev = 0 }
        else {
          # 새 내용을 씀. 줄 끝은 내 파일을 따름
          if (id == "-") id = "n" r
          in_ = W (op == "conflict" ? "/conflicts/" : op == "file" ? "/files/" : "/merged/") nm(p)
          eol = cr == 1 ? "\r\n" : "\n"; st = 0; got = 0; if (p == "index.html") pn = 0
          while ((getline s < in_) > 0) {
            got = 1; sub(/\r$/, "", s)
            if (op != "conflict") put(s)
            else if (s ~ /^<<<<<<<<<<<<<<< mine [0-9]+$/) { n = substr(s, 22); v = side(p, n, hk[p, n], he[p, n]); st = 1 }
            else if (st && s == "||||||||||||||| old " n) st = 2
            else if (st && s == "=============== " n) st = 3
            else if (st && s == ">>>>>>>>>>>>>>> new " n) st = 0
            else if (st == 0 || (st == 1 && v != "template") || (st == 3 && v != "mine")) put(s)
          }
          close(in_); close(X "/r/" id)
          if (!got) { print p ": " in_ "이 없거나 비어 있음" > (X "/bad"); op = "mine" }
          else { op = "new"; src = id; if (mode == "-") mode = "100644"; if (p ~ /\.m?js$/) print id "\t" p > (X "/js") }
        }
        if (p == "index.html") { iop = op; ia = a; iid = id; icr = cr }
        print p "\t" op "\t" src "\t" mode "\t" rev > (X "/dec")
      }
      if (last != "") portfolio()
    }
    # portfolio.html: 결과 index.html에서 첫 화면 구역만 뺀 것. index.html이 내 페이지이거나 넘기는 줄이 있으면 템플릿 것
    # 템플릿 페이지가 싣는 assets/·theme/ 파일을 하나라도 안 싣는 index.html이면 이 주소까지 깨지므로 그때도 템플릿 것
    function loads(s, set,   m) { while (match(s, /(src|href)=["\047](\.\/)?(assets|theme)\/[^"\047?#]+/)) { m = substr(s, RSTART, RLENGTH); s = substr(s, RSTART + RLENGTH); sub(/^[a-z]+=["\047](\.\/)?/, "", m); set[m] = 1 } }
    # 주석 밖의 글자만. 여러 줄 주석은 inc로 다음 줄까지 이어 봄
    function visible(s,   i, out) {
      out = ""
      while (1) {
        if (inc) { if (!(i = index(s, "-->"))) return out; s = substr(s, i + 3); inc = 0 }
        if (!(i = index(s, "<!--"))) return out s
        out = out substr(s, 1, i - 1); s = substr(s, i + 4); inc = 1
      }
    }
    function portfolio(   i, s, on, open, shut, away, note, has, need, m, draws, miss) {
      split(last, f, "\t"); p = f[1]; v = answer(p, "*", 0); id = "p.html"
      if (v == "file") { print p ": 다시 만드는 파일이라 file로 답할 수 없음" > (X "/bad"); v = "" }
      if (v == "mine" || (v == "" && f[11] == "own") || f[2] == "odd") { print "portfolio.html: 내가 만들거나 고친 파일이라 그대로 둠" > (X "/note"); return }
      if (iop == "mine" && ia == "keep") while ((getline s < (X "/m/" iid)) > 0) page[++pn] = s
      note = ""
      if (iop == "mine" && ia != "keep" && ia != "same") note = ia == "left-out" ? "" : "index.html이 내 페이지라"
      else if (iop == "new" || (iop == "mine" && ia == "keep")) {
        for (i = 1; i <= pn; i++) { s = page[i]
          loads(visible(s), has)
          if (index(s, "첫 화면: 여기부터")) { open++; on = 1 }
          if (!on) { keep[i] = 1; if (redirect(s)) away = 1 }
          if (index(s, "첫 화면: 여기까지")) { shut++; on = 0 }
        }
        inc = 0; while ((getline s < (X "/tpl.page")) > 0) loads(visible(s), need)
        draws = ("assets/portfolio.js" in has); for (m in need) if (!(m in has)) miss = 1
        if (!draws) note = "index.html이 내 페이지라"
        else if (miss) note = "index.html이 새 페이지에 필요한 CSS·JS 파일을 다 싣지 않아"
        else if (away) note = "index.html에 다른 주소로 넘기는 줄이 있어"
        else if (open != shut || open > 1) note = "index.html의 첫 화면 구역 표시가 온전하지 않아"
        else {
          for (i = 1; i <= pn; i++) if (i in keep) printf "%s%s", page[i], (icr == 1 ? "\r\n" : "\n") > (X "/r/" id)
          print p "\tnew\t" id "\t100644\t0" > (X "/dec"); return
        }
      }
      if (note != "") print "portfolio.html: " note " 템플릿 것을 넣음. index.html에 더한 CSS·JS 줄은 거기에 없음" > (X "/note")
      if (f[11] != "same") print p "\ttpl\t" f[6] "\t100644\t0" > (X "/dec")
    }' "$([ -e "$W/answer.tsv" ] && echo "$W/answer.tsv" || echo "$X/answer.none")" "$W/hunks.tsv" "$X/vmap" "$W/plan.tsv"

  if [ "$DO" != preview ]; then
    if [ -s "$X/bad" ]; then echo "[잘못 쓴 답]"; cat "$X/bad"; exit 4; fi
    if [ -s "$X/todo" ]; then echo "[아직 답이 없는 겹친 곳] 경로·번호·종류"; cat "$X/todo"; exit 4; fi
    awk -F'\t' '$2 == "new" && $1 != "portfolio.html" { print $3 "\t" $1 }' "$X/dec" > "$X/r.name"; BAD=
    while IFS=$'\t' read -r id p; do
      if LC_ALL=C grep -nE '^(<<<<<<<|>>>>>>>|[|]{7})' "$X/r/$id" > "$X/marks"; then BAD=1; cp "$X/r/$id" "$W/files/${p//\//__}"; echo "[겹침 표시가 남아 있음] $p"; sed 's/^/    /' "$X/marks"; fi
    done < "$X/r.name"
    [ -z "$BAD" ] || exit 5
    # Node가 있으면 합친 스크립트의 문법을 봄
    if command -v node > /dev/null 2>&1; then
      BAD=
      while IFS=$'\t' read -r id p; do node --check "$X/r/$id" 2> "$X/node.err" || { BAD=1; echo "[문법 오류] $p"; head -n 5 "$X/node.err"; }; done < "$X/js"
      [ -z "$BAD" ] || exit 6
    fi
  fi

  # 결과를 따로 만든 인덱스에 넣어 폴더 하나로 만듦. 내 인덱스는 건드리지 않음
  awk -F'\t' '$2 == "new" { print "r/" $3 }' "$X/dec" > "$X/r.list"
  : > "$X/r.sha"
  if [ -s "$X/r.list" ]; then ( cd "$X" && GIT_DIR="$GITDIR" git hash-object -w --no-filters --stdin-paths < r.list > r.sha ); fi
  awk -F'\t' '
    FILENAME == ARGV[1] { sha[FNR] = $1; next }
    $2 == "new" { print $4 " " sha[++n] "\t" $1 }
    $2 == "tpl" { print $4 " " $3 "\t" $1 }
    $2 == "del" { print "0 0000000000000000000000000000000000000000\t" $1 }' "$X/r.sha" "$X/dec" > "$X/dec.in"
  rm -f "$X/ix2"
  ( export GIT_INDEX_FILE="$X/ix2"; g read-tree HEAD; [ ! -s "$X/dec.in" ] || g update-index --add --index-info < "$X/dec.in"; g write-tree ) > "$X/tree" ||
    die "결과를 만들지 못했습니다(같은 이름의 폴더와 파일이 겹쳤을 수 있음)."
  NEW=$(cat "$X/tree")
  g diff-tree -r --name-status --no-renames HEAD "$NEW" > "$X/changes"
  # 계획에 있는 경로만, theme/은 없던 파일을 만들 때만. 수강생의 것이 하나라도 걸리면 멈춤
  OUT=$(awk -F'\t' 'FILENAME == ARGV[1] { ok[$1] = 1; next } !($2 in ok) || $2 ~ /^(src|data|custom)\/|^(profile|report|report-intake)\.md$|^theme\/layout\.json$/ || ($2 ~ /^theme\// && $1 != "A") { print "    " $2 }' "$W/plan.tsv" "$X/changes")
  [ -z "$OUT" ] || { echo "[바꾸면 안 되는 파일이 걸림]"; echo "$OUT"; exit 7; }
}

# 부트스트랩: docs/tools/update.md의 두 줄로 받아 아직 커밋하지 않은 이 명령의 파일. 템플릿 내용 그대로일 때만 인정
bootstrap() { # 상태 줄(stdin) → 이 명령의 파일이 아닌 줄만 남기고, 이 명령의 파일은 $X/boot에 적음
  awk -v S="$SELF/" -v O="$X/boot" '{ p = substr($0, 4); if (index(p, S) == 1) print p > O; else print }'
}

case $DO in
preview)
  build
  awk -F'\t' '{ if ($1 == "A") a[++an] = $2; else if ($1 == "D") d[++dn] = $2; else m[++mn] = $2 }
    function show(t, l, n,   i) { if (!n) return; print "[" t " " n "]"; for (i = 1; i <= n; i++) print "    " l[i] }
    END { if (!NR) print "[바뀌는 파일 없음]"; show("바뀌는 파일", m, mn); show("새 파일", a, an); show("지우는 파일", d, dn) }' "$X/changes"
  if [ -s "$X/note" ] && [ -s "$X/changes" ]; then echo "[portfolio.html]"; sed 's/^/    /' "$X/note"; fi
  # 바뀌는 것도 물을 것도 없으면 여기서 끝
  if [ ! -s "$X/changes" ] && [ ! -s "$X/todo" ] && ! grep -qE $'\t(launch|merged)\t' "$W/plan.tsv"; then echo "[이미 최신]"; fi
  ;;

write)
  [ ! -e "$W/written" ] || die "이미 반영했습니다. commit이나 abort를 합니다."
  build
  : > "$X/boot"
  # 커밋하지 않은 변경이 있으면 멈춤. git에 없는 새 파일은 우리가 쓸 자리가 아니면 그대로 두면 됨(같은 자리면 아래에서 멈춤)
  DIRTY=$(g status --porcelain --untracked-files=no | bootstrap)
  [ -z "$DIRTY" ] || { echo "$DIRTY"; die "커밋하지 않은 변경이 있습니다. 아무것도 바꾸지 않았습니다."; }
  g ls-files --others --exclude-standard -- "$SELF" >> "$X/boot"
  if [ -s "$X/boot" ]; then
    ( cd "$X" && g hash-object --stdin-paths < boot > boot.sha )
    awk -F'\t' 'FILENAME == ARGV[1] { h[$1, $2] = 1; next } FILENAME == ARGV[2] { s[FNR] = $1; next } !((s[++n], $1) in h) { print; e = 1 } END { exit e }' "$X/tpl.hist" "$X/boot.sha" "$X/boot" ||
      die "이 명령의 파일을 고친 뒤 커밋하지 않았습니다. 아무것도 바꾸지 않았습니다."
    g cat-file -e "HEAD:$SELF/SKILL.md" 2>/dev/null || : > "$X/boot.new"
    g checkout -q "$T" -- "$SELF"
  fi
  g ls-files --others > "$X/others"
  # 무시 목록(.gitignore)에 있는 파일은 read-tree가 말없이 덮어쓰므로 먼저 멈춤
  # 부모 폴더 자리에 있는 파일(docs)이나 새 파일 자리에 있는 폴더(portfolio.html/)도 함께 지워지므로 같이 봄
  CLASH=$(awk -F'\t' '
    function up(p) { return sub(/\/[^\/]*$/, "", p) ? p : "" }
    FILENAME == ARGV[1] { if ($1 == "A") { add[$2] = 1; for (p = up($2); p != ""; p = up(p)) dir[p] = 1 } next }
    { sub(/\/$/, ""); hit = ($0 in add) || ($0 in dir); for (p = up($0); p != "" && !hit; p = up(p)) hit = (p in add); if (hit) print "    " $0 }' "$X/changes" "$X/others")
  [ -z "$CLASH" ] || { echo "[git에 올리지 않은 내 파일이 같은 자리에 있음]"; echo "$CLASH"; die "덮어쓰지 않으려고 멈췄습니다. 아무것도 바꾸지 않았습니다. 위 파일을 커밋하거나(무시 목록에 있으면 git add -f) 다른 곳으로 옮긴 뒤 다시 합니다."; }
  # 두 갈래 read-tree: 바꿀 자리에 커밋하지 않은 것이 있으면 하나도 바꾸지 않고 거절함
  if ! g read-tree -m -u HEAD "$NEW"; then
    # Windows에서 다른 프로그램이 파일을 잡고 있으면 바꾸다가 멈출 수 있음. 바뀐 만큼 되돌림(그 전에 있던 새 파일은 그대로)
    g diff --name-only -z | g checkout-index -f -q -z --stdin || true
    awk -F'\t' 'FILENAME == ARGV[1] { had[$0] = 1; next } $1 == "A" && !($2 in had) { print $2 }' "$X/others" "$X/changes" |
      while IFS= read -r p; do [ ! -f "$R/$p" ] || rm -f -- "${R:?}/$p"; done
    die "파일을 바꾸지 못해 원래대로 두었습니다. 위에 나온 파일이 다른 프로그램에서 열려 있거나, 같은 이름의 새 파일이 있습니다."
  fi
  echo "$NEW" > "$W/written"
  awk -F'\t' '{ n[$1]++ } END { printf "반영했습니다(커밋 전). 바뀐 파일 %d · 새 파일 %d · 지운 파일 %d\n", n["M"] + n["T"], n["A"], n["D"] }' "$X/changes"
  command -v node > /dev/null 2>&1 || echo "[참고] Node가 없어 스크립트 문법은 확인하지 못했습니다."
  ;;

commit)
  [ -s "$W/written" ] || die "아직 반영하지 않았습니다. write부터 합니다."
  [ "$(g write-tree)" = "$(cat "$W/written")" ] || die "반영한 뒤에 스테이징한 내용이 바뀌었습니다. 커밋하지 않았습니다."
  # 이 명령이 처음 들어온 레포는 따로 먼저 커밋: 업데이트를 되돌려도 명령은 남게
  if [ -e "$X/boot.new" ]; then
    echo "portfolio-update 명령 받기" | g commit -q -F - -- "$SELF"
    # 다음 커밋이 실패해도 commit·abort를 다시 할 수 있게
    rm -f "$X/boot.new"; { g rev-parse HEAD; echo "$T"; } > "$W/head"
  fi
  { printf '템플릿 업데이트 (%s)\n\nTemplate-Version: %s\n' "${T:0:7}" "$T"
    # 합쳤거나 답을 받은 파일: 다음 업데이트는 이 판 뒤에 템플릿이 바꾼 것만 봄
    awk -F'\t' '$5 == 1 { print "Template-Reviewed: " $1 }' "$X/dec"
    [ $# -eq 0 ] || printf '%s\n' "$@"
  } > "$W/message"
  g commit -q --allow-empty --cleanup=verbatim -F "$W/message"
  g --no-pager log -1 --no-color --format='커밋했습니다: %h %s'
  rm -rf "${W:?}/x" "$W/merged" "$W/conflicts" "$W/files" "$W/written"
  ;;

abort)
  [ -s "$W/written" ] || die "되돌릴 것이 없습니다(반영하지 않았거나 이미 커밋함)."
  g update-index -q --refresh || true
  # write가 바꾼 파일만 HEAD로. 그 사이 다른 파일을 고쳤으면 그 수정은 남고, 같은 파일을 고쳤으면 거절함
  g read-tree -m -u "$(cat "$W/written")" HEAD || die "반영한 뒤에 다시 고친 파일이 있어 되돌리지 못했습니다(위 파일)."
  if [ -s "$X/boot" ]; then g checkout -q "$T" -- "$SELF"; fi
  rm -f "$W/written"
  echo "업데이트 전으로 되돌렸습니다. 커밋은 바뀌지 않았습니다."
  ;;
*) die "할 일은 preview, write, commit, abort 중 하나입니다: $DO" ;;
esac
