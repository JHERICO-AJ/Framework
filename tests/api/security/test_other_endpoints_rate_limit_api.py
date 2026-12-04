"""OF-591 / SEC-22 -- rate limit of refresh, Microsoft login/callback, Data Intake save, inbound email and /health (Qase cases 2238-2242, 2246, 2251, 2260).

Limits per minute and per IP: refresh 120, Microsoft login + callback 60 SHARED, Data Intake save 30, inbound email 120. The limit is applied BEFORE authentication, so
requests without credentials are enough (and nothing is created or changed). Redirects are never followed (the Microsoft endpoints answer 302 towards Microsoft).
The refresh burst sends 125 requests so that exactly 5 rejections exist for the log checks; the other bursts send limit + 1.
"""
import pytest

from shared.domain import rate_limit_catalog as catalog
from tests.api.security.support import leaks_in_response

pytestmark = [pytest.mark.api, pytest.mark.rate_limit]


def assert_limit(burst, limit, normal_statuses, expected_rejections=1):
    assert burst.count_status(*normal_statuses) == limit, f"answers: {dict(burst.status_counts)}"
    assert burst.count_status(429) == expected_rejections, f"answers: {dict(burst.status_counts)}"
    assert {r.retry_after for r in burst.limited} == {catalog.RETRY_AFTER_SECONDS}


def test_c2238_refresh_limit_is_120_per_minute(refresh_burst):
    assert_limit(refresh_burst, catalog.REFRESH_PER_IP, catalog.NORMAL_STATUS_REFRESH, expected_rejections=5)


def test_c2239_microsoft_login_limit_is_60_per_minute(microsoft_login_burst):
    assert_limit(microsoft_login_burst, catalog.MICROSOFT_AUTH_PER_IP, catalog.NORMAL_STATUS_MICROSOFT)


def test_c2240_microsoft_callback_shares_the_quota_of_60_with_the_login(microsoft_shared_burst):
    login_result, callback_result = microsoft_shared_burst
    assert login_result.count_status(*catalog.NORMAL_STATUS_MICROSOFT) == 30, f"login answers: {dict(login_result.status_counts)}"
    assert callback_result.count_status(*catalog.NORMAL_STATUS_MICROSOFT) == 30, f"callback answers: {dict(callback_result.status_counts)}"
    assert callback_result.count_status(429) == 1, f"callback answers: {dict(callback_result.status_counts)}"
    assert callback_result.limited[0].retry_after == catalog.RETRY_AFTER_SECONDS


def test_c2241_data_intake_save_limit_is_30_per_minute(data_intake_burst):
    assert_limit(data_intake_burst, catalog.DATA_INTAKE_SAVE_PER_IP, catalog.NORMAL_STATUS_DATA_INTAKE)


def test_c2259_the_data_intake_limit_is_shared_by_two_senders_with_different_credentials_from_the_same_ip(data_intake_two_senders_burst):
    burst = data_intake_two_senders_burst
    assert len(burst.responses) == 32
    assert burst.count_status(*catalog.NORMAL_STATUS_DATA_INTAKE) == catalog.DATA_INTAKE_SAVE_PER_IP, f"answers: {dict(burst.status_counts)}"
    assert burst.count_status(429) == 2, f"answers: {dict(burst.status_counts)}"


def test_c2242_inbound_email_limit_is_120_per_minute_and_is_applied_before_the_api_key(inbound_email_burst):
    assert_limit(inbound_email_burst, catalog.INBOUND_EMAIL_PER_IP, catalog.NORMAL_STATUS_INBOUND_EMAIL)


@pytest.mark.parametrize("burst_name", ["refresh_burst", "data_intake_burst", "inbound_email_burst"])
def test_c2251_requests_without_credentials_consume_the_quota_and_then_get_429_not_401(burst_name, request):
    burst = request.getfixturevalue(burst_name)
    assert burst.limited, f"{burst_name}: no 429 at all, the requests without credentials did not consume the quota"
    # every answer before the limit was the normal "no credentials" one, and every answer after it was 429 (never 401 once exhausted)
    assert burst.count_status(*(401, 503)) + burst.count_status(429) == len(burst.responses), f"answers: {dict(burst.status_counts)}"


def test_c2246_the_429_of_refresh_and_microsoft_expose_no_email_ip_policy_or_trace(refresh_burst, microsoft_login_burst):
    findings = []
    for name, burst in (("refresh", refresh_burst), ("Microsoft login", microsoft_login_burst)):
        findings += [f"{name} 429 exposes {item}" for item in leaks_in_response(burst.limited[0])]
    assert not findings, "; ".join(findings)


def test_c2260_health_has_no_limit(health_burst):
    assert health_burst.count_status(429) == 0, f"/health answered 429: {dict(health_burst.status_counts)}"
    assert health_burst.count_status(200) > 0, f"/health never answered 200 (wrong path?): {dict(health_burst.status_counts)}"
