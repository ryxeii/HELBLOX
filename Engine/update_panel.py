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
        self.outcome=prefs.get("hb_update_outcome","")
        if not owner.testing and prefs.get("hb_update_target")==updates.VERSION:
            self.outcome="current"
            prefs.save("hb_update_outcome","current")
            prefs.save("hb_update_target","")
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
        self.message=QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.bar=QProgressBar()
        layout.addWidget(self.bar)
        box.addWidget(frame)
        self.refresh()

    def refresh(self):
        if self.owner.current!="Settings" or not hasattr(self,"bar"):return
        t=self.owner.t
        def stamp(value):
            return datetime.fromtimestamp(value).strftime("%d/%m/%Y %H:%M:%S") if value else t("jamais","never")
        self.last_label.setText(t("Dernière tentative : ","Last attempt: ")+stamp(self.last())+"\n"+
            t("Dernière réussite : ","Last success: ")+stamp(prefs.get("hb_update_success",0)))
        messages={"check":("Vérification en cours…","Checking for updates…"),
                  "download":("Téléchargement…","Downloading…"),
                  "current":("Votre logiciel est à jour.","Your software is up to date."),
                  "available":("Nouvelle version disponible.","An update is available."),
                  "error":("Impossible de vérifier les mises à jour.","Unable to check for updates."),
                  "network":("Téléchargement interrompu.","Download interrupted."),
                  "security":("Échec du contrôle de sécurité.","Security verification failed.")}
        self.message.setText(t(*messages.get(self.busy or self.outcome,("",""))))
        self.check_button.setEnabled(not self.busy)
        self.bar.setVisible(bool(self.busy))
        self.progress(self.value)

    def progress(self,n):
        self.value=n
        if self.owner.current=="Settings" and hasattr(self,"bar"):
            self.bar.setMaximum(0 if self.busy=="check" or n<0 else 100)
            self.bar.setValue(max(0,n))

    def run(self,kind,fn,manual=True):
        self.busy=kind
        self.value=0
        self.refresh()
        def work():
            try:result=fn()
            except ValueError:result="security"
            except Exception:result=False
            try:self.finished.emit(kind,result,manual)
            except RuntimeError:pass
        threading.Thread(target=work,daemon=True).start()

    def check(self,manual=True):
        if self.busy:return
        prefs.save("hb_update_last",int(time.time()))
        self.run("check",updates.latest,manual)

    def done(self,kind,result,manual):
        self.busy=False
        if result=="security":self.outcome="security"
        elif result is False:self.outcome="error" if kind=="check" else "network"
        elif kind=="check":
            self.outcome="available" if result else "current"
            prefs.save("hb_update_success",int(time.time()))
        prefs.save("hb_update_outcome",self.outcome)
        self.refresh()
        w=self.owner
        t=w.t
        if result is False or result=="security":
            if manual and w.current!="Settings":w.toast(t("Échec de la mise à jour","Update failed"))
            return
        if kind=="download":
            if w.busy or w.waiting or w.gate.pending or w.stopping or w.retrying:
                w.toast(t("Attendez la fin des lancements ou reconnexions","Wait for launches or reconnects to finish"))
                return
            try:
                import json
                prefs.save("hb_update_target",json.loads((result/"release.json").read_bytes())["version"])
                updates.handoff(result)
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
        form.addRow(QLabel(t("HELBLOX redémarrera après installation.","HELBLOX will restart after installation.")))
        from PySide6.QtWidgets import QDialogButtonBox
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t("Mettre à jour","Update"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(t("Plus tard","Later"))
        form.addRow(buttons)
        if d.exec():
            w.go("Settings")
            self.run("download",lambda:updates.download(result,self.amount.emit))
            w.custom["Settings"].ensureWidgetVisible(self.bar)
