"""OF-583 / SEC-15 -- the developer's own tests of the security headers and the pipeline order, run on this machine (Qase case 2288).

Opt-in (DEV_TESTS=1), see DeveloperTestsService. The 500 answer cannot be provoked safely in QA, so its headers are covered by these tests (ticket text, TC-12).
"""
import pytest

from shared.domain import security_headers_catalog as headers
from shared.utils.parsing import parse_dotnet_test_summary

pytestmark = [pytest.mark.source_review, pytest.mark.dev_tests]


def test_c2288_the_security_headers_and_pipeline_tests_of_the_integration_project_pass(security_headers_run):
    code, output = security_headers_run
    summary = parse_dotnet_test_summary(output)
    assert summary, f"dotnet test printed no summary (exit code {code}); see reports/dev_tests/<commit>/logs/backend_security_headers_tests.txt"
    assert code == 0 and summary["failed"] == 0 and summary["skipped"] == 0, f"dotnet test: {summary}"
    assert summary["passed"] == headers.HEADERS_TESTS_EXPECTED, f"the ticket says {headers.HEADERS_TESTS_EXPECTED} tests pass: {summary}"
