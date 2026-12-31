# SPDX-License-Identifier: GPL-3.0-only
"""One local profile per Windows user. No account decryption, merging or network IO."""
import json
import os
from pathlib import Path
import tempfile
import shutil
from PySide6.QtCore import QLockFile

DATA=Path(os.environ["LOCALAPPDATA"])/"HELBLOX"/"live275"
FILES=("saved_accounts.json","encryption_config.json","ui_settings.json","auto_rejoin.json",
       "graphics-original.json","recent_games.json","RobloxSettings.json","private_servers.json",
       "account_groups.json","groups.json","settings.json","notes.json")


def candidates(home):
    roots=[home,home.parent] if home.parent!=home else [home]
    if home.name.lower()=="final" and len(home.parents)>2:
        roots.extend((home.parents[1],home.parents[2]))
    found=[]
    for root in roots:
        for folder in (root,*root.glob("HELBLOX*")):
            for sub in ("data/live275",".cache/live275","out/Final/data/live275","out/HELBLOX-Qt/data/live275"):
                path=folder/sub
                if path not in found and (path/"saved_accounts.json").is_file() and not any(p.is_symlink() or p.is_junction() for p in (path,*path.parents)):
                    found.append(path)
    return found


def migrate(source,dest):
    if dest.exists() or str(source).startswith(chr(92)*2) or any(p.is_symlink() or p.is_junction() for p in (source,*source.parents)):
        raise ValueError()
    lock=QLockFile(str(source/"helblox.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        raise RuntimeError()
    try:
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage=Path(tmp)/"profile"
            stage.mkdir()
            for name in FILES:
                src=source/name
                if src.is_symlink() or src.is_junction():
                    raise ValueError()
                if src.is_file():
                    shutil.copyfile(src,stage/name)
            cfg=json.loads((stage/"encryption_config.json").read_bytes())
            db=json.loads((stage/"saved_accounts.json").read_bytes())
            if not (isinstance(cfg,dict) and cfg.get("encryption_enabled") is True
                    and isinstance(db,dict) and db.get("encrypted") is True and db.get("data")):
                raise ValueError()
            stage.rename(dest)
    finally:
        lock.unlock()


def initialize(home):
    from PySide6.QtWidgets import QInputDialog,QFileDialog
    DATA.parent.mkdir(parents=True,exist_ok=True)
    guard=QLockFile(str(DATA.parent/"migration.lock"))
    guard.setStaleLockTime(0)
    if not guard.tryLock(0):
        raise RuntimeError()
    try:
        if not DATA.exists():
            choices=candidates(home)
            if len(choices)==1:
                source=choices[0]
            else:
                browse="Choisir live275… / Browse…"
                new="Nouveau profil / New profile"
                value,ok=QInputDialog.getItem(None,"HELBLOX · 2.5",
                    "Profil local à conserver / Select local profile",
                    [str(p) for p in choices]+[browse,new],0 if choices else 1,False)
                if not ok:
                    return None
                if value==new:
                    DATA.mkdir()
                    return DATA
                if value==browse:
                    value=QFileDialog.getExistingDirectory(None,"live275")
                    if not value:
                        return None
                source=Path(value)
            migrate(source,DATA)
        return DATA
    finally:
        guard.unlock()
