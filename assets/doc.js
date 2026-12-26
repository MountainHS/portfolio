// 프로젝트 상세 문서 — doc.html?p=<폴더>  (portfolio-structure §4, 링크 §5, 결정 F2·F3·F6·F10)
//   흐르는 읽기 문서. 레이아웃 ① 가운데 정렬(spikes/doc-layout/doc.html?layout=1). 출처: spikes/doc-layout/doc.js
//   주석의 설계 근거(docs/design/…의 portfolio-structure·deck-vs-scroll·01 §, R0, 결정 F·Q·# 번호)와 원본 시안(spikes/…)은 템플릿 유지관리용 maintainer 브랜치에 있습니다. 이 레포에 없어도 정상입니다.
//   문서 처리 순서: marked 12.0.2(gfm) → 상대경로 → GitHub식 slug(PF.slugger) — 여기까지 md-blocks.js(PF.md.parse, 슬라이드와 같은 규칙) → 목차 → Mermaid 11.4.1 → highlight.js 11.9.0
//   주소: #<제목 slug>(슬라이드·옛 project.html 조각이 이 형식으로 옴) · #sec=<절 제목>(제목을 찾아 #<slug>로 바꿈)
//   슬라이드로: 머리 [슬라이드 ↗](새 탭). 예전의 절 머리 칩·목차 ★(슬라이드 장면 연결)는 없앴습니다(결정 G1)
//   내용은 data/projects/<폴더>.json + src/<폴더>/<프로젝트 문서>만 씁니다. UI 문구는 문구 표(PF.t, assets/strings.js + theme/strings.tsv)에서 옵니다.
//   점검: await PFDoc.whenReady() → PFDoc.report() — errors(못 읽은 파일·그리지 못한 다이어그램) · images(깨진·아직 받는 그림) · diagrams · strings(문구 표).
//         whenReady는 문서·Mermaid·코드 처리와 글꼴까지만 기다립니다(그림은 기다리지 않음 → images.pending으로 봄)
//         ?pf-audit=1이면 그림까지 기다린 뒤 #pf-audit에 report()의 base64 JSON(headless용, 슬라이드·포트폴리오 페이지와 같은 형식)
(async () => {
  const root = document.getElementById('app');
  const html = document.documentElement;
  const errors = [];
  let elk = '';
  let resolveReady;
  const whenReady = new Promise((r) => { resolveReady = r; });
  const report = () => {
    const imgs = [...document.querySelectorAll('#doc img')];
    const figs = [...document.querySelectorAll('#doc figure.mmd')];
    return {
      page: 'doc', ready: html.dataset.docReady === '1',
      images: { total: imgs.length, broken: imgs.filter((i) => i.complete && i.naturalWidth === 0).map((i) => i.getAttribute('src')),
                pending: imgs.filter((i) => !i.complete).map((i) => i.getAttribute('src')) },
      diagrams: { total: figs.length, failed: figs.filter((f) => !f.querySelector('.mermaid svg')).map((f) => f.dataset.label || ''),
                  elk },                                                // ELK 배치: ''(쓰지 않음) | 'ok' | 'fallback'(받지 못해 기본 배치)
      errors, strings: PF.stringsReport(),
    };
  };
  window.PFDoc = Object.assign(window.PFDoc || {}, { whenReady: () => whenReady, report });
  // Mermaid가 페이지 load 때 스스로 그리지 않게 맨 먼저 끕니다(아래 await 사이에 load가 오면 기본 설정으로 먼저 그려 버림)
  PF.md.mermaidInit();
  if (PF.guardFileProtocol(root)) { errors.push('file:// — 로컬 서버로 열어야 합니다'); return done(); }

  const { esc, inline, link, markNewTab } = PF;
  const T = (k, v) => esc(PF.t(k, v));                                 // HTML에 넣는 문구
  const Q = new URLSearchParams(location.search);
  const id = Q.get('p');
  const srcPath = (rel) => PF.srcPath(id, rel);
  const deckUrl = (sid = '') => PF.projectUrl(id, sid);
  const back = `<p>${link({ href: PF.homeUrl, label: '← 포트폴리오로', kind: 'page', cls: 'btn' })}</p>`;
  const headText = new Map();                                        // 제목 요소 → 원문 제목 글자(링크 표시·각주가 붙기 전)
  const idOf = (a) => decodeURIComponent(a.hash.slice(1));            // 목차 링크 → 제목 id
  const htext = (h) => headText.get(h) ?? h.textContent.trim();
  let releaseHold = null;                                            // 도착한 제목 붙잡기(hold) 해제 함수
  let pinSection = null;                                             // 고른·도착한 제목을 목차의 '지금 읽는 절'로 붙잡는 함수(trackSection이 넣음)

  if (!id) { errors.push('no-project: 주소에 ?p=<폴더 이름>이 없습니다'); PF.notice(root, '프로젝트를 고르세요', `<p>주소 끝에 <code>?p=폴더이름</code>을 붙여 주세요.</p>${back}`); return done(); }
  const [pf] = await Promise.all([PF.loadJSON('data/portfolio.json').catch(() => ({})), PF.loadStrings()]);
  PF.applyTheme(pf.settings?.accent);
  document.querySelector('.skip-link')?.replaceChildren(PF.t('ui.skip'));
  let p;
  try {
    p = await PF.loadJSON(`data/projects/${encodeURIComponent(id)}.json`);
  } catch (err) {
    errors.push(`data/projects/${id}.json: ${err && err.message || err}`);
    PF.notice(root, '프로젝트를 찾을 수 없습니다', `<p>${esc(err.message)}</p>${back}`);
    return done();
  }
  const name = pf.profile?.name || '';
  document.title = `${p.title} — ${PF.t('name.doc')}${name ? ' · ' + name : ''}`;

  // ── 뼈대 ──
  const metaRows = (p.meta || []).map((m) => `<div><dt>${esc(m.label)}</dt><dd>${inline(m.value)}</dd></div>`).join('') +
    (p.team?.role ? `<div class="role"><dt>${T('name.role')}</dt><dd>${inline(p.team.role)}</dd></div>` : '');
  const ext = [
    PF.isUrl(p.links?.github) && link({ href: p.links.github, label: 'GitHub', kind: 'external', cls: 'btn' }),
    PF.isUrl(p.links?.video) && link({ href: p.links.video, label: T('name.video'), kind: 'external', cls: 'btn' }),
    ...(p.links?.extra || []).filter((l) => PF.isUrl(l.url)).map((l) => link({ href: l.url, label: esc(l.label), kind: 'external', cls: 'btn' })),
  ].filter(Boolean);
  const deckBtn = link({ href: deckUrl(), label: T('name.deck'), kind: 'page', cls: 'btn primary' });
  const tags = (p.tags || []).length ? `<ul class="tags">${p.tags.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>` : '';

  root.innerHTML = `
    <header class="doc-head">
      <div class="doc-head-in">
        <p class="crumb">${link({ href: PF.homeUrl, label: T('ui.back'), kind: 'page' })}<span aria-hidden="true">›</span><b>${esc(p.title)} — ${T('name.doc')}</b></p>
        <nav class="head-nav" aria-label="프로젝트 링크">
          ${deckBtn}${ext.join('')}
          <span class="newtab-note">${T('ui.newtab')}</span>
        </nav>
      </div>
    </header>
    <div class="print-only print-urls"></div>
    <div class="doc-page">
      <nav class="toc" id="toc" aria-label="문서 목차"><p class="toc-title">${T('name.toc')}</p><div class="toc-links" id="toc-links"></div></nav>
      <main class="doc-main" id="main" tabindex="-1">
        <div class="doc-intro">
          <p class="eyebrow">${T('name.doc')}</p>
          <h1>${esc(p.title)}</h1>
          ${p.tagline ? `<p class="tagline">${inline(p.tagline)}</p>` : ''}
          <dl class="meta-line">${metaRows}</dl>
          ${tags}
          <details class="glance" id="glance"><summary>${T('doc.glance')}</summary>
            <div class="glance-body"><div class="actions">${deckBtn}${ext.join('')}</div>
            <p class="newtab-note">${T('doc.deck-note')}</p></div>
          </details>
        </div>
        <article class="md" id="doc"><p class="loading">프로젝트 문서를 불러오는 중…</p></article>
      </main>
      <aside class="rail" aria-label="프로젝트 정보">
        <section class="rail-card"><p class="rail-title">${T('doc.rail-project')}</p><dl class="rail-meta">${metaRows}</dl>
          <div class="actions">${deckBtn}${ext.join('')}</div></section>
        <section class="rail-card" id="rail-now" aria-live="polite"><p class="rail-title">${T('doc.rail-now')}</p><p class="now-title">—</p><div class="now-body"></div></section>
        <section class="rail-card rail-misc">
          ${link({ href: srcPath(p.doc), label: T('doc.raw-md'), kind: 'file' })}
          ${PF.isUrl(p.links?.github) ? link({ href: p.links.github, label: T('doc.raw-github'), kind: 'external' }) : ''}
          <a href="#top" class="to-top">${T('doc.top')} ↑</a>
        </section>
      </aside>
    </div>
    <div class="doc-fab" role="group" aria-label="빠른 이동"><button type="button" class="fab-toc" aria-haspopup="dialog">${T('name.toc')}</button><a class="fab-top" href="#top" aria-label="맨 위로">↑</a></div>
    <dialog class="toc-dialog" aria-label="문서 목차"><div class="toc-dialog-head"><p class="toc-title">${T('name.toc')}</p><button type="button" class="btn dlg-close">${T('ui.close')}</button></div><div class="toc-links"></div></dialog>
    <footer class="doc-foot"><span>© ${esc(name)}</span>${link({ href: PF.homeUrl, label: T('ui.back'), kind: 'page' })}</footer>`;

  // 좁은 화면(< 720px)에서는 "한눈에" 상자를 접어 둠
  document.getElementById('glance').open = !matchMedia('(max-width: 719.98px)').matches;

  const zoom = lightbox();
  try { await renderDoc(); ready(); }
  catch (err) {                                                       // 그리다 멈추면 "불러오는 중…"에 머물지 않게 이유를 보이고 준비 신호는 냄
    errors.push(String(err && err.stack || err));
    console.error('[doc] 프로젝트 문서를 그리지 못함:', err);
    const doc = document.getElementById('doc');
    if (doc?.querySelector('.loading')) doc.innerHTML = `<p class="error">프로젝트 문서를 그리지 못했습니다 (${esc(err && err.message || err)}).</p>`;
  }
  done();

  // ───────────────────────────────────────────────────────────────
  async function renderDoc() {
    const doc = document.getElementById('doc');
    let md;
    try { md = await PF.loadText(srcPath(p.doc)); }
    catch (err) { errors.push(`doc: ${err.message}`); doc.innerHTML = `<p class="error">프로젝트 문서를 불러오지 못했습니다 (${esc(err.message)}).</p>`; return; }
    // ①② md HTML은 먼저 비활성 <template>에 넣고(그 안의 그림은 받지 않음) 상대경로·제목 id를 고친 뒤에 문서에 붙임(PF.md.parse, 슬라이드와 같은 규칙).
    //    제목 id는 GitHub 규칙(PF.slugger), 링크 분류(숨김 "(새 탭)")·인쇄 각주([n])가 섞이기 전의 원문 제목 글자로 계산하고, 그 글자를 목차·레일에도 씀
    const { frag, headings: hs } = PF.md.parse(md, id);
    const headings = hs.map((h) => { headText.set(h.el, h.text); return h.el; });

    // ③ 링크 분류(§5-2)
    frag.querySelectorAll('a[href]').forEach((a) => PF.md.classifyLink(a, { id, doc: p.doc }));
    // ③-2 절 번호·파일:줄 참조 → 링크(이 포크 전용). 코드 블록·제목·기존 링크 안은 그대로
    linkRefs(frag, PF.md.sectionNumbers({ headings: hs }));
    doc.replaceChildren(frag);

    // ④ 제목 찾기(#sec=<절 제목> 딥링크용, PF.resolveHeading: 정확히 일치 → 앞부분 양방향 일치, 여럿이면 문서 순서상 첫 번째)
    const list = headings.map((h) => ({ text: htext(h), el: h }));
    const resolve = (title) => PF.resolveHeading(list, title)?.el || null;
    window.PFDoc = Object.assign(window.PFDoc || {}, { resolve });

    // 목차: ##·###은 늘 보이고, ####는 지금 읽는 절의 것만 펼침(trackSection이 .open을 붙임). data-under = 그 위의 ## 또는 ### id
    const tocHeads = headings.filter((h) => /^H[234]$/.test(h.tagName));
    let under = '';
    const tocHtml = tocHeads.map((h) => {
      const lv = h.tagName.toLowerCase();
      if (lv !== 'h4') under = h.id;
      return `<a class="${lv}" href="#${esc(h.id)}"${lv === 'h4' ? ` data-under="${esc(under)}"` : ''}>${esc(htext(h))}</a>`;
    }).join('');
    document.querySelectorAll('.toc-links').forEach((el) => { el.innerHTML = tocHtml; });

    // ⑥ 표 → .table-wrap(스크롤 영역), 그림만 있는 문단 → .pf-figure
    let nTable = 0;
    doc.querySelectorAll('table').forEach((tb) => {
      const w = document.createElement('div');
      w.className = 'table-wrap';
      w.setAttribute('role', 'region'); w.tabIndex = 0; w.setAttribute('aria-label', `표 ${++nTable}`);
      tb.replaceWith(w); w.appendChild(tb);
    });
    doc.querySelectorAll('p').forEach((para) => {
      const kids = [...para.childNodes].filter((n) => !(n.nodeType === 3 && !n.textContent.trim()));
      const only = kids.length === 1 && kids[0].nodeType === 1 ? kids[0] : null;
      const img = only && (only.tagName === 'IMG' ? only : (only.tagName === 'A' && only.children.length >= 1 && [...only.childNodes].every((n) => n.nodeType === 1 ? n.tagName === 'IMG' || n.classList.contains('pf-newtab-icon') || n.classList.contains('pf-newtab-sr') : !n.textContent.trim()) ? only.querySelector('img') : null));
      if (img) para.classList.add('pf-figure');
    });

    // ⑦ Mermaid (theme default, securityLevel loose). 글꼴을 먼저 받아 글자 폭을 맞춤
    // [포크] ```html 블록 안에 <!-- deck-only --> 줄이 있으면 슬라이드 전용 HTML 그림 — 상세 문서에서는 뺌(md-blocks.js isDeckHtml)
    doc.querySelectorAll('code.language-html').forEach((code) => { if (PF.md.isDeckHtml(code)) (code.closest('pre') || code).remove(); });
    let n = 0;
    const figs = [];
    doc.querySelectorAll('code.language-mermaid').forEach((code) => {
      // [포크] `%% deck-only` 줄이 있는 다이어그램은 슬라이드에서만 씀 — 상세 문서에서는 뺌
      if (/^\s*%%\s*deck-only\s*$/m.test(code.textContent)) { (code.closest('pre') || code).remove(); return; }
      const fig = document.createElement('figure');
      fig.className = 'mmd';
      const div = document.createElement('div');
      div.className = 'mermaid';
      div.id = `mmd-${n++}`;
      div.textContent = code.textContent;
      const acc = /^\s*accTitle\s*:\s*(.+)$/m.exec(code.textContent)?.[1]?.trim();
      fig.dataset.label = acc || PF.t('doc.diagram-n', { n });
      fig.appendChild(div);
      fig.insertAdjacentHTML('beforeend', `<div class="mmd-bar"><details class="mmd-src"><summary>${T('doc.diagram-src')}</summary><pre><code>${esc(code.textContent)}</code></pre></details>` +
        `<button type="button" class="mmd-zoom">${T('doc.zoom')}</button></div>`);
      (code.closest('pre') || code).replaceWith(fig);
      figs.push(fig);
    });
    try { await Promise.race([Promise.all([document.fonts.load('16px Pretendard'), document.fonts.load('700 16px Pretendard')]), sleep(4000)]); } catch { /* 글꼴 없이 진행 */ }

    // ⑥-2 인쇄(A4 글줄 680px)에서 낱말 단위 줄바꿈으로는 들어가지 않는 표에만 .print-wide → 인쇄 CSS가 그 표에서만 낱말 중간 줄바꿈을 허용
    //   (모든 표에 허용하면 짧은 칸의 한글 낱말이 '방|식'처럼 끊김). 인쇄와 같은 표 규칙(doc.css .md.print-probe)으로 잼.
    //   목록·인용 안의 표는 조상의 좌우 안쪽 여백·테두리만큼 좁은 폭으로(인쇄에서도 같은 px). 그림·iframe 등은 불러오지 않게 빼고 잼.
    //   글꼴이 늦게 들어오면 다시 잼(대체 글꼴 폭으로 잰 결과가 남지 않게)
    const markPrintWide = () => {
      const probe = document.createElement('div');
      probe.className = 'md print-probe'; probe.setAttribute('aria-hidden', 'true');
      // 인라인 !important: 인쇄 중에 다시 재도 인쇄 규칙 .md > * { width:auto !important … }에 지지 않게
      probe.innerHTML = '<div class="table-wrap" style="min-width:0 !important;max-width:none !important;margin:0 !important;overflow:visible"></div>';
      document.body.appendChild(probe);
      const box = probe.firstChild;
      doc.querySelectorAll('.table-wrap > table').forEach((tb) => {
        let inset = 0;
        for (let el = tb.parentElement.parentElement; el && el !== doc; el = el.parentElement) {
          const cs = getComputedStyle(el);
          inset += parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight) + parseFloat(cs.borderLeftWidth) + parseFloat(cs.borderRightWidth);
        }
        const t = document.createElement('template'); t.innerHTML = tb.outerHTML;
        t.content.querySelectorAll('img, video, picture, source').forEach((e) => e.remove());
        t.content.querySelectorAll('iframe, object, embed, audio').forEach((e) => ['src', 'srcdoc', 'data'].forEach((a) => e.removeAttribute(a)));
        box.style.setProperty('width', `${680 - inset}px`, 'important');
        box.replaceChildren(t.content);
        tb.parentElement.classList.toggle('print-wide', box.firstElementChild.getBoundingClientRect().width > 680 - inset + 0.5);
      });
      probe.remove();
    };
    markPrintWide();
    document.fonts?.addEventListener('loadingdone', markPrintWide);
    if (window.mermaid && figs.length) {                                // 설정(startOnLoad 끔)은 파일 맨 위에서 이미 함
      const nodes = [...doc.querySelectorAll('.mermaid')];
      const ready = await PF.md.mermaidTexts(nodes.map((d) => d.textContent));
      ready.texts.forEach((text, i) => { nodes[i].textContent = text; });
      elk = ready.elk;
      try { await mermaid.run({ nodes }); }
      catch (err) { console.warn('[doc] Mermaid 렌더 오류:', err); errors.push(`mermaid: ${String(err?.message || err).split('\n')[0].slice(0, 160)}`); }
    } else if (figs.length) errors.push('mermaid: 다이어그램 라이브러리(Mermaid)를 불러오지 못했습니다');
    figs.forEach((fig) => {
      const svg = fig.querySelector('.mermaid svg');
      if (!svg) { fig.querySelector('.mermaid')?.classList.add('pf-mmd-error'); return; }
      const natural = svg.viewBox?.baseVal?.width || parseFloat(svg.style.maxWidth) || 0;
      if (natural) { svg.setAttribute('width', String(Math.ceil(natural))); svg.style.maxWidth = '100%'; svg.removeAttribute('height'); }
      svg.dataset.naturalWidth = String(natural);
      svg.setAttribute('role', 'img');
      svg.setAttribute('aria-label', fig.dataset.label);
      PF.md.svgLinks(svg);
      PF.md.noteInk(svg);
    });

    // ⑧ 코드 하이라이트 + 접근성 (다이어그램 원문 pre는 제외)
    const LANG = { csharp: 'C#', cs: 'C#', js: 'JavaScript', javascript: 'JavaScript', ts: 'TypeScript', json: 'JSON', yaml: 'YAML', yml: 'YAML', xml: 'XML', html: 'HTML', css: 'CSS', python: 'Python', py: 'Python', bash: 'Shell', sh: 'Shell', powershell: 'PowerShell', hlsl: 'HLSL', shader: 'Shader', cpp: 'C++', c: 'C', lua: 'Lua' };
    doc.querySelectorAll('pre > code').forEach((el) => {
      if (el.closest('.mmd-src')) return;
      if (window.hljs) { try { hljs.highlightElement(el); } catch (_) { /* */ } }
      const lang = /language-([\w+#-]+)/.exec(el.className)?.[1]?.toLowerCase();
      const pre = el.parentElement;
      pre.tabIndex = 0; pre.setAttribute('role', 'region');
      pre.setAttribute('aria-label', lang && LANG[lang] ? `코드 (${LANG[lang]})` : '코드');
    });

    // ⑨ 인쇄용: 바깥 링크 각주 번호 + 문서 끝 링크 목록(§4-8). 화면에는 보이지 않음. ?pf-footnotes=0이면 끔
    if (Q.get('pf-footnotes') !== '0') {
      const urls = [];
      doc.querySelectorAll('a[href^="http"]').forEach((a) => {
        if (a.closest('.mmd')) return;
        let k = urls.indexOf(a.href);
        if (k < 0) { urls.push(a.href); k = urls.length - 1; }
        a.insertAdjacentHTML('afterend', `<sup class="print-only fn">[${k + 1}]</sup>`);
      });
      if (urls.length) doc.insertAdjacentHTML('beforeend', `<section class="print-only link-list"><p class="ll-title">${T('doc.links-list')}</p><ol>${urls.map((u) => `<li>${esc(u)}</li>`).join('')}</ol></section>`);
    }
    const here = new URL(location.href); here.hash = '';
    const deckAbs = new URL(deckUrl(), location.href).href;
    document.querySelector('.print-urls').innerHTML = `<p>${T('doc.print-web')}: ${esc(here.href)}</p><p>${T('name.deck')}: ${esc(deckAbs)}</p>`;

    // ⑩ 목차 현재 위치(스크롤 기준) + 레일 "지금 읽는 절"
    trackSection(tocHeads);

    // ⑪ 이미지 크게 보기, 다이어그램 크게 보기(같은 페이지 dialog)
    doc.addEventListener('click', (e) => {
      const img = e.target.closest('img');
      if (img && !img.closest('a')) return zoom({ src: img.currentSrc || img.src, caption: img.alt });
      const zb = e.target.closest('.mmd-zoom');
      if (zb) { const svg = zb.closest('.mmd').querySelector('.mermaid svg'); if (svg) zoom({ svg, caption: zb.closest('.mmd').dataset.label }); }
    });
    // 코드 오른쪽 흐림 표시: 가로로 더 있을 때만
    const fade = (pre) => pre.classList.toggle('fade-r', pre.scrollWidth > pre.clientWidth + 1 && pre.scrollLeft + pre.clientWidth < pre.scrollWidth - 1);
    const pres = [...doc.querySelectorAll('pre')].filter((x) => !x.closest('.mmd-src'));
    pres.forEach((pre) => { fade(pre); pre.addEventListener('scroll', () => fade(pre), { passive: true }); });
    addEventListener('resize', () => pres.forEach(fade));
    document.fonts?.addEventListener('loadingdone', () => pres.forEach(fade));   // 코드 글꼴이 늦게 오면 줄 폭이 달라짐
  }

  /**
   * 본문의 절 번호(3.2·5.2-1·4.1~4.4의 양끝·3.7절의 3.7)를 그 번호로 시작하는 제목(#slug) 링크로,
   * `code/X.cs:44`(인라인 코드·맨 글자)를 src/<폴더>/code/X.cs 링크(새 탭)로 바꿈. 번호에 맞는 제목이 없으면 글 그대로.
   * renderDoc이 링크 분류 직후, 문서에 붙이기 전의 frag에 부름. numbers = PF.md.sectionNumbers 결과(번호 → 제목 id).
   */
  function linkRefs(frag, numbers) {
    const SKIP = 'pre, a, h1, h2, h3, h4, h5, h6';
    const FILE_ONLY = new RegExp(`^${PF.md.FILE_PATH}$`);
    // 앞이 숫자·점·글자가 아니고, 뒤가 조사·괄호·구분 기호·공백·문장 끝인 번호만(17.3.0 버전·0.25초·1.5배는 제외)
    const AFTER = String.raw`(?=절|장|에서|의|에|과|와|을|를|은|는|이|가|로|까지|부터|[)\],·~∼\s/]|\.(?!\d)|$)`;
    const PATTERN = new RegExp(String.raw`(?<![\w.])(${PF.md.SECTION_NUMBER})${AFTER}|(?<![\w/])(${PF.md.FILE_PATH})`, 'g');
    const fileLink = (path, label) => {
      const a = document.createElement('a');
      a.href = srcPath(path.replace(/:.*$/, ''));
      a.className = 'pf-ref';
      a.textContent = label;
      markNewTab(a);
      return a;
    };

    frag.querySelectorAll('code').forEach((code) => {
      if (code.closest(SKIP)) return;
      const text = code.textContent.trim();
      if (FILE_ONLY.test(text) === false) return;
      const a = fileLink(text, '');
      code.replaceWith(a);
      a.prepend(code);
    });

    const walker = document.createTreeWalker(frag, NodeFilter.SHOW_TEXT);
    const textNodes = [];
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (node.parentElement?.closest(`${SKIP}, code, .mmd`)) continue;
      textNodes.push(node);
    }
    textNodes.forEach((node) => {
      const text = node.nodeValue;
      const pieces = [];
      let last = 0;
      for (const m of text.matchAll(PATTERN)) {
        const [whole, number, path] = m;
        const isKnownSection = number !== undefined && numbers.has(number);
        if (isKnownSection === false && path === undefined) continue;
        pieces.push(text.slice(last, m.index));
        if (path !== undefined) pieces.push(fileLink(path, path));
        else {
          const a = document.createElement('a');
          a.href = `#${numbers.get(number)}`;
          a.className = 'pf-ref';
          a.textContent = whole;
          pieces.push(a);
        }
        last = m.index + whole.length;
      }
      if (pieces.length === 0) return;
      pieces.push(text.slice(last));
      node.replaceWith(...pieces.filter((x) => x !== ''));
    });
  }

  // 목차(옆·서랍)의 지금 위치와 레일. list = 목차에 있는 제목(##·###·####)
  function trackSection(list) {
    const links = new Map();                                         // 제목 id → 그 제목의 링크들(옆 목차, 서랍)
    document.querySelectorAll('.toc-links a').forEach((a) => { const k = idOf(a); links.set(k, [...(links.get(k) || []), a]); });
    const all = [...links.values()].flat();
    const tocBox = document.getElementById('toc');
    const nowTitle = document.querySelector('#rail-now .now-title');
    const nowBody = document.querySelector('#rail-now .now-body');
    let cur, t = 0;
    let pin = null, settling = 0;                                    // 붙잡은 제목 · 스크롤이 멈추기를 기다리는 타이머
    let over = false;                                                // 마우스가 옆 목차 위에 있음
    const level = (h) => +h.tagName[1];
    const shut = (h) => h.closest('details:not([open]) > :not(summary)');   // 접힌 상자 안 제목: 펼쳤을 때의 자리를 돌려줘 뒤 절과 겹치므로 지금 읽는 절로 세지 않음
    const parents = (h) => {                                         // 그 위의 ##·### (레일에 함께 적음: '개요' 같은 이름이 되풀이되므로)
      const out = [];
      for (let i = list.indexOf(h) - 1, lv = level(h); i >= 0 && lv > 2; i--) if (level(list[i]) < lv) { out.unshift(list[i]); lv = level(list[i]); }
      return out;
    };
    const update = () => {
      t = 0;
      let c = pin;
      if (!c) for (const h of list) {
        if (shut(h)) continue;
        if (h.getBoundingClientRect().top <= 120) c = h; else break;
      }
      if (c === cur && cur !== undefined) return;
      cur = c;
      const mine = links.get(c?.id) || [], group = mine[0]?.dataset.under ?? c?.id;   // 펼칠 묶음: ####이면 그 위 제목, ##·###이면 자기
      const focus = document.activeElement?.dataset.under;           // 키보드 초점이 있는 묶음은 접지 않음
      all.forEach((a) => {
        const on = mine.includes(a), u = a.dataset.under;
        a.classList.toggle('active', on);
        if (on) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current');
        if (u !== undefined) a.classList.toggle('open', u === group || u === focus || (over && a.classList.contains('open')));
      });
      if (!c) { nowTitle.textContent = PF.t('doc.start'); nowBody.innerHTML = `<p class="now-none">${T('doc.now-none')}</p>`; return; }
      const a = mine.find((x) => tocBox.contains(x));
      if (a && !over && tocBox.scrollHeight > tocBox.clientHeight) {   // 마우스가 목차 위에 있으면 목차를 움직이지 않음
        const top = a.offsetTop, bottom = top + a.offsetHeight;
        if (top < tocBox.scrollTop + 40 || bottom > tocBox.scrollTop + tocBox.clientHeight - 40) tocBox.scrollTop = Math.max(0, top - tocBox.clientHeight / 3);
      }
      nowTitle.textContent = htext(c);
      nowBody.innerHTML = parents(c).map((h) => `<p class="now-parent">${esc(htext(h))}</p>`).join('');
    };
    const redo = () => { cur = undefined; update(); };
    // 누르려던 줄이 움직이지 않게: 마우스가 옆 목차 위에 있는 동안은 펼치기만 하고 접지 않음
    tocBox.addEventListener('pointerenter', (e) => { over = e.pointerType === 'mouse'; });
    // 키로 읽어 놓은 뒤(free) 다시 고를 때
    tocBox.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' && (e.movementX || e.movementY)) over = true; });
    tocBox.addEventListener('pointerdown', (e) => { if (e.pointerType === 'mouse') over = true; });
    tocBox.addEventListener('pointerleave', () => { if (over) { over = false; redo(); } });
    // 목차에서 고르거나 주소로 도착한 제목은 스크롤이 멈출 때까지 '지금 읽는 절'로 붙잡음(지나가는 절마다 목차가 움직이지 않게).
    //   멈춘 자리가 그 제목이면 그대로 둠 → 화면 위까지 올라올 수 없는 맨 끝 절도 맞음. 그 뒤의 스크롤에서 놓음
    //   화면이 잠깐 멈추면 타이머가 스크롤 신호보다 먼저 울리므로, 스크롤 없이 두 번 이어서 울려야 멈춘 것으로 봄
    const settle = (again = true) => {
      clearTimeout(settling);
      settling = setTimeout(() => {
        if (again) { settle(false); return; }
        settling = 0;
        const y = pin?.getBoundingClientRect().top, bottom = scrollY + innerHeight >= html.scrollHeight - 2;
        if (pin && (y < 0 || (y > 120 && !bottom))) { pin = null; update(); }
      }, 150);
    };
    pinSection = (el) => {                                           // el이 목차에 없는 제목(#·#####)이면 바로 앞의 목차 제목
      pin = list.filter((h) => h === el || (h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING && !shut(h))).pop() || null;
      settle(); update();
    };
    // 읽는 사람이 직접 움직이면 둘 다 바로 놓음(목차 위에 마우스를 둔 채 키로 읽을 때도 지금 읽는 절이 보이게)
    const free = (e) => {
      if (e.type === 'keydown' && /^(Tab|Shift|Control|Alt|Meta|Enter)$/.test(e.key)) return;
      pin = null; clearTimeout(settling); settling = 0;
      if (over && !tocBox.contains(e.target)) { over = false; redo(); }
    };
    ['wheel', 'touchstart', 'keydown'].forEach((k) => addEventListener(k, free, { capture: true, passive: true }));
    addEventListener('pointerdown', (e) => { if (settling && !e.target.closest?.('.toc-links')) free(e); }, { capture: true, passive: true });   // 스크롤 도중 막대를 잡음
    addEventListener('scroll', () => {
      if (settling) settle(); else pin = null;
      if (!t) t = setTimeout(update, 60);                            // rAF 대신 setTimeout(가려진 창에서도 동작)
    }, { passive: true });
    addEventListener('resize', () => { if (pin) settle(); redo(); });    // 창이 낮아져 붙잡은 제목이 화면 밖으로 나갈 수 있음
    update();
  }

  function lightbox() {
    const dlg = document.createElement('dialog');
    dlg.className = 'lightbox';
    dlg.setAttribute('aria-label', '크게 보기');
    dlg.innerHTML = `<div class="lb-stage"></div><p class="lb-cap"></p><button type="button" class="btn lb-close">${T('ui.close-esc')}</button>`;
    dlg.addEventListener('click', (e) => { if (e.target === dlg || e.target.closest('.lb-close') || e.target.tagName === 'IMG') dlg.close(); });
    document.body.appendChild(dlg);
    return ({ src, svg, caption }) => {
      const st = dlg.querySelector('.lb-stage');
      st.className = svg ? 'lb-stage lb-svg' : 'lb-stage';
      st.innerHTML = '';
      if (svg) {
        // Mermaid는 svg 안 <style>을 "#<svg id> …"로 한정합니다. id를 지우면 색·선이 빠져 검은 상자가 되므로, 복제본에 새 id를 주고 그 스타일의 id도 같이 바꿈
        const c = svg.cloneNode(true);
        if (svg.id) {
          const nid = `${svg.id}-lb`;
          const own = new RegExp('#' + svg.id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![\\w-])', 'g');
          c.id = nid;
          c.querySelectorAll('style').forEach((s) => { s.textContent = s.textContent.replace(own, `#${nid}`); });
        }
        c.style.maxWidth = 'none'; st.appendChild(c);
      }
      else { const im = new Image(); im.src = src; im.alt = caption || ''; st.appendChild(im); }
      dlg.querySelector('.lb-cap').textContent = caption || '';
      dlg.showModal();
    };
  }

  function ready() {
    // 목차 서랍(< 1200px): 같은 탭, 고르면 닫힘
    const dlg = document.querySelector('.toc-dialog');
    document.querySelector('.fab-toc').addEventListener('click', () => { dlg.showModal(); dlg.querySelector('a.active')?.scrollIntoView({ block: 'center', behavior: 'instant' }); });   // 지금 위치에서 열림
    dlg.addEventListener('click', (e) => { if (e.target === dlg || e.target.closest('.dlg-close') || e.target.closest('a')) dlg.close(); });

    // 딥링크: #sec=<절 제목> → 정규 앵커 #<slug>로 바꾸고 도착 강조, 그냥 #<slug>(슬라이드·옛 주소)도 도착 강조
    const flash = (el) => { el.classList.add('arrive'); setTimeout(() => el.classList.remove('arrive'), 2100); };
    const arrive = (el) => {
      for (let d = el.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;   // 접힌 상자 안의 제목으로 열었으면 펼침
      el.scrollIntoView({ block: 'start', behavior: 'instant' });
      flash(el); hold(el); pinSection?.(el);
    };
    const hashText = () => { try { return decodeURIComponent(location.hash.slice(1)); } catch { return location.hash.slice(1); } };
    const raw = hashText();
    if (raw.startsWith('sec=')) {
      const el = window.PFDoc?.resolve(raw.slice(4));
      if (el) { history.replaceState(null, '', `#${el.id}`); arrive(el); } else console.warn('[doc] #sec= 제목을 찾지 못함 → 맨 위:', raw.slice(4));
    } else if (raw) {
      const el = document.getElementById(raw);
      if (el) arrive(el); else if (raw !== 'top') console.warn('[doc] 조각에 맞는 제목이 없음 → 맨 위:', raw);
    }
    // 목차에서 같은 줄을 다시 눌러도(주소가 그대로라 hashchange가 없음) 붙잡음
    document.querySelectorAll('.toc-links').forEach((box) => box.addEventListener('click', (e) => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; /* 새 탭·새 창으로 열기 */ const a = e.target.closest('a'), el = a && document.getElementById(idOf(a)); if (el) pinSection?.(el); }));
    // 같은 문서 안 이동(목차·앵커): 브라우저가 옮긴 뒤 도착 강조 + 붙잡기
    addEventListener('hashchange', () => { const el = document.getElementById(hashText()); if (el && el.matches('h1,h2,h3,h4,h5,h6')) { flash(el); hold(el); pinSection?.(el); } });
  }

  // 도착한 제목 붙잡기 — md 그림에는 크기 정보가 없어서, 제목에 도착한 뒤 위쪽 그림이 늦게 들어오면 제목이 화면 아래로 밀립니다
  //   (브라우저 스크롤 고정이 바로 위 그림 문단을 기준으로 잡을 때. doc.css의 overflow-anchor: none과 함께 막음. 스크롤 고정이 없는 브라우저도 이것으로 막음).
  //   그림이 들어오거나 본문 높이가 바뀔 때마다 제목을 제자리로 되돌리고, 읽는 사람이 직접 움직이면(휠·터치·키·마우스) 바로 놓습니다.
  //   그림이 다 들어오면 또는 30초가 지나면 끝. rAF를 쓰지 않음(가려진 창에서도 동작).
  function hold(el) {
    releaseHold?.();
    const md = document.getElementById('doc');
    if (!md) return;
    const pending = () => [...md.querySelectorAll('img')].some((i) => !i.complete);
    if (!pending()) return;
    const USER = ['wheel', 'touchstart', 'keydown', 'pointerdown', 'mousedown'];
    let ro = null, timer = 0;
    const stop = () => {
      md.removeEventListener('load', onMedia, true); md.removeEventListener('error', onMedia, true);
      ro?.disconnect(); clearTimeout(timer);
      USER.forEach((t) => removeEventListener(t, stop, true));
      releaseHold = null;
    };
    const fix = () => {
      const want = parseFloat(getComputedStyle(el).scrollMarginTop) || 0;
      if (Math.abs(el.getBoundingClientRect().top - want) > 1) { el.scrollIntoView({ block: 'start', behavior: 'instant' }); pinSection?.(el); }
      if (!pending()) stop();
    };
    function onMedia(e) { if (e.target instanceof HTMLImageElement) fix(); }
    md.addEventListener('load', onMedia, true); md.addEventListener('error', onMedia, true);
    if ('ResizeObserver' in window) {                                  // 첫 알림(관찰 시작)은 건너뜀 → 목차 클릭의 부드러운 스크롤을 끊지 않음
      let first = true;
      ro = new ResizeObserver(() => { if (first) { first = false; return; } fix(); });
      ro.observe(md);
    }
    USER.forEach((t) => addEventListener(t, stop, { capture: true, passive: true }));
    timer = setTimeout(stop, 30000);
    releaseHold = stop;
  }

  // 준비 신호(점검 하네스용): 문서·Mermaid·코드 처리와 글꼴이 끝난 뒤
  function done() {
    (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => {
      html.dataset.docReady = '1'; resolveReady(report());
      const q = new URLSearchParams(location.search);
      if (q.get('pf-audit') === '1') writeAudit();
      if (q.get('p')) PF.staleBar([q.get('p')]);                         // 미리보기에서만: 빌드한 뒤 문서가 바뀌었으면 알림
    });
  }
  // ?pf-audit=1(headless 점검용): 그림까지 받은 뒤(최대 15초) #pf-audit에 report()의 base64 JSON — 슬라이드·포트폴리오 페이지와 같은 형식
  async function writeAudit() {
    const imgs = [...document.querySelectorAll('#doc img')];
    imgs.forEach((i) => { i.loading = 'eager'; });
    await Promise.race([Promise.all(imgs.map((i) => i.complete ? 0 : new Promise((r) => { i.addEventListener('load', r); i.addEventListener('error', r); }))), sleep(15000)]);
    let pre = document.getElementById('pf-audit');
    if (!pre) { pre = document.createElement('pre'); pre.id = 'pf-audit'; pre.hidden = true; pre.style.display = 'none'; document.body.appendChild(pre); }
    const bytes = new TextEncoder().encode(JSON.stringify(report()));
    let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    pre.textContent = btoa(bin);
  }
  function sleep(ms) { return new Promise((r) => setTimeout(r, ms)); }
})();
