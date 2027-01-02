# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import _ssl
from PyInstaller.utils.hooks import collect_all
root = Path(SPECPATH).parent
generated = root / ".cache" / "hb-source-26"
src = generated / "src"
assets = root / "RobloxAccountManager" / "assets"
datas = [(str(p),".") for p in (root/"Oxanium.ttf",generated/"HELBLOX.ico",root/"OFL.txt")]
datas += [(str(root/"Engine"/"LICENSE"),"Engine"),(str(assets/"discordlogo.png"),"assets")]
datas += [(str(root/"Engine"/"art"),"Engine/art"),(str(generated/"masks"),"masks")]
for prefix in ("5077193A","C94624A2","E33ED992","7C2E9A1B"):
    datas.append((str(next(root.glob(prefix+"*.jpg"))),"."))
sd,sb,si = collect_all("selenium")
hidden = [str(p.relative_to(src).with_suffix("")).replace(chr(92),".") for p in src.glob("*/*.py") if p.stem!="__init__"]
binaries=[(str(Path(_ssl.__file__).parent/wild),".") for wild in ("libssl-*.dll","libcrypto-*.dll")]
a = Analysis([str(root/"Engine"/"desktop.py")], pathex=[str(src),str(root/"Engine")],
             binaries=binaries+sb, datas=datas+sd,
             hiddenimports=hidden+si+["Crypto.PublicKey._edwards","about","win32event","win32api","Crypto","psutil","websockets"],
             excludes=["prepare","tkinter","PySide6.QtWebEngineWidgets","PySide6.QtWebEngineCore"])
# Only raster artwork and icons are displayed; no PDF renderer is used.
a.binaries=[x for x in a.binaries if Path(x[0]).name.lower() not in
            {"icuuc.dll","qpdf.dll","qt6pdf.dll"}]
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name="HELBLOX",console=False,upx=False,version=str(root/"Engine"/"version.txt"),
        icon=str(generated/"HELBLOX.ico"))

