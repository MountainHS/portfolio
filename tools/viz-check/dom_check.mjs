#!/usr/bin/env node
// 독립 HTML·SVG·Mermaid(.mmd) 그림을 헤드리스 Chrome/Edge로 열어 글자 겹침·넘침·크기·꺾임·빈 그림을 숫자로 잰다.
// 결과 규약과 코드 표: tools/viz-check/README.md. 브라우저 실행은 tools/check-deck.mjs의 withBrowser를 그대로 쓴다.
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { basename, dirname, extname, join, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { withBrowser } from '../check-deck.mjs';

// ── 임계값 (한 곳). 처음 값은 문제 목록의 후보값, 실측 뒤 조정 ─────────────────
export const LIMITS = {
  overlapPx: 1,              // VZ-TEXT-OVERLAP·VZ-TEXT-SHAPE: 교차 폭과 높이가 둘 다 이 값 이상이면 겹침 (V08 후보 1px)
  containTolerancePx: 0.5,   // 글자가 도형 안에 "다 들어감"으로 볼 여유
  outPx: 1,                  // VZ-OUT-OF-CANVAS: 이만큼 넘게 나가면 넘침
  minFontPx: 10,             // VZ-TINY-TEXT 기본값(--min-font). 슬라이드 tiny-diagram 기준
  narrowRatio: 0.5,          // VZ-NARROW-DIAGRAM: svg 표시 폭 ÷ 부모 칸 폭
  lineTolPx: 3,              // 줄 구분: 글자 상자 top이 이만큼 넘게 다르면 다른 줄
  wrapFailCharsPerLine: 2,   // VZ-LABEL-WRAP: 꺾인 라벨의 한 줄 평균 글자 수가 이 값 이하면 fail(한 글자씩 꺾임, V13), 넘으면 warn(Mermaid 자동 줄바꿈, 2026-12-09 사용자 결정)
  edgeSampleStepPx: 4,       // 간선 path를 getTotalLength로 몇 px마다 표본으로 뽑을지
  edgeMaxSamples: 400,
  edgeEndIgnorePx: 6,        // VZ-EDGE-CROSS: 끝점 이 거리 안의 교차는 같은 노드에서 만나는 것이라 뺌
  layoutShiftPx: 1,          // VZ-LAYOUT-SHIFT: 두 번 잰 bbox 차
  layoutShiftDelayMs: 1000,  // 두 번째로 잴 때까지 기다리는 시간
  driftPx: 2,                // VZ-SVG-FONT-DRIFT: 폭 차가 2px 또는
  driftRatio: 0.03,          //   3%를 넘으면 경고
  backgroundShapeRatio: 0.9, // svg 넓이의 이 비율 이상을 덮는 도형은 배경으로 보고 뺌
  readyTimeoutMs: 30000,     // 페이지 load 대기
  mermaidTimeoutMs: 20000,   // mermaid 그리기 대기
  mermaidStableMs: 2000,     // 오류로 멈춘 mermaid: DOM 변화가 이만큼 없으면 끝난 것으로 봄
  maxFindingsPerCode: 30     // 코드마다 화면·JSON에 낼 최대 건수(넘으면 "외 n건" 한 줄)
};

const ISSUE = {
  'VZ-TEXT-OVERLAP': 'V08', 'VZ-TEXT-SHAPE': 'V08', 'VZ-EDGE-CROSS': 'V09', 'VZ-OUT-OF-CANVAS': 'V03',
  'VZ-TINY-TEXT': 'V07', 'VZ-NARROW-DIAGRAM': 'V07', 'VZ-LABEL-WRAP': 'V13', 'VZ-WORD-BREAK': 'V19',
  'VZ-RENDER-MISSING': 'V14', 'VZ-LAYOUT-SHIFT': 'V37', 'VZ-SVG-FONT-DRIFT': 'V05'
};

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const workDir = join(repoRoot, 'output/check/viz-check/dom');
const usage = 'node tools/viz-check/dom_check.mjs <파일.html|.svg|.mmd | http://127.0.0.1:포트/...> [...] ' +
  '[--width 1280] [--selector <css>] [--json <out>] [--browser <path>] [--min-font 10] [--expect-svg <n>] [--mermaid-url <url>]';

export class InputError extends Error {}

// Mermaid·Pretendard는 상세 문서 렌더러(doc.html)와 같은 CDN 주소를 쓴다. 설정은 assets/doc.js:30과 같다
const MERMAID_CONFIG = { startOnLoad: false, theme: 'default', look: 'classic', layout: 'dagre', securityLevel: 'loose', fontFamily: 'Pretendard, sans-serif' };

export async function rendererAssets() {
  const html = await readFile(join(repoRoot, 'doc.html'), 'utf8');
  const mermaid = /https:\/\/cdn\.jsdelivr\.net\/npm\/mermaid@[\d.]+\/dist\/mermaid\.min\.js/.exec(html)?.[0];
  const pretendard = /https:\/\/cdn\.jsdelivr\.net\/gh\/orioncactus\/pretendard@[^"']+\/pretendard\.css/.exec(html)?.[0];
  if (!mermaid) throw new InputError('doc.html에서 Mermaid CDN 주소(mermaid@<버전>/dist/mermaid.min.js)를 찾지 못했습니다.');
  return { mermaid, pretendard, version: /mermaid@([\d.]+)/.exec(mermaid)[1] };
}

// 페이지가 mermaid를 그리기 전에 원문을 data-vz-src에 남긴다(VZ-LABEL-WRAP이 원문 줄 수를 셈)
const CAPTURE_SOURCE = `(() => {
  const keep = (el) => { if (!el || el.querySelector('svg')) return; const t = el.textContent; if (t && t.trim()) el.setAttribute('data-vz-src', t); };
  const scan = (node) => { if (node.nodeType !== 1) return; if (node.matches('.mermaid')) keep(node); node.querySelectorAll('.mermaid').forEach(keep); };
  new MutationObserver((list) => { for (const m of list) {
    const host = (m.target.nodeType === 1 ? m.target : m.target.parentElement)?.closest?.('.mermaid'); if (host) keep(host);
    m.addedNodes.forEach(scan);
  } }).observe(document, { childList: true, subtree: true, characterData: true });
  document.addEventListener('DOMContentLoaded', () => scan(document.documentElement));
})();`;

function mermaidPage(source, assets, mermaidUrl) {
  const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  return `<!doctype html><html lang="ko"><head><meta charset="utf-8">
${assets.pretendard ? `<link rel="stylesheet" href="${assets.pretendard}">` : ''}
<script src="${mermaidUrl}"></script>
<style>body{margin:16px;font-family:Pretendard,sans-serif}</style></head>
<body><div id="vz-root"><pre class="mermaid" data-vz-src="${esc(source).replace(/"/g, '&quot;')}">${esc(source)}</pre></div>
<script>
window.__vzMermaid = (async () => {
  if (!window.mermaid) return { error: 'mermaid-missing' };
  mermaid.initialize(${JSON.stringify(MERMAID_CONFIG)});
  try { await Promise.race([document.fonts.load('16px Pretendard'), new Promise((r) => setTimeout(r, 4000))]); } catch (e) { /* 글꼴 없이 진행 */ }
  try { await mermaid.run({ nodes: document.querySelectorAll('.mermaid') }); return { ok: true }; }
  catch (e) { return { error: String((e && e.message) || e).split('\\n')[0] }; }
})();
</script></body></html>`;
}

// ── 페이지 안에서 실행되는 함수들 (toString으로 보내므로 바깥 변수를 쓰지 않는다) ──────────

function pageWaitReady(limits) {
  return (async () => {
    const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
    const stop = Date.now() + limits.readyTimeoutMs;
    while (document.readyState !== 'complete' && Date.now() < stop) await sleep(50);
    const mmdResult = window.__vzMermaid ? await window.__vzMermaid : null;
    try { await document.fonts?.ready; } catch { /* 글꼴 대기 실패는 무시 */ }
    await Promise.all([...document.querySelectorAll('img, image')].map((img) => (typeof img.decode === 'function' ? img.decode().catch(() => null) : null)));
    const blocks = () => [...document.querySelectorAll('.mermaid')].filter((el) => !el.parentElement?.closest('.mermaid'));
    const usesMermaid = blocks().length > 0 || !!document.querySelector('script[src*="mermaid"]');
    if (usesMermaid && !window.mermaid) return { mermaidMissing: true, mmdResult };
    let last = '';
    let stableSince = Date.now();
    const mermaidStop = Date.now() + limits.mermaidTimeoutMs;
    while (blocks().length && Date.now() < mermaidStop) {
      const list = blocks();
      const drawn = list.filter((el) => el.querySelector('svg')).length;
      const processed = list.filter((el) => el.querySelector('svg') || el.hasAttribute('data-processed')).length;
      const signature = `${drawn}/${processed}/${list.length}/${document.querySelectorAll('svg').length}`;
      if (signature !== last) { last = signature; stableSince = Date.now(); }
      const quiet = Date.now() - stableSince;
      if (drawn === list.length && quiet >= 100) break;
      if (quiet >= limits.mermaidStableMs) break;
      await sleep(50);
    }
    try { await document.fonts?.ready; } catch { /* 위와 같음 */ }
    await Promise.race([new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))), sleep(200)]);
    return { mermaidMissing: false, mmdResult, blocks: blocks().length };
  })();
}

function pageSnapshot(selector) {
  const roots = selector ? [...document.querySelectorAll(selector)] : [document.documentElement];
  const pick = 'svg, img, table, figure, pre, canvas, video, iframe, h1, h2, h3, h4, p, li, th, td';
  const elements = [...new Set(roots.flatMap((root) => [...(root.matches(pick) ? [root] : []), ...root.querySelectorAll(pick)]))]
    .filter((el) => !(el.tagName.toLowerCase() === 'svg' && el.parentElement?.closest('svg')));
  const index = new Map(elements.map((el, i) => [el, i]));
  return elements.map((el) => {
    const r = el.getBoundingClientRect();
    let parent = -1;
    for (let up = el.parentElement; up; up = up.parentElement) if (index.has(up)) { parent = index.get(up); break; }
    const id = el.id ? `#${el.id.replace(/^mermaid-\d+/, 'mermaid')}` : '';
    const text = (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 20);
    return { tag: el.tagName.toLowerCase(), desc: `${el.tagName.toLowerCase()}${id}${text ? ` "${text}"` : ''}`, parent,
      rect: [r.left + scrollX, r.top + scrollY, r.right + scrollX, r.bottom + scrollY] };
  });
}

function pageMeasure(opts) {
  const L = opts.limits;
  const findings = [];
  const round = (v) => Math.round(v * 10) / 10;
  const boxOf = (r) => [round(r.left), round(r.top), round(r.right), round(r.bottom)];
  const roots = opts.selector ? [...document.querySelectorAll(opts.selector)] : [document.documentElement];
  if (opts.selector && !roots.length) return { error: `선택자에 맞는 요소가 없습니다: ${opts.selector}` };
  const all = (sel) => [...new Set(roots.flatMap((root) => [...(root.matches?.(sel) ? [root] : []), ...root.querySelectorAll(sel)]))];
  const isSvgDoc = document.documentElement instanceof SVGSVGElement;
  const css = (el) => getComputedStyle(el);
  const visible = (el) => !!el && (el.checkVisibility ? el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) : true);
  const isBlock = (el) => !/^(inline|contents)/.test(css(el).display) || el instanceof SVGElement;

  // 도형·간선을 묶은 바깥 svg(그림 하나) 목록과 이름
  const diagramSvgs = all('svg').filter((svg) => !svg.parentElement?.closest('svg'));
  const svgName = (svg) => {
    const i = diagramSvgs.indexOf(svg);
    const role = svg.getAttribute('aria-roledescription');
    return `svg[${i}]${role ? `(${role})` : ''}`;
  };
  const outerSvg = (el) => { let svg = el.closest('svg'); while (svg?.parentElement?.closest('svg')) svg = svg.parentElement.closest('svg'); return svg; };
  const describe = (el) => {
    if (!el) return '';
    const tag = el.tagName.toLowerCase();
    const id = el.id ? `#${el.id.replace(/^mermaid-\d+-?/, '')}` : '';
    const cls = (el.getAttribute('class') || '').trim().split(/\s+/).filter(Boolean).slice(0, 2).join('.');
    const text = (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 24);
    const svg = outerSvg(el);
    const where = svg && svg !== el ? `${svgName(svg)} ` : (svg === el ? '' : '');
    return `${where}${svg === el ? svgName(el) : `${tag}${id}${cls ? `.${cls}` : ''}`}${text && svg !== el ? ` "${text}"` : ''}`;
  };
  const add = (code, severity, el, message, rect) => findings.push({ code, severity, target: typeof el === 'string' ? el : describe(el), message, ...(rect ? { bbox: boxOf(rect) } : {}) });
  const ctmScale = (el) => { const m = el.getScreenCTM?.(); return m ? Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)) : 1; };
  const union = (rects) => rects.reduce((u, r) => ({ left: Math.min(u.left, r.left), top: Math.min(u.top, r.top), right: Math.max(u.right, r.right), bottom: Math.max(u.bottom, r.bottom) }),
    { left: Infinity, top: Infinity, right: -Infinity, bottom: -Infinity });
  const inter = (a, b) => ({ left: Math.max(a.left, b.left), top: Math.max(a.top, b.top), right: Math.min(a.right, b.right), bottom: Math.min(a.bottom, b.bottom) });
  const overlaps = (a, b) => { const i = inter(a, b); return i.right - i.left >= L.overlapPx && i.bottom - i.top >= L.overlapPx ? i : null; };
  const inside = (a, b, tol) => a.left >= b.left - tol && a.top >= b.top - tol && a.right <= b.right + tol && a.bottom <= b.bottom + tol;
  const lineCount = (rects) => {
    const tops = rects.filter((r) => r.width > 0.5 && r.height > 0.5).map((r) => r.top).sort((a, b) => a - b);
    let lines = 0; let last = -Infinity;
    for (const top of tops) if (top - last > L.lineTolPx) { lines++; last = top; }
    return lines;
  };
  const noPaint = (el) => { const s = css(el); return (s.fill === 'none' || parseFloat(s.fillOpacity) === 0) && (s.stroke === 'none' || parseFloat(s.strokeOpacity) === 0 || parseFloat(s.strokeWidth) === 0); };
  const hiddenDef = (el) => !!el.closest('defs, marker, clipPath, mask, pattern, symbol, title, desc, metadata');

  // ── 1. 보이는 글자 모으기 ──────────────────────────────────────────
  // kind: svg(<text>), fo(foreignObject 안 HTML 글), html(그 밖 HTML 글)
  const texts = [];
  for (const el of all('text')) {
    if (!(el instanceof SVGTextElement) || hiddenDef(el) || !el.textContent.trim() || !visible(el) || noPaint(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    const sizes = [el, ...el.querySelectorAll('tspan')].map((t) => parseFloat(css(t).fontSize)).filter((v) => v > 0);
    texts.push({ el, kind: 'svg', rects: [r], box: r, svg: outerSvg(el), block: el, fontPx: Math.min(...sizes), scale: ctmScale(el) });
  }
  const skipTags = new Set(['SCRIPT', 'STYLE', 'TITLE', 'DESC', 'NOSCRIPT', 'TEMPLATE', 'TEXTAREA', 'OPTION', 'text', 'tspan', 'textPath', 'title', 'desc', 'style', 'script']);
  for (const root of roots) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const parent = node.parentElement;
      if (!parent || !node.textContent.trim() || skipTags.has(parent.tagName) || parent.closest('text, defs, marker, title, desc, metadata') || !visible(parent)) continue;
      if (parent.closest('svg') && !parent.closest('foreignObject')) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      let rects = [...range.getClientRects()].filter((r) => r.width > 0 && r.height > 0);
      if (!rects.length) continue;
      const style = css(parent);
      const lineHeight = parseFloat(style.lineHeight);
      // 글자 상자(글꼴 높이)가 줄 높이보다 크면 줄 높이로 줄인다(줄 간격이 좁은 본문을 겹침으로 잘못 보지 않게)
      if (lineHeight > 0) rects = rects.map((r) => (r.height > lineHeight ? DOMRect.fromRect({ x: r.left, y: r.top + (r.height - lineHeight) / 2, width: r.width, height: lineHeight }) : r));
      let block = parent;
      while (block.parentElement && !isBlock(block)) block = block.parentElement;
      const fo = parent.closest('foreignObject');
      const scale = fo ? ctmScale(fo) : (block.offsetWidth ? block.getBoundingClientRect().width / block.offsetWidth : 1);
      texts.push({ el: parent, node, kind: fo ? 'fo' : 'html', rects, box: union(rects), svg: fo ? outerSvg(fo) : null, block, fontPx: parseFloat(style.fontSize), scale });
    }
  }

  // ── 2. 도형과 간선 ───────────────────────────────────────────────
  const edgeSel = 'path[data-edge="true"], .edgePaths path, .edgePath path, path.transition, path.flowchart-link, path.relation, g.edges path, path.edge, g.edge > path';
  const edgeEls = new Set(all(edgeSel).filter((el) => !hiddenDef(el)));
  const shapes = [];
  for (const el of all('rect, polygon, circle, ellipse, path')) {
    if (edgeEls.has(el) || hiddenDef(el) || !visible(el) || noPaint(el)) continue;
    if (el.tagName === 'path' && css(el).fill === 'none') continue; // 칠하지 않은 path는 선(축·격자)
    // 배경 영역: gantt 격자·오늘 선·구역 줄, sequence의 box·rect 묶음(메시지가 경계를 넘는 것이 정상)
    if (el.closest('.grid, .today, .error-icon') || /\b(section\d*|error-icon)\b/.test(el.getAttribute('class') || '')) continue;
    if (el.matches('rect.rect') && outerSvg(el)?.getAttribute('aria-roledescription') === 'sequence') continue;
    const svg = outerSvg(el);
    if (!svg) continue;
    const r = el.getBoundingClientRect();
    const sr = svg.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (r.width * r.height >= L.backgroundShapeRatio * sr.width * sr.height) continue; // 그림 전체 배경
    shapes.push({ el, svg, box: r });
  }
  const edges = [];
  for (const el of edgeEls) {
    if (!visible(el) || css(el).stroke === 'none' || typeof el.getTotalLength !== 'function') continue;
    const length = el.getTotalLength();
    const m = el.getScreenCTM();
    if (!m || !(length > 0)) continue;
    const n = Math.min(L.edgeMaxSamples, Math.max(2, Math.ceil(length / L.edgeSampleStepPx)));
    const points = [];
    for (let i = 0; i <= n; i++) { const p = el.getPointAtLength((length * i) / n); points.push(new DOMPoint(p.x, p.y).matrixTransform(m)); }
    const mid = points[Math.floor(points.length / 2)];
    edges.push({ el, svg: outerSvg(el), points, mid, key: el.getAttribute('data-id') || el.id || '' });
  }

  // ── VZ-TEXT-OVERLAP: 글자 상자 쌍 교차 ──────────────────────────────
  {
    const pieces = texts.flatMap((t, i) => t.rects.map((r) => ({ i, r }))).sort((a, b) => a.r.left - b.r.left);
    const active = [];
    const seen = new Set();
    for (const piece of pieces) {
      for (let k = active.length - 1; k >= 0; k--) if (active[k].r.right <= piece.r.left) active.splice(k, 1);
      for (const other of active) {
        if (other.i === piece.i) continue;
        const a = texts[Math.min(other.i, piece.i)]; const b = texts[Math.max(other.i, piece.i)];
        const pair = `${Math.min(other.i, piece.i)}:${Math.max(other.i, piece.i)}`;
        if (seen.has(pair)) continue;
        if (a.kind !== 'svg' && b.kind !== 'svg' && a.block === b.block) continue; // 같은 글 흐름 안은 브라우저가 겹치지 않게 놓음
        if (a.el.contains(b.el) && a.kind === 'svg') continue;
        const hit = overlaps(other.r, piece.r);
        if (!hit) continue;
        seen.add(pair);
        add('VZ-TEXT-OVERLAP', 'fail', a.el, `글자 "${b.el.textContent.trim().slice(0, 24)}"(${describe(b.el)})와 ${round(hit.right - hit.left)}×${round(hit.bottom - hit.top)}px 겹침`, hit);
      }
      active.push(piece);
    }
  }

  // ── VZ-TEXT-SHAPE: 라벨과 남의 도형, 라벨과 간선 ──────────────────────
  const ownerOf = (el) => el.closest('g.node, g.cluster, g.edgeLabel, g.note, g.actor, [data-vz-owner]');
  // <g><rect/><text/></g>처럼 도형이 하나뿐인 묶음이면 그 도형이 글자의 것(gantt처럼 막대 여럿을 한 g에 둔 경우는 아님)
  const smallGroup = (el) => {
    const g = el.parentElement;
    if (!g || g.tagName !== 'g') return null;
    return [...g.children].filter((c) => /^(rect|polygon|circle|ellipse|path)$/.test(c.tagName)).length === 1 ? g : null;
  };
  const owns = (label, shape) => {
    const owner = ownerOf(label);
    if (owner && owner.contains(shape)) return true;
    const group = label.tagName === 'text' ? smallGroup(label) : null;
    if (group && group.contains(shape)) return true;
    const textId = label.closest('text')?.id || '';
    return !!textId && textId.endsWith('-text') && shape.id === textId.slice(0, -5); // Mermaid gantt: 막대 id + "-text"
  };
  const isBar = (shape) => /\b(task|milestone|bar)\b/.test(shape.getAttribute('class') || '') || shape.hasAttribute('data-vz-bar');
  const paints = (shape, area) => {
    const m = shape.getScreenCTM()?.inverse();
    if (!m || typeof shape.isPointInFill !== 'function') return true;
    for (let ix = 0; ix < 7; ix++) for (let iy = 0; iy < 5; iy++) {
      const x = area.left + 0.5 + ((area.right - area.left - 1) * ix) / 6;
      const y = area.top + 0.5 + ((area.bottom - area.top - 1) * iy) / 4;
      const p = new DOMPoint(x, y).matrixTransform(m);
      if (shape.isPointInFill(p) || shape.isPointInStroke(p)) return true;
    }
    return false;
  };
  const labels = texts.filter((t) => t.svg);
  for (const t of labels) {
    for (const s of shapes) {
      if (s.svg !== t.svg || owns(t.el, s.el) || s.el.contains(t.el)) continue;
      const hit = overlaps(t.box, s.box);
      if (!hit) continue;
      const contained = inside(t.box, s.box, L.containTolerancePx);
      if (contained && !isBar(s.el)) continue; // 칸·노드 안에 놓인 글자는 정상
      if (!contained && !paints(s.el, hit)) continue; // 도형의 bbox만 스침
      add('VZ-TEXT-SHAPE', 'fail', t.el, `${contained ? '남의 막대 안에 놓임' : '남의 도형과 겹침'}: ${describe(s.el)} (${round(hit.right - hit.left)}×${round(hit.bottom - hit.top)}px)`, hit);
    }
  }
  const segHitsRect = (a, b, r) => { // Liang–Barsky
    let t0 = 0; let t1 = 1; const dx = b.x - a.x; const dy = b.y - a.y;
    for (const [p, q] of [[-dx, a.x - r.left], [dx, r.right - a.x], [-dy, a.y - r.top], [dy, r.bottom - a.y]]) {
      if (p === 0) { if (q < 0) return false; continue; }
      const t = q / p;
      if (p < 0) { if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; }
    }
    return true;
  };
  const edgeLabelKey = (el) => el.closest('g.edgeLabel')?.querySelector('[data-id]')?.getAttribute('data-id') || el.closest('g.edgeLabel [data-id]')?.getAttribute('data-id') || null;
  for (const e of edges) {
    for (const t of labels) {
      if (t.svg !== e.svg) continue;
      const key = edgeLabelKey(t.el);
      if (key && key === e.key) continue;
      const near = t.box;
      if (!key && t.el.closest('g.edgeLabel') && e.mid.x >= near.left - 2 && e.mid.x <= near.right + 2 && e.mid.y >= near.top - 2 && e.mid.y <= near.bottom + 2) continue;
      const shrink = { left: near.left + L.overlapPx, top: near.top + L.overlapPx, right: near.right - L.overlapPx, bottom: near.bottom - L.overlapPx };
      if (shrink.right <= shrink.left || shrink.bottom <= shrink.top) continue;
      let hit = false;
      for (let i = 1; i < e.points.length && !hit; i++) hit = segHitsRect(e.points[i - 1], e.points[i], shrink);
      if (hit) add('VZ-TEXT-SHAPE', 'fail', t.el, `간선 ${e.key || describe(e.el)}이 라벨을 지나감`, near);
    }
  }

  // ── VZ-EDGE-CROSS: 간선 꺾은선 쌍 교차 수 ─────────────────────────
  for (const svg of diagramSvgs) {
    const list = edges.filter((e) => e.svg === svg);
    const crossings = [];
    const nearEnd = (p, e) => [e.points[0], e.points[e.points.length - 1]].some((q) => Math.hypot(p.x - q.x, p.y - q.y) <= L.edgeEndIgnorePx);
    for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) {
      const a = list[i].points; const b = list[j].points;
      let count = 0;
      for (let p = 1; p < a.length; p++) for (let q = 1; q < b.length; q++) {
        const p0 = a[p - 1]; const p1 = a[p]; const q0 = b[q - 1]; const q1 = b[q];
        const d = (p1.x - p0.x) * (q1.y - q0.y) - (p1.y - p0.y) * (q1.x - q0.x);
        if (Math.abs(d) < 1e-9) continue;
        const t = ((q0.x - p0.x) * (q1.y - q0.y) - (q0.y - p0.y) * (q1.x - q0.x)) / d;
        const u = ((q0.x - p0.x) * (p1.y - p0.y) - (q0.y - p0.y) * (p1.x - p0.x)) / d;
        if (t < 0 || t >= 1 || u < 0 || u >= 1) continue;
        const x = { x: p0.x + t * (p1.x - p0.x), y: p0.y + t * (p1.y - p0.y) };
        if (nearEnd(x, list[i]) || nearEnd(x, list[j])) continue;
        count++;
      }
      if (count) crossings.push(`${list[i].key || i}×${list[j].key || j}${count > 1 ? `(${count})` : ''}`);
    }
    if (crossings.length) add('VZ-EDGE-CROSS', 'warn', svg, `간선 교차 ${crossings.length}쌍: ${crossings.slice(0, 6).join(', ')}${crossings.length > 6 ? ' …' : ''}`, svg.getBoundingClientRect());
  }

  // ── VZ-OUT-OF-CANVAS: viewBox·부모 칸·뷰포트 밖 ───────────────────
  const canvasOf = (svg) => {
    const vb = svg.viewBox?.baseVal;
    const m = svg.getScreenCTM();
    if (vb && vb.width > 0 && vb.height > 0 && m) {
      const a = new DOMPoint(vb.x, vb.y).matrixTransform(m); const b = new DOMPoint(vb.x + vb.width, vb.y + vb.height).matrixTransform(m);
      return { left: Math.min(a.x, b.x), top: Math.min(a.y, b.y), right: Math.max(a.x, b.x), bottom: Math.max(a.y, b.y) };
    }
    return svg.getBoundingClientRect();
  };
  const sticks = (box, frame) => Math.max(frame.left - box.left, box.right - frame.right, frame.top - box.top, box.bottom - frame.bottom);
  const outReported = new Set();
  for (const svg of diagramSvgs) {
    if (!visible(svg)) continue;
    const canvas = canvasOf(svg);
    for (const item of [...texts.filter((t) => t.svg === svg), ...shapes.filter((s) => s.svg === svg)]) {
      const over = sticks(item.box, canvas);
      if (over > L.outPx) { outReported.add(item.el); add('VZ-OUT-OF-CANVAS', 'fail', item.el, `svg viewBox 밖으로 ${round(over)}px 나감`, item.box); }
    }
    if (!isSvgDoc && svg.parentElement) {
      const parent = svg.parentElement; const ps = css(parent); const pr = parent.getBoundingClientRect();
      const content = { left: pr.left + parseFloat(ps.borderLeftWidth) + parseFloat(ps.paddingLeft), right: pr.right - parseFloat(ps.borderRightWidth) - parseFloat(ps.paddingRight) };
      const sr = svg.getBoundingClientRect();
      const over = Math.max(content.left - sr.left, sr.right - content.right);
      if (over > L.outPx) { outReported.add(svg); add('VZ-OUT-OF-CANVAS', 'fail', svg, `부모 칸(${describe(parent)}) 밖으로 ${round(over)}px 나감`, sr); }
    }
  }
  const clipAncestor = (el) => {
    for (let up = el.parentElement; up && up !== document.documentElement && up !== document.body; up = up.parentElement) {
      if (up.tagName === 'foreignObject') return up;
      const s = css(up);
      if (/hidden|clip/.test(s.overflowX) || /hidden|clip/.test(s.overflowY)) return up;
    }
    return null;
  };
  const scrolls = (el) => { for (let up = el.parentElement; up && up !== document.body && up !== document.documentElement; up = up.parentElement) { const s = css(up); if (/auto|scroll/.test(s.overflowX)) return true; } return false; };
  for (const t of texts.filter((x) => x.kind !== 'svg')) {
    if (outReported.has(t.el)) continue;
    const clip = clipAncestor(t.el);
    if (clip) {
      const over = sticks(t.box, clip.getBoundingClientRect());
      if (over > L.outPx) { outReported.add(t.el); add('VZ-OUT-OF-CANVAS', 'fail', t.el, `${describe(clip)}에 ${round(over)}px 잘림`, t.box); continue; }
    }
    if (!isSvgDoc && !t.svg && !scrolls(t.el)) {
      const over = Math.max(-t.box.left, t.box.right - document.documentElement.clientWidth);
      if (over > L.outPx) { outReported.add(t.el); add('VZ-OUT-OF-CANVAS', 'fail', t.el, `뷰포트 밖으로 ${round(over)}px 나감`, t.box); }
    }
  }

  // ── VZ-TINY-TEXT: 실효 글자 = 계산된 font-size × 화면 표시 배율 ───────────
  {
    const groups = new Map();
    for (const t of texts) {
      const eff = t.fontPx * t.scale;
      if (!(eff < opts.minFont)) continue;
      const key = t.svg || t.el;
      const g = groups.get(key) || { n: 0, min: Infinity, sample: t };
      g.n++; if (eff < g.min) { g.min = eff; g.sample = t; }
      groups.set(key, g);
    }
    for (const [key, g] of groups) {
      const total = key instanceof SVGSVGElement ? texts.filter((t) => t.svg === key).length : 1;
      add('VZ-TINY-TEXT', 'fail', key, `실효 글자 ${round(g.min)}px < ${opts.minFont}px (글자 ${g.n}/${total}개, 예: "${g.sample.el.textContent.trim().slice(0, 16)}" ${round(g.sample.fontPx)}px × 배율 ${g.sample.scale.toFixed(2)})`, key.getBoundingClientRect());
    }
  }

  // ── VZ-NARROW-DIAGRAM: 줄어든 그림의 표시 폭 ÷ 부모 칸 폭 ─────────────
  if (!isSvgDoc) {
    for (const svg of diagramSvgs) {
      if (!visible(svg) || (texts.filter((t) => t.svg === svg).length < 2 && !svg.getAttribute('aria-roledescription'))) continue;
      let parent = svg.parentElement;
      while (parent && !isBlock(parent)) parent = parent.parentElement;
      if (!parent) continue;
      const ps = css(parent);
      const column = parent.clientWidth - parseFloat(ps.paddingLeft) - parseFloat(ps.paddingRight);
      const width = svg.getBoundingClientRect().width;
      const natural = svg.viewBox?.baseVal?.width || width;
      const ratio = width / column;
      if (column > 0 && ratio < L.narrowRatio && width < natural - 1) {
        add('VZ-NARROW-DIAGRAM', 'warn', svg, `표시 폭 ${round(width)}px ÷ 부모 칸 ${round(column)}px = ${ratio.toFixed(2)} < ${L.narrowRatio} (원래 폭 ${round(natural)}px에서 줄어듦)`, svg.getBoundingClientRect());
      }
    }
  }

  // ── VZ-LABEL-WRAP: 노드 라벨의 보이는 줄 수 > 원문 줄 수 ───────────────
  {
    const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const sourceLines = (src, id) => {
      const m = new RegExp(`(?:^|[\\s;&>|-])${escapeRe(id)}\\s*(?:\\[\\[|\\[\\(|\\(\\[|\\(\\(\\(|\\(\\(|\\[\\/|\\[\\\\|\\{\\{|\\[|\\(|\\{|>)\\s*("[^"]*"|[^\\]\\)\\}\\n]*)`, 'm').exec(src);
      if (!m) return null;
      const label = m[1].replace(/^"|"$/g, '').replace(/^`|`$/g, '');
      return label.split(/<br\s*\/?>|\n/i).length;
    };
    for (const node of all('svg g.node')) {
      const label = node.querySelector('g.label, .label, text');
      if (!label || !visible(label)) continue;
      const fo = label.querySelector('foreignObject');
      let shown; let written = null;
      if (fo) {
        const rects = [];
        const walker = document.createTreeWalker(fo, NodeFilter.SHOW_TEXT);
        for (let n = walker.nextNode(); n; n = walker.nextNode()) { if (!n.textContent.trim()) continue; const r = document.createRange(); r.selectNodeContents(n); rects.push(...r.getClientRects()); }
        shown = lineCount(rects);
        written = 1 + fo.querySelectorAll('br').length + Math.max(0, fo.querySelectorAll('p').length - 1);
      } else {
        const leaves = [...label.querySelectorAll('tspan')].filter((t) => !t.querySelector('tspan'));
        shown = leaves.length ? lineCount(leaves.map((t) => t.getBoundingClientRect())) : 1;
        const src = node.closest('.mermaid')?.getAttribute('data-vz-src') || node.closest('[data-vz-src]')?.getAttribute('data-vz-src');
        const id = node.getAttribute('data-id') || /(?:flowchart|state)-(.+)-\d+$/.exec(node.id || '')?.[1];
        if (src && id) written = sourceLines(src, id) ?? 1;
      }
      if (written != null && shown > written) {
        const charsPerLine = label.textContent.replace(/\s/g, '').length / shown;
        const severity = charsPerLine <= L.wrapFailCharsPerLine ? 'fail' : 'warn';
        add('VZ-LABEL-WRAP', severity, label, `노드 라벨이 ${shown}줄로 보임(원문 ${written}줄, 한 줄 평균 ${charsPerLine.toFixed(1)}자)`, label.getBoundingClientRect());
      }
    }
  }

  // ── VZ-WORD-BREAK: 표 칸 낱말 하나가 두 줄에 걸침 ─────────────────────
  for (const cell of all('td, th')) {
    if (!visible(cell)) continue;
    const broken = [];
    const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const word = /[^\s·,.;:!?()[\]{}<>/\\|"'“”‘’、。・\-–—~]+/gu;
      for (let m = word.exec(node.textContent); m; m = word.exec(node.textContent)) {
        if (m[0].length < 2) continue;
        const range = document.createRange();
        range.setStart(node, m.index); range.setEnd(node, m.index + m[0].length);
        const lines = lineCount([...range.getClientRects()]);
        if (lines > 1) broken.push(`${m[0]}(${lines}줄)`);
      }
    }
    if (broken.length) add('VZ-WORD-BREAK', 'fail', cell, `낱말이 중간에서 줄바꿈: ${broken.slice(0, 5).join(', ')}`, cell.getBoundingClientRect());
  }

  // ── VZ-RENDER-MISSING: 빈 그림·mermaid 오류·svg 수 ─────────────────
  const isError = (svg) => svg.getAttribute('aria-roledescription') === 'error' || !!svg.querySelector('.error-icon, .error-text');
  const blocks = all('.mermaid').filter((el) => !el.parentElement?.closest('.mermaid'));
  let drawn = 0;
  for (const block of blocks) {
    const svg = block.querySelector('svg');
    if (!svg) add('VZ-RENDER-MISSING', 'fail', block, 'mermaid 블록에 svg가 없음(그리기 실패)', block.getBoundingClientRect());
    else if (isError(svg)) add('VZ-RENDER-MISSING', 'fail', block, `mermaid 오류 그림: ${(svg.querySelector('.error-text')?.textContent || '').trim().slice(0, 60)}`, svg.getBoundingClientRect());
    else drawn++;
  }
  if (blocks.length && drawn < blocks.length) add('VZ-RENDER-MISSING', 'fail', 'mermaid', `mermaid 블록 ${blocks.length}개 중 그려진 svg ${drawn}개`);
  const good = diagramSvgs.filter((svg) => !isError(svg));
  for (const svg of good) {
    if (!visible(svg) && !isSvgDoc) continue;
    const r = svg.getBoundingClientRect();
    let content = null;
    try { content = svg.getBBox(); } catch { /* 그려지지 않은 svg */ }
    if (r.width < 1 || r.height < 1) add('VZ-RENDER-MISSING', 'fail', svg, `svg 표시 크기 ${round(r.width)}×${round(r.height)}px`, r);
    else if (!content || content.width < 1 || content.height < 1) add('VZ-RENDER-MISSING', 'fail', svg, 'svg 안에 그려진 것이 없음(내용 bbox 0)', r);
  }
  if (opts.expectSvg != null && good.length !== opts.expectSvg) add('VZ-RENDER-MISSING', 'fail', 'svg', `svg ${good.length}개, 기대 ${opts.expectSvg}개`);
  else if (opts.expectSvg == null && opts.needSvg && !good.length) add('VZ-RENDER-MISSING', 'fail', 'svg', 'svg가 0개');

  // ── VZ-SVG-FONT-DRIFT: matplotlib 저장 폭과 브라우저 폭 비교 ─────────────
  if (opts.fontDrift) {
    const used = new Map();
    for (const entry of opts.fontDrift.texts || []) {
      let el = null;
      if (entry.gid) { const g = document.getElementById(entry.gid); el = g?.tagName === 'text' ? g : g?.querySelector('text'); }
      if (!el && entry.text != null) {
        const nth = used.get(entry.text) || 0; used.set(entry.text, nth + 1);
        el = [...document.querySelectorAll('text')].filter((t) => t.textContent.trim() === String(entry.text).trim())[nth] || null;
      }
      if (!el) { add('VZ-SVG-FONT-DRIFT', 'warn', entry.gid || `"${entry.text}"`, 'bbox.json 항목에 맞는 <text>를 찾지 못함'); continue; }
      const width = el.getBBox().width;
      const diff = Math.abs(width - entry.width);
      if (diff > L.driftPx || diff > L.driftRatio * entry.width) {
        add('VZ-SVG-FONT-DRIFT', 'warn', el, `브라우저 폭 ${round(width)} vs 저장 때 ${round(entry.width)} (차 ${round(diff)}, ${((diff / entry.width) * 100).toFixed(1)}%) — 글꼴 ${css(el).fontFamily}`, el.getBoundingClientRect());
      }
    }
  }

  return { findings, svgCount: good.length, blocks: blocks.length, texts: texts.length, edges: edges.length };
}

// ── node 쪽 ─────────────────────────────────────────────────────────

async function evaluate(cdp, fn, ...args) {
  const result = await cdp('Runtime.evaluate', {
    expression: `(${fn.toString()})(${args.map((a) => JSON.stringify(a ?? null)).join(',')})`,
    awaitPromise: true, returnByValue: true, timeout: 45000
  });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
  return result.result.value;
}

const pause = (ms) => new Promise((done) => setTimeout(done, ms));

function resolveInput(input) {
  if (/^https?:\/\//i.test(input)) {
    const url = new URL(input);
    if (!['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname)) throw new InputError(`로컬 주소(http://127.0.0.1…)만 받습니다: ${input}`);
    return { kind: 'url', url: url.href, label: input };
  }
  const path = resolve(input);
  if (!existsSync(path)) throw new InputError(`파일이 없습니다: ${input}`);
  const ext = extname(path).toLowerCase();
  if (!['.html', '.htm', '.svg', '.mmd'].includes(ext)) throw new InputError(`.html·.svg·.mmd 파일만 받습니다: ${input}`);
  const label = relative(process.cwd(), path).replace(/\\/g, '/') || basename(path);
  return { kind: ext.slice(1).replace('htm', 'html').replace('htmll', 'html'), path, url: pathToFileURL(path).href, label };
}

// 브라우저 하나로 여러 입력을 검사할 때: withDomBrowser(browser, (check) => check(input, options))
export async function withDomBrowser(browserPath, use) {
  const assets = await rendererAssets();
  await mkdir(workDir, { recursive: true });
  await withBrowser(browserPath, async (cdp) => {
    await cdp('Page.addScriptToEvaluateOnNewDocument', { source: CAPTURE_SOURCE });
    await use((input, options = {}) => checkOne(cdp, assets, input, options));
  });
}

export async function checkOne(cdp, assets, input, options = {}) {
  const target = resolveInput(input);
  const limits = { ...LIMITS };
  const minFont = Number(options.minFont ?? LIMITS.minFontPx);
  const expectSvg = options.expectSvg == null ? null : Number(options.expectSvg);
  const mermaidUrl = options.mermaidUrl || assets.mermaid;
  let tempFile = null;
  let url = target.url;
  if (target.kind === 'mmd') {
    const source = (await readFile(target.path, 'utf8')).replace(/^﻿/, '');
    tempFile = join(workDir, `_tmp-${process.pid}-${Date.now()}-${basename(target.path)}.html`);
    await writeFile(tempFile, mermaidPage(source, assets, mermaidUrl));
    url = pathToFileURL(tempFile).href;
  }
  let fontDrift = null;
  if (target.kind === 'svg') {
    const bboxPath = target.path.replace(/\.svg$/i, '.bbox.json');
    const svgText = await readFile(target.path, 'utf8');
    if (existsSync(bboxPath) && /matplotlib/i.test(svgText)) {
      try { fontDrift = JSON.parse(await readFile(bboxPath, 'utf8')); }
      catch (error) { throw new InputError(`${basename(bboxPath)}를 JSON으로 읽지 못했습니다: ${error.message}`); }
      if (!Array.isArray(fontDrift.texts)) throw new InputError(`${basename(bboxPath)}에 texts 배열이 없습니다.`);
    }
  }
  try {
    await cdp('Emulation.setDeviceMetricsOverride', { width: Number(options.width || 1280), height: 900, deviceScaleFactor: 1, mobile: false });
    const opened = await cdp('Page.navigate', { url });
    if (opened.errorText) throw new InputError(`열지 못했습니다(${opened.errorText}): ${target.label}`);
    const stop = Date.now() + LIMITS.readyTimeoutMs;
    while (true) {
      const state = await evaluate(cdp, () => [location.href, document.readyState]).catch(() => ['', '']);
      if (state[0] === url && state[1] === 'complete') break;
      if (Date.now() > stop) throw new InputError(`페이지가 ${LIMITS.readyTimeoutMs / 1000}초 안에 load되지 않았습니다: ${target.label}`);
      await pause(50);
    }
    const ready = await evaluate(cdp, pageWaitReady, limits);
    if (ready.mermaidMissing || ready.mmdResult?.error === 'mermaid-missing') {
      throw new InputError(`Mermaid를 받지 못했습니다(${mermaidUrl}) — 네트워크에서 cdn.jsdelivr.net에 연결되는지 확인해 주세요.`);
    }
    const first = await evaluate(cdp, pageSnapshot, options.selector || null);
    const firstAt = Date.now();
    const measured = await evaluate(cdp, pageMeasure, {
      limits, selector: options.selector || null, minFont, expectSvg, fontDrift,
      needSvg: target.kind === 'mmd' || target.kind === 'svg'
    });
    if (measured.error) throw new InputError(measured.error);
    await pause(Math.max(0, LIMITS.layoutShiftDelayMs - (Date.now() - firstAt)));
    const second = await evaluate(cdp, pageSnapshot, options.selector || null);
    const findings = [...measured.findings, ...layoutShift(first, second)];
    if (ready.mmdResult?.error && !findings.some((f) => f.code === 'VZ-RENDER-MISSING')) {
      findings.push({ code: 'VZ-RENDER-MISSING', severity: 'fail', target: 'mermaid', message: `mermaid 오류: ${ready.mmdResult.error}` });
    }
    return capFindings(findings.map((f) => ({ ...f, target: `${target.label} ${f.target}`.trim(), issue: ISSUE[f.code], case: `failures/${f.code}.md` })));
  } finally {
    if (tempFile) await rm(tempFile, { force: true });
  }
}

function layoutShift(first, second) {
  const out = [];
  if (first.length !== second.length) {
    out.push({ code: 'VZ-LAYOUT-SHIFT', severity: 'fail', target: 'page', message: `주요 요소 수가 ${first.length}→${second.length}개로 바뀜(${LIMITS.layoutShiftDelayMs}ms 뒤)` });
  }
  const changed = new Set();
  for (let i = 0; i < Math.min(first.length, second.length); i++) {
    const a = first[i]; const b = second[i];
    if (a.tag !== b.tag) break;
    const diff = Math.max(...a.rect.map((v, k) => Math.abs(v - b.rect[k])));
    if (diff <= LIMITS.layoutShiftPx) continue;
    changed.add(i);
    if (changed.has(a.parent)) continue; // 바깥 요소가 이미 바뀜
    const [w0, h0, w1, h1] = [a.rect[2] - a.rect[0], a.rect[3] - a.rect[1], b.rect[2] - b.rect[0], b.rect[3] - b.rect[1]];
    out.push({ code: 'VZ-LAYOUT-SHIFT', severity: 'fail', target: a.desc,
      message: `로드 직후와 ${LIMITS.layoutShiftDelayMs}ms 뒤 bbox 차 ${Math.round(diff * 10) / 10}px (${Math.round(w0)}×${Math.round(h0)} → ${Math.round(w1)}×${Math.round(h1)})`, bbox: b.rect.map((v) => Math.round(v * 10) / 10) });
  }
  return out;
}

function capFindings(findings) {
  const byCode = new Map();
  const out = [];
  for (const f of findings) {
    const n = (byCode.get(f.code) || 0) + 1;
    byCode.set(f.code, n);
    if (n <= LIMITS.maxFindingsPerCode) out.push(f);
  }
  for (const [code, n] of byCode) {
    if (n > LIMITS.maxFindingsPerCode) {
      const sample = findings.find((f) => f.code === code);
      out.push({ code, severity: sample.severity, target: sample.target.split(' ')[0], message: `같은 결함 외 ${n - LIMITS.maxFindingsPerCode}건 더(${n}건 중 ${LIMITS.maxFindingsPerCode}건만 표시)`, issue: sample.issue });
    }
  }
  return out;
}

export function formatFindings(findings) {
  const lines = findings.map((f) => `${f.severity === 'fail' ? 'FAIL' : 'WARN'} ${f.code} ${f.target} — ${f.message}`);
  const fail = findings.filter((f) => f.severity === 'fail').length;
  lines.push(`viz-check: fail ${fail} / warn ${findings.length - fail}`);
  return { text: lines.join('\n'), fail };
}

export async function main(args) {
  const { positionals, values } = parseArgs({ args, allowPositionals: true, options: {
    width: { type: 'string' }, selector: { type: 'string' }, json: { type: 'string' }, browser: { type: 'string' },
    'min-font': { type: 'string' }, 'expect-svg': { type: 'string' }, 'mermaid-url': { type: 'string' }, help: { type: 'boolean' }
  } });
  if (values.help) { console.log(usage); return 0; }
  if (!positionals.length) throw new InputError(usage);
  for (const [name, value] of [['width', values.width], ['min-font', values['min-font']], ['expect-svg', values['expect-svg']]]) {
    if (value != null && !(Number(value) >= 0)) throw new InputError(`--${name}는 숫자여야 합니다: ${value}`);
  }
  positionals.forEach(resolveInput); // 브라우저를 띄우기 전에 입력 확인
  const options = { width: values.width, selector: values.selector, minFont: values['min-font'], expectSvg: values['expect-svg'], mermaidUrl: values['mermaid-url'] };
  const findings = [];
  await withDomBrowser(values.browser, async (check) => { for (const input of positionals) findings.push(...await check(input, options)); });
  const { text, fail } = formatFindings(findings);
  console.log(text);
  if (values.json) await writeFile(resolve(values.json), `${JSON.stringify(findings, null, 2)}\n`);
  return fail ? 1 : 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try { process.exitCode = await main(process.argv.slice(2)); }
  catch (error) {
    console.error(`viz-check 입력 오류: ${error.message}`);
    process.exitCode = 2;
  }
}
