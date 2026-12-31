"""No real profiles, launches or real shutdowns."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch,MagicMock
from PySide6.QtCore import QLockFile
from profile_store import migrate,candidates
import layout


class Update(unittest.TestCase):
    def test_isolated_migration(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            old=root/"HELBLOX_old/data/live275"
            old.mkdir(parents=True)
            dest=root/"stable"
            (old/"saved_accounts.json").write_text('{"encrypted":true,"data":"fixture"}')
            (old/"encryption_config.json").write_text('{"encryption_enabled":true}')
            (old/"auto_rejoin.json").write_text("{}")
            (old/"events.log").write_text("excluded")
            self.assertIn(old,candidates(root/"HELBLOX_new"))
            lock=QLockFile(str(old/"helblox.lock"))
            self.assertTrue(lock.tryLock(0))
            with self.assertRaises(RuntimeError):
                migrate(old,dest)
            lock.unlock()
            migrate(old,dest)
            self.assertEqual(len(list(dest.iterdir())),3)
            for name in ("saved_accounts.json","auto_rejoin.json","encryption_config.json"):
                self.assertEqual((old/name).read_bytes(),(dest/name).read_bytes())
            with self.assertRaises(ValueError):
                migrate(old,dest)
            (old/"saved_accounts.json").write_text('{"encrypted":false}')
            with self.assertRaises(ValueError):
                migrate(old,root/"other")
            self.assertFalse((root/"other").exists())

    def test_close_only_identified(self):
        p=layout.Placement()
        keys=[(1,1,345),(2,2,0),(3,3,789)]
        with patch.object(layout,"inventory",return_value={k:(MagicMock(),False) for k in keys}), \
             patch.object(layout,"same",side_effect=lambda k:k==keys[0]), \
             patch.object(layout.win32process,"GetWindowThreadProcessId",side_effect=lambda h:(0,1 if h==345 else 3)), \
             patch.object(layout.win32gui,"PostMessage") as post:
            self.assertEqual(p.control(set(keys),"close"),1)
            post.assert_called_once_with(345,layout.win32con.WM_CLOSE,0,0)

    def test_flags_and_frame(self):
        with patch.object(layout.win32gui,"GetWindowRect",return_value=(-1,6,647,486)), \
             patch.object(layout,"visible_rect",return_value=(7,6,639,478)), \
             patch.object(layout.win32gui,"SetWindowPos") as move:
            layout.Placement.adjust(123,(645,6,1277,478))
            move.assert_called_once_with(123,0,637,6,648,480,0x4614)


if __name__=="__main__":
    unittest.main()
