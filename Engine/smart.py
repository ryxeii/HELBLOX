# SPDX-License-Identifier: GPL-3.0-only
"""Global estimates only. Never attribute system GPU counters to individual PIDs."""
import winreg
import psutil
import win32pdh as pdh
import ctypes
from time import monotonic
from PySide6.QtWidgets import QComboBox,QHBoxLayout,QLabel,QSpinBox
from PySide6.QtCore import QTimer,QSignalBlocker
import graphics
from features import settings_store as prefs

G=1024**3
PROFILES=((15,1),(30,3),(60,5),(120,8))


def recommend(threads,vram,available,reserve,rss,count,selected,cpu,gpu,goal):
    cost=max(.65,rss/max(count,1)) if count else 1.05
    capacity=max(0,count+int((available-reserve)//cost))
    demand=max(1,count,selected)
    strength=min(1.7,max(.45,threads/16)**.5*(min(1.6,vram/8)**.35 if vram else 1))
    pressure=max(cpu,gpu or 0)
    tight=demand>capacity or pressure>=88
    load=demand/strength*(1.55,1,.65)[goal]*(1.6 if pressure>70 else 1)
    tier=0 if tight or load>5 else 1 if load>2.7 else 2 if load>1 or goal!=2 else 3
    return PROFILES[tier],capacity,tight


def adapter():
    best=(0,"—")
    for i in range(16):
        try:
            path=r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"+f"\\{i:04}"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path) as k:
                name=winreg.QueryValueEx(k,"DriverDesc")[0]
                try:
                    size=winreg.QueryValueEx(k,"HardwareInformation.qwMemorySize")[0]/G
                except (OSError,TypeError):
                    size=0
                best=max(best,(size,name))
        except OSError:
            continue
    return best


class Meter:
    def __init__(self):
        self.vram,self.name=adapter()
        self.query=None
        self.last=0
        self.value=None
        self.own=psutil.Process()
        self.own.cpu_percent()
        psutil.cpu_percent()
        try:
            self.query=pdh.OpenQuery()
            self.counter=ctypes.c_void_p()
            if ctypes.windll.pdh.PdhAddEnglishCounterW(ctypes.c_void_p(int(self.query)),
                    r"\GPU Engine(*)\Utilization Percentage",None,ctypes.byref(self.counter)):
                raise ValueError()
            pdh.CollectQueryData(self.query)
        except Exception:
            self.query=None

    def gpu(self):
        if self.query and monotonic()-self.last>1:
            self.last=monotonic()
            try:
                pdh.CollectQueryData(self.query)
                values=pdh.GetFormattedCounterArray(self.counter.value,pdh.PDH_FMT_DOUBLE)
                engines={}
                for name,val in values.items():
                    key=name.partition("luid_")[2]
                    if key:
                        engines[key]=engines.get(key,0)+val
                self.value=min(100,max(engines.values()))
            except Exception:
                self.value=None
        return self.value

    def label(self):
        gpu=self.gpu()
        return "GPU PC "+("—" if gpu is None else f"{gpu:.0f}%")+" · VRAM "+(f"{self.vram:.1f} GiB" if self.vram else "—")


from PySide6.QtWidgets import QPushButton,QWidget,QVBoxLayout,QStackedWidget

from pathlib import Path
import os

PRESETS=(("Extreme Farm",854,480,15,1),("Ultra Farm",1280,720,15,1),
         ("Eco",1280,720,30,3),("Balanced",1920,1080,60,5),("Gaming",1920,1080,120,10))


def current():
    path=Path(os.environ["LOCALAPPDATA"])/"Roblox"/"GlobalBasicSettings_13.xml"
    try:
        if not path.is_symlink() and path.stat().st_size<=4000000:
            return graphics.read(path.read_bytes())
    except (OSError,ValueError,graphics.ET.ParseError):
        pass
    return None


def valid(pair):
    return isinstance(pair,list) and len(pair)==2 and all(type(i) is int for i in pair) and 1<=pair[0]<=999 and 1<=pair[1]<=10


class Smart:
    def __init__(self,host):
        self.host=host
        self.auto=bool(prefs.get("hb_smart",False))
        self.objective=int(prefs.get("hb_objective",1))
        self.margin=int(prefs.get("hb_reserve",4))
        self.pending=prefs.get("hb_pending",None)
        if not valid(self.pending):
            self.pending=None
        self.request=prefs.get("hb_requested",self.pending)
        if not valid(self.request):
            self.request=None
        self.candidate=None
        self.since=monotonic()
        self.status=""
        self.timer=QTimer(host)
        self.timer.timeout.connect(self.sample)
        self.timer.setInterval(15000)
        self.sync_timer()
        if self.pending and not host.testing:
            self.flush()

    def sync_timer(self):
        needed=bool(self.pending or self.auto or (hasattr(self,"pages") and self.pages.isVisible()
                     and not self.host.isMinimized()))
        if needed!=self.timer.isActive():
            if needed:
                self.timer.start()
            else:
                self.timer.stop()

    def queue(self,values):
        if not valid(values):
            raise ValueError()
        self.request=self.pending=values
        prefs.save("hb_requested",values)
        prefs.save("hb_pending",values)
        self.flush()

    def flush(self):
        if self.host.testing or not self.pending:
            return
        if current()==self.pending:
            self.status="saved"
            self.pending=None
            prefs.save("hb_pending",None)
            return
        if graphics.busy():
            self.status="busy"
            return
        try:
            graphics.change(self.host.data_dir,self.pending)
            self.status="saved"
            self.pending=None
            prefs.save("hb_pending",None)
        except RuntimeError as err:
            self.status="busy" if str(err)=="Busy" else "conflict"
        except (OSError,ValueError,graphics.ET.ParseError):
            self.status="error"

    def cancel(self):
        self.auto=False
        self.pending=None
        self.status="off"
        prefs.save("hb_pending",None)
        prefs.save("hb_smart",False)
        self.host.future_timer.stop()
        self.display()

    def restore(self):
        self.cancel()
        if self.host.testing:
            return
        try:
            graphics.change(self.host.data_dir)
            self.request=None
            prefs.save("hb_requested",None)
            self.status="saved"
        except Exception:
            self.status="restore"
        self.display()

    def add(self,box):
        self.tabs=[]
        row=QHBoxLayout()
        self.pages=QStackedWidget()
        for i in range(2):
            tab=QPushButton()
            tab.setCheckable(True)
            tab.setObjectName("navTab")
            tab.clicked.connect(lambda _,j=i:self.select(j))
            self.tabs.append(tab)
            row.addWidget(tab)
            page=QWidget()
            self.pages.addWidget(page)
            layout=QVBoxLayout(page)
            layout.setContentsMargins(0,0,0,0)
            if i==0:
                opts=QHBoxLayout()
                self.goal=QComboBox()
                self.goal.addItems(["","",""])
                self.goal.setCurrentIndex(self.objective)
                self.reserve=QSpinBox()
                self.reserve.setRange(1,64)
                self.reserve.setValue(self.margin)
                self.reserve.setSuffix(" GiB")
                opts.addWidget(self.goal,1)
                opts.addWidget(QLabel("RAM · Reserve"))
                opts.addWidget(self.reserve)
                layout.addLayout(opts)
                self.note=QLabel()
                self.note.setWordWrap(True)
                layout.addWidget(self.note)
            else:
                self.preset=QComboBox()
                for name,w,h,f,q in PRESETS:
                    self.preset.addItem(f"{name}     ·     {w} × {h}     ·     {f} FPS     ·     {q}/10")
                self.preset.addItem("Custom")
                layout.addWidget(self.preset)
                self.fields=[]
                opts=QHBoxLayout()
                saved=prefs.get("hb_optimizer_profile",[])
                if not isinstance(saved,list) or len(saved)!=4 or not all(type(v) is int for v in saved):
                    saved=list(PRESETS[0][1:])
                for val,lo,hi,suffix in zip(saved,(160,120,1,1),(7680,4320,999,10),(" px"," px"," FPS"," /10")):
                    spin=QSpinBox()
                    spin.setRange(lo,hi)
                    spin.setValue(val)
                    spin.setSuffix(suffix)
                    spin.valueChanged.connect(self.display)
                    opts.addWidget(spin)
                    self.fields.append(spin)
                layout.addLayout(opts)
                self.preset.setCurrentIndex(next((j for j,p in enumerate(PRESETS) if list(p[1:])==saved),5))
                self.preset.currentIndexChanged.connect(self.display)
        box.addLayout(row)
        box.addWidget(self.pages)
        self.selection=self.host.card("")
        box.addWidget(self.selection)
        self.apply_btn=QPushButton()
        self.apply_btn.setObjectName("hbApply")
        c=self.host._theme_manager.colors
        self.apply_btn.setStyleSheet(f"QPushButton#hbApply{{background:{c['ACCENT']};color:{c['BG']};font-weight:bold;border-radius:8px;}}")
        self.apply_btn.setMinimumHeight(42)
        self.apply_btn.clicked.connect(self.apply)
        box.addWidget(self.apply_btn)
        self.result=QLabel()
        self.result.setWordWrap(True)
        box.addWidget(self.result)
        self.host.size_note=QLabel()
        self.host.size_note.setWordWrap(True)
        box.addWidget(self.host.size_note)
        self.scope=QComboBox()
        self.scope.addItems([""]*4)
        self.scope.setCurrentIndex(3)
        box.addWidget(self.scope)
        row=QHBoxLayout()
        self.cancel_btn=QPushButton()
        self.restore_btn=QPushButton()
        self.cancel_btn.clicked.connect(self.cancel)
        self.restore_btn.clicked.connect(self.restore)
        row.addWidget(self.cancel_btn)
        row.addWidget(self.restore_btn)
        box.addLayout(row)
        self.goal.currentIndexChanged.connect(self.sample)
        self.reserve.valueChanged.connect(self.sample)
        self.translate()
        self.select(0 if self.auto else 1)
        self.sample()

    def translate(self):
        if not hasattr(self,"tabs"):
            return
        tr=self.host.tr2
        for b,name in zip(self.tabs,(tr("Automatique","Automatic"),tr("Manuel","Manual"))):
            b.setText(name)
        for i,name in enumerate((tr("Performances maximales","Maximum performance"),tr("Équilibre","Balanced"),tr("Qualité visuelle","Visual quality"))):
            self.goal.setItemText(i,name)
        for i,label in enumerate((tr("Fenêtres visibles","Visible windows"),tr("Sélection Dashboard","Dashboard selection"),
                                  tr("Fenêtres visibles et futures","Visible and future windows"),tr("Ne pas redimensionner","No resize"))):
            self.scope.setItemText(i,label)
        self.preset.setItemText(5,tr("Personnalisé","Custom"))
        self.apply_btn.setText(tr("Appliquer l’optimisation","Apply optimization"))
        self.restore_btn.setText(tr("Restaurer FPS et qualité","Restore FPS and quality"))
        self.cancel_btn.setText(tr("Désactiver auto / annuler l’attente","Disable auto / cancel pending"))
        self.display()

    def select(self,i):
        for j,b in enumerate(self.tabs):
            b.setChecked(i==j)
        self.pages.setCurrentIndex(i)
        if i==0 and hasattr(self,"preview"):
            self.sample()
        self.display()

    def values(self):
        if self.pages.currentIndex()==0:
            fps,q=self.preview
            return (*((854,480) if fps<=15 else (1280,720) if fps<=30 else (1920,1080)),fps,q)
        i=self.preset.currentIndex()
        return PRESETS[i][1:] if i<5 else tuple(spin.value() for spin in self.fields)

    def apply(self):
        h=self.host
        if h.testing or not hasattr(self,"preview"):
            return
        w,height,fps,q=self.values()
        self.auto=self.pages.currentIndex()==0
        self.objective=self.goal.currentIndex()
        self.margin=self.reserve.value()
        for k,v in (("hb_smart",self.auto),("hb_objective",self.objective),("hb_reserve",self.margin)):
            prefs.save(k,v)
        if not self.auto:
            prefs.save("hb_optimizer_profile",[w,height,fps,q])
        self.candidate=(fps,q)
        self.since=monotonic()
        self.queue([fps,q])
        h.future_timer.stop()
        scope=self.scope.currentIndex()
        if h.auto_grid or h.lock_size:
            # Even a stale scope or an old hb_grid_cap must not affect MultiView.
            self.display()
            return
        if scope==2:
            from layout import windows
            h.future_size=(w,height)
            h.future_seen=set(windows())
            h.future_timer.start()
        if scope!=3:
            h.resize_clients(w,height,h.selection() if scope==1 else None)
        else:
            h.size_note.clear()
        self.display()

    def display(self,*_):
        self.sync_timer()
        if not hasattr(self,"preview") or not hasattr(self,"result"):
            return
        tr=self.host.tr2
        for field in self.fields:
            field.setVisible(self.preset.currentIndex()==5 and (not (self.host.auto_grid or self.host.lock_size) or field in self.fields[2:]))
        w,h,f,q=self.values()
        grid=self.host.auto_grid or self.host.lock_size
        if getattr(self,"grid_active",None)!=grid:
            with QSignalBlocker(self.preset):
                for i,(name,width,height,fps,quality) in enumerate(PRESETS):
                    dims="" if grid else f"{width} × {height}   ·   "
                    self.preset.setItemText(i,f"{name}   ·   {dims}{fps} FPS   ·   {quality}/10")
        self.scope.setEnabled(not grid)
        self.scope.setVisible(not grid)
        if grid:
            self.host.size_note.setText(tr("MultiView gère la grille entière. Ce profil ne déplace aucune fenêtre.",
                                           "MultiView owns the full grid. This profile never moves windows."))
        elif getattr(self,"grid_active",False):
            self.host.size_note.clear()
        self.grid_active=grid
        target="" if grid else f"{w} × {h}    ·    "
        self.selection.setText((tr("Recommandation","Recommendation") if not self.pages.currentIndex() else tr("Cible","Target"))+
            f"    {target}{f} FPS    ·    {q}/10\n"+
            (tr("Plafond inférieur à 60 FPS non garanti. ","Cap below 60 FPS not guaranteed. ") if f<60 else "")+
            tr("Rendu interne indépendant indisponible.","Independent rendering resolution unavailable."))
        def fmt(pair):
            return f"{pair[0]} FPS · {pair[1]}/10" if pair else "—"
        states={"busy":tr("En attente de fermeture Player / Studio","Waiting for Player / Studio exit"),
                "saved":tr("Préférence relue · prochain lancement","Read back · next launch"),
                "conflict":tr("Conflit XML · écriture bloquée","XML conflict · write blocked"),
                "error":tr("Préférence inaccessible / non prise en charge","Preference unavailable / unsupported"),
                "off":tr("Automatique désactivé","Automatic mode disabled"),
                "restore":tr("Restauration impossible : client actif, conflit ou sauvegarde absente","Restore failed: busy, conflict or no backup")}
        stored=current() if not self.host.testing else None
        status=states.get(self.status,"")
        if valid(self.request) and stored!=self.request and not self.pending:
            status=tr("Écart : préférence modifiée ou indisponible","Mismatch: preference changed or unavailable")
        self.result.setText((tr("Auto actif","Auto active") if self.auto else tr("Auto inactif","Auto inactive"))+"   ·   "+tr("Demande globale : ","Global request: ")+fmt(self.request)+
            "   ·   "+tr("Enregistré : ","Saved: ")+fmt(stored)+"\n"+(status+"   ·   " if status else "")+
            tr("En jeu : non vérifié (Échap / Paramètres / Manuel)","In game: unverified (Esc / Settings / Manual)"))
        self.cancel_btn.setEnabled(bool(self.auto or self.pending))

    def sample(self,*_):
        self.sync_timer()
        try:
            self.update()
        except (OSError,psutil.Error,ValueError) as err:
            if hasattr(self,"note"):
                self.note.setText(type(err).__name__)

    def update(self):
        from layout import inventory
        h=self.host
        visible=hasattr(self,"note") and self.note.isVisible()
        if self.pending:
            self.flush()
        if not self.auto and not visible and (not hasattr(self,"pages") or hasattr(self,"preview")):
            if hasattr(self,"result") and self.result.isVisible():
                self.display()
            return
        procs=inventory()
        count=sum(bool(k[2]) for k in procs)
        rss=sum(p.memory_info().rss for k,(p,_) in procs.items() if k[2])/G
        mem=psutil.virtual_memory()
        m=h.meter
        selected=max(len(h.selection()),len(h._account_list.selectedItems()))
        cpu=psutil.cpu_percent()
        def suggest(reserve,goal):
            return recommend(psutil.cpu_count() or 1,m.vram,mem.available/G,reserve,rss,count,selected,cpu,m.gpu(),goal)
        target,cap,tight=suggest(self.margin,self.objective)
        now=monotonic()
        if self.auto and not h.testing and (count or selected):
            if target!=self.candidate:
                self.since=now
                self.candidate=target
            elif now-self.since>=30 and list(target)!=self.request:
                self.queue(list(target))
        if hasattr(self,"note"):
            self.preview,cap,tight=suggest(self.reserve.value(),self.goal.currentIndex())
            tr=h.tr2
            reason=tr("Ressources faibles : réduire la charge","Low resources: reduce load") if tight else (
                tr("Priorité à la marge disponible","Prioritize headroom") if self.preview[0]<=30 else tr("Marge disponible pour la fluidité","Headroom for smoother motion"))
            self.note.setText(f"{m.name} · {m.label()} · CPU {cpu:.0f}% · RAM {mem.available/G:.1f}/{mem.total/G:.1f} GiB\n"
                +f"{count} instances · "+tr("capacité estimée","estimated capacity")+f" ≈ {cap} · {reason}")
            self.display()
