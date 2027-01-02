"""Reversible shared user preferences. Never patch the installed Player."""
import json
import os
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
import psutil

def busy():
    return any((p.info["name"] or "").lower().startswith(("robloxplayer","robloxstudio"))
               for p in psutil.process_iter(["name"]))

patterns = (rb'(<int name="FramerateCap">)(-?\d+)(</int>)',
            rb'(<token name="SavedQualityLevel">)(\d+)(</token>)')

def read(raw):
    if len(raw)>4000000 or b"<!DOCTYPE" in raw.upper():
        raise ValueError()
    ET.fromstring(raw)
    values=[]
    for pattern in patterns:
        found=re.findall(pattern,raw)
        if len(found)!=1:
            raise ValueError()
        values.append(int(found[0][1]))
    return values

def atomic(path,content,check):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    try:
        if not check():raise RuntimeError("Conflict")
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)

def change(folder, values=None, path=None, *, reapply=False):
    if path is None:
        path=Path(os.environ["LOCALAPPDATA"])/"Roblox"/"GlobalBasicSettings_13.xml"
    backup=folder/"graphics-original.json"
    if busy() or path.is_symlink() or path.parent.is_symlink():
        raise RuntimeError("Busy")
    raw=path.read_bytes()
    current=read(raw)
    if backup.exists():
        saved=json.loads(backup.read_text())
        original=saved["original"]
        if current not in (saved["requested"],original):
            if not reapply or values is None:raise RuntimeError("Conflict")
            # Preserve the intervening values separately; never replace the original.
            history=folder/("graphics-before-%d.json"%__import__("time").time_ns())
            atomic(history,json.dumps(current).encode(),lambda:not history.exists())
    elif values is None:
        raise FileNotFoundError()
    else:
        original=current
    requested=original if values is None else values
    if len(requested)!=2 or not all(type(v) is int for v in requested) or not (-1<=requested[0]<=999 and 0<=requested[1]<=10):
        raise ValueError()
    new=raw
    for pattern,v in zip(patterns,requested):
        new=re.sub(pattern,lambda m:m[1]+str(v).encode()+m[3],new)
    if read(new)!=requested:
        raise ValueError()
    if values is not None:
        atomic(backup,json.dumps(dict(original=original,requested=requested)).encode(),lambda:True)
    if new!=raw:
        atomic(path,new,lambda:not busy() and path.read_bytes()==raw)
    if read(path.read_bytes())!=requested:
        raise RuntimeError("Write")
    if values is None:
        backup.unlink()
    return requested

def ensure(folder,target,path=None):
    if path is None:path=Path(os.environ["LOCALAPPDATA"])/"Roblox"/"GlobalBasicSettings_13.xml"
    current=read(path.read_bytes())
    if not target[0]:
        backup=folder/"graphics-original.json"
        target[0]=json.loads(backup.read_bytes())["original"][0] if backup.exists() else current[0]
    if current!=target:change(folder,target,path,reapply=True)
    if read(path.read_bytes())!=target:raise RuntimeError("Unconfirmed graphics")
