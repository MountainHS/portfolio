"""raster_check.py 단독 테스트. 실행: python tools/viz-check/tests/test_raster.py

픽스처는 실행 중에 output/check/viz-check/raster/ 에만 만든다(PIL 이미지·GIF, ffmpeg mp4, PyMuPDF PDF).
코드마다 좋은 입력은 그 코드가 없어야 하고, 망친 입력(실제 사례 재현)은 그 코드가 나와야 한다.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
CHECKER = ROOT / "tools" / "viz-check" / "raster_check.py"
OUT = ROOT / "output" / "check" / "viz-check" / "raster"
FONTS = Path("C:/Windows/Fonts")
RNG = np.random.default_rng(7)


# ---------------------------------------------------------------- 픽스처
def scene(w=800, h=450, offset=0, dark=False):
    """게임 화면 비슷한 그림: 가로 그라데이션 + 잡음 + 사각형(offset만큼 이동)."""
    x = np.linspace(40, 200, w)[None, :].repeat(h, 0)
    img = x + RNG.normal(0, 18, (h, w))
    img[h // 3:h // 3 + 80, 100 + offset:220 + offset] = 240
    if dark:
        img = img * 0.08
    arr = np.clip(img, 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([arr, arr, (arr * 0.9).astype(np.uint8)], -1))


def add_border(img, px=1, value=255, side="top"):
    a = np.asarray(img).copy()
    if side == "top":
        a[:px, :] = value
    elif side == "left":
        a[:, :px] = value
    return Image.fromarray(a)


def save_gif(path, frames, ms=100):
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0)


def save_mp4(path, frames, fps=10):
    tmp = OUT / (path.stem + "_frames")
    tmp.mkdir(exist_ok=True)
    for i, f in enumerate(frames):
        f.save(tmp / f"f{i:03d}.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(tmp / "f%03d.png"),
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", str(path)], check=True)


def body_lines(page, y, until, x=72, size=11, font="helv", fontfile=None, text="본문 줄 Body text line for layout"):
    while y < until:
        page.insert_text((x, y), text, fontsize=size, fontname=font, fontfile=fontfile)
        y += size * 1.5
    return y


def pdf_with(path, build):
    doc = pymupdf.open()
    build(doc)
    doc.subset_fonts()
    doc.save(path, garbage=3, deflate=True)
    doc.close()


def make_fixtures():
    OUT.mkdir(parents=True, exist_ok=True)
    f = {}
    # 이미지
    f["normal_png"] = OUT / "normal.png"; scene().save(f["normal_png"])
    f["dark_png"] = OUT / "dark-screenshot.png"; scene(dark=True).save(f["dark_png"])  # V58 거의 검은 스크린샷
    f["solid_png"] = OUT / "blank-card.png"; Image.new("RGB", (640, 360), (255, 255, 255)).save(f["solid_png"])  # V14
    half = scene(); ImageDraw.Draw(half).rectangle((400, 0, 799, 449), fill=(250, 250, 250))
    f["half_blank_png"] = OUT / "half-blank.png"; half.save(f["half_blank_png"])
    f["border_png"] = OUT / "border-1px.png"; add_border(scene(), 1, 255).save(f["border_png"])  # V63 1px 선
    f["border_left_png"] = OUT / "border-left-3px.png"; add_border(scene(), 3, 0, "left").save(f["border_left_png"])
    # GIF
    moving = [scene(800, 300, offset=i * 15) for i in range(12)]
    f["moving_gif"] = OUT / "moving.gif"; save_gif(f["moving_gif"], moving)
    still = scene(800, 300)
    # V59 같은 화면: 완전히 같은 프레임은 PIL이 한 장으로 합치므로 점 하나씩만 바꿔 20장을 남긴다
    still_frames = []
    for i in range(20):
        a = np.asarray(still).copy(); a[150, 400 + i] = 0
        still_frames.append(Image.fromarray(a))
    f["still_gif"] = OUT / "still.gif"; save_gif(f["still_gif"], still_frames)
    f["narrow_gif"] = OUT / "narrow.gif"; save_gif(f["narrow_gif"], [scene(400, 200, i * 10) for i in range(6)])
    f["long_gif"] = OUT / "long.gif"; save_gif(f["long_gif"], [scene(800, 200, i * 10) for i in range(12)], ms=1000)
    f["border_gif"] = OUT / "border.gif"
    save_gif(f["border_gif"], [add_border(m, 1, 255) for m in moving])
    # 영상
    f["moving_mp4"] = OUT / "moving.mp4"; save_mp4(f["moving_mp4"], [scene(640, 360, i * 12) for i in range(20)])
    f["still_mp4"] = OUT / "still.mp4"; save_mp4(f["still_mp4"], [scene(640, 360)] * 20)
    f["border_mp4"] = OUT / "border.mp4"
    save_mp4(f["border_mp4"], [add_border(scene(640, 360, i * 12), 2, 255) for i in range(20)])
    # 글자 상자
    f["text_boxes"] = OUT / "text-boxes.json"
    f["text_boxes"].write_text(json.dumps([[20, 300, 620, 340], [20, 20, 300, 60]]), encoding="utf-8")

    # PDF (A4 595×842pt, 여백 72pt)
    def normal(doc):
        p = doc.new_page()
        p.insert_text((72, 90), "1. Heading", fontsize=16, fontname="hebo")
        body_lines(p, 115, 770)
        p.insert_text((72, 795), "2. Heading", fontsize=16, fontname="hebo")  # 제목 아래 본문 한 줄
        p.insert_text((72, 812), "body after heading", fontsize=11, fontname="helv")
        body_lines(doc.new_page(), 90, 400)

    def orphan(doc):  # V55 쪽 끝 고아 제목
        p = doc.new_page()
        body_lines(p, 90, 760)
        p.insert_text((72, 790), "3. Orphan Heading", fontsize=16, fontname="hebo")
        p.insert_text((280, 820), "1", fontsize=9, fontname="helv")  # 쪽 번호는 본문으로 치지 않음
        body_lines(doc.new_page(), 90, 400)

    def gap(doc):  # V71 그림이 다음 쪽으로 넘어가 하단이 빔
        p = doc.new_page()
        body_lines(p, 90, 500)
        q = doc.new_page()
        q.draw_rect(pymupdf.Rect(72, 72, 523, 700), color=(0, 0, 0), fill=(0.8, 0.8, 0.8))
        body_lines(q, 720, 770)

    def many(doc):
        for _ in range(12):
            body_lines(doc.new_page(), 90, 770)

    malgun, arial = str(FONTS / "malgun.ttf"), str(FONTS / "arial.ttf")

    def with_malgun(doc):
        p = doc.new_page()
        body_lines(p, 90, 300, font="malgun", fontfile=malgun)
        body_lines(p, 300, 400, font="arial", fontfile=arial, text="Latin only line")

    def arial_only(doc):  # V72 맑은 고딕을 지정했는데 Arial로 바뀐 PDF
        body_lines(doc.new_page(), 90, 400, font="arial", fontfile=arial, text="Latin only line")

    for name, build in [("normal", normal), ("orphan", orphan), ("gap", gap), ("many", many),
                        ("malgun", with_malgun), ("arial", arial_only)]:
        f[f"{name}_pdf"] = OUT / f"{name}.pdf"
        pdf_with(f[f"{name}_pdf"], build)
    return f


# ---------------------------------------------------------------- 실행
def run(files, *args):
    out_json = OUT / "last.json"
    proc = subprocess.run([sys.executable, str(CHECKER), *map(str, files), "--json", str(out_json), *args],
                          capture_output=True, text=True, encoding="utf-8")
    results = json.loads(out_json.read_text(encoding="utf-8")) if proc.returncode in (0, 1) else []
    out_json.unlink(missing_ok=True)
    return proc.returncode, results, proc.stdout + proc.stderr


def main():
    f = make_fixtures()
    # (이름, 파일, 추가 인자, 코드, 기대: True=그 코드 있어야 함). 기대가 True면 이름 끝 「경고|실패」가 심각도
    cases = [
        ("TOO-DARK 정상 스크린샷 통과", [f["normal_png"]], [], "VZ-TOO-DARK", False),
        ("TOO-DARK 거의 검은 스크린샷 경고", [f["dark_png"]], [], "VZ-TOO-DARK", True),
        ("RENDER-MISSING 정상 그림 통과", [f["normal_png"]], [], "VZ-RENDER-MISSING", False),
        ("RENDER-MISSING 단색 카드 PNG 실패", [f["solid_png"]], [], "VZ-RENDER-MISSING", True),
        ("RENDER-MISSING 그림 영역만 단색 실패", [f["half_blank_png"]], ["--region", "400,0,800,450"], "VZ-RENDER-MISSING", True),
        ("RENDER-MISSING 그림 영역에 내용 있으면 통과", [f["half_blank_png"]], ["--region", "0,0,400,450"], "VZ-RENDER-MISSING", False),
        ("EDGE-BAND 테두리 없는 그림 통과", [f["normal_png"]], [], "VZ-EDGE-BAND", False),
        ("EDGE-BAND 위 1px 흰 선 실패", [f["border_png"]], [], "VZ-EDGE-BAND", True),
        ("EDGE-BAND 왼쪽 3px 검은 띠 실패", [f["border_left_png"]], [], "VZ-EDGE-BAND", True),
        ("EDGE-BAND 움직이는 GIF 통과", [f["moving_gif"]], [], "VZ-EDGE-BAND", False),
        ("EDGE-BAND GIF 프레임 1px 선 실패", [f["border_gif"]], [], "VZ-EDGE-BAND", True),
        ("EDGE-BAND mp4 통과", [f["moving_mp4"]], [], "VZ-EDGE-BAND", False),
        ("EDGE-BAND mp4 2px 테두리 실패", [f["border_mp4"]], [], "VZ-EDGE-BAND", True),
        ("NO-MOTION 움직이는 GIF 통과", [f["moving_gif"]], [], "VZ-NO-MOTION", False),
        ("NO-MOTION 처음부터 끝까지 같은 GIF 경고", [f["still_gif"]], [], "VZ-NO-MOTION", True),
        ("NO-MOTION 움직이는 mp4 통과", [f["moving_mp4"]], [], "VZ-NO-MOTION", False),
        ("NO-MOTION 정지 mp4 경고", [f["still_mp4"]], [], "VZ-NO-MOTION", True),
        ("MEDIA-BUDGET 800px 1.2초 GIF 통과", [f["moving_gif"]], [], "VZ-MEDIA-BUDGET", False),
        ("MEDIA-BUDGET 용량 초과 실패(작은 예산)", [f["moving_gif"]], ["--budget-mb", "0.05"], "VZ-MEDIA-BUDGET", True),
        ("MEDIA-BUDGET 폭 400px 실패", [f["narrow_gif"]], [], "VZ-MEDIA-BUDGET", True),
        ("MEDIA-BUDGET 길이 12초 실패", [f["long_gif"]], [], "VZ-MEDIA-BUDGET", True),
        ("OVERLAY-OVERLAP 떨어진 배지 통과", [f["moving_mp4"]], ["--overlay", "400,80,620,120", "--text-boxes", str(f["text_boxes"])], "VZ-OVERLAY-OVERLAP", False),
        ("OVERLAY-OVERLAP 맞닿기만 하면 통과", [f["moving_mp4"]], ["--overlay", "300,20,400,60", "--text-boxes", str(f["text_boxes"])], "VZ-OVERLAY-OVERLAP", False),
        ("OVERLAY-OVERLAP 루프 배지가 목표 문구와 겹침 실패", [f["moving_mp4"]], ["--overlay", "10,10,120,50", "--text-boxes", str(f["text_boxes"])], "VZ-OVERLAY-OVERLAP", True),
        ("ORPHAN-HEADING 제목 뒤 본문 있으면 통과", [f["normal_pdf"]], [], "VZ-ORPHAN-HEADING", False),
        ("ORPHAN-HEADING 쪽 끝 고아 제목 실패", [f["orphan_pdf"]], [], "VZ-ORPHAN-HEADING", True),
        ("PAGE-GAP 꽉 찬 쪽 통과", [f["normal_pdf"]], [], "VZ-PAGE-GAP", False),
        ("PAGE-GAP 하단 빈 공간 경고", [f["gap_pdf"]], [], "VZ-PAGE-GAP", True),
        ("PAGE-GAP 12쪽 > 11 실패", [f["many_pdf"]], [], "VZ-PAGE-GAP", True),
        ("PAGE-GAP 12쪽, 상한 12 통과", [f["many_pdf"]], ["--max-pages", "12"], "VZ-PAGE-GAP", False),
        ("FONT-FALLBACK 맑은 고딕 들어감 통과", [f["malgun_pdf"]], ["--fonts", "Malgun Gothic"], "VZ-FONT-FALLBACK", False),
        ("FONT-FALLBACK 한글 이름 지정도 통과", [f["malgun_pdf"]], ["--fonts", "맑은 고딕"], "VZ-FONT-FALLBACK", False),
        ("FONT-FALLBACK Arial만 든 PDF 실패", [f["arial_pdf"]], ["--fonts", "Malgun Gothic"], "VZ-FONT-FALLBACK", True),
    ]
    passed = failed = 0
    for name, files, args, code, expect in cases:
        rc, results, log = run(files, *args)
        hits = [r for r in results if r["code"] == code]
        ok = rc in (0, 1) and bool(hits) == expect
        if ok and expect:
            want = "warn" if name.endswith("경고") else "fail"  # 이름 끝이 기대 심각도
            ok = any(h["severity"] == want for h in hits)
            ok = ok and rc == (1 if any(r["severity"] == "fail" for r in results) else 0)
        print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f"\n    rc={rc} hits={hits}\n    {log.strip()[:600]}"))
        passed, failed = passed + ok, failed + (not ok)

    # 규약: 입력 오류 2, 정상 입력 종료 0
    for name, argv, want in [("입력 오류: 없는 파일 → 2", [OUT / "none.png"], 2),
                             ("입력 오류: 지원 안 하는 확장자 → 2", [CHECKER], 2),
                             ("정상 PNG만 → 종료 0", [f["normal_png"]], 0),
                             ("fail 있으면 → 종료 1", [f["solid_png"]], 1)]:
        rc = subprocess.run([sys.executable, str(CHECKER), *map(str, argv)], capture_output=True).returncode
        ok = rc == want
        print(f"{'PASS' if ok else 'FAIL'} {name}" + ("" if ok else f" (rc={rc})"))
        passed, failed = passed + ok, failed + (not ok)

    print(f"합계: PASS {passed} / FAIL {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
