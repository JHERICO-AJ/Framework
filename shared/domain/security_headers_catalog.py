"""security_headers_catalog.py -- DATA ONLY: the security headers OF-583 / SEC-15 requires and the paths used to check them.

Source: the ticket text (Mockups, AC1-AC5, test table). Nothing here is a function.
"""

# --- Headers every response must carry (AC1), with the exact values of the ticket -----------------------------------------
SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "strict-origin-when-cross-origin",
    "permissions-policy": "accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()",
}
HSTS_HEADER = "strict-transport-security"
HSTS_VALUE = "max-age=31536000"                  # one year, WITHOUT includeSubDomains (AC2.1)
HSTS_FORBIDDEN_DIRECTIVE = "includesubdomains"
SERVER_HEADER = "server"                         # must never be present (AC3)
OEM_REFERRER_POLICY = "no-referrer"              # the exception of AC1.7

# --- Paths (GET) --------------------------------------------------------------------------------------------------------
HOME = ("GET", "/")
HEALTH = ("GET", "/health")
ME_WITHOUT_SESSION = ("GET", "/api/ExternalUserAuth/me")                 # answers 401 without a session
OEM_DECISION_UNKNOWN_TOKEN = ("GET", "/api/oem-decision/invented-token")   # answers 404, serves the OEM page rules
SWAGGER_PAGE = ("GET", "/swagger/index.html")                            # 404 outside Development
SWAGGER_JSON = ("GET", "/swagger/v1/swagger.json")
ASSET_PATH_PATTERN = r"/assets/[^\"']+\.js"                              # a script linked by the home page

# --- The developer's own tests (AC5, test table TC-12) -----------------------------------------------------------------
HEADERS_TESTS_FILTER = "FullyQualifiedName~SecurityHeaders|FullyQualifiedName~ProgramSecurityPipeline"
HEADERS_TESTS_EXPECTED = 34
