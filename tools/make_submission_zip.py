"""把專案資料夾打包成繳交用的 zip。

用法（在專案資料夾裡執行）：python tools/make_submission_zip.py
輸出：專案資料夾旁邊的 <資料夾名稱>.zip。先把資料夾改成兩人學號（M學號A_M學號B_15_F1_pitstop）再執行。

排除：.venv、__pycache__、.git、data/ 底下的原始資料（F1 計時資料不重新散布，用程式重新下載）、
outputs/logs、Office 暫存檔（~$ 開頭）、.env。
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {".venv", ".git", "__pycache__", "data/cache", "data/interim", "data/processed", "outputs/logs"}


def excluded(rel: str) -> bool:
    parts = rel.split("/")
    if any("/".join(parts[:i]) in EXCLUDE_DIRS or parts[i - 1] == "__pycache__" for i in range(1, len(parts) + 1)):
        return True
    name = parts[-1]
    return name.endswith(".pyc") or name.startswith("~$") or name == ".env"


def main() -> None:
    out = ROOT.parent / f"{ROOT.name}.zip"
    if out.exists():
        sys.exit(f"{out} 已經存在，請先刪掉或改名再執行。")
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(ROOT.rglob("*")):
            rel = p.relative_to(ROOT).as_posix()
            if p.is_file() and not excluded(rel):
                z.write(p, f"{ROOT.name}/{rel}")
                n += 1
    print(f"完成：{out}（{n} 個檔案，{out.stat().st_size / 1e6:.1f} MB）")


if __name__ == "__main__":
    assert excluded("data/cache/openf1/x.json") and excluded(".venv/a") and not excluded("data/README.md")
    main()
