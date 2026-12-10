"""루브릭 표의 '정답본 근거(줄)'로 정답본 발췌본을 만든다.

판정 에이전트가 정답본 전문 대신 항목별 근거 줄만 읽게 하려는 것이다.
[결정론] 항목은 check.json이 판정하므로 뺀다. 근거 줄이 숫자가 아닌 항목은 목록 끝에 따로 적는다.

사용: python tools/bizplan-check/rubric_excerpt.py <루브릭.md> <정답본.md> <발췌.md> [--context 1]
"""
import argparse
import re
from collections import defaultdict
from pathlib import Path

RUBRIC_HEAD = "## 4. 판정 루브릭"
ROW = re.compile(r"^\| ([GC][\d-]+) \|")
REFS = re.compile(r"^[\d,\s–\-]+$")
RANGE = re.compile(r"(\d+)\s*(?:[–-]\s*(\d+))?")


def read_rubric(path):
    lines = path.read_text(encoding="utf-8").split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith(RUBRIC_HEAD))
    items = []
    for line in lines[start:]:
        if not ROW.match(line):
            continue
        cells = [cell.strip() for cell in line.split("|")]
        items.append({"id": cells[1], "question": cells[3], "weight": cells[4], "refs": cells[5]})
    return items


def parse_refs(text, max_line):
    if not REFS.match(text):
        return None
    spans = []
    for first, last in RANGE.findall(text):
        a, b = int(first), int(last or first)
        if 1 <= a <= b <= max_line:
            spans.append((a, b))
    return spans


def merge(spans):
    merged = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rubric")
    parser.add_argument("answer")
    parser.add_argument("excerpt")
    parser.add_argument("--context", type=int, default=1, help="근거 줄 앞뒤로 더 보일 줄 수")
    args = parser.parse_args()

    answer = Path(args.answer).read_text(encoding="utf-8").split("\n")
    items = [it for it in read_rubric(Path(args.rubric)) if "[결정론]" not in it["question"]]

    owners = defaultdict(set)
    no_refs = []
    for item in items:
        spans = parse_refs(item["refs"], len(answer))
        if not spans:
            no_refs.append(item)
            continue
        for a, b in spans:
            for n in range(max(1, a - args.context), min(len(answer), b + args.context) + 1):
                owners[n].add(item["id"])

    headings = {n for n, line in enumerate(answer, 1) if line.startswith("## ")}
    blocks = merge([(n, n) for n in owners] + [(n, n) for n in headings])

    out = [
        f"# 정답본 발췌 (루브릭 LLM 항목 {len(items)}개의 근거 줄)",
        "",
        f"> `rubric_excerpt.py`가 만듦. 원본: `{Path(args.answer).as_posix()}`. 왼쪽 숫자 = 정답본 줄 번호.",
        "> 장 제목 줄은 위치를 알려 주려고 함께 넣었습니다. 장별 차이를 넓게 볼 때만 정답본 전문을 읽으세요.",
        "",
    ]
    for a, b in blocks:
        ids = sorted({i for n in range(a, b + 1) for i in owners.get(n, ())})
        label = f" ← {', '.join(ids)}" if ids else ""
        out.append(f"### {a}~{b}{label}")
        out += [f"{n}: {answer[n - 1]}" for n in range(a, b + 1)]
        out.append("")
    if no_refs:
        out.append("## 근거 줄이 숫자가 아닌 항목 (전문에서 찾음)")
        out += [f"- {it['id']}: {it['refs']}" for it in no_refs]

    text = "\n".join(out)
    Path(args.excerpt).write_text(text, encoding="utf-8")
    covered = len([n for n in owners])
    print(f"{args.excerpt}: LLM 항목 {len(items)}, 근거 없는 항목 {len(no_refs)}, "
          f"발췌 줄 {covered + len(headings - set(owners))}/{len(answer)}, {len(text.encode('utf-8'))} bytes")


if __name__ == "__main__":
    main()
