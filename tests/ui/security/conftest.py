"""Fixtures of the login-screen rate-limit tests (OF-591 / SEC-22, Qase cases 2252-2254).

They send real traffic to the login and refresh endpoints of the QA environment, so they are opt-in (RATE_LIMIT_TESTS=1, see tests/conftest.py), wait for the
same quiet time as the API bursts (shared/utils/quiet_window.py) and only use invented @example.invalid emails for the failed attempts.
"""
import time

import pytest

from framework_api.services.rate_limit_probe_service import RateLimitProbeService
from framework_ui.browser.browser_factory import BrowserFactory
from framework_ui.pages.auth.login_page import LoginPage
from shared.domain import rate_limit_catalog as catalog
from shared.utils.quiet_window import QuietWindow
from tests.api.security.support import WRONG_PASSWORD, invented_email
from tests.ui.security.support.blocked_login_screen import BlockedLoginScreen
from tests.ui.security.support.refresh_exhausted_session import RefreshExhaustedSession

ATTEMPTS_TO_BLOCK = catalog.LOGIN_PER_IP_AND_EMAIL + 1     # 10 normal attempts, the 11th goes over the IP + email limit


@pytest.fixture(scope="session")
def security_browser(require_omniops):
    factory = BrowserFactory()
    factory.__enter__()
    try:
        yield factory
    finally:
        factory.__exit__(None, None, None)


@pytest.fixture(scope="session")
def quiet_window():
    return QuietWindow()


def attempt_until_blocked(login, email):
    statuses, warning_before_last = [], False
    for number in range(1, ATTEMPTS_TO_BLOCK + 1):
        if number == ATTEMPTS_TO_BLOCK:
            warning_before_last = login.rate_limit_message() is not None
        statuses.append(login.attempt(email, WRONG_PASSWORD))
    return statuses, warning_before_last


@pytest.fixture(scope="session")
def blocked_login_screen(security_browser, quiet_window):
    """Opens the login screen and presses the login button 11 times in a row with an invented email. With a fixed 1-minute window a burst can be split in two by the moment
    the window restarts and then no attempt goes over the limit: the sequence is repeated ONCE (new email, after the quiet time) before that counts as a finding."""
    for _ in range(2):
        quiet_window.wait("login")
        login = LoginPage(security_browser.new_isolated_page()).open_form()
        email = invented_email("ui-lock")
        statuses, warning_before_last = attempt_until_blocked(login, email)
        quiet_window.mark("login")
        if 429 in statuses:
            break
        login.page.context.close()
    login.page.wait_for_timeout(500)                    # let the screen paint the answer of the last attempt
    return BlockedLoginScreen(login, email, statuses, warning_before_last)


# ---- 2254: a user who is already inside while the refresh limit is exhausted ----------------------------------------------------
@pytest.fixture(scope="session")
def refresh_exhausted_session(security_browser, quiet_window, credentials):
    """A logged-in user (the main QA account, valid password) and then the refresh limit of the tester's IP exhausted with 125 requests without credentials."""
    quiet_window.wait("login")
    page = security_browser.new_isolated_page()
    LoginPage(page).login(credentials["email"], credentials["password"], method="native")
    quiet_window.mark("login")
    page.wait_for_url(lambda url: "/login" not in url, timeout=15000)      # the single-page app leaves /login a moment after the answer
    probe = RateLimitProbeService()
    for _ in range(2):
        quiet_window.wait("refresh")
        burst = probe.burst(catalog.REFRESH, catalog.REFRESH_PER_IP + 5)
        quiet_window.mark("refresh")
        if burst.limited:
            break
    return RefreshExhaustedSession(page, burst)
