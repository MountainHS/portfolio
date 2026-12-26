#!/usr/bin/env bash
# 되돌릴 업데이트 찾기: 아직 살아 있는 가장 최근 업데이트 커밋을 한 줄로 보여 줌. 없으면 아무것도 나오지 않음
#   bash last-update.sh <레포 절대 경로>
# 읽기만 합니다. 병합을 통째로 되돌린 것(GitHub의 Revert 버튼)과 되돌리기를 다시 되돌린 것까지 봅니다.
set -u
R=$1
g() { git -C "$R" --no-pager -c color.ui=false "$@"; }
# 이 커밋이나 이것을 들여온 병합을 되돌린 커밋이 살아 있으면 되돌려진 것
undone() {
  local x r s t
  for x in "$1" $(g log --format=%H --merges --ancestry-path "$1..HEAD"); do
    [ "$x" = "$1" ] || ! g merge-base --is-ancestor "$1" "$x^1" || continue
    for r in $(g log --format=%H --grep="^This reverts commit $x"); do undone "$r" || return 0; done
  done
  # rebase로 sha가 바뀌었으면 되돌린 커밋에 적힌 sha가 기록에 없음: 그때는 제목으로 짝을 맞춤
  s=$(g log -1 --format=%s "$1")
  case $s in 'Revert "'*) s="Reapply ${s#Revert }" ;; *) s="Revert \"$s\"" ;; esac
  for r in $(g log --format=%H --ancestry-path -F --grep="$s" "$1..HEAD"); do
    [ "$(g log -1 --format=%s "$r")" = "$s" ] || continue
    t=$(g log -1 --format=%B "$r" | sed -n 's/^This reverts commit \([0-9a-f]*\).*/\1/p' | head -n 1)
    [ -n "$t" ] && ! g merge-base --is-ancestor "$t" HEAD 2> /dev/null || continue
    undone "$r" || return 0
  done
  return 1
}
for c in $(g log --date-order --format=%H --grep='^Template-Version: '); do
  undone "$c" || { g log -1 --format='%H %s' "$c"; break; }
done
