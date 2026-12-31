# SPDX-License-Identifier: GPL-3.0-only
"""Windows EcoQoS. No change to memory, priority classes or the game's files."""
import ctypes as c
from ctypes import wintypes as w
import psutil

dll=c.WinDLL("kernel32",use_last_error=True)
open_process=dll.OpenProcess
open_process.argtypes=[w.DWORD,w.BOOL,w.DWORD]
open_process.restype=w.HANDLE
dll.CloseHandle.argtypes=[w.HANDLE]
POWER_THROTTLING=4
EXECUTION_SPEED=1


class Throttle(c.Structure):
    _fields_=[("version",w.DWORD),("control",w.DWORD),("state",w.DWORD)]


def info(handle, write=None):
    state=Throttle(1,0,0) if write is None else write
    fn=dll.GetProcessInformation if write is None else dll.SetProcessInformation
    fn.argtypes=[w.HANDLE,c.c_int,c.POINTER(Throttle),w.DWORD]
    if not fn(handle,POWER_THROTTLING,c.byref(state),c.sizeof(state)):
        raise c.WinError(c.get_last_error())
    return state


class Power:
    def __init__(self):
        self.saved={}

    def change(self,proc,restore=False):
        key=(proc.pid,proc.create_time())
        if restore and key not in self.saved:
            return False
        handle=open_process(0x1000|0x0200,False,proc.pid)
        if not handle:
            raise c.WinError(c.get_last_error())
        try:
            if not proc.is_running():
                raise psutil.NoSuchProcess(proc.pid)
            state=info(handle)
            if restore:
                control,value=self.saved[key]
                state.control=(state.control & ~EXECUTION_SPEED)|control
                state.state=(state.state & ~EXECUTION_SPEED)|value
            else:
                self.saved.setdefault(key,(state.control & EXECUTION_SPEED,state.state & EXECUTION_SPEED))
                state.control|=EXECUTION_SPEED
                state.state|=EXECUTION_SPEED
            info(handle,state)
            current=info(handle)
            if (current.control ^ state.control) & 1 or (state.control & 1 and (current.state ^ state.state) & 1):
                raise OSError("Unconfirmed power state")
            if restore:
                del self.saved[key]
            return True
        finally:
            dll.CloseHandle(handle)

    def restore_all(self):
        for pid,created in list(self.saved):
            try:
                proc=psutil.Process(pid)
                if proc.create_time()!=created:
                    self.saved.pop((pid,created))
                    continue
                self.change(proc,True)
            except psutil.NoSuchProcess:
                self.saved.pop((pid,created),None)
            except (OSError,psutil.Error,AttributeError):
                continue
        return len(self.saved)

