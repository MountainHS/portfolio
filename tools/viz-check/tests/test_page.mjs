#!/usr/bin/env node
// page_check.mjs 단독 테스트: 실제 프로젝트에서 probe 없이 돈 결과를 기준선으로 두고,
// probe를 켜면 그 코드의 결과 수가 기준선보다 늘어나는지 확인합니다. 미리보기 서버가 꺼져 있으면 SKIP(종료 0).
// 실행: node tools/viz-check/tests/test_page.mjs [--url http://127.0.0.1:4600]
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../../..');
const checker = join(root, 'tools/viz-check/page_check.mjs');
const outDir = join(root, 'output/check/viz-check/page');
const urlAt = process.argv.indexOf('--url');
const url = urlAt > 0 ? process.argv[urlAt + 1] : 'http://127.0.0.1:4600';

// [쪽, 프로젝트, probe, 늘어나야 할 코드]
const CASES = [
  ['deck', '5-hive-purge', 'paired-narrow', 'VZ-PAIRED-NARROW'],
  ['deck', '5-hive-purge', 'code-card-split', 'VZ-CODE-SPLIT'],
  ['deck', '5-hive-purge', 'code-bar-gap', 'VZ-CODE-HIGHLIGHT-GAP'],
  ['deck', '5-hive-purge', 'table-word-break', 'VZ-WORD-BREAK'],
  ['deck', '5-hive-purge', 'late-resize', 'VZ-LAYOUT-SHIFT'],
  ['deck', '5-hive-purge', 'memo-border', 'VZ-BORDER-INVISIBLE'],
  ['doc', '4-wgo', 'diagram-tiny-text', 'VZ-TINY-TEXT'],
  ['doc', '4-wgo', 'diagram-narrow', 'VZ-NARROW-DIAGRAM'],
  ['doc', '4-wgo', 'diagram-adjacent', 'VZ-DIAGRAM-ADJACENT'],
  ['doc', '4-wgo', 'toc-flat', 'VZ-TOC-LEVEL'],
  ['doc', '4-wgo', 'table-word-break', 'VZ-WORD-BREAK'],
  ['portfolio', null, 'link-split', 'VZ-LINK-GROUP'],
  ['portfolio', null, 'feature-two-cols', 'VZ-CARD-COLUMNS'],
  ['portfolio', null, 'print-one-col', 'VZ-CARD-COLUMNS'],
  ['portfolio', null, 'feature-image-narrow', 'VZ-NARROW-DIAGRAM'],
  ['portfolio', null, 'tiny-font', 'VZ-TINY-TEXT']
];

async function serverUp() {
  try { await fetch(url, { signal: AbortSignal.timeout(3000) }); return true; }
  catch { return false; }
}

function check(page, project, probe) {
  const name = [page, project, probe || 'baseline'].filter(Boolean).join('-');
  const json = join(outDir, `${name}.json`);
  const args = [checker, page, ...(project ? [project] : []), '--url', url, '--json', json, ...(probe ? ['--probe', probe] : [])];
  const run = spawnSync(process.execPath, args, { cwd: root, encoding: 'utf8', timeout: 300000 });
  if (![0, 1].includes(run.status)) return { error: `종료 ${run.status}: ${(run.stderr || run.stdout || '').trim().split('\n').slice(0, 2).join(' / ')}` };
  return { results: JSON.parse(readFileSync(json, 'utf8')) };
}

if (!(await serverUp())) {
  console.log(`SKIP 서버 꺼짐 (${url})`);
  process.exit(0);
}
mkdirSync(outDir, { recursive: true });

const baselines = new Map();
let passed = 0, failed = 0;
for (const [page, project, probe, code] of CASES) {
  const key = `${page}:${project}`;
  if (!baselines.has(key)) baselines.set(key, check(page, project, null));
  const base = baselines.get(key);
  const name = `${page}${project ? ` ${project}` : ''} --probe ${probe} → ${code}`;
  if (base.error) { failed++; console.log(`FAIL ${name} — 기준선 실행 실패: ${base.error}`); continue; }
  const probed = check(page, project, probe);
  if (probed.error) { failed++; console.log(`FAIL ${name} — ${probed.error}`); continue; }
  const before = base.results.filter((r) => r.code === code).length;
  const after = probed.results.filter((r) => r.code === code).length;
  const shapeOk = probed.results.every((r) => r.code && ['fail', 'warn'].includes(r.severity) && r.target && r.message);
  if (after > before && shapeOk) { passed++; console.log(`PASS ${name} (${before} → ${after})`); }
  else { failed++; console.log(`FAIL ${name} (${before} → ${after}${shapeOk ? '' : ', 결과 형식 오류'})`); }
}
console.log(`합계: PASS ${passed} / FAIL ${failed} (케이스 ${CASES.length})`);
process.exit(failed ? 1 : 0);
