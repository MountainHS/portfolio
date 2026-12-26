#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""장면 고치기 적용 스크립트 — /portfolio-edit·/portfolio-build가 실행합니다(수강생이 직접 실행하지 않아도 됩니다).

src/<폴더>/deck-edits.json(장면 고치기 파일: 고정한 장면 pin + 숨긴 장면 hide + 고른 배치 arrange)을
data/projects/<폴더>.json의 슬라이드(deck)에 반영합니다. 형식과 규칙은 schema.md 「장면 고치기 파일」.
  - 빌드가 만든 장면 목록은 deck.base에 보관합니다 → 되돌리기·다시 적용해도 결과가 같습니다(멱등).
  - 글을 만들지 않습니다. 고친 장면의 원문 그대로(verbatim: true) 글 조각이 원문 그 절에 정말 있는지 검사만 합니다.
  - 원문 블록(그림·코드·표) 지문은 미리 대조해 [권장]으로 알리지만, 최종 판정은 미리보기 감사(visual-*)입니다.
  - data JSON은 deck 값만 바꿔 끼웁니다(나머지 글자·줄 끝·BOM은 그대로).
  - Python 3.8 이상, 표준 라이브러리만.

사용(레포 루트에서, Windows에서 python이 없으면 py):
  python .claude/skills/portfolio-build/deck-edits.py apply <폴더>… | --all     반영
  python .claude/skills/portfolio-build/deck-edits.py check <폴더>… | --all     반영하지 않고 결과만
  python .claude/skills/portfolio-build/deck-edits.py show <폴더> <장면>        장면 JSON(지금 · 빌드 원래)
  python .claude/skills/portfolio-build/deck-edits.py pin <폴더> <장면> [--as <새 key>]
                                    장면을 고치기 파일에 고정. --as = 나누기(원래 장면도 고정하고 복제본을 바로 뒤 새 장면으로, 두 항목은 한 묶음)
  python .claude/skills/portfolio-build/deck-edits.py add <폴더> <새 key> --after <장면>
                                    빈 새 장면(그 장면 바로 뒤, 같은 장). 필드는 직접 채움
  python .claude/skills/portfolio-build/deck-edits.py hide <폴더> <장면> [--into <남길 장면>]
                                    장면 숨기기. --into = 합치기(남길 장면도 고정, 두 항목은 한 묶음)
  python .claude/skills/portfolio-build/deck-edits.py arrange <폴더> <장면> [--place left|right|top|bottom] [--ratio small|medium|large] [--visuals row|col]
                                    시각 자료의 자리·폭·놓는 방향 고르기(장면을 고정하지 않음). 이미 고른 칸은 남고 적은 칸만 바뀜. --auto = 자동으로
  python .claude/skills/portfolio-build/deck-edits.py undo <폴더> <장면> | --all
                                    고친 것과 고른 배치 지우기(되돌리기). 나누기·합치기 묶음은 함께 지움
<장면>에는 key, d-<key>, #s=d-<key>, 나뉜 장면 주소(d-<key>-2·d-<key>-t1)를 모두 쓸 수 있습니다.
pin·add·hide·arrange·undo는 고치기 파일만 바꿉니다. 그다음 apply를 실행해야 data에 반영됩니다.
"""
import argparse
import copy
import difflib
import hashlib
import html
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[3]
EDITS = 'deck-edits.json'
VERSION = 1
KEY_RE = re.compile(r'^[a-z][a-z0-9-]{1,31}$')
LAYOUTS = ('overview', 'visual', 'code', 'full', 'screens', 'problem')
TABS = ('개요', '구조', '흐름', '구현', '선택', '문제 해결', '결과', '')
KINDS = ('mermaid', 'code', 'table', 'image', 'html')   # [포크] html = 프로젝트 문서 ```html + <!-- deck-only --> 슬라이드 전용 그림
SLIDE_FIELDS = ('key', 'chapter', 'layout', 'presentation', 'panels', 'tab', 'title', 'lead', 'keywords', 'sectionPath', 'points', 'visuals', 'codeEvidence', 'footnote')   # [포크] footnote = 장면 각주(글 조각)
PRESENTATIONS = ('steps', 'stack', 'comparison', 'columns', 'pair', 'cycle', 'side-notes', 'stage-table', 'paired', 'visual-notes', 'feature-rows', 'phase-timeline', 'visual-pair-table', 'result-rows', 'flow-table')
NO_POINT_PRESENTATIONS = ('pair', 'comparison', 'visual-pair-table')     # [포크] 렌더러(project-deck.js)가 points를 출력하지 않는 배치
# 고른 배치: place = 시각 자료가 놓이는 쪽, ratio = 시각 자료의 폭(place가 left·right일 때만), visuals = 시각 자료끼리 나란히·쌓기
ARRANGE = {'place': ('left', 'right', 'top', 'bottom'), 'ratio': ('small', 'medium', 'large'), 'visuals': ('row', 'col')}
KNOWN = {                                                          # 자리마다 쓸 수 있는 칸. 여기에 없는 칸은 [권장]으로 알림(조용히 버리지 않음)
    'top': ('schemaVersion', 'pin', 'hide', 'arrange', 'portfolio', 'chapterOptions', 'retro', 'editModePortfolio', 'deckText'),
    'pin': SLIDE_FIELDS + ('after', 'from', 'group', 'edited'),
    'hide': ('key', 'from', 'group', 'into'),
    'arrange': ('key', 'from') + tuple(ARRANGE),
    'point': ('label', 'text', 'verbatim', 'lines'),
    'visual': ('kind', 'n', 'fp', 'lines', 'src', 'w', 'h', 'caption', 'sectionPath', 'view'),
    'piece': ('text', 'verbatim'),
}
ALIAS = {'arrange': 'place·ratio·visuals', 'place': 'place', 'ratio': 'ratio', 'direction': 'place', 'position': 'place', 'side': 'place', 'align': 'place',
         'width': 'ratio', 'size': 'ratio', 'scale': 'ratio'}      # 배치를 뜻하는 말 → arrange 목록의 칸
KIND_KO = {'mermaid': '다이어그램', 'code': '코드', 'table': '표', 'image': '그림', 'html': 'HTML 그림'}

for _s in (sys.stdout, sys.stderr):                                # Claude가 읽는 파이프는 UTF-8로(한글 깨짐 방지)
    if not _s.isatty():
        try:
            _s.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError):
            pass


def key_ok(k):
    return isinstance(k, str) and bool(KEY_RE.match(k)) and not re.match(r'^s-\d+$', k)


def norm_title(t):                                                # PF.normTitle과 같음
    return re.sub(r'\s+', ' ', re.sub(r'[`*_~]', '', str(t or ''))).strip()


def norm_text(s):                                                 # /portfolio-build §4 verbatim 검사와 같은 정규화
    return re.sub(r'\s+', ' ', re.sub(r'[*_`]', '', str(s or ''))).strip()


def squash(s):                                                    # md-blocks.js squash
    return re.sub(r'\s+', ' ', str(s or '')).strip()


def cut60(s):                                                     # 코드·다이어그램 지문: 60자로 자르고 끝에 걸린 빈칸을 뗌(md-blocks.js cut60)
    return squash(s)[:60].rstrip()


def norm_src(s):                                                  # md-blocks.js normSrc
    s = unquote(str(s or '').strip())
    return s[2:] if s.startswith('./') else s


# ── 프로젝트 문서 md: 제목·절 범위·원문 블록(marked 12 + md-blocks.js와 같은 판정을 목표로 한 근사) ──
FENCE_OPEN = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')
ATX = re.compile(r'^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$')
SETEXT = re.compile(r'^ {0,3}(=+|-+)[ \t]*$')
CONTAINER = re.compile(r'^ {0,3}(>[ \t]?|(?:[-*+]|\d{1,9}[.)])(?:[ \t]+|$))')
BLOCK_TAGS = ('address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|'
              'fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li|link|main|menu|'
              'menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|title|tr|track|ul')
HTML_RAW = re.compile(r'^ {0,3}<(script|pre|style|textarea)(\s|>|$)', re.I)
HTML_COMMENT = re.compile(r'^ {0,3}<!--')
HTML_BLOCK = re.compile(r'^ {0,3}</?(%s)(\s|/?>|$)' % BLOCK_TAGS, re.I)
HTML_TAG_LINE = re.compile(r'^ {0,3}(<[A-Za-z][A-Za-z0-9-]*(\s+[A-Za-z_:][\w.:-]*(\s*=\s*("[^"]*"|\'[^\']*\'|[^\s"\'=<>`]+))?)*\s*/?>'
                           r'|</[A-Za-z][A-Za-z0-9-]*\s*>)\s*$')
TABLE_DELIM = re.compile(r'^ {0,3}\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$')


def inline_text(raw):
    """md 인라인 → 화면 글자(textContent에 가깝게): 코드 내용 유지, HTML 태그·그림 제거, 링크는 글자, 이스케이프·엔티티 풀기"""
    codes = []

    def keep(m):
        c = m.group(2)
        if len(c) > 1 and c[0] == ' ' and c[-1] == ' ' and c.strip():
            c = c[1:-1]
        codes.append(c)
        return '\x00%d\x00' % (len(codes) - 1)
    t = re.sub(r'(`+)(.+?)\1(?!`)', keep, raw or '')
    t = re.sub(r'<!--.*?-->', '', t)
    t = re.sub(r'<((?:https?|mailto):[^>\s]+)>', r'\1', t)          # 자동 링크 → 주소 글자
    t = re.sub(r'</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>', '', t)   # 진짜 HTML 태그만
    t = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', t)                      # 그림은 글자가 없음
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', t)
    t = re.sub(r'\\([!-/:-@\[-`{-~])', r'\1', t)
    t = re.sub(r'\x00(\d+)\x00', lambda m: codes[int(m.group(1))], t)
    return html.unescape(t).strip()


def unemph(t):                                                   # 굵게·기울임·취소선 기호(화면 글자에는 없음). 낱말 안 _는 그대로
    t = re.sub(r'(\*\*|__)(?=\S)(.+?)(?<=\S)\1', r'\2', t)
    t = re.sub(r'(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])', r'\1', t)
    t = re.sub(r'(?<!\w)_(?=\S)(.+?)(?<=\S)_(?!\w)', r'\1', t)
    return re.sub(r'~~(.+?)~~', r'\1', t)


def table_cells(line):
    t = line.strip().replace('\\|', '\x01')
    if t.startswith('|'):
        t = t[1:]
    if t.endswith('|'):
        t = t[:-1]
    return [squash(unemph(inline_text(c.replace('\x01', '|')))) for c in t.split('|')]


class Doc:
    def __init__(self, text):
        L = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
        self.lines = L
        self.heads = []        # {level, text, line, raw, parents}
        self.blocks = []       # {kind, line, fp}  — mermaid·code(펜스), table(GFM 표)
        stack = []
        para = []              # 지금 단락의 줄 번호(setext 제목 후보)
        fence = None
        fstart, finfo, fbody = 0, '', []
        html_end = None        # None | 'blank' | 정규식

        def add_head(level, raw, start):
            node = {'level': level, 'text': inline_text(raw), 'line': start, 'raw': raw}
            if not node['text']:
                return
            while stack and stack[-1]['level'] >= level:
                stack.pop()
            node['parents'] = list(stack)
            self.heads.append(node)
            stack.append(node)

        def end_fence():
            lang = (finfo.split() or [''])[0].lower()
            is_deck_html = lang == 'html' and any(re.fullmatch(r'\s*<!--\s*deck-only\s*-->\s*', x) for x in fbody)
            kind = 'mermaid' if lang == 'mermaid' else 'html' if is_deck_html else 'code'
            first = ''
            for x in fbody:
                y = x.strip()
                if y and not (kind == 'mermaid' and y.startswith('%%')) and not (kind == 'html' and y.startswith('<!--')):
                    first = y
                    break
            self.blocks.append({'kind': kind, 'line': fstart, 'fp': cut60(first)})

        i, n = 0, len(L)
        while i < n:
            line = L[i]
            s = line.strip()
            if fence:
                m = re.match(r'^ {0,3}(`{3,}|~{3,})[ \t]*$', line)
                if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                    end_fence()
                    fence = None
                else:
                    fbody.append(line)
                i += 1
                continue
            if html_end is not None:
                if (html_end == 'blank' and not s) or (html_end != 'blank' and html_end.search(line)):
                    html_end = None
                i += 1
                continue
            if not s:
                para = []
                i += 1
                continue
            m = FENCE_OPEN.match(line)
            if m and not (m.group(1)[0] == '`' and '`' in m.group(2)):
                fence, fstart, finfo, fbody = m.group(1), i, m.group(2).strip(), []
                para = []
                i += 1
                continue
            if HTML_COMMENT.match(line):
                if '-->' not in line[line.index('<!--') + 4:]:
                    html_end = re.compile('-->')
                para = []
                i += 1
                continue
            if HTML_RAW.match(line):
                if not re.search(r'</(script|pre|style|textarea)>', line, re.I):
                    html_end = re.compile(r'</(script|pre|style|textarea)>', re.I)
                para = []
                i += 1
                continue
            if HTML_BLOCK.match(line) or (HTML_TAG_LINE.match(line) and not para):
                html_end = 'blank'
                para = []
                i += 1
                continue
            if para and SETEXT.match(line):                       # 단락 바로 아래 === / --- → 단락 전체가 제목
                add_head(1 if s[0] == '=' else 2, ' '.join(L[k].strip() for k in para), para[0])
                para = []
                i += 1
                continue
            rest, contained = line, False                         # 목록·인용 안의 제목(- ## …, > ## …)
            while True:
                c = CONTAINER.match(rest)
                if not c or (c.group(1).strip() in '-*+' and re.match(r'^ {0,3}([-*+])( *\1){2,} *$', rest)):
                    break
                rest, contained = rest[c.end():], True
            a = ATX.match(rest)
            if a:
                add_head(len(a.group(1)), a.group(2) or '', i)
                para = []
                i += 1
                continue
            if '|' in line and i + 1 < n and TABLE_DELIM.match(L[i + 1]) and len(table_cells(line)) == len(table_cells(L[i + 1])):
                self.blocks.append({'kind': 'table', 'line': i, 'fp': '|'.join(table_cells(line))})
                i += 2
                while i < n and L[i].strip() and '|' in L[i]:
                    i += 1
                para = []
                continue
            if contained or line.startswith('    ') and not para:
                para = []                                         # 목록·인용·들여쓴 코드는 setext 제목의 단락이 아님
            else:
                para.append(i)
            i += 1
        if fence:
            end_fence()

    @staticmethod
    def _tier(t, want):
        if t == want:
            return 2
        return 1 if t and want and (t.startswith(want) or want.startswith(t)) else 0

    def find(self, path):
        lst = [norm_title(x) for x in (path if isinstance(path, list) else [path])]
        lst = [x for x in lst if x]
        if not lst:
            return []
        last, anc = lst[-1], lst[:-1]
        cands = [(h, self._tier(norm_title(h['text']), last)) for h in self.heads]
        cands = [(h, t) for h, t in cands if t]
        best = max([t for _, t in cands] or [0])
        out = []
        for h, t in cands:
            if t != best:
                continue
            i = 0
            for a in h['parents']:
                if i < len(anc) and self._tier(norm_title(a['text']), anc[i]):
                    i += 1
            if i == len(anc):
                out.append(h)
        return out

    def end_of(self, h):
        nxt = [x['line'] for x in self.heads if x['line'] > h['line']]
        return min(nxt) if nxt else len(self.lines)

    def range_text(self, h):
        return '\n'.join(self.lines[h['line']:self.end_of(h)])

    def blocks_in(self, h, kind):
        end = self.end_of(h)
        return [b for b in self.blocks if b['kind'] == kind and h['line'] < b['line'] < end]


# ── data JSON: deck 값만 바꿔 끼우기 ──
def top_value_span(raw, key):
    """JSON 객체 글자 raw에서 최상위 key의 값이 차지하는 [start, end) 위치. 없으면 None"""
    i, n, depth = 0, len(raw), 0
    want = json.dumps(key, ensure_ascii=False)
    while i < n:
        c = raw[i]
        if c == '"':
            j = i + 1
            while j < n and raw[j] != '"':
                j += 2 if raw[j] == '\\' else 1
            tok = raw[i:j + 1]
            k = j + 1
            if depth == 1:
                while k < n and raw[k] in ' \t\r\n':
                    k += 1
                if k < n and raw[k] == ':' and json.loads(tok) == json.loads(want):
                    k += 1
                    while k < n and raw[k] in ' \t\r\n':
                        k += 1
                    return k, value_end(raw, k)
            i = j + 1
            continue
        if c in '{[':
            depth += 1
        elif c in '}]':
            depth -= 1
        i += 1
    return None


def value_end(raw, i):
    n, depth = len(raw), 0
    while i < n:
        c = raw[i]
        if c == '"':
            j = i + 1
            while j < n and raw[j] != '"':
                j += 2 if raw[j] == '\\' else 1
            i = j + 1
            if depth == 0:
                return i
            continue
        if c in '{[':
            depth += 1
        elif c in '}]':
            depth -= 1
            if depth == 0:
                return i + 1
            if depth < 0:
                return i
        elif depth == 0 and c in ',':
            return i
        i += 1
    return n


def dump(v, ind=0, width=120):
    """짧은 객체·배열은 한 줄로(data 손글씨 모양에 가깝게), 긴 것은 두 칸 들여쓰기"""
    one = json.dumps(v, ensure_ascii=False)
    pad = '  ' * ind
    if not isinstance(v, (dict, list)) or not v or len(one) + len(pad) <= width:
        return one
    if isinstance(v, dict):
        items = ['%s  %s: %s' % (pad, json.dumps(k, ensure_ascii=False), dump(x, ind + 1, width)) for k, x in v.items()]
        return '{\n' + ',\n'.join(items) + '\n' + pad + '}'
    items = ['%s  %s' % (pad, dump(x, ind + 1, width)) for x in v]
    return '[\n' + ',\n'.join(items) + '\n' + pad + ']'


def digest(slides):
    return hashlib.sha1(json.dumps(slides, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()[:16]


def write_text(path, text, bom=False):                           # Path.write_text(newline=)는 3.10부터 → open으로
    # 옆에 임시 파일로 다 쓴 뒤 바꿔치기 — 쓰다 실패해도(인코딩 오류·디스크 가득) 원래 파일이 0바이트로 남지 않게
    path = str(path)
    tmp = '%s.tmp-%d' % (path, os.getpid())
    try:
        with open(tmp, 'w', encoding='utf-8-sig' if bom else 'utf-8', newline='') as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# ── 보고 ──
class Report:
    def __init__(self, pid):
        self.pid, self.lines, self.review, self.errors = pid, [], [], 0
        self.homes = {'pin': {}, 'hide': {}, 'arrange': {}}        # 고치기 항목의 key → 닿은 장면 key(다시 빌드로 key가 바뀌면 다름). pin은 그 밑의 빌드 장면 key(더한 장면은 None)

    def add(self, grade, msg):
        if grade == '필수':
            self.errors += 1
        self.lines.append('[%s] %s' % (grade, msg))

    def show(self):
        print('── %s ──' % self.pid)
        for l in self.lines:
            print('  ' + l)
        if self.review:
            print('  확인해 주세요(리포트 report.md의 「확인해 주세요」에 이 줄 그대로):')
            for r in self.review:
                print('    - ' + r)


# ── 장면 서명: 원문 블록 참조(절 · 종류 · 번호 · 지문/경로) ──
def vsig(v, slide_path):
    path = v.get('sectionPath') or slide_path or []
    last = norm_title(path[-1]) if path else ''
    k = v.get('kind')
    if k == 'image':
        return '%s|image|%s|%s' % (last, norm_src(v.get('src')), v.get('n') or 1)
    return '%s|%s|%s|%s' % (last, k, v.get('n') or 1, norm_text(v.get('fp') if k == 'table' else cut60(v.get('fp')))[:60])


def sigs(slide):
    return sorted(vsig(v, slide.get('sectionPath')) for v in (slide.get('visuals') or []) if isinstance(v, dict))


def last_title(slide_or_path):
    p = slide_or_path.get('sectionPath') if isinstance(slide_or_path, dict) else slide_or_path
    return norm_title(p[-1]) if isinstance(p, list) and p and isinstance(p[-1], str) else ''


def anchor_of(slide):
    return {'key': slide.get('key'), 'sectionPath': slide.get('sectionPath') or [], 'sig': sigs(slide)}


def near_anchor(slide, frm):                                       # 같은 절이고 시각 자료가 하나라도 겹치는가(그림이 더해지거나 빠진 같은 장면)
    return last_title(slide) == last_title(frm) and (sigs(slide) == sorted(frm.get('sig') or []) or bool(set(sigs(slide)) & set(frm.get('sig') or [])))


def same_anchor(slide, frm):                                       # 닻(절 + 시각 자료 서명)이 가리키는 장면인가
    return last_title(slide) == last_title(frm) and sigs(slide) == sorted(frm.get('sig') or [])


def find(slides, key):
    return next((s for s in slides if isinstance(s, dict) and s.get('key') == key), None)


def is_piece(x, allow_empty=False):
    return isinstance(x, dict) and isinstance(x.get('text'), str) and (allow_empty or x['text'].strip()) and isinstance(x.get('verbatim'), bool)


def is_path(x):
    return isinstance(x, list) and x and all(isinstance(t, str) and t.strip() for t in x)


def is_point(x):
    return (isinstance(x, dict) and isinstance(x.get('label', ''), str) and
            is_piece(x, allow_empty=bool(x.get('label', '').strip())) and
            ('lines' not in x or (isinstance(x['lines'], list) and len(x['lines']) == 2 and
             all(isinstance(line, str) and line.strip() for line in x['lines']) and
             ' '.join(x['lines']) == x['text'])))
def unknown(o, kind, where=''):
    """모르는 칸마다 알림 글. 배치를 뜻하는 말이면 맞는 자리를, 비슷한 칸이 있으면 그 이름을 함께"""
    out = []
    for k in o if isinstance(o, dict) else ():
        if k in KNOWN[kind]:
            continue
        near = difflib.get_close_matches(k, KNOWN[kind], 1, 0.72)
        if kind == 'arrange' and k in ALIAS:
            tip = ' → "%s"에 적으세요' % ALIAS[k]
        elif kind in ('pin', 'top') and k in ALIAS:
            tip = ' → 배치는 파일 맨 위 arrange 목록의 %s에 적습니다(명령 arrange)' % ALIAS[k]
        else:
            tip = ' → "%s"의 오타인가요?' % near[0] if near else ''
        out.append('%s모르는 칸 "%s"는 쓰지 않았습니다%s' % (where, k, tip))
    return out


def unknown_in_pin(p):
    def items(f):
        return enumerate(p[f] if isinstance(p.get(f), list) else [])
    out = unknown(p, 'pin') + unknown(p.get('title'), 'piece', 'title의 ') + unknown(p.get('lead'), 'piece', 'lead의 ')
    for i, x in items('points'):
        out += unknown(x, 'point', 'points[%d]의 ' % i)
    for i, v in items('visuals'):
        out += unknown(v, 'visual', 'visuals[%d]의 ' % i) + unknown(v.get('caption') if isinstance(v, dict) else None, 'piece', 'visuals[%d].caption의 ' % i)
    return out


def usable_arrange(x, slide):
    """고른 배치 중 이 장면에서 쓸 수 있는 칸만 → (칸, 뺀 이유 목록). 뺀 칸은 자동으로 그림"""
    out, say = {}, []
    lay, vis, pts = slide.get('layout'), slide.get('visuals') or [], slide.get('points') or []
    for f, ok in ARRANGE.items():
        if x.get(f) is None:
            continue
        if x[f] not in ok:
            why = '%r는 쓸 수 없는 값입니다(%s 중 하나)' % (x[f], ' · '.join(ok))
        elif lay == 'screens':
            why = '화면 2~3열(screens) 틀에서는 쓰이지 않습니다'
        elif f == 'visuals' and len(vis) < 2:
            why = '시각 자료가 2개 이상일 때만 쓰입니다'
        elif f != 'visuals' and not (vis and pts):
            why = '요점이 없어 시각 자료가 가로 전체를 쓰는 장면입니다' if vis else '시각 자료가 없는 장면입니다'
        elif f == 'ratio' and out.get('place') not in ('left', 'right'):
            why = '시각 자료가 왼쪽·오른쪽일 때만 쓰입니다(place를 left나 right로)'
        else:
            out[f] = x[f]
            continue
        say.append('%s: %s → 이 칸은 자동으로 둡니다' % (f, why))
    return out, say


def validate(p, chapters, doc):
    """고정 장면 하나 검사 → (문제 목록, 미리 알릴 것[권장], 글 조각 [(이름, 글)], 다른 절 참조 [글])"""
    errs, warns, pieces, cross = [], [], [], []
    k = p.get('key')
    if not key_ok(k):
        errs.append('key "%s"가 규칙(영문 소문자로 시작, 소문자·숫자·하이픈 2~32자, s-숫자 금지)에 맞지 않음' % k)
    if p.get('chapter') not in chapters:
        errs.append('장 "%s"가 슬라이드에 없음(%s)' % (p.get('chapter'), ', '.join(str(c) for c in chapters)))
    lay = p.get('layout')
    if lay not in LAYOUTS:
        errs.append('layout "%s"는 %s 중 하나여야 함' % (lay, ' · '.join(LAYOUTS)))
    presentation = p.get('presentation')
    if presentation is not None and presentation not in PRESENTATIONS:
        errs.append('presentation은 %s 중 하나여야 함' % ' · '.join(PRESENTATIONS))
    if p.get('footnote') is not None and not is_piece(p.get('footnote')):
        errs.append('footnote는 글 조각이어야 함')
    if p.get('codeEvidence') not in (None, 'all-points'):
        errs.append('codeEvidence는 all-points만 지원')
    if p.get('tab', '') not in TABS:
        errs.append('tab "%s"는 %s 중 하나여야 함' % (p.get('tab'), ' · '.join(t or '""' for t in TABS)))
    if not is_piece(p.get('title')):
        errs.append('title은 {"text", "verbatim"} 글 조각이어야 함(빈 글 안 됨)')
    if p.get('lead') is not None and not is_piece(p.get('lead')):
        errs.append('lead는 글 조각 또는 null이어야 함')
    keywords = p.get('keywords') if p.get('keywords') is not None else []
    is_keyword_list = isinstance(keywords, list) and len(keywords) <= 3
    if is_keyword_list == False or all(isinstance(t, str) and t.strip() for t in keywords) == False:
        errs.append('keywords는 짧은 낱말(문자열) 0~3개여야 함')
        keywords = []
    sp = p.get('sectionPath')
    if not is_path(sp):
        errs.append('sectionPath는 제목 글자 배열이어야 함')
        sp = []
    pts = p.get('points') if p.get('points') is not None else []
    if not isinstance(pts, list) or len(pts) > 4 or not all(is_point(x) for x in pts):
        errs.append('points는 글 조각(label·text·verbatim) 0~4개여야 함(text가 비면 label 필요)')
        pts = []
    panels = p.get('panels', [])
    if presentation == 'paired':
        if not (isinstance(panels, list) and len(panels) == 2 and all(
                isinstance(panel, dict) and is_piece(panel.get('title')) and
                (panel.get('lead') is None or is_piece(panel['lead'])) and
                ('sectionPath' not in panel or is_path(panel['sectionPath'])) and
                isinstance(panel.get('points'), list) and len(panel['points']) <= 5 and
                all(is_point(x) for x in panel['points']) for panel in panels)):
            errs.append('paired panels는 제목·선택 도입/절 경로·요점 0~5개를 가진 패널 2개 필요')
        if pts:
            errs.append('paired 상위 points는 비워야 함')
    elif 'panels' in p:
        errs.append('panels는 presentation paired에만 사용')
    vis = p.get('visuals') if p.get('visuals') is not None else []
    max_visuals = 4 if presentation == 'comparison' else 3
    if not isinstance(vis, list) or len(vis) > max_visuals:
        errs.append('visuals는 0~%d개여야 함' % max_visuals)
        vis = []
    highlighted_points = set()
    for i, v in enumerate(vis):
        if not isinstance(v, dict) or v.get('kind') not in KINDS:
            errs.append('visuals[%d]의 kind는 %s 중 하나' % (i, ' · '.join(KINDS)))
            continue
        if v['kind'] == 'image':
            if not (isinstance(v.get('src'), str) and v['src'].strip()):
                errs.append('visuals[%d] 그림에 src가 없음' % i)
        else:
            if not (isinstance(v.get('fp'), str) and v['fp'].strip()):
                errs.append('visuals[%d] %s에 지문 fp가 없음' % (i, KIND_KO[v['kind']]))
        if 'n' in v and not (isinstance(v['n'], int) and not isinstance(v['n'], bool) and v['n'] >= 1):
            errs.append('visuals[%d]의 n은 1 이상의 정수' % i)
        if v['kind'] == 'code' and 'lines' in v:
            ln = v['lines']
            if not (isinstance(ln, list) and len(ln) == 2 and all(isinstance(x, int) for x in ln) and 1 <= ln[0] <= ln[1]):
                errs.append('visuals[%d]의 lines는 [시작, 끝](1부터)' % i)
        if v.get('caption') is not None and not is_piece(v.get('caption')):
            errs.append('visuals[%d]의 caption은 글 조각' % i)
        if v.get('sectionPath') is not None and not is_path(v['sectionPath']):
            errs.append('visuals[%d]의 sectionPath는 제목 글자 배열' % i)
        if 'view' in v:
            view = v['view']
            if not isinstance(view, dict) or not view:
                errs.append('visuals[%d]의 view는 비어 있지 않은 객체' % i)
            elif v['kind'] == 'mermaid':
                if 'compactSequence' in view:
                    if set(view) != {'compactSequence'} or view['compactSequence'] is not True or squash(v.get('fp')) != 'sequenceDiagram':
                        errs.append('visuals[%d]의 compactSequence는 sequenceDiagram 원문의 단독 true 설정' % i)
                elif (set(view) - {'subgraph', 'direction', 'appendToNode'} or
                        ('direction' in view and 'subgraph' not in view) or
                        ('subgraph' in view and (not isinstance(view['subgraph'], str) or
                         not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', view['subgraph']))) or
                        view.get('direction', 'TD') not in ('LR', 'TD')):
                    errs.append('visuals[%d]의 Mermaid view는 안전한 subgraph 식별자와 direction LR/TD' % i)
                if 'appendToNode' in view:
                    node = view['appendToNode']
                    if not (isinstance(node, dict) and set(node) == {'id', 'text', 'verbatim'} and
                            isinstance(node.get('id'), str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', node['id']) and
                            is_piece(node)):
                        errs.append('visuals[%d]의 appendToNode는 {id, text, verbatim} 글 조각(안전한 노드 id)' % i)
            elif v['kind'] == 'table':
                if set(view) - {'appendToCells', 'omitFromCells'}:
                    errs.append('visuals[%d]의 표 view는 appendToCells·omitFromCells만 지원' % i)
                for operation in ('appendToCells', 'omitFromCells'):
                    if operation not in view:
                        continue
                    cells = view[operation]
                    allowed = {'row', 'column', 'text', 'verbatim'} if operation == 'appendToCells' else {'row', 'column', 'text'}
                    if (not isinstance(cells, list) or not cells or
                            not all(isinstance(c, dict) and {'row', 'column', 'text'} <= set(c) <= allowed and
                                    all(isinstance(c.get(x), int) and not isinstance(c[x], bool) and c[x] >= 1 for x in ('row', 'column')) and
                                    isinstance(c.get('text'), str) and c['text'].strip() and
                                    ('verbatim' not in c or isinstance(c['verbatim'], bool)) for c in cells)):
                        errs.append('visuals[%d]의 표 %s는 [{row, column, text}](본문 행·열 1부터)' % (i, operation))
            elif v['kind'] == 'code':
                highlights = view.get('highlights')
                if (set(view) != {'highlights'} or not isinstance(highlights, list) or not highlights or
                        not all(isinstance(x, dict) and set(x) == {'start', 'end', 'point'} and
                                all(isinstance(x.get(f), int) and not isinstance(x[f], bool) for f in ('start', 'end', 'point')) and
                                1 <= x['start'] <= x['end'] and 1 <= x['point'] <= len(pts) for x in highlights)):
                    errs.append('visuals[%d]의 코드 highlights는 [{start, end, point}](원문 코드 줄·요점 1부터)' % i)
                else:
                    for highlight in highlights:
                        point = highlight['point']
                        if point in highlighted_points:
                            errs.append('코드 강조 point %d는 장면에서 한 구간만 지정' % point)
                        highlighted_points.add(point)
                        if 'lines' in v and isinstance(v['lines'], list) and len(v['lines']) == 2 and all(isinstance(n, int) for n in v['lines']):
                            if not v['lines'][0] <= highlight['start'] <= highlight['end'] <= v['lines'][1]:
                                errs.append('visuals[%d]의 강조 구간이 발췌 lines 밖에 있음' % i)
            else:
                errs.append('visuals[%d]의 view는 Mermaid·표·코드에만 사용' % i)
    kinds = [v.get('kind') for v in vis if isinstance(v, dict)]
    if p.get('codeEvidence') == 'all-points':
        marked = {h.get('point') for v in vis if isinstance(v, dict) and v.get('kind') == 'code'
                  for h in v.get('view', {}).get('highlights', []) if isinstance(h, dict)}
        if 'code' not in kinds or marked != set(range(1, len(pts) + 1)):
            errs.append('codeEvidence all-points는 모든 요점 번호에 대응하는 코드 강조가 필요')
    if presentation == 'steps' and (kinds != ['mermaid'] or len(pts) != 4):
        errs.append('presentation steps는 Mermaid 1개와 요점 4개 필요')
    if presentation == 'columns' and (len(kinds) != 3 or any(kind not in ('mermaid', 'image') for kind in kinds) or len(pts) != 3):
        errs.append('presentation columns는 Mermaid·이미지 3개와 요점 3개 필요')
    if presentation == 'feature-rows' and (kinds != ['image'] * 3 or len(pts) != 2):
        errs.append('presentation feature-rows는 이미지 3개와 요점 2개 필요')
    if presentation == 'phase-timeline' and (kinds or len(pts) != 3):
        errs.append('presentation phase-timeline은 시각 자료 없이 요점 3개 필요')
    if presentation == 'result-rows' and (kinds or len(pts) != 2):
        errs.append('presentation result-rows는 시각 자료 없이 요점 2개 필요')
    if presentation == 'comparison' and kinds != ['table', 'mermaid', 'mermaid', 'mermaid']:
        errs.append('presentation comparison은 표 1개 다음에 Mermaid 3개 순서 필요')
    if presentation == 'pair' and not (len(kinds) == 2 and kinds[0] in ('mermaid', 'image') and kinds[1] == 'table'):
        errs.append('presentation pair는 그림(Mermaid·이미지) 1개 다음에 표 1개 순서 필요')
    if presentation == 'visual-pair-table' and (len(kinds) != 3 or any(kind not in ('mermaid', 'image') for kind in kinds[:2]) or kinds[2] != 'table'):
        errs.append('presentation visual-pair-table은 그림 2개 다음에 표 1개 필요')
    if presentation == 'cycle' and kinds != ['mermaid']:
        errs.append('presentation cycle은 Mermaid 1개 필요')
    if presentation == 'side-notes' and (len(pts) != 3 or kinds not in ([], ['mermaid'])):
        errs.append('presentation side-notes는 요점 3개와 Mermaid 0~1개 필요')
    if presentation == 'stage-table' and (len(pts) != 3 or kinds != ['mermaid'] * 3):
        errs.append('presentation stage-table은 Mermaid 3개와 단계 요점 3개 필요')
    if presentation == 'paired' and kinds not in ([], ['table', 'table']):
        errs.append('presentation paired는 표 2개 또는 시각 자료 없음 필요')
    if presentation == 'flow-table' and (kinds != ['mermaid', 'table'] or not 2 <= len(pts) <= 5):
        errs.append('presentation flow-table은 Mermaid 1개 다음에 표 1개, 요점 2~5개(노드 수와 같게) 필요')
    if presentation in NO_POINT_PRESENTATIONS and pts:
        errs.append('presentation %s는 요점을 화면에 그리지 않음(요점 %d개가 사라짐). 요점이 필요하면 flow-table·visual-notes·stack, 아니면 points를 비우세요'
                    % (presentation, len(pts)))
    if presentation == 'visual-notes' and (kinds != ['mermaid'] or not 1 <= len(pts) <= 4):
        errs.append('presentation visual-notes는 Mermaid 1개와 요점 1~4개 필요')
    if lay in ('visual', 'code', 'full') and not vis and presentation not in ('side-notes', 'paired'):
        errs.append('layout "%s"에는 시각 자료가 1개 이상 있어야 함' % lay)
    if lay == 'screens' and not (2 <= len(vis) <= 3 and all(isinstance(v, dict) and v.get('kind') == 'image' for v in vis)):
        errs.append('layout "screens"에는 그림이 2~3개 있어야 함')
    if errs or doc is None:
        return errs, warns, pieces, cross

    def section(path, what):
        hs = doc.find(path)
        if len(hs) != 1:
            errs.append('%s의 절 "%s"가 원문에 %s(절 제목이 바뀌었으면 /portfolio-edit로 다시 고르세요)'
                        % (what, ' › '.join(path), '없음' if not hs else '%d곳' % len(hs)))
            return None
        return hs[0]

    def scope(hd):                                                 # 그 절 범위 + 위 제목들의 원문 줄(장면 제목이 상위 절 제목인 경우)
        return norm_text('\n'.join([a['raw'] for a in hd['parents']] + [doc.range_text(hd)])) if hd else None
    h = section(sp, 'sectionPath')
    body = scope(h)

    def piece(x, name, sc):
        if not x or not x.get('text', '').strip():
            return
        if x.get('verbatim'):
            if sc is not None and norm_text(x['text']) not in sc:
                errs.append('%s "%s"가 원문 그 절에 그대로 없음 → 원문 글자로 바꾸거나 verbatim: false' % (name, x['text'][:40]))
        else:
            pieces.append((name, x['text']))

    piece(p.get('title'), '제목', body)
    piece(p.get('lead'), '도입', body)
    piece(p.get('footnote'), '각주', body)
    if keywords:                                                   # 키워드는 Claude가 고른 낱말 → 늘 "확인해 주세요"
        pieces.append(('키워드', ' · '.join(keywords)))
    for x in pts:
        piece(x, '요점(%s)' % x['label'] if x.get('label') else '요점', body)
    if presentation == 'paired':
        for i, panel in enumerate(panels):
            ph = section(panel['sectionPath'], 'panels[%d]' % i) if panel.get('sectionPath') else h
            panel_scope = scope(ph)
            piece(panel['title'], '패널 %d 제목' % (i + 1), panel_scope)
            piece(panel.get('lead'), '패널 %d 도입' % (i + 1), panel_scope)
            for point in panel['points']:
                piece(point, '패널 %d 요점' % (i + 1), panel_scope)
            if ph and ph is not h:
                cross.append('다른 절의 패널: §%s' % panel['sectionPath'][-1])
    for i, v in enumerate(vis):
        own = v.get('sectionPath')
        vh = section(own, 'visuals[%d]' % i) if own else h
        if vh is None:
            continue
        if own and h and vh is not h:
            cross.append('다른 절의 %s: §%s' % (KIND_KO[v['kind']], own[-1]))
        piece(v.get('caption'), '그림 설명', scope(vh))
        view = v.get('view') or {}
        if view.get('appendToNode'):
            piece(view['appendToNode'], '노드 덧붙임', scope(vh))
        for cell in view.get('appendToCells', []):
            piece(dict(cell, verbatim=cell.get('verbatim', False)), '표 칸 덧붙임', scope(vh))
        kind, nth = v['kind'], v.get('n') or 1
        if kind == 'image':                                        # 그림은 그 절에 그 경로가 있는지만
            if norm_src(v['src']) not in unquote(doc.range_text(vh)).replace('](./', ']('):
                warns.append('visuals[%d] 그림 %s가 §%s에 없습니다(미리보기에 빨간 띠)' % (i, v['src'], vh['text']))
            continue
        bl = doc.blocks_in(vh, kind)
        if nth > len(bl):
            warns.append('visuals[%d]: §%s에 %s가 %d개뿐입니다(n=%d, 미리보기에 빨간 띠)' % (i, vh['text'], KIND_KO[kind], len(bl), nth))
            continue
        got, want = bl[nth - 1]['fp'], squash(v['fp'])
        if (got != want) if kind == 'table' else (cut60(got) != cut60(want)):
            warns.append('visuals[%d]: §%s의 %s %d번째 지문이 다릅니다 — 원문 "%s"(미리보기에 빨간 띠)' % (i, vh['text'], KIND_KO[kind], nth, got))
        view = v.get('view') or {}
        if kind == 'code' and view.get('highlights'):
            start = bl[nth - 1]['line'] + 1
            end = next((j for j in range(start, len(doc.lines)) if FENCE_OPEN.match(doc.lines[j])), len(doc.lines))
            if any(highlight['end'] > end - start for highlight in view['highlights']):
                errs.append('visuals[%d]의 강조 구간이 원문 코드 블록 밖에 있음' % i)
        if kind == 'table' and view.get('omitFromCells'):
            rows = []
            for line in doc.lines[bl[nth - 1]['line'] + 2:]:
                if not line.strip() or '|' not in line:
                    break
                rows.append(table_cells(line))
            for cell in view['omitFromCells']:
                row, col = cell['row'] - 1, cell['column'] - 1
                if row >= len(rows) or col >= len(rows[row]) or cell['text'] not in rows[row][col]:
                    errs.append('visuals[%d]의 omitFromCells (%d, %d) 글자가 원문 표 칸에 그대로 없음' % (i, row + 1, col + 1))
        if kind == 'mermaid' and view.get('subgraph'):
            start = bl[nth - 1]['line'] + 1
            end = next((j for j in range(start, len(doc.lines)) if FENCE_OPEN.match(doc.lines[j])), len(doc.lines))
            body = '\n'.join(doc.lines[start:end])
            if not re.search(r'^\s*subgraph\s+' + re.escape(view['subgraph']) + r'(?=\s|\[|$)', body, re.M):
                errs.append('visuals[%d]의 subgraph "%s"가 원문 Mermaid에 없음' % (i, view['subgraph']))
        if kind == 'mermaid' and presentation == 'flow-table' and i == 0:  # [포크] 카드 이름(노드)과 요점 이름표가 같은 순서인지
            start = bl[nth - 1]['line'] + 1
            end = next((j for j in range(start, len(doc.lines)) if FENCE_OPEN.match(doc.lines[j])), len(doc.lines))
            node_names = [re.split(r'<br\s*/?>', m)[0] for m in re.findall(r'\b[A-Za-z]\w*\["([^"]+)"\]', '\n'.join(doc.lines[start:end]))]
            point_labels = [x.get('label', '') for x in pts]
            if node_names != point_labels:
                errs.append('flow-table 요점 이름표 %s가 원문 노드 이름 %s와 같은 순서로 맞지 않음' % (point_labels, node_names))
    return errs, warns, pieces, cross


CHAPTER_COVER_MIN = 2                                              # 장면이 이 수 이상인 장에만 장 표지(결정 J13). assets/project-deck.js의 CHAPTER_COVER_MIN과 같아야 함


def has_retro(data):                                              # [포크] deck.retro의 hideAchieved·omitPairs로 숨긴 것은 뺌
    retro = data.get('retro') or {}
    settings = ((data.get('deck') or {}).get('retro') or {})
    pairs = max(len(retro.get('regrets') or []), len(retro.get('plans') or []))
    remaining = any(i not in settings.get('omitPairs', []) for i in range(1, pairs + 1))
    return remaining or (not settings.get('hideAchieved') and bool(retro.get('achieved')))


def covered(slides, data):                                         # 장 표지가 생기는 장들. 회고가 붙는 장(그 장의 제목 = retro.section)은 회고도 장면 하나로 셈
    n = {}
    for s in slides:
        n[s.get('chapter')] = n.get(s.get('chapter'), 0) + 1
    want = norm_title((data.get('retro') or {}).get('section') or '')
    host = next((c.get('key') for c in (data.get('deck') or {}).get('chapters') or [] if c.get('key') in n and want and last_title(c) == want), None)
    if host is not None and has_retro(data):
        n[host] += 1
    return {k for k, v in n.items() if v >= CHAPTER_COVER_MIN}


def scene_count(slides, data):
    return len(slides) + len(covered(slides, data)) + 3 + (1 if has_retro(data) else 0)


def deck_scene_for(slides, section):                               # PF.deckSceneFor와 같은 규칙
    want = norm_title(section)
    if not want:
        return None
    for s in slides:
        if last_title(s) == want:
            return s
    for s in slides:
        if any(norm_title(t) == want for t in (s.get('sectionPath') or []) if isinstance(t, str)):
            return s
    return None


def apply_edits(data, edits, doc, rep):
    """data의 deck에 고치기를 반영한 새 slides와 base를 돌려줌. 고치기가 없으면 (base, base)"""
    deck = data['deck']
    cur = deck.get('slides') or []
    if deck.get('base') is not None and deck.get('applied') == digest(cur):
        base = deck['base']
    else:
        base = cur
    base = copy.deepcopy(base)
    if any('arrange' in s for s in base):                          # 원본에서는 늘 뗌 → 자동으로 되돌리면 깨끗이 지워짐
        for s in base:
            s.pop('arrange', None)
        rep.add('참고', '빌드 결과에 섞여 있던 배치(arrange)를 뺐습니다. 배치는 deck-edits.json의 arrange 목록에서만 정합니다')
    if any(s.get('edited') for s in base):
        rep.add('권장', '빌드 결과에 고친 장면 표시(edited)가 남아 있습니다. /portfolio-build가 고친 장면을 빌드 결과로 옮겨 적은 것 같습니다(되돌리기가 원래 장면으로 돌아가지 않을 수 있음)')
        for s in base:
            s.pop('edited', None)
    if edits is None:
        return base, base
    chapters = [c.get('key') for c in deck.get('chapters') or []]
    titles = {c.get('key'): c.get('title') or c.get('key') for c in deck.get('chapters') or []}
    S = copy.deepcopy(base)
    ptitle = data.get('title') or ''

    def find_target(key, frm, path_hint):
        """빌드 장면 중 고칠 대상: 같은 key(같은 절일 때) → 없으면 닻(절 + 시각 자료 서명)이 정확히 1개"""
        hit = [s for s in S if s.get('key') == key and not s.get('edited')]
        want_last = last_title(frm.get('sectionPath')) if frm else last_title(path_hint)
        if hit:
            if not want_last or last_title(hit[0]) == want_last:
                return hit[0], 'key'
            return hit[0], 'conflict'
        if frm:
            c = [s for s in S if not s.get('edited') and same_anchor(s, frm)]
            if len(c) == 1:
                return c[0], 'anchor'
        return None, 'missing'

    def frm_of(x, what):
        f = x.get('from')
        if f is None:
            return None
        if not (isinstance(f, dict) and (f.get('sectionPath') is None or is_path(f.get('sectionPath')))
                and isinstance(f.get('sig', []), list)):
            rep.add('권장', '%s "%s"의 from(닻)이 망가졌습니다 → 닻 없이 key로만 찾습니다. /portfolio-edit로 그 장면을 되돌린 뒤 다시 고치세요' % (what, x.get('key')))
            return None
        return f

    def end_of_chapter(ch):
        same = [i for i, s in enumerate(S) if s.get('chapter') == ch]
        return same[-1] + 1 if same else len(S)

    hides = []
    for x in edits.get('hide') or []:
        if isinstance(x, str):
            hides.append({'key': x})
        elif isinstance(x, dict) and isinstance(x.get('key'), str):
            hides.append(x)
        else:
            rep.add('필수', 'hide 항목 %r은 장면 key(글자) 또는 {"key", "from"}이어야 합니다' % (x,))
    hidden_keys = {h['key'] for h in hides}
    removed = []
    for h in hides:
        t, how = find_target(h['key'], frm_of(h, '숨길 장면'), None)
        if t is None or how == 'conflict':
            rep.add('권장', '숨길 장면 "%s"를 슬라이드에서 찾지 못했습니다(다시 빌드로 key나 절 제목이 바뀌었나요?) → /portfolio-edit로 다시 숨기거나 되돌리세요' % h['key'])
            continue
        S.remove(t)
        removed.append(t)
        rep.homes['hide'][h['key']] = t.get('key')
        if how == 'anchor':
            rep.add('참고', '숨길 장면 "%s"는 다시 빌드로 key가 "%s"로 바뀌어 같은 절·같은 그림으로 찾아 숨겼습니다' % (h['key'], t.get('key')))
    pins, seen, applied = edits.get('pin') or [], set(), []
    if not isinstance(pins, list):
        rep.add('필수', 'pin은 장면 배열이어야 합니다')
        pins = []
    for p in pins:
        if not isinstance(p, dict):
            rep.add('필수', 'pin 항목은 장면 객체여야 합니다')
            continue
        k = p.get('key')
        for m in unknown_in_pin(p):                                # 오타가 아래 [필수] 오류의 원인일 때가 많아 먼저 알림
            rep.add('권장', '고친 장면 "%s": %s' % (k, m))
        frm = frm_of(p, '고친 장면')
        t, how = find_target(k, frm, p.get('sectionPath'))
        if how == 'conflict':
            rep.add('권장', '고친 장면 "%s": 빌드 장면 "%s"는 지금 §%s를 다룹니다(원래 §%s). 프로젝트 문서의 절 제목을 바꿨거나 빌드가 key를 다른 절에 썼습니다 → 고친 내용을 반영하지 않았습니다. /portfolio-edit로 다시 고치거나 되돌리세요'
                    % (k, k, (t.get('sectionPath') or [''])[-1], ((frm or {}).get('sectionPath') or p.get('sectionPath') or [''])[-1]))
            continue
        if t is None and frm:
            rep.add('권장', '고친 장면 "%s"가 원래 장면(§%s)을 잃었습니다(프로젝트 문서의 절 제목을 바꾸거나 절을 없앴나요?) → 고친 내용을 반영하지 않았습니다. /portfolio-edit로 다시 고치거나 되돌리세요'
                    % (k, ' › '.join(frm.get('sectionPath') or [])))
            continue
        if isinstance(k, str):
            rep.homes['pin'].setdefault(k, t.get('key') if t is not None else None)
        errs, warns, pieces, cross = validate(p, chapters, doc)
        if k in seen:
            errs.append('같은 key의 고친 장면이 둘 이상')
        if k in hidden_keys:
            errs.append('같은 장면을 고치고 숨겼습니다(숨김이 우선)')
        if errs:
            rep.add('필수', '고친 장면 "%s"를 반영하지 않았습니다: %s' % (k, '; '.join(errs)))
            continue
        seen.add(k)
        out = {f: copy.deepcopy(p[f]) for f in SLIDE_FIELDS if f in p}
        out.setdefault('tab', '')
        out.setdefault('lead', None)
        out.setdefault('keywords', [])
        out.setdefault('points', [])
        out.setdefault('visuals', [])
        out['edited'] = True
        if t is not None:
            S[S.index(t)] = out
            if how == 'anchor':
                rep.add('참고', '고친 장면 "%s": 다시 빌드로 빌드 key가 "%s"로 바뀌어 같은 절·같은 그림으로 찾아 반영했습니다(주소는 d-%s 그대로)' % (k, t.get('key'), k))
            if out['chapter'] != t.get('chapter') and p.get('after') is None:   # 장을 옮겼으면 그 장 끝
                S.remove(out)
                S.insert(end_of_chapter(out['chapter']), out)
        else:
            S.insert(end_of_chapter(out['chapter']), out)
        if any(s is not out and s.get('key') == k for s in S):
            rep.add('필수', '고친 장면 "%s"의 key가 슬라이드의 다른 장면과 겹칩니다 → 반영하지 않았습니다' % k)
            S.remove(out)
            continue
        if p.get('after') is not None:
            a = [s for s in S if s.get('key') == p['after'] and s is not out]
            if not a:
                rep.add('권장', '고친 장면 "%s"의 after "%s"가 슬라이드에 없습니다(숨겼거나 없어진 장면) → 순서를 옮기지 않았습니다' % (k, p['after']))
            elif a[0].get('chapter') != out['chapter']:
                rep.add('권장', '고친 장면 "%s"의 after "%s"가 다른 장에 있습니다 → 순서를 옮기지 않았습니다(장을 바꾸려면 chapter)' % (k, p['after']))
            else:
                S.remove(out)
                S.insert(S.index(a[0]) + 1, out)
        for w in warns:
            rep.add('권장', '고친 장면 "%s" %s' % (k, w))
        applied.append(out)
        if pieces or cross:
            parts = ['%s "%s"' % (nm, tx) for nm, tx in pieces] + cross
            rep.review.append('[%s · 슬라이드 d-%s (§%s) · 고친 장면] %s' % (ptitle, k, (out.get('sectionPath') or [''])[-1], ' · '.join(parts)))
    # 중복 막기: 같은 절의 고친 장면이 그림을 모두 이미 보이는 빌드 장면은 뺌(합치기·나누기 뒤 다시 빌드해 장면이 다시 생긴 경우)
    shown = {}
    for s in applied:
        for v in s.get('visuals') or []:
            shown.setdefault(vsig(v, s.get('sectionPath')), set()).add(last_title(s))
    for s in list(S):
        if s.get('edited') or not s.get('visuals'):
            continue
        if all(last_title(s) in shown.get(vsig(v, s.get('sectionPath')), ()) for v in s['visuals']):
            S.remove(s)
            rep.add('참고', '빌드 장면 "%s"의 그림이 모두 고친 장면에 이미 있어 뺐습니다(겹침 방지)' % s.get('key'))
    # 고른 배치: 장면을 고정하지 않고, 다 반영한 장면 위에 얹음(글·그림은 빌드 것이라 edited 표시를 붙이지 않음)
    #   어느 장면인가: ① 같은 key이고 닻(from)과 그림이 하나라도 겹침(빌드의 key 규칙과 같은 기준) ② 닻이 똑같은 장면 하나(다시 빌드가 그 key를 다른 장면에 줌) ③ 같은 key(절 제목이나 그림이 모두 바뀜)
    over = {b: k for k, b in rep.homes['pin'].items() if b}        # 빌드 장면 → 그 위의 고친 장면

    def home_of(x):
        """배치 항목의 (지금 장면 key, 빌드 장면 key, ①·②로 찾았나) 또는 None"""
        k, pins_ = x['key'], rep.homes['pin']
        if k in pins_ and pins_[k] is None:                        # 더한 장면
            return k, None, True
        frm = frm_of(x, '배치를 고른 장면')
        b = find(base, pins_.get(k) or k)
        if frm and k in pins_ and near_anchor(next(s for s in pins if isinstance(s, dict) and s.get('key') == k), frm):
            return k, pins_[k], True                               # 고친 장면은 그 글과 그림이 그대로라 밑의 빌드 장면이 바뀌어도 그 장면
        same = [s for s in base if frm and same_anchor(s, frm)]
        sure = bool(b and (not frm or near_anchor(b, frm)))
        if not sure and len(same) == 1:
            b, sure = same[0], True
        if not b or (same and not sure):                           # 없거나, 닻이 같은 장면이 여럿
            return None
        return over.get(b.get('key'), b.get('key')), b.get('key'), sure

    arranged, plan = set(), []
    for x in edits.get('arrange') or []:
        k = x.get('key') if isinstance(x, dict) else None
        if not isinstance(k, str) or k in arranged:
            rep.add('권장', '배치 항목 %s → 쓰지 않았습니다' % ('"%s": 같은 장면이 두 번 있습니다' % k if isinstance(k, str) else '%r: {"key", "place", …}이어야 합니다' % (x,)))
            continue
        arranged.add(k)
        for m in unknown(x, 'arrange'):
            rep.add('권장', '배치를 고른 장면 "%s": %s' % (k, m))
        plan.append((x, home_of(x)))
    sure_of = {h[0] for _, h in plan if h and h[2]}
    for x, h in plan:
        k = x['key']
        if h is None or h[0] in rep.homes['arrange'].values() or (not h[2] and h[0] in sure_of):   # 뒤 둘: 그 장면은 다른 항목의 것
            rep.add('권장', '배치를 고른 장면 "%s"를 찾지 못했습니다(다시 빌드로 장면이 바뀌었나요?) → 그 배치는 쓰지 않았습니다' % k)
            continue
        rep.homes['arrange'][k] = h[0]
        t = find(S, h[0]) or find(S, h[1])
        if t is None:                                              # 빌드에는 있는데 슬라이드에 없음 = 숨김·합치기·겹침 방지. 빌드에도 없음 = 더한 장면이 [필수] 오류
            rep.add('참고', '배치를 고른 장면 "%s"는 %s' % (h[0], '지금 숨겨져 있어 배치도 쉽니다(다시 보이면 돌아옴)' if h[1] else '아직 반영되지 않아 배치도 쉽니다(위의 [필수]를 고치면 함께 반영)'))
            continue
        if h[0] != k:
            rep.add('참고', '배치를 고른 장면 "%s"는 다시 빌드로 key가 "%s"로 바뀌어 같은 절·같은 그림으로 찾아 반영했습니다' % (k, h[0]))
        arr, say = usable_arrange(x, t)
        for m in say:
            rep.add('권장', '배치를 고른 장면 "%s"의 %s' % (k, m))
        if arr:
            t['arrange'] = arr
    # 장이 빈 경우 · 포트폴리오 페이지 기능 소개의 [슬라이드 열기] 연결
    left = {s.get('chapter') for s in S}
    gone = [c for c in chapters if c in {s.get('chapter') for s in base} and c not in left]
    for c in gone:
        rep.add('참고', '장 "%s"에 장면이 남지 않아 그 장이 목차에서 빠집니다' % titles.get(c, c))
    was, now = covered(base, data), covered(S, data)
    for c in chapters:
        if (c in was) != (c in now) and c in left:
            rep.add('참고', '장 "%s": %s → 뒤 장면의 번호가 바뀝니다' % (titles.get(c, c), '장면이 둘 이상이 되어 장 표지가 생깁니다' if c in now else '장면이 하나만 남아 장 표지가 빠집니다(장 번호는 그 장면에 표시)'))
    for hl in data.get('highlights') or []:
        sec = hl.get('section')
        b = deck_scene_for(base, sec) if sec else None
        if b and not deck_scene_for(S, sec):
            where = '그 장의 시작으로' if b.get('chapter') in left else '그 장이 없어져 슬라이드 표지로'
            rep.add('권장', '포트폴리오 페이지 기능 "%s"의 [슬라이드 열기]가 연결된 장면이 빠졌습니다 → %s 이어집니다' % (hl.get('title', sec), where))
    if applied or removed:
        rep.add('참고', '고친 장면 %d개 · 숨긴 장면 %d개를 반영했습니다' % (len(applied), len(removed)))
    return S, base


# ── 파일 ──
def load_json(path, what):
    try:
        return json.loads(path.read_bytes().decode('utf-8-sig')), None
    except (UnicodeDecodeError, ValueError) as e:
        if isinstance(e, json.JSONDecodeError):
            return None, '%s의 JSON 문법 오류: %d번째 줄 %d번째 칸 — %s' % (what, e.lineno, e.colno, e.msg)
        return None, '%s를 읽지 못함(UTF-8 아님?): %s' % (what, e)
    except OSError as e:
        return None, '%s를 읽지 못함: %s' % (what, e)


def paths(pid):
    return ROOT / 'data' / 'projects' / ('%s.json' % pid), ROOT / 'src' / pid / EDITS


def load_edits(pid, rep):
    ep = paths(pid)[1]
    if not ep.exists():
        return None, False
    e, err = load_json(ep, 'src/%s/%s' % (pid, EDITS))
    if err:
        rep.add('필수', err + ' → 고친 내용을 반영하지 않았습니다(슬라이드는 마지막으로 반영한 상태 그대로)')
        return None, True
    if not isinstance(e, dict) or e.get('schemaVersion') != VERSION:
        rep.add('필수', 'src/%s/%s의 schemaVersion이 %s가 아닙니다(%r) → 반영하지 않았습니다' % (pid, EDITS, VERSION, e.get('schemaVersion') if isinstance(e, dict) else e))
        return None, True
    # editModePortfolio(포트폴리오 페이지 편집 모드에서 고친 글)·deckText(슬라이드 편집 모드)는 이 스크립트가 아니라 portfolio-edits.py apply가 data에 반영합니다(이 포크 전용)
    where = 'src/%s/%s ' % (pid, EDITS)
    for m in unknown(e, 'top', where + '맨 위의 ') + [m for h in (e['hide'] if isinstance(e.get('hide'), list) else []) for m in unknown(h, 'hide', where + 'hide의 ')]:
        rep.add('권장', m)
    if e.get('arrange') is not None and not isinstance(e['arrange'], list):
        rep.add('권장', where + '맨 위의 arrange는 [{"key", "place", …}] 목록이어야 합니다 → 배치를 쓰지 않았습니다')
        e = dict(e, arrange=[])
    if e.get('portfolio') not in (None, {}, []):
        rep.add('참고', 'portfolio(포트폴리오 페이지 고치기)는 아직 지원하지 않아 무시했습니다')
    return e, False


def write_deck(dp, data, raw, bom):
    span = top_value_span(raw, 'deck')
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = dump(data['deck'], 1).replace('\n', nl)
    new = raw[:span[0]] + text + raw[span[1]:] if span else json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    if json.loads(new) != data:                                    # 끼워 넣은 결과가 의도와 다르면 쓰지 않음(예: 최상위 "deck" 키가 둘)
        raise ValueError('data JSON에 deck을 끼워 넣은 결과를 확인하지 못했습니다(최상위 "deck" 키가 둘 이상인가요?) → /portfolio-build로 data를 다시 만드세요')
    write_text(dp, new, bom)


def run_apply(pid, write):
    rep = Report(pid)
    try:
        _run_apply(pid, write, rep)
    except Exception as e:                                        # 예상 못 한 입력: 트레이스백 대신 사람 말로, data는 쓰기 전이라 그대로
        rep.add('필수', '스크립트가 처리하지 못했습니다(%s: %s) → data는 바꾸지 않았습니다. 고치기 파일을 /portfolio-edit로 되돌리거나 유지관리자에게 알려 주세요' % (type(e).__name__, e))
    return rep


def doc_of(pid, data):
    md = ROOT / 'src' / pid / (data.get('doc') or '')
    return Doc(md.read_bytes().decode('utf-8-sig', errors='replace')) if data.get('doc') and md.is_file() else None


def _run_apply(pid, write, rep):
    dp, ep = paths(pid)
    if not dp.exists():
        rep.add('필수', 'data/projects/%s.json이 없습니다 → 먼저 /portfolio-build' % pid)
        return
    rawb = dp.read_bytes()
    bom = rawb.startswith(b'\xef\xbb\xbf')
    raw = rawb.decode('utf-8-sig')                                 # 줄 끝(CRLF/LF)을 그대로 읽어 그대로 씀
    data = json.loads(raw)
    deck = data.get('deck')
    if not (isinstance(data.get('schemaVersion'), int) and data['schemaVersion'] >= 2 and isinstance(deck, dict) and deck.get('slides')):
        if ep.exists():
            rep.add('필수', '슬라이드 데이터(deck)가 없는 예전 데이터입니다 → 먼저 /portfolio-build를 실행해야 고친 장면을 반영할 수 있습니다')
        return
    edits, broken = load_edits(pid, rep)
    if broken:                                                     # 고치기 파일이 깨졌으면 data를 건드리지 않음(마지막 반영 상태 유지)
        return
    doc = doc_of(pid, data)
    if doc is None and edits and (edits.get('pin') or edits.get('hide')):
        rep.add('필수', '프로젝트 문서 src/%s/%s를 찾지 못해 고친 장면을 검사할 수 없습니다 → 반영하지 않았습니다(문서 이름을 바꿨다면 먼저 /portfolio-build)' % (pid, data.get('doc') or '?'))
        return
    slides, base = apply_edits(data, edits, doc, rep)
    new_deck = dict(deck)
    chapter_options = (edits or {}).get('chapterOptions', {})
    if not (isinstance(chapter_options, dict) and
            all(isinstance(option, dict) and set(option) <= {'hideSceneTabs'} and
                all(isinstance(value, bool) for value in option.values()) for option in chapter_options.values())):
        rep.add('필수', 'chapterOptions는 {"장 key": {"hideSceneTabs": true/false}}여야 합니다 → 반영하지 않았습니다')
        return
    new_deck['chapters'] = copy.deepcopy(deck.get('chapters') or [])
    unknown_chapters = set(chapter_options) - {chapter.get('key') for chapter in new_deck['chapters']}
    if unknown_chapters:
        rep.add('필수', 'chapterOptions의 장이 없습니다: %s → 반영하지 않았습니다' % ', '.join(sorted(unknown_chapters)))
        return
    for chapter in new_deck['chapters']:
        chapter.pop('hideSceneTabs', None)
        chapter.update(chapter_options.get(chapter.get('key'), {}))
    retro = copy.deepcopy(deck.get('retro') or {})
    retro.pop('hideAchieved', None)
    retro.pop('omitPairs', None)
    if edits and 'retro' in edits:
        requested = edits['retro']
        omitted = requested.get('omitPairs', []) if isinstance(requested, dict) else None
        if not (isinstance(requested, dict) and set(requested) <= {'hideAchieved', 'omitPairs'} and
                ('hideAchieved' not in requested or isinstance(requested['hideAchieved'], bool)) and
                isinstance(omitted, list) and
                all(isinstance(n, int) and not isinstance(n, bool) and n >= 1 for n in omitted) and
                len(omitted) == len(set(omitted))):
            rep.add('필수', 'retro는 hideAchieved(bool)와 omitPairs(중복 없는 1부터의 행 번호 배열)여야 합니다 → 반영하지 않았습니다')
            return
        retro.update(requested)
    if retro:
        new_deck['retro'] = retro
    else:
        new_deck.pop('retro', None)
    aliases = {}
    retained = {s.get('key') for s in slides}
    original = {s.get('key') for s in base}
    for h in (edits or {}).get('hide') or []:
        if not isinstance(h, dict) or 'into' not in h:
            continue
        old, target = h.get('key'), h['into']
        if not key_ok(old) or not key_ok(target) or old == target or target not in retained:
            rep.add('필수', 'hide "%s"의 into "%s"는 남아 있는 다른 장면 key여야 합니다 → 반영하지 않았습니다' % (old, target))
            return
        if old in original and old not in retained:
            aliases[old] = target
    if aliases:
        new_deck['aliases'] = aliases
    else:
        new_deck.pop('aliases', None)
    if slides == base:
        new_deck['slides'] = base
        new_deck.pop('base', None)
        new_deck.pop('applied', None)
    else:
        new_deck['slides'] = slides
        new_deck['base'] = base
        new_deck['applied'] = digest(slides)
    chapters = [chapter.get('key') for chapter in new_deck['chapters']]
    n0 = scene_count(base, data)
    n1 = scene_count(slides, dict(data, deck=new_deck))
    if n1 > 40 and n1 > n0:
        rep.add('참고', '장면이 약 %d장이 됩니다(권장 30~40장, 고치기 전 약 %d장). 코드가 길면 더 늘 수 있습니다' % (n1, n0))
    if new_deck == deck:
        if edits is not None:
            rep.add('참고', '바뀐 것 없음')
        return
    data['deck'] = new_deck
    if write:
        write_deck(dp, data, raw, bom)
        rep.add('참고', 'data/projects/%s.json의 슬라이드를 갱신했습니다' % pid)
    else:
        rep.add('참고', '(check) 반영하면 슬라이드가 바뀝니다')


def all_ids():
    return sorted(p.stem for p in (ROOT / 'data' / 'projects').glob('*.json'))


def current(pid):
    dp, ep = paths(pid)
    data = json.loads(dp.read_bytes().decode('utf-8-sig'))
    deck = data.get('deck') or {}
    cur = deck.get('slides') or []
    base = deck['base'] if deck.get('base') is not None and deck.get('applied') == digest(cur) else cur
    edits = {'schemaVersion': VERSION, 'pin': [], 'hide': []}
    if ep.exists():
        e, err = load_json(ep, 'src/%s/%s' % (pid, EDITS))
        if err:
            raise SystemExit(err + ' → 먼저 고치거나 지운 뒤 다시 실행하세요')
        if not isinstance(e, dict) or e.get('schemaVersion') != VERSION:
            raise SystemExit('src/%s/%s의 schemaVersion이 %s가 아닙니다' % (pid, EDITS, VERSION))
        edits = e
    edits.setdefault('pin', [])
    edits.setdefault('hide', [])
    if not isinstance(edits['pin'], list) or not isinstance(edits['hide'], list):
        raise SystemExit('src/%s/%s의 pin·hide가 배열이 아닙니다 → 먼저 고치거나 지운 뒤 다시 실행하세요' % (pid, EDITS))
    if not isinstance(edits.get('arrange', []), list):
        raise SystemExit('src/%s/%s의 arrange가 배열이 아닙니다 → 먼저 고치거나 지운 뒤 다시 실행하세요' % (pid, EDITS))
    return data, cur, base, edits, ep


def save_edits(ep, edits):
    if not edits.get('arrange'):                                   # 빈 목록은 적지 않음(배치를 안 쓰는 파일은 예전 모양 그대로)
        edits.pop('arrange', None)
    ep.parent.mkdir(parents=True, exist_ok=True)
    write_text(ep, dump(edits) + '\n')


def hkey(h):
    return h if isinstance(h, str) else (h.get('key') if isinstance(h, dict) else None)


def norm_key(raw, known):
    """장면 인자 → key. #s=·s=·d- 접두를 떼고, 없으면 나뉜 장면 접미(-2·-t1)를 뗌"""
    k = re.sub(r'^(?:#?s=)?d-', '', raw.strip())
    if k in known:
        return k
    stem = re.sub(r'-(\d+|t\d+)$', '', k)
    if stem != k and stem in known:
        print('나뉜 장면 d-%s → 장면 d-%s로 봅니다' % (k, stem))
        return stem
    return k


def copy_slide(s):
    return {k: copy.deepcopy(v) for k, v in s.items() if k in SLIDE_FIELDS}


def main():
    ap = argparse.ArgumentParser(description='장면 고치기 적용(schema.md 「장면 고치기 파일」)')
    ap.add_argument('cmd', choices=['apply', 'check', 'show', 'pin', 'add', 'hide', 'arrange', 'undo'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--as', dest='as_key')
    ap.add_argument('--after')
    ap.add_argument('--into')
    for f, ok in ARRANGE.items():
        ap.add_argument('--' + f, choices=ok)
    ap.add_argument('--auto', action='store_true')
    a = ap.parse_args()
    if a.cmd in ('apply', 'check'):
        ids = all_ids() if a.all else a.args
        if not ids:
            ap.error('폴더 이름 또는 --all')
        errors = 0
        for pid in ids:
            rep = run_apply(pid, a.cmd == 'apply')
            if rep.lines or rep.review:
                rep.show()
            errors += rep.errors
        print('필수 %d건' % errors if errors else '완료')
        return 1 if errors else 0
    if not a.args:
        ap.error('폴더 이름이 필요합니다')
    pid = a.args[0]
    if not paths(pid)[0].exists():
        print('data/projects/%s.json이 없습니다' % pid)
        return 1
    data, cur, base, edits, ep = current(pid)
    if not cur:
        print('슬라이드 데이터(deck)가 없습니다 → 먼저 /portfolio-build')
        return 1
    if a.cmd == 'undo' and a.all:
        n = len(edits['pin']) + len(edits['hide']) + len(edits.get('arrange') or [])
        edits['pin'], edits['hide'], edits['arrange'] = [], [], []
        save_edits(ep, edits)
        print('고친 것 %d개를 모두 지웠습니다 → apply로 반영' % n)
        return 0
    if len(a.args) < 2:
        ap.error('장면이 필요합니다(주소 #s=d-<key>의 <key>)')
    known = {s.get('key') for s in cur + base if isinstance(s, dict)} | {x.get('key') for x in edits['pin'] if isinstance(x, dict)} | {hkey(h) for h in edits['hide']} | {hkey(x) for x in edits.get('arrange') or []}
    key = norm_key(a.args[1], known) if a.cmd != 'add' else re.sub(r'^(?:#?s=)?d-', '', a.args[1].strip())
    pin_of = lambda k: next((x for x in edits['pin'] if isinstance(x, dict) and x.get('key') == k), None)

    # 항목마다 어느 장면에 닿는지는 apply와 같은 코드로 구함 → 다시 빌드로 key가 바뀌어도 보이는 것과 되돌리는 것이 같은 항목
    seen = Report(pid)
    try:
        apply_edits(data, edits, doc_of(pid, data), seen)
    except Exception:                                              # 망가진 항목: 거기까지 찾은 것만 쓰고 나머지는 key 그대로
        pass
    homes = seen.homes
    live = {s.get('key') for s in base if isinstance(s, dict)} | {x.get('key') for x in edits['pin'] if isinstance(x, dict)}
    under = lambda k: find(base, homes['pin'].get(k) or k)         # 그 장면 밑의 빌드 장면

    def lands(kind, k):
        """장면 k에 닿는 숨김·배치 항목(실제로 반영되는 것이 맨 앞). k라는 장면이 없으면 예전 key로 부른 것"""
        out = [x for x in edits.get(kind) or [] if homes[kind].get(hkey(x), hkey(x)) == k or (k not in live and hkey(x) == k)]
        return sorted(out, key=lambda x: homes[kind].get(hkey(x)) != k)

    if a.cmd in ('arrange', 'show', 'undo') and pin_of(key) is None:   # 고친 장면 밑의 빌드 key로 불러도 그 고친 장면
        key = next((k for k, b in homes['pin'].items() if b == key), key)
    if a.cmd == 'arrange':
        old = lands('arrange', key)
        rest = [x for x in edits.get('arrange') or [] if x not in old]
        if a.auto:
            if not old:
                print('장면 "%s"는 이미 자동 배치입니다' % key)
                return 0
            edits['arrange'] = rest
            save_edits(ep, edits)
            print('장면 "%s"의 배치를 자동으로 되돌렸습니다 → apply로 반영' % key)
            return 0
        want = {f: getattr(a, f) for f in ARRANGE if getattr(a, f)}
        now, b = pin_of(key) or find(cur, key) or find(base, key), under(key)   # 아직 apply하지 않은 고친 장면·새 장면도
        if not want or not now:
            print('--place · --ratio · --visuals 중 하나 이상(또는 --auto)이 필요합니다' if now else '장면 "%s"가 없습니다' % key)
            return 1
        was = next((o for o in old if isinstance(o, dict)), {})
        x = dict({f: was.get(f) for f in ARRANGE}, **want)
        if want.get('place') in ('top', 'bottom') and not a.ratio:  # 위아래로 옮기면 예전에 고른 폭은 뜻이 없음
            x['ratio'] = None
        x = {f: v for f, v in x.items() if v is not None}
        frm = {'from': anchor_of(b)} if b else {'from': was['from']} if was.get('from') else {}
        moved = {k: h for k, h in homes['arrange'].items() if k != h}   # key가 바뀐 다른 장면의 항목은 지금 key로 고쳐 적음(같은 key가 둘이 되지 않게)
        rest = [x_ for x_ in rest if hkey(x_) in homes['arrange'] or hkey(x_) not in moved.values()]
        rest = [dict(x_, key=moved[hkey(x_)], **{'from': anchor_of(under(moved[hkey(x_)]))}) if hkey(x_) in moved else x_ for x_ in rest]
        edits['arrange'] = rest + [dict({'key': key}, **dict(frm, **x))]
        save_edits(ep, edits)
        print('장면 "%s"의 배치: %s → apply로 반영' % (key, ' · '.join('%s=%s' % i for i in x.items())))
        for m in usable_arrange(x, now)[1]:
            print('[권장] ' + m)
        return 0
    if a.cmd == 'show':
        c, b = find(cur, key), under(key)
        if not c and not b:
            print('장면 "%s"가 없습니다. 장면 key: %s' % (key, ', '.join(str(s.get('key', '')) for s in cur)))
            return 1
        print(json.dumps({'scene': 'd-%s' % key, 'edited': bool(c and c.get('edited')), 'group': (pin_of(key) or {}).get('group'),
                          'arrange': {f: v for x in lands('arrange', key)[:1] if isinstance(x, dict) for f, v in x.items() if f in ARRANGE} or '자동',
                          'now': c, 'build': b if b != c else '(지금과 같음)'}, ensure_ascii=False, indent=2))
        return 0
    if a.cmd == 'add':
        after = norm_key(a.after or '', known) if a.after else None
        ref = find(cur, after) if after else None
        if not ref:
            print('--after <장면>이 필요합니다(새 장면을 놓을 자리, 같은 장)')
            return 1
        if not key_ok(key) or key in known:
            print('새 key "%s"를 쓸 수 없습니다(규칙 위반 또는 이미 있음)' % key)
            return 1
        p = {'key': key, 'after': after, 'chapter': ref.get('chapter'), 'layout': 'overview', 'tab': '',
             'title': {'text': '', 'verbatim': True}, 'lead': None, 'keywords': [], 'sectionPath': [], 'points': [], 'visuals': []}
        edits['pin'].append(p)
        save_edits(ep, edits)
        print('src/%s/%s의 pin[%d]에 빈 새 장면 "%s"를 넣었습니다. sectionPath·title·visuals·points를 채운 뒤 apply로 반영:' % (pid, EDITS, len(edits['pin']) - 1, key))
        print(dump(p))
        return 0
    if a.cmd == 'pin':
        src = find(cur, key)
        if not src:
            print('장면 "%s"가 없습니다' % key)
            return 1
        if a.as_key:                                              # 나누기: 원래 장면도 고정(안 하면 겹침 막기가 원래 장면을 뺌) + 두 항목을 한 묶음으로
            nk = re.sub(r'^(?:#?s=)?d-', '', a.as_key.strip())
            if not key_ok(nk) or nk in known:
                print('새 key "%s"를 쓸 수 없습니다(규칙 위반이거나 슬라이드·고치기 파일·숨김 목록에 이미 있음)' % nk)
                return 1
            o = pin_of(key)
            if o is None:
                o = copy_slide(src)
                b = find(base, key)
                if b:
                    o['from'] = anchor_of(b)
                edits['pin'].append(o)
                print('원래 장면 "%s"도 함께 고정했습니다(pin[%d])' % (key, len(edits['pin']) - 1))
            group = o.get('group') or 'split-%s' % nk
            o['group'] = group
            p = copy_slide(src)
            p['key'], p['after'], p['group'] = nk, key, group
        else:
            if pin_of(key) is not None and key not in homes['pin']:
                print('고친 장면 "%s"가 지금 슬라이드에 반영되지 않고 있습니다(원래 장면의 절 제목이 바뀜) → 먼저 undo로 되돌린 뒤 다시 고치세요' % key)
                return 1
            if pin_of(key) is not None:
                print('이미 고친 장면입니다 → src/%s/%s의 pin에서 바로 고치세요' % (pid, EDITS))
                return 0
            b = find(base, key)
            p = copy_slide(src)
            if b:
                p['from'] = anchor_of(b)
        edits['pin'].append(p)
        save_edits(ep, edits)
        print('src/%s/%s의 pin[%d]에 "%s"를 넣었습니다. 고친 뒤 apply로 반영:' % (pid, EDITS, len(edits['pin']) - 1, p['key']))
        print(dump(p))
        return 0
    if a.cmd == 'hide':
        group = None
        if a.into:                                                # 합치기: 남길 장면도 고정 + 한 묶음
            into = norm_key(a.into, known)
            if into == key:
                print('숨길 장면과 남길 장면이 같습니다')
                return 1
            keep = pin_of(into)
            if keep is None:
                src = find(cur, into)
                if not src:
                    print('남길 장면 "%s"가 없습니다' % into)
                    return 1
                keep = copy_slide(src)
                b = find(base, into)
                if b:
                    keep['from'] = anchor_of(b)
                edits['pin'].append(keep)
                print('남길 장면 "%s"를 고정했습니다(pin[%d]) → 그 pin에 숨길 장면의 그림·요점을 옮겨 넣으세요' % (into, len(edits['pin']) - 1))
            group = keep.get('group') or 'merge-%s' % into
            keep['group'] = group
        pin = pin_of(key)
        if pin is not None:
            edits['pin'].remove(pin)
            if not pin.get('from'):
                edits['arrange'] = [x for x in edits.get('arrange') or [] if x not in lands('arrange', key)]   # 그 장면의 배치도 함께(다시 나올 장면이 아님)
                save_edits(ep, edits)
                print('더한 장면 "%s"를 지웠습니다 → apply로 반영' % key)
                return 0
        b = find(base, key)
        if not b and pin is None:
            print('장면 "%s"가 없습니다' % key)
            return 1
        at = homes['hide'].get(key)                                # 같은 key의 숨김 항목이 닿은 장면
        if at != key:
            was = next((x for x in edits['hide'] if isinstance(x, dict) and x.get('key') == key and not at), {})
            for i, x in enumerate(edits['hide']):
                if hkey(x) == key and at and at != key:            # 다시 빌드로 key가 바뀐 다른 장면을 숨기는 항목 → 지금 key로 고쳐 적음
                    edits['hide'][i] = dict(x, key=at, **{'from': anchor_of(find(base, at))})
            edits['hide'] = [x for x in edits['hide'] if hkey(x) != key]   # 어느 장면에도 닿지 않는 옛 항목(절 제목이 바뀜)은 새 닻으로 바꿈
            h = {'key': key, 'from': anchor_of(b) if b else pin['from']}
            if group or was.get('group'):
                h['group'] = group or was['group']
            if a.into:
                h['into'] = into
            edits['hide'].append(h)
        save_edits(ep, edits)
        print('장면 "%s"를 숨김 목록에 넣었습니다 → apply로 반영' % key)
        return 0
    if a.cmd == 'undo':                                           # 그 장면 + 같은 묶음(나누기·합치기)의 항목을 함께
        hid = lands('hide', key)
        mine = [x for x in edits['pin'] if isinstance(x, dict) and x.get('key') == key] + hid
        groups = {x.get('group') for x in mine if isinstance(x, dict) and x.get('group')}
        grouped = lambda x: isinstance(x, dict) and x.get('group') in groups
        pins = [x for x in edits['pin'] if grouped(x) or (isinstance(x, dict) and x.get('key') == key)]
        hid += [h for h in edits['hide'] if grouped(h) and h not in hid]
        name = lambda kind, x: key if hkey(x) == key else homes[kind].get(hkey(x), hkey(x))
        gone = [x.get('key') for x in pins] + [name('hide', h) for h in hid]
        spots = {key} | set(gone) | {homes['hide'].get(hkey(h)) for h in hid}
        arr = [x for x in edits.get('arrange') or [] if any(x in lands('arrange', k) for k in spots)]   # 고른 배치도 함께
        gone += [name('arrange', x) for x in arr]
        if not gone:
            print('장면 "%s"는 고친 것이 없습니다' % key)
            return 0
        edits['pin'] = [x for x in edits['pin'] if x not in pins]
        edits['hide'] = [h for h in edits['hide'] if h not in hid]
        edits['arrange'] = [x for x in edits.get('arrange') or [] if x not in arr]
        save_edits(ep, edits)
        extra = sorted(set(gone) - {key})
        print('장면 "%s"의 고친 것을 지웠습니다%s → apply로 반영' % (key, '(같은 묶음: %s도 함께)' % ', '.join(extra) if extra else ''))
        return 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
