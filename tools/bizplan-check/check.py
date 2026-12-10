"""창업계획서(공모전 서식 2 형식) 마크다운 결정론 검사기.

사용:
    python tools/bizplan-check/check.py <계획서.md> [--names 이름1,이름2] [--json 결과.json]
                                        [--baseline-chars 12440]

FAIL = 제출 규격 위반이나 확실한 오류(자리표시 남음, 실명·연락처, 장 누락, 보이지 않는 문자, 각주·참조 깨짐).
WARN = 사람이 확인할 후보(문체 혼용, 계획 단정형, 수치 불일치 후보, 출처 없는 외부 수치, 굵게 과다, 장 사이 중복).
종료 코드: FAIL이 있으면 1, 없으면 0.
"""
import argparse
import json
import re
import sys
from collections import defaultdict

# 서식 2의 공식 10장 — 제목에 들어가야 하는 핵심어
CHAPTER_KEYWORDS = {
    1: ["아이템", "개요"],
    2: ["목표", "고객"],
    3: ["해결", "차별"],
    4: ["시장", "경쟁"],
    5: ["수익"],
    6: ["실행", "계획"],
    7: ["진행", "상황"],
    8: ["팀"],
    9: ["훈련"],
    10: ["지원"],
}
INVISIBLE = {"﻿": "U+FEFF", "​": "U+200B", "‌": "U+200C", "‍": "U+200D", "⁠": "U+2060"}
PLACEHOLDER = re.compile(r"\[질문\s*Q?\d+\]|TODO|TBD|\?\?\?|XX+|○○")
PHONE = re.compile(r"01[016789][-. ]?\d{3,4}[-. ]?\d{4}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
FUTURE_MARK = re.compile(r"출시 (후|전|시점)|향후|정식 출시|이후|앞으로|예정|계획|\d{4}년 \d+월|\d+월 \d+일|업데이트")
PLAN_END = re.compile(r"(계획이다|예정이다|목표이다|목표로 한다|검토한다|검토할 것이다|하고자 한다|할 것이다)\.?$")
VAGUE = ["혁신적", "획기적", "최고의", "독보적", "압도적", "완벽한", "무한한"]
EXTERNAL_NUM = re.compile(r"\d[\d,.]*\s*(%|만 ?장|만 ?명|억|달러|\$|배)")
NUM_UNIT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(원|장|시간|건|명|종|개|주|%)")


def unescape(md: str) -> str:
    """Google Docs markdown export의 \\- \\. \\~ 같은 이스케이프를 푼다."""
    return re.sub(r"\\([\\`*_{}\[\]()#+\-.!~|>$])", r"\1", md)


def strip_md(s: str) -> str:
    s = re.sub(r"\[\^\d+\]", "", s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    return s.replace("**", "").replace("*", "").strip()


def parse(md: str):
    """줄 목록 → 블록(제목·문단·표·목록) + 장/절 위치."""
    lines = md.split("\n")
    blocks = []
    chapter, section = 0, ""
    footdefs = {}
    for i, raw in enumerate(lines, 1):
        line = raw.rstrip()
        m = re.match(r"^\[\^(\d+)\]:\s*(.*)", line)
        if m:
            footdefs[m.group(1)] = i
            continue
        if line.startswith("<!--") or not line.strip():
            continue
        h = re.match(r"^(#{1,6})\s*(.*)", line)
        if h:
            level = len(h.group(1))
            title = strip_md(h.group(2))
            cm = re.match(r"^(\d{1,2})\s*\.\s*(.*)", title)
            if level == 2 and cm:
                chapter = int(cm.group(1))
                section = ""
            sm = re.match(r"^(\d{1,2}-\d{1,2})\.?\s", title)
            if sm:
                section = sm.group(1)
            blocks.append(dict(kind="heading", level=level, text=title, raw=line, line=i, ch=chapter, sec=section))
            continue
        if line.lstrip().startswith("|"):
            kind = "table"
        elif re.match(r"^\s*([*\-]|\d+\.)\s", line):
            kind = "list"
        else:
            kind = "para"
        blocks.append(dict(kind=kind, text=strip_md(line), raw=line, line=i, ch=chapter, sec=section))
    return blocks, footdefs, lines


def sentences(text: str):
    for s in re.split(r"(?<=[.!?다])\s+|(?<=다\.)", text):
        s = s.strip()
        if len(s) > 1:
            yield s


def check(md_raw: str, names, baseline_chars, terms=()):
    md = unescape(md_raw)
    blocks, footdefs, lines = parse(md)
    res = []

    def add(level, cid, line, msg):
        res.append(dict(level=level, id=cid, line=line, msg=msg))

    body = [b for b in blocks if b["kind"] != "heading"]
    full_text = "\n".join(b["text"] for b in body)

    # C01 서식 10장 제목·순서
    h2 = [b for b in blocks if b["kind"] == "heading" and b["level"] == 2 and re.match(r"^\d{1,2}\s*\.", b["text"])]
    seen = [int(re.match(r"^(\d{1,2})", b["text"]).group(1)) for b in h2]
    for n, kws in CHAPTER_KEYWORDS.items():
        hit = [b for b in h2 if b["text"].startswith(f"{n}.") or re.match(rf"^{n}\s*\.", b["text"])]
        if not hit:
            add("FAIL", "C01", 0, f"{n}장 제목이 없음")
        elif not all(k in hit[0]["text"] for k in kws):
            add("WARN", "C01", hit[0]["line"], f"{n}장 제목에 서식 핵심어 {kws} 일부가 없음: '{hit[0]['text']}'")
    if seen != sorted(seen):
        add("FAIL", "C01", 0, f"장 순서가 서식과 다름: {seen}")

    # C02 실명·연락처
    for i, l in enumerate(lines, 1):
        if PHONE.search(l):
            add("FAIL", "C02", i, "전화번호 형식이 있음")
        for e in EMAIL.findall(l):
            add("FAIL", "C02", i, f"이메일이 있음: {e}")
        for nm in names:
            if nm and nm in l:
                add("FAIL", "C02", i, f"실명 '{nm}'이 있음(대표·구성원 A로 표기)")

    # C03 분량(어림)
    nonspace = len(re.sub(r"\s", "", full_text))
    imgs = len(re.findall(r"\[이미지 \d+|!\[", md))
    tables = sum(1 for k, b in enumerate(body) if b["kind"] == "table" and (k == 0 or body[k - 1]["kind"] != "table"))
    ratio = nonspace / baseline_chars if baseline_chars else 0
    lvl = "WARN" if ratio > 1.1 else "INFO"
    add(lvl, "C03", 0, f"공백 제외 {nonspace}자, 표 {tables}개, 이미지 {imgs}개 — 10쪽 기준본({baseline_chars}자) 대비 {ratio:.2f}배")

    # C04 문체 혼용 (문단·목록의 문장 끝)
    style = defaultdict(list)
    for b in body:
        if b["kind"] not in ("para", "list"):
            continue
        for s in sentences(b["text"]):
            s2 = re.sub(r"[\s)\]”’\"']+$", "", s)
            if re.search(r"(?<!아)니다\.?$", s2):
                style["합니다체"].append(b["line"])
            elif re.search(r"(음|함|됨|있음|없음|가능함|[^게]임)\.$", s2):
                style["음슴체"].append(b["line"])
            elif re.search(r"다\.?$", s2):
                style["한다체"].append(b["line"])
    if len([k for k in style if style[k]]) > 1:
        main = max(style, key=lambda k: len(style[k]))
        for k, ls in style.items():
            if k != main:
                for ln in sorted(set(ls)):
                    add("WARN", "C04", ln, f"문체 혼용: 주 문체 {main}인데 {k} 문장")

    # C05 계획을 사실처럼 단정 (미래 표지 + '~한다.' 끝)
    for b in body:
        if b["kind"] not in ("para", "list"):
            continue
        for s in sentences(b["text"]):
            if FUTURE_MARK.search(s) and re.search(r"[^니]다\.?$", s) and not PLAN_END.search(s) \
                    and not re.search(r"(했다|었다|았다|였다|됐다|있다|없다|이다|된다|보인다|난다)\.?$", s):
                add("INFO", "C05", b["line"], f"미래 계획을 단정형으로 씀(정답본도 씀 — 참고만): '{s[-40:]}'")

    # C06 핵심 수치 연쇄: 개념어 바로 뒤(조사·공백만 사이) 수치가 문단마다 다르면 후보
    for term in terms:
        vals = defaultdict(set)
        for b in body:
            if b["kind"] not in ("para", "list"):
                continue
            for m in re.finditer(re.escape(term) + r"(?:은|는|이|가|을|를|의|도|:)?\s*(?:약\s*)?(\d[\d,]*(?:\.\d+)?)\s*(만 ?원|원|장|시간|건|명|인|종|개)", b["text"]):
                vals[(m.group(1) + m.group(2)).replace(" ", "")].add(b["line"])
        # 단위가 다르면(총비용 9,633,836원 vs 총비용 손익분기 3,365장) 다른 개념이므로 단위별로만 비교한다.
        by_unit = defaultdict(dict)
        for k, v in vals.items():
            unit = "원" if k.endswith("원") else re.sub(r"^[\d,.]+", "", k)
            by_unit[unit][k] = v
        for group in by_unit.values():
            if len(group) > 1:
                add("WARN", "C06", min(min(v) for v in group.values()), f"'{term}' 값이 여럿: " + ", ".join(f"{k}(줄 {sorted(v)})" for k, v in group.items()))
    # C06b 같은 수치가 여러 장에 반복 (참고: 의도한 연결인지 중복인지 사람이 판단)
    num_ch = defaultdict(set)
    for b in body:
        if b["kind"] in ("para", "list"):
            for m in re.finditer(r"(\d[\d,]{2,}(?:\.\d+)?)\s*(만 ?원|원|장|시간)", b["text"]):
                num_ch[(m.group(1) + m.group(2)).replace(" ", "")].add(b["ch"])
    for k, chs in num_ch.items():
        if len(chs) >= 3:
            add("INFO", "C06b", 0, f"수치 {k}가 {len(chs)}개 장에 반복: {sorted(chs)}")

    # C21 목표 판매량 < 손익분기 판매량: 사업성 결론이 뒤집히므로 본문에 해석·대응이 있는지 사람이 본다.
    def sales(pattern, exclude):
        out = []
        for b in body:
            if b["kind"] not in ("para", "list"):
                continue
            for s in sentences(b["text"]):
                if re.search(pattern, s) and not re.search(exclude, s):
                    out += [(int(n.replace(",", "")), b["line"]) for n in re.findall(r"(\d[\d,]*)\s*장", s)]
        return out
    targets = sales(r"목표 ?판매량", r"손익분기")
    breakevens = sales(r"손익분기", r"목표")
    if targets and breakevens:
        target = max(targets)[0]
        over = [(n, ln) for n, ln in breakevens if n > target]
        if over:
            n, ln = max(over)
            add("WARN", "C21", ln, f"손익분기 판매량 {n:,}장이 목표 판매량 {target:,}장보다 많음 — 해석·대응(가격·비용 재검토)이 본문에 있는지 확인")

    # C07 장·절 참조와 표·그림 번호
    sections = {b["sec"] for b in blocks if b["kind"] == "heading" and b["sec"]}
    for b in body:
        for m in re.finditer(r"(?<![\d.\-~])(\d{1,2}-\d{1,2})(?![\d\-])", b["text"]):
            ref = m.group(1)
            ctx = b["text"][max(0, m.start() - 3):m.end() + 3]
            if re.search(r"\d{4}|~", ctx) or b["kind"] == "table" and "~" in ctx:
                continue
            if ref not in sections and int(ref.split("-")[0]) <= 10 and int(ref.split("-")[1]) <= 15:
                add("FAIL", "C07", b["line"], f"참조 대상 절 {ref}이 문서에 없음")
    captions = defaultdict(list)
    for b in body:
        m = re.match(r"^(표|그림)\s*(\d+)\s*([.:])", b["text"])
        if m:
            captions[m.group(1)].append(int(m.group(2)))
            if not re.match(r"^(표|그림) \d+\.", b["text"]):
                add("WARN", "C09", b["line"], f"캡션 형식은 '{m.group(1)} N.': '{b['text'][:20]}'")
    for kind, nums in captions.items():
        if nums != list(range(1, len(nums) + 1)):
            add("WARN", "C09", 0, f"{kind} 번호가 1부터 차례가 아님: {nums}")
    for b in body:
        for m in re.finditer(r"(표|그림)\s?(\d+)(?!\s*\.)", b["text"]):
            if int(m.group(2)) not in captions.get(m.group(1), []) and not re.match(r"^(표|그림)", b["text"]):
                add("FAIL", "C07", b["line"], f"본문이 가리키는 {m.group(1)} {m.group(2)} 캡션이 없음")

    # C08 출처 없는 외부 수치 (2·4·5장 문단)
    for b in body:
        if b["ch"] in (2, 4, 5) and b["kind"] in ("para", "list") and EXTERNAL_NUM.search(b["raw"])                 and not re.search(r"[=÷×]", b["raw"]):
            if not re.search(r"\[\^\d+\]|\[S?\d+(?:[,·]\s*S?\d+)*\]|\]\(http|https?://", b["raw"]):
                add("WARN", "C08", b["line"], f"외부 수치로 보이는데 각주·링크 없음: '{b['text'][:50]}'")

    # C10 굵게 과다 / 과장 표현 / 'A가 아니라 B'
    for b in body:
        if b["kind"] in ("para", "list"):
            n = b["raw"].count("**") // 2
            if n > 2:
                add("WARN", "C10", b["line"], f"한 문단에 굵게 {n}곳(2곳 이하 권장)")
        for w in VAGUE:
            if w in b["text"]:
                add("WARN", "C10", b["line"], f"근거 없는 과장 표현 '{w}'")
        if re.search(r"(이|가) 아니라 ", b["text"]):
            add("WARN", "C10", b["line"], "'A가 아니라 B' 대비 문형")

    # C11 보이지 않는 문자
    for i, l in enumerate(lines, 1):
        for ch, name in INVISIBLE.items():
            if ch in l:
                add("FAIL", "C11", i, f"보이지 않는 문자 {name}")

    # C12 장 사이 중복 문장 (글자 4-gram 자카드)
    sents = []
    for b in body:
        if b["kind"] in ("para", "list"):
            for s in sentences(b["text"]):
                if len(s) >= 25:
                    sents.append((b["ch"], b["line"], s))

    def grams(s):
        s = re.sub(r"\s", "", s)
        return {s[k:k + 4] for k in range(len(s) - 3)}
    gs = [(c, ln, s, grams(s)) for c, ln, s in sents]
    for a in range(len(gs)):
        for c in range(a + 1, len(gs)):
            if gs[a][0] == gs[c][0]:
                continue
            ga, gc = gs[a][3], gs[c][3]
            if ga and gc and len(ga & gc) / len(ga | gc) >= 0.45:
                add("WARN", "C12", gs[c][1], f"{gs[a][0]}장 줄 {gs[a][1]}과 거의 같은 문장: '{gs[c][2][:40]}'")

    # C13 자리표시 남음
    for b in body:
        if PLACEHOLDER.search(b["raw"]):
            add("FAIL", "C13", b["line"], f"자리표시가 남음: '{PLACEHOLDER.search(b['raw']).group(0)}'")

    # C15 각주 정의
    used = set(re.findall(r"\[\^(\d+)\](?!:)", md))
    for n in sorted(used - set(footdefs), key=int):
        add("FAIL", "C15", 0, f"각주 [^{n}] 정의가 없음")
    for n in sorted(set(footdefs) - used, key=int):
        add("WARN", "C15", footdefs[n], f"쓰이지 않는 각주 정의 [^{n}]")

    # C16 산정식 검산: 'a × b × c' 와 같은 줄(표 행)의 결과값 비교, 'A ÷ (B × C%) ≈ N' 검산
    def num(x):
        return float(x.replace(",", ""))

    def product_of(expr):
        expr = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", expr)
        if "$" in expr or "달러" in expr or "−" in expr or "-" in re.sub(r"\d-\d", "", expr) and "GB" in expr:
            return None
        segs = expr.split("×")
        if len(segs) < 2:
            return None
        ops = []
        left = re.findall(r"\d[\d,]*(?:\.\d+)?", segs[0])
        if not left:
            return None
        ops.append(num(left[-1]))
        for sg in segs[1:]:
            r = re.findall(r"\d[\d,]*(?:\.\d+)?", sg)
            if not r:
                return None
            ops.append(num(r[-1]))  # "1인 총 플레이 시간 5시간"처럼 앞에 다른 수가 있으면 단위 붙은 마지막 수
        v = 1.0
        for o in ops:
            v *= o
        return v

    for b in body:
        if b["kind"] == "table":
            cells = [c.strip() for c in b["raw"].strip().strip("|").split("|")]
            if len(cells) >= 3 and "×" in cells[-2]:
                expect = product_of(cells[-2])
                got = re.findall(r"\d[\d,]*(?:\.\d+)?", strip_md(cells[-1]))
                if expect and got and "%" not in cells[-2]:
                    g = num(got[0])
                    tol = 0.1 if "약" in cells[-1] else 0.005
                    if abs(g - expect) > max(1, expect * tol):
                        add("FAIL", "C16", b["line"], f"산정식 {cells[-2]} = {expect:,.0f} 인데 값은 {got[0]}")
        for m in re.finditer(r"(\d[\d,]*)\s*원\s*÷\s*\(\s*(\d[\d,]*)\s*원\s*×\s*(\d+)\s*%\s*\)\s*≈?\s*(\d[\d,]*)\s*장", b["text"]):
            import math
            exp = math.ceil(num(m.group(1)) / (num(m.group(2)) * num(m.group(3)) / 100))
            if exp != int(num(m.group(4))):
                add("FAIL", "C16", b["line"], f"{m.group(0)} → 올림 계산값 {exp}장")

    # C16b 표 '합계' 행 = 그 위 원 단위 행의 합 (소계 행은 건너뜀)
    run, in_tbl = [], False
    for b in blocks:
        if b["kind"] != "table":
            run, in_tbl = [], False
            continue
        cells = [strip_md(c) for c in b["raw"].strip().strip("|").split("|")]
        last = cells[-1].strip()
        m = re.fullmatch(r"(\d[\d,]*)\s*원", last)
        if not m:
            continue
        v = num(m.group(1))
        if any(k in cells[0] for k in ("합계", "총비용", "총 소요", "총계"))                 or any(c.strip() in ("합계", "소계", "총계") for c in cells[1:-1]):
            if run and abs(sum(run) - v) > 1:
                add("FAIL", "C16", b["line"], f"합계 {v:,.0f}원 ≠ 위 행 합 {sum(run):,.0f}원")
            run = [v]
        else:
            run.append(v)

    # C17 흔한 띄어쓰기 실수
    for b in body:
        for w, fix in (("그외", "그 외"), ("한번에", "한 번에"), ("할때", "할 때"), ("될때", "될 때"), ("할수 ", "할 수 "), ("갈수 ", "갈 수 "), ("될수 ", "될 수 ")):
            if w in b["text"]:
                add("WARN", "C17", b["line"], f"띄어쓰기: '{w}' → '{fix}'")

    # C20 금칙어·대체어 표 (words.tsv: 사용자 정정에서 모은 구어·번역투)
    import os
    wpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "words.tsv")
    if os.path.exists(wpath):
        for row in open(wpath, encoding="utf-8"):
            if row.startswith("#") or not row.strip():
                continue
            bad, _, good = row.rstrip("\n").partition("\t")
            for b in blocks:
                if bad and bad in b["text"]:
                    add("WARN", "C20", b["line"], f"'{bad}' → " + (f"'{good}'" if good else "쓰지 않기"))

    # C19 1장 기본 정보 ↔ 다른 장 (개발 인원 = 8장 팀 표 행 수, 플랫폼이 5·6장에 나오는가)
    ch1_tbl = [b for b in body if b["ch"] == 1 and b["kind"] == "table"]
    info = {}
    for b in ch1_tbl:
        cells = [strip_md(c).strip() for c in b["raw"].strip().strip("|").split("|")]
        if len(cells) >= 2:
            info[cells[0]] = cells[1]
    staff = re.search(r"(\d+)\s*인", info.get("개발 인원", ""))
    if staff:
        rows8 = [b for b in body if b["ch"] == 8 and b["kind"] == "table" and re.match(r"^\|\s*\**(대표|구성원 [A-Z])", b["raw"])]
        if rows8 and len(rows8) != int(staff.group(1)):
            add("WARN", "C19", 0, f"1장 개발 인원 {staff.group(1)}인 ↔ 8장 팀 표 {len(rows8)}명")
    for plat in re.split(r"[,·/]", re.split(r"\s[—-]\s", re.sub(r"\([^)]*\)", "", info.get("플랫폼", "")))[0]):
        plat = plat.strip()
        if plat and not any(plat in b["text"] for b in body if b["ch"] in (5, 6)):
            add("WARN", "C19", 0, f"1장 플랫폼 '{plat}'이 5·6장 수익·실행 계획에 없음")

    # C18 장별 분량 (비어 있는 장)
    per_ch = defaultdict(int)
    for b in body:
        per_ch[b["ch"]] += len(re.sub(r"\s", "", b["text"]))
    for n in CHAPTER_KEYWORDS:
        if n in seen and per_ch.get(n, 0) < 150:
            add("FAIL", "C18", 0, f"{n}장 본문이 {per_ch.get(n, 0)}자로 거의 비어 있음")
    stats = dict(nonspace=nonspace, tables=tables, images=imgs, per_chapter={k: v for k, v in sorted(per_ch.items()) if k})
    return res, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--names", default="", help="쉼표로 나눈 실명 목록(문서에 나오면 FAIL)")
    ap.add_argument("--json", default="")
    ap.add_argument("--terms", default="총비용,손익분기,목표 판매량,예상 총매출,총매출,인건비,초기 사업화 비용,초기 사업화 예산,투입,개발 인원,판매 가격",
                    help="장 사이 값이 같아야 하는 핵심 수치 개념어(쉼표)")
    ap.add_argument("--baseline-chars", type=int, default=12440, help="10쪽에 맞춘 기준본의 공백 제외 글자 수")
    a = ap.parse_args()
    md = open(a.path, encoding="utf-8").read()
    res, stats = check(md, [n.strip() for n in a.names.split(",") if n.strip()], a.baseline_chars,
                       [t.strip() for t in a.terms.split(",") if t.strip()])
    counts = defaultdict(int)
    for r in res:
        counts[r["level"]] += 1
    out = dict(path=a.path, counts=counts, stats=stats, results=res)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"FAIL {counts['FAIL']} · WARN {counts['WARN']} · {stats['nonspace']}자 표 {stats['tables']} 이미지 {stats['images']}")
    by_id = defaultdict(int)
    for r in res:
        if r["level"] != "INFO":
            by_id[(r["level"], r["id"])] += 1
    print("  " + ", ".join(f"{lv} {cid}×{n}" for (lv, cid), n in sorted(by_id.items())))
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
