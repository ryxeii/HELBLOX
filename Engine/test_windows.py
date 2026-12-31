# SPDX-License-Identifier: GPL-3.0-only
"""Exercise real Win32 placement only on an offscreen window owned by this test."""
import os
from unittest.mock import patch
import psutil
import win32api
import win32gui
import win32con
import layout


def test_window():
    proc = psutil.Process()
    pid = os.getpid()
    hwnd = win32gui.CreateWindowEx(win32con.WS_EX_TOOLWINDOW, "STATIC", "Roblox",
        win32con.WS_POPUP | win32con.WS_VISIBLE, -16000, -16000, 540, 360,
        0, 0, win32api.GetModuleHandle(None), None)
    try:
        initial = win32gui.GetWindowRect(hwnd)
        sample = {pid:(proc.create_time(), proc)}
        placement = layout.Placement()
        with (patch.object(layout,"live_players",return_value=sample),
              patch.object(layout,"same",side_effect=lambda k:k[2]==hwnd),
              patch.object(layout,"eligible",side_effect=lambda h:h==hwnd)):
            assert placement.apply(size=(472,352)) == 1
            win32gui.PumpWaitingMessages()
            x,y,r,b = win32gui.GetWindowRect(hwnd)
            assert (r-x,b-y)==(472,352)
            assert placement.apply(restore=True)==1
            win32gui.PumpWaitingMessages()
            assert win32gui.GetWindowRect(hwnd)==initial
            key=(pid,proc.create_time(),hwnd)
            assert placement.control({key},"hide")==1
            win32gui.PumpWaitingMessages()
            assert not win32gui.IsWindowVisible(hwnd)
            assert layout.inventory()[key][1] is False
            assert placement.control({key},"show")==1
            win32gui.PumpWaitingMessages()
            assert win32gui.IsWindowVisible(hwnd)
            watch=layout.Watch(placement)
            watch.update(False,True,-1,False)
            win32gui.MoveWindow(hwnd,-15900,-15900,320,240,True)
            watch.update(False,True,-1,False)
            watch.hold(key)
            win32gui.PumpWaitingMessages()
            assert win32gui.GetWindowRect(hwnd)==(-15900,-15900,-15360,-15540)
            watch.clear()
            print("PASS resize, restore, hide, show, size lock and movement")
    finally:
        win32gui.DestroyWindow(hwnd)


if __name__=="__main__":
    test_window()
