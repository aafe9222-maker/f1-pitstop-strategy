"""Claude Code PreToolUse Hook：阻擋把原始資料或 .env 加進版本控制。

Claude Code 把即將執行的指令以 JSON 從 stdin 傳進來；
若含有 `git add` 加上 data/ 底下的資料或 .env，或用了 git add -A／git add .，就以代碼 2 結束（= 阻擋）。
"""
import json
import re
import sys

try:
    payload = json.load(sys.stdin)
except ValueError:
    sys.exit(0)
cmd = (payload.get("tool_input") or {}).get("command", "")
if re.search(r"\bgit\s+add\b", cmd):
    if re.search(r"(^|\s|/)(data/(cache|interim|processed)|\.env)(\s|/|$)", cmd) or re.search(r"\s(-A|--all|\.)(\s|$)", cmd):
        print("已阻擋：不可把 data/cache、data/interim、data/processed 或 .env 加進版本控制；"
              "也不要用 git add -A／git add .，請逐一指定檔案或資料夾。", file=sys.stderr)
        sys.exit(2)
sys.exit(0)
