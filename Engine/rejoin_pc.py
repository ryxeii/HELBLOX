# SPDX-License-Identifier: GPL-3.0-only
"""Auto Rejoin for an already identified desktop client, not global user presence."""
import time
import psutil
import win32gui,win32con
from features import auto_rejoin as ar
from layout import inventory,same
from sessions import matches

class PCWorker(ar.AutoRejoinWorker):
    def bind(self,uid,key,evidence):
        self.uid=str(uid)
        self._process_identity=key
        self.evidence=evidence
        self.attempts=[]
        self.last_local=None

    def _record_launch(self,now):
        # Rolling, cancellable limit instead of permanently disabling the worker.
        self._recent_launches.append(now)

    def replacements(self):
        records=self.manager.get_launch_records()
        return {key for key,(token,stage) in self.evidence.snapshot.items()
                if str(records.get(token,(None,))[0])==self.uid and stage in ("active","loading")}

    def local(self):
        key=self._process_identity
        if key is None:return "gone"
        token,stage=self.evidence.snapshot.get(key,(None,None))
        if token:
            record=self.manager.get_launch_records().get(token)
            if not record or str(record[0])!=self.uid:return "unknown"
            if stage in ("restricted","refused","challenge"):return stage
        try:
            proc=psutil.Process(key[0])
            if proc.create_time()!=key[1] or not proc.is_running():return "gone"
            if not token or not matches(proc,key,token):return "unknown"
        except psutil.NoSuchProcess:return "gone"
        except (OSError,psutil.Error):return "unknown"
        return stage or "unknown"

    def release_disconnected(self):
        # Never kill a process tree or close another/newly adopted client.
        key=self._process_identity
        targets=[k for k in inventory() if k[:2]==key and k[2]]
        if len(targets)!=1:return False
        k=targets[0]
        if self.local()!="disconnected" or not same(k) or self._stop.is_set():return False
        win32gui.PostMessage(k[2],win32con.WM_CLOSE,0,0)
        for _ in range(20):
            if self._stop.wait(.5):return False
            if self.local()=="gone":return True
        return False

    def recover(self):
        # A restarted controller cannot assume the previous multi-client mode survived.
        if not getattr(self,"can_resume",lambda:True)():
            if not getattr(self,"resume_notice",False):
                self._emit("Rejoin delayed: multi-client mode unavailable")
                self.resume_notice=True
            return True
        self.resume_notice=False
        now=time.monotonic()
        while self._recent_launches and now-self._recent_launches[0]>=120:
            self._recent_launches.popleft()
        if len(self._recent_launches)>=4:return True
        self.attempts=[t for t in self.attempts if now-t<300]
        if len(self.attempts)>=min(4,self.config.get("max_retries",4)):
            self._emit("Rejoin delayed: cooldown")
            return True
        if self.attempts and now-self.attempts[-1]<min(120,30*2**(len(self.attempts)-1)):return True
        if not self._can_launch():
            self._emit("Waiting: no internet connection")
            return True
        if self._stop.is_set():return False
        stage=self.local()
        if stage not in ("gone","disconnected"):return True
        existing=ar.find_running_processes_for_user(self.manager,self.uid)|self.replacements()
        if existing-{self._process_identity}:
            if len(existing)==1:
                self._process_identity=next(iter(existing))
                self._owned_processes=set(existing)
                self._emit("Launching...")
            else:self._emit("Rejoin delayed: ambiguous clients")
            return True
        if stage=="disconnected":
            if existing!={self._process_identity}:return True
            if not self.release_disconnected():
                if not self._stop.is_set():
                    self.attempts.append(time.monotonic())
                    self._emit("Rejoin delayed: client still open")
                return not self._stop.is_set()
        if self._stop.is_set():return False
        if self.local()!="gone":return True
        if ar.find_running_processes_for_user(self.manager,self.uid) or self.replacements():return True
        self._process_identity=None
        self._owned_processes.clear()
        self.attempts.append(time.monotonic())
        self._emit("Rejoining...")
        if self._stop.is_set():return False
        ok=self._launch_and_track(self.uid,str(self.config["place_id"]),self.config.get("private_server",""),self.config.get("job_id",""))
        if ok and len(self._owned_processes)!=1:
            self._process_identity=None
            self._emit("Rejoin delayed: ambiguous clients")
            return True
        if not ok and not self._stop.is_set():self._emit("Launch failed")
        return not self._stop.is_set()

    def _run(self):
        interrupted=False
        stage="unknown"
        while not self._stop.is_set():
            try:
                stage=self.local()
                if stage=="gone":
                    fresh=self.replacements()-{self._process_identity}
                    if len(fresh)==1:
                        self._process_identity=next(iter(fresh))
                        self._owned_processes=fresh
                        stage=self.local()
                if stage in ("challenge","refused","restricted"):
                    self._emit({"challenge":"captcha required","refused":"ERROR: HTTP 403","restricted":"ERROR: restricted"}[stage])
                    return
                if stage in ("gone","disconnected"):
                    if not interrupted:self._emit("Rejoining...")
                    elif not self.recover():return
                    interrupted=True
                else:
                    interrupted=False
                    if stage=="active" and stage!=self.last_local:
                        self.attempts.clear()
                        self._emit("ACTIVE")
                    elif stage=="loading" and stage!=self.last_local:self._emit("Launching...")
                self.last_local=stage
            except Exception:
                self._emit("Rejoin delayed: temporary error")
            if self._stop.wait(1 if interrupted or stage!="active" else 2):return
