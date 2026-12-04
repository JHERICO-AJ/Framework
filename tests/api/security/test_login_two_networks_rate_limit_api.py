"""OF-591 / SEC-22 -- the login limit counts the client's IP, not the load balancer's (Qase case 2256).

Needs two network adapters of this machine that reach the internet through DIFFERENT public IPs (NETWORK_A_LOCAL_IP and NETWORK_B_LOCAL_IP in .env, from `ipconfig`),
for example Wi-Fi and the phone's hotspot over Bluetooth. From network A one invented email exhausts its limit (11 requests); within the same minute network B sends
the same email and must still get the normal 401. A last request from A proves the limit was still exhausted for A while B was answered. Invented email, wrong password.
"""
import time

import pytest

from shared.config.settings import NETWORK_A_LOCAL_IP, NETWORK_B_LOCAL_IP
from shared.domain import rate_limit_catalog as catalog
from tests.api.security.support import WINDOW_STILL_OPEN_S, invented_email, login_body

pytestmark = [pytest.mark.api, pytest.mark.rate_limit]


@pytest.fixture(scope="module")
def two_networks_attempts(rate_limit_probe, quiet_window):
    if not (NETWORK_A_LOCAL_IP and NETWORK_B_LOCAL_IP):
        pytest.skip("set NETWORK_A_LOCAL_IP and NETWORK_B_LOCAL_IP in .env (two adapters with different public IPs)")
    quiet_window.wait("login")
    body = login_body(invented_email("two-networks"))
    from_a = [rate_limit_probe.send(catalog.LOGIN, json_body=body, local_address=NETWORK_A_LOCAL_IP) for _ in range(catalog.LOGIN_PER_IP_AND_EMAIL + 1)]
    exhausted_at = time.monotonic()
    from_b = rate_limit_probe.send(catalog.LOGIN, json_body=body, local_address=NETWORK_B_LOCAL_IP)
    from_a_again = rate_limit_probe.send(catalog.LOGIN, json_body=body, local_address=NETWORK_A_LOCAL_IP)
    quiet_window.mark("login")
    return from_a, from_b, from_a_again, exhausted_at


def test_c2256_a_different_public_ip_gets_the_normal_answer_while_the_limit_is_exhausted_from_network_a(two_networks_attempts):
    from_a, from_b, from_a_again, exhausted_at = two_networks_attempts
    assert [r.status_code for r in from_a] == [401] * catalog.LOGIN_PER_IP_AND_EMAIL + [429], f"network A answered {[r.status_code for r in from_a]}"
    assert time.monotonic() - exhausted_at < WINDOW_STILL_OPEN_S, "the checks took too long: the 1-minute window may have restarted"
    assert from_a_again.status_code == 429, f"network A was not limited any more ({from_a_again.status_code}): the window restarted, repeat the case"
    assert from_b.status_code == 401, f"network B answered {from_b.status_code}: if it is 429 both adapters leave with the same public IP (check the routes) or the limit counts the wrong IP"
