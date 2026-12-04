"""ProbeResponse -- one answer of a probed endpoint, as the server gave it (status, headers, body)."""
from __future__ import annotations

from dataclasses import dataclass, field

from shared.utils.parsing import parse_json_or_none


@dataclass(frozen=True)
class ProbeResponse:
    status_code: int
    body_text: str = ""
    headers: dict = field(default_factory=dict)      # header names in lower case

    @property
    def retry_after(self):
        return self.headers.get("retry-after")

    @property
    def body_json(self):
        return parse_json_or_none(self.body_text)

    @property
    def is_rate_limited(self):
        return self.status_code == 429
