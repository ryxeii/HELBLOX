# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import os,sys,threading,traceback
from time import monotonic,time
from ctypes import wintypes
from startup import RESTORE
from catalog import PICKS,covers
from sessions import confirmed_windows,Sessions,Drain,state,GameEvidence
from layout import live_players
from functools import partial
from uuid import uuid4

from PySide6.QtCore import Qt, QTimer, QByteArray, Signal, QEvent, QRect, QSize
from PySide6.QtGui import QIcon, QPixmap, QColor, QShortcut, QKeySequence, QAction, QCursor
from PySide6.QtWidgets import (QApplication,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,
    QScrollArea,QPushButton,QLabel,QLineEdit,QComboBox,QCheckBox,QMenu,QMessageBox,
    QDialog,QDialogButtonBox,QFormLayout,QSpinBox,QListWidget,QListWidgetItem,QAbstractItemView,
    QToolButton,QGraphicsDropShadowEffect)
from shell import Helblox,THEMES,CREDIT,button,image,account_actions,prefs
from layout import inventory,devices,monitors,normal,same
from features import auto_rejoin as ar
from vault import protect,reveal
from scenes import Scene,Board,Switch
import graphics

WATCHED=frozenset((QEvent.Type.Show,QEvent.Type.Paint,QEvent.Type.MouseButtonPress,
                   QEvent.Type.MouseButtonDblClick,QEvent.Type.MouseMove,QEvent.Type.MouseButtonRelease,
                   QEvent.Type.KeyPress))

def row(box,*widgets):
    line=QHBoxLayout()
    line.setSpacing(9)
    for w in widgets:
        if w is None: line.addStretch()
        else: line.addWidget(w)
    box.addLayout(line)
    return line

def selector(labels,index,change):
    return pick(labels,index,change)

def paint_choice(widget,colors):
    from PySide6.QtGui import QPainter,QPen
    from PySide6.QtCore import QPointF
    p=QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    active=widget.hasFocus() or widget.underMouse()
    if not widget.isEnabled():p.setOpacity(.52)
    p.setPen(QColor(colors[7 if active else 3]))
    rect=widget.rect().adjusted(7,0,-24,0)
    icon=widget.itemIcon(widget.currentIndex())
    if not icon.isNull():
        size=min(28,widget.height()-4)
        icon.paint(p,rect.left(),(widget.height()-size)//2,size,size)
        rect.setLeft(rect.left()+size+6)
    label=p.fontMetrics().elidedText(widget.currentText(),Qt.TextElideMode.ElideRight,rect.width())
    p.drawText(rect,Qt.AlignmentFlag.AlignVCenter,label)
    x=min(widget.width()-14,rect.left()+p.fontMetrics().horizontalAdvance(label)+12)
    y=widget.height()/2
    p.setPen(QPen(QColor(colors[8 if active else 4]),1.7,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(x-4,y-2),QPointF(x,y+2))
    p.drawLine(QPointF(x,y+2),QPointF(x+4,y-2))
    if widget.hasFocus():p.drawLine(7,widget.height()-2,x+4,widget.height()-2)
    p.end()

def pick(labels,index,change):
    widget=QComboBox()
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.setMinimumHeight(34)
    widget.addItems(labels)
    widget.setCurrentIndex(index)
    widget.currentIndexChanged.connect(change)
    return widget

def toggle(text,value,change):
    widget=Switch(text)
    widget.setChecked(bool(value))
    widget.toggled.connect(change)
    return widget

class InclusionMenu(QMenu):
    """Keep the live checklist open while the user changes multiple rows."""
    def mouseReleaseEvent(self,event):
        action=self.actionAt(event.pos())
        if event.button()==Qt.MouseButton.LeftButton and action and action.isCheckable():
            action.trigger()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Space and self.activeAction():
            self.activeAction().trigger()
            return
        super().keyPressEvent(event)


class Members(QListWidget):
    def __init__(self):
        super().__init__()
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.last=None
        self.scroll=QTimer(self,interval=55)
        self.scroll.timeout.connect(self.extend)

    def mousePressEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton:return
        item=self.itemAt(e.pos())
        if not item:return
        self.value=Qt.CheckState.Unchecked if item.checkState()==Qt.CheckState.Checked else Qt.CheckState.Checked
        self.visited=set()
        self.last=self.row(item)
        self.paint_to(self.last)
        self.scroll.start()

    def paint_to(self,row):
        for k in range(min(row,self.last),max(row,self.last)+1):
            if k not in self.visited:
                self.visited.add(k)
                self.item(k).setCheckState(self.value)
        self.last=row

    def extend(self):
        if not QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            self.finish()
            return
        pos=self.viewport().mapFromGlobal(QCursor.pos())
        bar=self.verticalScrollBar()
        if pos.y()<0:bar.setValue(bar.value()-bar.singleStep())
        elif pos.y()>=self.viewport().height():bar.setValue(bar.value()+bar.singleStep())
        self.follow(pos.y())

    def follow(self,y):
        if self.last is None:return
        y=max(0,min(self.viewport().height()-1,y))
        item=self.itemAt(5,y)
        self.paint_to(self.row(item) if item else self.count()-1)

    def mouseMoveEvent(self,e):
        if e.buttons() & Qt.MouseButton.LeftButton:self.follow(e.pos().y())

    def mouseDoubleClickEvent(self,e):
        self.mousePressEvent(e)

    def finish(self):
        self.scroll.stop()
        self.last=None

    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            self.follow(e.pos().y())
            self.finish()


class Studio(Helblox):
    pages=dict(Home="Accueil", Accounts="Comptes", Games="Jeux", Optimizer="Optimisation",
               MultiView="MultiView",Settings="Paramètres",About="À propos")
    worker_event=Signal(object,str,str)
    intervention=Signal(str)
    challenge=Signal(str)
    done=Signal(str,bool,int)
    metadata=Signal(str,str,bytes)

    def __init__(self,*args,**kw):
        self.cursor_effect=prefs.get("hb_cursor",True)
        self.lib=prefs.get("hb_library",{})
        self.owned={}
        self.restored_once=False
        self.resume_guard=False
        self.drag_origin=None
        self.bindings={}
        self.preview=set()
        self.paused_accounts=set(self.lib.get("human_check",[]))
        self.acknowledged=set()
        self.revealed=set()
        self.evidence=GameEvidence()
        self.connection={}
        self.grid_ready=set()
        self.sessions=Sessions()
        self.seen=set()
        self.retrying=set()
        self.unknown=set()
        self.sent={}
        self.cancel=threading.Event()
        self.avatar_cache={}
        self.stopping=False
        self.names={}
        self.undo=None
        self.busy=set()
        self.batch_total=0
        self.progress_done=0
        self.failures=0
        self.batch_cancelled=False
        self.loading=set()
        self.focus_target=None
        self.current=""
        self.search=""
        self.ready=False
        self.work={}
        self.waiting=set()
        self.artwork={}
        self.cover_buttons={}
        self.game_labels={}
        self.t=self.tr2
        super().__init__(*args,**kw)
        self.placement.guard=self.verified
        self.placement.by_uid=True
        self.ready=True
        from identity import install
        install(self,self.official_icon)
        if not self.testing:
            from startup import register,record
            register(self)
            record("ready")
        self.done.connect(self.completed)
        self.worker_event.connect(self.accept_worker_status)
        self.challenge.connect(self.flag_name)
        self.alert_dot=QLabel(self.nav["Accounts"])
        self.alert_dot.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.alert_dot.setFixedSize(10,10)
        alerts=QHBoxLayout(self.nav["Accounts"])
        alerts.setContentsMargins(0,0,12,0)
        alerts.addStretch()
        alerts.addWidget(self.alert_dot)
        self.alert_dot.hide()
        self.intervention.connect(lambda name:QMessageBox.warning(self,"HELBLOX",name+self.t(
            " : vérifiez la connexion dans le navigateur avant de relancer.",
            ": check sign-in in your browser before launching again.")))
        self.metadata.connect(self.received)
        self.geo_timer=QTimer(self,singleShot=True,interval=350)
        self.geo_timer.timeout.connect(self.save_geo)
        saved=prefs.get("hb_geometry","")
        normal=prefs.get("hb_normal_rect",None)
        if isinstance(normal,list) and len(normal)==4 and all(type(v)==int and abs(v)<100000 for v in normal) and min(normal[2:])>0:
            self.setGeometry(QRect(*normal))
            self.recenter()
            if prefs.get("hb_maximized",False):self.setWindowState(Qt.WindowState.WindowMaximized)
        elif saved:
            self.restoreGeometry(QByteArray.fromHex(saved.encode()))
        elif prefs.get("main_window_size"):
            self.resize(*prefs.get("main_window_size"))
        self.recenter()
        QApplication.instance().screenRemoved.connect(lambda *_:QTimer.singleShot(100,self.recenter))
        QApplication.instance().installEventFilter(self)
        self.notice=QLabel(self,objectName="toast")
        self.notice.hide()
        self.timeout=QTimer(self,singleShot=True,interval=3300)
        self.timeout.timeout.connect(self.notice.hide)
        self.scan=QTimer(self,interval=2500)
        self.scan.timeout.connect(self.track)
        from update_panel import Updater
        self.updater=Updater(self)
        self.pulse=QTimer(self,interval=55)
        self.pulse.timeout.connect(self.glow)
        self.reload()
        if not self.testing:
            QTimer.singleShot(300,self,self.prepare_accounts)
            self.scan.start()
            self.reporting=QTimer(self,interval=30000)
            self.reporting.timeout.connect(self.report_local)
            self.reporting.start()
            QTimer.singleShot(1000,self.report_local)

    def report_local(self):
        import report,psutil
        try:
            active=inventory()
            visible=sum(1 for k,(_,shown) in active.items() if k[2] and shown)
            self.peak=max(self.peak,visible)
            rss=sum(proc.memory_info().rss for proc,_ in active.values())
            report.snapshot(self.data_dir,profiles=len(self.names),visible=visible,peak=self.peak,
                monitors=sum(w.is_alive() for w in self._ar_workers.values()),working_mib=round(rss/1048576,1),
                cpu=None,theme=self.palette_id,fast=int(self.fast))
        except (OSError,ValueError,psutil.Error):pass

    def recenter(self):
        if self.isMaximized():return
        if not any(s.availableGeometry().intersected(self.frameGeometry()).width()>=240 and
                   s.availableGeometry().contains(self.frameGeometry().topLeft()) for s in QApplication.screens()):
            area=QApplication.primaryScreen().availableGeometry()
            self.resize(self.size().boundedTo(area.size()))
            self.move(area.center()-self.rect().center())

    def _show_from_tray(self):
        maximized=getattr(self,"_tray_restore_maximized",False) or self.isMaximized()
        if maximized:self.showMaximized()
        else:self.showNormal()
        self._tray_restore_maximized=False
        self._restore_detached_pages_from_tray()
        self.raise_()
        self.activateWindow()

    def restore_existing(self):
        if not self.isVisible() or self.isMinimized():
            self._show_from_tray()
        self.recenter()
        target=QApplication.activeModalWidget() or self
        target.raise_()
        target.activateWindow()

    def closeEvent(self,event):
        tray=bool(self._tray_icon and self._tray_icon.isVisible() and prefs.get("hide_to_system_tray",False))
        if not tray:self._tray_exit_requested=True
        super().closeEvent(event)
        if event.isAccepted():
            self.cancel.set()
            self.epoch+=1
            self.launch_paused=True
            QTimer.singleShot(0,QApplication.quit)

    def _save_window_size(self):
        # Do not let the inherited timer persist maximized dimensions.
        if hasattr(self,"_window_size_save_timer"):self._window_size_save_timer.stop()

    def save_geo(self):
        if self.isMinimized() or self.testing or (self.isFullScreen() and not self.isMaximized()):return
        rect=self.normalGeometry() if self.isMaximized() else self.geometry()
        if self.isMaximized() and prefs.get("hb_maximized",False) and prefs.get("hb_normal_rect"):
            return  # Qt may report the entire screen as normalGeometry during restore.
        if rect.isValid():
            for key,value in (("hb_normal_rect",list(rect.getRect())),("hb_maximized",self.isMaximized())):
                if prefs.get(key,None)!=value:prefs.save(key,value)

    def eventFilter(self,obj,e):
        kind=e.type()
        if obj is not self and kind not in WATCHED:return False
        if kind==QEvent.Type.MouseMove and self.current!="Accounts":return False
        if self.ready:
            if e.type()==QEvent.Type.Paint and isinstance(obj,QComboBox) and not obj.isEditable() and hasattr(self,"colors"):
                paint_choice(obj,self.colors)
                return True
            if e.type()==QEvent.Type.Show and isinstance(obj,QDialog) and obj.window()!=self:
                self.style_dialog(obj)
            if e.type()==QEvent.Type.MouseButtonPress and self.focus_target:
                self.pulse.stop()
                self.focus_target.setGraphicsEffect(None)
                self.focus_target=None
            if obj is self and e.type() in (QEvent.Type.Move,QEvent.Type.Resize,QEvent.Type.WindowStateChange):
                self.geo_timer.start()
            if obj is self and e.type()==QEvent.Type.Close:
                self.save_geo()
        if (self.ready and self.current=="Accounts" and "Accounts" in self.custom
                and e.type() in (QEvent.Type.MouseButtonPress,QEvent.Type.MouseButtonDblClick,QEvent.Type.MouseMove,QEvent.Type.MouseButtonRelease)
                and isinstance(obj,QWidget) and hasattr(self,"list") and self.list.gesture(obj,e)):
            return True
        return super().eventFilter(obj,e) if kind==QEvent.Type.KeyPress else False

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and self.title_strip.geometry().contains(event.position().toPoint()):
            point=event.globalPosition().toPoint()
            self.drag_origin=(point,event.position().x()/max(1,self.width()),round(event.position().y()))
            event.accept()
        else:event.ignore()

    def mouseMoveEvent(self,event):
        if not self.drag_origin or not event.buttons() & Qt.MouseButton.LeftButton:return
        point=event.globalPosition().toPoint()
        start,fraction,offset=self.drag_origin
        if (point-start).manhattanLength()<QApplication.startDragDistance():return
        self.drag_origin=None
        if self.isMaximized():
            normal=self.normalGeometry()
            saved=prefs.get("hb_normal_rect")
            if isinstance(saved,list) and len(saved)==4 and all(type(v)==int for v in saved):
                normal=QRect(*saved)
            screen=QApplication.screenAt(point) or self.screen()
            bounds=screen.availableGeometry()
            size=normal.size().boundedTo(bounds.size()).expandedTo(self.minimumSize())
            x=point.x()-round(size.width()*fraction)
            y=max(bounds.top(),point.y()-offset)
            self.setUpdatesEnabled(False)
            try:
                self.showNormal()
                self.setGeometry(x,y,size.width(),size.height())
            finally:self.setUpdatesEnabled(True)
        self.windowHandle().startSystemMove()
        event.accept()

    def mouseReleaseEvent(self,event):
        self.drag_origin=None
        event.accept()

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and event.position().y()<self.title_strip.height():
            self.drag_origin=None
            self.showNormal() if self.isMaximized() else self.showMaximized()
        else:event.ignore()

    def nativeEvent(self,kind,message):
        m=wintypes.MSG.from_address(int(message))
        if RESTORE and m.message==RESTORE:
            QTimer.singleShot(0,self.restore_existing)
            return True,1
        if not self.isMaximized() and kind==b"windows_generic_MSG":
            if m.message==0x84:
                p=self.mapFromGlobal(QCursor.pos())
                x,y=p.x(),p.y()
                a=0 if x<7 else 2 if x>=self.width()-7 else 1
                b=0 if y<7 else 2 if y>=self.height()-7 else 1
                hit=((13,12,14),(10,0,11),(16,15,17))[b][a]
                if hit:return True,hit
        return super().nativeEvent(kind,message)

    def _restore_multi_roblox(self):
        if not self.testing and not account_actions.is_roblox_running() and not account_actions.is_multi_roblox_running():
            self._finish_start_multi_roblox()

    def _enable_system_tray(self):
        result=super()._enable_system_tray()
        if result:self.tray_menu()
        return result

    def tray_menu(self):
        menu=self._tray_menu
        if not menu:return
        menu.clear()
        self.mode_choices.clear()
        menu.addAction(self.t("Ouvrir HELBLOX","Open HELBLOX"),self._show_from_tray)
        action=menu.addAction(self.t("Mode Performance","Performance Mode"))
        action.setCheckable(True)
        action.setChecked(self.fast)
        action.triggered.connect(self.performance)
        self.mode_choices.append((True,action))
        menu.addAction(self.t("Quitter HELBLOX","Exit HELBLOX"),self._exit_from_tray)

    def performance(self,value):
        self.set_mode(value)
        if self.current=="Settings":self.reload()

    def cadence(self,*_):
        if not hasattr(self,"timer"): return
        active=self.isVisible() and not self.isMinimized() and self._animations_on
        self.logo.animate(active and self.current not in ("Home","About"), self.effects==1)
        if "About" in self.custom:self.custom["About"].sync()
        if self.current=="Home" and getattr(self,"hero",None):self.hero.sync()


    def changeEvent(self,e):
        super().changeEvent(e)
        if self.ready and e.type() in (QEvent.Type.ActivationChange,QEvent.Type.WindowStateChange):
            QTimer.singleShot(0,self.cadence)

    def reload(self):
        if not self.ready:return
        self.sync_names()
        name=self.current or "Home"
        visual=(self.palette_id,self.language.english,self.fast,self.effects,self.cursor_effect)
        keep=visual==getattr(self,"visual",None)
        self.visual=visual
        for key,page in list(self.custom.items()):
            if keep and key in ("Home","About") and key!=name:continue
            del self.custom[key]
            if key=="Home":self.hero=None
            self._page_stack.removeWidget(page)
            page.deleteLater()
        self.cover_buttons.clear()
        self.game_labels.clear()
        self.go(name)

    def prepare_accounts(self):
        if self.current=="Home" and "Accounts" not in self.custom and self.ids:
            self.build_page("Accounts")

    def go(self,name):
        if not self.ready:return
        if self.focus_target:
            self.pulse.stop()
            self.focus_target.setGraphicsEffect(None)
            self.focus_target=None
        self.current=name
        for key,b in self.nav.items():
            title=self.t(self.pages[key],key)
            if b.text()!=title:b.setText(title)
        self.nav[name].setChecked(True)
        self.stop_button.setText(self.t("■   Tout arrêter","■   Stop All"))
        self.update_stop()
        if name in self.custom:
            if name=="Accounts" and not self.artwork:self.fetch_games()
            self._page_stack.setCurrentWidget(self.custom[name])
            if name=="Accounts":self.update_status()
            elif name=="MultiView":self.board.update()
            elif name=="Settings":self.updater.refresh()
            self.cadence()
            return
        if name in ("Games","Accounts"):self.fetch_games()
        if name=="About":
            super().go(name)
            self.custom[name].legal.hide()
            return
        self.build_page(name)
        self._page_stack.setCurrentWidget(self.custom[name])
        self.cadence()

    def build_page(self,name):
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        page=QWidget()
        self.custom[name]=scroll
        box=QVBoxLayout(page)
        box.setContentsMargins(23,16,23,22)
        box.setSpacing(12)
        if name!="Home":box.addWidget(self.heading(self.t(self.pages[name],name)))
        getattr(self,"view_"+name)(box)
        from PySide6.QtWidgets import QLayout
        box.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        scroll.setWidget(page)
        self._page_stack.addWidget(scroll)

    def set_theme(self,index,save=True):
        super().set_theme(index,save)
        self.colors=["#"+c for c in THEMES[index][2].split()]
        bg,panel,field,fg,muted,line,sel,note,accent=self.colors
        self.centralWidget().setStyleSheet(self.centralWidget().styleSheet()+f"""
        QFrame#surface,QListWidget,QLineEdit,QComboBox,QSpinBox {{
            background:{panel};color:{fg};border:1px solid {line};border-radius:10px;padding:7px;}}
        QPushButton {{background:{field};border:1px solid {line};border-radius:8px;
            padding:8px 11px;color:{fg};font:600 13px 'Segoe UI';}}
        QPushButton:hover,QLineEdit:focus,QComboBox:focus {{border-color:{accent};color:{note};}}
        QPushButton:pressed,QPushButton:checked {{background:{sel};color:{note};}}
        QPushButton#selector {{background:transparent;color:{note};border:1px solid transparent;padding:5px;font-weight:600;}}
        QPushButton#selector:hover,QPushButton#selector:focus {{border:1px solid {accent};background:{sel};}}
        QPushButton#stopAll {{background:#B31E35;color:white;border:1px solid #D94655;font-weight:700;}}
        QPushButton#stopAll:hover {{background:#CE3045;}}
        QPushButton#stopAll:disabled {{background:{field};color:{muted};border:1px solid {line};}}
        QPushButton#main {{background:{accent};color:{bg};font-weight:700;}}
        QLabel#toast {{background:{sel};border:1px solid {accent};border-radius:10px;padding:14px;color:{fg};}}
        QLabel#muted {{color:{muted};font-size:13px;}}
        QListWidget::item {{border-radius:8px;padding:4px;}}
        QListWidget::item:selected {{background:{sel};}}
        QListWidget::item:hover {{border:1px solid {line};}}
        """)
        from artwork import sign
        sign(self.signature,note)
        if self.ready:self.reload()

    def primary(self,title,fn):
        b=button(title,fn)
        b.setObjectName("main")
        return b

    def toast(self,text):
        self.notice.setText(text)
        self.notice.adjustSize()
        self.notice.move(max(8,self.width()-self.notice.width()-26),self.height()-self.notice.height()-26)
        if self._animations_on and self.isVisible():
            from PySide6.QtCore import QPropertyAnimation,QPoint
            if not hasattr(self,"slide"):
                self.slide=QPropertyAnimation(self.notice,b"pos",self)
                self.slide.setDuration(155)
            self.slide.stop()
            self.slide.setStartValue(self.notice.pos()+QPoint(0,12))
            self.slide.setEndValue(self.notice.pos())
            self.slide.start()
        self.notice.raise_()
        self.notice.show()
        self.timeout.start()

    def save(self,**changes):
        self.lib.update(changes)
        prefs.save("hb_library",self.lib)

    def sync_names(self):
        names={}
        for name,data in self.manager.accounts.items():
            uid=str(data.get("user_id") or "")
            if not uid or uid=="0":
                uid=self.lib.setdefault("legacy",{}).setdefault(name,uuid4().hex)
            names.setdefault(uid,name)
        self.names=names
        order=self.lib.setdefault("order",[])
        for uid in names:
            if uid not in order:order.append(uid)
        if not hasattr(self,"ids"):self.ids=[]
        self.ids[:]=[i for i in order if i in names]
        self.groups=self.lib.setdefault("groups",{})
        self.games=self.lib.setdefault("games",{})
        self.auto=self.lib.setdefault("auto",{})
        if not self.lib.get("imported108"):
            for uid,name in names.items():
                cfg=self._ar_configs.get(name,{})
                pid=str(cfg.get("place_id",""))
                if not pid.isdecimal() or cfg.get("join_mode")=="user":continue
                private=cfg.get("private_server","")
                token=protect(private) if private else ""
                existing=next((g for g in self.games.values() if g["place"]==pid and reveal(g["server"])==private),None)
                if existing:existing["accounts"].append(uid)
                else:self.games[uuid4().hex]=dict(place=pid,name=pid,star=True,server=token,
                    servers=[token] if token else [],accounts=[uid],groups=[])
                self.auto.setdefault(uid,bool(cfg.get("enabled",False)))
            if self.games:self.lib.setdefault("individual",True)
            self.lib["imported108"]=True
        for uid,name in names.items():
            self.auto.setdefault(uid,False)
        self.save()
        self.rank()

    def rank(self):
        self.placement.slots={i:k for k,i in enumerate(self.ids)}

    def _on_add_done_main(self,result):
        if result:self._refresh_account_list()
        else:super()._on_add_done_main(result)

    def _refresh_account_list(self):
        super()._refresh_account_list()
        if self.ready:
            old=set(self.names)
            self.sync_names()
            if old!=set(self.names):
                self.reload()
                if len(old)<len(self.names):self.toast(self.t("Compte ajouté","Account added"))

    def _on_avatar_ready(self,username,img_bytes):
        super()._on_avatar_ready(username,img_bytes)
        self.avatar_cache.pop(username,None)
        if self.ready and "Accounts" in self.custom and hasattr(self,"avatar_rows") and username in self.avatar_rows:
            uid=next((i for i,n in self.names.items() if n==username),None)
            if uid:self.avatar_rows[username].setPixmap(self.avatar(uid,38))
        if self.ready and self.current=="MultiView":self.board.update()

    def avatar(self,uid,edge=28):
        from features import avatars
        name=self.names[uid]
        pix=self.avatar_cache.get(name)
        if pix is None:
            raw=avatars.load_cached_bytes(uid,allow_stale=True) if not self.testing else None
            if not raw:return QPixmap()
            pix=self._make_circular_pixmap(raw,128)
            if len(self.avatar_cache)>=100:self.avatar_cache.pop(next(iter(self.avatar_cache)))
            self.avatar_cache[name]=pix
        dpr=self.devicePixelRatioF()
        result=pix.scaledToWidth(round(edge*dpr),Qt.TransformationMode.SmoothTransformation)
        result.setDevicePixelRatio(dpr)
        return result

    def view_Accounts(self,box):
        t=self.t
        self.add=self.primary(t("+  Ajouter un compte","+  Add Account"),self._on_add_account_browser)
        query=QLineEdit(self.search)
        query.setPlaceholderText(t("Rechercher un pseudo…","Search accounts…"))
        query.textChanged.connect(self.filter_names)
        self.select_button=button("",self.select_all)
        self.selection_count=QLabel(objectName="muted")
        row(box,query,self.select_button,self.selection_count,self.add)
        keys=["",*self.groups]
        group=self.lib.get("group","")
        if group not in keys:group=""
        combo=pick([t("Tous les comptes","All Accounts")]+[g["icon"]+"  "+g["name"] for g in self.groups.values()],keys.index(group),lambda k:self.group(keys[k]))
        for k,g in enumerate(self.groups.values(),1):combo.setItemData(k,QColor(g["color"]),Qt.ItemDataRole.ForegroundRole)
        line=row(box,combo,button("+",lambda:self.edit_group("")))
        if group:line.addWidget(button("•••",lambda:self.edit_group(group)))
        self.reveal_button=button(t("Afficher tout","Show all"),lambda:self.visibility("show",self.ids))
        self.reveal_button.setToolTip(t("Afficher les fenêtres gérées sans modifier les préférences","Show managed windows without changing preferences"))
        line.addWidget(self.reveal_button)
        line.addStretch()
        line.addWidget(QLabel("Auto Rejoin"))
        for state,label in [(True,t("Tout activer","Enable All")),(False,t("Désactiver","Disable All"))]:
            line.addWidget(button(label,partial(self.rejoin,self.ids,state)))
        self.resume_warning=QLabel(self.resume_message())
        self.resume_warning.setWordWrap(True)
        self.resume_warning.setStyleSheet("color:#F59E0B;font-weight:600")
        self.resume_warning.setVisible(self.resume_guard)
        box.addWidget(self.resume_warning)
        from account_list import AccountList
        self.list=AccountList(self)
        self.list.setDragEnabled(False)
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.NoDragDrop)
        self.list.setSpacing(2)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.setMinimumHeight(155)
        self.row_numbers={}
        self.checks={}
        self.avatar_rows={}
        self.status={}
        for k,i in enumerate(self.ids):
            item=QListWidgetItem(self.list)
            item.setSizeHint(QSize(0,55))
            item.setData(Qt.ItemDataRole.UserRole,i)
            host=QWidget()
            h=QHBoxLayout(host)
            h.setContentsMargins(6,2,6,2)
            from scenes import Handle
            h.addWidget(Handle(self,i))
            check=QCheckBox()
            check.toggled.connect(item.setSelected)
            self.checks[i]=check
            h.addWidget(check)
            self.row_numbers[i]=QLabel(f"{k+1:02}")
            h.addWidget(self.row_numbers[i])
            av=QLabel(self.names[i][:1].upper())
            self.avatar_rows[self.names[i]]=av
            av.setFixedSize(38,38)
            av.setAlignment(Qt.AlignmentFlag.AlignCenter)
            av.setStyleSheet("border-radius:19px;background:"+self.colors[2]+";color:"+self.colors[7]+";font-weight:bold")
            pix=self.avatar(i,38)
            if not pix.isNull():av.setPixmap(pix)
            h.addWidget(av)
            h.addWidget(QLabel(self.names[i]))
            self.status[i]=QLabel()
            h.addWidget(self.status[i],1)
            title=QLabel("Auto Rejoin")
            title.setStyleSheet("font:600 13px 'Segoe UI'")
            h.addWidget(title)
            h.addWidget(toggle("",self.auto[i],partial(self.rejoin,[i])))
            one=button("▶",partial(self.launch,[i]))
            one.setToolTip(t("Lancer ce compte","Launch this account"))
            one.setAccessibleName(one.toolTip())
            h.addWidget(one)
            h.addWidget(button("•••",partial(self.actions,i)))
            self.list.setItemWidget(item,host)
            item.setSelected(i in self.lib.get("selected",[]))
            check.setChecked(item.isSelected())
        self.filter_names(self.search)
        self.lib["selected"]=[i for i in self.visible_ids() if i in self.lib.get("selected",[])]
        self.list.itemSelectionChanged.connect(self.selected)
        box.addWidget(self.list,1)
        if not self.ids:
            box.addWidget(QLabel(t("Ajoutez un compte via le navigateur, puis choisissez un jeu.","Add an account in your browser, then choose a game.")))
        from PySide6.QtWidgets import QDoubleSpinBox
        self.progress_label=QLabel(objectName="muted")
        self.cancel_queue=button(t("Annuler la file","Cancel queue"),self.cancel_batch)
        delay=QDoubleSpinBox()
        delay.setRange(0,300)
        delay.setSingleStep(.5)
        delay.setValue(account_actions.get_launch_delay_seconds())
        delay.setSuffix(" s")
        delay.valueChanged.connect(lambda value:prefs.save("launch_delay_seconds",value))
        row(box,self.progress_label,None,self.cancel_queue,QLabel(t("Délai","Delay")),delay)
        self.destination(box)
        self.update_status()
        for key,fn in [("Ctrl+A",self.list.selectAll),("Escape",self.list.clearSelection)]:
            shortcut=QShortcut(QKeySequence(key),self.list)
            shortcut.activated.connect(fn)

    def filter_names(self,text):
        self.search=text
        group=self.groups.get(self.lib.get("group"))
        members=set(group["members"] if group else self.ids)
        from PySide6.QtCore import QSignalBlocker
        with QSignalBlocker(self.list):
            for k,i in enumerate(self.ids):
                item=self.list.item(k)
                hide=i not in members or text.casefold() not in self.names[i].casefold()
                item.setHidden(hide)
                if hide:item.setSelected(False)
        if self.list.isVisible():self.selected()

    def visible_ids(self):
        return [i for k,i in enumerate(self.ids) if not self.list.item(k).isHidden()]

    def select_all(self):
        from PySide6.QtCore import QSignalBlocker
        select=not all(self.list.item(k).isSelected() for k in range(len(self.ids)) if not self.list.item(k).isHidden())
        with QSignalBlocker(self.list):
            for k in range(len(self.ids)):self.list.item(k).setSelected(select and not self.list.item(k).isHidden())
        self.selected()

    def selected(self,commit=True):
        from PySide6.QtCore import QSignalBlocker
        selected=[]
        for k,i in enumerate(self.ids):
            value=self.list.item(k).isSelected() and not self.list.item(k).isHidden()
            with QSignalBlocker(self.checks[i]):self.checks[i].setChecked(value)
            if value:selected.append(i)
        self.lib["selected"]=selected
        if commit:
            self.save()
            self.summary()
        self.progress()

    def group(self,key):
        self.search=""
        self.save(group=key,selected=[i for i in self.ids if not key or i in self.groups[key]["members"]])
        self.reload()

    def actions(self,i):
        menu=QMenu(self)
        if i in self.paused_accounts:
            menu.addAction(self.t("Reprendre après vérification","Resume after verification"),partial(self.resume_account,i))
            menu.addSeparator()
        for key,g in self.groups.items():
            a=menu.addAction(g["name"])
            a.setCheckable(True)
            a.setChecked(i in g["members"])
            def membership(on,g=g):
                if on:g["members"].append(i)
                else:g["members"].remove(i)
                self.save()
                self.reload()
            a.toggled.connect(membership)
        menu.addAction(self.t("Supprimer le compte","Remove account"),partial(self.remove,i))
        menu.exec(QCursor.pos())
        menu.deleteLater()

    def remove(self,i):
        if not self.confirm(self.t("Supprimer ","Remove ")+self.names[i]+" ?"):return
        self.stop_worker(i)
        ok,_=account_actions.remove_account(self.manager,self.names[i])
        if ok:self._refresh_account_list()
        else:self.toast(self.t("Suppression impossible","Removal failed"))

    def confirm(self,text):
        box=QMessageBox(QMessageBox.Icon.Question,"HELBLOX",text,
                        QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,self)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        answer=box.exec()
        box.deleteLater()
        return answer==QMessageBox.StandardButton.Yes

    def style_dialog(self,d):
        import ctypes
        bg,panel,field,fg,muted,line,sel,note,accent=self.colors
        d.setWindowIcon(self.windowIcon())
        d.setStyleSheet(f"""
            QDialog,QMessageBox {{background:{panel};color:{fg};}}
            QLabel,QCheckBox,QGroupBox {{color:{fg};background:transparent;}}
            QLineEdit,QComboBox,QSpinBox,QListWidget,QPlainTextEdit {{background:{bg};color:{fg};
                selection-background-color:{sel};border:1px solid {line};border-radius:7px;padding:7px;}}
            QPushButton {{background:{field};color:{fg};border:1px solid {line};padding:8px 14px;border-radius:7px;}}
            QPushButton:hover,QPushButton:focus,QLineEdit:focus,QSpinBox:focus {{border:1px solid {accent};}}
            QPushButton:default {{background:{accent};color:{bg};font-weight:bold;}}
            QListWidget::item:selected {{background:{sel};color:{note};}}
        """)
        if isinstance(d,QMessageBox):
            for role,fr,en in [(QMessageBox.StandardButton.Yes,"Oui","Yes"),(QMessageBox.StandardButton.No,"Non","No"),(QMessageBox.StandardButton.Cancel,"Annuler","Cancel")]:
                if d.button(role):d.button(role).setText(self.t(fr,en))
        for attr,color in ((34,line),(35,panel),(36,fg)):
            c=QColor(color)
            val=ctypes.c_uint(c.red()|(c.green()<<8)|(c.blue()<<16))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(d.winId())),attr,ctypes.byref(val),4)

    def editor(self,title,delete=None):
        d=QDialog(self,Qt.WindowType.Dialog|Qt.WindowType.FramelessWindowHint)
        d.setWindowTitle(title)
        d.finished.connect(d.deleteLater)
        d.setMinimumWidth(420)
        form=QFormLayout(d)
        form.setContentsMargins(18,14,18,18)
        form.setSpacing(12)
        header=QWidget()
        h=QHBoxLayout(header)
        h.setContentsMargins(0,0,0,4)
        icon=QLabel()
        icon.setPixmap(self.windowIcon().pixmap(24,24))
        h.addWidget(icon)
        heading=QLabel(title)
        heading.setStyleSheet("font: bold 18px Oxanium;color:"+self.colors[7])
        h.addWidget(heading,1)
        h.addWidget(button("×",d.reject))
        header.mousePressEvent=lambda e:d.windowHandle().startSystemMove()
        form.addRow(header)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(self.t("Enregistrer","Save"))
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t("Annuler","Cancel"))
        if delete:
            def remove():
                if self.confirm(self.t("Confirmer la suppression ?","Confirm deletion?")):
                    delete()
                    self.save()
                    d.reject()
                    self.reload()
            buttons.addButton(self.t("Supprimer","Delete"),QDialogButtonBox.ButtonRole.DestructiveRole).clicked.connect(remove)
        return d,form,buttons

    def checklist(self,labels,values,group=False):
        items=Members() if group else QListWidget()
        items.setMaximumHeight(150)
        for key,label in labels.items():
            item=QListWidgetItem(label,items)
            if group:item.setIcon(QIcon(self.avatar(key)))
            item.setCheckState(Qt.CheckState.Checked if key in values else Qt.CheckState.Unchecked)
        return items,lambda:[key for k,key in enumerate(labels) if items.item(k).checkState()==Qt.CheckState.Checked]

    def edit_group(self,key):
        g=self.groups.get(key,{})
        def remove_group():
            self.groups.pop(key)
            for game in self.games.values():
                game["groups"]=[v for v in game.get("groups",[]) if v!=key]
            if self.lib.get("group")==key:self.save(group="",selected=[])
        d,f,b=self.editor(self.t("Groupe","Group"),remove_group if key else None)
        name=QLineEdit(g.get("name",""))
        icons=["◆","★","●","♜","✦","▲"]
        colors=["#D09B41","#EA6482","#67B6EC","#48B79B","#AD85E4"]
        icon=pick(icons,icons.index(g.get("icon",icons[0])),lambda _:None)
        color=pick(["●  "+c for c in colors],colors.index(g.get("color",colors[0])),lambda _:None)
        for k,c in enumerate(colors):color.setItemData(k,QColor(c),Qt.ItemDataRole.ForegroundRole)
        members,get=self.checklist({i:self.names[i] for i in self.ids},g.get("members",self.lib.get("selected",[])),True)
        toggle=QPushButton()
        toggle.setAutoDefault(False)
        count=QLabel()
        def select_all():
            value=Qt.CheckState.Unchecked if len(get())==members.count() else Qt.CheckState.Checked
            for n in range(members.count()):members.item(n).setCheckState(value)
        toggle.clicked.connect(select_all)
        f.addRow(self.t("Nom","Name"),name)
        f.addRow(icon,color)
        f.addRow(count,toggle)
        f.addRow(self.t("Membres","Members"),members)
        ok=b.button(QDialogButtonBox.StandardButton.Ok)
        def validate(*_):
            n=len(get())
            count.setText(f"{n} / {members.count()}")
            toggle.setText(self.t("Tout désélectionner","Deselect all") if n==members.count() else self.t("Tout sélectionner","Select all"))
            ok.setEnabled(bool(name.text().strip() and n))
        name.textChanged.connect(validate)
        members.itemChanged.connect(validate)
        validate()
        f.addRow(b)
        if d.exec() and name.text().strip():
            key=key or uuid4().hex
            self.groups[key]=dict(name=name.text().strip(),members=get(),icon=icon.currentText(),color=colors[color.currentIndex()])
            self.group(key)

    def flag_name(self,name):
        for uid,value in self.names.items():
            if value==name:self.pause_account(uid)

    def pause_account(self,uid):
        if uid not in self.names or uid in self.paused_accounts:return
        self.paused_accounts.add(uid)
        self.stop_worker(uid)
        self.save(human_check=sorted(self.paused_accounts))
        self.toast(self.names[uid]+self.t(" : vérification humaine requise dans Roblox"," : human verification required in Roblox"))
        self.update_status()

    def resume_account(self,uid):
        if not self.confirm(self.t("Avez-vous terminé la vérification dans Roblox ?","Have you completed verification in Roblox?")):return
        self.paused_accounts.discard(uid)
        self.acknowledged.update(k for k,i in self.owned.items() if i==uid)
        self.save(human_check=sorted(self.paused_accounts))
        self.update_status()
        if uid in self.owned.values():
            if self.auto.get(uid) and uid in self.work:self.start_worker(uid,self.work[uid])
        elif not self.busy:self.launch([uid])

    def stop_worker(self,i):
        worker=self._ar_workers.get(self.names[i])
        self.retrying.discard(i)
        if worker:worker.stop(0)
        self._ar_statuses.pop(self.names[i],None)

    def cancel_workers(self):
        self.waiting.clear()
        for worker in self._ar_workers.values():worker.stop(0)
        self._ar_statuses.clear()

    def rejoin(self,ids,on):
        for i in ids:
            self.auto[i]=on
            if not on:self.stop_worker(i)
            elif i in self.owned.values():
                cfg=self.work.get(i) or self.resolve(i)
                if cfg:
                    self.work[i]=cfg
                    self.start_worker(i,cfg)
        self.save()
        if ids is self.ids:self.reload()

    def start_worker(self,i,cfg):
        if self.launch_paused or i in self.paused_accounts:return
        name=self.names[i]
        worker=self._ar_workers.get(name)
        if worker and worker.is_alive() and not worker._stop.is_set():return
        from rejoin_pc import PCWorker
        keys=[key for key,uid in self.owned.items() if uid==i]
        if len(keys)!=1:return
        worker=PCWorker(name,dict(cfg),self.manager,on_status=lambda u,s:self.worker_event.emit(worker,u,s))
        worker.bind(i,keys[0],self.evidence)
        worker.can_resume=lambda: not self.resume_guard
        self._ar_workers[name]=worker
        worker.start()

    def accept_worker_status(self,worker,name,status):
        if self._ar_workers.get(name) is not worker or self.launch_paused or not self.auto.get(worker.uid):return
        if worker._stop.is_set() and not status.startswith("ERROR:"):return
        if worker._process_identity and self.owned.get(worker._process_identity) not in (None,worker.uid):return
        self._on_rejoin_status(name,status)

    def _on_rejoin_status(self,account,status):
        super()._on_rejoin_status(account,status)
        if self.ready:
            if any(k in status.lower() for k in ("captcha","challenge required","human verification")):
                self.flag_name(account)
                return
            for i,name in self.names.items():
                if name==account:
                    if status.startswith(("Rejoining","Rejoin delayed","Launching","Waiting","Launch failed")) and not self.launch_paused:
                        self.retrying.add(i)
                    else:self.retrying.discard(i)
            if status.startswith("ERROR") or "captcha" in status.lower():
                self.toast(self.t("Vérifiez la connexion de ","Check sign-in for ")+account)
            self.update_status()

    def update_stop(self):
        running=any(w.is_alive() for w in self._ar_workers.values())
        self.stop_button.setEnabled(not self.stopping and bool(self.owned or self.busy or self.waiting or running or self.gate.pending))

    def progress(self):
        if self.current!="Accounts":return
        t=self.t
        visible=self.visible_ids()
        count=len(set(visible).intersection(self.lib.get("selected",[])))
        self.selection_count.setText(f"{count} / {len(visible)} "+t("comptes sélectionnés","accounts selected"))
        self.select_button.setText(t("Tout désélectionner","Deselect All") if count and count==len(visible) else t("Tout sélectionner","Select All"))
        self.select_button.setEnabled(bool(visible))
        self.cancel_queue.setVisible(bool(self.busy) and not self.cancel.is_set())
        self.launch_button.setEnabled(bool(count) and not self.busy and not self.stopping)
        prefix=t("Annulé","Cancelled") if self.batch_cancelled else t("Demandes","Requests")
        self.progress_label.setText((f"{prefix}  {self.progress_done}/{self.batch_total}  ·  "+t("Échecs","Failed")+f" : {self.failures}") if self.batch_total else t("File disponible","Queue ready"))

    def cancel_batch(self):
        self.cancel.set()
        self.batch_cancelled=True
        self.progress()

    def account_state(self,i):
        if i not in self.paused_accounts and i in self.seen and self.connection.get(i)=="active":return "active",self.t("Connecté","Connected")
        if i in self.paused_accounts:return "challenge",self.t("Vérification humaine requise","Human verification required")
        code=state(i,self.owned,self.seen,self.busy,self.waiting,self.retrying,self.unknown|self.sessions.uncertain)
        if self.connection.get(i)=="restricted":return "blocked",self.t("Accès restreint","Access restricted")
        if self.connection.get(i) in ("refused","challenge"):
            code=self.connection[i]
        elif code=="active":
            code=self.connection.get(i,"loading" if any(u==i and time()-k[1]<45 for k,u in self.owned.items()) else "unknown")
        if code not in ("active","challenge","refused") and self.auto.get(i):
            detail=self._ar_statuses.get(self.names[i],"")
            if detail.startswith("ERROR:") and "403" in detail:code="refused"
            elif detail.startswith(("ERROR:","STOPPED: max retries")):
                return "blocked",self.t("Reconnexion bloquée","Reconnection blocked")
            elif detail.startswith(("Launch failed","Waiting: no internet")):
                return "error",self.t("Échec de connexion","Connection failed")
        msg={"challenge":("Vérification humaine requise","Human verification required"),"refused":("Accès refusé — HTTP 403","Access denied — HTTP 403"),
            "disconnected":("Déconnecté","Disconnected"),"active":("Connecté","Connected"),"inactive":("Inactif","Inactive"),
            "loading":("Connexion en cours","Connecting"),"unknown":("Incertain","Uncertain"),
            "rejoin":("Reconnexion en cours","Reconnecting")}[code]
        return code,self.t(*msg)

    def update_alert(self,states):
        errors=sum(code in ("challenge","blocked","error","refused","disconnected","unknown") for code,_ in states.values())
        color="#EF4444" if any(code in ("challenge","blocked") for code,_ in states.values()) else "#F59E0B"
        tip=self.t(f"{errors} compte{'s' if errors>1 else ''} en alerte",f"{errors} account{'s' if errors>1 else ''} with alerts") if errors else ""
        nav=self.nav["Accounts"]
        if nav.toolTip()!=tip:nav.setToolTip(tip)
        style=f"background:{color};border-radius:5px;border:none;"
        if errors and self.alert_dot.styleSheet()!=style:self.alert_dot.setStyleSheet(style)
        self.alert_dot.setVisible(bool(errors))

    def resume_message(self):
        return self.t("Auto Rejoin suspendu : mode multi-comptes indisponible. Pour le réactiver, quittez tous les clients Roblox puis redémarrez HELBLOX.",
                      "Auto Rejoin paused: multi-account mode unavailable. To resume, exit all Roblox clients, then restart HELBLOX.")

    def update_status(self):
        states={i:self.account_state(i) for i in self.names}
        if hasattr(self,"alert_dot"):self.update_alert(states)
        self.update_stop()
        self.progress()
        if self.current=="Accounts":
            self.resume_warning.setVisible(self.resume_guard)
            masked={self.owned.get(k[:2]) for k in self.placement.hidden}
            self.reveal_button.setVisible(bool(masked.intersection(self.ids)))
            for i,label in self.status.items():
                if i not in states:continue
                code,message=states[i]
                suffix=self.t(" · masqué"," · hidden") if i in masked else ""
                color={"active":"#35C76B","inactive":"#EF4444","challenge":"#EF4444","blocked":"#EF4444"}.get(code,"#F59E0B")
                status_text=f'<span style="color:{color}">●</span>  {message}{suffix}'
                if label.text()!=status_text:label.setText(status_text)
                tip=self.t("Validez dans Roblox, puis ••• → Reprendre","Verify in Roblox, then ••• → Resume") if code=="challenge" else message
                if label.toolTip()!=tip:label.setToolTip(tip)
                style="color:"+self.colors[4 if code=="inactive" else 7]
                if label.styleSheet()!=style:label.setStyleSheet(style)
        if self.current=="MultiView":self.board.update()

    def stop_all_players(self):
        if self.testing or self.stopping:return
        self.track()
        n=len(self.owned)
        if not self.confirm(self.t(
            f"Fermer {n} session(s) gérée(s) et annuler les lancements et reconnexions ? Les clients encore actifs après 4 s seront arrêtés.",
            f"Close {n} managed session(s) and cancel launches and reconnects? Clients still running after 4 s will be terminated.")):return
        # A dispatched protocol request may outlive both the worker and its
        # short-lived launcher. Keep observing through the launch tracking window.
        in_flight=bool(self.retrying or self.busy or self.sent or self.gate.pending or
                       any(deadline>monotonic() for deadline in self.gate.until.values()))
        self.stopping=self.launch_paused=True
        self.epoch+=1
        self.cancel.set()
        self.cancel=threading.Event()
        self.batch_cancelled=True
        self.busy.clear()
        self.retrying.clear()
        self.cancel_workers()
        self.update_stop()
        drain=Drain()
        if in_flight:drain.until=monotonic()+30
        def verify():
            self.track()
            pending=bool(self.gate.pending or any(w.is_alive() for w in self._ar_workers.values()))
            if not drain.step(self.sessions,inventory(),self.placement.control,pending):
                QTimer.singleShot(500,verify)
                return
            self.stopping=self.launch_paused=False
            self.update_status()
            remaining=len(self.owned)+len(self.sessions.uncertain)
            if remaining or pending or self.sent:
                QMessageBox.warning(self,"HELBLOX",self.t(
                    f"Arrêt incomplet ou non confirmé : {remaining} client(s) restant(s) ; vérifiez les demandes en attente.",
                    f"Shutdown incomplete or unconfirmed: {remaining} remaining client(s); check pending requests."))
            else:
                with self.gate.lock:self.gate.until.clear()
                self.toast(self.t("Arrêt vérifié","Shutdown verified"))
        verify()

    def launch(self,ids,key=None):
        if self.testing:return
        if self.launch_paused:
            self.toast(self.t("Arrêt en cours","Stopping sessions"))
            return
        if self.busy:
            self.toast(self.t("File déjà en cours","Queue already running"))
            return
        self.track()
        if self.resume_guard:
            self.toast(self.t("Sessions récupérées : mode multi indisponible tant que Roblox reste ouvert.",
                              "Sessions recovered: multi-client mode unavailable while Roblox remains open."))
            return
        jobs=[]
        invalid=0
        for i in dict.fromkeys(ids):
            if i in self.paused_accounts:continue
            if i not in self.names or i in self.busy or i in self.waiting or i in self.owned.values():continue
            w=self._ar_workers.get(self.names[i])
            if w and w.is_alive() and i not in self.retrying:continue
            cfg=self.resolve(i,key)
            if not cfg or not i.isdecimal():
                invalid+=1
                continue
            jobs.append((i,self.names[i],cfg))
        if invalid:
            self.toast(self.t(f"{invalid} destination(s) ou identité(s) à vérifier",f"Check {invalid} destination(s) or identities"))
            if not jobs:return
        if not jobs:
            self.toast(self.t("Aucun nouveau compte à lancer","No new account to launch"))
            return
        if not self.prepare_graphics():return
        if len(jobs)>1 and not account_actions.is_multi_roblox_running():
            self._restore_multi_roblox()
            if not account_actions.is_multi_roblox_running():
                QMessageBox.warning(self,"HELBLOX",self.t("Le mode multi-comptes est indisponible. Fermez les clients externes et réessayez.","Multi-account mode unavailable. Close external clients and retry."))
                return
        self.cancel=threading.Event()
        self.batch_total=len(jobs)+invalid
        self.failures=self.progress_done=invalid
        self.batch_cancelled=False
        cancel=self.cancel
        epoch=self.epoch
        for i,name,cfg in jobs:
            self.unknown.discard(i)
            self.retrying.discard(i)
            self._ar_statuses.pop(name,None)
            previous=self._ar_workers.pop(name,None)
            if previous:previous.stop(0)
            self.busy.add(i)
            self.work[i]=cfg
        self.update_status()
        def execute():
            import time
            for k,(i,name,cfg) in enumerate(jobs):
                ok=False
                try:
                    if k and epoch==self.epoch:cancel.wait(account_actions.get_launch_delay_seconds())
                    if not cancel.is_set() and epoch==self.epoch and self.names.get(i)==name:
                        ok=bool(self.manager.launch_roblox(name,cfg["place_id"],cfg["private_server"],_hb_stop=cancel,
                            launcher_preference=prefs.get("roblox_launcher","default"),
                            custom_launcher_path=prefs.get("custom_roblox_launcher_path","")))
                except Exception:pass
                self.done.emit(i,ok,epoch)
        threading.Thread(target=execute,daemon=True).start()

    def completed(self,i,ok,epoch):
        if epoch!=self.epoch:return
        self.busy.discard(i)
        if ok or not self.cancel.is_set():
            self.progress_done+=1
            if not ok:self.failures+=1
        if ok and i in self.names and not self.launch_paused:
            self.waiting.add(i)
            self.sent[i]=monotonic()
            self.track()
            self.arm_workers()
        if not ok and not self.cancel.is_set() and i in self.names and not self.launch_paused:
            self.toast(self.names[i]+self.t(" : lancement refusé, vérifiez la session"," : launch declined, check sign-in"))
        self.update_status()

    def members(self,g):
        ids=set(g["accounts"])
        for group in g["groups"]:ids.update(self.groups.get(group,{}).get("members",[]))
        return [i for i in self.ids if i in ids]

    def resolve(self,i,key=None,summary=False):
        if key is None:
            if self.lib.get("individual"):
                matches=[k for k,g in self.games.items() if i in self.members(g)]
                if len(matches)!=1:return None
                key=matches[0]
            else:key=self.lib.get("game","")
        g=self.games.get(key) if key else self.lib.get("manual",{})
        if not g or not g["place"].isdecimal():return None
        try:
            private=bool(g.get("server")) if summary else reveal(g.get("server",""))
        except Exception:return None
        return dict(place_id=g["place"],private_server=private,max_retries=4,check_interval=15,temp_lock_enabled=True,check_internet=True)

    def destination(self,box):
        t=self.t
        self.launch_box=QFrame(objectName="surface")
        form=QVBoxLayout(self.launch_box)
        keys=["",*self.games]
        key=self.lib.get("game","")
        if key not in keys:key=""
        combo=pick(["Place ID",*[g["name"] for g in self.games.values()]],keys.index(key),lambda k:self.destination_change(game=keys[k]))
        for k,g in enumerate(self.games.values(),1):combo.setItemIcon(k,self.game_icon(g))
        self.game_picker=combo
        combo.setIconSize(QSize(32,32))
        mode=pick([t("Même destination","Same destination"),t("Destinations individuelles","Individual destinations")],int(self.lib.get("individual",False)),lambda k:self.destination_change(individual=bool(k)))
        launch=self.primary(t("▶  Lancer la sélection","▶  Launch Selected"),lambda:self.launch([i for i in self.visible_ids() if i in self.lib.get("selected",[])]))
        self.launch_button=launch
        row(form,mode,combo,launch)
        if self.lib.get("individual"):combo.setEnabled(False)
        elif not key:
            manual=self.lib.setdefault("manual",dict(place="",server=""))
            place=QLineEdit(manual["place"])
            place.setPlaceholderText("Place ID")
            server=QLineEdit()
            server.setEchoMode(QLineEdit.EchoMode.Normal)
            server.setPlaceholderText(t("Lien privé facultatif","Optional private server link"))
            try:server.setText(reveal(manual["server"]))
            except Exception:server.setPlaceholderText(t("Lien à remplacer","Replace unavailable link"))
            def edit(field,text):
                manual[field]=protect(text) if text and field=="server" else text.strip()
                self.save()
                self.summary()
            place.textEdited.connect(partial(edit,"place"))
            server.textEdited.connect(partial(edit,"server"))
            row(form,place,server)
        self.dest_label=QLabel(objectName="muted")
        self.dest_label.setWordWrap(True)
        form.addWidget(self.dest_label)
        box.addWidget(self.launch_box)
        self.summary()

    def destination_change(self,**change):
        self.save(**change)
        self.reload()

    def summary(self):
        if not hasattr(self,"dest_label") or "Accounts" not in self.custom:return
        groups={}
        for i in self.lib.get("selected",[]):
            if i not in self.names:continue
            cfg=self.resolve(i,summary=True)
            label=self.t("À préciser dans Jeux","Check Games assignments")
            if cfg:label=cfg["place_id"]+" · "+(self.t("privé","private") if cfg["private_server"] else "public")
            groups.setdefault(label,[]).append(self.names[i])
        self.dest_label.setText("   |   ".join(", ".join(v)+" → "+k for k,v in groups.items()) or self.t("Sélectionnez un ou plusieurs comptes.","Select one or more accounts."))

    def game_icon(self,g):
        return QIcon(self.artwork.get(g["place"],self.logo.art))

    def view_Games(self,box):
        t=self.t
        self.add_game=self.primary(t("+  Ajouter un jeu","+  Add game"),lambda:self.edit_game(""))
        row(box,QLabel(t("Mes jeux  /  Liez des comptes ou des groupes","My games  /  Assign accounts or groups"),objectName="muted"),None,self.add_game)
        if not self.games:
            box.addWidget(QLabel(t("Ajoutez un jeu ou choisissez une étoile ci-dessous.","Add a game or choose a star below."),objectName="muted"))
        for key,g in sorted(self.games.items(),key=lambda kv:not kv[1]["star"]):
            frame=QFrame(objectName="surface")
            h=QHBoxLayout(frame)
            thumb=button("",partial(self.servers,key))
            self.cover_buttons.setdefault(g["place"],[]).append(thumb)
            thumb.setIcon(self.game_icon(g))
            thumb.setIconSize(QSize(68,68))
            h.addWidget(thumb)
            text=QLabel(g["name"]+"\n"+g["place"]+"  ·  "+(t("Privé","Private") if g["server"] else "Public"))
            text.setTextFormat(Qt.TextFormat.PlainText)
            self.game_labels[key]=text
            text.setWordWrap(True)
            h.addWidget(text,1)
            ids=self.members(g)
            for i in ids[:3]:
                av=QLabel(self.names[i][:1])
                pix=self.avatar(i)
                if not pix.isNull():av.setPixmap(pix)
                av.setToolTip(self.names[i])
                h.addWidget(av)
            h.addWidget(button("★" if g["star"] else "☆",partial(self.star,key)))
            h.addWidget(button(t("Lancer","Launch")+f"  ({len(ids)})",partial(self.launch,ids,key)))
            h.addWidget(button("•••",partial(self.edit_game,key)))
            box.addWidget(frame)
        box.addWidget(self.heading(t("Jeux recommandés","Recommended games")))
        from discovery import Results
        self.recommendations=QFrame()
        Results(self,box)
        grid=QGridLayout()
        grid.setSpacing(10)
        self.recommendations.setLayout(grid)
        box.addWidget(self.recommendations)
        pos=0
        for pid,(name,_,url) in PICKS.items():
            if any(g["place"]==pid for g in self.games.values()):continue
            card=QFrame(objectName="surface")
            line=QHBoxLayout(card)
            line.setContentsMargins(8,8,8,8)
            thumb=button("",partial(self.edit_game,"",pid))
            thumb.setIcon(self.game_icon({"place":pid}))
            thumb.setIconSize(QSize(62,62))
            thumb.setStyleSheet("padding:1px;border:none")
            self.cover_buttons.setdefault(pid,[]).append(thumb)
            line.addWidget(thumb)
            name_label=QLabel(name)
            name_label.setWordWrap(True)
            name_label.setToolTip(url)
            line.addWidget(name_label,1)
            tools=QVBoxLayout()
            for title,fn in [("☆",partial(self.favorite,pid)),("•••",partial(self.edit_game,"",pid))]:
                b=button(title,fn)
                b.setAccessibleName((t("Ajouter aux favoris","Add to favorites") if title=="☆" else t("Configurer","Configure"))+" · "+name)
                tools.addWidget(b)
            line.addLayout(tools)
            grid.addWidget(card,pos//2,pos%2)
            pos+=1
        box.addStretch()

    def favorite(self,pid):
        self.add_result(pid,PICKS[pid][0],True)

    def add_result(self,pid,title,star,*_):
        if any(g["place"]==pid for g in self.games.values()):return
        self.games[uuid4().hex]=dict(name=title,place=pid,star=star,server="",servers=[],accounts=[],groups=[])
        self.save()
        self.reload()
        self.toast(self.t("Jeu ajouté aux favoris","Game added to favorites") if star else self.t("Jeu ajouté","Game added"))

    def star(self,key):
        self.games[key]["star"]=not self.games[key]["star"]
        self.destination_change()

    def servers(self,key):
        from PySide6.QtWidgets import QInputDialog
        g=self.games[key]
        m=QMenu(self)
        def select(server):
            g["server"]=server
            self.destination_change(game=key)
        m.addAction("Public",lambda:select(""))
        for k,server in enumerate(g["servers"],1):
            m.addAction(self.t("Privé ","Private ")+str(k),partial(select,server))
        def add():
            value,ok=QInputDialog.getText(self,"HELBLOX",self.t("Lien privé Roblox","Roblox private link"),QLineEdit.EchoMode.Normal)
            if ok and value.strip():
                secret=protect(value.strip())
                g["servers"].append(secret)
                select(secret)
        m.addAction(self.t("+ Nouveau lien","+ New link"),add)
        m.exec(QCursor.pos())
        m.deleteLater()

    def edit_game(self,key,suggested=""):
        import re
        t=self.t
        g=self.games.get(key,{})
        def delete():
            self.games.pop(key)
            if self.lib.get("game")==key:self.save(game="")
        d,f,b=self.editor(t("Jeu","Game"),delete if key else None)
        place=QLineEdit(g.get("place",suggested))
        place.setPlaceholderText("https://www.roblox.com/games/…")
        name=QLineEdit(g.get("name",PICKS[suggested][0] if suggested else ""))
        name.setPlaceholderText(t("Automatique si disponible","Automatic when available"))
        private=QLineEdit()
        private.setEchoMode(QLineEdit.EchoMode.Normal)
        private.setPlaceholderText(t("Facultatif · vide = public","Optional · blank = public"))
        try:private.setText(reveal(g.get("server","")))
        except Exception:
            QMessageBox.warning(self,"HELBLOX",t("Lien privé inaccessible sur ce poste.","Private link unavailable on this PC."))
            d.deleteLater()
            return
        accounts,selected=self.checklist(self.names,g.get("accounts",[] if suggested else self.lib.get("selected",[])))
        groups,chosen=self.checklist({k:v["name"] for k,v in self.groups.items()},g.get("groups",[]))
        if not key and not suggested:
            from discovery import Results
            d.search_results=Results(self,f,place,name)
        f.addRow(t("Lien ou Place ID","Link or Place ID"),place)
        f.addRow(t("Nom","Name"),name)
        f.addRow(t("Lien du serveur privé","Private server link"),private)
        f.addRow(t("Comptes","Accounts"),accounts)
        if self.groups:f.addRow(t("Groupes","Groups"),groups)
        f.addRow(b)
        if not d.exec():return
        match=re.fullmatch(r"(?:(?:https?://)?(?:www\.)?roblox\.com/(?:[a-z-]+/)?games/)?([1-9][0-9]{0,18})(?:[/?#].*)?",place.text().strip(),re.I)
        if not match:
            self.toast(t("Place ID incorrect","Invalid Place ID"))
            return
        pid=match[1]
        if any(k!=key and other["place"]==pid for k,other in self.games.items()) and pid!=g.get("place"):
            self.toast(t("Ce jeu est déjà enregistré","Game already saved"))
            return
        key=key or uuid4().hex
        if pid!=g.get("place"):g=dict(server="",servers=[],star=True)
        value=private.text().strip()
        if value!=reveal(g.get("server","")):
            g["server"]=protect(value) if value else ""
            if value:g["servers"].append(g["server"])
        self.games[key]=dict(g,place=pid,name=name.text().strip() or pid,accounts=selected(),groups=chosen())
        self.destination_change(game=key)
        self.toast(t("Jeu enregistré","Game saved"))
        self.fetch_games()

    def fetch_games(self):
        requested={g["place"] for g in self.games.values()}
        if self.current=="Games":requested.update(PICKS)
        pending=requested-self.artwork.keys()-self.loading
        if not pending:return
        if self.testing:
            sample=os.environ.get("HB_SAMPLE_COVERS")
            if sample:covers(pending,Path(sample),self.received,True)
            return
        self.loading.update(pending)
        threading.Thread(target=covers,args=(pending,self.data_dir/"public-covers",self.metadata.emit),daemon=True).start()

    def received(self,pid,title,raw):
        for key,g in self.games.items():
            if g["place"]==pid and g["name"]==pid and title!=pid:
                g["name"]=title
                self.save()
                if key in self.game_labels:
                    label=self.game_labels[key]
                    label.setText(title+"\n"+label.text().split("\n")[-1])
        if raw:
            pix=QPixmap()
            if pix.loadFromData(raw):
                if len(self.artwork)>=64:self.artwork.pop(next(iter(self.artwork)))
                self.artwork[pid]=pix
                for widget in self.cover_buttons.get(pid,[]):widget.setIcon(QIcon(pix))
        if "Accounts" in self.custom and hasattr(self,"game_picker"):
            for k,g in enumerate(self.games.values(),1):
                self.game_picker.setItemIcon(k,self.game_icon(g))
                self.game_picker.setItemText(k,g["name"])

    def arm_workers(self):
        for i in self.waiting.intersection(self.owned.values()):
            self.waiting.discard(i)
            if i in self.names and self.auto[i] and not self.launch_paused:
                self.start_worker(i,self.work[i])

    def track(self):
        if self.testing:return
        from sessions import restore_records,fingerprints
        if not self.restored_once and self.names:
            saved=prefs.get("hb_live_launches",[])
            # Do not open logs of dozens of windowless tray helpers on startup.
            players=live_players()
            visible_pids={p for p,b,h in inventory() if h}
            restored=restore_records(self.manager,players,self.names,saved,visible_pids) if saved else set()
            self.resume_guard=bool(len(visible_pids)>1 and restored and not account_actions.is_multi_roblox_running())
            if self.resume_guard:
                self.toast(self.t("Auto Rejoin suspendu — voir Comptes","Auto Rejoin paused — see Accounts"))
                self.event_log("Sessions restored; multi-client launches on hold")
            self.restored_once=True
            self.last_fingerprints=saved
            for uid in restored:
                cfg=self.resolve(uid)
                if cfg:
                    self.work[uid]=cfg
                    self.waiting.add(uid)
        if self.resume_guard and not self.stopping and not self.owned:
            if not account_actions.is_roblox_running() and not self.launch_paused:
                self._restore_multi_roblox()
            self.resume_guard=not account_actions.is_multi_roblox_running()
        records=self.manager.get_launch_records()
        if not records and not self.owned:
            self.update_stop()
            return
        tracked=self.sessions.scan(records,live_players())
        windows=inventory()
        self.connection=self.evidence.poll(self.sessions.tokens,
            {k[:2] for k in windows if k[2] and k[:2] not in tracked},records)
        current=fingerprints(self.sessions.tokens)
        if current!=getattr(self,"last_fingerprints",[]):
            prefs.save("hb_live_launches",current)
            self.last_fingerprints=current
        bindings=confirmed_windows(windows,self.sessions,self.evidence.conflicts)
        from layout import eligible
        import win32gui
        preview=set()
        for k,uid in bindings.items():
            try:
                if windows[k][1] and eligible(k[2]):preview.add(uid)
            except win32gui.error:pass
        if bindings!=self.bindings or preview!=self.preview:
            self.bindings=bindings
            self.preview=preview
            self.placement.identities=bindings
            for store in (self.placement.goal,self.placement.original):
                for k in set(store)-bindings.keys():store.pop(k,None)
            self.watch.clear()
            self.watch.signature=None
            if self.current=="MultiView":self.board.update()
        self.acknowledged.intersection_update(tracked)
        for key,uid in tracked.items():
            if self.connection.get(uid)=="challenge" and key not in self.acknowledged:self.pause_account(uid)
            elif self.connection.get(uid)=="active":
                self.acknowledged.discard(key)
                # The launch guard protects pending requests, not future disconnects.
                with self.gate.lock:
                    if uid not in self.gate.pending:self.gate.until.pop(uid,None)
                self.retrying.discard(uid)
                if uid in self.names:
                    self._ar_statuses.pop(self.names[uid],None)
        self.seen={tracked[k[:2]] for k in windows if k[2] and k[:2] in tracked and same(k)}
        self.grid_ready.intersection_update(windows)
        if not windows:self.placement.goal.clear()
        if self.auto_grid and not self.stopping:
            import win32gui,win32con
            from features.window_operations import show_window_async
            for k,(_,visible) in windows.items():
                if not visible or not k[2] or k in self.grid_ready or k[:2] not in tracked:continue
                uid=tracked[k[:2]]
                if uid in self.lib.get("excluded",[]):continue
                if uid in self.lib.get("hidden_explicit",[]) and uid not in self.revealed:continue
                try:
                    if self.include(k) and self.verified(k) and win32gui.GetWindowPlacement(k[2])[1]==win32con.SW_SHOWMAXIMIZED:
                        self.placement.original.setdefault(k,(win32gui.GetWindowPlacement(k[2]),win32gui.GetWindowRect(k[2])))
                        show_window_async(k[2],win32con.SW_RESTORE)
                        self.watch.signature=None
                    if k in bindings and time()-k[1]>15:self.grid_ready.add(k)
                except win32gui.error:pass
        for uid,stamp in list(self.sent.items()):
            if uid in tracked.values() or monotonic()-stamp>45:
                del self.sent[uid]
                if uid not in tracked.values():
                    self.waiting.discard(uid)
                    self.unknown.add(uid)
        self.unknown.difference_update(tracked.values())
        self.arm_workers()
        interval=850 if self.retrying else 2500
        if self.scan.interval()!=interval:self.scan.setInterval(interval)
        self.placement.hidden.intersection_update(k for k in self.placement.hidden if k[:2] in tracked and same(k))
        self.revealed.intersection_update(tracked.values())
        self.revealed.update(set(self.lib.get("excluded",[])).intersection(tracked.values()))
        if self.owned==tracked:
            hidden=set(self.lib.get("hidden_explicit",[])).intersection(tracked.values())-self.revealed
            if hidden and not all(any(self.owned.get(k[:2])==i for k in self.placement.hidden) for i in hidden):
                self.visibility("hide",hidden,False)
            self.update_status()
            return
        # A late launch may arrive after the queue timeout. Arm it once on
        # its transition to a live identity, never on a steady polling tick.
        if not self.stopping and not self.launch_paused:
            for uid in set(tracked.values())-set(self.owned.values()):
                if uid in self.work and self.auto.get(uid) and uid not in self.busy:
                    self.waiting.add(uid)
        self.owned=tracked
        if self.stopping:
            self.update_status()
            return
        self.arm_workers()
        self.watch.signature=None
        hidden=set(self.lib.get("hidden_explicit",[]))-self.revealed
        if hidden:self.visibility("hide",hidden,False)
        if self.auto_grid:self.check_windows()
        elif self.placement.goal and tracked:QTimer.singleShot(900,self.arrange)
        self.update_status()

    def verified(self,key):
        uid=self.bindings.get(key)
        proc=key[:2]
        return bool(uid and uid in self.names and self.sessions.clients.get(proc)==uid
                    and (proc,*self.sessions.tokens.get(proc,())) not in self.evidence.conflicts
                    and self.sessions.revalidate(proc) and same(key))

    def include(self,key):
        uid=self.bindings.get(key)
        return uid in self.names and uid not in self.lib.get("excluded",[])

    def _on_headless_update(self,rows):
        # The legacy scanner cannot establish ownership.
        return

    def control(self,action,all_windows=False):
        self.visibility(action,self.ids if all_windows else self.lib.get("selected",[]),action=="show")

    def visibility(self,action,ids,persist=True):
        if action=="show":self.revealed.update(set(ids).intersection(self.owned.values()))
        elif action=="hide":self.revealed.difference_update(ids)
        if persist:
            hidden=set(self.lib.get("hidden_explicit",[]))
            self.save(hidden_explicit=list(hidden.union(ids) if action=="hide" else hidden.difference(ids)))
        if not self.testing:
            targets={k for k in inventory() if self.bindings.get(k) in ids and self.include(k)}
            self.placement.control(targets,action)
            if action=="show" and (self.auto_grid or self.placement.goal):QTimer.singleShot(400,self.arrange)
        if self.current=="MultiView":self.board.update()

    def swap(self,a,b):
        if a==b or a not in self.ids or b not in self.ids:return
        order=self.lib["order"][:]
        x,y=order.index(a),order.index(b)
        order[x],order[y]=order[y],order[x]
        self.reorder(order)

    def reorder(self,order,remember=True):
        self.undo=self.lib["order"][:] if remember else None
        self.save(order=order+[i for i in self.ids if i not in order])
        visible_order=[i for i in self.lib["order"] if i in self.names]
        if self.current=="Accounts" and self.list.reorder(visible_order):
            self.ids[:]=visible_order
            for k,uid in enumerate(self.ids,1):
                self.row_numbers[uid].setText(f"{k:02}")
            self.rank()
            self.filter_names(self.search)
            self.summary()
            if "MultiView" in self.custom:
                self.undo_order.setEnabled(bool(self.undo))
                self.board.update()
        else:self.reload()
        if self.auto_grid or self.placement.goal or self.current=="MultiView":self.arrange()
        self.toast(self.t("Ordre mis à jour","Order updated"))

    def exclude(self,i,on):
        excluded=set(self.lib.get("excluded",[]))
        if on:excluded.discard(i)
        else:excluded.add(i)
        self.save(excluded=list(excluded))
        self.refresh_inclusion({k for k,v in self.owned.items() if v==i},on)

    def refresh_inclusion(self,keys,on):
        if not on and not self.testing:
            targets={k for k in inventory() if k[:2] in keys and self.verified(k)}
            self.revealed.update(self.owned[k] for k in keys if k in self.owned)
        self.watch.clear()
        if not on and not self.testing:
            self.placement.control(targets,"show")
            for k in targets:self.placement.release_window(k)
        self.watch.signature=None
        self.board.update()
        if self.testing:return
        if not self.auto_grid and (self.placement.goal or on):self.arrange()
        if self.auto_grid or self.lock_size:self.check_windows()

        if not on:
            for target in targets:
                uid=self.bindings.get(target)
                def after_grid(k=target,expected=uid):
                    if expected in self.lib.get("excluded",[]) and self.bindings.get(k)==expected:
                        self.placement.uncover(k)
                QTimer.singleShot(450,self,after_grid)

    def view_MultiView(self,box):
        t=self.t
        ids=devices()
        def screen(k):
            prefs.save("hb_display",ids[k-1] if k else "")
            prefs.save("hb_monitor",k-1)
            self.watch.signature=None
            self.board.update()
        def config(key,value):
            prefs.save("hb_"+key,value)
            self.auto_grid=prefs.get("hb_auto_grid",False)
            self.lock_size=prefs.get("hb_lock",False)
            self.watch.clear()
            self.watch.signature=None
            if not self.testing:
                if self.auto_grid or self.lock_size:self.watch_timer.start()
                else:self.watch_timer.stop()
                if self.lock_size:self.lock_timer.start()
                else:self.lock_timer.stop()
                self.check_windows()
            self.board.update()
        labels=[]
        for device,(x,y,r,b) in zip(ids,monitors(True)):
            number="".join(ch for ch in device if ch.isdecimal()) or str(len(labels)+1)
            labels.append(t("Écran ","Display ")+number+f" — {r-x} × {b-y}")
        displays=pick([t("Tous les écrans","All displays"),*labels],min(len(ids),self.grid_options()["monitor"]+1),screen)
        row(box,displays,toggle("Auto",self.auto_grid,partial(config,"auto_grid")),
            toggle(t("Verrouiller","Lock size"),self.lock_size,partial(config,"lock")),
            toggle(t("Plein écran","Full area"),prefs.get("hb_full",False),partial(config,"full")),None,
            self.primary(t("Appliquer","Arrange"),self.arrange))
        self.board=Board(self)
        box.addWidget(self.board,1)
        undo=button(t("Annuler","Undo"),lambda:self.reorder(self.undo,False))
        self.undo_order=undo
        undo.setEnabled(bool(self.undo))
        def reset():
            self.save(excluded=[])
            self.reorder(list(self.names)+[i for i in self.lib["order"] if i not in self.names])
        def included():
            m=InclusionMenu(self)
            for i in self.ids:
                a=m.addAction(self.names[i])
                a.setCheckable(True)
                a.setChecked(i not in self.lib.get("excluded",[]))
                a.toggled.connect(lambda on,uid=i:self.exclude(uid,on))
            m.exec(QCursor.pos())
            m.deleteLater()
        row(box,button(t("Fenêtres incluses","Included windows"),included),None,undo,button(t("Réinitialiser","Reset"),reset))
        row(box,*[button(title,partial(self.control,action,all_windows)) for title,action,all_windows in (
            (t("Tout masquer","Hide All"),"hide",True),(t("Tout afficher","Show All"),"show",True),
            )])

    def graphics_profile(self):
        import psutil
        mode=self.lib.get("mode",0 if prefs.get("hb_smart",False) else 1)
        n=max(1,len(self.lib.get("selected",[])))
        capacity=min(psutil.cpu_count() or 2,psutil.virtual_memory().total/2**30/2)
        rec=0 if n>=capacity else 1 if n>=capacity/2 else 2
        chosen=rec if mode==0 else self.lib.get("profile",1)
        values=[[15,1],[30,1],[60,5],self.lib.get("gaming",[120,10])]
        return mode,chosen,values

    def prepare_graphics(self):
        mode,chosen,values=self.graphics_profile()
        if mode==2 or self.testing:return True
        if not any(k in self.lib for k in ("mode","profile")) and not prefs.get("hb_requested"):return True
        try:
            graphics.ensure(self.data_dir,values[chosen][:])
            return True
        except Exception:
            QMessageBox.warning(self,"HELBLOX",self.t(
                "Lancement suspendu : réglages graphiques non confirmés. Vérifiez Optimisation et réessayez quand Roblox est fermé.",
                "Launch paused: graphics settings not confirmed. Check Optimizer and retry when Roblox is closed."))
            return False

    def view_Optimizer(self,box):
        import psutil
        t=self.t
        mode,chosen,values=self.graphics_profile()
        row(box,selector([t("Automatique","Automatic"),t("Manuel","Manual"),t("Désactivé","Disabled")],mode,lambda k:self.destination_change(mode=k)),None,QLabel(t("Cibles · pas des mesures","Targets · not measured"),objectName="muted"))
        grid=QGridLayout()
        box.addLayout(grid,1)
        def choose(k):
            if k!=3:
                self.destination_change(mode=1,profile=k)
                return
            dialog,form,buttons=self.editor(t("Jeu","Gaming"))
            fps=QSpinBox()
            fps.setRange(0,999)
            fps.setSpecialValueText(t("Sans limite supplémentaire","No additional cap"))
            fps.setValue(values[3][0])
            quality=QSpinBox()
            quality.setRange(1,10)
            quality.setValue(values[3][1])
            form.addRow("FPS",fps)
            form.addRow(t("Qualité","Quality"),quality)
            buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t("Appliquer","Apply"))
            form.addRow(buttons)
            if dialog.exec():self.destination_change(gaming=[fps.value(),quality.value()],profile=3,mode=1)
            else:self.reload()
        for k,title in enumerate([t("Extrême","Extreme"),"Farm",t("Éco","Eco"),t("Jeu","Gaming")]):
            fps,q=values[k]
            scene=Scene(self,4+k,title,partial(choose,k),subtitle=f"{fps or '∞'} FPS  ·  {q}/10")
            scene.setCheckable(True)
            scene.setChecked(mode!=2 and chosen==k)
            grid.addWidget(scene,k//2,k%2)
        status=QLabel(objectName="muted")
        status.setWordWrap(True)
        box.addWidget(status)
        def read():
            try:
                actual=graphics.read((Path(os.environ["LOCALAPPDATA"])/"Roblox"/"GlobalBasicSettings_13.xml").read_bytes())
                status.setText(t("Préférences sur disque : ","Preferences on disk: ")+f"{actual[0]} FPS · {actual[1]}/10")
            except Exception:status.setText(t("Préférences indisponibles","Preferences unavailable"))
        read()
        def apply():
            if self.testing:return
            try:
                target=None if mode==2 else values[chosen][:]
                if target and not target[0]:
                    path=Path(os.environ["LOCALAPPDATA"])/"Roblox"/"GlobalBasicSettings_13.xml"
                    import json
                    backup=self.data_dir/"graphics-original.json"
                    target[0]=json.loads(backup.read_bytes())["original"][0] if backup.exists() else graphics.read(path.read_bytes())[0]
                if target:graphics.change(self.data_dir,target,reapply=True)
                elif (self.data_dir/"graphics-original.json").exists():graphics.change(self.data_dir)
                prefs.save("hb_requested",target)
                read()
                self.toast(t("Préférences appliquées","Settings applied"))
            except Exception:
                QMessageBox.warning(self,"HELBLOX",t("Fermez Roblox et vérifiez ses préférences. Modification non confirmée.","Close Roblox and check its preferences. Change not confirmed."))
        row(box,QLabel(t("Désactivé : restaurer les valeurs d’origine","Disabled: restore original values") if mode==2 else t("Roblox doit être fermé","Close Roblox before applying")),None,self.primary(t("Appliquer les réglages","Apply Settings"),apply))

    def view_Home(self,box):
        from about import About
        t=self.t
        hero=About(self,lambda:self.logo.art,self.colors[8],CREDIT)
        hero.setMinimumHeight(260)
        hero.legal.hide()
        picker=self.language_picker()
        picker.setParent(hero)
        hero.picker=picker
        hero.version.setText(t("Bienvenue sur HELBLOX","Welcome to HELBLOX"))
        hero.credit.hide()
        hero.caption=QLabel(t("Vos comptes. À votre façon.","Your accounts. Your way."),hero)
        hero.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hero.caption.setStyleSheet("background:transparent;color:"+("#352314" if hero.light else "#FFF3D6")+";font:15px 'Segoe UI'")
        self.hero=hero
        box.addWidget(hero,5)
        cards=QHBoxLayout()
        cards.setSpacing(12)
        for k,title in enumerate([t("Ajoutez vos comptes","Add your accounts"),t("Lancez votre jeu","Launch your game"),t("Organisez votre écran","Organize your screen")],1):
            cards.addWidget(Scene(self,k,title,partial(self.guide,k)),1)
        box.addLayout(cards,3)

    def guide(self,k):
        self.go({1:"Accounts",2:"Games",3:"MultiView"}[k])
        self.focus_target=getattr(self,{1:"add",2:"add_game",3:"board"}[k])
        self.custom[self.current].ensureWidgetVisible(self.focus_target)
        self.effect=QGraphicsDropShadowEffect(self.focus_target)
        self.effect.setOffset(0,0)
        self.effect.setColor(QColor(self.colors[-1]))
        self.focus_target.setGraphicsEffect(self.effect)
        self.glow()
        if self._animations_on:self.pulse.start()

    def glow(self):
        from math import sin
        from time import monotonic
        if self.isVisible() and not self.isMinimized():self.effect.setBlurRadius(16+6*sin(5*monotonic()))

    def language_picker(self):
        def language(k):
            self.language.english=bool(k)
            prefs.save("hb_english",bool(k))
            self.tray_menu()
            self.reload()
        from glass import Languages
        pick=Languages(self)
        pick.addItem(pick.globe,"Français")
        pick.addItem(pick.globe,"English")
        pick.setCurrentIndex(int(self.language.english))
        pick.currentIndexChanged.connect(language)
        pick.setMinimumHeight(34)
        pick.setFixedWidth(152)
        pick.setStyleSheet("background:transparent;border:none")
        return pick

    def change_cursor(self,on):
        self.cursor_effect=on
        prefs.save("hb_cursor",on)
        self.reload()

    def view_Settings(self,box):
        from features import windows_startup
        t=self.t
        row(box,QLabel(t("GÉNÉRAL","GENERAL"),objectName="muted"),None,self.language_picker())
        panel=QFrame(objectName="surface")
        grid=QGridLayout(panel)
        grid.setSpacing(13)
        def startup(on):
            result=windows_startup.enable_startup() if on else windows_startup.disable_startup()
            if not result:
                self._show_operation_error(result)
                self.reload()
        options=[
            (t("Démarrage Windows","Launch at startup"),windows_startup.is_startup_enabled(),startup),
            (t("Réduire à la fermeture","Minimize to tray on close"),prefs.get("hide_to_system_tray",True),self._on_sett_tray),
            (t("Mode Performance","Performance Mode"),self.fast,self.performance),
            (t("Effet du curseur","Cursor effect"),self.cursor_effect,self.change_cursor)]
        for k,args in enumerate(options):grid.addWidget(toggle(*args),k//2,k%2)
        box.addWidget(panel)
        box.addWidget(QLabel(t("APPARENCE","APPEARANCE"),objectName="muted"))
        gallery=QGridLayout()
        box.addLayout(gallery)
        for r in range(2):gallery.setRowMinimumHeight(r,162)
        gallery.setVerticalSpacing(10)
        for k,(title,*_) in enumerate(THEMES):
            gallery.addWidget(Scene(self,0,title,partial(self.set_theme,k),k),k//4,k%4)
        self.updater.panel(box,row,toggle)
        advanced=QFrame(objectName="surface")
        details=QVBoxLayout(advanced)
        from PySide6.QtWidgets import QPlainTextEdit
        log=QPlainTextEdit()
        log.setReadOnly(True)
        log.setMaximumHeight(160)
        log.setMinimumHeight(130)
        details.addWidget(log)
        def console():
            self._ensure_page_built(5)
            log.setPlainText("\n".join(line for line in self._console_view.toPlainText().splitlines() if "evanovar" not in line.casefold())[-12000:])
        def events():
            path=self.data_dir/"events.log"
            log.setPlainText(path.read_text(encoding="utf-8")[-12000:] if path.exists() else "—")
        row(details,button("Console",console),button(t("Diagnostic","Diagnostics"),events))
        legal=button(t("Licences et mentions légales","Licenses and legal notices"),self.licenses)
        legal.setStyleSheet("border:none;background:transparent;text-decoration:underline;font-size:13px")
        details.addWidget(legal,0,Qt.AlignmentFlag.AlignLeft)
        advanced.hide()
        box.addWidget(button(t("⌄  Options avancées","⌄  Advanced"),lambda:(console(),advanced.setVisible(not advanced.isVisible()))))
        box.addWidget(advanced)
        box.addStretch()

    def licenses(self):
        from about import About
        widget=About(self,lambda:self.logo.art,self.colors[8],CREDIT)
        widget.open_legal()
        widget.deleteLater()

    def exercise(self):
        try:
            assert self.testing and not self.manager.accounts
            from updates import version,key
            from Crypto.Signature import eddsa
            assert key().curve=="Ed25519"
            assert version("2.10")>version("2.9")
            assert account_actions.get_launch_delay_seconds({})==1.0
            assert account_actions.get_launch_delay_seconds({"launch_delay_seconds":.5})==.5
            app=QApplication.instance()
            self.resize(1150,770)
            captures=os.environ.get("HB_CAPTURES")
            if captures:Path(captures).mkdir(parents=True,exist_ok=True)
            assert self.windowIcon().availableSizes()
            from artwork import source,CACHE
            assert all(source(k).is_file() for k in range(1,5))
            assert all((CACHE/f"{k}.png").exists() for k in range(1,4))
            def capture(widget,name):
                pix=widget.grab()
                if captures:assert pix.save(str(Path(captures)/(name+".png")))
            assert self.auto_grid and not self.lock_size and self.grid_options()==dict(monitor=0,full=False)
            assert self.lib.get("mode")==2 and self.language.english and self.cursor_effect and not self.fast
            self.manager.accounts.update({name:{"user_id":k} for k,name in enumerate(
                ["NovaDrift","AsterWave","MiraPixel","RiftBloom","VegaSky","LunaVale","OrbitFox","EchoDawn","IrisRay","OrionMist","ZenCloud","JadeStar"],1)})
            self.sync_names()
            self.groups["demo"]=dict(icon="★",color="#D09B41",name="Orbit",members=self.ids[:4])
            self.games["demo"]=dict(name="Orbit Islands",place="123456",star=True,server="",servers=[],accounts=["2"],groups=["demo"])
            self.save(selected=self.ids[:4],game="demo")
            assert self.members(self.games["demo"])==self.ids[:4]
            for name in self.pages:
                self.go(name)
                app.sendPostedEvents(None,QEvent.Type.DeferredDelete)
                app.processEvents()
                pix=self.grab()
                if captures:assert pix.save(str(Path(captures)/(name+".png")))
            self.go("Accounts")
            def fill_group(label,count):
                dialog=app.activeModalWidget()
                dialog.findChild(QLineEdit).setText(label)
                items=dialog.findChild(QListWidget)
                for k in range(items.count()):
                    items.item(k).setCheckState(Qt.CheckState.Checked if k<count else Qt.CheckState.Unchecked)
                dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()
            for label,n in (("Pair",2),("Team",8),("Renamed",8)):
                QTimer.singleShot(20,partial(fill_group,label,n))
                if label=="Renamed":self.edit_group(self.lib["group"])
                else:next(b for b in self.custom["Accounts"].findChildren(QPushButton) if b.text()=="+").click()
                assert len(self.visible_ids())==n and len(self.lib["selected"])==n
                assert prefs.get("hb_library")["groups"][self.lib["group"]]["name"]==label
                self.select_all()
                assert not self.lib["selected"]
                self.select_all()
                assert len(self.lib["selected"])==n
            assert len(self.groups)==3 and len(self.ids)==12
            def confirm_delete():
                dialog=app.activeModalWidget()
                buttons=dialog.findChild(QDialogButtonBox)
                next(b for b in buttons.buttons() if buttons.buttonRole(b)==QDialogButtonBox.ButtonRole.DestructiveRole).click()
            self.confirm=lambda *_:True
            QTimer.singleShot(20,confirm_delete)
            self.edit_group(self.lib["group"])
            del self.confirm
            assert len(self.groups)==2 and len(self.ids)==12 and not self.lib["group"]
            self.group("")
            self.save(selected=self.ids[:4])
            self.go("MultiView")
            def menu_toggle():
                menu=app.activePopupWidget()
                from PySide6.QtGui import QMouseEvent
                pt=menu.actionGeometry(menu.actions()[3]).center()
                for kind in (QEvent.Type.MouseButtonPress,QEvent.Type.MouseButtonRelease):
                    app.sendEvent(menu,QMouseEvent(kind,pt.toPointF(),menu.mapToGlobal(pt).toPointF(),Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton if kind==QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier))
                menu.close()
            inc=next(b for b in self.custom["MultiView"].findChildren(QPushButton) if b.text()=="Included windows")
            for excluded in (True,False):
                QTimer.singleShot(20,menu_toggle)
                inc.click()
                assert ("4" in self.lib.get("excluded",[]))==excluded
            for uid,on,count in (("4",False,11),("4",True,12),("4",False,11),("7",False,10),("4",True,11),("7",True,12)):
                self.exclude(uid,on)
                self.board.grab()
                assert len(self.board.cells)==count
            self.go("Home")
            self.hero.picker.setCurrentIndex(0)
            assert not self.language.english and not prefs.get("hb_english")
            self.go("Settings")
            picker=next(c for c in self.custom["Settings"].findChildren(QComboBox) if "Français" in c.currentText())
            picker.setCurrentIndex(1)
            self.go("Home")
            assert self.hero.picker.currentIndex()==1
            for enabled in (False,True):
                self.change_cursor(enabled)
                assert prefs.get("hb_cursor")==enabled
                self.set_mode(True)
                self.cadence()
                assert not self.hero.tick.isActive()
                self.set_mode(False)
                self.showMinimized()
                app.processEvents()
                self.showNormal()
                app.processEvents()
                assert self.cursor_effect==enabled
            self.isActiveWindow=lambda:False
            self.hero.covered=lambda:False
            self.cadence()
            assert self.hero.tick.isActive()
            self.hero.covered=lambda:True
            self.hero.sync()
            assert not self.hero.tick.isActive()
            del self.isActiveWindow
            del self.hero.covered
            for k in range(8):
                self.set_theme(k)
                self.go("Home")
                app.processEvents()
                capture(self,"Theme-"+str(k+1))
                def close_popup():
                    popup=app.activePopupWidget()
                    if popup:popup.close()
                QTimer.singleShot(35,close_popup)
                self.hero.picker.showPopup()
                self.go("About")
                app.processEvents()
                self.grab()
            self.set_theme(5)
            self.go("Games")
            pid=next(iter(PICKS))
            self.favorite(pid)
            self.favorite(pid)
            new=[g for g in self.games.values() if g["place"]==pid]
            assert len(new)==1 and not any(new[0][field] for field in ("accounts","groups","server"))
            def inspect_dialog(name):
                dialog=app.activeModalWidget()
                if dialog:
                    capture(dialog,name)
                    dialog.reject()
            QTimer.singleShot(100,lambda:inspect_dialog("Game-editor"))
            self.edit_game("",pid)
            self.go("Optimizer")
            old=prefs.get("hb_library")
            QTimer.singleShot(100,lambda:inspect_dialog("Gaming-editor"))
            next(btn for btn in self.custom["Optimizer"].findChildren(Scene) if btn.kind==7).click()
            assert prefs.get("hb_library")==old
            for k in (1,2,3):
                self.go("Home")
                self.guide(k)
                app.processEvents()
                assert self.focus_target.isVisible()
                if k==2:assert self.current=="Games" and self.focus_target is self.add_game
            from PySide6.QtGui import QMouseEvent
            self.board.grab()
            for typ,i in ((QEvent.Type.MouseButtonPress,"4"),(QEvent.Type.MouseButtonRelease,"7")):
                center=self.board.cells[i].center()
                app.sendEvent(self.board,QMouseEvent(typ,center,center,Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier))
            assert self.ids[3]=="7" and prefs.get("hb_library")["order"][6]=="4"
            self.reorder(self.undo,False)
            assert self.ids[3]=="4"
            self.go("Accounts")
            self.lib["individual"]=True
            assert self.resolve("2")["place_id"]=="123456"
            self.games["another"]=dict(self.games["demo"])
            assert self.resolve("2") is None
            self.games.pop("another")
            self.pause_account(self.ids[0])
            assert self.alert_dot.isVisible() and len(self.paused_accounts)==1
            self.confirm=lambda text:True
            self.resume_account(self.ids[0])
            del self.confirm
            assert not self.paused_accounts
            self.select_button.click()
            assert len(self.lib["selected"])==12
            self.select_button.click()
            assert not self.lib["selected"]
            self.list.selectAll()
            assert len(self.lib["selected"])==12
            self.list.clearSelection()
            assert not self.lib["selected"]
            self.language.english=False
            self.set_theme(6)
            self.resize(900,620)
            for name in self.pages:
                self.go(name)
                app.sendPostedEvents(None,QEvent.Type.DeferredDelete)
                app.processEvents()
                self.grab()
            self.go("Settings")
            page=self.custom["Settings"]
            next(b for b in page.findChildren(QPushButton) if "avanc" in b.text().lower()).click()
            app.processEvents()
            assert page.verticalScrollBar().maximum()>0
            page.verticalScrollBar().setValue(page.verticalScrollBar().maximum())
            from PySide6.QtWidgets import QPlainTextEdit
            for log in page.findChildren(QPlainTextEdit):log.clear()
            capture(self,"FR-Settings")
            self.go("MultiView")
            witness=(87654321,123.0,41)
            assert not self.include(witness)
            capture(self,"FR-MultiView")
            self.go("Settings")
            self._ensure_page_built(5)
            assert self._tray_icon and prefs.get("hide_to_system_tray")
            if self._tray_icon and prefs.get("hide_to_system_tray"):
                self.close()
                assert not self.isVisible()
                self._show_from_tray()
                assert self.isVisible()
                assert len(self._tray_menu.actions())==3
            self.set_mode(True)
            self.hide()
            assert not self.logo.tick.isActive()
            self.manager.accounts.clear()
            Studio.passed=True
            print("PASS 2.6")
        except Exception:
            traceback.print_exc()
            (self.data_dir.parent/"helblox-v2-smoke-failure.txt").write_text(traceback.format_exc())
        finally:
            QApplication.quit()
