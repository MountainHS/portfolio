#!/usr/bin/env node
// 이 포크의 실제 페이지(슬라이드 project.html · 상세 문서 doc.html · 포트폴리오 페이지 index.html)를
// 미리보기 서버에서 열어 숫자로 재는 그림 결정론 검사기. 결과 규약·코드 표는 tools/viz-check/README.md.
// 브라우저 실행·DevTools 연결은 tools/check-deck.mjs의 withBrowser를 그대로 씁니다(1440×900, 배율 1).
import { readdir, writeFile, mkdir } from 'node:fs/promises';
import { basename, dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { withBrowser } from '../check-deck.mjs';

const usage = 'node tools/viz-check/page_check.mjs <deck|doc|portfolio> [프로젝트 폴더|--all] [--url <미리보기>] [--json <out>] [--probe <이름>] [--browser <경로>]';

// ── 임계값(문제 목록 후보값에서 시작, 실측 뒤 조정) ──
const T = {
  wordBreakTol: 2,          // 낱말 조각의 줄 top 차가 이 값(논리 px)보다 크면 다른 줄
  pairedWidthRatio: 0.15,   // V24 paired 흐름 칸 글 폭 ÷ 본문 폭
  pairedCharsPerLine: 4,    // V24 한 줄 평균 글자 수
  codeBarGap: 2,            // V29 강조 막대 오른쪽 끝 ~ 첫 글자 왼쪽 끝(논리 px)
  shiftWaitMs: 1000,        // V37 로드 직후 측정과 두 번째 측정 사이
  shiftTol: 1,              // V37 bbox 변화 허용(논리 px)
  diagramWidthRatio: 0.5,   // V07 Mermaid 표시 폭 ÷ 본문 칸 폭(가로형 그림만)
  minEffectiveText: 10,     // V07·V52 실효 글자(글자 px × 표시 폭 ÷ viewBox 폭)
  minFigureWidth: 120,      // V52 기능 그림 표시 폭
  minFontSize: 12,          // V53 보이는 글 computed font-size
  tocTol: { x: 2, font: 0.25 }, // V46 목차 단계 사이 들여쓰기·글자 차이가 둘 다 이 값 미만이면 구분 안 됨
  screenMinWidth: 1100,     // V51 기능 카드 3개 한 줄을 기대하는 창 폭
  screenFeatureCols: 3,     // V51
  printMinCols: 2,          // V54 인쇄 카드 열 수
  printWidth: 703,          // A4 210mm − 여백 12mm×2 = 186mm ≈ 703px(portfolio.css @page)
  rowTol: 2,                // 같은 줄로 보는 top 차
  memoWaitMs: 8000          // V44 편집 모드 메모 표시를 기다리는 최대 시간
};
// V53 장식 글자(작아도 읽기 대상이 아님) — 이 선택자 안의 글은 개수에서 뺌
const DECOR_SELECTORS = ['.eyebrow', '.pf-newtab-icon', '.pf-newtab-sr', '[aria-hidden="true"]', '.sr-only', '.skip-link', '.pf-hud'];

const PROBES = {
  deck: {
    'paired-narrow': 'VZ-PAIRED-NARROW', 'code-card-split': 'VZ-CODE-SPLIT', 'code-bar-gap': 'VZ-CODE-HIGHLIGHT-GAP',
    'table-word-break': 'VZ-WORD-BREAK', 'late-resize': 'VZ-LAYOUT-SHIFT', 'memo-border': 'VZ-BORDER-INVISIBLE'
  },
  doc: {
    'diagram-tiny-text': 'VZ-TINY-TEXT', 'diagram-narrow': 'VZ-NARROW-DIAGRAM', 'diagram-adjacent': 'VZ-DIAGRAM-ADJACENT',
    'toc-flat': 'VZ-TOC-LEVEL', 'table-word-break': 'VZ-WORD-BREAK'
  },
  portfolio: {
    'link-split': 'VZ-LINK-GROUP', 'feature-two-cols': 'VZ-CARD-COLUMNS', 'print-one-col': 'VZ-CARD-COLUMNS',
    'feature-image-narrow': 'VZ-NARROW-DIAGRAM', 'tiny-font': 'VZ-TINY-TEXT'
  }
};
export const probeCodes = PROBES;

class InputError extends Error {}

export async function run(args) {
  const { positionals, values } = parseArgs({ args, allowPositionals: true, options: {
    all: { type: 'boolean' }, url: { type: 'string' }, json: { type: 'string' }, probe: { type: 'string' },
    browser: { type: 'string' }, help: { type: 'boolean' }
  } });
  if (values.help) { console.log(usage); return 0; }
  const [page, project] = positionals;
  if (!PROBES[page] || positionals.length > 2) throw new InputError(usage);
  if (values.probe && !PROBES[page][values.probe]) throw new InputError(`--probe(${page}): ${Object.keys(PROBES[page]).join(', ')}`);
  const base = new URL(values.url || 'http://127.0.0.1:4600');
  if (!['http:', 'https:'].includes(base.protocol) || !['127.0.0.1', 'localhost', '[::1]'].includes(base.hostname)) {
    throw new InputError('미리보기 주소는 localhost의 HTTP(S)여야 합니다.');
  }
  const available = (await readdir(new URL('../../data/projects/', import.meta.url), { withFileTypes: true }))
    .filter((entry) => entry.isFile() && entry.name.endsWith('.json')).map((entry) => basename(entry.name, '.json')).sort();
  let ids = [null];
  if (page !== 'portfolio') {
    if (Boolean(values.all) === Boolean(project)) throw new InputError(`${usage}\n프로젝트: ${available.join(', ')}`);
    ids = values.all ? available : [project];
    if (!ids.every((id) => available.includes(id))) throw new InputError(`프로젝트: ${available.join(', ')}`);
    if (values.probe && values.all) throw new InputError('--probe는 프로젝트 하나에만 씁니다.');
  }
  try { await fetch(base, { signal: AbortSignal.timeout(3000) }); }
  catch { throw new InputError(`미리보기 서버(${base.href})가 꺼져 있습니다. powershell -File preview.ps1 server`); }

  const results = [], notes = [];
  await withBrowser(values.browser, async (cdp) => {
    for (const id of ids) {
      if (page === 'deck') results.push(...await checkDeck(cdp, base, id, values.probe, notes));
      if (page === 'doc') results.push(...await checkDoc(cdp, base, id, values.probe));
      if (page === 'portfolio') results.push(...await checkPortfolio(cdp, base, values.probe));
    }
  });
  for (const r of results) console.log(`${r.severity === 'fail' ? 'FAIL' : 'WARN'} ${r.code} ${r.target} — ${r.message}`);
  for (const note of notes) console.log(`참고 ${note}`);
  const fails = results.filter((r) => r.severity === 'fail').length;
  console.log(`viz-check: fail ${fails} / warn ${results.length - fails}`);
  if (values.json) {
    await mkdir(dirname(resolve(values.json)), { recursive: true });
    await writeFile(resolve(values.json), `${JSON.stringify(results, null, 2)}\n`);
  }
  return fails ? 1 : 0;
}

// ── 브라우저 쪽 ──

async function evaluate(cdp, fn, ...parameters) {
  const result = await cdp('Runtime.evaluate', {
    expression: `(${fn.toString()})((${pageLib.toString()})(), ${parameters.map((arg) => JSON.stringify(arg)).join(',')})`,
    awaitPromise: true, returnByValue: true, timeout: 55000
  });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
  return result.result.value;
}

async function open(cdp, url, waitFor) {
  const opened = await cdp('Page.navigate', { url: url.href });
  if (opened.errorText) throw new Error(`${url.href}: ${opened.errorText}`);
  await evaluate(cdp, async (_, expected, kind) => {
    const stop = Date.now() + 40000;
    const wait = () => new Promise((done) => setTimeout(done, 50));
    const here = () => `${location.origin}${location.pathname}${location.search}`;
    const api = () => ({ deck: window.PFScene?.whenReady, doc: window.PFDoc?.whenReady, portfolio: window.PFPage?.whenReady }[kind]);
    while (here() !== expected || !api()) { if (Date.now() > stop) throw new Error(`${kind} 페이지가 준비되지 않음: ${expected}`); await wait(); }
    if (kind === 'deck') while (PFScene.ready !== 'yes') { if (Date.now() > stop) throw new Error(`슬라이드 준비 시간 초과: ${expected}`); await wait(); }
    await api()();
    await document.fonts.ready;
    await Promise.all([...document.images].map((img) => (img.complete ? null : img.decode().catch(() => null))));
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  }, `${url.origin}${url.pathname}${url.search}`, waitFor);
}

async function checkDeck(cdp, base, id, probe, notes) {
  const url = new URL('project.html', base);
  url.searchParams.set('p', id);
  url.searchParams.set('view', 'scroll');
  const results = [];
  if (probe !== 'memo-border') {
    await open(cdp, url, 'deck');
    results.push(...await evaluate(cdp, deckPage, id, probe || null, T));
  }
  if (!probe || probe === 'memo-border') {
    await open(cdp, url, 'deck');
    const memo = await evaluate(cdp, deckEditMemo, id, probe || null, T);
    if (memo.skipped) notes.push(`${id} VZ-BORDER-INVISIBLE 건너뜀 — ${memo.skipped}`);
    results.push(...memo.results);
  }
  return results;
}

async function checkDoc(cdp, base, id, probe) {
  const url = new URL('doc.html', base);
  url.searchParams.set('p', id);
  await open(cdp, url, 'doc');
  return evaluate(cdp, docPage, id, probe || null, T);
}

async function checkPortfolio(cdp, base, probe) {
  const url = new URL('index.html', base);
  await open(cdp, url, 'portfolio');
  const results = [];
  if (probe !== 'print-one-col') results.push(...await evaluate(cdp, portfolioPage, 'screen', probe || null, T, DECOR_SELECTORS));
  try {
    await cdp('Emulation.setEmulatedMedia', { media: 'print' });
    await cdp('Emulation.setDeviceMetricsOverride', { width: T.printWidth, height: 1000, deviceScaleFactor: 1, mobile: false });
    results.push(...await evaluate(cdp, portfolioPage, 'print', probe === 'print-one-col' ? probe : null, T, DECOR_SELECTORS));
  } finally {
    await cdp('Emulation.setEmulatedMedia', { media: '' });
    await cdp('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  }
  return results;
}

// 아래 함수들은 브라우저 안에서 실행됩니다(바깥 변수 사용 불가). 첫 인자 L = pageLib() 결과.
function pageLib() {
  const results = [];
  const box = (target) => {
    const r = target?.getBoundingClientRect ? target.getBoundingClientRect() : target;
    if (!r) return undefined;
    return [r.left + scrollX, r.top + scrollY, r.right + scrollX, r.bottom + scrollY].map((v) => Math.round(v));
  };
  const push = (code, severity, target, message, where, issue) => {
    const item = { code, severity, target, message, issue, case: `failures/${code}.md` };
    const bbox = where ? box(where) : undefined;
    if (bbox) item.bbox = bbox;
    results.push(item);
  };
  const visible = (el) => Boolean(el && el.getClientRects().length &&
    (el.checkVisibility ? el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : true));
  const distinct = (values, tol) => values.slice().sort((a, b) => a - b).reduce((acc, v) => {
    if (!acc.length || v - acc[acc.length - 1] > tol) acc.push(v);
    return acc;
  }, []);
  const short = (text, n = 24) => { const t = String(text || '').replace(/\s+/g, ' ').trim(); return t.length > n ? `${t.slice(0, n)}…` : t; };
  const alpha = (color) => {
    if (!color || color === 'transparent') return 0;
    const m = /rgba?\(([^)]+)\)/.exec(color);
    if (!m) return 1;
    const parts = m[1].split(/[\s,/]+/).filter(Boolean);
    return parts.length >= 4 ? parseFloat(parts[3]) : 1;
  };
  // 표 칸 안 낱말(공백·구두점 사이)이 두 줄 이상에 걸친 것: [{ word: '리팩토/링', rect }]
  const brokenWords = (cell, tol) => {
    const out = [];
    const re = /[^\s·•,.:;!?/\\()[\]{}<>"'“”‘’「」『』、，。|+=~\-–—→←↔*&%#@^`]+/gu;
    const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!visible(node.parentElement)) continue;
      for (const m of node.data.matchAll(re)) {
        if ([...m[0]].length < 2) continue;
        const range = document.createRange();
        range.setStart(node, m.index);
        range.setEnd(node, m.index + m[0].length);
        const rects = [...range.getClientRects()].filter((r) => r.width > 0.5);
        if (distinct(rects.map((r) => r.top), tol).length < 2) continue;
        let marked = '', prevTop = null;
        for (let i = 0; i < m[0].length; i++) {
          const one = document.createRange();
          one.setStart(node, m.index + i);
          one.setEnd(node, m.index + i + 1);
          const r = [...one.getClientRects()].find((x) => x.width > 0);
          if (r && prevTop !== null && Math.abs(r.top - prevTop) > tol) marked += '/';
          if (r) prevTop = r.top;
          marked += m[0][i];
        }
        out.push({ word: marked, rect: rects[0] });
      }
    }
    return out;
  };
  return { results, push, box, visible, distinct, short, alpha, brokenWords };
}

async function deckPage(L, projectId, probe, T) {
  const { push, visible, distinct, short, brokenWords } = L;
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const project = await (await fetch(`data/projects/${projectId}.json`)).json();
  const modelIds = new Set((project.deck?.slides || []).map((slide) => `d-${slide.key}`));
  const scenes = all(document, '#deck > .pf-scene');
  const sceneOf = (el) => el.closest('.pf-scene');
  const scaleOf = (el) => sceneOf(el).getBoundingClientRect().width / 1280;
  const baseOf = (id) => {
    let cur = id;
    for (let m = /^(.*)-(\d+|t\d+)$/.exec(cur); m && !modelIds.has(cur) && document.getElementById(m[1]); m = /^(.*)-(\d+|t\d+)$/.exec(cur)) cur = m[1];
    return cur;
  };
  const target = (el, extra = '') => `${projectId}#${sceneOf(el)?.id || '?'}${extra ? ` ${extra}` : ''}`;
  const need = (el, what) => { if (!el) throw new Error(`--probe ${probe}: ${what}이(가) 이 슬라이드에 없습니다.`); return el; };

  // V29 강조 막대(box-shadow inset) 오른쪽 끝 ~ 그 줄 첫 글자 왼쪽 끝(논리 px). 글자가 없으면 null
  const barGap = (line) => {
    const scale = scaleOf(line);
    const shadow = getComputedStyle(line).boxShadow;
    const inset = shadow.split(/,(?![^(]*\))/).find((part) => part.includes('inset'));
    const bar = inset ? Math.max(0, parseFloat((inset.replace(/rgba?\([^)]*\)/, '').match(/-?[\d.]+px/) || ['0'])[0])) : 0;
    const walker = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const i = node.data.search(/\S/);
      if (i < 0) continue;
      const range = document.createRange();
      range.setStart(node, i);
      range.setEnd(node, i + 1);
      const r = range.getBoundingClientRect();
      return (r.left - line.getBoundingClientRect().left) / scale - bar;
    }
    return null;
  };
  const highlightedLines = (fig) => all(fig, '.code-line.highlighted');

  // V37 측정 대상과 첫 측정(글꼴·그림 로드 직후)
  const shiftTargets = all(document, '#deck > .pf-scene :is(figure.vbox, figure.vbox table, .ncard, .fstep, .pf-body)').filter(visible);
  const snap = () => shiftTargets.map((el) => {
    const s = sceneOf(el).getBoundingClientRect(), r = el.getBoundingClientRect(), k = s.width / 1280;
    return [(r.left - s.left) / k, (r.top - s.top) / k, r.width / k, r.height / k];
  });

  // ── probe: 브라우저 안에서만 DOM·CSS를 망침 ──
  if (probe === 'paired-narrow') {
    const p = need(document.querySelector('#deck .dk-paired .paired-panel :is(.fstep, .ncard) p'), 'paired 패널 요점');
    p.style.maxWidth = '2.2em';
  }
  if (probe === 'code-card-split') {
    // 강조 번호와 같은 번호 카드가 있는 장면에서 카드를 다른 장면으로 옮기고, 그 장면을 같은 묶음(<id>-9)으로 이름 바꿈
    const host = need(scenes.find((s) => all(s, '.code-marker').some((m) => all(s, '.ncard .num').some((n) => n.textContent.trim() === m.dataset.point))), '번호 강조와 같은 번호 카드가 있는 코드 장면');
    const point = all(host, '.code-marker').find((m) => all(host, '.ncard .num').some((n) => n.textContent.trim() === m.dataset.point)).dataset.point;
    const card = all(host, '.ncard').find((c) => c.querySelector('.num')?.textContent.trim() === point);
    const other = need(scenes.find((s) => s !== host && s.id !== 'cover' && s.querySelector('.pf-body')), '다른 장면');
    other.id = `${host.id}-9`;
    other.querySelector('.pf-body').append(card);
  }
  if (probe === 'code-bar-gap') {
    const fig = need(all(document, '#deck figure[data-kind="code"]').find((f) => highlightedLines(f).length && highlightedLines(f).every((l) => (barGap(l) ?? 99) >= T.codeBarGap)), '강조 막대 간격이 넉넉한 코드');
    highlightedLines(fig)[0].style.boxShadow = 'inset 48px 0 #70DEEC';
  }
  if (probe === 'table-word-break') {
    const cell = need(all(document, '#deck figure[data-kind="table"] :is(td, th)').find((c) => visible(c) && /[^\s]{3,}/.test(c.textContent) && !brokenWords(c, T.wordBreakTol * scaleOf(c)).length), '낱말이 안 끊긴 표 칸');
    cell.innerHTML = `<span style="display:inline-block;width:1.4em;word-break:break-all">${cell.innerHTML}</span>`;
  }
  if (probe === 'late-resize') {
    const el = need(shiftTargets.find((x) => x.matches('.ncard')) || shiftTargets[0], '측정 대상 카드');
    setTimeout(() => { el.style.height = `${el.getBoundingClientRect().height / scaleOf(el) + 24}px`; }, 300);
  }
  const first = snap();

  // V24 paired 흐름 칸이 좁아 글이 세로로 깨짐
  for (const p of all(document, '#deck .dk-paired .paired-panel :is(.fstep, .ncard) p').filter(visible)) {
    const body = p.closest('.pf-body') || sceneOf(p);
    const ratio = p.getBoundingClientRect().width / body.getBoundingClientRect().width;
    const range = document.createRange();
    range.selectNodeContents(p);
    const lines = distinct([...range.getClientRects()].filter((r) => r.width > 0.5).map((r) => r.top), T.wordBreakTol * scaleOf(p)).length || 1;
    const chars = p.textContent.replace(/\s/g, '').length;
    const perLine = chars / lines;
    if (ratio < T.pairedWidthRatio || (lines > 1 && perLine < T.pairedCharsPerLine)) {
      push('VZ-PAIRED-NARROW', 'warn', target(p), `paired 칸 글 폭 ${(ratio * 100).toFixed(1)}%(기준 ${T.pairedWidthRatio * 100}%), ${lines}줄·줄당 ${perLine.toFixed(1)}자(기준 ${T.pairedCharsPerLine}자) "${short(p.textContent)}"`, p, 'V24');
    }
  }

  // V28 코드 쪼개짐: 같은 코드 블록이 이어지는 장면으로 나뉨(warn) · 중괄호 깊이 불균형(warn) · 강조 번호와 카드가 다른 장면(fail)
  const figs = all(document, '#deck > .pf-scene figure[data-kind="code"]').map((fig) => ({
    fig, sceneId: sceneOf(fig).id, base: baseOf(sceneOf(fig).id), vi: fig.dataset.visualIndex,
    start: +fig.dataset.sourceStart, end: +fig.dataset.sourceEnd,
    caption: (fig.querySelector('figcaption')?.textContent || '').trim(), text: fig.querySelector('pre > code')?.textContent || ''
  }));
  // 이어 붙이기: 같은 묶음(장면 key)의 다른 장면에서 같은 코드 블록의 다음 줄이거나, 캡션의 메서드가 같으면 한 사슬
  const methodsOf = (caption) => (caption.includes(' · ') ? caption.split(' · ')[0].split(' / ').map((m) => m.trim()) : []);
  const chains = [];
  for (const f of figs) {
    const chain = chains.find((c) => { const last = c.at(-1); return last.base === f.base && last.sceneId !== f.sceneId &&
      ((last.vi === f.vi && f.start === last.end + 1) || methodsOf(f.caption).some((m) => c.some((x) => methodsOf(x.caption).includes(m)))); });
    if (chain) chain.push(f); else chains.push([f]);
  }
  const methodOf = (caption) => caption.split(' · ')[0].split(' / ')[0] || caption;
  for (const chain of chains) {
    if (chain.length > 1) {
      push('VZ-CODE-SPLIT', 'warn', `${projectId}#${chain[0].sceneId}`, `${methodOf(chain[0].caption)} 코드가 장면 ${chain.length}개로 나뉨(${chain.map((f) => `${f.sceneId}:${f.start}-${f.end}`).join(', ')})`, chain[0].fig, 'V28');
    }
    const code = chain.map((f) => f.text).join('\n')
      .replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '').replace(/@?"(?:[^"\\\n]|\\.)*"/g, '""').replace(/'(?:[^'\\\n]|\\.)'/g, "''");
    const depth = (code.match(/\{/g) || []).length - (code.match(/\}/g) || []).length;
    if (depth !== 0) {
      push('VZ-CODE-SPLIT', 'warn', `${projectId}#${chain[0].sceneId}`, `${methodOf(chain[0].caption)} 발췌(${chain[0].start}-${chain.at(-1).end}줄)의 중괄호 깊이 차 ${depth > 0 ? '+' : ''}${depth}(블록 중간에서 끊김)`, chain[0].fig, 'V28');
    }
  }
  const cardNums = (scene) => new Set(all(scene, '.ncard .num').map((n) => n.textContent.trim()));
  for (const scene of scenes) {
    const mine = cardNums(scene);
    const group = scenes.filter((s) => s !== scene && baseOf(s.id) === baseOf(scene.id));
    for (const marker of all(scene, '.code-marker')) {
      const point = marker.dataset.point;
      if (mine.has(point)) continue;
      const holder = group.find((s) => cardNums(s).has(point));
      if (holder) push('VZ-CODE-SPLIT', 'fail', target(marker, `강조 ${point}`), `강조 ${point}번 줄은 ${scene.id}, 설명 카드 ${point}번은 ${holder.id}에 있음(다른 장면)`, marker, 'V28');
    }
  }

  // V29 강조 막대가 첫 글자에 붙음(코드 그림 하나에 한 줄)
  for (const fig of all(document, '#deck figure[data-kind="code"]')) {
    const tight = highlightedLines(fig).map((line) => ({ line, gap: barGap(line) })).filter((x) => x.gap !== null && x.gap < T.codeBarGap);
    if (tight.length) {
      push('VZ-CODE-HIGHLIGHT-GAP', 'warn', target(fig, methodOf((fig.querySelector('figcaption')?.textContent || '').trim())),
        `강조 막대와 첫 글자 간격 < ${T.codeBarGap}px인 줄 ${tight.length}개(줄 ${tight.map((x) => `${x.line.dataset.sourceLine}:${x.gap.toFixed(1)}px`).join(', ')})`, tight[0].line, 'V29');
    }
  }

  // V19 표 칸 낱말 끊김
  for (const cell of all(document, '#deck figure[data-kind="table"] :is(td, th)').filter(visible)) {
    const broken = brokenWords(cell, T.wordBreakTol * scaleOf(cell));
    if (broken.length) push('VZ-WORD-BREAK', 'fail', target(cell, `표 칸 "${short(cell.textContent, 16)}"`), `낱말이 중간에서 끊김: ${broken.map((b) => `「${b.word}」`).join(' ')}`, broken[0].rect, 'V19');
  }

  // V37 로드 뒤 크기 변화(장면 기준 좌표, 장면마다 한 줄)
  await new Promise((done) => setTimeout(done, T.shiftWaitMs));
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  const second = snap();
  const shifted = new Map();
  shiftTargets.forEach((el, i) => {
    const d = Math.max(...first[i].map((v, k) => Math.abs(v - second[i][k])));
    if (d <= T.shiftTol) return;
    const id = sceneOf(el).id;
    if (!shifted.has(id)) shifted.set(id, []);
    shifted.get(id).push({ el, d });
  });
  for (const [id, list] of shifted) {
    const worst = list.reduce((a, b) => (b.d > a.d ? b : a));
    push('VZ-LAYOUT-SHIFT', 'fail', `${projectId}#${id}`, `로드 뒤 ${T.shiftWaitMs}ms 사이 요소 ${list.length}개 크기·위치 변화(최대 ${worst.d.toFixed(1)}px, ${worst.el.tagName.toLowerCase()}.${[...worst.el.classList].join('.')})`, worst.el, 'V37');
  }
  return L.results;
}

// V44 편집 모드에서 고친 칸 메모 표시(outline·border)가 보이는지, 그 칸이 비지 않았는지
async function deckEditMemo(L, projectId, probe, T) {
  const { push, visible, alpha, short } = L;
  const stop = Date.now() + T.memoWaitMs;
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));
  let toggle;
  while (!(toggle = document.querySelector('.pf-edit-toggle')) && Date.now() < stop) await wait(100);
  if (!toggle) {
    if (probe) throw new Error('--probe memo-border: 편집 모드 버튼이 없습니다(편집 서버 edit-server.py 필요).');
    return { skipped: '편집 모드 버튼 없음(편집 서버가 아님)', results: [] };
  }
  toggle.click();
  let count = -1, stableSince = Date.now();
  while (Date.now() < stop) {
    const now = document.querySelectorAll('[data-pf-memo]').length;
    if (now !== count) { count = now; stableSince = Date.now(); }
    if (document.body.classList.contains('pf-editing') && Date.now() - stableSince > 800) break;
    await wait(100);
  }
  if (probe === 'memo-border') {
    const fresh = document.querySelector('.pf-scene[id^="d-"] .pf-title:not([data-pf-memo])');
    if (!fresh) throw new Error('--probe memo-border: 메모 표시를 붙일 장면 제목이 없습니다.');
    fresh.dataset.pfMemo = 'applied';
    document.head.insertAdjacentHTML('beforeend', '<style>.pf-editing .pf-scene * { outline-color: transparent !important; }</style>');
  }
  const seen = (cs, side) => cs[`${side}Style`] !== 'none' && parseFloat(cs[`${side}Width`]) >= 1 && alpha(cs[`${side}Color`]) > 0;
  const borderSeen = (cs) => ['Top', 'Right', 'Bottom', 'Left'].some((s) => seen(cs, `border${s}`));
  for (const el of document.querySelectorAll('[data-pf-memo]')) {
    if (!visible(el)) continue;
    const cs = getComputedStyle(el);
    const where = `${projectId}#${el.closest('.pf-scene')?.id || '?'} 메모(${el.dataset.pfMemo})`;
    if (!seen(cs, 'outline') && !borderSeen(cs)) {
      push('VZ-BORDER-INVISIBLE', 'fail', where, `메모 테두리가 안 보임(outline ${cs.outlineStyle} ${cs.outlineWidth} ${cs.outlineColor}) "${short(el.textContent)}"`, el, 'V44');
    }
    if (!el.innerText.replace(/\s/g, '').length) push('VZ-BORDER-INVISIBLE', 'fail', where, '메모가 붙은 칸에 보이는 글이 없음', el, 'V44');
  }
  return { results: L.results };
}

async function docPage(L, projectId, probe, T) {
  const { push, visible, short, brokenWords } = L;
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const need = (el, what) => { if (!el) throw new Error(`--probe ${probe}: ${what}이(가) 이 문서에 없습니다.`); return el; };
  const figs = () => all(document, '#doc figure.mmd').filter((f) => f.querySelector('.mermaid svg') && visible(f));
  const label = (fig) => fig.dataset.label || fig.querySelector('.mermaid')?.id || 'mermaid';

  if (probe === 'diagram-tiny-text') {
    const fig = need(figs()[0], 'Mermaid 다이어그램');
    const id = fig.querySelector('.mermaid').id;
    document.head.insertAdjacentHTML('beforeend', `<style>#${id} svg :is(text, tspan, span, div, p) { font-size: 6px !important; }</style>`);
  }
  if (probe === 'diagram-narrow') {
    const fig = need(figs().find((f) => { const vb = f.querySelector('.mermaid svg').viewBox.baseVal; return vb.width >= vb.height; }), '가로형 Mermaid 다이어그램');
    const svg = fig.querySelector('.mermaid svg');
    svg.style.maxWidth = 'none';
    svg.style.width = `${fig.closest('.md').clientWidth * 0.3}px`;
  }
  if (probe === 'diagram-adjacent') {
    const fig = need(figs()[0], 'Mermaid 다이어그램');
    fig.after(fig.cloneNode(true));
  }
  if (probe === 'toc-flat') {
    document.head.insertAdjacentHTML('beforeend', '<style>.toc-links a.h3, .toc-links a.h4 { padding-left: 10px !important; font-size: 13.5px !important; }</style>');
  }
  if (probe === 'table-word-break') {
    const cell = need(all(document, '#doc table :is(td, th)').find((c) => visible(c) && /[^\s]{3,}/.test(c.textContent) && !brokenWords(c, T.wordBreakTol).length), '낱말이 안 끊긴 표 칸');
    cell.innerHTML = `<span style="display:inline-block;width:1.4em;word-break:break-all">${cell.innerHTML}</span>`;
  }
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));

  // V07 Mermaid 실효 글자·표시 폭
  for (const fig of figs()) {
    const svg = fig.querySelector('.mermaid svg');
    const vb = svg.viewBox.baseVal;
    const r = svg.getBoundingClientRect();
    if (!vb || !vb.width || !r.width) continue;
    const scale = r.width / vb.width;
    const sizes = all(svg, 'text, tspan, foreignObject span, foreignObject div, foreignObject p')
      .filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim()))
      .map((el) => parseFloat(getComputedStyle(el).fontSize)).filter((v) => v > 0).sort((a, b) => a - b);
    if (sizes.length) {
      const median = sizes[Math.floor(sizes.length / 2)];
      const eff = median * scale;
      if (eff < T.minEffectiveText) {
        push('VZ-TINY-TEXT', 'fail', `doc:${projectId} ${label(fig)}`, `다이어그램 실효 글자 ${eff.toFixed(2)}px(글자 ${median}px × 표시 ${Math.round(r.width)} ÷ viewBox ${Math.round(vb.width)}) < ${T.minEffectiveText}px`, svg, 'V07');
      }
    }
    const column = fig.closest('.md') || fig.parentElement;
    const ratio = r.width / column.clientWidth;
    if (vb.width >= vb.height && ratio < T.diagramWidthRatio) {
      push('VZ-NARROW-DIAGRAM', 'warn', `doc:${projectId} ${label(fig)}`, `가로형 다이어그램 표시 폭 ${Math.round(r.width)}px = 본문 칸 ${column.clientWidth}px의 ${(ratio * 100).toFixed(0)}%(기준 ${T.diagramWidthRatio * 100}%)`, svg, 'V07');
    }
  }

  // V17 다이어그램 둘 사이에 본문 글이 없음(제목은 본문으로 세지 않음)
  const list = figs();
  for (let i = 1; i < list.length; i++) {
    const range = document.createRange();
    range.setStartAfter(list[i - 1]);
    range.setEndBefore(list[i]);
    let chars = 0;
    const walker = document.createTreeWalker(range.commonAncestorContainer, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!range.intersectsNode(node) || node.parentElement.closest('figure.mmd, h1, h2, h3, h4, h5, h6') || !visible(node.parentElement)) continue;
      chars += node.data.replace(/\s/g, '').length;
    }
    if (!chars) push('VZ-DIAGRAM-ADJACENT', 'warn', `doc:${projectId} ${label(list[i - 1])} → ${label(list[i])}`, '다이어그램 둘 사이에 본문 글이 0자', list[i], 'V17');
  }

  // V46 목차 단계 구분(사이드 목차·작은 화면 목차 대화상자 둘 다, computed 값으로)
  for (const box of all(document, '.toc-links')) {
    const where = box.closest('dialog') ? '목차 대화상자' : '사이드 목차';
    const levels = ['h2', 'h3', 'h4'].map((lv) => ({ lv, a: box.querySelector(`a.${lv}`) })).filter((x) => x.a);
    for (let i = 1; i < levels.length; i++) {
      const [up, down] = [levels[i - 1], levels[i]].map(({ lv, a }) => { const cs = getComputedStyle(a); return { lv, x: parseFloat(cs.paddingLeft), font: parseFloat(cs.fontSize) }; });
      if (Math.abs(up.x - down.x) < T.tocTol.x && Math.abs(up.font - down.font) < T.tocTol.font) {
        push('VZ-TOC-LEVEL', 'fail', `doc:${projectId} ${where} ${up.lv}/${down.lv}`, `목차 ${up.lv}·${down.lv} 항목의 들여쓰기(${up.x}px·${down.x}px)와 글자(${up.font}px·${down.font}px)가 같음`, box.closest('dialog') ? null : levels[i].a, 'V46');
      }
    }
  }

  // V19 표 칸 낱말 끊김
  for (const cell of all(document, '#doc table :is(td, th)').filter(visible)) {
    const broken = brokenWords(cell, T.wordBreakTol);
    if (broken.length) push('VZ-WORD-BREAK', 'fail', `doc:${projectId} 표 칸 "${short(cell.textContent, 16)}"`, `낱말이 중간에서 끊김: ${broken.map((b) => `「${b.word}」`).join(' ')}`, broken[0].rect, 'V19');
  }
  return L.results;
}

async function portfolioPage(L, mode, probe, T, decor) {
  const { push, visible, distinct, short } = L;
  const all = (root, sel) => [...root.querySelectorAll(sel)];
  const need = (el, what) => { if (!el) throw new Error(`--probe ${probe}: ${what}이(가) 포트폴리오 페이지에 없습니다.`); return el; };
  const projectOf = (el) => el.closest('.detail')?.id?.replace(/^p-/, '') || el.closest('section[id]')?.id || '';
  const linkKey = (a) => { const c = a.cloneNode(true); c.querySelectorAll('.pf-newtab-sr, .pf-newtab-icon').forEach((x) => x.remove()); return c.textContent.replace(/\s*\(.*$/s, '').trim(); };
  const ordered = (els) => {
    const tops = distinct(els.map((e) => e.getBoundingClientRect().top), 4);
    const row = (e) => tops.findIndex((t) => e.getBoundingClientRect().top <= t + 4);
    return els.slice().sort((a, b) => row(a) - row(b) || a.getBoundingClientRect().left - b.getBoundingClientRect().left);
  };
  const firstRow = (items) => { const top = Math.min(...items.map((x) => x.getBoundingClientRect().top)); return items.filter((x) => x.getBoundingClientRect().top - top <= T.rowTol).length; };
  const shownImage = (img) => {
    const r = img.getBoundingClientRect();
    const fit = getComputedStyle(img).objectFit;
    if (!img.naturalWidth || !img.naturalHeight || !['contain', 'scale-down'].includes(fit)) return { w: r.width, h: r.height };
    const k = Math.min(r.width / img.naturalWidth, r.height / img.naturalHeight, fit === 'scale-down' ? 1 : Infinity);
    return { w: img.naturalWidth * k, h: img.naturalHeight * k };
  };

  if (probe === 'link-split') {
    const box = need(all(document, '.links').find((b) => { const keys = all(b, 'a').map(linkKey); return keys.some((k, i) => keys.indexOf(k) !== i); }), '같은 종류 링크가 둘 이상인 링크 줄');
    const links = all(box, 'a');
    const key = links.map(linkKey).find((k, i, keys) => keys.indexOf(k) !== i);
    const members = links.filter((a) => linkKey(a) === key);
    members[0].after(need(links.find((a) => linkKey(a) !== key), '다른 종류 링크'));
  }
  if (probe === 'feature-two-cols') need(all(document, '.features').find((f) => all(f, ':scope > .feat').length >= 3), '기능 카드 3개 이상 목록').style.gridTemplateColumns = 'repeat(2, minmax(0, 1fr))';
  if (probe === 'print-one-col') need(all(document, '.features').find((f) => all(f, ':scope > .feat').length >= 2), '기능 카드 2개 이상 목록').style.gridTemplateColumns = 'minmax(0, 1fr)';
  if (probe === 'feature-image-narrow') need(all(document, '.feat img').find((img) => visible(img) && shownImage(img).w >= T.minFigureWidth), '표시 폭이 넉넉한 기능 그림').style.width = '80px';
  if (probe === 'tiny-font') need(document.querySelector('.feat'), '기능 카드').insertAdjacentHTML('beforeend', '<span class="vz-probe-tiny" style="font-size:9px">작은 글 검사</span>');
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));

  if (mode === 'print') {
    // V54 인쇄(A4 내용 폭)에서 프로젝트 카드·기능 카드 열 수
    for (const [sel, kind] of [['.cards', '프로젝트 카드'], ['.features', '기능 카드']]) {
      for (const grid of all(document, sel)) {
        const items = [...grid.children].filter(visible);
        if (items.length < 2) continue;
        const cols = firstRow(items), want = Math.min(T.printMinCols, items.length);
        if (cols < want) push('VZ-CARD-COLUMNS', 'fail', `portfolio(print) ${projectOf(grid) || sel} ${kind}`, `인쇄(폭 ${innerWidth}px)에서 ${kind} 첫 줄 ${cols}개(기대 ≥ ${want}, 전체 ${items.length}개)`, grid, 'V54');
      }
    }
    return L.results;
  }

  // V50 같은 종류 링크 버튼이 이웃인지
  for (const box of all(document, '.links').filter(visible)) {
    const links = ordered(all(box, 'a').filter(visible));
    const keys = links.map(linkKey);
    for (const key of new Set(keys)) {
      const at = keys.map((k, i) => (k === key ? i : -1)).filter((i) => i >= 0);
      if (at.length > 1 && at.at(-1) - at[0] + 1 !== at.length) {
        push('VZ-LINK-GROUP', 'warn', `portfolio ${projectOf(box) || 'links'} ${key}`, `${key} 링크 ${at.length}개 사이에 다른 버튼 ${at.at(-1) - at[0] + 1 - at.length}개(순서: ${keys.join(' · ')})`, box, 'V50');
      }
    }
  }

  // V51 넓은 창에서 기능 카드 한 줄 3개
  if (innerWidth >= T.screenMinWidth) {
    for (const grid of all(document, '.features').filter(visible)) {
      const items = all(grid, ':scope > .feat').filter(visible);
      const cols = firstRow(items), want = Math.min(T.screenFeatureCols, items.length);
      if (items.length >= 2 && cols < want) push('VZ-CARD-COLUMNS', 'fail', `portfolio ${projectOf(grid)} 기능 카드`, `창 폭 ${innerWidth}px에서 기능 카드 첫 줄 ${cols}개(기대 ≥ ${want}, 전체 ${items.length}개)`, grid, 'V51');
    }
  }

  // V52 기능 그림 표시 폭 · SVG 그림 실효 글자
  for (const img of all(document, '.feat img').filter(visible)) {
    const shown = shownImage(img);
    const name = `portfolio ${projectOf(img)} ${decodeURIComponent(img.getAttribute('src') || '').split('/').pop()}`;
    if (shown.w < T.minFigureWidth) push('VZ-NARROW-DIAGRAM', 'warn', name, `기능 그림 표시 폭 ${Math.round(shown.w)}×${Math.round(shown.h)}px(틀 ${Math.round(img.getBoundingClientRect().width)}px, 원본 ${img.naturalWidth}×${img.naturalHeight}) < ${T.minFigureWidth}px`, img, 'V52');
    if (/\.svg(\?|$)/i.test(img.currentSrc || img.src)) {
      const doc = new DOMParser().parseFromString(await (await fetch(img.currentSrc || img.src)).text(), 'image/svg+xml');
      const svg = doc.documentElement;
      const vbw = parseFloat((svg.getAttribute('viewBox') || '').split(/[\s,]+/)[2]) || parseFloat(svg.getAttribute('width')) || img.naturalWidth;
      const sizes = [...doc.querySelectorAll('text, tspan')].map((t) => parseFloat(t.getAttribute('font-size') || /font-size:\s*([\d.]+)/.exec(t.getAttribute('style') || '')?.[1])).filter((v) => v > 0).sort((a, b) => a - b);
      if (sizes.length && vbw) {
        const eff = sizes[Math.floor(sizes.length / 2)] * shown.w / vbw;
        if (eff < T.minEffectiveText) push('VZ-TINY-TEXT', 'fail', name, `SVG 그림 실효 글자 ${eff.toFixed(2)}px < ${T.minEffectiveText}px`, img, 'V52');
      }
    }
  }

  // V53 보이는 글 font-size < 12px(장식 글자 제외) — 같은 모양(태그·첫 클래스·크기)끼리 한 줄
  const groups = new Map();
  for (const el of all(document, 'body *')) {
    if (!['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(el.tagName) &&
        [...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) && visible(el) && !el.closest(decor.join(','))) {
      const size = parseFloat(getComputedStyle(el).fontSize);
      if (size >= T.minFontSize) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) continue;
      const sig = `${el.tagName.toLowerCase()}${el.classList[0] ? `.${el.classList[0]}` : ''}${el.parentElement?.classList[0] ? ` (in .${el.parentElement.classList[0]})` : ''} ${size}px`;
      if (!groups.has(sig)) groups.set(sig, []);
      groups.get(sig).push(el);
    }
  }
  for (const [sig, els] of groups) push('VZ-TINY-TEXT', 'fail', `portfolio ${sig}`, `${T.minFontSize}px 미만 글 ${els.length}개(예: "${short(els[0].textContent)}")`, els[0], 'V53');
  return L.results;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try { process.exitCode = await run(process.argv.slice(2)); }
  catch (error) {
    console.error(error instanceof InputError ? error.message : (error.stack || error.message));
    process.exitCode = 2;
  }
}
