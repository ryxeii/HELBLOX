# SPDX-License-Identifier: GPL-3.0-only
import unittest
from evidence import check_pair


class Evidence(unittest.TestCase):
    def setUp(self):
        self.ids = {11: (1, 100.), 22: (2, 200.)}
        self.live = {1: (100., None), 2: (200., None)}
        self.rows = {u: dict(user_id=u, in_game=True, place_id=3, game_id="X") for u in self.ids}

    def check(self, expected, users=(11, 22)):
        self.assertEqual(check_pair(users, self.ids, self.live, self.rows, 3, "X"), expected)

    def test_consistent(self):
        self.check("CONSISTENT_SAMPLE")

    def test_duplicate_user(self):
        self.check("ACCOUNTS", (11, 11))

    def test_pid_reuse(self):
        self.live[2] = (202., None)
        self.check("PROCESS")

    def test_one_process(self):
        self.ids[22] = self.ids[11]
        self.check("SHARED_PID")

    def test_no_presence(self):
        self.rows.clear()
        self.check("PRESENCE")

    def test_swapped_user(self):
        self.rows[11]["user_id"] = 22
        self.check("PRESENCE")

    def test_login_screen(self):
        self.rows[22]["in_game"] = False
        self.check("PRESENCE")

    def test_wrong_place(self):
        self.rows[11]["place_id"] = 4
        self.check("PLACE")

    def test_no_job(self):
        del self.rows[11]["game_id"]
        self.check("SERVER")


if __name__ == "__main__":
    unittest.main()
