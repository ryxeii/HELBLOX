# SPDX-License-Identifier: GPL-3.0-only
"""Window operations only. Never change Player files or working sets."""
import math, ctypes
from ctypes import wintypes
from features.window_operations import show_window_async
import win32api
import win32con
import win32gui
import win32process
from features import presence


# Direct port of MultiView-R0blox 1.2 source/MultiView.cs:
# Lignes, ParLigne, Case and Cellule. Extend beyond the original 24 presets.
from time import monotonic, time
import psutil

FLAGS=0x0004|0x0010|0x0200|0x0400|0x4000
GAP=6
MINIMUM=(160,120)
PLAYERS={"robloxplayerbeta.exe","robloxplayer.exe","windows10universal.exe"}


def tiles(rect,count,minimum=(1,1)):
    if not 1<=count<=100:
        raise ValueError("1–100")
    x,y,r,b=rect
    w,h=r-x,b-y
    portrait=h>w
    if portrait:
        w,h=h,w
        minimum=minimum[::-1]
    rows=(1 if count<=2 else 2 if count<=8 else 3 if count<=14 or count==18
          else 4 if count<=24 else round(math.sqrt(count*1.35*h/w)))
    limit=(h-GAP)//(minimum[1]+GAP)
    cols_max=(w-GAP)//(minimum[0]+GAP)
    if not cols_max or limit*cols_max<count:
        raise ValueError("Surface insuffisante / Not enough space")
    rows=max(math.ceil(count/cols_max),min(rows,limit,count))
    ch=(h-(rows+1)*GAP)//rows
    for j in range(rows):
        cols=count//rows+int(j<count%rows)
        cw=(w-(cols+1)*GAP)//cols
        v=(h-rows*ch-(rows-1)*GAP)//2+j*(ch+GAP)
        for i in range(cols):
            u=(w-cols*cw-(cols-1)*GAP)//2+i*(cw+GAP)
            if portrait:
                yield x+v,y+u,x+v+ch,y+u+cw
            else:
                yield x+u,y+v,x+u+cw,y+v+ch


def plan(screens, keys, minimum):
    areas=[(r-x)*(b-y) for x,y,r,b in screens]
    caps=[min(100,((r-x-GAP)//(minimum[0]+GAP))*((b-y-GAP)//(minimum[1]+GAP))) for x,y,r,b in screens]
    if sum(caps)<len(keys):
        raise ValueError(f"Capacité / Capacity: {sum(caps)} · + écran / add display")
    counts=[0]*len(screens)
    for key in keys:
        i=max((i for i,c in enumerate(caps) if counts[i]<c),key=lambda i:areas[i]/(counts[i]+1))
        counts[i]+=1
    cells=[cell for rect,n in zip(screens,counts) if n for cell in tiles(rect,n,minimum)]
    return dict(zip(keys,cells))


def normal(h):
    return not win32gui.IsIconic(h) and win32gui.GetWindowPlacement(h)[1]!=win32con.SW_SHOWMAXIMIZED


def visible_rect(hwnd):
    frame=wintypes.RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd),9,ctypes.byref(frame),ctypes.sizeof(frame)):
        return win32gui.GetWindowRect(hwnd)
    raw=win32gui.GetWindowRect(hwnd)
    seen=frame.left,frame.top,frame.right,frame.bottom
    if min(dimensions(seen))<=0 or max(abs(a-b) for a,b in zip(raw,seen))>64:
        return raw
    return seen


def eligible(h):
    cloaked=wintypes.DWORD()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(h),14,ctypes.byref(cloaked),4)
    return (not cloaked.value and normal(h) and win32gui.IsWindowVisible(h)
            and win32gui.GetWindowLong(h,-16)&0x00C00000==0x00C00000)


def same(key):
    pid,birth,h=key
    try:
        proc=psutil.Process(pid)
        return bool(h and proc.create_time()==birth and proc.name().lower() in PLAYERS
            and win32process.GetWindowThreadProcessId(h)[1]==pid)
    except (psutil.Error,win32gui.error):
        return False


def dimensions(rect):
    x,y,r,b=rect
    return r-x,b-y


def devices():
    return [win32api.GetMonitorInfo(m)["Device"] for m,_,_ in win32api.EnumDisplayMonitors()]


def monitors(full=False):
    return [win32api.GetMonitorInfo(m)["Monitor" if full else "Work"]
            for m, _, _ in win32api.EnumDisplayMonitors()]


def live_players():
    live={}
    for p in psutil.process_iter(["name","create_time"]):
        if (p.info["name"] or "").lower() in PLAYERS and p.info["create_time"] is not None:
            live[p.pid]=(p.info["create_time"],p)
    return live


def windows():
    result={}
    for key,(proc,visible) in inventory().items():
        try:
            if visible and eligible(key[2]):
                result[key]=proc
        except win32gui.error:
            continue
    return result


def inventory(roles=None):
    live=live_players()
    handles=presence.get_windows_by_pid(set(live))
    result={}
    for pid,(birth,proc) in live.items():
        candidates=[]
        tray=False
        try:
            universal=proc.name().lower()=="windows10universal.exe"
        except psutil.Error:
            continue
        for h in handles.get(pid,()):
            try:
                tray |= win32gui.GetClassName(h)=="SystrayIcon"
                title=win32gui.GetWindowText(h).strip()
                if not title or win32gui.GetWindow(h,win32con.GW_OWNER):
                    continue
                if universal and "roblox" not in title.lower():
                    continue
                cls=win32gui.GetClassName(h).lower()
                if cls in ("systrayicon","ime","msctfime ui","#32770"):
                    continue
                if not (cls.startswith("windowsclient") or title.lower()=="roblox" or universal):
                    continue
                w,hgt=dimensions(win32gui.GetWindowRect(h))
                if w>=160 and hgt>=100:
                    candidates.append((bool(win32gui.IsWindowVisible(h)),w*hgt,h))
            except win32gui.error:
                continue
        if universal and not candidates:
            continue
        visible,_,hwnd=candidates[0] if len(candidates)==1 else (False,0,0)
        result[(pid,birth,hwnd)]=(proc,visible)
        if roles is not None:
            roles[pid]=tray
    return result


def role(key,tray,visible,english):
    if key[2]:
        if not visible:
            return "Hidden" if english else "Masquée"
        if win32gui.IsIconic(key[2]):
            return "Minimized" if english else "Réduite"
        return "Visible"
    if tray:
        return "Tray helper" if english else "Auxiliaire tray"
    if time()-key[1]<40:
        return "Starting?" if english else "Démarrage ?"
    return "Residual?" if english else "Résiduel ?"





class Placement:
    def __init__(self):
        self.original = {}
        self.hidden=set()
        self.goal={}
        self.minimum=MINIMUM
        self.note=""
        self.use_frame=True
        self.include=lambda key: True
        self.guard=lambda key:same(key)
        self.by_uid=False
        self.slots={}
        self.identities={}
        self.ranks={}

    def ordered(self,keys):
        # Keep surviving process ranks across HWND changes, and fill vacant
        # ranks before appending. Account identity, when reliable, wins.
        keys=list(keys)
        if self.by_uid:
            return sorted(keys,key=lambda k:self.slots[self.identities[k]])
        order={}
        used=set()
        for key in keys:
            name=self.identities.get(key[0])
            rank=self.slots.get(name)
            if rank is not None and rank not in used:
                order[key]=rank
                used.add(rank)
        for key in keys:
            rank=self.ranks.get(key[:2])
            if key not in order and rank is not None and rank not in used:
                order[key]=rank
                used.add(rank)
        def position(k):
            l,t,_,_=visible_rect(k[2])
            return t,l,k[0]
        free=(i for i in range(len(keys)+len(used)) if i not in used)
        for key in sorted((k for k in keys if k not in order),key=position):
            order[key]=next(free)
        self.ranks={k[:2]:v for k,v in order.items()}
        return sorted(keys,key=order.get)

    def verify(self,allow_retry=True):
        failed=[]
        for key,rect in self.goal.items():
            h=key[2]
            if not self.include(key) or not self.guard(key) or not normal(h):
                failed.append("—")
                continue
            actual=visible_rect(h) if self.use_frame else win32gui.GetWindowRect(h)
            if max(abs(x-y) for x,y in zip(actual,rect))>2:
                failed.append(f"{dimensions(rect)} → {dimensions(actual)}")
                if allow_retry and self.use_frame and eligible(h):
                    self.adjust(h,rect)
        self.note=f"{len(self.goal)-len(failed)}/{len(self.goal)} ±2 px · "+(failed[0] if failed else "✓")
        return bool(failed)

    @staticmethod
    def adjust(h,rect):
        raw=win32gui.GetWindowRect(h)
        seen=visible_rect(h)
        x,y,r,b=(v+o-f for v,o,f in zip(rect,raw,seen))
        win32gui.SetWindowPos(h,0,x,y,r-x,b-y,FLAGS)

    def release_window(self,key):
        h=key[2]
        saved=self.original.pop(key,None)
        previous=self.goal.pop(key,None)
        if self.include(key) or not self.guard(key):return
        try:
            monitor=win32api.GetMonitorInfo(win32api.MonitorFromWindow(h,2))
            l,t,r,b=monitor["Work"]
            width,height=r-l,b-t
            rect=None
            if saved:
                placement,raw=saved
                if placement[1]==win32con.SW_SHOWNORMAL:rect=raw
                else:
                    # rcNormalPosition uses workspace rather than screen coordinates.
                    dx,dy=l-monitor["Monitor"][0],t-monitor["Monitor"][1]
                    x,y,u,v=placement[4]
                    rect=x+dx,y+dy,u+dx,v+dy
            w,d=dimensions(rect) if rect else (0,0)
            if (not (0<w<=width and 0<d<=height) or (w>=width*.97 and d>=height*.97)
                    or (previous and w<=dimensions(previous)[0]+24 and d<=dimensions(previous)[1]+24)):
                w,d=round(width*.65),round(height*.65)
                rect=None
            if rect and l<=rect[0]<=r-w and t<=rect[1]<=b-d:x,y=rect[:2]
            else:x,y=l+(width-w)//2,t+(height-d)//2
            if not self.guard(key):return
            if not normal(h):show_window_async(h,win32con.SW_RESTORE)
            win32gui.SetWindowPos(h,win32con.HWND_TOP,x,y,w,d,win32con.SWP_NOSENDCHANGING|win32con.SWP_SHOWWINDOW)
            try:win32gui.SetForegroundWindow(h)
            except win32gui.error:pass
        except win32gui.error:pass

    def uncover(self,key):
        """Keep the released window above overlapping grid clients, without focus."""
        h=key[2]
        try:
            if self.include(key) or not self.guard(key) or not win32gui.IsWindowVisible(h):return
            if win32gui.GetWindowLong(h,-20)&win32con.WS_EX_TOPMOST:return
            left,top,right,bottom=win32gui.GetWindowRect(h)
            grid={k[2]:k for k in self.goal if self.include(k)}
            above=win32gui.GetWindow(h,win32con.GW_HWNDPREV)
            seen=set()
            while above and above not in seen and grid:
                seen.add(above)
                previous=win32gui.GetWindow(above,win32con.GW_HWNDPREV)
                other=grid.pop(above,None)
                if other and win32gui.IsWindowVisible(above) and not win32gui.GetWindowLong(above,-20)&win32con.WS_EX_TOPMOST:
                    x,y,r,b=win32gui.GetWindowRect(above)
                    if min(right,r)>max(left,x) and min(bottom,b)>max(top,y):
                        if self.guard(other) and self.guard(key):
                            win32gui.SetWindowPos(above,h,0,0,0,0,win32con.SWP_NOACTIVATE|win32con.SWP_NOSIZE|win32con.SWP_NOMOVE)
                above=previous
        except win32gui.error:
            return

    def control(self, targets, action):
        changed=0
        for key,(proc,visible) in inventory().items():
            pid,_,h=key
            if not h or key not in targets or not proc.is_running():
                continue
            try:
                if win32process.GetWindowThreadProcessId(h)[1]!=pid:
                    continue
                if action!="close" and not self.guard(key):continue
                if action=="hide" and not self.include(key):continue
                if action=="close" and same(key):
                    win32gui.PostMessage(h,win32con.WM_CLOSE,0,0)
                elif action=="hide" and visible:
                    self.hidden.add(key)
                    show_window_async(h,win32con.SW_HIDE)
                elif action=="show" and (key in self.hidden or not visible):
                    show_window_async(h,win32con.SW_SHOWNA)
                    self.hidden.discard(key)
                else:
                    continue
                changed+=1
            except win32gui.error:
                continue
        return changed

    def apply(self, monitor=-1, full=False, size=None, restore=False, selected=None):
        screens = monitors(full)
        if monitor >= 0:
            screens = [screens[monitor]] if monitor<len(screens) else screens
        targets=[k for k in self.ordered(k for k in windows() if self.include(k)) if selected is None or k in selected]
        self.goal={}
        self.note="…"
        self.use_frame=not size and not restore
        self.original={k:v for k,v in self.original.items() if same(k)}
        if self.use_frame:
            self.goal=plan(screens,targets,self.minimum)
        moved=0
        for index,key in enumerate(targets):
            h=key[2]
            if not self.include(key) or not self.guard(key) or not eligible(h):
                continue
            if restore:
                if key not in self.original:
                    continue
                saved,raw=self.original.pop(key)
                win32gui.SetWindowPlacement(h,saved)
                if saved[1]==1:
                    win32gui.SetWindowPos(h,0,*raw[:2],*dimensions(raw),FLAGS)
            else:
                raw=win32gui.GetWindowRect(h)
                self.original.setdefault(key,(win32gui.GetWindowPlacement(h),raw))
                if size:
                    x,y=raw[:2]
                    self.goal[key]=(x,y,x+size[0],y+size[1])
                    win32gui.SetWindowPos(h,0,0,0,*size,FLAGS|2)
                else:
                    if key[0] in self.identities:
                        self.slots.setdefault(self.identities[key[0]],self.ranks[key[:2]])
                    if max(abs(x-y) for x,y in zip(visible_rect(h),self.goal[key]))<=2:
                        continue
                    self.adjust(h,self.goal[key])
            moved+=1
        return moved


class Watch:
    """MultiView 1.2 MaintenirTaille: hold visible dimensions, never position."""
    def __init__(self,placement):
        self.placement=placement
        self.last={}
        self.signature=None
        self.refusal={}
        self.hooks={}
        self.callback=ctypes.WINFUNCTYPE(None,wintypes.HANDLE,wintypes.DWORD,wintypes.HWND,
            wintypes.LONG,wintypes.LONG,wintypes.DWORD,wintypes.DWORD)(self.event)

    def event(self,hook,event,h,obj,child,thread,stamp):
        if not obj and not child and h in self.hooks:
            try:
                self.hold(self.hooks[h][0])
            except Exception:
                pass

    def clear(self):
        for _,hook in self.hooks.values():
            if hook:
                ctypes.windll.user32.UnhookWinEvent(wintypes.HANDLE(hook))
        self.hooks.clear()
        self.last.clear()
        self.refusal.clear()

    def hold(self,key):
        h=key[2]
        if key not in self.last or not eligible(h):
            return
        now=monotonic()
        when,n=self.refusal.get(key,(0,0))
        if now<when:
            return
        w,hgt=dimensions(visible_rect(h))
        dx,dy=self.last[key][0]-w,self.last[key][1]-hgt
        if not (dx or dy):
            self.refusal.pop(key,None)
            return
        rw,rh=dimensions(win32gui.GetWindowRect(h))
        if min(rw+dx,rh+dy)>0 and n<12 and self.placement.include(key) and self.placement.guard(key):
            self.refusal[key]=(now+(.04 if n<3 else .16 if n<8 else .5),n+1)
            win32gui.SetWindowPos(h,0,0,0,rw+dx,rh+dy,FLAGS|2)

    def update(self,auto,lock,monitor,full):
        current={k:v for k,v in windows().items() if self.placement.include(k)}
        sig=(frozenset(current),tuple(monitors(full)),monitor,auto,lock,
             tuple(sorted((k[2],ctypes.windll.user32.GetDpiForWindow(wintypes.HWND(k[2]))) for k in current)))
        if sig!=self.signature:
            if win32api.GetKeyState(win32con.VK_LBUTTON)<0:
                return
            previous=self.last.copy()
            self.clear()
            if auto and current:
                self.placement.apply(monitor,full)
            if lock:
                register=ctypes.windll.user32.SetWinEventHook
                register.restype=wintypes.HANDLE
                for k in current:
                    h=k[2]
                    goal=self.placement.goal.get(k) if self.placement.use_frame else None
                    self.last[k]=dimensions(goal) if goal else previous.get(k,dimensions(visible_rect(h)))
                    self.hooks[h]=(k,register(0x800B,0x800B,None,self.callback,k[0],0,2))
            self.signature=sig
            return auto and bool(current)
