"""Fixtures of the source-review cases of OF-591 / SEC-22 (Qase 2261-2263, 2271, 2272 and the developer's tests 2264-2265).
Read-only: the code is read from GitHub at the commit of the PR (BACKEND_REF), nothing is cloned or changed."""
import pytest

from framework_api.services.developer_tests_service import DeveloperTestsService
from framework_api.services.github_source_service import GitHubSourceService
from shared.config.settings import DEV_TESTS
from shared.domain import security_headers_catalog as headers


@pytest.fixture(scope="session")
def backend_source():
    source = GitHubSourceService()
    reason = source.unavailable_reason()
    if reason:
        pytest.skip(f"the backend source cannot be read: {reason}")
    return source


# ---- the developer's own tests (Qase 2264, 2265 and the execution part of 2272) ---------------------------------------------------
@pytest.fixture(scope="session")
def developer_tests():
    if not DEV_TESTS:
        pytest.skip("the developer's tests execute the repository's code on this machine: opt-in, set DEV_TESTS=1")
    return DeveloperTestsService()


@pytest.fixture(scope="session")
def developer_source(developer_tests, backend_source):
    """Root folder of the PR commit, downloaded and unpacked once."""
    return developer_tests.download_source()


@pytest.fixture(scope="session")
def backend_run(developer_tests, developer_source):
    """(exit code, output) of `dotnet test` over RateLimitingTests; skips when the SDK the test projects target is not installed."""
    needed = developer_tests.target_framework_major(developer_source)
    if needed is not None and needed not in developer_tests.dotnet_sdk_major_versions():
        pytest.skip(f"the backend tests target .NET {needed} and the installed SDKs are {developer_tests.dotnet_sdk_major_versions()}: install the .NET {needed} SDK")
    return developer_tests.run_backend_tests(developer_source)


@pytest.fixture(scope="session")
def security_headers_run(developer_tests, developer_source):
    """(exit code, output) of the security headers and pipeline tests (OF-583 / SEC-15); skips when the SDK the test projects target is not installed."""
    needed = developer_tests.target_framework_major(developer_source)
    if needed is not None and needed not in developer_tests.dotnet_sdk_major_versions():
        pytest.skip(f"the backend tests target .NET {needed} and the installed SDKs are {developer_tests.dotnet_sdk_major_versions()}: install the .NET {needed} SDK")
    return developer_tests.run_backend_tests(developer_source, filter_expression=headers.HEADERS_TESTS_FILTER, log_name="backend_security_headers_tests")


@pytest.fixture(scope="session")
def frontend_run(developer_tests, developer_source):
    """(exit code, output) of the frontend test file of the PR."""
    return developer_tests.run_frontend_tests(developer_source, "src/shared/services/httpClient.test.ts")
