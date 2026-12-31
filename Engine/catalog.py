# SPDX-License-Identifier: GPL-3.0-only
"""Verified against Roblox game pages, universe lookups and rootPlaceId on 2026-12-30/31."""
from urllib.parse import urlsplit
from time import time
import re
from vault import replace

PICKS={
    "127888232241302":("Anime Pixel Legends",10774764208,"https://www.roblox.com/games/127888232241302/Anime-Pixel-Legends"),
    "2753915549":("Blox Fruits",994732206,"https://www.roblox.com/games/2753915549/Blox-Fruits"),
    "4924922222":("Brookhaven RP",1686885941,"https://www.roblox.com/games/4924922222/Brookhaven-RP"),
    "920587237":("Adopt Me!",383310974,"https://www.roblox.com/games/920587237/Adopt-Me"),
    "142823291":("Murder Mystery 2",66654135,"https://www.roblox.com/games/142823291/Murder-Mystery-2"),
    "6516141723":("DOORS",2440500124,"https://www.roblox.com/games/6516141723/DOORS"),
    "1962086868":("Tower of Hell",703124385,"https://www.roblox.com/games/1962086868/Tower-of-Hell"),
    "189707":("Natural Disaster Survival",65241,"https://www.roblox.com/games/189707/Natural-Disaster-Survival"),
    "606849621":("Jailbreak",245662005,"https://www.roblox.com/games/606849621/Jailbreak"),
    "185655149":("Welcome to Bloxburg",88070565,"https://www.roblox.com/games/185655149/Welcome-to-Bloxburg"),
    "286090429":("Arsenal",111958650,"https://www.roblox.com/games/286090429/Arsenal"),
    "6872265039":("BedWars",2619619496,"https://www.roblox.com/games/6872265039/BedWars"),
    "17625359962":("RIVALS",6035872082,"https://www.roblox.com/games/17625359962"),
    "15101393044":("Dress To Impress",5203828273,"https://www.roblox.com/games/15101393044"),
    "126884695634066":("Grow a Garden",7436755782,"https://www.roblox.com/games/126884695634066"),
    "16732694052":("Fisch",5750914919,"https://www.roblox.com/games/16732694052"),
    "10449761463":("The Strongest Battlegrounds",3808081382,"https://www.roblox.com/games/10449761463"),
    "9872472334":("Evade",3647333358,"https://www.roblox.com/games/9872472334"),
    "13772394625":("Blade Ball",4777817887,"https://www.roblox.com/games/13772394625"),
    "1537690962":("Bee Swarm Simulator",601130232,"https://www.roblox.com/games/1537690962"),
    "6403373529":("Slap Battles",2380077519,"https://www.roblox.com/games/6403373529"),
    "4623386862":("Piggy",1516533665,"https://www.roblox.com/games/4623386862"),
    "69184822":("Theme Park Tycoon 2",31970568,"https://www.roblox.com/games/69184822"),
    "537413528":("Build A Boat For Treasure",210851291,"https://www.roblox.com/games/537413528"),
    "192800":("Work at a Pizza Place",47545,"https://www.roblox.com/games/192800"),
    "7041939546":("Catalog Avatar Creator",2711375305,"https://www.roblox.com/games/7041939546"),
    "735030788":("Royale High",321778215,"https://www.roblox.com/games/735030788"),
    "79546208627805":("99 Nights in the Forest",7326934954,"https://www.roblox.com/games/79546208627805"),
    "8737899170":("Pet Simulator 99!",3317771874,"https://www.roblox.com/games/8737899170"),
    "3260590327":("Tower Defense Simulator",1176784616,"https://www.roblox.com/games/3260590327"),
}

def covers(ids,folder,send,offline=False):
    """Only numeric public IDs leave this function. Never accept a user URL."""
    todo={}
    for pid in ids:
        if not re.fullmatch("[1-9][0-9]{0,18}",pid):continue
        path=folder/(pid+".png")
        try:
            if path.stat().st_size<=512000:
                raw=path.read_bytes()
                if raw.startswith(b"\x89PNG"):
                    send(pid,PICKS.get(pid,(pid,))[0],raw)
                    if time()-path.stat().st_mtime<604800:continue
        except OSError:pass
        if not offline:todo[pid]=path
    if not todo:return
    import requests
    def get(url,**params):
        r=requests.get(url,params=params,timeout=6)
        r.raise_for_status()
        return r.json()
    items={}
    for pid in todo:
        try:
            if pid in PICKS:title,universe,_=PICKS[pid]
            else:
                universe=int(get("https://apis.roblox.com/universes/v1/places/"+pid+"/universe")["universeId"])
                title=get("https://games.roblox.com/v1/games",universeIds=universe)["data"][0]["name"]
                send(pid,title,b"")
            items.setdefault(universe,[]).append((pid,title))
        except (requests.RequestException,KeyError,ValueError,TypeError,IndexError):continue
    for start in range(0,len(items),50):
        try:
            rows=get("https://thumbnails.roblox.com/v1/games/icons",universeIds=",".join(map(str,list(items)[start:start+50])),size="150x150",format="Png")["data"]
        except (requests.RequestException,KeyError,ValueError):continue
        for row in rows:
            try:
                url=row.get("imageUrl") or ""
                parsed=urlsplit(url)
                if parsed.scheme!="https" or not (parsed.hostname or "").endswith(".rbxcdn.com"):continue
                with requests.get(url,stream=True,allow_redirects=False,timeout=6) as result:
                    raw=result.raw.read(512001,decode_content=True)
                if len(raw)>512000 or not raw.startswith(b"\x89PNG"):continue
                for pid,title in items[row["targetId"]]:
                    send(pid,title,raw)
                    folder.mkdir(exist_ok=True,parents=True)
                    replace(todo[pid],raw)
            except (OSError,ValueError,KeyError,requests.RequestException):continue
    if folder.exists():
        for path in sorted(folder.glob("*.png"),key=lambda f:f.stat().st_mtime,reverse=True)[96:]:
            if path.stem.isdecimal():path.unlink(missing_ok=True)
