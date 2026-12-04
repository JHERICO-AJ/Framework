"""RateLimitProbeService -- sends single requests and bursts to the rate-limited endpoints (OF-591 / SEC-22).

It never retries and never follows redirects: the tests assert exactly what the server answers (a 429 must not be hidden by a retry, and the
Microsoft endpoints answer 302 towards login.microsoftonline.com, where no traffic must go). Requests carry no cookies. Bursts run in parallel
(like the `xargs -P 10` of the ticket) so the whole burst fits inside one 1-minute window.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

import requests

from framework_api.models.burst_result import BurstResult
from framework_api.models.probe_response import ProbeResponse
from framework_api.services.source_address_adapter import SourceAddressAdapter
from shared.config.settings import BASE_URL, HTTP_TIMEOUT_S, RATE_LIMIT_BURST_WORKERS


class RateLimitProbeService:
    def __init__(self, base_url=BASE_URL, timeout=HTTP_TIMEOUT_S, workers=RATE_LIMIT_BURST_WORKERS):
        self.base_url = base_url.rstrip("/")
        self.timeout = max(timeout, 30)
        self.workers = workers

    def send(self, endpoint, json_body=None, headers=None, local_address=None):
        """One request to `endpoint` (a (method, path) pair of shared/domain/rate_limit_catalog.py); `local_address` = leave through the network adapter that owns that IPv4."""
        method, path = endpoint
        with requests.Session() as session:
            if local_address:
                session.mount("https://", SourceAddressAdapter(local_address))
                session.mount("http://", SourceAddressAdapter(local_address))
            reply = session.request(method, self.base_url + path, json=json_body, headers=headers or None,
                                    allow_redirects=False, timeout=self.timeout)
        return ProbeResponse(status_code=reply.status_code, body_text=reply.text,
                             headers={name.lower(): value for name, value in reply.headers.items()})

    def burst(self, endpoint, count, vary_request=None):
        """`count` requests at once. vary_request(index) -> {"json_body": ..., "headers": ...} changes each request (a different email, a forged header...)."""
        def one(index):
            options = vary_request(index) if vary_request else {}
            return self.send(endpoint, **options)

        started = time.monotonic()
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            responses = list(pool.map(one, range(count)))
        finished = time.monotonic()
        return BurstResult(responses=responses, elapsed_s=finished - started, finished_at=finished)
