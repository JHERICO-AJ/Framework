"""Fixtures of the rate-limit tests (OF-591 / SEC-22, Qase suite "OF-591 · SEC-22 Rate Limiting General" under "Security QoS").

Every burst runs ONCE per session (session-scoped fixture) and several cases read what it got back, so the QA environment receives the least traffic
possible. Each burst first waits for the quiet time of its endpoint (shared/utils/quiet_window.py) and, when AZURE_LOG_READ=1, reads the
security log READ-ONLY while the burst runs (shared/utils/azure_log_reader.py). The whole suite is opt-in: RATE_LIMIT_TESTS=1.
"""
import pytest

from framework_api.services.rate_limit_probe_service import RateLimitProbeService
from shared.domain import rate_limit_catalog as catalog
from shared.utils.azure_log_reader import AzureLogReader
from shared.utils.azure_log_unavailable import AzureLogUnavailable
from shared.utils.quiet_window import QuietWindow
from tests.api.security.support import invented_email, login_body

BURST_MAX_SECONDS = 30      # a burst slower than this could straddle two 1-minute windows and its counts would mean nothing


@pytest.fixture(scope="session")
def rate_limit_probe(require_omniops):
    return RateLimitProbeService()


@pytest.fixture(scope="session")
def static_asset_path(rate_limit_probe):
    """Path of a script under /assets/ linked by the home page (OF-583 cases of static files)."""
    import re
    from shared.domain import security_headers_catalog as headers
    found = re.search(headers.ASSET_PATH_PATTERN, rate_limit_probe.send(headers.HOME).body_text)
    if not found:
        pytest.skip("the home page links no script under /assets/")
    return found.group(0)


@pytest.fixture(scope="session")
def quiet_window():
    return QuietWindow()


@pytest.fixture(scope="session")
def azure_log_reader():
    return AzureLogReader()


@pytest.fixture(scope="session")
def run_burst(rate_limit_probe, quiet_window, azure_log_reader):
    """run(key, endpoint, count, vary_request=None, wait_quiet=True, capture_log=True, limit=None) -> BurstResult.

    With `limit` given: the limit window is fixed (1 minute), so a burst can be split in two by the moment the window restarts and then no request goes over the
    limit. When a burst of more than `limit` requests gets no 429 at all, it is repeated ONCE after the quiet time; two bursts in a row without a 429 is a real finding."""
    def send(endpoint, count, vary_request, capture_log):
        if capture_log and azure_log_reader.unavailable_reason() is None:
            try:
                with azure_log_reader.capture() as lines:
                    result = rate_limit_probe.burst(endpoint, count, vary_request)
                result.log_lines = list(lines)
                result.log_captured = True
                return result
            except AzureLogUnavailable:
                pass                    # the stream did not start: no burst was sent yet, send it without reading the log
        return rate_limit_probe.burst(endpoint, count, vary_request)

    def run(key, endpoint, count, vary_request=None, wait_quiet=True, capture_log=True, limit=None):
        if wait_quiet:
            quiet_window.wait(key)
        result = send(endpoint, count, vary_request, capture_log)
        quiet_window.mark(key)
        if limit is not None and count > limit and not result.limited:
            quiet_window.wait(key)
            result = send(endpoint, count, vary_request, capture_log)
            result.retried = True
            quiet_window.mark(key)
        if result.elapsed_s > BURST_MAX_SECONDS:
            pytest.fail(f"the burst of {count} requests to {endpoint[1]} took {result.elapsed_s:.0f} s (more than {BURST_MAX_SECONDS} s): "
                        "it may straddle two limit windows, so its counts are not reliable")
        return result
    return run


# ---- login ----------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="session")
def email_burst(run_burst):
    """11 logins with the SAME invented email: the 11th goes over the IP + email limit (10)."""
    email = invented_email("e1b")
    result = run_burst("login", catalog.LOGIN, catalog.LOGIN_PER_IP_AND_EMAIL + 1, lambda index: {"json_body": login_body(email)}, limit=catalog.LOGIN_PER_IP_AND_EMAIL)
    result.email = email
    return result


@pytest.fixture(scope="session")
def ip_burst(run_burst):
    """31 logins, each with a DIFFERENT invented email: the 31st goes over the IP limit (30) without touching any IP + email counter."""
    stamp = invented_email("e1")
    result = run_burst("login", catalog.LOGIN, catalog.LOGIN_PER_IP + 1, lambda index: {"json_body": login_body(f"{index}-{stamp}")}, limit=catalog.LOGIN_PER_IP)
    return result


@pytest.fixture(scope="session")
def normalization_burst(run_burst):
    """11 logins with the same address written in three ways (lower case, upper case, spaces around): counted as ONE email."""
    base = invented_email("norm")
    spellings = [base, base.upper(), f"  {base}  "]
    result = run_burst("login", catalog.LOGIN, catalog.LOGIN_PER_IP_AND_EMAIL + 1,
                       lambda index: {"json_body": login_body(spellings[index % 3])}, limit=catalog.LOGIN_PER_IP_AND_EMAIL)
    return result


@pytest.fixture(scope="session")
def forged_header_burst(run_burst):
    """11 logins with the same email, each with a different invented X-Forwarded-For."""
    email = invented_email("xff")
    result = run_burst("login", catalog.LOGIN, catalog.LOGIN_PER_IP_AND_EMAIL + 1,
                       lambda index: {"json_body": login_body(email), "headers": {"X-Forwarded-For": f"203.0.113.{index + 1}"}},
                       limit=catalog.LOGIN_PER_IP_AND_EMAIL)
    return result


# ---- the other endpoints ----------------------------------------------------------------------------------------------------
@pytest.fixture(scope="session")
def refresh_burst(run_burst):
    """125 refresh requests without credentials: 120 normal answers and 5 over the limit (5 rejections is also what the log check counts)."""
    return run_burst("refresh", catalog.REFRESH, catalog.REFRESH_PER_IP + 5, limit=catalog.REFRESH_PER_IP)


@pytest.fixture(scope="session")
def microsoft_login_burst(run_burst):
    return run_burst("microsoft", catalog.MICROSOFT_LOGIN, catalog.MICROSOFT_AUTH_PER_IP + 1, limit=catalog.MICROSOFT_AUTH_PER_IP)


@pytest.fixture(scope="session")
def microsoft_shared_burst(run_burst):
    """30 requests to the Microsoft login and right after 31 to the callback: one shared quota of 60. Returns (login_result, callback_result)."""
    login_result = run_burst("microsoft", catalog.MICROSOFT_LOGIN, 30, capture_log=False)
    callback_result = run_burst("microsoft", catalog.MICROSOFT_CALLBACK, 31, wait_quiet=False, capture_log=False)
    return login_result, callback_result


@pytest.fixture(scope="session")
def data_intake_burst(run_burst):
    return run_burst("data-intake", catalog.DATA_INTAKE_SAVE, catalog.DATA_INTAKE_SAVE_PER_IP + 1, lambda index: {"json_body": {}}, limit=catalog.DATA_INTAKE_SAVE_PER_IP)


@pytest.fixture(scope="session")
def data_intake_two_senders_burst(run_burst):
    """16 + 16 Data Intake save requests, the two halves with different (invented) credentials, all from this one public IP, in a single burst."""
    senders = ("Bearer invented-sender-a", "Bearer invented-sender-b")
    return run_burst("data-intake", catalog.DATA_INTAKE_SAVE, 2 * (catalog.DATA_INTAKE_SAVE_PER_IP // 2 + 1),
                     lambda index: {"json_body": {}, "headers": {"Authorization": senders[index % 2]}}, limit=catalog.DATA_INTAKE_SAVE_PER_IP)


@pytest.fixture(scope="session")
def inbound_email_burst(run_burst):
    return run_burst("inbound-email", catalog.INBOUND_EMAIL, catalog.INBOUND_EMAIL_PER_IP + 1, lambda index: {"json_body": {}}, limit=catalog.INBOUND_EMAIL_PER_IP)


@pytest.fixture(scope="session")
def health_burst(run_burst):
    return run_burst("health", catalog.HEALTH, 130, capture_log=False)
