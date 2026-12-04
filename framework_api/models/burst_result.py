"""BurstResult -- what a burst of requests against one endpoint got back."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime


@dataclass
class BurstResult:
    responses: list = field(default_factory=list)        # ProbeResponse, in the order they were sent
    elapsed_s: float = 0.0
    finished_at: float = 0.0                              # time.monotonic() when the last answer arrived
    log_lines: list = field(default_factory=list)         # security-log lines captured during the burst (empty when the log is not readable)
    retried: bool = False                                 # True when the first burst got no 429 and was repeated once (a window restart can split a burst)
    log_captured: bool = False                            # True when the log WAS read (an empty list then means "no entries")

    @property
    def status_counts(self):
        return Counter(r.status_code for r in self.responses)

    @property
    def limited(self):
        return [r for r in self.responses if r.is_rate_limited]

    @property
    def not_limited(self):
        return [r for r in self.responses if not r.is_rate_limited]

    def count_status(self, *statuses):
        return sum(1 for r in self.responses if r.status_code in statuses)

    def server_window(self, before_s=3, after_s=20):
        """(start, end) of the burst on the server's clock, from the Date header of its answers, widened a little (the Date header has a resolution of one second and the log
        arrives a moment later). Used to ignore the log history that the stream replays when it connects. None when no answer carried a Date header."""
        moments = []
        for response in self.responses:
            raw = response.headers.get("date")
            if raw:
                moments.append(parsedate_to_datetime(raw).astimezone(timezone.utc))
        if not moments:
            return None
        return min(moments) - timedelta(seconds=before_s), max(moments) + timedelta(seconds=after_s)
