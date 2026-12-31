# SPDX-License-Identifier: GPL-3.0-only
"""One pointer owner per gesture; no native list drag or child checkbox click."""
from PySide6.QtCore import Qt,QEvent,QTimer,QSignalBlocker
from PySide6.QtWidgets import QApplication,QAbstractButton,QListWidget,QCheckBox,QFrame
from scenes import Handle

class AccountList(QListWidget):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.mode=None
        self.scroll=QTimer(self,interval=55)
        self.scroll.timeout.connect(self.scroll_step)
        self.marker=QFrame(self.viewport())
        self.marker.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.marker.setStyleSheet("QFrame{border:2px solid "+owner.colors[8]+";border-radius:8px;background:transparent}")
        self.marker.hide()
        self.setVerticalScrollMode(self.ScrollMode.ScrollPerPixel)

    def gesture(self,obj,event):
        kind=event.type()
        vp=self.viewport()
        if self.mode:
            if kind==QEvent.Type.MouseMove:
                self.advance(vp.mapFromGlobal(event.globalPosition().toPoint()))
                return True
            if kind==QEvent.Type.MouseButtonRelease and event.button()==Qt.MouseButton.LeftButton:
                self.advance(vp.mapFromGlobal(event.globalPosition().toPoint()))
                self.finish(True)
                return True
            return False
        if kind not in (QEvent.Type.MouseButtonPress,QEvent.Type.MouseButtonDblClick) or event.button()!=Qt.MouseButton.LeftButton:return False
        if obj is not vp and not vp.isAncestorOf(obj):return False
        if isinstance(obj,QAbstractButton) and type(obj) is not QCheckBox:return False
        point=vp.mapFromGlobal(event.globalPosition().toPoint())
        row=self.indexAt(point).row()
        if row<0:return False
        self.origin=self.point=point
        self.source=self.last=row
        self.visited=set()
        self.moving=False
        self.mode="swap" if isinstance(obj,Handle) else "paint"
        self.value=not self.item(row).isSelected()
        vp.grabMouse()
        if self.mode=="paint":self.paint_rows(row)
        return True

    def reorder(self,ids):
        from PySide6.QtCore import QModelIndex
        root=QModelIndex()
        model=self.model()
        order=[self.item(k).data(Qt.ItemDataRole.UserRole) for k in range(self.count())]
        if sorted(order)!=sorted(ids):return False
        with QSignalBlocker(self):
            for target,uid in enumerate(ids):
                if order[target]==uid:continue
                source=order.index(uid)
                if not model.moveRow(root,source,root,target):return False
                order.insert(target,order.pop(source))
        return True

    def paint_rows(self,row):
        lo,hi=sorted((self.last,row))
        changed=False
        with QSignalBlocker(self):
            for k in range(lo,hi+1):
                item=self.item(k)
                if k in self.visited or item.isHidden():continue
                self.visited.add(k)
                if item.isSelected()!=self.value:
                    item.setSelected(self.value)
                    changed=True
        if changed:self.owner.selected(False)

    def advance(self,point):
        self.point=point
        if not self.moving and (point-self.origin).manhattanLength()<QApplication.startDragDistance():return
        self.moving=True
        vp=self.viewport()
        if point.y()<32 or point.y()>vp.height()-32:
            if not self.scroll.isActive():self.scroll.start()
        else:self.scroll.stop()
        y=max(0,min(vp.height()-1,point.y()))
        for delta in (0,-2,2,-5,5):
            row=self.indexAt(type(point)(vp.width()//2,y+delta)).row()
            if row>=0:break
        if row<0:return
        if self.mode=="paint":
            self.paint_rows(row)
        else:
            vp.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.marker.setGeometry(self.visualItemRect(self.item(row)))
            self.marker.raise_()
            self.marker.show()
        self.last=row

    def scroll_step(self):
        if not self.mode:return
        bar=self.verticalScrollBar()
        bar.setValue(bar.value()+(-26 if self.point.y()<32 else 26))
        self.advance(self.point)

    def finish(self,commit):
        mode,self.mode=self.mode,None
        if not mode:return
        self.scroll.stop()
        self.marker.hide()
        vp=self.viewport()
        vp.unsetCursor()
        vp.releaseMouse()
        if mode=="paint":self.owner.selected()
        elif commit and self.moving and self.source!=self.last and 0<=self.point.x()<vp.width():
            owner=self.owner
            owner.swap(owner.ids[self.source],owner.ids[self.last])

    def hideEvent(self,event):
        self.finish(False)
        super().hideEvent(event)
