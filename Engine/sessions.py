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

# A protocol launch can be forwarded to an older Roblox tray process.
# Only accept the Player log actually held by that process, never a nearby file.
forwarded={}
held_logs={}
def inspect_player(proc,records=None):
    import os,re
    from pathlib import Path
    root=Path(os.environ["LOCALAPPDATA"])/"Roblox"/"logs"
    try:
        paths={Path(f.path) for f in proc.open_files() if Path(f.path).parent==root
               and Path(f.path).match("*Player*_last.log")}
        if len(paths)!=1:return None
        path=paths.pop()
        if path.stat().st_birthtime<proc.create_time()-2:return None
        with path.open("rb") as f:data=f.read(524288)
        ids=set(re.findall(rb"userid:\s*(\d+),",data,re.I))
        tags=set(re.findall(rb"browsertrackerid[^0-9]{0,32}(\d{16})\b",data,re.I))
        if len(ids)!=1 or not proc.is_running():return None
        uid=ids.pop().decode()
        key=(proc.pid,proc.create_time())
        held_logs[key]=path
        if len(tags)==1:return tags.pop().decode(),uid
        if tags:return None
        # Some Player builds omit the tracker. Use the actual game's UserId,
        # only for a pending launch, with a matching timestamp and log owner.
        from datetime import datetime,timezone
        line=next((x for x in data.splitlines() if b"Joining game" in x),None)
        if not line:return None
        try:joined=datetime.fromisoformat(line[:23].decode()).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:return None
        if records is not None:
            launches=[(stamp,tag) for tag,(account,stamp) in records.items()
                      if str(account)==uid and -2<=joined-stamp<=120]
            if not launches:return None
            return max(launches)[1],uid
        return "held:"+uid,uid
    except (OSError,psutil.Error):pass

def matches(proc,key,token):
    try:
        return (proc.pid==key[0] and proc.create_time()==key[1] and proc.is_running()
                and proc.name().lower() in PLAYERS and bool(token)
                and (presence.get_process_tracker(proc)==token or forwarded.get(key,(None,))[0]==token))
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
                if token in records and str(records[token][0])!=uid:
                    uncertain.add(uid)
                    continue
                found[key]=uid
                continue
            else:
                token=presence.get_process_tracker(proc)
                relay=forwarded.get(key)
                if not token and relay:token=relay[0]
                if token not in records:continue
                uid,started=records[token]
                uid=str(uid)
                if not uid.isdecimal() or uid=="0" or (relay!=(token,uid) and not -2<=birth-started<=120):continue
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
        if pending:self.until=max(self.until,now+30)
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
        self.conflicts=set()
        self.snapshot={}

    def poll(self,tokens,candidates=(),records=None):
        from threading import Thread
        active=dict(tokens)
        if not self.worker or not self.worker.is_alive():
            def read_changes():
                try:
                    global forwarded
                    found={k:v for k,v in forwarded.items() if k in active or k in candidates}
                    for key in candidates:
                        if key in found:continue
                        try:
                            proc=psutil.Process(key[0])
                            if proc.create_time()!=key[1] or presence.get_process_tracker(proc):continue
                            pair=inspect_player(proc,records)
                            if pair:found[key]=pair
                        except psutil.Error:continue
                    forwarded=found
                    self.scan(active)
                    self.snapshot={key:(token,self.per_process.get(key,(0,None))[1]) for key,(token,uid) in active.items()}
                except Exception:
                    self.conflicts=set()
                    self.snapshot={}
            self.worker=Thread(target=read_changes,daemon=True)
            self.worker.start()
        snapshot=self.snapshot
        return {uid:snapshot[k][1] for k,(token,uid) in active.items()
                if k in snapshot and snapshot[k][0]==token and snapshot[k][1]}

    def scan(self,tokens):
        import os,re
        from pathlib import Path
        conflicts=set()
        previous=getattr(self,"per_process",{})
        self.per_process={}
        for key in list(held_logs):
            if key not in tokens and key not in forwarded:held_logs.pop(key,None)
        for key,(token,account) in tokens.items():
            if key in held_logs or key in previous:continue
            try:
                proc=psutil.Process(key[0])
                if proc.create_time()==key[1]:inspect_player(proc)
            except psutil.Error:continue
        if not tokens:
            self.conflicts=set()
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
                            if match:
                                observed=match[1].decode()
                                uid=observed if uid in (None,observed) else "conflict"
                            if b"Joining game" in line:stage="loading"
                            elif b"Connection accepted" in line:stage="active"
                            elif (b"disconnect" in line.lower() or b"gamejoin" in line.lower()) and stage!="challenge" and re.search(rb"you (?:have been|are) banned|banned from this experience|account (?:is )?suspended|access denied|not authorized to join|kicked from this experience|error code[: ]+(?:267|600)\b",line,re.I):stage="restricted"
                            elif (b"Disconnect reason" in line or b"Client has been disconnected with reason:" in line or (b"[FLog::Network]" in line and b"joined a game from another device" in line)) and stage not in ("restricted","refused","challenge"):stage="disconnected"
                            elif re.search(rb"captcha[_ ]required|challenge[_ ]required|human verification required|challenge type[:= ]+captcha",line,re.I):stage="challenge"
                            elif stage!="challenge" and b"gamejoin" in line.lower() and re.search(rb"(?:status(?:[ _-]?code)?|http(?:/[0-9.]+)?)\D{0,8}403\b",line,re.I):stage="refused"
                            if pos>=1024*1024+self.files.get(path,(0,))[0]:break
                    self.files[path]=pos,trackers,uid,stage
                for key,(token,account) in tokens.items():
                    if key in held_logs:
                        if held_logs[key]!=path:continue
                        if uid and uid!=account:
                            conflicts.add((key,token,account))
                            continue
                    elif str(token) not in trackers or st.st_birthtime<key[1]-2:continue
                    if len(trackers)==1 and uid and uid!=account:conflicts.add((key,token,account))
                    if stage and (uid==account or (not uid and stage!="active")):
                        if st.st_birthtime>=self.per_process.get(key,(0,None))[0]:self.per_process[key]=(st.st_birthtime,stage)
                        results[account]=max(results.get(account,(0,"")),(st.st_birthtime,stage))
            except OSError:continue
        self.conflicts=conflicts
        return {i:v for i,(_,v) in results.items()}


def confirmed_windows(windows, sessions, conflicts):
    # Require a unique live launch tracker. Logs can contradict it but are not mandatory.
    from collections import Counter
    users=Counter(sessions.clients.values())
    trackers=Counter(t for t,_ in sessions.tokens.values())
    processes=Counter(k[:2] for k in windows if k[2])
    result={}
    for key in windows:
        proc=key[:2]
        token,uid=sessions.tokens.get(proc,(None,None))
        if (key[2] and processes[proc]==users[uid]==trackers[token]==1
                and sessions.clients.get(proc)==uid and (proc,token,uid) not in conflicts
                and sessions.revalidate(proc)):
            result[key]=uid
    return result

# Only opaque fingerprints of managed, currently live launches survive a UI restart.
def fingerprints(tokens):
    from hashlib import sha256
    return sorted(sha256(f"{pid}:{born}:{uid}:{token if (pid,born) not in forwarded else held_logs.get((pid,born))}".encode()).hexdigest()
                  for (pid,born),(token,uid) in tokens.items())

def restore_records(manager,players,uids,saved,window_pids=None):
    recovered=set()
    if not saved:return recovered
    for pid,(birth,proc) in players.items():
        token=presence.get_process_tracker(proc)
        if not token:
            if window_pids is not None and pid not in window_pids:continue
            pair=inspect_player(proc)
            if not pair:continue
            forwarded[pid,birth]=pair
            token=pair[0]
        if not matches(proc,(pid,birth),token):continue
        for uid in uids:
            if fingerprints({(pid,birth):(token,uid)})[0] not in saved:continue
            with manager._accounts_lock:
                manager._launch_records.setdefault(token,(uid,birth))
            recovered.add(uid)
            break
    return recovered
