# -*- coding: utf-8 -*-
"""
校验项目自带的绿色 Python 3.9 运行时。 / Verify the bundled green Python 3.9 runtime.

Python 3.9 已随项目放在 runtime/ 目录中，运行程序不需要、也不会检测本机 Python。 / Python 3.9 ships in runtime/; running the app never needs or detects a local Python.
本脚本只做完整性检查，不复制、不修改任何文件。 / This script only checks integrity; it copies or modifies nothing.

直接双击 start.bat 即可运行；若 runtime 不完整，请重新完整复制整个项目文件夹。 / Double-click start.bat to run; if runtime is incomplete, re-copy the whole project folder.
"""

from pathlib import Path

BASE = Path(__file__).resolve().parent
RUNTIME = BASE / "runtime"

REQUIRED_FILES = (
    "python.exe",
    "pythonw.exe",
    "python3.dll",
    "python39.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
)
REQUIRED_DIRS = ("DLLs", "Lib", "libs")
REQUIRED_PACKAGES = ("PIL", "numpy", "psutil")


def main() -> None:
    missing = []

    if not (BASE / "start.bat").is_file():
        missing.append("start.bat")

    for name in REQUIRED_FILES:
        if not (RUNTIME / name).is_file():
            missing.append(f"runtime/{name}")

    for name in REQUIRED_DIRS:
        if not (RUNTIME / name).is_dir():
            missing.append(f"runtime/{name}/")

    site = RUNTIME / "Lib" / "site-packages"
    for name in REQUIRED_PACKAGES:
        if not (site / name / "__init__.py").is_file():
            missing.append(f"runtime/Lib/site-packages/{name}/")

    if missing:
        print("[不完整] 缺少以下内置组件：")
        for item in missing:
            print(f"  - {item}")
        print("请重新完整复制整个项目文件夹，不要只复制部分文件。")
        return

    print("[OK] 内置 Python 3.9 运行时完整，无需本机 Python。")
    print(f"位置：{RUNTIME}")
    print("运行方式：双击 start.bat")


if __name__ == "__main__":
    main()
