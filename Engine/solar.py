# SPDX-License-Identifier: GPL-3.0-only
"""Original HELBLOX artwork, separate live illumination and meteor layers."""
from math import sin,pi
from PySide6.QtCore import QPointF,QRectF,Qt
from PySide6.QtGui import QPainterPath,QTransform,QLinearGradient,QRadialGradient,QColor,QPen,QPixmap,QPainter

def emblem(p,area,art,t=None):
    """Clip the original JPEG, including its lettering. No replacement artwork or font."""
    if art.isNull():
        return
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(area.center())
    scale=min(area.width()/554,area.height()/504)
    p.scale(scale,scale)
    p.translate(-673,-322)
    if scale<.55:
        width=max(1,round(scale*554*p.device().devicePixelRatioF()))
        p.drawPixmap(QRectF(396,70,554,504),thumbnail(art,width),QRectF(thumbnail(art,width).rect()))
    else:
        p.setClipPath(mask())
        p.drawPixmap(396,70,art)
    if t is not None:
        p.setClipPath(mask())
        x=(t*133)%1250+40
        sheen=QLinearGradient(x,120,x+122,174)
        sheen.setColorAt(0,Qt.GlobalColor.transparent)
        sheen.setColorAt(.5,QColor(255,255,255,55))
        sheen.setColorAt(1,Qt.GlobalColor.transparent)
        p.fillRect(QRectF(390,70,570,500),sheen)
    p.restore()


from functools import lru_cache

@lru_cache(maxsize=1)
def thumbnail(art,width):
    result=QPixmap(554,504)
    result.fill(Qt.GlobalColor.transparent)
    painter=QPainter(result)
    painter.translate(-396,-70)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipPath(mask())
    painter.drawPixmap(396,70,art)
    painter.end()
    return result.scaledToWidth(width,Qt.TransformationMode.SmoothTransformation)


@lru_cache(maxsize=1)
def sun_mask():
    # Coordinates are in the original 1344 x 756 photographs, not window pixels.
    cut=QPainterPath()
    cut.addEllipse(QPointF(672,299),130,130)
    ray=QPainterPath(QPointF(629,186))
    ray.cubicTo(646,152,671,135,660,84)
    ray.cubicTo(710,112,721,145,715,187)
    ray.closeSubpath()
    for i in range(8):
        cut=cut.united(QTransform().translate(672,299).rotate(45*i).translate(-672,-299).map(ray))
    return cut

@lru_cache(maxsize=1)
def mask():
    cut=QPainterPath(sun_mask())
    for x in (568,711):
        cut.addRect(x,473,27,84)
        cut.addRect(x+27,534,31,24)
    for x in (410,461,498,634):
        cut.addRect(x,473,27,85)
    cut.addRect(437,505,24,21)
    for y in (473,504,534):
        cut.addRect(525,y,34,24)
    for y in (473,512):
        shape=QPainterPath()
        shape.addRoundedRect(QRectF(638,y,64,46),21,21)
        cut=cut.united(shape)
    cut.addEllipse(QPointF(814,516),42,44)
    for start,end in ((853,907),(907,853)):
        diag=QPainterPath(QPointF(start,473))
        for x,y in ((start+30,473),(end+30,558),(end,558)):
            diag.lineTo(x,y)
        diag.closeSubpath()
        cut=cut.united(diag)
    holes=QPainterPath()
    holes.addEllipse(QPointF(813,516),13,19)
    holes.addRoundedRect(QRectF(660,525,15,10),4,4)
    return cut.subtracted(holes).united(sun_mask())


def sky(p,w,h,accent,base,t,stars,art):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(QRectF(0,0,w,h),base)
    glow=QRadialGradient(w/2,h*.42,h*.58)
    glow.setColorAt(0,accent)
    glow.setColorAt(1,Qt.GlobalColor.transparent)
    p.setOpacity(.38 if t is None else .39+.1*sin(t*1.6))
    p.fillRect(QRectF(0,0,w,h),glow)
    if t is not None:
        for i,(x,y) in enumerate(stars):
            p.setOpacity(.52+.43*sin(t*2+i))
            if i%3==0:
                y=(y-t*9)%140
            p.fillRect(QRectF(w*x/198,h*y/140,max(1,h/210),max(1,h/210)),accent if i%3==0 else Qt.GlobalColor.white)
        for i in range(4):
            k=(t*.58+i*1.17)%3.6
            if k>1:
                continue
            head=QPointF(w*((.43+.19*i)-.48*k),h*(.45*k+.06*i))
            tail=head+QPointF(w*.2,-h*.19)
            trail=QLinearGradient(tail,head)
            trail.setColorAt(0,Qt.GlobalColor.transparent)
            trail.setColorAt(.8,accent)
            trail.setColorAt(1,Qt.GlobalColor.white)
            p.setOpacity(sin(pi*k))
            p.setPen(QPen(trail,max(1.3,h/180)))
            p.drawLine(tail,head)
            p.setBrush(accent.lighter(150))
            p.drawEllipse(head,h/120,h/120)
    p.restore()
    emblem(p,QRectF(0,0,w,h),art,t)
