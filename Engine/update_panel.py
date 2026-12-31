# SPDX-License-Identifier: GPL-3.0-only
from datetime import datetime
import threading,time
from PySide6.QtCore import QObject,Signal,QTimer,Qt
from PySide6.QtWidgets import QFrame,QLabel,QVBoxLayout,QProgressBar,QTextBrowser
from features import settings_store as prefs
from shell import button
import updates

class Updater(QObject):
    finished=Signal(str,object,bool)
    amount=Signal(int)

    def __init__(self,owner):
        super().__init__(owner)
        self.owner=owner
        self.busy=False
        self.finished.connect(self.done)
        self.amount.connect(self.progress)
        self.value=0
        if not owner.testing:QTimer.singleShot(4500,self.automatic)

    def automatic(self):
        if prefs.get("hb_update_auto",False) and time.time()-self.last()>=43200:self.check(False)

    def last(self):
        try:return max(0,min(float(prefs.get("hb_update_last",0)),time.time()))
        except (ValueError,TypeError):return 0

    def panel(self,box,row,toggle):
        t=self.owner.t
        frame=QFrame(objectName="surface")
        layout=QVBoxLayout(frame)
        row(layout,QLabel(t("Mises à jour","Updates")+"  ·  HELBLOX "+updates.VERSION),None,
            toggle(t("Automatique","Automatic"),bool(prefs.get("hb_update_auto",False)),lambda on:prefs.save("hb_update_auto",on)))
        self.last_label=QLabel(objectName="muted")
        self.check_button=button(t("Rechercher une mise à jour","Check for updates"),lambda:self.check(True))
        row(layout,self.last_label,None,self.check_button)
        self.bar=QProgressBar()
        layout.addWidget(self.bar)
        box.addWidget(frame)
        self.refresh()

    def refresh(self):
        if self.owner.current!="Settings" or not hasattr(self,"bar"):return
        t=self.owner.t
        stamp=datetime.fromtimestamp(self.last()).strftime("%d/%m/%Y %H:%M") if self.last() else t("jamais","never")
        self.last_label.setText(t("Dernière vérification : ","Last check: ")+stamp)
        self.check_button.setEnabled(not self.busy)
        self.bar.setVisible(self.busy=="download")
        self.progress(self.value)

    def progress(self,n):
        self.value=n
        if self.owner.current=="Settings" and hasattr(self,"bar"):
            self.bar.setMaximum(0 if n<0 else 100)
            self.bar.setValue(max(0,n))

    def run(self,kind,fn,manual=True):
        self.busy=kind
        self.value=0
        self.refresh()
        def work():
            try:result=fn()
            except Exception:result=False
            try:self.finished.emit(kind,result,manual)
            except RuntimeError:pass
        threading.Thread(target=work,daemon=True).start()

    def check(self,manual=True):
        if self.busy:return
        if not updates.configured():
            if manual:self.owner.toast(self.owner.t("Mises à jour non configurées","Updates not configured"))
            return
        prefs.save("hb_update_last",int(time.time()))
        self.run("check",updates.latest,manual)

    def done(self,kind,result,manual):
        self.busy=False
        self.refresh()
        w=self.owner
        t=w.t
        if result is False:
            if manual:w.toast(t("Mise à jour indisponible ou non vérifiée","Update unavailable or unverified"))
            return
        if kind=="download":
            from layout import live_players
            if live_players() or w.busy or w.waiting or w.gate.pending:
                w.toast(t("Fermez vos sessions avant la mise à jour","Close sessions before updating"))
                return
            try:updates.handoff(result)
            except Exception:
                w.toast(t("Installation impossible","Cannot install update"))
                return
            w._exit_from_tray()
            return
        if not result:
            if manual:w.toast(t("HELBLOX est à jour","HELBLOX is up to date"))
            return
        meta=result[0]
        d,form,buttons=w.editor(t("Mise à jour","Update"))
        form.addRow(t("Version actuelle","Current version"),QLabel(updates.VERSION))
        form.addRow(t("Nouvelle version","New version"),QLabel(meta["version"]))
        notes=QTextBrowser()
        notes.setPlainText(str(meta.get("notes_en" if w.language.english else "notes_fr",""))[:5000])
        form.addRow(t("Nouveautés","What's new"),notes)
        form.addRow(QLabel(t("HELBLOX se fermera pour l’installation.","HELBLOX will close to install.")))
        from PySide6.QtWidgets import QDialogButtonBox
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t("Mettre à jour","Update"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(t("Plus tard","Later"))
        form.addRow(buttons)
        if d.exec():
            w.go("Settings")
            self.run("download",lambda:updates.download(result,self.amount.emit))
            w.custom["Settings"].ensureWidgetVisible(self.bar)
