# SPDX-License-Identifier: GPL-3.0-only
"""Run the upstream worker with no Roblox, network or process control."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from features import auto_rejoin as ar


class Recover(unittest.TestCase):
    def test_disconnect_and_cancel(self):
        manager = SimpleNamespace(accounts={"demo": {"user_id": 123}})
        history = []
        worker = ar.AutoRejoinWorker("demo", {"place_id": "42", "max_retries": 1}, manager,
                                     lambda _, state: history.append(state))
        active = (100, 1.0)
        worker._process_identity = active
        probes = iter(["unavailable", "in_game", "disconnected", "disconnected"])
        def sample(*args, **kwargs):
            return next(probes), ""
        with (patch.object(ar, "_identity_matches", return_value=True),
              patch.object(ar, "find_running_processes_for_user", return_value=set()),
              patch.object(ar, "_terminate_process", return_value=(True, "")) as close,
              patch.object(worker, "_is_in_game", side_effect=sample) as check,
              patch.object(worker, "_launch_and_track", return_value=True) as launch,
              patch.object(worker._stop, "wait", return_value=False),
              patch.object(worker, "_wait", side_effect=[False,False,False,True,True])):
            # Stop the real decision loop after one successful simulated rejoin.
            def after_wait(seconds):
                return seconds == 10 and launch.called
            worker._stop.wait.side_effect = after_wait
            worker._run()
            self.assertEqual(check.call_count,4)
            self.assertEqual(close.call_args.args[0],active)
            self.assertEqual(launch.call_count,1)
            self.assertEqual(launch.call_args.args[:2],("123","42"))
            self.assertTrue(history[-3].startswith("Rejoining"))
            self.assertTrue(history[-2].startswith("ACTIVE"))
            self.assertEqual(history[-1],"INACTIVE")
            worker.stop()
            self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
