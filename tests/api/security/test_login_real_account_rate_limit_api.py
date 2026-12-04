"""OF-591 / SEC-22 -- the real account of the login limit (Qase case 2250). Runs LAST (marker account_lock, see tests/conftest.py).

With the dedicated QA account without roles (QUOTATION_NOROLE) and ONLY wrong passwords: attempts 1-10 answer 401 (the account lock of SEC-20 starts at the 5th wrong
password and the answer stays 401) and attempt 11 answers 429, exactly like an unknown email. The lock lasts 15 minutes and cannot be lifted earlier; the optional second test waits for it
(RATE_LIMIT_WAIT_ACCOUNT_LOCK=1) and proves the account works again. Never run this against an account a person uses.
"""
import time

import pytest

from shared.config.credentials import load_role_credentials
from shared.config.settings import RATE_LIMIT_WAIT_ACCOUNT_LOCK
from shared.domain import rate_limit_catalog as catalog
from tests.api.security.support import login_body

pytestmark = [pytest.mark.api, pytest.mark.rate_limit, pytest.mark.account_lock]

LOCK_SECONDS = 15 * 60


@pytest.fixture(scope="session")
def role_free_credentials():
    credentials = load_role_credentials("NOROLE")
    if not credentials:
        pytest.skip("QUOTATION_NOROLE_* is not set in .env")
    return credentials


@pytest.fixture(scope="session")
def real_account_attempts(role_free_credentials, rate_limit_probe, quiet_window):
    """11 sequential wrong-password logins of the real account; returns the list of answers in order."""
    quiet_window.wait("login")
    answers = [rate_limit_probe.send(catalog.LOGIN, json_body=login_body(role_free_credentials["email"])) for _ in range(catalog.LOGIN_PER_IP_AND_EMAIL + 1)]
    quiet_window.mark("login")
    return answers, time.monotonic()


def test_c2250_real_account_attempts_1_to_10_answer_401_and_attempt_11_answers_429(real_account_attempts):
    answers, _ = real_account_attempts
    first_ten = [a.status_code for a in answers[:10]]
    assert first_ten == [401] * 10, f"attempts 1-10 answered {first_ten} (the account lock keeps the answer at 401)"
    eleventh = answers[10]
    assert eleventh.status_code == 429, f"attempt 11 answered {eleventh.status_code}"
    assert eleventh.retry_after == catalog.RETRY_AFTER_SECONDS
    body = eleventh.body_json
    assert isinstance(body, dict) and set(body) == {"status", "traceId"}, f"the 429 of a real email is not the same as the one of an unknown email: {eleventh.body_text!r}"


@pytest.mark.skipif(not RATE_LIMIT_WAIT_ACCOUNT_LOCK, reason="waits 15 minutes for the account lock to expire; set RATE_LIMIT_WAIT_ACCOUNT_LOCK=1 to run it")
def test_c2250_the_account_is_usable_again_after_the_15_minute_lock(real_account_attempts, role_free_credentials, rate_limit_probe):
    _, finished_at = real_account_attempts
    time.sleep(max(0.0, LOCK_SECONDS + 30 - (time.monotonic() - finished_at)))
    answer = rate_limit_probe.send(catalog.LOGIN, json_body={"email": role_free_credentials["email"], "password": role_free_credentials["password"]})
    assert answer.status_code == 200, f"15 minutes after the lock the correct password answered {answer.status_code}"
