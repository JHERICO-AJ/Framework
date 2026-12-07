"""OF-583 / SEC-15 -- the browser receives the five security headers on the calls the application makes after signing in (Qase case 2285).

Signs in with the main QA account (valid password, one login) and records every response the page receives while the application loads: an API call and the negotiation
of the /hubs connection must carry the headers of the ticket (HSTS included, no Server header).
"""
import pytest

from framework_ui.pages.auth.login_page import LoginPage
from shared.config.settings import BASE_URL
from shared.domain import security_headers_catalog as headers
from tests.api.security.support import missing_security_headers

pytestmark = [pytest.mark.ui, pytest.mark.security_headers]

LOAD_SECONDS = 8        # the application needs a few seconds after signing in to call the API and open /hubs


class RecordedResponse:
    def __init__(self, url, status, response_headers):
        self.url = url
        self.status_code = status
        self.headers = {name.lower(): value for name, value in response_headers.items()}


@pytest.fixture(scope="module")
def responses_after_sign_in(security_browser, quiet_window, credentials):
    quiet_window.wait("login")
    page = security_browser.new_isolated_page()
    recorded = []
    page.on("response", lambda reply: recorded.append(RecordedResponse(reply.url, reply.status, reply.headers)) if reply.url.startswith(BASE_URL.rstrip("/")) else None)
    LoginPage(page).login(credentials["email"], credentials["password"], method="native")
    quiet_window.mark("login")
    page.wait_for_url(lambda url: "/login" not in url, timeout=15000)
    page.wait_for_timeout(LOAD_SECONDS * 1000)
    page.context.close()
    return recorded


def test_c2285_a_browser_session_receives_the_five_headers_on_an_api_call_and_on_the_hubs_connection(responses_after_sign_in):
    api_calls = [r for r in responses_after_sign_in if "/api/" in r.url and r.status_code != 429]
    hubs_calls = [r for r in responses_after_sign_in if "/hubs" in r.url]
    assert api_calls, "the application made no API call after signing in"
    assert hubs_calls, "the application made no call to /hubs after signing in"
    findings = [f"{r.url}: {item}" for r in (api_calls[0], hubs_calls[0]) for item in missing_security_headers(r)]
    assert not findings, "; ".join(findings)
