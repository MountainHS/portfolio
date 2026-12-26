# -*- coding: utf-8 -*-
"""theme/theme.css 점검 — /portfolio-theme가 쓴 테마가 규칙(rules.md §3·§4)을 지키는지 봅니다.

  python .claude/skills/portfolio-theme/check-theme.py theme/theme.css      (Windows에서 python이 없으면 py)

- 「▼ 내 규칙」 줄 위(명령이 쓰는 곳: 영문 글꼴 @import와 :root 손잡이 --t-*)만 점검합니다. 줄 아래의 규칙과 수강생이 넣은 @import는 [참고]로 알리기만 합니다.
- 줄이 없는데 직접 쓴 규칙이 있으면 지우지 않고 write-theme.py --tidy로 먼저 나누게 합니다.
- 글자·선의 바탕 대비, 값 형식, 글꼴 주소(jsdelivr @fontsource, 버전 고정, 허용 목록)를 확인합니다.
- 문제가 있으면 [고칠 것]으로 알리고 종료 코드 1. [참고]는 통과지만 살펴볼 것.
- 손잡이가 하나도 없으면(기본 테마) 그대로 통과합니다.
"""
import importlib.util, os, re, sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# 손잡이·글꼴 목록과 파일 읽기는 write-theme.py와 같은 것을 씁니다(무엇이 테마이고 무엇이 수강생의 규칙인지 두 스크립트가 늘 똑같이 보게)
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location('write_theme', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'write-theme.py'))
W = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(W)
FONTS, COLOR_KEYS, OPTIONAL_COLORS, KNOWN = W.FONTS, W.COLOR_KEYS, W.OPTIONAL_COLORS, W.KNOWN
TIDY = 'python .claude/skills/portfolio-theme/write-theme.py --tidy theme/theme.css'
DEFAULT = {'bg': '#0A0A0D', 'surface': '#131318', 'ink': '#F4F4F6', 'body': '#BDBDC7', 'muted': '#9A9AA6', 'line': '#24242C', 'line-2': '#3D3D48'}

def rgb(h): return [int(h[i:i + 2], 16) for i in (1, 3, 5)]
def lum(c):
    f = lambda v: (v / 255) / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])
def contrast(a, b):
    x, y = lum(rgb(a)), lum(rgb(b))
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)
def mixhex(a, b, t):   # a를 (1-t), b를 t 비율로(CSS color-mix(in srgb, a (1-t), b)와 같음)
    A, B = rgb(a), rgb(b)
    return '#' + ''.join(f'{round(A[i] + (B[i] - A[i]) * t):02X}' for i in range(3))

def main(path):
    try:
        theme = W.split(W.read(path)[0])
    except OSError as e:
        print(f'[고칠 것] 파일을 읽지 못했습니다: {e}'); return 1
    except W.CssError as e:
        print(f'[고칠 것] {path} — {e}'); return 1
    src, errs, notes = theme.text, [], W.describe(theme)
    text = lambda g: ' '.join(W.bare(src[g.core:g.b]).split())

    imports, T, mixed, broken, seen_root = [], {}, [], [], False
    roots = [g for k, g in theme.head if k == 'root']
    for k, g in theme.head:
        if k == 'font':
            imports.append(W.FONT_IMPORT.fullmatch(W.bare(src[g.core:g.b])).group(0).split('(')[1].split(')')[0].strip(' "\''))
            if seen_root: errs.append('글꼴 @import는 :root보다 앞(파일 맨 위)에 둡니다 — 뒤에 있으면 브라우저가 무시해 글꼴이 들어오지 않습니다')
        elif k == 'mine': mixed.append(text(g)); seen_root = True
        elif k == 'root':
            seen_root = True
            for d in W.parse(src, g.brace + 1, True):
                if d.kind in ('comment', 'space'): continue
                name, decl = W.knob(src, d), text(d).rstrip(';').strip()
                if name in KNOWN: T[name] = decl.split(':', 1)[1].strip()
                elif name: errs.append(f'모르는 손잡이 --t-{name} (rules.md §1 표에 있는 것만 — 잘못 적은 이름이면 고치고, 수강생이 만든 변수면 --tidy로 나눕니다)')
                elif d.kind == 'decl' and decl and ':' not in decl: broken.append(decl[:40])
                elif decl: mixed.append(decl)
    if mixed:
        errs.append(f'직접 쓴 규칙이 손잡이와 섞여 있습니다({len(mixed)}곳: "{mixed[0][:60]}"…) — 지우지 말고 먼저 나눕니다: {TIDY}')
    elif len(roots) > 1:
        errs.append(f'손잡이를 적은 :root 블록이 {len(roots)}개입니다 — 하나로 모읍니다: {TIDY}')
    if broken:
        errs.append(f'읽을 수 없는 줄이 있습니다("이름: 값;" 꼴이 아님): {" / ".join(broken)}')
    if any(re.search(r'url\(', v, re.I) for v in T.values()):
        errs.append('손잡이 값에 url(…)을 쓰지 않습니다(그림 파일·외부 주소 금지)')

    if not T and not imports:
        if not errs:
            print('손잡이가 없습니다 — 기본 테마(어두운 바탕)를 씁니다. 통과')
        else:
            print(f'테마 점검: {path}')                                # 손잡이는 없는데 다른 문제가 있음 → 통과시키지 않음
        for e in errs: print(f'[고칠 것] {e}')
        for n in notes: print(f'[참고] {n}')
        if errs: print(f'고칠 것 {len(errs)}개')
        return 1 if errs else 0

    # 형식
    for k in COLOR_KEYS:
        if k not in T: errs.append(f'--t-{k}가 없습니다(필수 색 손잡이: {", ".join("--t-" + c for c in COLOR_KEYS)})')
    for k in COLOR_KEYS + OPTIONAL_COLORS:
        if k in T and not re.fullmatch(r'#[0-9A-Fa-f]{6}', T[k]):
            errs.append(f'--t-{k}: {T[k]} → #RRGGBB 꼴로 씁니다(강조색 계산이 이 꼴만 읽음)')
    C = {k: T.get(k, DEFAULT.get(k)) for k in COLOR_KEYS}
    ok_hex = all(C[k] and re.fullmatch(r'#[0-9A-Fa-f]{6}', C[k]) for k in COLOR_KEYS)

    if 'scheme' in T and T['scheme'] not in ('dark', 'light'):
        errs.append(f'--t-scheme: {T["scheme"]} → dark 또는 light')
    for k, lo, hi in (('radius', 0, 32), ('pill', 0, 999)):
        if k in T:
            m = re.fullmatch(r'(\d+(?:\.\d+)?)px|0', T[k])
            if not m: errs.append(f'--t-{k}: {T[k]} → px 값(예: 20px)')
            elif not (lo <= float(m.group(1) or 0) <= hi): errs.append(f'--t-{k}: {T[k]} → {lo}~{hi}px')
    for k in ('glow', 'mark'):
        if k in T:
            try:
                if not 0 <= float(T[k]) <= 1: raise ValueError
            except ValueError:
                errs.append(f'--t-{k}: {T[k]} → 0~1 사이 숫자')
    if 'shadow' in T and not re.fullmatch(r'(rgb|rgba|hsl|hsla)\([^()]*\)|#[0-9A-Fa-f]{6,8}|transparent', T['shadow']):
        errs.append(f'--t-shadow: {T["shadow"]} → 색 하나(예: rgb(0 0 0 / .8))')
    for k in ('grad', 'badge'):
        if k in T and not re.fullmatch(r'(linear|radial)-gradient\(.*\)|var\(--accent[a-z0-9-]*\)', T[k]):
            errs.append(f'--t-{k}: 그러데이션(linear-gradient(…)) 또는 var(--accent-fill) 같은 강조색 토큰만')

    # 글꼴
    disp = T.get('display', "'Montserrat'").split(',')[0].strip().strip('\'"')
    if disp not in FONTS:
        errs.append(f'--t-display: {disp} → 허용 목록의 글꼴만({", ".join(FONTS)}) — rules.md §2-8')
    pkg = FONTS.get(disp)
    for u in imports:
        m = re.search(r'/@fontsource/([a-z0-9-]+)@', u)
        if m.group(1) != pkg: errs.append(f'@import {m.group(1)}가 --t-display({disp})와 다릅니다')
    if pkg:
        got = {w for u in imports if f'/{pkg}@' in u for w in re.findall(r'/latin-(\d+)\.css$', u)}
        if got != {'700', '800'}: errs.append(f'{disp}: latin-700.css·latin-800.css 두 줄을 https://cdn.jsdelivr.net/npm/@fontsource/{pkg}@<버전 5.3.0처럼 끝까지>/latin-700.css 꼴로 @import 합니다(지금: {", ".join(sorted(got)) or "없음"})')
    elif imports and disp in FONTS:
        errs.append(f'{disp}는 페이지가 이미 싣습니다 — @import를 지웁니다')

    # 대비
    rows = []
    def need(fg, bg, lo, label, hard=True):
        if not ok_hex: return
        r = contrast(C[fg] if fg in C else fg, C[bg] if bg in C else bg)
        fine = r >= lo
        rows.append(f'  {"✓" if fine else ("✗" if hard else "△")} {label:<26} {r:5.2f} : 1  (기준 {lo})')
        if not fine: (errs if hard else notes).append(f'{label} 대비 {r:.2f} < {lo}')
    if ok_hex:
        need('ink', 'bg', 12, '제목 글자 / 바탕'); need('ink', 'surface', 10, '제목 글자 / 카드')
        need('body', 'bg', 7, '본문 글자 / 바탕'); need('body', 'surface', 7, '본문 글자 / 카드')
        need('muted', 'bg', 4.5, '보조 글자 / 바탕'); need('muted', 'surface', 4.5, '보조 글자 / 카드')
        faint = T.get('faint', '')
        if not re.fullmatch(r'#[0-9A-Fa-f]{6}', faint): faint = mixhex(C['muted'], C['bg'], 0.15)   # 꼴이 틀린 값은 위에서 이미 [고칠 것]
        C['faint'] = faint; need('faint', 'bg', 3, '흐린 글자 / 바탕', hard=False)
        need('line', 'bg', 1.15, '구분선 / 바탕', hard=False); need('line-2', 'bg', 1.5, '알약 테두리 / 바탕', hard=False)
        need('surface', 'bg', 1.04, '카드 / 바탕(구분)', hard=False)
        chip = mixhex(C['bg'], C['ink'], 0.22); C['chip'] = chip; need('ink', 'chip', 4.5, '라벨 칩 글자 / 칩')
        dark = contrast(C['bg'], '#FFFFFF') >= contrast(C['bg'], '#000000')
        sch = T.get('scheme', 'dark')
        if sch != ('dark' if dark else 'light'):
            errs.append(f'--t-scheme: {sch} — 바탕 {C["bg"]}은 {"어두우므로 dark" if dark else "밝으므로 light"}')
        if 'code-bg' in T and re.fullmatch(r'#[0-9A-Fa-f]{6}', T['code-bg']):
            r = contrast(T['code-bg'], '#E6E8F5')
            rows.append(f'  {"✓" if r >= 7 else "✗"} {"코드 글자 / 코드 판":<26} {r:5.2f} : 1  (기준 7, 코드 판은 늘 어둡게)')
            if r < 7: errs.append('--t-code-bg는 어두운 색(코드 강조색 github-dark가 어두운 판 기준)')
        if 'diagram' in T and re.fullmatch(r'#[0-9A-Fa-f]{6}', T['diagram']):
            r = contrast(T['diagram'], '#333333')
            rows.append(f'  {"✓" if r >= 7 else "✗"} {"다이어그램 글자 / 판":<26} {r:5.2f} : 1  (기준 7, 다이어그램 판은 늘 밝게)')
            if r < 7: errs.append('--t-diagram은 밝은 색(학생 문서의 mermaid 테마가 밝은 판 기준)')
        elif not dark:
            notes.append('밝은 바탕인데 --t-diagram이 없습니다 — 다이어그램 판이 기본 회청색(#F4F5FA)입니다. 카드 색과 같게 두면 바탕과 어울립니다(rules.md §2-10)')
        if 'accent' in T and not ('accent-2' in T and 'accent-3' in T) and T.get('grad', '').count('accent-2') == 0:
            notes.append('강조가 한 색(라벨 단색)인데 --t-accent-2·-3이 없습니다 — 지우면 짝 색이 선 끝·진행 막대에 보입니다. 강조색과 같은 값으로(rules.md §2-6)')
        if not dark and 'shadow' not in T:
            notes.append('밝은 바탕인데 --t-shadow가 없습니다 — 기본(rgb(0 0 0 / .8))은 밝은 바탕에서 너무 진합니다. rgb(20 22 30 / .16) 정도')

    print(f'테마 점검: {path}')
    if rows:
        print('대비(바탕 기준, ✓ 통과 · ✗ 고칠 것 · △ 참고)'); print('\n'.join(rows))
    for e in errs: print(f'[고칠 것] {e}')
    for n in notes: print(f'[참고] {n}')
    print('통과' if not errs else f'고칠 것 {len(errs)}개')
    return 1 if errs else 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'theme/theme.css'))
