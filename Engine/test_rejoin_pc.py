# SPDX-License-Identifier: GPL-3.0-only
import os,tempfile,time,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from sessions import GameEvidence
from rejoin_pc import PCWorker

class DesktopRecovery(unittest.TestCase):
    def setUp(self):
        self.events=[]
        self.w=PCWorker("demo",dict(place_id="42",private_server="fixture"),Mock(),lambda _,s:self.events.append(s))
        self.w.bind("123",(100,2),GameEvidence())
        self.w._can_launch=Mock(return_value=True)
        self.w._launch_and_track=Mock(return_value=False)
        self.w.release_disconnected=Mock(return_value=True)

    def test_mobile(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,LOCALAPPDATA=d):
            logs=Path(d)/"Roblox/logs"
            logs.mkdir(parents=True)
            file=logs/"Player_last.log"
            file.write_text("browsertrackerid:12345\nuserid: 123,\nConnection accepted\n")
            tokens={(100,time.time()-1):("12345","123")}
            scan=self.w.evidence.scan
            self.assertEqual(scan(tokens)["123"],"active")
            with file.open("a") as out:
                out.write("[FLog::Network] Client has been disconnected with reason: This game has been disconnected because you have joined a game from another device\n")
            self.assertEqual(scan(tokens)["123"],"disconnected")
            with file.open("a") as out:out.write("Joining game\nConnection accepted\n")
            self.assertEqual(scan(tokens)["123"],"active")

    @patch("rejoin_pc.ar.find_running_processes_for_user",side_effect=[{(100,2)},set()])
    def test_window_open(self,lookup):
        w=self.w
        w.local=Mock(side_effect=["disconnected","disconnected","disconnected","gone"])
        w._stop.wait=Mock(side_effect=[False,True])
        w._run()
        w.release_disconnected.assert_called_once()
        w._launch_and_track.assert_called_once_with("123","42","fixture","")

    @patch("rejoin_pc.ar.find_running_processes_for_user",return_value=set())
    def test_gone_offline_backoff_and_cancel(self,lookup):
        w=self.w
        w.local=Mock(return_value="gone")
        w._can_launch.return_value=False
        w.recover()
        w._launch_and_track.assert_not_called()
        w._can_launch.return_value=True
        w.recover()
        w.recover()
        w._launch_and_track.assert_called_once()
        w.attempts.clear()
        w.stop()
        w._run()
        w._launch_and_track.assert_called_once()
        w.release_disconnected.assert_not_called()

    @patch("rejoin_pc.ar.find_running_processes_for_user",return_value={(101,3)})
    def test_duplicate_and_restrictions(self,lookup):
        for state in ("refused","challenge","restricted"):
            self.w.local=Mock(return_value=state)
            self.w._run()
        self.w.local=Mock(return_value="disconnected")
        self.assertTrue(self.w.recover())
        self.w.release_disconnected.assert_not_called()
        self.w._launch_and_track.assert_not_called()
