"""OF-591 / SEC-22 -- rate limit of the login endpoint (Qase suite "OF-591 · SEC-22 Rate Limiting General", cases 2236-2249 and 2257).

Limits (per minute, fixed window, no queue): 30 per IP and 10 per IP + email. Over the limit: 429 with Retry-After: 60; empty body for the IP limit, JSON with
only status and traceId for the IP + email limit. Only invented emails @example.invalid and a wrong password are used, so no real account is touched
(the real-account case lives in test_login_real_account_rate_limit_api.py). Known behaviours that are NOT defects: Retry-After is always 60; the two 429 bodies differ.
"""
import time

import pytest

from shared.domain import rate_limit_catalog as catalog
from shared.config.settings import RATE_LIMIT_WINDOW_S
from tests.api.security.support import (WINDOW_STILL_OPEN_S, invented_email, leaks_in_response, login_body, seconds_since)

pytestmark = [pytest.mark.api, pytest.mark.rate_limit]


def test_c2237_login_by_ip_and_email_limit_is_10_and_the_11th_gets_429(email_burst):
    assert email_burst.count_status(*catalog.NORMAL_STATUS_LOGIN) == catalog.LOGIN_PER_IP_AND_EMAIL, f"answers: {dict(email_burst.status_counts)}"
    assert email_burst.count_status(429) == 1, f"answers: {dict(email_burst.status_counts)}"
    assert email_burst.limited[0].retry_after == catalog.RETRY_AFTER_SECONDS


def test_c2245_the_ip_and_email_429_body_is_json_with_only_status_and_trace_id(email_burst):
    body = email_burst.limited[0].body_json
    assert isinstance(body, dict), f"the body is not JSON: {email_burst.limited[0].body_text!r}"
    assert set(body) == {"status", "traceId"}, f"unexpected fields: {sorted(body)}"


def test_c2249_another_email_can_still_try_to_log_in_while_the_ip_is_below_30(email_burst, rate_limit_probe):
    if seconds_since(email_burst) > WINDOW_STILL_OPEN_S:
        pytest.skip("the IP + email limit of the burst had already ended: the check would prove nothing")
    other = rate_limit_probe.send(catalog.LOGIN, json_body=login_body(invented_email("other")))
    assert other.status_code in catalog.NORMAL_STATUS_LOGIN, f"another email got {other.status_code}"


def test_c2243_after_60_seconds_the_same_client_gets_the_normal_answer_again(email_burst, rate_limit_probe):
    time.sleep(max(0.0, RATE_LIMIT_WINDOW_S + 5 - seconds_since(email_burst)))
    again = rate_limit_probe.send(catalog.LOGIN, json_body=login_body(email_burst.email))
    assert again.status_code in catalog.NORMAL_STATUS_LOGIN, f"60 s after the 429 the same email still got {again.status_code}"


def test_c2236_login_by_ip_limit_is_30_and_the_31st_gets_429(ip_burst):
    assert ip_burst.count_status(*catalog.NORMAL_STATUS_LOGIN) == catalog.LOGIN_PER_IP, f"answers: {dict(ip_burst.status_counts)}"
    assert ip_burst.count_status(429) == 1, f"answers: {dict(ip_burst.status_counts)}"
    assert ip_burst.limited[0].retry_after == catalog.RETRY_AFTER_SECONDS


def test_c2244_the_ip_429_body_is_empty(ip_burst):
    assert ip_burst.limited[0].body_text == "", f"body: {ip_burst.limited[0].body_text!r}"


def test_c2247_exhausting_login_does_not_consume_the_other_endpoints(ip_burst, rate_limit_probe, quiet_window):
    if seconds_since(ip_burst) > WINDOW_STILL_OPEN_S:
        pytest.skip("the login limit of the burst had already ended: the check would prove nothing")
    expectations = {"refresh": (catalog.REFRESH, catalog.NORMAL_STATUS_REFRESH),
                    "data-intake": (catalog.DATA_INTAKE_SAVE, catalog.NORMAL_STATUS_DATA_INTAKE),
                    "inbound-email": (catalog.INBOUND_EMAIL, catalog.NORMAL_STATUS_INBOUND_EMAIL)}
    for key, (endpoint, normal) in expectations.items():
        answer = rate_limit_probe.send(endpoint, json_body={})
        quiet_window.mark(key)
        assert answer.status_code in normal, f"{endpoint[1]} answered {answer.status_code} while only login was exhausted"


def test_c2248_the_login_email_is_counted_without_case_or_surrounding_spaces(normalization_burst):
    assert normalization_burst.count_status(*catalog.NORMAL_STATUS_LOGIN) == catalog.LOGIN_PER_IP_AND_EMAIL, f"answers: {dict(normalization_burst.status_counts)}"
    assert normalization_burst.count_status(429) == 1, f"answers: {dict(normalization_burst.status_counts)}"


def test_c2257_a_forged_x_forwarded_for_does_not_avoid_the_429(forged_header_burst):
    assert forged_header_burst.count_status(*catalog.NORMAL_STATUS_LOGIN) == catalog.LOGIN_PER_IP_AND_EMAIL, f"answers: {dict(forged_header_burst.status_counts)}"
    assert forged_header_burst.count_status(429) == 1, f"the forged header changed the count: {dict(forged_header_burst.status_counts)}"


def test_c2246_login_429_bodies_expose_no_email_ip_policy_or_trace(email_burst, ip_burst):
    findings = []
    for name, burst in (("IP + email", email_burst), ("IP", ip_burst)):
        findings += [f"{name} 429 exposes {item}" for item in leaks_in_response(burst.limited[0], secrets=[getattr(burst, "email", None)])]
    assert not findings, "; ".join(findings)
