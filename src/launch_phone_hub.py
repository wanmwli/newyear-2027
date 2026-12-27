"""Detached launcher for the 2027 New Year LAN Phone Download Hub."""

from __future__ import annotations

import argparse
import ctypes
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SERVER_SCRIPT = ROOT_DIR / "src" / "serve_for_phone.py"
LOG_FILE = ROOT_DIR / "server.log"
URL = "http://127.0.0.1:8799/"
HEALTH_URL = "http://127.0.0.1:8799/api/health"

PYTHON_EXE = Path(r"C:\Python314\python.exe")
EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000


def _find_edge() -> str | None:
    for cand in EDGE_CANDIDATES:
        if cand.exists():
            return str(cand)
    return shutil.which("msedge")


def _is_alive(timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def _notify_error(msg: str, server_only: bool) -> None:
    if server_only:
        print(f"[newyear-2027 ERROR] {msg}", file=sys.stderr)
        return
    try:
        ctypes.windll.user32.MessageBoxW(0, msg, "2027 扫码传手机启动失败", 0x10)
    except Exception:
        print(f"[newyear-2027 ERROR] {msg}", file=sys.stderr)


def ensure_server(server_only: bool) -> bool:
    if _is_alive():
        return True

    py = str(PYTHON_EXE) if PYTHON_EXE.exists() else sys.executable
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    log_handle = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
    log_handle.write(f"\n--- Launch at {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
    log_handle.flush()

    subprocess.Popen(
        [py, str(SERVER_SCRIPT)],
        cwd=str(ROOT_DIR),
        env=os.environ.copy(),
        stdin=subprocess.DEVNULL,
        stdout=log_handle,
        stderr=log_handle,
        close_fds=True,
        creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW,
    )
    log_handle.close()

    for _ in range(40):
        if _is_alive(timeout=0.5):
            return True
        time.sleep(0.2)

    _notify_error(f"下载中心服务未能响应 {HEALTH_URL}，请检查日志：{LOG_FILE}", server_only)
    return False


def open_browser() -> None:
    edge = _find_edge()
    if edge:
        subprocess.Popen(
            [edge, URL],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
        )
    else:
        os.startfile(URL)  # type: ignore[attr-defined]


def main() -> int:
    parser = argparse.ArgumentParser(description="2027 扫码传手机下载中心启动器")
    parser.add_argument("--server-only", action="store_true", help="仅启动后台服务，不打开浏览器")
    args = parser.parse_args()

    if not ensure_server(args.server_only):
        return 1

    if args.server_only:
        print(f"Phone Hub ready at {URL}")
        return 0

    open_browser()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
