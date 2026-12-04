"""OF-591 / SEC-22 -- the limits must not get in the way of normal use (Qase case 2273).

A valid login followed by a handful of ordinary calls, far below any limit: none of them may answer 429.
"""
import pytest

from framework_api.client.role_session import RoleApiSession

pytestmark = [pytest.mark.api, pytest.mark.rate_limit]

NORMAL_CALLS = 8
AVAILABILITY_PATH = "/api/DataProcessing/fleet/availability-distribution"


def test_c2273_a_valid_login_and_normal_calls_never_receive_429(credentials, require_omniops):
    session = RoleApiSession(credentials["email"], credentials["password"])      # raises if the valid login is refused
    answers = [session.get(AVAILABILITY_PATH, days=1).status_code for _ in range(NORMAL_CALLS)]
    assert 429 not in answers, f"a normal call answered 429: {answers}"
    assert set(answers) == {200}, f"unexpected answers for normal calls: {answers}"
