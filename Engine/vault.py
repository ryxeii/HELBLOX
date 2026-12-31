# SPDX-License-Identifier: GPL-3.0-only
import base64
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

def protect(value):
    import win32crypt
    return base64.b64encode(win32crypt.CryptProtectData(value.encode(), "HELBLOX", None,None,None,1)).decode()

def reveal(value):
    import win32crypt
    return win32crypt.CryptUnprotectData(base64.b64decode(value),None,None,None,1)[1].decode() if value else ""

def replace(path, raw):
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)

def valid(raw):
    obj=json.loads(raw)
    if not isinstance(obj,dict) or not isinstance(obj.get("hb_library",{}),dict):
        raise ValueError("Invalid preferences")
    return obj

def checkpoint(filename):
    path=Path(filename)
    if path.exists():
        raw=path.read_bytes()
        valid(raw)
        replace(path.with_suffix(".backup"),raw)

def migrate(folder):
    path=folder/"ui_settings.json"
    backup=path.with_suffix(".backup")
    restored=False
    try:
        data=valid(path.read_bytes()) if path.exists() or backup.exists() else {}
    except (ValueError,FileNotFoundError):
        raw=backup.read_bytes()
        data=valid(raw)
        if path.exists():
            from uuid import uuid4
            replace(folder/("damaged-"+uuid4().hex),path.read_bytes())
        replace(path,raw)
        restored=True
    if data.get("hb_schema",1) not in (1,2):
        raise ValueError("Newer settings")
    if "hb_schema" not in data or data["hb_schema"]==1:
        checkpoint(path)
        if not data and not (folder/"saved_accounts.json").exists():
            data.update(hb_english=True,hb_auto_grid=True,hb_monitor=0,hb_library={"mode":2},hb_cursor=True)
        data.setdefault("hb_english",not (data or (folder/"saved_accounts.json").exists()))
        data.setdefault("hide_to_system_tray",True)
        data["hb_schema"]=2
        replace(path,json.dumps(data).encode())
        if not backup.exists():
            checkpoint(path)
    return restored
