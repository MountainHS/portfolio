"""matplotlib 그림 결정론 검사기 — 렌더 뒤 artist 상자를 픽셀로 재서 겹침·여백·잘림을 판정한다.

사용:
  python tools/viz-check/mpl_check.py <그림 스크립트.py> [--json out.json]
  스크립트 안: from mpl_check import guard_savefig; guard_savefig()
결과 규약·코드 표: tools/viz-check/README.md

좌표: 안에서는 matplotlib 표시 좌표(px, 좌하단 원점)로 재고, 결과 bbox만 README 규약대로 좌상단 원점으로 바꾼다.
잰 값은 fig.dpi 기준 px다. savefig(dpi=...)가 다르면 저장 이미지의 px와 비례만큼 차이 난다.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import runpy
import sys
import traceback
from collections import namedtuple
from itertools import combinations

import matplotlib

# ── 임계값 (한 곳) ─────────────────────────────────────────────
DEFAULT_PAD_PX = 2.0      # 글자-글자·글자-도형·글자-마커 최소 간격(px). V04 후보 1~2px
DEFAULT_MARGIN_PX = 8.0   # 글자와 자기 칸 테두리 사이 최소 좌우 여백(px)
DEFAULT_MARGIN_Y_PX = 4.0 # 최소 상하 여백(px). matplotlib 글자 상자는 실제 한글 잉크보다 위아래로 커서 좌우보다 낮춤(2026-12-09 사용자 결정)
HOLDER_MIN_COVER = 0.6    # 자기 칸 판정: 칸이 글자 상자 넓이의 이 비율 이상을 덮어야 자기 칸 후보(아래 _holders 주석)
CANVAS_TOL_PX = 0.5       # 그림 밖·클립 상자 밖 허용 오차(px). V03 후보 0px, 부동소수 반올림만 허용
STRAIGHT_TOL_PX = 0.5     # 선분 양 끝 좌표 차가 이 값 이하이면 가로선·세로선으로 본다
# ─────────────────────────────────────────────────────────────

SEVERITY = {
    "VZ-TEXT-OVERLAP": "fail",
    "VZ-MARKER-OVERLAP": "fail",
    "VZ-TEXT-SHAPE": "fail",
    "VZ-CELL-MARGIN": "fail",
    "VZ-OUT-OF-CANVAS": "fail",
}
ISSUE = {
    "VZ-TEXT-OVERLAP": "V08",
    "VZ-TEXT-SHAPE": "V04",
    "VZ-CELL-MARGIN": "V04",
    "VZ-OUT-OF-CANVAS": "V03",
}
NO_MARKER = (None, "None", "none", "", " ")
NO_LINESTYLE = ("None", "none", "", " ")

TextItem = namedtuple("TextItem", "artist kind owner box label")       # kind: user | axis | legend
CellItem = namedtuple("CellItem", "artist owner name full box")        # box = 클립 뒤 보이는 부분
SegItem = namedtuple("SegItem", "owner name kind box")                 # kind: 가로선 | 세로선
MarkItem = namedtuple("MarkItem", "owner name box")


# ── 상자 계산 ────────────────────────────────────────────────
def _box(bbox):
    return (min(bbox.x0, bbox.x1), min(bbox.y0, bbox.y1), max(bbox.x0, bbox.x1), max(bbox.y0, bbox.y1))


def _valid(b):
    return all(math.isfinite(v) for v in b) and b[2] > b[0] and b[3] > b[1]


def _gap(a, b):
    """두 상자 사이 간격(px). 겹치면 음수(겹친 깊이)."""
    return max(b[0] - a[2], a[0] - b[2], b[1] - a[3], a[1] - b[3])


def _intersect(a, b):
    box = (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
    return box if box[2] > box[0] and box[3] > box[1] else None


def _area(b):
    return (b[2] - b[0]) * (b[3] - b[1])


def _overflow(inner, outer):
    """inner가 outer 밖으로 나간 변과 거리(px). 허용 오차 이하는 뺀다."""
    sides = {"좌": outer[0] - inner[0], "우": inner[2] - outer[2], "하": outer[1] - inner[1], "상": inner[3] - outer[3]}
    return {k: v for k, v in sides.items() if v > CANVAS_TOL_PX}


def _fmt_sides(sides):
    return " ".join(f"{k} {v:.1f}px" for k, v in sides.items())


def _clip_box(artist):
    if not artist.get_clip_on():
        return None
    cb = artist.get_clip_box()
    return _box(cb) if cb is not None else None


def _px(fig, points):
    return points * fig.dpi / 72.0


# ── artist 모으기 ────────────────────────────────────────────
def _tick_labels(axis):
    try:
        ticks = axis._update_ticks()  # 보기 범위 안에서 실제로 그리는 눈금만
    except Exception:
        ticks = axis.get_major_ticks()
    for tick in ticks:
        yield tick.label1
        yield tick.label2


def _legend_texts(legend):
    yield legend.get_title()
    yield from legend.get_texts()


def _text_extent(text, renderer):
    # Annotation.get_window_extent는 화살표까지 합친 상자라서 글자만 잰다.
    from matplotlib.text import Text
    return _box(Text.get_window_extent(text, renderer))


def _collect_texts(fig, renderer):
    raw = []

    def add(text, kind, owner):
        if text is not None and text.get_visible() and text.get_text().strip():
            raw.append((text, kind, owner))

    for i, ax in enumerate(fig.axes):
        owner = f"ax{i}"
        for t in ax.texts:
            add(t, "user", owner)
        for t in (ax.title, getattr(ax, "_left_title", None), getattr(ax, "_right_title", None)):
            add(t, "axis", owner)
        if ax.axison:
            for axis in (ax.xaxis, ax.yaxis):
                if not axis.get_visible():
                    continue
                add(axis.label, "axis", owner)
                add(axis.get_offset_text(), "axis", owner)
                for t in _tick_labels(axis):
                    add(t, "axis", owner)
        legend = ax.get_legend()
        if legend is not None and legend.get_visible():
            for t in _legend_texts(legend):
                add(t, "legend", owner)
    for t in fig.texts:
        add(t, "user", "fig")
    for attr in ("_suptitle", "_supxlabel", "_supylabel"):
        add(getattr(fig, attr, None), "axis", "fig")
    for j, legend in enumerate(fig.legends):
        if legend.get_visible():
            for t in _legend_texts(legend):
                add(t, "legend", f"fig.legend{j}")

    items, seen = [], set()
    for text, kind, owner in raw:
        if id(text) in seen:
            continue
        seen.add(id(text))
        box = _text_extent(text, renderer)
        if _valid(box):
            label = text.get_text().replace("\n", " ").strip()
            items.append(TextItem(text, kind, owner, box, label[:24]))
    return items


def _is_invisible_patch(patch):
    if patch.get_alpha() == 0:
        return True
    face_alpha = patch.get_facecolor()[3] if patch.get_fill() else 0
    edge_alpha = patch.get_edgecolor()[3] if patch.get_linewidth() > 0 else 0
    return face_alpha == 0 and edge_alpha == 0


def _all_patches(fig):
    for i, ax in enumerate(fig.axes):
        for k, p in enumerate(ax.patches):
            yield p, f"ax{i}", k
    for k, p in enumerate(fig.patches):
        yield p, "fig", k


def _collect_cells(fig, renderer):
    from matplotlib.patches import FancyBboxPatch, Rectangle
    cells = []
    for patch, owner, k in _all_patches(fig):
        if not isinstance(patch, (Rectangle, FancyBboxPatch)) or not patch.get_visible() or _is_invisible_patch(patch):
            continue
        full = _box(patch.get_window_extent(renderer))
        clip = _clip_box(patch)
        box = _intersect(full, clip) if clip else full
        if box and _valid(box):
            label = patch.get_label()
            name = label if label and not label.startswith("_") else f"사각형#{k}"
            cells.append(CellItem(patch, owner, name, full, box))
    return cells


def _all_lines(fig):
    for i, ax in enumerate(fig.axes):
        for k, line in enumerate(ax.lines):
            yield line, f"ax{i}", k
    for k, line in enumerate(fig.lines):
        yield line, "fig", k


def _display_points(line):
    import numpy as np
    xy = np.asarray(line.get_xydata(), dtype=float)
    if xy.size == 0:
        return xy.reshape(0, 2)
    return line.get_transform().transform(xy)


def _collect_segments(fig):
    """가로선·세로선 선분(axhline·axvline·ax.plot([x,x],..) 등). 두께(lw)만큼 상자를 넓힌다. 사선은 보지 않는다."""
    segs = []
    for line, owner, k in _all_lines(fig):
        if not line.get_visible() or line.get_linestyle() in NO_LINESTYLE or line.get_linewidth() <= 0:
            continue
        half = _px(fig, line.get_linewidth()) / 2
        clip = _clip_box(line)
        pts = _display_points(line)
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            if not all(map(math.isfinite, (x0, y0, x1, y1))):
                continue
            if abs(y1 - y0) <= STRAIGHT_TOL_PX:
                kind, box = "가로선", (min(x0, x1), min(y0, y1) - half, max(x0, x1), max(y0, y1) + half)
            elif abs(x1 - x0) <= STRAIGHT_TOL_PX:
                kind, box = "세로선", (min(x0, x1) - half, min(y0, y1), max(x0, x1) + half, max(y0, y1))
            else:
                continue
            if clip:
                box = _intersect(box, clip)
            if box:
                segs.append(SegItem(owner, f"선#{k}", kind, box))
    return segs


def _collect_markers(fig):
    """데이터 점마다 마커 상자. 크기 = 마커 경로 범위 × markersize(pt→px = ms*dpi/72) + 테두리 두께 절반.
    선 전체 bbox를 쓰지 않는 이유: 점 사이 빈 곳에 놓인 글자까지 겹침으로 잡는다."""
    import numpy as np
    from matplotlib.collections import PathCollection
    from matplotlib.markers import MarkerStyle
    marks = []
    for line, owner, k in _all_lines(fig):
        if not line.get_visible() or line.get_marker() in NO_MARKER or line.get_markersize() <= 0:
            continue
        style = MarkerStyle(line.get_marker())
        ext = style.get_path().get_extents(style.get_transform())
        size = _px(fig, line.get_markersize())
        edge = _px(fig, line.get_markeredgewidth()) / 2
        clip = _clip_box(line)
        for x, y in _display_points(line):
            if not (math.isfinite(x) and math.isfinite(y)):
                continue
            if clip and not (clip[0] <= x <= clip[2] and clip[1] <= y <= clip[3]):
                continue  # 클립 상자 밖 점은 그려지지 않는다
            box = (x + ext.x0 * size - edge, y + ext.y0 * size - edge, x + ext.x1 * size + edge, y + ext.y1 * size + edge)
            marks.append(MarkItem(owner, f"선#{k} 마커({line.get_marker()})", box))
    # scatter: sizes는 pt² 넓이라 한 변 = sqrt(s)*dpi/72
    for i, ax in enumerate(fig.axes):
        for k, coll in enumerate(ax.collections):
            if not isinstance(coll, PathCollection) or not coll.get_visible():
                continue
            paths, sizes = coll.get_paths(), coll.get_sizes()
            offsets = coll.get_offset_transform().transform(np.asarray(coll.get_offsets(), dtype=float))
            if not len(paths) or not len(sizes):
                continue
            for n, (x, y) in enumerate(offsets):
                if not (math.isfinite(x) and math.isfinite(y)):
                    continue
                ext = paths[n % len(paths)].get_extents()
                s = _px(fig, math.sqrt(sizes[n % len(sizes)]))
                marks.append(MarkItem(f"ax{i}", f"scatter#{k}", (x + ext.x0 * s, y + ext.y0 * s, x + ext.x1 * s, y + ext.y1 * s)))
    return marks


# ── 결과 ─────────────────────────────────────────────────────
def _result(code, target, message, box, height):
    res = {"code": code, "severity": SEVERITY[code], "target": target, "message": message}
    if box:
        res["bbox"] = [round(box[0], 1), round(height - box[3], 1), round(box[2], 1), round(height - box[1], 1)]
    if code in ISSUE:
        res["issue"] = ISSUE[code]
    res["case"] = f"failures/{code}.md"
    return res


def _text_target(name, item):
    return f"{name}/{item.owner} 글자 '{item.label}'"


# ── 자기 칸 판정 ─────────────────────────────────────────────
def _holders(text_box, cells):
    """글자를 담는 칸 후보: 글자 중심을 담고, 글자 상자 넓이의 HOLDER_MIN_COVER 이상을 덮는 사각형.

    중심만 보면(오늘 본보기 check_overlap.py) 칸 밖에 붙은 라벨이나 글자를 가로지르는 남의 얇은 막대가
    자기 칸으로 잡혀 왼쪽 정렬 글자가 오탐됐다(그래서 본보기는 가운데 정렬만 봤다).
    - 칸 밖에 붙은 라벨: 중심이 칸 밖이라 후보가 아니다. 붙은 거리가 pad 미만이면 VZ-TEXT-SHAPE로만 잡힌다.
    - 글자를 가로지르는 남의 막대(글자보다 낮거나 일부만 덮음): 덮는 비율이 낮아 후보가 아니고, 장애물(VZ-TEXT-SHAPE)이 된다.
    - 정말 자기 칸인데 글자가 조금 넘친 경우: 대부분을 덮으므로 후보가 되고, 넘친 만큼 VZ-CELL-MARGIN으로 잡힌다.
    후보가 여럿이면(막대 위 글자 + 행 배경) 가장 작은 것이 자기 칸이고, 나머지는 바탕이라 장애물이 아니다.
    """
    cx, cy = (text_box[0] + text_box[2]) / 2, (text_box[1] + text_box[3]) / 2
    found = []
    for cell in cells:
        b = cell.box
        if not (b[0] <= cx <= b[2] and b[1] <= cy <= b[3]):
            continue
        inter = _intersect(text_box, b)
        if inter and _area(inter) >= HOLDER_MIN_COVER * _area(text_box):
            found.append(cell)
    return sorted(found, key=lambda c: _area(c.box))


# ── 검사 ─────────────────────────────────────────────────────
def _check_text_overlap(texts, pad, name, height):
    out = []
    for a, b in combinations(texts, 2):
        gap = _gap(a.box, b.box)
        if gap < pad:
            msg = f"글자 '{a.label}' ↔ '{b.label}' 간격 {gap:.1f}px (기준 ≥{pad:g}px)"
            out.append(_result("VZ-TEXT-OVERLAP", _text_target(name, a), msg, a.box, height))
    return out


def _check_marker_overlap(texts, marks, pad, name, height):
    out = []
    for t in texts:
        if t.kind == "legend":
            continue  # 범례 안 표식은 ax.lines 마커가 아니다
        for m in marks:
            gap = _gap(t.box, m.box)
            if gap < pad:
                w = m.box[2] - m.box[0]
                msg = f"글자와 {m.owner} {m.name}(폭 {w:.1f}px) 간격 {gap:.1f}px (기준 ≥{pad:g}px)"
                out.append(_result("VZ-MARKER-OVERLAP", _text_target(name, t), msg, t.box, height))
    return out


def _check_text_shape(texts, cells, segs, pad, name, height):
    out = []
    for t in texts:
        if t.kind != "user":
            continue
        holders = {id(c) for c in _holders(t.box, cells)}
        for c in cells:
            if id(c) in holders:
                continue
            gap = _gap(t.box, c.box)
            if gap < pad:
                msg = f"글자와 자기 칸이 아닌 {c.owner} {c.name} 간격 {gap:.1f}px (기준 ≥{pad:g}px)"
                out.append(_result("VZ-TEXT-SHAPE", _text_target(name, t), msg, t.box, height))
        for s in segs:
            gap = _gap(t.box, s.box)
            if gap < pad:
                msg = f"글자와 {s.kind}({s.owner} {s.name}) 간격 {gap:.1f}px (기준 ≥{pad:g}px, 선 두께 포함)"
                out.append(_result("VZ-TEXT-SHAPE", _text_target(name, t), msg, t.box, height))
    return out


def _check_cell_margin(texts, cells, margin, margin_y, name, height):
    """정렬(ha)과 무관하게 자기 칸이 있는 글자는 모두 본다."""
    out = []
    for t in texts:
        if t.kind != "user":
            continue
        holders = _holders(t.box, cells)
        if not holders:
            continue
        c, b = holders[0], t.box
        left, right = b[0] - c.box[0], c.box[2] - b[2]
        bottom, top = b[1] - c.box[1], c.box[3] - b[3]
        if min(left, right) < margin or min(bottom, top) < margin_y:
            cw, ch = c.box[2] - c.box[0], c.box[3] - c.box[1]
            tw, th = b[2] - b[0], b[3] - b[1]
            msg = (f"{c.owner} {c.name} 안 여백 좌 {left:.1f} / 우 {right:.1f} / 상 {top:.1f} / 하 {bottom:.1f}px "
                   f"(기준 좌우 ≥{margin:g}·상하 ≥{margin_y:g}px, 칸 {cw:.0f}×{ch:.0f}px, 글자 {tw:.0f}×{th:.0f}px, ha={t.artist.get_ha()})")
            out.append(_result("VZ-CELL-MARGIN", _text_target(name, t), msg, b, height))
    return out


def _check_out_of_canvas(fig, renderer, texts, name, height):
    """판정 기준 = fig.bbox(figsize×dpi 캔버스). tight 저장 기준은 쓰지 않는다.

    bbox_inches="tight"로 저장하면 저장 영역이 fig.get_tightbbox()(그려지는 모든 artist의 합, 클립된 artist는
    클립 상자까지만) + pad_inches가 되어, fig.bbox 밖으로 나간 글자·범례도 저장 영역이 넓어지며 담긴다.
    그래도 fig.bbox를 고른 근거:
      1) tight 저장에서 잘리는 것은 클립(set_xlim/set_ylim) 때문에 잘리는 도형뿐이고, 이건 저장 방식과 무관하므로
         아래 클립 상자 검사로 따로 잡는다(V03: 범례 색 칸이 y 범위 밖).
      2) check(fig)는 저장 인자를 모른다. 같은 그림을 tight 없이 저장하거나 화면에 띄우면 fig.bbox 밖은 잘린다.
      3) tight 저장은 넘친 만큼 그림 크기·비율이 figsize와 달라져, 슬라이드에서 고정 폭으로 놓을 때 글자가 작아진다.
    그래서 "모든 것이 fig.bbox 안 + 클립 상자 안"이면 어떤 저장 방식이든 잘림이 없다.
    """
    fb = _box(fig.bbox)
    size = f"{fb[2] - fb[0]:.0f}×{fb[3] - fb[1]:.0f}px"
    out = []

    def outside(target, box, what):
        sides = _overflow(box, fb)
        if sides:
            out.append(_result("VZ-OUT-OF-CANVAS", target, f"{what}: 그림({size}) 밖으로 넘침 {_fmt_sides(sides)}", box, height))

    for t in texts:
        outside(_text_target(name, t), t.box, "글자")

    legends = [(lg, owner) for owner, lg in ((f"ax{i}", ax.get_legend()) for i, ax in enumerate(fig.axes)) if lg]
    legends += [(lg, f"fig.legend{j}") for j, lg in enumerate(fig.legends)]
    for lg, owner in legends:
        if not lg.get_visible():
            continue
        outside(f"{name}/{owner} 범례", _box(lg.get_window_extent(renderer)), "범례 상자")
        handles = getattr(lg, "legend_handles", None) or getattr(lg, "legendHandles", [])
        for k, h in enumerate(handles):
            try:
                box = _box(h.get_window_extent(renderer))
            except Exception:
                continue
            if all(map(math.isfinite, box)):  # 선 표식은 높이가 0이라 _valid를 쓰지 않는다
                outside(f"{name}/{owner} 범례 표식#{k}", box, "범례 표식")

    from matplotlib.patches import Patch
    for patch, owner, k in _all_patches(fig):
        if not isinstance(patch, Patch) or not patch.get_visible() or _is_invisible_patch(patch):
            continue
        full = _box(patch.get_window_extent(renderer))
        if not all(map(math.isfinite, full)):
            continue
        target = f"{name}/{owner} 도형#{k}({type(patch).__name__})"
        clip = _clip_box(patch)
        if clip:
            sides = _overflow(full, clip)
            if sides:
                msg = f"축 범위(클립 상자) 밖으로 나가 잘려 그려짐 {_fmt_sides(sides)} (set_xlim/set_ylim이 이 도형을 담지 못함)"
                out.append(_result("VZ-OUT-OF-CANVAS", target, msg, full, height))
            visible = _intersect(full, clip)
            if visible:
                outside(target, visible, "도형")
        else:
            outside(target, full, "도형")
    return out


def check(fig, *, pad=DEFAULT_PAD_PX, margin=DEFAULT_MARGIN_PX, margin_y=DEFAULT_MARGIN_Y_PX, name="fig"):
    """fig를 렌더한 뒤 모든 axes와 그림 수준 artist(fig.texts·fig.legends·fig.patches)를 재서 결과 dict 목록을 돌려준다.

    pad: 글자와 다른 것 사이 최소 간격(px). margin: 자기 칸 안 좌우 여백(px). margin_y: 상하 여백(px, None이면 margin과 같게).
    name: 결과 target 앞에 붙일 이름(파일명 등).
    """
    margin_y = margin if margin_y is None else margin_y
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    height = fig.bbox.height
    texts = _collect_texts(fig, renderer)
    cells = _collect_cells(fig, renderer)
    segs = _collect_segments(fig)
    marks = _collect_markers(fig)
    results = (
        _check_text_overlap(texts, pad, name, height)
        + _check_marker_overlap(texts, marks, pad, name, height)
        + _check_text_shape(texts, cells, segs, pad, name, height)
        + _check_cell_margin(texts, cells, margin, margin_y, name, height)
        + _check_out_of_canvas(fig, renderer, texts, name, height)
    )
    unique, seen = [], set()
    for res in results:
        key = (res["code"], res["target"], res["message"])
        if key not in seen:
            seen.add(key)
            unique.append(res)
    return unique


def format_line(res):
    return f"{res['severity'].upper()} {res['code']} {res['target']} — {res['message']}"


def print_results(results, stream=None):
    """결과 줄과 합계 줄을 출력하고 (fail 수, warn 수)를 돌려준다."""
    stream = stream or sys.stdout
    for res in results:
        print(format_line(res), file=stream)
    fails = sum(r["severity"] == "fail" for r in results)
    warns = sum(r["severity"] == "warn" for r in results)
    print(f"viz-check: fail {fails} / warn {warns}", file=stream)
    return fails, warns


def _utf8_stdout():
    # 이 레포 도구 규약: 파이프로 읽어도 깨지지 않게 UTF-8로 쓴다(cp949에는 '—'가 없다)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


# ── 저장 가드 ────────────────────────────────────────────────
def guard_savefig(*, pad=DEFAULT_PAD_PX, margin=DEFAULT_MARGIN_PX, margin_y=DEFAULT_MARGIN_Y_PX):
    """Figure.savefig를 감싸 저장 전에 check를 돌린다. fail이 있으면 출력 뒤 SystemExit(1)로 저장하지 않고, warn은 출력만.

    plt.savefig는 gcf().savefig를 부르므로 Figure.savefig 하나를 감싸면 둘 다 막힌다.
    돌려주는 함수를 부르면 원래 savefig로 되돌린다.
    """
    from matplotlib.figure import Figure
    _utf8_stdout()
    if getattr(Figure.savefig, "_viz_guard", False):
        return Figure.savefig._viz_restore
    original = Figure.savefig

    def guarded(self, fname, *args, **kwargs):
        target = os.fspath(fname) if isinstance(fname, (str, os.PathLike)) else "fig"
        results = check(self, pad=pad, margin=margin, margin_y=margin_y, name=target)
        if results:
            fails, _ = print_results(results)
            if fails:
                print(f"viz-check: '{target}' 저장 중단 (fail {fails})")
                raise SystemExit(1)
        return original(self, fname, *args, **kwargs)

    def restore():
        Figure.savefig = original

    guarded._viz_guard = True
    guarded._viz_restore = restore
    Figure.savefig = guarded
    return restore


# ── CLI ──────────────────────────────────────────────────────
def main(argv=None):
    _utf8_stdout()
    ap = argparse.ArgumentParser(description="matplotlib 그림 스크립트를 실행(저장은 막음)하고 모든 그림을 검사한다.")
    ap.add_argument("script")
    ap.add_argument("--json", dest="json_path")
    ap.add_argument("--pad", type=float, default=DEFAULT_PAD_PX)
    ap.add_argument("--margin", type=float, default=DEFAULT_MARGIN_PX)
    ap.add_argument("--margin-y", type=float, default=DEFAULT_MARGIN_Y_PX)
    args = ap.parse_args(argv)
    if not os.path.isfile(args.script):
        print(f"입력 오류: 스크립트가 없습니다: {args.script}")
        return 2

    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure

    blocked = []
    Figure.savefig = lambda self, fname, *a, **k: blocked.append(fname)  # 저장 막음: 파일을 쓰지 않는다
    script_dir = os.path.dirname(os.path.abspath(args.script))
    sys.path.insert(0, script_dir)  # python <스크립트>로 실행할 때처럼 스크립트 폴더의 모듈을 import할 수 있게
    old_argv, sys.argv = sys.argv, [args.script]
    try:
        runpy.run_path(args.script, run_name="__main__")
    except SystemExit as exc:
        if exc.code not in (None, 0):
            print(f"참고: 스크립트가 SystemExit({exc.code!r})로 끝났습니다. 만들어진 그림까지 검사합니다.")
    except Exception:
        traceback.print_exc()
        print("입력 오류: 스크립트 실행 실패")
        return 2
    finally:
        sys.argv = old_argv

    nums = plt.get_fignums()
    if not nums:
        print("입력 오류: 스크립트가 그림을 만들지 않았습니다")
        return 2
    results = []
    for n in nums:
        results += check(plt.figure(n), pad=args.pad, margin=args.margin, margin_y=args.margin_y, name=f"{args.script}#fig{n}")
    fails, _ = print_results(results)
    if args.json_path:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_path)), exist_ok=True)
        with open(args.json_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
