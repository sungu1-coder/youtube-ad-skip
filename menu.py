# -*- coding: utf-8 -*-
"""中文交互菜单。bat 只做纯 ASCII 启动，避免 cmd 按 GBK 解析 UTF-8 中文时乱码。"""

import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
PY = sys.executable
SCRIPT = BASE / "skip_ad.py"

# chcp 65001 下显式锁定 UTF-8 输出，防止个别环境回退到 GBK
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def run(*args: str) -> None:
    subprocess.run([PY, str(SCRIPT), *args])


def monitor_loop() -> None:
    """监控进程会在跑满一定帧数后自行退出，这里立刻重启，内存归零。"""
    restarts = 0
    while True:
        code = subprocess.run([PY, str(SCRIPT)]).returncode
        # 75 = 定时重启专用退出码；0 = 用户按 F9 主动退出；其它 = 异常
        if code == 0:
            break
        if code != 75:
            print(f"\n监控进程异常退出（代码 {code}），已停止自动重启。")
            break
        restarts += 1
        print(f"\n--- 第 {restarts} 次自动重启，内存已清零 ---")
        try:
            time.sleep(0.3)  # 尽量缩短重启空窗，减少漏检机会
        except KeyboardInterrupt:
            break


def main() -> None:
    while True:
        print()
        print("  ========== 跳过广告 - 屏幕监控 ==========")
        print()
        print("   [1] 启动监控（直接回车默认）")
        print("   [2] 重新框选按钮模板")
        print("   [3] 自测识别算法")
        print("   [4] 退出")
        print()
        try:
            choice = input("请选择 [1]: ").strip() or "1"
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if choice == "1":
            monitor_loop()
        elif choice == "2":
            run("--calibrate")
        elif choice == "3":
            run("--selftest")
            input("按回车返回菜单...")
        elif choice == "4":
            break
        else:
            print(f"无效选择：{choice}")


if __name__ == "__main__":
    main()
