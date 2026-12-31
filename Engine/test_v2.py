import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from dispatch import Gate

class Conflict(unittest.TestCase):
    def test_batch_click_and_rejoin(self):
        time=[0]
        gate=Gate(lambda: time[0])
        entered, release = Event(), Event()
        def send():
            entered.set()
            return release.wait(3)
        with ThreadPoolExecutor(4) as pool:
            first=pool.submit(gate.run,"123",lambda _:False,send)
            self.assertTrue(entered.wait(2))
            for _ in range(3):
                self.assertFalse(gate.run("123",lambda _:False,self.fail))
            self.assertTrue(gate.run("456",lambda _:False,lambda:True))
            release.set()
            self.assertTrue(first.result())
        self.assertFalse(gate.run("123",lambda _:False,self.fail))
        time[0]=50
        self.assertFalse(gate.run("123",lambda _:True,self.fail))
        self.assertTrue(gate.run("123",lambda _:False,lambda:True))
        self.assertRaises(ValueError,gate.run,"789",lambda _:False,lambda:int("bad"))
        self.assertFalse(gate.pending)

    def test_migration(self):
        import vault,json,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            p=folder/"ui_settings.json"
            p.write_text('{"hb_english":false,"hb_theme":3,"unknown":17}')
            vault.migrate(folder)
            vault.checkpoint(p)
            p.write_text("{")
            self.assertTrue(vault.migrate(folder))
            self.assertEqual(json.loads(p.read_bytes()),dict(hb_english=False,hb_theme=3,unknown=17,hb_schema=2,hide_to_system_tray=True))
            self.assertEqual(vault.reveal(vault.protect("sample")),"sample")

    def test_unknown_profile_preserved(self):
        import vault,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            p=folder/"ui_settings.json"
            for raw in (b'{"hb_schema":7}',b'not-json'):
                p.write_bytes(raw)
                with self.assertRaises((ValueError,FileNotFoundError)):
                    vault.migrate(folder)
                self.assertEqual(p.read_bytes(),raw)

    def test_windows_eligibility(self):
        from types import SimpleNamespace
        from studio import Studio
        h=SimpleNamespace(names={"44":"Example"},owned={(51,101.5):"44"},lib={})
        self.assertTrue(Studio.include(h,(51,101.5,991)))
        self.assertFalse(Studio.include(h,(51,108.1,991)))  # PID reuse
        h.lib.update(external=True,excluded=["44"])
        self.assertFalse(Studio.include(h,(51,101.5,992)))
        self.assertTrue(Studio.include(h,(52,108.1,993)))

    def test_stop_during_queue(self):
        from classes.account_manager import RobloxAccountManager
        from unittest.mock import patch,Mock
        m=Mock()
        with patch("features.account_actions.is_multi_roblox_running",return_value=False):
            self.assertFalse(RobloxAccountManager.launch_roblox(m,"demo",_hb_check=lambda:False))
        m._launch_roblox.assert_not_called()
