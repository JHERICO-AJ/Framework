"""rate_limit_catalog.py -- DATA ONLY: the protected endpoints of OF-591 / SEC-22 and their limits (per minute, fixed 1-minute window).

Source: the ticket text and the developer's answers of 2026-12-03/04. Nothing here is a function.
"""

# --- Endpoints (method, path) -------------------------------------------------
LOGIN = ("POST", "/api/ExternalUserAuth/login")
REFRESH = ("POST", "/api/RefreshToken/refresh")
MICROSOFT_LOGIN = ("GET", "/api/MicrosoftAuth/login")
MICROSOFT_CALLBACK = ("GET", "/api/MicrosoftAuth/callback")
DATA_INTAKE_SAVE = ("POST", "/api/data-intake/sites/00000000-0000-0000-0000-000000000000")     # a site id that does not exist: the call never gets past the limit/authentication
INBOUND_EMAIL = ("POST", "/api/quotations/inbound-emails")
HEALTH = ("GET", "/health")

# --- Limits per minute ----------------------------------------------------------
LOGIN_PER_IP = 30
LOGIN_PER_IP_AND_EMAIL = 10
REFRESH_PER_IP = 120
MICROSOFT_AUTH_PER_IP = 60        # login and callback share this one quota
DATA_INTAKE_SAVE_PER_IP = 30
INBOUND_EMAIL_PER_IP = 120

# --- The normal answer of each endpoint when the request carries no valid credentials ------------------
NORMAL_STATUS_LOGIN = (401,)
NORMAL_STATUS_REFRESH = (401,)
NORMAL_STATUS_MICROSOFT = (302,)
NORMAL_STATUS_DATA_INTAKE = (401,)
NORMAL_STATUS_INBOUND_EMAIL = (401, 503)       # 503 when the environment has no API key configured

# --- Policy names written in the security log (AC5) ---------------------------------------------------------
POLICY_LOGIN = "login"
POLICY_LOGIN_EMAIL = "login-email"
POLICY_REFRESH = "refresh"
POLICY_MICROSOFT = "microsoft-auth"
POLICY_DATA_INTAKE = "data-intake-save"
POLICY_INBOUND_EMAIL = "inbound-email"

# --- Log entry (AC5) --------------------------------------------------------------------------------
LOG_CATEGORY = "OmniOps.Security"
LOG_EVENT_ID = 2810
RETRY_AFTER_SECONDS = "60"

# --- Source of the change (AC3, AC6): what the backend code must and must not contain ---------------------------------------------
REMOVED_PACKAGE = "AspNetCoreRateLimit"
REMOVED_MIDDLEWARE = "UseIpRateLimiting"
REMOVED_SETTINGS_SECTIONS = ("IpRateLimiting", "ClientRateLimiting")
OPTIONS_SECTION = "RateLimiting"                    # configured with the variables RateLimiting__<Name>
OPTION_LIMITS = {                                   # option name -> limit per minute of the ticket
    "LoginPerIpPerMinute": LOGIN_PER_IP,
    "LoginPerEmailPerMinute": LOGIN_PER_IP_AND_EMAIL,
    "RefreshPerIpPerMinute": REFRESH_PER_IP,
    "MicrosoftAuthPerIpPerMinute": MICROSOFT_AUTH_PER_IP,
    "DataIntakeSavePerIpPerMinute": DATA_INTAKE_SAVE_PER_IP,
    "InboundEmailPerIpPerMinute": INBOUND_EMAIL_PER_IP,
}
LIMIT_MIN_ALLOWED = 1
LIMIT_MAX_ALLOWED = 10_000
BACKEND_PROJECT_FILE = "back_omniOps/OmniOps.Backend.csproj"
BACKEND_PROGRAM_FILE = "back_omniOps/src/WebApi/Program.cs"
BACKEND_OPTIONS_FILE = "back_omniOps/src/WebApi/RateLimiting/RateLimitingOptions.cs"
BACKEND_OPTIONS_REGISTRATION_FILE = "back_omniOps/src/WebApi/RateLimiting/RateLimitingServiceCollectionExtensions.cs"
BACKEND_SETTINGS_FOLDER = "back_omniOps/"
BACKEND_SETTINGS_PATTERN = r"appsettings[^/]*\.json$"          # appsettings.json and its environment variants
BACKEND_TESTS_FILE = "back_omniOps/tests/Integration.Tests/RateLimitingTests.cs"
FRONTEND_TESTS_FILE = "front_omniOps/src/shared/services/httpClient.test.ts"
BACKEND_VALIDATION_TESTS = ("A_Value_Outside_The_Range_Stops_The_Start", "Each_Limit_Is_Validated_At_Startup")
FRONTEND_REFRESH_429_TEST = "a refresh the limiter answered 429 does not tell the user the session expired"

