# SPDX-License-Identifier: GPL-3.0-only
"""Static landscape plus a small, visibility-bound Qt raster overlay."""
from math import sin,cos,pi
from random import Random
from time import monotonic

from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, QUrl
from PySide6.QtGui import (QColor, QDesktopServices, QLinearGradient, QPainter,
                           QPen, QPainterPath, QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QPushButton,
                               QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from solar import emblem
from updates import VERSION


class Signature(QPushButton):
    def paintEvent(self,event):
        p=QPainter(self)
        font=self.font()
        font.setUnderline(self.underMouse() or self.hasFocus())
        p.setFont(font)
        p.setPen(self.ink)
        p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,self.text())
        x=(self.width()+p.fontMetrics().horizontalAdvance(self.text()))//2+7
        self.icon().paint(p,x,(self.height()-18)//2,21,18)
        p.end()

class About(QWidget):
    def __init__(self, owner, artwork, accent, credit):
        super().__init__()
        self.owner = owner
        self.index = owner.palette_id
        self.artwork = artwork
        self.accent = QColor(accent)
        self.light = owner.palette_id in (3,6)
        self.base = QColor(("#090F20", "#09050C", "#060E23", "#EAD5B5","#100D24","#071A1D","#F9DDE9","#211029")[owner.palette_id])
        self.scene = QPixmap()
        self.target = self.offset = QPointF()
        self.trail = []
        self.cursor=self.star=None
        self.elapsed=0.
        self.cover=QTimer(self,interval=900)
        self.cover.timeout.connect(self.sync)
        self.layers = []
        self.stars = self.dust = ()
        self.tick = QTimer(self)
        self.tick.setTimerType(Qt.TimerType.PreciseTimer)
        self.tick.timeout.connect(self.advance)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.version = QLabel("v" + VERSION, self)
        self.version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.credit = Signature("Developed by rÿxeï.", self)
        self.credit.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(credit)))
        self.credit.setToolTip(credit)
        self.legal = QPushButton(owner.tr2("Mentions légales et licences", "Legal notices and licenses"), self)
        self.legal.clicked.connect(self.open_legal)
        fg = "#352314" if self.light else "#FFF9EF"
        dim = "#5B4329" if self.light else "#BCC4D1"
        for widget, size, color in ((self.credit, 17, fg),(self.legal, 12, dim),(self.version, 15, fg)):
            widget.setStyleSheet(f"""
                QLabel,QPushButton {{color:{color};background:transparent;border:none;
                    min-height:0;max-height:48px;padding:0;text-align:center;
                    font-family:'Oxanium';font-size:{size}px;font-weight:600;}}
                QPushButton:hover,QPushButton:focus {{text-decoration:underline;}}
            """)
        for btn in (self.legal,self.credit):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)

        from artwork import discord
        self.credit.ink=QColor(owner.colors[7])
        self.credit.setIcon(discord(owner.colors[7]))

    def covered(self):
        # Conservative: only a fully enclosing, opaque foreground client.
        import win32gui,win32con
        if self.owner.isActiveWindow():return False
        try:
            h=win32gui.GetForegroundWindow()
            if not h or h==int(self.owner.winId()) or win32gui.IsIconic(h):return False
            if win32gui.GetWindowLong(h,win32con.GWL_EXSTYLE)&(win32con.WS_EX_LAYERED|win32con.WS_EX_TRANSPARENT):return False
            # A foreground window can be behind a no-activate/topmost HELBLOX.
            if win32gui.GetWindowLong(int(self.owner.winId()),win32con.GWL_EXSTYLE)&win32con.WS_EX_TOPMOST:
                return False
            x,y=win32gui.ClientToScreen(h,(0,0))
            _,_,w,b=win32gui.GetClientRect(h)
            l,t,r,d=win32gui.GetWindowRect(int(self.owner.winId()))
            return x<=l and y<=t and x+w>=r and y+b>=d
        except (OSError,win32gui.error):return False

    def sync(self):
        visible = self.isVisible() and self.owner.isVisible() and not self.owner.isMinimized()
        enabled=visible and not self.owner.fast and self.owner._animations_on
        if enabled and not self.cover.isActive():self.cover.start()
        if not enabled:self.cover.stop()
        if not enabled or self.covered():
            self.stop_motion()
            self.stars = self.dust = ()
            if visible:self.update()
            return
        if self.tick.isActive():return
        if not self.layers:
            self.scene=QPixmap()
        reduced = self.owner.effects == 1
        self.setMouseTracking(True)
        interval = 67 if reduced else 33
        if self.tick.isActive() and self.tick.interval() == interval:
            return
        rng = Random(42)
        self.stars = tuple((rng.random(),rng.random()*.48,rng.random()*6)
                           for _ in range(14 if reduced else 40))
        self.dust = tuple((rng.random(),rng.random(),rng.uniform(.016,.038))
                          for _ in range(6 if reduced else 20))
        self.last=monotonic()
        self.started=self.last-self.elapsed
        self.tick.start(interval)

    def stop_motion(self):
        if self.tick.isActive():self.elapsed=monotonic()-self.started
        self.tick.stop()
        self.star=self.cursor=None
        self.setMouseTracking(False)
        self.trail.clear()
        self.stars = self.dust = ()
        self.target = self.offset = QPointF()

    def mouseMoveEvent(self,event):
        if self.tick.isActive():
            pos = event.position()
            self.target = pos-QPointF(self.width()/2,self.height()/2)
            if not self.owner.cursor_effect:return
            self.cursor=pos
            if self.star is None:self.star=pos+QPointF(-16,11)

    def leaveEvent(self,event):
        self.star=self.cursor=None
        self.trail.clear()
        self.target = QPointF()

    def advance(self):
        now=monotonic()
        self.last=now
        self.offset += (self.target-self.offset)*.12
        if self.owner.cursor_effect and self.cursor is not None:
            v=self.star-self.cursor
            if v.manhattanLength()>60:self.trail.clear()
            delta=v*.32+QPointF(-16,11)*.68
            length=(delta.x()**2+delta.y()**2)**.5
            if length<1:delta=QPointF(-16,11)
            else:delta*=min(24,max(16,length))/length
            self.star=self.cursor+delta
            self.trail.append((QPointF(self.star),now))
            del self.trail[:-8]
        while self.trail and now-self.trail[0][1]>.27:
            self.trail.pop(0)
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync()

    def hideEvent(self, event):
        self.cover.stop()
        self.stop_motion()
        self.stars = self.dust = ()
        super().hideEvent(event)

    def resizeEvent(self, event):
        if hasattr(self,"picker"):self.picker.move(self.width()-self.picker.width()-10,6)
        super().resizeEvent(event)
        self.scene = QPixmap()
        w,h = self.width(),self.height()
        self.version.setGeometry((w-180)//2,int(.705*h),180,29)
        self.credit.setGeometry((w-260)//2,int(.77*h),260,36)
        if hasattr(self,"caption"):
            self.version.setGeometry(0,int(h*.705),w,32)
            self.caption.setGeometry(0,int(h*.705)+31,w,28)
        self.legal.setGeometry((w-300)//2,h-48,300,32)

    def backdrop(self):
        w,h=self.width(),self.height()
        d=min(self.devicePixelRatioF(),max(1.,(1700000/max(1,w*h))**.5))
        def surface(width,height):
            pix=QPixmap(round(width*d),round(height*d))
            pix.setDevicePixelRatio(d)
            pix.fill(Qt.GlobalColor.transparent)
            return pix
        self.mark=self.artwork()
        self.scene=surface(w,h)
        p=QPainter(self.scene)
        gradient=QLinearGradient(0,0,0,h*.78)
        colors=(("#050B20","#243659","#FFAF55"),("#080510","#480B28","#FF3246"),
                ("#030720","#123882","#61CAFF"),("#C5DDF8","#FFF2DA","#FFC05D"),
                ("#110D28","#552B86","#FF98D9"),("#03171D","#166256","#74FFCA"),
                ("#E7DCFF","#FFE7EE","#EE8AB7"),("#341642","#B63564","#FFAF67"))[self.index]
        for y,c in zip((0,.48,.84),colors):
            gradient.setColorAt(y,QColor(c))
        gradient.setColorAt(1,self.base)
        p.fillRect(self.rect(),gradient)
        if self.index in (4,5,7):
            # Static color layers are rasterized only on resize/theme change.
            for x,y,r,color in ((.22,.21,.38,self.accent),(.75,.29,.45,QColor(colors[2]))):
                bloom=QRadialGradient(w*x,h*y,w*r)
                bloom.setColorAt(0,color)
                bloom.setColorAt(1,Qt.GlobalColor.transparent)
                p.setOpacity(.27)
                p.fillRect(self.rect(),bloom)
        if self.index==5:
            for j in range(180):
                x=w*j/180
                y=h*(.25+.08*sin(j*.048)+.04*sin(j*.12))
                ribbon=QLinearGradient(0,y-h*.20,0,y+h*.06)
                ribbon.setColorAt(0,Qt.GlobalColor.transparent)
                ribbon.setColorAt(.74,self.accent)
                ribbon.setColorAt(1,Qt.GlobalColor.transparent)
                p.setOpacity(.26+.08*sin(j*.67))
                p.fillRect(QRectF(x,y-h*.2,w/180+1,h*.26),ribbon)
        rng=Random(87)
        for _ in range(220):
            p.setOpacity(rng.uniform(.15,.65))
            p.fillRect(rng.randrange(w),rng.randrange(int(h*.5)),1,1,Qt.GlobalColor.white)
        p.end()
        self.layers.clear()
        # Cache faceted ridges once per viewport. Depth changes independently of the sky.
        shades=(("#685066","#2B314D","#131C34","#090F21"),
                ("#9B354E","#581933","#300E24","#100715"),
                ("#496CAF","#233F78","#102251","#060E27"),
                ("#EFBD91","#D89F7B","#B98C76","#EBD6BA"),
                ("#AD70B3","#623B93","#352554","#130F2C"),("#4BAFAD","#215B67","#10343E","#071B20"),
                ("#DA8EAD","#DFA4BF","#EABDD6","#F5DAE7"),("#EB7754","#AE395B","#61224F","#211029"))[self.index]
        for i,color in enumerate(shades):
            top=int(h*.34)
            layer=surface(w+80,h+30-top)
            pen=QPainter(layer)
            pen.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen.translate(40,-top)
            points=[]
            for x in range(-40,w+65,8):
                u=x/w
                y=h*(.62+.076*i-.27*abs(u-.5)+.055*sin(u*15+i*4)+.021*sin(u*38+i)+rng.uniform(-.012,.012))
                points.append(QPointF(x,y))
            ridge=QPainterPath(points[0])
            for pt in points[1:]:
                ridge.lineTo(pt)
            ridge.lineTo(w+60,h+30)
            ridge.lineTo(-40,h+30)
            ridge.closeSubpath()
            g=QLinearGradient(0,h*(.42+.07*i),0,h*(.74+.08*i))
            g.setColorAt(0,QColor(color))
            g.setColorAt(1,self.base)
            pen.fillPath(ridge,g)
            pen.setClipPath(ridge)
            # Irregular rock faces fade into atmospheric haze rather than vertical bands.
            for j in range(1,len(points)-1):
                a,peak,b=points[j-1:j+2]
                if peak.y()>min(a.y(),b.y()):
                    continue
                side=1 if peak.x()<w/2 else -1
                length=h*rng.uniform(.06,.18)
                face=QPainterPath(peak)
                for k in range(1,8):
                    face.lineTo(peak.x()+side*length*(k/11+rng.uniform(-.11,.12)),peak.y()+length*k/7)
                face.lineTo(peak.x()+side*length*1.35,peak.y()+length)
                face.lineTo(peak.x()+side*length*.46,peak.y()+length*.18)
                face.closeSubpath()
                relief=QLinearGradient(peak,peak+QPointF(0,length))
                relief.setColorAt(0,QColor(255,215,160,rng.randint(24,62)))
                relief.setColorAt(1,Qt.GlobalColor.transparent)
                pen.fillPath(face,relief)
            haze=QLinearGradient(0,h*(.45+.075*i),0,h*(.7+.075*i))
            haze.setColorAt(0,Qt.GlobalColor.transparent)
            haze.setColorAt(.65,QColor(255,211,182,32 if i<3 else 10))
            haze.setColorAt(1,Qt.GlobalColor.transparent)
            pen.fillRect(QRectF(-40,0,w+80,h),haze)
            pen.end()
            self.layers.append(layer)
        self.radius=min(w*.38,h*.35)
        r=self.radius
        self.glow=surface(2*r,2*r)
        p=QPainter(self.glow)
        halo=QRadialGradient(r,r,r)
        halo.setColorAt(0,QColor("#FFFADE"))
        halo.setColorAt(.5,self.accent)
        edge=QColor(self.accent)
        edge.setAlpha(0)
        halo.setColorAt(1,edge)
        p.fillRect(QRectF(0,0,2*r,2*r),halo)
        p.end()
        self.side=min(w*.73,h*.615)

    def paintEvent(self,event):
        if self.scene.isNull():
            self.backdrop()
        if not self.tick.isActive():
            if self.layers:
                # Flatten once; static mode does not need the individual planes.
                p=QPainter(self.scene)
                self.paint_details(p)
                p.end()
                self.layers.clear()
                self.glow=self.mark=QPixmap()
            p=QPainter(self)
            p.drawPixmap(0,0,self.scene)
            p.end()
            return
        p=QPainter(self)
        p.drawPixmap(0,0,self.scene)
        self.paint_details(p)
        p.end()

    def paint_details(self,p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        on=self.tick.isActive()
        t=monotonic()-self.started if on else 0
        dx,dy=self.offset.x()/w,self.offset.y()/h
        cx=w*.5
        p.setOpacity(.74+.12*sin(t*.55))
        p.drawPixmap(QPointF(cx-self.radius+dx*18,h*.49-self.radius+6*sin(t*.4)),self.glow)
        p.setOpacity(.65)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.accent.lighter(140))
        p.drawEllipse(QPointF(cx+dx*12,h*.61+5*sin(t*.35)),self.radius*.64,self.radius*.64)
        p.setOpacity(1)
        for i,layer in enumerate(self.layers):
            p.save()
            p.translate(dx*(i+1)*-13,dy*(i+1)*-6+2*sin(t*.32+i))
            p.drawPixmap(-40,int(h*.34),layer)
            p.restore()
        p.setOpacity(.32+.09*sin(t*1.35))
        p.drawPixmap(QPointF(cx-self.radius,h*.34-self.radius),self.glow)
        p.setOpacity(1)
        left=cx-self.side/2+dx*12
        top=h*.33-self.side*.47+dy*10+4*sin(t*1.25)
        emblem(p,QRectF(left,top,self.side,self.side),self.mark,t if on else None)
        if on:
            for x,y,phase in self.stars:
                p.setOpacity(.45+.42*sin(t*1.6+phase))
                p.fillRect(int(w*x),int(h*y),2,2,Qt.GlobalColor.white)
            for x,y,speed in self.dust:
                k=(y+t*speed)%1
                pos=QPointF(w*x+9*sin(4*k),h*(.8-.52*k))
                delta=self.offset+QPointF(cx,h/2)-pos
                if self.trail:
                    pos+=delta*(.55*max(0,1-delta.manhattanLength()/225))
                p.setOpacity(.8*sin(k*3.14159))
                p.setBrush(self.accent)
                if self.index==6:
                    p.save()
                    p.translate(pos.x(),h*.9-pos.y())
                    p.rotate(180*sin(k*7))
                    p.setBrush(QColor("#FFF0FA"))
                    p.drawEllipse(QPointF(),5,2.4)
                    p.restore()
                else:p.drawEllipse(pos,1.7,1.7)
            for index in range(4):
                u=(t+index*1.35+.35)%6.5
                if u>=1.15:
                    continue
                head=QPointF(w*((.94,.39,.78,.26)[index]-.29*u),h*(.02+.22*u+.04*index))
                tail=head+QPointF(w*.15,-h*.115)
                trail=QLinearGradient(tail,head)
                trail.setColorAt(0,Qt.GlobalColor.transparent)
                trail.setColorAt(.85,self.accent)
                trail.setColorAt(1,Qt.GlobalColor.white)
                p.setOpacity(sin(u*3.14159/1.15))
                p.setPen(QPen(trail,2))
                p.drawLine(tail,head)
                p.setBrush(Qt.GlobalColor.white)
                p.drawEllipse(head,1.8,1.8)

            if self.star is not None:
                p.setPen(Qt.PenStyle.NoPen)
                for i,(pos,stamp) in enumerate(reversed(self.trail)):
                    p.setOpacity(max(0,.82-i*.11))
                    p.setBrush(self.accent)
                    p.drawEllipse(pos+QPointF(-2*i,i),2.6-i*.3,2.6-i*.3)
                    p.drawEllipse(pos+QPointF(-3*i,4*sin(i*3+t*5)+i),.85,.85)
                p.setOpacity(1)
                path=QPainterPath()
                for j in range(8):
                    radius=7 if j%2==0 else 2.2
                    point=self.star+QPointF(radius*cos(j*pi/4),radius*sin(j*pi/4))
                    if j:path.lineTo(point)
                    else:path.moveTo(point)
                path.closeSubpath()
                p.setBrush(QColor("white"))
                p.setPen(QPen(self.accent,1.3))
                p.drawPath(path)

    def open_legal(self):
        tr=self.owner.tr2
        dlg=QDialog(self)
        dlg.setWindowTitle("HELBLOX")
        dlg.resize(680,470)
        box=QVBoxLayout(dlg)
        tabs=QTabWidget()
        box.addWidget(tabs)
        credits=tr("HELBLOX par rÿxeï.\nProjet indépendant de Roblox.\nModifications : interface, confidentialité, gestion locale des fenêtres et diagnostic.",
                   "HELBLOX by rÿxeï.\nIndependent of Roblox.\nChanges: interface, privacy, local window management and diagnostics.")
        credits+="\n\nRoblox Account Manager 2.7.5 © Evanovar & contributors\nGPL-3.0 · 90591aa643b1415ff5ffeff4df2f7b9e2a0f2715\nhttps://github.com/evanovar/RobloxAccountManager\n\nOxanium · SIL OFL\nPython · PSF · Qt for Python / PySide6 · LGPLv3"
        credits+=tr("\n\nSources correspondantes : dossier Sources de la distribution. Autres licences : notices/.","\n\nCorresponding source: distribution Sources folder. Other licenses: notices/.")
        overview=QTextBrowser()
        overview.setPlainText(tr("HELBLOX • Mentions légales\n\nLogiciel distribué sous licence GNU GPL v3. Les crédits détaillés et les licences sont disponibles dans les onglets suivants.","HELBLOX • Legal notices\n\nDistributed under the GNU GPL v3. See the following tabs for detailed credits and license terms."))
        tabs.addTab(overview,tr("Présentation","Overview"))
        for label,text in ((tr("Crédits","Credits"),credits),("GPL-3.0",(self.owner.root/"Engine"/"LICENSE").read_text(encoding="utf-8")),("SIL OFL",(self.owner.root/"OFL.txt").read_text(encoding="utf-8"))):
            view=QTextBrowser()
            view.setPlainText(text)
            tabs.addTab(view,label)
        tabs.setCurrentIndex(0)
        close=QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(dlg.reject)
        box.addWidget(close)
        self.stop_motion()
        dlg.exec()
        dlg.deleteLater()
        self.sync()

