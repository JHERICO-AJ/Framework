"""OF-591 / SEC-22 -- AC5: every 429 is written to the security log (Qase cases 2258 and 2266-2270).

Each 429 produces one Warning entry, category OmniOps.Security, event id 2810 ('Security event RateLimited: policy=<policy> ip=<IP> path=<route>'; for the IP + email limit
'policy=login-email ip=<IP>' without path), never grouped, never with the email, password, token or query string. The log is read READ-ONLY (Microsoft sign-in by a person, GET of the log stream) while the bursts
of the other test files run (shared/utils/azure_log_reader.py): nothing in Azure is changed. When the log cannot be read these checks skip, and AC5 stays unverified.
The QA app has the application logging switched off (developer, 2026-12-04), so the entries may only be in the container log: if they never show up, that is a finding for the developer.
"""
import re

import pytest

from shared.config.settings import TESTER_PUBLIC_IP
from shared.domain import rate_limit_catalog as catalog
from tests.api.security.support import burst_entries, leaks_in_log_entry

pytestmark = [pytest.mark.api, pytest.mark.rate_limit, pytest.mark.azure_log]


def captured(burst):
    if not burst.log_captured:
        pytest.skip("the Azure log could not be read (set AZURE_LOG_READ=1, install azure-identity and sign in when the window opens)")
    return burst.log_lines


def test_c2266_every_429_writes_exactly_one_warning_entry_without_grouping(refresh_burst):
    captured(refresh_burst)
    entries = burst_entries(refresh_burst, catalog.POLICY_REFRESH)
    assert len(entries) == len(refresh_burst.limited), f"{len(refresh_burst.limited)} rejections but {len(entries)} log entries"


def test_c2267_the_ip_limit_entry_has_policy_ip_and_path(refresh_burst):
    entries = (captured(refresh_burst), burst_entries(refresh_burst, catalog.POLICY_REFRESH))[1]
    assert entries, "no log entry for the refresh rejections"
    assert all(re.search(r"Security event RateLimited: policy=refresh ip=\S+ path=/\S*", entry) for entry in entries), entries[:2]


def test_c2268_the_ip_and_email_limit_entry_has_policy_login_email_and_ip_without_path(email_burst):
    entries = (captured(email_burst), burst_entries(email_burst, catalog.POLICY_LOGIN_EMAIL))[1]
    assert len(entries) == 1, f"1 rejection but {len(entries)} log entries"
    assert re.search(r"Security event RateLimited: policy=login-email ip=\S+", entries[0]), entries[0]
    assert "path=" not in entries[0], entries[0]


@pytest.mark.parametrize("burst_name", ["email_burst", "ip_burst", "refresh_burst", "microsoft_login_burst", "data_intake_burst", "inbound_email_burst"])
def test_c2269_no_log_entry_exposes_email_password_token_or_query_string(burst_name, request):
    burst = request.getfixturevalue(burst_name)
    captured(burst)
    entries = burst_entries(burst)
    assert entries, f"{burst_name}: no security entries were logged"
    findings = [f"{item}: {entry}" for entry in entries for item in leaks_in_log_entry(entry)]
    assert not findings, "; ".join(findings[:3])


@pytest.mark.parametrize("burst_name, policy", [
    ("ip_burst", catalog.POLICY_LOGIN),
    ("refresh_burst", catalog.POLICY_REFRESH),
    ("microsoft_login_burst", catalog.POLICY_MICROSOFT),
    ("data_intake_burst", catalog.POLICY_DATA_INTAKE),
    ("inbound_email_burst", catalog.POLICY_INBOUND_EMAIL),
])
def test_c2270_the_policy_in_the_log_matches_the_endpoint(burst_name, policy, request):
    burst = request.getfixturevalue(burst_name)
    entries = (captured(burst), burst_entries(burst, policy))[1]
    assert len(entries) == len(burst.limited), f"{burst_name}: {len(burst.limited)} rejections but {len(entries)} entries with policy={policy}"


@pytest.mark.skipif(not TESTER_PUBLIC_IP, reason="set TESTER_PUBLIC_IP in .env to the public IP of this machine to compare it with the log")
def test_c2258_the_ip_in_the_log_is_the_public_ip_of_the_tester(refresh_burst):
    entries = (captured(refresh_burst), burst_entries(refresh_burst, catalog.POLICY_REFRESH))[1]
    assert entries, "no log entry for the refresh rejections"
    ips = {re.search(r"ip=(\S+)", entry).group(1) for entry in entries}
    assert ips == {TESTER_PUBLIC_IP}, f"the log shows {ips}, the tester's public IP is {TESTER_PUBLIC_IP} (the load balancer's address would mean the real IP is lost)"
