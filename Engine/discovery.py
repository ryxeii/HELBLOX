# SPDX-License-Identifier: GPL-3.0-only
"""Unauthenticated public name search. Never send the manual link fields."""
import hashlib,json,re,threading,time,uuid
from urllib.parse import urlsplit
from PySide6.QtCore import Signal,QTimer,Qt,QSize
from PySide6.QtGui import QIcon,QPixmap
from PySide6.QtWidgets import QListWidget,QListWidgetItem,QLineEdit
from vault import replace

def query(text):
    text=" ".join(text.split())
    if not 2<=len(text)<=72 or text.isdecimal() or re.search(r"[:/\\?&=%@]|roblox\.com|privateServerLinkCode",text,re.I):return ""
    return text

def lookup(folder,text):
    import requests
    text=query(text)
    if not text:return []
    path=folder/(hashlib.sha256(text.casefold().encode()).hexdigest()+".json")
    items=[]
    try:
        if path.stat().st_size<32000:items=json.loads(path.read_bytes())
        if time.time()-path.stat().st_mtime<86400:return items
    except (OSError,ValueError):pass
    try:
        r=requests.get("https://apis.roblox.com/search-api/omni-search",
            params=dict(searchQuery=text,pageType="all",sessionId=str(uuid.uuid4())),timeout=6)
        r.raise_for_status()
        found={}
        for group in r.json()["searchResults"]:
            if group.get("contentGroupType")!="Game":continue
            for game in group.get("contents",[]):
                pid=str(game.get("rootPlaceId",""))
                universe=str(game.get("universeId",""))
                if not pid.isdecimal() or not universe.isdecimal() or not game.get("name"):continue
                found.setdefault(pid,[pid,universe,str(game["name"])[:110],str(game.get("creatorName") or "")[:65]])
            if len(found)>=8:break
        items=list(found.values())[:8]
        folder.mkdir(parents=True,exist_ok=True)
        replace(path,json.dumps(items).encode())
        for old in sorted(folder.glob("*.json"),key=lambda f:f.stat().st_mtime,reverse=True)[48:]:
            if re.fullmatch("[a-f0-9]{64}",old.stem):old.unlink(missing_ok=True)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        if not items:raise
    return items

def icons(folder,items):
    import requests
    missing={}
    for pid,uid,*_ in items:
        if not uid.isdecimal():continue
        path=folder/(uid+".png")
        if path.exists() and time.time()-path.stat().st_mtime<604800:
            yield pid,path.read_bytes()
        else:missing[uid]=(pid,path)
    if not missing:return
    r=requests.get("https://thumbnails.roblox.com/v1/games/icons",
        params=dict(universeIds=",".join(missing),size="256x256",format="Png"),timeout=5)
    for result in r.json()["data"]:
        url=result.get("imageUrl") or ""
        if not url.startswith("https://") or not (urlsplit(url).hostname or "").endswith(".rbxcdn.com"):continue
        pid,path=missing[str(result["targetId"])]
        with requests.get(url,timeout=4,allow_redirects=False,stream=True) as response:
            raw=response.raw.read(512001,decode_content=True)
        if len(raw)<=512000 and raw.startswith(b"\x89PNG"):
            replace(path,raw)
            yield pid,raw
    for old in sorted(folder.glob("*.png"),key=lambda f:f.stat().st_mtime,reverse=True)[96:]:
        if old.stem.isdecimal():old.unlink(missing_ok=True)

class Results(QListWidget):
    ready=Signal(int,object)
    image=Signal(int,str,bytes)

    def __init__(self,owner,form,place=None,name=None):
        super().__init__()
        self.generation=0
        self.setFixedHeight(129)
        self.setIconSize(QSize(43,43))
        self.hide()
        field=QLineEdit()
        t=owner.t
        field.setPlaceholderText(t("Rechercher par nom, ex. Rivals","Search by name, e.g. Rivals"))
        inline=place is None
        if inline:
            from PySide6.QtWidgets import QLabel,QHBoxLayout,QWidget,QPushButton
            from functools import partial
            field.setPlaceholderText(t("Rechercher un jeu...","Search for a game..."))
            field.setClearButtonEnabled(True)
            form.addWidget(field)
            form.addWidget(self)
            self.setIconSize(QSize(78,78))
            self.setFixedHeight(290)
        else:
            form.addRow(t("Recherche","Search"),field)
            form.addRow(self)
        timer=QTimer(self,singleShot=True,interval=480)
        folder=owner.data_dir/"public-search-hd"
        def changed(value):
            self.generation+=1
            self.hide()
            timer.stop()
            if inline:
                owner.recommendations.setVisible(not value.strip())
                self.clear()
                if value.strip():
                    self.addItem(t("Recherche…","Searching…") if query(value) else t("Saisissez un nom de jeu","Enter a game name"))
                    self.show()
            if query(value):timer.start()
        def search():
            n=self.generation
            text=query(field.text())
            def run():
                try:items=lookup(folder,text)
                except Exception:items=None
                try:
                    if n!=self.generation:return
                    self.ready.emit(n,items)
                    if items:
                        for pid,raw in icons(folder,items):
                            if n!=self.generation:return
                            self.image.emit(n,pid,raw)
                except Exception:return
            threading.Thread(target=run,daemon=True).start()
        def display(n,items):
            if n!=self.generation:return
            self.clear()
            self.rows={}
            if not items:
                self.addItem(t("Aucun résultat","No results") if items==[] else t("Recherche indisponible · saisie manuelle possible","Search unavailable · enter a link or ID"))
            for pid,uid,title,creator in items or []:
                item=QListWidgetItem(title+"\n"+creator+"  ·  "+pid,self)
                item.setData(Qt.ItemDataRole.UserRole,(pid,title))
                self.rows[pid]=item
                if inline:
                    item.setSizeHint(QSize(0,86))
                    tools=QWidget()
                    line=QHBoxLayout(tools)
                    line.addStretch()
                    for text,star in [("+",False),("☆",True)]:
                        b=QPushButton(text)
                        b.setToolTip(t("Ajouter aux favoris","Add to favorites") if star else t("Ajouter à Mes jeux","Add to My games"))
                        b.setEnabled(not any(g["place"]==pid for g in owner.games.values()))
                        b.clicked.connect(partial(owner.add_result,pid,title,star))
                        line.addWidget(b)
                    tools.setStyleSheet("QWidget {background:transparent}")
                    self.setItemWidget(item,tools)
            self.show()
        def icon(n,pid,raw):
            if n!=self.generation or pid not in self.rows:return
            pix=QPixmap()
            if pix.loadFromData(raw):self.rows[pid].setIcon(QIcon(pix))
        def choose(item):
            data=item.data(Qt.ItemDataRole.UserRole)
            if data:
                place.setText(data[0])
                name.setText(data[1])
                field.clear()
                changed("")
                place.setFocus()
        field.textEdited.connect(changed)
        timer.timeout.connect(search)
        self.ready.connect(display)
        self.image.connect(icon)
        if inline:return
        self.itemClicked.connect(choose)
        self.itemActivated.connect(choose)
        self.destroyed.connect(timer.stop)
