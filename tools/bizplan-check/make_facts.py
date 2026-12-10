"""원천 문서(프로젝트 문서 md)에서 작성 에이전트용 사실 카드를 만든다.

작성 에이전트가 라운드마다 108KB 원문을 통째로 읽지 않게 하려는 것이다.
카드에는 (1) 절 목차와 줄 범위, (2) 절마다 첫 문장, (3) 숫자가 든 본문·표 줄을 원문 줄 번호와 함께 담는다.
정답본을 보지 않고 원천 문서만 본다. 정답본이 고른 사실을 넘기면 정답이 새기 때문이다.

사용: python tools/bizplan-check/make_facts.py <원천.md> <카드.md> [--max-line 220]
"""
import argparse
import re
from pathlib import Path

HEADING = re.compile(r"^(#{1,4})\s+(.*)")
SENTENCE_END = re.compile(r"(?<=[.다요음함])\s")


def first_sentence(text, limit):
    text = text.strip()
    match = SENTENCE_END.search(text)
    sentence = text[: match.start()] if match else text
    return sentence[:limit]


def body_lines(lines):
    """코드 블록·그림·빈 줄을 빼고 (줄 번호, 줄) 을 돌려준다."""
    in_code = False
    for number, line in enumerate(lines, 1):
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not line.strip() or line.lstrip().startswith("!["):
            continue
        yield number, line


def split_sections(lines):
    """제목 줄마다 절 하나: (수준, 제목, 시작 줄, 끝 줄)."""
    heads = []
    in_code = False
    for number, line in enumerate(lines, 1):
        if line.startswith("```"):
            in_code = not in_code
        match = None if in_code else HEADING.match(line)
        if match:
            heads.append((len(match.group(1)), match.group(2).strip(), number))
    sections = []
    for index, (level, title, start) in enumerate(heads):
        end = heads[index + 1][2] - 1 if index + 1 < len(heads) else len(lines)
        sections.append((level, title, start, end))
    return sections


def build_card(source, max_line):
    lines = source.read_text(encoding="utf-8").split("\n")
    sections = split_sections(lines)
    body = dict(body_lines(lines))
    out = [
        f"# 사실 카드: {source.as_posix()}",
        "",
        "> `make_facts.py`가 원천 문서만 보고 만든 카드입니다. 줄 번호 = 원천 문서 줄.",
        "> 카드에 없는 내용이 필요하면 목차의 줄 범위만 Read(offset/limit)하세요. 원천 문서를 통째로 읽지 않습니다.",
        "",
        "## 1. 목차 (줄 범위 · 본문 글자 수)",
        "",
    ]
    for level, title, start, end in sections:
        chars = sum(len(body[n].replace(" ", "")) for n in range(start + 1, end + 1) if n in body)
        out.append(f"{'  ' * (level - 1)}- {title} — {start}~{end}줄, {chars}자")
    out += ["", "## 2. 절마다 첫 문장과 숫자 사실", ""]
    for level, title, start, end in sections:
        prose = [(n, body[n]) for n in range(start + 1, end + 1)
                 if n in body and not HEADING.match(body[n]) and not body[n].lstrip().startswith(("|", ">"))]
        numeric = [(n, body[n]) for n in range(start + 1, end + 1)
                   if n in body and not HEADING.match(body[n]) and re.search(r"\d", body[n])]
        if not prose and not numeric:
            continue
        out.append(f"### {title} ({start}~{end})")
        if prose:
            out.append(f"- 첫 문장 [{prose[0][0]}] {first_sentence(prose[0][1], max_line)}")
        for n, line in numeric:
            if prose and n == prose[0][0]:
                continue
            text = line.strip()
            out.append(f"- [{n}] {text[:max_line]}{'…' if len(text) > max_line else ''}")
        out.append("")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("card")
    parser.add_argument("--max-line", type=int, default=220, help="카드 한 줄 최대 글자 수")
    args = parser.parse_args()
    card = build_card(Path(args.source), args.max_line)
    Path(args.card).write_text(card, encoding="utf-8")
    print(f"{args.card}: {len(card.encode('utf-8'))} bytes, {card.count(chr(10)) + 1} lines")


if __name__ == "__main__":
    main()
