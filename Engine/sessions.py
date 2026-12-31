# SPDX-License-Identifier: GPL-3.0-only
"""Session evidence and bounded, identity-checked shutdown. Never stop by name."""
from time import monotonic
import psutil
from features import presence
from layout import PLAYERS

def state(uid,owned,windows,busy,waiting,retrying,uncertain):
    if uid in retrying:return "rejoin"
    if uid in windows:return "active"
    if uid in busy or uid in waiting:return "loading"
    if uid in owned.values() or uid in uncertain:return "unknown"
    return "inactive"

def matches(proc,key,token):
    try:
        return (proc.pid==key[0] and proc.create_time()==key[1] and proc.is_running()
                and proc.name().lower() in PLAYERS and bool(token)
                and presence.get_process_tracker(proc)==token)
    except (OSError,psutil.Error):
        return False

class Sessions:
    def __init__(self):
        self.tokens={}
        self.clients={}
        self.uncertain=set()
        self.closed=set()

    def scan(self,records,players):
        # Keep a confirmed association through HWND replacement and tracker eviction.
        found={}
        uncertain=set()
        for pid,(birth,proc) in players.items():
            key=(pid,birth)
            prior=self.tokens.get(key)
            if prior:
                token,uid=prior
                # Same PID and creation time already matched the launch. Reading all
                # command lines on every UI tick can stall under heavy paging.
                found[key]=uid
                continue
            else:
                token=presence.get_process_tracker(proc)
                if token not in records:continue
                uid,started=records[token]
                uid=str(uid)
                if not uid.isdecimal() or uid=="0" or not -2<=birth-started<=120:continue
            if matches(proc,key,token):
                self.tokens[key]=(token,uid)
                found[key]=uid

        self.tokens={key:value for key,value in self.tokens.items() if players.get(key[0],(None,))[0]==key[1]}
        self.clients=found
        self.uncertain=uncertain
        return found

    def revalidate(self,key):
        try:return key in self.clients and matches(psutil.Process(key[0]),key,self.tokens[key][0])
        except (OSError,psutil.Error):return False

    def terminate(self,key):
        if key not in self.clients:return False
        try:
            proc=psutil.Process(key[0])
            if not matches(proc,key,self.tokens[key][0]):return False
            # psutil also guards PID reuse at termination.
            proc.terminate()
            return True
        except (OSError,psutil.Error):return False

class Drain:
    """Discover late arrivals while dispatch is fenced; allow WM_CLOSE first."""
    def __init__(self,now=monotonic):
        self.now=now
        self.first={}
        self.forced=set()
        self.until=now()+2
        self.deadline=now()+50

    def step(self,sessions,windows,close,pending):
        now=self.now()
        if pending:self.until=now()+3
        for key in sessions.clients:
            if key not in self.first:
                self.first[key]=now
                if sessions.revalidate(key):
                    close({k for k in windows if k[:2]==key and k[2]},"close")
            elif now-self.first[key]>=4 and key not in self.forced:
                self.forced.add(key)
                sessions.terminate(key)
        return now>=self.deadline or (now>=self.until and not pending and
            (not sessions.clients or all(now-self.first[k]>=8 for k in sessions.clients)))


class GameEvidence:
    """Incremental local evidence only. Never persist lines, paths or identities."""
    def __init__(self):
        self.files={}
        self.worker=None
        self.snapshot={}

    def poll(self,tokens):
        from threading import Thread
        active=dict(tokens)
        if not self.worker or not self.worker.is_alive():
            def read_changes():
                try:
                    values=self.scan(active)
                    self.snapshot={key:(token,values.get(uid)) for key,(token,uid) in active.items()}
                except Exception:
                    self.snapshot={}
            self.worker=Thread(target=read_changes,daemon=True)
            self.worker.start()
        snapshot=self.snapshot
        return {uid:snapshot[k][1] for k,(token,uid) in active.items()
                if k in snapshot and snapshot[k][0]==token and snapshot[k][1]}

    def scan(self,tokens):
        import os,re
        from pathlib import Path
        if not tokens:
            self.files.clear()
            return {}
        root=Path(os.environ["LOCALAPPDATA"])/"Roblox"/"logs"
        earliest=min(k[1] for k in tokens)-2
        results={}
        try:
            files=list(root.glob("*Player*_last.log"))
        except OSError:return {}
        for path in files:
            try:
                st=path.stat()
                if st.st_birthtime<earliest:continue
                pos,trackers,uid,stage=self.files.get(path,(0,set(),None,None))
                if pos>st.st_size:pos,trackers,uid,stage=0,set(),None,None
                if st.st_size>pos:
                    with path.open("rb") as f:
                        f.seek(pos)
                        for line in f:
                            if not line.endswith(b"\n"):break
                            pos+=len(line)
                            if pos<262144:
                                trackers.update(x.decode() for x in re.findall(rb"browsertrackerid[^0-9]{0,32}(\d+)",line,re.I))
                            match=re.search(rb"userid:\s*(\d+),",line,re.I)
                            if match:uid=match[1].decode()
                            if b"Joining game" in line:stage="loading"
                            elif b"Connection accepted" in line:stage="active"
                            elif b"Disconnect reason" in line:stage="disconnected"
                            elif re.search(rb"captcha[_ ]required|challenge[_ ]required|human verification required|challenge type[:= ]+captcha",line,re.I):stage="challenge"
                            elif stage!="challenge" and b"gamejoin" in line.lower() and re.search(rb"status\D{0,8}403\b",line,re.I):stage="refused"
                            if pos>=1024*1024+self.files.get(path,(0,))[0]:break
                    self.files[path]=pos,trackers,uid,stage
                for key,(token,account) in tokens.items():
                    if str(token) not in trackers or st.st_birthtime<key[1]-2:continue
                    if stage and (stage!="active" or uid==account):
                        results[account]=max(results.get(account,(0,"")),(st.st_birthtime,stage))
            except OSError:continue
        return {i:v for i,(_,v) in results.items()}
