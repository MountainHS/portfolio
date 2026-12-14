"""mpl_check.py 테스트 — 단독 실행: python tools/viz-check/tests/test_mpl.py

코드마다 좋은 그림은 통과, 망친 그림은 그 코드로만 실패하는지 본다(기대 코드 집합과 결과 코드 집합이 같아야 PASS).
그림은 axes를 그림 전체에 두고 데이터 단위 = px(dpi 100)로 잡아 거리를 px로 정한다.
생성물(결과 json·저장 가드 그림·CLI용 스크립트)은 output/check/viz-check/mpl/ 에만 쓴다.
"""
import contextlib
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(TOOL_DIR))
OUT = os.path.join(REPO, "output", "check", "viz-check", "mpl")
sys.path.insert(0, TOOL_DIR)

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.text import Text  # noqa: E402

import mpl_check  # noqa: E402

plt.rcParams["font.family"] = "Malgun Gothic"
W, H = 800, 400


def canvas(axes_rect=(0, 0, 1, 1), ylim=(0, H)):
    fig = Figure(figsize=(W / 100, H / 100), dpi=100)
    FigureCanvasAgg(fig)
    ax = fig.add_axes(axes_rect)
    ax.set_xlim(0, W)
    ax.set_ylim(*ylim)
    ax.axis("off")
    return fig, ax


def text_box(fig, text):
    fig.canvas.draw()
    return mpl_check._box(Text.get_window_extent(text, fig.canvas.get_renderer()))


# ── 그림 만들기: (fig, 기대 코드 집합, 덧붙일 확인) ─────────────────
def text_overlap_good():
    fig, ax = canvas()
    ax.text(100, 200, "제품 개선", fontsize=16)
    ax.text(500, 200, "외부 검증", fontsize=16)
    return fig, set()


def text_overlap_bad():
    fig, ax = canvas()
    ax.text(100, 200, "제품 개선", fontsize=16)
    ax.text(140, 205, "외부 검증", fontsize=16)
    return fig, {"VZ-TEXT-OVERLAP"}


def marker_good_point_level():
    """선 전체 bbox 안이지만 어느 점 마커와도 먼 글자는 통과해야 한다(점 단위 판정)."""
    fig, ax = canvas()
    line, = ax.plot([100, 700], [100, 300], ls="none", marker="o", ms=10)
    t = ax.text(400, 200, "중간 글자", fontsize=16, ha="center", va="center")
    fig.canvas.draw()
    line_box = mpl_check._box(line.get_window_extent(fig.canvas.get_renderer()))
    assert mpl_check._gap(text_box(fig, t), line_box) < 0, "전제: 글자가 선 전체 bbox 안"
    return fig, set()


def marker_bad_gantt_milestone():
    """① 간트 마일스톤 ◆(ms=11)과 날짜 글자: 점 중심과는 6px 떨어져 마커 크기 때문에만 겹친다."""
    fig, ax = canvas()
    ax.plot([400], [200], marker="D", color="#B8902F", ms=11, ls="none")
    t = ax.text(400, 194, "1/25", fontsize=16, weight="bold", ha="center", va="top")
    box = text_box(fig, t)
    assert 200 - box[3] > mpl_check.DEFAULT_PAD_PX, "전제: 점 중심(크기 0)과는 pad보다 멀다"
    return fig, {"VZ-MARKER-OVERLAP"}


def shape_good():
    fig, ax = canvas()
    ax.text(20, 200, "조작 연습·난이도 개선", fontsize=16, va="center")
    ax.add_patch(Rectangle((300, 192), 300, 16, color="#3F6DA8"))
    ax.axhline(170, color="#999", lw=1.2)
    return fig, set()


def shape_bad_left_text_on_other_bar():
    """③ 왼쪽 정렬 행 이름이 남의 막대(행 높이보다 얇음)에 걸침."""
    fig, ax = canvas()
    ax.text(20, 200, "조작 연습·난이도 개선", fontsize=16, va="center")
    ax.add_patch(Rectangle((100, 192), 400, 16, color="#3F6DA8"))  # 글자 중심이 막대 안: 덮는 비율로만 남의 막대로 가린다
    return fig, {"VZ-TEXT-SHAPE"}


def shape_bad_text_on_axhline():
    """⑤ 글자가 가로선(axhline) 위에 걸침."""
    fig, ax = canvas()
    ax.text(100, 200, "합계 (예비 40h 포함)", fontsize=14, va="center")
    ax.axhline(200, color="#999", lw=1.2)
    return fig, {"VZ-TEXT-SHAPE"}


def margin_good():
    fig, ax = canvas()
    ax.add_patch(Rectangle((100, 250), 400, 60, color="#E3E8DF"))
    ax.text(300, 280, "제품 개선", fontsize=16, weight="bold", ha="center", va="center")
    return fig, set()


def margin_bad_band_title_full():
    """② 단계 띠 제목(가운데 정렬)이 칸에 꽉 참: 칸 폭 = 글자 폭 + 6px."""
    fig, ax = canvas()
    t = ax.text(400, 280, "출시 마무리", fontsize=16, weight="bold", ha="center", va="center")
    box = text_box(fig, t)
    width = box[2] - box[0] + 6
    ax.add_patch(Rectangle((400 - width / 2, 250), width, 60, color="#F3EBDC"))
    return fig, {"VZ-CELL-MARGIN"}


def margin_bad_left_aligned():
    """왼쪽 정렬 글자도 본다: 행 배경 왼쪽 끝에서 3px."""
    fig, ax = canvas()
    ax.add_patch(Rectangle((0, 180), W, 50, color="#F5F6F8"))
    ax.text(3, 205, "캐릭터·아트 교체", fontsize=16, va="center")
    return fig, {"VZ-CELL-MARGIN"}


def margin_no_false_positive_attached_label():
    """오탐 방지: 막대 왼쪽 밖에 붙은 행 라벨(ha=right, 10px 간격)과 색 칸 오른쪽에 붙은 범례 글자.
    자기 칸은 막대가 아니라 행 배경이어야 하고, 색 칸은 자기 칸이 아니다."""
    fig, ax = canvas()
    ax.add_patch(Rectangle((0, 175), W, 50, color="#F5F6F8", zorder=0))
    ax.add_patch(Rectangle((300, 190), 300, 20, color="#3F6DA8", zorder=3))
    ax.text(290, 200, "캐릭터·아트 교체", fontsize=16, ha="right", va="center")
    ax.add_patch(Rectangle((50, 100), 24, 12, color="#2E8B7E"))
    ax.text(80, 106, "외부 검증·개선", fontsize=14, va="center")
    return fig, set()


def canvas_good():
    fig, ax = canvas((0, 0.2, 1, 0.8), ylim=(0, 320))
    ax.plot([100, 700], [100, 200], label="계획")
    ax.add_patch(Rectangle((50, 10), 30, 16, color="#3F6DA8"))
    ax.text(90, 18, "제품 개선", fontsize=14, va="center")
    ax.legend(loc="upper right")
    return fig, set()


def canvas_bad_legend_row_below_ylim():
    """④ (V03) 범례 줄이 y 범위 밖(아래): 글자는 그림 안이지만 색 칸이 축 클립에 잘림."""
    fig, ax = canvas((0, 0.2, 1, 0.8), ylim=(0, 320))
    ax.add_patch(Rectangle((50, -38), 30, 16, color="#3F6DA8"))
    ax.text(90, -30, "제품 개선", fontsize=14, va="center")
    return fig, {"VZ-OUT-OF-CANVAS"}


def canvas_bad_fig_legend_below():
    """④ 그림 수준 범례가 그림 아래로 나감(범례 상자·선 표식·막대 표식 패치·글자)."""
    fig, ax = canvas()
    ax.plot([100, 700], [100, 200], label="계획")
    ax.bar([200, 400], [50, 80], width=40, label="실적")
    fig.legend(loc="upper center", bbox_to_anchor=(0.5, -0.05))
    return fig, {"VZ-OUT-OF-CANVAS"}


def canvas_bad_text_right():
    """x 방향: 글자가 그림 오른쪽 밖으로 넘침."""
    fig, ax = canvas()
    ax.text(760, 200, "오른쪽으로 넘치는 글자", fontsize=16, va="center")
    return fig, {"VZ-OUT-OF-CANVAS"}


FIGURE_CASES = [
    text_overlap_good, text_overlap_bad,
    marker_good_point_level, marker_bad_gantt_milestone,
    shape_good, shape_bad_left_text_on_other_bar, shape_bad_text_on_axhline,
    margin_good, margin_bad_band_title_full, margin_bad_left_aligned, margin_no_false_positive_attached_label,
    canvas_good, canvas_bad_legend_row_below_ylim, canvas_bad_fig_legend_below, canvas_bad_text_right,
]


def run_figure_case(make):
    fig, expected = make()
    results = mpl_check.check(fig, name=make.__name__)
    with open(os.path.join(OUT, f"{make.__name__}.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    got = {r["code"] for r in results}
    if got != expected:
        lines = "; ".join(mpl_check.format_line(r) for r in results[:3])
        return False, f"기대 {sorted(expected)} / 결과 {sorted(got)} {lines}"
    return True, ""


# ── 결과 규약·저장 가드·CLI ─────────────────────────────────────
def result_shape():
    fig, _ = text_overlap_bad()
    res = mpl_check.check(fig, name="shape")[0]
    keys = {"code", "severity", "target", "message", "bbox", "issue", "case"}
    if set(res) != keys or res["severity"] != "fail" or len(res["bbox"]) != 4:
        return False, f"키 {sorted(res)}"
    x0, y0, x1, y1 = res["bbox"]
    # 좌상단 원점: 글자 y=200(아래에서) → 위에서 약 200 근처
    if not (x0 < x1 and y0 < y1 and 150 < y0 < 200):
        return False, f"bbox 좌표계 {res['bbox']}"
    return True, ""


def guard_good_saves():
    path = os.path.join(OUT, "guard-good.png")
    if os.path.exists(path):
        os.remove(path)
    restore = mpl_check.guard_savefig()
    try:
        fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
        fig.text(0.1, 0.5, "제품 개선", fontsize=16)
        plt.savefig(path)
    finally:
        restore()
        plt.close("all")
    return os.path.exists(path), "좋은 그림이 저장되지 않음"


def guard_bad_blocks():
    path = os.path.join(OUT, "guard-bad.png")
    if os.path.exists(path):
        os.remove(path)
    restore = mpl_check.guard_savefig()
    buf = io.StringIO()
    code = None
    try:
        fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
        fig.text(0.1, 0.5, "제품 개선", fontsize=16)
        fig.text(0.12, 0.51, "외부 검증", fontsize=16)
        with contextlib.redirect_stdout(buf):
            fig.savefig(path)  # Figure.savefig 직접 호출도 막혀야 한다
    except SystemExit as exc:
        code = exc.code
    finally:
        restore()
        plt.close("all")
    ok = code == 1 and not os.path.exists(path) and "FAIL VZ-TEXT-OVERLAP" in buf.getvalue()
    return ok, f"종료 코드 {code}, 파일 {os.path.exists(path)}, 출력 {buf.getvalue()[:120]!r}"


CLI_SCRIPT = """import matplotlib.pyplot as plt
fig = plt.figure(figsize=(8, 4), dpi=100)
fig.text(0.1, 0.5, "제품 개선", fontsize=16)
{extra}
plt.savefig(r"{png}")
"""


def run_cli(name, extra):
    script = os.path.join(OUT, f"{name}.py")
    png = os.path.join(OUT, f"{name}-should-not-exist.png")
    out_json = os.path.join(OUT, f"{name}.json")
    for p in (png, out_json):
        if os.path.exists(p):
            os.remove(p)
    with open(script, "w", encoding="utf-8") as f:
        f.write(CLI_SCRIPT.format(extra=extra, png=png))
    proc = subprocess.run([sys.executable, os.path.join(TOOL_DIR, "mpl_check.py"), script, "--json", out_json],
                          capture_output=True, text=True, encoding="utf-8")
    with open(out_json, encoding="utf-8") as f:
        codes = {r["code"] for r in json.load(f)}
    return proc, codes, os.path.exists(png)


def cli_bad():
    proc, codes, saved = run_cli("cli-bad", 'fig.text(0.12, 0.51, "외부 검증", fontsize=16)')
    ok = proc.returncode == 1 and codes == {"VZ-TEXT-OVERLAP"} and not saved and "viz-check: fail" in proc.stdout
    return ok, f"rc {proc.returncode}, 코드 {codes}, 저장됨 {saved}, {proc.stdout[-200:]!r} {proc.stderr[-200:]!r}"


def cli_good():
    proc, codes, saved = run_cli("cli-good", "")
    ok = proc.returncode == 0 and not codes and not saved and "viz-check: fail 0 / warn 0" in proc.stdout
    return ok, f"rc {proc.returncode}, 코드 {codes}, 저장됨 {saved}, {proc.stderr[-200:]!r}"


OTHER_CASES = [result_shape, guard_good_saves, guard_bad_blocks, cli_bad, cli_good]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(OUT, exist_ok=True)
    passed = failed = 0
    for make in FIGURE_CASES + OTHER_CASES:
        try:
            ok, detail = run_figure_case(make) if make in FIGURE_CASES else make()
        except Exception as exc:  # 한 케이스 오류가 나머지 케이스를 막지 않게
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        print(f"{'PASS' if ok else 'FAIL'} {make.__name__}" + ("" if ok else f" — {detail}"))
        passed, failed = passed + ok, failed + (not ok)
    print(f"합계: PASS {passed} / FAIL {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
