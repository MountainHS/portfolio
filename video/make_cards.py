"""소개 영상 카드 그림 만들기.

사용법:  python video/make_cards.py wgo
읽는 것: video/cards/<proj>-*.html (카드 글·다이어그램, 사용자가 고침)
결과:    video/out/cards/bg.png (흐린 게임 화면 배경) + video/out/cards/<proj>-*.png (1920×1080)

render.py는 컷 표 src 칸이 card:<이름>인 줄을 video/out/cards/<이름>.png로 읽습니다.
"""
import subprocess
import sys
from pathlib import Path

from render import H, ROOT, SOURCES, W

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
# 카드 배경으로 쓸 게임 화면 (원본, 시각) — 낮 바다가 넓게 보이는 곳
BACKGROUNDS = {"wgo": ("host", 7 * 60 + 10)}


def make_background(proj: str, out_dir: Path) -> None:
    src_name, at_seconds = BACKGROUNDS[proj]
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", str(at_seconds), "-i", str(SOURCES[proj][src_name]),
        "-frames:v", "1", "-vf", f"scale={W}:{H},gblur=sigma=18,eq=brightness=-0.12", str(out_dir / "bg.png"),
    ], check=True)


def screenshot_card(html: Path, png: Path) -> None:
    # virtual-time-budget: mermaid(CDN)가 그림을 다 그릴 때까지 기다린 뒤 찍음
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
        f"--window-size={W},{H}", "--virtual-time-budget=8000", f"--screenshot={png}", html.as_uri(),
    ], check=True, capture_output=True)


def main() -> None:
    proj = sys.argv[1] if len(sys.argv) > 1 else ""
    if proj not in BACKGROUNDS:
        sys.exit(f"사용법: python video/make_cards.py [{'|'.join(BACKGROUNDS)}]")
    out_dir = ROOT / "out" / "cards"
    out_dir.mkdir(parents=True, exist_ok=True)
    make_background(proj, out_dir)
    for html in sorted((ROOT / "cards").glob(f"{proj}-*.html")):
        png = out_dir / f"{html.stem}.png"
        screenshot_card(html, png)
        print(f"카드: {png.relative_to(ROOT.parent)}")


if __name__ == "__main__":
    main()
