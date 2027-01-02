# SPDX-License-Identifier: GPL-3.0-only
"""Qt integration for Evanovar 2.7.5. No direct access to account secrets."""
from functools import partial
from math import sin
from random import Random
from time import monotonic
import traceback
import ctypes
from ctypes import wintypes
import logging
from logging.handlers import RotatingFileHandler

import psutil
from PySide6.QtCore import Qt, QTimer, QUrl, QRectF, QSize, QSignalBlocker
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPixmap, QLinearGradient, QIcon, QActionGroup
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QPushButton, QSlider, QTableWidget, QTableWidgetItem,
    QHeaderView, QVBoxLayout, QWidget, QDoubleSpinBox, QLineEdit, QToolButton, QFileDialog, QMessageBox,
)
from features import settings_store as prefs, diagnostics, account_actions
from features.theme_model import Background
from utils import ui, theme_runtime, motion
from layout import Watch, inventory, Placement, monitors, windows, tiles
lazy from about import About
from solar import sky
import appearance
import win32gui
from layout import plan, normal, visible_rect, role, MINIMUM, same
from power import Power
from working_set import memory
import report

THEMES = (
    ("Helyo Gold", "5077193A", "0B111E 151F30 1C2A42 F2F5FF A7B8CF 31435E 554322 FFD779 EBC34D"),
    ("Obsidian Ruby", "C94624A2", "0D080F 21131E 301923 FFF5F6 D2ACB8 482534 661931 FF95A1 F23A50"),
    ("Midnight Blue", "E33ED992", "050C20 101F40 162951 F2F7FF ABC2E7 223F69 123562 78CCFF 53B5FF"),
    ("Solar Light", "7C2E9A1B", "F5EFE7 FFFDF8 FFF8ED 261A13 725B48 DCCBB4 FBE9C8 885002 D89B24"),
    ("Astral Eclipse","E33ED992","100D24 1D1538 302251 FBF5FF BFAADA 463364 493064 EBA7FF BD88FF"),
    ("Emerald Aurora","E33ED992","071A1D 0F292B 133A39 EFFFFB A0CFC5 28534F 164F46 8BFFDA 45E6AF"),
    ("Sakura Dawn","7C2E9A1B","FFF4F8 FFFBFD F9EAF3 351938 775070 DFC5DB F5D6E8 8A3163 C44D89"),
    ("Sunset Mirage","5077193A","211029 321831 462244 FFF3EE E1B2C7 663553 753955 FFBE95 FF806A"),
)
ROLES = "BG PANEL INPUT TEXT MUTED LINE SELECT NOTE ACCENT".split()
CREDIT = "https://discord.com/users/1466889406773461177"


def image(root, index, preview=False):
    from PySide6.QtGui import QImageReader
    from PySide6.QtCore import QRect
    reader=QImageReader(str(next(root.glob(THEMES[index][1] + "*.jpg"))),b"jpeg")
    if preview:
        reader.setScaledSize(QSize(288,162))
        reader.setScaledClipRect(QRect(0,0,288,127))
    else:
        reader.setClipRect(QRect(396,70,554,504))
    art=QPixmap.fromImage(reader.read())
    if index>=4:
        painter=QPainter(art)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
        painter.fillRect(art.rect(),QColor("#"+THEMES[index][2].split()[-1]))
        painter.end()
    return art


def button(text, fn):
    btn = QPushButton(text)
    btn.clicked.connect(lambda: fn())
    return btn


class SolarMark(QLabel):
    """Only repaint the logo; no application-wide rendering loop."""
    def __init__(self):
        super().__init__()
        self.index=0
        self.art=QPixmap()
        self.setMinimumHeight(78)
        self.setMaximumHeight(165)
        from PySide6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self.update)
        self.sparkles = ()

    def animate(self, enabled, reduced):
        period = 100 if reduced else 50
        if enabled and self.isVisible():
            if not self.tick.isActive() or self.tick.interval()!=period:
                rng = Random(42)
                self.sparkles = tuple((rng.randrange(198),rng.randrange(138))
                                      for _ in range(6 if reduced else 20))
                self.tick.start(period)
        elif self.tick.isActive():
            self.tick.stop()
            self.sparkles = ()
            self.update()

    def hideEvent(self,event):
        self.animate(False,False)

    def paintEvent(self, event):
        p=QPainter(self)
        colors=THEMES[self.index][2].split()
        sky(p,self.width(),self.height(),QColor("#"+colors[-1]),QColor("#"+colors[1]),
            monotonic() if self.tick.isActive() else None,self.sparkles,self.art)
        p.end()


class Dawn(QWidget):
    def __init__(self, root):
        super().__init__(None, Qt.WindowType.SplashScreen)
        style = appearance.local(prefs.load())
        self.index = style["hb_theme"]
        self.art=QPixmap() if style["hb_fast"] else image(root,self.index)

        self.progress = 0
        self.reduced = style["hb_effects"] == 1
        self.effects = not style["hb_fast"]
        rng = Random(42)
        self.points = [(rng.randrange(198), rng.randrange(140)) for _ in range(108)] if self.effects else []
        self.tick = QTimer(self)
        self.tick.timeout.connect(self.update)
        area=self.screen().availableGeometry()
        factor=min(1,area.width()/832,area.height()/468)
        self.setFixedSize(round(832*factor),round(468*factor))
        self.move(self.screen().availableGeometry().center() - self.rect().center())
        self.credit = button("Developed by rÿxeï.", lambda: QDesktopServices.openUrl(QUrl(CREDIT)))
        self.credit.setParent(self)
        self.credit.setGeometry(12,self.height()-44,175,34)
        self.credit.setStyleSheet("border:none;background:transparent;color:#" + THEMES[self.index][2].split()[3])

    def status(self, text, progress):
        self.progress = progress
        if self.effects and self.isVisible() and not self.tick.isActive():
            self.tick.start(33 if self.reduced else 17)
        self.update()
        QApplication.processEvents()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.scale(self.width()/1344, self.height()/756)
        colors = [QColor("#"+v) for v in THEMES[self.index][2].split()]
        p.fillRect(0, 0, 1344, 756, colors[0])
        sky(p,1344,592,colors[-1],colors[0],monotonic() if self.effects else None,self.points,self.art)
        p.fillRect(331, 613, 682, 16, colors[5])
        glow = QLinearGradient(0, 613, 0, 629)
        glow.setColorAt(0, colors[-1].lighter(150))
        glow.setColorAt(1, colors[-1])
        p.fillRect(334, 615, int(676*self.progress), 12, glow)
        p.setPen(colors[3])
        font = p.font()
        font.setPixelSize(22)
        p.setFont(font)
        p.drawText(QRectF(0, 640, 1344, 40), Qt.AlignmentFlag.AlignCenter,
                   f"HELBLOX   ·   {self.progress:.0%}")
        p.end()

    def hideEvent(self,event):
        self.tick.stop()

    def dismiss(self):
        self.tick.stop()
        self.hide()
        self.points.clear()
        self.art=QPixmap()
        self.destroy()

    def pause(self):
        self.tick.stop()
        self.hide()

    def resume(self):
        self.show()

    def reveal(self, window, on_ready):
        self.dismiss()

        window.show()
        if window.testing:
            QTimer.singleShot(0, window.exercise)
        else:
            QTimer.singleShot(0, on_ready)


class Helblox(ui.AccountManagerUIQt):
    testing = passed = False

    def __init__(self, *args, **kwargs):
        style = appearance.local(prefs.load())
        self.fast = style["hb_fast"]
        self.palette_id = style["hb_theme"]
        self.effects = min(1,style["hb_effects"])
        self.mode_choices = []
        self.theme_choices = []
        self.custom = {}
        self.nav = {}
        self.launch_paused=False
        self.placement = Placement()
        self.placement.include=self.include
        self.intent={}
        self.bound={}
        self.identity_birth={}

        self.grid_epoch=0
        self.queued_visibility={}
        self.watch = Watch(self.placement)
        self.lock_size=bool(prefs.get("hb_lock",False))
        self.auto_grid=bool(prefs.get("hb_auto_grid",False))
        self.eco = Power()
        QApplication.instance().aboutToQuit.connect(self.eco.restore_all)
        self.samples = {}
        self.row_keys=[]
        self.history=[]
        self.file_log=logging.getLogger("hb.local")
        self.file_log.propagate=False
        self.file_log.setLevel(logging.INFO)
        handler=RotatingFileHandler(self.data_dir/"events.log",maxBytes=256*1024,backupCount=3,encoding="utf-8",delay=True)
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        self.file_log.addHandler(handler)
        self.hotkey=""
        QApplication.instance().aboutToQuit.connect(lambda:self.placement.control(self.placement.hidden,"show"))
        self.peak = 0
        self.last_report = -60
        self.language = QApplication.instance().hb_language
        super().__init__(*args, **kwargs)
        original_launch=self.manager.launch_roblox
        from dispatch import Gate
        from features import auto_rejoin as ar
        self.gate=Gate()
        self.epoch=0
        def guarded_launch(username,*args,**kwargs):
            uid=str(self.manager.accounts.get(username,{}).get("user_id") or "")
            stop=kwargs.pop("_hb_stop",None)
            epoch=self.epoch
            def permitted():
                return uid not in self.paused_accounts and not self.launch_paused and (stop is None or not stop.is_set()) and self.epoch==epoch and uid==str(self.manager.accounts.get(username,{}).get("user_id"))
            if not permitted():
                return False
            result=self.gate.run(uid,lambda u: u in getattr(self,"owned",{}).values() or ar.find_running_processes_for_user(self.manager,u),
                lambda:original_launch(username,*args,**kwargs,_hb_check=permitted))
            if stop is not None and stop is not self.cancel and getattr(result,"code","")=="AUTH_REQUEST_FAILED" and getattr(result,"retryable",False):
                return result
            if getattr(result,"code","") in {"AUTH_REQUEST_FAILED","COOKIE_INVALID","CAPTCHA_REQUIRED","CHALLENGE_REQUIRED"}:
                if stop is not None and stop is not self.cancel:stop.set()
                if result.code in {"CAPTCHA_REQUIRED","CHALLENGE_REQUIRED"}:
                    self.challenge.emit(username)
                else:self.intervention.emit(username)
            return result
        self.manager.launch_roblox=guarded_launch
        QApplication.instance().aboutToQuit.connect(self.watch.clear)
        self.lock_timer=QTimer(self)
        self.lock_timer.setInterval(200)
        self.lock_timer.timeout.connect(self.check_lock)
        if self.lock_size and not self.testing:
            self.lock_timer.start()
        if self._add_btn.menu():
            self._add_btn.menu().clear()
            self._add_btn.setMenu(None)
            self._add_btn.setPopupMode(QToolButton.ToolButtonPopupMode.DelayedPopup)
        QApplication.setApplicationName("HELBLOX")
        self.setWindowTitle("HELBLOX")
        self.setWindowOpacity(style["hb_opacity"]/100)
        area = self.screen().availableGeometry()
        self.setMinimumSize(min(area.width(),840), min(area.height(),570))
        self.resize(min(area.width(),1140), min(area.height(),760))
        self.move(area.center()-self.rect().center())
        self._account_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.watch_timer = QTimer(self)
        self.watch_timer.setInterval(1200)
        self.watch_timer.timeout.connect(self.check_windows)
        self.future_timer=QTimer(self)
        self.future_timer.setInterval(3000)

        self.future_seen=set()
        self.visual_timer=QTimer(self)

        self.timer = QTimer(self)

        self._page_stack.currentChanged.connect(self.cadence)
        self.set_theme(self.palette_id, False)
        self.configure_mode()
        self.go("Home")

        self.event_log("Interface prête")
        if not self.testing:
            self.register_key(prefs.get("hb_hotkey","H"))
            QApplication.instance().aboutToQuit.connect(self.unregister_key)
        if not self.testing and (self.lock_size or self.auto_grid):
            self.watch_timer.start()

    def _apply_window_grid_hotkey(self,show_error=True):
        self._unregister_window_grid_hotkey()
        return True

    def _ar_start_worker(self,account):
        if not self.launch_paused:
            return super()._ar_start_worker(account)

    def check_lock(self):
        for k in tuple(self.watch.last):
            try:
                self.watch.hold(k)
            except win32gui.error:
                continue

    def _start_update_check(self):
        # Updates are manual in HELBLOX.
        return

    def tr2(self, fr, en):
        return en if self.language.english else fr

    def _update_mr_status(self):
        super()._update_mr_status()
        self.language.translate(self._mr_status_lbl)

    def event_log(self, text):
        # Never forward a browser URL, raw error, alias or account dictionary.
        diagnostics._record_line("[INFO] HELBLOX · "+text)
        self.file_log.info(text)

    def unregister_key(self):
        if self.hotkey:
            ctypes.windll.user32.UnregisterHotKey(wintypes.HWND(int(self.winId())),0x4B18)
            self.hotkey=""

    def register_key(self,key):
        if self.testing or key==self.hotkey:
            return
        previous=self.hotkey
        self.unregister_key()
        if key and len(key)==1 and "A"<=key<="Z":
            if ctypes.windll.user32.RegisterHotKey(wintypes.HWND(int(self.winId())),0x4B18,0x4003,ord(key)):
                self.hotkey=key
            else:
                self.event_log("Hotkey unavailable")
                if previous:
                    self.register_key(previous)
        prefs.save("hb_hotkey",self.hotkey)

    def nativeEvent(self,kind,message):
        if kind in (b"windows_generic_MSG",b"windows_dispatcher_MSG"):
            msg=wintypes.MSG.from_address(int(message))
            if msg.message==0x312 and msg.wParam==0x4B18:
                self.control("show",True)
                return True,0
        return super().nativeEvent(kind,message)

    def _build_headless_panel(self):
        panel=super()._build_headless_panel()
        row=QHBoxLayout()
        for text,act in (("Tout masquer","hide"),("Tout afficher","show")):
            row.addWidget(button(text, partial(self.control,act,True)))
        key=QComboBox()
        key.addItem(self.tr2("Raccourci désactivé","Shortcut off"),"")
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            key.addItem("Ctrl + Alt + "+letter,letter)
        key.setCurrentIndex(max(0,key.findData(self.hotkey)))
        def bind(i):
            self.register_key(key.itemData(i))
            key.setCurrentIndex(max(0,key.findData(self.hotkey)))
            if key.currentIndex()!=i:
                QMessageBox.warning(self,"HELBLOX",self.tr2("Raccourci indisponible.","Shortcut unavailable."))
        key.activated.connect(bind)
        row.addWidget(key)
        self.head_count=QLabel()
        panel.layout().insertWidget(1,self.head_count)
        panel.layout().insertLayout(1,row)
        return panel

    def _on_headless_update(self,rows):
        super()._on_headless_update(rows)
        manager=self._headless_manager
        if not manager or self.testing:
            return
        mapping={r["pid"]:r["username"].casefold() for r in rows if r.get("username")}
        live={k[0]:k[1] for k in inventory() if k[2]}
        mapping={pid:name for pid,name in mapping.items() if pid in live and list(mapping.values()).count(name)==1}
        self.identity_birth={pid:live[pid] for pid in mapping}
        for pid,name in mapping.items():
            if pid in self.queued_visibility:
                birth,desired=self.queued_visibility.pop(pid)
                if any(k[0]==pid and k[1]==birth for k in inventory()):
                    self.intent[name]=desired
            if self.bound.get(name)!=pid:
                if name in self.intent:
                    manager.set_hidden(pid,self.intent[name])
                self.bound[name]=pid
            else:
                self.intent[name]=manager.is_hidden(pid)
        if mapping!=self.placement.identities:
            for index,key in enumerate(self.placement.goal):
                if key[0] in mapping:
                    self.placement.slots.setdefault(mapping[key[0]],self.placement.ranks.get(key[:2],index))
            self.placement.identities=mapping
            self.watch.signature=None

    def _on_rejoin_status(self,account,status):
        super()._on_rejoin_status(account,status)
        kind=status.split(" ")[0].strip(":")
        if kind in ("ACTIVE","INACTIVE","Rejoining...","STOPPED","ERROR"):
            self.event_log("Auto-Rejoin : "+kind)
            self.history.append(kind)
            self.history=self.history[-12:]
            self.ar_history.setText("   ·   ".join(self.history[-4:]))

    def _on_launch_and_refresh(self,result):
        self.event_log("Launch request sent" if result else "Launch request failed")
        self.launch_state.setText(self.tr2("Demande envoyée","Request sent") if result else self.tr2("Échec","Failed"))
        super()._on_launch_and_refresh(result)

    def _build_auto_rejoin_panel(self):
        panel = super()._build_auto_rejoin_panel()
        self.ar_history=QLabel()
        panel.layout().addWidget(self.ar_history)
        actions=QHBoxLayout()
        for text,action in (("Start",self._ar_on_start),("Stop",self._ar_on_stop),("Edit",self._ar_on_edit)):
            actions.addWidget(button(text,action))
        panel.layout().addLayout(actions)
        panel.layout().insertWidget(1, self.card(
            "Surveillance par compte   ·   Arrêtez la surveillance avant de quitter volontairement une partie. "
            "Tout arrêter ne ferme pas les clients."))
        return panel

    def _build_multi_roblox_panel(self):
        panel = super()._build_multi_roblox_panel()
        self.launch_state=QLabel()
        self.multi_metrics=QLabel()
        panel.layout().insertWidget(1,self.multi_metrics)
        panel.layout().insertWidget(2,self.launch_state)
        # Retain only the tested configuration in the HELBLOX surface.
        for item in (self._mr_handle64_radio,self._mr_h64_status_lbl,self._mr_dl_btn):
            item.hide()
        for label in panel.findChildren(QLabel):
            if label.text().startswith("Allows multiple"):
                label.setText(self.tr2("Sélectionnez les comptes puis la destination.","Select accounts and destination."))
            if label.text()=="Handle64:":
                label.hide()
        row = QHBoxLayout()
        row.addWidget(QLabel("Intervalle entre demandes de lancement"))
        delay = QDoubleSpinBox()
        delay.setRange(0,300)
        delay.setSuffix(" s")
        delay.setValue(account_actions.get_launch_delay_seconds())
        delay.editingFinished.connect(lambda:prefs.save("launch_delay_seconds",delay.value()))
        row.addWidget(delay)
        panel.layout().insertLayout(panel.layout().count()-1,row)
        card = self.card("Dans Comptes, sélectionnez les profils avec Ctrl ou Maj puis choisissez la destination. "
                         "Les vérifications Roblox sont manuelles.")
        panel.layout().insertWidget(panel.layout().count()-1,card)
        panel.layout().insertWidget(panel.layout().count()-1,button("Accounts",partial(self.go,"Accounts")))
        return panel

    def _build_console_panel(self):
        panel = super()._build_console_panel()
        line = QHBoxLayout()
        self.level = QComboBox()
        self.level.addItems(["ALL","INFO","SUCCESS","WARNING","ERROR","SYSTEM"])
        self.query = QLineEdit()
        self.query.setPlaceholderText("Filtrer les événements de la session")
        self.pause_log = QCheckBox("Pause")
        self.follow_log = QCheckBox("Défilement")
        self.follow_log.setChecked(True)
        for control in (self.level, self.query, self.pause_log, self.follow_log):
            line.addWidget(control)
        self.query.textChanged.connect(self.filter_console)
        self.level.currentIndexChanged.connect(self.filter_console)
        self.pause_log.toggled.connect(self._drain_console_queue)
        line.addWidget(button("Exporter TXT",self.export_log))
        panel.layout().insertLayout(1,line)
        return panel

    def filter_console(self, *_):
        doc = self._console_view.document()
        level = self.level.currentText()
        query = self.query.text().casefold()
        block = doc.begin()
        while block.isValid():
            text = block.text()
            severity = next((name for name in ("INFO","SUCCESS","WARNING","ERROR")
                             if f"[{name}]" in text), "SYSTEM")
            block.setVisible((level=="ALL" or level==severity) and query in text.casefold())
            block = block.next()
        doc.markContentsDirty(0,doc.characterCount())
        self._console_view.viewport().update()

    def _drain_console_queue(self, *_):
        if not hasattr(self,"pause_log") or self.pause_log.isChecked():
            return
        scrollbar = self._console_view.verticalScrollBar()
        position = scrollbar.value()
        super()._drain_console_queue()
        if self.level.currentIndex() or self.query.text():
            self.filter_console()
        if not self.follow_log.isChecked():
            scrollbar.setValue(position)

    def export_log(self):
        path,_ = QFileDialog.getSaveFileName(self,"Événements HELBLOX","HELBLOX.txt","Texte (*.txt)")
        if not path:
            return
        try:
            with open(path,"x",encoding="utf-8") as file:
                block = self._console_view.document().begin()
                while block.isValid():
                    # Restrict exports to local, fixed-format HELBLOX events.
                    if block.isVisible() and "[INFO] HELBLOX · " in block.text():
                        file.write(diagnostics.redact(block.text())+"\n")
                    block = block.next()
        except OSError:
            QMessageBox.warning(self,"Export","Choisissez un nouveau fichier accessible.")

    def _build_title_bar(self):
        bar = super()._build_title_bar()
        self.title_strip=bar
        bar.findChild(QLabel, "titleText").setText("HELBLOX")
        bar.setFixedHeight(38)
        maximize = button("□", lambda: self.showNormal() if self.isMaximized() else self.showMaximized())
        maximize.setObjectName("titleButton")
        bar.layout().insertWidget(bar.layout().count()-1, maximize)
        return bar

    def _build_nav_panel(self):
        # Retain the original navigation model for native callbacks.
        self.engine_nav = super()._build_nav_panel()
        self.engine_nav.setParent(self)
        self.engine_nav.hide()
        panel = QFrame()
        panel.setObjectName("navPanel")
        panel.setFixedWidth(186)
        box = QVBoxLayout(panel)
        box.setSpacing(5)
        self.logo = SolarMark()
        box.addWidget(self.logo,1)
        for label, icon in zip(self.pages,("home","accounts","heart","power","windows","sliders","shield")):
            btn = button(label, partial(self.go, label))
            btn.setObjectName("navTab")
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setMinimumHeight(36)
            theme_runtime.bind_icon(btn, icon)
            self.nav[label] = btn
            box.addWidget(btn)
        box.addStretch()
        self.stop_button=button("",self.stop_all_players)
        self.stop_button.setObjectName("stopAll")
        self.stop_button.setEnabled(False)
        box.addWidget(self.stop_button)
        self.signature=button("Developed by rÿxeï.", lambda: QDesktopServices.openUrl(QUrl(CREDIT)))
        box.addWidget(self.signature)
        return panel

    def go(self,name):
        scene=About(self,lambda:self.logo.art,"#"+THEMES[self.palette_id][2].split()[-1],CREDIT)
        self.custom[name]=scene
        self._page_stack.addWidget(scene)
        self._page_stack.setCurrentWidget(scene)
        self.cadence()

    def heading(self, text):
        title = QLabel(text)
        title.setObjectName("hbTitle")
        return title

    def set_theme(self, index, save=True):
        self.palette_id = index
        for i, pick in enumerate(self.theme_choices):
            pick.setChecked(i == index)
        if save:
            prefs.save("hb_theme", index)
        theme = self._theme_manager.theme.clone()
        theme.background = Background()
        for key, value in zip(ROLES, THEMES[index][2].split()):
            theme.set_color(key, "#"+value)
        self._theme_manager.apply(theme)
        if "About" in self.custom:
            page=self.custom.pop("About")
            self._page_stack.removeWidget(page)
            page.deleteLater()
        c = theme.colors
        self.centralWidget().setStyleSheet(f"""
            QPushButton, QCheckBox, QRadioButton, QLineEdit, QComboBox, QDoubleSpinBox, QTableWidget {{
                font-family: "Segoe UI";font-weight: normal;font-size:13px;
            }}
            QLabel#hbTitle {{font-family: Oxanium;font-weight:bold;font-size:24px;color:{c['NOTE']};padding:8px;}}
            QLabel#hbCard {{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {c['INPUT']},stop:1 {c['PANEL']});
                border:1px solid {c['LINE']};border-radius:11px;padding:18px;font-family:"Segoe UI";font-size:16px;color:{c['TEXT']};}}
            QToolButton#preview, QPushButton#profile, QPushButton#hbMode {{
                background:{c['PANEL']};color:{c['TEXT']};border:1px solid {c['LINE']};
                border-radius:9px;padding:8px;font-family:"Segoe UI";font-size:14px;}}
            QToolButton#preview:checked, QPushButton#profile:checked, QPushButton#hbMode {{
                background:{c['SELECT']};color:{c['NOTE']};border:1px solid {c['ACCENT']};}}
            QToolButton#preview:hover, QPushButton#profile:hover {{border-color:{c['NOTE']};}}
            QPushButton#navTab {{padding:8px;text-align:left;border-radius:6px;}}
            QPushButton#navTab:checked {{background:{c['SELECT']};color:{c['NOTE']};border-left:3px solid {c['ACCENT']};}}
            QTableWidget {{border:1px solid {c['LINE']};background:{c['PANEL']};color:{c['TEXT']};gridline-color:{c['LINE']};}}
            QHeaderView::section {{background:{c['INPUT']};color:{c['NOTE']};padding:8px;border:none;}}
        """)
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if hasattr(self,"smart") and hasattr(self.smart,"apply_btn"):
            self.smart.apply_btn.setStyleSheet(f"QPushButton#hbApply{{background:{c['ACCENT']};color:{c['BG']};font-weight:bold;border-radius:8px;}}")
        self.logo.index=index
        if self.logo.art.isNull() or self.logo.property("artIndex")!=index:
            self.logo.art=image(self.root,index)
            self.logo.setProperty("artIndex",index)
        self.logo.update()
        for item in self.findChildren(QPushButton,"preset"):
            self.style_preset(item)

    def style_preset(self, item):
        c=self._theme_manager.colors
        item.setStyleSheet(f"""
            QPushButton {{min-height:70px; max-height:100px; padding:6px 9px;
                border-radius:12px; border:1px solid {c['LINE']};
                font-family:Oxanium;font-size:14px;color:{c['NOTE']};
                background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {c['INPUT']},stop:1 {c['PANEL']});}}
            QPushButton:hover {{border-color:{c['ACCENT']};background:{c['SELECT']};}}
            QPushButton:pressed {{background:{c['PRESSED']};}}
        """)

    def mode_button(self):
        b = button("", self.toggle)
        b.setObjectName("hbMode")
        self.update_mode_label(b)
        return b

    def update_mode_label(self, b):
        b.setText("Performance   ·   10 s" if self.fast else "Normal   ·   1 s")

    def toggle(self):
        self.set_mode(not self.fast)

    def set_mode(self, fast):
        self.fast = fast
        prefs.save("hb_fast", self.fast)
        self.configure_mode()
        self.event_log("Mode Performance" if self.fast else "Mode Normal")

    def configure_mode(self):
        from PySide6.QtGui import QPixmapCache
        QPixmapCache.setCacheLimit(1024 if self.fast else 4096)
        self.lock_timer.setInterval(850 if self.fast else 200)
        self.watch_timer.setInterval(2000 if self.fast else 1200)
        self._animations_on = not self.fast and self.effects != 2 and motion.animations_enabled(prefs.load())
        for fast, choice in self.mode_choices:
            choice.setChecked(self.fast == fast)
        for controller in QApplication.instance().findChildren(motion.MotionFilter):
            controller.animate = self._animations_on
        for effect in self.findChildren(motion.ButtonMotion):
            effect.animate = self._animations_on
            if not self._animations_on:
                effect._hover_animation.stop()
                effect._press_animation.stop()
                effect._set("hover",0.)
                effect._set("press",0.)
        for b in self.findChildren(QPushButton, "hbMode"):
            self.update_mode_label(b)
        self.cadence()

    def _enable_system_tray(self):
        result = super()._enable_system_tray()
        if result and self._tray_menu and not self._tray_menu.property("hb"):
            self._tray_menu.setProperty("hb", True)
            self._tray_icon.setToolTip("HELBLOX")
            group = QActionGroup(self._tray_menu)
            for fast, name in enumerate(("Normal","Performance")):
                action = self._tray_menu.addAction(name)
                action.setCheckable(True)
                group.addAction(action)
                action.setChecked(self.fast == bool(fast))
                action.triggered.connect(lambda _, value=bool(fast):self.set_mode(value))
                self.mode_choices.append((bool(fast),action))
        return result

    def _disable_system_tray(self):
        self.mode_choices = [(fast,choice) for fast,choice in self.mode_choices if isinstance(choice,QPushButton)]
        super()._disable_system_tray()

    def showEvent(self, e):
        super().showEvent(e)
        self.cadence()

    def hideEvent(self, e):
        super().hideEvent(e)
        if hasattr(self, "timer"):
            if hasattr(self,"pulse"):self.pulse.stop()
            self.visual_timer.stop()
            if hasattr(self,"smart"):
                self.smart.sync_timer()
            self.timer.stop()
            self.samples.clear()
            self.logo.animate(False, False)
            if "About" in self.custom:
                self.custom["About"].sync()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == e.Type.WindowStateChange:
            self.cadence()
        elif e.type() == e.Type.ActivationChange and hasattr(self,"timer"):
            # Suspend visual work only; keep rejoin and placement independent.
            about=self.custom.get("About")
            if about is not None and about.isVisible():
                about.sync()
            self.logo.animate(self.isActiveWindow() and not self.isMinimized()
                              and self._animations_on and self._page_stack.currentWidget() is not about,
                              self.effects == 1)

    def card(self, text):
        label = QLabel(text)
        label.setObjectName("hbCard")
        label.setWordWrap(True)
        return label

    def grid_options(self):
        from layout import devices
        device=prefs.get("hb_display","")
        monitor=int(prefs.get("hb_monitor",-1))
        if device:
            ids=devices()
            monitor=ids.index(device) if device in ids else 0
        if monitor>=len(devices()):monitor=0
        return dict(monitor=monitor,full=bool(prefs.get("hb_full",False)))

    def arrange(self, **options):
        if self.testing:
            return
        if (self.auto_grid or self.lock_size) and (options.get("size") or options.get("restore")):
            QMessageBox.information(self,"MultiView",self.tr2("Désactivez la grille et le verrou.","Disable grid and lock first."))
            return
        try:
            if not options.get("size") and not options.get("restore"):
                options.update(self.grid_options())
                if self.auto_grid:
                    options.pop("selected",None)
            self.watch.clear()
            self.watch.signature=None
            n=self.placement.apply(**options)
            self.event_log(f"MultiView : {n} demande(s)")
            self.verify_grid(options)
        except Exception as e:
            QMessageBox.warning(self,"MultiView",str(e))

    def verify_grid(self,options,retry=True):
        self.grid_epoch+=1
        epoch=self.grid_epoch
        goal=self.placement.goal
        def readback():
            if epoch!=self.grid_epoch or goal is not self.placement.goal:
                return
            try:
                grid=not options.get("size") and not options.get("restore")
                self.placement.verify(grid and retry)
                if grid and retry:
                    self.verify_grid(options,False)
                    return
            except Exception as e:
                self.placement.note=type(e).__name__
            self.event_log("MultiView · "+self.placement.note)
            if hasattr(self,"grid_note"):
                self.grid_note.setText(self.placement.note)
            if hasattr(self,"size_note") and options.get("size"):
                self.size_note.setText(self.placement.note)
        QTimer.singleShot(380 if retry else 600,readback)

    def check_windows(self):
        try:
            if self.watch.update(self.auto_grid,self.lock_size,**self.grid_options()):
                self.verify_grid(self.grid_options())
        except Exception as e:
            self.placement.note=str(e)
            self.event_log("MultiView : "+type(e).__name__)

    def change_effects(self, value):
        self.effects = value
        prefs.save("hb_effects",value)
        self.configure_mode()

