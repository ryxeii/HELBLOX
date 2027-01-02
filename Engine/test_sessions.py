# SPDX-License-Identifier: GPL-3.0-only
import subprocess,sys,time,unittest
from unittest.mock import patch
import psutil
from sessions import Sessions, Drain, state, matches

class Evidence(unittest.TestCase):
    def test_preferences_do_not_imply_activity(self):
        for enabled in (False,True):
            self.assertEqual(state("7",{},set(),set(),set(),set(),set()),"inactive")
            self.assertEqual(state("7",{(1,2):"7"},{"7"},set(),set(),set(),set()),"active")
        self.assertEqual(state("7",{(1,2):"7"},set(),set(),set(),set(),set()),"unknown")
        self.assertEqual(state("7",{},set(),{"7"},set(),set(),set()),"loading")
        self.assertEqual(state("7",{},set(),set(),set(),{"7"},set()),"rejoin")

    def test_hidden_and_windowless(self):
        # Only the two children created here are ever passed to the scanner.
        from pathlib import Path
        import tempfile,win32gui,win32con
        with tempfile.TemporaryDirectory() as d:
            code="""import ctypes,sys,time,pathlib
h=ctypes.windll.user32.CreateWindowExW(0,'STATIC','HELBLOX-test',0x80000000,0,0,100,100,0,0,0,None)
assert h
pathlib.Path(sys.argv[1]).write_text(str(h))
time.sleep(30)"""
            marker=Path(d)/"ready"
            import os
            env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path))
            started=time.time()
            children=[]
            try:
                for token in ("192384761","918273645","327661829"):
                    children.append(subprocess.Popen([sys._base_executable,"-S","-c",code if not children else "import time;time.sleep(30)",str(marker),"browsertrackerid:"+token],env=env,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW))
                for _ in range(300):
                    if marker.exists() and marker.stat().st_size:break
                    time.sleep(.05)
                if children[0].poll() is not None:raise AssertionError(children[0].stderr.read())
                h=int(marker.read_text())
                self.assertFalse(win32gui.IsWindowVisible(h))
                procs=[psutil.Process(c.pid) for c in children]
                players={p.pid:(p.create_time(),p) for p in procs}
                now=[0]
                drain=Drain(lambda:now[0])
                sessions=Sessions()
                records={"192384761":("1",started),"918273645":("2",started)}
                key=procs[0].pid,procs[0].create_time()
                self.assertFalse(matches(procs[0],key,"192384761"))
                with patch("sessions.PLAYERS",{procs[0].name().lower()}):
                    self.assertFalse(matches(procs[0],(key[0],key[1]+1),"192384761"))
                    self.assertEqual(len(sessions.scan(records,players)),2)
                    closed=[]
                    def close(keys,action):closed.extend(keys)
                    for n in (0,5):
                        now[0]=n
                        drain.step(sessions,{(*key,h)},close,False)
                    self.assertEqual(closed,[(*key,h)])
                    for c in children[:2]:c.wait(4)
                    self.assertIsNone(children[2].poll())
                    self.assertFalse(sessions.scan(records,{procs[2].pid:players[procs[2].pid]}))
                    self.assertTrue(drain.step(sessions,{},close,False))
            finally:
                for c in children:
                    if c.poll() is None:c.terminate()
                    c.wait(5)
                    c.stderr.close()

class BindingTests(unittest.TestCase):
    def test_uid_tracker_window_crosscheck(self):
        from sessions import confirmed_windows
        s=Sessions()
        s.revalidate=lambda proc:True
        a,b=(101,11.),(102,12.)
        s.tokens={a:("100","1"),b:("200","2")}
        s.clients={a:"1",b:"2"}
        proofs=set()
        first,second=(*a,800),(*b,700)
        windows=[second,(103,13.,900),first]
        bind=lambda:confirmed_windows(windows,s,proofs)
        self.assertEqual(bind(),{first:"1",second:"2"})
        windows.append((*a,801))
        self.assertEqual(bind(),{second:"2"})
        windows.remove(first)
        self.assertEqual(bind(),{(*a,801):"1",second:"2"})
        proofs.add((a,"100","1"))
        self.assertEqual(bind(),{second:"2"})
        s.clients[a]="2"
        self.assertFalse(bind())
        s.clients[a]="1"
        s.tokens[a]=("200","1")
        self.assertFalse(bind())
        s.tokens.pop(a)
        s.revalidate=lambda proc:False
        self.assertFalse(bind())
