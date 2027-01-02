# SPDX-License-Identifier: GPL-3.0-only
import os
from pathlib import Path
from threading import Lock
from xml.etree import ElementTree
from graphics import atomic

_lock=Lock()
_on=b'<bool name="PerformanceStatsVisible">true</bool>'
_off=_on.replace(b"true",b"false")

def disable_stats(path=None):
    if path is None:path=Path(os.environ["LOCALAPPDATA"])/"Roblox"/"GlobalBasicSettings_13.xml"
    with _lock:
        try:
            if path.is_symlink() or path.parent.is_symlink() or path.stat().st_size>4000000:return False
            raw=path.read_bytes()
            if b"<!DOCTYPE" in raw.upper():return False
            nodes=ElementTree.fromstring(raw).findall(".//bool[@name='PerformanceStatsVisible']")
            if len(nodes)!=1:return False
            if nodes[0].text=="false":return True
            if nodes[0].text!="true" or raw.count(_on)!=1:return False
            new=raw.replace(_on,_off)
            atomic(path,new,lambda:path.read_bytes()==raw)
            return path.read_bytes()==new
        except (OSError,RuntimeError,ElementTree.ParseError,ValueError):
            return False
