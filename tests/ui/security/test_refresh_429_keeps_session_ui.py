"""OF-591 / SEC-22 -- a 429 on refresh must not close the user's session nor say it expired (Qase case 2254, AC1).

A logged-in user, the refresh limit of the tester's IP exhausted (125 requests without credentials, as in the API cases) and then the access token is dropped so the
application has to refresh it: opening another module makes the screen call the API, get 401 and call POST /api/RefreshToken/refresh, which now answers 429.
"""
import time

import pytest

from shared.domain import rate_limit_catalog as catalog
from tests.api.security.support import WINDOW_STILL_OPEN_S

pytestmark = [pytest.mark.ui, pytest.mark.rate_limit]

MODULE_LINK = "a[href^='/monitoring']"
SESSION_EXPIRED_TEXT = r"session.{0,20}expired|expired.{0,20}session|sesi[oó]n.{0,20}expir|please (log|sign) in again"


def test_c2254_a_429_on_refresh_does_not_close_the_session_nor_show_it_expired(refresh_exhausted_session):
    session, page = refresh_exhausted_session, refresh_exhausted_session.page
    assert session.burst.limited, f"the refresh limit could not be exhausted: answers {dict(session.burst.status_counts)}"

    assert time.monotonic() - session.exhausted_at < WINDOW_STILL_OPEN_S, "the refresh limit may already have been released: the case started too late after the burst"
    refresh_answers = []
    page.on("response", lambda reply: refresh_answers.append(reply.status) if catalog.REFRESH[1] in reply.url else None)
    page.context.clear_cookies(name="auth_token")           # the access token "expired": the next API call gets 401 and the application tries to refresh
    page.click(MODULE_LINK)
    page.wait_for_timeout(5000)

    assert refresh_answers, "the application never called refresh, so the case did not exercise the 429 on refresh"
    assert set(refresh_answers) == {429}, f"refresh should answer 429 while its limit is exhausted: {refresh_answers}"
    assert "/login" not in page.url, f"the 429 on refresh sent the user to the login screen: {page.url}"
    assert page.get_by_text(SESSION_EXPIRED_TEXT, exact=False).count() == 0 if False else not page.locator(f"text=/{SESSION_EXPIRED_TEXT}/i").count(), \
        "a 'session expired' message is on screen"
