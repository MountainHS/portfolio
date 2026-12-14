"""PNG·JPG·GIF·영상·PDF를 숫자로 재는 결정론 검사기(viz-check 공통 결과 규약, tools/viz-check/README.md).

사용:
  python tools/viz-check/raster_check.py <파일...> [--json out] [--budget-mb 5]
      [--width-range 720,960] [--max-seconds 10] [--fonts "Malgun Gothic,..."]
      [--max-pages 11] [--region x0,y0,x1,y1] [--overlay x0,y0,x1,y1 ...] [--text-boxes json]

종료 코드: fail 있으면 1, 없으면 0, 입력 오류 2.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence

# ---------------------------------------------------------------- 임계값 (한 곳)
DARK_MEAN_MAX = 40            # V58: 그레이스케일 평균이 이보다 작으면 어두움
DARK_STD_MAX = 15             # V58: 표준편차가 이보다 작으면 밋밋함
EDGE_BAND_DEPTH = 4           # V63: 가장자리 1~4px 띠를 잰다
EDGE_BAND_DIFF = 20           # V63: 띠 평균 밝기와 바로 안쪽 줄의 차가 이보다 크면 실패
EDGE_BAND_LINE_STD = 12       # V63: 띠 줄 자체가 고르게 한 색이어야 테두리로 본다(자연 경계 오탐 방지)
MOTION_MIN_DIFF = 2.0         # V59: 이웃 프레임 평균 절대 차의 최댓값이 이보다 작으면 변화 없음
MOTION_SAMPLE_WIDTH = 480     # V59: 움직임은 이 폭으로 줄여서 잰다
MOTION_MAX_FRAMES = 300       # V59: 영상은 최대 이만큼 고르게 뽑아 잰다
BUDGET_MB = 5.0               # V60: GIF 용량 상한
WIDTH_RANGE = (720, 960)      # V60: GIF 폭 범위
MAX_SECONDS = 10.0            # V60: GIF 길이 상한
OVERLAP_MIN_PX = 1            # V62: 두 상자가 가로·세로 모두 이만큼 겹치면 교차
MAX_PAGES = 11                # V71·V72: PDF 쪽 수 상한
PAGE_GAP_PT = 72              # V71: 마지막 쪽을 뺀 쪽의 하단 빈 높이가 이보다 크면 경고
HEADING_SIZE_RATIO = 1.15     # V55: 본문 글자 크기의 이 배 이상이면 제목
HEADING_MAX_CHARS = 80        # V55: 굵게만 된 블록은 이 글자 수 이하일 때만 제목으로 본다
BOLD_CHAR_RATIO = 0.9         # V55: 블록 글자의 이 비율 이상이 굵으면 굵은 블록
CONTENT_MIN_AREA_PT2 = 400    # V55·V71: 이보다 작은 벡터 도형(밑줄·구분선)은 내용으로 치지 않는다
CONTENT_MIN_HEIGHT_PT = 8     # V55: 제목 아래 도형은 이 높이 이상이어야 본문 대신으로 본다
FULL_PAGE_RATIO = 0.9         # V71: 쪽 면적의 이 비율 이상인 도형은 배경으로 보고 뺀다
FALLBACK_FONTS = ("gulim", "dotum", "batang", "gungsuh", "arial", "helvetica",
                  "timesnewroman", "times", "couriernew", "courier", "dejavusans")
FONT_ALIASES = {"맑은고딕": "malgungothic", "굴림": "gulim", "돋움": "dotum", "바탕": "batang"}

IMAGE_EXT = {".png", ".jpg", ".jpeg"}
VIDEO_EXT = {".gif", ".mp4", ".mov", ".webm", ".mkv"}
PDF_EXT = {".pdf"}
ISSUE = {
    "VZ-TOO-DARK": "V58", "VZ-RENDER-MISSING": "V14", "VZ-EDGE-BAND": "V63",
    "VZ-NO-MOTION": "V59", "VZ-MEDIA-BUDGET": "V60", "VZ-OVERLAY-OVERLAP": "V62",
    "VZ-ORPHAN-HEADING": "V55", "VZ-PAGE-GAP": "V71", "VZ-FONT-FALLBACK": "V72",
}
PAGE_NUMBER = re.compile(r"^[\s\-–—]*\d+(\s*/\s*\d+)?[\s\-–—]*$")


class InputError(Exception):
    """잘못된 인자·읽을 수 없는 파일 — 종료 코드 2."""


def finding(code, severity, target, message, bbox=None):
    item = {"code": code, "severity": severity, "target": str(target), "message": message,
            "issue": ISSUE.get(code, ""), "case": f"failures/{code}.md"}
    if bbox is not None:
        item["bbox"] = [round(float(v), 1) for v in bbox]
    return item


# ---------------------------------------------------------------- 픽셀 검사
def gray_array(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("L"), dtype=np.float32)


def check_dark(gray, target, label=""):
    mean, std = float(gray.mean()), float(gray.std())
    if mean < DARK_MEAN_MAX or std < DARK_STD_MAX:
        return [finding("VZ-TOO-DARK", "warn", target,
                        f"{label}밝기 평균 {mean:.1f}/255, 표준편차 {std:.1f} (기준 평균 ≥ {DARK_MEAN_MAX}, 표준편차 ≥ {DARK_STD_MAX})")]
    return []


def check_render_missing(img: Image.Image, target, region=None):
    rgb = np.asarray(img.convert("RGB"), dtype=np.int16)
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = region if region else (0, 0, w, h)
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if x1 <= x0 or y1 <= y0:
        raise InputError(f"{target}: --region {region}이 그림({w}×{h}) 밖입니다")
    area = rgb[y0:y1, x0:x1].reshape(-1, 3)
    if np.all(area == area[0]):
        where = f"영역 {x0},{y0},{x1},{y1}" if region else "그림 전체"
        return [finding("VZ-RENDER-MISSING", "fail", target,
                        f"{where}가 단색 {tuple(int(v) for v in area[0])} — 픽셀 분산 0", (x0, y0, x1, y1))]
    return []


def edge_band_sides(gray: np.ndarray):
    """네 변마다 (깊이, 차, 띠 bbox) 중 차가 가장 큰 테두리 후보를 돌려준다. 후보 없으면 그 변은 빠짐."""
    h, w = gray.shape
    sides = {
        "위": [gray[i, :] for i in range(EDGE_BAND_DEPTH + 1)],
        "아래": [gray[h - 1 - i, :] for i in range(EDGE_BAND_DEPTH + 1)],
        "왼쪽": [gray[:, i] for i in range(EDGE_BAND_DEPTH + 1)],
        "오른쪽": [gray[:, w - 1 - i] for i in range(EDGE_BAND_DEPTH + 1)],
    }
    result = {}
    if h <= 2 * (EDGE_BAND_DEPTH + 1) or w <= 2 * (EDGE_BAND_DEPTH + 1):
        return result
    for side, lines in sides.items():
        best = None
        for depth in range(1, EDGE_BAND_DEPTH + 1):
            band = np.stack(lines[:depth])
            inner = lines[depth]
            if float(band.std(axis=1).max()) > EDGE_BAND_LINE_STD:
                break  # 띠가 한 색이 아니면 더 깊이 봐도 테두리가 아님
            diff = abs(float(band.mean()) - float(inner.mean()))
            if diff > EDGE_BAND_DIFF and (best is None or diff > best[1]):
                best = (depth, diff)
        if best:
            depth = best[0]
            bbox = {"위": (0, 0, w, depth), "아래": (0, h - depth, w, h),
                    "왼쪽": (0, 0, depth, h), "오른쪽": (w - depth, 0, w, h)}[side]
            result[side] = (depth, best[1], bbox)
    return result


def check_edge_band(gray, target, label=""):
    out = []
    for side, (depth, diff, bbox) in edge_band_sides(gray).items():
        out.append(finding("VZ-EDGE-BAND", "fail", target,
                           f"{label}{side} 가장자리 {depth}px 띠와 안쪽 줄 밝기 차 {diff:.1f} (기준 ≤ {EDGE_BAND_DIFF})", bbox))
    return out


def check_image(path: Path, opts):
    try:
        img = Image.open(path)
        img.load()
    except Exception as exc:
        raise InputError(f"{path}: 그림을 열 수 없습니다 ({exc})")
    out = check_render_missing(img, path, opts.region)
    gray = gray_array(img)
    whole_blank = out and not opts.region
    if not whole_blank:  # 전체 단색이면 어두움·테두리는 같은 원인이라 다시 알리지 않음
        out += check_dark(gray, path)
        out += check_edge_band(gray, path)
    return out


# ---------------------------------------------------------------- GIF·영상
def ffprobe_info(path: Path):
    """폭·높이·길이(초). ffprobe가 없거나 실패하면 None."""
    if not shutil.which("ffprobe"):
        return None
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,duration:format=duration", "-of", "json", str(path)]
    try:
        data = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return None
    stream = (data.get("streams") or [{}])[0]
    duration = stream.get("duration") or data.get("format", {}).get("duration")
    try:
        duration = float(duration)
    except (TypeError, ValueError):
        duration = None
    return {"width": stream.get("width"), "height": stream.get("height"), "duration": duration}


def resize_for_motion(img: Image.Image) -> Image.Image:
    if img.width <= MOTION_SAMPLE_WIDTH:
        return img
    height = max(1, round(img.height * MOTION_SAMPLE_WIDTH / img.width))
    return img.resize((MOTION_SAMPLE_WIDTH, height), Image.Resampling.BILINEAR)


def gif_frames(path: Path):
    """(움직임용 축소 그레이 프레임 목록, 대표 전체 크기 그레이 프레임 목록, 총 길이 초)."""
    try:
        img = Image.open(path)
    except Exception as exc:
        raise InputError(f"{path}: GIF를 열 수 없습니다 ({exc})")
    small, full, total_ms = [], [], 0
    for frame in ImageSequence.Iterator(img):
        total_ms += frame.info.get("duration", 0) or 0
        rgb = frame.convert("RGB")
        small.append(gray_array(resize_for_motion(rgb)))
        full.append(rgb)
    picks = sorted({0, len(full) // 2, len(full) - 1})
    return small, [gray_array(full[i]) for i in picks], total_ms / 1000.0


def video_frames(path: Path, info):
    if not shutil.which("ffmpeg") or not info or not info.get("width"):
        raise InputError(f"{path}: ffmpeg·ffprobe로 영상을 읽을 수 없습니다")
    w, h = int(info["width"]), int(info["height"])
    sw = min(w, MOTION_SAMPLE_WIDTH) // 2 * 2
    sh = max(2, round(h * sw / w) // 2 * 2)
    duration = info.get("duration") or 0
    vf = f"scale={sw}:{sh}"
    if duration:
        fps = min(30.0, MOTION_MAX_FRAMES / duration)
        vf = f"fps={fps:.4f},{vf}"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", vf, "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    n = len(raw) // (sw * sh)
    small = [np.frombuffer(raw[i * sw * sh:(i + 1) * sw * sh], dtype=np.uint8).reshape(sh, sw).astype(np.float32)
             for i in range(n)]
    full = []
    for t in sorted({0.0, duration * 0.5, max(0.0, duration - 0.1)}):
        one = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        if len(one) >= w * h:
            full.append(np.frombuffer(one[:w * h], dtype=np.uint8).reshape(h, w).astype(np.float32))
    return small, full, duration


def check_motion(small_frames, target):
    if len(small_frames) < 2:
        return [finding("VZ-NO-MOTION", "warn", target, f"프레임이 {len(small_frames)}장뿐 — 움직임 없음")]
    diffs = [float(np.abs(a - b).mean()) for a, b in zip(small_frames, small_frames[1:])]
    peak = max(diffs)
    if peak < MOTION_MIN_DIFF:
        return [finding("VZ-NO-MOTION", "warn", target,
                        f"이웃 프레임 평균 절대 차 최댓값 {peak:.2f} (프레임 {len(small_frames)}장, 기준 ≥ {MOTION_MIN_DIFF})")]
    return []


def check_budget(path: Path, info, gif_seconds, opts):
    out = []
    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > opts.budget_mb:
        out.append(finding("VZ-MEDIA-BUDGET", "fail", path, f"용량 {size_mb:.2f}MB (기준 ≤ {opts.budget_mb}MB)"))
    width = (info or {}).get("width") or Image.open(path).width
    lo, hi = opts.width_range
    if not lo <= width <= hi:
        out.append(finding("VZ-MEDIA-BUDGET", "fail", path, f"폭 {width}px (기준 {lo}~{hi}px)"))
    seconds = (info or {}).get("duration") or gif_seconds
    if seconds and seconds > opts.max_seconds:
        out.append(finding("VZ-MEDIA-BUDGET", "fail", path, f"길이 {seconds:.2f}초 (기준 ≤ {opts.max_seconds}초)"))
    return out


def boxes_overlap(a, b):
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    return width >= OVERLAP_MIN_PX and height >= OVERLAP_MIN_PX


def check_overlay(target, overlays, text_boxes):
    # OCR은 하지 않는다. 글자 상자는 렌더 설정(ASS 자막 좌표·카드 레이아웃 등)에서 계산해 --text-boxes로 받는다는 전제다.
    out = []
    for o in overlays:
        for t in text_boxes:
            if boxes_overlap(o, t):
                inter = (max(o[0], t[0]), max(o[1], t[1]), min(o[2], t[2]), min(o[3], t[3]))
                out.append(finding("VZ-OVERLAY-OVERLAP", "fail", target,
                                   f"오버레이 상자 {list(o)}가 글자 상자 {list(t)}와 "
                                   f"{inter[2] - inter[0]:g}×{inter[3] - inter[1]:g}px 겹침", inter))
    return out


def check_video(path: Path, opts):
    info = ffprobe_info(path)
    if path.suffix.lower() == ".gif":
        small, full, gif_seconds = gif_frames(path)
        out = check_budget(path, info, gif_seconds, opts)
    else:
        small, full, _ = video_frames(path, info)
        out = []
    out += check_motion(small, path)
    seen = set()
    for i, gray in enumerate(full):
        for item in check_edge_band(gray, path, label=f"대표 프레임 {i + 1}: "):
            side = item["message"].split(" 가장자리")[0]
            if side.split(": ")[-1] not in seen:  # 같은 변은 한 번만 알림
                seen.add(side.split(": ")[-1])
                out.append(item)
    return out


# ---------------------------------------------------------------- PDF
def normalize_font(name: str) -> str:
    name = name.split("+", 1)[-1]
    key = re.sub(r"[\s\-_,]", "", name).lower()
    return FONT_ALIASES.get(key, key)


def line_spans(line):
    return [s for s in line.get("spans", []) if s.get("text", "").strip()]


def is_bold(span):
    return bool(span.get("flags", 0) & 16) or "bold" in span.get("font", "").lower()


def body_font_size(doc):
    sizes = Counter()
    for page in doc:
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line_spans(line):
                    sizes[round(span["size"], 1)] += len(span["text"].strip())
    return sizes.most_common(1)[0][0] if sizes else 0


def is_heading(spans, body_size):
    """줄 하나가 제목인지: 본문보다 큰 글꼴이거나, 짧고 거의 다 굵은 줄."""
    if not spans or not body_size:
        return False
    if max(s["size"] for s in spans) >= body_size * HEADING_SIZE_RATIO:
        return True
    total = sum(len(s["text"].strip()) for s in spans)
    bold = sum(len(s["text"].strip()) for s in spans if is_bold(s))
    return total <= HEADING_MAX_CHARS and bold >= total * BOLD_CHAR_RATIO


def page_units(page):
    """(글자 줄·그림 단위 목록[(rect, spans 또는 None)], 큰 벡터 도형 rect 목록). 쪽 번호와 배경 도형은 뺀다.

    PyMuPDF는 제목 줄과 바로 아래 본문 줄을 한 블록으로 묶기도 해서, 블록이 아니라 줄 단위로 잰다.
    """
    import pymupdf
    page_area = page.rect.width * page.rect.height
    units = []
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            units.append((pymupdf.Rect(block["bbox"]), None))  # 그림 블록
            continue
        for line in block.get("lines", []):
            spans = line_spans(line)
            text = "".join(s["text"] for s in spans).strip()
            if text and not PAGE_NUMBER.match(text):
                units.append((pymupdf.Rect(line["bbox"]), spans))
    shapes = []
    for drawing in page.get_drawings():
        rect = drawing.get("rect")
        if rect is None or rect.is_empty:
            continue
        area = rect.width * rect.height
        if area >= page_area * FULL_PAGE_RATIO or area < CONTENT_MIN_AREA_PT2:
            continue
        shapes.append(rect)
    return units, shapes


def horizontally_overlap(a, b):
    return min(a.x1, b.x1) - max(a.x0, b.x0) > 0


def check_orphan_headings(page, page_no, body_size, target):
    """제목 줄 아래(가로로 겹치는 같은 단)에 본문 줄·그림·큰 도형이 하나도 없으면 고아 제목."""
    units, shapes = page_units(page)
    out = []
    for rect, spans in units:
        if spans is None or not is_heading(spans, body_size):
            continue
        below_body = any(r.y0 >= rect.y1 - 1 and horizontally_overlap(r, rect)
                         and (other is None or not is_heading(other, body_size))
                         for r, other in units)
        below_shape = any(s.y0 >= rect.y1 - 2 and s.height >= CONTENT_MIN_HEIGHT_PT and horizontally_overlap(s, rect)
                          for s in shapes)
        if not below_body and not below_shape:
            text = "".join(s["text"] for s in spans).strip()[:40]
            out.append(finding("VZ-ORPHAN-HEADING", "fail", f"{target}#p{page_no}",
                               f"{page_no}쪽 제목 「{text}」 아래 같은 쪽에 본문이 없음(쪽 끝 고아 제목)", tuple(rect)))
    return out


def content_extent(page):
    units, shapes = page_units(page)
    rects = [r for r, _ in units] + shapes
    if not rects:
        return None
    return min(r.y0 for r in rects), max(r.y1 for r in rects)


def check_page_gaps(doc, target, max_pages):
    out = []
    if doc.page_count > max_pages:
        out.append(finding("VZ-PAGE-GAP", "fail", target, f"쪽 수 {doc.page_count} (기준 ≤ {max_pages})"))
    extents = [content_extent(page) for page in doc]
    tops = [e[0] for e in extents if e]
    margin = min(tops) if tops else 0  # 위 여백 최솟값을 아래 여백 추정값으로 쓴다(인쇄 여백은 보통 위아래 같음)
    for i, (page, extent) in enumerate(zip(doc, extents)):
        if i == doc.page_count - 1 or not extent:
            continue
        gap = page.rect.height - extent[1] - margin
        if gap > PAGE_GAP_PT:
            out.append(finding("VZ-PAGE-GAP", "warn", f"{target}#p{i + 1}",
                               f"{i + 1}쪽 하단 빈 높이 {gap:.0f}pt (여백 추정 {margin:.0f}pt 제외, 기준 ≤ {PAGE_GAP_PT}pt)",
                               (0, extent[1], page.rect.width, page.rect.height - margin)))
    return out


def check_fonts(doc, target, wanted):
    used = set()
    for page in doc:
        for font in page.get_fonts():
            used.add(normalize_font(font[3]))
    out = []
    fallbacks = sorted(u for u in used if any(u.startswith(f) for f in FALLBACK_FONTS))
    for name in wanted:
        key = normalize_font(name)
        if any(u.startswith(key) for u in used):
            continue
        if fallbacks:
            out.append(finding("VZ-FONT-FALLBACK", "fail", target,
                               f"지정 글꼴 {name} 없음, 대체 글꼴 {', '.join(fallbacks)} 사용"))
        else:
            out.append(finding("VZ-FONT-FALLBACK", "warn", target,
                               f"지정 글꼴 {name} 없음 (들어간 글꼴: {', '.join(sorted(used)) or '없음'})"))
    return out


def check_pdf(path: Path, opts):
    import pymupdf
    try:
        doc = pymupdf.open(path)
    except Exception as exc:
        raise InputError(f"{path}: PDF를 열 수 없습니다 ({exc})")
    with doc:
        body = body_font_size(doc)
        out = []
        for i, page in enumerate(doc):
            if i < doc.page_count - 1:  # 마지막 쪽 끝의 제목은 쪽 넘김 문제가 아니다
                out += check_orphan_headings(page, i + 1, body, path)
        out += check_page_gaps(doc, path, opts.max_pages)
        if opts.fonts:
            out += check_fonts(doc, path, opts.fonts)
    return out


# ---------------------------------------------------------------- 실행
def check_file(path: Path, opts):
    if not path.is_file():
        raise InputError(f"{path}: 파일이 없습니다")
    ext = path.suffix.lower()
    if ext in IMAGE_EXT:
        out = check_image(path, opts)
    elif ext in VIDEO_EXT:
        out = check_video(path, opts)
    elif ext in PDF_EXT:
        return check_pdf(path, opts)
    else:
        raise InputError(f"{path}: 지원하지 않는 확장자 {ext}")
    if opts.overlay and ext not in PDF_EXT:
        out += check_overlay(path, opts.overlay, opts.text_boxes)
    return out


def parse_box(text):
    try:
        box = [float(v) for v in text.split(",")]
    except ValueError:
        box = []
    if len(box) != 4 or box[2] <= box[0] or box[3] <= box[1]:
        raise argparse.ArgumentTypeError(f"상자는 x0,y0,x1,y1 (x1>x0, y1>y0): {text}")
    return box


def parse_range(text):
    try:
        lo, hi = (int(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError(f"폭 범위는 최소,최대: {text}")
    return lo, hi


def load_text_boxes(value):
    if not value:
        return []
    raw = value if value.lstrip().startswith("[") else Path(value).read_text(encoding="utf-8")
    boxes = json.loads(raw)
    return [parse_box(",".join(str(v) for v in b)) for b in boxes]


def build_parser():
    p = argparse.ArgumentParser(description="PNG·JPG·GIF·영상·PDF 결정론 검사기")
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--json", type=Path)
    p.add_argument("--budget-mb", type=float, default=BUDGET_MB)
    p.add_argument("--width-range", type=parse_range, default=WIDTH_RANGE)
    p.add_argument("--max-seconds", type=float, default=MAX_SECONDS)
    p.add_argument("--fonts", default="", help="PDF에 들어가야 할 글꼴(쉼표 구분)")
    p.add_argument("--max-pages", type=int, default=MAX_PAGES)
    p.add_argument("--region", type=parse_box, help="단색 검사 영역(그림 픽셀)")
    p.add_argument("--overlay", type=parse_box, nargs="+", default=[], help="오버레이 상자(영상 픽셀)")
    p.add_argument("--text-boxes", default="", help="글자 상자 json 파일 또는 문자열 [[x0,y0,x1,y1],...]")
    return p


def run(argv=None):
    """(결과 목록, 종료 코드). 화면 출력도 여기서 한다."""
    parser = build_parser()
    try:
        opts = parser.parse_args(argv)
    except SystemExit as exc:
        return [], 2 if exc.code else 0
    opts.fonts = [f.strip() for f in opts.fonts.split(",") if f.strip()]
    try:
        opts.text_boxes = load_text_boxes(opts.text_boxes)
        if opts.overlay and not opts.text_boxes:
            raise InputError("--overlay에는 --text-boxes가 필요합니다")
        results = []
        for path in opts.files:
            results += check_file(path, opts)
    except (InputError, OSError, json.JSONDecodeError, argparse.ArgumentTypeError) as exc:
        print(f"viz-check: 입력 오류 — {exc}", file=sys.stderr)
        return [], 2
    for item in results:
        print(f"{item['severity'].upper()} {item['code']} {item['target']} — {item['message']}")
    fails = sum(1 for r in results if r["severity"] == "fail")
    warns = sum(1 for r in results if r["severity"] == "warn")
    print(f"viz-check: fail {fails} / warn {warns}")
    if opts.json:
        opts.json.parent.mkdir(parents=True, exist_ok=True)
        opts.json.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    return results, 1 if fails else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(run()[1])
