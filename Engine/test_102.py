"""Synthetic tests only. No live Player actions or settings."""
import unittest
from unittest.mock import patch
import layout
from smart import recommend



class Release(unittest.TestCase):
    def test_grid(self):
        for screen in [(0,0,2560,1440),(-1920,69,0,1149),(0,0,1920,1040)]:
            for n,rows in ((2,1),(4,2),(6,2),(8,2),(12,3),(16,4),(24,4)):
                self.assertEqual(len({t[1] for t in layout.tiles(screen,n)}),rows,(screen,n))
        for screen in [(-1921,69,0,1149),(0,-1440,900,0),(0,0,2560,1440)]:
            for n in range(1,101):
                cells=list(layout.tiles(screen,n))
                self.assertEqual(len(cells),n)
                self.assertLess(sum((r-x)*(b-y) for x,y,r,b in cells),
                    (screen[2]-screen[0])*(screen[3]-screen[1]))
                for i,(x,y,r,b) in enumerate(cells):
                    self.assertTrue(screen[0]<=x<r<=screen[2] and screen[1]<=y<b<=screen[3])
                    self.assertFalse(any(min(r,c)>max(x,a) and min(b,d)>max(y,z) for a,z,c,d in cells[:i]))

    def test_capacity(self):
        screens=[(0,0,2560,1440),(-1920,69,0,1149)]
        self.assertEqual(len(layout.plan(screens,range(10),(648,480))),10)
        with self.assertRaises(ValueError):
            layout.plan(screens,range(11),(648,480))
        with self.assertRaises(ValueError):
            layout.plan(screens[:1],range(12),(648,480))
        self.assertEqual(len(layout.plan(screens[:1],range(12),(632,472))),12)
        self.assertEqual(next(layout.tiles(screens[0],12)),(7,6,639,478))

    def test_no_loop(self):
        p=layout.Placement()
        watch=layout.Watch(p)
        with patch.object(layout,"windows",return_value={(1,1,1):None}) as win, patch.object(layout,"normal",return_value=True), patch.object(layout.win32api,"GetKeyState",return_value=0), patch.object(p,"apply") as apply, patch.object(layout.win32gui,"IsIconic",return_value=True):
            watch.update(True,False,-1,False)
            watch.update(True,False,-1,False)
            win.return_value={(2,2,2):None}
            watch.update(True,False,-1,False)
            self.assertEqual(apply.call_count,2)

    def test_twelve_witnesses(self):
        import os, psutil, win32api, win32gui, win32con
        proc=psutil.Process()
        sample={os.getpid():(proc.create_time(),proc)}
        handles=[]
        try:
            for i in range(12):
                handles.append(win32gui.CreateWindowEx(win32con.WS_EX_TOOLWINDOW|win32con.WS_EX_NOACTIVATE,
                    "STATIC","HELBLOX fixture",win32con.WS_POPUP|win32con.WS_VISIBLE,
                    -15500,-15500,320,240,0,0,win32api.GetModuleHandle(None),None))
            initial=[win32gui.GetWindowRect(h) for h in handles]
            keys={(proc.pid,proc.create_time(),h):proc for h in handles}
            p=layout.Placement()
            with (patch.object(layout,"windows",return_value=keys),
                  patch.object(layout,"same",side_effect=lambda k:k in keys),
                  patch.object(layout,"eligible",side_effect=lambda h:h in handles),
                  patch.object(layout,"live_players",return_value=sample),
                  patch.object(layout,"monitors",return_value=[(-16000,-16000,-13440,-14560)])):
                for n in (2,4,8,12):
                    self.assertEqual(p.apply(selected=set(list(keys)[:n])),n)
                    win32gui.PumpWaitingMessages()
                    self.assertFalse(p.verify(),p.note)
                win32gui.MoveWindow(handles[0],-16000,-16000,648,480,False)
                self.assertTrue(p.verify(False))
                p.apply(restore=True)
                win32gui.PumpWaitingMessages()
                self.assertEqual(initial,[win32gui.GetWindowRect(h) for h in handles])
        finally:
            for h in handles:
                win32gui.DestroyWindow(h)

    def test_smart(self):
        profile,cap,warn=recommend(16,16,11,4,10,12,0,16,7,1)
        self.assertEqual(profile,(15,1))
        self.assertGreater(cap,12)
        self.assertFalse(warn)
        self.assertTrue(recommend(4,2,2,4,3,3,9,90,None,1)[2])
        self.assertNotEqual(recommend(4,2,10,4,2,2,2,30,10,1)[0],recommend(32,16,10,4,2,2,2,30,10,1)[0])

    def test_pending_profile(self):
        import smart
        from unittest.mock import MagicMock
        service=object.__new__(smart.Smart)
        service.host=MagicMock(testing=False)
        with (patch.object(smart,"current",return_value=[60,5]),patch.object(smart.graphics,"busy",side_effect=[True,False]),
              patch.object(smart.graphics,"change") as write,
              patch.object(smart.prefs,"save")):
            service.queue([15,1])
            write.assert_not_called()
            self.assertEqual(service.pending,[15,1])
            service.flush()
            write.assert_called_once_with(service.host.data_dir,[15,1])
            self.assertIsNone(service.pending)


if __name__=="__main__":
    unittest.main()
