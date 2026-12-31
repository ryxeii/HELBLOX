# SPDX-License-Identifier: GPL-3.0-only
from threading import Lock
from time import monotonic

class Gate:
    """Reserve before waiting on Evanovar's global launch slot."""
    def __init__(self, clock=monotonic):
        self.lock = Lock()
        self.pending = set()
        self.until = {}
        self.clock = clock

    def run(self, uid, running, send):
        if not uid or uid == "0":
            return False
        with self.lock:
            if uid in self.pending:
                return False
            self.pending.add(uid)
        delay = 3
        try:
            if running(uid):
                delay = 0
                return False
            if self.until.get(uid, 0) > self.clock():
                delay = None
                return False
            result = send()
            if result:
                delay = 45
            return result
        finally:
            with self.lock:
                if delay is not None:
                    self.until[uid] = self.clock() + delay
                self.pending.remove(uid)
