# SPDX-License-Identifier: GPL-3.0-only
"""Approved raster art. Build masks once, apply small indexed palettes at runtime."""
from functools import lru_cache
from pathlib import Path
import sys
from PySide6.QtCore import Qt,QRectF
from PySide6.QtGui import QImage,QPainter,QColor,QPixmap,QIcon,qRgba
from solar import sun_mask

ROOT=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parents[1]))
ART=ROOT/"Engine"/"art"
CACHE=ROOT/"masks" if getattr(sys,"frozen",False) else ROOT/".cache"/"hb-source-26"/"masks"
SMOOTH=Qt.TransformationMode.SmoothTransformation
RGBA=QImage.Format.Format_RGBA8888

def sun(photo):
    image=QImage(448,448,RGBA)
    image.fill(Qt.GlobalColor.transparent)
    p=QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(-448,-75)
    p.setClipPath(sun_mask())
    p.drawImage(0,0,photo)
    p.end()
    return image

def source(kind):
    return next(ART.glob(f"0{kind}-*.png"))

def build_masks(folder):
    folder.mkdir(exist_ok=True)
    for k in (1,2,3):
        file=folder/f"{k}.png"
        if file.exists() and file.stat().st_mtime>max(source(k).stat().st_mtime,Path(__file__).stat().st_mtime):continue
        image=QImage(str(source(k))).scaledToWidth(768,SMOOTH).convertToFormat(RGBA)
        assert image.height()==512
        buf=bytes(image.constBits())
        # Alpha=0 leaves the original pixel untouched. Only the badge, ridges,
        # rocket panels and floating-window outline receive a new hue.
        mask=QImage(768,512,QImage.Format.Format_Grayscale8)
        out=mask.bits()
        for i in range(768*512):
            x,y=i%768,i//768
            r,g,b,a=buf[i*4:i*4+4]
            v=0
            if a>35:
                teal=g>r+14 and b>r+8
                if k==1:
                    if (x-591)**2+(y-389)**2<48**2 and teal:
                        v=12 if g<115 else 190
                    elif y<195 and teal:v=max(25,g)
                elif k==2:
                    if teal and (y>304 or 392<x<448):v=max(22,g)
                    elif r>140 and r>g+55 and b>48 and y<343 and x>248:v=min(240,r-65)
                elif k==3 and x>374 and y>236:
                    if g>b+20 and g>r+25 or (g>178 and b>140 and g>=b and r<165):v=207
            out[i]=v
        assert mask.save(str(file))

def palette(stops):
    table=[]
    for (lo,left),(hi,right) in zip(stops,stops[1:]):
        a,b=QColor(left),QColor(right)
        for v in range(lo,hi):
            t=(v-lo)/(hi-lo)
            table.append(qRgba(*(round(x*(1-t)+y*t) for x,y in zip(a.getRgb()[:3],b.getRgb()[:3])),255))
    return table

def colorize(mask,table):
    indexed=mask.convertToFormat(QImage.Format.Format_Grayscale8)
    indexed.reinterpretAsFormat(QImage.Format.Format_Indexed8)
    indexed.setColorTable(table)
    return indexed

@lru_cache(maxsize=6)
def illustration(kind,index):
    from shell import THEMES
    c=["#"+v for v in THEMES[index][2].split()]
    base=QImage(str(source(kind))).scaledToWidth(768,SMOOTH).convertToFormat(RGBA)
    dark="#201529" if index in (3,6) else c[0]
    table=palette([(0,dark),(32,dark),(185,c[8]),(256,"#FFF9EC")])
    table[0]=0
    if index in (3,6):table[12]=QColor("white").rgba()
    layer=colorize(QImage(str(CACHE/f"{kind}.png")),table)
    p=QPainter(base)
    p.drawImage(0,0,layer)
    p.end()
    # Pixel bounds measured on the supplied 1536x1024 assets, with clear inset.
    return QPixmap.fromImage(base.copy(*[(101,86,566,365),(78,98,600,336),(144,95,512,337)][kind-1]))

@lru_cache(maxsize=8)
def preview(index):
    from shell import THEMES
    _,prefix,colors=THEMES[index]
    c=["#"+v for v in colors.split()]
    light=index in (3,6)
    stops=[(0,c[3] if light else c[0]),(63,c[4] if light else c[2]),
           (130,c[8] if light else c[6]),(187,c[6] if light else c[8]),(256,c[1] if light else "#FFF9EC")]
    photo=QImage(str(source(4))).scaledToWidth(540,SMOOTH)
    scene=colorize(photo, palette(stops)).convertToFormat(RGBA)
    mark=sun(QImage(str(next(ROOT.glob(prefix+"*.jpg")))))
    if index>=4:
        alpha=mark.copy()
        brush=QPainter(mark)
        brush.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
        brush.fillRect(mark.rect(),QColor(c[8]))
        brush.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        brush.drawImage(0,0,alpha)
        brush.end()
    return QPixmap.fromImage(scene),QPixmap.fromImage(mark)

@lru_cache(maxsize=8)
def discord(color):
    path=(ROOT/"assets" if getattr(sys,"frozen",False) else ROOT/"RobloxAccountManager"/"assets")/"discordlogo.png"
    img=QImage(str(path)).scaledToWidth(64,SMOOTH).convertToFormat(RGBA)
    data=img.bits()
    rgb=bytes(QColor(color).getRgb()[:3])
    for i in range(0,len(data),4):
        opacity=max(0,min(255,(data[i]-108)*2))*data[i+3]//255
        data[i:i+4]=rgb+bytes([opacity])
    return QIcon(QPixmap.fromImage(img.copy(11,14,42,36)))

def sign(button,color):
    button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    button.setIcon(discord(color))
    button.setStyleSheet(f"QPushButton{{border:none;background:transparent;color:{color};font:600 13px Oxanium;padding:4px}} QPushButton:hover{{text-decoration:underline}}")
