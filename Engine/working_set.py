# SPDX-License-Identifier: GPL-3.0-only
"""Windows aggregate counters only. No page reads, trims, or process writes."""
import ctypes as c
from ctypes import wintypes as w

class Counters(c.Structure):
    _fields_=[("size",w.DWORD),("faults",w.DWORD),
              ("peak",c.c_size_t),("resident",c.c_size_t),
              ("quotas",c.c_size_t*4),("pagefile",c.c_size_t),
              ("peak_pagefile",c.c_size_t),("commit",c.c_size_t),
              ("private_ws",c.c_size_t),("shared_commit",c.c_ulonglong)]

kernel=c.WinDLL("kernel32",use_last_error=True)
kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD]
kernel.OpenProcess.restype=w.HANDLE
kernel.CloseHandle.argtypes=[w.HANDLE]
kernel.K32GetProcessMemoryInfo.argtypes=[w.HANDLE,c.POINTER(Counters),w.DWORD]

def memory(pid):
    handle=kernel.OpenProcess(0x1000,False,pid) # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        info=Counters(c.sizeof(Counters))
        if (kernel.K32GetProcessMemoryInfo(handle,c.byref(info),info.size)
                and 0<info.private_ws<=info.resident):
            return info.resident,info.private_ws,info.commit
    finally:
        kernel.CloseHandle(handle)
    return None
