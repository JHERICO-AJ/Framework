"""OF-583 / SEC-15 -- security headers and HSTS in QA (Qase cases 2274-2284, 2286-2287).

All requests are read-only GETs (the 429 case sends 11 login attempts with an invented email, so it is opt-in like the rest of the rate-limit tests). Redirects are never
followed: the 301 of HTTP -> HTTPS is itself the thing checked. Known behaviours that are NOT defects: the 301 carries no headers; an unknown API path answers 200
with the front page; Content-Security-Policy belongs to SEC-16.
"""
import pytest
import requests

from shared.config.settings import BASE_URL, LOCAL_BACKEND_URL
from shared.domain import rate_limit_catalog as catalog
from shared.domain import security_headers_catalog as headers
from tests.api.security.support import invented_email, login_body, missing_security_headers

LOCAL_REQUEST_TIMEOUT_S = 20

pytestmark = [pytest.mark.api, pytest.mark.security_headers]


def test_c2274_the_main_page_carries_the_four_headers_and_hsts_with_the_exact_values(rate_limit_probe):
    page = rate_limit_probe.send(headers.HOME)
    assert page.status_code == 200
    assert not missing_security_headers(page), missing_security_headers(page)
    assert headers.HSTS_FORBIDDEN_DIRECTIVE not in page.headers[headers.HSTS_HEADER].lower()


def test_c2275_no_response_reveals_the_server(rate_limit_probe, static_asset_path):
    for endpoint in (headers.HOME, ("GET", static_asset_path), headers.HEALTH, headers.ME_WITHOUT_SESSION, headers.SWAGGER_PAGE):
        answer = rate_limit_probe.send(endpoint)
        assert headers.SERVER_HEADER not in answer.headers, f"{endpoint[1]} answers with Server: {answer.headers[headers.SERVER_HEADER]}"


def test_c2276_static_files_carry_the_security_headers(rate_limit_probe, static_asset_path):
    asset = rate_limit_probe.send(("GET", static_asset_path))
    assert asset.status_code == 200
    assert not missing_security_headers(asset), missing_security_headers(asset)


def test_c2277_health_carries_the_security_headers(rate_limit_probe):
    health = rate_limit_probe.send(headers.HEALTH)
    assert health.status_code == 200
    assert not missing_security_headers(health), missing_security_headers(health)


def test_c2278_an_api_answer_without_session_401_carries_the_security_headers(rate_limit_probe):
    answer = rate_limit_probe.send(headers.ME_WITHOUT_SESSION)
    assert answer.status_code == 401
    assert not missing_security_headers(answer), missing_security_headers(answer)


def test_c2279_a_404_carries_the_security_headers(rate_limit_probe):
    answer = rate_limit_probe.send(headers.SWAGGER_PAGE)
    assert answer.status_code == 404
    assert not missing_security_headers(answer), missing_security_headers(answer)


@pytest.mark.rate_limit
def test_c2280_a_429_carries_the_security_headers(rate_limit_probe, quiet_window):
    quiet_window.wait("login")
    body = login_body(invented_email("headers-429"))
    answers = [rate_limit_probe.send(catalog.LOGIN, json_body=body) for _ in range(catalog.LOGIN_PER_IP_AND_EMAIL + 1)]
    quiet_window.mark("login")
    assert [a.status_code for a in answers] == [401] * catalog.LOGIN_PER_IP_AND_EMAIL + [429], f"answers: {[a.status_code for a in answers]}"
    assert not missing_security_headers(answers[-1]), missing_security_headers(answers[-1])


def test_c2281_the_oem_decision_page_uses_no_referrer_and_keeps_the_other_headers(rate_limit_probe):
    answer = rate_limit_probe.send(headers.OEM_DECISION_UNKNOWN_TOKEN)
    assert answer.status_code == 404
    assert answer.headers.get("referrer-policy") == headers.OEM_REFERRER_POLICY
    assert not missing_security_headers(answer, referrer_policy=headers.OEM_REFERRER_POLICY), missing_security_headers(answer, referrer_policy=headers.OEM_REFERRER_POLICY)


def test_c2282_hsts_is_one_year_without_include_subdomains_on_every_https_response(rate_limit_probe, static_asset_path):
    endpoints = (headers.HOME, ("GET", static_asset_path), headers.HEALTH, headers.ME_WITHOUT_SESSION, headers.SWAGGER_PAGE, headers.OEM_DECISION_UNKNOWN_TOKEN)
    for endpoint in endpoints:
        value = rate_limit_probe.send(endpoint).headers.get(headers.HSTS_HEADER)
        assert value == headers.HSTS_VALUE, f"{endpoint[1]}: {value!r}"
        assert headers.HSTS_FORBIDDEN_DIRECTIVE not in value.lower()


def test_c2283_a_request_over_http_is_redirected_to_https(rate_limit_probe):
    insecure = BASE_URL.replace("https://", "http://", 1).rstrip("/")
    assert insecure.startswith("http://"), f"BASE_URL is not https: {BASE_URL}"
    answer = requests.get(insecure + "/", allow_redirects=False, timeout=30)
    assert answer.status_code == 301
    assert answer.headers["location"] == BASE_URL.rstrip("/") + "/"


def test_c2284_swagger_is_turned_off_in_qa(rate_limit_probe):
    assert rate_limit_probe.send(headers.SWAGGER_PAGE).status_code == 404
    assert rate_limit_probe.send(headers.SWAGGER_JSON).status_code == 404


@pytest.fixture(scope="module")
def local_development_backend():
    if not LOCAL_BACKEND_URL:
        pytest.skip("set LOCAL_BACKEND_URL in .env (backend started locally with ASPNETCORE_ENVIRONMENT=Development)")
    def get(path):
        return requests.get(LOCAL_BACKEND_URL.rstrip("/") + path, timeout=LOCAL_REQUEST_TIMEOUT_S, allow_redirects=False, verify=False)
    return get


def test_c2286_in_development_the_headers_are_present_but_hsts_is_not(local_development_backend):
    for endpoint in (headers.HOME, headers.HEALTH):
        answer = local_development_backend(endpoint[1])
        assert headers.HSTS_HEADER not in answer.headers, f"{endpoint[1]} answers with HSTS in Development: {answer.headers[headers.HSTS_HEADER]!r}"
        assert headers.SERVER_HEADER not in answer.headers
        for name, value in headers.SECURITY_HEADERS.items():
            assert answer.headers.get(name) == value, f"{endpoint[1]} {name}: expected {value!r}, got {answer.headers.get(name)!r}"


def test_c2287_in_development_swagger_is_available(local_development_backend):
    page = local_development_backend(headers.SWAGGER_PAGE[1])
    definition = local_development_backend(headers.SWAGGER_JSON[1])
    assert page.status_code == 200, f"swagger page answered {page.status_code}"
    assert definition.status_code == 200 and definition.json().get("paths"), f"swagger definition answered {definition.status_code}"
