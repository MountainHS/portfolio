# -*- coding: utf-8 -*-
"""theme/theme.css 쓰기 — 테마(손잡이·영문 글꼴)만 바꾸고 수강생이 직접 쓴 것은 그대로 둡니다.

  python .claude/skills/portfolio-theme/write-theme.py <새 테마.css> theme/theme.css   새 테마 입히기   (Windows에서 python이 없으면 py)
  python .claude/skills/portfolio-theme/write-theme.py --reset theme/theme.css         기본 테마로 되돌리기
  python .claude/skills/portfolio-theme/write-theme.py --tidy  theme/theme.css         손잡이 값은 두고, 직접 쓴 규칙만 줄 아래로 나누기

- 명령의 것(바꿈): 테마 머리 주석 · 정해진 손잡이(KNOWN, rules.md §1)와 그 줄에 붙은 설명 · ①②… 소제목 주석 · @fontsource 글꼴 @import
- 나머지는 모두 수강생의 것: 글자 하나 바꾸지 않고 「▼ 내 규칙」 줄 아래에 원래 순서대로 둡니다. 직접 넣은 @import만 파일 위쪽에 둡니다(내리면 브라우저가 무시함).
- UTF-8이 아니거나 괄호·주석·따옴표가 닫히지 않은 파일은 바꾸지 않고 알립니다(종료 코드 2).
"""
import os, re, sys, tempfile
from collections import namedtuple

# 영문 라벨 글꼴 허용 목록: 글꼴 이름 → @fontsource 패키지(700·800 굵기가 있는 것만). Montserrat는 페이지가 이미 싣으므로 @import 없음
FONTS = {
    'Montserrat': None, 'Poppins': 'poppins', 'Outfit': 'outfit', 'Inter': 'inter', 'Manrope': 'manrope',
    'Plus Jakarta Sans': 'plus-jakarta-sans', 'Sora': 'sora', 'Archivo': 'archivo', 'Barlow Condensed': 'barlow-condensed',
    'Playfair Display': 'playfair-display', 'Nunito': 'nunito', 'JetBrains Mono': 'jetbrains-mono', 'Pretendard': None,
}
COLOR_KEYS = ['bg', 'surface', 'ink', 'body', 'muted', 'line', 'line-2']
OPTIONAL_COLORS = ['accent', 'accent-2', 'accent-3', 'faint', 'code-bg', 'diagram']
KNOWN = set(COLOR_KEYS + OPTIONAL_COLORS + ['scheme', 'radius', 'pill', 'shadow', 'display', 'grad', 'badge', 'glow', 'mark'])

MARK = '/* ▼ 내 규칙'                                                      # 이 글자로 시작하는 주석이 경계(뒤의 설명은 고쳐도 됨)
MARK_LINE = MARK + ' — 여기부터 아래는 /portfolio-theme가 바꾸지 않습니다. 새로 쓰는 규칙은 theme/my.css에 적으세요 */'
FONT_IMPORT = re.compile(r'@import\s+url\(\s*(["\']?)https://cdn\.jsdelivr\.net/npm/@fontsource/([a-z0-9-]+)@\d+\.\d+\.\d+/latin-(?:700|800)\.css\1\s*\)\s*;', re.I)
COMMENT = re.compile(r'/\*.*?\*/', re.S)
HERE = os.path.dirname(os.path.abspath(__file__))

# 테마 머리 주석에서 명령·템플릿이 쓴 줄(예전 판 포함). 이 밖의 줄이 있으면 수강생이 덧붙인 것일 수 있어 주석을 통째로 남깁니다
HEADER = re.compile(r'\A/\*[\s─]*테마 \(theme/theme\.css\) — ')
HEADER_LINES = re.compile('|'.join([
    r'테마 \(theme/theme\.css\) — (?:/portfolio-theme가 만듦)?[\s·]*(?:\d{4}-\d\d-\d\d|\{날짜 YYYY-MM-DD\})?',
    r'참고한 화면:.*', r'뽑은 인상:.*',
    r'테마 \(theme/theme\.css\) — 포트폴리오 (?:문서·발표 덱|페이지·슬라이드)·상세 문서가 (?:마지막에|함께) 싣는 파일',
] + [re.escape(x) for x in (
    '지금은 비어 있어 기본 테마(어두운 바탕 · profile.md 강조색 → 보랏빛 그러데이션)를 씁니다.',
    '바꾸려면: Claude Code에서 마음에 드는 웹페이지 스크린샷을 첨부하고', '/portfolio-theme',
    '를 입력하세요. Claude가 색·모양·영문 글꼴·효과를 정해진 규칙으로 뽑아 이 파일을 채웁니다.',
    '손잡이(--t-*) 설명: .claude/skills/portfolio-theme/rules.md',
    '이 파일은 /portfolio-update가 건드리지 않습니다(템플릿을 업데이트해도 내 테마가 남음).',
    '값을 고쳐도 됩니다(저장 → 새로고침). 손잡이 설명: .claude/skills/portfolio-theme/rules.md',
    '이 파일은 /portfolio-update가 건드리지 않습니다. 기본 테마로 되돌리기: /portfolio-theme 되돌리기',
    '글자 크기·여백처럼 직접 쓰는 규칙은 이 파일 말고 theme/my.css에 적으세요.',
)]))


class CssError(ValueError):
    """읽을 수 없는 CSS — 파일을 바꾸지 않고 멈춤"""


# ── CSS 읽기 ─────────────────────────────────────────────────
# 글을 빈틈없이 이어지는 조각으로 나눕니다(조각을 그대로 이으면 원문). 앞의 빈 줄과 같은 줄 뒤쪽은 그 조각에 붙습니다.
#   kind: comment · at(@…;) · block({ }로 끝남) · decl(이름: 값;)   core: 빈 줄을 뺀 시작   brace: block의 '{' 자리
Seg = namedtuple('Seg', 'kind a core b brace')

def fail(s, i, msg):
    raise CssError(f'{s.count(chr(10), 0, i) + 1}번째 줄: {msg}')

def step(s, i):
    """i에서 시작하는 덩어리(주석·따옴표·url(…)·역슬래시 글자, 그 밖은 한 글자)의 끝"""
    n, c = len(s), s[i]
    if s.startswith('/*', i):
        j = s.find('*/', i + 2)
        if j < 0: fail(s, i, '주석(/*)이 */로 닫히지 않았습니다')
        return j + 2
    if c in '"\'':
        j = i + 1
        while j < n and s[j] != c:
            if s[j] in '\r\n\f': break
            j += (3 if s.startswith('\r\n', j + 1) else 2) if s[j] == '\\' else 1
        if j >= n or s[j] != c: fail(s, i, f'따옴표({c})가 닫히지 않았습니다')
        return j + 1
    if c == '\\': return min(i + 2, n)
    if s[i:i + 4].lower() == 'url(' and not (i and re.match(r'[\w\\-]', s[i - 1])):
        j = i + 4 + len(re.match(r'\s*', s[i + 4:i + 200]).group())
        if s[j:j + 1] in ('"', "'"): return i + 3                          # 따옴표가 있으면 보통 괄호처럼 읽음
        while j < n and s[j] != ')': j += 2 if s[j] == '\\' else 1
        if j >= n: fail(s, i, 'url( 괄호가 닫히지 않았습니다')
        return j + 1
    return i + 1

def close(s, i):
    """i의 여는 괄호와 짝이 되는 닫는 괄호 다음 자리(CSS처럼 짝이 다른 닫는 괄호는 보통 글자로 봄)"""
    pair, stack, k = {'{': '}', '(': ')', '[': ']'}, [], i
    while k < len(s):
        c = s[k]
        if c in pair: stack.append((pair[c], k)); k += 1
        elif stack and c == stack[-1][0]:
            stack.pop(); k += 1
            if not stack: return k
        else: k = step(s, k)
    fail(s, stack[-1][1], f'괄호 "{s[stack[-1][1]]}"가 닫히지 않았습니다')

def line_end(s, i, comments):
    """같은 줄에 남은 빈칸과 줄바꿈까지(comments면 그 줄에 붙은 설명 주석도)"""
    while True:
        i += len(re.match(r'[ \t]*', s[i:]).group())
        if not (comments and s.startswith('/*', i) and not s.startswith(MARK, i)): break
        i = step(s, i)
    return i + (2 if s.startswith('\r\n', i) else 1 if s[i:i + 1] in ('\n', '\r', '\f') else 0)

def parse(s, i=0, inside=False):
    """s[i:]를 조각으로. inside면 { } 안쪽(선언과 겹친 규칙)을 짝이 되는 }까지"""
    out, n = [], len(s)
    while True:
        a = i
        while i < n and s[i] in ' \t\r\n\f': i += 1
        if i >= n or (inside and s[i] == '}'):
            if i > a: out.append(Seg('space', a, i, i, None))
            return out
        core, brace = i, None
        if s.startswith('/*', i):
            i = line_end(s, step(s, i), False); out.append(Seg('comment', a, core, i, None)); continue
        custom = inside and re.match(r'--(?:[^\s:;{}()/\\]|\\.)*(?:\s|/\*.*?\*/)*:', s[i:], re.S)   # 직접 만든 변수의 값에는 { }도 들어갈 수 있음
        while True:
            if i >= n:
                if not re.sub(r'[\s;]', '', COMMENT.sub('', s[core:])): kind = 'space'; break        # 끝에 남은 ';'는 아무 일도 하지 않음
                fail(s, core, f'"{" ".join(s[core:core + 40].split())}…"가 ;나 }}로 끝나지 않았습니다')
            c = s[i]
            if c == ';' and (inside or s[core] == '@'): i += 1; kind = 'decl' if s[core] != '@' else 'at'; break
            if c == '}':
                if not inside: fail(s, i, '짝이 없는 }가 있습니다')
                kind = 'decl'; break
            if c == '{' and not custom: brace = i; i = close(s, i); kind = 'block'; break
            i = close(s, i) if c in '([{' else step(s, i)
        if kind != 'space' and not (kind == 'decl' and s[i - 1] != ';'): i = line_end(s, i, kind != 'block')
        out.append(Seg(kind, a, core, i, brace))

def bare(t): return COMMENT.sub('', t).strip()
def at_name(s, g): m = re.match(r'@[\w-]+', s[g.core:]); return m.group().lower() if m else ''
def is_root(s, g): return g.kind == 'block' and bare(s[g.core:g.brace]).lower() == ':root'

def knob(s, g):
    """손잡이 선언이면 이름(--t-를 뺀 것), 아니면 None"""
    m = g.kind == 'decl' and re.match(r'--t-([a-z0-9-]+)\s*:', bare(s[g.core:g.b]))
    return m.group(1) if m else None

def important(s, g): return bool(re.search(r'!\s*important\s*;?$', bare(s[g.core:g.b]), re.I))
def is_font(s, g):
    m = FONT_IMPORT.fullmatch(bare(s[g.core:g.b])); return bool(m) and m.group(2) in FONTS.values()

def plain_header(t):
    """명령·템플릿이 쓴 줄만 있는 머리 주석인가"""
    lines = (x.strip().strip('─').strip() for x in re.split(r'[\r\n]+', t.strip()[2:-2]))
    return all(not x or HEADER_LINES.fullmatch(x) for x in lines)


# ── 주인 나누기 ───────────────────────────────────────────────
# head: 경계 줄 위의 조각과 역할 [(역할, 조각)], tail: 경계 줄부터 끝까지(그대로 둠)
#   역할: charset · header · font(명령의 @import) · layer/import/namespace(수강생의 것이지만 위에 있어야 듣는 줄) · root(손잡이가 있는 :root) · comment · mine(수강생의 것)
Theme = namedtuple('Theme', 'text head tail')

def split(s):
    segs = parse(s)
    at = next((i for i, g in enumerate(segs) if g.kind == 'comment' and s.startswith(MARK, g.core)), None)
    if at is None:
        i = 0
        while i < len(s):                                                   # 경계 줄이 다른 규칙 속에 들어가 있으면 어디까지가 내 것인지 알 수 없음
            if s.startswith(MARK, i): fail(s, i, '「▼ 내 규칙」 줄이 다른 규칙 안에 들어가 있습니다. 바로 위 규칙의 }가 빠졌거나 } 뒤에 ;가 붙었는지 보세요')
            i = step(s, i)
    head, phase = [], 0                                                      # phase: 0 처음 · 1 @import · 2 @namespace · 3 규칙(여기부터 @import는 브라우저가 무시)
    for g in segs[:at]:
        kind, name = 'mine', at_name(s, g) if g.kind == 'at' else ''
        if g.kind == 'space': kind = 'space'
        elif g.kind == 'comment':
            first = all(k in ('charset', 'space') for k, _ in head)
            kind = 'header' if first and HEADER.match(s[g.core:g.b]) else 'comment'
        elif name == '@charset' and g.core == 0: kind = 'charset'
        elif name == '@import' and is_font(s, g): kind, phase = 'font', max(phase, 1)
        elif name == '@import' and phase <= 1: kind, phase = 'import', 1
        elif name == '@layer' and phase == 0: kind = 'layer'
        elif name == '@namespace' and phase <= 2: kind, phase = 'namespace', 2
        else:
            phase = 3
            if is_root(s, g):
                inner = parse(s, g.brace + 1, True)
                if any(knob(s, d) in KNOWN for d in inner) or all(d.kind in ('comment', 'space') for d in inner): kind = 'root'
        head.append((kind, g))
    if not any(k == 'import' for k, _ in head): head = [('mine' if k == 'layer' else k, g) for k, g in head]
    return Theme(s, head, '' if at is None else s[segs[at].core:])

def heading(s, g): return g.kind == 'comment' and re.match(r'/\*\s*[①-⑳]', s[g.core:g.b])

def root_mine(s, g, how):
    """손잡이가 있는 :root에서 줄 아래로 옮길 수강생의 것 → (옮길 글, 거기에 든 조각). 변수·속성은 새 :root로 감싸고, 주석뿐이면 주석만
    how: apply(손잡이와 소제목만 빼고 모두) · first(정리할 때 첫 블록 — 변수·속성과 바로 위 주석만) · more(정리할 때 둘째 블록부터 — 손잡이만 빼고 모두)"""
    take, near = [], []                                                      # near: 다음 선언 바로 위에 있는 주석
    for d in parse(s, g.brace + 1, True):
        if d.kind == 'comment' and (how == 'more' or not heading(s, d)): near.append(d); continue
        mine = d.kind not in ('comment', 'space') and knob(s, d) not in KNOWN
        if mine or how != 'first': take += near
        if mine: take.append(d)
        near = []
    if how != 'first': take += near
    memo = [] if how == 'first' else [(m.group(), -1, -1) for m in COMMENT.finditer(s[g.core:g.brace])]     # :root와 { 사이에 적은 주석
    if all(d.kind == 'comment' for d in take): return memo + [piece(s, d) for d in take], take
    nl = newline(s); body = trim(join([piece(s, d) for d in take], nl), nl)
    if body[0] not in ' \t': body = '  ' + body
    return memo + [(f':root {{{nl}{body}}}{nl}', g.a, g.b)], take


# ── 다시 쓰기 ─────────────────────────────────────────────────
def newline(s):
    m = re.search(r'\r\n|\n', s); return m.group() if m else '\n'

def join(parts, nl):
    """원문에서 붙어 있던 조각은 그대로, 떨어져 있던 조각은 줄을 바꿔 이음"""
    out, end = '', None
    for t, a, b in parts:
        if out and a != end and out[-1] not in '\r\n': out += nl
        out += t; end = b
    return out

def trim(t, nl): return re.sub(r'\A(?:[ \t]*(?:\r\n|[\r\n\f]))+', '', t).rstrip() + nl   # 앞뒤 빈 줄만 정리(들여쓰기는 둠)

def with_mine(top, mine, tail, nl):
    """위쪽(테마) + 경계 줄 + 이번에 옮긴 것 + 원래 아래 있던 것"""
    top = top.rstrip() + nl if top.strip() else ''
    e = step(tail, 0) if tail else 0
    if not mine and not tail[e:].strip(): return top                         # 직접 쓴 것이 없으면 경계 줄도 두지 않음
    if mine: tail = (tail[:e] or MARK_LINE) + nl + trim(join(mine, nl), nl) + re.sub(r'\A[ \t]*(?:\r\n|[\r\n\f])', '', tail[e:])
    return top + (nl if top else '') + tail

def groups(t):
    """주석을 바로 다음 조각에 붙여 [(역할, 다음 조각, [주석…])]. 뒤에 아무것도 없는 주석은 역할이 end"""
    out, near = [], []
    for k, g in t.head:
        if k == 'space': continue
        if k == 'comment': near.append(g)
        else: out.append((k, g, near)); near = []
    return out + ([('end', None, near)] if near else [])

def piece(s, g): return (s[g.a:g.b], g.a, g.b)

def apply_theme(new, old):
    """old의 테마를 new로 바꾼 글과 알릴 것"""
    s, nl, notes = old.text, newline(old.text), []
    layers, imports, mine, gone = [], [], [], []
    for k, g, near in groups(old):
        near = [piece(s, c) for c in near]
        if k in ('layer', 'import', 'namespace'): (layers if k == 'layer' else imports).extend(near + [piece(s, g)]); continue
        if k == 'header' and not plain_header(s[g.core:g.b]):
            mine.append(piece(s, g)); notes.append('예전 테마 머리 주석에 직접 적은 줄이 있어 「▼ 내 규칙」 아래에 남겨 두었습니다')
        mine += near
        if k == 'mine': mine.append(piece(s, g))
        if k == 'font': gone.append(s[g.core:g.b])
        if k == 'root':
            mine += root_mine(s, g, 'apply')[0]
            gone += [s[d.core:d.b] for d in parse(s, g.brace + 1, True) if knob(s, d) in KNOWN or heading(s, d)]
    # 수강생의 @layer는 머리 주석 다음, @import는 글꼴 @import 다음(둘 다 :root보다 앞이어야 브라우저가 읽음)
    p = max([g.b for k, g in new.head if k == 'header'] or [0]); q = max([g.b for k, g in new.head if k == 'font'] or [p])
    head, fonts, rest = (x.replace('\n', nl) for x in (new.text[:p], new.text[p:q], new.text[q:]))
    own = lambda x: trim(join(x, nl), nl) if x else ''
    top = head + own(layers) + fonts + own(imports) + (nl if imports and rest[:1] not in '\r\n' else '') + rest
    charset = next((s[g.a:g.b] for k, g in old.head if k == 'charset'), '')
    if charset and charset[-1] not in '\r\n': charset += nl
    return charset + with_mine(top, mine, old.tail, nl), notes + gone_memo(gone, new.text)

def gone_memo(gone, new=''):
    """지운 손잡이·글꼴 줄에 붙어 있던 설명 가운데 템플릿 것이 아닌 것 → 알릴 문장(수강생의 메모였을 수 있음)"""
    try: new += read(os.path.join(HERE, 'theme-template.css'))[0]
    except (OSError, CssError): pass
    known = set(COMMENT.findall(new))
    memo = [' '.join(c[2:-2].split()) for x in gone for c in COMMENT.findall(x) if c not in known]
    return [f'손잡이·글꼴 줄에 붙어 있던 설명 {len(memo)}개는 예전 값과 함께 지웠습니다: ' + ' / '.join(memo)] if memo else []

def one_root(s, g, taken, more, nl):
    """손잡이 :root 하나로 — 수강생의 것(taken)을 빼고 다른 블록의 손잡이(more)를 더함. 같은 손잡이가 여러 번이면 브라우저가 쓰는 값만 남김 → (글, 뺀 줄)"""
    inner = parse(s, g.brace + 1, True)
    knobs, win = [d for d in inner if knob(s, d) in KNOWN] + more, {}
    for d in knobs:
        k = knob(s, d)
        if k not in win or important(s, d) or not important(s, win[k]): win[k] = d
    lost = [d for d in knobs if win[knob(s, d)] != d]
    if not (taken or more or lost): return s[g.a:g.b], []
    keep = [d for d in inner if d not in taken and d not in lost and d.kind != 'space']
    body = join([piece(s, d) for d in keep], nl).rstrip()
    ended = lambda d: bare(s[d.core:d.b]).endswith(';')
    if keep and keep[-1].kind == 'decl' and not ended(keep[-1]): body += ';'
    for d in more:
        if d not in lost: body += f'{nl}  {s[d.core:d.b].rstrip()}{"" if ended(d) else ";"}'
    end = nl if '\n' in body else ' '
    return f'{s[g.a:g.brace + 1]}{body}{end}}}{nl}', [s[d.core:d.b] for d in lost]

def tidy(old):
    """손잡이 값은 그대로 두고 수강생의 것만 경계 줄 아래로"""
    s, nl = old.text, newline(old.text)
    top, mine, late, more, lost = [], [], [], [], []                            # late: 규칙 뒤에 있어 듣지 않던 글꼴 @import · more: 둘째 :root부터의 손잡이
    root = taken = spot = None                                               # spot: late를 넣을 자리
    for k, g, near in groups(old):
        near = [piece(s, c) for c in near]
        if k in ('namespace', 'root') and spot is None: spot = len(top)
        if k == 'end': mine += near
        elif k == 'mine': mine += near + [piece(s, g)]
        elif k == 'font' and (root or mine): mine += near; late.append(piece(s, g))
        elif k == 'root' and root:
            mine += near + root_mine(s, g, 'more')[0]
            more += [d for d in parse(s, g.brace + 1, True) if knob(s, d) in KNOWN]
        else:
            if k == 'root': root = g; own, taken = root_mine(s, g, 'first'); mine += own
            top += near + [piece(s, g)]
    if root:
        text, lost = one_root(s, root, taken, more, nl)
        top = [(text, a, b) if a == root.a else (t, a, b) for t, a, b in top]
    if not mine and not late and join(top, nl).strip() == s[:len(s) - len(old.tail)].strip(): return s, []
    spot = len(top) if spot is None else spot
    return with_mine(join(top[:spot] + late + top[spot:], nl), mine, old.tail, nl), gone_memo(lost)


# ── 알릴 것(check-theme.py도 씀) ───────────────────────────────
GROUPS = ('@media', '@supports', '@layer', '@container', '@scope', '@starting-style', '@document', '@-moz-document')

def my_rules(s):
    """수강생 쪽 글에서 (규칙 수, 손잡이를 정하는 곳 {이름: [자리…]}, 모르는 --t- 변수 이름)"""
    count, over, odd = 0, {}, []
    def walk(segs, where, nested):
        nonlocal count
        for g in segs:
            k = knob(s, g)
            if k in KNOWN: over.setdefault(k, []).append(where)
            elif k and k not in odd: odd.append(k)
            if g.kind != 'block': continue
            sel = ' '.join(bare(s[g.core:g.brace]).split()); at = at_name(s, g)
            if not nested and at not in GROUPS: count += 1
            if at and at not in GROUPS: continue
            walk(parse(s, g.brace + 1, True), f'{where} {sel}'.strip(), nested or not at)
    walk(parse(s), '', False)
    return count, over, odd

def describe(t):
    """지금 파일에서 수강생의 것 → 알릴 문장들"""
    out = []
    count, over, odd = my_rules(t.tail)
    imports = sum(k == 'import' for k, _ in t.head)
    if count: out.append(f'직접 쓴 규칙 {count}개를 「▼ 내 규칙」 줄 아래에 그대로 두었습니다. 예전 색을 직접 적은 규칙은 새 테마와 안 어울릴 수 있습니다')
    if imports: out.append(f'직접 넣은 @import {imports}개를 파일 위쪽에 그대로 두었습니다')
    # @import는 앞에 주석·@charset·다른 @import(첫 @import 전에는 @layer 이름;도)만 있을 때 읽힘
    blocked = any(k in ('root', 'mine', 'namespace') for k, _ in t.head)
    imported, dead = any(k in ('font', 'import') for k, _ in t.head), 0
    for g in parse(t.tail or ''):
        name = at_name(t.tail, g) if g.kind == 'at' else ''
        if name == '@import':
            dead += blocked
            imported = True
        elif g.kind not in ('comment', 'space') and name != '@charset' and (name != '@layer' or imported): blocked = True
    if dead: out.append(f'「▼ 내 규칙」 아래의 @import {dead}개는 브라우저가 읽지 않습니다(@import는 규칙보다 앞에 있어야 함). 쓰려면 :root 위로 옮기세요')
    if over:
        by = {}
        for k, places in over.items():
            for w in dict.fromkeys(places): by.setdefault(w, []).append('--t-' + k)
        out.append('「▼ 내 규칙」 아래에서 정한 손잡이가 테마 값 대신 쓰입니다. 바꾸지 않았으니 지울지 수강생에게 물어보세요: '
                   + ' / '.join(f'{w} → {", ".join(k)}' for w, k in by.items()))
    if odd: out.append(f'「▼ 내 규칙」 아래에 손잡이 표(rules.md §1)에 없는 --t- 이름이 있습니다: {", ".join("--t-" + k for k in odd)}. 직접 만든 변수면 그대로 두고, 손잡이를 잘못 적은 것이면 고칩니다')
    return out


# ── 파일 ──────────────────────────────────────────────────────
def read(path):
    """(글, BOM 있음). 줄 끝은 파일에 있는 그대로"""
    with open(path, 'rb') as f: raw = f.read()
    try: s = raw.decode('utf-8-sig')
    except UnicodeDecodeError: s = None
    if s is None or '\0' in s:
        raise CssError('UTF-8이 아닙니다. 편집기에서 "UTF-8"로 다시 저장해 주세요(메모장: 다른 이름으로 저장 → 인코딩 UTF-8)')
    return s, raw.startswith(b'\xef\xbb\xbf')

def write(path, data):
    """옆에 다 쓴 뒤 바꿔 끼움(쓰다 멈춰도 원래 파일이 반쪽이 되지 않게)"""
    path = os.path.realpath(path); folder = os.path.dirname(path); os.makedirs(folder, exist_ok=True)
    mode = os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o644
    fd, tmp = tempfile.mkstemp(dir=folder, prefix='.theme-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as f: f.write(data)
        os.chmod(tmp, mode); os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp); raise

def load_new(path):
    """새 테마 파일 — 손잡이와 글꼴만 있어야 함"""
    s = re.sub(r'\r\n?', '\n', read(path)[0]).rstrip() + '\n'                # 줄 끝은 받는 파일에 맞추므로 여기서는 하나로
    t = split(s); bad = []
    roots = [g for k, g in t.head if k == 'root']
    bad += ['「▼ 내 규칙」 줄'] if t.tail else []
    bad += [' '.join(s[g.core:g.b].split())[:60] for k, g in t.head if k in ('mine', 'import', 'namespace', 'layer', 'charset')]
    bad += [' '.join(s[d.core:d.b].split())[:60] for g in roots for d in parse(s, g.brace + 1, True) if d.kind not in ('comment', 'space') and knob(s, d) not in KNOWN]
    if len(roots) > 1: bad.append(':root 블록 둘 이상')
    if bad: raise CssError('새 테마에는 rules.md §1 표의 손잡이(:root 하나)와 §2-8 표의 글꼴 @import만 둡니다: ' + ' / '.join(bad))
    return t

def main(argv):
    flags = [a for a in argv if a.startswith('--')]; files = [a for a in argv if not a.startswith('--')]
    if len(flags) + len(files) != 2 or len(flags) > 1 or not set(flags) <= {'--reset', '--tidy'}:
        print(__doc__); return 2
    path = where = files[-1]
    new = os.path.join(HERE, 'theme-default.css') if flags == ['--reset'] else files[0] if not flags else None
    try:
        if new:
            if os.path.exists(path) and os.path.exists(new) and os.path.samefile(new, path): raise CssError('새 테마를 다른 파일에 쓴 뒤 그 파일을 넘겨 주세요')
            where = new; new = load_new(new)
        where = path
        raw, bom = read(path) if os.path.exists(path) else ('', False)
        if flags == ['--tidy'] and not raw: print(f'{path}가 없거나 비어 있어 나눌 것이 없습니다'); return 0
        old = split(raw)
        text, notes = apply_theme(new, old) if new else tidy(old)
        result = split(text)                                                 # 쓰기 전에 다시 읽어 봄(읽히지 않으면 쓰지 않음)
        changed = text != raw
        if changed: write(path, (b'\xef\xbb\xbf' if bom else b'') + text.encode('utf-8'))
    except CssError as e: print(f'[멈춤] {where} — {e}\n파일은 바꾸지 않았습니다'); return 2
    except OSError as e: print(f'[멈춤] {where}을(를) 읽거나 쓰지 못했습니다: {e}\n파일은 바꾸지 않았습니다'); return 2
    done = {'--reset': '기본 테마로 되돌렸습니다', '--tidy': '손잡이와 직접 쓴 규칙을 나누었습니다(손잡이 값은 그대로)'}.get(flags[0] if flags else '', '새 테마를 썼습니다')
    print(f'{path}: {done if changed else "바뀐 것이 없습니다"}')
    for x in notes + describe(result): print(f'[참고] {x}')
    return 0

if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):                                  # Windows 콘솔(CP949)에서도 한글·기호가 그대로 나오게
        if hasattr(stream, 'reconfigure'): stream.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
