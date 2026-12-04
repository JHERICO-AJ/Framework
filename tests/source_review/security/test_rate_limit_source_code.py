"""OF-591 / SEC-22 -- review of the code of the PR at BACKEND_REF (Qase cases 2261, 2262, 2263, 2271 and the source part of 2272).

The old limiter (AspNetCoreRateLimit) must be gone, the new options must exist with the limits of the ticket and every limit must be validated between 1 and 10,000
at startup. The code is only READ from GitHub; the developer's tests that EXECUTE that validation are run by test_developer_tests.py (opt-in).
"""
import json
import re

import pytest

from shared.domain import rate_limit_catalog as catalog
from shared.utils.parsing import parse_csharp_int_defaults

pytestmark = pytest.mark.source_review


def test_c2261_the_backend_project_does_not_reference_aspnetcoreratelimit(backend_source):
    project = backend_source.read(catalog.BACKEND_PROJECT_FILE)
    assert "<Project" in project, "the project file was not read correctly"
    assert catalog.REMOVED_PACKAGE.lower() not in project.lower(), f"{catalog.BACKEND_PROJECT_FILE} still references {catalog.REMOVED_PACKAGE}"


def test_c2262_program_does_not_use_the_old_limiter(backend_source):
    program = backend_source.read(catalog.BACKEND_PROGRAM_FILE)
    assert "WebApplication" in program, "Program.cs was not read correctly"
    assert catalog.REMOVED_MIDDLEWARE not in program, f"Program.cs still calls {catalog.REMOVED_MIDDLEWARE}"
    assert catalog.REMOVED_PACKAGE not in program, f"Program.cs still mentions {catalog.REMOVED_PACKAGE}"


def test_c2263_no_appsettings_file_has_the_old_rate_limit_sections(backend_source):
    files = backend_source.find_files(catalog.BACKEND_SETTINGS_FOLDER, catalog.BACKEND_SETTINGS_PATTERN)
    assert "back_omniOps/appsettings.json" in files, f"appsettings.json not found among {files}"
    offenders = [(path, section) for path in files for section in catalog.REMOVED_SETTINGS_SECTIONS if section in backend_source.read(path)]
    assert not offenders, f"old rate-limit sections still present: {offenders} (files reviewed: {files})"


def test_c2271_each_limit_has_its_documented_option_with_the_limit_of_the_ticket(backend_source):
    defaults = parse_csharp_int_defaults(backend_source.read(catalog.BACKEND_OPTIONS_FILE))
    configured = json.loads(backend_source.read("back_omniOps/appsettings.json"))[catalog.OPTIONS_SECTION]
    for name, limit in catalog.OPTION_LIMITS.items():
        assert defaults.get(name) == limit, f"{name}: default in code is {defaults.get(name)}, the ticket says {limit}"
        assert configured.get(name) == limit, f"{name}: appsettings.json has {configured.get(name)}, the ticket says {limit}"
    assert f"{catalog.OPTIONS_SECTION}__" in backend_source.read(catalog.BACKEND_OPTIONS_FILE), "the options file does not document the RateLimiting__<Name> variables"


def test_c2272_every_limit_is_validated_between_1_and_10000_when_the_application_starts(backend_source):
    options = backend_source.read(catalog.BACKEND_OPTIONS_FILE)
    registration = backend_source.read(catalog.BACKEND_OPTIONS_REGISTRATION_FILE)
    assert re.search(r"MaxPerMinute\s*=\s*10_?000\s*;", options), "MaxPerMinute is not 10,000"
    ranges = re.findall(r"\[Range\(\s*(\d+)\s*,\s*MaxPerMinute\s*\)\]", options)
    assert ranges.count(str(catalog.LIMIT_MIN_ALLOWED)) == len(catalog.OPTION_LIMITS), f"not every option has [Range(1, MaxPerMinute)]: {ranges}"
    assert "ValidateDataAnnotations()" in registration and "ValidateOnStart()" in registration, "the options are not validated when the application starts"
    tests = backend_source.read(catalog.BACKEND_TESTS_FILE)
    assert "A_Value_Outside_The_Range_Stops_The_Start" in tests and "Each_Limit_Is_Validated_At_Startup" in tests, "the developer's validation tests are missing"
