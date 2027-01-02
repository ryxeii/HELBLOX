# SPDX-License-Identifier: GPL-3.0-only
from PySide6.QtCore import Qt,QPoint,QRectF
from PySide6.QtWidgets import QMenu,QComboBox,QGraphicsScene,QGraphicsBlurEffect
from PySide6.QtGui import QPainter,QPainterPath,QPixmap,QColor,QIcon,QPen

class Languages(QComboBox):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        pic=QPixmap(44,44)
        pic.fill(Qt.GlobalColor.transparent)
        p=QPainter(pic)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(owner.colors[7]),2.6))
        p.drawEllipse(4,4,36,36)
        p.drawEllipse(14,4,16,36)
        p.drawLine(4,22,40,22)
        p.end()
        self.globe=QIcon(pic)

    def showPopup(self):
        menu=QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        menu.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint)
        c=self.owner.colors
        menu.setStyleSheet("QMenu{background:transparent;padding:5px;border:none;color:"+c[3]+"} QMenu::item{padding:10px 24px;border-radius:8px} QMenu::item:selected{background:"+c[2]+";color:"+c[7]+"}")
        for i in range(2):
            action=menu.addAction(self.globe,self.itemText(i))
            action.setData(i)
        menu.setMinimumWidth(self.width())
        menu.adjustSize()
        pos=self.mapToGlobal(QPoint(0,self.height()+3))
        if pos.y()+menu.height()>self.screen().availableGeometry().bottom():
            pos.setY(pos.y()-self.height()-menu.height()-6)
        # Blur only our own client area; never sample other windows.
        local=self.owner.mapFromGlobal(pos)
        scene=QGraphicsScene(menu)
        item=scene.addPixmap(self.owner.grab().copy(
            int(local.x()*self.devicePixelRatioF()),int(local.y()*self.devicePixelRatioF()),
            round(menu.width()*self.devicePixelRatioF()),round(menu.height()*self.devicePixelRatioF())))
        blur=QGraphicsBlurEffect()
        blur.setBlurRadius(16)
        item.setGraphicsEffect(blur)
        scene.setSceneRect(QRectF(menu.rect()))
        bg=QPixmap(menu.size())
        bg.fill(QColor(c[1]))
        painter=QPainter(bg)
        scene.render(painter)
        painter.end()
        def paint(event):
            painter=QPainter(menu)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            path=QPainterPath()
            path.addRoundedRect(QRectF(menu.rect()).adjusted(1,1,-1,-1),12,12)
            painter.setClipPath(path)
            painter.drawPixmap(0,0,bg)
            tint=QColor(c[1])
            tint.setAlpha(24 if bg.toImage().pixelColor(bg.width()//2,bg.height()//2).lightness()<110 else 170)
            painter.fillPath(path,tint)
            painter.setPen(QColor(c[5]))
            painter.drawPath(path)
            painter.end()
            QMenu.paintEvent(menu,event)
        menu.paintEvent=paint
        chosen=menu.exec(pos)
        if chosen:self.setCurrentIndex(chosen.data())
        menu.deleteLater()
