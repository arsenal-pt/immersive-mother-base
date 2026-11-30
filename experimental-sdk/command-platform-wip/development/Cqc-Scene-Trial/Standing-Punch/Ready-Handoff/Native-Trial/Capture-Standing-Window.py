"""Capture only the verified MGSV trial's window, preserving the player's camera and input."""
from ctypes import wintypes
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import time

BASE = Path(__file__).resolve().parent
CASE = Path("E:/MGSV Modding/Private-Trials/sc23ready-20261120")
GAME = Path("E:/SteamLibrary/steamapps/common/MGS_TPP/mgsvtpp.exe")
plugin = Path("C:/Users/Admin/.codex/plugins/cache/universal-modder/universal-modder/0.2.0")
sys.path.insert(0, str(plugin))
os.environ["UM_FFMPEG_WIN"] = "E:/MGSV Modding/Tools/FFmpeg/ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe"
from um.win import shot


def capture():
    handoff = runpy.run_path(str(BASE / "tools/Trial-Standing-Training.py"))
    native = handoff["module"]("standing_trial_native", handoff["NATIVE"], handoff["NATIVE_SHA"])
    identities = native.identity_module()
    path = CASE / "owned-game.json"
    owner = identities.load_owned(path, hashlib.sha256(path.read_bytes()).hexdigest())
    launch = json.loads((CASE / "LAUNCH-RESULT.json").read_bytes())
    assert owner == launch["game"] and Path(owner["ExecutablePath"]) == GAME
    identities.guard_owned(owner)
    user = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.IsIconic.argtypes = [wintypes.HWND]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user.GetForegroundWindow.restype = wintypes.HWND
    def owner_pid(hwnd):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value
    def find():
        found = []
        @callback_type
        def examine(hwnd, unused):
            if owner_pid(hwnd) == owner["ProcessId"] and user.IsWindowVisible(hwnd) and not user.IsIconic(hwnd):
                size = wintypes.RECT()
                if user.GetClientRect(hwnd, ctypes.byref(size)) and size.right >= 640 and size.bottom >= 360:
                    found.append((size.right * size.bottom, hwnd))
            return True
        user.EnumWindows(examine, 0)
        return max(found)[1] if found else None
    until = time.monotonic() + 30
    hwnd = find()
    while not hwnd and time.monotonic() < until:
        time.sleep(1)
        hwnd = find()
    if not hwnd:
        raise RuntimeError("This owned game has no visible capture-sized window yet")
    identities.guard_owned(owner)
    assert owner_pid(hwnd) == owner["ProcessId"]
    now = datetime.now(timezone.utc)
    out = BASE / "game-window" / now.strftime("%Y%m%dT%H%M%S%fZ")
    out.mkdir(parents=True)
    dst = out / "MGSV.png"
    shot(str(dst), hwnd=hwnd, scale=0.5, timeout=20)
    assert owner_pid(hwnd) == owner["ProcessId"]
    identities.guard_owned(owner)
    result = {"capturedUtc": now.isoformat(), "pid": owner["ProcessId"], "hwnd": hwnd,
              "gameForeground": user.GetForegroundWindow() == hwnd, "inputSent": False,
              "window": str(dst), "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()}
    (out / "window.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    capture()

