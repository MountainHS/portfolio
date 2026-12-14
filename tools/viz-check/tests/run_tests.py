"""viz-check 검사기 테스트를 한 번에 돌립니다.

사용:
    python tools/viz-check/tests/run_tests.py [--only mpl,dom,page,raster]
결과:
    검사기마다 한 줄(PASS·FAIL·SKIP와 그 테스트의 마지막 합계 줄), 끝에 실패 수.
    원본 출력은 output/check/viz-check/run_tests/<이름>.log에만 씁니다.
    page는 미리보기 서버(127.0.0.1:4600)가 꺼져 있으면 SKIP입니다(test_page.mjs가 스스로 판단).
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "output" / "check" / "viz-check" / "run_tests"
TIMEOUT_SECONDS = 600

SUITES = {
    "mpl": [sys.executable, str(HERE / "test_mpl.py")],
    "dom": ["node", str(HERE / "test_dom.mjs")],
    "page": ["node", str(HERE / "test_page.mjs")],
    "raster": [sys.executable, str(HERE / "test_raster.py")],
}


def run_suite(name):
    """테스트 하나를 돌려 (종료 코드, 마지막 합계 줄)을 돌려줍니다."""
    environment = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    done = subprocess.run(SUITES[name], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=environment, timeout=TIMEOUT_SECONDS)
    (OUT / f"{name}.log").write_text(f"exit={done.returncode}\n--- stdout\n{done.stdout}\n--- stderr\n{done.stderr}",
                                     encoding="utf-8")
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    summary = lines[-1] if lines else done.stderr.strip()[:200]
    return done.returncode, summary


def main():
    parser = argparse.ArgumentParser(description="viz-check 검사기 테스트 묶음")
    parser.add_argument("--only", default=",".join(SUITES), help="돌릴 묶음, 쉼표로(mpl,dom,page,raster)")
    selected = [name.strip() for name in parser.parse_args().only.split(",") if name.strip()]
    unknown = [name for name in selected if name not in SUITES]
    if unknown:
        print(f"모르는 묶음: {', '.join(unknown)}")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)

    failed = 0
    for name in selected:
        code, summary = run_suite(name)
        # test_page.mjs는 서버가 꺼져 있으면 SKIP 줄을 찍고 0으로 끝납니다
        label = "SKIP" if code == 0 and "SKIP" in summary else ("PASS" if code == 0 else "FAIL")
        failed += label == "FAIL"
        print(f"{label} {name}: {summary}")
    print(f"\nviz-check tests: 묶음 {len(selected)} / 실패 {failed}   (원본 출력: {OUT.relative_to(ROOT)})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
