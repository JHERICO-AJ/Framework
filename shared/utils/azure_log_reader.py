"""AzureLogReader -- reads the live container log of the QA web app. STRICTLY READ-ONLY.

How: a person signs in to Microsoft in a browser window (nothing is typed into the code, no password is stored anywhere); the token lives in memory only, for the run.
With it the class makes ONE kind of call: an HTTP GET to /api/logstream of the app's Kudu site (the same stream the portal's "Log stream" shows). Guards:
only GET, only that path, only the SCM host of the QA app, no call to the Azure management API, nothing that can switch logging on, restart or write.
Of everything that arrives only the security entries are kept (category OmniOps.Security, event 2810, plus the message line that follows): the rest of the log
can hold data of other people and is thrown away as it is read.

It is opt-in (AZURE_LOG_READ=1): the sign-in window opens at the first burst and a person has to complete it. Without that, or without the azure-identity
package, the log checks skip instead of failing.
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from urllib.parse import urlparse

import requests

from shared.config.settings import AZURE_LOG_READ, AZURE_SCM_HOST, AZURE_TENANT_ID, BASE_URL
from shared.utils.azure_log_unavailable import AzureLogUnavailable

LOG_STREAM_PATH = "/api/logstream"                  # the only path this class requests
TOKEN_SCOPE = "https://management.azure.com/.default"   # a Microsoft sign-in token; it is only sent to the SCM host below, never to the management API
SECURITY_MARKER = "OmniOps.Security[2810]"


class AzureLogReader:
    def __init__(self, scm_host=None, tenant_id=AZURE_TENANT_ID, enabled=AZURE_LOG_READ, startup_wait_s=6.0, settle_wait_s=12.0):
        self.scm_host = scm_host or AZURE_SCM_HOST or scm_host_of(BASE_URL)
        self.tenant_id = tenant_id
        self.enabled = enabled
        self.startup_wait_s = startup_wait_s      # time for the stream to connect before the traffic starts
        self.settle_wait_s = settle_wait_s        # time for the last entries to arrive after the traffic ends
        self._credential = None

    def unavailable_reason(self):
        """None when the log can be attempted, otherwise the reason it cannot."""
        if not self.enabled:
            return "set AZURE_LOG_READ=1 in .env (a Microsoft sign-in window opens at the first burst)"
        if not self.scm_host:
            return "the SCM host of the QA app could not be worked out from BASE_URL (set AZURE_SCM_HOST)"
        try:
            import azure.identity  # noqa: F401
        except ImportError:
            return "the azure-identity package is not installed (pip install -r requirements.txt)"
        return None

    def _token(self):
        """Signs in once (browser window) and keeps the token in memory."""
        if self._credential is None:
            from azure.identity import InteractiveBrowserCredential
            self._credential = InteractiveBrowserCredential(tenant_id=self.tenant_id or None)
        try:
            return self._credential.get_token(TOKEN_SCOPE).token
        except Exception as error:      # sign-in closed, MFA failed, no permission...
            raise AzureLogUnavailable(f"the Microsoft sign-in did not complete: {str(error)[:200]}") from error

    @contextmanager
    def capture(self):
        """Streams the log while the `with` block runs and yields a list filled with the SECURITY entries received. Raises AzureLogUnavailable if the stream does not start."""
        reason = self.unavailable_reason()
        if reason:
            raise AzureLogUnavailable(reason)
        url = f"https://{self.scm_host}{LOG_STREAM_PATH}"
        try:
            response = requests.get(url, headers={"Authorization": f"Bearer {self._token()}"}, stream=True, timeout=(15, None))
        except requests.RequestException as error:
            raise AzureLogUnavailable(f"the log stream could not be opened: {str(error)[:200]}") from error
        if response.status_code != 200:
            response.close()
            raise AzureLogUnavailable(f"the log stream answered HTTP {response.status_code} (the Kudu site may not accept this token or the account has no read access)")

        kept = []
        stop = threading.Event()

        def read_stream():
            keep_next = False
            try:
                for raw in response.iter_lines(decode_unicode=True):
                    if stop.is_set():
                        return
                    line = raw or ""
                    if SECURITY_MARKER in line:
                        kept.append(line)
                        keep_next = True
                    elif keep_next:
                        kept.append(line)           # the message of the entry sits on the next line
                        keep_next = False
            except (requests.RequestException, ValueError, AttributeError):
                return                              # the connection was closed on purpose

        reader = threading.Thread(target=read_stream, daemon=True)
        reader.start()
        try:
            time.sleep(self.startup_wait_s)
            yield kept
            time.sleep(self.settle_wait_s)
        finally:
            stop.set()
            response.close()
            reader.join(timeout=5)
