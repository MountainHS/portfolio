#!/usr/bin/env node
// dom_check.mjs 테스트: 코드마다 좋은 입력은 그 코드가 없고, 망친 입력은 그 코드로 잡히는지 본다.
// 실행: node tools/viz-check/tests/test_dom.mjs  (Chrome/Edge와 cdn.jsdelivr.net 연결 필요)
// 생성물(JSON·임시 HTML)은 output/check/viz-check/dom/ 에만 쓴다.
import { spawnSync } from 'node:child_process';
import { mkdir, readFile } from 'node:fs/promises';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { withDomBrowser } from '../dom_check.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, '../../..');
const fixtures = relative(repo, join(here, 'fixtures/dom')).replace(/\\/g, '/');
const outDir = join(repo, 'output/check/viz-check/dom');
const fx = (name) => `${fixtures}/${name}`;

// expect: 'none' = 그 코드가 하나도 없어야 함(좋은 입력은 다른 코드도 없어야 함), 'fail'·'warn' = 그 심각도로 잡혀야 함
const cases = [
  ['VZ-TEXT-OVERLAP', 'gantt 라벨 정상', 'gantt-good.mmd', 'none'],
  ['VZ-TEXT-OVERLAP', 'gantt compact 라벨이 다음 막대 라벨과 겹침', 'gantt-overlap.mmd', 'fail'],
  ['VZ-TEXT-SHAPE', 'gantt 막대 안 글자는 자기 막대 제외', 'gantt-good.mmd', 'none'],
  ['VZ-TEXT-SHAPE', 'gantt 라벨이 남의 막대 안에 놓임', 'gantt-overlap.mmd', 'fail'],
  ['VZ-TEXT-SHAPE', 'stateDiagram 간선 라벨 정상', 'state-good.mmd', 'none'],
  ['VZ-TEXT-SHAPE', 'stateDiagram 전이선이 남의 라벨을 지나감', 'state-cross.mmd', 'fail'],
  ['VZ-EDGE-CROSS', 'stateDiagram 간선 교차 없음', 'state-good.mmd', 'none'],
  ['VZ-EDGE-CROSS', 'stateDiagram 전이선 교차', 'state-cross.mmd', 'warn'],
  ['VZ-OUT-OF-CANVAS', 'svg 글자가 viewBox 안', 'canvas-good.svg', 'none'],
  ['VZ-OUT-OF-CANVAS', 'svg 글자가 viewBox 밖으로 넘침', 'canvas-bad.svg', 'fail'],
  ['VZ-TINY-TEXT', '넓은 칸의 LR 흐름도 글자 크기', 'narrow-lr-good.html', 'none'],
  ['VZ-TINY-TEXT', '넓은 LR 흐름도를 300px 칸에 넣어 실효 글자 미달', 'narrow-lr-bad.html', 'fail'],
  ['VZ-NARROW-DIAGRAM', '그림이 칸 폭대로 표시', 'narrow-diagram-good.html', 'none'],
  ['VZ-NARROW-DIAGRAM', '그림이 900px 칸에서 300px로 줄어듦', 'narrow-diagram-bad.html', 'warn'],
  ['VZ-LABEL-WRAP', '노드 글자가 원문 줄대로', 'label-wrap-good.mmd', 'none'],
  ['VZ-LABEL-WRAP', '노드 글자가 한 글자씩 꺾임', 'label-wrap-bad.mmd', 'fail'],
  ['VZ-WORD-BREAK', '표 칸 낱말이 한 줄', 'word-break-good.html', 'none'],
  ['VZ-WORD-BREAK', '좁은 표 첫 칸 "초반"이 "초/반"으로 끊김', 'word-break-bad.html', 'fail'],
  ['VZ-RENDER-MISSING', 'mermaid 블록 2개 = svg 2개', 'render-missing-good.html', 'none', { expectSvg: 2 }],
  ['VZ-RENDER-MISSING', 'mermaid 블록 2개인데 svg 1개', 'render-missing-bad.html', 'fail', { expectSvg: 2 }, /svg 1개, 기대 2개/],
  ['VZ-LAYOUT-SHIFT', '로드 뒤 크기 그대로', 'layout-shift-good.html', 'none'],
  ['VZ-LAYOUT-SHIFT', '로드 뒤 표가 늦게 커짐', 'layout-shift-bad.html', 'fail'],
  ['VZ-SVG-FONT-DRIFT', 'matplotlib SVG 글자 폭이 저장 때와 같음', 'font-drift-good.svg', 'none'],
  ['VZ-SVG-FONT-DRIFT', 'SVG 글꼴이 없는 PC에서 글자 폭이 달라짐', 'font-drift-bad.svg', 'warn']
];

let pass = 0;
let fail = 0;
const report = (ok, name, detail = '') => {
  if (ok) pass++; else fail++;
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${!ok && detail ? ` — ${detail}` : ''}`);
};

await mkdir(outDir, { recursive: true });
const results = new Map();
await withDomBrowser(undefined, async (check) => {
  for (const [, , file, , options = {}] of cases) {
    const key = `${file} ${JSON.stringify(options)}`;
    if (!results.has(key)) {
      try { results.set(key, await check(fx(file), options)); }
      catch (error) { results.set(key, error); }
    }
  }
});

for (const [code, title, file, expect, options = {}, message] of cases) {
  const name = `${code} ${expect === 'none' ? '통과' : '잡음'}: ${title} (${file})`;
  const found = results.get(`${file} ${JSON.stringify(options)}`);
  if (found instanceof Error) { report(false, name, `검사 오류 ${found.message}`); continue; }
  const mine = found.filter((f) => f.code === code);
  const list = (items) => items.map((f) => `${f.severity} ${f.code} ${f.message}`).join(' | ').slice(0, 300);
  if (expect === 'none') {
    report(found.length === 0, name, `결함이 없어야 하는데 ${found.length}건: ${list(found)}`);
  } else {
    const hit = mine.filter((f) => f.severity === expect && (!message || message.test(f.message)));
    report(hit.length > 0, name, `${expect} ${code}${message ? ` ${message}` : ''} 없음. 나온 것: ${list(found) || '없음'}`);
  }
}

// 명령줄 규약: 화면 줄 형식·--json·종료 코드(결함 1, 통과 0, 입력 오류 2)
const cli = (...args) => spawnSync(process.execPath, ['tools/viz-check/dom_check.mjs', ...args], { cwd: repo, encoding: 'utf8' });
{
  const json = join(outDir, 'test-cli-word-break.json');
  const run = cli(fx('word-break-bad.html'), '--json', json);
  const lines = run.stdout.trim().split('\n');
  let saved = [];
  try { saved = JSON.parse(await readFile(json, 'utf8')); } catch { /* 아래에서 실패로 셈 */ }
  const ok = run.status === 1 && /^FAIL VZ-WORD-BREAK .+ — .+/.test(lines[0]) && /^viz-check: fail \d+ \/ warn \d+$/.test(lines.at(-1)) &&
    saved.some((f) => f.code === 'VZ-WORD-BREAK' && f.severity === 'fail' && f.issue === 'V19' && Array.isArray(f.bbox));
  report(ok, 'CLI 결함이면 종료 1, 화면 줄 형식과 --json 객체', `exit ${run.status}, stdout ${run.stdout.slice(0, 200)} ${run.stderr.slice(0, 200)}`);
}
{
  const run = cli(fx('canvas-good.svg'), '--width', '800');
  report(run.status === 0 && run.stdout.trim() === 'viz-check: fail 0 / warn 0', 'CLI 통과면 종료 0', `exit ${run.status}, ${run.stdout} ${run.stderr}`);
}
{
  const run = cli(fx('no-such-file.html'));
  report(run.status === 2 && /입력 오류/.test(run.stderr), 'CLI 없는 파일은 입력 오류 종료 2', `exit ${run.status}, ${run.stderr}`);
}
{
  const run = cli(fx('state-good.mmd'), '--mermaid-url', 'https://cdn.jsdelivr.net/npm/mermaid@0.0.0-viz-check-missing/dist/mermaid.min.js');
  report(run.status === 2 && /Mermaid를 받지 못했습니다/.test(run.stderr), 'CLI Mermaid CDN을 못 받으면 입력 오류 종료 2', `exit ${run.status}, ${run.stdout} ${run.stderr}`);
}
{
  const run = cli(fx('word-break-bad.html'), '--selector', 'td:nth-child(2)');
  report(run.status === 0, 'CLI --selector 범위 밖 결함은 세지 않음', `exit ${run.status}, ${run.stdout}`);
}

console.log(`합계: PASS ${pass} / FAIL ${fail}`);
process.exitCode = fail ? 1 : 0;
