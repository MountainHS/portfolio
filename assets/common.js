// 포트폴리오 렌더러 공통 유틸 — index.html(포트폴리오 페이지) · project.html(슬라이드) · doc.html(상세 문서)가 함께 씁니다.
// 데이터: data/portfolio.json, data/projects/<폴더 이름>.json(/portfolio-build가 생성), src/<폴더>/<프로젝트 문서>.md
// 이 파일은 글을 만들지 않습니다. 화면에 나오는 내용은 모두 위 데이터에서 오고, UI 문구(절 이름·버튼·라벨)는 assets/strings.js의 문구 표(PF.t)에서 옵니다.
// 주석의 설계 근거(docs/design/…의 portfolio-structure·deck-vs-scroll·01 §, R0, 결정 F·Q·# 번호)와 원본 시안(spikes/…)은 템플릿 유지관리용 maintainer 브랜치에 있습니다. 이 레포에 없어도 정상입니다.
const PF = (() => {
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  // 텍스트 필드: HTML 이스케이프 + `백틱` → <code>, **굵게** → <strong>. 코드 조각을 먼저 떼므로 백틱 안의 **는 그대로 남고,
  //   별표 바로 안쪽이 공백이거나 짝이 없는 **(예: 2 ** 3)도 그대로 둠
  const codeSpan = (s) => s.replace(/`([^`]+)`/g, '<code>$1</code>');
  const inline = (s) => esc(s).replace(/`[^`]+`|\*\*(?![\s*])((?:`[^`]+`|(?!\*\*)[^`])+?)(?<!\s)\*\*(?!\*)/g, (m, strong) => (strong === undefined ? codeSpan(m) : `<strong>${codeSpan(strong)}</strong>`));
  const isUrl = (u) => /^https?:\/\//i.test(u || '');
  const shortUrl = (u) => String(u || '').replace(/^https?:\/\/(www\.)?/i, '').replace(/\/$/, '');

  // 오류 문구의 경로는 사람이 읽게 디코딩(src/%EA%B8%B0… → src/기술…). 조각마다 encodeURIComponent로 만들었으므로 조각마다 되돌림(#·& 등 포함)
  const shownPath = (path) => String(path).split('/').map((s) => { try { return decodeURIComponent(s); } catch { return s; } }).join('/');
  async function loadJSON(path) {
    const res = await fetch(path, { cache: 'no-cache' });
    if (!res.ok) throw new Error(`${shownPath(path)} (HTTP ${res.status})`);
    return res.json();
  }
  async function loadText(path) {
    const res = await fetch(path, { cache: 'no-cache' });
    if (!res.ok) throw new Error(`${shownPath(path)} (HTTP ${res.status})`);
    return res.text();
  }

  // src/<폴더>/<상대경로> — 경로 조각마다 인코딩(한글 폴더·파일 이름 대응). 페이지는 모두 레포 루트에 있으므로 상대경로 그대로
  const encodePath = (p) => String(p).split('/').map(encodeURIComponent).join('/');
  const srcPath = (id, rel) => `src/${encodeURIComponent(id)}/${encodePath(String(rel).replace(/^\.\//, ''))}`;
  // 페이지 사이 주소(상대경로, 앞에 / 없음 — 프로젝트 Pages는 /<레포>/ 아래에 있음)
  const projectUrl = (id, sid = '') => `project.html?p=${encodeURIComponent(id)}${sid ? `#s=${sid}` : ''}`;
  const docUrl = (id, anchor = '') => `doc.html?p=${encodeURIComponent(id)}${anchor ? `#${anchor}` : ''}`;
  const homeUrl = './';                                                // "포트폴리오로"가 가는 첫 화면. index.html로 가면 profile.md의 첫 화면 설정을 따르지 않음
  // 보이는 주소(PDF에서 그대로 칠 수 있게): 지금 사이트 주소 + 상대경로. 조각(#…)은 넣지 않음(portfolio-structure §5-4)
  const siteBase = () => `${location.host}${location.pathname.replace(/[^/]*$/, '')}`;
  const visibleUrl = (rel) => { let u = siteBase() + String(rel).replace(/#.*$/, ''); try { u = decodeURI(u); } catch { /* 그대로 */ } return u; };

  const metaValue = (p, label) => (p.meta || []).find((m) => m.label === label)?.value || '';
  const teamLabel = (team) => (team?.type === 'team' ? `${PFStr.t('name.team')}${team.size ? ' · ' + team.size : ''}` : PFStr.t('name.solo'));

  // GitHub와 같은 제목 앵커 규칙(github-slugger). slug는 이 함수만 만듭니다(빌드·Claude가 손으로 계산하지 않음)
  function slugger() {
    const seen = Object.create(null);
    return (text) => {
      const base = String(text).toLowerCase().replace(/[^\p{L}\p{M}\p{N}\p{Pc}\- ]/gu, '').replace(/ /g, '-');
      let slug = base;
      while (seen[slug] !== undefined) { seen[base] += 1; slug = `${base}-${seen[base]}`; }
      seen[slug] = 0;
      return slug;
    };
  }
  // 제목 비교용 정규화 — 백틱·강조 기호·공백 차이 무시
  const normTitle = (t) => String(t || '').replace(/[`*_~]/g, '').replace(/\s+/g, ' ').trim();
  // data의 section(절 제목) → 문서 제목. 규칙(portfolio-structure §3-3): 정규화 → 정확히 일치 → 앞부분 양방향 일치, 여럿이면 문서 순서상 첫 번째
  //   list: [{ text, ... }] 문서 순서. 돌려주는 값: 그 항목 또는 null
  function resolveHeading(list, title) {
    const want = normTitle(title);
    if (!want) return null;
    const norm = list.map((h) => [normTitle(h.text), h]);
    return (norm.find(([t]) => t === want) || norm.find(([t]) => t && (t.startsWith(want) || want.startsWith(t))))?.[1] || null;
  }
  // 슬라이드에서 원문 절(section 글자)에 해당하는 장면 id(포트폴리오 페이지의 [슬라이드 열기]·슬라이드 옛 주소 hl-n 넘기기)
  const KEY_RE = /^[a-z][a-z0-9-]{1,31}$/;
  const keyOk = (k) => KEY_RE.test(k || '') && !/^s-\d+$/.test(k);
  function deckSceneFor(p, section) {
    const want = normTitle(section);
    if (!want || !p.deck?.slides?.length) return '';
    const last = (x) => normTitle((x.sectionPath || []).slice(-1)[0]);
    const find = (list) => list.find((x) => last(x) === want) || list.find((x) => (x.sectionPath || []).some((t) => normTitle(t) === want));
    const sl = find(p.deck.slides);
    if (sl) return keyOk(sl.key) ? `d-${sl.key}` : '';
    // 장면 고치기로 숨긴 장면(빌드 결과 deck.base에만 있음) → 같은 장에 장면이 남아 있으면 그 장(표지, 없으면 첫 장면)
    const hid = find(p.deck.base || []);
    return hid && keyOk(hid.chapter) && p.deck.slides.some((x) => x.chapter === hid.chapter) ? `ch-${hid.chapter}` : '';
  }
  // md → HTML. marked(gfm)를 부르는 곳은 이 함수 하나입니다(프로젝트 상세 문서·슬라이드·제목 목록이 같은 결과를 쓰도록).
  //   한국어 굵은 글씨 보완: CommonMark 규칙은 **"인용"**입니다 · **이름(설명)**와 처럼 닫는 ** 앞이 문장부호이고 바로 뒤에
  //   글자(조사)가 붙으면 굵은 글씨로 보지 않아 별표가 그대로 보입니다. 여는 쪽도 같습니다(글자**"인용"**). 그 두 경우만
  //   굵은 글씨로 받아 주고, 나머지는 marked의 기본 규칙에 맡깁니다(조건에 안 맞으면 아무것도 돌려주지 않음).
  //   취소선은 물결 두 개(~~글자~~)만: gfm 기본은 하나도 받아 '10~20초, 30~40초' 같은 범위 두 개 사이에 줄이 그어집니다.
  const PUNCT = /[\p{P}\p{S}]/u, WORD = /[^\s\p{P}\p{S}]/u;
  let mdReady = false;
  function mdHtml(md) {
    if (!mdReady) {
      mdReady = true;
      marked.use({ tokenizer: {
        del(src) {                                                     // 돌려주지 않으면(undefined) 물결은 글자 그대로
          const m = /^~~(?![\s~])([\s\S]*?[^\s~])~~(?!~)/.exec(src);
          return m ? { type: 'del', raw: m[0], text: m[1], tokens: this.lexer.inlineTokens(m[1]) } : undefined;
        },
      }, extensions: [{
        name: 'strongKo', level: 'inline',
        start(src) { const i = src.indexOf('**'); return i < 0 ? undefined : i; },
        tokenizer(src, tokens) {
          // ** + 안쪽(줄 안, 코드 조각은 통째로, 양 끝은 공백 아님) + **  — 안쪽에 **가 또 있으면 가장 가까운 곳에서 닫음
          const m = /^\*\*(?!\s)((?:`[^`\n]+`|[^`\n])+?)(?<!\s)\*\*(?!\*)/.exec(src);
          if (!m) return undefined;
          const inner = m[1], after = src[m[0].length] || '';
          const last = tokens && tokens[tokens.length - 1];
          const before = last && last.raw ? last.raw.slice(-1) : '';
          const closeFails = PUNCT.test(inner.slice(-1)) && WORD.test(after);    // 닫는 ** : 앞이 문장부호, 뒤가 글자
          const openFails = PUNCT.test(inner[0]) && WORD.test(before);            // 여는 ** : 앞이 글자, 뒤가 문장부호
          if (!closeFails && !openFails) return undefined;
          return { type: 'strongKo', raw: m[0], text: inner, tokens: this.lexer.inlineTokens(inner) };
        },
        renderer(token) { return `<strong>${this.parser.parseInline(token.tokens)}</strong>`; },
      }] });
    }
    return marked.parse(md, { gfm: true });
  }

  // md → 제목 목록(상세 문서와 같은 파이프라인: marked gfm → 제목 textContent → slugger). 제목 목록이 필요한 곳용(원문 블록까지 필요하면 md-blocks.js의 PF.md.parse)
  //   <template>에 넣는 이유: 그 안의 내용은 비활성이라 문서 속 이미지(GIF 수십 MB)를 받지 않음. div에 넣으면 DOM에 붙이지 않아도 이미지를 받기 시작함
  function headingsOf(md) {
    if (!window.marked) return [];
    const box = document.createElement('template');
    box.innerHTML = mdHtml(md);
    const slug = slugger();
    return [...box.content.querySelectorAll('h1, h2, h3, h4, h5, h6')].map((h) => ({ level: +h.tagName[1], text: h.textContent.trim(), id: slug(h.textContent.trim()) }));
  }

  // ── 링크 규칙(F10, portfolio-structure §5): 문서 사이·외부·원문 파일 = 새 탭 + ↗(aria-hidden) + 숨김 "(새 탭)".
  //    같은 문서 안 이동(앵커·목차·건너뛰기·같은 슬라이드 장면)·mailto:·슬라이드 조작 버튼·라이트박스 = 같은 탭(target 없음)
  const ICON = '<svg class="pf-newtab-icon" aria-hidden="true" focusable="false" viewBox="0 0 12 12" width="12" height="12"><path d="M4.5 2.5h5v5M9.5 2.5 3 9" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const NEWTAB = `${ICON}<span class="pf-sr-only pf-newtab-sr">(새 탭)</span>`;
  const NEW_TAB_KINDS = new Set(['external', 'page', 'file']);
  function link({ href, label, kind = 'external', cls = '', attrs = '' }) {
    const nt = NEW_TAB_KINDS.has(kind);
    return `<a${cls ? ` class="${cls}"` : ''} href="${esc(href)}"${nt ? ' target="_blank" rel="noopener"' : ''}${attrs ? ' ' + attrs : ''}>${label}${nt ? NEWTAB : ''}</a>`;
  }
  function markNewTab(a) {                                           // 이미 있는 <a>(md 안 등)에 같은 규칙 적용
    a.target = '_blank'; a.rel = 'noopener';
    if (!a.querySelector('.pf-newtab-icon')) a.insertAdjacentHTML('beforeend', NEWTAB);
  }

  // ── 강조색(profile.md "강조색", theme/theme.css의 --t-accent가 있으면 그 색) → 색 토큰 ──
  //   글자에 쓰는 강조색은 화면 바탕(--t-bg, 없으면 어두운 기본 바탕) 대비 7:1 이상이 되게 바탕 반대쪽(어두운 바탕이면 밝게, 밝은 바탕이면 어둡게)으로,
  //   흰 글자를 올리는 칠은 4.5:1 이상이 되게 어둡게 맞춤. --accent-2 = 강조색의 색상을 보라(285°) 쪽으로 50° 돌린 짝(파랑 → 보라, 주황 → 분홍),
  //   --accent-3 = 같은 쪽으로 95°(광채). theme.css에 --t-accent-2·--t-accent-3이 있으면 그 색
  //   흰 종이에 찍는 A4 인쇄(포트폴리오 페이지·상세 문서)는 '-p'가 붙은 값을 씀(portfolio.css·doc.css의 @media print). 슬라이드는 인쇄도 화면 장면 그대로
  const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const rgbHex = (c) => '#' + c.map((v) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join('').toUpperCase();
  const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);           // t = b 쪽 비율
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  function hueOf(c) {
    const [r, g, b] = c.map((v) => v / 255), max = Math.max(r, g, b), d = max - Math.min(r, g, b);
    if (!d) return null;
    const h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return (h * 60 + 360) % 360;
  }
  function hueShift(c, deg) {                                             // RGB → HSL에서 색상만 돌리고 채도·밝기는 그대로
    const h0 = hueOf(c);
    if (h0 === null) return c;
    const [r, g, b] = c.map((v) => v / 255), max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2;
    const s = (max - min) / (1 - Math.abs(2 * l - 1)), h = ((h0 + deg) % 360 + 360) % 360;
    const C = (1 - Math.abs(2 * l - 1)) * s, X = C * (1 - Math.abs((h / 60) % 2 - 1)), m = l - C / 2;
    const [r1, g1, b1] = h < 60 ? [C, X, 0] : h < 120 ? [X, C, 0] : h < 180 ? [0, C, X] : h < 240 ? [0, X, C] : h < 300 ? [X, 0, C] : [C, 0, X];
    return [r1 + m, g1 + m, b1 + m].map((v) => v * 255);
  }
  const DARK_BG = [10, 10, 13];                                           // 어두운 기본 바탕(--bg #0A0A0D)
  const isHex = (v) => /^#[0-9a-f]{6}$/i.test(v || '');
  function themeTokens(hex, { bg, a2, a3 } = {}) {
    if (!isHex(hex)) return null;
    const A = hexRgb(hex), WHITE = [255, 255, 255], BLACK = [0, 0, 0];
    const BG = isHex(bg) ? hexRgb(bg) : DARK_BG, far = contrast(BG, WHITE) >= contrast(BG, BLACK) ? WHITE : BLACK;
    const fillOf = (c) => { let f = c; for (let t = 0; t <= 1 && contrast(f, WHITE) < 4.5; t += 0.02) f = mix(c, BLACK, t); return f; };   // 흰 글자를 올리는 칠(표 머리·배지·버튼)
    // 인쇄(흰 종이): 글자용 진한 강조색은 흰 바탕 6.5:1·옅은 칠 6:1 이상(작은 글자 4.5:1에 여유)
    const softP = mix(A, WHITE, 0.91), chipP = mix(A, WHITE, 0.82), midP = mix(A, WHITE, 0.45);
    let inkP = A;
    for (let t = 0; t <= 1 && (contrast(inkP, WHITE) < 6.5 || contrast(inkP, softP) < 6); t += 0.02) inkP = mix(A, BLACK, t);
    // 화면: 글자용 강조색은 바탕 7:1·옅은 칠 6:1 이상(바탕 반대쪽 = far로 섞음)
    const dir = ((285 - (hueOf(A) ?? 285) + 540) % 360) - 180 < 0 ? -1 : 1;
    const A2 = isHex(a2) ? hexRgb(a2) : hueShift(A, 50 * dir), A3 = isHex(a3) ? hexRgb(a3) : hueShift(A, 95 * dir);
    const soft = mix(A, BG, 0.84), chip = mix(A, BG, 0.72), mid = mix(A, BG, 0.35);
    const lift = (c) => { let x = c; for (let t = 0; t <= 1 && (contrast(x, BG) < 7 || contrast(x, soft) < 6); t += 0.02) x = mix(c, far, t); return x; };
    const T = { '--accent': A, '--accent-ink': lift(A), '--accent-fill': fillOf(A), '--accent-soft': soft, '--accent-chip': chip, '--accent-mid': mid,
                '--accent-2': A2, '--accent-2-ink': lift(A2), '--accent-2-fill': fillOf(A2), '--accent-3': A3,
                '--accent-ink-p': inkP, '--accent-fill-p': contrast(A, WHITE) >= 4.5 ? A : inkP, '--accent-soft-p': softP, '--accent-chip-p': chipP, '--accent-mid-p': midP };
    return Object.fromEntries(Object.entries(T).map(([k, v]) => [k, rgbHex(v)]));
  }
  // theme/theme.css의 테마 손잡이(없으면 빈 글자)
  const themeVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  function applyTheme(hex) {
    const accent = themeVar('--t-accent');
    const t = themeTokens(isHex(accent) ? accent : hex, { bg: themeVar('--t-bg'), a2: themeVar('--t-accent-2'), a3: themeVar('--t-accent-3') });
    if (t) Object.entries(t).forEach(([k, v]) => document.documentElement.style.setProperty(k, v));
    return t;
  }

  // ── 안내 문구(옛 렌더러와 같은 글) ──
  const FILE_HELP = `<p>이 페이지는 <code>data/</code>와 프로젝트 문서를 불러와 그리기 때문에, 파일을 더블클릭해서는 열리지 않습니다.</p>
      <ol>
        <li>레포 폴더에서 터미널을 열고 아래 명령을 실행한 뒤 <b>http://127.0.0.1:4600</b> 접속
          <pre>python edit-server.py</pre>(Windows에서 안 되면 <code>py edit-server.py</code>, Python이 없으면 아래 명령 — 편집 모드 없이 보기만)
          <pre>powershell -NoProfile -ExecutionPolicy Bypass -File .claude/skills/portfolio-build/serve.ps1</pre></li>
        <li>또는 JetBrains IDE(Rider·WebStorm)에서 <code>index.html</code> 우클릭 → <b>Open in → Browser</b></li>
        <li>또는 Claude Code에게 "미리보기 띄워줘"라고 요청</li>
      </ol>`;
  const noDataHtml = (err) => `<p>Claude Code에서 아래 명령을 실행하면 <code>src/</code>의 프로젝트 문서·스크린샷을 읽어 데이터를 만듭니다.</p>
      <pre>/portfolio-build</pre>
      <p class="pf-note-err">${esc(err?.message || '')}</p>`;
  const isFile = () => location.protocol === 'file:';
  function notice(root, title, bodyHtml) {
    root.innerHTML = `<div class="notice"><h1>${title}</h1>${bodyHtml}</div>`;
  }
  // file:// 로 열면 fetch가 막힌다 → 로컬 서버 안내(흐르는 페이지용. 슬라이드는 안내 장면으로 보여 줌)
  function guardFileProtocol(root) {
    if (!isFile()) return false;
    notice(root, '로컬 서버로 열어 주세요', FILE_HELP);
    return true;
  }
  function noData(root, err) { notice(root, '아직 포트폴리오 데이터가 없습니다', noDataHtml(err)); }

  // ── 빌드한 뒤 바뀐 문서 알림: 내 PC의 미리보기에서만, 화면에 겹쳐 띄우는 한 줄(인쇄·PDF·PPTX·점검 결과에는 없음) ──
  //   data/built-from.txt = 빌드가 push-check.sh stamp로 적은 문서 지문(한 줄에 `<지문> <경로>`). 지금 문서로 같은 지문을 내어 비교합니다.
  //   지문 = CR을 뺀 내용의 git 번호(git hash-object와 같은 값). 지문 파일이나 그 줄이 없으면(예전 레포) 아무것도 하지 않습니다.
  const isLocal = () => /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
  async function gitId(buf) {
    const body = new Uint8Array(buf).filter((c) => c !== 13), head = new TextEncoder().encode(`blob ${body.length}\0`);
    const all = new Uint8Array(head.length + body.length); all.set(head); all.set(body, head.length);
    return [...new Uint8Array(await crypto.subtle.digest('SHA-1', all))].map((b) => b.toString(16).padStart(2, '0')).join('');
  }
  // ids: 볼 프로젝트 폴더 · profile: profile.md도 볼지(포트폴리오 페이지). 돌려주는 값은 [이름, '바뀜' | '없음'] 목록
  async function staleDocs(ids, profile) {
    const res = await fetch('data/built-from.txt', { cache: 'no-cache' });
    if (!res.ok) return [];
    const rows = (await res.text()).split(/\r?\n/).map((l) => /^([0-9a-f]{40,64}) (.+)$/.exec(l)).filter(Boolean), out = [];
    for (const [, id, path] of rows) {                                 // 하나씩: 미리보기 서버가 동시 연결을 거절할 수 있음
      const dir = /^src\/([^/]+)\//.exec(path)?.[1];
      if (dir ? !ids.includes(dir) : !(profile && path === 'profile.md')) continue;
      const doc = await fetch(encodePath(path), { cache: 'no-cache' }).catch(() => null);
      if (doc?.status === 404) out.push([dir || path, '없음']);
      else if (doc?.ok && await gitId(await doc.arrayBuffer()) !== id) out.push([dir || path, '바뀜']);
    }
    return out;
  }
  async function staleBar(ids, { profile = false } = {}) {
    if (!isLocal() || !window.crypto?.subtle) return [];
    const list = await staleDocs(ids, profile).catch(() => []);
    if (!list.length || document.querySelector('.pf-stale')) return list;
    const names = (k) => list.filter((x) => x[1] === k).map((x) => x[0]).join(', ');
    const msg = [names('바뀜') && `마지막 빌드 뒤에 바뀐 문서: <b>${esc(names('바뀜'))}</b>`, names('없음') && `없어졌거나 이름이 바뀐 문서: <b>${esc(names('없음'))}</b>`].filter(Boolean).join(' · ');
    const bar = document.createElement('aside');
    bar.className = 'pf-stale'; bar.dataset.pfUi = 'stale'; bar.setAttribute('role', 'status');
    bar.innerHTML = `<style>.pf-stale{position:fixed;z-index:998;bottom:16px;left:0;right:0;margin:0 auto;box-sizing:border-box;width:fit-content;max-width:min(960px,calc(100vw - 16px));display:flex;gap:12px;align-items:center;
      padding:8px 8px 8px 16px;border-radius:10px;border:1px solid #d9a400;background:#fff6d6;color:#3d2f00;font:500 14px/1.5 Pretendard,system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.28)}
      .pf-stale p{margin:0;min-width:0;overflow-wrap:anywhere}.pf-stale button{flex:none;min-height:32px;padding:0 12px;border:1px solid #b58900;border-radius:7px;background:transparent;color:inherit;font:inherit;cursor:pointer}
      [data-page="slides"] .pf-stale{top:8px;bottom:auto} /* 슬라이드 아래에는 조작 띠가 있음 */
      @media (max-width:1199.98px){[data-page="doc"] .pf-stale{bottom:72px}} /* 상세 문서의 [목차]·[↑] 버튼(doc.css .doc-fab) 위로 */
      @media print{.pf-stale{display:none!important}}</style><p>${msg} → <b>/portfolio-build</b>${list.some((x) => x[0] === 'profile.md') ? '(폴더 이름 없이)' : ''}를 다시 실행하면 반영됩니다(내 PC에서만 보이는 안내)</p><button type="button">닫기</button>`;
    bar.querySelector('button').addEventListener('click', () => bar.remove());
    document.body.appendChild(bar);
    return list;
  }

  // ── 문구 표(assets/strings.js): t(키, 값) · tab(data의 탭 값) · label(data의 카드 라벨 값) · 페이지 시작 때 loadStrings()로 theme/strings.tsv를 읽음 ──
  const { t, tab, label, load: loadStrings, report: stringsReport } = PFStr;

  return { esc, inline, isUrl, shortUrl, loadJSON, loadText, encodePath, srcPath, projectUrl, docUrl, homeUrl, siteBase, visibleUrl, metaValue, teamLabel,
           slugger, normTitle, resolveHeading, keyOk, deckSceneFor, mdHtml, headingsOf, ICON, NEWTAB, link, markNewTab, themeTokens, applyTheme, contrast, hexRgb,
           FILE_HELP, noDataHtml, isFile, notice, guardFileProtocol, noData, t, tab, label, loadStrings, stringsReport, staleBar };
})();
