# SPDX-License-Identifier: GPL-3.0-only
"""Windows instance activation, scoped to the process holding this profile lock."""
import ctypes
from ctypes import wintypes
import os,time
from pathlib import Path
import win32gui,win32process

USER=ctypes.windll.user32
MARK="HELBLOX.Desktop.MainWindow.201"
RESTORE=USER.RegisterWindowMessageW(MARK)

def record(stage,code=""):
    try:
        folder=Path(os.environ["LOCALAPPDATA"])/"HELBLOX"
        folder.mkdir(exist_ok=True)
        path=folder/"startup.log"
        if path.exists() and path.stat().st_size>65536:path.replace(folder/"startup.previous.log")
        with path.open("a",encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S")+f" 2.5 {stage} {code}\n")
    except OSError:pass

def register(window):
    if not USER.SetPropW(wintypes.HWND(int(window.winId())),MARK,1):
        record("registration-failed")

def activate(lock):
    if not RESTORE:return False
    until=time.monotonic()+10
    while time.monotonic()<until:
        pid,*_=lock.getLockInfo()
        if pid>0:
            targets=[]
            def visit(h,_):
                if win32process.GetWindowThreadProcessId(h)[1]==pid and USER.GetPropW(wintypes.HWND(h),MARK):
                    targets.append(h)
            win32gui.EnumWindows(visit,None)
            if targets:
                USER.AllowSetForegroundWindow(pid)
                result=ctypes.c_size_t()
                restored=bool(USER.SendMessageTimeoutW(wintypes.HWND(targets[0]),RESTORE,0,0,2,3500,ctypes.byref(result)) and result.value==1)
                if restored:
                    try:
                        import psutil,win32api
                        v=win32api.GetFileVersionInfo(psutil.Process(pid).exe(),chr(92))["FileVersionMS"]
                        if v<(2<<16)+4:
                            USER.MessageBoxW(None,"Une version précédente de HELBLOX est encore ouvert. Quittez-le depuis la zone de notification quand vos sessions seront terminées, puis relancez HELBLOX 2.5.\n\nExit the older version from the tray after your sessions finish, then reopen HELBLOX 2.5.","HELBLOX",64)
                    except Exception:pass
                return restored
        time.sleep(.15)
    return False
