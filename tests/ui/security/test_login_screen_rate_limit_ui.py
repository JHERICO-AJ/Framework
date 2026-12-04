"""OF-591 / SEC-22 -- the login screen when the login endpoint answers 429 (Qase cases 2252 and 2253). This is the only screen change of the ticket (AC1 and Mockups).

11 attempts in a row with the SAME invented email (@example.invalid) go over the IP + email limit (10 per minute): the 11th is rejected. The two cases are one story told in
order, so they share one screen (fixture blocked_login_screen): 2252 looks at it blocked, 2253 waits for the countdown to end and tries again. Keep the file order.
"""
import re

import pytest

from shared.config.settings import RATE_LIMIT_WINDOW_S
from tests.api.security.support import WRONG_PASSWORD

pytestmark = [pytest.mark.ui, pytest.mark.rate_limit]


def test_c2252_login_screen_on_429_shows_warning_countdown_and_disabled_form(blocked_login_screen):
    screen, login = blocked_login_screen, blocked_login_screen.login
    assert screen.statuses[:10] == [401] * 10, f"attempts 1-10 should be normal wrong-credentials answers: {screen.statuses}"
    assert screen.statuses[10] == 429, f"the 11th attempt should be rejected with 429: {screen.statuses}"
    assert not screen.warning_before_last, "the 429 warning was already on screen before the 11th attempt"

    login.wait_blocked()
    warning = login.rate_limit_message()
    assert warning is not None, f"the 11th attempt did not show 'Too many failed attempts. Please wait.'. The screen shows: {login.card_text()}"
    assert warning.inner_text().strip() == "Too many failed attempts. Please wait.", warning.inner_text()
    red, green, blue = (int(value) for value in re.findall(r"\d+", warning.evaluate("element => getComputedStyle(element).color"))[:3])
    assert red > green + 50 and red > blue + 50, f"the warning is not red: rgb({red}, {green}, {blue})"

    countdown = login.countdown_seconds()
    assert countdown is not None, f"the login button should read 'Wait Ns' but reads {login.submit_text()!r}"
    assert 1 <= countdown <= RATE_LIMIT_WINDOW_S, f"the countdown should be about {RATE_LIMIT_WINDOW_S:.0f} and counting down, it shows {countdown}"
    assert login.disabled_controls() == {"email": True, "password": True, "submit": True, "microsoft": True}, login.disabled_controls()


def test_c2253_login_screen_recovers_when_the_countdown_ends_and_a_new_attempt_gets_the_normal_message(blocked_login_screen):
    screen, login = blocked_login_screen, blocked_login_screen.login
    login.wait_countdown_end()

    assert login.rate_limit_message() is None, "the 429 warning is still on screen after the countdown ended"
    assert login.submit_text().lower() == "sign in", f"the button should return to its normal text, it reads {login.submit_text()!r}"
    assert login.disabled_controls() == {"email": False, "password": False, "submit": False, "microsoft": False}, login.disabled_controls()

    status = login.attempt(screen.email, WRONG_PASSWORD)
    login.page.wait_for_timeout(500)
    assert status == 401, f"a new attempt after the countdown should get the normal 401, got {status}"
    assert login.rate_limit_message() is None, "the 429 warning came back on the new attempt"
    assert login.wrong_credentials_message() == "Invalid credentials", login.wrong_credentials_message()
