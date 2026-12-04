"""RefreshExhaustedSession -- a logged-in page while the refresh limit is exhausted (OF-591 / SEC-22, case 2254)."""
import time


class RefreshExhaustedSession:
    def __init__(self, page, burst):
        self.page = page
        self.burst = burst
        self.exhausted_at = time.monotonic()
