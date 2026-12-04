"""OF-591 / SEC-22 -- the developer's own tests of the PR, run on this machine from the commit under review (Qase cases 2264, 2265 and the execution part of 2272).

Opt-in (DEV_TESTS=1): the code of the repository is downloaded read-only with `gh` and executed with a minimal environment (see DeveloperTestsService). The full output of each
run is saved in reports/dev_tests/<commit>/logs as the evidence the cases ask for.
"""
import re

import pytest

from shared.domain import rate_limit_catalog as catalog
from shared.utils.parsing import parse_dotnet_test_summary, parse_vitest_summary

pytestmark = [pytest.mark.source_review, pytest.mark.dev_tests]


def test_c2264_the_rate_limiting_tests_of_the_integration_project_pass(backend_run):
    code, output = backend_run
    summary = parse_dotnet_test_summary(output)
    assert summary, f"dotnet test printed no summary (exit code {code}); see reports/dev_tests/<commit>/logs/backend_rate_limiting_tests.txt"
    assert code == 0 and summary["failed"] == 0, f"dotnet test: {summary}"
    assert summary["passed"] > 0 and summary["skipped"] == 0, f"dotnet test: {summary}"


def test_c2272_the_developers_tests_prove_that_a_limit_outside_1_to_10000_stops_the_start(backend_run):
    _, output = backend_run
    for name in catalog.BACKEND_VALIDATION_TESTS:
        assert re.search(rf"^\s*Passed \S*\.{name}(?:\(|\s)", output, re.MULTILINE), f"the developer's test {name} did not pass (or did not run)"


def test_c2265_the_frontend_http_client_tests_pass_and_cover_the_refresh_with_429(frontend_run):
    code, output = frontend_run
    summary = parse_vitest_summary(output)
    assert summary, f"vitest printed no summary (exit code {code}); see reports/dev_tests/<commit>/logs/frontend_http_client_tests.txt"
    assert code == 0 and summary["failed"] == 0 and summary["passed"] > 0, f"vitest: {summary}"
    assert catalog.FRONTEND_REFRESH_429_TEST in output, "the test of the refresh answered with 429 did not run"
