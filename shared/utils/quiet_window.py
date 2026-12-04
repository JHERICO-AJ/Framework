"""QuietWindow -- makes a burst wait until its endpoint has had no traffic for a while (the ticket asks for 2 minutes between cases).

The last traffic time of each endpoint is kept in a small file (inside reports/, which git ignores), so two pytest runs started one after
the other still respect the quiet time.
"""
from __future__ import annotations

import json
import os
import time

from shared.config.settings import RATE_LIMIT_QUIET_S, ROOT

STATE_FILE = os.path.join(ROOT, "reports", "rate_limit_last_burst.json")


class QuietWindow:
    def __init__(self, quiet_s=RATE_LIMIT_QUIET_S, state_file=STATE_FILE):
        self.quiet_s = quiet_s
        self.state_file = state_file

    def _read(self):
        try:
            with open(self.state_file, encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {}

    def mark(self, endpoint_key):
        """Records that `endpoint_key` just received traffic."""
        state = self._read()
        state[endpoint_key] = time.time()
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        with open(self.state_file, "w", encoding="utf-8") as handle:
            json.dump(state, handle)

    def seconds_to_wait(self, endpoint_key):
        last = self._read().get(endpoint_key)
        return 0.0 if last is None else max(0.0, self.quiet_s - (time.time() - last))

    def wait(self, endpoint_key):
        time.sleep(self.seconds_to_wait(endpoint_key))
