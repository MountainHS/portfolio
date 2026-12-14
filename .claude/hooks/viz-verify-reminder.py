"""PostToolUse 훅: 그림 파일을 만들거나 고치면 viz-verify 스킬을 돌리라고 Claude에게 알림.

왜: 스킬 자동 호출은 Claude 판단이라 검증을 빠뜨릴 수 있음(2026-12-09 조사: 반드시 돌아야 하는 검사는 훅에 건다).
대상: matplotlib 스크립트(.py, 'matplotlib' 포함)를 쓰거나 Bash로 실행, .mmd·.svg 파일, video/cards·output의 .html,
프로젝트 문서(src/*/*.md)에 Mermaid·deck-only HTML 블록을 쓰거나 고친 경우. 검사기 자신(tools/viz-check/)은 뺌.
"""
import json
import re
import sys
from pathlib import Path


def figure_kind(path, written_text):
    """그림 파일이면 검사기 명령 안내를, 아니면 None을 돌려줍니다."""
    if not path or "/tools/viz-check/" in path or "/.claude/" in path:
        return None
    lower = path.lower()
    if lower.endswith(".py"):
        source = written_text
        if not source:
            try:
                source = Path(path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                return None
        if "matplotlib" in source:
            return f"python tools/viz-check/mpl_check.py {path}"
        return None
    if lower.endswith((".mmd", ".svg")):
        return f"node tools/viz-check/dom_check.mjs {path}"
    if lower.endswith(".html") and re.search(r"(^|/)(video/cards|output)/", path):
        return f"node tools/viz-check/dom_check.mjs {path}"
    doc = re.search(r"(?:^|/)src/([^/]+)/[^/]+\.md$", path)
    if doc and re.search(r"```mermaid|<!-- deck-only -->", written_text):
        project = doc.group(1)
        return f"node tools/viz-check/page_check.mjs doc {project} (미리보기 서버 필요) · 슬라이드면 page_check.mjs deck {project}"
    return None


try:
    data = json.load(sys.stdin)
except ValueError:
    sys.exit(0)
tool_input = data.get("tool_input") or {}
command = None
if data.get("tool_name") == "Bash":
    # Bash로 그림 스크립트를 실행한 경우: 명령 속 .py 경로 중 matplotlib을 쓰는 것
    for script in re.findall(r"[\w./\\:-]+\.py", tool_input.get("command", "")):
        command = figure_kind(script.replace("\\", "/"), "")
        if command:
            break
else:
    path = tool_input.get("file_path", "").replace("\\", "/")
    written = tool_input.get("content") or tool_input.get("new_string") or ""
    written += "".join(edit.get("new_string", "") for edit in tool_input.get("edits") or [])
    command = figure_kind(path, written)

if command:
    # Windows 콘솔 기본 cp949로 쓰면 한글이 깨지므로 UTF-8 바이트로 씀
    sys.stdout.buffer.write(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": (
                "그림 파일을 만들거나 고쳤습니다. 사용자에게 보여 주거나 문서에 넣기 전에 이 턴 안에서 "
                f"viz-verify 스킬을 실행하세요. 첫 검사기: {command}"
            ),
        }
    }, ensure_ascii=False).encode("utf-8"))
sys.exit(0)
