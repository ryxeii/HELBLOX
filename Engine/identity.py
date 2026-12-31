# SPDX-License-Identifier: GPL-3.0-only
"""Give Explorer a permanent icon source, independent of the onefile extraction."""
from pathlib import Path
import ctypes,sys
from ctypes import wintypes
from PySide6.QtGui import QIcon
from PySide6.QtCore import QTimer
from win32com.propsys import propsys,pscon
from startup import record

APP_ID="HELBLOX.Desktop.Main"

def set_properties(store,path):
    store.SetValue(pscon.PKEY_AppUserModel_ID,propsys.PROPVARIANTType(APP_ID))
    store.SetValue(pscon.PKEY_AppUserModel_RelaunchIconResource,propsys.PROPVARIANTType(str(path)+",0"))
    store.Commit()

def install(window,ico):
    ico=Path(ico)
    window.setWindowIcon(QIcon(str(ico)))
    user=ctypes.windll.user32
    user.LoadImageW.restype=wintypes.HANDLE
    user.SetClassLongPtrW.restype=ctypes.c_ssize_t
    # LR_LOADFROMFILE | LR_SHARED is not supported; keep both handles for the window lifetime.
    window.native_icons=[user.LoadImageW(None,str(ico),1,n,n,0x10) for n in (32,16)]
    def apply():
        h=int(window.winId())
        for icon,which,index in zip(window.native_icons,(1,0),(-14,-34)):
            if not icon:
                record("icon-load-failed")
                continue
            user.SetClassLongPtrW(wintypes.HWND(h),index,ctypes.c_void_p(icon))
            user.SendMessageW(wintypes.HWND(h),0x80,which,ctypes.c_void_p(icon))
        try:
            path=Path(sys.executable) if getattr(sys,"frozen",False) else ico
            set_properties(propsys.SHGetPropertyStoreForWindow(h,propsys.IID_IPropertyStore),path)
        except Exception as exc:record("shell-icon",type(exc).__name__)
    apply()
    QTimer.singleShot(400,window,apply)
