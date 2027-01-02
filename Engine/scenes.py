# SPDX-License-Identifier: GPL-3.0-only
from PySide6.QtCore import Qt,QPointF,QRectF,QSize
from PySide6.QtGui import QPainter,QColor,QPen,QFont,QLinearGradient,QPainterPath,QPolygonF,QCursor
from PySide6.QtWidgets import QWidget,QCheckBox,QLabel,QMenu,QApplication,QPushButton,QSizePolicy
from layout import tiles,monitors
from math import sin,cos,pi

CENTER=Qt.AlignmentFlag.AlignCenter
AA=QPainter.RenderHint.Antialiasing

class Switch(QCheckBox):
    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text())+55,29)

    def hitButton(self,p):
        if getattr(self,"track_only",False):return 0<=p.x()<=40 and abs(p.y()-self.height()/2)<=11
        return self.rect().contains(p)

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(AA)
        c=getattr(self.window(),"colors",["#101020"]*9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c[8 if self.isChecked() else 5]))
        y=self.height()/2
        p.drawRoundedRect(QRectF(1,y-10,38,20),10,10)
        p.setBrush(QColor(c[0] if self.isChecked() else c[3]))
        p.drawEllipse(QPointF(29 if self.isChecked() else 11,y),7,7)
        p.setPen(QColor(c[3]))
        p.drawText(self.rect().adjusted(47,0,0,0),Qt.AlignmentFlag.AlignVCenter,self.text())
        p.end()

class Handle(QLabel):
    def __init__(self,owner,uid):
        super().__init__("⠿")
        self.owner,self.uid=owner,uid
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setStyleSheet("font:22px 'Segoe UI Symbol';padding:5px")

        self.setFixedWidth(32)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

class Board(QWidget):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.cells={}
        self.source=None
        self.setMinimumHeight(210)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    @staticmethod
    def indicator(box):
        return box.topRight()+QPointF(-10,10)

    def at(self,e):
        return next((i for i,r in self.cells.items() if r.contains(e.position())),None)

    def mousePressEvent(self,e):
        self.source=self.at(e)
        if self.source and e.button()==Qt.MouseButton.RightButton:
            o=self.owner
            i=self.source
            self.source=None
            m=QMenu(self)
            m.addAction(o.t("Masquer","Hide"),lambda:o.visibility("hide",[i]))
            m.addAction(o.t("Afficher","Show"),lambda:o.visibility("show",[i]))
            m.addAction(o.t("Exclure","Exclude"),lambda:o.exclude(i,False))
            m.exec(QCursor.pos())
            m.deleteLater()
        self.update()

    def event(self,e):
        from PySide6.QtCore import QEvent
        if e.type()==QEvent.Type.ToolTip:
            from PySide6.QtWidgets import QToolTip
            for i,box in getattr(self,"cells",{}).items():
                if (self.indicator(box)-QPointF(e.pos())).manhattanLength()<=12:
                    QToolTip.showText(e.globalPos(),self.owner.account_state(i)[1],self,QRectF(self.indicator(box)-QPointF(9,9),QSize(18,18)).toAlignedRect())
                    return True
            QToolTip.hideText()
        return super().event(e)

    def mouseReleaseEvent(self,e):
        if self.source:self.owner.swap(self.source,self.at(e))
        self.source=None
        self.update()

    def paintEvent(self,e):
        o=self.owner
        c=o.colors
        p=QPainter(self)
        p.setRenderHint(AA)
        p.fillRect(self.rect(),QColor(c[1]))
        self.cells={}
        ids=[i for i in o.ids if (o.testing or i in o.preview or (not o.preview and not o.bindings)) and i not in o.lib.get("excluded",[])][:100]
        if not ids:
            p.setPen(QColor(c[4]))
            p.drawText(self.rect(),CENTER,o.t("Ajoutez ou incluez des comptes","Add or include accounts"))
            p.end()
            return
        screens=monitors(o.grid_options()["full"])
        k=o.grid_options()["monitor"]
        if 0<=k<len(screens):screens=[screens[k]]
        from layout import plan
        cells=plan(screens,ids,(1,1))
        left=min(r[0] for r in screens)
        top=min(r[1] for r in screens)
        w=max(r[2] for r in screens)-left
        h=max(r[3] for r in screens)-top
        scale=min((self.width()-16)/w,(self.height()-16)/h)
        for i,(x,y,r,b) in cells.items():
            box=QRectF((x-left-w/2)*scale+self.width()/2,(y-top-h/2)*scale+self.height()/2,(r-x)*scale,(b-y)*scale).adjusted(2,2,-2,-2)
            self.cells[i]=box
            p.setPen(QPen(QColor(c[8]),2 if self.source==i else 1))
            p.setBrush(QColor(c[6 if self.source==i else 2]))
            p.drawRoundedRect(box,7,7)
            p.setPen(QColor(c[3]))
            font=QFont("Oxanium")
            font.setPixelSize(max(10,min(32,int(box.height()*.35))))
            p.setFont(font)
            p.drawText(box,CENTER,str(o.ids.index(i)+1))
            if box.height()>54 and box.width()>85:
                pix=o.avatar(i,24)
                if not pix.isNull():p.drawPixmap(int(box.x()+6),int(box.y()+6),24,24,pix)
                font.setPixelSize(12)
                p.setFont(font)
                p.drawText(box.adjusted(3,0,-3,-5),Qt.AlignmentFlag.AlignBottom|Qt.AlignmentFlag.AlignHCenter,o.names[i])
            p.setPen(Qt.PenStyle.NoPen)
            code,_=o.account_state(i)
            p.setBrush(QColor({"active":"#35C76B","inactive":"#EF4444"}.get(code,"#F59E0B")))
            p.drawEllipse(self.indicator(box),4,4)
        p.end()

class Scene(QPushButton):
    """Resolution-independent illustrations for steps, profiles and theme samples."""
    def __init__(self,owner,kind,title,action,index=None,subtitle=""):
        super().__init__()
        self.o,self.kind,self.title,self.index,self.sub=owner,kind,title,index,subtitle
        self.setAccessibleName(title)
        self.clicked.connect(lambda:action())
        self.setMinimumSize(145 if index is not None else 125,154 if index is not None else 142)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def minimumSizeHint(self):
        return QSize(135,162 if self.index is not None else 142)

    def sizeHint(self):
        return QSize(185,162 if self.index is not None else 175)

    def animate(self,active):self.update()

    def paintEvent(self,e):
        from shell import THEMES
        p=QPainter(self)
        p.setRenderHint(AA)
        c=[QColor("#"+v) for v in THEMES[self.index if self.index is not None else self.o.palette_id][2].split()]
        w,h=self.width(),self.height()
        hot=self.underMouse() or self.isChecked() or self.index==self.o.palette_id
        grad=QLinearGradient(0,0,w,h)
        grad.setColorAt(0,c[6 if hot else 2])
        grad.setColorAt(1,c[1])
        p.setBrush(grad)
        p.setPen(QPen(c[-1] if hot else c[5],1.6))
        p.drawRoundedRect(QRectF(2,2,w-4,h-4),15,15)
        if self.index is not None or self.kind in (1,2,3):
            from artwork import illustration,preview
            sample=self.index is not None
            if sample:pix,mark=preview(self.index)
            else:pix=illustration(self.kind,self.o.palette_id)
            if sample:
                edge=QRectF(2,2,w-4,h-4)
                clip=QPainterPath()
                clip.addRoundedRect(edge,15,15)
                p.save()
                p.setClipPath(clip)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                scale=max(edge.width()/pix.width(),edge.height()/pix.height())
                dst=QRectF(0,0,pix.width()*scale,pix.height()*scale)
                dst.moveCenter(edge.center())
                p.drawPixmap(dst,pix,QRectF(pix.rect()))
                diameter=min(h*.54,w*.64)
                p.drawPixmap(QRectF((w-diameter)/2,h*.425-diameter/2,diameter,diameter),mark,QRectF(mark.rect()))
                shade=QLinearGradient(0,h*.62,0,h)
                shade.setColorAt(0,QColor(4,8,17,0))
                shade.setColorAt(.74,QColor(4,8,17,186))
                shade.setColorAt(1,QColor(4,8,17,213))
                p.fillRect(edge,shade)
                p.restore()
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(edge,15,15)
            area=QRectF(8,18,w-16,h-68)
            factor=min(area.width()/pix.width(),area.height()/pix.height())
            if not sample:factor*=(.92,.98,.92)[self.kind-1]
            rect=QRectF(0,0,pix.width()*factor,pix.height()*factor)
            rect.moveCenter(area.center()+QPointF(0,2 if self.isDown() else 0))
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            if not sample:p.drawPixmap(rect,pix,QRectF(pix.rect()))
            if sample and self.index==self.o.palette_id:
                p.setPen(QPen(QColor("white"),1.5))
                p.setBrush(QColor("#182338"))
                p.drawEllipse(QPointF(w-20,20),10,10)
                p.setPen(QPen(QColor("white"),2))
                p.drawLine(w-25,20,w-21,24)
                p.drawLine(w-21,24,w-15,16)
        p.save()
        p.translate(w/2,h*.39+(2 if self.isDown() else 0))
        scale=min(w/170,(h-44)/102)
        p.scale(scale,scale)
        a=c[8]
        if 4<=self.kind<=7:a=QColor(["#F17967","#65C78F","#58BFE3","#B286F1"][self.kind-4])
        if self.kind>=4:
            for k in range(24):
                angle=pi*(.8+1.4*k/23)
                p.setPen(QPen(a if k<6*(self.kind-3) else c[5],4))
                p.drawLine(QPointF(30*cos(angle),30*sin(angle)),QPointF(39*cos(angle),39*sin(angle)))
            p.setPen(QPen(a,4))
            p.drawLine(QPointF(),QPointF(25*cos(angle-(7-self.kind)*.9),25*sin(angle-(7-self.kind)*.9)))
        p.restore()
        font=QFont("Oxanium")
        font.setPixelSize(14 if self.index is not None else min(18,max(13,w//15)))
        font.setBold(True)
        p.setFont(font)
        while font.pixelSize()>11 and p.fontMetrics().horizontalAdvance(self.title)>w-16:
            font.setPixelSize(font.pixelSize()-1)
            p.setFont(font)
        p.setPen(QColor("white") if self.index is not None else c[3])
        p.drawText(QRectF(5,h-(57 if self.sub else 46),w-10,42),CENTER|Qt.TextFlag.TextWordWrap,self.title)
        if self.sub:
            font.setPixelSize(12)
            p.setFont(font)
            p.setPen(c[7])
            p.drawText(QRectF(4,h-25,w-8,20),CENTER,self.sub)
        if self.kind in (1,2,3):
            p.setPen(c[7])
            p.drawText(14,26,f"0{self.kind}")
        p.end()
