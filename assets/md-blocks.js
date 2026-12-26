// 프로젝트 문서 md 해석 공용 — doc.html(프로젝트 상세 문서) · project.html(슬라이드)가 common.js 다음에 싣습니다.
//   하는 일: marked 12.0.2(gfm, PF.mdHtml — 한국어 굵은 글씨 보완 포함) → 비활성 <template> → 상대경로(그림·영상) → 제목 slug(PF.slugger) → 제목의 조상 목록 → 원문 블록 찾기
//   <template>에 넣는 이유: 그 안의 내용은 비활성이라 문서 속 이미지(GIF 수십 MB)를 받지 않음(PF.headingsOf와 같은 방식)
//   원문 블록 참조 규칙은 .claude/skills/portfolio-build/schema.md 「슬라이드」: 절 경로(sectionPath) → 그 절 범위(다음 제목 전까지) → kind별 n번째, 지문(fp) 대조
//   이 파일은 글을 만들지 않습니다. 원문 블록을 찾아 그대로 돌려줄 뿐입니다.
(() => {
  const isRelative = (u) => u && !/^([a-z][a-z0-9+.-]*:|#|\/)/i.test(u);
  const decode = (u) => { try { return decodeURI(u); } catch (_) { return u; } };

  // md → { frag, headings: [{ el, level, text, id, parents }] }. 상대경로는 src/<폴더>/… 로 바꾸고 원래 값은 data-md-src에 둠
  function parse(md, id) {
    // CDN이 막혀 marked를 받지 못했으면 이유를 말하고 멈춤(부르는 쪽이 안내 화면으로 바꿈)
    if (!window.marked) throw new Error('Markdown 해석 라이브러리(marked)를 불러오지 못했습니다 — 네트워크에서 cdn.jsdelivr.net에 연결되는지 확인해 주세요');
    const tpl = document.createElement('template');
    tpl.innerHTML = PF.mdHtml(md);
    const frag = tpl.content;
    frag.querySelectorAll('img[src], video[src], source[src]').forEach((el) => {
      const s = el.getAttribute('src');
      if (isRelative(s)) { el.dataset.mdSrc = s; el.setAttribute('src', PF.srcPath(id, decode(s))); }
    });
    frag.querySelectorAll('video[poster]').forEach((el) => { const s = el.getAttribute('poster'); if (isRelative(s)) el.setAttribute('poster', PF.srcPath(id, decode(s))); });
    // 제목 앵커(GitHub 규칙). 링크 분류·각주가 섞이기 전의 원문 제목 글자로 계산(첫 H1 포함 같은 순서)
    const slug = PF.slugger();
    const stack = [];
    const headings = [...frag.querySelectorAll('h1, h2, h3, h4, h5, h6')].map((el) => {
      const text = el.textContent.trim();
      const h = { el, level: +el.tagName[1], text, id: slug(text) };
      el.id = h.id;
      while (stack.length && stack[stack.length - 1].level >= h.level) stack.pop();
      h.parents = stack.slice();
      stack.push(h);
      return h;
    });
    return { frag, headings, md, index: null };
  }

  // [포크] 슬라이드 전용 HTML 그림: ```html 코드 블록 안에 <!-- deck-only --> 줄이 있음. 상세 문서(doc.js)는 이 블록을 빼고, 슬라이드는 visuals kind "html"로 그림
  const DECK_ONLY_HTML = /^\s*<!--\s*deck-only\s*-->\s*$/m;
  function isDeckHtml(code) {
    const isHtmlBlock = /\blanguage-html\b/.test(code.className);
    return isHtmlBlock && DECK_ONLY_HTML.test(code.textContent || '');
  }

  // 제목마다 그 절 범위(다음 제목 전까지, 수준 무관)의 블록 목록. 표 안 이미지는 표째로만
  function index(P) {
    if (P.index) return P.index;
    const map = new Map();
    const bucket = () => ({ mermaid: [], code: [], table: [], image: [], html: [] });
    let cur = bucket();
    map.set(null, cur);
    const byEl = new Map(P.headings.map((h) => [h.el, h]));
    const w = document.createTreeWalker(P.frag, NodeFilter.SHOW_ELEMENT);
    for (let el = w.nextNode(); el; el = w.nextNode()) {
      if (byEl.has(el)) { cur = bucket(); map.set(byEl.get(el), cur); continue; }
      if (el.tagName === 'PRE') {
        const code = el.querySelector(':scope > code');
        if (code && /\blanguage-mermaid\b/.test(code.className)) cur.mermaid.push(el);
        else if (code && isDeckHtml(code)) cur.html.push(el);          // [포크] ```html + <!-- deck-only --> = 슬라이드 전용 HTML 그림
        else cur.code.push(el);
      } else if (el.tagName === 'TABLE') cur.table.push(el);
      else if (el.tagName === 'IMG' && !el.closest('table')) cur.image.push(el);
    }
    return (P.index = map);
  }

  // 절 경로 → 일치하는 제목 목록(정확히 일치가 있으면 그것만, 없으면 앞부분 일치). 앞 칸들은 조상에 순서대로 있어야 함
  const tier = (t, want) => (t === want ? 2 : t && want && (t.startsWith(want) || want.startsWith(t)) ? 1 : 0);
  function findSection(P, path) {
    const list = (Array.isArray(path) ? path : [path]).map(PF.normTitle).filter(Boolean);
    if (!list.length) return [];
    const last = list[list.length - 1], anc = list.slice(0, -1);
    let cands = P.headings.map((h) => [h, tier(PF.normTitle(h.text), last)]).filter(([, t]) => t);
    const best = Math.max(0, ...cands.map(([, t]) => t));
    cands = cands.filter(([, t]) => t === best).map(([h]) => h);
    return cands.filter((h) => {
      let i = 0;
      for (const a of h.parents) if (i < anc.length && tier(PF.normTitle(a.text), anc[i])) i++;
      return i === anc.length;
    });
  }

  // 지문: code·mermaid = 첫 번째 비어 있지 않은 줄(60자), table = 머리 칸 글자를 |로
  //   60자로 자른 자리가 빈칸이면 그 빈칸도 뗌 — 데이터에 끝 빈칸이 있든 없든 같은 지문으로 봄(deck-edits.py의 cut60과 같은 규칙)
  const squash = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  const cut60 = (s) => squash(s).slice(0, 60).trimEnd();
  function fpOf(el, kind) {
    if (kind === 'table') { const row = el.querySelector('tr'); return row ? squash([...row.children].map((c) => squash(c.textContent)).join('|')) : ''; }
    const line = (el.textContent || '').split('\n').map((x) => x.trim()).find((x) => x && !(kind === 'mermaid' && x.startsWith('%%')) && !(kind === 'html' && x.startsWith('<!--'))) || '';   // mermaid는 %%{init…}%% 지시 줄, html은 <!-- deck-only --> 주석 줄을 건너뜀
    return cut60(line);
  }
  const fpSame = (a, b, kind) => (kind === 'table' ? squash(a) === squash(b) : cut60(a) === cut60(b));
  const normSrc = (s) => decode(String(s || '')).replace(/^\.\//, '');

  // 원문 블록 하나 찾기. ref = { kind, n?, src?, fp?, sectionPath? }, path = 장면의 sectionPath
  //   → { status: 'ok'|'missing'|'ambiguous'|'changed', el?, heading?, detail }
  function pick(P, ref, path) {
    const where = ref.sectionPath && ref.sectionPath.length ? ref.sectionPath : path;
    const hs = findSection(P, where);
    const label = (Array.isArray(where) ? where : [where]).filter(Boolean).join(' › ');
    if (hs.length === 0) return { status: 'missing', detail: `절 "${label}"` };
    if (hs.length > 1) return { status: 'ambiguous', detail: `절 "${label}" ${hs.length}곳` };
    const h = hs[0], b = index(P).get(h);
    const kind = ref.kind;
    if (!b || !b[kind]) return { status: 'missing', heading: h, detail: `${kind} 종류 없음` };
    let list = b[kind];
    if (kind === 'image') {
      list = list.filter((i) => normSrc(i.dataset.mdSrc || i.getAttribute('src')) === normSrc(ref.src));
      if (list.length > 1 && !ref.n) return { status: 'ambiguous', heading: h, detail: `이미지 ${ref.src} ${list.length}곳` };
    }
    const el = list[(ref.n || 1) - 1];
    if (!el) return { status: 'missing', heading: h, detail: `${label}의 ${kind}${kind === 'image' ? ' ' + ref.src : ' ' + (ref.n || 1) + '번째'}` };
    if (ref.fp && kind !== 'image' && !fpSame(fpOf(el, kind), ref.fp, kind)) return { status: 'changed', el, heading: h, detail: `${label}의 ${kind} ${ref.n || 1}번째: "${fpOf(el, kind)}"` };
    return { status: 'ok', el, heading: h };
  }

  // 그 절 범위의 첫 그림(이미지 → mermaid → 코드 순) — 예전 데이터 자동 구성용
  function firstVisual(P, h) {
    const b = index(P).get(h);
    if (!b) return null;
    if (b.image[0]) return { kind: 'image', el: b.image[0], src: b.image[0].dataset.mdSrc || b.image[0].getAttribute('src') };
    if (b.mermaid[0]) return { kind: 'mermaid', el: b.mermaid[0], n: 1 };
    if (b.code[0]) return { kind: 'code', el: b.code[0], n: 1 };
    return null;
  }

  // ── 절 번호 참조 (이 포크 전용, 2026-11-19) ──
  //   프로젝트 문서 본문의 (3.2)·(4.1~4.4)·(5.2-1)·(4.2의 2단계, 3.4)·3.7절 같은 절 번호와 (`code/X.cs:44`) 같은 파일:줄 참조.
  //   상세 문서(doc.js)는 링크로 바꾸고, 슬라이드(project-deck.js)는 괄호째 숨깁니다. 문서 md는 그대로 둡니다.
  const SECTION_NUMBER = String.raw`\d+(?:\.\d+)+(?:-\d+)?`;
  const SECTION_RANGE = String.raw`${SECTION_NUMBER}(?:\s*\\?[~∼〜]\s*${SECTION_NUMBER})?`;
  const SECTION_ITEM = String.raw`${SECTION_RANGE}(?:절|장)?(?:의\s*[^()<>,·]{1,15}?)?`;
  const LINE_RANGE = String.raw`\d+(?:[-~]\d+)?`;
  const FILE_PATH = String.raw`code\/[\w.\/-]+?\.\w+(?::${LINE_RANGE}(?:,\s?${LINE_RANGE})*)?`;
  const FILE_ITEM = String.raw`(?:\x60|<code[^>]*>)?${FILE_PATH}(?:\x60|<\/code>)?`;
  const REF_ITEM = `(?:${SECTION_ITEM}|${FILE_ITEM})`;
  const REF_SEPARATOR = String.raw`\s*(?:,|·|&middot;|\/)\s*`;
  const PAREN_REF = new RegExp(String.raw`\s*\(\s*${REF_ITEM}(?:${REF_SEPARATOR}${REF_ITEM})*\s*\)`, 'g');
  const SECTION_NUMBER_GLOBAL = new RegExp(SECTION_NUMBER, 'g');

  /** 제목 앞 번호(3.2·1.2.1·5.2-1) → 제목 id. 점이나 하이픈이 없는 번호(장 "1. 개요")는 넣지 않음. 참조 링크·숨김이 실제 절인지 가릴 때 씀. */
  function sectionNumbers(P) {
    const numbers = new Map();
    for (const heading of P.headings) {
      const number = /^(\d+(?:[.-]\d+)+)\.?\s/.exec(heading.text)?.[1];
      if (number === undefined) continue;
      if (numbers.has(number)) continue;
      numbers.set(number, heading.id);
    }
    return numbers;
  }

  /** 글(md 원문·HTML 모두)에서 괄호째 참조를 지움. 괄호 안 절 번호가 하나라도 numbers에 없으면(버전 17.3.0 등) 그대로 둠. */
  function dropRefs(text, numbers) {
    if (!text || numbers === undefined) return text;
    return String(text).replace(PAREN_REF, (found) => {
      const withoutFiles = found.replace(new RegExp(FILE_ITEM, 'g'), '');
      const cited = withoutFiles.match(SECTION_NUMBER_GLOBAL) || [];
      const isEveryCitedSection = cited.every((number) => numbers.has(number));
      return isEveryCitedSection ? '' : found;
    });
  }

  // 문서 안 링크 → 이 사이트에서 열리는 주소와 여는 방법(결정 F10). doc.html과 슬라이드에 옮겨 온 표가 같은 규칙을 씀
  //   메일: 그대로 · 바깥 주소: 새 탭 · 다른 프로젝트의 문서(../<폴더>/*.md): 그 상세 문서를 새 탭 · 그 밖의 상대 파일: 원문 파일을 새 탭
  //   같은 문서의 절(#절, <이 문서>.md#절): 상세 문서에서는 같은 탭 이동, 슬라이드(outside)에서는 상세 문서의 그 절을 새 탭
  function classifyLink(a, { id, doc, outside = false }) {
    const h = a.getAttribute('href') || '';
    if (/^mailto:/i.test(h)) return;
    const toSelf = (frag) => {
      if (!outside) return a.setAttribute('href', frag || '#top');
      a.setAttribute('href', PF.docUrl(id) + frag);
      PF.markNewTab(a);
    };
    if (h.startsWith('#')) { if (outside) toSelf(h); return; }
    if (h.startsWith('/') || /^[a-z][a-z0-9+.-]*:/i.test(h)) return PF.markNewTab(a);
    if (!h) return;
    const [, raw, query, frag] = /^([^?#]*)(\?[^#]*)?(#.*)?$/s.exec(h).map((x) => x || '');
    // 칸마다 따로 풀어야 파일 이름 속 %23(#)·%3F(?)도 원래 글자로 돌아감(srcPath가 다시 감쌈)
    const path = raw.split('/').map((x) => { try { return decodeURIComponent(x); } catch { return x; } }).join('/').replace(/^\.\//, '');
    if (!path || path === doc) return toSelf(frag);
    const other = /^\.\.\/(?!\.\.?\/)([^/]+)\/[^/]+\.md$/i.exec(path);
    a.setAttribute('href', other ? PF.docUrl(other[1]) + frag : PF.srcPath(id, path) + query + frag);
    PF.markNewTab(a);
  }

  // ── Mermaid 설정과 배치(두 페이지 공용) ──
  //   배치는 기본(dagre). 선이 많이 꼬이는 그림만 문서의 그 그림 첫 줄에 %%{init: {"layout": "elk"}}%% 를 적으면 ELK로 배치합니다
  //   (docs/3-writing.md). 적은 그림이 있을 때만 배치 도구(압축 약 0.5MB)를 받고, 받지 못하면 그 설정만 기본 배치로 바꿔 그립니다
  //   — 도구 없이 elk를 그대로 두면 상태 다이어그램 등은 오류로 아예 그려지지 않기 때문입니다.
  const ELK_URL = 'https://cdn.jsdelivr.net/npm/@mermaid-js/layout-elk@0.1.7/dist/mermaid-layout-elk.esm.min.mjs';
  const ELK = /(["']?)\b(layout|defaultRenderer)\1(\s*:\s*)(["']?)elk(?:\.\w+)?\4/g;
  const CONFIG = /%%\{[\s\S]*?\}%%|^\s*---[ \t]*\n[\s\S]*?\n[ \t]*---/g;   // 설정이 적히는 곳(지시 줄·머리글)만 봄 — 그림 속 글자의 'layout: elk'는 건드리지 않음
  const wantsElk = (text) => (String(text).match(CONFIG) || []).some((c) => c.search(ELK) >= 0);
  const withoutElk = (text) => text.replace(CONFIG, (c) => c.replace(ELK, (m, q, key, colon, v) => `${q}${key}${q}${colon}${v}${key === 'layout' ? 'dagre' : 'dagre-wrapper'}${v}`));
  let elk = null;                                                      // 한 번만 받음 → true(쓸 수 있음) | false
  function loadElk() {
    elk ??= Promise.race([
      import(ELK_URL).then(async ({ default: layouts }) => {
        await Promise.all(layouts.map((l) => l.loader()));              // 실제 배치 코드(따로 나뉜 파일)까지 받아 봄
        mermaid.registerLayoutLoaders(layouts);
        return true;
      }).catch((err) => { console.warn('[mermaid] ELK 배치 도구를 받지 못해 기본 배치로 그립니다:', err?.message || err); return false; }),
      new Promise((r) => setTimeout(r, 8000, false)),
    ]);
    return elk;
  }
  function mermaidInit(extra = {}) {
    window.mermaid?.initialize({ startOnLoad: false, theme: 'default', look: 'classic', layout: 'dagre', securityLevel: 'loose', fontFamily: 'Pretendard, sans-serif', ...extra });
  }
  // 다이어그램 원문들 → { texts: 그대로 그릴 수 있는 원문들, elk: ''(쓰지 않음) | 'ok' | 'fallback'(받지 못해 기본 배치) }
  async function mermaidTexts(texts) {
    if (!window.mermaid || !texts.some(wantsElk)) return { texts, elk: '' };
    const ok = await loadElk();
    return { texts: ok ? texts : texts.map(withoutElk), elk: ok ? 'ok' : 'fallback' };
  }

  function svgLinks(root) {                                            // Mermaid click 링크도 바깥 주소는 새 탭
    root.querySelectorAll('a[href], a[*|href]').forEach((a) => {
      const h = a.getAttribute('href') || a.getAttribute('xlink:href') || '';
      if (/^https?:/i.test(h)) { a.setAttribute('target', '_blank'); a.setAttribute('rel', 'noopener'); }
    });
  }

  // 클래스 다이어그램의 노트(note for …) 글자색: Mermaid가 바탕만 테마의 노트 색으로 칠하고 글자는 일반 상자 색을 써서
  //   neutral 테마(진한 회색 바탕)에서 읽히지 않음 → 바탕 밝기를 보고 흰색·검은색 중 잘 보이는 쪽으로. 문서에 붙은 svg에만 씀(계산된 색을 읽음)
  function noteInk(svg) {
    if (!/^class/.test(svg.getAttribute('aria-roledescription') || '')) return;
    svg.querySelectorAll('g.node[id]').forEach((g) => {
      if (!/(^|-)note\d+$/.test(g.id)) return;
      const box = g.querySelector('.label-container path, .label-container rect, .label-container polygon, rect.label-container, polygon.label-container');
      const rgb = box && getComputedStyle(box).fill.match(/^rgba?\(([\d.]+), ?([\d.]+), ?([\d.]+)/);
      if (!rgb) return;
      const [r, gr, b] = rgb.slice(1).map((v) => { const c = v / 255; return c <= .03928 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; });
      const ink = .2126 * r + .7152 * gr + .0722 * b < .179 ? '#fff' : '#111';   // .179: 흰색·검은색의 명암비가 같아지는 밝기
      g.querySelectorAll('.nodeLabel, .nodeLabel p, text').forEach((t) => { t.style.setProperty('color', ink, 'important'); t.style.setProperty('fill', ink, 'important'); });
    });
  }

  PF.md = { mermaidInit, mermaidTexts, svgLinks, noteInk, parse, index, isDeckHtml, findSection, pick, fpOf, firstVisual, classifyLink, isRelative, decode, sectionNumbers, dropRefs, SECTION_NUMBER, FILE_PATH };
})();
